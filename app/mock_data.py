"""Generate realistic mock outputs matching docs/DATA_CONTRACT.md.

Usage:
    python app/mock_data.py

Writes into outputs/mock/:
    results.parquet
    clusters.parquet
    umap.parquet
    metrics.json
    trends.parquet
    media/spectrograms/*.png
    media/audio/*.wav
    media/images/*.png
"""

from __future__ import annotations

import json
import math
import wave
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFilter

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "outputs" / "mock"
MEDIA_DIR = OUT_DIR / "media"

# 40 authentic Nilgiris / Western Ghats species:
# (scientific_name, common_name, group, endangered, typical_elevation_hint, default_modality_bias)
NILGIRIS_SPECIES = [
    # Flagship & requested species
    ("Eumyias albicaudatus", "Nilgiri Flycatcher", "Bird", False, "shola", "audio"),
    ("Semnopithecus johnii", "Nilgiri Langur", "Mammal", True, "canopy", "fused"),
    ("Martes gwatkinsii", "Nilgiri Marten", "Mammal", True, "ridge", "image"),
    ("Nilgiritragus hylocrius", "Nilgiri Tahr", "Mammal", True, "cliff", "image"),
    ("Montecincla cachinnans", "Nilgiri Laughingthrush", "Bird", True, "shola", "audio"),
    ("Sholicola major", "Nilgiri Blue Robin", "Bird", True, "shola", "audio"),
    # Birds
    ("Elachura formosa", "Spotted Elachura", "Bird", False, "understory", "audio"),
    ("Turdus simillimus", "Indian Blackbird", "Bird", False, "shola", "audio"),
    ("Ficedula nigrorufa", "Black-and-orange Flycatcher", "Bird", False, "shola", "fused"),
    ("Columba elphinstonii", "Nilgiri Wood Pigeon", "Bird", True, "canopy", "fused"),
    ("Anthus nilghiriensis", "Nilgiri Pipit", "Bird", True, "grassland", "audio"),
    ("Zosterops palpebrosus", "Indian White-eye", "Bird", False, "edge", "audio"),
    ("Myophonus horsfieldii", "Malabar Whistling Thrush", "Bird", False, "stream", "audio"),
    ("Trogon fasciatus", "Malabar Trogon", "Bird", False, "canopy", "fused"),
    ("Lophura nycthemera", "Silver Pheasant", "Bird", False, "edge", "image"),
    ("Gallus sonneratii", "Grey Junglefowl", "Bird", False, "edge", "fused"),
    ("Cyornis pallidipes", "White-bellied Blue Flycatcher", "Bird", False, "understory", "audio"),
    ("Aegithina tiphia", "Common Iora", "Bird", False, "edge", "audio"),
    ("Pellorneum ruficeps", "Puff-throated Babbler", "Bird", False, "understory", "audio"),
    ("Stachyridopsis rufifrons", "Rufous-fronted Babbler", "Bird", False, "understory", "audio"),
    ("Psilopogon viridis", "White-cheeked Barbet", "Bird", False, "canopy", "audio"),
    ("Pericrocotus flammeus", "Scarlet Minivet", "Bird", False, "canopy", "fused"),
    ("Spilornis cheela", "Crested Serpent Eagle", "Bird", False, "ridge", "audio"),
    ("Ketupa zeylonensis", "Brown Fish Owl", "Bird", False, "stream", "audio"),
    ("Glaucidium radiatum", "Jungle Owlet", "Bird", False, "canopy", "audio"),
    # Mammals
    ("Rusa unicolor", "Sambar Deer", "Mammal", False, "grassland", "image"),
    ("Muntiacus muntjak", "Indian Muntjac", "Mammal", False, "understory", "fused"),
    ("Sus scrofa", "Wild Boar", "Mammal", False, "edge", "image"),
    ("Bos gaurus", "Indian Gaur", "Mammal", True, "grassland", "image"),
    ("Panthera pardus", "Indian Leopard", "Mammal", True, "ridge", "image"),
    ("Cuon alpinus", "Dhole", "Mammal", True, "ridge", "image"),
    ("Viverricula indica", "Small Indian Civet", "Mammal", False, "edge", "image"),
    ("Ratufa indica", "Malabar Giant Squirrel", "Mammal", False, "canopy", "fused"),
    ("Funambulus sublineatus", "Dusky Striped Squirrel", "Mammal", False, "canopy", "image"),
    ("Macaca radiata", "Bonnet Macaque", "Mammal", False, "edge", "fused"),
    # Amphibians & Insects
    ("Raorchestes tinniens", "Nilgiri Bush Frog", "Amphibian", True, "shola", "audio"),
    ("Raorchestes signatus", "Cross-backed Bush Frog", "Amphibian", True, "stream", "audio"),
    ("Pseudophilautus wynaadensis", "Wayanad Bush Frog", "Amphibian", False, "stream", "audio"),
    ("Ghatixalus variabilis", "Variable Green Tree Frog", "Amphibian", False, "shola", "audio"),
    ("Troides minos", "Southern Birdwing", "Insect", False, "edge", "image"),
]

