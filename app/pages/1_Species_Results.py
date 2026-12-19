"""Species results: filterable table with an observation detail panel."""

from __future__ import annotations

import re

import pandas as pd
import streamlit as st

from data import load_bundle, render_sidebar_controls, resolve_media, source_badge
from theme import (
    BUCKET_COLORS,
    BUCKET_LABELS,
    BUCKET_ORDER,
    apply_theme,
    bucket_chip,
    chip_html,
    plausibility_chip,
    render_header,
    specimen_html,
    ALERT,
    LICHEN,
)

st.set_page_config(
    page_title="Species results | Beyond the Canopy",
    page_icon=":material/table_rows:",
    layout="wide",
)

apply_theme()
mode = render_sidebar_controls()
bundle = load_bundle(mode)
df = bundle.results.copy()

render_header(
    "Species results",
    "Filter observations, then pick a row to see its media, its 90% set, audio against image, and the explanation",
    badge=source_badge(bundle),
)

# ── Filters ───────────────────────────────────────────────────────────────────
with st.container():
    f1, f2, f3, f4, f5 = st.columns([1.2, 1.3, 1.0, 1.55, 1.05])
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

st.caption(f"Showing {len(filt):,} of {len(df):,} observations, highest priority first. Pick a row to read it on the right.")

# ── Interactive table (left) + Detail panel (right) ───────────────────────────
col_tbl, col_det = st.columns([2.2, 1.0], gap="medium")


def _short_id(obs_id: str) -> str:
    """The distinguishing tail of an ID: birdclef2024:ashdro1/XC210505.ogg reads
    as XC210505, stress:rain_0db__XC49755.wav as rain_0db XC49755."""
    tail = re.split(r"[:/\\]", str(obs_id))[-1]
    tail = tail.rsplit(".", 1)[0] if "." in tail else tail
    tail = tail.replace("__", " ")
    return tail if len(tail) <= 18 else tail[:17] + "\u2026"


def _source(row) -> str:
    mod = str(row["modality"]).capitalize() if row["modality"] else ""
    site = row["site_id"] if row["site_id"] not in (None, "", "nan") else ""
    return ", ".join(x for x in (mod, str(site)) if x) or "n/a"


with col_tbl:
    table_df = pd.DataFrame(
        {
            "id": filt["obs_id"].map(_short_id),
            "bucket": filt["bucket"].map(BUCKET_LABELS),
            "species": filt["pred_common"].where(filt["pred_common"].notna(), filt["pred_label"])
            .astype(object)
            .where(lambda s: s.notna(), "Noise or unlabelled"),
            "source": filt.apply(_source, axis=1),
            "confidence": filt["confidence"],
            "priority": filt["priority"],
        }
    )
    event = st.dataframe(
        table_df,
        width="stretch",
        height=560,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "id": st.column_config.TextColumn(
                "ID", width=125, help="Short form of the observation ID. The full ID is on the tag to the right."
            ),
            "bucket": st.column_config.TextColumn("Bucket", width=105),
            "species": st.column_config.TextColumn("Species", width=155, help="Common name, or the scientific name when there is none."),
            "source": st.column_config.TextColumn("Source", width=125, help="Modality and recording site."),
            "confidence": st.column_config.ProgressColumn(
                "Confidence",
                min_value=0.0,
                max_value=1.0,
                format="percent",
                width=105,
                help="Calibrated confidence of the top prediction.",
            ),
            "priority": st.column_config.NumberColumn("Priority", format="%.2f", width=72, help="Investigation priority, 0 to 1."),
        },
    )

with col_det:
    if filt.empty:
        st.info("No observations match the current filters.")
    else:
        sel_rows = event.selection.rows if event and event.selection else []
        row_idx = sel_rows[0] if sel_rows else 0
        row = filt.iloc[min(row_idx, len(filt) - 1)]

        common = row.get("pred_common") or row.get("pred_label") or "Noise or unlabelled"
        sci = row.get("pred_label") or ""
        ts_txt = row["timestamp_dt"].strftime("%d %b %Y, %H:%M") if pd.notna(row.get("timestamp_dt")) else "time unknown"
        st.markdown(
            specimen_html(
                catalogue=row["obs_id"],
                common=common,
                sci=sci,
                meta=f"{str(row['modality']).capitalize()} at site {row['site_id']}, {ts_txt}<br>"
                f"Confidence {float(row['confidence']):.0%}, unfamiliarity {float(row['ood_score']):.2f}σ",
                chips=(
                    f"{bucket_chip(row['bucket'])}"
                    f"{plausibility_chip(row['plausibility'], float(row['geo_prior']))}"
                    f"{chip_html('Conflict', ALERT, None, 'Audio and image models are both confident but disagree.') if row.get('conflict') else ''}"
                ),
                note=str(row.get("explanation") or ""),
            ),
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
                st.image(str(media_fp), width="stretch", alt=f"Camera frame, site {row['site_id']}, {common}")
            else:
                st.caption("No raw media file")
        with m_right:
            if spec_fp:
                st.caption("Spectrogram")
                st.image(str(spec_fp), width="stretch", alt=f"Spectrogram of {row['obs_id']}, {common}")
            else:
                st.caption("No spectrogram file")

        # Conformal set chips
        cset = row["conformal_set"] if isinstance(row["conformal_set"], list) else []
        if cset:
            chips = "".join(
                chip_html(sp, LICHEN, None, "Included in 90% conformal prediction set.")
                for sp in cset
            )
        else:
            chips = chip_html(
                "Empty set: possibly new or noise",
                BUCKET_COLORS["possibly_new"],
                None,
                "An empty 90% conformal set means no known species is statistically plausible.",
            )
        st.markdown(
            f"<div class='btc-label'>90% conformal set</div>{chips}",
            unsafe_allow_html=True,
        )

        # Audio vs Image side-by-side
        a_col, i_col = st.columns(2)
        with a_col:
            a_lbl = row.get("audio_label") or "none"
            a_cf = row.get("audio_conf")
            a_txt = f"{a_cf:.1%}" if a_cf is not None and a_cf == a_cf else "n/a"
            st.metric("Audio prediction", a_txt, delta=a_lbl, delta_color="off", help="Bioacoustics model top prediction and confidence.")
        with i_col:
            i_lbl = row.get("image_label") or "none"
            i_cf = row.get("image_conf")
            i_txt = f"{i_cf:.1%}" if i_cf is not None and i_cf == i_cf else "n/a"
            st.metric("Image prediction", i_txt, delta=i_lbl, delta_color="off", help="Camera-trap vision model top prediction and confidence.")


        # 3 nearest known examples
        neighbors = row["neighbors"] if isinstance(row["neighbors"], list) else []
        if neighbors:
            n_df = df[df["obs_id"].isin(neighbors)][["obs_id", "pred_common", "site_id", "confidence"]]
            st.markdown(
                "<div class='btc-label'>Nearest known examples</div>",
                unsafe_allow_html=True,
            )
            if not n_df.empty:
                st.dataframe(
                    n_df,
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "obs_id": "ID",
                        "pred_common": "Species",
                        "site_id": "Site",
                        "confidence": st.column_config.NumberColumn("Conf", format="%.2f"),
                    },
                )
            else:
                st.caption(", ".join(neighbors))
