"""Acoustic signals: noise-score histogram, stress test, spectrogram gallery and rejected noise."""

from __future__ import annotations

import json

import plotly.express as px
import streamlit as st

from components import hover_bar_chart, metric_cards
from data import load_bundle, render_sidebar_controls, resolve_media, source_badge
from theme import (
    BUCKET_COLORS,
    BUCKET_LABELS,
    BUCKET_ORDER,
    apply_theme,
    bucket_chip,
    render_header,
    style_plotly,
)

st.set_page_config(
    page_title="Acoustic signals | Beyond the Canopy",
    page_icon=":material/graphic_eq:",
    layout="wide",
)

apply_theme()
mode = render_sidebar_controls()
bundle = load_bundle(mode)
df = bundle.results.copy()

audio_df = df[df["modality"].isin(["audio", "fused"]) | df["spectrogram_path"].notna()].copy()

render_header(
    "Acoustic signals",
    "How clean each clip is, how the model holds up in rain and chainsaw noise, and the calls themselves",
    badge=source_badge(bundle),
)

if audio_df.empty:
    st.info("No acoustic observations found in this dataset.")
    st.stop()

# ── Top KPI row + Histogram ───────────────────────────────────────────────────
n_audio = len(audio_df)
n_noise = int((audio_df["bucket"] == "noise").sum())
mean_noise = float(audio_df["noise_score"].mean())
max_ood = float(audio_df["ood_score"].max())

metric_cards(
    [
        {"label": "Audio clips", "value": f"{n_audio:,}", "tip": "Recordings with a spectrogram or audio features."},
        {
            "label": "Rejected as noise",
            "value": f"{n_noise:,}",
            "sub": f"{n_noise / n_audio:.1%} of audio",
            "tip": "Clips flagged automatically as wind, rain or other non-biological sound.",
            "swatch": BUCKET_COLORS["noise"],
        },
        {"label": "Mean noise score", "value": f"{mean_noise:.2f}", "sub": "0 is a clean call, 1 is pure noise",
         "tip": "Average non-biological probability."},
        {"label": "Peak unfamiliarity", "value": f"{max_ood:.2f}σ", "sub": "highest OOD z-score",
         "tip": "Highest out-of-distribution score across recordings."},
    ]
)

st.markdown('<div class="btc-section-title">Noise-score distribution by decision bucket</div>', unsafe_allow_html=True)

plot_df = audio_df.copy()
plot_df["bucket_label"] = plot_df["bucket"].map(BUCKET_LABELS)
fig_hist = px.histogram(
    plot_df,
    x="noise_score",
    color="bucket_label",
    nbins=28,
    barmode="overlay",
    opacity=0.78,
    color_discrete_map={BUCKET_LABELS[b]: BUCKET_COLORS[b] for b in BUCKET_ORDER},
    category_orders={"bucket_label": [BUCKET_LABELS[b] for b in BUCKET_ORDER]},
    labels={"noise_score": "Noise score (non-biological probability)", "count": "Clips"},
)
fig_hist.add_vline(
    x=0.65,
    line_dash="dash",
    line_color="#0a7d4f",
    annotation_text="Rejection threshold, about 0.65",
    annotation_position="top right",
)
style_plotly(fig_hist, height=300, margin=dict(l=20, r=20, t=30, b=34))
st.plotly_chart(fig_hist, width="stretch")

# ── Stress test (real runs write stress_report.json) ─────────────────────────
stress_fp = bundle.data_dir / "stress_report.json"
if stress_fp.exists():
    try:
        stress = json.loads(stress_fp.read_text(encoding="utf-8").replace("NaN", "null")).get("audio") or []
    except (OSError, ValueError):
        stress = []
    case_names = {
        "clean": "Clean", "rain_0db": "Rain", "engine": "Engine", "saw_m5db": "Chainsaw",
        "chorus": "Chorus", "noise_only": "Noise only",
    }
    items = [(case_names.get(c["case"], c["case"]), float(c.get("correct") or 0.0)) for c in stress if c.get("n")]
    if items:
        st.markdown('<div class="btc-section-title">Stress test</div>', unsafe_allow_html=True)
        hover_bar_chart(
            items,
            "Share routed to the expected bucket",
            fmt="pct",
            max_value=1.0,
            note=f"{sum(int(c['n']) for c in stress)} clips mixed with rain, engine and chainsaw noise. Small sample, read as a smoke test.",
        )


