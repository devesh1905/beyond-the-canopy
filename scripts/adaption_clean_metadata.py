"""A1 · Adaption Improve: clean metadata & annotations in the catalog.

  uv run python scripts/adaption_clean_metadata.py build     -> data/adaption/clean_metadata_in.csv (<=500 rows)
  uv run python scripts/adaption_clean_metadata.py estimate  (uploads raw, prints the credit quote)
  uv run python scripts/adaption_clean_metadata.py run       (adapt, polls, downloads -> clean_metadata_out.csv)
  uv run python scripts/adaption_clean_metadata.py compare   -> data/adaption/clean_metadata_report.json
                                                              + clean_metadata_disagreements.csv

prompt     = one raw catalog record's messy fields (BirdCLEF eBird codes + free-text call "type" tags,
             secondary-label codes, CCT camera-trap words, ESC-50 sound categories)
completion = our current rule-based normalisation (canopy/loaders.py + canopy/taxonomy.py GBIF match, plus
             the small rule tables below) as strict JSON.
Adaption rewrites the completion with web-search grounding; `compare` measures field-by-field agreement
with the rules and lists the disagreements, tagging the ones that look like real fixes.
"""
from __future__ import annotations

import ast
import json
import re
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
D = ROOT / "data/adaption"
IN = D / "clean_metadata_in.csv"
OUTF = D / "clean_metadata_out.csv"
STATE = D / "clean_metadata_state.json"
REPORT = D / "clean_metadata_report.json"
DIS = D / "clean_metadata_disagreements.csv"
MAX_CREDITS = 25

KEYS = ["label", "rank", "taxon_class", "is_noise", "noise_category", "vocalisation", "sex", "life_stage",
        "secondary_species"]
INSTR = ("Normalise this raw wildlife-monitoring record into strict JSON with exactly these keys: "
         "label (accepted GBIF scientific name of the animal, or null if none), rank (SPECIES/GENUS/FAMILY/ORDER/CLASS or null), "
         "taxon_class (e.g. Aves, Mammalia, Reptilia, Insecta, or null), is_noise (true if no animal), "
         "noise_category (one of weather, water, human_body, human_activity, vehicle_machinery, domestic, empty_frame, or null), "
         "vocalisation (list from: song, call, flight_call, nocturnal_flight_call, alarm_call, begging_call, drumming, other), "
         "sex (male, female, mixed, unknown or null), life_stage (adult, juvenile, unknown or null), "
         "secondary_species (list of accepted scientific names for the other species heard). Output only the JSON.")

VOC = {"song": "song", "call": "call", "flight call": "flight_call", "nocturnal flight call": "nocturnal_flight_call",
       "alarm call": "alarm_call", "begging call": "begging_call", "drumming": "drumming"}
SEX = {"male": "male", "female": "female", "sex uncertain": "unknown"}
STAGE = {"adult": "adult", "juvenile": "juvenile", "immature": "juvenile", "life stage uncertain": "unknown"}
NOISE = {
    "weather": "rain thunderstorm wind",
    "water": "sea_waves water_drops pouring_water toilet_flush",
    "human_body": "clapping laughing coughing sneezing breathing snoring crying_baby footsteps drinking_sipping brushing_teeth",
    "human_activity": "fireworks church_bells crackling_fire",
    "vehicle_machinery": "chainsaw engine car_horn train airplane helicopter siren hand_saw car",
    "domestic": "vacuum_cleaner door_wood_knock can_opening mouse_click clock_alarm keyboard_typing glass_breaking "
                "washing_machine clock_tick door_wood_creaks",
    "empty_frame": "empty",
}
NOISE = {w: k for k, v in NOISE.items() for w in v.split()}


def gbif(name):
    from canopy import taxonomy
    if not isinstance(name, str) or not name:
        return {}
    return taxonomy._load().get(f"Animalia|{taxonomy.clean(name).lower()}", {})


def parse_type(t):
    try:
        toks = [s.strip().lower() for s in ast.literal_eval(t) if s and s.strip()]
    except (ValueError, SyntaxError, TypeError):
        toks = []
    from canopy.loaders import call_type_tokens
    extra_calls = {v for x in toks if x not in VOC for v in call_type_tokens(x)}
    voc = sorted({VOC[x] for x in toks if x in VOC} | extra_calls
                 | ({"other"} if any(x not in VOC and x not in SEX and x not in STAGE and x != "uncertain"
                                     and not call_type_tokens(x) for x in toks) else set()))
    sexes = {SEX[x] for x in toks if x in SEX}
    sex = None if not sexes else ("mixed" if {"male", "female"} <= sexes else sorted(sexes)[0])
    st = [STAGE[x] for x in toks if x in STAGE]
    return toks, voc, sex, (st[0] if st else None)


