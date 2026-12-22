"""Camera-trap pipeline: MegaDetector crops -> BioCLIP 2 embeddings + zero-shot species scores.

Runs on the laptop GPU or on Kaggle (device auto-detected, all paths are arguments).

Output parquet (one row per crop; same convention as perch: obs_id + `emb` float16 list, so
canopy.heads.load_windows works):
  obs_id "cct:<image id>", crop_idx, bbox [x,y,w,h] (normalised), det_conf, det_category (animal|person|vehicle|none),
  is_blank (image has no animal box >= conf; the row then holds the whole-image embedding, crop_idx = -1),
  is_noise (person / vehicle crop), seq_id, path, emb, top5_label, top5_p, top5_common
Also writes <out>.labels.json (label set) and <out>.run_info.json (timings, accuracy).

Example (local):
  .venv-img\\Scripts\\python.exe kaggle\\image_embed\\embed_images.py --dev-cct
"""
import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
for cand in (HERE.parent.parent, HERE, Path("/kaggle/working"), Path("/kaggle/input/canopy")):
    if (cand / "canopy" / "image.py").exists():
        sys.path.insert(0, str(cand))
        break
from canopy import image as cimg  # noqa: E402

TEXT = HERE.parent.parent / "weights/image_text.npz"
CAT = {"1": "animal", "2": "person", "3": "vehicle"}


def parse():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", help="image root dir (files found recursively if --meta not given)")
    ap.add_argument("--meta", help="COCO camera-traps json (images[].file_name, id, seq_id)")
    ap.add_argument("--prefix", default="cct", help="obs_id prefix")
    ap.add_argument("--labels", default=None, help="CSV of scientific+common names (default: Nilgiris checklist)")
    ap.add_argument("--groups", default=",".join(cimg.NILGIRIS_GROUPS))
    ap.add_argument("--dev-cct", action="store_true",
                    help="local dev: use data/cct paths, add CCT species to the label set, report accuracy")
    ap.add_argument("--out", default=None, help="output parquet (default outputs/bioclip_<name>.parquet)")
    ap.add_argument("--name", default="cct_dev")
    ap.add_argument("--md-model", default="MDV1000-REDWOOD", help="MegaDetector name or .pt path (MDV5A fallback)")
    ap.add_argument("--bioclip", default="hf-hub:imageomics/bioclip-2")
    ap.add_argument("--conf", type=float, default=0.2)
    ap.add_argument("--pad", type=float, default=0.10)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--workers", type=int, default=4, help="image-decoding threads")
    ap.add_argument("--max-images", type=int, default=0)
    ap.add_argument("--device", default="auto")
    ap.add_argument("--robust", action="store_true",
                    help="score 4 views per animal with 4 prompts per species and a light local-abundance prior "
                         "(label CSV needs the columns in weights/image_labels.csv)")
    ap.add_argument("--save-text", action="store_true", help="store the species-name embeddings in weights/")
    return ap.parse_args()


def list_items(a):
    """-> list of dict(obs_id, path, seq_id, gold)"""
    items = []
    if a.meta:
        d = json.load(open(a.meta))
        cats = {c["id"]: c["name"] for c in d.get("categories", [])}
        gold = {}
        for an in d.get("annotations", []):
            gold.setdefault(an["image_id"], set()).add(cats.get(an["category_id"]))
        root = Path(a.images)
        for im in d["images"]:
            seq = im.get("seq_id") or (im.get("extra") or {}).get("seq_id")
            items.append(dict(obs_id=f"{a.prefix}:{im['id']}", path=str(root / im["file_name"]), seq_id=seq,
                              gold=sorted(g for g in gold.get(im["id"], []) if g)))
    else:
        for p in sorted(Path(a.images).rglob("*")):
            if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"):
                items.append(dict(obs_id=f"{a.prefix}:{p.stem}", path=str(p), seq_id=None, gold=[]))
    if a.max_images:
        items = items[:a.max_images]
    return items


def crop_box(im, bbox, pad):
    W, H = im.size
    x, y, w, h = bbox
    px, py = w * pad, h * pad
    x0, y0 = max(0, int((x - px) * W)), max(0, int((y - py) * H))
    x1, y1 = min(W, int((x + w + px) * W)), min(H, int((y + h + py) * H))
    if x1 - x0 < 2 or y1 - y0 < 2:
        return im
    return im.crop((x0, y0, x1, y1))


def small(im, side=448):
    im = im.copy()
    im.thumbnail((side, side))
    return im


def text_key(prompt_sets, model_name):
    return hashlib.sha256(json.dumps([model_name, prompt_sets], ensure_ascii=False).encode()).hexdigest()


def saved_text(prompt_sets, model_name):
    """Species-name embeddings shipped with the repo, used only if they were made from exactly these prompts."""
    if not TEXT.exists():
        return None
    with np.load(TEXT, allow_pickle=False) as z:
        if str(z["key"]) != text_key(prompt_sets, model_name):
            return None
        t = z["text"].astype(np.float32)
    return t / np.linalg.norm(t, axis=1, keepdims=True)