# ── Spectrogram Gallery ───────────────────────────────────────────────────────
st.markdown('<div class="btc-section-title">Spectrogram gallery</div>', unsafe_allow_html=True)
f1, f2, f3 = st.columns([1.4, 1.2, 1.0])
with f1:
    gal_bucket = st.multiselect(
        "Show buckets",
        options=BUCKET_ORDER,
        default=["known", "uncertain", "possibly_new"],
        format_func=lambda b: BUCKET_LABELS[b],
    )
with f2:
    sort_by = st.selectbox(
        "Sort by",
        ["priority", "ood_score", "confidence", "noise_score"],
        format_func=lambda c: {"priority": "Priority", "ood_score": "Unfamiliarity", "confidence": "Confidence", "noise_score": "Noise score"}[c],
    )
with f3:
    max_cards = st.slider("Clips to display", 3, 12, 6, step=3)

gal_df = audio_df[audio_df["bucket"].isin(gal_bucket)].sort_values(sort_by, ascending=False).head(max_cards)

if gal_df.empty:
    st.info("No clips match the selected buckets.")
else:
    cols = st.columns(3, gap="medium")
    for idx, (_, row) in enumerate(gal_df.iterrows()):
        with cols[idx % 3]:
            title = row["pred_common"] or "Noise or unknown"
            st.markdown(
                f"<div class='btc-clip'>"
                f"<div class='btc-clip-name'>{title}</div>"
                f"<div class='btc-clip-meta'><span class='btc-id'>{row['obs_id']}</span><br>"
                f"Site {row['site_id']}, noise {row['noise_score']:.2f}, unfamiliarity {row['ood_score']:.2f}σ</div>"
                f"{bucket_chip(row['bucket'])}"
                f"</div>",
                unsafe_allow_html=True,
            )
            sp = resolve_media(row.get("spectrogram_path"), bundle.data_dir)
            if sp:
                st.image(str(sp), width="stretch", alt=f"Spectrogram, {title}, site {row['site_id']}")
            au = resolve_media(row.get("media_path"), bundle.data_dir)
            if au and au.suffix.lower() in (".wav", ".ogg", ".mp3", ".flac"):
                st.audio(str(au))

# ── Rejected Noise Examples ───────────────────────────────────────────────────
st.markdown('<div class="btc-section-title">Examples of rejected noise</div>', unsafe_allow_html=True)
noise_df = audio_df[audio_df["bucket"] == "noise"].sort_values("noise_score", ascending=False).head(6)
if noise_df.empty:
    st.caption("No rejected audio noise clips in this dataset.")
else:
    ncols = st.columns(3, gap="medium")
    for idx, (_, row) in enumerate(noise_df.iterrows()):
        with ncols[idx % 3]:
            st.markdown(
                f"<div class='btc-clip'>"
                f"<div class='btc-clip-meta'><span class='btc-id'>{row['obs_id']}</span><br>"
                f"Site {row['site_id']}, noise score {row['noise_score']:.2f}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
            sp = resolve_media(row.get("spectrogram_path"), bundle.data_dir)
            if sp:
                st.image(str(sp), width="stretch", alt=f"Spectrogram of a rejected noise clip, site {row['site_id']}")
            au = resolve_media(row.get("media_path"), bundle.data_dir)
            if au and au.suffix.lower() in (".wav", ".ogg", ".mp3", ".flac"):
                st.audio(str(au))
