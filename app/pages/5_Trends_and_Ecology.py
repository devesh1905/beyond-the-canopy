"""Trends & ecology — time series by group, site × species heatmap, unusual detections."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from data import infer_species_group, load_bundle, render_sidebar_controls, source_badge
from theme import (
    BUCKET_COLORS,
    HEADER_GREEN,
    apply_theme,
    plausibility_chip,
    HEAT_SCALE,
    SERIES_COLORS,
    render_header,
    render_kpi,
    style_plotly,
)

st.set_page_config(
    page_title="Trends & Ecology — Beyond the Canopy",
    page_icon=":material/monitoring:",
    layout="wide",
)

apply_theme()
mode = render_sidebar_controls()
bundle = load_bundle(mode)
trends = bundle.trends.copy()
df = bundle.results.copy()

render_header(
    "Trends & ecology",
    "Temporal detections by species group, site × species heatmap, and ecologically unusual sightings",
    badge=source_badge(bundle),
)

if trends.empty:
    st.info("No rows found in `trends.parquet`.")
    st.stop()

trends["group"] = trends["label"].apply(infer_species_group)
trends["date_dt"] = pd.to_datetime(trends["date"], errors="coerce")
trends["week"] = trends["date_dt"].dt.to_period("W").dt.start_time

# ── KPI row ───────────────────────────────────────────────────────────────────
unusual_df = df[
    (df["bucket"] != "noise")
    & (df["confidence"] >= 0.70)
    & (df["geo_prior"] <= 0.25)
].sort_values("unusual_score", ascending=False)

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi("Total trend counts", f"{int(trends['count'].sum()):,}", "Sum of non-noise species detections in trends.parquet.", HEADER_GREEN)
with k2:
    render_kpi("Species in trends", f"{trends['label'].nunique()}", "Unique species recorded over the survey window.", BUCKET_COLORS["known"])
with k3:
    render_kpi("Active sites", f"{trends['site_id'].nunique()}", "Distinct recorder / camera stations reporting detections.", BUCKET_COLORS["uncertain"])
with k4:
    render_kpi("Ecologically unusual", f"{len(unusual_df)}", "High model confidence (≥70%) with low ecological geo-prior (≤0.25).", BUCKET_COLORS["possibly_new"])

st.write("")

# ── Detections over time by species group ─────────────────────────────────────
st.markdown('<div class="btc-section-title">Detections over time by species group</div>', unsafe_allow_html=True)
ts = trends.groupby(["week", "group"], as_index=False)["count"].sum().sort_values("week")
fig_ts = px.line(
    ts,
    x="week",
    y="count",
    color="group",
    markers=True,
    labels={"week": "Week", "count": "Detections", "group": "Species group"},
    color_discrete_sequence=SERIES_COLORS,
)
fig_ts.update_traces(line=dict(width=2.5), marker=dict(size=6))
style_plotly(fig_ts, height=270, margin=dict(l=20, r=20, t=18, b=28))
st.plotly_chart(fig_ts, width="stretch")

# ── Site × Species heatmap + Unusual list ─────────────────────────────────────
col_hm, col_un = st.columns([1.25, 1.0], gap="medium")

with col_hm:
    st.markdown('<div class="btc-section-title">Site × species heatmap (top 18 species)</div>', unsafe_allow_html=True)
    top_sp = trends.groupby("label")["count"].sum().nlargest(18).index.tolist()
    hm = (
        trends[trends["label"].isin(top_sp)]
        .pivot_table(index="label", columns="site_id", values="count", aggfunc="sum", fill_value=0)
    )
    fig_hm = px.imshow(
        hm,
        color_continuous_scale=HEAT_SCALE,
        aspect="auto",
        labels=dict(x="Site", y="Species", color="Count"),
    )
    style_plotly(fig_hm, height=390, margin=dict(l=12, r=12, t=14, b=40))
    fig_hm.update_xaxes(tickangle=-35, tickfont=dict(size=10), type="category")
    fig_hm.update_yaxes(tickfont=dict(size=10))
    st.plotly_chart(fig_hm, width="stretch")

with col_un:
    st.markdown(
        '<div class="btc-section-title">Ecologically unusual detections</div>',
        unsafe_allow_html=True,
    )
    st.caption("High model confidence paired with low geo-prior — potential range extensions or seasonal shifts.")
    if unusual_df.empty:
        st.info("No ecologically unusual sightings above threshold.")
    else:
        for _, row in unusual_df.head(8).iterrows():
            name = row["pred_common"] or row["pred_label"]
            st.markdown(
                f"<div class='btc-card' style='margin-bottom:0.42rem;padding:0.55rem 0.72rem;'>"
                f"<div style='display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:0.15rem 1rem;'>"
                f"<span style='font-family:var(--btc-display);font-size:1.08rem;color:#e4ede5;'>{name}</span>"
                f"<span class='btc-id'>{row['obs_id']} / {row['site_id']}</span>"
                f"</div>"
                f"<div style='font-size:0.77rem;color:#9fb3a8;margin-top:0.2rem;'>"
                f"Conf <b>{row['confidence']:.0%}</b> · Geo-prior <b>{row['geo_prior']:.2f}</b> · "
                f"Unusual score <b>{row['unusual_score']:.2f}</b> &nbsp;"
                f"{plausibility_chip(row['plausibility'])}"
                f"</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