def record(r, code2sci):
    ex = ast.literal_eval(r.extra) if isinstance(r.extra, str) and r.extra.startswith("{") else {}
    sec = [str(s) for s in (r.secondary_labels if r.secondary_labels is not None else [])]
    raw = {"source": r.source, "modality": r.modality, "label_raw": r.label_raw}
    rules = {k: None for k in KEYS}
    rules.update(is_noise=bool(r.is_noise), vocalisation=[], secondary_species=[])
    if r.source == "birdclef2024":
        toks, voc, sex, stage = parse_type(ex.get("type"))
        raw.update(common_name=ex.get("common_name"), type_tags=ex.get("type"), secondary_label_codes=sec)
        rules.update(vocalisation=voc, sex=sex, life_stage=stage,
                     secondary_species=[code2sci.get(s, s) for s in sec])
    else:
        raw.update(secondary_labels=sec)
        if r.is_noise:
            rules["noise_category"] = NOISE.get(str(r.label_raw))
    if isinstance(r.label, str):
        g = gbif(r.label) or gbif(r.label_raw)
        rules.update(label=r.label, rank=r.label_rank if isinstance(r.label_rank, str) else g.get("rank"),
                     taxon_class=g.get("class") or ("Aves" if r.source == "birdclef2024" else None))
    return raw, rules


def build():
    c = pd.read_parquet(ROOT / "data/catalog.parquet")
    bc = c[c.source == "birdclef2024"]
    code2sci = dict(zip(bc.label_raw, bc.label))
    # BirdCLEF: over-sample messy records (secondary labels, multi-tag / odd type strings)
    messy = bc[(bc.secondary_labels.map(len) > 0) | (bc.extra.str.contains(r"'type': \"\['[^']+', '", regex=True))
               | bc.extra.str.contains("uncertain|juvenile|begging|drum|imitation|subsong", regex=True)]
    parts = [messy.sample(200, random_state=0),
             bc.drop(messy.index).sample(100, random_state=0),
             c[c.source == "cct"].groupby("label_raw").head(6),
             c[c.source == "esc50"].groupby("label_raw").head(2)]
    s = pd.concat(parts).head(500)
    rows = []
    for r in s.itertuples():
        raw, rules = record(r, code2sci)
        rows.append({"obs_id": r.obs_id, "source": r.source,
                     "prompt": INSTR + "\n\nRaw record:\n" + json.dumps(raw, ensure_ascii=False),
                     "completion": json.dumps(rules, ensure_ascii=False)})
    D.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(IN, index=False)
    print(f"{len(df)} rows -> {IN}\n{df.source.value_counts().to_dict()}")
    print(df.prompt.iloc[0][-400:], "\n->", df.completion.iloc[0])


BLUEPRINT = ("You are a biodiversity data curator. Return ONLY one JSON object with the exact keys and controlled "
             "vocabularies named in the prompt, no prose. Resolve eBird species codes and common names to the "
             "currently accepted GBIF scientific name; give the most specific rank the raw label supports (a generic "
             "word such as 'bird' or 'rodent' stays at class/order level; do not invent a species). For North American "
             "camera-trap words prefer the species actually found there. Non-animal sounds or empty frames: label null, "
             "is_noise true and a noise_category. Keep the reference answer's values unless they are clearly wrong.")


def client():
    from adaption import Adaption
    return Adaption(timeout=120, max_retries=5)


def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(st):
    STATE.write_text(json.dumps(st, indent=1, default=str))


def retry(f, *a, tries=8, **k):
    for i in range(tries):
        try:
            return f(*a, **k)
        except Exception as e:  # flaky network
            print("retry", i, type(e).__name__, str(e)[:200]); sys.stdout.flush()
            if i == tries - 1:
                raise
            time.sleep(min(60, 5 * 2 ** i))


