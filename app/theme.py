"""Design system for Beyond the Canopy.

Field-guide look: a quiet paper ground, deep forest ink, one accent (forest green)
and four muted bucket colours drawn from the Okabe-Ito colour-blind-safe set.

Type: Newsreader (headings), IBM Plex Sans (interface, tabular figures),
IBM Plex Mono (observation ids only).
"""

from __future__ import annotations

import html
import streamlit as st

# ── Core palette ──────────────────────────────────────────────────────────────
ACCENT = "#1f4d3a"          # forest; buttons, active nav, key marks
ACCENT_DARK = "#163a2b"
BG_OFFWHITE = "#f3f4ef"     # page ground
TONE = "#e8eae2"            # one step darker: strips, sidebar
TONE_DEEP = "#dde1d6"       # active nav, hover
CARD_BG = "#fbfbf8"         # one step lighter: detail panels
BORDER_COLOR = "#d6dacf"    # only for widgets and tables
TEXT_PRIMARY = "#17211c"
TEXT_MUTED = "#4b5750"      # 7:1 on ground
ALERT = "#a3392a"           # conflicts, implausible
ALERT_BG = "#f4e2dd"

# Backwards-compatible aliases used across pages
HEADER_GREEN = ACCENT
HEADER_ACCENT = ACCENT_DARK

BUCKET_ORDER = ["known", "uncertain", "possibly_new", "noise"]

# Marks (charts, swatches): muted Okabe-Ito hues, distinguishable under deutan/protan.
BUCKET_COLORS = {
    "known": "#2b8a6e",        # bluish green
    "uncertain": "#d0962a",    # ochre
    "possibly_new": "#a8507f", # reddish purple
    "noise": "#8b918b",        # stone grey
}

# Text on tinted chips: darker of the same hue, WCAG AA on BUCKET_BG.
BUCKET_TEXT = {
    "known": "#1b5e4a",
    "uncertain": "#7a520b",
    "possibly_new": "#7e3660",
    "noise": "#474d48",
}

BUCKET_BG = {
    "known": "#dfeee7",
    "uncertain": "#f5ead2",
    "possibly_new": "#f2e1ea",
    "noise": "#e6e7e2",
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
    "implausible": (ALERT, ALERT_BG, "Implausible"),
}

# Categorical sequence for non-bucket series (species groups etc.)
SERIES_COLORS = ["#2b8a6e", "#d0962a", "#a8507f", "#3d6f99", "#8b918b", "#6b8f3a"]

FONT_SANS = "'IBM Plex Sans', system-ui, sans-serif"
FONT_SERIF = "'Newsreader', Georgia, serif"
FONT_MONO = "'IBM Plex Mono', ui-monospace, monospace"

_FONT_IMPORT = (
    "https://fonts.googleapis.com/css2?"
    "family=IBM+Plex+Mono:wght@400;500"
    "&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;1,400"
    "&family=Newsreader:ital,opsz,wght@0,6..72,500;0,6..72,600;1,6..72,400"
    "&display=swap"
)


