"""Extract BirdNET v2.4 (fp16 LiteRT) embeddings, top-5 predictions, and nonbio_score.

Reads audio READ-ONLY from:
    D:\Downloads\Ooty hacks\data\birdclef2024\train_audio\**\*.ogg
    D:\Downloads\Ooty hacks\data\esc50\audio\*.wav (skipped if missing)

Writes:
    outputs/birdnet/birdnet_train.parquet
    outputs/birdnet/birdnet_esc50.parquet
    outputs/birdnet/embed_summary.json

Schema of both parquet files:
    obs_id       : str
    start_s      : float32
    emb          : list<float16> (1024-d)
    top5_labels  : list<str>
    top5_p       : list<float32>
    nonbio_score : float32
"""

from __future__ import annotations

import concurrent.futures as cf
import json
import math
import time
from pathlib import Path

import birdnet
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import soundfile as sf
from ai_edge_litert.interpreter import Interpreter
from scipy.signal import resample_poly

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "outputs" / "birdnet"
TRAIN_PARQUET = OUT_DIR / "birdnet_train.parquet"
ESC50_PARQUET = OUT_DIR / "birdnet_esc50.parquet"
SUMMARY_JSON = OUT_DIR / "embed_summary.json"

BIRDCLEF_AUDIO_DIR = Path(r"D:\Downloads\Ooty hacks\data\birdclef2024\train_audio")
EBIRD_TAXONOMY_CSV = Path(r"D:\Downloads\Ooty hacks\data\birdclef2024\eBird_Taxonomy_v2021.csv")
ESC50_AUDIO_DIR = Path(r"D:\Downloads\Ooty hacks\data\esc50\audio")
ESC50_META_CSV = Path(r"D:\Downloads\Ooty hacks\data\esc50\meta\esc50.csv")

ESC50_SKIP_CATEGORIES = {
    "dog",
    "rooster",
    "pig",
    "cow",
    "frog",
    "cat",
    "hen",
    "insects",
    "sheep",
    "crow",
    "crickets",
    "chirping_birds",
}

NONBIO_LABELS = [
    "Dog_Dog",
    "Engine_Engine",
    "Environmental_Environmental",
    "Fireworks_Fireworks",
    "Gun_Gun",
    "Human non-vocal_Human non-vocal",
    "Human vocal_Human vocal",
    "Human whistle_Human whistle",
    "Noise_Noise",
    "Power tools_Power tools",
    "Siren_Siren",
]

SAMPLE_RATE = 48_000
WINDOW_S = 3.0
WINDOW_SAMPLES = int(SAMPLE_RATE * WINDOW_S)  # 144_000
MAX_DURATION_S = 30.0
MAX_SAMPLES = int(SAMPLE_RATE * MAX_DURATION_S)
BATCH_SIZE = 16
EMB_TENSOR_IDX = 545
LOGIT_TENSOR_IDX = 546

PARQUET_SCHEMA = pa.schema(
    [
        ("obs_id", pa.string()),
        ("start_s", pa.float32()),
        ("emb", pa.list_(pa.float16())),
        ("top5_labels", pa.list_(pa.string())),
        ("top5_p", pa.list_(pa.float32())),
        ("nonbio_score", pa.float32()),
    ]
)


