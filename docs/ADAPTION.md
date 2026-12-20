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
