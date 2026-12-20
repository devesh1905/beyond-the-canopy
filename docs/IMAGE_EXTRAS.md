# Image extras

## DINOv3 vs BioCLIP 2 for clustering camera-trap crops

Question: would a self-supervised DINOv3 embedding cluster unknown camera-trap animals better than BioCLIP 2
(which we keep for species naming either way)?

- **Weights**: `timm/vit_large_patch16_dinov3.lvd1689m` (DINOv3 ViT-L/16, LVD-1689M pretraining; gated
  `facebook/dinov3-vitl16-pretrain-lvd1689m` mirror), 1.2 GB, 1024-d CLS embedding, already in the local HF cache.
  Loaded via `canopy.image.embed_dinov3` (timm, fp16, batch 8, OOM -> smaller batch -> CPU).
- **Data**: the same 172 single-label MegaDetector animal crops BioCLIP used (`outputs/bioclip_cct_dev.parquet`,
  20 CCT classes, ~10 crops each). Gold = CCT class.
- **Clustering**: identical for both, `canopy.cluster` PCA(50) -> UMAP(15) -> HDBSCAN(min_cluster_size=8).
  Means over UMAP seeds 0-2 (20 random class draws, 1 seed each, for the hold-out row).
- Reproduce: `.venv-img\Scripts\python.exe scripts\compare_image_embeddings.py` (embeds, caches
  `outputs/dinov3_cct_dev.npy`), then `uv run python scripts\compare_image_embeddings.py` (clusters; needs umap).
  Raw numbers are written to `outputs/image_embedding_compare.json` (git-ignored).

| Setting | Embedding | DBCV | ARI | clusters | % clustered | kNN top-1 |
|---|---|---|---|---|---|---|
| All 20 classes | BioCLIP 2 | 0.669 | 0.151 | 6.3 | 95.5% | 0.692 |
| All 20 classes | DINOv3 | 0.566 | 0.234 | 7.3 | 85.7% | 0.750 |
| 4 held-out classes (cow, fox, lizard, pig) | BioCLIP 2 | 0.756 | 0.654 | 3.0 | 100% | - |
| 4 held-out classes | DINOv3 | 0.833 | 0.477 | 2.3 | 100% | - |
| 20 random 4-class hold-outs (mean) | BioCLIP 2 | 0.662 | 0.379 | 2.1 | 83.6% | - |
| 20 random 4-class hold-outs (mean) | DINOv3 | 0.634 | 0.411 | 2.2 | 95.9% | - |

### Decision: keep BioCLIP 2 for clustering

DINOv3 is better at plain nearest-neighbour recognition (+6 pt kNN top-1) and gives higher ARI on the full set,
but the gains are small and inconsistent: DBCV drops 0.10 on the full set, the single seeded hold-out reverses
(ARI 0.65 -> 0.48), and the 20-draw hold-out average, the scenario the pipeline runs (clustering a few unknown
species), differs by only +0.03 ARI / -0.03 DBCV. With 172 crops this is within noise, so it does not justify a
second 1.2 GB model in the image path. The image pipeline and outputs are unchanged; the DINOv3 helper stays in
`canopy/image.py` for a larger re-test later.
