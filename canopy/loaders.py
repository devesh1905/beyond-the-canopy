"""Source loaders -> list[Observation].

Each loader is defensive: it only uses columns that exist, so the organisers' data
(unknown format) can be plugged in via `load_table` / `load_folder` with a column map.
"""
from __future__ import annotations

import ast
import re
import json
from pathlib import Path

import pandas as pd

from .schema import Observation, to_frame

AUDIO_EXT = {".ogg", ".wav", ".mp3", ".flac", ".m4a"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}


def _f(x):
    """float or None (handles NaN / blanks)."""
    try:
        v = float(x)
        return None if pd.isna(v) else v
    except (TypeError, ValueError):
        return None


def _s(x):
    return None if x is None or (isinstance(x, float) and pd.isna(x)) or str(x).strip() == "" else str(x).strip()


# ---------------------------------------------------------------- BirdCLEF 2024 (Western Ghats)
_CALL_SPECIFIC = ("flight", "nocturnal", "alarm", "begging")


def call_type_tokens(tag: str) -> set[str]:
    """One Xeno-canto `type` tag -> vocalisation labels. Free-text such as 'male call' or '+ call juvenile'
    still counts as a plain call (an exact-token rule used to send these to 'other')."""
    t = str(tag).strip().lower()
    if t == "call" or (re.search(r"\bcall\b", t) and not any(w in t for w in _CALL_SPECIFIC)):
        return {"call"}
    return set()


def load_birdclef2024(root: str | Path) -> pd.DataFrame:
    """root = competition folder with train_metadata.csv, train_audio/, unlabeled_soundscapes/."""
    root = Path(root)
    recs: list[Observation] = []
    meta = root / "train_metadata.csv"
    if meta.exists():
        df = pd.read_csv(meta)
        for r in df.itertuples(index=False):
            d = r._asdict()
            sec = d.get("secondary_labels")
            try:
                sec = [s for s in ast.literal_eval(sec) if s] if isinstance(sec, str) else []
            except (ValueError, SyntaxError):
                sec = []
            rating = _f(d.get("rating"))
            recs.append(Observation(
                obs_id=f"birdclef2024:{d.get('filename')}",
                modality="audio", source="birdclef2024",
                path=f"train_audio/{d.get('filename')}",
                lat=_f(d.get("latitude")), lon=_f(d.get("longitude")),
                site_id=_s(d.get("author")),      # recordist ~ site proxy for grouped splits
                label_raw=_s(d.get("primary_label")),
                label=_s(d.get("scientific_name")),
                secondary_labels=sec, is_labelled=True,
                quality=None if rating is None else rating / 5.0,
                extra={k: d.get(k) for k in ("common_name", "type", "license", "url") if k in d},
            ))
    sc = root / "unlabeled_soundscapes"
    if sc.exists():
        for p in sorted(sc.glob("*.ogg")):
            recs.append(Observation(
                obs_id=f"birdclef2024:soundscape/{p.name}", modality="audio",
                source="birdclef2024_soundscape", path=f"unlabeled_soundscapes/{p.name}",
            ))
    return to_frame(recs)


# ---------------------------------------------------------------- ESC-50 (non-animal noise only)
# Biological ESC-50 classes are EXCLUDED: labelling them "noise" would teach the model to reject wildlife.
ESC50_BIOLOGICAL = {
    "dog", "rooster", "pig", "cow", "frog", "cat", "hen", "insects", "sheep", "crow",
    "crickets", "chirping_birds",
}


def load_esc50(root: str | Path, keep_human: bool = True) -> pd.DataFrame:
    """root = ESC-50 folder with meta/esc50.csv and audio/."""
    root = Path(root)
    df = pd.read_csv(root / "meta" / "esc50.csv")
    df = df[~df["category"].isin(ESC50_BIOLOGICAL)]
    recs = [
        Observation(
            obs_id=f"esc50:{r.filename}", modality="audio", source="esc50",
            path=f"audio/{r.filename}", label_raw=r.category, is_noise=True,
            is_labelled=True, duration_s=5.0, extra={"fold": int(r.fold)},
        )
        for r in df.itertuples(index=False)
    ]
    return to_frame(recs)


# ---------------------------------------------------------------- LILA COCO-camera-trap JSON
def load_coco_cameratrap(json_path: str | Path, source: str) -> pd.DataFrame:
    """LILA datasets (Caltech Camera Traps, Snapshot Serengeti...) share the COCO Camera Traps format."""
    data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    cats = {c["id"]: c["name"] for c in data.get("categories", [])}
    by_img: dict = {}
    for a in data.get("annotations", []):
        by_img.setdefault(a["image_id"], []).append(cats.get(a.get("category_id"), "unknown"))
    recs = []
    for im in data.get("images", []):
        names = by_img.get(im["id"], [])
        animal = [n for n in names if n.lower() not in {"empty", "blank", "human", "person", "vehicle", "car"}]
        is_blank = bool(names) and not animal
        recs.append(Observation(
            obs_id=f"{source}:{im['id']}", modality="image", source=source,
            path=im.get("file_name"), timestamp=_s(im.get("datetime") or im.get("date_captured")),
            site_id=_s(im.get("location")), width=im.get("width"), height=im.get("height"),
            label_raw=animal[0] if animal else (names[0] if names else None),
            secondary_labels=animal[1:], is_noise=is_blank, is_labelled=bool(names),
            extra={"seq_id": im.get("seq_id"), "frame_num": im.get("frame_num")},
        ))
    return to_frame(recs)


# ---------------------------------------------------------------- generic (organiser data)
def load_table(path: str | Path, source: str, colmap: dict[str, str], modality: str = "tabular",
               id_col: str | None = None) -> pd.DataFrame:
    """Load any CSV/Parquet/Excel. colmap maps Observation field -> source column,
    e.g. {"label_raw": "species", "lat": "latitude", "path": "file", "timestamp": "date"}."""
    path = Path(path)
    if path.suffix == ".parquet":
        df = pd.read_parquet(path)
    elif path.suffix in {".xlsx", ".xls"}:
        df = pd.read_excel(path)
    else:
        df = pd.read_csv(path)
    recs = []
    for i, row in df.iterrows():
        g = lambda f: row.get(colmap[f]) if f in colmap else None  # noqa: E731
        lid = row[id_col] if id_col else i
        label_raw = _s(g("label_raw"))
        recs.append(Observation(
            obs_id=f"{source}:{lid}", modality=modality, source=source,
            path=_s(g("path")), timestamp=_s(g("timestamp")),
            lat=_f(g("lat")), lon=_f(g("lon")), site_id=_s(g("site_id")),
            habitat=_s(g("habitat")), elevation_m=_f(g("elevation_m")),
            label_raw=label_raw, is_labelled=label_raw is not None,
            extra={c: row[c] for c in df.columns if c not in colmap.values()},
        ))
    return to_frame(recs)


def load_folder(root: str | Path, source: str, label_from_parent: bool = False) -> pd.DataFrame:
    """Every audio/image file under root. If label_from_parent, folder name = label."""
    root = Path(root)
    recs = []
    for p in sorted(root.rglob("*")):
        ext = p.suffix.lower()
        mod = "audio" if ext in AUDIO_EXT else "image" if ext in IMAGE_EXT else None
        if not mod:
            continue
        rel = p.relative_to(root).as_posix()
        lab = p.parent.name if label_from_parent and p.parent != root else None
        recs.append(Observation(obs_id=f"{source}:{rel}", modality=mod, source=source, path=rel,
                                label_raw=lab, is_labelled=lab is not None))
    return to_frame(recs)
