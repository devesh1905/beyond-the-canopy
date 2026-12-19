"""Species results — filterable table with rich observation detail panel."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from data import load_bundle, render_sidebar_controls, resolve_media, source_badge
from theme import (
    BUCKET_COLORS,
    BUCKET_LABELS,
    BUCKET_ORDER,
    HEADER_GREEN,
    apply_theme,
    bucket_chip,
    chip_html,
    plausibility_chip,
    render_header,
    style_plotly,
)

st.set_page_config(
    page_title="Species Results — Beyond the Canopy",
    page_icon=":material/table_rows:",
    layout="wide",
)

apply_theme()
mode = render_sidebar_controls()
bundle = load_bundle(mode)
df = bundle.results.copy()

render_header(
    "Species results",
    "Filter observations and click any row to inspect media, conformal set, audio vs image, and explanation",
    badge=source_badge(bundle),
)

# ── Filters ───────────────────────────────────────────────────────────────────
with st.container():
    f1, f2, f3, f4, f5 = st.columns([1.2, 1.4, 1.1, 1.2, 1.2])
    with f1:
        sel_buckets = st.multiselect(
            "Bucket",
            options=BUCKET_ORDER,
            default=BUCKET_ORDER,
            format_func=lambda b: BUCKET_LABELS[b],
            help="Filter by model triage decision.",
        )
    with f2:
        species_opts = sorted(df["pred_label"].dropna().unique().tolist())
        sel_species = st.multiselect(
            "Species",
            options=species_opts,
            default=[],
            placeholder="All species",
            help="Filter by scientific name.",
        )
    with f3:
        site_opts = sorted(df["site_id"].dropna().unique().tolist())
        sel_sites = st.multiselect(
            "Site",
            options=site_opts,
            default=[],
            placeholder="All sites",
            help="Filter by recorder or camera-trap station.",
        )
    with f4:
        valid_dates = df["timestamp_dt"].dropna()
        if not valid_dates.empty:
            min_d, max_d = valid_dates.min().date(), valid_dates.max().date()
            date_range = st.date_input(
                "Date range",
                value=(min_d, max_d),
                min_value=min_d,
                max_value=max_d,
                help="Filter observations by capture date.",
            )
        else:
            date_range = None
    with f5:
        conf_range = st.slider(
            "Confidence",
            min_value=0.0,
            max_value=1.0,
            value=(0.0, 1.0),
            step=0.05,
            help="Calibrated probability of top predicted species.",
        )

filt = df[df["bucket"].isin(sel_buckets)] if sel_buckets else df.iloc[0:0]
if sel_species:
    filt = filt[filt["pred_label"].isin(sel_species)]
if sel_sites:
    filt = filt[filt["site_id"].isin(sel_sites)]
if date_range and len(date_range) == 2:
    d0, d1 = date_range
    filt = filt[filt["timestamp_dt"].dt.date.between(d0, d1)]
filt = filt[filt["confidence"].between(conf_range[0], conf_range[1])]
filt = filt.sort_values("priority", ascending=False).reset_index(drop=True)

st.caption(f"Showing **{len(filt)}** of {len(df)} observations. Click a row to open its detail panel.")

# ── Interactive table (left) + Detail panel (right) ───────────────────────────
col_tbl, col_det = st.columns([1.22, 1.0], gap="medium")

with col_tbl:
    table_df = filt[
        [
            "obs_id",
            "bucket",
            "pred_common",
            "pred_label",
            "modality",
            "site_id",
            "confidence",
            "geo_prior",
            "conflict",
            "priority",
        ]
    ].copy()
    table_df["timestamp"] = filt["timestamp_dt"].dt.strftime("%Y-%m-%d %H:%M").fillna("—")
    event = st.dataframe(
        table_df,
        width="stretch",
        height=490,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "obs_id": st.column_config.TextColumn("ID", width="small"),
            "bucket": st.column_config.TextColumn("Bucket", width="small"),
            "pred_common": st.column_config.TextColumn("Common name", width="medium"),
            "pred_label": st.column_config.TextColumn("Scientific name", width="medium"),
            "modality": st.column_config.TextColumn("Mod", width="small"),
            "site_id": st.column_config.TextColumn("Site", width="small"),
            "confidence": st.column_config.ProgressColumn(
                "Conf",
                min_value=0.0,
                max_value=1.0,
                format="%.0f%%",
                help="Calibrated confidence of the top prediction.",
            ),
            "geo_prior": st.column_config.NumberColumn("Geo", format="%.2f", width="small"),
            "conflict": st.column_config.CheckboxColumn("Conflict", width="small"),
            "priority": st.column_config.NumberColumn("Prio", format="%.2f", width="small"),
            "timestamp": st.column_config.TextColumn("Captured", width="medium"),
        },
    )

with col_det:
    if filt.empty:
        st.info("No observations match the current filters.")
    else:
        sel_rows = event.selection.rows if event and event.selection else []
        row_idx = sel_rows[0] if sel_rows else 0
        row = filt.iloc[min(row_idx, len(filt) - 1)]

        common = row.get("pred_common") or "Noise / unlabelled"
        sci = row.get("pred_label") or "—"
        st.markdown(
            f"<div class='btc-card'>"
            f"<div style='display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:0.2rem 1rem;'>"
            f"<div><span style='font-family:var(--btc-serif);font-size:1.3rem;font-weight:600;color:#17211c;'>{common}</span> "
            f"<span style='font-size:0.84rem;font-style:italic;color:#4b5750;'>{sci}</span></div>"
            f"<span class='btc-id'>{row['obs_id']}</span>"
            f"</div>"
            f"<div style='margin-top:0.35rem;'>"
            f"{bucket_chip(row['bucket'])}"
            f"{plausibility_chip(row['plausibility'], float(row['geo_prior']))}"
            f"{chip_html('Conflict', '#a3392a', '#f4e2dd', 'Audio and image models are both confident but disagree.') if row.get('conflict') else ''}"
            f"{chip_html(str(row['modality']).capitalize(), '#1f4d3a', '#e8eae2', 'Input modality: audio, image, or fused.')}"
            f"</div></div>",
            unsafe_allow_html=True,
        )

        # Media & spectrogram
        media_fp = resolve_media(row.get("media_path"), bundle.data_dir)
        spec_fp = resolve_media(row.get("spectrogram_path"), bundle.data_dir)
        m_left, m_right = st.columns(2)
        with m_left:
            if media_fp and media_fp.suffix.lower() in (".wav", ".ogg", ".mp3", ".flac"):
                st.caption("Audio clip")
                st.audio(str(media_fp))
            elif media_fp:
                st.caption("Camera-trap frame")
                st.image(str(media_fp), width="stretch")
            else:
                st.caption("No raw media file")
        with m_right:
            if spec_fp:
                st.caption("Spectrogram")
                st.image(str(spec_fp), width="stretch")
            else:
                st.caption("No spectrogram (image-only)")

        # Confidence bar
        b_color = BUCKET_COLORS.get(row["bucket"], HEADER_GREEN)
        conf_val = float(row["confidence"])
        fig_bar = go.Figure(
            go.Bar(
                x=[conf_val],
                y=["Confidence"],
                orientation="h",
                marker=dict(color=b_color),
                text=[f"{conf_val:.1%}"],
                textposition="auto",
                hovertemplate="Calibrated confidence: %{x:.1%}<br>OOD score: "
                + f"{float(row['ood_score']):.2f}σ<extra></extra>",
            )
        )
        fig_bar.update_xaxes(range=[0, 1], showgrid=False, tickformat=".0%")
        fig_bar.update_yaxes(visible=False)
        style_plotly(fig_bar, height=74, margin=dict(l=4, r=10, t=6, b=20))
        st.plotly_chart(fig_bar, width="stretch")

        # Conformal set chips
        cset = row["conformal_set"] if isinstance(row["conformal_set"], list) else []
        if cset:
            chips = "".join(
                chip_html(sp, "#1f4d3a", "#e8eae2", "Included in 90% conformal prediction set.")
                for sp in cset
            )
        else:
            chips = chip_html(
                "Empty set → possibly new / noise",
                BUCKET_COLORS["possibly_new"],
                "#f2e1ea",
                "An empty 90% conformal set means no known species is statistically plausible.",
            )
        st.markdown(
            f"<div style='font-size:0.8rem;font-weight:600;color:#4b5750;margin-bottom:0.2rem;'>"
            f"90% conformal set</div>{chips}",
            unsafe_allow_html=True,
        )

        # Audio vs Image side-by-side
        a_col, i_col = st.columns(2)
        with a_col:
            a_lbl = row.get("audio_label") or "—"
            a_cf = row.get("audio_conf")
            a_txt = f"{a_cf:.1%}" if a_cf is not None and a_cf == a_cf else "—"
            st.metric("Audio prediction", a_txt, delta=a_lbl, delta_color="off", help="Bioacoustics model top prediction and confidence.")
        with i_col:
            i_lbl = row.get("image_label") or "—"
            i_cf = row.get("image_conf")
            i_txt = f"{i_cf:.1%}" if i_cf is not None and i_cf == i_cf else "—"
            st.metric("Image prediction", i_txt, delta=i_lbl, delta_color="off", help="Camera-trap vision model top prediction and confidence.")

        # Explanation text
        if row.get("explanation"):
            st.markdown(
                f'<div class="btc-expl"><b>Why:</b> {row["explanation"]}</div>',
                unsafe_allow_html=True,
            )

        # 3 nearest known examples
        neighbors = row["neighbors"] if isinstance(row["neighbors"], list) else []
        if neighbors:
            n_df = df[df["obs_id"].isin(neighbors)][["obs_id", "pred_common", "site_id", "confidence"]]
            st.markdown(
                "<div style='font-size:0.8rem;font-weight:600;color:#4b5750;margin-top:0.35rem;'>"
                "3 nearest known examples</div>",
                unsafe_allow_html=True,
            )
            if not n_df.empty:
                st.dataframe(
                    n_df,
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "obs_id": "Obs ID",
                        "pred_common": "Species",
                        "site_id": "Site",
                        "confidence": st.column_config.NumberColumn("Conf", format="%.2f"),
                    },
                )
            else:
                st.caption(", ".join(neighbors))
