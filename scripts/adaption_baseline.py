"""Adaption A6: run a base LLM (served by Adaption) on the Canopy Analyst eval cards and score it.

  uv run python scripts/adaption_baseline.py --model gemma-4-26b-a4b-it
-> data/adaption/baseline_<model>.csv + printed scores (also appended to data/adaption/a6_scores.json)

Scores (higher is better, all 0-1):
  faithfulness   share of numbers / species names in the answer that are in the evidence card
  fully_faithful share of answers with no unsupported number or species
  format         has 'Priority:' and 'Next step:' lines
  decision       answer states the same decision as the card's bucket (known / uncertain / new / noise)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from build_analyst_sft import faithfulness  # noqa: E402
from canopy.config import DATA  # noqa: E402

DECISION = {
    "noise": r"\bnoise|non-animal|not an animal|background sound",
    "possibly_new": r"possibly[ _]new|unknown|novel|new species|not match any|unfamiliar",
    "uncertain": r"uncertain|not sure|cannot (?:separate|distinguish)|ambiguous|more than one|several species",
    "known": r"identified|confident|confirmed|matches|known bucket",
}


def decision_ok(prompt, out):
    card = json.loads(prompt.split("Evidence card:", 1)[1])
    return bool(re.search(DECISION[card["bucket"]], out, re.I))


JARGON = re.compile(r"\bbucket\b|possibly_new|noise_score|unfamiliarity_z|geo_prior|nearest_known|prediction_set|top_prediction", re.I)


def prio(text):
    m = re.search(r"Priority:\s*(High|Medium|Low)", str(text), re.I)
    return m.group(1).lower() if m else None


def score(df, col):
    f = [faithfulness(p, o) for p, o in zip(df["prompt"], df[col])]
    return {"n": len(df),
            "faithfulness": round(float(np.mean([x["faithful"] for x in f])), 3),
            "fully_faithful": round(float(np.mean([x["faithful"] == 1.0 for x in f])), 3),
            "format": round(float(np.mean([("Priority:" in o and "Next step:" in o) for o in df[col]])), 3),
            "decision": round(float(np.mean([decision_ok(p, o) for p, o in zip(df["prompt"], df[col])])), 3),
            "plain_language": round(float(np.mean([not JARGON.search(str(o)) for o in df[col]])), 3),
            "priority_agrees": round(float(np.mean([prio(o) is not None and prio(o) == prio(r)
                                                    for o, r in zip(df[col], df["completion"])])), 3),
            "example_unsupported": [u for x in f for u in x["unsupported"]][:10]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gemma-4-26b-a4b-it")
    ap.add_argument("--eval", default=str(DATA / "adaption/canopy_analyst_eval.csv"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    from adaption import Adaption
    c = Adaption(timeout=120, max_retries=3)

    df = pd.read_csv(a.eval)
    if a.limit:
        df = df.head(a.limit)

    def ask(p):
        for k in range(3):
            try:
                r = c.responses.create(model=a.model, input=p, max_output_tokens=350, temperature=0)
                return getattr(r, "output_text", None) or str(r)
            except Exception as e:  # rate limit / timeout -> back off
                time.sleep(5 * (k + 1))
                err = e
        return f"[error: {err}]"

    t = time.time()
    with ThreadPoolExecutor(a.workers) as ex:
        df["output"] = list(ex.map(ask, df["prompt"]))
    out = DATA / f"adaption/baseline_{a.model}.csv"
    df.to_csv(out, index=False)
    res = {"model": a.model, "seconds": round(time.time() - t), **score(df, "output"),
           "reference_completions": {k: v for k, v in score(df, "completion").items() if k != "example_unsupported"}}
    print(json.dumps(res, indent=1))
    log = DATA / "adaption/a6_scores.json"
    hist = json.loads(log.read_text()) if log.exists() else []
    log.write_text(json.dumps(hist + [res], indent=1))


if __name__ == "__main__":
    main()
