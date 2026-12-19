"""Project-wide paths and constants."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# On Kaggle, inputs live under /kaggle/input; locally under ./data
DATA = Path(os.environ.get("CANOPY_DATA", ROOT / "data"))
OUT = Path(os.environ.get("CANOPY_OUT", ROOT / "outputs"))

# Nilgiris Biosphere Reserve bounding box (approx.), WGS84
NILGIRIS_BBOX = {"min_lat": 10.75, "max_lat": 12.0, "min_lon": 76.0, "max_lon": 77.25}
# Wider Western Ghats box, used as fallback for sparse species
WESTERN_GHATS_BBOX = {"min_lat": 8.0, "max_lat": 21.5, "min_lon": 72.5, "max_lon": 78.5}

AUDIO_SR = 32_000          # Perch 2.0 + BirdNET+ V3 both use 32 kHz
AUDIO_WINDOW_S = 5.0       # Perch window
AUDIO_HOP_S = 2.0          # overlapping windows for dawn-chorus overlaps
