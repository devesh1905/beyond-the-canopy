"""Build the sound model predict.py loads: weights/audio_model.npz (numpy only, no training data needed to use it).

  python scripts/build_predictor.py --check     honest tests: hidden species and unseen recordists on clean clips,
                                                unseen recording days on real forest sound
  python scripts/build_predictor.py             final fit on every species

Needs scripts/forest_data.py to have run once (forest recordings, and Perch's own scores for the local clean clips).
"""
from __future__ import annotations

import argparse
import glob
import os
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
warnings.filterwarnings("ignore", category=FutureWarning)

from sklearn.decomposition import PCA  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402
from sklearn.model_selection import GroupKFold  # noqa: E402

from canopy import calibrate, heads  # noqa: E402
from canopy.audio_model import AudioModel, event_features, softmax  # noqa: E402
from run_pipeline import common_names, pooled, split3  # noqa: E402

FOREST = Path(os.environ.get("CANOPY_FOREST", Path.home() / ".cache/canopy/wghats"))
FOREST_WEIGHT, BLEND, EVENT_MIN = 0.3, 0.3, 0.4
# our (2021 checklist) name -> the name Perch uses
RENAMED = {
    "Accipiter badius": "Tachyspiza badia", "Accipiter trivirgatus": "Lophospiza trivirgata",
    "Bubo nipalensis": "Ketupa nipalensis", "Bubulcus ibis": "Ardea ibis",
    "Charadrius alexandrinus": "Anarhynchus alexandrinus", "Charadrius dubius": "Thinornis dubius",
    "Egretta intermedia": "Ardea intermedia", "Garrulax delesserti": "Pterorhinus delesserti",
    "Ictinaetus malayensis": "Ictinaetus malaiensis", "Iduna aedon": "Arundinax aedon",
    "Mirafra affinis": "Plocealauda affinis", "Muscicapa ruficauda": "Ficedula ruficauda",
    "Myiomela albiventris": "Sholicola albiventris", "Parus aplonotus": "Machlolophus aplonotus",
    "Porphyrio porphyrio poliocephalus": "Porphyrio poliocephalus", "Rhopocichla atriceps": "Dumetia atriceps",
    "Saxicoloides fulicatus": "Copsychus fulicatus", "Trochalopteron fairbanki": "Montecincla fairbanki",
    "Turdoides affinis": "Argya affinis", "Turdoides striata": "Argya striata", "Turdoides subrufa": "Argya subrufa"}


def perch_columns(classes, names):
    """Perch's column for each of our species, and the columns of every species that is not on our list."""
    at = {b: i for i, b in enumerate(names)}
    idx = np.array([at.get(RENAMED.get(c, c), at.get(c, -1)) for c in classes])
    assert (idx >= 0).all(), classes[idx < 0]
    species = np.array([" " in b for b in names])
    species[idx] = False
    return idx, np.flatnonzero(species)