def apply_theme() -> None:
    """Inject the stylesheet. Tuned for 1280x720 demo displays."""
    st.markdown(
        f"""
        <style>
        @import url('{_FONT_IMPORT}');

        :root {{
            --btc-sans: {FONT_SANS};
            --btc-serif: {FONT_SERIF};
            --btc-mono: {FONT_MONO};
            --btc-ink: {TEXT_PRIMARY};
            --btc-muted: {TEXT_MUTED};
            --btc-accent: {ACCENT};
            --btc-tone: {TONE};
        }}

        /* ── Base ───────────────────────────────────────────── */
        .stApp {{
            background-color: {BG_OFFWHITE};
            color: {TEXT_PRIMARY};
            font-family: var(--btc-sans);
            font-variant-numeric: tabular-nums;
        }}
        .stApp p, .stApp li, .stApp label, .stApp td, .stApp th,
        .stApp input, .stApp textarea, .stApp button,
        .stApp [data-testid="stMarkdownContainer"],
        .stApp [data-testid="stCaptionContainer"],
        .stApp [data-testid="stWidgetLabel"],
        .stApp [data-baseweb="select"] div,
        .stApp [data-baseweb="tag"] span {{
            font-family: var(--btc-sans);
        }}
        .stApp h1, .stApp h2, .stApp h3 {{
            font-family: var(--btc-serif);
            letter-spacing: -0.012em;
        }}
        .stApp code {{
            font-family: var(--btc-mono);
            font-size: 0.86em;
            background: {TONE};
            color: {TEXT_PRIMARY};
            padding: 0.05em 0.3em;
            border-radius: 3px;
        }}
        [data-testid="stDecoration"] {{ display: none; }}
        [data-testid="stHeader"] {{ background: {BG_OFFWHITE}; }}

        .block-container {{
            padding-top: 3.4rem !important;
            padding-bottom: 2.5rem !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
            max-width: 1400px;
        }}
        [data-testid="stCaptionContainer"], .stApp small {{
            color: {TEXT_MUTED};
        }}

        /* ── Sidebar ────────────────────────────────────────── */
        section[data-testid="stSidebar"] {{
            background-color: {TONE};
            border-right: none;
        }}
        section[data-testid="stSidebar"] * {{
            color: {TEXT_PRIMARY};
        }}
        section[data-testid="stSidebar"] h3 {{
            font-family: var(--btc-serif);
            font-weight: 600;
            font-size: 1.25rem;
            letter-spacing: -0.01em;
        }}
        [data-testid="stSidebarNav"] a {{
            border-radius: 4px;
            padding-top: 0.32rem;
            padding-bottom: 0.32rem;
            transition: background-color 160ms ease;
        }}
        [data-testid="stSidebarNav"] a span {{
            font-family: var(--btc-sans);
            font-size: 0.93rem;
            color: {TEXT_PRIMARY};
        }}
        [data-testid="stSidebarNav"] a:hover {{
            background-color: {TONE_DEEP};
        }}
        [data-testid="stSidebarNav"] a[aria-current="page"] {{
            background-color: {CARD_BG};
            box-shadow: inset 3px 0 0 {ACCENT};
        }}
        [data-testid="stSidebarNav"] a[aria-current="page"] span {{
            color: {ACCENT};
            font-weight: 600;
        }}
        [data-testid="stSidebarNavSeparator"] {{ display: none; }}
        [data-testid="stSidebarNavItems"] {{ padding-bottom: 0.6rem; }}

        /* ── Page header ────────────────────────────────────── */
        .btc-header {{
            display: flex;
            align-items: flex-end;
            justify-content: space-between;
            gap: 2rem;
            margin: 0 0 1.4rem 0;
        }}
        .btc-header h1 {{
            margin: 0;
            padding: 0;
            font-family: var(--btc-serif);
            font-size: 2.35rem;
            font-weight: 500;
            letter-spacing: -0.02em;
            line-height: 1.04;
            color: {TEXT_PRIMARY};
        }}
        .btc-header p {{
            margin: 0.4rem 0 0 0;
            font-size: 0.98rem;
            line-height: 1.45;
            color: {TEXT_MUTED};
            max-width: 62ch;
            text-wrap: pretty;
        }}
        .btc-source {{
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            font-size: 0.82rem;
            color: {TEXT_MUTED};
            white-space: nowrap;
            padding-bottom: 0.3rem;
        }}
        .btc-source b {{ color: {TEXT_PRIMARY}; font-weight: 600; }}
        .btc-dot {{
            width: 8px; height: 8px; border-radius: 50%;
            display: inline-block;
        }}

        /* ── KPI strip ──────────────────────────────────────── */
        div[data-testid="stHorizontalBlock"]:has(.btc-kpi) {{
            background: {TONE};
            border-radius: 4px;
            padding: 1rem 1.4rem 0.95rem 1.4rem;
            margin-bottom: 1.6rem;
            gap: 1rem;
        }}
        .btc-kpi {{ cursor: help; }}
        [data-testid="stMarkdownContainer"]:has(> .btc-kpi),
        [data-testid="stMarkdownContainer"]:has(.btc-kpi) {{
            margin-bottom: 0 !important;
        }}
        .btc-kpi-label {{
            display: flex;
            align-items: flex-start;
            min-height: 2.15em;
            gap: 0.45rem;
            font-size: 0.84rem;
            font-weight: 500;
            color: {TEXT_MUTED};
            margin-bottom: 0.15rem;
            line-height: 1.25;
        }}
        .btc-swatch {{
            flex: 0 0 auto;
            width: 9px; height: 9px;
            margin-top: 0.36em;
            border-radius: 2px;
            display: inline-block;
        }}
        .btc-kpi-value {{
            font-size: 1.85rem;
            font-weight: 500;
            letter-spacing: -0.02em;
            color: {TEXT_PRIMARY};
            line-height: 1.1;
            font-variant-numeric: tabular-nums lining-nums;
        }}
        .btc-kpi-sub {{
            font-size: 0.8rem;
            color: {TEXT_MUTED};
            margin-top: 0.15rem;
        }}

        /* ── Section titles, panels, notes ──────────────────── */
        .btc-section-title {{
            font-family: var(--btc-serif);
            font-size: 1.28rem;
            font-weight: 600;
            letter-spacing: -0.01em;
            color: {TEXT_PRIMARY};
            margin: 1.1rem 0 0.55rem 0;
            line-height: 1.2;
        }}
        .btc-section-title code {{
            font-family: var(--btc-mono);
            font-size: 0.62em;
            font-weight: 400;
            color: {TEXT_MUTED};
            background: transparent;
            padding: 0;
            margin-left: 0.25rem;
        }}
        .btc-card {{
            background: {CARD_BG};
            border-radius: 4px;
            padding: 0.85rem 1rem;
        }}
        .btc-id {{
            font-family: var(--btc-mono);
            font-size: 0.78rem;
            color: {TEXT_MUTED};
        }}
        .btc-chip {{
            display: inline-block;
            padding: 0.14rem 0.5rem;
            border-radius: 3px;
            font-size: 0.78rem;
            font-weight: 500;
            margin-right: 0.3rem;
            margin-bottom: 0.25rem;
            cursor: help;
        }}
        .btc-expl {{
            background: {TONE};
            padding: 0.65rem 0.85rem;
            border-radius: 4px;
            font-size: 0.9rem;
            line-height: 1.5;
            color: {TEXT_PRIMARY};
            margin: 0.45rem 0;
        }}
        .btc-warn {{
            background: {BUCKET_BG["uncertain"]};
            padding: 0.6rem 0.85rem;
            border-radius: 4px;
            font-size: 0.88rem;
            line-height: 1.5;
            color: {BUCKET_TEXT["uncertain"]};
            margin: 0.45rem 0;
        }}

        /* ── Legend list (Tremor donut-list pattern) ────────── */
        .btc-legend {{
            list-style: none;
            margin: -0.4rem 0 0 0;
            padding: 0 !important;
            width: 100%;
        }}
        .btc-legend li {{
            display: flex;
            align-items: center;
            gap: 0.55rem;
            padding: 0.34rem 0.5rem;
            margin: 0 !important;
            line-height: 1.3;
            border-radius: 4px;
            font-size: 0.9rem;
            cursor: help;
            transition: background-color 140ms ease;
        }}
        .btc-legend li:hover {{ background: {TONE}; }}
        .btc-leg-label {{ flex: 1 1 auto; color: {TEXT_PRIMARY}; white-space: nowrap; }}
        .btc-leg-val {{ font-weight: 500; color: {TEXT_PRIMARY}; min-width: 2.5rem; text-align: right; }}
        .btc-leg-pct {{ color: {TEXT_MUTED}; min-width: 2.6rem; text-align: right; font-size: 0.84rem; }}

        /* ── Streamlit widgets ──────────────────────────────── */
        div[data-testid="stHorizontalBlock"]:has(> div div[data-testid="stMetric"]) {{
            gap: 1rem;
        }}
        div[data-testid="stMetric"] {{
            background: transparent;
            border: none;
            padding: 0.2rem 0;
        }}
        div[data-testid="stMetricLabel"] p {{
            font-size: 0.84rem;
            font-weight: 500;
            color: {TEXT_MUTED};
        }}
        div[data-testid="stMetricValue"] {{
            font-family: var(--btc-sans);
            font-weight: 500;
            font-size: 1.7rem;
            letter-spacing: -0.015em;
            font-variant-numeric: tabular-nums lining-nums;
        }}
        div[data-testid="stMetricDelta"] {{
            font-size: 0.8rem;
        }}
        .stButton > button, .stDownloadButton > button {{
            border-radius: 4px;
            font-weight: 500;
            transition: background-color 150ms ease, transform 80ms ease, border-color 150ms ease;
        }}
        .stButton > button:active {{ transform: translateY(1px); }}
        .stButton > button[kind="primary"] {{
            background: {ACCENT};
            border-color: {ACCENT};
            color: #ffffff;
        }}
        .stButton > button[kind="primary"]:hover {{
            background: {ACCENT_DARK};
            border-color: {ACCENT_DARK};
        }}
        .stButton > button[kind="secondary"]:hover {{
            border-color: {ACCENT};
            color: {ACCENT};
        }}
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            border-radius: 4px;
        }}
        div[data-testid="stAlert"] {{ border-radius: 4px; }}
        div[data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) > div {{
            background-color: {TONE};
            color: {TEXT_PRIMARY};
        }}
        div[data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) p {{
            color: {TEXT_PRIMARY};
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_header(title: str, subtitle: str, badge: str = "") -> None:
    """Page title set in the serif, with the data source as a quiet status line."""
    badge_html = ""
    if badge:
        live = badge.upper().startswith("LIVE")
        dot = BUCKET_COLORS["known"] if live else BUCKET_COLORS["uncertain"]
        mode, _, rest = badge.partition(":")
        badge_html = (
            f'<div class="btc-source"><span class="btc-dot" style="background:{dot};"></span>'
            f"<b>{html.escape(mode.strip().capitalize())}</b>{html.escape(rest)}</div>"
        )
    st.markdown(
        f"""
        <div class="btc-header">
            <div>
                <h1>{html.escape(title)}</h1>
                <p>{html.escape(subtitle)}</p>
            </div>
            {badge_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi(
    label: str,
    value: str,
    tooltip: str,
    accent: str = ACCENT,
    subtext: str = "",
) -> None:
    """One figure in the KPI strip; hover shows the plain-English definition."""
    sub_html = f'<div class="btc-kpi-sub">{html.escape(subtext)}</div>' if subtext else ""
    safe_tip = html.escape(tooltip, quote=True)
    st.markdown(
        f"""
        <div class="btc-kpi" title="{safe_tip}">
            <div class="btc-kpi-label"><span class="btc-swatch" style="background:{accent};"></span>{html.escape(label)}</div>
            <div class="btc-kpi-value">{html.escape(value)}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def legend_list_html(rows: list[tuple[str, str, int, str]]) -> str:
    """Donut legend as a value list (after Tremor's donut + list block).

    rows: (label, colour, count, tooltip). Shows count and share, right-aligned.
    """
    total = sum(r[2] for r in rows) or 1
    items = "".join(
        f'<li title="{html.escape(tip, quote=True)}">'
        f'<span class="btc-swatch" style="background:{color};margin-top:0;"></span>'
        f'<span class="btc-leg-label">{html.escape(label)}</span>'
        f'<span class="btc-leg-val">{count:,}</span>'
        f'<span class="btc-leg-pct">{count / total:.0%}</span></li>'
        for label, color, count, tip in rows
    )
    return f'<ul class="btc-legend">{items}</ul>'


def chip_html(text: str, color: str, bg: str = TONE, tooltip: str = "") -> str:
    safe_tip = html.escape(tooltip, quote=True)
    return (
        f'<span class="btc-chip" title="{safe_tip}" '
        f'style="color:{color};background:{bg};">'
        f"{html.escape(text)}</span>"
    )


def bucket_chip(bucket: str) -> str:
    color = BUCKET_TEXT.get(bucket, TEXT_MUTED)
    bg = BUCKET_BG.get(bucket, TONE)
    label = BUCKET_LABELS.get(bucket, bucket)
    tip = BUCKET_TOOLTIPS.get(bucket, "")
    return chip_html(label, color, bg, tip)


def plausibility_chip(plausibility: str, geo_prior: float | None = None) -> str:
    color, bg, label = PLAUSIBILITY_STYLE.get(
        plausibility, (TEXT_MUTED, TONE, str(plausibility))
    )
    txt = f"{label} ({geo_prior:.2f})" if geo_prior is not None else label
    tip = (
        "Ecological plausibility from site habitat and season (geo-prior 0–1). "
        "Low score with high model confidence may indicate a rare vagrant or range shift."
    )
    return chip_html(txt, color, bg, tip)


def style_plotly(fig, height: int = 330, margin: dict | None = None):
    """Shared Plotly styling: transparent ground, Plex Sans, quiet grid."""
    m = margin or {"l": 18, "r": 18, "t": 34, "b": 28}
    fig.update_layout(
        height=height,
        margin=m,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="IBM Plex Sans, system-ui, sans-serif", size=12, color=TEXT_PRIMARY),
        title_font=dict(family="Newsreader, Georgia, serif", size=15, color=TEXT_PRIMARY),
        colorway=SERIES_COLORS,
        hoverlabel=dict(
            bgcolor="#ffffff",
            bordercolor=BORDER_COLOR,
            font=dict(family="IBM Plex Sans, system-ui, sans-serif", size=12, color=TEXT_PRIMARY),
        ),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0, font=dict(size=12), title_text=""),
    )
    fig.update_xaxes(gridcolor="#e1e4db", zerolinecolor="#d3d7cc", linecolor="#d3d7cc")
    fig.update_yaxes(gridcolor="#e1e4db", zerolinecolor="#d3d7cc", linecolor="#d3d7cc")
    return fig
