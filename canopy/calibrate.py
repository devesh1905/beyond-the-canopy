"""Phase 2: calibration, split conformal prediction sets, and bucket routing.

  - TemperatureScaler : multi-class softmax temperature (fit on val logits by NLL)
  - PlattScaler       : sigmoid scaling for multi-label outputs (per-class, global fallback)
  - Conformal         : split conformal (LAC or APS score), optional class-conditional
  - Thresholds/route  : noise / possibly_new / uncertain / known
  - tune_t_ood        : pick the OOD threshold at a target FPR on known data
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, log_softmax, logsumexp


# ------------------------------------------------------------------ calibration
def nll(logits: np.ndarray, y: np.ndarray, T: float = 1.0) -> float:
    lp = log_softmax(np.asarray(logits, float) / T, axis=1)
    return float(-lp[np.arange(len(y)), y].mean())


class TemperatureScaler:
    """p = softmax(logits / T); T>0 fitted by minimising NLL (1-D bounded search on log T)."""

    def fit(self, logits, y):
        logits, y = np.asarray(logits, float), np.asarray(y, int)
        r = minimize_scalar(lambda lt: nll(logits, y, np.exp(lt)), bounds=(-3, 3), method="bounded")
        self.T_ = float(np.exp(r.x))
        return self

    def predict_proba(self, logits):
        return np.exp(log_softmax(np.asarray(logits, float) / self.T_, axis=1))


class PlattScaler:
    """Sigmoid p = expit(a*z + b) for multi-label outputs.

    One (a, b) per class when the class has >= min_pos positives and >= min_pos negatives,
    otherwise the global (a, b) fitted on all pooled entries.
    """

    def __init__(self, min_pos: int = 10):
        self.min_pos = min_pos

    @staticmethod
    def _fit_ab(z, t):
        def loss(ab):
            s = ab[0] * z + ab[1]
            return float(np.mean(np.logaddexp(0, s) - t * s)) + 1e-4 * (ab[0] - 1) ** 2

        return minimize(loss, x0=[1.0, 0.0], method="L-BFGS-B").x

    def fit(self, logits, Y):
        Z, Y = np.asarray(logits, float), np.asarray(Y, float)
        self.glob_ = self._fit_ab(Z.ravel(), Y.ravel())
        self.ab_ = np.tile(self.glob_, (Z.shape[1], 1))
        for c in range(Z.shape[1]):
            npos = Y[:, c].sum()
            if npos >= self.min_pos and len(Y) - npos >= self.min_pos:
                self.ab_[c] = self._fit_ab(Z[:, c], Y[:, c])
        return self

    def predict_proba(self, logits):
        Z = np.asarray(logits, float)
        return expit(Z * self.ab_[:, 0] + self.ab_[:, 1])


# ------------------------------------------------------------------ split conformal
def _scores_all(probs: np.ndarray, score: str) -> np.ndarray:
    """Nonconformity score of every (row, class) pair; lower = more conforming."""
    if score == "lac":
        return 1.0 - probs
    # APS (deterministic): mass of all classes at least as probable as k
    order = np.argsort(-probs, axis=1)
    cum = np.cumsum(np.take_along_axis(probs, order, 1), axis=1)
    out = np.empty_like(probs)
    np.put_along_axis(out, order, cum, 1)
    return out


def _qhat(s: np.ndarray, alpha: float) -> float:
    n = len(s)
    level = min(1.0, np.ceil((n + 1) * (1 - alpha)) / n)
    return float(np.quantile(s, level, method="higher"))


class Conformal:
    """Split conformal prediction sets with marginal (default) or class-conditional coverage.

    score = "lac": s = 1 - p_true (small sets);  "aps": cumulative-mass score (adaptive sets).
    class_conditional: per-class quantile; classes with < min_class_cal calibration samples
    fall back to the global quantile.
    """

    def __init__(self, score: str = "lac", class_conditional: bool = False, min_class_cal: int = 10):
        assert score in ("lac", "aps")
        self.score, self.class_conditional, self.min_class_cal = score, class_conditional, min_class_cal

    def fit(self, cal_probs, cal_labels, alpha: float = 0.1):
        P, y = np.asarray(cal_probs, float), np.asarray(cal_labels, int)
        s = _scores_all(P, self.score)[np.arange(len(y)), y]
        self.alpha_ = alpha
        self.qhat_global_ = _qhat(s, alpha)
        self.qhat_ = np.full(P.shape[1], self.qhat_global_)
        self.n_class_ = np.bincount(y, minlength=P.shape[1])
        if self.class_conditional:
            for c in range(P.shape[1]):
                if self.n_class_[c] >= self.min_class_cal:
                    self.qhat_[c] = _qhat(s[y == c], alpha)
        return self

    def predict_sets(self, probs) -> list[np.ndarray]:
        P = np.asarray(probs, float)
        keep = _scores_all(P, self.score) <= self.qhat_[None, :]
        return [np.flatnonzero(r) for r in keep]


def coverage(sets, y) -> float:
    return float(np.mean([int(t) in set(s.tolist()) for s, t in zip(sets, y)]))


# ------------------------------------------------------------------ routing
@dataclass
class Thresholds:
    t_noise: float = 0.5     # noise_score above this -> "noise"
    t_ood: float = 2.0       # z-scored OOD above this -> "possibly_new"
    t_conf: float = 0.5      # max prob below this -> "uncertain"


def route(probs, sets, ood_score, noise_score, thresholds: Thresholds | None = None) -> np.ndarray:
    """Bucket per row. Order: noise > possibly_new > uncertain > known."""
    th = thresholds or Thresholds()
    P = np.asarray(probs, float)
    ood, noi = np.asarray(ood_score, float), np.asarray(noise_score, float)
    out = np.empty(len(P), dtype=object)
    for i in range(len(P)):
        if noi[i] > th.t_noise:
            out[i] = "noise"
        elif len(sets[i]) == 0 or ood[i] > th.t_ood:
            out[i] = "possibly_new"
        elif len(sets[i]) > 1 or P[i].max() < th.t_conf:
            out[i] = "uncertain"
        else:
            out[i] = "known"
    return out


def tune_t_ood(ood_known, ood_heldout=None, target_fpr: float = 0.05) -> dict:
    """Pick t_ood so that `target_fpr` of known (in-distribution, validation) rows exceed it.

    `ood_heldout`: scores of held-out *species* (never trained on); if given, also report the
    fraction of them flagged (TPR). Use a species-level split, not a random row split.
    """
    k = np.asarray(ood_known, float)
    t = float(np.quantile(k, 1 - target_fpr))
    res = {"t_ood": t, "fpr_known": float((k > t).mean())}
    if ood_heldout is not None:
        res["tpr_heldout"] = float((np.asarray(ood_heldout, float) > t).mean())
    return res
