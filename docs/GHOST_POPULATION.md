# The Ghost Population (12th-hour bonus mission)

**Question:** which species are truly disappearing, and which are only no longer being detected?

**Answer, on the 60 BLIND sites:** the raw record shows 181 losses between W0 and W3. Of those, the model supports 110 (72 confirmed, 38 probable), marks 45 as ghosts, where the species went quiet but no real loss is likely, and leaves 26 unresolved. It also finds 13 losses the raw record missed (6 confirmed, 7 probable).

| Region | Raw change | Corrected change | What misled the record |
|---|---|---|---|
| Central | -22 points | -14 points | Camera time fell 69% from W2 |
| North | -29 points | -11 points | Recorder time fell 65%, camera time 41% |
| South | +1 point | -4 points | Every survey moved to firmware F2, which more than doubles false alarms (3.9% to 8.8%) |

Changes are in the share of site and species pairs occupied, W0 to W3. Central has the largest real decline, led by SP01 and SP07.

## Run it

Offline, CPU only, one to two minutes. Unzip the mission datasets into `data/ps2/`, then:

```
uv run python scripts/run_ghost.py
cd web && npm run dev      # http://localhost:3007/ghost
```

## Method

1. **Clean.** Text labels, duplicates, percentages in the score column and impossible values are repaired, and every repair is counted in `summary.json`. The 443 surveys that ran for 0 minutes are dropped: a dead recorder is not an absence.
2. **Weigh each survey.** Two models, fitted on CAL sites, give the chance of a detection when the species is present and when it is absent, given active minutes, noise, obstruction, rain, time of day, firmware and how suited the species is to that sensor. Their ratio is the evidence. A silent short survey counts for little; an F2 detection counts for less than an F1 one.
3. **Join the waves.** For each site and species, all 16 possible presence histories over W0 to W3 are scored, combining survey evidence with the chance of arriving or staying given habitat. This gives presence in every wave and the chance of a loss directly.
4. **Learn from sites without answers.** The BLIND surveys then refine both models: presence is estimated there, and the models are refitted on known and estimated sites together, twice. No BLIND label exists or is used.
5. **Uncertainty.** 100 refits on resampled CAL sites give 90% ranges. They cover uncertainty in the fitted model, not every possible error.
6. **Choose sites.** Each site is worth the information a visit should give about whether losses happened, times conservation weight. An exact optimiser picks the best set within 30 units and at least two sites per region.

**Verdicts:** confirmed loss is a chance of at least 80%, probable 50 to 80%, unresolved 20 to 50%. A ghost loss is a raw loss with a chance under 20%.

## How well it works

60 CAL sites, five folds split by site, so each is predicted by a model that never saw its answers (its surveys are used, as BLIND surveys are in the final run). "Raw" counts a species as present with two or more detections in a wave, the best simple cut-off on CAL.

| | Raw | Model |
|---|---|---|
| Presence called correctly | 82.5% | **92.5%** |
| Called losses that were real | 51.8% | **76.3%** |
| Real losses found | 71.3% | **73.3%** |

- Presence AUROC 0.979, loss AUROC 0.952. Calibration error 0.008.
- By verdict: 49 of 54 confirmed losses were real, 25 of 43 probable ones, and 32 of 34 ghost losses were correctly dismissed.
- Trained without a whole region and tested on it: presence AUROC 0.973 to 0.985.

## Field plan

16 sites, exactly 30 units: Central 5, North 7, South 4 (`site_selection.csv`). The plan is worth 2.5 times the average random plan. Only BLIND sites are candidates, because CAL truth is already known. SITE-088 is the one marginal pick: 62% of refitted models chose it.

## Files in `submission/ghost/`

| File | Contents |
|---|---|
| `occupancy_probabilities.csv` | Presence probability, 90% range and uncertainty for every site, species and wave |
| `species_verdicts.csv` | Loss and gain probabilities, verdict and raw detections for every site and species |
| `site_selection.csv` | The 16 chosen sites and which species to check first |
| `all_candidate_sites.csv` | Every BLIND site with its value and cost |
| `region_species_priorities.csv` | Regions and species ranked for investigation |
| `summary.json` | Validation, cleaning log and plan |

The mission brief gives no submission format, so these column names are ours.

## Limits

- "Loss" means present in W0 and absent in W3. Species lost after arriving in W1 or W2 are in the `p_lost_since_any_wave` column.
- The model misses about 3 in 10 real losses. Probable losses are leads, not findings.
- Site value assumes a field visit settles whether the species is there now.
- The detector data is synthetic, supplied with the mission. The rest of the platform uses real recordings and photos.
