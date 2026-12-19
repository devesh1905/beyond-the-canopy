"""Daylight field station: the design system for Beyond the Canopy.

Apple-like white: #f5f5f7 ground, white cards with hairline borders and soft
shadows, one forest-green accent. Faint Nilgiri contour lines behind page
titles, a hairline waveform drawn from each page's own title, museum specimen
tags for single observations, and dark wells for spectrograms and frames.

Type: one sans family (system SF Pro on Apple, Inter elsewhere); mono only for IDs and coordinates.
"""

from __future__ import annotations

import hashlib
import html
import math
from urllib.parse import quote

import streamlit as st

# ── Daylight palette (Apple-like white) ──────────────────────────────────────
NIGHT = "#f5f5f7"          # page ground
NIGHT_DEEP = "#fbfbfd"     # sidebar
CANOPY = "#ffffff"         # cards
CANOPY_HI = "#f0f0f3"      # raised fill: hover, tags, selected
RULE = "rgba(0, 0, 0, 0.08)"         # hairlines and card borders
INK = "#1d1d1f"            # text, 16:1 on NIGHT
INK_MUTED = "#6e6e73"      # secondary text, 4.6:1 on NIGHT, 5:1 on white
INK_FAINT = "#86868b"      # axes
LICHEN = "#0a7d4f"         # the one accent (forest green), 5.3:1 on white
LICHEN_DEEP = "#086640"
EMBER = "#c2410c"          # conflicts, implausible, 5.2:1 on white
FIELD_EDGE = "#86868b"     # input and select edges: 3.6:1 on white
SHADOW = "0 1px 2px rgba(0, 0, 0, 0.04), 0 4px 16px rgba(0, 0, 0, 0.05)"
WELL = "#1d1d1f"           # dark wells for spectrograms and camera frames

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
ALERT_BG = "#fdeee6"

BUCKET_ORDER = ["known", "uncertain", "possibly_new", "noise"]

# Bucket marks for a white ground. Hue and lightness differ, so the four stay
# apart for colour-blind viewers and in greyscale.
BUCKET_COLORS = {
    "known": "#1f9d6b",
    "uncertain": "#b7791f",
    "possibly_new": "#8e44ad",
    "noise": "#6b7280",
}

# Chip text on each tint (AA on the tint).
BUCKET_TEXT = {
    "known": "#11704b",
    "uncertain": "#865811",
    "possibly_new": "#7a3596",
    "noise": "#4b5563",
}

