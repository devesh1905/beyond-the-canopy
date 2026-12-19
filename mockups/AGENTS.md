# AGENTS.md: run the UI wireframes only

For an AI agent (or a person) on a brand-new laptop with no context.

## What this is

Static, coded mock screens of the **Beyond the Canopy** biodiversity dashboard (Nilgiris, Western Ghats), each with a greyscale **wireframe mode**. Plain HTML, CSS and JavaScript in this folder only.

- No backend, no data pipeline, no API keys.
- No Python or Node needed to view them. A browser is enough.
- All numbers are illustrative mock data from `mock-data.js`.

## Get it

The repo is private, so you need GitHub access to `devesh1905/beyond-the-canopy`.

Whole repo:

```sh
git clone https://github.com/devesh1905/beyond-the-canopy.git
cd beyond-the-canopy/mockups
```

Only this folder (sparse checkout, skips the data and models):

```sh
git clone --filter=blob:none --no-checkout https://github.com/devesh1905/beyond-the-canopy.git
cd beyond-the-canopy
git sparse-checkout init --cone
git sparse-checkout set mockups
git checkout main
cd mockups
```

## Run

**Option 1: open the file.** Double-click `mockups/index.html`, or open it from the browser. file:// works.

- Windows PowerShell: `Start-Process .\index.html` (from inside `mockups`)
- macOS: `open index.html`
- Linux: `xdg-open index.html`

**Option 2: any static server**, then open http://localhost:8620

- Windows PowerShell, from the repo root: `python -m http.server 8620 -d mockups` (or `py -m http.server 8620 -d mockups`)
- macOS / Linux, from the repo root: `python3 -m http.server 8620 -d mockups`
- With Node instead: `npx serve mockups -l 8620`

Stop the server with Ctrl+C.

## Wireframe mode

- Button: **Show wireframe** at the bottom of the sidebar (inside **Menu** on narrow screens). Press again for **Show hi-fi mock**.
- URL: add `?wire` to any page, e.g. `home.html?wire`. `?wire=0` forces hi-fi.
- The choice is remembered while you move between pages.

## Screens

| File | Screen |
|---|---|
| `index.html` | All screens (overview, links to both modes) |
| `home.html` | Home |
| `species-results.html` | Species results |
| `acoustic-signals.html` | Acoustic signals (with the before/after stress-test slider) |
| `camera-traps.html` | Camera traps |
| `unknown-clusters.html` | Unknown clusters |
| `trends-ecology.html` | Trends and ecology |
| `investigate-first.html` | Investigate first |
| `analyst.html` | Canopy Analyst (base model vs Canopy Analyst) |

## Offline

Fonts come from Google Fonts (Inter, Geist Mono) with system fallbacks (SF Pro on Apple, Segoe UI on Windows). Offline, everything still works; only the font may differ slightly.

## Rules for an agent editing these files

- Plain HTML/CSS/JS only. No frameworks, no build step, no npm packages.
- Shared files: `styles.css` (tokens, components, `body.wire` overrides), `mock-data.js` (`window.MOCK`), `app.js` (sidebar, toggle, charts, interactions). Each page is a thin HTML file with mount points (`id`s) that `app.js` fills, keyed by `<body data-page="...">`.
- Keep pages openable from file://: never `fetch()` local files; load data with a `<script>` tag.
- Keep the design rules in [`../docs/design-references.md`](../docs/design-references.md): the four bucket colours (known, uncertain, possibly new, noise) mean only buckets; specimen-tag card for any single observation; one sans family, mono only for real IDs and coordinates; no emoji, side stripes, eyebrow caps or gradient blobs; 44 px targets, visible focus, `prefers-reduced-motion` honoured.
- The hi-fi look is a white theme: page #f5f5f7, white cards with a hairline border and soft shadow, one forest-green accent (#0a7d4f) used sparingly, dark wells only for spectrograms and camera frames.
- Every colour is a token in `:root`; wireframe values are the `--w-*` tokens. New colours go there, not inline. Keep text at 4.5:1 or better (#6e6e73 is the lightest text colour).
- Icons: Lucide only (ISC licence), inlined in `app.js` as `ICONS` and drawn with `icon(name)`. To add one, fetch `https://api.iconify.design/lucide/<name>.svg` (or search with Better Icons) and paste its inner paths into `ICONS`. No icon fonts or external icon requests. Use icons only for navigation, actions, source and status.
- Label mock values as mock. Do not present them as pipeline results.
- Check 1440 px and 390 px, in both modes, with no console errors.

## Don't

For wireframe work, do not run anything else in the repo: not the data pipeline (`canopy/`, `scripts/`), not the Streamlit app (`app/`), not the Next.js app (`web/`). None of it is needed, and it needs data, models and installs that this folder does not.
