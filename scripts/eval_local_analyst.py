"""Adaption A6, local half: run Qwen3.5-2B (base, or + the Adaption-trained Canopy Analyst LoRA) on the
same 160 eval cards as scripts/adaption_baseline.py and score it with the same functions.

  # trained (default: v2 LoRA, Adaption AutoScientist recipe retrained on Kaggle T4; v1 Adaption LoRA in models/canopy_analyst/)
  python scripts/eval_local_analyst.py --adapter models/canopy_analyst
  # untrained base, same size, same prompts -> clean before/after
  python scripts/eval_local_analyst.py --base-only

Writes data/adaption/<out>.csv and appends a row to data/adaption/a6_scores.json.
Needs torch+CUDA, transformers>=5.x (Qwen3.5) and peft (all present in .venv-img).
Base weights: Qwen/Qwen3.5-2B (4.55 GB bf16). The adapter config says togethercomputer/Qwen3.5-2B, which is not
a public repo; it is the same architecture. Uses D:/Buildathon-Toolkit/hf-cache/local/Qwen3.5-2B once that
download is complete (sha256 aa33250c4fc64891ddfaba3a314fd9542ea371843c387178b425fbcc5ed680b1), else the HF id.
Greedy decoding, thinking disabled (the adapter's chat template defaults to no <think>).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from adaption_baseline import DATA, score  # noqa: E402  same scorer as the Adaption-API baseline
ROOT0 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT0))

ROOT = Path(__file__).resolve().parent.parent


def guard_text(prompt, out):
    from canopy.analyst_guard import enforce_priority
    return enforce_priority(out, json.loads(prompt.split("Evidence card:\n", 1)[1]))


def rescore(a):
    df = pd.read_csv(a.rescore)
    df["output"] = df["output"].fillna("")
    raw = score(df, "output")
    df["guarded"] = [guard_text(p, o) for p, o in zip(df["prompt"], df["output"])]
    res = {"raw": raw, "guarded": score(df, "guarded")}
    if "edge_case" in df:
        for k, g in df.groupby("edge_case"):
            res.setdefault("by_case", {})[k] = {"raw_priority": score(g, "output")["priority_agrees"],
                                                 "guarded_priority": score(g, "guarded")["priority_agrees"]}
    print(json.dumps(res, indent=1))
    return res


def main():
    ap = argparse.ArgumentParser()
    local = Path("D:/Buildathon-Toolkit/hf-cache/local/Qwen3.5-2B")  # resumable curl download (flaky network)
    ap.add_argument("--base", default=str(local) if (local / "model.safetensors-00001-of-00001.safetensors").exists()
                    and (local / "model.safetensors-00001-of-00001.safetensors").stat().st_size == 4548221488
                    else "Qwen/Qwen3.5-2B")
    ap.add_argument("--adapter", default=str(ROOT / "models/canopy_analyst_v2_kaggle/canopy_analyst_v2"))
    ap.add_argument("--base-only", action="store_true", help="skip the LoRA (untrained baseline)")
    ap.add_argument("--eval", default=str(DATA / "adaption/canopy_analyst_eval.csv"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--name", default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--max-new-tokens", type=int, default=400)
    ap.add_argument("--guard", action=argparse.BooleanOptionalAction, default=True,
                    help="apply canopy.analyst_guard.enforce_priority to outputs (default on); also scores the raw outputs")
    ap.add_argument("--rescore", help="skip generation: re-score an existing output CSV (prompt+output) raw vs guarded")
    ap.add_argument("--no-log", action="store_true", help="don't append to a6_scores.json")
    a = ap.parse_args()

    if a.rescore:
        rescore(a)
        return
    import torch
    from transformers import AutoModelForImageTextToText, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(a.adapter)  # adapter ships the tokenizer + chat template it was trained with
    tok.padding_side = "left"
    model = AutoModelForImageTextToText.from_pretrained(a.base, dtype=torch.bfloat16, device_map="cuda")
    if not a.base_only:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.adapter).merge_and_unload()
    model.eval()

    df = pd.read_csv(a.eval)
    if a.limit:
        df = df.head(a.limit)
    texts = [tok.apply_chat_template([{"role": "user", "content": p}], tokenize=False,
                                     add_generation_prompt=True, enable_thinking=False) for p in df["prompt"]]
    outs, t0 = [], time.time()
    for i in range(0, len(texts), a.batch):
        enc = tok(texts[i:i + a.batch], return_tensors="pt", padding=True).to("cuda")
        with torch.no_grad():
            g = model.generate(**enc, max_new_tokens=a.max_new_tokens, do_sample=False,
                               pad_token_id=tok.pad_token_id)
        outs += [s.strip() for s in tok.batch_decode(g[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)]
        print(f"{len(outs)}/{len(texts)}  {time.time() - t0:.0f}s", flush=True)
    secs = time.time() - t0
    df["output"] = outs
    df["output_raw"] = outs
    if a.guard:
        df["output"] = [guard_text(p, o) for p, o in zip(df["prompt"], outs)]

    name = a.name or ("Qwen3.5-2B base (untrained)" if a.base_only
                      else "canopy-analyst (Qwen3.5-2B LoRA, Adaption AutoScientist)")
    out = Path(a.out) if a.out else DATA / ("adaption/base_qwen35_2b.csv" if a.base_only
                                            else "adaption/canopy_analyst_qwen35_2b_lora.csv")
    df.to_csv(out, index=False)
    res = {"model": name, "seconds": round(secs), "sec_per_answer": round(secs / len(df), 2),
           "hardware": f"local {torch.cuda.get_device_name(0)}, bf16, batch {a.batch}, greedy",
           "peak_vram_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2), "guard": a.guard,
           **score(df, "output"), "unguarded": score(df, "output_raw")}
    print(json.dumps(res, indent=1))
    if not a.no_log:
        log = DATA / "adaption/a6_scores.json"
        hist = json.loads(log.read_text()) if log.exists() else []
        log.write_text(json.dumps(hist + [res], indent=1))


if __name__ == "__main__":
    main()
