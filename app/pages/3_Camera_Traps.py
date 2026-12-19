"""Camera traps — image grid with optional bounding-box overlay and burst grouping."""

from __future__ import annotations

import json
import pandas as pd
import streamlit as st
from PIL import Image, ImageDraw

from data import load_bundle, render_sidebar_controls, resolve_media, source_badge
from theme import (
    BUCKET_COLORS,
    BUCKET_LABELS,
    BUCKET_ORDER,
    HEADER_GREEN,
    apply_theme,
    bucket_chip,
    plausibility_chip,
    render_header,
    render_kpi,
)

st.set_page_config(
    page_title="Camera Traps — Beyond the Canopy",
    page_icon=":material/photo_camera:",
    layout="wide",
)

apply_theme()
mode = render_sidebar_controls()
bundle = load_bundle(mode)
df = bundle.results.copy()

cam_df = df[df["modality"].isin(["image", "fused"])].copy()

render_header(
    "Camera traps",
    "Image gallery with bounding-box overlay (when provided) and burst grouping by site and time",
    badge=source_badge(bundle),
)

if cam_df.empty:
    st.info("No camera-trap observations found in this dataset.")
    st.stop()


def _extract_bboxes(row: pd.Series) -> list[tuple[float, float, float, float]]:
    """Gracefully read optional bbox / bboxes column if pipeline outputs one."""
    for col in ("bboxes", "bbox"):
        if col in row.index and row[col] is not None:
            raw = row[col]
            if isinstance(raw, str):
                try:
                    raw = json.loads(raw)
                except Exception:
                    return []
            if isinstance(raw, (list, tuple)) and len(raw) == 4 and all(isinstance(v, (int, float)) for v in raw):
                return [(float(raw[0]), float(raw[1]), float(raw[2]), float(raw[3]))]
            if isinstance(raw, list):
                boxes = []
                for item in raw:
                    if isinstance(item, (list, tuple)) and len(item) == 4:
                        boxes.append(tuple(float(v) for v in item))
                return boxes
    return []


def _draw_bboxes(img_path, bboxes: list[tuple[float, float, float, float]], color: str) -> Image.Image:
    img = Image.open(img_path).convert("RGB")
    if not bboxes:
        return img
    draw = ImageDraw.Draw(img)
    w, h = img.size
    for x1, y1, x2, y2 in bboxes:
        # Support normalized [0, 1] or pixel coordinates
        if max(x1, y1, x2, y2) <= 1.05:
            rect = [x1 * w, y1 * h, x2 * w, y2 * h]
        else:
            rect = [x1, y1, x2, y2]
        draw.rectangle(rect, outline=color, width=3)
    return img


# ── Burst grouping by site + time window ──────────────────────────────────────
c1, c2, c3, c4 = st.columns([1.2, 1.3, 1.1, 1.0])
with c1:
    burst_window = st.slider(
        "Burst window (min)",
        min_value=1,
        max_value=30,
        value=10,
        help="Consecutive images at the same site within this many minutes are grouped into one burst.",
    )
with c2:
    sel_buckets = st.multiselect(
        "Bucket",
        options=BUCKET_ORDER,
        default=BUCKET_ORDER,
        format_func=lambda b: BUCKET_LABELS[b],
    )
with c3:
    site_opts = ["All"] + sorted(cam_df["site_id"].dropna().unique().tolist())
    sel_site = st.selectbox("Site", site_opts)
with c4:
    show_bbox = st.toggle("BBox overlay", value=True, help="Draws bounding boxes when `bbox`/`bboxes` is present in results.parquet.")

cam_df = cam_df.sort_values(["site_id", "timestamp_dt"]).reset_index(drop=True)
dt_diff = cam_df.groupby("site_id")["timestamp_dt"].diff().dt.total_seconds().div(60.0)
new_burst = dt_diff.isna() | (dt_diff > burst_window)
cam_df["burst_id"] = (
    cam_df["site_id"].fillna("UNK")
    + "-B"
    + new_burst.groupby(cam_df["site_id"].fillna("unknown")).cumsum().fillna(0).astype(int).astype(str).str.zfill(3)
)

# Filter after computing bursts so IDs remain stable
filt = cam_df[cam_df["bucket"].isin(sel_buckets)]
if sel_site != "All":
    filt = filt[filt["site_id"] == sel_site]

