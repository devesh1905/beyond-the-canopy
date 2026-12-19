"""Investigate first: priority queue with human-in-the-loop relabelling."""

from __future__ import annotations

import streamlit as st

from components import metric_cards, queue_toast, show_pending_toast
from data import (
    FEEDBACK_CSV,
    append_feedback,
    load_bundle,
    load_feedback,
    render_sidebar_controls,
    resolve_media,
    source_badge,
)
from theme import (
    BUCKET_COLORS,
    BUCKET_LABELS,
    BUCKET_ORDER,
    apply_theme,
    bucket_chip,
    chip_html,
    render_header,
    specimen_html,
    ALERT,
)

st.set_page_config(
    page_title="Investigate first | Beyond the Canopy",
    page_icon=":material/flag:",
    layout="wide",
)

apply_theme()
mode = render_sidebar_controls()
bundle = load_bundle(mode)
df = bundle.results.copy()
clu_sizes = dict(zip(bundle.clusters["cluster_id"].astype(int), bundle.clusters["n"].astype(int)))
df["cluster_size"] = df["cluster_id"].apply(lambda c: clu_sizes.get(int(c), 0) if c >= 0 else 0)

feedback_df = load_feedback()
reviewed_ids = set(feedback_df["obs_id"].astype(str).tolist()) if not feedback_df.empty else set()

show_pending_toast()

render_header(
    "Investigate first",
    "The observations most worth a scientist's time, ranked. Each label you give is saved to feedback.csv",
    badge=source_badge(bundle),
)

# ── KPI row ───────────────────────────────────────────────────────────────────
hide_reviewed = st.sidebar.checkbox(
    "Hide already reviewed items",
    value=False,
    help="Filter out observations that already have an entry in outputs/feedback.csv.",
)

queue = df[df["bucket"] != "noise"].sort_values("priority", ascending=False).copy()
if hide_reviewed and reviewed_ids:
    queue = queue[~queue["obs_id"].isin(reviewed_ids)]

metric_cards(
    [
        {
            "label": "In queue",
            "value": f"{len(queue):,}",
            "sub": "noise excluded",
            "tip": "Non-noise observations ranked by investigation priority. The bar splits them by bucket.",
            "parts": [(BUCKET_LABELS[b], int((queue["bucket"] == b).sum()), BUCKET_COLORS[b]) for b in BUCKET_ORDER],
        },
        {"label": "Conflicts", "value": f"{int(queue['conflict'].sum())}", "sub": "audio and image disagree",
         "tip": "Audio and image are both confident but disagree."},
        {"label": "In an unknown cluster", "value": f"{int((queue['cluster_id'] >= 0).sum())}",
         "tip": "Possibly-new detections grouped into an unknown cluster.", "swatch": BUCKET_COLORS["possibly_new"]},
        {"label": "Reviewed", "value": f"{len(feedback_df)}", "sub": "labels saved so far",
         "tip": "Human-in-the-loop labels recorded in feedback.csv."},
    ]
)

# ── Filters ───────────────────────────────────────────────────────────────────
f1, f2 = st.columns([1.4, 1.0])
with f1:
    reason_filter = st.multiselect(
        "Filter by ranking signal",
        ["Modality conflict", "High OOD (≥1.5σ)", "Unusual (≥0.5)", "In cluster"],
        default=[],
        placeholder="All high-priority items",
    )
with f2:
    max_items = st.slider("Items to show", 5, 25, 10, step=5)

if "Modality conflict" in reason_filter:
    queue = queue[queue["conflict"] == True]  # noqa: E712
if "High OOD (≥1.5σ)" in reason_filter:
    queue = queue[queue["ood_score"] >= 1.5]
if "Unusual (≥0.5)" in reason_filter:
    queue = queue[queue["unusual_score"] >= 0.5]
if "In cluster" in reason_filter:
    queue = queue[queue["cluster_id"] >= 0]

# ── Priority queue cards ──────────────────────────────────────────────────────
if queue.empty:
    st.info("No items match the current queue filters.")
