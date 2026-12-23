# Beyond the Canopy: pitch (3 min)

Team Protectech (OTY006) · Ooty Hacks 2026 · Mission 02

## Pitch (3 minutes)

**1. The problem (30 s).**
The Nilgiris hold hundreds of species found nowhere else, monitored by a handful of people with recorders and camera traps. The bottleneck isn't collecting data. It's that thousands of hours of audio and images go unreviewed. And when a tool *does* label them, it guesses confidently even on species it has never seen.

**2. What we built (45 s).**
Beyond the Canopy listens and looks, and is honest about what it doesn't know:
- **Recognises** known species from bird audio (Perch 2.0) and camera traps (MegaDetector + BioCLIP 2).
- **Says "I don't know"** in a calibrated way: every prediction carries a 90% conformal set and an unfamiliarity score. Of clips from species it was never trained on, 80% are flagged *possibly new* or *uncertain*, and 20% are wrongly called known. The newer model in `predict.py` brings that down to 7% on a held-out sample.
- **Rejects noise**: rain, chainsaws, engines and empty frames.
- **Fuses sound and sight**: pairing a call with a photo of the same bird lifts top-1 from 87% (audio) and 90% (photo) to **98%**; if one input is missing or is pure noise, it falls back to the other instead of failing. (Synthetic pairs of clean inputs, so treat +8 points as the best case.)
- **Groups unknowns** into clusters, so a scientist reviews one cluster instead of 200 clips.
- **Checks ecology**: GBIF and a curated table of 370 Nilgiris species flag observations that are implausible here, and it hides the exact location of endangered species.
- **Ranks what to look at first** in a review queue with one-click human feedback.
- **Tells real decline from silence** (bonus mission): of 181 losses in the raw record, 123 hold up once coverage and firmware are accounted for, and 45 are ghosts. Presence calls are 92.5% correct on sites whose answers were hidden, against 82.5% for the raw record.

**3. Proof, measured on data it never saw (45 s).**
We held out 20% of species entirely, and held out recordists for the known ones.
- Known species top-1 0.87 / top-5 0.96 on recordists it never heard (24,459 BirdCLEF clips, 182 species) · photos of 31 Indian species top-1 0.83 / top-5 0.92 (273 iNaturalist photos, settings tuned on the same set; mostly not camera traps)
- Unknown-species detection AUROC 0.91 on 36 species it was never trained on · 98.9% of held-out noise clips rejected (AUROC 0.9997)
- Hidden species regroup on their own: 45 clusters, clustering score (ARI) 0.73 against the true species, where 1 is perfect and 0 is chance
- 90% prediction sets actually cover 91.0% of the time, with 1.15 species per set on average
- Stress tests (rain at 0 dB, chainsaw at −5 dB, IR night, motion blur, half-cropped animal): rain, engine and chainsaw clips were all handled as intended. Known weak spot: a dawn chorus with several birds at once was labelled as one species with 71% confidence, and dark camera frames are often misread.

**4. Adaption Labs: the Canopy Analyst (40 s).**
Raw scores aren't useful to a forest officer. We built evidence-card → explanation pairs and fine-tuned a small model on them to write the explanation. It wrote the text on the top review cards, marked "Canopy Analyst"; the other cards show a pipeline summary, marked as such.
- Base model (Gemma 4 26B via Adaption): faithful 1.00, right decision 0.84, **plain language 0.28**, **right priority 0.50**.
- The same 2B model untrained: right decision 0.72, **right priority 0.11**.
- **Canopy Analyst (2B): faithful 1.00, right decision 1.00, plain language 1.00, right priority 1.00** on 160 unseen cards, and 0.98 priority on 119 hard edge cases (dead battery, audio–image conflict, out-of-range endemic), at about 1.3 s per answer on a laptop GPU. Adaption's AutoScientist found the training recipe and trained v1 (priority 0.94); we retrained the same recipe on a free Kaggle T4 with 220 extra field-note cards for v2. A 2B model beats a 26B one at this job. Every number and species it mentions is checked against the evidence card, and a guardrail keeps the stated priority tied to the evidence.
- **Adaption runs through the whole pipeline:** it cleaned our raw metadata (A1: 95% agreement with our rules, plus 11 real fixes such as outdated bird names), drafted field descriptions for the 370-species Nilgiris table (A2/A3; the final text was rewritten by Claude from Wikipedia), found the Canopy Analyst's training recipe and trained v1 (A5), and stress-tested it on 119 hard cases (A4): right decision 0.99 vs 0.71 untrained, right priority 0.78 vs 0.16.

**5. Close (20 s).**
It runs on a laptop GPU, works with only audio or only images, and tells the ranger what to look at first. Next: deploy it with field teams on real Nilgiris recorders, and feed their reviews back as training data.

## Demo script

See [DEMO_SCRIPT.md](DEMO_SCRIPT.md), the only current version. **Backup:** switch the Live/Mock toggle to *Mock*, or run the Streamlit app: `python -m streamlit run app/Home.py`.
