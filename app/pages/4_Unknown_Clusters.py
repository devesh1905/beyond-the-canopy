"""Unknown clusters — interactive 2-D UMAP scatter and cluster medoid inspector."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from data import load_bundle, render_sidebar_controls, resolve_media, source_badge
from theme import (
    BUCKET_COLORS,
    HEADER_GREEN,
    apply_theme,
    CLUSTER_COLORS,
    chip_html,
    render_header,
    render_kpi,
    style_plotly,
)

st.set_page_config(
    page_title="Unknown Clusters — Beyond the Canopy",
    page_icon=":material/scatter_plot:",
    layout="wide",
)

apply_theme()
mode = render_sidebar_controls()
bundle = load_bundle(mode)
df_res = bundle.results
df_umap = bundle.umap.copy()
df_clu = bundle.clusters.sort_values("cluster_id").reset_index(drop=True)

render_header(
    "Unknown clusters",
    "Interactive 2-D UMAP embedding of familiar species and candidate novel clusters",
    badge=source_badge(bundle),
)

if df_umap.empty:
    st.info("No UMAP coordinates found in `umap.parquet`.")
    st.stop()

# ── Summary KPIs ──────────────────────────────────────────────────────────────
n_clu = len(df_clu)
n_clustered_pts = int(df_clu["n"].sum()) if not df_clu.empty else 0
n_artefacts = int(df_clu["artefact_flag"].sum()) if "artefact_flag" in df_clu.columns else 0
mean_dbcv = float(df_clu["dbcv"].mean()) if not df_clu.empty else 0.0

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi("Unknown clusters", f"{n_clu}", "HDBSCAN clusters formed from out-of-distribution embeddings.", BUCKET_COLORS["possibly_new"])
with k2:
    render_kpi("Clustered points", f"{n_clustered_pts}", "Total possibly-new observations assigned to a cluster.", HEADER_GREEN)
with k3:
    render_kpi("Mean DBCV", f"{mean_dbcv:.2f}", "Average density-based clustering quality (−1 to +1). Higher is tighter.", BUCKET_COLORS["known"])
with k4:
    render_kpi("Artefact flags", f"{n_artefacts}", "Clusters flagged as possible weather, rain, or sensor artefacts.", BUCKET_COLORS["uncertain"])

st.write("")

# ── UMAP scatter (left) + Cluster inspector (right) ───────────────────────────
col_map, col_info = st.columns([1.35, 1.0], gap="medium")

with col_map:
    st.markdown('<div class="btc-section-title">2-D UMAP embedding <code>umap.parquet</code></div>', unsafe_allow_html=True)

    color_by = st.radio(
        "Colour points by",
        ["Cluster ID", "Bucket"],
        horizontal=True,
        label_visibility="collapsed",
    )

    df_umap["cluster_label"] = df_umap["cluster_id"].apply(
        lambda c: f"Cluster {int(c)}" if c >= 0 else "Known / unclustered"
    )
    df_umap["is_cluster"] = df_umap["cluster_id"] >= 0

    if color_by == "Cluster ID":
        clu_palette = {
            f"Cluster {int(cid)}": CLUSTER_COLORS[i % len(CLUSTER_COLORS)]
            for i, cid in enumerate(sorted(df_clu["cluster_id"].unique().tolist()))
        }
        clu_palette["Known / unclustered"] = "rgba(159,179,168,0.28)"
        fig = px.scatter(
            df_umap,
            x="x",
            y="y",
            color="cluster_label",
            color_discrete_map=clu_palette,
            hover_name="obs_id",
            hover_data={"cluster_id": True, "bucket": True, "pred_label": True, "x": ":.2f", "y": ":.2f"},
            opacity=0.88,
        )
    else:
        fig = px.scatter(
            df_umap,
            x="x",
            y="y",
            color="bucket",
            color_discrete_map=BUCKET_COLORS,
            hover_name="obs_id",
            hover_data={"cluster_id": True, "pred_label": True, "x": ":.2f", "y": ":.2f"},
            opacity=0.85,
        )

    fig.update_traces(marker=dict(size=7))

    # Add cluster centroid labels for quick visual picking
    if not df_clu.empty:
        fig.add_trace(
            go.Scatter(
                x=df_clu["umap_x"],
                y=df_clu["umap_y"],
                mode="markers+text",
                marker=dict(size=20, color="rgba(197,225,122,0.06)", line=dict(color="#c5e17a", width=1.2)),
                text=[f"C{int(c)}" for c in df_clu["cluster_id"]],
                textposition="top center",
                textfont=dict(size=11, color="#c5e17a", family="JetBrains Mono, monospace"),
                name="Cluster centres",
                hovertemplate="<b>Cluster %{text}</b><extra></extra>",
            )
        )

    style_plotly(fig, height=430, margin=dict(l=12, r=12, t=12, b=16))
    fig.update_xaxes(title="UMAP 1", showgrid=True)
    fig.update_yaxes(title="UMAP 2", showgrid=True)
    sel_event = st.plotly_chart(fig, width="stretch", on_select="rerun", selection_mode="points")

with col_info:
    st.markdown('<div class="btc-section-title">Cluster inspector</div>', unsafe_allow_html=True)
    if df_clu.empty:
        st.info("No unknown clusters present.")
    else:
        # Pick cluster from plot click or fallback dropdown
        clicked_cid = None
        if sel_event and sel_event.selection and sel_event.selection.points:
            pt = sel_event.selection.points[0]
            ht = pt.get("hovertext") or ""
            if ht:
                hit = df_umap[df_umap["obs_id"] == ht]
                if not hit.empty and int(hit.iloc[0]["cluster_id"]) >= 0:
                    clicked_cid = int(hit.iloc[0]["cluster_id"])
            if clicked_cid is None and pt.get("text", "").startswith("C"):
                try:
                    clicked_cid = int(pt["text"][1:])
                except ValueError:
                    pass

        cid_list = df_clu["cluster_id"].astype(int).tolist()
        default_idx = cid_list.index(clicked_cid) if clicked_cid in cid_list else 0
        sel_cid = st.selectbox(
            "Select cluster",
            options=cid_list,
            index=default_idx,
            format_func=lambda c: f"Cluster {c} — {df_clu.loc[df_clu['cluster_id']==c, 'top_guess'].iloc[0]}",
        )
        crow = df_clu[df_clu["cluster_id"] == sel_cid].iloc[0]

        art_flag = bool(crow.get("artefact_flag", False))
        st.markdown(
            f"<div class='btc-card'>"
            f"<div style='font-family:var(--btc-display);font-size:1.45rem;color:#e4ede5;'>Cluster {int(crow['cluster_id'])}</div>"
            f"<div style='margin:0.25rem 0 0.35rem 0;'>"
            f"{chip_html('Top guess: ' + str(crow['top_guess']), BUCKET_COLORS['possibly_new'], None, 'Closest taxonomic or acoustic hypothesis for this cluster.')}"
            f"</div></div>",
            unsafe_allow_html=True,
        )

        if art_flag:
            st.markdown(
                "<div class='btc-warn'><b>Possible artefact.</b> "
                "This cluster shows signatures consistent with weather, rain, or sensor artefacts. "
                "Verify carefully before treating as a novel species.</div>",
                unsafe_allow_html=True,
            )

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Size", f"{int(crow['n'])}", help="Observations grouped in this cluster.")
        m2.metric("Sites", f"{int(crow['n_sites'])}", help="Distinct stations where this cluster appeared.")
        m3.metric("Days", f"{int(crow['n_days'])}", help="Distinct recording dates spanning this cluster.")
        m4.metric("DBCV", f"{float(crow['dbcv']):.2f}", help="Density-based cluster validity (−1 to +1).")

        st.markdown(
            f"<div class='btc-expl'>{crow.get('summary', '')}</div>",
            unsafe_allow_html=True,
        )

        # Medoid media
        medoid_id = str(crow["medoid_obs_id"])
        st.caption(f"Medoid observation: **{medoid_id}**")
        med_rows = df_res[df_res["obs_id"] == medoid_id]
        if not med_rows.empty:
            mrow = med_rows.iloc[0]
            sp = resolve_media(mrow.get("spectrogram_path"), bundle.data_dir)
            mp = resolve_media(mrow.get("media_path"), bundle.data_dir)
            if sp:
                st.image(str(sp), width="stretch")
            if mp and mp.suffix.lower() in (".wav", ".ogg", ".mp3", ".flac"):
                st.audio(str(mp))
            elif mp and mp.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                st.image(str(mp), width="stretch")
        else:
            st.caption("Medoid record not found in `results.parquet`.")

st.markdown('<div class="btc-section-title">All unknown clusters summary</div>', unsafe_allow_html=True)
st.dataframe(
    df_clu[["cluster_id", "top_guess", "n", "n_sites", "n_days", "dbcv", "artefact_flag", "medoid_obs_id"]],
    width="stretch",
    hide_index=True,
    column_config={
        "cluster_id": "Cluster",
        "top_guess": "Top guess",
        "n": "Size",
        "n_sites": "Sites",
        "n_days": "Days",
        "dbcv": st.column_config.NumberColumn("DBCV", format="%.2f"),
        "artefact_flag": st.column_config.CheckboxColumn("Artefact?"),
        "medoid_obs_id": "Medoid ID",
    },
)
