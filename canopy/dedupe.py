"""Duplicate handling.

1. exact: identical file bytes (sha1)               -> keep first, mark others `dup_of`
2. near:  cosine similarity of embeddings > thresh   -> same (used after Phase 1 embeddings exist)
Near-duplicates must also stay in the SAME train/test fold (see `group_ids`) to avoid leakage.
"""
from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd


def sha1(path: Path, chunk: int = 1 << 20) -> str | None:
    try:
        h = hashlib.sha1()
        with open(path, "rb") as f:
            while b := f.read(chunk):
                h.update(b)
        return h.hexdigest()
    except OSError:
        return None


def add_hashes(df: pd.DataFrame, roots: dict[str, Path], workers: int = 8) -> pd.DataFrame:
    """roots maps source -> dataset root folder. Rows without a file keep content_hash=None."""
    df = df.copy()
    paths = [
        (roots[s] / p) if (isinstance(p, str) and s in roots) else None
        for s, p in zip(df["source"], df["path"])
    ]
    with ThreadPoolExecutor(workers) as ex:
        df["content_hash"] = list(ex.map(lambda p: sha1(p) if p else None, paths))
    return df


def mark_exact_dups(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    has = df["content_hash"].notna()
    first = df[has].groupby("content_hash")["obs_id"].transform("first")
    df["dup_of"] = None
    df.loc[has, "dup_of"] = np.where(first != df.loc[has, "obs_id"], first, None)
    return df


def near_dup_groups(emb: np.ndarray, thresh: float = 0.98, block: int = 4096) -> np.ndarray:
    """Union-find over pairs with cosine > thresh. Returns a group id per row."""
    x = emb / np.linalg.norm(emb, axis=1, keepdims=True).clip(1e-12)
    parent = np.arange(len(x))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for s in range(0, len(x), block):
        sims = x[s:s + block] @ x.T
        for i, j in zip(*np.where(sims > thresh)):
            a, b = find(s + i), find(j)
            if a != b:
                parent[max(a, b)] = min(a, b)
    return np.array([find(i) for i in range(len(x))])


def group_ids(df: pd.DataFrame) -> pd.Series:
    """Grouping key for GroupKFold: site > camera sequence > duplicate cluster > obs."""
    seq = df["extra"].map(lambda e: e.get("seq_id") if isinstance(e, dict) else None)
    g = df["site_id"].fillna(seq).fillna(df.get("dup_of")).fillna(df["obs_id"])
    return g.astype(str)
