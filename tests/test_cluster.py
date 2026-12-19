import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score

from canopy.cluster import artefact_flags, cluster, cluster_table, dbcv, dbcv_per_cluster, reduce, silhouette


def blobs(n=60, d=64, seed=0):
    rng = np.random.default_rng(seed)
    centres = rng.normal(size=(3, d)) * 3
    X = np.vstack([c + rng.normal(size=(n, d)) * 0.5 for c in centres])
    return X, np.repeat([0, 1, 2], n)


def test_recovers_blobs():
    X, y = blobs()
    Z = reduce(X)
    lab, out = cluster(Z, min_cluster_size=8)
    assert Z.shape == (len(X), 15) and len(out) == len(X)
    assert adjusted_rand_score(y, lab) > 0.9
    assert silhouette(Z, lab) > 0.5


def test_dbcv_ranks_good_above_random():
    X, y = blobs()
    Z = reduce(X)
    good = dbcv(Z, y)
    bad = dbcv(Z, np.random.default_rng(1).integers(0, 3, len(y)))
    assert good > 0.5 and good > bad + 0.3
    assert all(v > 0 for v in dbcv_per_cluster(Z, y).values())


def test_artefact_and_table():
    X, y = blobs(30)
    ts = pd.date_range("2025-01-01", periods=len(y), freq="10s").astype(str)
    ts = np.where(y == 0, ts, pd.date_range("2025-01-01", periods=len(y), freq="1D").astype(str))
    m = pd.DataFrame(dict(obs_id=[f"o{i}" for i in range(len(y))],
                          site_id=np.where(y == 1, "S1", np.array(["A", "B", "C"])[np.arange(len(y)) % 3]),
                          timestamp=ts, noise_score=np.where(y == 2, 0.8, 0.1),
                          cluster_id=y))
    f = artefact_flags(m).set_index("cluster_id")
    assert f.loc[0, "reason"] == "single_moment" and f.loc[1, "reason"] == "single_site"
    assert f.loc[2, "reason"] == "noisy"
    t = cluster_table(X, y, m, xy=X[:, :2])
    assert list(t.columns[:3]) == ["cluster_id", "n", "medoid_obs_id"] and len(t) == 3 and t.artefact_flag.all()
    assert t.medoid_obs_id.iloc[0] in set(m.obs_id[y == 0])
