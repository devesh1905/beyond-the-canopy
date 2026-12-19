# Prompt for Antigravity: BirdNET embeddings and Nilgiris location prior

Paste everything below the line into Antigravity, opened on `D:\Downloads\Ooty hacks-dashboard`.

---

New task, same repo, new branch. You're adding **BirdNET** as a second audio model for "Beyond the Canopy". It's our biodiversity AI for the Nilgiris (Western Ghats). BirdNET gives us three things:
1. A second embedding of each clip, to compare against Perch 2.0.
2. Explicit **non-animal classes** (human voice, engine, gun, dog, rain, etc.) for our noise score.
3. Its **location/season model**, which gives the probability of each species being present at a lat/lon in a given week. This is our ecological "geo prior".

## Rules
1. Commit what's currently in this folder, then `git switch -c birdnet main`. Use the local `main` ref; `git fetch` fails here with a TLS error, which is fine. Never touch `main`, `dashboard` or `knowledge`, and never force-push.
2. Create or edit **only**: `scripts/embed_birdnet.py`, `scripts/birdnet_geo_prior.py`, `knowledge/birdnet_geo_prior.csv`, `docs/BIRDNET.md`. Write outputs to `D:\Downloads\Ooty hacks-dashboard\outputs\birdnet\`.
3. Read audio **read-only** from the other folder: `D:\Downloads\Ooty hacks\data\birdclef2024\train_audio\<species>\*.ogg` (a growing subset, about 25 clips per species when complete) and `D:\Downloads\Ooty hacks\data\esc50\audio\*.wav` (may still be downloading; skip it if missing). Never write in `D:\Downloads\Ooty hacks`.
4. Use the newest BirdNET you can **actually install and run** on Windows CPU. Check first: BirdNET+ V3 if a pip-installable or downloadable release exists; otherwise **BirdNET Analyzer v2.4** (the `birdnet` or `birdnetlib` pip package, TFLite, 6,522 classes, 1,024-d embeddings, plus its meta-model for location and week). Write which version you used and why in `docs/BIRDNET.md`. Keep installs small (under 500 MB), put them in a new venv at `.venv-birdnet` in this folder, and report the sizes.
5. Commit on `birdnet`, then try `git push -u origin birdnet`. If TLS fails again, just say so; Claude will push it.

## Part A: `scripts/birdnet_geo_prior.py` (do this first; it doesn't need any audio)
For 4 Nilgiris points (Ooty 11.41, 76.70 · Mudumalai 11.56, 76.55 · Avalanche 11.28, 76.60 · Silent Valley edge 11.13, 76.43) and all 48 BirdNET weeks, run the location model. Write `knowledge/birdnet_geo_prior.csv` with columns `scientific_name, common_name, week, site, p` (keep p ≥ 0.01), plus a per-species summary `scientific_name, p_max, p_mean, weeks_present (p≥0.03)`. Print how many species of `knowledge/nilgiris_species.csv` and of the BirdCLEF 2024 list are covered.

## Part B: `scripts/embed_birdnet.py`
- For every `.ogg` clip: 3-second BirdNET windows (its native size). Use the first 30 s of each clip.
- Write `outputs/birdnet/birdnet_train.parquet` with columns `obs_id` (exactly `birdclef2024:<species>/<file>.ogg`, the same ids as our catalog), `start_s`, `emb` (list of float16), `top5_labels`, `top5_p`, `nonbio_score`. `nonbio_score` is the summed probability of BirdNET's non-animal classes (Human vocal, Human non-vocal, Human whistle, Engine, Siren, Gun, Power tools, Fireworks, Noise, Environmental, Dog, etc.). List exactly which ones in `docs/BIRDNET.md`.
- Do the same for ESC-50 non-animal clips → `outputs/birdnet/birdnet_esc50.parquet`, with obs_id `esc50:<file>.wav`. Skip ESC-50 categories dog, rooster, pig, cow, frog, cat, hen, insects, sheep, crow, crickets, chirping_birds.
- Print timings, and a quick sanity check: top-1 BirdNET label vs the folder's species (map eBird codes to names via `D:\Downloads\Ooty hacks\data\birdclef2024\eBird_Taxonomy_v2021.csv`) on whatever clips exist. Also print the noise AUROC of `nonbio_score`, ESC-50 vs bird clips.

## Done when
Part A's CSV exists and covers most of the BirdCLEF species. Part B runs on all clips present at the time, and reports top-1 accuracy and noise AUROC. Commit on `birdnet`. Finish with a short summary: BirdNET version, sizes, timings, the numbers, gaps, and whether the push worked.
