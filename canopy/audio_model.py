"""Audio species model as plain numpy arrays: Perch 2.0 embeddings in, species and bucket out.

Built by scripts/build_predictor.py with the same method as scripts/run_pipeline.py; needs numpy only.
"""
from __future__ import annotations

import numpy as np

from .heads import energy, l2n


# On 36 species it never heard, 0.8 instead of 0.5 cuts wrong "known" calls from 20% to 11%, for 5% fewer right ones.
KNOWN_CONFIDENCE = 0.8


class AudioModel:
    def __init__(self, weights: dict):
        self.w = dict(weights)

    @classmethod
    def load(cls, path):
        with np.load(path, allow_pickle=False) as z:
            return cls({k: z[k] for k in z.files})

    def logits(self, X):
        return l2n(X) @ self.w["coef"].T + self.w["intercept"]

    def ood_parts(self, X, k: int = 10, block: int = 2048) -> np.ndarray:
        """3 rows (kNN distance, relative Mahalanobis, energy), higher = less like anything it was trained on."""
        w, Q = self.w, l2n(X).astype(np.float32)
        bank = w["bank"].astype(np.float32)
        knn = np.concatenate([1 + np.partition(-(Q[s:s + block] @ bank.T), k - 1, axis=1)[:, k - 1]
                              for s in range(0, len(Q), block)])
        q = l2n((Q - w["pca_mean"]) @ w["pca"].T)  # same normalisation as heads.RelMahalanobisOOD
        d = q - w["mu0"]
        qP, mP = q @ w["P"], w["mu"] @ w["P"]
        best = ((qP * q).sum(1)[:, None] - 2 * qP @ w["mu"].T + (mP * w["mu"]).sum(1)[None]).min(1)
        return np.stack([knn, best - ((d @ w["P0"]) * d).sum(1), energy(self.logits(X) / w["T"])])

    def ood(self, X):
        return ((self.ood_parts(X) - self.w["ref_mean"][:, None]) / (self.w["ref_std"][:, None] + 1e-9)).mean(0)

    def predict(self, X) -> dict:
        w = self.w
        z = self.logits(X) / float(w["T"])
        p = np.exp(z - z.max(1, keepdims=True))
        p /= p.sum(1, keepdims=True)
        noise = 1 / (1 + np.exp(-(l2n(X) @ w["noise_coef"] + w["noise_intercept"])))
        ood, conf, top = self.ood(X), p.max(1), p.argmax(1)
        inset = (1 - p) <= w["qhat"]
        n = inset.sum(1)
        bucket = np.select([noise > 0.5, (n == 0) | (ood > w["t_ood"]), (n > 1) | (conf < KNOWN_CONFIDENCE)],
                           ["noise", "possibly_new", "uncertain"], "known")
        return dict(label=w["classes"][top], common=w["common"][top], confidence=conf, probs=p, bucket=bucket,
                    unfamiliarity=ood, noise_score=noise,
                    set=[list(w["classes"][np.flatnonzero(r)]) for r in inset])
