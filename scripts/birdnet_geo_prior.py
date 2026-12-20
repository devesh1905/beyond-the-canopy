"""Run BirdNET+ Geomodel V4.0 across 4 Nilgiris sites and 48 BirdNET weeks.

Writes:
    knowledge/birdnet_geo_prior.csv
        Columns: scientific_name, common_name, week, site, p (rows with p >= 0.01)
    outputs/birdnet/birdnet_geo_prior_summary.csv
        Columns: scientific_name, common_name, p_max, p_mean, weeks_present (p >= 0.03)
"""

from __future__ import annotations

import time
from pathlib import Path

import birdnet
import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_CSV = REPO_ROOT / "knowledge" / "birdnet_geo_prior.csv"
SUMMARY_CSV = REPO_ROOT / "outputs" / "birdnet" / "birdnet_geo_prior_summary.csv"
KNOWLEDGE_CSV = REPO_ROOT / "knowledge" / "nilgiris_species.csv"
BIRDCLEF_META_CSV = Path(r"D:\Downloads\Ooty hacks\data\birdclef2024\train_metadata.csv")

SITES = [
    ("Ooty", 11.41, 76.70),
    ("Mudumalai", 11.56, 76.55),
    ("Avalanche", 11.28, 76.60),
    ("Silent Valley edge", 11.13, 76.43),
]

WEEKS = list(range(1, 49))
MIN_P_SAVE = 0.01
PRESENT_THRESHOLD = 0.03


def _split_label(label: str) -> tuple[str, str]:
    if "_" in label:
        sci, com = label.split("_", 1)
        return sci.strip(), com.strip()
    return label.strip(), ""


