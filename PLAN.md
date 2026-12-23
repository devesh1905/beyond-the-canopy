# Beyond the Canopy — Master Plan
Ooty Hacks 2026 · Mission 02 · Team Protectech (OTY006) · last updated 2026-12-19
Live status: [progress.html](progress.html) · Evidence: [research_report.md](research_report.md)

---

## 1. What we're building (one line)
A forest "detective" that listens (audio) and looks (camera traps), **names the animals it knows, flags ones it doesn't, ignores noise, says when it's unsure, explains why**, and ranks what scientists should check first.

## 2. Core principle
**Don't train big models. Use frozen pretrained models → cache embeddings once → do everything else with small, fast heads.**
After the embedding step (hours 0–6), every experiment runs in seconds on a laptop.

## 3. How a single observation flows
```
Audio clip ──► Silero-VAD (remove speech) ──► BirdNET+ V3 (noise classes?) ──► Perch 2.0 embedding ─┐
                                                       │ noise → REJECT bucket                       │
Camera image ─► MegaDetector v1000 (blank?) ─► crop ─► BioCLIP 2 + DINOv3 embeddings ───────────────┤
                         │ blank → REJECT bucket                                                    ▼
                                                    Small heads (per modality) → calibrated probabilities
                                                                 │
                                         Open-set score (kNN + Mahalanobis + energy)
                                                                 │
                     Late fusion (calibrated, reliability-weighted) × soft ecology prior (Geomodel/GBIF)
                                                                 │
              ┌──────────────┬───────────────────┬─────────────────────┬────────────────┐
           KNOWN        UNCERTAIN            POSSIBLY NEW              NOISE
       (1 species)   (conformal set >1,     (empty conformal set,    (rejected
                      modalities disagree)   high OOD score)          earlier)
                                                   │
                              UMAP → HDBSCAN clusters of unknowns
                                                   │
        Explanation (nearest examples + occlusion map + Adaption-trained "Canopy Analyst" text)
                                                   │
                          Priority score → Dashboard "Investigate first" queue
```

## 4. Final stack (decided)
| Layer | We use | Not using (why) |
|---|---|---|
| Audio data | **BirdCLEF 2024** (Western Ghats!) focal clips + unlabelled soundscapes; Xeno-canto India (optional) | — |
| Speech removal | **Silero-VAD** | — |
| Noise gate | **BirdNET+ V3.0.1** 16 non-animal classes (post-19-Nov export) + Perch FSD50K classes + quiet background mined from our recordings | ESC-50 as a class (contains animals, NC licence) — only its non-animal clips as *augmentation* |
| Audio embedding | **Perch 2.0** (1536-d, primary) + BirdNET V3 (1280-d, secondary) | Training CNNs from scratch, SSL pretraining (too slow, no gain) |
| Overlapping calls | **Multi-label** heads, 5 s windows with 1–2 s hop, Mixup/Sumix | Perch's built-in softmax head (splits overlapping calls); MixIT on everything (only on flagged demo clips) |
| Camera detection | **MegaDetector v1000** (cedar = fast, redwood = accurate) + burst voting; tiling only on empty/borderline frames | — |
| Image ID | **BioCLIP 2** zero-shot on Nilgiris checklist + Adaption-generated descriptions → small probe; **SpeciesNet** `--country IND` as baseline | BioCLIP 2.5 Huge (too heavy for T4) |
| Image embedding (clustering) | **BioCLIP 2 first** (ID + heads + OOD + clustering in one). Optional 2nd: **DINOv3 ViT-L/16 via timm** `timm/vit_large_patch16_dinov3.lvd1689m` (not gated) — keep only if it raises DBCV | DINOv2 (superseded); meta's gated HF repo (not needed) |
| Heads | Cosine/prototype + logit-adjusted LR/MLP; 3–5 head mini-ensemble; **Cleanlab** label cleaning; GroupKFold by site | Plain softmax LR |
| Smoothing | Audio: weights [0.1, 0.2, 0.4, 0.2, 0.1] over neighbouring windows; Camera: pool across burst | — |
| Unlabelled data | **1 round pseudo-labelling** (keep only if BirdNET & Perch agree; sharpen p²) + active learning (label 20–50, retrain) | — |
| Open-set | **kNN-OOD + PCA-Mahalanobis/residual (PRISM-style) + energy**, z-scored & averaged | OpenMax, MSP-only |
| Calibration | Platt/temperature per model + **split conformal sets** (90–95%) | One global calibration |
| Clustering | L2 → PCA 50 → UMAP 15–20d → **HDBSCAN** (eom vs leaf); 2-D UMAP for plot; score with **DBCV**; flag single-site/single-moment clusters | Clustering raw embeddings |
| Fusion | Log-linear (product-of-experts) of calibrated probs, weighted by reliability; missing modality drops out; **conflict flag** when both confident but disagree | Plain averaging (can be worse than best single model) |
| Ecology prior | **BirdNET Geomodel V4** + GBIF Nilgiris checklist + habitat/elevation rules; soft: `max(0.05, p_geo)^0.4`; plausibility badges; hide endangered coords | Hard filters; OCELOT/SINR (time) |
| Explanations | Top-3 nearest known examples, occlusion maps (audio), Grad-CAM (image crops), SHAP (tabular/fusion only), **grounded** LLM text | Free-form LLM explanations |

