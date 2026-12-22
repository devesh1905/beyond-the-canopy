# Beyond the Canopy

Ooty Hacks 2026, Mission 02, team HackHere.

A multimodal biodiversity platform. It recognises known species from forest audio and camera-trap images and flags species it doesn't know. It rejects noise, says when it's unsure, explains its answers and ranks what scientists should check first.

- **Plan:** [PLAN.md](PLAN.md)
- **Progress:** open `progress.html` in a browser
- **Research:** [research_report.md](research_report.md) · [research_prompts.md](research_prompts.md)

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
uv run python scripts/run_ghost.py        # offline, about 45 s; writes submission/ghost/ and the /ghost page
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
