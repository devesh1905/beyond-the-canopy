"""Ghost Population: separate real species loss from loss of detection.

Offline, CPU only. Pipeline:
  load_clean()  repair the six CSVs, logging every fix
  GhostModel    survey evidence (log-likelihood ratios) + occupancy dynamics over 4 waves,
                combined exactly by enumerating all 16 presence histories per site x species
  select_sites  exact budgeted choice of field sites with a per-region minimum

Only CAL sites (those in reference_occupancy.csv) ever supply labels.
"""
from __future__ import annotations

import warnings
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

# sklearn >= 1.10 renames C to alpha; C works on every version we support.
warnings.filterwarnings("ignore", message="'C' was deprecated", category=FutureWarning)

WAVES = ["W0", "W1", "W2", "W3"]
PATHS = np.array(list(product([0, 1], repeat=4)))  # 16 presence histories
HAB = ["canopy_fraction", "fragmentation", "disturbance_index", "water_availability"]
COND = ["noise_index", "obstruction_index", "rain_index"]
KEY = ["site_id", "species_id"]
EPS = 1e-6


def logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


# ---------------------------------------------------------------- cleaning
def load_clean(folder: str | Path) -> tuple[dict[str, pd.DataFrame], dict[str, int]]:
    folder = Path(folder)
    raw = {n: pd.read_csv(folder / f"{f}.csv", dtype=str, keep_default_na=False) for n, f in dict(
        sites="sites", habitat="habitat_by_wave", reference="reference_occupancy",
        species="species", surveys="surveys", detections="detector_outputs").items()}
    log: dict[str, int] = {}

    n_text = 0
    for df in raw.values():
        for c in df.columns:
            new = df[c].str.strip()
            if c in ("site_id", "species_id", "wave", "survey_id", "firmware", "region"):
                new = new.str.upper()
            elif c in ("modality", "time_of_day", "guild", "reported_detection"):
                new = new.str.lower()
            n_text += int((new != df[c]).sum())
            df[c] = new
    log["Text labels with stray spaces or wrong case"] = n_text

    keys = dict(habitat=["site_id", "wave"], surveys=["survey_id"], detections=["survey_id", "species_id"])
    for n, k in keys.items():
        before = len(raw[n])
        raw[n] = raw[n].drop_duplicates()
        log[f"Duplicate {n} rows removed"] = before - len(raw[n])
        if raw[n].duplicated(k).any():
            raise ValueError(f"{n}: conflicting rows share a key; resolve before modelling")

    sites, hab, ref, sp, sv, det = (raw[n] for n in
                                    ("sites", "habitat", "reference", "species", "surveys", "detections"))
    num = lambda s: pd.to_numeric(s, errors="coerce").astype(float)
    for df, skip in ((sites, {"site_id", "region"}), (sp, {"species_id", "guild"})):
        for c in set(df.columns) - skip:
            df[c] = num(df[c])
    ref["occupied"] = ref["occupied"].astype(int)

    def bounded(s: pd.Series, hi, name: str) -> pd.Series:
        bad = (s < 0) | (s > hi)
        log[name] = log.get(name, 0) + int(bad.sum())
        return s.mask(bad)

    for c in HAB:
        hab[c] = bounded(num(hab[c]), 1, "Impossible habitat values blanked")
    log["Habitat gaps filled from the site's other waves"] = int(hab[HAB].isna().sum().sum())
    hab = hab.sort_values(["site_id", "wave"])
    hab[HAB] = hab.groupby("site_id")[HAB].transform(lambda s: s.interpolate(limit_direction="both"))
    hab[HAB] = hab[HAB].fillna(hab[HAB].median())

    sv["replicate"] = num(sv["replicate"]).astype(int)
    sv["scheduled_minutes"] = num(sv["scheduled_minutes"])
    sv["active_minutes"] = bounded(num(sv["active_minutes"]), sv["scheduled_minutes"], "Impossible survey durations blanked")
    for c in COND:
        sv[c] = bounded(num(sv[c]), 1, "Impossible survey conditions blanked")
    log["Surveys that never ran (0 active minutes), excluded"] = int((sv.active_minutes == 0).sum())
    sv["minutes_imputed"] = sv.active_minutes.isna()
    log["Survey durations and conditions filled with group medians"] = int(sv[["active_minutes", *COND]].isna().sum().sum())
    ran = sv.active_minutes.where(sv.active_minutes > 0)
    sv = sv.merge(sites[["site_id", "region"]], on="site_id", validate="m:1")
    grp = [sv.region, sv.wave, sv.modality]
    sv["active_minutes"] = sv.active_minutes.fillna(ran.reset_index(drop=True).groupby(grp).transform("median"))
    for c in COND:
        sv[c] = sv[c].fillna(sv.groupby(["region", "wave", "modality"])[c].transform("median"))

    y = det["reported_detection"].map({"1": 1.0, "0": 0.0, "true": 1.0, "false": 0.0, "1.0": 1.0, "0.0": 0.0})
    pct = det["model_score"].str.endswith("%")
    score = num(det["model_score"].str.rstrip("%"))
    score = score.where(~pct, score / 100)
    log["Scores written as percentages converted"] = int(pct.sum())
    det["score"] = bounded(score, 1, "Impossible detector scores blanked")
    det["events"] = bounded(num(det["event_count"]), np.inf, "Negative event counts blanked")
    rescued = y.isna() & det.events.notna()
    log["Missing detections recovered from event counts"] = int(rescued.sum())
    det["y"] = y.where(~rescued, (det.events > 0).astype(float))
    det = det[["survey_id", "species_id", "y", "score", "events"]]
    if not det.survey_id.isin(sv.survey_id).all():
        raise ValueError("detector outputs reference unknown surveys")

    sites["split"] = np.where(sites.site_id.isin(ref.site_id), "CAL", "BLIND")
    return dict(sites=sites, habitat=hab, reference=ref, species=sp, surveys=sv, detections=det), log


