"""Attach playable audio + a spectrogram PNG to every audio result whose clip is on disk.

  uv run python scripts/attach_audio_media.py   (after run_pipeline; then merge_outputs + export_web_data)

The full run embedded clips on Kaggle, so only clips fetched locally get media
(scripts/fetch_birdclef_clips.py --list data/birdclef2024/demo_files.txt fetches the ones the dashboard shows).
Writes outputs/media/audio/<species>/<file>.ogg (first 15 s) and outputs/media/spectrograms/<species>/<file>.jpg,
and fills media_path / spectrogram_path in outputs/audio/results.parquet.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf
from PIL import Image
from scipy.signal import resample_poly, stft

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from canopy.config import DATA, OUT  # noqa: E402

AUDIO = DATA / "birdclef2024/train_audio"
SR, SECONDS = 32000, 15

# Small "magma"-like colour ramp (dark wells on the light dashboard).
_STOPS = np.array([[0, 0, 4], [40, 11, 84], [101, 21, 110], [159, 42, 99], [212, 72, 66],
                   [245, 125, 21], [250, 193, 39], [252, 255, 164]], float)
LUT = np.stack([np.interp(np.linspace(0, 1, 256), np.linspace(0, 1, len(_STOPS)), _STOPS[:, c]) for c in range(3)], 1)


def spectrogram_png(x: np.ndarray, out: Path, h=160, w=640):
    _, _, Z = stft(x, SR, nperseg=1024, noverlap=768)
    S = 20 * np.log10(np.abs(Z) + 1e-6)
    f = np.linspace(0, SR / 2, S.shape[0])
    # log-ish frequency axis 150 Hz – 12 kHz (where birds are)
    mel = lambda hz: 2595 * np.log10(1 + hz / 700)
    rows = np.interp(np.linspace(mel(150), mel(12000), h), mel(f), np.arange(len(f))).astype(int)
    S = S[rows][::-1]
    lo, hi = np.percentile(S, 5), np.percentile(S, 99.5)
    S = np.clip((S - lo) / (hi - lo + 1e-9), 0, 1)
    img = Image.fromarray(LUT[(S * 255).astype(int)].astype(np.uint8)).resize((w, h), Image.BILINEAR)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=82, optimize=True)


def main():
    p = OUT / "audio/results.parquet"
    r = pd.read_parquet(p)
    n = 0
    for i, oid in r["obs_id"].items():
        if not str(oid).startswith("birdclef2024:"):
            continue
        rel = oid.split(":", 1)[1]
        src = AUDIO / rel
        if not src.exists() or src.stat().st_size < 1000:
            continue
        a_rel, s_rel = f"audio/{rel}", f"spectrograms/{Path(rel).with_suffix('.jpg')}"
        a_out, s_out = OUT / "media" / a_rel, OUT / "media" / s_rel
        try:
            if not (a_out.exists() and s_out.exists()):
                x, sr = sf.read(str(src), dtype="float32", always_2d=True, frames=int(SECONDS * 48000))
                x = x.mean(1)
                if sr != SR:
                    x = resample_poly(x, SR, sr).astype(np.float32)
                x = x[:SECONDS * SR]
                a_out.parent.mkdir(parents=True, exist_ok=True)
                sf.write(str(a_out), x, SR, format="OGG", subtype="VORBIS")
                spectrogram_png(x, s_out)
        except Exception as e:  # unreadable clip: leave the row without media
            print("skip", rel, type(e).__name__, e)
            continue
        r.at[i, "media_path"], r.at[i, "spectrogram_path"] = a_rel, s_rel
        n += 1
    r.to_parquet(p, index=False)
    print(f"media attached to {n} of {r['obs_id'].str.startswith('birdclef2024:').sum()} audio rows")


if __name__ == "__main__":
    main()
