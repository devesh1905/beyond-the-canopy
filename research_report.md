# Beyond the Canopy — Model & Technique Review (verified 2026-12-19)

> Produced by a research subagent. "Verified" = checked against a primary source (paper/repo/model card/Zenodo). Classic ML method papers cited by well-known arXiv IDs were not re-fetched. Feasibility assumes free Kaggle/Colab T4/P100, 24–48 h hackathon. See section (c) for unverified claims.

**Key context:** BirdCLEF 2024 was on **Western Ghats** soundscapes ([overview](https://agris.fao.org/search/en/records/671260517f591113e2a626e1), [Lasseck CEUR](https://ceur-ws.org/Vol-3740/paper-199.pdf)) — its Kaggle data (Xeno-Canto focal clips + unlabelled soundscapes) is the best free domain-matched audio for this region.

---

## 1. Audio embeddings / classifiers

### 1a. BirdNET
- **Latest:** BirdNET+ **V3.0** (13 Nov 2026), **V3.0.1** (19 Nov 2026, same weights) ([README](https://github.com/birdnet-team/birdnet-V3.0-dev/blob/main/README.md), [Zenodo](https://zenodo.org/records/24362980)). 11,709 animal species (9,788 birds, 802 insects, 649 amphibians, 419 mammals…) + **16 non-animal classes** (gun, chainsaw, siren…). 32 kHz, ~3 s, **1280-d embeddings**; ONNX/TFLite/TorchScript/CoreML. Weights **Apache-2.0**, code MIT. Separate **Geomodel V4.0** (17,612 species, lat/lon/week). V2.4 still widely deployed.
- **Drawbacks:** (1) closed-set — unknown calls get confident scores for the nearest known species; (2) per-species thresholds vary; lowest precision in Africa/Asia ([XJTLU](https://scholar.xjtlu.edu.cn/en/publications/a-global-assessment-of-birdnet-performance-differences-among-cont/)); ~**56% detector accuracy** default in southern-India urban study ([bioRxiv](https://www.biorxiv.org/content/10.1101/2025.07.21.665881.full.pdf)); (3) bird-heavy, no bats; (4) trained on BirdSet eval data → not an unbiased benchmark ([review](https://arxiv.org/html/2508.01277v2)).
- **Fixes:** use **embeddings** + own head + open-set scoring (§7); Geomodel as soft prior (§12); per-species calibration (§8). Minutes on CPU/T4.
- **Verdict: KEEP V3.0 as secondary embedding + noise/geo prior, not the main classifier.**

### 1b. Google Perch
- **Latest:** **Perch 2.0** ([arXiv 2508.04665](https://arxiv.org/abs/2508.04665)). EfficientNet-B3 (~12M), 32 kHz, 5 s, **1536-d**; **14,795 classes** (14,597 species across Aves/Amphibia/Insecta/Mammalia + **198 FSD50K sound-event classes**). SOTA linear probe on BEANS (97.78 AUROC), strong on BirdSet. Weights on Kaggle `google/bird-vocalization-classifier` (perch_v2 + CPU variant). Tooling: [perch-hoplite](https://pypi.org/project/perch-hoplite/) (embed → vector search → LR). Used by top BirdCLEF+ 2026 teams ([1st place](https://www.kaggle.com/competitions/birdclef-2026/writeups/1st-place-solution-noisy-student-meets-distillati), [CEUR](https://ceur-ws.org/Vol-4283/paper333.pdf)).
- **Drawbacks:** closed-set head; no patch embeddings (no attentive probing); bats excluded, few mammals/insects; mostly focal Xeno-Canto → **focal-vs-soundscape domain shift**; Kaggle licence unconfirmed (mirrors say Apache-2.0); TF SavedModel (ONNX ports [exist](https://huggingface.co/justinchuby/Perch-onnx)).
- **Fixes:** embeddings + own head + prototype-distance OOD (§7); **pseudo-label BirdCLEF 2024 Western Ghats soundscapes** (§9); **Platt scaling** — Perch 2.0 is underconfident ([2511.08261](https://arxiv.org/abs/2511.08261)). ~10k clips embed in minutes on T4.
- **Verdict: KEEP as primary audio embedding.**

### 1c. BirdCLEF-winning recipes
- **Latest:** BirdCLEF+ 2026 (Pantanal, 234 classes, 5 taxa). 1st: **"Noisy Student Meets Distillation"** — ensemble of SED CNNs, MLP-head CNNs, amphibia/insect + genus specialists, **Perch v2 + linear head**, iterative pseudo-labelling. 2025 winner: same noisy-student + MixUp ([preprint](https://easychair.org/publications/preprint/dCQW/download)).
- **Drawbacks:** many hours of multi-model training per iteration (doesn't fit one T4 in 48 h); tuned for closed-set mAP; heavy CPU-inference engineering.
- **Fixes:** take only cheap parts — frozen Perch 2.0 + BirdNET V3 embeddings, small head, **one** pseudo-label round; optional EfficientNet-B0 SED ~2 h. Model-family diversity drives ensemble gains ([CEUR](https://ceur-ws.org/Vol-4283/paper333.pdf)).
- **Verdict: REPLACE full recipe with "lite" version.**

## 2. Other bioacoustic foundation models
Source: [Comparative Review 2508.01277](https://arxiv.org/html/2508.01277v2) (AUROC).

| Model | Linear BEANS / BirdSet | Drawback | Fix / note |
|---|---|---|---|
| **BEATs** | 94.1 / 72.7; attentive 97.98 / 82.3 | Weak linear probe; 16 kHz | Needs attentive probe; only as general-sound/noise detector |
| **BEATs-NLM** (NatureLM encoder) | Attentive **98.57** BEANS (best) | Saw BirdSet eval data; often **CC-BY-NC-SA** ([cards](https://huggingface.co/EarthSpeciesProject/esp-aves2-sl-beats-all)) | Strong multi-taxa; check licence |
| **AudioMAE** | Worst linear on BEANS | Needs attentive probe | **Skip** |
| **BirdMAE** | Attentive **86.54** BirdSet | ~300M Large; costly | Optional |
| **AVES/BirdAVES** | Worst BirdSet linear | Superseded | Replace with esp-aves2 ([HF](https://huggingface.co/EarthSpeciesProject/esp-aves2-effnetb0-all), NC licence) |
| **BioLingual (CLAP)** | Zero-shot 68.9% top-1 (1,143 spp) | Weak text prompts for Indian endemics | Only zero-shot text queries ("frog call") |
| **NatureLM-audio** | Zero-shot unseen ~20–24% | **Llama-3.1-8B** — 4-bit on T4, slow, hallucinates | Use for **explanations/captions**, never classifier ([HF](https://huggingface.co/EarthSpeciesProject/NatureLM-audio)) |
| 2025–26 newcomers | MetaPerch ([2607.14072](https://arxiv.org/pdf/2607.14072)), multi-band ([2604.27936](https://arxiv.org/pdf/2604.27936)), BioME ([2602.09970](https://arxiv.org/pdf/2602.09970)) | Research code | Watch only |

**Verdict:** Perch 2.0 + BirdNET V3 suffice; BEATs-NLM only with time for attentive probing; NatureLM-audio for explanations only.

## 3. Noise rejection, separation, denoising
- **Planned:** ESC-50 "noise" class.
- **Drawbacks:** only 2,000 clips, **CC BY-NC 3.0** ([repo](https://github.com/karolpiczak/ESC-50)); **contains animal classes** (birds, frogs, insects, crickets) → would teach model to reject wildlife; no Nilgiris noise (monsoon rain, streams, tea-estate machinery, local speech).
- **Fixes:** use **built-in non-animal outputs** (BirdNET V3's 16 classes, Perch 2.0's 198 FSD50K classes); if training a noise head, use **ESC-50 non-animal only** + **mined background from own recordings** + FSD50K non-animal. Make noise a **reject option in a cascade** (noise → known → unknown), not a softmax class.
- **Overlaps:** **Bird-MixIT** ([project](https://bird-mixit.github.io), [2110.03209](https://arxiv.org/abs/2110.03209)) +6.1 dB SNR, but old and over-separates — optional 2nd pass on flagged clips. Cheaper: multi-label sigmoid heads on short windows.
- **Denoising:** no evidence it helps BirdNET/Perch; models trained on noisy field audio → **don't denoise before embedding**; denoise only for playback/visuals.
- **Verdict: REPLACE ESC-50 class with built-in non-animal outputs + mined local background; MixIT optional.**

## 4. Camera-trap detection
- **MegaDetector:** Microsoft **MDv6** (YOLOv9/v10/RT-DETR, via PytorchWildlife, [docs](https://microsoft.github.io/CameraTraps/megadetector/)) and Dan Morris's **MDv1000** family (redwood/cedar/larch/sorrel/spruce, Jul 2025, [notes](https://github.com/agentmorris/MegaDetector/blob/main/docs/release-notes/mdv1000-release.md)); one 2026 paper found MDv1000-redwood > MDv6.
- **SpeciesNet** v4.0.3a/b; EfficientNetV2-M; >2,000 labels; Apache-2.0; **country geofencing + taxonomic roll-up** ([repo](https://github.com/google/cameratrapai)).
- **Drawbacks:** MD class-agnostic, struggles with tiny/occluded/night-IR; **no India-specific SpeciesNet eval** — Nilgiri tahr, Nilgiri marten, Nilgiri langur, brown palm civet may be missing or rolled up; severe geo domain shift (84.8% → 16.2% across continents, [WildIng 2601.00993](https://arxiv.org/abs/2601.00993)).
- **Fixes:** MDv1000-redwood or MDv6 for crops; SpeciesNet with `--country IND`, treat **roll-up as "uncertain" flag**; local head on **DINOv3/BioCLIP 2 crop embeddings** (UK study: 88–91% with ~150 imgs/class, **~22 min, <4 GB GPU**, [2610.32573](https://arxiv.org/abs/2610.32573)); sequence/burst voting for blurry frames.
- **Verdict: KEEP MegaDetector (upgrade) + SpeciesNet baseline; COMBINE with own embedding head.**

## 5. Image species ID / embeddings
- **BioCLIP 2** (Jun 2025, NeurIPS spotlight): ViT-L/14 on TreeOfLife-200M; MIT/CC0; ~+18% over BioCLIP ([2505.23883](https://arxiv.org/abs/2505.23883), [repo](https://github.com/Imageomics/bioclip-2)).
- **DINOv3** (Meta, Aug 2025): 7B down to distilled ViT-B/L, ConvNeXt; DINOv3 licence ([2508.10104](https://arxiv.org/abs/2508.10104)).
- **Drawbacks:** BioCLIP 2 zero-shot on camera traps very uneven (many cameras 50–80%, [2603.20509](https://arxiv.org/html/2603.20509v2)); naive fine-tuning can fall **below zero-shot**; zero-shot is closed-set over supplied names; DINOv3 has no species semantics.
- **Fixes:** **combine** — BioCLIP 2 zero-shot over the **Nilgiris checklist** (common + scientific names) + DINOv3 for clustering/kNN (DINOv3 + t-SNE + HDBSCAN V-measure **0.943** on 60 species, [2602.03894](https://arxiv.org/abs/2602.03894)); add text descriptions (WildIng +30% under shift); location/time-aware prior idea ([2612.03568](https://arxiv.org/abs/2612.03568)); linear probes/prototypes, not full fine-tuning.
- **Verdict: KEEP BioCLIP 2; REPLACE DINOv2 → DINOv3.**

## 6. Classifier heads & imbalance
- **Drawbacks:** softmax LR closed-set + overconfident; rare classes collapse; duplicates leak across splits.
- **Fixes:** **prototype / nearest-class-mean head** (doubles as OOD score); **logit adjustment** ([2007.07314](https://arxiv.org/abs/2007.07314)) or class-balanced weights ([1901.05555](https://arxiv.org/abs/1901.05555)); multi-label sigmoid for audio; **embedding-similarity dedupe** (cos > 0.98) + **GroupKFold by site/recorder**. Good closed-set classifier = strong open-set baseline ([2110.06207](https://arxiv.org/abs/2110.06207)).
- **Verdict: KEEP LR/MLP + prototype head + logit adjustment + grouped splits.**

## 7. Open-set / novelty detection
| Method | Drawback | Better |
|---|---|---|
| MSP | Overconfident, misses near-OOD | Baseline only |
| Energy ([2010.03759](https://arxiv.org/abs/2010.03759)) | Logit-based | Cheap 2nd score |
| Mahalanobis ([1807.03888](https://arxiv.org/abs/1807.03888)) | Unstable with few samples | **Relative Mahalanobis** ([2106.09022](https://arxiv.org/abs/2106.09022)) + shrinkage covariance |
| OpenMax ([1511.06233](https://arxiv.org/abs/1511.06233)) | Fragile Weibull fits, dated | Skip |
| **kNN-OOD** ([2204.06507](https://arxiv.org/abs/2204.06507)) | Needs L2-norm, k tuning | **Primary** — frozen embeddings, no training, FAISS |
| ViM / ReAct / ASH | Need backbone FC/penultimate access | Optional |
| OpenOOD v1.5 ([2306.09301](https://arxiv.org/abs/2306.09301)) | No single winner | **Ensemble kNN + rel-Mahalanobis + energy**, thresholds tuned on held-out "pseudo-unknown" species |

Bioacoustic evidence: Perch + one-class SVM for open-set ([bioRxiv](https://www.biorxiv.org/content/10.1101/2025.10.11.681843v2.full.pdf)); BirdNET embeddings find novel classes ([JCU](https://researchonline.jcu.edu.au/87348/1/87348.pdf)); human-in-the-loop recommended ([MEE 2026](https://besjournals.onlinelibrary.wiley.com/doi/full/10.1111/2041-210x.70373)). **Eval:** hold out ~20% species → AUROC, FPR@95.
**Verdict: REPLACE MSP/OpenMax with kNN + rel-Mahalanobis + energy ensemble.**

## 8. Calibration & uncertainty
- **Drawbacks:** temperature scaling breaks under shift ([1906.02530](https://arxiv.org/abs/1906.02530)); Perch v2 underconfident, others overconfident — no global calibration transfers ([2511.08261](https://arxiv.org/abs/2511.08261)); standard conformal assumes closed label set.
- **Fixes:** **per-model Platt/temperature on small local labelled set**; **class-conditional / APS / RAPS conformal sets** ([2009.14193](https://arxiv.org/abs/2009.14193), MAPIE); prevalence-adjusted for long tail ([2507.06867](https://arxiv.org/html/2507.06867v3)); **Conformal Good-Turing** unseen-species p-value ([2510.13037](https://arxiv.org/abs/2510.13037), no code — implementable); set-valued outputs ("A OR B"); conformal fusion with missing modalities ([2608.07183](https://arxiv.org/pdf/2608.07183)). <1 h.
- **Verdict: KEEP per-model scaling; ADD conformal sets + unseen p-value.**

## 9. Self-supervised / unlabelled data
- **Drawback:** SimCLR/BYOL/DINO from scratch won't beat foundation models trained on millions; costs GPU-days.
- **Fixes:** **no SSL pretraining**; **1–2 noisy-student pseudo-label rounds** (confidence threshold, soft targets, MixUp focal + soundscape) — BirdCLEF 2024/25/26 winning pattern ([CEUR 2026](https://ceur-ws.org/Vol-4283/paper330.pdf)); **active learning** with perch-hoplite (label 20–50, retrain in minutes); never pseudo-label OOD-flagged items.
- **Verdict: REPLACE SSL with frozen embeddings + pseudo-labels + active learning.**

## 10. Clustering & visualisation
- **Drawbacks:** HDBSCAN degrades on raw 1280–1536-d; UMAP/t-SNE distort density; t-SNE not reusable; HDBSCAN sensitive to `min_cluster_size`.
- **Fixes:** L2-norm → **PCA ~50 → UMAP 10–20 d (min_dist=0) for clustering**, separate 2-d UMAP for plots ([docs](https://umap-learn.readthedocs.io/en/latest/clustering.html)); HDBSCAN `cluster_selection_method='leaf'`; use outlier scores as extra novelty signal; cluster **only OOD-flagged** samples; send medoids to humans.
- **Verdict: KEEP HDBSCAN + UMAP with PCA→UMAP preprocessing.**

## 11. Multimodal fusion
- **Drawbacks:** naive weighting trusts overconfident modalities; audio & camera events rarely synchronous ([2606.21613](https://arxiv.org/pdf/2606.21613)); learned fusion needs paired data.
- **Fixes:** **calibrated log-linear late fusion**: `log p = Σ w_m log p_m + log prior_geo` (missing modality drops out); **space-time window matching**; **evidential / Dempster-Shafer** (Trusted Multi-View, [2102.02051](https://arxiv.org/abs/2102.02051)) → explicit conflict mass → "flag for review"; modality dropout if training joint head; prototype with SmartWilds ([2509.18894](https://arxiv.org/html/2509.18894v2)). ~1 h numpy.
- **Verdict: KEEP late fusion, make it calibrated log-linear + evidential conflict score.**

## 12. Ecological plausibility priors
- **Options:** BirdNET **Geomodel V4.0** (lat/lon/week), SpeciesNet geofence, GBIF API, **SINR** ([2306.02564](https://arxiv.org/abs/2306.02564)), **FS-SINR** ([2502.14977](https://arxiv.org/html/2502.14977v1)).
- **Drawbacks:** GBIF/iNat **sampling bias** (roads/towns), Nilgiris endemics under-recorded; SDM outputs miscalibrated ([2408.15956](https://pdf.arxiv.org/pdf/2408.15956)); hard filters delete the unusual observations you must surface; SINR ignores time.
- **Fixes:** **soft tempered multiplier** (p^0.3) with floor, never a filter; **prior-vs-evidence disagreement → "ecologically unusual" priority score**; combine Geomodel (seasonal) + GBIF Nilgiris checklist + elevation/habitat lookup rules (shola vs tea estate).
- **Verdict: KEEP GBIF + Geomodel as soft prior; ADD disagreement novelty score.**

## 13. Explainability
- **Drawbacks:** Grad-CAM on spectrograms coarse, fails sanity checks ([1810.03292](https://arxiv.org/abs/1810.03292)); needs backbone gradients (Perch SavedModel, BirdNET ONNX); SHAP on 1536 dims meaningless; LLMs hallucinate.
- **Fixes:** **nearest-neighbour exemplars** (top-3 labelled clips/images + spectrograms — free from kNN-OOD); **occlusion maps** (black-box friendly); SHAP only on tabular features/metadata; AudioProtoPNet ([2404.10420](https://arxiv.org/abs/2404.10420)) optional; **grounded LLM summaries** from structured facts via fixed template; NatureLM-audio for call descriptions.
- **Verdict: REPLACE Grad-CAM-first with NN exemplars + occlusion; grounded LLM text.**

---

## (a) Recommended final stack
| Layer | Choice | T4 time |
|---|---|---|
| Audio embeddings | **Perch 2.0** (primary) + **BirdNET+ V3.0.1** (secondary) | Minutes–1 h |
| Domain data | BirdCLEF 2024 Western Ghats focal + soundscapes, Xeno-Canto India | — |
| Noise | BirdNET V3 non-animal + Perch FSD50K classes + mined local background | Minutes |
| Overlaps | Multi-label sigmoid; Bird-MixIT on flagged clips only | Optional |
| Camera detection | **MDv1000-redwood** or **MDv6** | Min / 1k imgs |
| Image ID | SpeciesNet (`--country IND`) + **BioCLIP 2** zero-shot on Nilgiris checklist + **DINOv3** probe/prototype head | ~20–30 min |
| Heads | LR/MLP + prototype head, logit adjustment, GroupKFold, embedding dedupe | Seconds |
| Open-set | **kNN-OOD + rel-Mahalanobis + energy**, held-out-class thresholds | Seconds |
| Calibration | Per-modality Platt/temp + **conformal sets** + Good-Turing unseen p-value | <1 h |
| Unlabelled | 1–2 noisy-student rounds + perch-hoplite active learning | 1–3 h |
| Clustering | PCA→UMAP(10–20d)→HDBSCAN on OOD-flagged; 2-d UMAP for UI | Minutes |
| Fusion | Calibrated log-linear + evidential conflict; space-time matching | ~1 h |
| Ecology prior | Geomodel V4 + GBIF Nilgiris checklist + habitat rules (soft) | Hours |
| Explanations | NN exemplars, occlusion, SHAP (tabular), grounded LLM | ~1 h |

## (b) Top 5 highest-leverage changes
1. **Open-set → embedding-space kNN + relative Mahalanobis ensemble**, thresholds tuned on held-out "fake unknown" species.
2. **Drop ESC-50 noise class** — use built-in non-animal outputs + local background mining (ESC-50 has animal classes + NC licence).
3. **BirdCLEF 2024 Western Ghats soundscapes + one noisy-student round** instead of SSL pretraining.
4. **Conformal sets + Good-Turing unseen p-value + per-modality Platt scaling**, fused via calibrated log-linear pooling + evidential conflict score.
5. **Ecology prior as soft; prior-vs-evidence disagreement = "unusual observation" priority.** Upgrade to BirdNET+ V3 / Geomodel V4 and DINOv3.

## (c) Unverified claims
- BirdCLEF+ 2026 1st-place details (from search snippets; writeup didn't render).
- BirdNET V3.0 release date/species counts differ across sources (used README + Zenodo 3.0.1).
- Perch 2.0 Kaggle weight licence (mirrors say Apache-2.0).
- MDv1000 vs MDv6 ranking (one 2026 paper).
- BioCLIP 2 ~54% on IDLE-OO (secondary citation).
- SpeciesNet coverage of Nilgiris endemics — **check labels file**.
- BirdNET ~56% in southern India (abstract only).
- esp-aves2 / BEATs-NLM licences (CC-BY-NC-SA on cards seen).
- NatureLM-audio v1.1 weights release.
- 2612.03568 weights; Conformal Good-Turing code.
- Classic method papers not re-fetched.
- "Don't denoise before embedding" is reasoned, not measured.
