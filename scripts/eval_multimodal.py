"""Multimodal (audio + image) evaluation by synthetic pairing.

There is no naturally paired audio+photo data for the Nilgiris, so each held-out audio clip of species S is paired
with a random held-out *photo* of S (GBIF / iNaturalist, CC-licensed). The audio model is the exact head that
`run_pipeline.py` trains (same data, seed, species hold-out and group split); the image model is BioCLIP 2 zero-shot
over the same 146-species label space. Fusion = `canopy.fusion.fuse` (log-linear pooling).

Stages (run in order; each caches its output so the run is resumable):

  .venv/Scripts/python.exe     scripts/eval_multimodal.py audio   # refit head -> outputs/multimodal/audio.npz
  .venv/Scripts/python.exe     scripts/eval_multimodal.py fetch   # GBIF photos -> data/multimodal_images/
  .venv-img/Scripts/python.exe scripts/eval_multimodal.py image   # BioCLIP 2   -> outputs/multimodal/image.npz
  .venv/Scripts/python.exe     scripts/eval_multimodal.py eval    # -> outputs/multimodal_report.json

Photo split: per species, the first photo (by gbifID order) is a *calibration* photo used only to tune the
audio/image fusion weight together with the audio `cal` split; all other photos are test photos. Prompts are the
project's fixed `canopy.image.make_prompt` template and are not tuned at all.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

OUTD = ROOT / "outputs" / "multimodal"
IMGD = ROOT / "data" / "multimodal_images"
MANIFEST = IMGD / "manifest.csv"
REPORT = ROOT / "outputs" / "multimodal_report.json"
INAT = "50c9509d-22c7-4a22-a47d-8c48425ef4a7"   # iNaturalist research-grade observations (GBIF dataset key)


def log(*a):
    print("[multimodal]", *a, flush=True)


def safe(name: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in name).strip("_")


# ====================================================================== stage 1: audio probabilities
def stage_audio(a):
    """Re-run run_pipeline's training path (same RNG call order) and save calibrated probabilities."""
    from canopy import calibrate, heads
    from canopy.config import DATA
    import run_pipeline as rp

    rng = np.random.default_rng(a.seed)
    cat = pd.read_parquet(DATA / "catalog.parquet").drop_duplicates("obs_id").set_index("obs_id")
    ids, X, nb = rp.pooled(a.train)
    lab = cat["label"].reindex(ids).to_numpy(object)
    grp = cat["group"].reindex(ids).fillna(pd.Series(ids, index=ids)).to_numpy(object)
    ok = pd.notna(lab)
    vc = pd.Series(lab[ok]).value_counts()
    species = np.array(sorted(vc[vc >= 5].index))
    held = set(rng.choice(species, max(1, int(round(0.2 * len(species)))), replace=False))
    is_known = np.array([pd.notna(l) and l in set(species) and l not in held for l in lab])
    k_idx = np.flatnonzero(is_known)
    tr, ca, te = (k_idx[i] for i in rp.split3(grp[k_idx], a.seed))
    log(f"fitting head on {len(tr)} clips ...")
    head = heads.LogitAdjustedLR(C=1.0).fit(X[tr], lab[tr])
    classes = head.classes_
    cidx = {c: i for i, c in enumerate(classes)}
    ca = ca[np.isin(lab[ca], classes)]
    te = te[np.isin(lab[te], classes)]
    ts = calibrate.TemperatureScaler().fit(head.logits(X[ca]), [cidx[l] for l in lab[ca]])
    P = lambda Z: ts.predict_proba(head.logits(Z)).astype(np.float32)  # noqa: E731

    # ESC-50 noise: same permutation as run_pipeline; the held-out half B was never seen by anything
    n_ids, Xn, _ = rp.pooled(a.noise)
    perm = rng.permutation(len(Xn))
    na, nb_ = perm[: len(perm) // 2], perm[len(perm) // 2:]
    from sklearn.linear_model import LogisticRegression
    bird = rng.choice(tr, min(len(tr), 4 * len(na)), replace=False)
    noise_clf = LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced").fit(
        heads.l2n(np.vstack([Xn[na], X[bird]])), np.r_[np.ones(len(na)), np.zeros(len(bird))])
    nsc = lambda Z, nonbio: np.maximum(noise_clf.predict_proba(heads.l2n(Z))[:, 1],  # noqa: E731
                                       np.nan_to_num(nonbio)).astype(np.float32)
    # stress clips (rain / chainsaw / engine mixed into 3 real recordings)
    s_ids, Xs, nbs = rp.pooled(a.stress)
    _, _, nbn = rp.pooled(a.noise)

    names = rp.common_names(cat.reset_index())
    Pte = P(X[te])
    top1 = float((Pte.argmax(1) == np.array([cidx[l] for l in lab[te]])).mean())
    ref = pd.read_parquet(ROOT / "outputs/audio/results.parquet", columns=["obs_id", "eval_set"])
    ref_ids = set(ref.loc[ref.eval_set == "known_test", "obs_id"])
    log(f"{len(classes)} classes; test {len(te)} (top-1 {top1:.4f}); same test ids as results.parquet: "
        f"{set(ids[te]) == ref_ids}")
    OUTD.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        OUTD / "audio.npz", classes=classes.astype(str),
        common=np.array([names.get(c, "") for c in classes], dtype=str),
        taxon_key=np.array([str(cat.loc[cat.label == c, "taxon_key"].dropna().astype("int64").iloc[0])
                            if cat.loc[cat.label == c, "taxon_key"].notna().any() else "" for c in classes]),
        test_ids=ids[te].astype(str), test_lab=lab[te].astype(str), P_test=Pte,
        cal_ids=ids[ca].astype(str), cal_lab=lab[ca].astype(str), P_cal=P(X[ca]),
        train_ids=ids[tr].astype(str),
        noise_ids=n_ids[nb_].astype(str), P_noise=P(Xn[nb_]),
        stress_ids=s_ids.astype(str), P_stress=P(Xs),
        ns_test=nsc(X[te], nb[te]), ns_cal=nsc(X[ca], nb[ca]), ns_noise=nsc(Xn[nb_], nbn[nb_]),
        ns_stress=nsc(Xs, nbs),
        temperature=np.float32(ts.T_), top1_check=np.float32(top1))
    log("wrote", OUTD / "audio.npz")


