# Adaption Labs in Beyond the Canopy

How we use the Adaption platform (Improve / Invent / AutoScientist). Data files live in `data/adaption/`
(gitignored); the scripts that produce them are in `scripts/`.

## A1 · Adaption Improve: cleaning catalog metadata and annotations

Script: `scripts/adaption_clean_metadata.py` (`build` → `estimate` → `run` → `compare`).

**What went in.** 500 records sampled from `data/catalog.parquet`. We picked 300 BirdCLEF 2024 records,
200 of them over-sampled for mess: secondary-label eBird codes and multi-tag or odd free-text call `type` strings
such as `['+ call juvenile', 'song']` or `['mimicry/imitation']`. We added 125 Caltech Camera Traps records
(6 per raw word: `fox`, `badger`, `lizard`, `empty`…) and 75 ESC-50 noise clips (2 per category).
- *prompt*: the record's raw messy fields as JSON (eBird code, common name, raw type tags, secondary codes, CCT word,
  ESC-50 category), plus the target schema.
- *completion*: our current rule-based normalisation as strict JSON. It has 9 fields: `label`, `rank` and
  `taxon_class` from the BirdCLEF metadata or our GBIF match in `canopy/taxonomy.py`, then `is_noise`,
  `noise_category`, `vocalisation`, `sex`, `life_stage` and `secondary_species`. The last group comes from the
  loaders plus small rule tables in the script.

