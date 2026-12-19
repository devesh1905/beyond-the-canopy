"""Beyond the Canopy: Overview (Home) page."""

from __future__ import annotations

import json
from pathlib import Path

import plotly.express as px
import streamlit as st

from components import hover_bar_chart, metric_cards, spending_ring
from data import REPO_ROOT, load_bundle, render_sidebar_controls, source_badge
from theme import (
    BUCKET_COLORS,
    BUCKET_LABELS,
    BUCKET_ORDER,
    BUCKET_TOOLTIPS,
    apply_theme,
    render_header,
    style_plotly,
)

st.set_page_config(
    page_title="Overview | Beyond the Canopy",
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
    "Multimodal biodiversity AI for the Nilgiris in the Western Ghats, reading forest audio and camera traps",
    badge=source_badge(bundle),
    spectrum=True,
)

# ── Readouts ──────────────────────────────────────────────────────────────────
n_obs = len(df)
n_species = int(df.loc[df["bucket"].isin(["known", "uncertain"]) & df["pred_label"].notna(), "pred_label"].nunique())
non_noise = df[df["bucket"] != "noise"]
mean_conf = float(non_noise["confidence"].mean()) if len(non_noise) else 0.0
n_conflicts = int(df["conflict"].sum()) if "conflict" in df.columns else 0
daily = df["timestamp_dt"].dropna().dt.floor("D").value_counts().sort_index()
obs_spark = daily.tolist() if len(daily) >= 5 else None

metric_cards(
    [
        {
            "label": "Observations",
            "value": f"{n_obs:,}",
            "sub": f"{n_conflicts} audio and image conflicts",
            "tip": "Audio clips, camera-trap frames and fused events analysed.",
            "spark": obs_spark,
        },
        {
            "label": "Species detected",
            "value": f"{n_species}",
            "sub": f"of {metrics.get('n_known_species_in_gallery', 'n/a')} in the gallery"
            if metrics.get("n_known_species_in_gallery")
            else "known or uncertain detections",
            "tip": "Unique Nilgiris species with at least one known or uncertain detection.",
        },
        {
            "label": "Mean confidence",
            "value": f"{mean_conf:.1%}",
            "sub": "calibrated, noise excluded",
            "tip": "Average calibrated probability across non-noise detections.",
        },
        {
            "label": "Unknown clusters",
            "value": f"{len(bundle.clusters)}",
            "sub": "groups of possibly new calls",
            "tip": "HDBSCAN clusters formed from out-of-distribution embeddings.",
        },
    ]
)

# ── Main Row: Donut + Nilgiris Map ────────────────────────────────────────────
col_donut, col_map = st.columns([1.05, 1.95], gap="medium")

with col_donut:
    st.markdown('<div class="btc-section-title">Decision buckets</div>', unsafe_allow_html=True)
    counts = df["bucket"].value_counts().reindex(BUCKET_ORDER, fill_value=0)
    spending_ring(
        [
            {"name": BUCKET_LABELS[b], "value": int(counts[b]), "color": BUCKET_COLORS[b], "tip": BUCKET_TOOLTIPS[b]}
            for b in BUCKET_ORDER
        ],
        title="Decision buckets",
    )

with col_map:
    st.markdown(
        '<div class="btc-section-title">Observations across the Nilgiris</div>',
        unsafe_allow_html=True,
    )
    map_df = df.dropna(subset=["lat", "lon"]).copy()
    if not map_df.empty:
        map_df["display_label"] = map_df["pred_common"].fillna(map_df["pred_label"]).fillna("Noise or empty")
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
            map_style="carto-positron",
        )
        fig_map.update_traces(marker=dict(size=9, opacity=0.85))
        style_plotly(fig_map, height=420, margin=dict(l=0, r=0, t=6, b=0))
        fig_map.update_layout(
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=0.02,
                xanchor="left",
                x=0.01,
                bgcolor="rgba(255,255,255,0.9)",
                title=None,
            )
        )
        st.plotly_chart(fig_map, width="stretch")
        st.caption("Endangered species coordinates are rounded to 0.1° for conservation safety.")
    else:
        st.info("No geospatial coordinates available in this dataset.")

# ── Evaluation ────────────────────────────────────────────────────────────────
def _num(value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


mod_acc = metrics.get("modality_accuracy") or {}
eval_items = [
    ("Known top-1", _num(metrics.get("known_top1"))),
    ("Known top-5", _num(metrics.get("known_top5"))),
    ("Open-set AUROC", _num(metrics.get("open_set_auroc"))),
    ("Noise AUROC", _num(metrics.get("noise_auroc") or metrics.get("open_set_auroc_noise"))),
    ("90% set coverage", _num(metrics.get("conformal_coverage"))),
    ("Cluster DBCV", _num(metrics.get("dbcv"))),
    ("Fused accuracy", _num(mod_acc.get("fused"))),
]
eval_items = [(k, v) for k, v in eval_items if v is not None]

# Base model vs Canopy Analyst (Adaption track): read-only, if the scores exist.
scores_fp = Path(REPO_ROOT) / "data" / "adaption" / "a6_scores.json"
analyst_runs = []
if scores_fp.exists():
    try:
        analyst_runs = json.loads(scores_fp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        analyst_runs = []
score_keys = [
    ("faithfulness", "Faithful"),
    ("format", "Format"),
    ("decision", "Decision"),
    ("plain_language", "Plain words"),
    ("priority_agrees", "Priority"),
]

st.markdown('<div class="btc-section-title">Evaluation</div>', unsafe_allow_html=True)
e1, e2 = st.columns([1.15, 1.0], gap="large")
with e1:
    if eval_items:
        target = _num(metrics.get("conformal_target")) or 0.90
        hover_bar_chart(
            eval_items,
            "Detection model, score from 0 to 1",
            fmt="dec",
            max_value=1.0,
            note=f"Coverage target is {target:.0%}. DBCV runs from -1 to 1.",
        )
    else:
        st.caption("metrics.json has no scores yet.")
with e2:
    latest = {}
    for run in analyst_runs:
        latest[str(run.get("model", "model"))] = run
    if latest:
        for model, run in latest.items():
            items = [(lbl, float(run[k])) for k, lbl in score_keys if _num(run.get(k)) is not None]
            is_analyst = "analyst" in model.lower() or "canopy" in model.lower()
            hover_bar_chart(
                items,
                f"{'Canopy Analyst' if is_analyst else 'Base model'} explanations, {model}",
                fmt="dec",
                max_value=1.0,
                note=(
                    f"{run.get('n', '')} evidence cards. Canopy Analyst scores join this chart once the adapted model is evaluated."
                    if not any("analyst" in m.lower() or "canopy" in m.lower() for m in latest)
                    else f"{run.get('n', '')} evidence cards."
                ),
            )
    else:
        st.caption("Explanation scores appear here once data/adaption/a6_scores.json exists.")
