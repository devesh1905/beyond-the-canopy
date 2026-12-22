"""Real forest sound for training and testing the sound model, from an open, expert-annotated Western Ghats collection.

  python scripts/forest_data.py --n 120        (needs onnxruntime, soundfile and scikit-learn)

Source: "A collection of fully-annotated soundscape recordings from the Western Ghats in India", Zenodo 16881041,
CC BY 4.0. The archive is 9.5 GB, so only a random sample of recordings is pulled out of it. Everything goes to
~/.cache/canopy/wghats (or $CANOPY_FOREST): audio/, emb/ (Perch embeddings per 5 s), lab/ (Perch's own label scores),
and clean/ (the same Perch outputs for the clean clips and noise clips under data/). Safe to stop and restart.
"""
from __future__ import annotations

import argparse
import os
import pickle
import random
import struct
import sys
import time
import urllib.request
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from build_predictor import FOREST  # noqa: E402

ZENODO = "https://zenodo.org/api/records/16881041/files/{}/content"
LABELS = "https://huggingface.co/cgeorgiaw/Perch/resolve/main/assets/labels.csv"


def fetch(url, start=None, end=None):
    req = urllib.request.Request(url, headers={} if start is None else {"Range": f"bytes={start}-{end}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        if start is not None and r.status != 206:
            raise OSError("server ignored the byte range")
        return r.read()


class Remote:
    """Just enough of a file object for zipfile to read the archive's index without downloading the archive."""

    def __init__(self, url):
        req = urllib.request.Request(url, headers={"Range": "bytes=0-0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            self.size = int(r.headers["Content-Range"].split("/")[1])
        self.url, self.at = url, 0

    def seekable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, o, whence=0):
        self.at = [0, self.at, self.size][whence] + o
        return self.at

    def read(self, n=-1):
        n = self.size - self.at if n < 0 else min(n, self.size - self.at)
        if n <= 0:
            return b""
        b = fetch(self.url, self.at, self.at + n - 1)
        self.at += len(b)
        return b


def download(n):
    (FOREST / "audio").mkdir(parents=True, exist_ok=True)
    for name in ("annotation.csv", "species.csv"):
        if not (FOREST / name).exists():
            (FOREST / name).write_bytes(fetch(ZENODO.format(name)))
    if not (FOREST / "perch_labels.csv").exists():
        (FOREST / "perch_labels.csv").write_bytes(fetch(LABELS))
    url, index = ZENODO.format("soundscape_data.zip"), FOREST / "index.pkl"
    if not index.exists():
        index.write_bytes(pickle.dumps([i for i in zipfile.ZipFile(Remote(url)).infolist() if not i.is_dir()]))
    items = sorted(pickle.loads(index.read_bytes()), key=lambda i: i.filename)
    random.Random(0).shuffle(items)

    def get(i):
        p = FOREST / "audio" / os.path.basename(i.filename)
        for k in range(6):
            if p.exists():
                return
            try:
                b = fetch(url, i.header_offset, i.header_offset + i.compress_size + 1000)
                a, e = struct.unpack("<HH", b[26:30])
                d = b[30 + a + e:30 + a + e + i.compress_size]
                d = zlib.decompress(d, -15) if i.compress_type else d
                if zlib.crc32(d) != i.CRC:
                    raise OSError("checksum mismatch")
                p.with_suffix(".tmp").write_bytes(d)
                p.with_suffix(".tmp").replace(p)
            except OSError as x:
                print(f"{p.name}: {x}, retrying", flush=True)
                time.sleep(5 * (k + 1))

    with ThreadPoolExecutor(3) as ex:
        list(ex.map(get, items[:n]))


def perch(model):
    from embed_perch_local import session
    s = session(model)
    name = s.get_inputs()[0].name

    def run(windows):
        r = [v for v in s.run(None, {name: np.stack(windows).astype(np.float32)}) if v.ndim == 2]
        return (next(v for v in r if v.shape[1] == 1536).astype(np.float32),
                next(v for v in r if v.shape[1] > 10_000).astype(np.float16))
    return run


def all_windows(run, windows, batch=8):
    E, Z = zip(*(run(windows[i:i + batch]) for i in range(0, len(windows), batch)))
    return np.concatenate(E), np.concatenate(Z)


def score_forest(run):
    import soundfile as sf
    for d in ("emb", "lab"):
        (FOREST / d).mkdir(exist_ok=True)
    for f in sorted((FOREST / "audio").glob("*.flac")):
        e, z = (FOREST / d / f"{f.name}.npy" for d in ("emb", "lab"))
        if e.exists() and z.exists():
            continue
        x = sf.read(f, dtype="float32", always_2d=True)[0].mean(1)  # the collection is already 32 kHz
        n = len(x) // 160_000
        E, Z = all_windows(run, list(x[:n * 160_000].reshape(n, -1)))
        np.save(e, E), np.save(z, Z)


def score_clean(run):
    """Clean clips are cut exactly as predict.py cuts them, first 30 s."""
    from predict import windows_of
    (FOREST / "clean").mkdir(exist_ok=True)
    done = set()
    for q in (FOREST / "clean").glob("*.npz"):
        done |= set(np.load(q)["ids"].astype(str))
    cat = pd.read_parquet(ROOT / "data/catalog.parquet").drop_duplicates("obs_id")
    cat = cat[cat.source.isin(["birdclef2024", "esc50"]) & ~cat.obs_id.isin(done)]
    todo = [(o, ROOT / "data" / s / p) for o, s, p in zip(cat.obs_id, cat.source, cat.path)]
    todo = [(o, p) for o, p in todo if p.exists()]
    for part in range(0, len(todo), 100):
        ids, W = [], []
        for o, p in todo[part:part + 100]:
            try:
                w = [w for _, w in windows_of(p, 30)][:6]
            except Exception as x:
                print(p, x)
                continue
            ids += [o] * len(w)
            W += w
        E, Z = all_windows(run, W)
        np.savez(FOREST / "clean" / f"{time.time_ns()}.npz", ids=np.array(ids, dtype=str), E=E, Z=Z)
        print(f"clean clips {min(part + 100, len(todo))}/{len(todo)}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=120, help="forest recordings to use")
    ap.add_argument("--perch", default=str(ROOT / "models/perch_onnx/perch_v2.onnx"))
    a = ap.parse_args()
    download(a.n)
    run = perch(a.perch)
    score_forest(run)
    score_clean(run)


if __name__ == "__main__":
    main()
