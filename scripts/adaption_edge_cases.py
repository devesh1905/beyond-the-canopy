"""A4 · Adaption Invent: synthetic hard field scenarios to stress-test the Canopy Analyst explainer.

  uv run python scripts/adaption_edge_cases.py seed      -> data/adaption/edge_seed.csv (hand-built edge-case cards)
  uv run python scripts/adaption_edge_cases.py estimate  (uploads seed; quotes augment(similar_rows) + invent)
  uv run python scripts/adaption_edge_cases.py run       (augment + invent, polls, downloads)
  uv run python scripts/adaption_edge_cases.py build     -> data/adaption/edge_cases_eval.csv (validated cards)
  # score the local analyst (GPU, .venv-img):
  USE_HUB_KERNELS=NO .venv-img/Scripts/python scripts/eval_local_analyst.py --eval data/adaption/edge_cases_eval.csv \
      --out data/adaption/edge_lora.csv --name "canopy-analyst LoRA (edge cases)" --no-log --batch 4
  USE_HUB_KERNELS=NO .venv-img/Scripts/python scripts/eval_local_analyst.py --base-only --eval ... --out data/adaption/edge_base.csv --no-log --batch 4
  uv run python scripts/adaption_edge_cases.py score     -> data/adaption/a4_scores.json (overall + per edge case)

Edge cases: dawn-chorus overlap, rain/chainsaw masking, IR night blur, sister-species confusion
(Green vs Greenish Warbler ...), missing modality, audio-image conflict, out-of-range endemic sighting.
Every generated card is re-validated: the routing bucket is recomputed with the pipeline's own rule
(route_card) and the reference answer is re-rendered with the same faithful template as the A5 training data,
so the scorer (scripts/adaption_baseline.score) stays exact. Adaption's own answer is kept as `adaption_completion`.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
D = ROOT / "data/adaption"
SEED = D / "edge_seed.csv"
STATE = D / "edge_cases_state.json"
AUG_OUT = D / "edge_augment_out.csv"
INV_OUT = D / "edge_invent_out.csv"
EVAL = D / "edge_cases_eval.csv"
MAX_CREDITS = 25
SIMILAR_ROWS = 150
INVENT_ROWS = 60
CASES = ["dawn_chorus", "masking_noise", "ir_night_blur", "sister_species", "missing_modality",
         "audio_image_conflict", "out_of_range_endemic"]


# ------------------------------------------------------------------ seed cards
def seeds():
    from build_analyst_sft import TH, facts_for
    from canopy.ecology import Ecology
    eco = Ecology.load()

    def card(case, modality, top, conf, runner, cset, z, noise, geo, ctx, nn=2, **extra):
        c = {"modality": modality,
             "top_prediction": {"species": top[0], "common_name": top[1], "calibrated_confidence": conf},
             "runner_up": {"species": runner[0], "common_name": runner[1]},
             "prediction_set_90": cset, "unfamiliarity_z": z, "unfamiliarity_threshold": TH.t_ood,
             "noise_score": noise, "geo_prior": geo, "species_facts": facts_for(eco, top[0]),
             "nearest_known_examples": nn, "field_context": {"edge_case": case, **ctx}}
        c.update(extra)
        return c

    GW, GN = ("Phylloscopus nitidus", "Green Warbler"), ("Phylloscopus trochiloides", "Greenish Warbler")
    NF, VF = ("Eumyias albicaudatus", "Nilgiri Flycatcher"), ("Eumyias thalassinus", "Verditer Flycatcher")
    NR, WR = ("Sholicola major", "Nilgiri blue robin"), ("Sholicola albiventris", "White-bellied blue robin")
    LT, NL = ("Montecincla cachinnans", "Nilgiri laughingthrush"), ("Montecincla fairbanki", "Palani laughingthrush")
    PB, MB = ("Pycnonotus jocosus", "Red-whiskered Bulbul"), ("Hypsipetes ganeesa", "Square-tailed Bulbul")
    MWT = ("Myophonus horsfieldii", "Malabar Whistling Thrush")
    NP, PK = ("Anthus nilghiriensis", "Nilgiri Pipit"), ("Anthus rufulus", "Paddyfield Pipit")
    TAHR, SAMB = ("Nilgiritragus hylocrius", "Nilgiri tahr"), ("Rusa unicolor", "Sambar")
    LTM, BM = ("Macaca silenus", "lion-tailed macaque"), ("Macaca radiata", "bonnet macaque")
    LEO, TIG = ("Panthera pardus", "leopard"), ("Panthera tigris", "tiger")
    GAUR, ELE = ("Bos gaurus", "Gaur"), ("Elephas maximus", "Asian elephant")
    MART, CIV = ("Martes gwatkinsii", "Nilgiri Marten"), ("Paradoxurus hermaphroditus", "Asian Palm Civet")
    LANG = ("Semnopithecus johnii", "Nilgiri langur")
    out = [
        card("dawn_chorus", "audio", PB, 0.46, MB, [PB[0], MB[0], MWT[0]], 0.9, 0.12, 0.62,
             {"time_local": "05:48", "overlapping_callers_est": 7}),
        card("dawn_chorus", "audio", LT, 0.88, NL, [LT[0]], -0.2, 0.08, 0.71, {"time_local": "06:05", "overlapping_callers_est": 5}),
        card("dawn_chorus", "audio", MWT, 0.38, NR, [MWT[0], NR[0]], 1.3, 0.21, 0.55, {"time_local": "05:31", "overlapping_callers_est": 9}),
        card("dawn_chorus", "audio", NF, 0.24, PB, [], 2.6, 0.18, 0.44, {"time_local": "05:55", "overlapping_callers_est": 11}, nn=0),
        card("masking_noise", "audio", LT, 0.31, PB, [LT[0], PB[0]], 1.1, 0.83, 0.7, {"masking": "heavy rain"},
             likely_noise_source="rain"),
        card("masking_noise", "audio", MWT, 0.22, NF, [], 1.4, 0.91, 0.5, {"masking": "chainsaw"}, likely_noise_source="chainsaw"),
        card("masking_noise", "audio", NR, 0.57, WR, [NR[0], WR[0]], 0.7, 0.44, 0.66, {"masking": "light rain, partly masked"}),
        card("masking_noise", "audio", ("Hoplobatrachus tigerinus", "Indian Bullfrog"), 0.81, ("Euphlyctis cyanophlyctis", "Common skittering frog"),
             ["Hoplobatrachus tigerinus"], 0.1, 0.38, 0.4, {"masking": "stream water"}),
        card("ir_night_blur", "image", LEO, 0.41, TIG, [LEO[0], TIG[0]], 1.2, 0.0, 0.35, {"camera_mode": "IR night", "motion_blur": True}),
        card("ir_night_blur", "image", MART, 0.29, CIV, [], 2.4, 0.0, 0.3, {"camera_mode": "IR night", "motion_blur": True}, nn=0),
        card("ir_night_blur", "image", SAMB, 0.77, GAUR, [SAMB[0]], 0.4, 0.0, 0.6, {"camera_mode": "IR night", "motion_blur": False}),
        card("ir_night_blur", "image", CIV, 0.52, MART, [CIV[0], MART[0]], 1.6, 0.0, 0.45, {"camera_mode": "IR night", "motion_blur": True}),
        card("sister_species", "audio", GW, 0.51, GN, [GW[0], GN[0]], 0.6, 0.1, 0.5, {"note": "sister species, near-identical calls"}),
        card("sister_species", "audio", GN, 0.92, GW, [GN[0]], -0.4, 0.06, 0.52, {"note": "sister species, near-identical calls"}),
        card("sister_species", "image", NR, 0.48, WR, [NR[0], WR[0]], 0.9, 0.0, 0.58, {"note": "sister species, ranges meet at Palghat gap"}),
        card("sister_species", "audio", NF, 0.44, VF, [NF[0], VF[0]], 0.8, 0.14, 0.61, {"note": "similar song"}),
        card("missing_modality", "fused", NF, 0.83, VF, [NF[0]], 0.1, 0.07, 0.61, {"camera_status": "battery dead"},
             audio={"species": NF[0], "confidence": 0.83}, image=None),
        card("missing_modality", "fused", ELE, 0.9, GAUR, [ELE[0]], -0.1, 0.11, 0.5, {"microphone_status": "water damage"},
             audio=None, image={"species": ELE[0], "confidence": 0.9}),
        card("missing_modality", "fused", LANG, 0.47, LTM, [LANG[0], LTM[0]], 1.0, 0.09, 0.55, {"camera_status": "lens fogged"},
             audio={"species": LANG[0], "confidence": 0.47}, image=None),
        card("missing_modality", "fused", MWT, 0.19, NR, [], 2.9, 0.12, 0.5, {"camera_status": "triggered, empty frame"}, nn=0,
             audio={"species": MWT[0], "confidence": 0.19}, image=None),
        card("audio_image_conflict", "fused", LTM, 0.74, LANG, [LTM[0]], 0.3, 0.05, 0.4, {},
             audio={"species": LTM[0], "confidence": 0.74}, image={"species": LANG[0], "confidence": 0.81}, conflict=True),
        card("audio_image_conflict", "fused", TIG, 0.68, SAMB, [TIG[0]], 0.2, 0.09, 0.3, {"note": "alarm call of prey heard"},
             audio={"species": SAMB[0], "confidence": 0.68}, image={"species": TIG[0], "confidence": 0.77}, conflict=True),
        card("audio_image_conflict", "fused", GAUR, 0.8, ELE, [GAUR[0]], 0.0, 0.1, 0.6, {},
             audio={"species": ELE[0], "confidence": 0.72}, image={"species": GAUR[0], "confidence": 0.8}, conflict=True),
        card("audio_image_conflict", "fused", PB, 0.66, MART, [PB[0]], 0.5, 0.04, 0.7, {"note": "bird calling above a mammal"},
             audio={"species": PB[0], "confidence": 0.66}, image={"species": MART[0], "confidence": 0.7}, conflict=True),
        card("out_of_range_endemic", "audio", NP, 0.89, PK, [NP[0]], 0.2, 0.06, 0.004, {"elevation_m": 310}),
        card("out_of_range_endemic", "image", TAHR, 0.93, SAMB, [TAHR[0]], -0.3, 0.0, 0.009, {"elevation_m": 450}),
        card("out_of_range_endemic", "audio", LT, 0.58, NL, [LT[0], NL[0]], 0.8, 0.1, 0.02, {"elevation_m": 700}),
        card("out_of_range_endemic", "image", LTM, 0.86, BM, [LTM[0]], 0.1, 0.0, 0.011, {"site": "plantation edge, far from rainforest"}),
    ]
    return out


def finish(card):
    """Validate + canonicalise a card; recompute bucket; render the faithful reference answer."""
    from build_analyst_sft import SYSTEM, TH, explain, route_card
    t = card.get("top_prediction") or {}
    if not isinstance(t, dict) or not t.get("species"):
        return None
    t.setdefault("common_name", t["species"])
    t["calibrated_confidence"] = round(float(t.get("calibrated_confidence", t.get("confidence", 0))), 2)
    if not 0 <= t["calibrated_confidence"] <= 1:
        return None
    card["top_prediction"] = t
    card.setdefault("runner_up", None)
    ps = card.get("prediction_set_90")
    card["prediction_set_90"] = [s for s in ps if isinstance(s, str)] if isinstance(ps, list) else []
    for k, d in [("unfamiliarity_z", 0.0), ("noise_score", 0.0), ("geo_prior", 0.5)]:
        card[k] = round(float(card.get(k, d)), 3)
    card["unfamiliarity_threshold"] = TH.t_ood
    card.setdefault("species_facts", {})
    if not isinstance(card["species_facts"], dict):
        card["species_facts"] = {}
    card["nearest_known_examples"] = int(card.get("nearest_known_examples") or 0)
    if card.get("conflict") and not (isinstance(card.get("audio"), dict) and isinstance(card.get("image"), dict)):
        card["conflict"] = False
    for m in ("audio", "image"):
        v = card.get(m)
        if isinstance(v, dict) and not {"species", "confidence"} <= v.keys():
            return None
    card.pop("bucket", None)
    card["bucket"] = route_card(card)
    rng = np.random.default_rng(0)
    return {"prompt": SYSTEM + "\n\nEvidence card:\n" + json.dumps(card, ensure_ascii=False),
            "completion": explain(card, rng)}


def seed():
    rows = []
    for c in seeds():
        r = finish(c)
        r["edge_case"] = c["field_context"]["edge_case"]
        rows.append(r)
    D.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(SEED, index=False)
    print(len(df), "seed cards ->", SEED, df.edge_case.value_counts().to_dict())
    print(df.prompt.iloc[0][-700:], "\n", df.completion.iloc[0])


# ------------------------------------------------------------------ Adaption calls
INVENT_PROMPT = (
    "Hard, realistic field scenarios for an AI explainer used by wildlife researchers in the Nilgiris "
    "(Western Ghats, India). Each prompt is the instruction 'Explain the model's decision using ONLY the evidence "
    "card' followed by an evidence card as one JSON object with keys modality (audio/image/fused), top_prediction "
    "{species (scientific name of a real Nilgiris bird, mammal or frog), common_name, calibrated_confidence 0-1}, "
    "runner_up {species, common_name}, prediction_set_90 (list of scientific names), unfamiliarity_z, noise_score 0-1, "
    "geo_prior 0-1, nearest_known_examples, optional audio/image {species, confidence}, conflict, likely_noise_source, "
    "and field_context {edge_case, ...}. Cover these edge cases evenly: dawn chorus with many overlapping callers, "
    "rain or chainsaw masking the call, infrared night camera with motion blur, sister-species confusion such as "
    "Green Warbler vs Greenish Warbler, a missing camera or microphone, audio and camera disagreeing, and an endemic "
    "species detected far outside its elevation range. Each completion explains the decision in 2-4 plain sentences "
    "using only the card, then a 'Priority:' line (High/Medium/Low) and a 'Next step:' line.")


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
        except Exception as e:
            print("retry", i, type(e).__name__, str(e)[:300]); sys.stdout.flush()
            if i == tries - 1:
                raise
            time.sleep(min(60, 5 * 2 ** i))


def upload(c):
    st = load_state()
    if "seed_id" not in st:
        d = retry(c.datasets.upload_file, str(SEED), name="canopy-analyst-edge-seed", processing_mode="raw",
                  column_mapping={"prompt": "prompt", "completion": "completion"})
        st["seed_id"] = getattr(d, "dataset_id", None) or getattr(d, "id"); save_state(st)
    for _ in range(120):
        s = retry(c.datasets.get_status, st["seed_id"])
        print("seed upload:", s.status, s.row_count); sys.stdout.flush()
        if s.status in ("succeeded", "awaiting_input", "failed"):
            break
        time.sleep(15)
    return st


def estimate():
    c = client(); st = upload(c)
    qa = retry(c.datasets.augment, st["seed_id"], similar_rows=SIMILAR_ROWS, estimate=True)
    print("augment:", qa)
    qi = retry(c.datasets.invent, name="canopy-analyst-edge-invent", rows=INVENT_ROWS, dataset_prompt=INVENT_PROMPT,
               training_type="instruction_dataset", estimate=True)
    print("invent:", qi)
    st["estimate_augment"] = qa.model_dump(); st["estimate_invent"] = qi.model_dump(); save_state(st)
    return qa, qi


def wait_download(c, ds_id, path):
    while True:
        s = retry(c.datasets.get_status, ds_id)
        print(time.strftime("%H:%M:%S"), ds_id[:8], s.status, s.row_count, s.progress); sys.stdout.flush()
        if s.status in ("succeeded", "failed"):
            break
        time.sleep(45)
    body = retry(c.datasets.download, ds_id, file_format="csv")
    path.write_bytes(body.read())
    print("downloaded", path)
    return s


def run():
    c = client(); st = upload(c)
    if "augment" not in st or "invent" not in st:
        qa, qi = estimate(); st = load_state()
        if "augment" not in st and qa.estimated_credits_consumed <= MAX_CREDITS:
            r = retry(c.datasets.augment, st["seed_id"], similar_rows=SIMILAR_ROWS,
                      idempotency_key="canopy-edge-augment-1")
            st["augment"] = r.model_dump(); save_state(st); print(r)
        cr = getattr(qi, "estimated_credits", None) or getattr(qi, "estimated_credits_consumed", None)
        if "invent" not in st and cr is not None and cr <= MAX_CREDITS:
            r = retry(c.datasets.invent, name="canopy-analyst-edge-invent", rows=INVENT_ROWS,
                      dataset_prompt=INVENT_PROMPT, training_type="instruction_dataset",
                      idempotency_key="canopy-edge-invent-1")
            st["invent"] = r.model_dump(); save_state(st); print(r)
    if "augment" in st and st["augment"].get("dataset_id"):
        s = wait_download(c, st["augment"]["dataset_id"], AUG_OUT); st["augment_final"] = [s.status, s.row_count]
    if "invent" in st and st["invent"].get("id"):
        s = wait_download(c, st["invent"]["id"], INV_OUT); st["invent_final"] = [s.status, s.row_count]
    save_state(st)


# ------------------------------------------------------------------ fallback generator (Adaption augment/invent stalled)
PAIRS = {  # look-alike / sound-alike pairs that make each edge case hard
    "dawn_chorus": [("Pycnonotus jocosus", "Red-whiskered Bulbul", "Pycnonotus luteolus", "White-browed Bulbul"),
                    ("Dicrurus paradiseus", "Greater Racket-tailed Drongo", "Dicrurus aeneus", "Bronzed Drongo"),
                    ("Montecincla cachinnans", "Nilgiri laughingthrush", "Pellorneum ruficeps", "Puff-throated Babbler"),
                    ("Gracula indica", "Southern Hill Myna", "Acridotheres fuscus", "Jungle Myna"),
                    ("Psilopogon haemacephalus", "Coppersmith Barbet", "Ocyceros griseus", "Malabar Gray Hornbill"),
                    ("Myophonus horsfieldii", "Malabar Whistling-Thrush", "Turdus simillimus", "Indian Blackbird")],
    "masking_noise": [("Gallus sonneratii", "Gray Junglefowl", "Pavo cristatus", "Indian Peafowl"),
                      ("Pitta brachyura", "Indian Pitta", "Pellorneum ruficeps", "Puff-throated Babbler"),
                      ("Glaucidium radiatum", "Jungle Owlet", "Athene brama", "Spotted Owlet"),
                      ("Hoplobatrachus tigerinus", "Indian Bullfrog", "Euphlyctis cyanophlyctis", "Common skittering frog"),
                      ("Raorchestes tinniens", "Nilgiri Bubble-nest Frog", "Raorchestes signatus", "Boulenger's Bubble-Nest Frog")],
    "ir_night_blur": [("Panthera pardus", "leopard", "Panthera tigris", "tiger"),
                      ("Martes gwatkinsii", "Nilgiri Marten", "Paradoxurus hermaphroditus", "Asian Palm Civet"),
                      ("Rusa unicolor", "Sambar", "Bos gaurus", "Gaur"),
                      ("Paradoxurus hermaphroditus", "Asian Palm Civet", "Viverricula indica", "Small Indian Civet"),
                      ("Sus scrofa", "wild boar", "Rusa unicolor", "Sambar")],
    "sister_species": [("Phylloscopus nitidus", "Green Warbler", "Phylloscopus trochiloides", "Greenish Warbler"),
                       ("Phylloscopus trochiloides", "Greenish Warbler", "Phylloscopus nitidus", "Green Warbler"),
                       ("Sholicola major", "Nilgiri blue robin", "Sholicola albiventris", "White-bellied blue robin"),
                       ("Eumyias albicaudatus", "Nilgiri Flycatcher", "Eumyias thalassinus", "Verditer Flycatcher"),
                       ("Montecincla cachinnans", "Nilgiri laughingthrush", "Montecincla fairbanki", "Palani laughingthrush"),
                       ("Ardea cinerea", "Gray Heron", "Ardea purpurea", "Purple Heron"),
                       ("Dicaeum concolor", "Nilgiri Flowerpecker", "Dicaeum erythrorhynchos", "Pale-billed Flowerpecker")],
    "missing_modality": [("Eumyias albicaudatus", "Nilgiri Flycatcher", "Eumyias thalassinus", "Verditer Flycatcher"),
                         ("Elephas maximus", "Asian elephant", "Bos gaurus", "Gaur"),
                         ("Semnopithecus johnii", "Nilgiri langur", "Macaca silenus", "lion-tailed macaque"),
                         ("Gallus sonneratii", "Gray Junglefowl", "Pavo cristatus", "Indian Peafowl"),
                         ("Rusa unicolor", "Sambar", "Muntiacus muntjak", "Indian muntjac")],
    "audio_image_conflict": [("Macaca silenus", "lion-tailed macaque", "Semnopithecus johnii", "Nilgiri langur"),
                             ("Panthera tigris", "tiger", "Rusa unicolor", "Sambar"),
                             ("Bos gaurus", "Gaur", "Elephas maximus", "Asian elephant"),
                             ("Dicrurus paradiseus", "Greater Racket-tailed Drongo", "Panthera pardus", "leopard"),
                             ("Pavo cristatus", "Indian Peafowl", "Panthera pardus", "leopard")],
    "out_of_range_endemic": [("Anthus nilghiriensis", "Nilgiri Pipit", "Anthus rufulus", "Paddyfield Pipit"),
                             ("Nilgiritragus hylocrius", "Nilgiri tahr", "Rusa unicolor", "Sambar"),
                             ("Montecincla cachinnans", "Nilgiri laughingthrush", "Pellorneum ruficeps", "Puff-throated Babbler"),
                             ("Macaca silenus", "lion-tailed macaque", "Macaca radiata", "bonnet macaque"),
                             ("Sholicola major", "Nilgiri blue robin", "Turdus simillimus", "Indian Blackbird"),
                             ("Dicaeum concolor", "Nilgiri Flowerpecker", "Dicaeum erythrorhynchos", "Pale-billed Flowerpecker")],
}
NOISES = {"rain": "heavy rain", "chainsaw": "chainsaw", "vehicle engine": "passing jeep", "stream water": "stream water",
          "wind": "strong wind", "insect chorus": "cicada chorus"}


def variant(seed_card, case, rng):
    """New card from a seed: swap in another hard pair, jitter every number within the seed's regime."""
    from build_analyst_sft import facts_for
    from canopy.ecology import Ecology
    global _ECO
    try:
        _ECO
    except NameError:
        _ECO = Ecology.load()
    c = json.loads(json.dumps(seed_card))
    old_top, old_run = c["top_prediction"]["species"], (c.get("runner_up") or {}).get("species")
    s1, n1, s2, n2 = PAIRS[case][rng.integers(len(PAIRS[case]))]
    swap = {old_top: s1, old_run: s2}
    c["top_prediction"].update(species=s1, common_name=n1)
    c["runner_up"] = {"species": s2, "common_name": n2}
    c["prediction_set_90"] = list(dict.fromkeys(swap.get(x, x) for x in c["prediction_set_90"]))
    for m in ("audio", "image"):
        if isinstance(c.get(m), dict):
            c[m]["species"] = swap.get(c[m]["species"], c[m]["species"])
            c[m]["confidence"] = round(float(np.clip(c[m]["confidence"] + rng.normal(0, 0.05), 0.05, 0.99)), 2)
    j = lambda v, sd, lo, hi: round(float(np.clip(v + rng.normal(0, sd), lo, hi)), 2)
    c["top_prediction"]["calibrated_confidence"] = j(c["top_prediction"]["calibrated_confidence"], 0.06, 0.05, 0.99)
    if isinstance(c.get("audio"), dict) and c["audio"]["species"] == s1:
        c["audio"]["confidence"] = c["top_prediction"]["calibrated_confidence"]
    c["unfamiliarity_z"] = j(c["unfamiliarity_z"], 0.3, -1.5, 5)
    c["noise_score"] = j(c["noise_score"], 0.06, 0, 0.99)
    c["geo_prior"] = round(float(np.clip(c["geo_prior"] * rng.uniform(0.6, 1.4), 0.001, 1)), 3)
    c["nearest_known_examples"] = int(rng.integers(0, 4)) if c["nearest_known_examples"] else 0
    c["species_facts"] = facts_for(_ECO, s1)
    fc = c["field_context"]
    if "time_local" in fc:
        fc["time_local"] = f"05:{int(rng.integers(20, 59)):02d}"
        fc["overlapping_callers_est"] = int(rng.integers(4, 14))
    if "elevation_m" in fc:
        fc["elevation_m"] = int(rng.integers(150, 800))
    if c.get("likely_noise_source"):
        k = str(rng.choice(list(NOISES)))
        c["likely_noise_source"] = k
        fc["masking"] = NOISES[k]
    if "motion_blur" in fc:
        fc["motion_blur"] = bool(rng.random() < 0.7)
    return c


