"""A3 · Adaption: grounded field descriptions for every species in the Nilgiris knowledge table.

  uv run python scripts/adaption_species_text.py build     -> data/adaption/species_text_in.csv
  uv run python scripts/adaption_species_text.py estimate  (uploads, prints credit quote)
  uv run python scripts/adaption_species_text.py run       (adapt with web-search grounding, polls, downloads)
  uv run python scripts/adaption_species_text.py merge     -> knowledge/species_text.csv

Each prompt carries the facts we already hold (family, IUCN, endemism, habitats, elevation, the
sourced visual/call notes). Adaption rewrites the reference answer with web-search grounding
(hallucination_mitigation) so the description covers field marks, call, habitat and look-alikes.
"""
import json
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
K = ROOT / "knowledge/nilgiris_species.csv"
IN = ROOT / "data/adaption/species_text_in.csv"
STATE = ROOT / "data/adaption/species_text_state.json"
OUT = ROOT / "knowledge/species_text.csv"

BLUEPRINT = (
    "You write short field-guide entries for ecologists reviewing camera-trap and acoustic detections "
    "in the Nilgiris (Western Ghats, India). Use only facts you can ground. Cover, in plain sentences: "
    "how to recognise it (size, colour, marks), its call or sound if it vocalises, habitat and elevation "
    "in the Nilgiris, and which look-alike or sound-alike species it is confused with and how to tell them "
    "apart. Say 'not well documented' rather than guessing. No headings, no lists, 80-140 words."
)


def facts(r) -> str:
    bits = [f"{r.scientific_name}" + (f" ({r.common_name})" if pd.notna(r.common_name) else ""),
            f"group {r.group}, family {r.family}"]
    for col, lab in [("iucn_status", "IUCN"), ("endemic", "endemic to"), ("habitats", "habitats"),
                     ("migratory_status", "status"), ("active_time", "active"), ("similar_species", "similar")]:
        v = getattr(r, col)
        if pd.notna(v) and str(v).strip():
            bits.append(f"{lab}: {str(v).replace(';', ', ').replace('_', ' ')}")
    if pd.notna(r.elev_min_m) and pd.notna(r.elev_max_m):
        bits.append(f"elevation {int(r.elev_min_m)}-{int(r.elev_max_m)} m")
    return "; ".join(bits)


def build():
    k = pd.read_csv(K)
    rows = []
    for r in k.itertuples():
        ref = " ".join(str(x) for x in (r.visual_description, r.call_description) if pd.notna(x))
        rows.append({"scientific_name": r.scientific_name,
                     "prompt": f"Write the field-guide entry for this species. Known facts: {facts(r)}.",
                     "completion": ref or "Not well documented."})
    IN.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(IN, index=False)
    print(f"{len(rows)} rows -> {IN}")


def client():
    from adaption import Adaption
    return Adaption(timeout=120, max_retries=5)


def upload(c):
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    if "dataset_id" not in st:
        d = c.datasets.upload_file(str(IN), name="nilgiris-species-text", processing_mode="raw",
                                   column_mapping={"prompt": "prompt", "completion": "completion"})
        st["dataset_id"] = getattr(d, "dataset_id", None) or getattr(d, "id")
        STATE.write_text(json.dumps(st, indent=1))
        for _ in range(120):
            s = c.datasets.get_status(st["dataset_id"])
            print("upload status:", getattr(s, "status", s)); sys.stdout.flush()
            if str(getattr(s, "status", "")) in ("succeeded", "ready", "completed", "failed"):
                break
            time.sleep(15)
    return st


def adapt_kwargs(**extra):
    return dict(column_mapping={"prompt": "prompt", "completion": "completion"},
                brand_controls={"length": "concise", "hallucination_mitigation": True, "blueprint": BLUEPRINT},
                training_type="instruction_dataset", **extra)


def estimate():
    c = client(); st = upload(c)
    q = c.datasets.adapt(st["dataset_id"], estimate=True, **adapt_kwargs())
    print(q)


def run():
    c = client(); st = upload(c)
    if "run" not in st:
        r = c.datasets.adapt(st["dataset_id"], job_specification={"idempotency_key": "nilgiris-species-text-1"},
                             **adapt_kwargs())
        st["run"] = str(r); STATE.write_text(json.dumps(st, indent=1)); print(r)
    while True:
        s = c.datasets.get_status(st["dataset_id"])
        print(time.strftime("%H:%M:%S"), s); sys.stdout.flush()
        if str(getattr(s, "status", "")).lower() in ("succeeded", "failed", "error", "cancelled"):
            break
        time.sleep(60)
    links = c.datasets.get_export_links(st["dataset_id"])
    print(links)
    st["export"] = str(links); STATE.write_text(json.dumps(st, indent=1))


def merge():
    raw = sorted((ROOT / "data/adaption").glob("species_text_out*.*"))
    if not raw:
        sys.exit("put the downloaded adapted dataset at data/adaption/species_text_out.(csv|jsonl|parquet)")
    p = raw[-1]
    df = (pd.read_csv(p) if p.suffix == ".csv" else pd.read_parquet(p) if p.suffix == ".parquet"
          else pd.read_json(p, lines=True))
    src = pd.read_csv(IN)
    col = next(c for c in ("enhanced_completion", "adapted_completion", "completion") if c in df)
    df = df.merge(src[["prompt", "scientific_name"]], on="prompt", how="left")
    df[["scientific_name", col]].rename(columns={col: "field_description"}).dropna().to_csv(OUT, index=False)
    print(f"{len(df)} -> {OUT}")


def chat(model="gemma-4-26b-a4b-it", workers=4):
    """Fallback when the adapt job stalls: one Adaption responses call per species, same blueprint."""
    from concurrent.futures import ThreadPoolExecutor
    c = client()
    src = pd.read_csv(IN)

    def ask(row):
        prompt = (f"{BLUEPRINT}\n\n{row.prompt}\nSourced notes (may be partial): {row.completion}\n"
                  "Write the entry now.")
        err = None
        for k in range(4):
            try:
                r = c.responses.create(model=model, input=prompt, max_output_tokens=400, temperature=0.2)
                return (getattr(r, "output_text", None) or str(r)).strip()
            except Exception as e:
                err = e
                time.sleep(5 * (k + 1))
        return f"[error: {err}]"

    t = time.time()
    with ThreadPoolExecutor(workers) as ex:
        src["field_description"] = list(ex.map(ask, src.itertuples()))
    ok = ~src["field_description"].str.startswith("[error")
    src["source"] = f"Adaption responses API ({model})"
    src.loc[ok, ["scientific_name", "field_description", "source"]].to_csv(OUT, index=False)
    print(f"{ok.sum()}/{len(src)} species written to {OUT} in {time.time() - t:.0f}s")


if __name__ == "__main__":
    {"build": build, "estimate": estimate, "run": run, "merge": merge, "chat": chat}[sys.argv[1]]()