**Adaption job.** We uploaded in raw mode, then ran `datasets.adapt` (instruction_dataset, length `concise`,
`hallucination_mitigation` = web-search grounding, and a curator blueprint: "keep the reference values unless
clearly wrong").

| | |
|---|---|
| uploaded dataset | `e65f453a-02b1-49ec-9dab-af648e22a6d2` |
| adapt run / output dataset | `dataset-eaeca175-…-1797725632551` / `eaeca175-594e-45ce-ab8e-303176ab537e` |
| credits | **5** (quote 5, ~17 min; it actually took ~50 min, mostly queued) |
| rows | 500 records, which are 328 unique prompts (identical CCT/ESC-50 records collapse). 328 came back and 499/500 records parsed as JSON |

**Agreement with our rules** (per field, over 499 records):

| label | rank | taxon_class | is_noise | noise_category | vocalisation | sex | life_stage | secondary_species |
|---|---|---|---|---|---|---|---|---|
| 0.95 | 0.964 | 0.988 | 1.00 | 0.978 | 0.97 | 0.824 | 0.786 | 0.968 |

67.5% of records agree on all 9 fields. We triaged all 286 field disagreements (135 distinct patterns,
`clean_metadata_disagreements.csv`):

- **203 are style.** Most are `null` vs `"unknown"` for sex or life stage. A few are noise-vocabulary boundaries:
  `can_opening` filed as `domestic` or `human_activity`.
- **39 are real fixes** (11 distinct), and we will adopt them:
  - Outdated names in the BirdCLEF taxonomy: `Cuculus varius` → **Hierococcyx varius**,
    `Pycnonotus gularis` → **Rubigula gularis**, `Luscinia brunnea` → **Larvivora brunnea**, and
    `Muscicapa latirostris` → **Muscicapa dauurica** (latirostris is a synonym).
  - Wrong matches from our GBIF vernacular lookup on camera-trap words. CCT `opossum` had become *Philander
    opossum*, a Neotropical four-eyed opossum; it is now **Didelphis virginiana**. CCT `badger` (`Mustelidae`)
    is now **Taxidea taxus**, the only badger in the CCT region.
  - Rank and class convention: our `lizard` entry said rank CLASS and class `Squamata`. That comes from the
    current GBIF backbone, which drops Reptilia. Adaption gave the conventional rank **ORDER** in class
    **Reptilia**, which is what field ecologists expect.
  - Call-type parsing: our exact-token rules missed `'male call'` and `'+ call juvenile'`, which are both `call`.
- **19 are Adaption errors** (18 distinct), and we will not adopt them:
  - Secondary species: it swapped resolved eBird codes for other species (`Tringa nebularia` → *Ardea
    cinerea*, `Psilopogon haemacephalus` → *Accipiter cooperii*). It did resolve the unresolved code `bltmun1` →
    *Lonchura kelaarti* correctly, but in the same record it changed two correct names.
  - It added species to camera-trap rows that had none.
  - It invented `call` for recordings with empty type tags.
- **10 lose information.** It dropped our `other` marker for mimicry, duets and aberrant calls.
- **15 need review.** The main one is `fox` → *Vulpes vulpes*. Species level is plausible, but most CCT foxes
  are gray fox (*Urocyon*), so we keep the genus.

**Takeaway.** Adaption Improve is a good *auditor* for names and labels. It found 7 real label/rank fixes that
our rules and GBIF lookups had missed, including one wrong-continent species match. It should not be the
source of truth for secondary-species lists, where it hallucinates replacements. Not yet applied: the label fixes should go into
`canopy/taxonomy.py` `ALIASES` (`badger` → `Taxidea taxus`, `lizard` → `Squamata` at order level) and the cached
GBIF entries should be refreshed. Today `ALIASES` already maps `opossum` to `Didelphis virginiana`, but an older
cache entry still returns *Philander opossum*. Rule output stays the source of truth for secondary labels.

## A4 · Adaption Invent: synthetic edge cases for stress-testing the Canopy Analyst

Script: `scripts/adaption_edge_cases.py` (`seed` → `estimate` → `run` → `build`, or the fallback `generate`, then
`eval_local_analyst.py` ×2, then `score`).

**Goal.** Build hard, realistic evidence cards in the same format as `canopy_analyst_eval.csv` and check whether
the Adaption-trained explainer still behaves on them. The seven edge cases are:
- dawn-chorus overlap
- rain or chainsaw masking
- IR night blur
- sister-species confusion (Green vs Greenish Warbler, Nilgiri vs White-bellied Blue Robin…)
- a missing camera or microphone
- audio–image conflict
- an endemic species far outside its elevation range

**Seeds.** We hand-built 28 cards, 4 per edge case, with real Nilgiris species. Each card has a `field_context`
block (time, number of overlapping callers, masking source, camera mode, elevation…).
- The routing bucket is recomputed with the pipeline's own `route_card`.
- The reference answer is rendered by the same faithful template used for the A5 training data, so
  `adaption_baseline.score` applies unchanged.

**Adaption jobs (submitted, then stalled).**

| job | id | quote |
|---|---|---|
| seed upload (raw) | `5b770189-f198-40e8-a381-7352a0b33d5a` (28 rows, succeeded) | 0 |
| `datasets.augment(similar_rows=150)` | `b63e0252-394b-4ac0-96d0-ea4499133e2e` | 2 credits |
| `datasets.invent(rows=60, dataset_prompt=…)` → subdomains wildlife / birds / reptiles & amphibians | `830829cb-f77a-4d06-88b6-d6bbeebc5cce` | 6 credits |

Both jobs stayed at status `running` with no progress for more than 80 minutes. At the same time the A1 adapt
job was moving, but slowly: 0% for 45 min, then done in 6 min. Adaption's generation pipeline looked stalled
tonight. We left both jobs running server-side, uncancelled.

**Late outcome, 10:10 IST.**
- **invent failed** and produced no rows.
- **augment succeeded** with 178 rows (`data/adaption/edge_augment_out.csv`): our 28 originals plus 150
  `similar` rows. None of the 150 kept our evidence-card schema, so **0/150 passed validation** (`finish()`).
  - `top_prediction` became a plain string such as "Tiger Roar", and the confidence key changed.
  - `prediction_set_90`, `unfamiliarity_z`, `noise_score` and `geo_prior` were dropped.
  - The routing bucket became invented free text (`apex_predator`, `high_confidence_standard`…).
  - The completions do keep the Priority / Next step format (150/150).

The rows can't be routed or scored like the other cards, so they are **not** in the 119-card set below. They
are another sign that, for a strict structured format, generating from our own seeds with validation beats
style-similar generation. The account balance fell by 8.02 credits over A4: the two quotes
(probably reserved), plus about 0.02 for the LLM calls below.

**Fallback, still Adaption-assisted (`generate`).** This produced 119 cards, 17 per edge case:
- **28 hand seeds.**
- **56 cards proposed by Adaption's responses API** (`gemma-4-26b-a4b-it`). We made 14 calls (2 seed examples
  per case, 4 new cards each). All 56 passed schema validation and were re-routed and re-referenced. But only 9
  of 56 use names that are all on our species checklists. The rest include invented or foreign species
  (*Trogon borealis*, *Crocuta crocuta*, garbled binomials). They are still useful faithfulness traps, because the
  explainer has to repeat the card and not "correct" it, but we also report a checklist-only subset.
