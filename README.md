# Beyond the Canopy

Ooty Hacks 2026, Mission 02, team HackHere.

A multimodal biodiversity platform. It recognises known species from forest audio and camera-trap images and flags species it doesn't know. It rejects noise, says when it's unsure, explains its answers and ranks what scientists should check first.

- **Plan:** [PLAN.md](PLAN.md)
- **Progress:** open `progress.html` in a browser
- **Research:** [research_report.md](research_report.md) · [research_prompts.md](research_prompts.md)

## Predict on your own files

```
pip install -r requirements.txt              # audio and tables; add requirements-images.txt for photos
python predict.py --input FOLDER --out predictions.csv
```

`FOLDER` can hold recordings, camera-trap photos, or both. It writes one row per file: `bucket` (known, uncertain,
possibly_new, noise), species, confidence, top 5 and the 90% prediction set. Unreadable files get `bucket` = `error` and a
reason; they never stop the run. If the folder holds the Ghost Population tables, it writes those results to `ghost/`
beside the output file. No GPU needed. The first run downloads the public Perch 2.0 model (409 MB); photos also download
MegaDetector and BioCLIP 2 (about 2 GB).

Measured with 36 species and unseen recordists held out: top-1 0.874, top-5 0.956, unknown-species AUROC 0.903, 98.9% of
noise clips rejected, and 89% of clips from unknown species not called known. The shipped model is then fitted on all 182
species.

Photos: on 273 openly licensed photos of 31 Indian species (`scripts/fetch_india_photos.py`), top-1 is 0.832 and top-5
0.923, up from 0.718 and 0.817 before we added extra framings and prompts. Of the 179 it called known, 99.4% were right.
Of 104 photos of American animals not on our list, 7% were called known. Limits: the cut-offs were chosen on these same photos, only
17 of them mention a camera trap, and BioCLIP 2 may have seen some iNaturalist photos in training.

## Setup
```powershell
uv sync                     # core deps (pandas, pyarrow, requests, soundfile)
uv sync --extra ml          # + sklearn, umap, hdbscan, faiss (Phase 2+)
uv sync --extra app         # + streamlit dashboard (fallback)
```

## Dashboard (demo)
```powershell
uv run python scripts/export_web_data.py   # outputs/ -> web/public/data (+ mock)
cd web; npm install; npm run dev           # http://localhost:3007  (?src=mock for mock data)
```
The React/Next.js app in `web/` is the demo dashboard. `app/` (Streamlit) is the fallback, and `mockups/` holds static coded mock screens.
Credentials go in your user profile and never in this repo:
- Kaggle: `~/.kaggle/access_token`
- Adaption: the `ADAPTION_API_KEY` environment variable
- Hugging Face: `hf auth login`

## Bonus mission: The Ghost Population
Separates real species loss from loss of detection and picks the field sites. Unzip the mission datasets into `data/ps2/`, then:
```
uv run python scripts/run_ghost.py        # offline, 1 to 2 min; writes submission/ghost/ and the /ghost page
```
Method, results and limits: [docs/GHOST_POPULATION.md](docs/GHOST_POPULATION.md).

## Phase 0: data
```powershell
uv run python scripts/fetch_gbif.py                       # Nilgiris species checklist (GBIF, no key)
uv run python scripts/fetch_data.py birdclef-meta         # needs BirdCLEF 2024 rules accepted on Kaggle
uv run python scripts/fetch_data.py esc50-meta
uv run python scripts/fetch_data.py cct-meta
uv run python scripts/fetch_data.py cct-subset --per-class 10 --max 250
uv run python scripts/build_catalog.py                    # -> data/catalog.parquet
```
Heavy data (full audio and image sets) stays on Kaggle. `data/` is git-ignored.

## Layout
```
canopy/          library
  config.py      paths, Nilgiris bounding box, audio settings
  schema.py      common Observation record + validation + quality summary
  loaders.py     BirdCLEF 2024, ESC-50 (non-animal only), COCO camera traps, generic table/folder loaders
  taxonomy.py    name -> GBIF accepted species (aliases, common names, synonyms, subspecies roll-up)
  dedupe.py      exact (sha1) + near-duplicate (embedding) detection, leakage-safe group ids
scripts/         runnable steps
kaggle/          Kaggle notebooks (Phase 1 embeddings)
```
