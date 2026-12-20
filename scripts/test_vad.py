"""Test the human-speech filter (Silero-VAD) that routes talking near a recorder to `noise`.

  .venv-img/Scripts/python.exe scripts/test_vad.py --speech <dir of speech wavs>  -> outputs/vad_report.json

Sets (5 s windows, flagged when speech fraction >= --flag):
  speech             people talking (expect flagged)
  speech_over_birds  talking mixed at 0 dB over bird recordings (expect flagged)
  birds              BirdCLEF bird recordings (expect NOT flagged)
  esc50_nature       rain, wind, insects, frogs, chirping birds (expect NOT flagged)
  esc50_human        laughing, coughing, sneezing, crying baby (non-speech human sounds; reported only)
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf
from scipy.signal import resample_poly

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from canopy.config import DATA, OUT  # noqa: E402
from canopy.temporal import speech_fraction  # noqa: E402

SR = 16000
WIN = 5 * SR


def load(p, seconds=None, offset=0):
    x, sr = sf.read(str(p), dtype="float32", always_2d=True)
    x = x.mean(1)
    if sr != SR:
        x = resample_poly(x, SR, sr).astype(np.float32)
    x = x[offset:]
    return x[:int(seconds * SR)] if seconds else x


def fit(x, n=WIN):
    return np.pad(x, (0, max(0, n - len(x))))[:n]


def norm(x):
    return x / (np.sqrt((x ** 2).mean()) + 1e-9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--speech", required=True)
    ap.add_argument("--n-birds", type=int, default=60)
    ap.add_argument("--flag", type=float, default=0.3)
    a = ap.parse_args()
    rng = np.random.default_rng(0)

    speech = [fit(load(p)) for p in sorted(Path(a.speech).glob("*.wav"))]
    bird_files = sorted((DATA / "birdclef2024/train_audio").rglob("*.ogg"))
    bird_files = [bird_files[i] for i in rng.choice(len(bird_files), a.n_birds, replace=False)]
    birds = [fit(load(p, 5)) for p in bird_files]
    meta = pd.read_csv(DATA / "esc50/meta/esc50.csv")
    def esc(cats):
        return [fit(load(DATA / "esc50/audio" / f)) for f in meta[meta.category.isin(cats)].filename]
    sets = {
        "speech": speech,
        "speech_over_birds": [norm(birds[i % len(birds)]) * 0.1 + norm(s) * 0.1 for i, s in enumerate(speech)],
        "birds": birds,
        "esc50_nature": esc(["rain", "wind", "insects", "frog", "chirping_birds", "crickets", "water_drops"]),
        "esc50_human": esc(["laughing", "coughing", "sneezing", "crying_baby"]),
    }
    want = {"speech": True, "speech_over_birds": True, "birds": False, "esc50_nature": False}
    report = {}
    for name, clips in sets.items():
        frac = np.array([speech_fraction(c, SR)[0] for c in clips])
        flagged = float((frac >= a.flag).mean())
        report[name] = {"n": len(clips), "flagged": round(flagged, 3), "mean_speech_frac": round(float(frac.mean()), 3),
                        "expect_flagged": want.get(name)}
        print(f"{name:<18} n={len(clips):<4} flagged={flagged:.2f}  mean speech fraction={frac.mean():.2f}"
              f"  (expect {'flag' if want.get(name) else 'pass' if name in want else 'report only'})")
    report["flag_threshold"] = a.flag
    report["note"] = "speech clips are Windows TTS voices (synthetic), padded to 5 s windows"
    (OUT / "vad_report.json").write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
