"""Local GPU fallback for kaggle/perch_embed: Perch 2.0 (ONNX port) on the laptop GPU.

Same windows (5 s @ 32 kHz, first N windows per clip) and same parquet layout as the Kaggle run,
so scripts/run_pipeline.py works on either.

  .venv-audio\\Scripts\\python.exe scripts/embed_perch_local.py --max-win 6
Outputs: outputs/perch_local/perch_{esc50,train}.parquet
"""
from __future__ import annotations

import argparse
import os
import time
from concurrent.futures import ThreadPoolExecutor
from math import gcd
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parent.parent
SR, WIN = 32_000, 5 * 32_000
ESC_BIO = {"dog", "rooster", "pig", "cow", "frog", "cat", "hen", "insects", "sheep", "crow",
           "crickets", "chirping_birds"}


def session(model_path):
    import onnxruntime as ort
    # Reuse CUDA 12 / cuDNN 9 DLLs shipped with an existing torch install (read-only, no download)
    torch_lib = os.environ.get("TORCH_LIB", r"C:\Users\8adev\.local\share\ad-tools\Lib\site-packages\torch\lib")
    try:
        ort.preload_dlls(directory=torch_lib)
    except Exception as e:
        print("preload_dlls:", e)
    sess = ort.InferenceSession(str(model_path), providers=["CUDAExecutionProvider", "CPUExecutionProvider"])
    print("providers:", sess.get_providers())
    return sess


def load(path):
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    x = x.mean(1)
    if sr != SR:
        g = gcd(sr, SR)
        x = resample_poly(x, SR // g, sr // g).astype(np.float32)
    return x


def windows(x, max_win):
    if len(x) < WIN:
        x = np.pad(x, (0, WIN - len(x)))
    starts = list(range(0, len(x) - WIN + 1, WIN))[:max_win]
    return [(s / SR, x[s:s + WIN]) for s in starts]


def embed_set(sess, name, items, max_win, out_dir, batch=64):
    inp = sess.get_inputs()[0].name
    outs = [o.name for o in sess.get_outputs()]
    rows, buf, meta = [], [], []
    keys = {}
    t0 = time.time()

    def flush():
        if not buf:
            return
        res = dict(zip(outs, sess.run(None, {inp: np.stack(buf).astype(np.float32)})))
        if not keys:
            shp = {k: v.shape for k, v in res.items()}
            keys["emb"] = next(k for k, s in shp.items() if len(s) == 2 and s[-1] == 1536)
            keys["logit"] = max((k for k, s in shp.items() if len(s) == 2 and k != keys["emb"]),
                                key=lambda k: shp[k][-1])
            print("outputs:", shp, "->", keys)
        emb = res[keys["emb"]].astype(np.float16)
        z = res[keys["logit"]].astype(np.float32)
        z -= z.max(1, keepdims=True)
        p = np.exp(z)
        p /= p.sum(1, keepdims=True)
        top = np.argsort(-p, 1)[:, :5]
        for i, (oid, st) in enumerate(meta):
            rows.append({"obs_id": oid, "start_s": st, "emb": emb[i].tolist(),
                         "top5_idx": top[i].tolist(), "top5_p": p[i, top[i]].tolist(), "nonbio_score": 0.0})
        buf.clear()
        meta.clear()

    def prep(item):
        oid, path = item
        try:
            return oid, windows(load(path), max_win)
        except Exception as e:
            print("skip", path, e)
            return oid, []

    with ThreadPoolExecutor(os.cpu_count() or 4) as ex:   # decode on CPU threads, infer on GPU
        for n, (oid, ws) in enumerate(ex.map(prep, items)):
            for st, w in ws:
                buf.append(w)
                meta.append((oid, st))
                if len(buf) == batch:
                    flush()
            if n % 500 == 0:
                print(f"{name}: {n}/{len(items)} files, {len(rows)} windows, {time.time() - t0:.0f}s", flush=True)
    flush()
    df = pd.DataFrame(rows)
    df.to_parquet(out_dir / f"perch_{name}.parquet", index=False)
    print(f"{name}: {len(df)} windows in {time.time() - t0:.0f}s ({len(df) / max(1e-9, time.time() - t0):.0f}/s)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=str(ROOT / "models/perch_onnx/perch_v2.onnx"))
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--out", default=str(ROOT / "outputs/perch_local"))
    ap.add_argument("--max-win", type=int, default=6)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--only", choices=["esc50", "train"])
    a = ap.parse_args()
    data, out = Path(a.data), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sess = session(a.model)

    if a.only in (None, "esc50"):
        e = pd.read_csv(data / "esc50/meta/esc50.csv")
        e = e[~e["category"].isin(ESC_BIO)]
        items = [(f"esc50:{f}", data / "esc50/audio" / f) for f in e["filename"] if (data / "esc50/audio" / f).exists()]
        embed_set(sess, "esc50", items, 1, out, a.batch)
    if a.only in (None, "train"):
        audio = data / "birdclef2024/train_audio"
        # id = <label>/<file> even when clips sit in nested folders (train_audio/x/train_audio/x/...)
        items = sorted((f"birdclef2024:{p.parent.name}/{p.name}", p) for p in audio.rglob("*.ogg"))
        embed_set(sess, "train", items, a.max_win, out, a.batch)


if __name__ == "__main__":
    main()
