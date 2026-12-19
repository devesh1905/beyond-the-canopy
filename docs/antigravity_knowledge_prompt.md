# Prompt for Antigravity: Nilgiris species knowledge table

Paste everything below the line into Antigravity, opened on `D:\Downloads\Ooty hacks-dashboard`.

---

New task, the same repository, and a new branch. You are building the **Nilgiris species knowledge table** for "Beyond the Canopy". It is our biodiversity AI for the Nilgiris (Western Ghats, India). The table is used in three places:
- **Ecology checks:** is this species plausible at this place, elevation and time?
- **Text prompts for the image model** (BioCLIP 2).
- **Input to Adaption Labs** (dataset adapt / expand), which is judged.

## Rules
1. Run `git fetch origin`, then `git switch -c knowledge origin/main`. Your dashboard work is already pushed, so it is safe. Never touch `main` or `dashboard`, never force-push, and never edit anything in `D:\Downloads\Ooty hacks` (another AI works there).
2. Create or edit **only**: `knowledge/` (new folder) and `scripts/build_knowledge.py`.
3. Read these inputs **read-only**:
   - `D:\Downloads\Ooty hacks\data\gbif\nilgiris_checklist.csv`: 1,830 GBIF species recorded in the Nilgiris bounding box (10.75–12.0 N, 76.0–77.25 E), with record counts and month histograms. Inspect its columns first.
   - `D:\Downloads\Ooty hacks\data\birdclef2024\train_metadata.csv`: the 182 BirdCLEF 2024 bird species (Western Ghats). Column `scientific_name`.
4. **Never invent facts.** Every non-empty factual field must come from a source you actually opened, such as IUCN Red List, eBird, Birds of the World, the Animal Diversity Web, AmphibiaWeb, the Reptile Database, the Wikipedia species page, a Kerala/TN forest department page, or a published checklist. Put source URLs in `sources`. If you can't find a value, leave it empty and set `confidence` lower. An empty cell is fine. A made-up cell would make the project fail its review.
5. Commit on branch `knowledge` when done. Then **try** `git push -u origin knowledge`. If it fails with a TLS or certificate error, just say so; Claude will push it.

## Which species (aim for about 300)
`scripts/build_knowledge.py` selects them reproducibly. Take the union of:
- every **Amphibia, Mammalia and Squamata** species in the GBIF checklist with at least 3 records;
- every **BirdCLEF 2024** species that also appears in the GBIF checklist;
- the top **Aves** by GBIF record count, to fill up to about 300 total;
- these must-haves, even if missing from GBIF:
  - *Nilgiritragus hylocrius* (Nilgiri tahr)
  - *Semnopithecus johnii* (Nilgiri langur)
  - *Martes gwatkinsii* (Nilgiri marten)
  - *Eumyias albicaudatus* (Nilgiri flycatcher)
  - *Montecincla cachinnans* (Nilgiri laughingthrush)
  - *Sholicola major* (Nilgiri blue robin)
  - *Anthus nilghiriensis* (Nilgiri pipit)
  - *Columba elphinstonii* (Nilgiri wood pigeon)
  - *Macaca silenus* (lion-tailed macaque)
  - *Panthera tigris*, *Elephas maximus*, *Bos gaurus*
  - *Raorchestes tinniens*, *Nyctibatrachus indraneili*
  - *Calotes grandisquamis*

Skip Insecta.

## Output: `knowledge/nilgiris_species.csv` (one row per species, UTF-8)
| column | type / allowed values |
|---|---|
| scientific_name | GBIF accepted name, binomial |
| common_name | English |
| group | Aves / Mammalia / Amphibia / Squamata |
| family | |
| gbif_n_records | int, taken from the checklist (0 if a must-have was missing) |
| in_birdclef2024 | true/false |
| endemic | `nilgiris` / `western_ghats` / `india` / `none` |
| iucn_status | LC / NT / VU / EN / CR / DD / NE |
| habitats | `;`-separated from: shola_forest, montane_grassland, evergreen_forest, moist_deciduous, dry_deciduous, scrub, plantation, wetland_riparian, rocky_cliff, urban_village |
| elev_min_m, elev_max_m | int, for India or the Western Ghats if known |
| active_time | diurnal / nocturnal / crepuscular / cathemeral |
| active_months | `;`-separated 1–12 for when it is detectable, e.g. breeding call season or migrant presence. Empty if it is resident all year |
| migratory_status | resident / winter_migrant / summer_migrant / passage |
| vocal | true/false (is it detectable by sound?) |
| call_description | one sentence, e.g. "loud descending whistled 'pee-pee-pee'". Empty if not vocal |
| visual_description | one sentence of field marks useful in camera-trap or field photos |
| similar_species | `;`-separated scientific names it is confused with |
| sensitive | true if threatened (VU/EN/CR) or poaching-prone, so the dashboard hides its exact coordinates |
| sources | `;`-separated URLs |
| confidence | high / medium / low |

Also write `knowledge/README.md` with the selection rule, column definitions, coverage stats (number of species by group, and % of non-empty cells per column), and any known gaps.

## Working method
1. Write `scripts/build_knowledge.py`. Running it with `--select` writes `knowledge/species_list.csv` (the selection). Running it with `--validate` checks `nilgiris_species.csv` against the schema: allowed values, elevation min ≤ max, months 1–12, no duplicate names, every filled row has at least one source. It prints coverage stats.
2. Fill the table in batches of about 25 species, saving after each batch so nothing is lost. Do the 15 must-haves and the endemics first.
3. Run `--validate` until it passes.

## Done when
`python scripts/build_knowledge.py --validate` passes and there are at least 250 rows, with at least 80% of rows having `habitats`, `iucn_status` and `endemic` filled. Commit on `knowledge`. Finish with a short summary of the row counts, coverage, the hardest gaps, and whether the push worked.
