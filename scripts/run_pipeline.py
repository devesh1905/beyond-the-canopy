"""End-to-end run: embeddings -> heads -> open-set -> calibration -> buckets -> clusters -> priority.

Writes the dashboard files in docs/DATA_CONTRACT.md (results / clusters / umap / trends parquet + metrics.json).

  uv run python scripts/run_pipeline.py --train outputs/perch/perch_train.parquet \
      --noise outputs/perch/perch_esc50.parquet --soundscape outputs/perch/perch_soundscape.parquet

Evaluation protocol (all numbers in metrics.json come from data the heads never saw):
  * 20% of species are held out completely -> they play "unknown species".
  * Known-species recordings are split by recordist group (no leakage) into train 60 / cal 20 / test 20.
  * ESC-50 non-animal clips are split in half: one half trains the noise detector, the other is tested.
  * Calibration (temperature), conformal sets and the OOD threshold are fitted on `cal` only.
The query set shown in the dashboard = test known + held-out species + held-out noise + soundscapes.
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import adjusted_rand_score, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from canopy import calibrate, cluster, ecology, fusion, heads  # noqa: E402
from canopy.config import DATA, OUT  # noqa: E402

RESULT_COLS = ["obs_id", "modality", "timestamp", "lat", "lon", "site_id", "media_path", "spectrogram_path",
               "bucket", "pred_label", "pred_common", "confidence", "conformal_set", "ood_score", "noise_score",
               "audio_label", "audio_conf", "image_label", "image_conf", "conflict", "geo_prior", "plausibility",
               "unusual_score", "cluster_id", "priority", "neighbors", "explanation"]


def log(*a):
    print("[pipeline]", *a, flush=True)


def pooled(path, seg: int | None = None):
    """Window rows -> one vector per obs_id (soundscapes: per `seg`-second segment)."""
    df, emb = heads.load_windows(path)
    if seg:
        df["obs_id"] = df["obs_id"] + "@" + (df["start_s"] // seg * seg).astype(int).astype(str)
    ids, X = heads.pool_by_obs(df, emb)
    nb = (df.groupby("obs_id", sort=False)["nonbio_score"].mean().reindex(ids).to_numpy(float)
          if "nonbio_score" in df else np.zeros(len(ids)))
    return np.array(ids, dtype=object), X, nb


def split3(groups, seed):
    """Group-aware 60/20/20 index split."""
    idx = np.arange(len(groups))
    a, b = next(GroupShuffleSplit(1, test_size=0.4, random_state=seed).split(idx, groups=groups))
    c, d = next(GroupShuffleSplit(1, test_size=0.5, random_state=seed).split(b, groups=groups[b]))
    return a, b[c], b[d]


def common_names(cat: pd.DataFrame) -> dict:
    out = {}
    for lab, ex in cat[["label", "extra"]].dropna().itertuples(index=False):
        if lab in out:
            continue
        try:
            e = ex if isinstance(ex, dict) else ast.literal_eval(ex)
            if e.get("common_name"):
                out[lab] = e["common_name"]
        except (ValueError, SyntaxError):
            pass
    return out


def auroc(neg, pos):
    y = np.r_[np.zeros(len(neg)), np.ones(len(pos))]
    return float(roc_auc_score(y, np.r_[neg, pos])) if len(neg) and len(pos) else float("nan")


def fpr95(neg, pos):
    """FPR@95%TPR: fraction of knowns flagged when 95% of unknowns are caught."""
    if not len(neg) or not len(pos):
        return float("nan")
    return float((np.asarray(neg) >= np.percentile(pos, 5)).mean())


def topk_neighbors(Q, R, ids, k=3, block=2048):
    Q, R = heads.l2n(Q), heads.l2n(R)
    out = []
    for s in range(0, len(Q), block):
        sims = Q[s:s + block] @ R.T
        top = np.argpartition(-sims, k, axis=1)[:, :k]
        order = np.take_along_axis(sims, top, 1).argsort(1)[:, ::-1]
        out += [list(ids[t[o]]) for t, o in zip(top, order)]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True, help="labelled embeddings parquet (obs_id, emb[, nonbio_score])")
    ap.add_argument("--noise", help="ESC-50 non-animal embeddings parquet")
    ap.add_argument("--soundscape", help="unlabelled soundscape embeddings parquet")
    ap.add_argument("--catalog", default=str(DATA / "catalog.parquet"))
    ap.add_argument("--checklist", default=str(DATA / "gbif" / "nilgiris_checklist.csv"))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--modality", default="audio")
    ap.add_argument("--min-per-class", type=int, default=5)
    ap.add_argument("--holdout", type=float, default=0.2)
    ap.add_argument("--extra", nargs="*", default=[], help="extra query sets name=path.parquet (e.g. stress tests)")
    ap.add_argument("--seg", type=int, default=30, help="soundscape segment length (s)")
    ap.add_argument("--alpha", type=float, default=0.1, help="conformal miscoverage (0.1 -> 90%% sets)")
    ap.add_argument("--max-umap", type=int, default=6000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(a.seed)

    cat = pd.read_parquet(a.catalog).drop_duplicates("obs_id").set_index("obs_id")
    names = common_names(cat.reset_index())
    eco = ecology.Ecology.load(checklist=a.checklist)
    # common names: catalog first, then species table, then GBIF vernaculars
    if not eco.facts.empty and "common_name" in eco.facts:
        for k, v in eco.facts["common_name"].dropna().items():
            names.setdefault(k, v)
    if Path(a.checklist).exists():
        ck = pd.read_csv(a.checklist, usecols=["label", "vernacular"]).dropna()
        for k, v in zip(ck["label"], ck["vernacular"]):
            names.setdefault(k, v)
    for k, v in {"Procyon lotor": "Raccoon", "Canis latrans": "Coyote", "Lynx rufus": "Bobcat",
                 "Puma concolor": "Mountain lion", "Felis catus": "Domestic cat", "Bos taurus": "Cattle",
                 "Canis lupus familiaris": "Dog", "Philander opossum": "Opossum", "Sus scrofa": "Wild boar"}.items():
        names.setdefault(k, v)
    log(f"ecology: {len(eco.facts)} species facts, {len(eco.gbif_prior)} GBIF priors, {len(eco.birdnet_max)} BirdNET priors")

    # ---------------------------------------------------------------- labelled data + species hold-out
    ids, X, nb = pooled(a.train)
    lab = cat["label"].reindex(ids).to_numpy(object)
    grp = cat["group"].reindex(ids).fillna(pd.Series(ids, index=ids)).to_numpy(object) if "group" in cat else ids
    ok = pd.notna(lab)
    vc = pd.Series(lab[ok]).value_counts()
    species = np.array(sorted(vc[vc >= a.min_per_class].index))
    held = set(rng.choice(species, max(1, int(round(a.holdout * len(species)))), replace=False))
    is_held = np.array([l in held for l in lab])
    is_known = np.array([pd.notna(l) and l in set(species) and l not in held for l in lab])
    log(f"{len(ids)} labelled obs, {len(species)} species ({len(held)} held out as unknown)")

    k_idx = np.flatnonzero(is_known)
    tr, ca, te = (k_idx[i] for i in split3(grp[k_idx], a.seed))
    head = heads.LogitAdjustedLR(C=1.0).fit(X[tr], lab[tr])
    classes = head.classes_
    cidx = {c: i for i, c in enumerate(classes)}
    ca = ca[np.isin(lab[ca], classes)]
    te = te[np.isin(lab[te], classes)]
    log(f"train {len(tr)} / cal {len(ca)} / test {len(te)} known obs, {len(classes)} classes in head")

    # ---------------------------------------------------------------- calibration + conformal (cal split)
    ts = calibrate.TemperatureScaler().fit(head.logits(X[ca]), [cidx[l] for l in lab[ca]])
    conf = calibrate.Conformal("lac").fit(ts.predict_proba(head.logits(X[ca])), [cidx[l] for l in lab[ca]], alpha=a.alpha)

    # ---------------------------------------------------------------- open-set scorers (fit on train)
    knn = heads.KnnOOD(10).fit(X[tr])
    pca = PCA(min(128, len(tr) - 1, X.shape[1]), random_state=a.seed).fit(heads.l2n(X[tr]))
    rm = heads.RelMahalanobisOOD().fit(pca.transform(heads.l2n(X[tr])), lab[tr])

    def ood_parts(Z):
        lg = head.logits(Z)
        return {"knn": knn.score(Z), "rmaha": rm.score(pca.transform(heads.l2n(Z))),
                "energy": heads.energy(lg / ts.T_)}

    ref = ood_parts(X[ca])

    def ood_z(Z):
        return heads.combine(ood_parts(Z), ref)

    # ---------------------------------------------------------------- noise detector (ESC-50 half A vs birds)
    noise_ids, Xn, nbn = (pooled(a.noise) if a.noise else (np.array([], object), np.zeros((0, X.shape[1])), np.zeros(0)))
    na, nb_ = (np.array([], int),) * 2
    noise_clf = None
    if len(Xn) >= 10:
        perm = rng.permutation(len(Xn))
        na, nb_ = perm[: len(perm) // 2], perm[len(perm) // 2:]
        bird = rng.choice(tr, min(len(tr), 4 * len(na)), replace=False)
        noise_clf = LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced").fit(
            heads.l2n(np.vstack([Xn[na], X[bird]])), np.r_[np.ones(len(na)), np.zeros(len(bird))])

    def noise_score(Z, nonbio):
        s = noise_clf.predict_proba(heads.l2n(Z))[:, 1] if noise_clf is not None else np.zeros(len(Z))
        return np.maximum(s, np.nan_to_num(nonbio))

    # ---------------------------------------------------------------- thresholds
    th = calibrate.Thresholds()
    tune = calibrate.tune_t_ood(ood_z(X[ca]), ood_z(X[is_held]) if is_held.any() else None, target_fpr=0.05)
    th.t_ood = tune["t_ood"]
    log(f"T={ts.T_:.2f}  conformal qhat={conf.qhat_global_:.3f}  t_ood={th.t_ood:.2f} ({tune})")

    # ---------------------------------------------------------------- query set
    parts = [("known_test", ids[te], X[te], nb[te], lab[te]),
             ("heldout_species", ids[is_held], X[is_held], nb[is_held], lab[is_held])]
    if len(nb_):
        parts.append(("heldout_noise", noise_ids[nb_], Xn[nb_], nbn[nb_], np.array(["__noise__"] * len(nb_), object)))
    if a.soundscape:
        s_ids, Xs, nbs = pooled(a.soundscape, seg=a.seg)
        parts.append(("soundscape", s_ids, Xs, nbs, np.array([None] * len(s_ids), object)))
    for spec in a.extra:
        nm, path = spec.split("=", 1)
        e_ids, Xe, nbe = pooled(path)
        parts.append((nm, e_ids, Xe, nbe, np.array([None] * len(e_ids), object)))
    qset = np.concatenate([[p[0]] * len(p[1]) for p in parts])
    q_ids = np.concatenate([p[1] for p in parts])
    Q = np.vstack([p[2] for p in parts]).astype(np.float32)
    q_nb = np.concatenate([p[3] for p in parts])
    q_true = np.concatenate([p[4] for p in parts])
    log("query set:", pd.Series(qset).value_counts().to_dict())

    P = ts.predict_proba(head.logits(Q))
    sets = conf.predict_sets(P)
    oz = ood_z(Q)
    ns = noise_score(Q, q_nb)
    bucket = calibrate.route(P, sets, oz, ns, th)
    top = P.argmax(1)
    pred = classes[top]
    pconf = P.max(1)

    # ---------------------------------------------------------------- ecology + neighbours
    p_geo = np.array([eco.geo_prior(l) for l in pred])
    sens = np.array([eco.is_sensitive(l) and b != "noise" for l, b in zip(pred, bucket)])
    unusual = fusion.unusual_score(pconf, p_geo) * (bucket == "known")
    neigh = topk_neighbors(Q, X[tr], ids[tr])

    # ---------------------------------------------------------------- cluster the unknowns
    cand = np.flatnonzero(bucket == "possibly_new")
    cl_id = np.full(len(Q), -1)
    clusters = pd.DataFrame(columns=["cluster_id", "n", "medoid_obs_id", "dbcv", "n_sites", "n_days",
                                     "artefact_flag", "umap_x", "umap_y", "top_guess", "summary"])
    disc = {}
    meta = cat.reindex(q_ids)
    if len(cand) >= 20:
        Zc = cluster.reduce(Q[cand], seed=a.seed)
        lc, _ = cluster.cluster(Zc, min_cluster_size=8)
        cl_id[cand] = lc
        members = pd.DataFrame({"obs_id": q_ids[cand], "site_id": meta["site_id"].to_numpy()[cand],
                                "timestamp": meta["timestamp"].to_numpy()[cand], "noise_score": ns[cand],
                                "pred_label": pred[cand]})
        clusters = cluster.cluster_table(Zc, lc, members)
        hm = qset[cand] == "heldout_species"
        disc = {"n_candidates": int(len(cand)), "n_clusters": int(lc.max() + 1),
                "frac_clustered": float((lc >= 0).mean()),
                "dbcv": cluster.dbcv(Zc, lc),
                "heldout_ari": float(adjusted_rand_score(q_true[cand][hm], lc[hm])) if hm.sum() > 1 else float("nan")}
        log("discovery:", disc)
    csize = pd.Series(cl_id[cl_id >= 0]).value_counts()
    size = np.array([csize.get(c, 0) if c >= 0 else 0 for c in cl_id])
    prio = fusion.priority(oz, unusual, np.zeros(len(Q), bool), size)

    # ---------------------------------------------------------------- 2-D map
    um = rng.choice(len(Q), min(len(Q), a.max_umap), replace=False)
    um = np.union1d(um, cand)
    xy = cluster.umap_2d(Q[um], seed=a.seed)
    if len(clusters):
        pos = {o: i for i, o in enumerate(q_ids[um])}
        for c in clusters["cluster_id"]:
            pts = [pos[o] for o in q_ids[cl_id == c] if o in pos]
            clusters.loc[clusters["cluster_id"] == c, ["umap_x", "umap_y"]] = xy[pts].mean(0)
    umap_df = pd.DataFrame({"obs_id": q_ids[um], "x": xy[:, 0], "y": xy[:, 1], "bucket": bucket[um],
                            "cluster_id": cl_id[um], "pred_label": pred[um]})

    # ---------------------------------------------------------------- results.parquet
    def explain(i):
        nm = names.get(pred[i], pred[i])
        b = bucket[i]
        if b == "noise":
            return f"Rejected as non-animal sound (noise score {ns[i]:.2f})."
        k = len(sets[i])
        set_txt = ("No trained species is plausible at 90% confidence." if k == 0 else
                   "It is the only species plausible at 90% confidence." if k == 1 else
                   f"{k} species are plausible at 90% confidence.")
        txt = (f"Closest known species: {nm} ({pconf[i]:.0%} calibrated). {set_txt} "
               f"Unfamiliarity z = {oz[i]:.1f} (threshold {th.t_ood:.1f}).")
        if b == "possibly_new":
            txt += " Unlike any trained species" + (f"; part of unknown cluster {cl_id[i]} ({size[i]} obs)." if cl_id[i] >= 0 else ".")
        if p_geo[i] < 0.1:
            txt += f" Ecologically unusual here (geo prior {p_geo[i]:.2f})."
        ctx = eco.context(pred[i])
        if ctx:
            txt += f" {nm}: {ctx}."
        if sens[i]:
            txt += " Location blurred (sensitive species)."
        return txt

    lab_arr = lambda v: v if v is not None else None  # noqa: E731
    res = pd.DataFrame({
        "obs_id": q_ids, "modality": a.modality,
        "timestamp": meta["timestamp"].to_numpy(), "lat": meta["lat"].to_numpy(), "lon": meta["lon"].to_numpy(),
        "site_id": meta["site_id"].to_numpy(), "media_path": None, "spectrogram_path": None,
        "bucket": bucket, "pred_label": np.where(bucket == "noise", None, pred),
        "pred_common": [None if b == "noise" else (names.get(p) or p) for b, p in zip(bucket, pred)],
        "confidence": pconf.round(4), "conformal_set": [list(classes[s]) for s in sets],
        "ood_score": oz.round(3), "noise_score": ns.round(3),
        "audio_label": pred if a.modality == "audio" else None, "audio_conf": pconf if a.modality == "audio" else None,
        "image_label": pred if a.modality == "image" else None, "image_conf": pconf if a.modality == "image" else None,
        "conflict": False, "geo_prior": p_geo.round(3), "plausibility": [fusion.plausibility(g) for g in p_geo],
        "unusual_score": unusual.round(3), "cluster_id": cl_id, "priority": prio.round(4),
        "neighbors": neigh, "explanation": [explain(i) for i in range(len(Q))],
    })[RESULT_COLS]
    res["lat"], res["lon"] = ecology.mask_coords(res["lat"], res["lon"], sens)
    res["eval_set"] = qset          # extra column: which evaluation group the row came from
    res["true_label"] = [lab_arr(t) for t in q_true]

    # ---------------------------------------------------------------- metrics
    m_te, m_held, m_noise = qset == "known_test", qset == "heldout_species", qset == "heldout_noise"
    y_te = np.array([cidx[l] for l in q_true[m_te]])
    top5 = np.argsort(-P[m_te], 1)[:, :5]
    metrics = {
        "modality": a.modality, "n_classes": int(len(classes)), "n_heldout_species": len(held),
        "known_top1": float((top[m_te] == y_te).mean()),
        "known_top5": float((top5 == y_te[:, None]).any(1).mean()),
        "conformal_target": 1 - a.alpha,
        "conformal_coverage": calibrate.coverage([sets[i] for i in np.flatnonzero(m_te)], y_te),
        "conformal_mean_set_size": float(np.mean([len(sets[i]) for i in np.flatnonzero(m_te)])),
        "temperature": ts.T_, "thresholds": vars(th),
        "open_set_auroc": auroc(oz[m_te], oz[m_held]),
        "open_set_fpr95": fpr95(oz[m_te], oz[m_held]),
        "noise_auroc": auroc(ns[m_te], ns[m_noise]),
        "noise_fpr95": fpr95(ns[m_te], ns[m_noise]),
        "routing": {s: pd.Series(bucket[qset == s]).value_counts(normalize=True).round(3).to_dict()
                    for s in pd.unique(qset)},
        "discovery": disc, "dbcv": disc.get("dbcv"),
        "modality_accuracy": {f"{a.modality}_only": float((top[m_te] == y_te).mean())},
    }
    metrics["open_set_auroc_parts"] = {k: auroc(v[m_te], v[m_held]) for k, v in ood_parts(Q).items()}

    # ---------------------------------------------------------------- trends
    t = res.dropna(subset=["timestamp"])
    t = t[t["bucket"] != "noise"]
    trends = (t.assign(date=pd.to_datetime(t["timestamp"], errors="coerce").dt.date.astype(str), label=t["pred_label"])
               .groupby(["date", "site_id", "label"], dropna=False).size().rename("count").reset_index()
              if len(t) else pd.DataFrame(columns=["date", "site_id", "label", "count"]))

    res.to_parquet(out / "results.parquet", index=False)
    clusters.to_parquet(out / "clusters.parquet", index=False)
    umap_df.to_parquet(out / "umap.parquet", index=False)
    trends.to_parquet(out / "trends.parquet", index=False)
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, default=float))
    log("wrote", out)
    print(json.dumps({k: metrics[k] for k in ["known_top1", "known_top5", "conformal_coverage", "open_set_auroc",
                                              "open_set_fpr95", "noise_auroc", "dbcv", "routing"]}, indent=2, default=float))


if __name__ == "__main__":
    main()