# ====================================================================== stage 2: GBIF photos
def _get(sess, url, params=None, tries=7, stream=False):
    import requests
    for i in range(tries):
        try:
            r = sess.get(url, params=params, timeout=30, stream=stream)
            if r.status_code == 200:
                return r
            if r.status_code in (404, 410):
                return None
        except requests.RequestException as e:
            err = e
        time.sleep(min(60, 2 ** i))
    log("giving up on", url, params or "")
    return None


def _occurrences(sess, key, name, want):
    """Yield (gbifID, image url, licence, references, dataset) for CC-licensed still images, best sources first."""
    tries = [dict(datasetKey=INAT, year="2024,2026"), dict(datasetKey=INAT), {}]
    seen = set()
    for extra in tries:
        params = dict(mediaType="StillImage", limit=40, occurrenceStatus="PRESENT", **extra)
        params.update(taxonKey=key) if key else params.update(scientificName=name)
        r = _get(sess, "https://api.gbif.org/v1/occurrence/search", params)
        if r is None:
            continue
        for o in r.json().get("results", []):
            gid = o.get("gbifID") or o.get("key")
            if gid in seen:
                continue
            for m in o.get("media", []):
                lic = (m.get("license") or o.get("license") or "")
                url = m.get("identifier")
                if m.get("type") != "StillImage" or not url or "creativecommons" not in lic.lower():
                    continue
                if "inaturalist" in url and "/original." in url:
                    url = url.replace("/original.", "/medium.")      # ~500 px, saves bandwidth
                seen.add(gid)
                yield dict(gbif_id=str(gid), url=url, license=lic, source=o.get("references") or
                           f"https://www.gbif.org/occurrence/{gid}", dataset=o.get("datasetName", ""),
                           rights_holder=m.get("rightsHolder") or m.get("creator") or "")
                break


