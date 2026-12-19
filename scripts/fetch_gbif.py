"""Build the Nilgiris species checklist from GBIF occurrences (no key needed).

Output: data/gbif/nilgiris_checklist.parquet with one row per species:
  taxon_key, label, class, order, family, n_occ (Nilgiris box), n_occ_wg (Western Ghats box),
  months (12-int histogram of Nilgiris records, for seasonality prior)

Usage:  uv run python scripts/fetch_gbif.py [--per-class 1500]
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests
from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from canopy.config import DATA, NILGIRIS_BBOX, WESTERN_GHATS_BBOX  # noqa: E402

API = "https://api.gbif.org/v1"
S = requests.Session()
S.headers["User-Agent"] = "canopy-hackathon/0.1"
# GBIF backbone class keys


def get(url, params=None, tries=6):
    """GET with backoff on 429/5xx (GBIF rate-limits bursts)."""
    for i in range(tries):
        r = S.get(url, params=params, timeout=60)
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(2 ** i)
            continue
        r.raise_for_status()
        return r.json()
    r.raise_for_status()


CLASSES = {"Aves": 212, "Amphibia": 131, "Mammalia": 359, "Insecta": 216, "Squamata": 11592253}


def bbox_params(b):
    return {"decimalLatitude": f"{b['min_lat']},{b['max_lat']}",
            "decimalLongitude": f"{b['min_lon']},{b['max_lon']}"}


def facet(bbox, taxon_key, facet_name, limit, extra=None):
    p = {**bbox_params(bbox), "taxonKey": taxon_key, "hasCoordinate": "true",
         "hasGeospatialIssue": "false", "limit": 0, "facet": facet_name, "facetLimit": limit,
         **(extra or {})}
    f = get(f"{API}/occurrence/search", p).get("facets", [])
    return {int(c["name"]): c["count"] for c in (f[0]["counts"] if f else [])}


def species_info(key: int) -> dict:
    j = get(f"{API}/species/{key}")
    return {"taxon_key": key, "label": j.get("canonicalName") or j.get("scientificName"),
            "vernacular": j.get("vernacularName"),
            **{k: j.get(k) for k in ("class", "order", "family", "genus")}}


def months(key: int) -> list[int]:
    if rows_n.get(key, 0) < 5:          # too few records for a seasonal signal
        return [0] * 12
    m = facet(NILGIRIS_BBOX, key, "month", 12)
    return [m.get(i, 0) for i in range(1, 13)]


rows_n: dict[int, int] = {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=1500)
    args = ap.parse_args()

    rows = {}
    for cname, ckey in CLASSES.items():
        nil = facet(NILGIRIS_BBOX, ckey, "speciesKey", args.per_class)
        wg = facet(WESTERN_GHATS_BBOX, ckey, "speciesKey", args.per_class * 3)
        for k, n in nil.items():
            rows[k] = {"taxon_key": k, "group": cname, "n_occ": n, "n_occ_wg": wg.get(k, n)}
        print(f"{cname:9s} Nilgiris species: {len(nil):5d}   Western Ghats: {len(wg):5d}")

    keys = list(rows)
    rows_n.update({k: v["n_occ"] for k, v in rows.items()})
    with ThreadPoolExecutor(3) as ex:
        info = list(tqdm(ex.map(species_info, keys), total=len(keys), desc="names"))
        mon = list(tqdm(ex.map(months, keys), total=len(keys), desc="months"))
    for i, k in enumerate(keys):
        rows[k].update(info[i])
        rows[k]["months"] = mon[i]

    df = pd.DataFrame(rows.values()).sort_values(["group", "n_occ"], ascending=[True, False])
    out = DATA / "gbif"
    out.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out / "nilgiris_checklist.parquet", index=False)
    df.drop(columns=["months"]).to_csv(out / "nilgiris_checklist.csv", index=False)
    print(f"\nSaved {len(df)} species -> {out/'nilgiris_checklist.parquet'}")
    print(df.groupby("group")["taxon_key"].count().to_string())


if __name__ == "__main__":
    main()
