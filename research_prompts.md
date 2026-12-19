# Research prompts — Beyond the Canopy (paste one at a time)

**Paste this context block first (once per chat), then any prompt below:**

> Context: We're building a hackathon project (24–48 h, free Kaggle/Colab T4 GPUs) — a multimodal AI biodiversity platform for a forest in the Nilgiris (Western Ghats, India). Inputs: wildlife audio, camera-trap images, acoustic features, environmental noise, taxonomy, and ecological metadata (location/habitat/time). It must recognise known species, detect unknown/novel species without forcing them into known classes (open-set), reject noise, flag low-confidence cases, cluster unknowns, fuse modalities (and work when one is missing), check ecological plausibility, and explain predictions with confidence scores. Data is messy: missing values, duplicates, inconsistent labels, class imbalance, lots of unlabelled data, overlapping calls, blurry/occluded images. Today is December 2026 — use only current (2025–2026) sources, verify versions, and cite links.

---

### 1. Audio species recognition
> Compare BirdNET (latest), Google Perch (incl. Perch 2.0), and BirdCLEF 2024–2025 winning recipes for recognising species from forest audio in India. For each: latest version, species/taxa coverage (birds only? frogs, insects, mammals?), performance on Indian/Western Ghats species, licence, and compute cost on a T4. List drawbacks for our use case and what newer model or technique fixes each. Recommend one for a 48 h hackathon.

### 2. Bioacoustic foundation models / embeddings
> Which bioacoustic foundation models give the best general-purpose embeddings for few-shot and unknown-species work in 2026? Compare Perch 2.0, BirdAVES/AVES, BEATs, AudioMAE, BioLingual/CLAP, NatureLM-audio and any newer ones. Use benchmarks like BEANS / BirdSet. Give drawbacks and best choice for linear probing + open-set detection on a T4.

### 3. Noise rejection & overlapping calls
> Best 2025–2026 methods to (a) separate environmental noise (rain, wind, vehicles, chainsaws) from biological sounds, and (b) handle overlapping vocalisations of several animals in one clip. Cover noise-class training (ESC-50), sound event detection, MixIT/bird source separation, denoising, and multi-label strategies. Drawbacks + practical fixes for a hackathon.

### 4. Camera-trap detection
> Compare the latest MegaDetector and Google SpeciesNet for camera-trap images in Indian forests. Cover versions, accuracy on blurry/night/IR/occluded images, small animals, licence, speed on a T4. Drawbacks and how to fix them (e.g. other detectors, sequence/burst-level reasoning, tiling).

### 5. Image species identification
> Compare BioCLIP (and BioCLIP 2), DINOv2/DINOv3, and any 2025–2026 biodiversity vision models for species ID and embeddings from camera-trap crops. Zero-shot vs linear probe, performance on rare/Indian species, open-set suitability. Drawbacks and fixes.

### 6. Classifier heads & class imbalance
> We'll train small heads (logistic regression / MLP) on frozen foundation-model embeddings with very imbalanced, partly noisy labels. What are the best current practices — loss functions (focal, logit-adjusted, balanced softmax), sampling, label-noise handling, few-shot prototypes? Drawbacks of naive LR/MLP and what to use instead.

### 7. Open-set recognition / novelty detection
> For detecting unknown species from frozen embeddings (audio and image), compare max-softmax, energy score, Mahalanobis, kNN-OOD, ViM, ReAct, OpenMax and newer 2025–2026 OOD methods. Which works best on fine-grained biodiversity data? How do we evaluate with held-out species (AUROC, FPR@95, open-set F1)? Drawbacks and recommended combo.

### 8. Calibration & uncertainty
> How should we produce trustworthy confidence scores and an "uncertain" bucket? Compare temperature scaling, conformal prediction (incl. class-conditional / open-set conformal), ensembles and MC-dropout for frozen-embedding classifiers. Drawbacks + recommended simple approach.

### 9. Self-supervised learning & unlabelled data
> With lots of unlabelled audio and images and only 48 h, is it worth doing SSL (SimCLR/BYOL/DINO) vs just using foundation-model embeddings? Cover pseudo-labelling, active learning, and domain-adaptation tricks. Drawbacks and what's realistic.

### 10. Clustering unknowns
> Best way to cluster unknown biological observations from embeddings: HDBSCAN vs alternatives, with UMAP/t-SNE for visualisation. How to separate real biological clusters from noise/artefact clusters, choose parameters, and measure cluster quality without labels. Drawbacks and fixes.

### 11. Multimodal fusion
> How to fuse audio, image and ecological metadata predictions when modalities can be missing or disagree. Compare confidence-weighted late fusion, Bayesian/Dempster-Shafer fusion, learned gating, and 2025–2026 multimodal biodiversity models. Drawbacks and recommended approach for a hackathon.

### 12. Ecological plausibility priors
> How to use GBIF occurrences, eBird, BirdNET's species-range model, or species distribution models (incl. newer ones like SINR / geo-priors) to down-weight implausible species by location and season in the Nilgiris. Drawbacks (sampling bias, sparse data for rare species) and fixes.

### 13. Explainability
> Best explainability for this system: Grad-CAM on spectrograms/images, nearest-neighbour reference examples, SHAP on fusion features, and LLM-generated natural-language explanations. Drawbacks of each (faithfulness, hallucination) and how to make explanations scientifically trustworthy.

### 14. Final synthesis (ask last)
> Given everything above, propose the strongest yet buildable end-to-end stack for a 48 h hackathon on free Kaggle T4 GPUs, with the top 5 decisions that most improve the judging criteria: known-species accuracy, unknown detection, multimodal integration, noise robustness, clustering quality, explainability, and innovation.