def upload(c):
    st = load_state()
    if "dataset_id" not in st:
        d = retry(c.datasets.upload_file, str(IN), name="canopy-catalog-clean-metadata", processing_mode="raw",
                  column_mapping={"prompt": "prompt", "completion": "completion"})
        st["dataset_id"] = getattr(d, "dataset_id", None) or getattr(d, "id")
        save_state(st)
    for _ in range(120):
        s = retry(c.datasets.get_status, st["dataset_id"])
        print("upload status:", s.status, s.row_count); sys.stdout.flush()
        if s.status in ("succeeded", "awaiting_input", "failed"):
            break
        time.sleep(15)
    return st


def adapt_kwargs():
    return dict(column_mapping={"prompt": "prompt", "completion": "completion"},
                brand_controls={"length": "concise", "hallucination_mitigation": True, "blueprint": BLUEPRINT},
                training_type="instruction_dataset")


def estimate():
    c = client(); st = upload(c)
    q = retry(c.datasets.adapt, st["dataset_id"], estimate=True, **adapt_kwargs())
    print(q)
    st["estimate"] = q.model_dump() if hasattr(q, "model_dump") else str(q); save_state(st)
    return q


def run():
    c = client(); st = upload(c)
    if "run" not in st:
        q = estimate(); st = load_state()
        cr = getattr(q, "estimated_credits_consumed", None)
        if cr is None or cr > MAX_CREDITS:
            sys.exit(f"estimate {cr} credits > cap {MAX_CREDITS}; not running")
        r = retry(c.datasets.adapt, st["dataset_id"], job_specification={"idempotency_key": "canopy-clean-metadata-1"},
                  **adapt_kwargs())
        st["run"] = r.model_dump(); save_state(st); print(r)
    out_id = st["run"].get("dataset_id") or st["dataset_id"]
    while True:
        s = retry(c.datasets.get_status, out_id)
        print(time.strftime("%H:%M:%S"), s.status, s.progress); sys.stdout.flush()
        if s.status in ("succeeded", "failed"):
            break
        time.sleep(60)
    st["final_status"] = s.status; st["row_count"] = s.row_count; save_state(st)
    body = retry(c.datasets.download, out_id, file_format="csv")
    OUTF.write_bytes(body.read())
    print("downloaded ->", OUTF)


def parse_json(s):
    if not isinstance(s, str):
        return None
    m = re.search(r"\{.*\}", s, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None


def norm(v):
    if isinstance(v, list):
        return sorted(str(x).strip().lower() for x in v)
    if isinstance(v, str):
        v = v.strip()
        return v.lower() if v.lower() not in ("null", "none", "") else None
    return v


def compare():
    src = pd.read_csv(IN)
    out = pd.read_csv(OUTF)
    pcol = "original_prompt" if "original_prompt" in out else "prompt"
    ccol = next(c for c in ("enhanced_completion", "adapted_completion", "completion") if c in out)
    out = out.rename(columns={pcol: "prompt"})[["prompt", ccol]].rename(columns={ccol: "adaption"})
    df = src.merge(out.drop_duplicates("prompt"), on="prompt", how="inner")
    agree = {k: [] for k in KEYS}
    rows, parsed = [], 0
    for r in df.itertuples():
        a, b = json.loads(r.completion), parse_json(r.adaption)
        if b is None:
            continue
        parsed += 1
        raw = json.loads(r.prompt.split("Raw record:\n", 1)[1])
        for k in KEYS:
            same = norm(a.get(k)) == norm(b.get(k))
            agree[k].append(same)
            if not same:
                rows.append({"obs_id": r.obs_id, "source": r.source, "field": k, "label_raw": raw.get("label_raw"),
                             "raw_context": raw.get("type_tags") or raw.get("common_name") or "",
                             "rules": json.dumps(a.get(k), ensure_ascii=False),
                             "adaption": json.dumps(b.get(k), ensure_ascii=False), "verdict": verdict(k, a, b, raw)})
    dis = pd.DataFrame(rows)
    dis.to_csv(DIS, index=False)
    rep = {"rows_in": len(src), "unique_prompts_sent": int(src.prompt.nunique()),
           "rows_returned": int(out.prompt.nunique()), "records_matched": len(df), "json_parsed": parsed,
           "agreement": {k: round(sum(v) / len(v), 3) for k, v in agree.items() if v},
           "record_full_agreement": None,
           "disagreements": len(dis),
           "by_verdict": dis.verdict.value_counts().to_dict() if len(dis) else {},
           "by_field_source": dis.groupby(["field", "source"]).size().rename("n").reset_index().to_dict("records") if len(dis) else []}
    if parsed:
        per = pd.DataFrame({k: v for k, v in agree.items()}).all(axis=1)
        rep["record_full_agreement"] = round(float(per.mean()), 3)
    if len(dis):
        u = dis.drop_duplicates(["field", "label_raw", "rules", "adaption"])
        rep["distinct_by_verdict"] = u.verdict.value_counts().to_dict()
        rep["fixes"] = u[u.verdict == "fix"].drop(columns=["obs_id"]).to_dict("records")
        rep["adaption_errors"] = u[u.verdict == "adaption_error"].drop(columns=["obs_id"]).head(20).to_dict("records")
        rep["label_notes"] = {f"{x} -> {y}": n for (x, y), (_, n) in REVIEWED.items()}
    REPORT.write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in rep.items() if k != "by_field_source"}, indent=1, ensure_ascii=False)[:6000])