def observations(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per usable survey x species. A survey that never ran is no evidence, not an absence."""
    o = t["detections"].merge(t["surveys"], on="survey_id", validate="m:1").merge(t["species"], on="species_id")
    o = o[(o.active_minutes > 0) & (o.y.notna() | o.score.notna())].copy()
    return o.reset_index(drop=True)


# ---------------------------------------------------------------- features
def _survey_x(o: pd.DataFrame) -> np.ndarray:
    """Conditions that drive detectability. Region is left out: its effect is effort and firmware."""
    cam = (o.modality == "camera").astype(float)
    f2 = (o.firmware == "F2").astype(float)
    eff = np.log(o.active_minutes / o.scheduled_minutes)
    suit = np.where(cam == 1, o.camera_suitability, o.audio_suitability)
    night = (o.time_of_day == "night").astype(float)
    dawn = (o.time_of_day == "dawn").astype(float)
    base = np.column_stack([cam, f2, eff, eff * cam, suit, suit * cam, night, dawn,
                            o.noise_index, o.noise_index * cam, o.obstruction_index, o.obstruction_index * cam,
                            o.rain_index, o.rain_index * cam, f2 * cam])
    guild = np.column_stack([(o.guild == g).astype(float) for g in
                             ("amphibian", "canopy_bird", "ground_mammal", "nocturnal_mammal", "understory_bird")])
    return np.column_stack([base, guild, guild * night.to_numpy()[:, None], guild * dawn.to_numpy()[:, None]])


def _state_x(t: dict, sites: np.ndarray, species: np.ndarray, wave: int, dynamic: bool) -> np.ndarray:
    h = t["habitat"].set_index(["wave", "site_id"])[HAB]
    s = t["sites"].set_index("site_id")
    now = h.loc[WAVES[wave]].loc[sites].to_numpy()
    cols = [now, (s.elevation_m.loc[sites].to_numpy()[:, None] - 1300) / 400,
            s.initial_isolation.loc[sites].to_numpy()[:, None]]
    if dynamic:
        cols.append(now - h.loc[WAVES[wave - 1]].loc[sites].to_numpy())
    ids = sorted(t["species"].species_id)
    onehot = (species[:, None] == np.array(ids)[None, :]).astype(float)
    return np.column_stack([*cols, onehot])


class _Logit:
    """Standardised ridge logistic regression."""

    def __init__(self, C=0.3):
        self.C = C

    def fit(self, X, y, w=None):
        self.sc = StandardScaler().fit(X, sample_weight=w)
        self.m = LogisticRegression(C=self.C, max_iter=2000).fit(self.sc.transform(X), y, sample_weight=w)
        return self

    def p(self, X):
        return self.m.predict_proba(self.sc.transform(X))[:, 1]


# ---------------------------------------------------------------- model
class GhostModel:
    def __init__(self, temper: float = 1.0, C_det: float = 0.3, C_state: float = 0.1, use_score: bool = True,
                 rounds: int = 2, soft_state: bool = True):
        self.temper, self.C_det, self.C_state, self.use_score = temper, C_det, C_state, use_score
        self.rounds, self.soft_state = rounds, soft_state

    def fit(self, t, o, cal_sites, weights: dict[str, float] | None = None):
        """weights: optional per-site weights (bootstrap counts); default 1 for every site."""
        if weights is not None:
            cal_sites = [s for s in cal_sites if weights.get(s, 0) > 0]
        wt = lambda sites: np.array([1.0 if weights is None else weights[s] for s in sites], float)
        ref = t["reference"][t["reference"].site_id.isin(cal_sites)]
        d = o.merge(ref, on=["site_id", "species_id", "wave"])
        X = _survey_x(d)
        z, y = d.occupied.to_numpy(), d.y.to_numpy()
        ok, dw = ~np.isnan(y), wt(d.site_id)
        self.hit = _Logit(self.C_det).fit(X[ok & (z == 1)], y[ok & (z == 1)], dw[ok & (z == 1)])
        self.fa = _Logit(self.C_det).fit(X[ok & (z == 0)], y[ok & (z == 0)], dw[ok & (z == 0)])
        # Score: how much more it says about presence than the yes/no flag alone, per firmware.
        self.score_lr = {}
        for fw in ("F1", "F2"):
            for flag in (0.0, 1.0):
                k = ok & (d.firmware == fw).to_numpy() & (y == flag) & d.score.notna().to_numpy()
                S = self._score_x(d.score.to_numpy()[k])
                m = _Logit(0.1).fit(S, z[k], dw[k])
                self.score_lr[fw, flag] = (m, logit(np.average(z[k], weights=dw[k])))
        w = ref.pivot(index=KEY, columns="wave", values="occupied")[WAVES]
        si, sp = (w.index.get_level_values(i).to_numpy() for i in (0, 1))
        W, sw = w.to_numpy(), wt(si)
        self.init = _Logit(self.C_state).fit(_state_x(t, si, sp, 0, False), W[:, 0], sw)
        rows = {0: ([], [], []), 1: ([], [], [])}
        for k in (1, 2, 3):
            Xk = _state_x(t, si, sp, k, True)
            for prev in (0, 1):
                m = W[:, k - 1] == prev
                rows[prev][0].append(Xk[m]); rows[prev][1].append(W[m, k]); rows[prev][2].append(sw[m])
        self.gain = _Logit(self.C_state).fit(np.vstack(rows[0][0]), np.concatenate(rows[0][1]), np.concatenate(rows[0][2]))
        self.stay = _Logit(self.C_state).fit(np.vstack(rows[1][0]), np.concatenate(rows[1][1]), np.concatenate(rows[1][2]))
        rest = sorted(set(t["sites"].site_id) - set(cal_sites))
        for _ in range(self.rounds if rest else 0):
            self._learn_from_unlabelled(t, o, rest, (X[ok], y[ok], z[ok], dw[ok]), (W, sw, si, sp))
        return self

    def _learn_from_unlabelled(self, t, o, rest, det, state):
        """One EM round: estimate presence at unlabelled sites from their own surveys, then refit on labelled and
        estimated rows together. Uses observations only; labels of these sites are never read."""
        X, y, z, dw = det
        W, sw, si, sp = state
        idx, P = self.paths(t, o, rest)
        p = presence(P)
        d = o[o.y.notna()].merge(pd.concat([idx.assign(wave=w, pz=p[:, k]) for k, w in enumerate(WAVES)]),
                                 on=["site_id", "species_id", "wave"])
        Xu, yu, pu = _survey_x(d), d.y.to_numpy(), d.pz.to_numpy()
        Xa, ya = np.vstack([X, Xu]), np.concatenate([y, yu])
        if self.soft_state:
            ui, us = idx.site_id.to_numpy(), idx.species_id.to_numpy()
            p0, soft = p[:, 0], {0: ([], [], []), 1: ([], [], [])}
            X0, X0u = _state_x(t, si, sp, 0, False), _state_x(t, ui, us, 0, False)
            for k in (1, 2, 3):
                Xk, Xku = _state_x(t, si, sp, k, True), _state_x(t, ui, us, k, True)
                for prev in (0, 1):
                    m = W[:, k - 1] == prev
                    soft[prev][0].append(Xk[m]); soft[prev][1].append(W[m, k]); soft[prev][2].append(sw[m])
                    for now in (0, 1):
                        w = P[:, (PATHS[:, k - 1] == prev) & (PATHS[:, k] == now)].sum(1)
                        soft[prev][0].append(Xku); soft[prev][1].append(np.full(len(w), now)); soft[prev][2].append(w)
        self.hit = _Logit(self.C_det).fit(Xa, ya, np.concatenate([dw * (z == 1), pu]) + 1e-9)
        self.fa = _Logit(self.C_det).fit(Xa, ya, np.concatenate([dw * (z == 0), 1 - pu]) + 1e-9)
        if self.soft_state:
            n = len(p0)
            self.init = _Logit(self.C_state).fit(np.vstack([X0, X0u, X0u]), np.concatenate([W[:, 0], np.ones(n), np.zeros(n)]),
                                                 np.concatenate([sw, p0, 1 - p0]))
            self.gain, self.stay = (_Logit(self.C_state).fit(np.vstack(soft[v][0]), np.concatenate(soft[v][1]),
                                                             np.concatenate(soft[v][2])) for v in (0, 1))

    @staticmethod
    def _score_x(s):
        ls = logit(np.clip(s, 0.005, 0.995))
        return np.column_stack([ls, ls ** 2])

    def survey_llr(self, o) -> np.ndarray:
        if o.empty:
            return np.zeros(0)
        X, y = _survey_x(o), o.y.to_numpy()
        p1, p0 = self.hit.p(X), self.fa.p(X)
        llr = np.where(y == 1, np.log(p1 / p0), np.log((1 - p1) / (1 - p0)))
        llr = np.where(np.isnan(y), 0.0, llr)
        if self.use_score:
            for (fw, flag), (m, prior) in self.score_lr.items():
                k = ((o.firmware == fw) & (o.y == flag) & o.score.notna()).to_numpy()
                if k.any():
                    llr[k] += logit(m.p(self._score_x(o.score.to_numpy()[k]))) - prior
        return llr

    def paths(self, t, o, sites) -> tuple[pd.DataFrame, np.ndarray]:
        """Posterior over the 16 presence histories for every site x species."""
        idx = pd.MultiIndex.from_product([sorted(sites), sorted(t["species"].species_id)], names=KEY)
        si, sp = (idx.get_level_values(i).to_numpy() for i in (0, 1))
        q = o[o.site_id.isin(set(sites))]
        llr = pd.Series(self.survey_llr(q) * self.temper).groupby(
            [q.site_id.to_numpy(), q.species_id.to_numpy(), q.wave.to_numpy()]).sum()
        E = llr.unstack().reindex(index=idx, columns=WAVES).fillna(0.0).to_numpy()
        p0 = np.clip(self.init.p(_state_x(t, si, sp, 0, False)), EPS, 1 - EPS)
        L = np.where(PATHS[:, 0] == 1, np.log(p0)[:, None], np.log(1 - p0)[:, None]) + E @ PATHS.T
        for k in (1, 2, 3):
            Xk = _state_x(t, si, sp, k, True)
            up = np.where(PATHS[:, k - 1] == 1, self.stay.p(Xk)[:, None], self.gain.p(Xk)[:, None])
            L += np.log(np.clip(np.where(PATHS[:, k] == 1, up, 1 - up), EPS, 1))
        P = np.exp(L - L.max(1, keepdims=True))
        return idx.to_frame(index=False), P / P.sum(1, keepdims=True)


def presence(P):
    return P @ PATHS


def loss_prob(P):
    """Present in W0, absent in W3."""
    return P[:, (PATHS[:, 0] == 1) & (PATHS[:, 3] == 0)].sum(1)


def gain_prob(P):
    return P[:, (PATHS[:, 0] == 0) & (PATHS[:, 3] == 1)].sum(1)


def entropy(p):
    p = np.clip(p, 1e-12, 1 - 1e-12)
    return -(p * np.log2(p) + (1 - p) * np.log2(1 - p))


def visit_information(P):
    """Bits a perfect visit today (reveals W3 presence) is expected to give about whether a loss happened."""
    p3 = presence(P)[:, 3]
    pl = loss_prob(P)
    return np.maximum(entropy(pl) - (1 - p3) * entropy(pl / np.clip(1 - p3, 1e-12, 1)), 0)


# ---------------------------------------------------------------- site choice
def select_sites(c: pd.DataFrame, budget: int = 30, min_per_region: int = 2) -> list[str]:
    """Exact optimum of sum(value) with sum(cost) <= budget and >= min_per_region sites per region."""
    regions = sorted(c.region.unique())
    state: dict[tuple, tuple[float, tuple]] = {(0, (0,) * len(regions)): (0.0, ())}
    for r in c.sort_values("site_id").itertuples():
        i, new = regions.index(r.region), dict(state)
        for (cost, cnt), (val, ids) in state.items():
            k = cost + int(r.audit_cost)
            if k > budget:
                continue
            key = (k, cnt[:i] + (min(cnt[i] + 1, min_per_region),) + cnt[i + 1:])
            cand = (val + r.value, ids + (r.site_id,))
            if key not in new or cand[0] > new[key][0] + 1e-12:
                new[key] = cand
        state = new
    ok = [v for (_, cnt), v in state.items() if min(cnt) >= min_per_region]
    if not ok:
        raise ValueError("no feasible selection")
    return list(max(ok, key=lambda v: v[0])[1])
