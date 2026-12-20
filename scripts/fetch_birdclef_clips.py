"""Download the BirdCLEF 2024 clip subset (data/birdclef2024/subset_files.txt) one file at a time, politely.

  uv run python scripts/fetch_birdclef_clips.py [--workers 2] [--pause 0.5]

* Round-robin over species, so a partial download still covers every species evenly.
* Resumable: files already on disk (flat or nested layout) are skipped.
* Backs off on HTTP 429 / network errors (30 s doubling to 10 min) instead of hammering Kaggle.
* Writes data/birdclef2024/train_audio/<label>/<file>.ogg and logs progress every 25 files.
"""
from __future__ import annotations

import argparse
import os
import random
import shutil
import sys
import tempfile
import threading
import time
import zipfile
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIO = ROOT / "data/birdclef2024/train_audio"
LIST = ROOT / "data/birdclef2024/subset_files.txt"


def have() -> set[str]:
    return {f"{p.parent.name}/{p.name}" for p in AUDIO.rglob("*.ogg") if p.stat().st_size > 1000}


def order(files: list[str]) -> list[str]:
    by = defaultdict(deque)
    for f in files:
        by[f.split("/")[0]].append(f)
    out = []
    while by:
        for k in list(by):
            out.append(by[k].popleft())
            if not by[k]:
                del by[k]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--pause", type=float, default=0.5)
    ap.add_argument("--list", type=Path, default=LIST, help="file of <species>/<file>.ogg lines to fetch")
    a = ap.parse_args()
    import subprocess

    done = have()
    todo = [f for f in order([l.strip() for l in a.list.read_text().splitlines() if l.strip()]) if f not in done]
    print(f"{len(done)} on disk, {len(todo)} to fetch", flush=True)
    lock = threading.Lock()
    state = {"ok": 0, "fail": 0, "backoff": 0.0, "bytes": 0, "t0": time.time()}

    def fetch(f: str):
        for attempt in range(8):
            with lock:
                wait = state["backoff"]
            if wait:
                time.sleep(wait)
            tmp = Path(tempfile.mkdtemp(prefix="bc_"))
            try:
                r = subprocess.run(["kaggle", "competitions", "download", "birdclef-2024", "-f", f"train_audio/{f}",
                                    "-p", str(tmp), "-q"], capture_output=True, text=True, timeout=300)
                if r.returncode != 0 or not any(tmp.iterdir()):
                    raise RuntimeError((r.stderr or r.stdout or "no file")[-200:])
                got = next((q for q in tmp.rglob("*") if q.is_file()), None)
                if got is None:
                    raise RuntimeError("no file downloaded")
                if got.suffix == ".zip":
                    with zipfile.ZipFile(got) as z:
                        z.extractall(tmp)
                    got.unlink()
                    got = next(p for p in tmp.rglob("*.ogg"))
                dst = AUDIO / f
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(got), dst)
                with lock:
                    state["ok"] += 1
                    state["bytes"] += dst.stat().st_size
                    state["backoff"] = max(0.0, state["backoff"] / 2 - 1)
                    n = state["ok"]
                if n % 25 == 0:
                    el = time.time() - state["t0"]
                    print(f"{time.strftime('%H:%M')} {n}/{len(todo)} ok, {state['fail']} failed, "
                          f"{state['bytes'] / 1e6:.0f} MB, {state['bytes'] / el / 1e3:.0f} KB/s, "
                          f"eta {(len(todo) - n) * el / n / 60:.0f} min", flush=True)
                time.sleep(a.pause + random.random() * a.pause)
                return
            except Exception as e:
                msg = str(e)
                with lock:
                    state["backoff"] = min(600.0, max(30.0, state["backoff"] * 2))
                    b = state["backoff"]
                print(f"  retry {f} ({'429' if '429' in msg else type(e).__name__}) backoff {b:.0f}s", flush=True)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        with lock:
            state["fail"] += 1

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(fetch, todo))
    print(f"done: {state['ok']} ok, {state['fail']} failed, {len(have())} clips on disk", flush=True)


if __name__ == "__main__":
    sys.exit(main())
