"""Score saved eval outputs (A6 160 cards, A4 119 edge cards) for several adapters, raw (no guard).
  python scripts/compare_analyst_adapters.py name=a6.csv,edge.csv ...   (paths relative to data/adaption)"""
import sys, json
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from adaption_baseline import DATA, score
D = DATA / "adaption"
EV = pd.read_csv(D / "edge_cases_eval.csv")[["prompt", "edge_case"]]
rows = {}
for arg in sys.argv[1:]:
    name, files = arg.split("=")
    a6, a4 = [pd.read_csv(D / f) for f in files.split(",")]
    for d in (a6, a4):
        d["output"] = d["output"].fillna("")
    a4 = a4.drop(columns=["edge_case"], errors="ignore").merge(EV, on="prompt", how="left")
    s6, s4 = score(a6, "output"), score(a4, "output")
    mm = score(a4[a4.edge_case.astype(str).str.contains("missing")], "output")
    rows[name] = dict(a6_faith=s6["fully_faithful"], a6_dec=s6["decision"], a6_plain=s6["plain_language"], a6_prio=s6["priority_agrees"],
                      a4_faith=s4["fully_faithful"], a4_dec=s4["decision"], a4_prio=s4["priority_agrees"], a4_missing_prio=mm["priority_agrees"])
print(pd.DataFrame(rows).T.round(3).to_string())
