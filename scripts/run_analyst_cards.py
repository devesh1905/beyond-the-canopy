"""Write real Canopy Analyst explanations for the cards people open first in the dashboard.

  .venv-img/Scripts/python.exe scripts/run_analyst_cards.py      (offline, laptop GPU, about 1.3 s per card)
  uv run python scripts/export_web_data.py                       (adds them to results.json as analyst_note)

Covers the top of the review queue plus the highest-priority rows of every bucket and modality. A text is kept only
if every number and species in it is on the evidence card and it names no noise source the card lacks; any other card keeps the pipeline's own summary.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

os.environ.setdefault("USE_HUB_KERNELS", "NO")
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import pandas as pd  # noqa: E402

from build_analyst_sft import SYSTEM, card_from_result, faithfulness  # noqa: E402
from canopy.analyst_guard import enforce_priority  # noqa: E402

THRESHOLD = re.compile(r"\(threshold (\d+(?:\.\d+)?)\)")


def evidence_card(r) -> dict:
    c = card_from_result(r)
    m = THRESHOLD.search(r.explanation or "")
    if m:  # the threshold this run was tuned to, not the training default
        c["unfamiliarity_threshold"] = float(m.group(1))
    c.pop("unknown_cluster", None)  # these recordings have no reliable site and day counts, so no recurrence claim
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--queue", type=int, default=120)
    ap.add_argument("--per-group", type=int, default=15)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--base", default=os.environ.get("ANALYST_BASE", "Qwen/Qwen3.5-2B"))
    ap.add_argument("--adapter", default=str(ROOT / "models/canopy_analyst_v2_kaggle/canopy_analyst_v2"))
    a = ap.parse_args()

    d = pd.read_parquet(ROOT / "outputs/results.parquet").sort_values("priority", ascending=False)
    # A location prior outside the study area means nothing, so skip rows where it would drive the text.
    d = d[(d.geo_prior.fillna(1) >= 0.05) | d.bucket.isin(["possibly_new", "noise"])]
    pick = pd.concat([d[d.bucket != "noise"].head(a.queue), d.groupby(["modality", "bucket"]).head(a.per_group)])
    pick = pick.drop_duplicates("obs_id")
    cards = [evidence_card(r) for r in pick.itertuples()]
    prompts = [SYSTEM + "\n\nEvidence card:\n" + json.dumps(c, ensure_ascii=False) for c in cards]

    import torch
    from peft import PeftModel
    from transformers import AutoModelForImageTextToText, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(a.adapter)
    tok.padding_side = "left"
    model = AutoModelForImageTextToText.from_pretrained(a.base, dtype=torch.bfloat16, device_map="cuda")
    model = PeftModel.from_pretrained(model, a.adapter).merge_and_unload().eval()

    kept, dropped, guarded, t0 = {}, [], 0, time.time()
    for i in range(0, len(prompts), a.batch):
        texts = [tok.apply_chat_template([{"role": "user", "content": p}], tokenize=False, add_generation_prompt=True,
                                         enable_thinking=False) for p in prompts[i:i + a.batch]]
        enc = tok(texts, return_tensors="pt", padding=True).to("cuda")
        with torch.no_grad():
            g = model.generate(**enc, max_new_tokens=300, do_sample=False, pad_token_id=tok.pad_token_id)
        for j, s in enumerate(tok.batch_decode(g[:, enc["input_ids"].shape[1]:], skip_special_tokens=True), i):
            text = enforce_priority(s.strip(), cards[j])
            guarded += text != s.strip()
            f = faithfulness(prompts[j], text)
            guessed_source = "most likely" in text and "likely_noise_source" not in cards[j]
            if f["faithful"] == 1 and "Next step:" in text and not guessed_source:
                kept[pick.obs_id.iloc[j]] = text
            else:
                dropped.append(dict(obs_id=pick.obs_id.iloc[j], unsupported=f["unsupported"], text=text))
        print(f"{min(i + a.batch, len(prompts))}/{len(prompts)}  {time.time() - t0:.0f}s", flush=True)
    out = ROOT / "outputs/analyst_notes.json"
    out.write_text(json.dumps(dict(notes=kept, dropped=dropped, priority_corrected=guarded), indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"kept {len(kept)}, dropped {len(dropped)}, priority corrected on {guarded}")


if __name__ == "__main__":
    main()