else:
    for _, row in queue.head(max_items).iterrows():
        oid = str(row["obs_id"])
        common = row["pred_common"] or "Unknown"
        sci = row["pred_label"] or ""
        already = oid in reviewed_ids

        # Build ranking reason chips
        reasons = []
        if row.get("conflict"):
            reasons.append(chip_html("Conflict", ALERT, None, "Audio and image both confident but disagree."))
        if float(row["ood_score"]) >= 1.5:
            reasons.append(chip_html(f"Unfamiliar {row['ood_score']:.2f}σ", "#5b5b60", None, "High out-of-distribution score."))
        if float(row["unusual_score"]) >= 0.45:
            reasons.append(chip_html(f"Unusual here {row['unusual_score']:.2f}", "#5b5b60", None, "High confidence with a low geo-prior."))
        if int(row["cluster_size"]) > 0:
            reasons.append(chip_html(f"Cluster {int(row['cluster_id'])}, {int(row['cluster_size'])} members", "#5b5b60", None, "Grouped with similar unfamiliar detections."))
        if already:
            reasons.append(chip_html("Reviewed", "#5b5b60", None, "Already recorded in feedback.csv."))

        st.markdown("<div class='btc-row-rule'></div>", unsafe_allow_html=True)
        c_left, c_mid, c_right = st.columns([0.95, 1.85, 1.0], gap="medium")
        with c_left:
            sp = resolve_media(row.get("spectrogram_path"), bundle.data_dir)
            mp = resolve_media(row.get("media_path"), bundle.data_dir)
            if sp:
                st.image(str(sp), width="stretch", alt=f"Spectrogram of {oid}, {common}")
            elif mp and mp.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                st.image(str(mp), width="stretch", alt=f"Camera frame, site {row['site_id']}, {common}")
            if mp and mp.suffix.lower() in (".wav", ".ogg", ".mp3", ".flac"):
                st.audio(str(mp))

        with c_mid:
            st.markdown(
                specimen_html(
                    catalogue=oid,
                    common=common,
                    sci=sci,
                    meta=(
                        f"{str(row['modality']).capitalize()} at site {row['site_id']}<br>"
                        f"Confidence {row['confidence']:.0%}, geo-prior {row['geo_prior']:.2f}"
                    ),
                    chips=f"{bucket_chip(row['bucket'])}{''.join(reasons)}",
                    note=str(row.get("explanation") or ""),
                    aside=f"<span title='Combined investigation priority, 0 to 1'>Priority<b>{row['priority']:.2f}</b></span>",
                ),
                unsafe_allow_html=True,
            )

        with c_right:
            if st.button("Confirm species", key=f"conf_{oid}", width="stretch", type="primary"):
                append_feedback(oid, "confirm_species", sci or common)
                queue_toast("Species confirmed", f"{common} saved for {oid}")
                st.rerun()
            if st.button("Mark as new", key=f"new_{oid}", width="stretch"):
                label_hint = f"cluster_{int(row['cluster_id'])}" if int(row["cluster_id"]) >= 0 else "novel_candidate"
                append_feedback(oid, "mark_as_new", label_hint)
                queue_toast("Marked as new", f"{oid} saved as {label_hint}")
                st.rerun()
            if st.button("Mark as noise", key=f"noise_{oid}", width="stretch"):
                append_feedback(oid, "mark_as_noise", "noise")
                queue_toast("Marked as noise", f"{oid} saved to feedback.csv")
                st.rerun()

# ── Recent feedback log ───────────────────────────────────────────────────────
st.markdown(
    '<div class="btc-section-title">Recorded feedback</div>',
    unsafe_allow_html=True,
)
if feedback_df.empty:
    st.caption(f"Nothing recorded yet. The buttons above write to {FEEDBACK_CSV.name} in outputs.")
else:
    st.dataframe(feedback_df.tail(20).iloc[::-1], width="stretch", hide_index=True)
