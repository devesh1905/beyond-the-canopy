"""Beyond the Canopy — Overview (Home) page."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from data import load_bundle, render_sidebar_controls, source_badge
from theme import (
    BUCKET_COLORS,
    BUCKET_LABELS,
    BUCKET_ORDER,
    BUCKET_TOOLTIPS,
    HEADER_GREEN,
    apply_theme,
    legend_list_html,
    render_header,
    render_kpi,
    style_plotly,
)

st.set_page_config(
    page_title="Beyond the Canopy — Overview",
    page_icon=":material/forest:",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_theme()
mode = render_sidebar_controls()
bundle = load_bundle(mode)
df = bundle.results
metrics = bundle.metrics

render_header(
    "Beyond the Canopy",
    "Multimodal biodiversity AI for the Nilgiris (Western Ghats) — forest audio & camera traps",
    badge=source_badge(bundle),
)

# ── KPI tiles ─────────────────────────────────────────────────────────────────
n_obs = len(df)
n_species = int(df.loc[df["bucket"].isin(["known", "uncertain"]) & df["pred_label"].notna(), "pred_label"].nunique())
n_new = int((df["bucket"] == "possibly_new").sum())
n_noise = int((df["bucket"] == "noise").sum())
non_noise = df[df["bucket"] != "noise"]
mean_conf = float(non_noise["confidence"].mean()) if len(non_noise) else 0.0
n_conflicts = int(df["conflict"].sum()) if "conflict" in df.columns else 0

k1, k2, k3, k4, k5 = st.columns(5)
with k1:
    render_kpi(
        "Observations",
        f"{n_obs:,}",
        "Total audio clips, camera-trap frames, and synchronized fused events analysed.",
        accent=HEADER_GREEN,
        subtext=f"{n_conflicts} audio/image conflicts",
    )
with k2:
    render_kpi(
        "Species detected",
        f"{n_species}",
        "Unique Nilgiris species with at least one known or uncertain detection.",
        accent=BUCKET_COLORS["known"],
        subtext=f"Gallery: {metrics.get('n_known_species_in_gallery', '—')} species",
    )
with k3:
    render_kpi(
        "Possibly new",
        f"{n_new}",
        BUCKET_TOOLTIPS["possibly_new"],
        accent=BUCKET_COLORS["possibly_new"],
        subtext=f"{len(bundle.clusters)} clusters found",
    )
with k4:
    render_kpi(
        "Noise rejected",
        f"{n_noise}",
        BUCKET_TOOLTIPS["noise"],
        accent=BUCKET_COLORS["noise"],
        subtext=f"{(n_noise / n_obs * 100):.1f}% of stream" if n_obs else "—",
    )
with k5:
    render_kpi(
        "Mean confidence",
        f"{mean_conf:.1%}",
        "Average calibrated probability across non-noise detections.",
        accent=BUCKET_COLORS["uncertain"],
        subtext="Calibrated (non-noise)",
    )

# ── Main Row: Donut + Nilgiris Map ────────────────────────────────────────────
col_donut, col_map = st.columns([1.05, 1.95], gap="medium")

with col_donut:
    st.markdown('<div class="btc-section-title">Decision buckets</div>', unsafe_allow_html=True)
    counts = df["bucket"].value_counts().reindex(BUCKET_ORDER, fill_value=0)
    fig_donut = go.Figure(
        data=[
            go.Pie(
                labels=[BUCKET_LABELS[b] for b in BUCKET_ORDER],
                values=[int(counts[b]) for b in BUCKET_ORDER],
                hole=0.7,
                marker=dict(
                    colors=[BUCKET_COLORS[b] for b in BUCKET_ORDER],
                    line=dict(color="#0b1512", width=3),
                ),
                textinfo="none",
                sort=False,
                direction="clockwise",
                hovertemplate="<b>%{label}</b><br>%{value} observations (%{percent})<extra></extra>",
            )
        ]
    )
    fig_donut.add_annotation(
        text=f"{n_obs:,}<br><span style='font-size:12px;color:#9fb3a8'>observations</span>",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=30, color="#e4ede5", family="Fraunces, Georgia, serif"),
    )
    style_plotly(fig_donut, height=220, margin=dict(l=8, r=8, t=4, b=4))
    fig_donut.update_layout(showlegend=False)
    st.plotly_chart(fig_donut, width="stretch")
    st.markdown(
        legend_list_html(
            [
                (BUCKET_LABELS[b], BUCKET_COLORS[b], int(counts[b]), BUCKET_TOOLTIPS[b])
                for b in BUCKET_ORDER
            ]
        ),
        unsafe_allow_html=True,
    )

with col_map:
    st.markdown(
        '<div class="btc-section-title">Observations across the Nilgiris</div>',
        unsafe_allow_html=True,
    )
    map_df = df.dropna(subset=["lat", "lon"]).copy()
    if not map_df.empty:
        map_df["display_label"] = map_df["pred_common"].fillna(map_df["pred_label"]).fillna("Noise / empty")
        map_df["bucket_label"] = map_df["bucket"].map(BUCKET_LABELS)
        color_map = {BUCKET_LABELS[b]: BUCKET_COLORS[b] for b in BUCKET_ORDER}
        fig_map = px.scatter_map(
            map_df,
            lat="lat",
            lon="lon",
            color="bucket_label",
            color_discrete_map=color_map,
            category_orders={"bucket_label": [BUCKET_LABELS[b] for b in BUCKET_ORDER]},
            hover_name="display_label",
            hover_data={
                "obs_id": True,
                "site_id": True,
                "modality": True,
                "confidence": ":.1%",
                "bucket_label": False,
                "lat": ":.3f",
                "lon": ":.3f",
            },
            zoom=9.2,
            center=dict(lat=float(map_df["lat"].mean()), lon=float(map_df["lon"].mean())),
            map_style="carto-darkmatter",
        )
        fig_map.update_traces(marker=dict(size=9, opacity=0.85))
        style_plotly(fig_map, height=300, margin=dict(l=0, r=0, t=6, b=0))
        fig_map.update_layout(
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=0.02,
                xanchor="left",
                x=0.01,
                bgcolor="rgba(11,21,18,0.85)",
                title=None,
            )
        )
        st.plotly_chart(fig_map, width="stretch")
        st.caption("Endangered species coordinates are rounded to 0.1° for conservation safety.")
    else:
        st.info("No geospatial coordinates available in this dataset.")

# ── Metrics panel from metrics.json ───────────────────────────────────────────
st.markdown(
    '<div class="btc-section-title">Evaluation metrics <code>metrics.json</code></div>',
    unsafe_allow_html=True,
)
def _fmt(value, spec: str) -> str:
    """Format a metric, showing an em dash when metrics.json has no value."""
    try:
        return format(float(value), spec)
    except (TypeError, ValueError):
        return "—"


m1, m2, m3, m4, m5 = st.columns(5)
with m1:
    st.metric(
        "Known top-1",
        _fmt(metrics.get('known_top1'), '.1%'),
        help="Share of held-out known species observations where the #1 prediction is exact.",
    )
with m2:
    st.metric(
        "Open-set AUROC",
        _fmt(metrics.get('open_set_auroc'), '.3f'),
        help="Ability to separate unfamiliar/novel species from known species (1.0 = perfect, 0.5 = random).",
    )
with m3:
    st.metric(
        "Conformal coverage",
        _fmt(metrics.get('conformal_coverage'), '.1%'),
        delta=f"target {_fmt(metrics.get('conformal_target') or 0.90, '.0%')}",
        help="How often the true known species is contained inside the 90% conformal prediction set.",
    )
with m4:
    st.metric(
        "Cluster DBCV",
        _fmt(metrics.get('dbcv'), '.2f'),
        help="Density-Based Clustering Validation score (−1 to +1). Higher means tighter, better-separated unknown clusters.",
    )
with m5:
    mod_acc = metrics.get("modality_accuracy") or {}
    fused_acc = mod_acc.get("fused")
    audio_acc = mod_acc.get("audio_only")
    delta_txt = (
        f"+{(fused_acc - audio_acc)*100:.1f} pts vs audio"
        if fused_acc is not None and audio_acc is not None
        else None
    )
    st.metric(
        "Fused accuracy",
        f"{fused_acc:.1%}" if fused_acc is not None else "—",
        delta=delta_txt,
        help="Accuracy when combining audio and camera-trap evidence compared to audio alone.",
    )
