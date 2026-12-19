"""Merge per-modality pipeline runs (outputs/audio, outputs/image, ...) into the dashboard files in outputs/.

  uv run python scripts/merge_outputs.py --runs outputs/audio outputs/image

* results / umap: concatenated; image cluster ids are offset so they never collide with audio ones.
* UMAP maps of different runs are placed side by side (they are separate embedding spaces).
* media: camera-trap images are copied to outputs/media/cct/ so the dashboard can show them.
* metrics.json: per-modality blocks plus top-level numbers from the audio run (the primary modality).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from canopy.config import DATA, OUT  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    out = Path(a.out)
    media = out / "media"
    cat = pd.read_parquet(DATA / "catalog.parquet", columns=["obs_id", "source", "path"]).set_index("obs_id")

    res, clu, ump, tr, met = [], [], [], [], {}
    offset, xshift = 0, 0.0
    for run in map(Path, a.runs):
        if not (run / "results.parquet").exists():
            print("skip (no results):", run)
            continue
        r = pd.read_parquet(run / "results.parquet")
        c = pd.read_parquet(run / "clusters.parquet")
        u = pd.read_parquet(run / "umap.parquet")
        m = json.loads((run / "metrics.json").read_text())
        mod = m.get("modality", run.name)
        for df in (r, c, u):
            df.loc[df["cluster_id"] >= 0, "cluster_id"] += offset
        if len(c):
            c["umap_x"] += xshift
        u["x"] += xshift
        xshift = float(u["x"].max()) + 5
        offset = int(max(r["cluster_id"].max(), offset - 1)) + 1
        res.append(r); clu.append(c); ump.append(u); met[mod] = m
        if (run / "trends.parquet").exists():
            tr.append(pd.read_parquet(run / "trends.parquet"))
    R = pd.concat(res, ignore_index=True)

    # camera-trap media -> outputs/media/cct/<file>
    img = R["obs_id"].str.startswith("cct:")
    if img.any():
        (media / "cct").mkdir(parents=True, exist_ok=True)
        paths = cat["path"].reindex(R.loc[img, "obs_id"])
        rel = []
        for p in paths:
            src = DATA / "cct" / str(p) if p is not None and not Path(str(p)).is_absolute() else Path(str(p))
            if not src.exists():
                src = DATA / "cct" / "images" / Path(str(p)).name
            dst = media / "cct" / src.name
            if src.exists() and not dst.exists():
                shutil.copy2(src, dst)
            rel.append(f"cct/{src.name}" if src.exists() else None)
        R.loc[img, "media_path"] = rel

    R.to_parquet(out / "results.parquet", index=False)
    pd.concat(clu, ignore_index=True).to_parquet(out / "clusters.parquet", index=False)
    pd.concat(ump, ignore_index=True).to_parquet(out / "umap.parquet", index=False)
    (pd.concat(tr, ignore_index=True) if tr else pd.DataFrame(columns=["date", "site_id", "label", "count"])) \
        .to_parquet(out / "trends.parquet", index=False)
    primary = met.get("audio") or next(iter(met.values()))
    merged = {k: primary.get(k) for k in ["known_top1", "known_top5", "open_set_auroc", "open_set_fpr95",
                                          "noise_auroc", "conformal_coverage", "conformal_target", "dbcv"]}
    merged["modality_accuracy"] = {f"{k}_only": v.get("known_top1") for k, v in met.items()}
    merged["by_modality"] = met
    (out / "metrics.json").write_text(json.dumps(merged, indent=2, default=float))
    print(f"merged {len(R)} observations from {list(met)} -> {out}")
    print(R.groupby(["modality", "bucket"]).size().to_string())


if __name__ == "__main__":
    main()
