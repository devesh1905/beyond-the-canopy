# Data contract (pipeline → dashboard)

Everything the dashboard shows comes from these files in `outputs/`. The pipeline writes them, and the dashboard only reads them. The dashboard must also run on **mock** files that have the same columns (`app/mock_data.py` generates them).

## `outputs/results.parquet`: one row per observation
| column | type | meaning |
|---|---|---|
| obs_id | str | unique id, `source:local_id` |
| modality | str | `audio` · `image` · `fused` |
| timestamp | str (ISO) / null | |
| lat, lon | float / null | coordinates; for endangered species, rounded to 0.1° |
| site_id | str / null | recorder / camera station |
| media_path | str / null | audio clip or image file, relative to `outputs/media/` |
| spectrogram_path | str / null | PNG of the spectrogram, relative to `outputs/media/` |
| bucket | str | `known` · `uncertain` · `possibly_new` · `noise` |
| pred_label | str / null | top species (scientific name) |
| pred_common | str / null | common name |
| confidence | float 0–1 | calibrated probability of `pred_label` |
| conformal_set | list[str] | species set at 90% coverage (empty means possibly new) |
| ood_score | float | higher means more unfamiliar (z-scored) |
| noise_score | float 0–1 | non-biological probability |
| audio_label, audio_conf | str / float / null | per-modality prediction |
| image_label, image_conf | str / float / null | |
| conflict | bool | audio and image both confident but disagree |
| geo_prior | float 0–1 | ecological plausibility of `pred_label` here and this month |
| plausibility | str | `plausible` · `rare_edge` · `implausible` |
| unusual_score | float | high model confidence × low geo prior |
| cluster_id | int | -1 = not clustered or HDBSCAN noise |
| priority | float 0–1 | investigation priority (higher = check first) |
| neighbors | list[str] | top-3 most similar known `obs_id`s |
| explanation | str / null | grounded text from the Canopy Analyst |

## `outputs/clusters.parquet`: one row per unknown cluster
`cluster_id, n, medoid_obs_id, dbcv, n_sites, n_days, artefact_flag (bool), umap_x, umap_y, top_guess, summary`

## `outputs/umap.parquet`: 2-D map points
`obs_id, x, y, bucket, cluster_id, pred_label`

## `outputs/metrics.json`
Evaluation numbers: known top-1/top-5, open-set AUROC/FPR@95 (near / far / noise), conformal coverage, DBCV, fused vs single-modality accuracy.

## `outputs/trends.parquet`
`date, site_id, label, count`: for biodiversity trends and correlations.
