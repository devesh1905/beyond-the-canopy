import numpy as np
from canopy.calibrate import (Conformal, PlattScaler, TemperatureScaler, Thresholds, coverage, nll,
                              route, tune_t_ood)


def _data(n, k=8, scale=4.0, seed=0):
    rng = np.random.default_rng(seed)
    z = rng.normal(size=(n, k))
    p = np.exp(z) / np.exp(z).sum(1, keepdims=True)
    y = np.array([rng.choice(k, p=r) for r in p])
    return z * scale, y            # overconfident: true logits scaled up


def test_temperature_lowers_nll():
    zv, yv = _data(3000, seed=1)
    zt, yt = _data(3000, seed=2)
    ts = TemperatureScaler().fit(zv, yv)
    assert ts.T_ > 1.5
    assert nll(zt, yt, ts.T_) < nll(zt, yt)
    assert np.allclose(ts.predict_proba(zt).sum(1), 1)


def test_platt_improves_overconfident_sigmoid():
    rng = np.random.default_rng(0)
    p = rng.uniform(0.02, 0.98, size=(4000, 5))
    Y = (rng.uniform(size=p.shape) < p).astype(float)
    Z = np.log(p / (1 - p)) * 4
    pr = PlattScaler().fit(Z, Y).predict_proba(Z)
    ll = lambda q: -np.mean(Y * np.log(q + 1e-9) + (1 - Y) * np.log(1 - q + 1e-9))
    assert ll(pr) < ll(1 / (1 + np.exp(-Z)))


def test_conformal_coverage():
    for score in ("lac", "aps"):
        zc, yc = _data(4000, seed=3)
        zt, yt = _data(4000, seed=4)
        sm = lambda z: np.exp(z - z.max(1, keepdims=True)) / np.exp(z - z.max(1, keepdims=True)).sum(1, keepdims=True)
        cp = Conformal(score).fit(sm(zc / 4), yc, alpha=0.1)
        cov = coverage(cp.predict_sets(sm(zt / 4)), yt)
        assert abs(cov - 0.9) < 0.03, (score, cov)


def test_class_conditional_fallback():
    rng = np.random.default_rng(0)
    P = rng.dirichlet(np.ones(4), 300)
    y = rng.integers(0, 3, 300)             # class 3 never appears -> global fallback
    cp = Conformal(class_conditional=True, min_class_cal=10).fit(P, y)
    assert cp.qhat_[3] == cp.qhat_global_
    assert len(cp.predict_sets(P[:5])) == 5


def test_route_all_buckets():
    probs = np.array([[.95, .03, .02], [.5, .45, .05], [.34, .33, .33], [.9, .05, .05], [.9, .05, .05]])
    sets = [np.array([0]), np.array([0, 1]), np.array([], int), np.array([0]), np.array([0])]
    ood = np.array([0, 0, 0, 5.0, 0])
    noise = np.array([0, 0, 0, 0, 0.9])
    b = route(probs, sets, ood, noise, Thresholds())
    assert list(b) == ["known", "uncertain", "possibly_new", "possibly_new", "noise"]


def test_tune_t_ood():
    rng = np.random.default_rng(0)
    r = tune_t_ood(rng.normal(size=5000), rng.normal(4, 1, 500), 0.05)
    assert abs(r["fpr_known"] - 0.05) < 0.01 and r["tpr_heldout"] > 0.9
