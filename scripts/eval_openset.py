"""Phase 1-2 evaluation on Perch embeddings.

  uv run python scripts/eval_openset.py --emb outputs/perch/perch_train.parquet [--noise outputs/perch/perch_esc50.parquet]

1. Pool windows -> one vector per recording; labels from catalog.
2. Hold out 20% of species as "unknown"; split by recordist group (no leakage).
3. Train heads on known species; report known top-1 / top-5.
4. Open-set: AUROC of each OOD score at separating held-out species (and ESC-50 noise) from known.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupShuffleSplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from canopy import heads  # noqa: E402
from canopy.config import DATA, OUT  # noqa: E402


def fpr_at_95(id_scores, ood_scores):
    thr = np.percentile(id_scores, 95)            # 95% of known kept as known
    return float((ood_scores <= thr).mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--emb", required=True)
    ap.add_argument("--noise")
    ap.add_argument("--holdout", type=float, default=0.2)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    cat = pd.read_parquet(DATA / "catalog.parquet", columns=["obs_id", "label", "group"]).set_index("obs_id")
    wdf, wemb = heads.load_windows(a.emb)
    ids, X = heads.pool_by_obs(wdf, wemb)
    meta = cat.reindex(ids)
    keep = meta["label"].notna().values
    X, meta = X[keep], meta[keep]
    y = meta["label"].values
    print(f"{len(X)} recordings, {len(set(y))} species, dim {X.shape[1]}")

    rng = np.random.default_rng(a.seed)
    species = np.array(sorted(set(y)))
    unknown = set(rng.choice(species, int(len(species) * a.holdout), replace=False))
    is_unk = np.isin(y, list(unknown))

    gss = GroupShuffleSplit(1, test_size=0.25, random_state=a.seed)
    tr, te = next(gss.split(X[~is_unk], y[~is_unk], meta["group"].values[~is_unk]))
    Xk, yk = X[~is_unk], y[~is_unk]
    Xtr, ytr, Xte, yte = Xk[tr], yk[tr], Xk[te], yk[te]
    Xunk = X[is_unk]

    lr = heads.LogitAdjustedLR(C=2.0).fit(Xtr, ytr)
    proto = heads.PrototypeHead().fit(Xtr, ytr)
    p = lr.predict_proba(Xte)
    top5 = lr.classes_[np.argsort(-p, 1)[:, :5]]
    res = {
        "known_species": int(len(species) - len(unknown)), "heldout_species": len(unknown),
        "lr_top1": float((top5[:, 0] == yte).mean()),
        "lr_top5": float((top5 == yte[:, None]).any(1).mean()),
        "proto_top1": float((proto.classes_[proto.scores(Xte).argmax(1)] == yte).mean()),
    }

    knn = heads.KnnOOD(k=10).fit(Xtr)
    rmd = heads.RelMahalanobisOOD().fit(Xtr, ytr)

    def ood(Q):
        return {"knn": knn.score(Q), "rel_maha": rmd.score(Q),
                "energy": heads.energy(lr.logits(Q)), "msp": -lr.predict_proba(Q).max(1),
                "proto": -proto.scores(Q).max(1)}

    s_id, s_unk = ood(Xte), ood(Xunk)
    base = {k: v for k, v in s_id.items() if k in ("knn", "rel_maha", "energy")}
    s_id["ensemble"] = heads.combine(base, base)
    s_unk["ensemble"] = heads.combine({k: s_unk[k] for k in base}, base)
    sets = {"heldout_species": s_unk}
    if a.noise:
        ndf, nemb = heads.load_windows(a.noise)
        _, Xn = heads.pool_by_obs(ndf, nemb)
        s_noise = ood(Xn)
        s_noise["ensemble"] = heads.combine({k: s_noise[k] for k in base}, base)
        sets["esc50_noise"] = s_noise
    for name, s_o in sets.items():
        for k in s_id:
            y_true = np.r_[np.zeros(len(s_id[k])), np.ones(len(s_o[k]))]
            res[f"{name}/{k}/auroc"] = round(float(roc_auc_score(y_true, np.r_[s_id[k], s_o[k]])), 4)
            res[f"{name}/{k}/fpr95"] = round(fpr_at_95(s_id[k], s_o[k]), 4)

    OUT.mkdir(exist_ok=True)
    (OUT / "eval_openset.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
