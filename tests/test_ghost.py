from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from canopy.ghost import (KEY, PATHS, GhostModel, gain_prob, load_clean, loss_prob, observations, presence,
                          select_sites, visit_information)

DATA = Path(__file__).resolve().parent.parent / "data/ps2"
needs_data = pytest.mark.skipif(not (DATA / "sites.csv").exists(), reason="mission data not extracted to data/ps2")


@pytest.fixture(scope="module")
def tables():
    t, log = load_clean(DATA)
    return t, log, observations(t)


def path(*w):
    P = np.zeros((1, 16)); P[0, (PATHS == w).all(1).argmax()] = 1
    return P


def test_path_summaries():
    assert loss_prob(path(1, 1, 0, 0))[0] == 1 and gain_prob(path(0, 0, 1, 1))[0] == 1
    assert loss_prob(path(1, 0, 0, 1))[0] == 0
    assert presence(path(1, 0, 1, 0))[0].tolist() == [1, 0, 1, 0]


def test_visit_information_is_zero_when_certain_and_one_bit_at_most():
    assert visit_information(path(1, 1, 1, 0))[0] == pytest.approx(0, abs=1e-6)
    half = (path(1, 1, 1, 1) + path(1, 1, 1, 0)) / 2
    assert visit_information(half)[0] == pytest.approx(1, abs=1e-6)


def test_selection_matches_brute_force():
    rng = np.random.default_rng(3)
    for _ in range(8):
        c = pd.DataFrame(dict(site_id=[f"S{i:02d}" for i in range(12)], region=list("ABC") * 4,
                              audit_cost=rng.integers(1, 6, 12), value=rng.random(12)))
        best = max(c.iloc[list(k)].value.sum() for n in range(6, 13) for k in combinations(range(12), n)
                   if c.iloc[list(k)].audit_cost.sum() <= 20 and c.iloc[list(k)].groupby("region").size().reindex(list("ABC"), fill_value=0).min() >= 2)
        s = c[c.site_id.isin(select_sites(c, 20))]
        assert s.value.sum() == pytest.approx(best) and s.audit_cost.sum() <= 20 and s.groupby("region").size().min() >= 2


@needs_data
def test_cleaning(tables):
    t, _, o = tables
    assert len(t["sites"]) == 120 and len(t["surveys"]) == 5760 and len(t["detections"]) == 57600
    assert (o.active_minutes > 0).all()                       # a dead recorder is not an absence
    assert t["detections"].score.dropna().between(0, 1).all()
    assert set(t["surveys"].firmware) == {"F1", "F2"} and set(t["surveys"].modality) == {"audio", "camera"}


@needs_data
def test_labels_outside_the_training_sites_have_no_effect(tables):
    t, _, o = tables
    cal = sorted(t["reference"].site_id.unique())
    train, held = cal[:45], cal[45:]
    a = GhostModel().fit(t, o, train).paths(t, o, held)[1]
    ref = t["reference"].copy()
    k = ref.site_id.isin(held)
    ref.loc[k, "occupied"] = 1 - ref.loc[k, "occupied"]
    b = GhostModel().fit(dict(t, reference=ref), o, train).paths(t, o, held)[1]
    np.testing.assert_allclose(a, b)


@needs_data
def test_silence_is_weaker_evidence_when_effort_drops(tables):
    t, _, o = tables
    m = GhostModel().fit(t, o, sorted(t["reference"].site_id.unique()))
    q = o[(o.y == 0) & (o.firmware == "F1")].assign(score=np.nan)
    long, short = (m.survey_llr(q.assign(active_minutes=q.scheduled_minutes * f)).mean() for f in (1.0, 0.1))
    assert long < short < 0