def main() -> None:
    t0 = time.perf_counter()
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_CSV.parent.mkdir(parents=True, exist_ok=True)

    print("Loading BirdNET+ Geomodel V4.0 (onnx, fp16)...")
    geo = birdnet.load("geo", "4.0", "onnx", precision="fp16")
    labels = list(geo.species_list)
    n_sp = len(labels)
    sci_names = []
    com_names = []
    for lbl in labels:
        sci, com = _split_label(lbl)
        sci_names.append(sci)
        com_names.append(com)

    print(f"Loaded geo model v4.0: {n_sp:,} classes in {time.perf_counter() - t0:.2f}s")

    # Matrix of shape (n_sites, 48, n_sp) to compute exact p_max, p_mean, weeks_present
    probs_all = np.zeros((len(SITES), len(WEEKS), n_sp), dtype=np.float32)
    rows: list[tuple[str, str, int, str, float]] = []

    t_inf = time.perf_counter()
    with geo.predict_session(min_confidence=MIN_P_SAVE, device="CPU") as session:
        for s_idx, (site_name, lat, lon) in enumerate(SITES):
            for w_idx, week in enumerate(WEEKS):
                res = session.run(lat, lon, week=week)
                p = np.asarray(res.species_probs, dtype=np.float32)
                probs_all[s_idx, w_idx] = p
                hit_idx = np.flatnonzero(p >= MIN_P_SAVE)
                for idx in hit_idx:
                    rows.append((sci_names[idx], com_names[idx], week, site_name, round(float(p[idx]), 6)))
            print(f"  Finished site {site_name} ({lat}, {lon}) — 48 weeks", flush=True)

    dt_inf = time.perf_counter() - t_inf
    print(f"Ran {len(SITES) * len(WEEKS)} site-week predictions in {dt_inf:.2f}s")

    # Save long table (p >= 0.01)
    df_out = pd.DataFrame(rows, columns=["scientific_name", "common_name", "week", "site", "p"])
    df_out = df_out.sort_values(["site", "week", "p"], ascending=[True, True, False]).reset_index(drop=True)
    df_out.to_csv(OUT_CSV, index=False, encoding="utf-8")
    print(f"Wrote {len(df_out):,} rows ({df_out['scientific_name'].nunique():,} species) -> {OUT_CSV}")

    # Per-species summary across all 4*48 = 192 site-week cells
    p_max = probs_all.max(axis=(0, 1))
    p_mean = probs_all.mean(axis=(0, 1))
    # Distinct weeks where max over the 4 sites >= 0.03
    week_max = probs_all.max(axis=0)  # (48, n_sp)
    weeks_present = (week_max >= PRESENT_THRESHOLD).sum(axis=0)

    df_sum = pd.DataFrame(
        {
            "scientific_name": sci_names,
            "common_name": com_names,
            "p_max": np.round(p_max, 6),
            "p_mean": np.round(p_mean, 6),
            "weeks_present": weeks_present.astype(int),
        }
    )
    df_sum_keep = df_sum[df_sum["p_max"] >= MIN_P_SAVE].sort_values("p_max", ascending=False).reset_index(drop=True)
    df_sum_keep.to_csv(SUMMARY_CSV, index=False, encoding="utf-8")
    print(f"Wrote {len(df_sum_keep):,} species summary rows -> {SUMMARY_CSV}")

    # Top 12 species by p_mean
    print("\nTop 12 species by mean probability across 4 Nilgiris sites x 48 weeks:")
    print(df_sum_keep.sort_values("p_mean", ascending=False).head(12).to_string(index=False))

    # Coverage statistics
    geo_sci_01 = set(df_sum.loc[df_sum["p_max"] >= 0.01, "scientific_name"])
    geo_sci_03 = set(df_sum.loc[df_sum["p_max"] >= 0.03, "scientific_name"])
    geo_vocab = set(sci_names)

    print("\n=== Coverage Stats ===")
    if KNOWLEDGE_CSV.exists():
        kdf = pd.read_csv(KNOWLEDGE_CSV)
        k_all = set(kdf["scientific_name"].dropna().astype(str).str.strip())
        k_aves = set(kdf.loc[kdf["group"] == "Aves", "scientific_name"].dropna().astype(str).str.strip())
        print(f"knowledge/nilgiris_species.csv (all {len(k_all)}):")
        print(f"  in geo vocab: {len(k_all & geo_vocab)}/{len(k_all)} ({len(k_all & geo_vocab)/len(k_all):.1%})")
        print(f"  p_max >= 0.01: {len(k_all & geo_sci_01)}/{len(k_all)} ({len(k_all & geo_sci_01)/len(k_all):.1%})")
        print(f"  p_max >= 0.03: {len(k_all & geo_sci_03)}/{len(k_all)} ({len(k_all & geo_sci_03)/len(k_all):.1%})")
        print(f"knowledge/nilgiris_species.csv (Aves {len(k_aves)}):")
        print(f"  in geo vocab: {len(k_aves & geo_vocab)}/{len(k_aves)} ({len(k_aves & geo_vocab)/len(k_aves):.1%})")
        print(f"  p_max >= 0.01: {len(k_aves & geo_sci_01)}/{len(k_aves)} ({len(k_aves & geo_sci_01)/len(k_aves):.1%})")
        print(f"  p_max >= 0.03: {len(k_aves & geo_sci_03)}/{len(k_aves)} ({len(k_aves & geo_sci_03)/len(k_aves):.1%})")
        missing_aves_vocab = sorted(k_aves - geo_vocab)
        if missing_aves_vocab:
            print(f"  Aves absent from geo vocab ({len(missing_aves_vocab)}): {missing_aves_vocab[:15]}")

    if BIRDCLEF_META_CSV.exists():
        bdf = pd.read_csv(BIRDCLEF_META_CSV, usecols=["scientific_name"])
        bc_all = set(bdf["scientific_name"].dropna().astype(str).str.strip())
        print(f"BirdCLEF 2024 train_metadata.csv ({len(bc_all)}):")
        print(f"  in geo vocab: {len(bc_all & geo_vocab)}/{len(bc_all)} ({len(bc_all & geo_vocab)/len(bc_all):.1%})")
        print(f"  p_max >= 0.01: {len(bc_all & geo_sci_01)}/{len(bc_all)} ({len(bc_all & geo_sci_01)/len(bc_all):.1%})")
        print(f"  p_max >= 0.03: {len(bc_all & geo_sci_03)}/{len(bc_all)} ({len(bc_all & geo_sci_03)/len(bc_all):.1%})")
        missing_bc_vocab = sorted(bc_all - geo_vocab)
        if missing_bc_vocab:
            print(f"  BirdCLEF absent from geo vocab ({len(missing_bc_vocab)}): {missing_bc_vocab[:15]}")

    print(f"\nTotal wall time: {time.perf_counter() - t0:.2f}s")


if __name__ == "__main__":
    main()