burst_sizes = cam_df.groupby("burst_id")["obs_id"].count()
n_multi_bursts = int((burst_sizes > 1).sum())
has_bbox_col = any(col in cam_df.columns for col in ("bbox", "bboxes"))

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi("Camera frames", f"{len(filt)}", "Images matching current filters.", HEADER_GREEN)
with k2:
    render_kpi("Total bursts", f"{filt['burst_id'].nunique()}", f"Events grouped within {burst_window} min at the same site.", BUCKET_COLORS["known"])
with k3:
    render_kpi("Multi-frame bursts", f"{n_multi_bursts}", "Bursts with 2 or more rapid-fire captures.", BUCKET_COLORS["uncertain"])
with k4:
    render_kpi("BBox column", "Present" if has_bbox_col else "Not in schema", "Bounding boxes are overlaid automatically when included in results.parquet.", BUCKET_COLORS["noise"])

st.write("")
if not has_bbox_col:
    st.caption(
        "ℹ️ `results.parquet` in the current data contract does not include bounding-box coordinates (`bbox`/`bboxes`). "
        "Overlays will appear automatically once provided by the camera detector pipeline."
    )

# View mode: Grid vs Grouped by Burst
view_mode = st.radio(
    "Layout",
    ["Image grid", "Grouped by burst"],
    horizontal=True,
    label_visibility="collapsed",
)

if view_mode == "Image grid":
    max_imgs = st.slider("Frames to show", 4, 24, 12, step=4)
    grid_df = filt.sort_values("priority", ascending=False).head(max_imgs)
    cols = st.columns(4, gap="small")
    for idx, (_, row) in enumerate(grid_df.iterrows()):
        with cols[idx % 4]:
            img_fp = resolve_media(row.get("media_path"), bundle.data_dir)
            if img_fp and img_fp.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                boxes = _extract_bboxes(row) if show_bbox else []
                img = _draw_bboxes(img_fp, boxes, BUCKET_COLORS.get(row["bucket"], "#2b8a6e"))
                st.image(img, width="stretch")
            else:
                st.info(f"Fused / no image file ({row['obs_id']})")
            title = row["pred_common"] or "Empty / noise"
            ts_str = row["timestamp_dt"].strftime("%Y-%m-%d %H:%M") if pd.notna(row["timestamp_dt"]) else "—"
            st.markdown(
                f"<div style='font-size:0.8rem;line-height:1.25;margin-bottom:0.55rem;'>"
                f"<b>{title}</b> ({row['confidence']:.0%})<br>"
                f"<span style='color:#9fb3a8;'>{row['burst_id']} · {ts_str}</span><br>"
                f"{bucket_chip(row['bucket'])}{plausibility_chip(row['plausibility'])}"
                f"</div>",
                unsafe_allow_html=True,
            )
else:
    burst_summary = (
        filt.groupby(["burst_id", "site_id"], as_index=False)
        .agg(
            frames=("obs_id", "count"),
            start=("timestamp_dt", "min"),
            top_species=("pred_common", lambda s: s.dropna().mode().iloc[0] if not s.dropna().empty else "Noise"),
            max_conf=("confidence", "max"),
        )
        .sort_values(["frames", "start"], ascending=[False, False])
    )
    for _, b in burst_summary.head(10).iterrows():
        t_str = b["start"].strftime("%Y-%m-%d %H:%M") if pd.notna(b["start"]) else "—"
        with st.expander(
            f"{b['burst_id']} — {b['site_id']} · {b['frames']} frame(s) · {b['top_species']} · {t_str}",
            expanded=(b["frames"] > 1),
        ):
            sub = filt[filt["burst_id"] == b["burst_id"]]
            bcols = st.columns(min(4, max(1, len(sub))), gap="small")
            for i, (_, row) in enumerate(sub.iterrows()):
                with bcols[i % len(bcols)]:
                    img_fp = resolve_media(row.get("media_path"), bundle.data_dir)
                    if img_fp and img_fp.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                        boxes = _extract_bboxes(row) if show_bbox else []
                        img = _draw_bboxes(img_fp, boxes, BUCKET_COLORS.get(row["bucket"], "#2b8a6e"))
                        st.image(img, width="stretch")
                    st.caption(f"{row['obs_id']} · {row['pred_common'] or 'Noise'} ({row['confidence']:.0%})")