LLM_ASK = ("You design hard test cases for a wildlife-detection explainer in the Nilgiris (Western Ghats, India). "
           "Edge case: {case}. Here is an example evidence card:\n{example}\n\nWrite {n} NEW, different, realistic evidence "
           "cards for the same edge case, with the same keys and value types (real Nilgiris species, scientific + common "
           "names, numbers in the same ranges; vary species, confidences and field_context). Do NOT include a 'bucket' "
           "key. Output only a JSON array of {n} objects.")


def llm_variants(seeds_by_case, n=4, model="gemma-4-26b-a4b-it"):
    """Adaption responses API proposes extra scenario cards; each is re-validated by finish()."""
    from concurrent.futures import ThreadPoolExecutor
    c = client()

    def ask(item):
        case, ex = item
        try:
            r = retry(c.responses.create, model=model, input=LLM_ASK.format(case=case.replace("_", " "),
                      example=json.dumps(ex, ensure_ascii=False), n=n), max_output_tokens=3000, temperature=0.8, tries=3)
            txt = getattr(r, "output_text", None) or str(r)
            m = re.search(r"\[.*\]", txt, re.S)
            arr = json.loads(m.group(0)) if m else []
            return [(case, x) for x in arr if isinstance(x, dict)]
        except Exception as e:
            print("llm fail", case, type(e).__name__, str(e)[:150])
            return []
    items = [(case, cards[k]) for case, cards in seeds_by_case.items() for k in range(min(2, len(cards)))]
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(ask, items))
    return [x for r in res for x in r]


