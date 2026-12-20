# BirdNET Pipeline & Nilgiris Geo Prior

Adds **BirdNET** as a second bioacoustic model for **Beyond the Canopy** (Nilgiris, Western Ghats):
1. **Part A (`scripts/birdnet_geo_prior.py`)** — location/week species probability prior across 4 Nilgiris sites × 48 weeks (`knowledge/birdnet_geo_prior.csv`).
2. **Part B (`scripts/embed_birdnet.py`)** — per-window 3-second embeddings, top-5 predictions, and explicit non-animal `nonbio_score` on BirdCLEF 2024 and ESC-50 non-animal clips (`outputs/birdnet/*.parquet`).

## Package & Model Versions (and Why)
Installed `birdnet==1.7.0` with `onnxruntime==1.32.0` and `ai-edge-litert==2.5.0` in a separate Python 3.11 venv (`.venv-birdnet`, not committed).

- **Part A (Geo prior): BirdNET+ Geomodel V4.0 (`fp16` ONNX)**
  - `17,612` species (includes birds, amphibians, mammals, insects), `18.1 MB` model file.
  - Fast on CPU: `192` site-week predictions in `8.22s` (`9.90s` total wall time).
- **Part B (Acoustic embeddings + noise score): BirdNET Analyzer v2.4 (`fp16` LiteRT via `ai-edge-litert`)**
  - `6,522` classes, `1,024`-d embeddings (`model/GLOBAL_AVG_POOL/Mean`, tensor `545`), `48 kHz`, native `3.0s` windows, `25.9 MB` TFLite model.
  - **Why v2.4 instead of BirdNET+ V3.0 for Part B?** We downloaded and benchmarked **BirdNET+ V3.0 (`fp16` ONNX, `165.8 MB`, `11,725` classes, `1,280`-d embeddings)** on this 12-thread Windows CPU:
    - `BirdNET+ V3.0 (fp16 ONNX, batch=64)`: `0.2266 s/win` → ~51 min for 13,486 windows.
    - `BirdNET v2.4 (fp16 LiteRT, batch=32)`: `0.0782 s/win` (**2.9× faster**) → `23m` end-to-end including decoding/resampling.
    - v2.4 also matches the exact non-animal class taxonomy (`Human vocal`, `Human non-vocal`, `Human whistle`, `Engine`, `Siren`, `Gun`, `Power tools`, `Fireworks`, `Noise`, `Environmental`, `Dog`) and covers `181/182` (`99.5%`) of BirdCLEF 2024 species.
    - A single `invoke()` with `experimental_preserve_all_tensors=True` extracts **both** embeddings (tensor `545`) and logits (tensor `546`) in one forward pass, verified against `birdnet.encode()` (`max abs diff = 0.012`) and `birdnet.predict()` (`~0.001`).

## Disk Sizes
| Component | Size |
|---|---|
| `.venv-birdnet` (Python 3.11 + `birdnet`, `onnxruntime`, `ai-edge-litert`, `pyarrow`, `pandas`, `scipy`, `soundfile`) | `407.2 MB` |
| Active model cache: `acoustic-models/v2.4` (`fp16` LiteRT) | `31.7 MB` |
| Active model cache: `geo-models/v4.0` (`fp16` ONNX) | `39.4 MB` |
| Active model cache: `taxonomy-v4` | `15.5 MB` |
| **Total active (venv + active models)** | **`493.8 MB`** |
| Benchmarked-only model in cache: `acoustic-models/v3.0` (`fp16` ONNX) | `187.1 MB` |
| Total `%APPDATA%\birdnet` cache | `273.7 MB` |

## Non-Animal Classes (`nonbio_score`)
`nonbio_score` is the summed sigmoid probability over these **11** explicit non-animal classes in BirdNET v2.4:
1. `Dog_Dog` (index `1949`)
2. `Engine_Engine` (index `2143`)
3. `Environmental_Environmental` (index `2152`)
4. `Fireworks_Fireworks` (index `2325`)
5. `Gun_Gun` (index `2609`)
6. `Human non-vocal_Human non-vocal` (index `2818`)
7. `Human vocal_Human vocal` (index `2819`)
8. `Human whistle_Human whistle` (index `2820`)
9. `Noise_Noise` (index `3927`)
10. `Power tools_Power tools` (index `4862`)
11. `Siren_Siren` (index `5560`)

## Part A: Nilgiris Geo Prior (`knowledge/birdnet_geo_prior.csv`)
4 Nilgiris sites × 48 BirdNET weeks (`192` queries), keeping `p >= 0.01`:
- **Ooty** (`11.41, 76.70`) · **Mudumalai** (`11.56, 76.55`) · **Avalanche** (`11.28, 76.60`) · **Silent Valley edge** (`11.13, 76.43`)
- **Output:** `88,826` rows, `643` species (`5.18 MB`), plus per-species summary at `outputs/birdnet/birdnet_geo_prior_summary.csv` (`p_max`, `p_mean`, `weeks_present` at `p >= 0.03`).
- **Runtime:** `9.90s` total (`8.22s` inference).