SPECIES_META = {
    sci: {
        "common": com,
        "group": grp,
        "endangered": end,
        "habitat": hab,
        "modality_bias": mod,
    }
    for sci, com, grp, end, hab, mod in NILGIRIS_SPECIES
}

# Nilgiris recorder / camera stations (real approximate coordinates)
SITES = [
    ("NIL-MUK-01", "Mukurthi NP", 11.271, 76.508),
    ("NIL-AVA-02", "Avalanche Shola", 11.298, 76.593),
    ("NIL-DOD-03", "Doddabetta Ridge", 11.401, 76.736),
    ("NIL-UBH-04", "Upper Bhavani", 11.229, 76.526),
    ("NIL-PYK-05", "Pykara Grasslands", 11.454, 76.605),
    ("NIL-PAR-06", "Parsons Valley", 11.374, 76.578),
    ("NIL-BSW-07", "Bison Swamp", 11.339, 76.565),
    ("NIL-KOT-08", "Kotagiri Edge", 11.425, 76.868),
    ("NIL-CNR-09", "Coonoor Ravine", 11.344, 76.794),
    ("NIL-SVE-10", "Silent Valley Edge", 11.148, 76.472),
]

UNKNOWN_CLUSTERS = [
    {
        "cluster_id": 0,
        "top_guess": "Raorchestes sp. (undescribed chorus)",
        "artefact_flag": False,
        "dbcv": 0.64,
        "summary": "Tight nocturnal frog-like trill at 2.8–4.1 kHz recorded across 3 high-elevation shola streams on humid nights.",
        "center": (4.8, 5.2),
        "n_target": 14,
        "kind": "frog",
    },
    {
        "cluster_id": 1,
        "top_guess": "Sholicola sp. (aberrant song morph)",
        "artefact_flag": False,
        "dbcv": 0.58,
        "summary": "Descending harmonic whistle phrases resembling Nilgiri Blue Robin but shifted ~600 Hz lower with slower cadence.",
        "center": (-5.4, 4.1),
        "n_target": 12,
        "kind": "bird",
    },
    {
        "cluster_id": 2,
        "top_guess": "Unidentified small carnivore (camera)",
        "artefact_flag": False,
        "dbcv": 0.52,
        "summary": "Low-light images of a dark mustelid/viverrid silhouette with paler throat patch; poor angle prevents species match.",
        "center": (6.1, -3.5),
        "n_target": 9,
        "kind": "mammal",
    },
    {
        "cluster_id": 3,
        "top_guess": "Cicada / raindrop microphone artefact",
        "artefact_flag": True,
        "dbcv": 0.31,
        "summary": "High-energy broadband pulses triggered during heavy pre-monsoon squalls at two ridge sites; likely sensor/weather artefact.",
        "center": (-4.9, -4.8),
        "n_target": 11,
        "kind": "noise_burst",
    },
    {
        "cluster_id": 4,
        "top_guess": "Montecincla sp. (duet variant)",
        "artefact_flag": False,
        "dbcv": 0.61,
        "summary": "Overlapping harsh chattering duets in bamboo thickets; embedding sits between M. cachinnans and out-of-range congeners.",
        "center": (0.8, 6.9),
        "n_target": 10,
        "kind": "bird",
    },
    {
        "cluster_id": 5,
        "top_guess": "Nocturnal rodent / bat pass",
        "artefact_flag": False,
        "dbcv": 0.47,
        "summary": "Short ultrasonic-edge ticks and brief leaf-rustle sequences clustered near dusk; needs higher sample-rate recorder.",
        "center": (-1.2, -6.5),
        "n_target": 8,
        "kind": "insect",
    },
]


def _ensure_dirs() -> None:
    for sub in ("spectrograms", "audio", "images"):
        (MEDIA_DIR / sub).mkdir(parents=True, exist_ok=True)