- **35 seeded variants.** These swap in another hard look-alike pair and jitter every number within the
  seed's regime.

The set splits into these buckets: 53 known, 38 uncertain, 18 noise, 10 possibly_new.

**Results.** Local RTX 4050, bf16, greedy, batch 4, `USE_HUB_KERNELS=NO`. The same scorer as A6
(`data/adaption/a4_scores.json`):

| model (119 edge cards) | faithful | format | decision | plain language | priority agrees |
|---|---|---|---|---|---|
| Qwen3.5-2B base (untrained) | 1.00 | 1.00 | 0.706 | 0.866 | 0.160 |
| **Canopy Analyst** (Qwen3.5-2B + Adaption AutoScientist LoRA) | 1.00 | 1.00 | **0.992** | **1.00** | **0.782** |

Per edge case (LoRA vs base): decision / priority agreement

| edge case | LoRA decision | base decision | LoRA priority | base priority |
|---|---|---|---|---|
| dawn chorus | 1.00 | 0.82 | 0.88 | 0.06 |
| rain / chainsaw masking | 1.00 | 1.00 | 0.94 | 0.41 |
| IR night blur | 1.00 | 0.94 | 0.88 | 0.12 |
| sister species | 1.00 | 0.71 | 0.76 | 0.00 |
| missing modality | 1.00 | 0.88 | **0.53** | 0.00 |
| audio–image conflict | 1.00 | 0.12 | 0.76 | 0.41 |
| out-of-range endemic | 0.94 | 0.47 | 0.71 | 0.12 |
| checklist-only subset (72) | 0.986 | 0.653 | 0.819 | 0.153 |

**What the stress test found.**
- The LoRA holds up out of distribution. It made no unsupported numbers or species on any card, including the
  invented-species traps, and it got 99% of decisions right. On audio–image conflicts the base model
  mis-states the decision 88% of the time.
