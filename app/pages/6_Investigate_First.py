"""Investigate first — priority queue with human-in-the-loop relabelling."""

from __future__ import annotations

import streamlit as st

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
    HEADER_GREEN,
    apply_theme,
    bucket_chip,
    chip_html,
    render_header,
    render_kpi,
    specimen_html,
    ALERT,
    LICHEN,
)

st.set_page_config(
    page_title="Investigate First — Beyond the Canopy",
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

render_header(
    "Investigate first",
    "Priority-ranked queue for scientists — label items to feed outputs/feedback.csv",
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

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi("In queue", f"{len(queue)}", "Non-noise observations ranked by investigation priority.", HEADER_GREEN)
with k2:
    render_kpi("Conflicts", f"{int(queue['conflict'].sum())}", "Observations where audio and image are both confident but disagree.", ALERT)
with k3:
    render_kpi("Clustered unknown", f"{int((queue['cluster_id'] >= 0).sum())}", "Possibly-new detections grouped into an unknown cluster.", BUCKET_COLORS["possibly_new"])
with k4:
    render_kpi("Reviewed (feedback.csv)", f"{len(feedback_df)}", "Human-in-the-loop labels recorded so far.", BUCKET_COLORS["known"])

st.write("")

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
            reasons.append(chip_html(f"OOD {row['ood_score']:.2f}σ", BUCKET_COLORS["possibly_new"], None, "High out-of-distribution familiarity score."))
        if float(row["unusual_score"]) >= 0.45:
            reasons.append(chip_html(f"Unusual {row['unusual_score']:.2f}", BUCKET_COLORS["uncertain"], None, "High confidence × low geo-prior."))
        if int(row["cluster_size"]) > 0:
            reasons.append(chip_html(f"Cluster #{int(row['cluster_id'])} (n={int(row['cluster_size'])})", LICHEN, None, "Grouped with similar unfamiliar detections."))
        if already:
            reasons.append(chip_html("Reviewed", BUCKET_COLORS["known"], None, "Already recorded in outputs/feedback.csv."))

        with st.container(border=True):
            c_left, c_mid, c_right = st.columns([0.95, 1.85, 1.2], gap="medium")
            with c_left:
                sp = resolve_media(row.get("spectrogram_path"), bundle.data_dir)
                mp = resolve_media(row.get("media_path"), bundle.data_dir)
                if sp:
                    st.image(str(sp), width="stretch")
                elif mp and mp.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                    st.image(str(mp), width="stretch")
                if mp and mp.suffix.lower() in (".wav", ".ogg", ".mp3", ".flac"):
                    st.audio(str(mp))

            with c_mid:
                st.markdown(
                    specimen_html(
                        catalogue=oid,
                        common=common,
                        sci=sci,
                        meta=(
                            f"Site {row['site_id']} &nbsp;/&nbsp; {str(row['modality']).capitalize()} &nbsp;/&nbsp; "
                            f"confidence {row['confidence']:.0%} &nbsp;/&nbsp; geo-prior {row['geo_prior']:.2f}"
                        ),
                        chips=f"{bucket_chip(row['bucket'])}{''.join(reasons)}",
                        note=str(row.get("explanation") or ""),
                        aside=f"<span title='Combined investigation priority (0–1)'>Priority<b>{row['priority']:.2f}</b></span>",
                    ),
                    unsafe_allow_html=True,
                )

            with c_right:
                st.caption("Human-in-the-loop action")
                if st.button("Confirm species", key=f"conf_{oid}", width="stretch", type="primary"):
                    append_feedback(oid, "confirm_species", sci or common)
                    st.toast(f"Saved: confirm_species for {oid}", icon=":material/check:")
                    st.rerun()
                if st.button("Mark as new", key=f"new_{oid}", width="stretch"):
                    label_hint = f"cluster_{int(row['cluster_id'])}" if int(row["cluster_id"]) >= 0 else "novel_candidate"
                    append_feedback(oid, "mark_as_new", label_hint)
                    st.toast(f"Saved: mark_as_new for {oid}", icon=":material/new_releases:")
                    st.rerun()
                if st.button("Mark as noise", key=f"noise_{oid}", width="stretch"):
                    append_feedback(oid, "mark_as_noise", "noise")
                    st.toast(f"Saved: mark_as_noise for {oid}", icon=":material/volume_off:")
                    st.rerun()

# ── Recent feedback log ───────────────────────────────────────────────────────
st.markdown(
    f'<div class="btc-section-title">Recorded feedback <code>{FEEDBACK_CSV.name}</code></div>',
    unsafe_allow_html=True,
)
if feedback_df.empty:
    st.caption("No feedback recorded yet. Click any action button above to write to `outputs/feedback.csv`.")
else:
    st.dataframe(feedback_df.tail(20).iloc[::-1], width="stretch", hide_index=True)