def main():
    a = parse()
    dev = ("cuda" if torch.cuda.is_available() else "cpu") if a.device == "auto" else a.device
    root = HERE.parent.parent
    if a.dev_cct:
        a.images = a.images or str(root / "data/cct/images")
        a.meta = a.meta or str(root / "data/cct/cct_subset.json")
    a.labels = a.labels or str(root / "data/gbif/nilgiris_checklist.csv")
    out = Path(a.out or (root / "outputs" / f"bioclip_{a.name}.parquet"))
    out.parent.mkdir(parents=True, exist_ok=True)
    print("device:", dev, "|", torch.cuda.get_device_name(0) if dev == "cuda" else "")

    # ---- label set
    lab = cimg.load_label_table(a.labels, tuple(g for g in a.groups.split(",") if g))
    if a.dev_cct:
        lab = pd.concat([lab, cimg.cct_label_table()], ignore_index=True).drop_duplicates("scientific")
    prompts = [cimg.make_prompt(s, c) for s, c in zip(lab.scientific, lab.common)]
    prompt_sets, prior = [prompts], None
    if a.robust:
        lab = pd.read_csv(a.labels)
        prompt_sets = cimg.prompt_sets(lab)
        prior = torch.tensor(0.25 * np.log1p(lab.n_records.fillna(0).to_numpy(np.float32)), device=dev)
    print(f"label set: {len(lab)} species ({lab.group.value_counts().to_dict()})")

    items = list_items(a)
    print(f"{len(items)} images")

    # ---- models
    t0 = time.time()
    from megadetector.detection import run_detector
    try:
        det = run_detector.load_detector(a.md_model)
    except Exception as e:
        print("MegaDetector", a.md_model, "failed:", e, "-> MDV5A")
        det = run_detector.load_detector("MDV5A")
    import open_clip
    model, _, preprocess = open_clip.create_model_and_transforms(a.bioclip)
    tok = open_clip.get_tokenizer(a.bioclip)
    model = model.to(dev).eval()
    amp = torch.autocast(dev, dtype=torch.float16, enabled=(dev == "cuda"))
    t_load = time.time() - t0
    print(f"models loaded in {t_load:.0f}s")

    text = saved_text(prompt_sets, a.bioclip)
    if text is not None:
        text = torch.tensor(text, device=dev)
    else:
        print("reading the species names (several minutes without a GPU)", flush=True)
        with torch.no_grad(), amp:
            text = 0
            for ps in prompt_sets:
                tf = [torch.nn.functional.normalize(model.encode_text(tok(ps[i:i + 256]).to(dev)).float(), dim=-1)
                      for i in range(0, len(ps), 256)]
                text = text + torch.cat(tf)
            text = torch.nn.functional.normalize(text, dim=-1)
        if a.save_text:
            np.savez_compressed(TEXT, key=text_key(prompt_sets, a.bioclip), text=text.cpu().numpy().astype(np.float16))
    scale = float(model.logit_scale.exp()) if hasattr(model, "logit_scale") else 100.0
    sci, com = lab.scientific.to_numpy(), lab.common.fillna("").to_numpy()

    # ---- pass 1: detection (decode images in a thread pool)
    t1 = time.time()
    rows, crops, views = [], [], []   # crops: PIL images aligned with rows; views: extra framings (--robust)

    def load(it):
        try:
            return ImageOps.exif_transpose(Image.open(it["path"])).convert("RGB")
        except Exception as e:
            print("skip", it["path"], e)
            return None

    with ThreadPoolExecutor(a.workers) as ex:
        for n, (it, im) in enumerate(zip(items, ex.map(load, items))):
            if im is None:
                continue
            try:
                r = det.generate_detections_one_image(im, image_id=it["obs_id"], detection_threshold=a.conf)
            except Exception as e:  # one odd photo must not stop the run
                print("detector failed on", it["path"], e)
                r = {}
            dets = [d for d in r.get("detections") or [] if d["conf"] >= a.conf]
            animals = [d for d in dets if d["category"] == "1"]
            others = [d for d in dets if d["category"] != "1"]
            blank = len(animals) == 0
            base = dict(obs_id=it["obs_id"], seq_id=it["seq_id"], path=it["path"], is_blank=blank, gold=it["gold"])
            if blank and not others:
                rows.append(dict(base, crop_idx=-1, bbox=[0., 0., 1., 1.], det_conf=float(r.get("max_detection_conf") or 0.0),
                                 det_category="none", is_noise=True))
                crops.append(im.copy())
                views.append([ImageOps.mirror(im)])
            for k, d in enumerate(sorted(animals + others, key=lambda d: -d["conf"])):
                rows.append(dict(base, crop_idx=k, bbox=[float(v) for v in d["bbox"]], det_conf=float(d["conf"]),
                                 det_category=CAT.get(d["category"], d["category"]), is_noise=d["category"] != "1"))
                crops.append(crop_box(im, d["bbox"], a.pad))
                views.append([ImageOps.mirror(crops[-1]), crop_box(im, d["bbox"], 0.35), small(im)] if a.robust else [])
            if (n + 1) % 50 == 0:
                print(f"  detect {n + 1}/{len(items)}  {(n + 1) / (time.time() - t1):.1f} img/s", flush=True)
    t_det = time.time() - t1

    # ---- pass 2: BioCLIP embeddings + zero-shot
    t2 = time.time()
    embs, top_i, top_p = [], [], []
    with torch.no_grad(), amp:
        for i in range(0, len(crops), a.batch):
            x = torch.stack([preprocess(c) for c in crops[i:i + a.batch]]).to(dev)
            f = torch.nn.functional.normalize(model.encode_image(x).float(), dim=-1)
            z = f
            if a.robust:
                batch = views[i:i + a.batch]
                owner = [k for k, vs in enumerate(batch) for _ in vs]
                v = torch.stack([preprocess(c) for vs in batch for c in vs])
                v = torch.cat([torch.nn.functional.normalize(model.encode_image(v[j:j + a.batch].to(dev)).float(), dim=-1)
                               for j in range(0, len(v), a.batch)])
                z = torch.nn.functional.normalize(f.index_add(0, torch.tensor(owner, device=dev), v), dim=-1)
            logits = scale * z @ text.T
            p = (logits if prior is None else logits + prior).softmax(-1)
            pv, pi = p.topk(min(5, p.shape[1]), dim=-1)
            embs.append(f.cpu().numpy().astype(np.float16)); top_i.append(pi.cpu().numpy()); top_p.append(pv.cpu().numpy())
    if dev == "cuda":
        torch.cuda.synchronize()
    t_emb = time.time() - t2
    E, TI, TP = np.concatenate(embs), np.concatenate(top_i), np.concatenate(top_p)

    df = pd.DataFrame(rows)
    gold = df.pop("gold")
    df["emb"] = list(map(lambda v: v.tolist(), E))
    df["top5_label"] = [list(sci[i]) for i in TI]
    df["top5_common"] = [list(com[i]) for i in TI]
    df["top5_p"] = [p.astype(np.float32).tolist() for p in TP]
    df.to_parquet(out, index=False)
    lab.to_json(out.with_suffix(".labels.json"), orient="records", indent=1)

    total = time.time() - t1
    info = dict(device=dev, n_images=len(items), n_rows=len(df), n_blank_images=int(df[df.is_blank].obs_id.nunique()),
                n_animal_crops=int((df.det_category == "animal").sum()), n_noise_rows=int(df.is_noise.sum()),
                n_labels=len(lab), md_model=a.md_model, bioclip=a.bioclip, conf=a.conf, pad=a.pad,
                t_model_load_s=round(t_load, 1), t_detect_s=round(t_det, 1), t_embed_s=round(t_emb, 1),
                t_total_s=round(total, 1), images_per_s=round(len(items) / total, 2),
                detect_img_per_s=round(len(items) / t_det, 2), embed_crops_per_s=round(len(crops) / t_emb, 1))

    # ---- dev accuracy vs CCT labels (image-level: highest-confidence animal crop)
    if a.dev_cct:
        df["gold"] = gold
        acc = dict(n=0, top1=0, top5=0)
        det_pos = det_neg = fp = tp = 0
        per = {}
        for oid, g in df.groupby("obs_id", sort=False):
            gl = g.gold.iloc[0]
            animal = g[g.det_category == "animal"]
            if gl == ["empty"]:
                det_neg += 1; fp += int(len(animal) > 0)
            elif gl:
                det_pos += 1; tp += int(len(animal) > 0)
            names = [n for n in gl if n in cimg.CCT_SPECIES]
            if len(names) != 1 or animal.empty:
                continue
            ok = {s for s, _ in cimg.CCT_SPECIES[names[0]]}
            top = animal.sort_values("det_conf", ascending=False).iloc[0]
            h1, h5 = top.top5_label[0] in ok, any(l in ok for l in top.top5_label)
            acc["n"] += 1; acc["top1"] += h1; acc["top5"] += h5
            q = per.setdefault(names[0], [0, 0, 0]); q[0] += 1; q[1] += h1; q[2] += h5
        info["dev_accuracy"] = dict(
            n_scored=acc["n"], top1=round(acc["top1"] / max(acc["n"], 1), 3), top5=round(acc["top5"] / max(acc["n"], 1), 3),
            per_class={k: dict(n=v[0], top1=round(v[1] / v[0], 2), top5=round(v[2] / v[0], 2)) for k, v in per.items()},
            note="zero-shot over Nilgiris checklist + CCT species; coarse CCT classes accept any listed species",
            detector_recall_nonempty=round(tp / max(det_pos, 1), 3), detector_false_pos_on_empty=round(fp / max(det_neg, 1), 3),
            n_nonempty=det_pos, n_empty=det_neg)
        # burst pooling smoke test
        ids, pooled = cimg.pool_by_seq(df.drop(columns="emb"), E.astype(np.float32))
        info["n_bursts_pooled"] = len(ids)
    json.dump(info, open(out.with_suffix(".run_info.json"), "w"), indent=1, default=str)
    print(json.dumps(info, indent=1, default=str))
    print("wrote", out)


if __name__ == "__main__":
    main()
