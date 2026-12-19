"""Ecological context for predictions: geo prior, species facts, and sensitive-location masking.

Sources, in order of preference:
  1. knowledge/birdnet_geo_prior.csv  — BirdNET location/season model at Nilgiris sites (per week)
  2. data/gbif/nilgiris_checklist.csv — GBIF record counts inside the Nilgiris bounding box
  3. knowledge/nilgiris_species.csv   — sourced facts (endemism, IUCN, habitats, elevation, sensitive)
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .config import DATA, ROOT

UNLISTED_PRIOR = 0.005          # species never recorded in the Nilgiris box
ENDEMIC_FLOOR = {"nilgiris": 0.8, "western_ghats": 0.6}
ENDEMIC_TXT = {"nilgiris": "Nilgiris endemic", "western_ghats": "Western Ghats endemic", "india": "Indian endemic"}
IUCN_TXT = {"CR": "Critically Endangered", "EN": "Endangered", "VU": "Vulnerable", "NT": "Near Threatened"}


@dataclass
class Ecology:
    facts: pd.DataFrame           # index: scientific_name
    gbif_prior: dict
    birdnet_prior: dict           # (name, week) -> p ; empty if not available
    birdnet_max: dict             # name -> p_max

    @classmethod
    def load(cls, knowledge=ROOT / "knowledge", checklist=DATA / "gbif" / "nilgiris_checklist.csv") -> "Ecology":
        knowledge = Path(knowledge)
        f = knowledge / "nilgiris_species.csv"
        facts = pd.read_csv(f).drop_duplicates("scientific_name").set_index("scientific_name") if f.exists() \
            else pd.DataFrame()
        gp = {}
        if Path(checklist).exists():
            ck = pd.read_csv(checklist, usecols=["label", "n_occ"])
            # log-scaled record count: 1 record -> ~0.11, 500+ records -> 1
            gp = dict(zip(ck["label"], np.clip(np.log1p(ck["n_occ"]) / np.log1p(500), 0.02, 1.0)))
        bp, bmax = {}, {}
        b = knowledge / "birdnet_geo_prior.csv"
        if b.exists():
            d = pd.read_csv(b)
            if {"scientific_name", "week", "p"} <= set(d.columns):
                w = d.groupby(["scientific_name", "week"])["p"].max()
                bp = w.to_dict()
                bmax = w.groupby(level=0).max().to_dict()
        return cls(facts, gp, bp, bmax)

    # ------------------------------------------------------------------ prior
    def geo_prior(self, name: str | None, week: int | None = None) -> float:
        """P(species plausible here [this week]). BirdNET location model if it knows the species,
        else GBIF Nilgiris records, else a small floor."""
        if not name:
            return float("nan")
        if self.birdnet_max and name in self.birdnet_max:
            if week is not None:
                return float(self.birdnet_prior.get((name, int(week)), 0.0) or UNLISTED_PRIOR)
            return float(self.birdnet_max[name])
        p = float(self.gbif_prior.get(name, UNLISTED_PRIOR))
        # Local endemics in the sourced species table are plausible by definition, even when GBIF
        # files them under another name (e.g. Nilgiri tahr as Hemitragus hylocrius).
        return max(p, ENDEMIC_FLOOR.get(self.fact(name, "endemic"), 0.0),
                   0.3 if name in getattr(self.facts, "index", []) else 0.0)

    # ------------------------------------------------------------------ facts
    def fact(self, name, col, default=None):
        if name is None or self.facts.empty or name not in self.facts.index or col not in self.facts:
            return default
        v = self.facts.at[name, col]
        return default if pd.isna(v) else v

    def is_sensitive(self, name) -> bool:
        v = self.fact(name, "sensitive", False)
        return str(v).lower() == "true" if not isinstance(v, bool) else v

    def context(self, name) -> str:
        """Short grounded note, e.g. 'Western Ghats endemic · Endangered (IUCN) · shola forest'."""
        bits = []
        e = self.fact(name, "endemic")
        if e in ENDEMIC_TXT:
            bits.append(ENDEMIC_TXT[e])
        i = self.fact(name, "iucn_status")
        if i in IUCN_TXT:
            bits.append(f"{IUCN_TXT[i]} (IUCN)")
        h = self.fact(name, "habitats")
        if h:
            bits.append(str(h).split(";")[0].replace("_", " "))
        return " · ".join(bits)

    def elevation_ok(self, name, elev_m) -> bool | None:
        """None if unknown; False if the observation is >300 m outside the known range."""
        lo, hi = self.fact(name, "elev_min_m"), self.fact(name, "elev_max_m")
        if elev_m is None or pd.isna(elev_m) or (lo is None and hi is None):
            return None
        return (lo is None or elev_m >= float(lo) - 300) and (hi is None or elev_m <= float(hi) + 300)


def mask_coords(lat, lon, sensitive) -> tuple:
    """Round coordinates of threatened / poaching-prone species to 0.1° (~11 km)."""
    lat, lon, s = np.asarray(lat, float), np.asarray(lon, float), np.asarray(sensitive, bool)
    return np.where(s, np.round(lat, 1), lat), np.where(s, np.round(lon, 1), lon)