## 5. Where Adaption AI is used (mandatory + judged)
| # | Adaption tool | What it does for us | Phase |
|---|---|---|---|
| A1 | **Improve** | Clean metadata/annotations (name variants, missing fields, duplicates) | 0 |
| A2 | **Forge** | Species reference docs → **Nilgiris species knowledge table** (habitat, elevation, season, call, look-alikes) | 0 |
| A3 | **Invent / Expand** | Rich text description per species → better BioCLIP 2 zero-shot | 1 |
| A4 | **Invent** | Synthetic edge cases (conflicts, rare combos) to stress-test open-set + fusion | 2 |
| A5 | **AutoScientist (Tiny)** | Train **"Canopy Analyst"**: evidence JSON → grounded explanation + priority reason | 5 |
| A6 | **Model evaluation** | Score Canopy Analyst faithfulness vs base LLM; show in pitch | 5 |

Pitch story: **raw data → Adaption cleans & enriches → our models detect → Adaption-trained model explains.**

## 6. Where things run
| Kaggle (main GPU) | Colab (backup, manual via Drive) | Adaption | Laptop |
|---|---|---|---|
| Data attached (BirdCLEF), all embeddings, MegaDetector, SpeciesNet, pseudo-labelling, occlusion maps | Only if Kaggle GPU hours run out | A1–A6 | Heads, OOD, calibration, clustering, fusion, dashboard |

Embeddings are saved as `.parquet/.npy` → published as a private Kaggle dataset → everyone downloads only those.

## 7. Phases, tasks & timeline (48 h)
| Phase | Hours | Done when |
|---|---|---|
| **S. Setup** | pre-event | Kaggle CLI works, BirdCLEF rules accepted, HF/DINOv3 approved, Adaption accounts on referral link, repo created |
| **0. Data layer** | 0–4 | All sources load into one schema; deduped; GBIF names fixed; A1 + A2 done |
| **1. Recognition** | 2–10 | Embeddings cached; heads trained; noise gate + VAD + smoothing working; 1 pseudo-label round; A3 done |
| **2. Open-set & calibration** | 10–18 | Near/far/noise held-out AUROC + FPR@95 reported; conformal buckets working; A4 stress set run |
| **3. Discovery** | 16–22 | Unknown clusters with DBCV score + artefact flags |
| **4. Fusion & ecology** | 18–26 | Fused decision, conflict flag, soft geo prior, plausibility badge, "unusual" score |
| **5. Explain & prioritise** | 24–34 | Every result has confidence, neighbours, heatmap, Canopy Analyst text (A5), eval (A6), priority score |
| **6. Dashboard & pitch** | 28–48 | 6 pages + one-click relabel; stress-test demos rehearsed; Adaption flow slide |

Full task list with blockers → [progress.html](progress.html).

## 8. Team split (4)
| Person | Owns |
|---|---|
| P1 — Data & ecology | Phase 0, GBIF/Geomodel prior, fusion (Phase 4), Adaption A1/A2 |
| P2 — Audio | VAD, BirdNET/Perch embeddings, noise gate, pseudo-labels, audio heads |
| P3 — Vision | MegaDetector, SpeciesNet, BioCLIP 2, DINOv3, image heads, Adaption A3 |
| P4 — Trust & UI | Open-set, calibration, clustering, explanations, Adaption A4–A6, dashboard |

## 9. How we'll prove it works (maps to judging)
| Judging criterion | Our evidence |
|---|---|
| Known-species accuracy | Per-species AUROC / top-1 on grouped (site-split) test set |
| Unknown detection | Held-out species: near/far/noise AUROC, FPR@95, open-set F1 |
| Multimodal integration | Fused vs single-modality scores; missing-modality demo |
| Noise & uncertainty | Rain/chainsaw/speech rejection rate; conformal coverage |
| Clustering quality | DBCV; NMI/ARI on held-out species |
| Explainability | Canopy Analyst faithfulness eval (Adaption) + neighbour examples |
| Innovation | Ecology-disagreement "unusual" score, one-click relabel loop, Adaption pipeline |

## 10. Blockers right now
| Blocker | Owner | Unblocks |
|---|---|---|
| Kaggle CLI install | Claude | All Kaggle tasks |
| Accept BirdCLEF 2024 rules | You | Audio data + embeddings |
| ~~DINOv3 approval~~ | — | Not needed: timm copy is ungated |
| Full Adaption referral link + all members register | Team | All Adaption tasks (credits) |
| Adaption API docs / access method | You | Scripted Adaption use (else web app via Brave) |
| Colab route decision | You | Backup GPU only — not critical |

## 11. To verify early (conflicting sources)
- SpeciesNet version (v4.0.1a vs v4.0.3) and whether it covers Nilgiris endemics (check labels file).
- MegaDetector v1000 cedar vs redwood speed/accuracy on our images.
- Perch 2.0 weight licence on Kaggle.
