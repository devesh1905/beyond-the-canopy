# Camera-trap embeddings (MegaDetector -> BioCLIP 2)

`embed_images.py` turns camera-trap images into animal crops, BioCLIP 2 embeddings and zero-shot species scores.

1. **Detect**: MegaDetector (default `MDV1000-REDWOOD`, falls back to `MDV5A`), conf >= 0.2. Each animal box is cropped with 10 % padding.
   Images with no animal box are `is_blank=True` (one row, whole-image embedding, `crop_idx=-1`). Person/vehicle boxes are kept with `is_noise=True`.
2. **Embed**: BioCLIP 2 (`hf-hub:imageomics/bioclip-2`, 768-d, L2-normalised, stored float16).
3. **Zero-shot**: text prompts `a photo of <common> (<scientific>).` over the label CSV (default: Nilgiris checklist, Aves/Mammalia/Amphibia/Squamata). Stores top-5 labels and probabilities.

Output `outputs/bioclip_<name>.parquet` (+ `.labels.json`, `.run_info.json`): `obs_id` (`cct:<image id>`), `crop_idx`, `bbox` (x,y,w,h normalised),
`det_conf`, `det_category`, `is_blank`, `is_noise`, `seq_id`, `path`, `emb`, `top5_label`, `top5_common`, `top5_p`.
Load with `canopy.heads.load_windows(path)` (pops `emb`). Burst pooling: `canopy.image.pool_by_seq(df, emb)` averages crop embeddings per `seq_id`.

## Local (RTX 4050)
```powershell
powershell -File scripts\setup_image_env.ps1                 # once; reuses torch from the ad-tools venv
.venv-img\Scripts\python.exe kaggle\image_embed\embed_images.py --dev-cct      # 201 CCT images + accuracy
.venv-img\Scripts\python.exe kaggle\image_embed\embed_images.py --images D:\path\imgs --name mysite --prefix site1
```
`--dev-cct` adds the CCT species to the label set and reports zero-shot top-1/top-5 against the CCT labels.

## Kaggle
Upload `canopy/` and this script (or clone the repo), then in a notebook with internet on and a GPU:
```
!pip install -q megadetector "open_clip_torch" 
!python embed_images.py --images /kaggle/input/<ds>/images --meta /kaggle/input/<ds>/meta.json --labels /kaggle/input/<ds>/checklist.csv --out /kaggle/working/bioclip_x.parquet
```
Kaggle's own torch/torchvision is used (do not reinstall). With internet off, attach the BioCLIP 2 snapshot and MegaDetector `.pt` as datasets and pass
`--bioclip local-dir:/kaggle/input/<bioclip>` and `--md-model /kaggle/input/<md>/md_v1000.0.0-redwood.pt`.
Device is auto-detected (`--device cpu|cuda` to force).

Notes: `open_clip_torch` 4.x needs a newer torch than the laptop's 2.11 (pinned `<4` locally); weights: MDV1000-redwood 281 MB, BioCLIP 2 1.7 GB.