def _generate_spectrogram_png(path: Path, pattern: str, rng: np.random.Generator) -> None:
    """Create a realistic-looking mel-spectrogram PNG using numpy + matplotlib."""
    n_mels, n_frames = 96, 160
    t = np.linspace(0, 5.0, n_frames)
    f = np.linspace(0, 12.0, n_mels)
    tt, ff = np.meshgrid(t, f)

    # Background forest noise floor (slightly louder at low frequencies)
    spec = rng.normal(0.08, 0.035, size=(n_mels, n_frames))
    spec += 0.14 * np.exp(-ff / 1.8)

    if pattern == "bird":
        n_notes = int(rng.integers(3, 7))
        base_f = rng.uniform(2.8, 6.2)
        for i in range(n_notes):
            t0 = 0.35 + i * rng.uniform(0.55, 0.8)
            if t0 > 4.6:
                break
            dur = rng.uniform(0.18, 0.42)
            slope = rng.uniform(-3.0, 3.5)
            f_center = base_f + slope * (tt - t0) + 0.35 * np.sin(18 * (tt - t0))
            env_t = np.exp(-0.5 * ((tt - t0 - dur * 0.5) / (dur * 0.35)) ** 2)
            env_f = np.exp(-0.5 * ((ff - f_center) / 0.28) ** 2)
            spec += rng.uniform(0.65, 1.05) * env_t * env_f
            # Harmonic overtone
            env_h = np.exp(-0.5 * ((ff - (f_center + 2.2)) / 0.22) ** 2)
            spec += 0.28 * env_t * env_h
    elif pattern == "frog":
        f0 = rng.uniform(2.4, 4.2)
        for k in range(int(rng.integers(5, 10))):
            t0 = 0.25 + k * 0.48
            if t0 > 4.7:
                break
            pulse = np.exp(-0.5 * ((tt - t0) / 0.07) ** 2)
            band = np.exp(-0.5 * ((ff - f0) / 0.35) ** 2)
            band2 = 0.5 * np.exp(-0.5 * ((ff - (f0 + 0.8)) / 0.30) ** 2)
            spec += 0.9 * pulse * (band + band2)
    elif pattern == "mammal":
        # Low-frequency bark / call / whoop
        f0 = rng.uniform(0.6, 1.8)
        for k in range(int(rng.integers(2, 4))):
            t0 = 0.7 + k * rng.uniform(1.1, 1.6)
            if t0 > 4.5:
                break
            env_t = np.exp(-0.5 * ((tt - t0) / 0.22) ** 2)
            env_f = np.exp(-0.5 * ((ff - f0) / 0.42) ** 2)
            env_h = 0.5 * np.exp(-0.5 * ((ff - 2 * f0) / 0.35) ** 2)
            spec += 0.95 * env_t * (env_f + env_h)
    elif pattern == "insect":
        f0 = rng.uniform(6.0, 9.5)
        mod = 0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(3.0, 6.0) * tt)
        band = np.exp(-0.5 * ((ff - f0) / 0.55) ** 2)
        spec += 0.75 * mod * band
    elif pattern == "noise_burst":
        # Rain / wind / clipping artefacts
        spec += 0.35 * np.exp(-ff / 3.5)
        for _ in range(int(rng.integers(4, 10))):
            col = int(rng.integers(5, n_frames - 5))
            w = int(rng.integers(1, 4))
            spec[:, col : col + w] += rng.uniform(0.45, 0.85)
    else:  # ambient noise
        spec += rng.uniform(0.25, 0.45) * np.exp(-ff / 4.2)
        spec += rng.normal(0.0, 0.12, size=(n_mels, n_frames))

    spec = np.clip(spec, 0.0, 1.25)

    fig, ax = plt.subplots(figsize=(4.2, 2.0), dpi=100)
    cmap = "magma" if pattern != "noise_burst" else "cividis"
    ax.imshow(spec, origin="lower", aspect="auto", extent=[0, 5.0, 0, 12.0], cmap=cmap)
    ax.set_xlabel("Time (s)", fontsize=7, color="#333333")
    ax.set_ylabel("kHz", fontsize=7, color="#333333")
    ax.tick_params(labelsize=6, colors="#444444")
    for spine in ax.spines.values():
        spine.set_edgecolor("#cccccc")
    fig.tight_layout(pad=0.3)
    fig.savefig(path, dpi=100, facecolor="#f8f9f7")
    plt.close(fig)