def generate(per_case=17, use_llm=True):
    """Fallback A4 set: 28 hand seeds + Adaption-LLM proposals + seeded variants, ~per_case cards per edge case."""
    rng = np.random.default_rng(42)
    by_case = {}
    for c in seeds():
        by_case.setdefault(c["field_context"]["edge_case"], []).append(c)
    rows = []
    for case, cards in by_case.items():
        for c in cards:
            rows.append({**finish(json.loads(json.dumps(c))), "edge_case": case, "origin": "seed"})
    llm = llm_variants(by_case) if use_llm else []
    n_llm = 0
    for case, c in llm:
        c.setdefault("field_context", {})
        if isinstance(c["field_context"], dict):
            c["field_context"]["edge_case"] = case
        try:
            f = finish(c)
        except (TypeError, ValueError, KeyError, AttributeError):
            f = None
        if f:
            rows.append({**f, "edge_case": case, "origin": "adaption_llm"}); n_llm += 1
    counts = pd.Series([r["edge_case"] for r in rows]).value_counts().to_dict()
    for case, cards in by_case.items():
        tries = 0
        while counts.get(case, 0) < per_case and tries < 200:
            tries += 1
            f = finish(variant(cards[rng.integers(len(cards))], case, rng))
            if f and f["prompt"] not in {r["prompt"] for r in rows}:
                rows.append({**f, "edge_case": case, "origin": "seeded_variant"}); counts[case] = counts.get(case, 0) + 1
    df = pd.DataFrame(rows).drop_duplicates("prompt")
    df.to_csv(EVAL, index=False)
    bucket = df.prompt.map(lambda p: json.loads(p.split("Evidence card:\n", 1)[1])["bucket"])
    stats = {"eval_rows": len(df), "llm_cards_proposed": len(llm), "llm_cards_valid": n_llm,
             "by_case": df.edge_case.value_counts().to_dict(), "by_origin": df.origin.value_counts().to_dict(),
             "by_bucket": bucket.value_counts().to_dict()}
    st = load_state(); st["generate"] = stats; save_state(st)
    print(json.dumps(stats, indent=1))



