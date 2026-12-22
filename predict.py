"""Beyond the Canopy: predictions for any folder of recordings, camera-trap photos, or the Ghost Population tables.

  python predict.py --input FOLDER --out predictions.csv

  audio  .wav .ogg .mp3 .flac      Perch 2.0 + our species model (weights/audio_model.npz)
  images .jpg .jpeg .png           MegaDetector + BioCLIP 2, against the Nilgiris species list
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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
AUDIO, IMAGES = {".wav", ".ogg", ".mp3", ".flac"}, {".jpg", ".jpeg", ".png"}
PERCH = ROOT / "models/perch_onnx/perch_v2.onnx"
PERCH_URL = "https://huggingface.co/justinchuby/Perch-onnx/resolve/main/perch_v2.onnx"
COLUMNS = ["file", "modality", "bucket", "species", "common_name", "confidence", "top5", "top5_confidence",
           "prediction_set_90", "unfamiliarity", "noise_score", "error"]


def perch_model(path: Path) -> Path:
    if not path.exists():
        print(f"downloading Perch 2.0 (409 MB) to {path}", flush=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        urllib.request.urlretrieve(PERCH_URL, part)
        part.replace(path)
    return path


def predict_audio(files, model_path, windows_per_file, batch=32) -> list[dict]:
    from canopy.audio_model import AudioModel
    from embed_perch_local import load, session, windows
    model = AudioModel.load(ROOT / "weights/audio_model.npz")
    sess = session(perch_model(Path(model_path)))
    inp, outs = sess.get_inputs()[0].name, [o.name for o in sess.get_outputs()]

    def read(f):
        try:
            x = load(f)
            if not len(x) or not np.isfinite(x).all():
                raise ValueError("empty or invalid audio")
            return windows(x, windows_per_file), ""
        except Exception as e:
            return [], f"{type(e).__name__}: {e}"

    rows, emb_name = [], None
    with ThreadPoolExecutor(4) as ex:
        for i in range(0, len(files), batch):
            chunk = files[i:i + batch]
            read_out = list(ex.map(read, chunk))
            wins = [w for ws, _ in read_out for _, w in ws]
            owner = np.repeat(np.arange(len(chunk)), [len(ws) for ws, _ in read_out])
            E = []
            for s in range(0, len(wins), 16):
                res = dict(zip(outs, sess.run(None, {inp: np.stack(wins[s:s + 16]).astype(np.float32)})))
                emb_name = emb_name or next(k for k, v in res.items() if v.ndim == 2 and v.shape[1] == 1536)
                E.append(res[emb_name])
            ok = np.unique(owner)
            if len(ok):
                E = np.concatenate(E).astype(np.float32)
                r = model.predict(np.stack([E[owner == j].mean(0) for j in ok]))
            for j, (f, (_, err)) in enumerate(zip(chunk, read_out)):
                row = dict(file=f, modality="audio", bucket="error", error=err)
                if j in ok:
                    n = int(np.searchsorted(ok, j))
                    top = np.argsort(-r["probs"][n])[:5]
                    row.update(bucket=str(r["bucket"][n]), species=r["label"][n], common_name=r["common"][n],
                               confidence=r["confidence"][n], top5=";".join(model.w["classes"][top]),
                               top5_confidence=";".join(f"{v:.4f}" for v in r["probs"][n][top]),
                               prediction_set_90=";".join(r["set"][n]), unfamiliarity=r["unfamiliarity"][n],
                               noise_score=r["noise_score"][n])
                rows.append(row)
            print(f"audio {min(i + batch, len(files))}/{len(files)}", flush=True)
    return rows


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
    ap.add_argument("--windows", type=int, default=6, help="5 s windows used per recording")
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
    rows = predict_audio(audio, a.perch, a.windows) if audio else []
    if images:
        rows += predict_images(src if src.is_dir() else src.parent, images, a.labels)
    d = pd.DataFrame(rows, columns=COLUMNS)
    if src.is_dir():
        d["file"] = [Path(os.path.relpath(f, src)).as_posix() for f in d.file]
    d.round(4).to_csv(out, index=False)
    print(f"{len(d)} rows -> {out}  {d.bucket.value_counts().to_dict()}")


if __name__ == "__main__":
    main()
