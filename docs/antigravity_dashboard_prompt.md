# Prompt for Antigravity: dashboard (start now)

Paste everything below the line into Antigravity, opened on the repo folder `D:\Downloads\Ooty hacks`.

---

You are building the **interactive dashboard** for "Beyond the Canopy". It's a hackathon project: a multimodal AI that listens to forest audio and looks at camera-trap photos from the Nilgiris (Western Ghats, India). It recognises known species, flags unknown species, rejects noise, says when it's unsure, explains why, and ranks what scientists should investigate first.

## Rules (important, another AI is working in this repo at the same time)
1. Work **only** on a new git branch: `git switch -c dashboard`. Never commit to `main`, never force-push, never rebase `main`.
2. Create or edit files **only** inside `app/` (plus `app/requirements.txt`). Do **not** touch `canopy/`, `scripts/`, `kaggle/`, `tests/`, `PLAN.md`, `progress.html` or `pyproject.toml`.
3. Read `docs/DATA_CONTRACT.md` first. It defines exactly which files and columns the pipeline will produce in `outputs/`. The dashboard must read **only** those.
4. Because real outputs don't exist yet, write `app/mock_data.py`. It generates realistic mock versions of every file in the contract into `outputs/mock/`: about 400 observations, about 40 Nilgiris species (use real names such as *Eumyias albicaudatus* / Nilgiri Flycatcher, *Semnopithecus johnii* / Nilgiri Langur, *Martes gwatkinsii* / Nilgiri Marten, *Nilgiritragus hylocrius* / Nilgiri Tahr, *Montecincla cachinnans*, *Sholicola major*), all 4 buckets, 5–6 unknown clusters, some conflicts, and placeholder spectrogram PNGs drawn with numpy and matplotlib. Add a toggle in the app, `DATA_DIR = outputs/` or `outputs/mock/`, which falls back to mock when real files are missing.
5. Stack: **Streamlit + Plotly** (Python 3.11+). Keep dependencies small and list them in `app/requirements.txt`. Run with `streamlit run app/Home.py`.

## Pages (multipage Streamlit: `app/Home.py` + `app/pages/`)
1. **Overview**: KPI tiles (observations, species detected, possibly-new count, noise rejected, mean confidence). A donut of the 4 buckets. A map of observations (plotly scatter_map) coloured by bucket. A metrics panel from `metrics.json` (known top-1, open-set AUROC, conformal coverage, DBCV).
2. **Species results**: a filterable table (bucket, species, site, date, confidence range). Clicking a row opens a detail panel with media (audio player via `st.audio`, image via `st.image`), the spectrogram, the confidence bar, the conformal set as chips, audio vs image predictions side by side, the geo-prior plausibility badge, the 3 nearest known examples, and the explanation text.
3. **Acoustic signals**: a spectrogram gallery with a player, a noise-score histogram, and examples of rejected noise.
4. **Camera traps**: an image grid with bounding-box overlay if available, burst grouping by site and time.
5. **Unknown clusters**: an interactive 2-D UMAP scatter (`umap.parquet`) coloured by cluster. Clicking a cluster shows its medoid media, size, number of sites and days, DBCV, an artefact-flag warning, and a "top guess".
6. **Trends & ecology**: detections over time (`trends.parquet`) by species group, a site × species heatmap, and an "ecologically unusual" list (high confidence, low geo prior).
7. **Investigate first**: a queue sorted by `priority` showing why each item is ranked: conflict, OOD score, unusual score, cluster size. It has buttons **Confirm species / Mark as new / Mark as noise** that write to `outputs/feedback.csv` (`obs_id, action, label, timestamp`). This is our human-in-the-loop relabel step.

## Design
A clean scientific look: a dark-green header (#143d2d), off-white background, and one consistent colour per bucket (known = green, uncertain = amber, possibly_new = purple, noise = grey) used everywhere. Every number has a short tooltip explaining it in plain English. The app should still look good at 1280×720 for the demo projector.

## Done when
`python app/mock_data.py && streamlit run app/Home.py` runs with no errors, all 7 pages work on mock data, and the feedback buttons write rows. Then commit on branch `dashboard` and push it (`git push -u origin dashboard`). Don't open a PR. Finish with a short summary of the files, how to run them, and any assumptions about the data contract.
