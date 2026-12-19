"""Consistent scientific design system for Beyond the Canopy."""

from __future__ import annotations

import html
import streamlit as st

HEADER_GREEN = "#143d2d"
HEADER_ACCENT = "#215c45"
BG_OFFWHITE = "#f6f7f4"
CARD_BG = "#ffffff"
BORDER_COLOR = "#dde3da"
TEXT_PRIMARY = "#18241f"
TEXT_MUTED = "#55645c"

BUCKET_ORDER = ["known", "uncertain", "possibly_new", "noise"]

BUCKET_COLORS = {
    "known": "#1e7a4f",        # forest green
    "uncertain": "#d9822b",    # amber
    "possibly_new": "#7c4dff", # purple
    "noise": "#6c757d",        # grey
}

BUCKET_BG = {
    "known": "#e7f4ed",
    "uncertain": "#fdf0e2",
    "possibly_new": "#efeaff",
    "noise": "#eceff1",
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
    "plausible": ("#1e7a4f", "#e7f4ed", "Plausible here"),
    "rare_edge": ("#b86b14", "#fdf0e2", "Rare / edge"),
    "implausible": ("#b42318", "#fdeceb", "Implausible"),
}


def apply_theme() -> None:
    """Inject clean scientific CSS optimized for 1280x720 demo displays."""
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {BG_OFFWHITE};
            color: {TEXT_PRIMARY};
        }}
        .block-container {{
            padding-top: 0.9rem !important;
            padding-bottom: 1.5rem !important;
            padding-left: 1.4rem !important;
            padding-right: 1.4rem !important;
            max-width: 1400px;
        }}
        section[data-testid="stSidebar"] {{
            background-color: #eef2ec;
            border-right: 1px solid {BORDER_COLOR};
        }}
        section[data-testid="stSidebar"] * {{
            color: {TEXT_PRIMARY};
        }}
        section[data-testid="stSidebar"] .stRadio label {{
            font-size: 0.88rem;
        }}
        .btc-header {{
            background: linear-gradient(120deg, {HEADER_GREEN} 0%, {HEADER_ACCENT} 100%);
            color: #ffffff;
            padding: 0.85rem 1.25rem;
            border-radius: 10px;
            margin-bottom: 0.85rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
            box-shadow: 0 2px 8px rgba(20, 61, 45, 0.14);
        }}
        .btc-header h1 {{
            margin: 0;
            font-size: 1.38rem;
            font-weight: 700;
            letter-spacing: -0.01em;
            color: #ffffff;
            line-height: 1.2;
        }}
        .btc-header p {{
            margin: 0.18rem 0 0 0;
            font-size: 0.83rem;
            color: #d6e6de;
        }}
        .btc-badge {{
            background: rgba(255, 255, 255, 0.14);
            border: 1px solid rgba(255, 255, 255, 0.25);
            color: #f3faf6;
            padding: 0.24rem 0.62rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            white-space: nowrap;
        }}
        .btc-card {{
            background: {CARD_BG};
            border: 1px solid {BORDER_COLOR};
            border-radius: 10px;
            padding: 0.78rem 0.92rem;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.03);
        }}
        .btc-kpi {{
            background: {CARD_BG};
            border: 1px solid {BORDER_COLOR};
            border-top: 3px solid {HEADER_GREEN};
            border-radius: 9px;
            padding: 0.62rem 0.82rem;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.03);
            cursor: help;
        }}
        .btc-kpi-label {{
            font-size: 0.74rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            color: {TEXT_MUTED};
            margin-bottom: 0.18rem;
        }}
        .btc-kpi-value {{
            font-size: 1.48rem;
            font-weight: 700;
            color: {TEXT_PRIMARY};
            line-height: 1.15;
        }}
        .btc-kpi-sub {{
            font-size: 0.72rem;
            color: {TEXT_MUTED};
            margin-top: 0.16rem;
        }}
        .btc-section-title {{
            font-size: 0.94rem;
            font-weight: 700;
            color: {HEADER_GREEN};
            margin: 0.35rem 0 0.45rem 0;
            letter-spacing: -0.005em;
        }}
        .btc-chip {{
            display: inline-block;
            padding: 0.16rem 0.52rem;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 600;
            margin-right: 0.28rem;
            margin-bottom: 0.22rem;
            border: 1px solid transparent;
            cursor: help;
        }}
        .btc-expl {{
            background: #f1f5f2;
            border-left: 3px solid {HEADER_GREEN};
            padding: 0.55rem 0.75rem;
            border-radius: 0 6px 6px 0;
            font-size: 0.85rem;
            color: {TEXT_PRIMARY};
            margin: 0.35rem 0;
        }}
        .btc-warn {{
            background: #fff4e5;
            border-left: 3px solid #d9822b;
            padding: 0.5rem 0.75rem;
            border-radius: 0 6px 6px 0;
            font-size: 0.83rem;
            color: #6b3f08;
            margin: 0.35rem 0;
        }}
        div[data-testid="stMetric"] {{
            background: {CARD_BG};
            border: 1px solid {BORDER_COLOR};
            border-radius: 9px;
            padding: 0.55rem 0.75rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_header(title: str, subtitle: str, badge: str = "") -> None:
    """Render the dark-green banner header."""
    badge_html = f'<span class="btc-badge">{html.escape(badge)}</span>' if badge else ""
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
    accent: str = HEADER_GREEN,
    subtext: str = "",
) -> None:
    """Render a compact KPI card with plain-English hover tooltip."""
    sub_html = f'<div class="btc-kpi-sub">{html.escape(subtext)}</div>' if subtext else ""
    safe_tip = html.escape(tooltip, quote=True)
    st.markdown(
        f"""
        <div class="btc-kpi" style="border-top-color:{accent};" title="{safe_tip}">
            <div class="btc-kpi-label">{html.escape(label)} ⓘ</div>
            <div class="btc-kpi-value">{html.escape(value)}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def chip_html(text: str, color: str, bg: str = "#f0f2f0", tooltip: str = "") -> str:
    safe_tip = html.escape(tooltip, quote=True)
    return (
        f'<span class="btc-chip" title="{safe_tip}" '
        f'style="color:{color};background:{bg};border-color:{color}33;">'
        f"{html.escape(text)}</span>"
    )


def bucket_chip(bucket: str) -> str:
    color = BUCKET_COLORS.get(bucket, "#6c757d")
    bg = BUCKET_BG.get(bucket, "#eceff1")
    label = BUCKET_LABELS.get(bucket, bucket)
    tip = BUCKET_TOOLTIPS.get(bucket, "")
    return chip_html(label, color, bg, tip)


def plausibility_chip(plausibility: str, geo_prior: float | None = None) -> str:
    color, bg, label = PLAUSIBILITY_STYLE.get(
        plausibility, ("#55645c", "#eceff1", str(plausibility))
    )
    txt = f"{label} ({geo_prior:.2f})" if geo_prior is not None else label
    tip = (
        "Ecological plausibility from site habitat and season (geo-prior 0–1). "
        "Low score with high model confidence may indicate a rare vagrant or range shift."
    )
    return chip_html(txt, color, bg, tip)


def style_plotly(fig, height: int = 330, margin: dict | None = None):
    """Apply clean scientific styling to Plotly figures."""
    m = margin or {"l": 18, "r": 18, "t": 34, "b": 28}
    fig.update_layout(
        height=height,
        margin=m,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#ffffff",
        font=dict(family="Inter, Segoe UI, sans-serif", size=12, color=TEXT_PRIMARY),
        title_font=dict(size=13, color=HEADER_GREEN),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0),
    )
    return fig