# ------------------------------------------------------------------ validate generated rows
def card_of(prompt):
    if not isinstance(prompt, str):
        return None
    txt = prompt.split("Evidence card:", 1)[-1]
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def case_of(c):
    fc = c.get("field_context") if isinstance(c.get("field_context"), dict) else {}
    e = str(fc.get("edge_case", "")).lower()
    for k in CASES:
        if k in e or k.split("_")[0] in e:
            return k
    s = json.dumps(c).lower()
    for k, pat in [("audio_image_conflict", '"conflict": true'), ("masking_noise", "rain|chainsaw|masking"),
                   ("ir_night_blur", "ir night|infrared|blur"), ("dawn_chorus", "dawn|chorus"),
                   ("out_of_range_endemic", "elevation_m"), ("missing_modality", '"image": null|"audio": null'),
                   ("sister_species", "sister|warbler")]:
        if re.search(pat, s):
            return k
    return "other"


def build():
    rows = [dict(r, origin="seed") for r in pd.read_csv(SEED).to_dict("records")]
    stats = {}
    for path, origin in [(AUG_OUT, "adaption_augment"), (INV_OUT, "adaption_invent")]:
        if not path.exists():
            continue
        g = pd.read_csv(path)
        pc = next((c for c in ("enhanced_prompt", "original_prompt", "prompt") if c in g and g[c].notna().any()), None)
        cc = next((c for c in ("enhanced_completion", "original_completion", "completion") if c in g and g[c].notna().any()), None)
        ok = 0
        for _, r in g.iterrows():
            c = card_of(r[pc]) if pc else None
            if c is None and pc != "prompt" and "original_prompt" in g:
                c = card_of(r.get("original_prompt"))
            if not c:
                continue
            try:
                f = finish(c)
            except (TypeError, ValueError, KeyError):
                f = None
            if not f:
                continue
            ok += 1
            rows.append({**f, "edge_case": case_of(c), "origin": origin,
                         "adaption_completion": r[cc] if cc else None})
        stats[origin] = {"rows_downloaded": len(g), "valid_cards": ok, "columns": list(g.columns)}
    df = pd.DataFrame(rows).drop_duplicates("prompt")
    df.to_csv(EVAL, index=False)
    stats["eval_rows"] = len(df)
    stats["by_case"] = df.edge_case.value_counts().to_dict()
    stats["by_origin"] = df.origin.value_counts().to_dict()
    stats["by_bucket"] = df.prompt.map(lambda p: json.loads(p.split("Evidence card:\n", 1)[1])["bucket"]).value_counts().to_dict()
    st = load_state(); st["build"] = stats; save_state(st)
    print(json.dumps(stats, indent=1))


