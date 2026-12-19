"""Phase 0: load every available source -> one clean catalog.

  uv run python scripts/build_catalog.py
Writes data/catalog.parquet + prints a data-quality summary.
Sources that aren't downloaded yet are skipped with a note.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from canopy import dedupe, loaders, schema, taxonomy  # noqa: E402
from canopy.config import DATA  # noqa: E402

ROOTS = {
    "birdclef2024": DATA / "birdclef2024",
    "birdclef2024_soundscape": DATA / "birdclef2024",
    "esc50": DATA / "esc50",
    "cct": DATA / "cct" / "images",
}


def main():
    parts = []
    if (DATA / "birdclef2024" / "train_metadata.csv").exists():
        parts.append(loaders.load_birdclef2024(DATA / "birdclef2024"))
    else:
        print("skip birdclef2024: run `fetch_data.py birdclef-meta` after accepting rules")
    if (DATA / "esc50" / "meta" / "esc50.csv").exists():
        parts.append(loaders.load_esc50(DATA / "esc50"))
    if (DATA / "cct" / "cct_subset.json").exists():
        parts.append(loaders.load_coco_cameratrap(DATA / "cct" / "cct_subset.json", "cct"))
    df = pd.concat(parts, ignore_index=True)

    # 1. names -> GBIF canonical (camera-trap labels like "bobcat" are common names; GBIF matches many)
    bio = ~df["is_noise"]                 # never send "rain"/"engine" to GBIF
    df = pd.concat([taxonomy.normalise_frame(df[bio]), df[~bio]]).sort_index()

    # 2. exact duplicates (only files present locally get hashed)
    df = dedupe.add_hashes(df, ROOTS)
    df = dedupe.mark_exact_dups(df)
    df["group"] = dedupe.group_ids(df)

    problems = schema.validate(df)
    print("validation:", problems or "OK")
    print(schema.summary(df).to_string(index=False))
    print(f"exact duplicates: {df['dup_of'].notna().sum()}")
    unmatched = df.loc[df["label_raw"].notna() & df["label"].isna() & ~df["is_noise"], "label_raw"].unique()
    print(f"labels GBIF couldn't resolve ({len(unmatched)}):", list(unmatched)[:20])

    out = DATA / "catalog.parquet"
    df.assign(extra=df["extra"].map(str)).to_parquet(out, index=False)
    print("saved ->", out, len(df), "rows")


if __name__ == "__main__":
    main()
