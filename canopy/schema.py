"""Common observation record: every source (audio, image, tabular) is loaded into this shape.

One row = one observation (a whole audio file, an image, or a tabular sighting).
Windows / crops are derived later and keep `obs_id` as the parent key.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Iterable

import pandas as pd

MODALITIES = ("audio", "image", "tabular")


@dataclass
class Observation:
    obs_id: str                         # stable unique id: "<source>:<local id>"
    modality: str                       # audio | image | tabular
    source: str                         # birdclef2024 | xenocanto | esc50 | lila_cct | gbif | organiser ...
    path: str | None = None             # file path (relative to dataset root) or None for tabular
    timestamp: str | None = None        # ISO 8601, local time if known
    lat: float | None = None
    lon: float | None = None
    site_id: str | None = None          # recorder / camera station; used for GroupKFold
    habitat: str | None = None
    elevation_m: float | None = None
    label_raw: str | None = None        # label exactly as the source gave it
    label: str | None = None            # canonical scientific name (GBIF accepted) or None
    label_rank: str | None = None       # SPECIES | GENUS | FAMILY ...
    taxon_key: int | None = None        # GBIF taxon key
    secondary_labels: list[str] = field(default_factory=list)  # other species audible/visible
    is_noise: bool = False              # known non-biological sample (rain, engine ...)
    is_labelled: bool = False
    duration_s: float | None = None     # audio only
    width: int | None = None            # image only
    height: int | None = None
    content_hash: str | None = None     # sha1 of file bytes (exact-duplicate detection)
    quality: float | None = None        # source rating if any (e.g. xeno-canto A-E -> 1..0)
    extra: dict = field(default_factory=dict)  # anything source-specific

    def __post_init__(self) -> None:
        if self.modality not in MODALITIES:
            raise ValueError(f"bad modality {self.modality!r}")


COLUMNS = [f.name for f in fields(Observation)]
MISSING_CHECK = ["timestamp", "lat", "lon", "site_id", "habitat", "label"]


def to_frame(records: Iterable[Observation]) -> pd.DataFrame:
    df = pd.DataFrame([asdict(r) for r in records], columns=COLUMNS)
    return add_missing_flags(df)


def add_missing_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Add `missing_<col>` booleans so fusion/priors know what evidence is absent."""
    for col in MISSING_CHECK:
        df[f"missing_{col}"] = df[col].isna()
    return df


def validate(df: pd.DataFrame) -> list[str]:
    """Return a list of problems (empty = OK)."""
    problems: list[str] = []
    missing_cols = set(COLUMNS) - set(df.columns)
    if missing_cols:
        problems.append(f"missing columns: {sorted(missing_cols)}")
    if df["obs_id"].duplicated().any():
        problems.append(f"{int(df['obs_id'].duplicated().sum())} duplicate obs_id")
    bad_mod = ~df["modality"].isin(MODALITIES)
    if bad_mod.any():
        problems.append(f"{int(bad_mod.sum())} rows with bad modality")
    lat_bad = df["lat"].notna() & ~df["lat"].between(-90, 90)
    lon_bad = df["lon"].notna() & ~df["lon"].between(-180, 180)
    if lat_bad.any() or lon_bad.any():
        problems.append(f"{int(lat_bad.sum() + lon_bad.sum())} out-of-range coordinates")
    return problems


def summary(df: pd.DataFrame) -> pd.DataFrame:
    """Per-source counts + missing-value rates, for the data-quality panel."""
    miss = {f"%missing_{c}": (f"missing_{c}", "mean") for c in MISSING_CHECK}
    out = df.groupby(["source", "modality"]).agg(
        n=("obs_id", "size"),
        labelled=("is_labelled", "sum"),
        species=("label", "nunique"),
        noise=("is_noise", "sum"),
        **miss,
    )
    pct = [c for c in out.columns if c.startswith("%")]
    out[pct] = (out[pct] * 100).round(1)
    return out.reset_index()
