"""Trends and ecology: daily activity terrain, weekly series by group, site by species heatmap, unusual detections."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from components import activity_terrain, metric_cards
from data import infer_species_group, load_bundle, render_sidebar_controls, source_badge
from theme import (
    BUCKET_COLORS,
    apply_theme,
    plausibility_chip,
    HEAT_SCALE,
    SERIES_COLORS,
    render_header,
    style_plotly,
)

st.set_page_config(
    page_title="Trends and ecology | Beyond the Canopy",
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
    "When and where species were detected, and the sightings that look out of place",
    badge=source_badge(bundle),
)

if trends.empty:
    st.info("trends.parquet has no rows yet.")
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

daily = trends.dropna(subset=["date_dt"]).groupby(trends["date_dt"].dt.floor("D"))["count"].sum().sort_index()

metric_cards(
    [
        {"label": "Detections", "value": f"{int(trends['count'].sum()):,}", "sub": "noise excluded",
         "tip": "Sum of non-noise species detections in trends.parquet."},
        {"label": "Species", "value": f"{trends['label'].nunique()}", "tip": "Unique species recorded over the survey window."},
        {"label": "Active sites", "value": f"{trends['site_id'].nunique()}", "tip": "Recorder or camera stations reporting detections."},
        {"label": "Ecologically unusual", "value": f"{len(unusual_df)}", "sub": "confident, but unlikely here",
         "tip": "Model confidence of 70% or more with a geo-prior of 0.25 or less."},
    ]
)

# ── Daily activity terrain (last 26 weeks of the record) ─────────────────────
if not daily.empty:
    end = daily.index.max()
    start = max(daily.index.min(), end - pd.Timedelta(days=26 * 7 - 1))
    days = pd.date_range(start, end, freq="D")
    series = daily.reindex(days, fill_value=0)
    span_txt = "the last 26 weeks of the record" if daily.index.min() < start else "the whole record"
    activity_terrain(
        [int(v) for v in series.tolist()],
        end.strftime("%Y-%m-%d"),
        title=f"Daily detections, {span_txt}",
        unit="detections",
    )
    st.caption("Drag to turn the terrain, or switch to the flat view. Hover a day, or focus the chart and use the arrow keys, to read it.")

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
    st.markdown('<div class="btc-section-title">Sites by species, top 18</div>', unsafe_allow_html=True)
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
    fig_hm.update_xaxes(tickangle=-35, tickfont=dict(size=11), type="category")
    fig_hm.update_yaxes(tickfont=dict(size=11))
    st.plotly_chart(fig_hm, width="stretch")

with col_un:
    st.markdown(
        '<div class="btc-section-title">Ecologically unusual detections</div>',
        unsafe_allow_html=True,
    )
    st.caption("Confident detections with a low geo-prior. These may be range extensions or seasonal shifts.")
    if unusual_df.empty:
        st.info("No ecologically unusual sightings above threshold.")
    else:
        rows_html = []
        for _, row in unusual_df.head(8).iterrows():
            name = row["pred_common"] or row["pred_label"]
            rows_html.append(
                f"<li><div class='btc-un-top'><span class='btc-un-name'>{name}</span>"
                f"{plausibility_chip(row['plausibility'])}</div>"
                f"<div class='btc-clip-meta'>Confidence {row['confidence']:.0%}, geo-prior {row['geo_prior']:.2f}, "
                f"unusual score {row['unusual_score']:.2f}<br><span class='btc-id'>{row['obs_id']}</span> at site {row['site_id']}</div></li>"
            )
        st.markdown(f"<ul class='btc-un'>{''.join(rows_html)}</ul>", unsafe_allow_html=True)