# Manual review of every distinct label change Adaption proposed (taxonomy checked against current
# IOC / Clements / GBIF accepted names, and the CCT camera-trap region, south-western USA).
REVIEWED = {
    ("Cuculus varius", "Hierococcyx varius"): ("fix", "Common Hawk-Cuckoo is now placed in Hierococcyx"),
    ("Pycnonotus gularis", "Rubigula gularis"): ("fix", "Flame-throated Bulbul moved to Rubigula"),
    ("Luscinia brunnea", "Larvivora brunnea"): ("fix", "Indian Blue Robin moved to Larvivora"),
    ("Muscicapa latirostris", "Muscicapa dauurica"): ("fix", "latirostris is a junior synonym of dauurica (Asian Brown Flycatcher)"),
    ("Philander opossum", "Didelphis virginiana"): ("fix", "our GBIF vernacular match picked a Neotropical four-eyed opossum; CCT (California) opossums are Virginia opossums"),
    ("Mustelidae", "Taxidea taxus"): ("fix", "the only badger in the CCT region is the American badger"),
    ("Vulpes", "Vulpes vulpes"): ("review", "species-level is plausible, but most CCT foxes are gray fox (Urocyon cinereoargenteus); keep genus"),
}


def verdict(k, a, b, raw):
    """Triage one disagreement: fix (Adaption is right) / adaption_error / info_loss / style / review."""
    va, vb = a.get(k), b.get(k)
    if k in ("sex", "life_stage") and va is None and vb == "unknown":
        return "style"  # null vs explicit 'unknown'
    if k == "noise_category":
        return "style"  # domestic vs human_activity etc.: vocabulary boundary, both defensible
    if k == "label":
        v = REVIEWED.get((va, vb))
        return v[0] if v else ("adaption_error" if va and not vb else "review")
    if k in ("rank", "taxon_class"):
        if raw.get("label_raw") == "lizard":
            return "fix"  # Squamata is an ORDER in class Reptilia; our table said CLASS
        v = REVIEWED.get((a.get("label"), b.get("label")))
        return v[0] if v else "review"
    if k == "vocalisation":
        tags = str(raw.get("type_tags", "")).lower()
        added = set(vb or []) - set(va or [])
        dropped = set(va or []) - set(vb or [])
        if added and all(x.replace("_", " ") in tags for x in added):
            return "fix"  # e.g. 'male call' / '+ call juvenile' -> call (our exact-token rule missed it)
        if added:
            return "adaption_error"  # invents a call type for an untagged recording
        if dropped == {"other"}:
            return "info_loss"  # drops mimicry / duet / aberrant markers
        return "review"
    if k == "secondary_species":
        va, vb = list(va or []), list(vb or [])
        unresolved = [x for x in va if re.fullmatch(r"[a-z]+\d*", str(x))]
        changed_resolved = [x for x in va if x not in unresolved and x not in vb]
        if raw.get("source") != "birdclef2024" and not va:
            return "adaption_error"  # adds a species that is not in the record
        if unresolved and not changed_resolved:
            return "fix"
        if changed_resolved:
            return "adaption_error"  # replaces a resolved eBird code with a different species
        return "review"
    return "review"


if __name__ == "__main__":
    {"build": build, "estimate": estimate, "run": run, "compare": compare}[sys.argv[1]]()
