"""Summarise stress-test routing from a pipeline run that used --extra stress=...

  uv run python scripts/stress_report.py outputs/image outputs/audio  -> outputs/stress_report.json
"""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from canopy.config import OUT  # noqa: E402

m = pd.read_csv(OUT / "media/stress/manifest.csv")
m["key"] = m["file"].map(lambda f: Path(f).stem)
report = {}
for run in map(Path, sys.argv[1:]):
    if not (run / "results.parquet").exists():
        continue
    r = pd.read_parquet(run / "results.parquet")
    s = r[r["eval_set"] == "stress"].drop(columns=["true_label"], errors="ignore").copy()
    s["key"] = s["obs_id"].str.replace("stress:", "", regex=False).map(lambda f: Path(f).stem)
    s = s.merge(m[["key", "case", "true_label", "source_obs_id", "expect"]], on="key", how="left")
    o = r.set_index("obs_id")
    s["clean_pred"] = s["source_obs_id"].map(o["pred_label"]) if o.index.is_unique else None
    s["clean_conf"] = s["source_obs_id"].map(o["confidence"]) if o.index.is_unique else None
    s["same_as_clean"] = s["pred_label"] == s["clean_pred"]
    s["correct"] = s["pred_label"] == s["true_label"]
    g = s.groupby("case")
    tab = pd.DataFrame({"n": g.size(), "conf": g["confidence"].mean(), "clean_conf": g["clean_conf"].mean(),
                        "same_as_clean": g["same_as_clean"].mean(), "correct": g["correct"].mean(),
                        "buckets": g["bucket"].agg(lambda b: b.value_counts().to_dict()),
                        "expect": g["expect"].first()}).round(2)
    print(f"== {run.name}\n{tab.to_string()}\n")
    report[run.name] = tab.reset_index().to_dict("records")
(OUT / "stress_report.json").write_text(json.dumps(report, indent=1, default=str))