def _generate_audio_wav(path: Path, pattern: str, rng: np.random.Generator) -> None:
    """Create a tiny 3-second mono WAV clip so st.audio plays cleanly."""
    sr = 11025
    dur = 3.0
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    y = 0.025 * rng.normal(size=n)

    if pattern == "bird":
        base = rng.uniform(1400, 2600)
        for i in range(4):
            t0 = 0.25 + i * 0.62
            mask = (t >= t0) & (t < t0 + 0.28)
            lt = t[mask] - t0
            freq = base + rng.uniform(-500, 900) * (lt / 0.28)
            env = np.sin(np.pi * lt / 0.28) ** 1.4
            y[mask] += 0.35 * env * np.sin(2 * np.pi * freq * lt)
    elif pattern == "frog":
        freq = rng.uniform(950, 1600)
        for i in range(7):
            t0 = 0.2 + i * 0.38
            mask = (t >= t0) & (t < t0 + 0.14)
            lt = t[mask] - t0
            env = np.sin(np.pi * lt / 0.14) ** 2
            y[mask] += 0.32 * env * np.sin(2 * np.pi * freq * lt)
    elif pattern == "mammal":
        freq = rng.uniform(220, 420)
        for i in range(2):
            t0 = 0.4 + i * 1.2
            mask = (t >= t0) & (t < t0 + 0.5)
            lt = t[mask] - t0
            env = np.sin(np.pi * lt / 0.5)
            y[mask] += 0.38 * env * (np.sin(2 * np.pi * freq * lt) + 0.4 * np.sin(4 * np.pi * freq * lt))
    elif pattern == "insect":
        freq = rng.uniform(2800, 3800)
        am = 0.5 + 0.5 * np.sin(2 * np.pi * 6.0 * t)
        y += 0.18 * am * np.sin(2 * np.pi * freq * t)
    else:
        # Wind / rain-like filtered noise
        kernel = np.ones(15) / 15.0
        y = np.convolve(rng.normal(0, 0.22, size=n), kernel, mode="same")

    y = np.clip(y, -0.95, 0.95)
    pcm = (y * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _generate_camera_image(
    path: Path, label_text: str, is_night: bool, has_animal: bool, rng: np.random.Generator
) -> None:
    """Create a realistic-looking stylized camera-trap frame PNG."""
    w, h = 480, 300
    if is_night:
        base = np.full((h, w, 3), [28, 34, 30], dtype=np.uint8)
        grad = np.linspace(15, 0, h).reshape(h, 1, 1)
        base = np.clip(base + grad, 0, 255).astype(np.uint8)
    else:
        sky = np.array([152, 178, 162], dtype=np.float32)
        ground = np.array([34, 58, 40], dtype=np.float32)
        alpha = np.linspace(0, 1, h).reshape(h, 1, 1)
        base = (sky * (1 - alpha) + ground * alpha).astype(np.uint8)

    img = Image.fromarray(base)
    draw = ImageDraw.Draw(img)

    # Distant rolling Nilgiri hills
    hill_color = (42, 50, 44) if is_night else (58, 86, 66)
    pts = [(0, h)]
    for x in range(0, w + 20, 20):
        hy = int(125 + 22 * math.sin(x * 0.014 + rng.uniform(-0.2, 0.2)))
        pts.append((x, hy))
    pts.append((w, h))
    draw.polygon(pts, fill=hill_color)

    # Shola tree silhouettes
    trunk_color = (18, 22, 19) if is_night else (24, 40, 28)
    for _ in range(int(rng.integers(5, 9))):
        tx = int(rng.integers(0, w))
        tw = int(rng.integers(6, 16))
        draw.rectangle([tx, int(rng.integers(40, 120)), tx + tw, h], fill=trunk_color)
        r = int(rng.integers(32, 65))
        cy = int(rng.integers(30, 110))
        draw.ellipse([tx - r, cy - r // 2, tx + r, cy + r // 2], fill=trunk_color)

    # Simple stylized animal silhouette for non-noise frames
    if has_animal:
        cx = int(rng.integers(140, 340))
        cy = int(rng.integers(175, 225))
        sil = (72, 78, 70) if is_night else (45, 38, 30)
        draw.ellipse([cx - 38, cy - 18, cx + 38, cy + 18], fill=sil)  # body
        draw.ellipse([cx + 22, cy - 36, cx + 52, cy - 8], fill=sil)  # head
        for lx in (-26, -12, 14, 28):
            draw.rectangle([cx + lx, cy + 8, cx + lx + 7, cy + 44], fill=sil)  # legs
        if is_night:
            # Subtle IR eyeshine
            draw.ellipse([cx + 39, cy - 26, cx + 44, cy - 21], fill=(220, 255, 210))

    # Ground fog / mist
    img = img.filter(ImageFilter.GaussianBlur(radius=0.6))
    draw = ImageDraw.Draw(img)

    # Subtle camera-trap stamp strip at bottom
    draw.rectangle([0, h - 24, w, h], fill=(12, 16, 14))
    stamp = f"BEYOND THE CANOPY | {'IR' if is_night else 'DAY'} | {label_text[:34]}"
    draw.text((10, h - 18), stamp, fill=(210, 225, 214))

    # Subtle sensor grain
    arr = np.asarray(img, dtype=np.int16)
    noise = rng.integers(-6, 7, size=arr.shape)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    Image.fromarray(arr).save(path)


def _pattern_for_species(sci: str) -> str:
    grp = SPECIES_META[sci]["group"]
    return {
        "Bird": "bird",
        "Mammal": "mammal",
        "Amphibian": "frog",
        "Insect": "insect",
    }.get(grp, "bird")


def generate_mock_data(n_obs: int = 420, seed: int = 42) -> None:
    rng = np.random.default_rng(seed)
    _ensure_dirs()

    # Reuse a small pool of generated media files so mock generation stays fast (~3-5s)
    # while still giving varied spectrograms, audio clips, and camera-trap frames.
    spec_pool: dict[str, list[str]] = {}
    audio_pool: dict[str, list[str]] = {}
    for pat in ("bird", "frog", "mammal", "insect", "noise_burst", "noise"):
        spec_pool[pat] = []
        audio_pool[pat] = []
        n_variants = 4 if pat in ("bird", "mammal") else 3
        for idx in range(n_variants):
            sp_rel = f"spectrograms/{pat}_{idx}.png"
            au_rel = f"audio/{pat}_{idx}.wav"
            _generate_spectrogram_png(MEDIA_DIR / sp_rel, pat, rng)
            _generate_audio_wav(MEDIA_DIR / au_rel, pat, rng)
            spec_pool[pat].append(sp_rel)
            audio_pool[pat].append(au_rel)

    img_pool_day: list[str] = []
    img_pool_night: list[str] = []
    img_pool_noise: list[str] = []
    for idx in range(6):
        rel = f"images/day_{idx}.png"
        _generate_camera_image(MEDIA_DIR / rel, f"CAM-DAY-{idx+1:02d}", False, True, rng)
        img_pool_day.append(rel)
    for idx in range(6):
        rel = f"images/night_{idx}.png"
        _generate_camera_image(MEDIA_DIR / rel, f"CAM-IR-{idx+1:02d}", True, True, rng)
        img_pool_night.append(rel)
    for idx in range(3):
        rel = f"images/empty_{idx}.png"
        _generate_camera_image(MEDIA_DIR / rel, f"EMPTY-TRIG-{idx+1:02d}", idx % 2 == 0, False, rng)
        img_pool_noise.append(rel)

    species_list = [s[0] for s in NILGIRIS_SPECIES]
    # Power-law-ish weights so common species appear more often
    weights = np.array([1.0 / (i + 2.2) ** 0.55 for i in range(len(species_list))])
    weights /= weights.sum()

    # Fixed bucket counts summing to n_obs (420)
    n_possibly_new = sum(c["n_target"] for c in UNKNOWN_CLUSTERS) + 6  # 64 clustered + 6 unclustered
    n_noise = 52
    n_uncertain = 74
    n_known = n_obs - n_possibly_new - n_noise - n_uncertain

    buckets = (
        ["known"] * n_known
        + ["uncertain"] * n_uncertain
        + ["possibly_new"] * n_possibly_new
        + ["noise"] * n_noise
    )
    rng.shuffle(buckets)

    # Assign cluster IDs for possibly_new rows
    new_cluster_pool: list[int] = []
    for c in UNKNOWN_CLUSTERS:
        new_cluster_pool.extend([c["cluster_id"]] * c["n_target"])
    new_cluster_pool.extend([-1] * 6)
    rng.shuffle(new_cluster_pool)
    new_ptr = 0

    start_dt = datetime(2026, 9, 20, 5, 30)
    rows: list[dict] = []
    umap_rows: list[dict] = []

    # Species centroids in 2-D UMAP space (so known species form crisp islands)
    species_centers = {}
    for idx, sci in enumerate(species_list):
        angle = 2 * math.pi * idx / len(species_list)
        radius = rng.uniform(2.0, 4.4)
        species_centers[sci] = (radius * math.cos(angle), radius * math.sin(angle))

    # Build a lookup of known obs_ids per species for neighbor linking
    known_ids_by_species: dict[str, list[str]] = {s: [] for s in species_list}

    for i in range(n_obs):
        bucket = buckets[i]
        site_id, site_name, base_lat, base_lon = SITES[int(rng.integers(0, len(SITES)))]
        # Create occasional bursts for camera traps
        day_offset = int(rng.integers(0, 88))
        hour = int(rng.choice([5, 6, 7, 8, 16, 17, 18, 19, 20, 21, 22]))
        minute = int(rng.integers(0, 60))
        ts = start_dt + timedelta(days=day_offset, hours=hour - 5, minutes=minute)

        source = "pam"
        pred_label: str | None = None
        pred_common: str | None = None
        audio_label: str | None = None
        audio_conf: float | None = None
        image_label: str | None = None
        image_conf: float | None = None
        conflict = False
        cluster_id = -1

        if bucket == "known":
            pred_label = str(rng.choice(species_list, p=weights))
            meta = SPECIES_META[pred_label]
            pred_common = meta["common"]
            modality = str(
                rng.choice(
                    ["audio", "image", "fused"],
                    p=[0.50, 0.25, 0.25] if meta["modality_bias"] == "audio" else (
                        [0.20, 0.55, 0.25] if meta["modality_bias"] == "image" else [0.30, 0.30, 0.40]
                    ),
                )
            )
            source = {"audio": "pam", "image": "ct", "fused": "sync"}[modality]
            conf = float(np.clip(rng.normal(0.87, 0.08), 0.66, 0.99))
            ood = float(np.clip(rng.normal(-0.85, 0.45), -2.2, 0.4))
            noise_s = float(np.clip(rng.normal(0.08, 0.05), 0.01, 0.28))
            geo_prior = float(np.clip(rng.normal(0.76, 0.16), 0.35, 0.98))
            # Make ~9 known observations ecologically unusual (high conf, low geo prior)
            if i % 43 == 7:
                geo_prior = float(rng.uniform(0.04, 0.16))
                conf = float(rng.uniform(0.84, 0.96))
            conformal_set = [pred_label]
            if modality in ("audio", "fused"):
                audio_label = pred_label
                audio_conf = round(float(np.clip(conf + rng.normal(0, 0.04), 0.55, 0.99)), 3)
            if modality in ("image", "fused"):
                image_label = pred_label
                image_conf = round(float(np.clip(conf + rng.normal(0, 0.04), 0.55, 0.99)), 3)

        elif bucket == "uncertain":
            pred_label = str(rng.choice(species_list, p=weights))
            alt_label = str(rng.choice([s for s in species_list if s != pred_label]))
            third_label = str(rng.choice([s for s in species_list if s not in (pred_label, alt_label)]))
            meta = SPECIES_META[pred_label]
            pred_common = meta["common"]
            modality = str(rng.choice(["audio", "image", "fused"], p=[0.40, 0.25, 0.35]))
            source = {"audio": "pam", "image": "ct", "fused": "sync"}[modality]
            conf = float(np.clip(rng.normal(0.51, 0.11), 0.28, 0.71))
            ood = float(np.clip(rng.normal(0.65, 0.55), -0.4, 2.2))
            noise_s = float(np.clip(rng.normal(0.24, 0.11), 0.05, 0.58))
            geo_prior = float(np.clip(rng.normal(0.52, 0.22), 0.08, 0.92))
            conformal_set = [pred_label, alt_label] + ([third_label] if rng.random() < 0.45 else [])
            if modality == "fused" and rng.random() < 0.55:
                # Audio vs image conflict!
                conflict = True
                audio_label = pred_label
                audio_conf = round(float(rng.uniform(0.72, 0.91)), 3)
                image_label = alt_label
                image_conf = round(float(rng.uniform(0.70, 0.89)), 3)
                conf = float(rng.uniform(0.46, 0.62))
            else:
                if modality in ("audio", "fused"):
                    audio_label = pred_label
                    audio_conf = round(float(np.clip(conf + rng.normal(0, 0.05), 0.25, 0.75)), 3)
                if modality in ("image", "fused"):
                    image_label = alt_label if rng.random() < 0.25 else pred_label
                    image_conf = round(float(np.clip(conf + rng.normal(0, 0.05), 0.25, 0.75)), 3)

        elif bucket == "possibly_new":
            cluster_id = new_cluster_pool[new_ptr]
            new_ptr += 1
            pred_label = str(rng.choice(species_list[:18]))  # nearest known species
            pred_common = SPECIES_META[pred_label]["common"]
            if cluster_id == 2:
                modality = "image"
            elif cluster_id in (0, 1, 3, 4, 5):
                modality = "audio" if rng.random() < 0.78 else "fused"
            else:
                modality = str(rng.choice(["audio", "image", "fused"], p=[0.6, 0.2, 0.2]))
            source = {"audio": "pam", "image": "ct", "fused": "sync"}[modality]
            conf = float(np.clip(rng.normal(0.32, 0.10), 0.10, 0.58))
            ood = float(np.clip(rng.normal(2.65, 0.65), 1.4, 4.4))
            noise_s = float(np.clip(rng.normal(0.19 if cluster_id != 3 else 0.62, 0.10), 0.04, 0.82))
            geo_prior = float(np.clip(rng.normal(0.34, 0.18), 0.05, 0.72))
            conformal_set = []  # Empty means possibly new per contract!
            if modality in ("audio", "fused"):
                audio_label = pred_label
                audio_conf = round(float(np.clip(conf + rng.normal(0, 0.05), 0.10, 0.60)), 3)
            if modality in ("image", "fused"):
                image_label = pred_label
                image_conf = round(float(np.clip(conf + rng.normal(0, 0.05), 0.10, 0.60)), 3)

        else:  # noise
            modality = str(rng.choice(["audio", "image"], p=[0.72, 0.28]))
            source = "pam" if modality == "audio" else "ct"
            pred_label = None
            pred_common = None
            conf = float(np.clip(rng.normal(0.12, 0.06), 0.02, 0.30))
            ood = float(np.clip(rng.normal(1.2, 0.7), -0.5, 3.0))
            noise_s = float(np.clip(rng.normal(0.86, 0.08), 0.64, 0.99))
            geo_prior = 0.0
            conformal_set = []

        obs_id = f"{source}:{i+1:04d}"
        if bucket == "known" and pred_label:
            known_ids_by_species[pred_label].append(obs_id)

        # Coordinates (rounded to 0.1° for endangered species per contract)
        lat = base_lat + float(rng.normal(0, 0.012))
        lon = base_lon + float(rng.normal(0, 0.012))
        if pred_label and SPECIES_META[pred_label]["endangered"]:
            lat = round(lat, 1)
            lon = round(lon, 1)
        else:
            lat = round(lat, 4)
            lon = round(lon, 4)

        # Plausibility & unusual score
        if bucket == "noise":
            plausibility = "implausible"
            unusual_score = 0.0
        else:
            if geo_prior >= 0.50:
                plausibility = "plausible"
            elif geo_prior >= 0.22:
                plausibility = "rare_edge"
            else:
                plausibility = "implausible"
            unusual_score = round(float(np.clip(conf * (1.0 - geo_prior), 0.0, 1.0)), 3)

        # Media paths relative to outputs/media/
        if bucket == "noise":
            pat = "noise_burst" if rng.random() < 0.45 else "noise"
            spec_path = str(rng.choice(spec_pool[pat])) if modality == "audio" else None
            media_path = (
                str(rng.choice(audio_pool[pat]))
                if modality == "audio"
                else str(rng.choice(img_pool_noise))
            )
        elif bucket == "possibly_new" and cluster_id >= 0:
            c_kind = UNKNOWN_CLUSTERS[cluster_id]["kind"]
            spec_path = str(rng.choice(spec_pool[c_kind])) if modality in ("audio", "fused") else None
            if modality == "image":
                media_path = str(rng.choice(img_pool_night if hour >= 18 or hour < 6 else img_pool_day))
            else:
                media_path = str(rng.choice(audio_pool[c_kind]))
        else:
            pat = _pattern_for_species(pred_label) if pred_label else "bird"
            spec_path = str(rng.choice(spec_pool[pat])) if modality in ("audio", "fused") else None
            if modality == "image":
                media_path = str(rng.choice(img_pool_night if hour >= 18 or hour < 6 else img_pool_day))
            else:
                media_path = str(rng.choice(audio_pool[pat]))

        # Priority score (higher = investigate first)
        priority = (
            (0.32 if bucket == "possibly_new" else 0.14 if bucket == "uncertain" else 0.03)
            + 0.22 * (1.0 if conflict else 0.0)
            + 0.18 * float(np.clip((ood + 1.0) / 5.0, 0.0, 1.0))
            + 0.24 * unusual_score
            + (0.04 if cluster_id >= 0 else 0.0)
            - (0.35 if bucket == "noise" else 0.0)
        )
        priority = round(float(np.clip(priority, 0.01, 0.99)), 3)

        # Grounded explanation text
        if bucket == "known":
            if unusual_score >= 0.65:
                explanation = (
                    f"Strong acoustic/visual match to {pred_common} ({conf:.0%}), "
                    f"but habitat/season geo-prior is low ({geo_prior:.2f}) at {site_name}. "
                    "Worth verifying as a potential range extension."
                )
            else:
                explanation = (
                    f"High-confidence detection of {pred_common} ({conf:.0%}) "
                    f"consistent with {site_name} habitat (geo-prior {geo_prior:.2f})."
                )
        elif bucket == "uncertain":
            if conflict:
                a_com = SPECIES_META[audio_label]["common"] if audio_label else "unknown"
                i_com = SPECIES_META[image_label]["common"] if image_label else "unknown"
                explanation = (
                    f"Modality conflict: audio strongly suggests {a_com} ({audio_conf:.0%}) "
                    f"while camera image suggests {i_com} ({image_conf:.0%}). "
                    "Manual review recommended."
                )
            else:
                explanation = (
                    f"Ambiguous signal ({conf:.0%} top probability). "
                    f"90% conformal set contains {len(conformal_set)} candidate species."
                )
        elif bucket == "possibly_new":
            if cluster_id >= 0:
                c = UNKNOWN_CLUSTERS[cluster_id]
                flag_txt = " Flagged as possible weather/sensor artefact." if c["artefact_flag"] else ""
                explanation = (
                    f"Empty conformal set and elevated OOD score ({ood:.2f}σ). "
                    f"Grouped into Cluster #{cluster_id} ({c['top_guess']}).{flag_txt}"
                )
            else:
                explanation = (
                    f"Isolated out-of-distribution event (OOD {ood:.2f}σ) with empty conformal set. "
                    "Nearest known relative is "
                    f"{pred_common}, but embedding distance exceeds open-set threshold."
                )
        else:
            explanation = (
                f"Rejected as non-biological noise (noise score {noise_s:.2f}) — "
                "likely wind, rain, vehicle rumble, or empty camera trigger."
            )

        rows.append(
            {
                "obs_id": obs_id,
                "modality": modality,
                "timestamp": ts.isoformat(timespec="seconds"),
                "lat": lat,
                "lon": lon,
                "site_id": site_id,
                "media_path": media_path,
                "spectrogram_path": spec_path,
                "bucket": bucket,
                "pred_label": pred_label,
                "pred_common": pred_common,
                "confidence": round(conf, 3),
                "conformal_set": conformal_set,
                "ood_score": round(ood, 3),
                "noise_score": round(noise_s, 3),
                "audio_label": audio_label,
                "audio_conf": audio_conf,
                "image_label": image_label,
                "image_conf": image_conf,
                "conflict": conflict,
                "geo_prior": round(geo_prior, 3),
                "plausibility": plausibility,
                "unusual_score": unusual_score,
                "cluster_id": int(cluster_id),
                "priority": priority,
                "neighbors": [],  # populated below
                "explanation": explanation,
            }
        )

        # UMAP 2-D coordinates
        if bucket == "possibly_new" and cluster_id >= 0:
            cx, cy = UNKNOWN_CLUSTERS[cluster_id]["center"]
            ux, uy = cx + rng.normal(0, 0.42), cy + rng.normal(0, 0.42)
        elif bucket == "noise":
            ux, uy = rng.normal(-6.8, 0.9), rng.normal(-1.5, 1.3)
        elif pred_label in species_centers:
            cx, cy = species_centers[pred_label]
            spread = 0.28 if bucket == "known" else 0.72
            ux, uy = cx + rng.normal(0, spread), cy + rng.normal(0, spread)
        else:
            ux, uy = rng.normal(0, 3.0), rng.normal(0, 3.0)

        umap_rows.append(
            {
                "obs_id": obs_id,
                "x": round(float(ux), 4),
                "y": round(float(uy), 4),
                "bucket": bucket,
                "cluster_id": int(cluster_id),
                "pred_label": pred_label if pred_label else "Noise",
            }
        )

    # Populate top-3 known neighbors for each observation
    all_known_ids = [r["obs_id"] for r in rows if r["bucket"] == "known"]
    for r in rows:
        same_sp = [oid for oid in known_ids_by_species.get(r["pred_label"] or "", []) if oid != r["obs_id"]]
        chosen: list[str] = []
        if same_sp:
            rng.shuffle(same_sp)
            chosen.extend(same_sp[:3])
        if len(chosen) < 3:
            fill = [oid for oid in all_known_ids if oid != r["obs_id"] and oid not in chosen]
            chosen.extend(rng.choice(fill, size=3 - len(chosen), replace=False).tolist())
        r["neighbors"] = chosen

    # Add a few extra camera-trap burst frames so the burst grouper looks great
    df_results = pd.DataFrame(rows)
    ct_indices = df_results.index[df_results["modality"] == "image"].tolist()
    if len(ct_indices) >= 6:
        # Pair 3 sets of 3 images within a few minutes at the same site
        for g_idx in range(3):
            base_i = ct_indices[g_idx * 2]
            base_site = df_results.at[base_i, "site_id"]
            base_ts = pd.to_datetime(df_results.at[base_i, "timestamp"])
            for k in range(1, 3):
                target_i = ct_indices[min(len(ct_indices) - 1, g_idx * 2 + k + 4)]
                df_results.at[target_i, "site_id"] = base_site
                df_results.at[target_i, "timestamp"] = (base_ts + timedelta(minutes=k * 2)).isoformat(timespec="seconds")

    # Save results.parquet & umap.parquet
    df_results.to_parquet(OUT_DIR / "results.parquet", index=False)
    df_umap = pd.DataFrame(umap_rows)
    df_umap.to_parquet(OUT_DIR / "umap.parquet", index=False)

    # Build clusters.parquet
    cluster_rows = []
    for c in UNKNOWN_CLUSTERS:
        cid = c["cluster_id"]
        sub = df_results[df_results["cluster_id"] == cid]
        sub_umap = df_umap[df_umap["cluster_id"] == cid]
        if sub.empty:
            continue
        dates = pd.to_datetime(sub["timestamp"]).dt.date.nunique()
        sites = sub["site_id"].nunique()
        # Medoid = closest point in UMAP to cluster mean
        mx, my = sub_umap["x"].mean(), sub_umap["y"].mean()
        dists = (sub_umap["x"] - mx) ** 2 + (sub_umap["y"] - my) ** 2
        medoid_id = str(sub_umap.loc[dists.idxmin(), "obs_id"])
        cluster_rows.append(
            {
                "cluster_id": cid,
                "n": int(len(sub)),
                "medoid_obs_id": medoid_id,
                "dbcv": float(c["dbcv"]),
                "n_sites": int(sites),
                "n_days": int(dates),
                "artefact_flag": bool(c["artefact_flag"]),
                "umap_x": round(float(mx), 4),
                "umap_y": round(float(my), 4),
                "top_guess": c["top_guess"],
                "summary": c["summary"],
            }
        )
    pd.DataFrame(cluster_rows).to_parquet(OUT_DIR / "clusters.parquet", index=False)

    # Build trends.parquet (date, site_id, label, count)
    valid = df_results[df_results["pred_label"].notna() & (df_results["bucket"] != "noise")].copy()
    valid["date"] = pd.to_datetime(valid["timestamp"]).dt.date.astype(str)
    trends = (
        valid.groupby(["date", "site_id", "pred_label"], as_index=False)
        .size()
        .rename(columns={"pred_label": "label", "size": "count"})
    )
    trends.to_parquet(OUT_DIR / "trends.parquet", index=False)

    # Build metrics.json
    metrics = {
        "known_top1": 0.914,
        "known_top5": 0.982,
        "open_set_auroc": 0.903,
        "open_set_auroc_near": 0.861,
        "open_set_auroc_far": 0.958,
        "open_set_auroc_noise": 0.984,
        "fpr_at_95_near": 0.312,
        "fpr_at_95_far": 0.094,
        "fpr_at_95_noise": 0.038,
        "conformal_coverage": 0.912,
        "conformal_target": 0.90,
        "conformal_avg_set_size": 1.38,
        "dbcv": round(float(np.mean([r["dbcv"] for r in cluster_rows])), 3),
        "modality_accuracy": {
            "audio_only": 0.848,
            "image_only": 0.872,
            "fused": 0.926,
        },
        "n_observations": int(len(df_results)),
        "n_known_species_in_gallery": len(NILGIRIS_SPECIES),
        "dataset_mode": "mock",
    }
    with open(OUT_DIR / "metrics.json", "w", encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=2)

    print(
        f"Generated mock dataset in {OUT_DIR}: "
        f"{len(df_results)} observations, {len(cluster_rows)} clusters, "
        f"{len(trends)} trend rows."
    )


if __name__ == "__main__":
    generate_mock_data()
