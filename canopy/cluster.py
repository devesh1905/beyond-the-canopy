"""Phase 3: cluster the unknowns. L2 -> PCA(50) -> UMAP(15d) -> HDBSCAN, scored with DBCV.

DBCV here is the full Moulavi et al. (2014) index (all-points core distance, mutual
reachability MST per cluster, density sparseness / separation), not a simplification.
Noise points (-1) are excluded from clusters but counted in N (as in the paper).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.sparse.csgraph import minimum_spanning_tree
from scipy.spatial.distance import cdist
from scipy.special import logsumexp


def _l2n(x):
    x = np.asarray(x, np.float32)
    return x / np.linalg.norm(x, axis=1, keepdims=True).clip(1e-12)


def reduce(X, n_pca: int = 50, n_components: int = 15, n_neighbors: int = 15, seed: int = 0):
    """L2-normalise -> PCA(50) -> UMAP(15d, min_dist=0, cosine). For clustering, not plotting."""
    import umap
    from sklearn.decomposition import PCA
    X = _l2n(X)
    k = min(n_pca, X.shape[0] - 1, X.shape[1])
    Xp = PCA(k, random_state=seed).fit_transform(X)
    return umap.UMAP(n_components=n_components, min_dist=0.0, metric="cosine",
                     n_neighbors=min(n_neighbors, len(X) - 1), random_state=seed).fit_transform(Xp)


def umap_2d(X, n_pca: int = 50, n_neighbors: int = 15, min_dist: float = 0.1, seed: int = 0):
    """2-D UMAP for plots only (never cluster on this)."""
    import umap
    from sklearn.decomposition import PCA
    X = _l2n(X)
    Xp = PCA(min(n_pca, X.shape[0] - 1, X.shape[1]), random_state=seed).fit_transform(X)
    return umap.UMAP(n_components=2, min_dist=min_dist, metric="cosine",
                     n_neighbors=min(n_neighbors, len(X) - 1), random_state=seed).fit_transform(Xp)


def cluster(Z, min_cluster_size: int = 8, min_samples: int | None = None, method: str = "eom"):
    """HDBSCAN (sklearn). Returns (labels, outlier_score).

    outlier_score = 1 - cluster membership probability, in [0, 1]; noise points (-1) get 1.
    (sklearn's HDBSCAN has no GLOSH outlier_scores_, so membership probability is used.)
    """
    from sklearn.cluster import HDBSCAN
    assert method in ("eom", "leaf")
    m = HDBSCAN(min_cluster_size=min_cluster_size, min_samples=min_samples,
                cluster_selection_method=method).fit(np.asarray(Z, float))
    return m.labels_, 1.0 - m.probabilities_


# ------------------------------------------------------------------ validity indices
def silhouette(Z, labels) -> float:
    """Silhouette over clustered points only (label -1 excluded). nan if < 2 clusters."""
    from sklearn.metrics import silhouette_score
    labels = np.asarray(labels)
    m = labels >= 0
    if len(set(labels[m])) < 2:
        return float("nan")
    return float(silhouette_score(np.asarray(Z)[m], labels[m]))


def _core_and_mst(D: np.ndarray, dim: int):
    """All-points core distances and MST (dense) of the mutual reachability graph of one cluster."""
    n = len(D)
    Dc = np.maximum(D, 1e-12)
    np.fill_diagonal(Dc, np.inf)       # exclude self: exp(-dim*log(inf)) = 0
    # core = ( mean_i (1/d_i)^dim )^(-1/dim), computed in log space
    lse = logsumexp(-dim * np.log(Dc), axis=1) - np.log(n - 1)
    core = np.exp(-lse / dim)
    mrd = np.maximum(D, np.maximum(core[:, None], core[None, :]))
    np.fill_diagonal(mrd, 0)
    mst = minimum_spanning_tree(mrd).tocoo()
    return core, mst


def dbcv_per_cluster(Z, labels, max_points: int = 4000, seed: int = 0) -> dict[int, float]:
    """Validity index in [-1, 1] for each cluster (cluster_id -> V_C). Clusters of < 3 points get nan."""
    Z, labels = np.asarray(Z, float), np.asarray(labels)
    if len(Z) > max_points:             # dense O(n^2): subsample for big inputs
        idx = np.random.default_rng(seed).choice(len(Z), max_points, replace=False)
        Z, labels = Z[idx], labels[idx]
    ids = [c for c in np.unique(labels) if c >= 0]
    dim = Z.shape[1]
    info = {}
    for c in ids:
        P = Z[labels == c]
        if len(P) < 3:
            continue
        D = cdist(P, P)
        core, mst = _core_and_mst(D, dim)
        deg = np.bincount(np.concatenate([mst.row, mst.col]), minlength=len(P))
        internal = deg > 1
        if not internal.any():
            internal[:] = True
        # density sparseness: largest MST edge between internal nodes
        em = internal[mst.row] & internal[mst.col]
        dsc = mst.data[em].max() if em.any() else mst.data.max()
        info[c] = (P, core, internal, dsc)
    out = {int(c): float("nan") for c in ids}
    for c, (P, core, internal, dsc) in info.items():
        dspc = np.inf
        for o, (Q, coreq, intq, _) in info.items():
            if o == c:
                continue
            d = cdist(P[internal], Q[intq])
            mrd = np.maximum(d, np.maximum(core[internal][:, None], coreq[intq][None, :]))
            dspc = min(dspc, mrd.min())
        if np.isinf(dspc):
            continue                    # single cluster: separation undefined
        out[int(c)] = float((dspc - dsc) / max(dspc, dsc, 1e-12))
    return out


def dbcv(Z, labels, max_points: int = 4000, seed: int = 0) -> float:
    """DBCV (Moulavi et al. 2014): sum_c |C|/N * V_C, N = all points incl. noise.

    Needs >= 2 clusters with >= 3 points; returns nan otherwise. Clusters with undefined V_C
    (tiny) contribute 0. Range [-1, 1], higher is better.
    """
    labels = np.asarray(labels)
    if len(Z) > max_points:
        idx = np.random.default_rng(seed).choice(len(Z), max_points, replace=False)
        Z, labels = np.asarray(Z)[idx], labels[idx]
    v = dbcv_per_cluster(Z, labels, max_points=len(Z))
    if sum(not np.isnan(x) for x in v.values()) < 2:
        return float("nan")
    n = len(labels)
    return float(sum((labels == c).sum() / n * (0.0 if np.isnan(x) else x) for c, x in v.items()))


# ------------------------------------------------------------------ artefact flags + table
def artefact_flags(df: pd.DataFrame, site_frac: float = 0.9, max_span_min: float = 10.0,
                   noise_thr: float = 0.5) -> pd.DataFrame:
    """Per-cluster check for recording artefacts (clusters of unknowns that are really one device/moment).

    df columns: cluster_id, site_id, timestamp (ISO or datetime), noise_score (any may be null).
    Flags a cluster when >= `site_frac` of members share one site_id (and the site is known),
    OR all members fall within `max_span_min` minutes (needs >= 2 timestamps), OR mean noise_score > noise_thr.
    Returns one row per cluster_id (-1 excluded): n, n_sites, n_days, top_site_frac, span_minutes,
    mean_noise, artefact_flag, reason.
    """
    d = df[df["cluster_id"] >= 0].copy()
    d["_ts"] = pd.to_datetime(d["timestamp"], errors="coerce", utc=True) if "timestamp" in d else pd.NaT
    rows = []
    for cid, g in d.groupby("cluster_id"):
        sites = g["site_id"].dropna() if "site_id" in g else pd.Series(dtype=object)
        top = float(sites.value_counts(normalize=True).iloc[0]) if len(sites) else float("nan")
        ts = g["_ts"].dropna()
        span = float((ts.max() - ts.min()).total_seconds() / 60) if len(ts) >= 2 else float("nan")
        mn = float(g["noise_score"].mean()) if "noise_score" in g and g["noise_score"].notna().any() else 0.0
        reasons = []
        if len(sites) and top >= site_frac:
            reasons.append("single_site")
        if not np.isnan(span) and span <= max_span_min:
            reasons.append("single_moment")
        if mn > noise_thr:
            reasons.append("noisy")
        rows.append(dict(cluster_id=int(cid), n=len(g), n_sites=int(sites.nunique()),
                         n_days=int(ts.dt.date.nunique()) if len(ts) else 0,
                         top_site_frac=top, span_minutes=span, mean_noise=mn,
                         artefact_flag=bool(reasons), reason=",".join(reasons)))
    cols = ["cluster_id", "n", "n_sites", "n_days", "top_site_frac", "span_minutes", "mean_noise",
            "artefact_flag", "reason"]
    return pd.DataFrame(rows, columns=cols)


def cluster_table(Z, labels, members: pd.DataFrame, xy=None, per_cluster_dbcv: dict | None = None) -> pd.DataFrame:
    """clusters.parquet (DATA_CONTRACT): one row per cluster (label >= 0).

    Z: clustering space (n, d); labels: (n,); members: DataFrame aligned to Z with obs_id and
    optionally site_id, timestamp, noise_score, pred_label; xy: (n, 2) UMAP-2D for umap_x/umap_y
    (mean of members). medoid = member closest (Euclidean in Z) to the cluster mean.
    """
    Z, labels = np.asarray(Z, float), np.asarray(labels)
    m = members.reset_index(drop=True).assign(cluster_id=labels)
    if per_cluster_dbcv is None:
        per_cluster_dbcv = dbcv_per_cluster(Z, labels)
    flags = artefact_flags(m).set_index("cluster_id")
    rows = []
    for c in sorted(set(labels[labels >= 0])):
        idx = np.flatnonzero(labels == c)
        med = idx[np.argmin(np.linalg.norm(Z[idx] - Z[idx].mean(0), axis=1))]
        top = None
        if "pred_label" in m and m.loc[idx, "pred_label"].notna().any():
            top = m.loc[idx, "pred_label"].value_counts().index[0]
        f = flags.loc[c]
        rows.append(dict(
            cluster_id=int(c), n=len(idx), medoid_obs_id=m.loc[med, "obs_id"],
            dbcv=per_cluster_dbcv.get(int(c), float("nan")),
            n_sites=int(f["n_sites"]), n_days=int(f["n_days"]), artefact_flag=bool(f["artefact_flag"]),
            umap_x=float(xy[idx, 0].mean()) if xy is not None else float("nan"),
            umap_y=float(xy[idx, 1].mean()) if xy is not None else float("nan"),
            top_guess=top,
            summary=(f"{len(idx)} unknown observations across {int(f['n_sites'])} site(s), "
                     f"{int(f['n_days'])} day(s)" + (f"; closest known: {top}" if top else "")
                     + (f"; possible artefact ({f['reason']})" if f["artefact_flag"] else "")),
        ))
    return pd.DataFrame(rows, columns=["cluster_id", "n", "medoid_obs_id", "dbcv", "n_sites", "n_days",
                                       "artefact_flag", "umap_x", "umap_y", "top_guess", "summary"])