def names_ok(prompt):
    """True when every species name in the card is on our checklists (LLM proposals sometimes invent names)."""
    from build_analyst_sft import known_species
    c = json.loads(prompt.split("Evidence card:\n", 1)[1])
    names = [c["top_prediction"]["species"], (c.get("runner_up") or {}).get("species"), *c["prediction_set_90"]]
    names += [c[m]["species"] for m in ("audio", "image") if isinstance(c.get(m), dict)]
    return all(n in known_species() for n in names if n)


def score():
    from adaption_baseline import score as sc
    res = {}
    for name, path in [("canopy-analyst LoRA", D / "edge_lora.csv"), ("Qwen3.5-2B base", D / "edge_base.csv")]:
        if not path.exists():
            continue
        df = pd.read_csv(path)
        if "edge_case" not in df:
            df = df.merge(pd.read_csv(EVAL)[["prompt", "edge_case", "origin"]], on="prompt", how="left")
        df["output"] = df["output"].fillna("")
        r = {"overall": sc(df, "output")}
        for k, g in df.groupby("edge_case"):
            r[k] = {kk: v for kk, v in sc(g, "output").items() if kk != "example_unsupported"}
        for k, g in df.groupby("origin"):
            r["origin:" + k] = {kk: v for kk, v in sc(g, "output").items() if kk != "example_unsupported"}
        g = df[df.prompt.map(names_ok)]
        r["subset:names_on_checklist"] = {kk: v for kk, v in sc(g, "output").items() if kk != "example_unsupported"}
        res[name] = r
    ev = pd.read_csv(EVAL)
    if "adaption_completion" in ev and ev.adaption_completion.notna().any():
        g = ev[ev.adaption_completion.notna()].copy()
        res["adaption generated answers (vs rule reference)"] = {
            kk: v for kk, v in sc(g, "adaption_completion").items() if kk != "example_unsupported"}
    (D / "a4_scores.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    {"seed": seed, "estimate": estimate, "run": run, "build": build, "generate": generate, "score": score}[sys.argv[1]]()
