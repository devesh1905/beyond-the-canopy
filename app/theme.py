"""Night Canopy Observatory: the design system for Beyond the Canopy.

A bioacoustics field station in the Nilgiris shola forest, after dark.
Deep green-black ground, bioluminescent marks, Nilgiri contour lines behind
page titles, a waveform rule drawn from each page's own title, and museum
specimen tags for individual observations.

Type: Fraunces (display), Space Grotesk (interface), JetBrains Mono (data).
"""

from __future__ import annotations

import hashlib
import html
import math
from urllib.parse import quote

import streamlit as st

# ── Night palette ─────────────────────────────────────────────────────────────
NIGHT = "#0b1512"          # page ground: shola at night
NIGHT_DEEP = "#07100d"     # sidebar, deepest layer
CANOPY = "#11211b"         # first panel layer
CANOPY_HI = "#172c24"      # raised panel / hover
RULE = "rgba(214, 232, 220, 0.14)"   # thin specimen-tag rule
INK = "#e4ede5"            # moonlit text, 15:1 on NIGHT
INK_MUTED = "#9fb3a8"      # secondary text, 8:1 on NIGHT
INK_FAINT = "#71857a"      # axis ticks, captions on large type only
LICHEN = "#c5e17a"         # the one interactive accent
LICHEN_DEEP = "#a9c75a"
EMBER = "#ff8a6b"          # conflicts, implausible

# Backwards-compatible names used by the pages
ACCENT = LICHEN
HEADER_GREEN = LICHEN
HEADER_ACCENT = LICHEN_DEEP
BG_OFFWHITE = NIGHT
CARD_BG = CANOPY
TEXT_PRIMARY = INK
TEXT_MUTED = INK_MUTED
BORDER_COLOR = RULE
ALERT = EMBER
ALERT_BG = "rgba(255, 138, 107, 0.14)"

BUCKET_ORDER = ["known", "uncertain", "possibly_new", "noise"]

# Bioluminescent marks. Hue AND lightness differ (L* ~ 68 / 81 / 62 / 46), so the
# four stay apart under deuteranopia/protanopia and in greyscale on a projector.
BUCKET_COLORS = {
    "known": "#46b98f",         # moss / lichen-on-bark, bluish green
    "uncertain": "#f2c14e",     # firefly amber
    "possibly_new": "#d46ee6",  # ultraviolet orchid
    "noise": "#5f727c",         # slate fog
}

# Text colour for each bucket on dark tinted chips (AA on CANOPY).
BUCKET_TEXT = {
    "known": "#7fdcb6",
    "uncertain": "#f7d27f",
    "possibly_new": "#e7a3f2",
    "noise": "#a9bac3",
}

BUCKET_BG = {
    "known": "rgba(70, 185, 143, 0.15)",
    "uncertain": "rgba(242, 193, 78, 0.14)",
    "possibly_new": "rgba(212, 110, 230, 0.16)",
    "noise": "rgba(95, 114, 124, 0.24)",
}

BUCKET_LABELS = {
    "known": "Known",
    "uncertain": "Uncertain",
    "possibly_new": "Possibly new",
    "noise": "Noise",
}

BUCKET_TOOLTIPS = {
    "known": "High-confidence match to a known Nilgiris species with a single-species conformal set.",
    "uncertain": "Ambiguous signal or conflicting audio vs image prediction; needs closer look.",
    "possibly_new": "Unfamiliar embedding (empty 90% conformal set, high OOD score); potential novelty or rare variant.",
    "noise": "Non-biological sound or empty camera trigger rejected automatically.",
}

PLAUSIBILITY_STYLE = {
    "plausible": (BUCKET_TEXT["known"], BUCKET_BG["known"], "Plausible here"),
    "rare_edge": (BUCKET_TEXT["uncertain"], BUCKET_BG["uncertain"], "Rare / edge"),
    "implausible": (EMBER, ALERT_BG, "Implausible"),
}

