# Design references: Beyond the Canopy dashboard

The concept is **Night Canopy Observatory**: a bioacoustics field station in the Nilgiris shola forest at night. It should feel like a scientific instrument, not a SaaS admin panel.

## Look

| Item | Choice |
|---|---|
| Background | Near-black forest green `#0b1512`; panels `#11211b` / `#172c24`; sidebar `#07100d` |
| Text | Main `#e4ede5`, muted `#9fb3a8` |
| Accent (buttons, focus, active page) | Lichen green `#c5e17a` |
| Alert (conflicts, implausible, priority) | Ember `#ff8a6b` |
| Known / Uncertain / Possibly new / Noise | Moss `#46b98f` / Firefly amber `#f2c14e` / Orchid `#d46ee6` / Slate fog `#5f727c` |
| Title font | Fraunces (serif) |
| Interface font | Space Grotesk |
| Data and ID font | JetBrains Mono |
| Signature touches | Contour-line hills behind page titles, a waveform under each title, specimen-tag cards, faint film grain |
| Motion | Hover glow only. Off for users who prefer reduced motion |

## Components and where to look for references

| Component | Used on | Reference |
|---|---|---|
| Number cards (stat tiles) | Home, every page header row | [Tremor KPI cards](https://blocks.tremor.so), [Magic UI number ticker](https://magicui.design/docs/components/number-ticker) |
| Donut chart + value list | Home | [Tremor donut + list](https://blocks.tremor.so) |
| Map with dots | Home, Trends | [Carto dark-matter tiles](https://carto.com/basemaps), [eBird species maps](https://ebird.org/science/status-and-trends) |
| Score table (targets vs results) | Home | [Linear insights](https://linear.app), [Tremor tables](https://blocks.tremor.so) |
| Filter bar (dropdowns, date picker, slider) | Species Results | [shadcn/ui](https://ui.shadcn.com) select, date picker, slider |
| Data table (clickable rows) | Species Results | [shadcn/ui data table](https://ui.shadcn.com/docs/components/data-table) |
| Specimen tag card | Species Results, Investigate First | Museum herbarium / specimen labels (e.g. [NHM data portal](https://data.nhm.ac.uk)), [Kokonut UI cards](https://kokonutui.com) |
| Confidence bars (top 5 guesses) | Species Results | [Tremor bar list](https://blocks.tremor.so) |
| Audio player + spectrogram | Acoustic Signals | [Xeno-canto](https://xeno-canto.org) recording pages, [Merlin Bird ID](https://merlin.allaboutbirds.org) live spectrogram |
| Waveform strip | Page headers, Acoustic Signals | [Aceternity UI](https://ui.aceternity.com) background patterns, SoundCloud waveform |
| Photo grid with boxes | Camera Traps | [Wildlife Insights](https://www.wildlifeinsights.org), [Zooniverse Snapshot Safari](https://www.zooniverse.org) |
| Burst groups | Camera Traps | Google Photos "stacks" |
| Scatter plot (dot map of groups) | Unknown Clusters | [Embedding Projector](https://projector.tensorflow.org), [Nomic Atlas](https://atlas.nomic.ai) |
| Group card | Unknown Clusters | [Kokonut UI cards](https://kokonutui.com) |
| Line chart over time | Trends | [Tremor area/line charts](https://blocks.tremor.so) |
| Heatmap (species × site, hour × day) | Trends | [Observable Plot cell marks](https://observablehq.com/plot/marks/cell), GitHub contribution graph |
| Warning list ("unusual here") | Trends | [shadcn/ui alert](https://ui.shadcn.com/docs/components/alert) |
| Ranked review cards + priority badge | Investigate First | [Linear triage inbox](https://linear.app), [shadcn/ui badge](https://ui.shadcn.com/docs/components/badge) |
| Confirm / New / Noise buttons | Investigate First | [shadcn/ui button group](https://ui.shadcn.com/docs/components/button) |
| Sidebar menu | All | [shadcn/ui sidebar](https://ui.shadcn.com/docs/components/sidebar) (tinted active item with an accent edge) |
| Status pill (Live / Demo) | All | [Vercel deployment status dot](https://vercel.com) |
| Coloured tags (chips) | All | [shadcn/ui badge](https://ui.shadcn.com/docs/components/badge) |
| Tooltips | All | [Radix tooltip](https://www.radix-ui.com/primitives/docs/components/tooltip) |
| Empty-state message | All | [Kokonut UI empty states](https://kokonutui.com) |
| Glow border on hover | Cards, tags | [Aceternity glowing / spotlight cards](https://ui.aceternity.com), [Magic UI border beam](https://magicui.design) |
| Focus ring + film grain | All | [Magic UI](https://magicui.design) |

## Still to add

| Component | Page | Reference |
|---|---|---|
| Before/after slider (clean vs rain/chainsaw clip) | Acoustic Signals | [Kokonut UI / Aceternity compare slider](https://ui.aceternity.com/components/compare) |
| Base model vs Canopy Analyst bar chart (Adaption) | Home or a new "Analyst" page | [Tremor bar chart](https://blocks.tremor.so) |

## Rules

- No emoji, gradient banners, rainbow chips or identical rounded boxes.
- Hide the Streamlit toolbar (Deploy and menu) and the Plotly chart toolbar.
- Use tabular numbers, and keep labels to one line (cut with "…" if they don't fit).
- Keep the four decision colours distinguishable for colour-blind viewers. Don't use them for anything else.
- Use the specimen-tag card for any single observation.
- Recreate React-library components in CSS inside `app/theme.py`. No new JS or pip packages.
