"""Phase 1-2: small heads on frozen embeddings + open-set scores.

Works on any embedding matrix (Perch audio, BioCLIP image).
  - window -> file pooling (mean) for focal clips
  - multi-label logistic head with logit adjustment (imbalance)
  - prototype (cosine to class mean) head
  - OOD scores: kNN cosine distance, relative Mahalanobis (shrinkage), energy
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def l2n(x: np.ndarray) -> np.ndarray:
    return x / np.linalg.norm(x, axis=1, keepdims=True).clip(1e-12)


def load_windows(parquet_path) -> tuple[pd.DataFrame, np.ndarray]:
    df = pd.read_parquet(parquet_path)
    emb = np.stack(df.pop("emb").map(np.asarray).values).astype(np.float32)
    return df, emb


def pool_by_obs(df: pd.DataFrame, emb: np.ndarray) -> tuple[list[str], np.ndarray]:
    codes, ids = pd.factorize(df["obs_id"])
    out = np.zeros((len(ids), emb.shape[1]), np.float32)
    np.add.at(out, codes, emb)
    out /= np.bincount(codes)[:, None]
    return list(ids), out


# ------------------------------------------------------------------ heads
class PrototypeHead:
    """Cosine similarity to per-class mean embedding. Doubles as an OOD score (max sim)."""

    def fit(self, X, y):
        X = l2n(X)
        self.classes_ = np.unique(y)
        self.protos_ = l2n(np.stack([X[y == c].mean(0) for c in self.classes_]))
        return self

    def scores(self, X):
        return l2n(X) @ self.protos_.T


class LogitAdjustedLR:
    """Softmax LR whose logits are corrected by -tau*log(prior) at inference (Menon et al. 2020)."""

    def __init__(self, C=1.0, tau=1.0):
        self.C, self.tau = C, tau

    def fit(self, X, y):
        from sklearn.linear_model import LogisticRegression
        self.m = LogisticRegression(C=self.C, max_iter=2000).fit(l2n(X), y)
        self.classes_ = self.m.classes_
        prior = pd.Series(y).value_counts(normalize=True).reindex(self.classes_).values
        self.adj_ = self.tau * np.log(prior)
        return self

    def logits(self, X):
        return self.m.decision_function(l2n(X)) - self.adj_

    def predict_proba(self, X):
        z = self.logits(X)
        z -= z.max(1, keepdims=True)
        p = np.exp(z)
        return p / p.sum(1, keepdims=True)


# ------------------------------------------------------------------ open-set scores (higher = more unknown)
class KnnOOD:
    def __init__(self, k=10):
        self.k = k

    def fit(self, X):
        self.X = l2n(X).astype(np.float32)
        return self

    def score(self, Q, block=2048):
        Q = l2n(Q).astype(np.float32)
        out = np.empty(len(Q), np.float32)
        for s in range(0, len(Q), block):
            sims = Q[s:s + block] @ self.X.T
            kth = np.partition(-sims, self.k - 1, axis=1)[:, self.k - 1]
            out[s:s + block] = 1 + kth          # 1 - kth-largest similarity
        return out


class RelMahalanobisOOD:
    """Relative Mahalanobis (Ren et al. 2021) with Ledoit-Wolf shrinkage — stable for rare classes."""

    def fit(self, X, y):
        from sklearn.covariance import LedoitWolf
        X = l2n(X)
        self.classes_ = np.unique(y)
        self.mu = np.stack([X[y == c].mean(0) for c in self.classes_])
        centred = X - self.mu[np.searchsorted(self.classes_, y)]
        self.P = LedoitWolf().fit(centred).precision_
        self.mu0 = X.mean(0)
        self.P0 = LedoitWolf().fit(X - self.mu0).precision_
        return self

    def score(self, Q):
        # (d @ P * d).sum(1) == d P d^T per row, via BLAS (einsum over d x d is ~100x slower)
        Q = l2n(Q)
        d = Q - self.mu0
        d0 = ((d @ self.P0) * d).sum(1)
        QP = Q @ self.P
        qPq = (QP * Q).sum(1)
        mP = self.mu @ self.P
        mPm = (mP * self.mu).sum(1)
        # (q-m) P (q-m) = qPq - 2 qPm + mPm, minimised over classes
        best = (qPq[:, None] - 2 * QP @ self.mu.T + mPm[None, :]).min(1)
        return best - d0


def energy(logits: np.ndarray, T: float = 1.0) -> np.ndarray:
    """Negative energy is high for known; return energy so higher = more unknown."""
    z = logits / T
    m = z.max(1, keepdims=True)
    return -(T * (m.squeeze(1) + np.log(np.exp(z - m).sum(1))))


def combine(scores: dict[str, np.ndarray], ref: dict[str, np.ndarray]) -> np.ndarray:
    """z-score each OOD score against in-distribution validation (`ref`) and average."""
    return np.mean([(s - ref[k].mean()) / (ref[k].std() + 1e-9) for k, s in scores.items()], axis=0)