- Its weak spot is **missing modality** (priority agrees 53%). The new `field_context` key (for example
  `"camera_status": "battery dead"`) pushes it to over-escalate a routine audio-only identification to
  "High: confident detection of an unexpected species". In one case it also invents a reason ("ecologically
  unusual … geo prior 0.61"). Every number is in the card, so the faithfulness metric cannot catch this. It is a
  *reasoning* hallucination, not a fact hallucination.
- Next step: add `field_context` cards, especially missing-modality cards, to the A5 training set and retrain.
  Also add a priority-consistency check to the scorer.

## Priority guardrail (post-hoc, `canopy/analyst_guard.py`)

The A4 stress test showed the LoRA can over-escalate priority when a free-text `field_context` note (for example
"battery dead") is present. `enforce_priority(text, card)` fixes this at inference time. It derives the priority band
from the card's own numbers (bucket, unfamiliarity z, cluster artefact flag, geo prior, audio-image conflict) with the
same rules as the SFT reference answers, ignores `field_context`, and rewrites only the `Priority:` line when the
level differs; the explanation is untouched. `eval_local_analyst.py --guard` (default on) applies it and also scores the
raw outputs (`--rescore CSV` re-scores saved outputs without a GPU). Tests: `tests/test_analyst_guard.py`.

| LoRA v1 | A6 (160) priority | A4 (119) priority | A4 missing-modality priority | faithful / decision |
|---|---|---|---|---|
| raw | 0.938 | 0.782 | 0.529 | 1.00 / 0.992 (A4), 1.00 / 1.00 (A6) |
| + guard | 1.000 | 1.000 | 1.000 | unchanged |

Caveat: the guard reproduces the reference rules, so a priority agreement of 1.0 is by construction. It shows that
the model's wording is unchanged and that the stated priority can no longer be moved by free text; it does not measure
new reasoning ability. The v2 retrain (A5 v2, field_context rows in the SFT set) is the model-side fix.

## A5 v2: retrain with field_context rows

**What changed.** The A5 SFT set gets 220 extra rows with free-text `field_context` notes (`build_analyst_sft.py
--extend-from data/adaption/v1 --fc-rows 220`): dead or flat batteries, fogged lenses, SD/firmware faults, muted or
wet microphones, maintenance visits, moved recorders, weather. A missing camera or microphone appears in the majority
of them. The reference priority still follows the evidence only (96 routine confident IDs stay Low, 41 of them
audio-only with a dead camera). New rows exclude every A6 eval prompt, every A4 eval prompt and every species in the A4
eval cards; the A6 eval file is byte-identical to v1. Train set: 1440 + 220 = 1660 rows.

**Run.** Raw upload (dataset `1660 rows`, `processing_mode="raw"`), then AutoScientist, same settings as v1
(`Qwen/Qwen3.5-2B`, instruction/instruction). Run id `f33f11f8-2708-4a58-881c-416b680e40f5`, started about 08:06 on
20 Dec, status `succeeded` at about 09:33 with 2/3 iterations, best win rate 0.724 (v1: 0.723). It sat at iteration 0
for about 80 minutes and then completed, so a long apparent stall is not a failure. The SDK has no credit quote for
AutoScientist and no balance call, so credits are not recorded here. Script: `scripts/adaption_retrain_analyst.py`.
LoRA in `models/canopy_analyst_v2/` (v1 kept in `models/canopy_analyst/`).

**Results** (local RTX 4050, greedy, no guardrail, same scorer):

| | A6 faithful | A6 decision | A6 plain | A6 priority | A4 faithful | A4 decision | A4 priority | A4 missing-modality priority |
|---|---|---|---|---|---|---|---|---|
| v1 | 1.00 | 1.00 | 1.00 | 0.938 | 1.00 | 0.992 | 0.782 | 0.529 |
| v2 | 1.00 | 1.00 | 1.00 | 0.919 | 0.998 | 0.992 | 0.950 | 0.941 |

v2 fixes the weak spot (missing-modality priority 0.53 to 0.94, A4 overall 0.78 to 0.95) and lifts every other
edge case except audio-image conflict and sister species (see `a4_scores.json`). It is 3 cards lower than v1 on A6
priority (0.919 vs 0.938), and one A4 out-of-range card has an unsupported number (A4 faithfulness 0.998). By the
pre-agreed rule (v2 at least as good on A6) v2 is therefore **not made the default**; v1 stays the default and v2 is
selected with `--adapter models/canopy_analyst_v2`. With the priority guardrail on, both models score 1.0 on priority.

## A5 v2 (Kaggle T4): same data, trained outside Adaption

**Why.** At about 08:41 the AutoScientist v2 run still showed iteration 0, so a fallback was started in parallel.
This LoRA was trained on a free Kaggle T4, **not on Adaption**. The training data (1660 rows, v1 + 220 `field_context`
rows) was built for Adaption and uploaded to it; AutoScientist later did finish (see above), so this is an extra
candidate, not a replacement for that run.

**Run.** Kernel `devesh1905/canopy-analyst-v2-lora` (private, T4, `kaggle/analyst_v2/train_analyst_v2.py`) on the
private dataset `devesh1905/canopy-analyst-sft-v2` (the exact `data/adaption/canopy_analyst_train.csv`). Same
hyperparameters as the AutoScientist winner: LoRA r=16, alpha 32, dropout 0.05, all attention and MLP projections of the
language model, 3 epochs, lr 1e-4 cosine, completion-only loss, Qwen3.5 chat template with thinking off. Differences:
fp16 autocast with fp32 LoRA weights (the T4 has no bf16), effective batch 16, max length 524 tokens, 312 optimizer
steps. Training took 2612 s (44 min); Kaggle's queue was empty. Adapter keys are identical to v1, so it loads with
`eval_local_analyst.py --adapter models/canopy_analyst_v2_kaggle/canopy_analyst_v2` (gitignored).

**Results** (local RTX 4050, greedy, **no guardrail**, same scorer; `scripts/compare_analyst_adapters.py`):

| | A6 faithful | A6 decision | A6 plain | A6 priority | A4 faithful | A4 decision | A4 priority | A4 missing-modality priority |
|---|---|---|---|---|---|---|---|---|
| v1 (AutoScientist) | 1.00 | 1.00 | 1.00 | 0.938 | 1.00 | 0.992 | 0.782 | 0.529 |
| v2 (AutoScientist) | 1.00 | 1.00 | 1.00 | 0.919 | 0.992 | 0.992 | 0.950 | 0.941 |
| v2 (Kaggle T4) | 1.00 | 1.00 | 1.00 | 1.000 | 1.00 | 0.992 | 0.983 | 1.000 |

**Decision.** The Kaggle v2 meets the pre-agreed rule (A6 at least as good as v1, missing-modality priority improved),
so it is the preferred adapter. One caveat: single run, single seed, and 160/119 cards, so the 0.919 vs 1.000 A6
priority gap between the two v2 models is a few cards. The priority guardrail stays on regardless.