| Reference list | In Geo v4.0 vocab | `p_max >= 0.01` | `p_max >= 0.03` |
|---|---|---|---|
| `knowledge/nilgiris_species.csv` (all `370`) | `233/370` (`63.0%`) | `224/370` (`60.5%`) | `216/370` (`58.4%`) |
| `knowledge/nilgiris_species.csv` (`Aves`, `163`) | `156/163` (`95.7%`) | `154/163` (`94.5%`) | `153/163` (`93.9%`) |
| BirdCLEF 2024 `train_metadata.csv` (`182`) | `171/182` (`94.0%`) | `169/182` (`92.9%`) | `168/182` (`92.3%`) |

Top species by mean probability across all 192 site-weeks: *Pycnonotus jocosus* (`0.973`), *Psilopogon viridis* (`0.963`), *Pycnonotus cafer* (`0.957`), *Corvus macrorhynchos* (`0.957`), *Spilopelia chinensis* (`0.953`), *Copsychus saularis* (`0.937`), *Zosterops palpebrosus* (`0.930`), *Gallus sonneratii* (`0.928`).

## Part B: Embeddings & Noise Score (`outputs/birdnet/*.parquet`)
Both parquet files share schema: `obs_id (string)`, `start_s (float32)`, `emb (list<float16>, 1024-d)`, `top5_labels (list<string>)`, `top5_p (list<float32>)`, `nonbio_score (float32)`.

| Dataset | Clips ok / failed | Windows (3s, first 30s) | Runtime | Throughput | File size |
|---|---|---|---|---|---|
| BirdCLEF 2024 (`birdnet_train.parquet`) | `1,459` / `5` | `10,589` | `1088.0s` | `1.34 clips/s` · `9.73 win/s` | `16.86 MB` |
| ESC-50 non-animal (`birdnet_esc50.parquet`) | `1,520` / `0` | `3,040` | `286.3s` | `5.31 clips/s` · `10.62 win/s` | `4.87 MB` |

Total wall time (including summary JSON): `1382.7s`.

### Sanity Checks
- **BirdCLEF 2024 species in BirdNET v2.4 vocab:** `181/182` (`99.5%`) — only `Columba elphinstonii` (Nilgiri Wood Pigeon) is absent.
- **BirdCLEF top-1 / top-5 accuracy** (zero-shot, mapped via `eBird_Taxonomy_v2021.csv`):
  - Window-level top-1: **`56.45%`** · top-5: **`68.99%`**
  - Clip-level top-1 (best window, all clips): **`74.16%`**
  - Clip-level top-1 (in-vocab only): **`74.42%`**
- **Noise AUROC (`nonbio_score`, ESC-50 non-animal vs BirdCLEF):**
  - BirdCLEF window mean `nonbio_score`: `0.0041`
  - ESC-50 window mean `nonbio_score`: `0.3547`
  - **Window-level AUROC: `0.9711`**
  - **Clip-level mean AUROC: `0.9770`**
  - **Clip-level max AUROC: `0.9519`**

## Gaps & Notes
- **Nested BirdCLEF layout:** `.ogg` files live at `train_audio/<species>/train_audio/<species>/XC*.ogg`; `scripts/embed_birdnet.py` reads recursively and sets `obs_id = birdclef2024:<path.parent.name>/<path.name>`.
- **5 unreadable BirdCLEF `.ogg` clips:** failed `soundfile` decoding and were skipped cleanly (`1,459/1,464` succeeded).
- **BirdNET v2.4 missing species:** `Columba elphinstonii` (Nilgiri Wood Pigeon) is absent from v2.4's 6,522-class vocabulary (though present in Geo v4.0's 17,612-class vocabulary and Perch 2.0).
- **Geo v4.0 taxonomic synonyms:** 11 BirdCLEF scientific names were absent from Geo v4.0 by exact string match, several due to taxonomy updates (e.g., `Streptopelia chinensis` → `Spilopelia chinensis`, `Streptopelia senegalensis` → `Spilopelia senegalensis`, `Accipiter badius` → `Tachyspiza badia`, `Bubulcus ibis` → `Ardea ibis`).
- **ESC-50 categories excluded:** `dog`, `rooster`, `pig`, `cow`, `frog`, `cat`, `hen`, `insects`, `sheep`, `crow`, `crickets`, `chirping_birds` (`1,520` non-animal clips retained out of `2,000`).

## Reproduce
```powershell
.venv-birdnet\Scripts\python.exe scripts/birdnet_geo_prior.py
.venv-birdnet\Scripts\python.exe scripts/embed_birdnet.py
```
