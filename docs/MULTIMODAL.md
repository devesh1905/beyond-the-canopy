# Multimodal fusion: audio + photo

Script: `scripts/eval_multimodal.py` (stages `audio` → `fetch` → `image` → `eval`). Results: `outputs/multimodal_report.json`.

## Method

**Caveat first: these are synthetic pairs.** We have no recordings that come with a photo of the same animal. The
audio is BirdCLEF 2024 (Indian birds) and the only camera-trap photos are North American. So each held-out audio clip
of species S is paired with a random held-out photo of S. This measures what fusion does when both models look at
the same species. It does not measure real field conditions, where the photo and the call may come from different
animals and the camera may miss the bird.

- **Audio:** the same Perch 2.0 + LogitAdjustedLR head that `run_pipeline.py` trains, refit with the same data, seed,
  species hold-out and recordist-group split, plus the temperature calibration. The refit matches `outputs/audio`
  exactly: the same 3,412 `known_test` clips and the same 87.16% top-1 over 146 species.
- **Photos:** 730 GBIF occurrence photos (5 per species, all 146 species), 710 from iNaturalist research-grade
  observations, mostly from 2024–2026. Every one has a Creative Commons licence. They are resized to 512 px or less
  (30.5 MB) and stored in `data/multimodal_images/<species>/`, with `manifest.csv` recording each photo's licence,
  rights holder, source observation URL and image URL.
- **Image model:** BioCLIP 2 zero-shot over the same 146-name label space. The prompt is the project's fixed
  `canopy.image.make_prompt` template ("a photo of {common} ({scientific})."). Prompts are not tuned.
- **Splits:** per species, photo #1 is a *calibration* photo and photos #2–5 are *test* photos (584). Audio `cal`
  clips paired with calibration photos (4,947 pairs) tune exactly one number, the image weight in
  `canopy.fusion.fuse` (grid 0.1–2.0, audio weight fixed at 1). It came out at **1.25**. Test = audio `known_test`
  clips × test photos, re-paired with 10 random seeds (mean ± std reported).
- **Fusion:** `canopy.fusion.fuse` log-linear pooling. *Noise-gated* means that audio which the pipeline's own
  ESC-50 noise detector rejects (noise score ≥ 0.5, the same rule that routes clips to the `noise` bucket) is
  treated as a missing modality.

## Results (146 species, 3,412 test pairs, 10 pairing seeds)

| | top-1 | top-5 |
|---|---|---|
| Audio only | 87.2% | 96.2% |
| Image only (BioCLIP 2 zero-shot) | 90.2% ± 0.2 | 96.8% |
| **Fused (w_img = 1.25)** | **98.2% ± 0.2** | **99.8%** |
| Fused, equal weights | 98.3% | 99.8% |
| Fused, noise-gated | 98.2% | 99.8% |

Fused minus the best single modality (image) is **+8.1 top-1 points**, with a paired-bootstrap 95% CI of
[+7.2, +9.1]. The target "fused > best single" is met. Scored once per photo (584 test photos), image-only top-1 is
87.3%.

### Missing modality
`fuse()` simply drops an absent modality:
- Image missing → audio-only predictions: 87.2% top-1. The probabilities match audio-only to within 1.4e-4; the
  difference comes from the 1e-6 floor.
- Audio missing → image-only top-k: 90.3%. The top-1 is the same as image-only for 100% of pairs.
- Both missing → `{}`.

### Degraded modality (seed-0 pairing)

| Condition | n | audio | image | fused | fused, noise-gated |
|---|---|---|---|---|---|
| Audio replaced by a held-out ESC-50 noise clip (rain, engine, chainsaw …) | 3412 | 0.4% | 90.3% | 83.5% | **90.2%** (audio dropped for 99.0% of pairs) |
| Low-confidence audio (max p < 0.5) | 374 | 36.4% | 92.3% | **95.7%** | 95.7% |
| Photo Gaussian-blurred (radius 8) | 3412 | 87.2% | 38.1% | **89.8%** | 89.7% |
| Photo down-sampled to 24 px | 3412 | 87.2% | 19.2% | 87.1% | 87.1% |

Reading the table:
- **Ungated fusion is not robust to pure-noise audio.** Confident wrong audio costs about 7 points against image-only.
  The pipeline's existing noise gate recovers this almost exactly.
- With a blurred photo, fusion still beats the better single modality.
- With an unusable 24 px photo, fusion falls back to audio level. That is −0.03 points with the tuned weight;
  equal weights give 89.4%.
- **Stress clips:** 9 stress clips can be scored: clean, rain, chainsaw, engine and chorus variants of real recordings of 3 trained species (Prinia socialis
  is a held-out species, so its clips can't be scored). Audio alone gets 2 of the 9 wrong (rain 0 dB, chainsaw −5 dB).
  Fused with a photo, all 9 are correct. Caveat: the source recordings are in the audio training split.

### Conflict detection (seed 0, 3,412 matched vs 3,412 mismatched pairs)
Mismatched means audio of species A paired with a photo of a random other species B.

| `conflict()` threshold | matched (false alarm) | mismatched (caught) |
|---|---|---|
| 0.3 | 14.9% | 91.5% |
| 0.5 | 9.7% | 82.1% |
| **0.6 (default)** | **6.8%** | **76.8%** |
| 0.8 | 3.7% | 64.1% |

Dempster–Shafer conflict mass `ds_conflict`: mean 0.19 for matched pairs and 0.89 for mismatched pairs. As a
mismatch detector it has an AUROC of 0.966.

## Limitations
- Synthetic pairing means the two modalities' errors are independent by construction, which is the best case for
  fusion. Real co-located sensors would share failure modes such as dense canopy and night. The +8 point gain is an
  upper bound on what to expect in the field.
- The photos are clean, well-framed iNaturalist shots, not camera-trap frames. BioCLIP 2's training data
  (TreeOfLife-200M) also draws on iNaturalist/GBIF. We limited the query to recent (2024–2026) observations to
  reduce overlap but could not exclude it, so image-only accuracy is likely optimistic.
- All 146 species are birds. Mammal camera-trap fusion is untested.

## Image licences
All 730 photos are Creative Commons. By licence:

| Licence | Photos |
|---|---|
| CC BY-NC 4.0 | 627 |
| CC BY | 69 |
| CC BY-NC-SA | 15 |
| CC0 | 9 |
| CC BY-NC-ND | 6 |
| CC BY-ND | 3 |
| CC BY-SA | 1 |

Attribution (rights holder plus source observation URL) is in `data/multimodal_images/manifest.csv`. The photos are
used only for local evaluation. They are not committed or redistributed. NC licences rule out any commercial reuse
of the images themselves.
