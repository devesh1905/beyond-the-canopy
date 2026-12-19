"""Phase 1 / Kaggle GPU: Perch 2.0 embeddings for BirdCLEF 2024 (Western Ghats) + ESC-50 noise.

Outputs (in /kaggle/working):
  perch_<set>.parquet   one row per 5 s window: obs_id, start_s, emb (1536 float16), top5 ids/probs, nonbio_score
  perch_labels.csv      Perch class list (if shipped with the model)
  run_info.json         signature keys, counts, timings
"""
import glob
import json
import os
import time
from math import gcd

import numpy as np
import pandas as pd
import soundfile as sf
import tensorflow as tf
from scipy.signal import resample_poly

SR = 32_000
WIN = 5 * SR
BATCH = 32
MAX_WIN_PER_FILE = int(os.environ.get("MAX_WIN", 6))   # focal clips: first 30 s (CPU budget)
N_SOUNDSCAPES = 300            # unlabelled Western Ghats soundscapes for pseudo-labels / OOD
SOUNDSCAPE_MAX_WIN = 48        # 4 min
OUT = "/kaggle/working"

# ------------------------------------------------------------------ model
pb = glob.glob("/kaggle/input/**/saved_model.pb", recursive=True)
assert pb, "Perch v2 model not attached"
model_dir = os.path.dirname(pb[0])
print("model:", model_dir, "| GPUs:", tf.config.list_physical_devices("GPU"))
model = tf.saved_model.load(model_dir)
sig = model.signatures["serving_default"]
in_name = list(sig.structured_input_signature[1].keys())[0]
out_spec = sig.structured_outputs
print("input:", in_name, "| outputs:", {k: v.shape for k, v in out_spec.items()})

probe = sig(**{in_name: tf.zeros([1, WIN], tf.float32)})
shapes = {k: tuple(v.shape) for k, v in probe.items()}
EMB_KEY = next(k for k, s in shapes.items() if len(s) == 2 and s[-1] == 1536)
LOGIT_KEY = max((k for k, s in shapes.items() if len(s) == 2 and k != EMB_KEY), key=lambda k: shapes[k][-1])
print("embedding key:", EMB_KEY, "| logits key:", LOGIT_KEY, shapes[LOGIT_KEY])

labels = None
for cand in glob.glob(os.path.join(model_dir, "**", "*.csv"), recursive=True):
    df = pd.read_csv(cand)
    if len(df) == shapes[LOGIT_KEY][-1]:
        labels = df
        labels.to_csv(f"{OUT}/perch_labels.csv", index=False)
        print("labels file:", cand)
        break
# Non-biological classes (Perch 2.0 includes FSD50K sound events) -> used as noise score
NONBIO = np.zeros(shapes[LOGIT_KEY][-1], bool)
if labels is not None:
    txt = labels.astype(str).agg(" ".join, axis=1).str.lower()
    NONBIO = ~txt.str.contains(r"\b[a-z]+ [a-z]+\b", regex=True).values  # binomials = species
    NONBIO &= ~txt.str.contains("aves|amphibia|insecta|mammalia").values
print("non-biological classes:", int(NONBIO.sum()))


# ------------------------------------------------------------------ audio
def load(path):
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    x = x.mean(1)
    if sr != SR:
        g = gcd(sr, SR)
        x = resample_poly(x, SR // g, sr // g).astype(np.float32)
    return x


def windows(x, max_win, hop=WIN):
    if len(x) < WIN:
        x = np.pad(x, (0, WIN - len(x)))
    starts = list(range(0, len(x) - WIN + 1, hop))[:max_win]
    return [(s / SR, x[s:s + WIN]) for s in starts]


def embed_set(name, items, max_win):
    """items: list of (obs_id, path)."""
    rows, buf, meta = [], [], []
    t0 = time.time()

    def flush():
        if not buf:
            return
        out = sig(**{in_name: tf.constant(np.stack(buf))})
        emb = out[EMB_KEY].numpy().astype(np.float16)
        logits = out[LOGIT_KEY].numpy()
        p = tf.nn.softmax(logits).numpy()
        top = np.argsort(-p, 1)[:, :5]
        nonbio = p[:, NONBIO].sum(1) if NONBIO.any() else np.zeros(len(p))
        for i, (oid, st) in enumerate(meta):
            rows.append({"obs_id": oid, "start_s": st, "emb": emb[i],
                         "top5_idx": top[i].astype(np.int32), "top5_p": p[i, top[i]].astype(np.float16),
                         "nonbio_score": np.float16(nonbio[i])})
        buf.clear(); meta.clear()

    for n, (oid, path) in enumerate(items):
        try:
            for st, w in windows(load(path), max_win):
                buf.append(w); meta.append((oid, st))
                if len(buf) == BATCH:
                    flush()
        except Exception as e:  # corrupt file -> skip, keep going
            print("skip", path, e)
        if n % 2000 == 0:
            print(f"{name}: {n}/{len(items)} files, {len(rows)} windows, {time.time()-t0:.0f}s", flush=True)
    flush()
    df = pd.DataFrame(rows)
    df["emb"] = df["emb"].map(lambda a: a.tolist())
    df["top5_idx"] = df["top5_idx"].map(lambda a: a.tolist())
    df["top5_p"] = df["top5_p"].map(lambda a: a.astype(np.float32).tolist())
    df.to_parquet(f"{OUT}/perch_{name}.parquet", index=False)
    print(f"{name}: done {len(df)} windows in {time.time()-t0:.0f}s")
    return len(df), time.time() - t0


# ------------------------------------------------------------------ data
bc = glob.glob("/kaggle/input/**/birdclef-2024*/train_metadata.csv", recursive=True) or \
     glob.glob("/kaggle/input/**/train_metadata.csv", recursive=True)
root = os.path.dirname(bc[0])
meta = pd.read_csv(bc[0])
train_items = [(f"birdclef2024:{f}", f"{root}/train_audio/{f}") for f in meta["filename"]]
sc_files = sorted(glob.glob(f"{root}/unlabeled_soundscapes/*.ogg"))
rng = np.random.default_rng(0)
sc_pick = sorted(rng.choice(sc_files, min(N_SOUNDSCAPES, len(sc_files)), replace=False)) if sc_files else []
sc_items = [(f"birdclef2024:soundscape/{os.path.basename(p)}", p) for p in sc_pick]

esc_csv = glob.glob("/kaggle/input/**/esc50.csv", recursive=True)
esc_items = []
if esc_csv:
    e = pd.read_csv(esc_csv[0])
    bio = {"dog", "rooster", "pig", "cow", "frog", "cat", "hen", "insects", "sheep", "crow",
           "crickets", "chirping_birds"}
    e = e[~e["category"].isin(bio)]
    audio_dir = os.path.join(os.path.dirname(os.path.dirname(esc_csv[0])), "audio")
    esc_items = [(f"esc50:{f}", os.path.join(audio_dir, f)) for f in e["filename"]]

info = {"emb_key": EMB_KEY, "logit_key": LOGIT_KEY, "shapes": {k: list(v) for k, v in shapes.items()},
        "n_nonbio_classes": int(NONBIO.sum())}
info["esc50"] = embed_set("esc50", esc_items, 1) if esc_items else None
info["soundscape"] = embed_set("soundscape", sc_items, SOUNDSCAPE_MAX_WIN) if sc_items else None
info["train"] = embed_set("train", train_items, MAX_WIN_PER_FILE)
json.dump(info, open(f"{OUT}/run_info.json", "w"), indent=1, default=str)
print(json.dumps(info, indent=1, default=str))
