# Beyond the Canopy

Ooty Hacks 2026, Mission 02, team Protectech (OTY006).

A multimodal biodiversity platform. It recognises known species from forest audio and camera-trap images and flags species it doesn't know. It rejects noise, says when it's unsure, explains its answers and ranks what scientists should check first.

- **Live demo:** https://beyond-the-canopy-beta.vercel.app
- **Presentation:** https://beyond-the-canopy-beta.vercel.app/presentation.pdf
- **Methods:** [sound and photo together](docs/MULTIMODAL.md) · [Ghost Population](docs/GHOST_POPULATION.md) · [Canopy Analyst and Adaption](docs/ADAPTION.md) · [model research](docs/RESEARCH.md)

## Predict on your own files

```
pip install -r requirements.txt              # audio and tables; add requirements-images.txt for photos
python predict.py --input FOLDER --out predictions.csv
```

`FOLDER` can hold recordings, camera-trap photos, or both. It writes one row per file: `bucket` (known, uncertain,
possibly_new, noise), species, confidence, top 5 and the 90% prediction set. Unreadable files get `bucket` = `error` and a
reason; they never stop the run. If the folder holds the Ghost Population tables, it writes those results to `ghost/`
beside the output file. No GPU needed. The first run downloads the public Perch 2.0 model (409 MB); photos also download
MegaDetector and BioCLIP 2 (about 2 GB). Without a GPU, photos take about 10 seconds each on our laptop.

Recordings are read from start to end (up to 2 hours), and long ones are judged on their clearest moments.
`all_species` lists every species heard, `predictions_events.csv` gives the start and end of each one, and
`unlisted_guess` names the closest species outside our list when a sound looks new.

Sound, clean clips: same held-out clips for the previous and current model (265 clips by unseen recordists, 630 clips of
36 hidden species, 250 noise clips; `scripts/build_predictor.py --check`).

| | Before | Now |
|---|---|---|
| Right species first | 0.785 | **0.842** |
| Telling hidden species from known ones (AUROC) | 0.909 | **0.952** |
| Known clips called known | 0.62 | **0.76** |
| Hidden species wrongly called known | 0.068 | 0.071 |

Of the clips called known, 95% are right (98% before, with a stricter cut-off). No noise clip got through. The cut-offs
were chosen on these same clips, and Perch 2.0 may have been trained on some of these public recordings, so expect a
little less on new ones. On 83 made-up mixes of two birds, 90% of the names given are right and both birds are named in
35% (none before).

Real forest is much harder. On 118 annotated five-minute recordings from the Western Ghats (Zenodo 16881041, CC BY 4.0),
scored on recording days the model never heard, the right species comes first in 41% of 5 s windows with a listed bird
(29% before we trained on forest sound). Of whole recordings called known, 56% are right, and only about 1 in 12 of
the species present is named: faint, distant birds are mostly missed. Treat species lists from long recordings as leads.
The shipped model is then fitted on all 182 species.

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
The React/Next.js app in `web/` is the demo dashboard. `app/` (Streamlit) is the fallback.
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
