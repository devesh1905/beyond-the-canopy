import numpy as np
import pytest

from canopy.fusion import (conflict, ds_conflict, fuse, geo_prior_soft, plausibility, priority,
                           unusual_score)


def test_single_modality_equals_itself():
    a = {"x": 0.6, "y": 0.3, "z": 0.1}
    f = fuse({"audio": a, "image": None})
    assert all(f[k] == pytest.approx(a[k]) for k in a)
    f2 = fuse({"audio": a}, prior={"x": 0.5, "y": 0.5, "z": 0.5})   # uniform prior
    assert all(f2[k] == pytest.approx(a[k]) for k in a)


def test_fusion_agreement_and_weights():
    a, b = {"x": 0.7, "y": 0.3}, {"x": 0.6, "y": 0.4}
    f = fuse({"audio": a, "image": b})
    assert f["x"] > 0.7 and sum(f.values()) == pytest.approx(1)
    low = fuse({"audio": a, "image": b}, weights={"image": 0.0})
    assert low["x"] == pytest.approx(0.7)


def test_prior_and_union():
    f = fuse({"audio": {"x": 0.5, "y": 0.5}, "image": {"z": 1.0}}, prior={"x": geo_prior_soft(0.0)})
    assert set(f) == {"x", "y", "z"}


def test_geo_prior_soft():
    assert geo_prior_soft(0.0) == pytest.approx(0.05 ** 0.4)
    assert geo_prior_soft(1.0) == 1.0


def test_conflict():
    assert conflict("a", 0.9, "b", 0.8)
    assert not conflict("a", 0.9, "a", 0.8)
    assert not conflict("a", 0.9, "b", 0.4)
    assert not conflict("a", 0.9, None, None)
    agree = ds_conflict({"a": .9, "b": .1}, {"a": .8, "c": .2})
    clash = ds_conflict({"a": .9, "b": .1}, {"c": .9, "d": .1})
    assert clash > 0.9 > 0.3 > agree - 0.0 or clash > agree
    assert clash > agree


def test_plausibility_unusual_priority():
    assert [plausibility(p) for p in (0.5, 0.1, 0.05, 0.005)] == ["plausible", "plausible", "rare_edge", "implausible"]
    assert unusual_score(0.9, 0.1) == pytest.approx(0.81)
    lo = priority(0.0, 0.0, False, 0)
    hi = priority(6.0, 0.9, True, 100)
    assert 0 <= lo < 0.1 and 0.9 < hi <= 1
