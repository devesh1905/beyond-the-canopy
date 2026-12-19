"""Phase 3: multimodal fusion, ecological prior, conflict, and investigation priority."""
from __future__ import annotations

import numpy as np


def geo_prior_soft(p_geo, eps: float = 0.05, gamma: float = 0.4):
    """Soft prior multiplier max(eps, p_geo)^gamma. Never zero, so no hard filtering."""
    return np.maximum(np.asarray(p_geo, float), eps) ** gamma


def fuse(prob_dicts: dict[str, dict[str, float]], weights: dict[str, float] | None = None,
         prior: dict[str, float] | None = None, floor: float = 1e-6, prior_default: float = 1.0
         ) -> dict[str, float]:
    """Log-linear pooling (product of experts) over the union of labels.

    log p(l) = sum_m w_m * log p_m(l) + log prior(l), then renormalised.
      - a modality that is absent (None / empty / not in prob_dicts) simply doesn't contribute;
      - a label missing from a present modality gets `floor` there;
      - `prior` is the already-soft multiplier (see geo_prior_soft); labels not in it get
        `prior_default` (neutral);
      - weights = per-modality reliability, default 1. They are NOT normalised, so w<1 flattens
        (tempers) that modality and fusing a single modality with w=1 returns it unchanged.
    """
    present = {m: d for m, d in prob_dicts.items() if d}
    if not present:
        return {}
    weights = weights or {}
    labels = sorted(set().union(*[set(d) for d in present.values()]))
    logp = np.zeros(len(labels))
    for m, d in present.items():
        w = weights.get(m, 1.0)
        logp += w * np.log([max(d.get(l, 0.0), floor) for l in labels])
    if prior is not None:
        logp += np.log([max(prior.get(l, prior_default), 1e-12) for l in labels])
    logp -= logp.max()
    p = np.exp(logp)
    p /= p.sum()
    return dict(zip(labels, p.tolist()))


def conflict(audio_top, audio_conf, image_top, image_conf, thr: float = 0.6) -> bool:
    """True when both modalities are confident (>= thr) and name different species."""
    if audio_top is None or image_top is None or audio_conf is None or image_conf is None:
        return False
    return bool(audio_conf >= thr and image_conf >= thr and audio_top != image_top)


def ds_conflict(p_a: dict[str, float], p_b: dict[str, float], k: int = 3) -> float:
    """Dempster-Shafer conflict mass K between two modalities.

    Each modality's mass function puts its top-k label probabilities on singletons and the
    remaining mass on the whole frame Theta (ignorance). K = sum of products of masses on
    disjoint focal sets = sum_{a != b} m1({a}) m2({b}). 0 = agree, ->1 = total conflict.
    """
    def mass(p):
        top = sorted(p.items(), key=lambda kv: -kv[1])[:k]
        return dict(top)

    ma, mb = mass(p_a), mass(p_b)
    return float(sum(va * vb for a, va in ma.items() for b, vb in mb.items() if a != b))


def plausibility(p_geo: float) -> str:
    """>=0.1 plausible; 0.01-0.1 rare_edge; <0.01 implausible."""
    if p_geo >= 0.1:
        return "plausible"
    if p_geo >= 0.01:
        return "rare_edge"
    return "implausible"


def unusual_score(conf, p_geo):
    """conf * (1 - p_geo): confident prediction of a species the geo model says is unlikely here."""
    return np.asarray(conf, float) * (1.0 - np.asarray(p_geo, float))


PRIORITY_WEIGHTS = {"ood": 0.40, "unusual": 0.25, "conflict": 0.15, "cluster": 0.20}


def priority(ood_score_z, unusual, conflict_flag, cluster_size, weights: dict | None = None):
    """Investigation priority in [0, 1] (weighted sum of four terms in [0, 1]).

      ood      sigmoid(z - 2): 0.5 at z=2 (the default t_ood), saturating above     w=0.40
      unusual  unusual_score as is                                                  w=0.25
      conflict 1 if modalities disagree                                             w=0.15
      cluster  log1p(n)/log1p(50) capped at 1; 0 when unclustered. A recurring
               unknown is more worth a field visit than a single blip.              w=0.20
    """
    w = weights or PRIORITY_WEIGHTS
    ood = 1.0 / (1.0 + np.exp(-(np.asarray(ood_score_z, float) - 2.0)))
    cl = np.minimum(1.0, np.log1p(np.maximum(np.asarray(cluster_size, float), 0)) / np.log1p(50))
    s = (w["ood"] * ood + w["unusual"] * np.clip(unusual, 0, 1)
         + w["conflict"] * np.asarray(conflict_flag, float) + w["cluster"] * cl)
    return np.clip(s / sum(w.values()), 0.0, 1.0)