# Categorical sequence for species groups and other non-bucket series.
SERIES_COLORS = ["#46b98f", "#f2c14e", "#d46ee6", "#6fb3ff", "#c5e17a", "#ff8a6b", "#9fb3a8"]

# Unknown-cluster scatter: night-blooming hues, none equal to a bucket colour.
CLUSTER_COLORS = [
    "#6fb3ff", "#ff8a6b", "#c5e17a", "#e7a3f2", "#5fd4d0",
    "#ffb86b", "#a59bff", "#ff6fa8", "#8fe3a0", "#d9c38c",
]

# Sequential heat for heatmaps and spectrogram-style bars.
HEAT_SCALE = [
    [0.0, "#0e1c17"], [0.25, "#173a2e"], [0.5, "#2f6f55"],
    [0.75, "#7fb86a"], [1.0, "#e9f2a0"],
]

FONT_DISPLAY = "'Fraunces', 'Iowan Old Style', Georgia, serif"
FONT_UI = "'Space Grotesk', system-ui, sans-serif"
FONT_MONO = "'JetBrains Mono', ui-monospace, monospace"
PLOTLY_FONT = "Space Grotesk, system-ui, sans-serif"

_FONT_IMPORT = (
    "https://fonts.googleapis.com/css2?"
    "family=Fraunces:ital,opsz,wght@0,9..144,300..700;1,9..144,300..600"
    "&family=JetBrains+Mono:wght@400;500"
    "&family=Space+Grotesk:wght@400;500;600"
    "&display=swap"
)


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return hex_color
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


# ── Generated motifs ──────────────────────────────────────────────────────────
def _contour_svg() -> str:
    """Nested, wobbling contour rings: a stylised Nilgiri hill in plan view."""
    paths = []
    for ring, (cx, cy, base) in enumerate(
        [(860, 150, 26)] * 11 + [(240, 230, 20)] * 6
    ):
        k = ring if ring < 11 else ring - 11
        r0 = base + k * 24
        pts = []
        for i in range(73):
            a = i / 72 * 2 * math.pi
            wob = (
                1
                + 0.13 * math.sin(3 * a + k * 0.55)
                + 0.07 * math.sin(5 * a + 1.3 + k * 0.3)
                + 0.04 * math.sin(9 * a + k)
            )
            pts.append(f"{cx + r0 * 1.55 * wob * math.cos(a):.1f},{cy + r0 * wob * math.sin(a):.1f}")
        op = 0.10 if k % 4 == 0 else 0.05
        paths.append(
            f'<polyline points="{" ".join(pts)}" fill="none" stroke="#c5e17a" '
            f'stroke-opacity="{op}" stroke-width="1"/>'
        )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 300" '
        'preserveAspectRatio="xMidYMid slice">' + "".join(paths) + "</svg>"
    )
    return "data:image/svg+xml," + quote(svg)


_CONTOURS = _contour_svg()

_GRAIN = "data:image/svg+xml," + quote(
    '<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160">'
    '<filter id="n"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" stitchTiles="stitch"/>'
    '<feColorMatrix values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 0.5 0"/></filter>'
    '<rect width="100%" height="100%" filter="url(#n)"/></svg>'
)


def waveform_svg(seed_text: str, bars: int = 150, height: int = 30) -> str:
    """A still waveform whose shape is derived from the page title, so each page
    carries its own call. Bars brighten toward the loudest part of the call."""
    seed = int(hashlib.md5(seed_text.encode()).hexdigest()[:8], 16)
    p1, p2, p3 = (seed % 97) / 15.0, (seed % 89) / 11.0, (seed % 83) / 7.0
    centre = 0.25 + (seed % 50) / 100.0
    rects = []
    w = 1000 / bars
    for i in range(bars):
        x = i / (bars - 1)
        env = math.exp(-((x - centre) ** 2) / 0.035) * 0.85 + 0.15
        osc = 0.55 + 0.45 * abs(math.sin(x * 37 + p1) * math.cos(x * 13 + p2) + 0.4 * math.sin(x * 91 + p3))
        amp = max(0.06, min(1.0, env * osc))
        h = amp * height
        op = 0.25 + 0.75 * amp
        rects.append(
            f'<rect x="{i * w:.2f}" y="{(height - h) / 2:.2f}" width="{w * 0.5:.2f}" '
            f'height="{h:.2f}" rx="{w * 0.25:.2f}" fill="#c5e17a" fill-opacity="{op:.2f}"/>'
        )
    return (
        f'<svg class="btc-wave" viewBox="0 0 1000 {height}" preserveAspectRatio="none" '
        f'aria-hidden="true">{"".join(rects)}</svg>'
    )


