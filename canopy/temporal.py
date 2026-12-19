"""Temporal helpers: smooth per-window audio scores, pool camera bursts, strip human speech.

Birds call in bouts, so a 5 s window's score is more reliable when its neighbours agree.
Camera traps fire in bursts of 3-10 frames of the same animal: pool them into one observation.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SMOOTH_W = np.array([0.1, 0.2, 0.4, 0.2, 0.1])


def smooth_windows(scores: np.ndarray, weights: np.ndarray = SMOOTH_W) -> np.ndarray:
    """Smooth (n_windows, n_classes) scores of ONE recording along time.

    Edges are handled by renormalising the kernel over the windows that exist, so a
    lone call at the start of a file is not diluted by imaginary silent windows.
    """
    S = np.asarray(scores, float)
    if S.ndim == 1:
        S = S[:, None]
    w = np.asarray(weights, float)
    h = len(w) // 2
    n = len(S)
    out = np.zeros_like(S)
    norm = np.zeros(n)
    for k, wk in enumerate(w):
        off = k - h
        lo, hi = max(0, -off), min(n, n - off)
        if lo >= hi:
            continue
        out[lo:hi] += wk * S[lo + off:hi + off]
        norm[lo:hi] += wk
    return (out / norm[:, None]).squeeze() if np.asarray(scores).ndim == 1 else out / norm[:, None]


def smooth_by_file(df: pd.DataFrame, cols: list[str], file_col: str = "obs_id", time_col: str = "start_s") -> pd.DataFrame:
    """Apply smooth_windows to `cols` within each file, ordered by time. Returns a copy."""
    df = df.sort_values([file_col, time_col]).copy()
    for _, idx in df.groupby(file_col).indices.items():
        df.iloc[idx, [df.columns.get_loc(c) for c in cols]] = smooth_windows(df.iloc[idx][cols].to_numpy(float))
    return df


def burst_ids(df: pd.DataFrame, site_col="site_id", time_col="timestamp", seq_col="seq_id", gap_s: float = 60) -> pd.Series:
    """Camera burst id per image: the metadata sequence id if present, otherwise images from the
    same site less than `gap_s` seconds apart."""
    if seq_col in df and df[seq_col].notna().all():
        return df[seq_col].astype(str)
    ts = pd.to_datetime(df[time_col], errors="coerce")
    order = np.lexsort((ts.values.astype("int64"), df[site_col].astype(str).values))
    bid = np.empty(len(df), dtype=object)
    prev_site, prev_t, cur = None, None, -1
    for i in order:
        s, t = str(df[site_col].iloc[i]), ts.iloc[i]
        if s != prev_site or pd.isna(t) or pd.isna(prev_t) or (t - prev_t).total_seconds() > gap_s:
            cur += 1
        bid[i] = f"{s}#{cur}"
        prev_site, prev_t = s, t
    return pd.Series(bid, index=df.index)


def pool_bursts(emb: np.ndarray, bursts) -> tuple[np.ndarray, np.ndarray]:
    """Mean embedding per burst. Returns (burst_keys, pooled)."""
    codes, keys = pd.factorize(pd.Series(bursts))
    out = np.zeros((len(keys), emb.shape[1]), np.float32)
    np.add.at(out, codes, emb)
    return np.asarray(keys), out / np.bincount(codes)[:, None]


def speech_fraction(wav: np.ndarray, sr: int, win_s: float = 5.0, threshold: float = 0.5) -> np.ndarray:
    """Fraction of each `win_s` window containing human speech (Silero-VAD).

    Requires `pip install silero-vad` (small; uses torch). Windows with high speech fraction
    should be routed to `noise` (people talking near a recorder are not wildlife).
    """
    import torch
    from silero_vad import get_speech_timestamps, load_silero_vad

    if sr != 16000:
        from scipy.signal import resample_poly
        wav, sr = resample_poly(wav, 16000, sr).astype(np.float32), 16000
    model = load_silero_vad()
    ts = get_speech_timestamps(torch.from_numpy(np.ascontiguousarray(wav, np.float32)), model,
                               sampling_rate=sr, threshold=threshold)
    n = int(np.ceil(len(wav) / (win_s * sr)))
    frac = np.zeros(n)
    W = win_s * sr
    for seg in ts:
        a, b = seg["start"], seg["end"]
        for k in range(int(a // W), min(n, int(b // W) + 1)):
            frac[k] += max(0, min(b, (k + 1) * W) - max(a, k * W)) / W
    return frac.clip(0, 1)
