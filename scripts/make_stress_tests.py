"""Phase 6 demo set: stress tests built from real local clips / images.

Audio (5 s, 32 kHz WAV)                      Image (JPG)
  clean      bird call as recorded              ir_night   grayscale + low contrast + sensor noise (IR camera)
  rain_0db   + ESC-50 rain at 0 dB SNR          blur       motion blur
  saw_m5db   + chainsaw at -5 dB SNR            dark       underexposed
  engine     + engine at 0 dB SNR               crop_edge  animal half out of frame
  noise_only rain / chainsaw with no bird       blank      empty frame (no animal)
  chorus     3 species overlapping (dawn chorus)
Plus manifest.csv: case, modality, file, source_obs_id, true_label, expect (bucket / behaviour).

  uv run python scripts/make_stress_tests.py  -> outputs/media/stress/
"""
from __future__ import annotations

import sys
from math import gcd
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf
from PIL import Image, ImageEnhance, ImageFilter
from scipy.signal import resample_poly

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from canopy.config import DATA, OUT  # noqa: E402

SR, WIN = 32_000, 5 * 32_000


def load(p, seconds=5.0):
    x, sr = sf.read(p, dtype="float32", always_2d=True)
    x = x.mean(1)
    if sr != SR:
        g = gcd(sr, SR)
        x = resample_poly(x, SR // g, sr // g).astype(np.float32)
    n = int(seconds * SR)
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    # loudest 5 s window (more likely to contain the call)
    hop = SR
    starts = range(0, max(1, len(x) - n + 1), hop)
    best = max(starts, key=lambda s: float(np.square(x[s:s + n]).mean()))
    return x[best:best + n]


def rms(x):
    return float(np.sqrt(np.mean(x ** 2)) + 1e-9)


def mix(sig, noise, snr_db):
    noise = noise * (rms(sig) / rms(noise)) / (10 ** (snr_db / 20))
    y = sig + noise
    return (y / max(1.0, np.abs(y).max() / 0.99)).astype(np.float32)


def main():
    out = OUT / "media" / "stress"
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    meta = pd.read_csv(DATA / "birdclef2024/train_metadata.csv")
    local = {f"{q.parent.name}/{q.name}": q for q in (DATA / "birdclef2024/train_audio").rglob("*.ogg")}
    meta["local"] = meta["filename"].map(local)
    have = meta[meta["local"].notna()]
    have = have.sort_values("rating", ascending=False)
    picks = have.drop_duplicates("primary_label").head(6)
    esc = pd.read_csv(DATA / "esc50/meta/esc50.csv")
    def esc_clip(cat):
        f = esc[esc["category"] == cat]["filename"].iloc[0]
        return load(DATA / "esc50/audio" / f)
    rain, saw, engine = esc_clip("rain"), esc_clip("chainsaw"), esc_clip("engine")
    rows = []

    def put(case, x, src):
        f = f"{case}__{Path(src.filename).stem}.wav"
        sf.write(out / f, x, SR)
        exp = {"clean": "known", "rain_0db": "known or uncertain (survives rain)",
               "saw_m5db": "uncertain or noise (heavy chainsaw)", "engine": "known or uncertain",
               "chorus": "uncertain: several species in the 90% set"}[case]
        rows.append(dict(case=case, modality="audio", file=f"stress/{f}", source_obs_id=f"birdclef2024:{src.filename}",
                         true_label=src.scientific_name, expect=exp))

    for _, r in picks.head(3).iterrows():
        x = load(r.local)
        put("clean", x / max(1e-6, np.abs(x).max()) * 0.9, r)
        put("rain_0db", mix(x, rain, 0), r)
        put("saw_m5db", mix(x, saw, -5), r)
        put("engine", mix(x, engine, 0), r)
    ch = [load(f) for f in picks["local"].iloc[3:6]]
    if len(ch) == 3:
        y = sum(c / rms(c) for c in ch)
        put("chorus", (y / np.abs(y).max() * 0.9).astype(np.float32), picks.iloc[3])
        rows[-1]["true_label"] = ";".join(picks["scientific_name"].iloc[3:6])
    for nm, x in [("rain", rain), ("chainsaw", saw)]:
        f = f"noise_only__{nm}.wav"
        sf.write(out / f, x / np.abs(x).max() * 0.9, SR)
        rows.append(dict(case="noise_only", modality="audio", file=f"stress/{f}", source_obs_id=f"esc50:{nm}",
                         true_label=None, expect="noise"))

    # ---------------------------------------------------------------- images
    cat = pd.read_parquet(DATA / "catalog.parquet")
    cct = cat[(cat["source"] == "cct") & cat["label"].notna()].drop_duplicates("label").head(4)
    blank = cat[(cat["source"] == "cct") & cat["label"].isna()].head(1)

    def img_path(p):
        p = Path(str(p))
        for c in (p, DATA / "cct" / p, DATA / "cct" / "images" / p.name):
            if c.exists():
                return c

    for _, r in cct.iterrows():
        src = img_path(r.path)
        if src is None:
            continue
        im = Image.open(src).convert("RGB")
        w, h = im.size
        variants = {
            "ir_night": ImageEnhance.Contrast(im.convert("L").convert("RGB")).enhance(0.5),
            "blur": im.filter(ImageFilter.GaussianBlur(6)),
            "dark": ImageEnhance.Brightness(im).enhance(0.25),
            "crop_edge": im.crop((w // 2, 0, w, h)),
        }
        arr = np.asarray(variants["ir_night"], np.float32)
        variants["ir_night"] = Image.fromarray(np.clip(arr + rng.normal(0, 12, arr.shape), 0, 255).astype(np.uint8))
        for case, v in variants.items():
            f = f"{case}__{src.stem}.jpg"
            v.save(out / f, quality=90)
            rows.append(dict(case=case, modality="image", file=f"stress/{f}", source_obs_id=r.obs_id,
                             true_label=r.label, expect="known or uncertain; confidence should drop, not flip"))
    for _, r in blank.iterrows():
        src = img_path(r.path)
        if src is not None:
            f = f"blank__{src.stem}.jpg"
            Image.open(src).convert("RGB").save(out / f, quality=90)
            rows.append(dict(case="blank", modality="image", file=f"stress/{f}", source_obs_id=r.obs_id,
                             true_label=None, expect="noise (no animal detected)"))
    m = pd.DataFrame(rows)
    m.to_csv(out / "manifest.csv", index=False)
    print(m.groupby(["modality", "case"]).size().to_string())


if __name__ == "__main__":
    main()
