"""Export pipeline outputs (outputs/*.parquet, metrics.json, media/) as JSON for the Next.js dashboard in web/.

  uv run python scripts/export_web_data.py            -> web/public/data/*.json + web/public/media/ (copied)

Files: results.json, clusters.json, umap.json, trends.json, metrics.json, stress.json, analyst.json (A6 scores),
meta.json (counts, generated_at, live/mock source). Mock data from outputs/mock/ is exported to data-mock/ too.
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from canopy.config import DATA, OUT  # noqa: E402

WEB = ROOT / "web" / "public"


def clean(v):
    if isinstance(v, (np.floating, float)):
        return None if (math.isnan(v) or math.isinf(v)) else round(float(v), 4)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, np.ndarray):
        return [clean(x) for x in v.tolist()]
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (pd.Timestamp, datetime)):
        return v.isoformat()
    if isinstance(v, str) and v[:1] in "[{":
        try:
            return json.loads(v)
        except Exception:
            return v
    return v


def records(df: pd.DataFrame) -> list[dict]:
    return [{k: clean(v) for k, v in r.items()} for r in df.to_dict("records")]


def export(src: Path, dst: Path, media_dst: Path):
    dst.mkdir(parents=True, exist_ok=True)
    n = {}
    for name in ["results", "clusters", "umap", "trends"]:
        f = src / f"{name}.parquet"
        if f.exists():
            df = pd.read_parquet(f)
            notes = src / "analyst_notes.json"  # scripts/run_analyst_cards.py
            if name == "results" and notes.exists():
                df["analyst_note"] = df["obs_id"].map(json.loads(notes.read_text(encoding="utf-8"))["notes"])
            (dst / f"{name}.json").write_text(json.dumps(records(df)))
            n[name] = len(df)
    for name in ["metrics.json", "stress_report.json"]:
        f = src / name
        if f.exists():
            shutil.copy2(f, dst / ("stress.json" if name.startswith("stress") else name))
    a6 = DATA / "adaption/a6_scores.json"
    if a6.exists():
        shutil.copy2(a6, dst / "analyst.json")
    if (src / "media").exists():
        if media_dst.exists():
            shutil.rmtree(media_dst)
        shutil.copytree(src / "media", media_dst)
    (dst / "meta.json").write_text(json.dumps({"generated_at": datetime.now().isoformat(timespec="seconds"),
                                               "source": src.name, "counts": n}))
    return n


if __name__ == "__main__":
    print("live:", export(OUT, WEB / "data", WEB / "media"))
    if (OUT / "mock" / "results.parquet").exists():
        print("mock:", export(OUT / "mock", WEB / "data-mock", WEB / "media-mock"))
