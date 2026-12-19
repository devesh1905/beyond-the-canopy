# Beyond the Canopy: coded mock screens

> AI agent on a new machine? Read [AGENTS.md](AGENTS.md) first. It explains how to run only these mock screens, with nothing else installed.

Coded mock screens and wireframes of the Beyond the Canopy dashboard. They are a design artefact, separate from the real apps in `app/` (Streamlit) and `web/` (Next.js). Plain HTML, CSS and JavaScript: no build step, no frameworks, no npm. All data is illustrative mock data from `mock-data.js`.

## Open them

- Double-click `index.html` (file:// works), or
- serve the folder: `python -m http.server 8620 -d mockups` from the repo root, then open http://localhost:8620

## Wireframe mode

Every page has two looks from the same markup:

- **Hi-fi mock:** a light, white field-station theme: white cards on #f5f5f7, one deep forest-green accent, colour-blind-safe bucket colours, dark "instrument" wells for spectrograms and camera frames.
- **Wireframe:** greyscale low-fi boxes with component labels.

Switch with the **Show wireframe** button at the bottom of the sidebar (in the Menu on phones), or add `?wire` to any URL, for example `home.html?wire`. `?wire=0` forces the hi-fi look. The choice is remembered while you move between pages.

## Screens

| File | Screen | What it shows |
|---|---|---|
| `index.html` | All screens | Overview with links to each screen in both modes |
| `home.html` | Home | Number cards, decision-bucket donut, Nilgiris site map, evaluation bars, base model vs Canopy Analyst |
| `species-results.html` | Species results | Filter bar (bucket chips, site, source, confidence, search), data table, specimen tag on row click |
| `acoustic-signals.html` | Acoustic signals | Before and after stress-test compare slider, stress-test table, noise-score strip plot, spectrogram gallery, rejected noise |
| `camera-traps.html` | Camera traps | Frame grid with detection boxes, burst view, box toggle, specimen tag |
| `unknown-clusters.html` | Unknown clusters | Embedding scatter (by bucket or by cluster), cluster inspector, all-clusters table |
| `trends-ecology.html` | Trends and ecology | Line chart with keyboard crosshair, species-by-site heatmap, "unusual here" list |
| `investigate-first.html` | Investigate first | Ranked review cards, signal filter chips, Confirm / Mark as new / Mark as noise with an Undo toast, recorded feedback |
| `analyst.html` | Canopy Analyst | Base model vs Canopy Analyst score bars, the same evidence explained by both, score definitions |

## Files

- `styles.css`: design tokens, components, the wireframe overrides (`body.wire`) and the responsive rules.
- `mock-data.js`: Nilgiris sites, species, observations, clusters, metrics and analyst scores (`window.MOCK`).
- `app.js`: sidebar, wireframe toggle, inline SVG charts (donut, bars with hover trace, line, heatmap, scatter, spectrograms, camera frames) and the page interactions.

## Icons

Icons are from **[Lucide](https://lucide.dev)** (ISC licence), one set at one stroke weight (1.75). They were fetched as SVG from the [Iconify API](https://api.iconify.design), the icon source that [Better Icons](https://github.com/better-auth/better-icons) searches, and are inlined in `app.js` (`ICONS`, drawn with `currentColor`) so the pages still work from file:// and offline. They appear only where they help scanning: navigation, the review actions, the source (audio, image, fused) and alert chips.

Design rules live in [`docs/design-references.md`](../docs/design-references.md). Checked at 1440 and 390 px in both modes; Hallmark sloplint reports 0 FAIL.