def apply_theme() -> None:
    """Inject the stylesheet. Tuned for a 1280x720 projector."""
    st.markdown(
        f"""
        <style>
        @import url('{_FONT_IMPORT}');

        :root {{
            --btc-display: {FONT_DISPLAY};
            --btc-ui: {FONT_UI};
            --btc-mono: {FONT_MONO};
            --btc-serif: {FONT_DISPLAY};
            --btc-ink: {INK};
            --btc-muted: {INK_MUTED};
            --btc-lichen: {LICHEN};
            --btc-canopy: {CANOPY};
            --btc-rule: {RULE};
            --btc-ease: cubic-bezier(0.22, 0.8, 0.24, 1);
        }}

        /* ── Ground, grain, type ─────────────────────────────── */
        .stApp {{
            background:
                radial-gradient(1200px 600px at 85% -10%, rgba(70, 185, 143, 0.07), transparent 60%),
                {NIGHT};
            color: {INK};
            font-family: var(--btc-ui);
            font-variant-numeric: tabular-nums;
        }}
        .stApp::before {{
            content: "";
            position: fixed;
            inset: 0;
            pointer-events: none;
            background-image: url("{_GRAIN}");
            opacity: 0.045;
            z-index: 0;
        }}
        .stApp p, .stApp li, .stApp label, .stApp td, .stApp th,
        .stApp input, .stApp textarea, .stApp button,
        .stApp [data-testid="stMarkdownContainer"],
        .stApp [data-testid="stCaptionContainer"],
        .stApp [data-testid="stWidgetLabel"],
        .stApp [data-baseweb="select"] div,
        .stApp [data-baseweb="tag"] span {{
            font-family: var(--btc-ui);
        }}
        .stApp h1, .stApp h2, .stApp h3 {{
            font-family: var(--btc-display);
            font-weight: 400;
            letter-spacing: -0.015em;
        }}
        .stApp code {{
            font-family: var(--btc-mono);
            font-size: 0.84em;
            background: {CANOPY_HI};
            color: {INK};
            padding: 0.05em 0.35em;
            border-radius: 4px;
        }}
        ::selection {{ background: {LICHEN}; color: {NIGHT}; }}
        [data-testid="stDecoration"] {{ display: none; }}
        [data-testid="stHeader"] {{ background: transparent; height: 0; min-height: 0; }}
        [data-testid="stToolbar"], [data-testid="stDeployButton"], [data-testid="stAppDeployButton"],
        [data-testid="stMainMenu"], [data-testid="stStatusWidget"] {{ display: none !important; }}
        .js-plotly-plot .modebar-container, .modebar {{ display: none !important; }}
        [data-testid="stCaptionContainer"], .stApp small {{ color: {INK_MUTED}; }}

        .block-container {{
            padding-top: 3.2rem !important;
            padding-bottom: 3rem !important;
            padding-left: 2.2rem !important;
            padding-right: 2.2rem !important;
            max-width: 1440px;
            position: relative;
            z-index: 1;
        }}

        /* Glowing focus ring (Kokonut/Magic UI style), keyboard only */
        .stApp *:focus-visible {{
            outline: 2px solid {LICHEN} !important;
            outline-offset: 2px;
            box-shadow: 0 0 0 5px {_rgba(LICHEN, 0.18)} !important;
            border-radius: 6px;
        }}

        /* ── Sidebar: the station's logbook spine ─────────────── */
        section[data-testid="stSidebar"] {{
            background: {NIGHT_DEEP};
            border-right: 1px solid {RULE};
        }}
        section[data-testid="stSidebar"] * {{ color: {INK}; }}
        section[data-testid="stSidebar"] h3 {{
            font-family: var(--btc-display);
            font-weight: 400;
            font-size: 1.45rem;
            letter-spacing: -0.01em;
        }}
        [data-testid="stSidebarNav"] a {{
            border-radius: 6px;
            padding-top: 0.38rem;
            padding-bottom: 0.38rem;
            transition: background-color 220ms var(--btc-ease);
        }}
        [data-testid="stSidebarNav"] a span {{
            font-family: var(--btc-ui);
            font-size: 0.95rem;
            color: {INK_MUTED};
        }}
        [data-testid="stSidebarNav"] a:hover {{ background: {CANOPY}; }}
        [data-testid="stSidebarNav"] a:hover span {{ color: {INK}; }}
        [data-testid="stSidebarNav"] a[aria-current="page"] {{
            background: {CANOPY};
            box-shadow: inset 3px 0 0 {LICHEN};
        }}
        [data-testid="stSidebarNav"] a[aria-current="page"] span {{
            color: {LICHEN};
            font-weight: 500;
        }}
        [data-testid="stSidebarNavSeparator"] {{ display: none; }}

        /* ── Page header with contour lines + waveform ───────── */
        .btc-header {{
            position: relative;
            margin: -0.6rem -0.6rem 1.6rem -0.6rem;
            padding: 1.4rem 0.6rem 0.2rem 0.6rem;
            background-image: url("{_CONTOURS}");
            background-size: cover;
            background-position: center;
        }}
        .btc-header-row {{
            display: flex;
            align-items: flex-end;
            justify-content: space-between;
            gap: 2rem;
        }}
        .btc-header h1 {{
            margin: 0;
            padding: 0;
            font-family: var(--btc-display);
            font-optical-sizing: auto;
            font-size: clamp(2.4rem, 4.2vw, 3.6rem);
            font-weight: 350;
            letter-spacing: -0.03em;
            line-height: 1;
            color: {INK};
        }}
        .btc-header p {{
            margin: 0.55rem 0 0 0;
            font-size: 1rem;
            line-height: 1.5;
            color: {INK_MUTED};
            max-width: 64ch;
            text-wrap: pretty;
        }}
        .btc-wave {{
            display: block;
            width: 100%;
            height: 30px;
            margin-top: 1.1rem;
        }}
        .btc-source {{
            display: inline-flex;
            align-items: center;
            gap: 0.5rem;
            padding: 0.4rem 0.75rem;
            border-radius: 999px;
            background: {_rgba("#0b1512", 0.7)};
            border: 1px solid {RULE};
            font-size: 0.82rem;
            color: {INK_MUTED};
            white-space: nowrap;
        }}
        .btc-source b {{ color: {INK}; font-weight: 500; }}
        .btc-dot {{
            width: 7px; height: 7px; border-radius: 50%;
            display: inline-block;
        }}
        .btc-dot.live {{ box-shadow: 0 0 0 3px {_rgba(BUCKET_COLORS["known"], 0.22)}, 0 0 10px {BUCKET_COLORS["known"]}; }}

        /* ── KPI readout ─────────────────────────────────────── */
        div[data-testid="stHorizontalBlock"]:has(.btc-kpi) {{
            background: {CANOPY};
            border: 1px solid {RULE};
            border-radius: 14px;
            padding: 1.05rem 1.3rem;
            margin-bottom: 1.8rem;
            gap: 0.9rem;
        }}
        div[data-testid="stHorizontalBlock"]:has(.btc-kpi) > div {{
            min-width: 0 !important;
        }}
        [data-testid="stMarkdownContainer"]:has(.btc-kpi) {{ margin-bottom: 0 !important; }}
        .btc-kpi {{
            display: grid;
            grid-template-columns: 4px 1fr;
            column-gap: 0.7rem;
            cursor: help;
        }}
        .btc-kpi-bar {{
            grid-row: 1 / span 3;
            border-radius: 2px;
            align-self: stretch;
        }}
        .btc-kpi-label {{
            font-size: 0.82rem;
            line-height: 1.25;
            color: {INK_MUTED};
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .btc-kpi-value {{
            font-family: var(--btc-ui);
            font-size: clamp(1.35rem, 2.1vw, 2.05rem);
            font-weight: 500;
            letter-spacing: -0.025em;
            color: {INK};
            line-height: 1.12;
            margin-top: 0.1rem;
            white-space: nowrap;
        }}
        .btc-kpi-sub {{
            font-size: 0.78rem;
            color: {INK_MUTED};
            margin-top: 0.1rem;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}

        /* ── Section titles, panels, notes ───────────────────── */
        .btc-section-title {{
            font-family: var(--btc-display);
            font-size: 1.5rem;
            font-weight: 400;
            letter-spacing: -0.015em;
            color: {INK};
            margin: 1.2rem 0 0.6rem 0;
            line-height: 1.15;
        }}
        .btc-section-title code {{
            font-family: var(--btc-mono);
            font-size: 0.5em;
            color: {INK_FAINT};
            background: transparent;
            padding: 0;
            margin-left: 0.4rem;
            vertical-align: middle;
        }}
        .btc-card {{
            background: {CANOPY};
            border: 1px solid {RULE};
            border-radius: 12px;
            padding: 0.85rem 1rem;
            transition: border-color 260ms var(--btc-ease), background-color 260ms var(--btc-ease);
        }}
        .btc-card:hover {{ border-color: {_rgba(LICHEN, 0.35)}; }}
        .btc-id {{
            font-family: var(--btc-mono);
            font-size: 0.76rem;
            color: {INK_MUTED};
        }}
        .btc-chip {{
            display: inline-block;
            padding: 0.12rem 0.5rem;
            border-radius: 5px;
            font-size: 0.78rem;
            font-weight: 500;
            margin-right: 0.3rem;
            margin-bottom: 0.25rem;
            cursor: help;
        }}
        .btc-expl {{
            background: {CANOPY_HI};
            padding: 0.7rem 0.9rem;
            border-radius: 10px;
            font-size: 0.92rem;
            line-height: 1.55;
            color: {INK};
            margin: 0.5rem 0;
        }}
        .btc-warn {{
            background: {BUCKET_BG["uncertain"]};
            padding: 0.65rem 0.9rem;
            border-radius: 10px;
            font-size: 0.9rem;
            line-height: 1.5;
            color: {BUCKET_TEXT["uncertain"]};
            margin: 0.5rem 0;
        }}

        /* ── Specimen tag ────────────────────────────────────── */
        .btc-specimen {{
            position: relative;
            background:
                linear-gradient(180deg, {_rgba("#e4ede5", 0.035)}, transparent 40%),
                {CANOPY};
            border: 1px solid {RULE};
            border-radius: 4px 14px 14px 4px;
            padding: 0.9rem 1.1rem 0.95rem 1.9rem;
            transition: border-color 260ms var(--btc-ease);
        }}
        .btc-specimen:hover {{ border-color: {_rgba(LICHEN, 0.4)}; }}
        .btc-specimen::before {{
            /* the string hole of a museum tag */
            content: "";
            position: absolute;
            left: 0.62rem;
            top: 1.05rem;
            width: 0.58rem;
            height: 0.58rem;
            border-radius: 50%;
            background: {NIGHT};
            box-shadow: inset 0 0 0 1px {RULE};
        }}
        .btc-spec-top {{
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            gap: 1rem;
            padding-bottom: 0.5rem;
            margin-bottom: 0.55rem;
            border-bottom: 1px dashed {RULE};
        }}
        .btc-spec-cat {{
            font-family: var(--btc-mono);
            font-size: 0.76rem;
            color: {INK_MUTED};
            overflow-wrap: anywhere;
        }}
        .btc-spec-aside {{ white-space: nowrap; font-size: 0.85rem; color: {INK_MUTED}; }}
        .btc-spec-aside b {{
            font-family: var(--btc-ui);
            font-size: 1.25rem;
            font-weight: 500;
            color: {EMBER};
            margin-left: 0.3rem;
        }}
        .btc-spec-name {{
            font-family: var(--btc-display);
            font-size: 1.55rem;
            font-weight: 420;
            line-height: 1.1;
            letter-spacing: -0.015em;
            color: {INK};
        }}
        .btc-spec-sci {{
            font-family: var(--btc-display);
            font-style: italic;
            font-size: 1rem;
            color: {INK_MUTED};
            margin: 0.1rem 0 0.45rem 0;
        }}
        .btc-spec-meta {{
            font-size: 0.82rem;
            color: {INK_MUTED};
            margin-bottom: 0.45rem;
        }}
        .btc-spec-note {{
            margin-top: 0.55rem;
            padding-top: 0.55rem;
            border-top: 1px solid {RULE};
            font-family: var(--btc-display);
            font-weight: 380;
            font-size: 0.98rem;
            line-height: 1.5;
            color: {INK};
        }}
        .btc-spec-note span {{
            font-family: var(--btc-ui);
            font-size: 0.78rem;
            color: {LICHEN};
            margin-right: 0.5rem;
        }}

        /* ── Spectral legend (bucket shares as heat bars) ────── */
        .btc-legend {{
            list-style: none;
            margin: -0.3rem 0 0 0;
            padding: 0 !important;
            width: 100%;
        }}
        .btc-legend li {{
            display: grid;
            grid-template-columns: 1fr auto auto;
            column-gap: 0.7rem;
            row-gap: 0.25rem;
            align-items: baseline;
            padding: 0.4rem 0.2rem;
            margin: 0 !important;
            font-size: 0.92rem;
            line-height: 1.25;
            cursor: help;
        }}
        .btc-leg-label {{ color: {INK}; white-space: nowrap; }}
        .btc-leg-val {{ font-weight: 500; color: {INK}; text-align: right; }}
        .btc-leg-pct {{ color: {INK_MUTED}; min-width: 2.6rem; text-align: right; font-size: 0.84rem; }}
        .btc-heat {{
            grid-column: 1 / -1;
            height: 6px;
            border-radius: 3px;
            background: {CANOPY_HI};
            overflow: hidden;
        }}
        .btc-heat i {{ display: block; height: 100%; border-radius: 3px; }}

        /* ── Streamlit widgets ───────────────────────────────── */
        div[data-testid="stMetric"] {{
            background: transparent;
            border: none;
            padding: 0.2rem 0;
        }}
        div[data-testid="stMetricLabel"] p {{
            font-size: 0.84rem;
            color: {INK_MUTED};
        }}
        div[data-testid="stMetricValue"] {{
            font-family: var(--btc-ui);
            font-weight: 500;
            font-size: clamp(1.3rem, 1.9vw, 1.8rem);
            letter-spacing: -0.02em;
        }}
        div[data-testid="stHorizontalBlock"]:has(> div div[data-testid="stMetric"]) {{
            gap: 0.9rem;
        }}
        div[data-testid="stHorizontalBlock"]:has(> div div[data-testid="stMetric"]) > div {{
            min-width: 0 !important;
        }}
        .stButton > button, .stDownloadButton > button {{
            border-radius: 999px;
            font-weight: 500;
            border: 1px solid {RULE};
            background: {CANOPY};
            color: {INK};
            transition: background-color 220ms var(--btc-ease), border-color 220ms var(--btc-ease),
                        color 220ms var(--btc-ease), transform 120ms var(--btc-ease);
        }}
        .stButton > button:hover {{
            border-color: {_rgba(LICHEN, 0.6)};
            color: {LICHEN};
            background: {CANOPY_HI};
        }}
        .stButton > button:active {{ transform: scale(0.98); }}
        .stButton > button[kind="primary"] {{
            background: {LICHEN};
            border-color: {LICHEN};
            color: {NIGHT};
        }}
        .stButton > button[kind="primary"] p {{ color: {NIGHT}; font-weight: 600; }}
        .stButton > button[kind="primary"]:hover {{
            background: {LICHEN_DEEP};
            border-color: {LICHEN_DEEP};
            color: {NIGHT};
            box-shadow: 0 0 18px {_rgba(LICHEN, 0.25)};
        }}
        div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div > div[data-testid="stHorizontalBlock"] .btc-specimen) {{
            border-color: {RULE};
            background: {_rgba("#11211b", 0.5)};
            border-radius: 14px;
        }}
        div[data-testid="stAlert"] {{ border-radius: 10px; }}
        div[data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) > div {{
            background-color: {CANOPY};
            color: {INK};
        }}
        div[data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) p {{ color: {INK_MUTED}; }}
        [data-testid="stImage"] img {{ border-radius: 8px; }}

        @media (prefers-reduced-motion: reduce) {{
            .stApp * {{ transition: none !important; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_header(title: str, subtitle: str, badge: str = "") -> None:
    """Display title over Nilgiri contour lines, with the page's own waveform rule."""
    badge_html = ""
    if badge:
        live = badge.upper().startswith("LIVE")
        dot_color = BUCKET_COLORS["known"] if live else BUCKET_COLORS["uncertain"]
        mode, _, rest = badge.partition(":")
        badge_html = (
            f'<div class="btc-source"><span class="btc-dot{" live" if live else ""}" '
            f'style="background:{dot_color};"></span>'
            f"<b>{html.escape(mode.strip().capitalize())}</b>{html.escape(rest)}</div>"
        )
    st.markdown(
        f"""
        <div class="btc-header">
            <div class="btc-header-row">
                <div>
                    <h1>{html.escape(title)}</h1>
                    <p>{html.escape(subtitle)}</p>
                </div>
                {badge_html}
            </div>
            {waveform_svg(title)}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi(
    label: str,
    value: str,
    tooltip: str,
    accent: str = LICHEN,
    subtext: str = "",
) -> None:
    """One instrument readout; a spectral bar in the reading's colour sits beside it."""
    sub_html = f'<div class="btc-kpi-sub">{html.escape(subtext)}</div>' if subtext else ""
    safe_tip = html.escape(tooltip, quote=True)
    bar = f"linear-gradient(0deg, {_rgba(accent, 0.15)}, {accent})" if accent.startswith("#") else accent
    st.markdown(
        f"""
        <div class="btc-kpi" title="{safe_tip}">
            <span class="btc-kpi-bar" style="background:{bar};"></span>
            <div class="btc-kpi-label">{html.escape(label)}</div>
            <div class="btc-kpi-value">{html.escape(value)}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def legend_list_html(rows: list[tuple[str, str, int, str]]) -> str:
    """Bucket shares as spectrogram-heat bars under the donut.

    rows: (label, colour, count, tooltip).
    """
    total = sum(r[2] for r in rows) or 1
    items = []
    for label, color, count, tip in rows:
        share = count / total
        items.append(
            f'<li title="{html.escape(tip, quote=True)}">'
            f'<span class="btc-leg-label">{html.escape(label)}</span>'
            f'<span class="btc-leg-val">{count:,}</span>'
            f'<span class="btc-leg-pct">{share:.0%}</span>'
            f'<span class="btc-heat"><i style="width:{max(share * 100, 1.5):.1f}%;'
            f'background:linear-gradient(90deg, {_rgba(color, 0.18)}, {_rgba(color, 0.65)} 55%, {color});"></i></span>'
            f"</li>"
        )
    return f'<ul class="btc-legend">{"".join(items)}</ul>'


_TEXT_FOR_MARK = {v: BUCKET_TEXT[k] for k, v in BUCKET_COLORS.items()}


def chip_html(text: str, color: str, bg: str | None = None, tooltip: str = "") -> str:
    """Tinted chip. The background is always derived from the colour so chips
    stay legible on the night ground whatever the caller passes as bg."""
    safe_tip = html.escape(tooltip, quote=True)
    fg = _TEXT_FOR_MARK.get(color, color)
    tint = _rgba(color, 0.16) if color.startswith("#") else (bg or CANOPY_HI)
    return (
        f'<span class="btc-chip" title="{safe_tip}" '
        f'style="color:{fg};background:{tint};">'
        f"{html.escape(text)}</span>"
    )


def bucket_chip(bucket: str) -> str:
    color = BUCKET_COLORS.get(bucket, INK_MUTED)
    label = BUCKET_LABELS.get(bucket, bucket)
    tip = BUCKET_TOOLTIPS.get(bucket, "")
    return chip_html(label, color, None, tip)


def plausibility_chip(plausibility: str, geo_prior: float | None = None) -> str:
    fg, bg, label = PLAUSIBILITY_STYLE.get(plausibility, (INK_MUTED, CANOPY_HI, str(plausibility)))
    txt = f"{label} ({geo_prior:.2f})" if geo_prior is not None else label
    tip = (
        "Ecological plausibility from site habitat and season (geo-prior 0–1). "
        "Low score with high model confidence may indicate a rare vagrant or range shift."
    )
    safe_tip = html.escape(tip, quote=True)
    return (
        f'<span class="btc-chip" title="{safe_tip}" style="color:{fg};background:{bg};">'
        f"{html.escape(txt)}</span>"
    )


def specimen_html(
    catalogue: str,
    common: str,
    sci: str = "",
    meta: str = "",
    chips: str = "",
    note: str = "",
    aside: str = "",
) -> str:
    """A museum specimen tag for one observation.

    catalogue: obs_id (mono). common/sci: names (sci set in italic serif).
    meta and chips are trusted HTML built by the caller; note is the field note.
    """
    sci_html = f'<div class="btc-spec-sci">{html.escape(sci)}</div>' if sci and sci != common else ""
    meta_html = f'<div class="btc-spec-meta">{meta}</div>' if meta else ""
    note_html = f'<div class="btc-spec-note"><span>Field note</span>{note}</div>' if note else ""
    aside_html = f'<span class="btc-spec-aside">{aside}</span>' if aside else ""
    return (
        f'<div class="btc-specimen">'
        f'<div class="btc-spec-top"><span class="btc-spec-cat">No. {html.escape(str(catalogue))}</span>{aside_html}</div>'
        f'<div class="btc-spec-name">{html.escape(common)}</div>'
        f"{sci_html}{meta_html}<div>{chips}</div>{note_html}"
        f"</div>"
    )


def style_plotly(fig, height: int = 330, margin: dict | None = None):
    """Night styling for Plotly: transparent ground, hairline grid, the palette."""
    m = margin or {"l": 18, "r": 18, "t": 34, "b": 28}
    fig.update_layout(
        height=height,
        margin=m,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=PLOTLY_FONT, size=12, color=INK_MUTED),
        title_font=dict(family="Fraunces, Georgia, serif", size=16, color=INK),
        colorway=SERIES_COLORS,
        hoverlabel=dict(
            bgcolor=CANOPY_HI,
            bordercolor=_rgba(LICHEN, 0.5),
            font=dict(family=PLOTLY_FONT, size=12, color=INK),
        ),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0,
            font=dict(size=12, color=INK), title_text="", bgcolor="rgba(0,0,0,0)",
        ),
        coloraxis_colorbar=dict(tickfont=dict(color=INK_MUTED), title_font=dict(color=INK_MUTED)),
    )
    grid = "rgba(228, 237, 229, 0.07)"
    fig.update_xaxes(gridcolor=grid, zerolinecolor="rgba(228,237,229,0.14)", linecolor="rgba(228,237,229,0.14)",
                     tickfont=dict(color=INK_MUTED), title_font=dict(color=INK_MUTED))
    fig.update_yaxes(gridcolor=grid, zerolinecolor="rgba(228,237,229,0.14)", linecolor="rgba(228,237,229,0.14)",
                     tickfont=dict(color=INK_MUTED), title_font=dict(color=INK_MUTED))
    return fig
