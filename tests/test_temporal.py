import numpy as np
import pandas as pd

from canopy import temporal


def test_smoothing_keeps_constant_and_damps_spike():
    assert np.allclose(temporal.smooth_windows(np.ones((7, 3))), 1.0)
    x = np.zeros(9)
    x[4] = 1.0
    s = temporal.smooth_windows(x)
    assert np.isclose(s[4], 0.4) and s[3] > 0 and s[0] == 0


def test_smoothing_edges_not_diluted():
    x = np.zeros(6)
    x[0] = 1.0
    # kernel over existing windows only: 0.4 / (0.4+0.2+0.1)
    assert np.isclose(temporal.smooth_windows(x)[0], 0.4 / 0.7)


def test_smooth_by_file_isolated():
    df = pd.DataFrame({"obs_id": ["a"] * 3 + ["b"] * 3, "start_s": [0, 5, 10] * 2, "p": [1, 1, 1, 0, 0, 0]})
    out = temporal.smooth_by_file(df, ["p"])
    assert np.allclose(out[out.obs_id == "a"].p, 1) and np.allclose(out[out.obs_id == "b"].p, 0)


def test_bursts_by_time_gap():
    df = pd.DataFrame({"site_id": ["s1"] * 4 + ["s2"],
                       "timestamp": ["2024-01-01 10:00:00", "2024-01-01 10:00:20", "2024-01-01 10:05:00",
                                     "2024-01-01 10:05:30", "2024-01-01 10:00:10"]})
    b = temporal.burst_ids(df)
    assert b[0] == b[1] and b[2] == b[3] and b[1] != b[2] and b[4] not in (b[0], b[2])
    keys, pooled = temporal.pool_bursts(np.arange(10, dtype=float).reshape(5, 2), b)
    assert len(keys) == 3 and pooled.shape == (3, 2)
