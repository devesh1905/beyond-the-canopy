"""Small, local data fetches. Heavy data (audio, full image sets) stays on Kaggle.

  uv run python scripts/fetch_data.py birdclef-meta      # BirdCLEF 2024 metadata + taxonomy (needs rules accepted)
  uv run python scripts/fetch_data.py esc50-meta         # ESC-50 class list (audio attached on Kaggle)
  uv run python scripts/fetch_data.py cct-meta           # Caltech Camera Traps labels (8.6 MB)
  uv run python scripts/fetch_data.py cct-subset --per-class 60 --max 2500   # sample images (~0.5 GB)
"""
from __future__ import annotations

import argparse
import io
import json
import random
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from canopy.config import DATA  # noqa: E402

CCT_LABELS = "https://storage.googleapis.com/public-datasets-lila/caltechcameratraps/labels/caltech_camera_traps.json.zip"
CCT_IMAGES = "https://storage.googleapis.com/public-datasets-lila/caltech-unzipped/cct_images/"
ESC50_META = "https://raw.githubusercontent.com/karolpiczak/ESC-50/master/meta/esc50.csv"


def birdclef_meta():
    out = DATA / "birdclef2024"
    out.mkdir(parents=True, exist_ok=True)
    for f in ("train_metadata.csv", "eBird_Taxonomy_v2021.csv"):
        r = subprocess.run(["kaggle", "competitions", "download", "birdclef-2024", "-f", f, "-p", str(out)],
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"{f}: {r.stdout}{r.stderr}\n-> accept rules at https://www.kaggle.com/competitions/birdclef-2024/rules")
        z = out / f"{f}.zip"
        if z.exists():
            zipfile.ZipFile(z).extractall(out)
            z.unlink()
    print("saved ->", out)


def esc50_meta():
    out = DATA / "esc50" / "meta"
    out.mkdir(parents=True, exist_ok=True)
    (out / "esc50.csv").write_bytes(requests.get(ESC50_META, timeout=60).content)
    print("saved ->", out / "esc50.csv")


def cct_meta():
    out = DATA / "cct"
    out.mkdir(parents=True, exist_ok=True)
    z = zipfile.ZipFile(io.BytesIO(requests.get(CCT_LABELS, timeout=300).content))
    z.extractall(out)
    print("saved ->", out, [n for n in z.namelist()])


def cct_subset(per_class: int, max_images: int, seed: int = 0):
    """Stratified sample: up to per_class images per species + some empties (noise examples)."""
    meta = next((DATA / "cct").glob("*.json"))
    d = json.loads(meta.read_text("utf-8"))
    cats = {c["id"]: c["name"] for c in d["categories"]}
    by_cat: dict[str, list[str]] = {}
    for a in d["annotations"]:
        by_cat.setdefault(cats[a["category_id"]], []).append(a["image_id"])
    img = {i["id"]: i for i in d["images"]}
    rng = random.Random(seed)
    chosen: list[str] = []
    for name, ids in sorted(by_cat.items()):
        ids = sorted(set(ids))
        rng.shuffle(ids)
        chosen += ids[:per_class]
    chosen = list(dict.fromkeys(chosen))[:max_images]
    out = DATA / "cct" / "images"

    def dl(iid):
        fn = img[iid]["file_name"]
        p = out / fn
        if p.exists():
            return 0
        p.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(CCT_IMAGES + fn, timeout=60)
        if r.ok:
            p.write_bytes(r.content)
            return len(r.content)
        return 0

    with ThreadPoolExecutor(8) as ex:
        sizes = list(tqdm(ex.map(dl, chosen), total=len(chosen), desc="images"))
    # subset metadata so loaders only see what we have
    keep = set(chosen)
    sub = {**d, "images": [img[i] for i in chosen],
           "annotations": [a for a in d["annotations"] if a["image_id"] in keep]}
    (DATA / "cct" / "cct_subset.json").write_text(json.dumps(sub), "utf-8")
    print(f"{len(chosen)} images, {sum(sizes)/1e6:.0f} MB new -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["birdclef-meta", "esc50-meta", "cct-meta", "cct-subset"])
    ap.add_argument("--per-class", type=int, default=60)
    ap.add_argument("--max", type=int, default=2500)
    a = ap.parse_args()
    {"birdclef-meta": birdclef_meta, "esc50-meta": esc50_meta, "cct-meta": cct_meta}.get(
        a.cmd, lambda: cct_subset(a.per_class, a.max))()
