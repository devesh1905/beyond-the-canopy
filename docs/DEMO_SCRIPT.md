# Demo script: click by click (about 4 minutes)

You don't need to know anything about birds. You're showing a tool; the expert would use it.
Rule: never name a bird yourself. Say "the model thinks…" or "the model isn't sure, so it asks a human".

**Before you start:** run `uv run python scripts/export_web_data.py`, then `cd web; npm run dev`, and open http://localhost:3007.
Backup if anything breaks: add `?src=mock` to the URL (mock data), or run the Streamlit app.

| # | Click | Say |
|---|---|---|
| 1 | **Home** page | "A forest recorder and camera traps capture thousands of observations. We recognise known species, flag unknown ones, throw out noise, and rank what a scientist should look at first." |
| 2 | Point at the numbers row | "Top-1 87% on recordists it never heard. Detects species it was never trained on with AUROC 0.91. Rain and chainsaws are rejected 99.99% of the time." |
| 3 | **Investigate** | "This is the review queue, ranked. Nobody reviews 7,000 rows; they start at the top." |
| 4 | First card: point at the purple **Possibly new** tag, press ▶ | "The model has never heard this species. Instead of guessing a wrong name, it says *possibly new* and how unfamiliar it is." |
| 5 | Read the card's one-line explanation | "This explanation is written by our Canopy Analyst, a small model we trained on Adaption's recipe. Every number in it is checked against the evidence." |
| 6 | Press **Confirm** or **Flag** | "The expert's click is saved and becomes training data." |
| 7 | Filter **In a candidate cluster** → **Clusters** page | "Similar unknown sounds group together, so an expert checks one cluster instead of 300 clips. Hidden species regroup with 73% agreement to the truth." |
| 8 | **Acoustic** page, a card with rain or chainsaw | "Stress test: heavy chainsaw noise. It goes to *uncertain* or *noise*, never a confident wrong answer." |
| 9 | **Camera** page | "Same for camera traps: night IR, blur, half-cropped animals drop in confidence instead of flipping." |
| 10 | **Trends** page | "Over time this shows what's changing at each site." |
| 10b | **Ghost population** page, then the **Ghost loss** tab | "The bonus mission. The raw record shows 181 species losses. But recorders ran less in the North, and new firmware in the South raised false alarms. Corrected for that, 120 losses hold up and 41 were ghosts: the species went quiet, but we don't think it left. On sites with known answers, 45 of our 49 confirmed losses were real. And this is the best 30-unit plan for checking the rest in the field." |
| 11 | Back to **Investigate**, point at the analyst chart | "Adaption runs through the whole pipeline: it cleaned our data, built our species knowledge, and found the recipe for the Canopy Analyst. Our 2B model picks the right priority every time on unseen cards; a 26B model gets 50%. It runs offline on a laptop." |
| 12 | Close | "Next: real Nilgiris recorders with field teams, and their reviews feed back as training data." |

**If a judge asks something you don't know:** "Good question; the numbers are in docs/ and progress.html, and my teammate can go deeper."

**Likely questions, short answers**
- *How do you know it's a new species?* It doesn't claim that; it says the sound is unlike anything it learned, and ranks it for an expert.
- *Is the multimodal result real data?* Synthetic pairs of real recordings and real photos of the same species; it's the best case, and we say so.
- *Why Adaption?* Its AutoScientist found the training recipe for a 2B model that beats a 26B one at explaining detections; we retrained that recipe on a free Kaggle GPU with extra field-note cards. It runs on a laptop.
