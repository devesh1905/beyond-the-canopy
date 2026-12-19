"""Acoustic signals — spectrogram gallery, noise-score histogram, and rejected noise."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from data import load_bundle, render_sidebar_controls, resolve_media, source_badge
from theme import (
    BUCKET_COLORS,
    BUCKET_LABELS,
    BUCKET_ORDER,
    HEADER_GREEN,
    apply_theme,
    bucket_chip,
    render_header,
    render_kpi,
    style_plotly,
)

st.set_page_config(
    page_title="Acoustic Signals — Beyond the Canopy",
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
    "Spectrogram gallery with audio playback, noise-score distribution, and rejected non-biological clips",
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

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi("Audio / fused clips", f"{n_audio}", "Total recordings with spectrogram or audio features.", HEADER_GREEN)
with k2:
    render_kpi("Rejected noise", f"{n_noise}", "Audio clips automatically flagged as wind, rain, or non-biological sound.", BUCKET_COLORS["noise"], f"{n_noise/n_audio:.1%} of audio")
with k3:
    render_kpi("Mean noise score", f"{mean_noise:.2f}", "Average non-biological probability (0 = clean call, 1 = pure noise).", BUCKET_COLORS["uncertain"])
with k4:
    render_kpi("Peak OOD score", f"{max_ood:.2f}σ", "Highest familiarity z-score across audio recordings.", BUCKET_COLORS["possibly_new"])

st.write("")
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
    line_color="#c5e17a",
    annotation_text="Rejection threshold (~0.65)",
    annotation_position="top right",
)
style_plotly(fig_hist, height=250, margin=dict(l=20, r=20, t=22, b=34))
st.plotly_chart(fig_hist, width="stretch")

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
    sort_by = st.selectbox("Sort by", ["priority", "ood_score", "confidence", "noise_score"])
with f3:
    max_cards = st.slider("Clips to display", 3, 12, 6, step=3)

gal_df = audio_df[audio_df["bucket"].isin(gal_bucket)].sort_values(sort_by, ascending=False).head(max_cards)

if gal_df.empty:
    st.info("No clips match the selected buckets.")
else:
    cols = st.columns(3, gap="medium")
    for idx, (_, row) in enumerate(gal_df.iterrows()):
        with cols[idx % 3]:
            title = row["pred_common"] or "Noise / unknown"
            st.markdown(
                f"<div class='btc-card' style='margin-bottom:0.35rem;'>"
                f"<div style='font-family:var(--btc-display);font-size:1.15rem;color:#e4ede5;'>{title}</div>"
                f"<div style='font-size:0.74rem;color:#9fb3a8;margin:0.15rem 0 0.35rem 0;'>"
                f"{row['obs_id']} · {row['site_id']} · noise {row['noise_score']:.2f} · OOD {row['ood_score']:.2f}σ</div>"
                f"{bucket_chip(row['bucket'])}"
                f"</div>",
                unsafe_allow_html=True,
            )
            sp = resolve_media(row.get("spectrogram_path"), bundle.data_dir)
            if sp:
                st.image(str(sp), width="stretch")
            au = resolve_media(row.get("media_path"), bundle.data_dir)
            if au and au.suffix.lower() in (".wav", ".ogg", ".mp3", ".flac"):
                st.audio(str(au))
            st.write("")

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
                f"<div class='btc-card' style='margin-bottom:0.28rem;'>"
                f"<div style='font-weight:500;font-size:0.86rem;color:#a9bac3;'>"
                f"Rejected: {row['obs_id']}</div>"
                f"<div style='font-size:0.76rem;color:#9fb3a8;'>"
                f"{row['site_id']} · noise score <b>{row['noise_score']:.2f}</b></div>"
                f"</div>",
                unsafe_allow_html=True,
            )
            sp = resolve_media(row.get("spectrogram_path"), bundle.data_dir)
            if sp:
                st.image(str(sp), width="stretch")
            au = resolve_media(row.get("media_path"), bundle.data_dir)
            if au and au.suffix.lower() in (".wav", ".ogg", ".mp3", ".flac"):
                st.audio(str(au))