def _decode_windows(item: tuple[str, Path]) -> tuple[str, list[float], np.ndarray] | None:
    """Decode one audio file into non-overlapping 3s 48kHz windows (first 30s)."""
    obs_id, path = item
    try:
        y, sr = sf.read(str(path), dtype="float32", always_2d=False)
        if y.size == 0:
            return None
        if y.ndim > 1:
            y = y.mean(axis=1)
        # Trim before resampling for speed
        max_in = int(math.ceil(MAX_DURATION_S * sr))
        if len(y) > max_in:
            y = y[:max_in]
        if sr != SAMPLE_RATE:
            g = math.gcd(SAMPLE_RATE, sr)
            y = resample_poly(y, SAMPLE_RATE // g, sr // g).astype(np.float32)
        if len(y) > MAX_SAMPLES:
            y = y[:MAX_SAMPLES]
        n_win = max(1, int(math.ceil(len(y) / WINDOW_SAMPLES)))
        n_win = min(n_win, 10)
        buf = np.zeros((n_win, WINDOW_SAMPLES), dtype=np.float32)
        for i in range(n_win):
            seg = y[i * WINDOW_SAMPLES : (i + 1) * WINDOW_SAMPLES]
            buf[i, : len(seg)] = seg
        starts = [float(i * WINDOW_S) for i in range(n_win)]
        return obs_id, starts, buf
    except Exception:
        return None


def _roc_auc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    """Exact ROC-AUC using Mann-Whitney U statistic with average tie ranks."""
    y_true = np.asarray(y_true, dtype=np.int32)
    y_score = np.asarray(y_score, dtype=np.float64)
    n_pos = int((y_true == 1).sum())
    n_neg = int((y_true == 0).sum())
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    order = np.argsort(y_score, kind="mergesort")
    sorted_s = y_score[order]
    ranks = np.empty(len(y_score), dtype=np.float64)
    i = 0
    while i < len(sorted_s):
        j = i
        while j + 1 < len(sorted_s) and sorted_s[j + 1] == sorted_s[i]:
            j += 1
        avg_rank = 0.5 * (i + j) + 1.0  # 1-based average rank
        ranks[order[i : j + 1]] = avg_rank
        i = j + 1
    rank_sum_pos = ranks[y_true == 1].sum()
    return float((rank_sum_pos - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def _process_dataset(
    name: str,
    items: list[tuple[str, Path]],
    out_parquet: Path,
    interp: Interpreter,
    input_idx: int,
    labels: list[str],
    nonbio_idx: np.ndarray,
    batch_size: int = BATCH_SIZE,
) -> dict:
    t0 = time.perf_counter()
    print(f"\n[{name}] Processing {len(items):,} clips -> {out_parquet}", flush=True)

    obs_ids_all: list[str] = []
    starts_all: list[float] = []
    embs_all: list[np.ndarray] = []
    top5_labels_all: list[list[str]] = []
    top5_p_all: list[list[float]] = []
    nonbio_all: list[float] = []

    pending_obs: list[str] = []
    pending_starts: list[float] = []
    pending_wins: list[np.ndarray] = []
    n_ok_clips = 0
    n_fail_clips = 0
    n_win_done = 0
    cur_batch_n = -1

    def flush(n_take: int) -> None:
        nonlocal cur_batch_n, n_win_done
        if n_take == 0:
            return
        x = np.stack(pending_wins[:n_take], axis=0).astype(np.float32, copy=False)
        del pending_wins[:n_take]
        take_obs = pending_obs[:n_take]
        del pending_obs[:n_take]
        take_starts = pending_starts[:n_take]
        del pending_starts[:n_take]

        # Pad to fixed batch_size for steady XNNPACK reuse when smaller tail occurs
        if n_take != cur_batch_n:
            interp.resize_tensor_input(input_idx, [n_take, WINDOW_SAMPLES])
            interp.allocate_tensors()
            cur_batch_n = n_take

        interp.set_tensor(input_idx, x)
        interp.invoke()
        logits = interp.get_tensor(LOGIT_TENSOR_IDX)
        emb = interp.get_tensor(EMB_TENSOR_IDX).astype(np.float16, copy=True)

        probs = 1.0 / (1.0 + np.exp(-np.clip(logits, -30.0, 30.0)))
        nb = probs[:, nonbio_idx].sum(axis=1).astype(np.float32)

        # Partial sort for top-5
        top5_part = np.argpartition(probs, -5, axis=1)[:, -5:]
        for i in range(n_take):
            idx5 = top5_part[i]
            idx5 = idx5[np.argsort(probs[i, idx5])[::-1]]
            obs_ids_all.append(take_obs[i])
            starts_all.append(take_starts[i])
            embs_all.append(emb[i])
            top5_labels_all.append([labels[j] for j in idx5])
            top5_p_all.append([float(probs[i, j]) for j in idx5])
            nonbio_all.append(float(nb[i]))

        n_win_done += n_take

    # Decode in chunks with a thread pool so I/O overlaps cleanly
    decode_chunk = 256
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for c_start in range(0, len(items), decode_chunk):
            sub_items = items[c_start : c_start + decode_chunk]
            decoded = list(ex.map(_decode_windows, sub_items))
            for res in decoded:
                if res is None:
                    n_fail_clips += 1
                    continue
                oid, starts, buf = res
                n_ok_clips += 1
                for wi in range(len(starts)):
                    pending_obs.append(oid)
                    pending_starts.append(starts[wi])
                    pending_wins.append(buf[wi])
                    if len(pending_wins) >= batch_size:
                        flush(batch_size)

            elapsed = time.perf_counter() - t0
            print(
                f"  [{name}] clips {min(c_start + decode_chunk, len(items)):,}/{len(items):,} "
                f"| wins={n_win_done:,} | fail={n_fail_clips} | {elapsed:.1f}s "
                f"({n_win_done / max(elapsed, 1e-6):.1f} win/s)",
                flush=True,
            )

    # Flush tail
    while pending_wins:
        flush(min(batch_size, len(pending_wins)))

    dt = time.perf_counter() - t0
    out_parquet.parent.mkdir(parents=True, exist_ok=True)
    if emb_dim := (len(embs_all[0]) if embs_all else 1024):
        emb_flat = np.concatenate(embs_all, axis=0) if embs_all else np.empty(0, dtype=np.float16)
        offsets = np.arange(0, (len(embs_all) + 1) * emb_dim, emb_dim, dtype=np.int32)
        emb_arr = pa.ListArray.from_arrays(
            pa.array(offsets, type=pa.int32()),
            pa.array(emb_flat, type=pa.float16()),
        )
    table = pa.table(
        {
            "obs_id": pa.array(obs_ids_all, type=pa.string()),
            "start_s": pa.array(starts_all, type=pa.float32()),
            "emb": emb_arr,
            "top5_labels": pa.array(top5_labels_all, type=pa.list_(pa.string())),
            "top5_p": pa.array(top5_p_all, type=pa.list_(pa.float32())),
            "nonbio_score": pa.array(nonbio_all, type=pa.float32()),
        },
        schema=PARQUET_SCHEMA,
    )
    pq.write_table(table, str(out_parquet), compression="zstd")
    size_mb = out_parquet.stat().st_size / (1024 * 1024)
    print(
        f"[{name}] DONE in {dt:.1f}s | ok_clips={n_ok_clips:,} fail={n_fail_clips} "
        f"| windows={len(obs_ids_all):,} ({n_ok_clips / dt:.2f} clips/s, {len(obs_ids_all) / dt:.2f} win/s) "
        f"| size={size_mb:.2f} MB",
        flush=True,
    )
    return {
        "name": name,
        "clips_ok": n_ok_clips,
        "clips_failed": n_fail_clips,
        "windows": len(obs_ids_all),
        "seconds": round(dt, 2),
        "clips_per_s": round(n_ok_clips / max(dt, 1e-6), 3),
        "windows_per_s": round(len(obs_ids_all) / max(dt, 1e-6), 3),
        "parquet_mb": round(size_mb, 2),
    }


def _sci_of(label: str) -> str:
    return label.split("_", 1)[0].strip() if "_" in label else label.strip()


def _run_sanity_checks(labels: list[str]) -> dict:
    checks: dict = {}
    label_sci_vocab = {_sci_of(l) for l in labels}

    if not TRAIN_PARQUET.exists():
        return checks

    df_tr = pd.read_parquet(TRAIN_PARQUET)
    tax = pd.read_csv(EBIRD_TAXONOMY_CSV, usecols=["SPECIES_CODE", "SCI_NAME", "PRIMARY_COM_NAME"])
    code_to_sci = dict(zip(tax["SPECIES_CODE"].astype(str), tax["SCI_NAME"].astype(str)))

    df_tr["species_code"] = df_tr["obs_id"].str.extract(r"^birdclef2024:([^/]+)/")[0]
    df_tr["true_sci"] = df_tr["species_code"].map(code_to_sci)
    df_tr["top1_sci"] = df_tr["top5_labels"].apply(lambda xs: _sci_of(xs[0]) if len(xs) else "")
    df_tr["top1_p"] = df_tr["top5_p"].apply(lambda ps: float(ps[0]) if len(ps) else 0.0)
    df_tr["top5_hit"] = [
        t in {_sci_of(x) for x in xs} for t, xs in zip(df_tr["true_sci"], df_tr["top5_labels"])
    ]

    valid = df_tr[df_tr["true_sci"].notna()].copy()
    win_top1 = float((valid["top1_sci"] == valid["true_sci"]).mean())
    win_top5 = float(valid["top5_hit"].mean())

    # Clip-level: pick the window with the highest top-1 probability
    best_idx = valid.groupby("obs_id")["top1_p"].idxmax()
    clips = valid.loc[best_idx]
    clip_top1 = float((clips["top1_sci"] == clips["true_sci"]).mean())

    # BirdCLEF species vocab coverage
    present_species = set(valid["true_sci"].unique())
    in_vocab = present_species & label_sci_vocab
    in_vocab_valid = valid[valid["true_sci"].isin(in_vocab)]
    clip_in_vocab = clips[clips["true_sci"].isin(in_vocab)]
    clip_top1_invocab = float((clip_in_vocab["top1_sci"] == clip_in_vocab["true_sci"]).mean()) if len(clip_in_vocab) else float("nan")

    print("\n=== BirdCLEF Sanity Check ===")
    print(f"Present BirdCLEF species: {len(present_species)} | in BirdNET v2.4 vocab: {len(in_vocab)} ({len(in_vocab)/len(present_species):.1%})")
    print(f"Window-level top-1 acc (all): {win_top1:.3%} | top-5 acc: {win_top5:.3%}")
    print(f"Clip-level top-1 acc (best window, all): {clip_top1:.3%}")
    print(f"Clip-level top-1 acc (in-vocab only):    {clip_top1_invocab:.3%}")
    missing_sp = sorted(present_species - label_sci_vocab)
    if missing_sp:
        print(f"BirdCLEF species absent from v2.4 vocab ({len(missing_sp)}): {missing_sp[:15]}")

    checks.update(
        {
            "birdclef_species_present": int(len(present_species)),
            "birdclef_species_in_v24_vocab": int(len(in_vocab)),
            "birdclef_species_missing_vocab": missing_sp,
            "window_top1_acc": round(win_top1, 4),
            "window_top5_acc": round(win_top5, 4),
            "clip_top1_acc": round(clip_top1, 4),
            "clip_top1_acc_in_vocab": round(clip_top1_invocab, 4),
            "birdclef_win_nonbio_mean": round(float(df_tr["nonbio_score"].mean()), 5),
        }
    )

    if ESC50_PARQUET.exists():
        df_esc = pd.read_parquet(ESC50_PARQUET)
        # Window-level AUROC
        y_w = np.concatenate([np.zeros(len(df_tr), dtype=np.int32), np.ones(len(df_esc), dtype=np.int32)])
        s_w = np.concatenate([df_tr["nonbio_score"].to_numpy(), df_esc["nonbio_score"].to_numpy()])
        auc_w = _roc_auc(y_w, s_w)

        # Clip-level mean and max AUROC
        tr_mean = df_tr.groupby("obs_id")["nonbio_score"].mean().to_numpy()
        esc_mean = df_esc.groupby("obs_id")["nonbio_score"].mean().to_numpy()
        auc_mean = _roc_auc(np.concatenate([np.zeros(len(tr_mean)), np.ones(len(esc_mean))]), np.concatenate([tr_mean, esc_mean]))

        tr_max = df_tr.groupby("obs_id")["nonbio_score"].max().to_numpy()
        esc_max = df_esc.groupby("obs_id")["nonbio_score"].max().to_numpy()
        auc_max = _roc_auc(np.concatenate([np.zeros(len(tr_max)), np.ones(len(esc_max))]), np.concatenate([tr_max, esc_max]))

        print("\n=== Noise AUROC (ESC-50 non-animal vs BirdCLEF) ===")
        print(f"BirdCLEF window nonbio_score mean: {df_tr['nonbio_score'].mean():.4f}")
        print(f"ESC-50   window nonbio_score mean: {df_esc['nonbio_score'].mean():.4f}")
        print(f"AUROC (window-level):     {auc_w:.4f}")
        print(f"AUROC (clip-level mean):  {auc_mean:.4f}")
        print(f"AUROC (clip-level max):   {auc_max:.4f}")

        checks.update(
            {
                "esc50_win_nonbio_mean": round(float(df_esc["nonbio_score"].mean()), 5),
                "noise_auroc_window": round(auc_w, 4),
                "noise_auroc_clip_mean": round(auc_mean, 4),
                "noise_auroc_clip_max": round(auc_max, 4),
            }
        )

    return checks


def main() -> None:
    t_total = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Loading BirdNET v2.4 (fp16 LiteRT)...")
    ac = birdnet.load("acoustic", "2.4", "tf", precision="fp16", library="litert")
    labels = list(ac.species_list)
    nonbio_idx = np.array([labels.index(lbl) for lbl in NONBIO_LABELS], dtype=np.int32)
    print(f"Model: v2.4 fp16 LiteRT | classes={len(labels)} | emb_dim={ac.get_embeddings_dim()} | nonbio_classes={len(nonbio_idx)}")

    interp = Interpreter(
        model_path=str(ac.model_path),
        num_threads=8,
        experimental_preserve_all_tensors=True,
    )
    in_d = interp.get_input_details()
    input_idx = in_d[0]["index"]

    stats: dict = {
        "model": "BirdNET v2.4 (tf, fp16, library=litert)",
        "n_classes": len(labels),
        "emb_dim": int(ac.get_embeddings_dim()),
        "nonbio_labels": NONBIO_LABELS,
        "batch_size": BATCH_SIZE,
        "datasets": {},
    }

    # 1. BirdCLEF 2024 .ogg clips
    if BIRDCLEF_AUDIO_DIR.exists():
        oggs = sorted(BIRDCLEF_AUDIO_DIR.rglob("*.ogg"))
        bc_items = [(f"birdclef2024:{p.parent.name}/{p.name}", p) for p in oggs]
        stats["datasets"]["birdclef2024"] = _process_dataset(
            "birdclef2024", bc_items, TRAIN_PARQUET, interp, input_idx, labels, nonbio_idx
        )
    else:
        print(f"Skipping BirdCLEF 2024 (missing: {BIRDCLEF_AUDIO_DIR})")

    # 2. ESC-50 non-animal .wav clips
    if ESC50_AUDIO_DIR.exists() and ESC50_META_CSV.exists():
        meta = pd.read_csv(ESC50_META_CSV)
        keep = meta[~meta["category"].isin(ESC50_SKIP_CATEGORIES)]
        esc_items = []
        for fn in keep["filename"].astype(str).tolist():
            fp = ESC50_AUDIO_DIR / fn
            if fp.exists():
                esc_items.append((f"esc50:{fn}", fp))
        stats["datasets"]["esc50"] = _process_dataset(
            "esc50", esc_items, ESC50_PARQUET, interp, input_idx, labels, nonbio_idx
        )
    else:
        print(f"Skipping ESC-50 (missing: {ESC50_AUDIO_DIR})")

    stats["sanity_checks"] = _run_sanity_checks(labels)
    stats["total_seconds"] = round(time.perf_counter() - t_total, 2)
    SUMMARY_JSON.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"\nSaved summary -> {SUMMARY_JSON} | total wall time: {stats['total_seconds']:.1f}s")


if __name__ == "__main__":
    main()