BUCKET_BG = {
    "known": "#e8f6ef",
    "uncertain": "#fdf3e1",
    "possibly_new": "#f4ebf8",
    "noise": "#f1f2f4",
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
SERIES_COLORS = ["#2563eb", "#0891b2", "#c2410c", "#db2777", "#0a7d4f", "#ca8a04", "#64748b"]

# Unknown-cluster scatter: night-blooming hues, none equal to a bucket colour.
CLUSTER_COLORS = [
    "#2563eb", "#dc2626", "#0891b2", "#db2777", "#7c3aed",
    "#ea580c", "#0d9488", "#4f46e5", "#65a30d", "#a16207",
]

# Sequential heat for heatmaps and spectrogram-style bars.
HEAT_SCALE = [
    [0.0, "#0e1c17"], [0.25, "#173a2e"], [0.5, "#2f6f55"],
    [0.75, "#7fb86a"], [1.0, "#e9f2a0"],
]

FONT_UI = ("-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Inter', "
           "'Segoe UI Variable', system-ui, sans-serif")
FONT_DISPLAY = FONT_UI
FONT_MONO = "ui-monospace, 'SF Mono', 'Geist Mono', Menlo, monospace"
PLOTLY_FONT = "-apple-system, BlinkMacSystemFont, SF Pro Text, Inter, Segoe UI Variable, system-ui, sans-serif"

_FONT_IMPORT = (
    "https://fonts.googleapis.com/css2?"
    "family=Inter:ital,opsz,wght@0,14..32,400..600;1,14..32,500"
    "&family=Geist+Mono:wght@400"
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
        op = 1.0 if k % 4 == 0 else 0.6
        paths.append(
            f'<polyline points="{" ".join(pts)}" fill="none" stroke="#e5e5ea" '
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
            f'height="{h:.2f}" rx="{w * 0.25:.2f}" fill="#c7c7cc" fill-opacity="{op:.2f}"/>'
        )
    return (
        f'<svg class="btc-wave" viewBox="0 0 1000 {height}" preserveAspectRatio="none" '
        f'aria-hidden="true">{"".join(rects)}</svg>'
    )


def apply_theme() -> None:
    """Inject the stylesheet. Tuned for a 1280x720 projector."""
    from components import COMPONENT_CSS as component_css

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
        [data-testid="stHeaderActionElements"] {{ display: none !important; }}
        .stButton > button p {{ white-space: normal !important; overflow: visible !important; text-overflow: clip !important; line-height: 1.25; }}
        .stApp, .stApp * {{ font-feature-settings: "cv11", "ss01", "ss03"; }}
        .stApp code, .stApp pre, .btc-id, .btc-spec-cat {{ font-feature-settings: normal; }}

        /* ── Ground, grain, type ─────────────────────────────── */
        .stApp {{
            background: {NIGHT};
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
            opacity: 0;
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
            font-weight: 600;
            letter-spacing: -0.01em;
        }}
        .stApp code {{
            font-family: var(--btc-mono);
            font-size: 0.84em;
            background: {CANOPY_HI};
            color: {INK};
            padding: 0.05em 0.35em;
            border-radius: 4px;
        }}
        ::selection {{ background: {_rgba(LICHEN, 0.18)}; color: {INK}; }}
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
            box-shadow: none !important;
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
            font-weight: 600;
            font-size: 1.2rem;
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
            background: {CANOPY_HI};
        }}
        [data-testid="stSidebarNav"] a[aria-current="page"] span {{
            color: {INK};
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
        .btc-header-spec {{ overflow: hidden; padding-bottom: 1.6rem; }}
        .btc-header-row {{
            position: relative;
            z-index: 1;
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
            font-size: clamp(2.1rem, 3.6vw, 3rem);
            font-weight: 600;
            letter-spacing: -0.02em;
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
            background: {CANOPY};
            border: 1px solid {RULE};
            box-shadow: {SHADOW};
            font-size: 0.82rem;
            color: {INK_MUTED};
            white-space: nowrap;
        }}
        .btc-source b {{ color: {INK}; font-weight: 500; }}
        .btc-dot {{
            width: 7px; height: 7px; border-radius: 50%;
            display: inline-block;
        }}
        .btc-dot.live {{ box-shadow: 0 0 0 3px {BUCKET_BG["known"]}; }}

        /* ── Section titles, panels, notes ───────────────────── */
        .btc-section-title {{
            font-family: var(--btc-display);
            font-size: 1.3rem;
            font-weight: 600;
            letter-spacing: -0.01em;
            color: {INK};
            margin: 1.2rem 0 0.6rem 0;
            line-height: 1.15;
        }}
        .btc-card {{
            background: {CANOPY};
            border: 1px solid {RULE};
            border-radius: 14px;
            box-shadow: {SHADOW};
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
                {CANOPY};
            border: 1px solid {RULE};
            border-radius: 16px;
            box-shadow: {SHADOW};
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
            box-shadow: inset 0 0 0 1px {_rgba("#000000", 0.14)};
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
            overflow-wrap: break-word;
            word-break: break-word;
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
            font-size: 1.4rem;
            font-weight: 600;
            line-height: 1.1;
            letter-spacing: -0.015em;
            color: {INK};
        }}
        .btc-spec-sci {{
            font-family: var(--btc-display);
            font-style: italic;
            font-weight: 500;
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
            font-family: var(--btc-ui);
            font-weight: 400;
            font-size: 0.95rem;
            line-height: 1.55;
            color: {INK};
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
            min-height: 44px;
            border-radius: 999px;
            font-weight: 500;
            border: 1px solid {FIELD_EDGE};
            background: {CANOPY};
            color: {INK};
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
            transition: background-color 220ms var(--btc-ease), border-color 220ms var(--btc-ease),
                        color 220ms var(--btc-ease);
        }}
        .stButton > button:hover {{
            border-color: {INK_MUTED};
            background: {NIGHT};
        }}
        /* Primary keeps the accent to its edge and text, so ten queue rows
           don't paint the page lichen. */
        .stButton > button[kind="primary"] {{
            background: {CANOPY};
            border-color: {LICHEN};
            color: {LICHEN};
        }}
        .stButton > button[kind="primary"] p {{ color: {LICHEN}; font-weight: 500; }}
        .stButton > button[kind="primary"]:hover {{ background: {BUCKET_BG["known"]}; }}

        /* ── Fields: 3:1 edges, 40px controls, 44px hit areas ── */
        [data-baseweb="select"] > div,
        [data-testid="stMultiSelect"] div:has(> [data-testid="stMultiSelectTagsContainer"]),
        [data-testid="stSelectbox"] div:has(> input),
        [data-baseweb="input"],
        [data-testid="stDateInputField"],
        [data-testid="stNumberInputContainer"],
        [data-testid="stTextInputRootElement"] {{
            border: 1px solid {FIELD_EDGE} !important;
            border-radius: 10px !important;
            background-color: {CANOPY} !important;
            min-height: 42px;
        }}
        [data-baseweb="select"] > div:hover, [data-baseweb="input"]:hover {{ border-color: {INK_MUTED} !important; }}
        [data-baseweb="select"] > div:focus-within, [data-baseweb="input"]:focus-within {{ border-color: {LICHEN} !important; }}
        [data-baseweb="input"] input {{ min-height: 40px; }}
        /* Selected tags wrap and the field grows, so no tag sits under the field's icons. */
        [data-testid="stMultiSelect"] div:has(> [data-testid="stMultiSelectTagsContainer"]) {{ max-height: none !important; }}
        [data-testid="stMultiSelectTagsContainer"],
        [data-testid="stMultiSelectTagsContainer"] [role="group"] {{ flex-wrap: wrap !important; row-gap: 4px; }}
        [data-testid="stMultiSelectTagsContainer"] {{ padding-top: 3px; padding-bottom: 3px; }}
        [data-testid="stMultiSelectTagsContainer"] input {{ min-height: 32px; height: 32px; }}
        [data-testid="stDateInputFieldsScroller"] {{ padding-right: 8px; }}
        [data-testid="stMultiSelectTagsContainer"] [data-tag] {{
            background: {CANOPY_HI} !important;
            border: none;
            border-radius: 6px !important;
            min-height: 26px;
        }}
        [data-testid="stMultiSelectTagsContainer"] [data-tag] span {{ color: {INK} !important; }}
        [data-testid="stMultiSelectTagsContainer"] [data-tag] button {{
            color: {INK_MUTED} !important;
            min-width: 24px; min-height: 24px;
        }}
        [data-baseweb="select"] svg {{ color: {INK_MUTED}; }}
        [data-baseweb="popover"] li {{ min-height: 40px; }}
        [data-testid="stSlider"] [role="slider"] {{
            width: 22px !important; height: 22px !important;
            background: {LICHEN} !important;
            box-shadow: 0 0 0 3px {CANOPY}, 0 1px 4px rgba(0, 0, 0, 0.25);
            position: relative;
        }}
        [data-testid="stSlider"] [role="slider"]::after {{
            content: ""; position: absolute; inset: -11px; border-radius: 50%;
        }}
        [data-testid="stSlider"] {{ padding-left: 11px; padding-right: 11px; }}
        [data-testid="stSliderThumbValue"], [data-testid="stSliderTickBarMin"], [data-testid="stSliderTickBarMax"] {{
            font-family: var(--btc-ui) !important;
            color: {INK_MUTED} !important;
            background: transparent !important;
            font-size: 0.82rem;
        }}
        [data-testid="stRadioOption"],
        [data-testid="stCheckbox"] label[data-baseweb="checkbox"],
        [data-testid="stToggle"] label[data-baseweb="checkbox"] {{
            min-height: 44px;
            display: flex; align-items: center;
            padding-right: 0.6rem;
        }}
        [data-testid="stRadio"] [role="radiogroup"] {{ gap: 0.15rem 0.9rem; }}
        [data-testid="stExpander"] summary {{ min-height: 44px; display: flex; align-items: center; }}
        [data-testid="stSidebarNav"] a {{ min-height: 44px; display: flex; align-items: center; }}
        [data-testid="stSidebarCollapseButton"] button, [data-testid="stExpandSidebarButton"] {{ min-width: 44px; min-height: 44px; }}
        [data-testid="stTooltipHoverTarget"], [data-testid="stTooltipIcon"] {{
            min-width: 24px; min-height: 24px; display: inline-flex; align-items: center; justify-content: center;
        }}
        /* No toolbars over tables, images and charts. */
        [data-testid="stElementToolbar"], [data-testid="StyledFullScreenButton"] {{ display: none !important; }}
        /* Map attribution sits on its own dark ground so links and the focus ring read. */
        .maplibregl-ctrl-attrib, .maplibregl-ctrl.maplibregl-ctrl-attrib {{
            background: rgba(255, 255, 255, 0.92) !important;
            color: {INK_MUTED} !important;
            border-radius: 6px 0 0 0;
            padding: 2px 8px !important;
        }}
        .maplibregl-ctrl-attrib a {{ color: {INK_MUTED} !important; }}
        .maplibregl-ctrl-attrib-button {{ background-color: {INK_MUTED} !important; border-radius: 50%; }}

        div[data-testid="stAlert"] {{ border-radius: 10px; }}
        div[data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) > div {{
            background-color: {CANOPY};
            color: {INK};
        }}
        div[data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) p {{ color: {INK_MUTED}; }}
        /* Spectrograms and camera frames sit in dark rounded wells. */
        [data-testid="stImage"] img {{ border-radius: 12px; background: {WELL}; }}
        [data-testid="stImage"] {{ background: {WELL}; border-radius: 12px; overflow: hidden; }}
        /* Charts and tables sit on white cards. */
        [data-testid="stPlotlyChart"], [data-testid="stDeckGlJsonChart"], [data-testid="stDataFrame"] {{
            background: {CANOPY};
            border: 1px solid {RULE};
            border-radius: 14px;
            box-shadow: {SHADOW};
            overflow: hidden;
        }}
        [data-testid="stPlotlyChart"] {{ padding: 6px 6px 2px 6px; }}
        [data-testid="stExpander"] details {{ background: {CANOPY}; border: 1px solid {RULE}; border-radius: 14px; }}
        section[data-testid="stSidebar"] {{ box-shadow: none; }}
        [data-testid="stCaptionContainer"] {{ padding-right: 0.5rem; }}

        /* ── Queue rows: one hairline between items, no box around the tag ── */
        .btc-label {{ font-size: 0.86rem; font-weight: 500; color: {INK_MUTED}; margin: 0.6rem 0 0.3rem 0; }}
        .btc-clip {{ margin: 0.2rem 0 0.55rem 0; }}
        .btc-clip-name {{ font-family: var(--btc-display); font-weight: 600; letter-spacing: -0.01em; font-size: 1.1rem; color: {INK}; line-height: 1.2; }}
        .btc-clip-meta {{ font-size: 0.84rem; color: {INK_MUTED}; margin: 0.2rem 0 0.4rem 0; line-height: 1.45; }}
        .btc-un {{ list-style: none; margin: 0; padding: 0 !important; }}
        .btc-un li {{ margin: 0 !important; padding: 0.7rem 0 0.6rem 0; border-top: 1px solid {RULE}; }}
        .btc-un li:first-child {{ border-top: none; padding-top: 0.2rem; }}
        .btc-un-top {{ display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 0.2rem 0.8rem; }}
        .btc-un-name {{ font-family: var(--btc-display); font-weight: 500; font-size: 1rem; color: {INK}; }}
        .btc-row-rule {{ border-top: 1px solid {RULE}; margin: 0.4rem 0 1.1rem 0; }}

        {component_css}

        @media (prefers-reduced-motion: reduce) {{
            .stApp * {{ transition: none !important; animation: none !important; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_header(title: str, subtitle: str, badge: str = "", spectrum: bool = False) -> None:
    """Display title over Nilgiri contour lines, with the page's own waveform rule.

    spectrum=True (Home) swaps the waveform for the CosmicSpectrum accent.
    The badge says where the data comes from; the observation count lives in
    the readouts, so it is not repeated here.
    """
    badge_html = ""
    if badge:
        live = badge.upper().startswith("LIVE")
        dot_color = BUCKET_COLORS["known"] if live else BUCKET_COLORS["uncertain"]
        _, _, rest = badge.partition(":")
        folder = rest.split("(")[0].strip()
        badge_html = (
            f'<div class="btc-source" role="status"><span class="btc-dot{" live" if live else ""}" '
            f'style="background:{dot_color};"></span>'
            f"<b>{'Live data' if live else 'Demo data'}</b>&nbsp;in {html.escape(folder)}</div>"
        )
    if spectrum:
        from components import spectrum_svg

        accent = spectrum_svg()
    else:
        accent = waveform_svg(title)
    cls = "btc-header btc-header-spec" if spectrum else "btc-header"
    # One line: an indented line after a blank one would render as a code block.
    st.markdown(
        f'<div class="{cls}">{accent if spectrum else ""}'
        f'<div class="btc-header-row"><div><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>{badge_html}</div>'
        f'{"" if spectrum else accent}</div>',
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
_TINT_FOR_MARK = {v: BUCKET_BG[k] for k, v in BUCKET_COLORS.items()}


def chip_html(text: str, color: str, bg: str | None = None, tooltip: str = "") -> str:
    """Tinted chip. The background is always derived from the colour so chips
    stay legible on white whatever the caller passes as bg."""
    safe_tip = html.escape(tooltip, quote=True)
    fg = _TEXT_FOR_MARK.get(color, color)
    tint = _TINT_FOR_MARK.get(color) or (_rgba(color, 0.12) if color.startswith("#") else (bg or CANOPY_HI))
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
    note_html = f'<div class="btc-spec-note">{html.escape(note)}</div>' if note else ""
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
        paper_bgcolor=CANOPY,
        plot_bgcolor=CANOPY,
        font=dict(family=PLOTLY_FONT, size=12, color=INK_MUTED),
        title_font=dict(family=PLOTLY_FONT, size=15, color=INK),
        colorway=SERIES_COLORS,
        hoverlabel=dict(
            bgcolor=CANOPY,
            bordercolor="#d2d2d7",
            font=dict(family=PLOTLY_FONT, size=12, color=INK),
        ),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0,
            font=dict(size=12, color=INK), title_text="", bgcolor="rgba(0,0,0,0)",
        ),
        coloraxis_colorbar=dict(tickfont=dict(color=INK_MUTED), title_font=dict(color=INK_MUTED)),
    )
    grid = "#ececf0"
    fig.update_xaxes(gridcolor=grid, zerolinecolor="#d2d2d7", linecolor="#d2d2d7",
                     tickfont=dict(color=INK_MUTED), title_font=dict(color=INK_MUTED))
    fig.update_yaxes(gridcolor=grid, zerolinecolor="#d2d2d7", linecolor="#d2d2d7",
                     tickfont=dict(color=INK_MUTED), title_font=dict(color=INK_MUTED))
    return fig
