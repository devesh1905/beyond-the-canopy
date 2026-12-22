"""Beyond the Canopy: predictions for any folder of recordings, camera-trap photos, or the Ghost Population tables.

  python predict.py --input FOLDER --out predictions.csv

  audio  .wav .ogg .mp3 .flac      Perch 2.0 + our species model (weights/audio_model.npz)
  images .jpg .png .webp .bmp .tif MegaDetector + BioCLIP 2, against the Nilgiris species list
  tables sites.csv etc.            occupancy model; writes its files next to --out

One row per file, always, in a fixed column order. A file that cannot be read gets bucket "error" and a reason, and
never stops the run. bucket is known, uncertain, possibly_new or noise.
Packages: numpy pandas pyarrow soundfile scipy onnxruntime; images also need requirements-images.txt.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import urllib.request
from math import gcd
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
AUDIO, IMAGES = {".wav", ".ogg", ".mp3", ".flac"}, {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
SR, WIN = 32_000, 5 * 32_000
PERCH = ROOT / "models/perch_onnx/perch_v2.onnx"
PERCH_URL = "https://huggingface.co/justinchuby/Perch-onnx/resolve/main/perch_v2.onnx"
COLUMNS = ["file", "modality", "bucket", "species", "common_name", "confidence", "top5", "top5_confidence",
           "prediction_set_90", "all_species", "unlisted_guess", "unfamiliarity", "noise_score", "error"]


def perch_model(path: Path) -> Path:
    if not path.exists():
        print(f"downloading Perch 2.0 (409 MB) to {path}", flush=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        urllib.request.urlretrieve(PERCH_URL, part)
        part.replace(path)
    return path


def windows_of(path, limit_s: float):
    """Every 5 s of a recording as (start second, samples), read in blocks so long files stay light on memory.
    The last window is moved back to end with the file, so a call in the final seconds is not lost."""
    import soundfile as sf
    from scipy.signal import resample_poly
    with sf.SoundFile(path) as fh:
        sr, block, done, tail = fh.samplerate, 8 * 5 * fh.samplerate, 0, np.zeros(0, np.float32)
        g, n_out = gcd(sr, SR), 0
        while done / sr < limit_s:
            x = fh.read(block, dtype="float32", always_2d=True)
            if not len(x):
                break
            mono = x.mean(1)
            if np.abs(mono).max() < 0.1 * np.abs(x).max():  # out-of-phase stereo cancels itself
                mono = x[:, np.abs(x).max(0).argmax()]
            if not np.isfinite(mono).all():
                raise ValueError("invalid samples")
            y = mono if sr == SR else resample_poly(mono, SR // g, sr // g).astype(np.float32)
            t0, full = done / sr, len(y) // WIN
            for k in range(full):
                yield t0 + 5 * k, y[k * WIN:(k + 1) * WIN]
            rest = len(y) - full * WIN
            n_out += full
            if rest >= SR or (rest and not n_out):
                joined = np.concatenate([tail, y])[-WIN:]
                yield max(0.0, t0 + len(y) / SR - 5), np.pad(joined, (0, WIN - len(joined)))
                n_out += 1
            done, tail = done + len(x), y[-WIN:]
        if not n_out:
            raise ValueError("empty audio")


def predict_audio(files, model_path, limit_s) -> tuple[list[dict], list[dict]]:
    from canopy.audio_model import AudioModel
    from embed_perch_local import session
    model = AudioModel.load(ROOT / "weights/audio_model.npz")
    sess = session(perch_model(Path(model_path)))
    inp = sess.get_inputs()[0].name

    def embed(batch):
        res = [v for v in sess.run(None, {inp: np.stack(batch).astype(np.float32)}) if v.ndim == 2]
        return (next(v for v in res if v.shape[1] == 1536).astype(np.float32),
                next(v for v in res if v.shape[1] > 10_000).astype(np.float16))

    rows, events = [], []
    for n, f in enumerate(files, 1):
        try:
            starts, E, batch = [], [], []
            for t, w in windows_of(f, limit_s):
                starts.append(t)
                batch.append(w)
                if len(batch) == 8:
                    E.append(embed(batch))
                    batch = []
            if batch:
                E.append(embed(batch))
            row, ev = model.recording(*(np.concatenate(v) for v in zip(*E)), np.array(starts))
            rows.append(dict(row, file=f, modality="audio"))
            events += [dict(e, file=f) for e in ev]
        except Exception as e:
            rows.append(dict(file=f, modality="audio", bucket="error", error=f"{type(e).__name__}: {e}"))
        if n % 20 == 0 or n == len(files):
            print(f"audio {n}/{len(files)}", flush=True)
    return rows, events


def photo_bucket(p: float, detected: str) -> str:
    """Cut-offs chosen on 273 Indian photos, and on Californian animals and empty frames that are not on our list."""
    if detected != "animal":  # the detector sometimes misses the animal; trust a very clear species match over it
        return "uncertain" if p >= (0.55 if detected == "none" else 0.9) else "noise"
    return "known" if p >= 0.8 else "possibly_new" if p < 0.4 else "uncertain"


def predict_images(folder, files, labels) -> list[dict]:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "img.parquet"
        code = subprocess.run([sys.executable, str(ROOT / "kaggle/image_embed/embed_images.py"), "--images", str(folder),
                               "--labels", str(labels), "--out", str(out), "--robust", "--conf", "0.1"], stderr=subprocess.PIPE, text=True,
                              encoding="utf-8", errors="replace")
        if code.returncode or not out.exists():
            why = (code.stderr or "").strip().splitlines()[-1:] or ["image model failed"]
            print("image model failed:", why[0], file=sys.stderr)
            return [dict(file=f, modality="image", bucket="error", error=why[0]) for f in files]
        d = pd.read_parquet(out)
    d["key"] = [str(Path(p).resolve()) for p in d.path]
    groups, rows = dict(list(d.groupby("key"))), []
    for f in files:
        g = groups.get(str(Path(f).resolve()))
        row = dict(file=f, modality="image")
        if g is None:
            rows.append(dict(row, bucket="error", error="image could not be read"))
            continue
        animals = g[g.det_category == "animal"]
        best = (animals if len(animals) else g).sort_values("det_conf", ascending=False).iloc[0]
        p, names = np.asarray(best.top5_p, float), list(best.top5_label)
        bucket = photo_bucket(p[0], str(best.det_category))
        row.update(noise_score=1 - float(animals.det_conf.max()) if len(animals) else 1.0)
        if bucket != "noise":
            k = int(np.searchsorted(p.cumsum(), 0.9)) + 1
            row.update(bucket=bucket, species=names[0], unfamiliarity=1 - p[0],
                       common_name=list(best.top5_common)[0], confidence=p[0], top5=";".join(names),
                       top5_confidence=";".join(f"{v:.4f}" for v in p), prediction_set_90=";".join(names[:k]))
        else:
            row.update(bucket="noise")
        rows.append(row)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, help="folder (searched recursively) or a single file")
    ap.add_argument("--out", default="predictions.csv")
    ap.add_argument("--perch", default=str(PERCH))
    ap.add_argument("--labels", default=str(ROOT / "weights/image_labels.csv"), help="species list for photos")
    ap.add_argument("--max-minutes", type=float, default=120, help="longest stretch read from one recording")
    a = ap.parse_args()
    src, out = Path(a.input), Path(a.out)
    if not src.exists():
        sys.exit(f"input not found: {src}")
    out.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir() and any(src.rglob("reference_occupancy.csv")):
        folder = next(src.rglob("reference_occupancy.csv")).parent
        sys.exit(subprocess.run([sys.executable, str(ROOT / "scripts/run_ghost.py"), "--data", str(folder.resolve()),
                                 "--out", str((out.parent / "ghost").resolve())]).returncode)
    files = [src] if src.is_file() else sorted(p for p in src.rglob("*") if p.is_file())
    audio = [str(f) for f in files if f.suffix.lower() in AUDIO]
    images = [str(f) for f in files if f.suffix.lower() in IMAGES]
    rows, events = predict_audio(audio, a.perch, 60 * a.max_minutes) if audio else ([], [])
    if images:
        rows += predict_images(src if src.is_dir() else src.parent, images, a.labels)
    d = pd.DataFrame(rows, columns=COLUMNS)
    if src.is_dir():
        d["file"] = [Path(os.path.relpath(f, src)).as_posix() for f in d.file]
    d.round(4).to_csv(out, index=False)
    if audio:
        ev = pd.DataFrame(events, columns=["file", "start_s", "end_s", "species", "common_name", "confidence"])
        if src.is_dir():
            ev["file"] = [Path(os.path.relpath(f, src)).as_posix() for f in ev.file]
        ev.round(4).to_csv(out.with_name(out.stem + "_events.csv"), index=False)
    print(f"{len(d)} rows -> {out}  {d.bucket.value_counts().to_dict()}")


if __name__ == "__main__":
    main()
