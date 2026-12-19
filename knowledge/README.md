# Nilgiris Species Knowledge Table

Source-grounded reference table of **370 Nilgiris (Western Ghats, India) vertebrate species** built for **Beyond the Canopy**:
- **Ecology checks:** plausibility of species detections by habitat, elevation, endemism, and seasonality.
- **BioCLIP 2 prompts:** concise visual field marks for image-model text conditioning.
- **Adaption Labs input:** structured, cited biodiversity table for dataset adaptation and expansion.

## Files
- `knowledge/species_list.csv` — reproducible selection of 370 target species (`--select`).
- `knowledge/nilgiris_species.csv` — populated knowledge table (UTF-8, 21 columns, 370 rows).
- `scripts/build_knowledge.py` — selection, source fetcher/parser, and schema validator (`--select`, `--build`, `--parse-only`, `--validate`).

## Selection rule
Generated reproducibly by `python scripts/build_knowledge.py --select` as the union of:
1. All **Amphibia**, **Mammalia**, and **Squamata** species in `data/gbif/nilgiris_checklist.csv` with `n_occ >= 3`.
2. All **BirdCLEF 2024** species (`data/birdclef2024/train_metadata.csv`, column `scientific_name`) present in the GBIF checklist.
3. Top **Aves** by GBIF record count to fill up to at least 300 total species (the union above already reaches 370).
4. **15 must-have flagship/endemic species**, even if absent from GBIF (`gbif_n_records = 0`): *Nilgiritragus hylocrius*, *Semnopithecus johnii*, *Martes gwatkinsii*, *Eumyias albicaudatus*, *Montecincla cachinnans*, *Sholicola major*, *Anthus nilghiriensis*, *Columba elphinstonii*, *Macaca silenus*, *Panthera tigris*, *Elephas maximus*, *Bos gaurus*, *Raorchestes tinniens*, *Nyctibatrachus indraneili*, *Calotes grandisquamis*.

`Insecta` are excluded.

## Sources & provenance
Every non-empty factual field is extracted conservatively from authoritative sources fetched during `--build` (cached locally outside git):
- **GBIF Species API** (`https://api.gbif.org/v1/species/match`) — taxonomy (`family`, accepted usage key).
- **IUCN Red List via GBIF** (`https://api.gbif.org/v1/species/{usageKey}/iucnRedListCategory`) — `iucn_status` and `iucnredlist.org` species URLs.
- **English Wikipedia** (REST summary API + MediaWiki `prop=revisions` full-article wikitext, stripped to plain text) — endemism, habitats, elevation range, activity pattern, migratory status, vocalization, and field-mark descriptions.
- **Wikidata `P141`** — fallback IUCN status when GBIF lacks a Red List mapping.

No facts are invented or hardcoded; fields unsupported by the fetched source text are left empty.

## Column definitions (`nilgiris_species.csv`)
| Column | Type / allowed values | Description |
|---|---|---|
| `scientific_name` | binomial string | GBIF accepted scientific name |
| `common_name` | string | English common name |
| `group` | `Aves` / `Mammalia` / `Amphibia` / `Squamata` | Taxonomic class/group |
| `family` | string | Taxonomic family |
| `gbif_n_records` | int | Record count from `nilgiris_checklist.csv` (`0` if must-have absent) |
| `in_birdclef2024` | `true` / `false` | Whether the species appears in BirdCLEF 2024 |
| `endemic` | `nilgiris` / `western_ghats` / `india` / `none` | Endemism range stated in source text |
| `iucn_status` | `LC` / `NT` / `VU` / `EN` / `CR` / `DD` / `NE` | IUCN Red List category |
| `habitats` | `;`-separated enum | Subset of `shola_forest`, `montane_grassland`, `evergreen_forest`, `moist_deciduous`, `dry_deciduous`, `scrub`, `plantation`, `wetland_riparian`, `rocky_cliff`, `urban_village` |
| `elev_min_m`, `elev_max_m` | int (m) | Elevation bounds where explicitly stated (`elev_min_m <= elev_max_m`) |
| `active_time` | `diurnal` / `nocturnal` / `crepuscular` / `cathemeral` | Diel activity pattern |
| `active_months` | `;`-separated ints `1`–`12` | Months of heightened detectability or migrant presence (empty for year-round residents) |
| `migratory_status` | `resident` / `winter_migrant` / `summer_migrant` / `passage` | Movement pattern |
| `vocal` | `true` / `false` | Detectable by sound |
| `call_description` | string | One-sentence vocalization summary from source text (empty if unavailable/non-vocal) |
| `visual_description` | string | One-sentence field-mark description from source text |
| `similar_species` | `;`-separated binomials | Other checklist species explicitly mentioned/compared in source text |
| `sensitive` | `true` / `false` | `true` for `VU`/`EN`/`CR` or poaching-prone taxa (dashboard masks exact coordinates) |
| `sources` | `;`-separated URLs | Source URLs actually fetched for the row |
| `confidence` | `high` / `medium` / `low` | Completeness/corroboration score (`289` high, `60` medium, `21` low) |

