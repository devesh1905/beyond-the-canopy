"""Adaption A5/A6: training + evaluation data for the "Canopy Analyst" explainer model.

Each row: prompt = an evidence card (JSON) exactly as our pipeline produces it;
          completion = a short, faithful explanation + why it is ranked + what to do next.
Faithfulness rule: the completion may only use species, numbers and facts present in the card.

Sources of cards:
  * real pipeline rows  (outputs/results.parquet, if present)  -> grounded in actual model output
  * scenario sampler    (species from knowledge/nilgiris_species.csv + BirdCLEF list) -> coverage of
    every bucket, conflicts, sensitive species, clusters, missing modality

  uv run python scripts/build_analyst_sft.py --n 1600 --eval-frac 0.1
  -> data/adaption/canopy_analyst_train.csv / _eval.csv (columns: prompt, completion)
  uv run python scripts/build_analyst_sft.py --check <csv with prompt + output column>   # A6 faithfulness score
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from canopy import calibrate  # noqa: E402
from canopy.config import DATA, OUT, ROOT  # noqa: E402
from canopy.ecology import ENDEMIC_TXT, IUCN_TXT, Ecology  # noqa: E402

SYSTEM = ("You are Canopy Analyst, an assistant for wildlife researchers in the Nilgiris. Explain the model's "
          "decision using ONLY the evidence card. Never add species, numbers or facts that are not in the card. "
          "Answer in 2-4 short sentences, then 'Priority:' and 'Next step:' lines.")
TH = calibrate.Thresholds(t_noise=0.5, t_ood=2.0, t_conf=0.5)
NOISE_SOURCES = ["rain", "wind", "vehicle engine", "human speech", "chainsaw", "stream water", "insect chorus"]


def pct(x):
    return f"{100 * x:.0f}%"


# ------------------------------------------------------------------ evidence cards
def species_pool(eco: Ecology):
    names = []
    if not eco.facts.empty:
        for sci, r in eco.facts.iterrows():
            names.append((sci, r.get("common_name") if pd.notna(r.get("common_name")) else sci))
    bc = DATA / "birdclef2024/train_metadata.csv"
    if bc.exists():
        m = pd.read_csv(bc, usecols=["scientific_name", "common_name"]).drop_duplicates("scientific_name")
        names += list(m.itertuples(index=False, name=None))
    return list(dict.fromkeys(names))


def facts_for(eco, sci):
    f = {}
    e = eco.fact(sci, "endemic")
    if e in ENDEMIC_TXT:
        f["endemic"] = ENDEMIC_TXT[e]
    i = eco.fact(sci, "iucn_status")
    if i in IUCN_TXT:
        f["iucn"] = IUCN_TXT[i]
    h = eco.fact(sci, "habitats")
    if h:
        f["habitat"] = str(h).split(";")[0].replace("_", " ")
    if eco.is_sensitive(sci):
        f["sensitive"] = True
    return f


def sample_card(rng, pool, eco):
    kind = rng.choice(["known", "uncertain", "possibly_new", "noise", "conflict", "unusual", "cluster"],
                      p=[0.25, 0.17, 0.15, 0.12, 0.1, 0.11, 0.1])
    modality = rng.choice(["audio", "image", "fused"], p=[0.5, 0.3, 0.2])
    k = rng.choice(len(pool), 3, replace=False)
    (s1, c1), (s2, c2), (s3, c3) = (pool[i] for i in k)
    conf = {"known": rng.uniform(0.75, 0.99), "uncertain": rng.uniform(0.3, 0.6), "possibly_new": rng.uniform(0.1, 0.45),
            "noise": rng.uniform(0.05, 0.4), "conflict": rng.uniform(0.6, 0.9), "unusual": rng.uniform(0.8, 0.98),
            "cluster": rng.uniform(0.1, 0.4)}[kind]
    ood = {"known": rng.normal(-0.3, 0.6), "uncertain": rng.normal(0.8, 0.6), "possibly_new": rng.uniform(2.2, 5),
           "noise": rng.normal(1, 1), "conflict": rng.normal(0.3, 0.6), "unusual": rng.normal(0, 0.5),
           "cluster": rng.uniform(2.2, 4.5)}[kind]
    noise = rng.uniform(0.55, 0.97) if kind == "noise" else rng.uniform(0, 0.25)
    cset = [s1] if kind in ("known", "unusual", "conflict") else ([s1, s2] if kind == "uncertain" else [])
    if kind == "uncertain" and rng.random() < 0.4:
        cset.append(s3)
    geo = rng.uniform(0.002, 0.04) if kind == "unusual" else float(np.clip(eco.geo_prior(s1), 0, 1))
    card = {
        "modality": modality,
        "top_prediction": {"species": s1, "common_name": c1, "calibrated_confidence": round(conf, 2)},
        "runner_up": {"species": s2, "common_name": c2},
        "prediction_set_90": cset,
        "unfamiliarity_z": round(float(ood), 2), "unfamiliarity_threshold": TH.t_ood,
        "noise_score": round(float(noise), 2),
        "geo_prior": round(float(geo), 3),
        "species_facts": facts_for(eco, s1),
        "nearest_known_examples": int(rng.integers(1, 4)) if kind != "possibly_new" else 0,
    }
    if kind == "noise":
        card["likely_noise_source"] = str(rng.choice(NOISE_SOURCES))
    if modality == "fused" or kind == "conflict":
        card["modality"] = "fused"
        if kind == "conflict":
            card["audio"] = {"species": s1, "confidence": round(conf, 2)}
            card["image"] = {"species": s2, "confidence": round(rng.uniform(0.6, 0.9), 2)}
            card["conflict"] = True
        else:
            card["audio"] = {"species": s1, "confidence": round(conf, 2)}
            card["image"] = None if rng.random() < 0.5 else {"species": s1, "confidence": round(min(0.99, conf + 0.05), 2)}
    if kind == "cluster":
        card["unknown_cluster"] = {"size": int(rng.integers(8, 60)), "sites": int(rng.integers(1, 6)),
                                   "days": int(rng.integers(1, 15)), "artefact_flag": bool(rng.random() < 0.25)}
    card["bucket"] = route_card(card)
    return card


def route_card(c):
    if c["noise_score"] > TH.t_noise:
        return "noise"
    if not c["prediction_set_90"] or c["unfamiliarity_z"] > TH.t_ood:
        return "possibly_new"
    if len(c["prediction_set_90"]) > 1 or c["top_prediction"]["calibrated_confidence"] < TH.t_conf:
        return "uncertain"
    return "known"


def card_from_result(r) -> dict:
    """Evidence card from a real results.parquet row."""
    c = {"modality": r.modality,
         "top_prediction": {"species": r.pred_label, "common_name": r.pred_common or r.pred_label,
                            "calibrated_confidence": round(float(r.confidence), 2)},
         "prediction_set_90": list(r.conformal_set)[:4],
         "unfamiliarity_z": round(float(r.ood_score), 2), "unfamiliarity_threshold": TH.t_ood,
         "noise_score": round(float(r.noise_score), 2), "geo_prior": round(float(r.geo_prior), 3),
         "nearest_known_examples": len(r.neighbors)}
    if r.cluster_id >= 0:
        c["unknown_cluster"] = {"id": int(r.cluster_id)}
    c["bucket"] = r.bucket
    return c


# ------------------------------------------------------------------ faithful completions
def explain(c, rng) -> str:
    t = c["top_prediction"]
    nm, sci, p = t["common_name"], t["species"], t["calibrated_confidence"]
    b, z, thr = c["bucket"], c["unfamiliarity_z"], c["unfamiliarity_threshold"]
    f = c.get("species_facts", {})
    s = []
    if b == "noise":
        src = c.get("likely_noise_source")
        s.append(f"This {c['modality']} clip was rejected as non-animal sound (noise score {c['noise_score']:.2f}, "
                 f"above the 0.5 cut-off)" + (f", most likely {src}." if src else "."))
        s.append(f"The best animal match, {nm}, is not reported because the signal is dominated by noise.")
        pri, nxt = "Low.", "Discard, or keep as a background-noise example for training."
    elif b == "possibly_new":
        why = ("no known species fits within the 90% prediction set" if not c["prediction_set_90"]
               else f"it is more unfamiliar than anything in training (z = {z:.2f}, threshold {thr:.1f})")
        s.append(f"This {c['modality']} observation is flagged as possibly new because {why}.")
        s.append(f"The closest known species is {nm} ({sci}), but only at {pct(p)} calibrated confidence, "
                 f"so it is shown as a hint, not an identification.")
        cl = c.get("unknown_cluster")
        if cl and "size" in cl:
            s.append(f"It belongs to a group of {cl['size']} similar unknown observations from {cl['sites']} site(s) "
                     f"over {cl['days']} day(s)" + (", which may be a recording artefact rather than a species." if cl["artefact_flag"] else ", which suggests a real, recurring source."))
            pri = "Medium: check the artefact first." if cl["artefact_flag"] else "High: a recurring unknown is worth a field visit."
        else:
            pri = "High." if z > thr + 1 else "Medium."
        nxt = "Have an expert listen/look at this and its nearest examples; collect more recordings from the same site."
    elif b == "uncertain":
        alts = ", ".join(c["prediction_set_90"])
        s.append(f"The model leans towards {nm} ({sci}) at {pct(p)}, but its 90% prediction set still contains "
                 f"{len(c['prediction_set_90'])} species ({alts}).")
        s.append("It does not have enough evidence to separate them, so it reports uncertainty instead of guessing.")
        pri, nxt = "Medium.", "Confirm with a longer recording, another camera frame, or expert review."
    else:
        s.append(f"Identified as {nm} ({sci}) with {pct(p)} calibrated confidence; the 90% prediction set contains only this species.")
        if c.get("nearest_known_examples"):
            s.append(f"It closely matches {c['nearest_known_examples']} verified example(s) of this species.")
        pri, nxt = "Low.", "No action needed; counts towards the species record."
    if c.get("conflict"):
        a, i = c["audio"], c["image"]
        s.append(f"Audio says {a['species']} ({pct(a['confidence'])}) but the camera says {i['species']} "
                 f"({pct(i['confidence'])}); both are confident, so this is flagged for review.")
        pri, nxt = "High: modalities disagree.", "Check whether two animals were present, or whether one sensor is wrong."
    elif c.get("modality") == "fused" and c.get("image") is None and c.get("audio"):
        s.append("No camera image was available, so this decision uses audio only.")
    if b != "noise":
        g = c["geo_prior"]
        if g < 0.05 and b in ("known", "uncertain"):
            s.append(f"It is ecologically unusual: the location prior for this species here is only {g:.3f}.")
            if b == "known":
                pri, nxt = "High: confident detection of an unexpected species.", "Verify the record before it enters the species list."
        bits = [v for k, v in f.items() if k in ("endemic", "iucn")]
        if bits:
            s.append(f"{nm} is " + " and ".join(x[0].lower() + x[1:] if k == 0 else x for k, x in enumerate(bits)) + ".")
        if f.get("sensitive"):
            s.append("Its exact location is blurred because the species is sensitive.")
    return " ".join(s) + f"\nPriority: {pri}\nNext step: {nxt}"


def to_row(c, rng):
    return {"prompt": SYSTEM + "\n\nEvidence card:\n" + json.dumps(c, ensure_ascii=False), "completion": explain(c, rng)}


# ------------------------------------------------------------------ A6: faithfulness check
NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?%?")
BINOMIAL = re.compile(r"\b[A-Z][a-z]+ [a-z]{3,}\b")


_KNOWN = None


def known_species() -> set:
    """Every scientific name we know (species table + BirdCLEF + GBIF Nilgiris checklist)."""
    global _KNOWN
    if _KNOWN is None:
        k = set()
        for path, col in [(ROOT / "knowledge/nilgiris_species.csv", "scientific_name"),
                          (DATA / "birdclef2024/train_metadata.csv", "scientific_name"),
                          (DATA / "gbif/nilgiris_checklist.csv", "label")]:
            if Path(path).exists():
                k |= set(pd.read_csv(path, usecols=[col])[col].dropna())
        _KNOWN = k
    return _KNOWN


def faithfulness(prompt: str, output: str) -> dict:
    """Fraction of numbers / scientific names in `output` that also appear in the evidence card."""
    card = prompt.split("Evidence card:", 1)[-1]
    nums = [n for n in NUM.findall(output) if n not in {"90%", "0.5", "1", "2", "3", "4"}]
    def num_ok(n):
        if n in card:
            return True
        v = float(n.rstrip("%")) / (100 if n.endswith("%") else 1)
        return any(abs(v - float(x)) < 0.006 for x in re.findall(r"\d+\.\d+", card))
    names = [b for b in BINOMIAL.findall(output) if b in known_species()]
    ok_n = [num_ok(n) for n in nums]
    ok_s = [b in card for b in names]
    allc = ok_n + ok_s
    return {"faithful": float(np.mean(allc)) if allc else 1.0, "unsupported": [x for x, o in zip(nums + names, allc) if not o]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1600)
    ap.add_argument("--eval-frac", type=float, default=0.1)
    ap.add_argument("--results", default=str(OUT / "results.parquet"))
    ap.add_argument("--out", default=str(DATA / "adaption"))
    ap.add_argument("--check", help="CSV with prompt + output columns -> faithfulness report")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)

    if a.check:
        d = pd.read_csv(a.check)
        col = "output" if "output" in d else "completion"
        sc = [faithfulness(p, o) for p, o in zip(d["prompt"], d[col])]
        print(json.dumps({"rows": len(d), "mean_faithfulness": float(np.mean([s["faithful"] for s in sc])),
                          "fully_faithful": float(np.mean([s["faithful"] == 1.0 for s in sc]))}, indent=1))
        return

    eco = Ecology.load()
    pool = species_pool(eco)
    rows = []
    if Path(a.results).exists():
        r = pd.read_parquet(a.results)
        r = r[r["pred_label"].notna()].sample(min(len(r), a.n // 3), random_state=a.seed)
        rows += [to_row(card_from_result(x), rng) for x in r.itertuples()]
        print("cards from real results:", len(rows))
    while len(rows) < a.n:
        rows.append(to_row(sample_card(rng, pool, eco), rng))
    df = pd.DataFrame(rows).drop_duplicates("prompt").sample(frac=1, random_state=a.seed)
    n_eval = int(len(df) * a.eval_frac)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    df.iloc[n_eval:].to_csv(out / "canopy_analyst_train.csv", index=False)
    df.iloc[:n_eval].to_csv(out / "canopy_analyst_eval.csv", index=False)
    fa = np.mean([faithfulness(p, c)["faithful"] for p, c in zip(df["prompt"], df["completion"])])
    print(f"train {len(df) - n_eval} / eval {n_eval} rows from {len(pool)} species; self-faithfulness {fa:.3f}")
    print(df["completion"].iloc[0])


if __name__ == "__main__":
    main()