def forest(classes):
    """5 s windows of annotated forest recordings: embeddings, Perch scores, species present, bird present, day, file."""
    a = pd.read_csv(FOREST / "annotation.csv")
    code = pd.read_csv(FOREST / "species.csv").set_index("Species eBird Code")["Scientific Name"]
    old = {v: k for k, v in RENAMED.items()}
    at = {c: i for i, c in enumerate(classes)}
    X, Z, Y, B, F = [], [], [], [], []
    for q in sorted((FOREST / "emb").glob("*.npy")):
        lab = FOREST / "lab" / q.name
        if not lab.exists():
            continue
        x = np.load(q)
        y, bird = np.zeros((len(x), len(classes)), bool), np.zeros(len(x), bool)
        for s, e, c in a.loc[a.Filename == q.stem, ["Start Time (s)", "End Time (s)", "Species eBird Code"]].values:
            for i in range(int(s // 5), min(int(e // 5) + 1, len(x))):
                if min(e, 5 * i + 5) - max(s, 5 * i) < min(0.3, (e - s) / 2):
                    continue  # only a sliver of the call falls in this window
                bird[i] = True
                name = code.get(c)
                k = at.get(old.get(name, name), at.get(name))
                if k is not None:
                    y[i, k] = True
        X.append(x), Z.append(np.load(lab)), Y.append(y), B.append(bird), F.append([q.stem] * len(x))
    F = np.concatenate(F)
    return (np.concatenate(X), np.concatenate(Z), np.concatenate(Y), np.concatenate(B),
            np.array([f.split("_")[3] for f in F]), F)


def clean_scores() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Perch outputs averaged per clip for the clean clips we have as audio."""
    ids, E, Z = [], [], []
    for q in sorted((FOREST / "clean").glob("*.npz")):
        d = np.load(q)
        for i in np.unique(d["ids"]):
            m = d["ids"] == i
            ids.append(i), E.append(d["E"][m].mean(0)), Z.append(d["Z"][m].astype(np.float32).mean(0))
    return np.array(ids, dtype=object), np.stack(E), np.stack(Z)


def fit_head(X, y, classes, Xf=None, Yf=None):
    """Softmax regression on clean clips plus forest windows (one weighted row per species heard), prior removed."""
    yi = np.searchsorted(classes, y)
    prior = np.log(np.bincount(yi, minlength=len(classes)) / len(yi))
    A, t, s = heads.l2n(X), yi, np.ones(len(yi))
    if Xf is not None:
        r, k = np.nonzero(Yf)
        A, t = np.vstack([A, heads.l2n(Xf)[r]]), np.r_[t, k]
        s = np.r_[s, FOREST_WEIGHT / Yf.sum(1)[r]]
    m = LogisticRegression(C=1.0, max_iter=400).fit(A.astype(np.float32), t, sample_weight=s)
    return m.coef_.astype(np.float32), (m.intercept_ - prior).astype(np.float32)


def build(X, y, tr, cal, Xn, common, names, bank, rng, Xf=None, Yf=None) -> AudioModel:
    """cal = (embedding, Perch scores, label) of clean clips by recordists that are not in tr."""
    classes = np.unique(y[tr]).astype(str)
    coef, intercept = fit_head(X[tr], y[tr].astype(str), classes, Xf, Yf)
    idx, out = perch_columns(classes, names)
    # neighbour bank: at most `bank` clips per species keeps the file small and rare species as visible as common ones
    keep = pd.Series(tr).groupby(y[tr]).apply(lambda s: s.sample(min(len(s), bank), random_state=0)).to_numpy()
    pca = PCA(128, random_state=0).fit(heads.l2n(X[tr]))
    rm = heads.RelMahalanobisOOD().fit(pca.transform(heads.l2n(X[tr])), y[tr])
    birds = rng.choice(tr, min(len(tr), 4 * len(Xn)), replace=False)
    noise = LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced").fit(
        heads.l2n(np.vstack([Xn, X[birds]])), np.r_[np.ones(len(Xn)), np.zeros(len(birds))])
    m = AudioModel(dict(
        classes=classes, common=np.array([str(common.get(c, c)) for c in classes]), coef=coef, intercept=intercept,
        blend=np.float64(BLEND), perch_idx=idx, perch_out=out, perch_names=np.array(names),
        bank=heads.l2n(X[keep]).astype(np.float16),
        pca_mean=pca.mean_.astype(np.float32), pca=pca.components_.astype(np.float32),
        mu=rm.mu, P=rm.P, mu0=rm.mu0, P0=rm.P0,
        noise_coef=noise.coef_[0].astype(np.float32), noise_intercept=np.float64(noise.intercept_[0]),
        event=np.r_[1.0, np.zeros(5)], event_min=np.float64(1)))
    Xc, Zc, yc = cal
    k = np.isin(yc.astype(str), classes)
    Xc, Zc, yi = Xc[k], Zc[k], np.searchsorted(classes, yc[k].astype(str))
    ts = calibrate.TemperatureScaler().fit(m.logits(Xc, Zc), yi)
    m.w["T"] = np.float64(ts.T_)
    m.w["qhat"] = np.float64(calibrate.Conformal("lac").fit(softmax(m.logits(Xc, Zc) / ts.T_), yi, alpha=0.1).qhat_global_)
    parts = m.ood_parts(Xc)
    m.w["ref_mean"], m.w["ref_std"] = parts.mean(1), parts.std(1)
    raw = m.ood_raw(Xc, Zc)
    m.w["ood_mean"], m.w["ood_std"] = raw.mean(1), raw.std(1)
    m.w["t_ood"] = np.float64(np.quantile(m.ood(Xc, Zc), 0.90))
    return m


def by_file(F):
    return [np.flatnonzero(F == f) for f in np.unique(F)]


def forest_folds(X, y, tr, classes, names, Fo):
    """Scores for every forest window from a head that never heard that recording day."""
    Xf, Zf, Yf, _, day, F = Fo
    idx, _ = perch_columns(classes, names)
    S = np.zeros((len(Xf), len(classes)), np.float32)
    for a, b in GroupKFold(5).split(Xf, groups=day):
        coef, inter = fit_head(X[tr], y[tr].astype(str), classes, Xf[a], Yf[a])
        S[b] = heads.l2n(Xf[b]) @ coef.T + inter + BLEND * Zf[b][:, idx].astype(np.float32)
    return S


def fit_events(m, S, Fo):
    """Turn scores into the chance a species is calling. S comes from heads that never heard that recording day.

    The cut-off is strict on purpose: forest recordings are full of faint calls, and a wrong name costs more trust than
    a missed one. Two common birds make up a third of the labels, so precision is counted per species per recording."""
    _, Zf, Yf, _, day, F = Fo
    idx, T = m.w["perch_idx"], float(m.w["T"])
    A, hit, r, c = [], [], [], []
    for i in by_file(F):
        f = event_features(S[i], Zf[i][:, idx], T)
        top = np.argsort(-f[:, :, 0], 1)[:, :5]
        a, b = np.repeat(np.arange(len(i)), 5), top.ravel()
        A.append(f[a, b]), hit.append(Yf[i][a, b]), r.append(i[a]), c.append(b)
    A, hit, r, c = (np.concatenate(v) for v in (A, hit, r, c))
    lr = lambda: LogisticRegression(C=0.1, max_iter=2000)
    P = np.zeros(len(A))
    for a, b in GroupKFold(5).split(A, groups=day[r]):
        P[b] = lr().fit(A[a], hit[a]).predict_proba(A[b])[:, 1]
    q = lr().fit(A, hit)
    m.w["event"], m.w["event_min"] = np.r_[q.coef_[0], q.intercept_[0]], np.float64(EVENT_MIN)
    said = set(zip(F[r[P >= EVENT_MIN]], c[P >= EVENT_MIN]))
    true = {(F[i], k) for i, k in zip(*np.nonzero(Yf))}
    on = P >= EVENT_MIN
    return (hit[on].mean(), hit[on].sum() / Yf.sum(), len(said & true) / max(len(said), 1), len(said & true) / len(true),
            len(said))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", default=str(ROOT / "outputs/perch_full/perch_train.parquet"))
    ap.add_argument("--noise", default=str(ROOT / "outputs/perch_full/perch_esc50.parquet"))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-forest", action="store_true", help="with --check: leave forest sound out of training")
    ap.add_argument("--bank", type=int, default=60)
    ap.add_argument("--out", default=str(ROOT / "weights/audio_model.npz"))
    a = ap.parse_args()
    rng = np.random.default_rng(0)
    cat = pd.read_parquet(ROOT / "data/catalog.parquet").drop_duplicates("obs_id").set_index("obs_id")
    common = common_names(cat.reset_index())
    names = [s.strip().strip('"') for s in (FOREST / "perch_labels.csv").read_text(encoding="utf-8").splitlines()][1:]
    ids, X, _ = pooled(a.train)
    y = cat["label"].reindex(ids).to_numpy(object)
    g = cat["group"].reindex(ids).fillna(pd.Series(ids, index=ids)).to_numpy(object)
    vc = pd.Series(y).value_counts()
    species = np.array(sorted(vc[vc >= 5].index))
    held = set(rng.choice(species, round(0.2 * len(species)), replace=False)) if a.check else set()
    k = np.flatnonzero([s in set(species) - held for s in y])
    Xn = pooled(a.noise)[1]
    nid = pooled(a.noise)[0]
    perm = rng.permutation(len(Xn))
    tr, ca, te = (k[i] for i in split3(g[k], 0))
    cid, cX, cZ = clean_scores()
    cy = cat["label"].reindex(cid).to_numpy(object)
    pick = lambda who: np.isin(cid.astype(str), np.asarray(who).astype(str))
    cal = lambda: tuple(v[pick(ids[ca])] for v in (cX, cZ, cy))
    if not a.check:
        full = np.r_[tr, te]
        classes = np.unique(y[full]).astype(str)
        Fo = forest(classes)
        m = build(X, y, full, cal(), Xn, common, names, a.bank, rng, Fo[0], Fo[2])
        ev = fit_events(m, forest_folds(X, y, full, classes, names, Fo), Fo)
        print("events on unseen forest days: %.2f of 5 s events right, %.2f of all labelled ones found; "
              "species per recording: %.2f right, %.2f found (%d named)" % ev)
        Path(a.out).parent.mkdir(exist_ok=True)
        np.savez_compressed(a.out, **m.w)
        print(f"{len(m.w['classes'])} species, {Path(a.out).stat().st_size / 1e6:.0f} MB -> {a.out}")
        return
    classes = np.unique(y[tr]).astype(str)
    Fo = forest(classes)
    m = build(X, y, tr, cal(), Xn[perm[:len(Xn) // 2]], common, names, a.bank, rng,
              *(() if a.no_forest else (Fo[0], Fo[2])))
    sets = dict(known=pick(ids[te]) & np.isin(cy.astype(str), classes), hidden=np.isin(cy.astype(str), list(held)),
                noise=pick(nid[perm[len(Xn) // 2:]]))
    r = {n: m.predict(cX[q], cZ[q]) for n, q in sets.items()}
    print({n: int(q.sum()) for n, q in sets.items()}, f"calibration clips {pick(ids[ca]).sum()}")
    yt = cy[sets["known"]].astype(str)
    top5 = np.mean([t in s for t, s in zip(yt, classes[np.argsort(-r["known"]["probs"], 1)[:, :5]])])
    share = lambda n, b: float((r[n]["bucket"] == b).mean())
    ood = np.r_[r["known"]["unfamiliarity"], r["hidden"]["unfamiliarity"]]
    lab = np.r_[np.zeros(len(yt)), np.ones(sets["hidden"].sum())]
    kn = r["known"]["bucket"] == "known"
    print(f"clean clips: top1 {(r['known']['label'] == yt).mean():.4f} top5 {top5:.4f} "
          f"coverage {np.mean([t in s for t, s in zip(yt, r['known']['set'])]):.3f} "
          f"open-set AUROC {roc_auc_score(lab, ood):.4f} | noise rejected {share('noise', 'noise'):.3f} | "
          f"hidden species: called known {share('hidden', 'known'):.3f}, possibly_new {share('hidden', 'possibly_new'):.3f}"
          f" | known called known {kn.mean():.3f}, of those right {(r['known']['label'] == yt)[kn].mean():.3f}")


if __name__ == "__main__":
    main()