## Coverage stats
From `python scripts/build_knowledge.py --validate` (**370 rows — VALIDATION PASSED**):

**By group:**
- `Aves`: 163 (160 in BirdCLEF 2024)
- `Squamata`: 94
- `Mammalia`: 61
- `Amphibia`: 52

**Sensitive taxa (`sensitive=true`):** 44 / 370 (11.9%)  
**Confidence:** `high` = 289 (78.1%), `medium` = 60 (16.2%), `low` = 21 (5.7%)

**Non-empty cells per column:**
| Column | Filled | Coverage |
|---|---|---|
| `scientific_name` | 370/370 | 100.0% |
| `common_name` | 364/370 | 98.4% |
| `group` | 370/370 | 100.0% |
| `family` | 370/370 | 100.0% |
| `gbif_n_records` | 370/370 | 100.0% |
| `in_birdclef2024` | 370/370 | 100.0% |
| `endemic` | 305/370 | 82.4% |
| `iucn_status` | 369/370 | 99.7% |
| `habitats` | 297/370 | 80.3% |
| `elev_min_m` | 18/370 | 4.9% |
| `elev_max_m` | 22/370 | 5.9% |
| `active_time` | 73/370 | 19.7% |
| `active_months` | 40/370 | 10.8% |
| `migratory_status` | 269/370 | 72.7% |
| `vocal` | 197/370 | 53.2% |
| `call_description` | 143/370 | 38.6% |
| `visual_description` | 349/370 | 94.3% |
| `similar_species` | 34/370 | 9.2% |
| `sensitive` | 370/370 | 100.0% |
| `sources` | 370/370 | 100.0% |
| `confidence` | 370/370 | 100.0% |

## Known gaps
- **Elevation (`elev_min_m` 4.9%, `elev_max_m` 5.9%):** English Wikipedia often omits numeric meter ranges for Indian herps and birds; filling these reliably requires dedicated sources such as eBird/Birds of the World, AmphibiaWeb, or Reptile Database.
- **Activity time (`19.7%`) and months (`10.8%`):** Most resident species do not list a narrow seasonal month window; diel activity (`diurnal`/`nocturnal`/`crepuscular`) is frequently unstated in short Wikipedia stubs (especially for `Squamata` and `Amphibia`).
- **Short/missing Wikipedia articles:** Several recently described or narrowly endemic Western Ghats frogs and reptiles (e.g., `Pseudophilautus wynaadensis`, `Raorchestes ochlandrae`, `Minervarya nilagirica`, `Micrixalus saxicola`, `Ichthyophis beddomei`) have stub or missing English Wikipedia pages, leaving `habitats` and `endemic` blank on those rows rather than guessing.
- **Non-avian vocalizations (`call_description` 38.6%):** Bioacoustic call descriptions are much better documented for birds than for amphibians and mammals.
- **Single missing `iucn_status` (369/370):** One taxon lacked an IUCN Red List code in both GBIF and Wikidata `P141`.
- **Similar species (`9.2%`):** Currently captures only other checklist species explicitly referenced by scientific binomial in the fetched Wikipedia article.

## Reproduce
```powershell
python scripts/build_knowledge.py --select
python scripts/build_knowledge.py --build --validate
```
To re-parse from the local cache without hitting HTTP endpoints:
```powershell
python scripts/build_knowledge.py --parse-only --validate
```
