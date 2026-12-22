"""Bonus mission, The Ghost Population: true presence, real losses, and which sites to visit.

  uv run python scripts/run_ghost.py [--data data/ps2] [--boot 100]     (offline, CPU, under a minute)

Writes submission/ghost/*.csv + summary.json and web/public/data/ghost.json.
BLIND sites never supply labels. CAL sites are reported out of fold (predicted by a model that never saw them).
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from canopy.ghost import (HAB, KEY, PATHS, WAVES, GhostModel, entropy, gain_prob, load_clean, loss_prob,  # noqa: E402
                          observations, presence, select_sites, visit_information)

NAIVE_MIN = 2  # detections in a wave before the uncorrected record counts as "present" (best naive cut-off on CAL)


def kfold_oof(t, o, cal, seed=0):
    idx, P = [], []
    for a, b in StratifiedKFold(5, shuffle=True, random_state=seed).split(cal, cal.region):
        m = GhostModel().fit(t, o, cal.site_id.to_numpy()[a])
        i, p = m.paths(t, o, cal.site_id.to_numpy()[b])
        idx.append(i); P.append(p)
    idx = pd.concat(idx, ignore_index=True)
    order = idx.sort_values(KEY).index
    return idx.loc[order].reset_index(drop=True), np.vstack(P)[order]


def scores(P, W, raw=None):
    p, l = presence(P), loss_prob(P)
    tl = (W[:, 0] == 1) & (W[:, 3] == 0)
    out = dict(presence_auroc=roc_auc_score(W.ravel(), p.ravel()), presence_accuracy=((p > .5) == W).mean(),
               presence_brier=brier_score_loss(W.ravel(), p.ravel()), presence_logloss=log_loss(W.ravel(), p.ravel()),
               loss_auroc=roc_auc_score(tl, l), loss_average_precision=average_precision_score(tl, l),
               loss_precision=tl[l >= .5].mean(), loss_recall=(l >= .5)[tl].mean(),
               loss_called=int((l >= .5).sum()), true_losses=int(tl.sum()))
    if raw is not None:
        nl = raw[:, 0] & ~raw[:, 3]
        out.update(naive_accuracy=(raw == W).mean(), naive_loss_precision=tl[nl].mean(), naive_loss_recall=nl[tl].mean(),
                   naive_losses_called=int(nl.sum()))
    return {k: round(float(v), 4) if not isinstance(v, int) else v for k, v in out.items()}


def one_boot(seed, t, o, cal_ids, region_of):
    rng = np.random.default_rng(seed)
    pick = np.concatenate([rng.choice(cal_ids[region_of == r], (region_of == r).sum()) for r in np.unique(region_of)])
    ids, n = np.unique(pick, return_counts=True)
    m = GhostModel().fit(t, o, cal_ids, dict(zip(ids, n.astype(float))))
    _, P = m.paths(t, o, t["sites"].site_id)
    # Draw one full history per site x species, so regional ranges carry state and parameter uncertainty.
    draw = PATHS[(P.cumsum(1) > rng.random((len(P), 1))).argmax(1)]
    return presence(P), loss_prob(P), visit_information(P), draw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data/ps2"))
    ap.add_argument("--out", default=str(ROOT / "submission/ghost"))
    ap.add_argument("--boot", type=int, default=100)
    ap.add_argument("--budget", type=int, default=30)
    a = ap.parse_args()
    warnings.filterwarnings("ignore", category=FutureWarning)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)

    t, log = load_clean(a.data)
    o = observations(t)
    sites, sp = t["sites"].set_index("site_id"), t["species"].set_index("species_id")
    cal = t["sites"][t["sites"].split == "CAL"].reset_index(drop=True)
    truth = t["reference"].pivot(index=KEY, columns="wave", values="occupied")[WAVES]

    # Final predictions: full CAL model for BLIND, out-of-fold for CAL.
    full = GhostModel().fit(t, o, cal.site_id)
    idx, P = full.paths(t, o, t["sites"].site_id)
    raw_n = o.groupby([*KEY, "wave"]).y.sum().unstack().reindex(pd.MultiIndex.from_frame(idx))[WAVES].fillna(0).to_numpy()
    raw = raw_n >= NAIVE_MIN
    oi, OP = kfold_oof(t, o, cal)
    is_cal = idx.site_id.isin(cal.site_id).to_numpy()
    assert (idx[is_cal].reset_index(drop=True) == oi).all().all()
    P[is_cal] = OP
    W = truth.loc[pd.MultiIndex.from_frame(oi)].to_numpy()

    # Validation
    reg_cal = sites.region.loc[oi.site_id].to_numpy()
    val = scores(OP, W, raw[is_cal])
    reps = [scores(kfold_oof(t, o, cal, s)[1], W) for s in range(1, 4)]
    val["repeat_folds"] = {k: [min(r[k] for r in [val, *reps]), max(r[k] for r in [val, *reps])]
                           for k in ("presence_auroc", "loss_auroc", "loss_precision", "loss_recall")}
    val["by_region"] = {r: scores(OP[reg_cal == r], W[reg_cal == r], raw[is_cal][reg_cal == r]) for r in np.unique(reg_cal)}
    loro = {}
    for r in np.unique(cal.region):
        m = GhostModel().fit(t, o, cal.site_id[cal.region != r])
        i, p = m.paths(t, o, cal.site_id[cal.region == r])
        s = scores(p, truth.loc[pd.MultiIndex.from_frame(i)].to_numpy())
        loro[r] = {k: s[k] for k in ("presence_auroc", "loss_auroc")}
    val["leave_region_out"] = loro
    pp = presence(OP).ravel()
    bins = np.minimum((pp * 10).astype(int), 9)
    val["calibration"] = [dict(predicted=round(float(pp[bins == b].mean()), 3), actual=round(float(W.ravel()[bins == b].mean()), 3),
                               n=int((bins == b).sum())) for b in range(10) if (bins == b).any()]
    val["ece"] = round(sum(c["n"] * abs(c["predicted"] - c["actual"]) for c in val["calibration"]) / len(pp), 4)

    # Uncertainty
    cal_ids, region_of = cal.site_id.to_numpy(), cal.region.to_numpy()
    B = Parallel(n_jobs=4)(delayed(one_boot)(s, t, o, cal_ids, region_of) for s in range(a.boot))
    bp, bl, bv, bd = (np.stack([b[k] for b in B]) for k in range(4))
    q = lambda x: np.quantile(x, [.05, .95], axis=0)

    pres, pl, pg = presence(P), loss_prob(P), gain_prob(P)
    d = idx.copy()
    d["split"] = sites.split.loc[d.site_id].to_numpy()
    d["region"] = sites.region.loc[d.site_id].to_numpy()
    d["guild"] = sp.guild.loc[d.species_id].to_numpy()
    d["conservation_weight"] = sp.conservation_weight.loc[d.species_id].astype(int).to_numpy()
    lo, hi = q(bp); llo, lhi = q(bl)
    # The full model refits on BLIND only; for CAL the range is centred on in-sample refits, so widen it to cover the estimate.
    lo, hi, llo, lhi = np.minimum(lo, pres), np.maximum(hi, pres), np.minimum(llo, pl), np.maximum(lhi, pl)
    for k, w in enumerate(WAVES):
        d[f"p_{w}"], d[f"raw_detections_{w}"] = pres[:, k], raw_n[:, k].astype(int)
    d["p_loss"], d["p_loss_low"], d["p_loss_high"], d["p_gain"] = pl, llo, lhi, pg
    d["p_lost_since_any_wave"] = P[:, (PATHS[:, :3].max(1) == 1) & (PATHS[:, 3] == 0)].sum(1)
    drop = np.stack([P[:, (PATHS[:, 0] == 1) & (PATHS[:, 3] == 0) & (PATHS[:, 1:k].min(1, initial=1) == 1) & (PATHS[:, k] == 0)].sum(1)
                     for k in (1, 2, 3)], 1)
    d["likely_loss_wave"] = np.where(pl >= .5, np.array(WAVES[1:])[drop.argmax(1)], "")
    rl, rg = raw[:, 0] & ~raw[:, 3], ~raw[:, 0] & raw[:, 3]
    d["raw_trend"] = np.select([rl, rg], ["loss", "gain"], "no change")
    d["verdict"] = np.select(
        [pl >= .8, pl >= .5, pg >= .5, rl & (pl < .2), rg & (pg < .2), pl >= .2],
        ["Confirmed loss", "Probable loss", "Real gain", "Ghost loss", "False gain", "Unresolved"], "No change")
    d["bits_from_visit"] = visit_information(P)
    d["value"] = d.bits_from_visit * d.conservation_weight

    # What verdicts are worth, checked on CAL
    tl, tg = (W[:, 0] == 1) & (W[:, 3] == 0), (W[:, 0] == 0) & (W[:, 3] == 1)
    vc = d.verdict[is_cal].to_numpy()
    val["verdicts"] = {}
    for v, right, claim in (("Confirmed loss", tl, "really lost"), ("Probable loss", tl, "really lost"),
                            ("Ghost loss", ~tl, "not a loss"), ("False gain", ~tg, "not a gain"), ("Real gain", tg, "really gained")):
        k = vc == v
        val["verdicts"][v] = dict(n=int(k.sum()), correct=int(right[k].sum()), claim=claim)

    # Region x wave occupancy: raw record, corrected, truth on CAL
    region_rows = []
    for split in ("BLIND", "CAL"):
        for r in sorted(sites.region.unique()):
            k = ((d.split == split) & (d.region == r)).to_numpy()
            rng = q(bd[:, k].mean(1))
            row = dict(split=split, region=r, raw=raw[k].mean(0).tolist(), corrected=pres[k].mean(0).tolist(),
                       low=np.minimum(rng[0], pres[k].mean(0)).tolist(), high=np.maximum(rng[1], pres[k].mean(0)).tolist())
            if split == "CAL":
                row["truth"] = W[reg_cal == r].mean(0).tolist()
            region_rows.append(row)

    # Site value and selection. CAL truth is already known, so only BLIND sites are worth a visit.
    blind = sites[sites.split == "BLIND"].reset_index()
    vb = d[d.split == "BLIND"].groupby("site_id")
    cand = blind.merge(vb.value.sum().rename("value").reset_index()).merge(vb.p_loss.sum().rename("expected_losses").reset_index())
    chosen = select_sites(cand, a.budget)
    cand["selected"] = cand.site_id.isin(chosen)
    wt = d.conservation_weight.to_numpy()
    freq = np.zeros(len(cand))
    for v in bv:
        c = cand.assign(value=pd.Series(v * wt).groupby(d.site_id).sum().loc[cand.site_id].to_numpy())
        freq += cand.site_id.isin(select_sites(c, a.budget)).to_numpy()
    cand["selection_stability"] = freq / len(bv)
    top = d[d.split == "BLIND"].sort_values("value", ascending=False).groupby("site_id")
    cand["check_species"] = cand.site_id.map(top.species_id.apply(lambda s: " ".join(s.head(3))))

    def feasible_random(c, rng):
        while True:
            pick, left = [], a.budget
            for i in rng.permutation(len(c)):
                if c.audit_cost.iloc[i] <= left:
                    pick.append(i); left -= int(c.audit_cost.iloc[i])
            if c.iloc[pick].groupby("region").size().reindex(c.region.unique(), fill_value=0).min() >= 2:
                return pick
    rng = np.random.default_rng(0)
    rand = [cand.iloc[feasible_random(cand, rng)].value.sum() for _ in range(300)]
    plan = dict(budget=a.budget, spent=int(cand[cand.selected].audit_cost.sum()), sites=chosen,
                per_region=cand[cand.selected].groupby("region").size().to_dict(),
                value=round(float(cand[cand.selected].value.sum()), 3), value_all_blind=round(float(cand.value.sum()), 3),
                random_plan_value=round(float(np.mean(rand)), 3))

    # Dry run on CAL: visit the chosen sites, learn W3, and see how many loss calls the visit corrects.
    cc = cal.merge(d[d.split == "CAL"].groupby("site_id").value.sum().rename("value").reset_index())
    base_ll = -(tl * np.log(np.clip(pl[is_cal], 1e-6, 1)) + (1 - tl) * np.log(np.clip(1 - pl[is_cal], 1e-6, 1)))
    p3 = pres[is_cal][:, 3]
    after = np.where(W[:, 3] == 1, 0.0, pl[is_cal] / np.clip(1 - p3, 1e-9, 1))
    after_ll = -(tl * np.log(np.clip(after, 1e-6, 1)) + (1 - tl) * np.log(np.clip(1 - after, 1e-6, 1)))
    cut = pd.Series((base_ll - after_ll) * wt[is_cal]).groupby(oi.site_id).sum()
    ours = float(cut.loc[select_sites(cc, a.budget)].sum())
    rnd = [float(cut.loc[cc.site_id.iloc[feasible_random(cc, rng)]].sum()) for _ in range(300)]
    plan["cal_dry_run"] = dict(uncertainty_removed=round(ours, 2), random_mean=round(float(np.mean(rnd)), 2),
                               beats_random_share=round(float(np.mean(np.array(rnd) < ours)), 3))

    # Priorities: region x species on BLIND
    b = d[d.split == "BLIND"]
    pri = b.groupby(["region", "species_id", "guild", "conservation_weight"]).agg(
        occupied_W0=("p_W0", "sum"), occupied_W3=("p_W3", "sum"), expected_losses=("p_loss", "sum"),
        expected_gains=("p_gain", "sum"), confirmed_or_probable=("p_loss", lambda s: int((s >= .5).sum())),
        ghost_losses=("verdict", lambda s: int((s == "Ghost loss").sum())), value=("value", "sum")).reset_index()
    pri["priority"] = pri.expected_losses * pri.conservation_weight
    pri = pri.sort_values("priority", ascending=False)
    rp = pri.groupby("region").agg(expected_losses=("expected_losses", "sum"), weighted_losses=("priority", "sum"),
                                   unresolved_value=("value", "sum")).sort_values("weighted_losses", ascending=False).reset_index()

    # Coverage story
    sv = t["surveys"]
    cov = sv.groupby(["region", "wave", "modality"]).agg(minutes=("active_minutes", "mean"),
                                                         f2=("firmware", lambda s: (s == "F2").mean())).reset_index()
    dd = o.merge(t["reference"], on=["site_id", "species_id", "wave"])
    fa = dd[dd.occupied == 0].groupby("firmware").y.mean().round(4).to_dict()

    # Files
    long = pd.concat([d[["site_id", "species_id", "split"]].assign(
        wave=w, occupancy_probability=pres[:, k], low_90=lo[:, k], high_90=hi[:, k],
        uncertainty_bits=entropy(pres[:, k])) for k, w in enumerate(WAVES)])
    long = long[["site_id", "species_id", "wave", "split", "occupancy_probability", "low_90", "high_90", "uncertainty_bits"]]
    for name, df in dict(occupancy_probabilities=long.sort_values([*KEY, "wave"]), species_verdicts=d,
                         site_selection=cand[cand.selected].sort_values(["region", "site_id"]),
                         all_candidate_sites=cand.sort_values("value", ascending=False), region_species_priorities=pri).items():
        df.round(5).to_csv(out / f"{name}.csv", index=False)
    summary = dict(validation=val, cleaning=log, false_alarm_rate=fa, regions=region_rows, region_priorities=rp.round(3).to_dict("records"),
                   plan=plan, blind_verdicts=b.verdict.value_counts().to_dict(),
                   blind_raw_losses=int((b.raw_trend == "loss").sum()), blind_raw_gains=int((b.raw_trend == "gain").sum()),
                   usable_observations=len(o), bootstrap=a.boot)
    js = lambda x: json.dumps(x, indent=1, default=lambda v: v.item())
    (out / "summary.json").write_text(js(summary))

    keep = d[d.split == "BLIND"]
    hab = t["habitat"].set_index(["site_id", "wave"])
    mins = sv.groupby(["site_id", "wave", "modality"]).active_minutes.sum().unstack([1, 2])
    f2w3 = sv[(sv.wave == "W3") & (sv.firmware == "F2")].groupby("site_id").size()
    rows = []
    for i, r in keep.iterrows():
        rows.append(dict(site=r.site_id, species=r.species_id, guild=r.guild, region=r.region, weight=r.conservation_weight, verdict=r.verdict,
                         raw=[int(x) for x in raw_n[i]], p=pres[i].round(3).tolist(), low=lo[i].round(3).tolist(), high=hi[i].round(3).tolist(),
                         loss=round(r.p_loss, 3), lossLow=round(r.p_loss_low, 3), lossHigh=round(r.p_loss_high, 3), wave=r.likely_loss_wave,
                         audio=[int(mins.loc[r.site_id, (w, "audio")]) for w in WAVES], camera=[int(mins.loc[r.site_id, (w, "camera")]) for w in WAVES],
                         f2=bool(f2w3.get(r.site_id, 0)),
                         canopy=[round(float(hab.loc[(r.site_id, w), "canopy_fraction"]), 2) for w in WAVES],
                         disturbance=[round(float(hab.loc[(r.site_id, w), "disturbance_index"]), 2) for w in WAVES]))
    web = dict(summary, coverage=cov.round(4).to_dict("records"), rows=rows, priorities=pri.round(3).to_dict("records"),
               sites=cand.round(4).to_dict("records"))
    dst = ROOT / "web/public/data/ghost.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(web, default=lambda v: v.item()))
    print(js({k: summary[k] for k in ("validation", "regions", "region_priorities", "plan", "blind_verdicts", "blind_raw_losses", "blind_raw_gains", "false_alarm_rate")}))


if __name__ == "__main__":
    main()
