"""Priority guardrail for the Canopy Analyst: the stated priority must follow the evidence card's own numbers.

Free-text notes (field_context, e.g. "battery dead") are ignored: the band is derived only from the pipeline's
bucket, unfamiliarity z, cluster flags, geo prior and modality conflict, with the same rules as the SFT reference
answers (scripts/build_analyst_sft.explain). If the model's level differs, the Priority line is rewritten.
"""
from __future__ import annotations

import re

_PRI = re.compile(r"^Priority:[^\n]*", re.M | re.I)
_LEVEL = re.compile(r"Priority:\s*(High|Medium|Low)", re.I)


def card_priority(card: dict) -> str:
    """Canonical priority line text (without the 'Priority: ' prefix) for an evidence card."""
    t_noise, t_ood, t_conf = 0.5, card.get("unfamiliarity_threshold", 2.0), 0.5
    ps = card.get("prediction_set_90") or []
    conf = card["top_prediction"]["calibrated_confidence"]
    z = card.get("unfamiliarity_z", 0.0)
    b = card.get("bucket")
    if b is None:
        b = ("noise" if card.get("noise_score", 0) > t_noise
             else "possibly_new" if (not ps or z > t_ood)
             else "uncertain" if (len(ps) > 1 or conf < t_conf) else "known")
    if b == "noise":
        pri = "Low."
    elif b == "possibly_new":
        cl = card.get("unknown_cluster")
        if cl and "size" in cl:
            pri = "Medium: check the artefact first." if cl.get("artefact_flag") else \
                "High: a recurring unknown is worth a field visit."
        else:
            pri = "High." if z > t_ood + 1 else "Medium."
    elif b == "uncertain":
        pri = "Medium."
    else:
        pri = "Low."
    if card.get("conflict"):
        return "High: modalities disagree."
    if b == "known" and card.get("geo_prior", 1) < 0.05:
        return "High: confident detection of an unexpected species."
    return pri


def enforce_priority(text: str, card: dict) -> str:
    """Rewrite the model's Priority line to the card's band when the level differs; keep the rest."""
    want = card_priority(card)
    lvl = want.split(":")[0].rstrip(".")
    m = _LEVEL.search(text)
    if m and m.group(1).lower() == lvl.lower():
        return text
    if _PRI.search(text):
        return _PRI.sub(lambda _: f"Priority: {want}", text, count=1)
    return text.rstrip() + f"\nPriority: {want}"
