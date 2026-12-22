# Beyond the Canopy: pitch (3 min) and demo script (4 min)

Team HackHere · Ooty Hacks 2026 · Mission 02

Numbers marked ⟨…⟩ are filled from `outputs/metrics.json` and `data/adaption/a6_scores.json` after the final run.

## Pitch (3 minutes)

**1. The problem (30 s).**
The Nilgiris hold hundreds of species found nowhere else, monitored by a handful of people with recorders and camera traps. The bottleneck isn't collecting data. It's that thousands of hours of audio and images go unreviewed. And when a tool *does* label them, it guesses confidently even on species it has never seen.

**2. What we built (45 s).**
Beyond the Canopy listens and looks, and is honest about what it doesn't know:
- **Recognises** known species from bird audio (Perch 2.0) and camera traps (MegaDetector + BioCLIP 2).
- **Says "I don't know"** in a calibrated way: every prediction carries a 90% conformal set and an unfamiliarity score. Anything outside what it has learned routes to *possibly new*, not a wrong label.
- **Rejects noise**: rain, chainsaws, engines and empty frames.
- **Fuses sound and sight**: pairing a call with a photo of the same bird lifts top-1 from 87% (audio) and 90% (photo) to **98%**; if one input is missing or is pure noise, it falls back to the other instead of failing. (Synthetic pairs of clean inputs, so treat +8 points as the best case.)
- **Groups unknowns** into clusters, so a scientist reviews one cluster instead of 200 clips.
- **Checks ecology**: GBIF and a curated table of 370 Nilgiris species flag observations that are implausible here, and it hides the exact location of endangered species.
- **Ranks what to look at first** in a review queue with one-click human feedback.
- **Tells real decline from silence** (bonus mission): of 181 losses in the raw record, 120 hold up once coverage and firmware are accounted for, and 41 are ghosts. Presence calls are 92% correct on unseen sites, against 82% for the raw record.

**3. Proof, measured on data it never saw (45 s).**
We held out 20% of species entirely, and held out recordists for the known ones.
- Known species top-1 0.87 / top-5 0.96 on recordists it never heard (24,459 BirdCLEF clips, 182 species) · camera-trap zero-shot top-1 0.64 / top-5 0.84
- Unknown-species detection AUROC 0.91 on 36 species it was never trained on · noise rejection AUROC 0.9999 (rain, chainsaw, engines)
- Hidden species regroup on their own: 45 clusters, ARI 0.73 against the true species
- 90% prediction sets actually cover 91.0% of the time, with 1.15 species per set on average
- Stress tests (rain at 0 dB, chainsaw at −5 dB, IR night, motion blur, half-cropped animal): degraded inputs route to *uncertain*, never to a confident wrong answer.

**4. Adaption Labs: the Canopy Analyst (40 s).**
Raw scores aren't useful to a forest officer. We built 1,600 evidence-card → explanation pairs, enriched them with Adaption (dedup, rephrasing, reasoning traces, hallucination controls), and fine-tuned a small model with AutoScientist to write the explanation.
- Base model (Gemma 4 26B via Adaption): faithful 1.00, right decision 0.84, **plain language 0.28**, **right priority 0.50**.
- The same 2B model untrained: right decision 0.72, **right priority 0.11**.
- **Canopy Analyst (2B): faithful 1.00, right decision 1.00, plain language 1.00, right priority 1.00** on 160 unseen cards, and 0.98 priority on 119 hard edge cases (dead battery, audio–image conflict, out-of-range endemic), at about 1.3 s per answer on a laptop GPU. Adaption's AutoScientist found the training recipe and trained v1 (priority 0.94); we retrained the same recipe on a free Kaggle T4 with 220 extra field-note cards for v2. A 2B model beats a 26B one at this job. Every number and species it mentions is checked against the evidence card, and a guardrail keeps the stated priority tied to the evidence.
- **Adaption runs through the whole pipeline:** it cleaned our raw metadata (A1: 95% agreement with our rules, plus 11 real fixes such as outdated bird names), helped build the 370-species Nilgiris knowledge table (A2/A3), found the Canopy Analyst's training recipe and trained v1 (A5), and stress-tested it on 119 hard cases (A4): right decision 0.99 vs 0.71 untrained, right priority 0.78 vs 0.16.

**5. Close (20 s).**
It runs on a laptop GPU, works with only audio or only images, and tells the ranger what to look at first. Next: deploy it with field teams on real Nilgiris recorders, and feed their reviews back as training data.

## Demo script (4 minutes, React dashboard at http://localhost:3007)

Start it with `cd web && npm run dev`. The Streamlit app (`app/`) is the fallback.

| t | Page | Do | Say |
|---|---|---|---|
| 0:00 | Home `/` | Point at the KPI row and bucket donut | "Every observation lands in one of four buckets: known, uncertain, possibly new, noise." |
| 0:30 | Species `/species` | Open one *known* row, then one *uncertain* | "Here it's sure: a one-species 90% set. Here it says three species are plausible, so it doesn't pick one." |
| 1:10 | Acoustic `/acoustic` | Drag the compare slider: clean vs `rain_0db`, then `saw_m5db` of the same bird | "Same bird under rain: still identified. Under a chainsaw: it backs off to uncertain instead of guessing." |
| 1:50 | Camera `/camera` | Toggle the bbox overlay; show the `ir_night` and `blank` stress frames | "MegaDetector finds the animal, BioCLIP names it. An empty frame is caught as noise." |
| 2:30 | Clusters `/clusters` | Pick the biggest cluster | "These recordings don't match any species it was trained on, and they look like each other. One review instead of 40." |
| 3:00 | Trends `/trends` | Show a geo-prior flag and a masked endangered location | "It knows what belongs in the Nilgiris, and it never shows where an endangered animal was recorded." |
| 3:30 | Investigate `/investigate` | Click *Confirm* on the top item | "Top of the queue: the most unusual, conflicting or new things. Every click is saved as training data." |

**Backup if something breaks:** switch the Live/Mock toggle to *Mock* (or add `?src=mock`). Every page works offline. If the React app itself fails, run the Streamlit fallback: `python -m streamlit run app/Home.py`.
