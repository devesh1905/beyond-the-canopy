"""Pack the audio model into one small numpy file that predict.py loads (no training data or scikit-learn needed).

  uv run python scripts/build_predictor.py --check     honest test: 20% of species and unseen recordists held out
  uv run python scripts/build_predictor.py             final fit on every species -> weights/audio_model.npz
"""
from __future__ import annotations

import argparse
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

from canopy import calibrate, heads  # noqa: E402
from canopy.audio_model import AudioModel  # noqa: E402
from run_pipeline import common_names, pooled, split3  # noqa: E402


def build(X, y, tr, ca, Xn, names, C, bank, rng) -> AudioModel:
    head = heads.LogitAdjustedLR(C=C).fit(X[tr], y[tr])
    classes = head.classes_
    ca = ca[np.isin(y[ca], classes)]
    yc = np.searchsorted(classes, y[ca])
    ts = calibrate.TemperatureScaler().fit(head.logits(X[ca]), yc)
    conf = calibrate.Conformal("lac").fit(ts.predict_proba(head.logits(X[ca])), yc, alpha=0.1)
    # neighbour bank: at most `bank` clips per species keeps the file small and rare species as visible as common ones
    keep = pd.Series(tr).groupby(y[tr]).apply(lambda s: s.sample(min(len(s), bank), random_state=0)).to_numpy()
    pca = PCA(128, random_state=0).fit(heads.l2n(X[tr]))
    rm = heads.RelMahalanobisOOD().fit(pca.transform(heads.l2n(X[tr])), y[tr])
    birds = rng.choice(tr, min(len(tr), 4 * len(Xn)), replace=False)
    noise = LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced").fit(
        heads.l2n(np.vstack([Xn, X[birds]])), np.r_[np.ones(len(Xn)), np.zeros(len(birds))])
    m = AudioModel(dict(
        classes=classes.astype(str), common=np.array([str(names.get(c, c)) for c in classes]),
        coef=head.m.coef_.astype(np.float32), intercept=(head.m.intercept_ - head.adj_).astype(np.float32),
        T=np.float64(ts.T_), qhat=np.float64(conf.qhat_global_),
        bank=heads.l2n(X[keep]).astype(np.float16),
        pca_mean=pca.mean_.astype(np.float32), pca=pca.components_.astype(np.float32),
        mu=rm.mu, P=rm.P, mu0=rm.mu0, P0=rm.P0,
        noise_coef=noise.coef_[0].astype(np.float32), noise_intercept=np.float64(noise.intercept_[0]),
        ref_mean=np.zeros(3), ref_std=np.ones(3), t_ood=np.float64(0)))
    parts = m.ood_parts(X[ca])
    m.w["ref_mean"], m.w["ref_std"] = parts.mean(1), parts.std(1)
    m.w["t_ood"] = np.float64(np.quantile(m.ood(X[ca]), 0.95))
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", default=str(ROOT / "outputs/perch_full/perch_train.parquet"))
    ap.add_argument("--noise", default=str(ROOT / "outputs/perch_full/perch_esc50.parquet"))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--C", type=float, default=1.0)
    ap.add_argument("--bank", type=int, default=60)
    ap.add_argument("--out", default=str(ROOT / "weights/audio_model.npz"))
    a = ap.parse_args()
    rng = np.random.default_rng(0)
    cat = pd.read_parquet(ROOT / "data/catalog.parquet").drop_duplicates("obs_id").set_index("obs_id")
    names = common_names(cat.reset_index())
    ids, X, _ = pooled(a.train)
    y = cat["label"].reindex(ids).to_numpy(object)
    g = cat["group"].reindex(ids).fillna(pd.Series(ids, index=ids)).to_numpy(object)
    vc = pd.Series(y).value_counts()
    species = np.array(sorted(vc[vc >= 5].index))
    held = set(rng.choice(species, round(0.2 * len(species)), replace=False)) if a.check else set()
    k = np.flatnonzero([s in set(species) - held for s in y])
    Xn = pooled(a.noise)[1]
    perm = rng.permutation(len(Xn))
    if not a.check:
        tr, ca, te = (k[i] for i in split3(g[k], 0))
        m = build(X, y, np.r_[tr, te], ca, Xn, names, a.C, a.bank, rng)
        Path(a.out).parent.mkdir(exist_ok=True)
        np.savez_compressed(a.out, **m.w)
        print(f"{len(m.w['classes'])} species, {Path(a.out).stat().st_size / 1e6:.0f} MB -> {a.out}")
        return
    tr, ca, te = (k[i] for i in split3(g[k], 0))
    half = len(Xn) // 2
    m = build(X, y, tr, ca, Xn[perm[:half]], names, a.C, a.bank, rng)
    te = te[np.isin(y[te], m.w["classes"])]
    h = np.flatnonzero([s in held for s in y])
    rt, rh, rn = (m.predict(Z) for Z in (X[te], X[h], Xn[perm[half:]]))
    top5 = np.mean([t in s for t, s in zip(y[te], m.w["classes"][np.argsort(-rt["probs"], 1)[:, :5]])])
    lab = np.r_[np.zeros(len(te)), np.ones(len(h))]
    share = lambda r, *b: float(np.isin(r["bucket"], b).mean())
    print(f"C={a.C} bank={a.bank}: top1 {(rt['label'] == y[te]).mean():.4f} top5 {top5:.4f} "
          f"coverage {np.mean([t in s for t, s in zip(y[te], rt['set'])]):.3f} "
          f"open-set AUROC {roc_auc_score(lab, np.r_[rt['unfamiliarity'], rh['unfamiliarity']]):.4f} | "
          f"noise rejected {share(rn, 'noise'):.3f} | unknown species not called known {1 - share(rh, 'known'):.3f} | "
          f"known test called known {share(rt, 'known'):.3f}")


if __name__ == "__main__":
    main()