def stage_fetch(a):
    import io
    import threading
    from concurrent.futures import ThreadPoolExecutor

    import requests
    from PIL import Image

    d = np.load(OUTD / "audio.npz")
    classes, keys = d["classes"], d["taxon_key"]
    IMGD.mkdir(parents=True, exist_ok=True)
    done = pd.read_csv(MANIFEST) if MANIFEST.exists() else pd.DataFrame(columns=["species"])
    have = done["species"].value_counts().to_dict()
    lock = threading.Lock()
    new = not MANIFEST.exists()
    fh = open(MANIFEST, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(fh, ["species", "file", "gbif_id", "license", "rights_holder", "dataset", "source", "url",
                            "bytes"])
    if new:
        w.writeheader()

    def one(i):
        sp, key = classes[i], keys[i]
        n = have.get(sp, 0)
        if n >= a.per_species:
            return n
        sess = requests.Session()
        sess.headers["User-Agent"] = "canopy-eval/0.1 (research script)"
        if not key:
            m = _get(sess, "https://api.gbif.org/v1/species/match", dict(name=sp))
            key = str(m.json().get("usageKey", "")) if m is not None else ""
        sdir = IMGD / safe(sp)
        sdir.mkdir(exist_ok=True)
        got = {p.stem for p in sdir.glob("*.jpg")}
        for oc in _occurrences(sess, key, sp, a.per_species):
            if n >= a.per_species:
                break
            if oc["gbif_id"] in got:
                continue
            r = _get(sess, oc["url"], tries=4)
            if r is None:
                continue
            try:
                im = Image.open(io.BytesIO(r.content)).convert("RGB")
                im.thumbnail((512, 512))
                f = sdir / f"{oc['gbif_id']}.jpg"
                im.save(f, quality=85)
            except Exception as e:  # noqa: BLE001
                log("bad image", oc["url"], e)
                continue
            n += 1
            with lock:
                w.writerow(dict(species=sp, file=str(f.relative_to(ROOT)).replace("\\", "/"),
                                bytes=f.stat().st_size, **oc))
                fh.flush()
        log(f"{sp}: {n} photos")
        return n

    with ThreadPoolExecutor(a.workers) as ex:
        counts = list(ex.map(one, range(len(classes))))
    fh.close()
    m = pd.read_csv(MANIFEST)
    log(f"done: {len(m)} photos, {m.species.nunique()}/{len(classes)} species, {m.bytes.sum() / 1e6:.1f} MB; "
        f"species with <2 photos: {sum(c < 2 for c in counts)}")


# ====================================================================== stage 3: BioCLIP 2 zero-shot
def stage_image(a):
    import torch
    import open_clip
    from PIL import Image, ImageFilter
    from canopy import image as cimg

    d = np.load(OUTD / "audio.npz")
    classes, common = d["classes"], d["common"]
    m = pd.read_csv(MANIFEST)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model, _, pre = open_clip.create_model_and_transforms(a.bioclip)
    tok = open_clip.get_tokenizer(a.bioclip)
    model = model.to(dev).eval()
    amp = torch.autocast(dev, dtype=torch.float16, enabled=dev == "cuda")
    prompts = [cimg.make_prompt(s, c) for s, c in zip(classes, common)]

    def retry(fn):
        for i in range(30):
            try:
                return fn()
            except torch.cuda.OutOfMemoryError:
                torch.cuda.empty_cache()
                log("CUDA OOM (GPU shared) - waiting 30 s")
                time.sleep(30)
        raise RuntimeError("GPU never freed")

    with torch.no_grad(), amp:
        text = retry(lambda: torch.nn.functional.normalize(model.encode_text(tok(prompts).to(dev)).float(), dim=-1))
        variants = {"clean": lambda im: im,
                    "blur": lambda im: im.filter(ImageFilter.GaussianBlur(a.blur)),
                    "lowres": lambda im: im.resize((24, 24 * im.height // max(im.width, 1) or 1)).resize(im.size)}
        sims = {}
        for v, fn in variants.items():
            out = []
            for s in range(0, len(m), a.batch):
                ims = [fn(Image.open(ROOT / f).convert("RGB")) for f in m.file[s:s + a.batch]]
                x = torch.stack([pre(im) for im in ims]).to(dev)
                f = retry(lambda: torch.nn.functional.normalize(model.encode_image(x).float(), dim=-1))
                out.append((f @ text.T).cpu().numpy())
            sims[v] = np.concatenate(out).astype(np.float32)
            log(f"{v}: zero-shot top-1 {(sims[v].argmax(1) == pd.Index(classes).get_indexer(m.species)).mean():.3f}")
    scale = float(model.logit_scale.exp())
    np.savez_compressed(OUTD / "image.npz", files=m.file.to_numpy(str), species=m.species.to_numpy(str),
                        scale=np.float32(scale), prompts=np.array(prompts), **{f"S_{k}": v for k, v in sims.items()})
    log("wrote", OUTD / "image.npz", "logit scale", scale)


# ====================================================================== stage 4: evaluation
def softmax(z):
    z = z - z.max(1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(1, keepdims=True)


def topk(P, y, k):
    return float((np.argsort(-P, 1)[:, :k] == y[:, None]).any(1).mean()) if len(y) else float("nan")


def fuse_mat(Pa, Pi, classes, wa=1.0, wi=1.0):
    """Row-wise canopy.fusion.fuse. Pa / Pi rows may be None (modality missing)."""
    from canopy.fusion import fuse
    out = np.zeros((len(Pa), len(classes)), np.float64)
    for r in range(len(Pa)):
        dicts = {"audio": None if Pa[r] is None else dict(zip(classes, Pa[r])),
                 "image": None if Pi[r] is None else dict(zip(classes, Pi[r]))}
        f = fuse(dicts, weights={"audio": wa, "image": wi})
        out[r] = [f[c] for c in classes]
    return out


def stage_eval(a):
    from sklearn.metrics import roc_auc_score
    from canopy.fusion import conflict, ds_conflict

    A = np.load(OUTD / "audio.npz")
    I = np.load(OUTD / "image.npz")
    classes = A["classes"]
    cidx = {c: i for i, c in enumerate(classes)}
    scale = float(I["scale"])
    Pimg = {k[2:]: softmax(scale * I[k]) for k in I.files if k.startswith("S_")}
    sp = I["species"]
    files = I["files"]
    # photo split: first photo per species (sorted by file name) = calibration, rest = test
    order = pd.DataFrame({"sp": sp, "f": files}).reset_index().sort_values(["sp", "f"])
    is_cal = np.zeros(len(sp), bool)
    is_cal[order.groupby("sp").head(1)["index"].to_numpy()] = True
    # species need >= 2 photos (one cal, one test)
    counts = pd.Series(sp).value_counts()
    usable = set(counts[counts >= 2].index)
    photos_test = {s: np.flatnonzero((sp == s) & ~is_cal) for s in usable}
    photos_cal = {s: np.flatnonzero((sp == s) & is_cal) for s in usable}

    def pair(ids, labs, P, pool, seed):
        r = np.random.default_rng(seed)
        keep = np.array([bool(l in pool and len(pool[l])) for l in labs], dtype=bool)
        pi = np.array([r.choice(pool[l]) for l in labs[keep]])
        return P[keep], pi, np.array([cidx[l] for l in labs[keep]]), keep

    T_NOISE = 0.5   # calibrate.Thresholds.t_noise: the pipeline routes such clips to the "noise" bucket

    def gate(Pa, ns):
        """Audio the pipeline's own noise detector rejects is treated as a missing modality."""
        return [None if n >= T_NOISE else p for p, n in zip(Pa, ns)]

    # ---------------- tune image weight on the calibration split (audio cal clips x calibration photos)
    Pa_c, pi_c, y_c, _ = pair(A["cal_ids"], A["cal_lab"], A["P_cal"], photos_cal, a.seed)
    grid = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.25, 1.5, 2.0]
    cal_curve = {}
    for wi in grid:
        F = fuse_mat(list(Pa_c), list(Pimg["clean"][pi_c]), classes, 1.0, wi)
        cal_curve[wi] = (topk(F, y_c, 1), float(-np.log(F[np.arange(len(y_c)), y_c] + 1e-12).mean()))
    w_img = max(grid, key=lambda w: (round(cal_curve[w][0], 4), -cal_curve[w][1]))
    log("cal curve (top1, nll):", {k: tuple(round(x, 4) for x in v) for k, v in cal_curve.items()}, "-> w_img", w_img)

    # ---------------- main test: matched pairs, several pairing seeds
    def run(seed, img_var="clean", audio_override=None):
        Pa, pi, y, keep = pair(A["test_ids"], A["test_lab"], A["P_test"], photos_test, seed)
        ns = A["ns_test"][keep]
        if audio_override is not None:
            Pa, ns = audio_override(len(y), seed)
        Pi = Pimg[img_var][pi]
        F = fuse_mat(list(Pa), list(Pi), classes, 1.0, w_img)
        F1 = fuse_mat(list(Pa), list(Pi), classes, 1.0, 1.0)
        Fg = fuse_mat(gate(Pa, ns), list(Pi), classes, 1.0, w_img)
        return dict(Pa=Pa, Pi=Pi, F=F, F1=F1, Fg=Fg, y=y, pi=pi, ns=ns)

    def metr(R):
        y = R["y"]
        return {"n_pairs": int(len(y)),
                "audio_only": {"top1": topk(R["Pa"], y, 1), "top5": topk(R["Pa"], y, 5)},
                "image_only": {"top1": topk(R["Pi"], y, 1), "top5": topk(R["Pi"], y, 5)},
                "fused": {"top1": topk(R["F"], y, 1), "top5": topk(R["F"], y, 5)},
                "fused_equal_weights": {"top1": topk(R["F1"], y, 1), "top5": topk(R["F1"], y, 5)},
                "fused_noise_gated": {"top1": topk(R["Fg"], y, 1), "top5": topk(R["Fg"], y, 5),
                                      "audio_dropped_frac": float((R["ns"] >= T_NOISE).mean())}}

    seeds = list(range(a.seed, a.seed + a.n_pairings))
    runs = [run(s) for s in seeds]
    per_seed = [metr(R) for R in runs]

    def agg(key, sub):
        v = np.array([m[key][sub] for m in per_seed])
        return {"mean": float(v.mean()), "std": float(v.std())}

    main = {"n_pairs": per_seed[0]["n_pairs"], "n_pairing_seeds": len(seeds),
            **{k: {s: agg(k, s) for s in ("top1", "top5")}
               for k in ("audio_only", "image_only", "fused", "fused_equal_weights", "fused_noise_gated")}}
    # paired bootstrap (seed 0 pairing): fused - best single
    R0 = runs[0]
    best = "audio_only" if per_seed[0]["audio_only"]["top1"] >= per_seed[0]["image_only"]["top1"] else "image_only"
    cb = (R0["Pa"] if best == "audio_only" else R0["Pi"]).argmax(1) == R0["y"]
    cf = R0["F"].argmax(1) == R0["y"]
    bs = np.random.default_rng(1)
    diffs = [(cf[ix].mean() - cb[ix].mean()) for ix in (bs.integers(0, len(cf), len(cf)) for _ in range(2000))]
    main["fused_minus_best_single_top1"] = {"best_single": best, "delta": float(cf.mean() - cb.mean()),
                                            "ci95": [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))]}
    # photos-only accuracy over every test photo (not weighted by clip counts)
    tp = np.concatenate(list(photos_test.values()))
    y_tp = np.array([cidx[s] for s in sp[tp]])
    photo_level = {v: {"top1": topk(Pimg[v][tp], y_tp, 1), "top5": topk(Pimg[v][tp], y_tp, 5)} for v in Pimg}

    # ---------------- missing modality: fuse() with one modality absent must equal that modality exactly
    y = R0["y"]
    Fa = fuse_mat(list(R0["Pa"]), [None] * len(y), classes, 1.0, w_img)
    Fi = fuse_mat([None] * len(y), list(R0["Pi"]), classes, 1.0, w_img)
    Fi1 = fuse_mat([None] * len(y), list(R0["Pi"]), classes, 1.0, 1.0)
    missing = {
        "image_missing": {"top1": topk(Fa, y, 1), "top5": topk(Fa, y, 5),
                          "max_abs_diff_vs_audio_only": float(np.abs(Fa - R0["Pa"]).max())},
        "audio_missing": {"top1": topk(Fi, y, 1), "top5": topk(Fi, y, 5),
                          "same_argmax_as_image_only": float((Fi.argmax(1) == R0["Pi"].argmax(1)).mean()),
                          "max_abs_diff_vs_image_only_at_w1": float(np.abs(Fi1 - R0["Pi"]).max()),
                          "note": f"with w_img={w_img} the image distribution is rescaled (w>1 sharpens) but its "
                                  "ranking, hence top-k, is unchanged"},
    }
    from canopy.fusion import fuse as _fuse
    missing["both_missing_returns_empty"] = _fuse({"audio": None, "image": None}) == {}

    # ---------------- degraded modalities
    Pn = A["P_noise"]

    def noise_audio(n, seed):
        ix = np.random.default_rng(seed + 100).integers(0, len(Pn), n)
        return Pn[ix], A["ns_noise"][ix]

    Rn = run(a.seed, audio_override=noise_audio)
    Rb = run(a.seed, img_var="blur")
    Rl = run(a.seed, img_var="lowres")
    low = R0["Pa"].max(1) < 0.5
    Rlow = {k: (v[low] if isinstance(v, np.ndarray) and len(v) == len(low) else v) for k, v in R0.items()}
    degraded = {
        "audio_replaced_by_esc50_noise": {**metr(Rn), "note": "audio = held-out ESC-50 non-animal clip (rain, "
                                          "engine, chainsaw, wind ...), photo = correct species"},
        "audio_low_confidence_subset": {**metr(Rlow), "note": "test pairs whose audio max-prob < 0.5"},
        "image_gaussian_blur": {**metr(Rb), "note": f"photo blurred with GaussianBlur(radius={a.blur}) at <=512 px"},
        "image_24px_lowres": {**metr(Rl), "note": "photo down-sampled to 24 px wide and back up"},
    }
    # stress clips: real recordings with rain / chainsaw / engine mixed in (run_pipeline's stress set)
    cat = pd.read_parquet(ROOT / "data/catalog.parquet", columns=["obs_id", "label"])
    xc = {o.split("/")[-1].split(".")[0]: l for o, l in zip(cat.obs_id, cat.label)}
    st = []
    r = np.random.default_rng(a.seed)
    train_xc = {t.split("/")[-1].split(".")[0] for t in A["train_ids"]}
    for sid, pa, ns_s in zip(A["stress_ids"], A["P_stress"], A["ns_stress"]):
        tag = sid.split(":", 1)[1]
        cond, src = tag.split("__", 1)
        src = src.split(".")[0]
        lab = xc.get(src)
        if lab not in cidx or lab not in photos_test:
            continue
        pi = Pimg["clean"][r.choice(photos_test[lab])]
        f = fuse_mat([pa], [pi], classes, 1.0, w_img)[0]
        g = fuse_mat(gate([pa], [ns_s]), [pi], classes, 1.0, w_img)[0]
        yy = cidx[lab]
        st.append(dict(clip=tag, condition=cond, species=lab, source_clip_in_audio_train=src in train_xc,
                       audio_correct=bool(pa.argmax() == yy), audio_conf=float(pa.max()),
                       image_correct=bool(pi.argmax() == yy), fused_correct=bool(f.argmax() == yy),
                       noise_score=float(ns_s), gated_fused_correct=bool(g.argmax() == yy),
                       fused_p_true=float(f[yy])))
    degraded["stress_clips"] = st

    # ---------------- conflict detection: matched vs deliberately mismatched pairs
    rr = np.random.default_rng(a.seed + 7)
    labs_t = np.array([classes[i] for i in y])
    other = np.array([rr.choice([s for s in photos_test if s != l]) for l in labs_t])
    pi_mis = np.array([rr.choice(photos_test[s]) for s in other])
    Pi_mis = Pimg["clean"][pi_mis]

    def conf_stats(Pa, Pi, thr=0.6):
        flags = np.array([conflict(classes[pa.argmax()], pa.max(), classes[p.argmax()], p.max(), thr)
                          for pa, p in zip(Pa, Pi)])
        ds = np.array([ds_conflict(dict(zip(classes, pa)), dict(zip(classes, p))) for pa, p in zip(Pa, Pi)])
        return flags, ds

    fm, dm = conf_stats(R0["Pa"], R0["Pi"])
    fx, dx = conf_stats(R0["Pa"], Pi_mis)
    conf_rep = {"threshold": 0.6, "n_matched": int(len(fm)), "n_mismatched": int(len(fx)),
                "conflict_rate_matched": float(fm.mean()), "conflict_rate_mismatched": float(fx.mean()),
                "ds_conflict_mean_matched": float(dm.mean()), "ds_conflict_mean_mismatched": float(dx.mean()),
                "ds_conflict_auroc_mismatch_vs_match": float(roc_auc_score(np.r_[np.zeros(len(dm)), np.ones(len(dx))],
                                                                         np.r_[dm, dx]))}
    for thr in (0.3, 0.5, 0.8):
        a1, _ = conf_stats(R0["Pa"], R0["Pi"], thr)
        b1, _ = conf_stats(R0["Pa"], Pi_mis, thr)
        conf_rep[f"at_thr_{thr}"] = {"matched": float(a1.mean()), "mismatched": float(b1.mean())}

    rep = {
        "method": "synthetic pairing: each held-out audio clip (run_pipeline known_test split) paired with a random "
                  "held-out GBIF/iNaturalist photo of the same species; BioCLIP 2 zero-shot over the same label space; "
                  "canopy.fusion.fuse log-linear pooling; image weight tuned on audio cal split x calibration photos",
        "label_space": int(len(classes)), "species_with_test_photos": len(photos_test),
        "n_photos": int(len(sp)), "n_test_photos": int(len(tp)),
        "audio_temperature": float(A["temperature"]), "image_logit_scale": scale,
        "weights": {"audio": 1.0, "image": w_img}, "cal_curve_image_weight": {str(k): v for k, v in cal_curve.items()},
        "n_cal_pairs": int(len(y_c)),
        "matched": main, "per_pairing_seed": per_seed, "image_photo_level": photo_level,
        "missing_modality": missing, "degraded_modality": degraded, "conflict": conf_rep,
    }
    REPORT.write_text(json.dumps(rep, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    log("wrote", REPORT)
    print(json.dumps({"matched": main, "conflict": conf_rep,
                      "degraded": {k: v for k, v in degraded.items() if k != "stress_clips"},
                      "missing": missing}, indent=1, default=str))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["audio", "fetch", "image", "eval"])
    ap.add_argument("--train", default=str(ROOT / "outputs/perch_full/perch_train.parquet"))
    ap.add_argument("--noise", default=str(ROOT / "outputs/perch_full/perch_esc50.parquet"))
    ap.add_argument("--stress", default=str(ROOT / "outputs/perch_local/perch_stress.parquet"))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-species", type=int, default=5)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--bioclip", default="hf-hub:imageomics/bioclip-2")
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--blur", type=float, default=8.0)
    ap.add_argument("--n-pairings", type=int, default=10)
    a = ap.parse_args()
    {"audio": stage_audio, "fetch": stage_fetch, "image": stage_image, "eval": stage_eval}[a.stage](a)


if __name__ == "__main__":
    main()
