"""Compare BioCLIP 2 vs DINOv3 ViT-L/16 crop embeddings for clustering (canopy.cluster, identical settings).

Embeds the same MegaDetector crops BioCLIP used (outputs/bioclip_cct_dev.parquet), clusters with PCA->UMAP->HDBSCAN,
reports DBCV, ARI vs CCT gold class, n clusters, % clustered, kNN top-1 (leave-one-out cosine).
  .venv-img\\Scripts\\python.exe scripts\\compare_image_embeddings.py
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from canopy import cluster  # noqa: E402
from canopy.image import crops_from_df, embed_dinov3  # noqa: E402
try:
    import torch
except ImportError:
    torch = None
from sklearn.metrics import adjusted_rand_score

def l2(x): return x / np.linalg.norm(x, axis=1, keepdims=True)

def knn1(X, y):
    S = l2(X) @ l2(X).T; np.fill_diagonal(S, -9)
    return float((y[S.argmax(1)] == y).mean())

def evaluate(X, y, seeds=(0, 1, 2)):
    out = []
    for s in seeds:
        Z = cluster.reduce(X, seed=s)
        lab, _ = cluster.cluster(Z, min_cluster_size=8)
        m = lab >= 0
        out.append(dict(dbcv=cluster.dbcv(Z, lab), ari=adjusted_rand_score(y, lab),
                        n_clusters=int(lab.max() + 1), frac_clustered=float(m.mean())))
    return {k: float(np.nanmean([o[k] for o in out])) for k in out[0]}

def main():
    dev = pd.read_parquet(ROOT / "outputs/bioclip_cct_dev.parquet")
    meta = json.load(open(ROOT / "data/cct/cct_subset.json"))
    cats = {c["id"]: c["name"] for c in meta["categories"]}
    gold = {}
    for a in meta["annotations"]:
        gold.setdefault(f"cct:{a['image_id']}", set()).add(cats[a["category_id"]])
    df = dev[(~dev.is_blank) & (~dev.is_noise)].reset_index(drop=True)
    df["gold"] = [sorted(gold.get(o, []))[0] if len(gold.get(o, [])) == 1 else None for o in df.obs_id]
    df = df[df.gold.notna()].reset_index(drop=True)
    print(len(df), "crops,", df.gold.nunique(), "classes")
    Xb = np.stack(df.emb.to_numpy()).astype(np.float32)
    cache = ROOT / "outputs/dinov3_cct_dev.npy"
    if cache.exists() and len(np.load(cache)) == len(df):
        Xd = np.load(cache)
    else:   # needs the torch/timm env (.venv-img); clustering below needs umap (main env) -> run twice if split
        Xd = embed_dinov3(crops_from_df(df), device="cuda" if torch and torch.cuda.is_available() else "cpu")
        np.save(cache, Xd)
    y = df.gold.to_numpy()
    res = {}
    classes = np.array(sorted(set(y)))
    rng = np.random.default_rng(0)
    held = set(rng.choice(classes, max(3, int(round(0.2 * len(classes)))), replace=False))
    hm = np.array([c in held for c in y])
    draws = [np.array([c in set(np.random.default_rng(d).choice(classes, len(held), replace=False)) for c in y])
             for d in range(20)]
    for name, X in (("BioCLIP 2", Xb), ("DINOv3 ViT-L/16", Xd)):
        res[name] = {"all_classes": evaluate(X, y), "heldout_classes": evaluate(X[hm], y[hm]),
                     "heldout_20_draws": {k: float(np.nanmean([evaluate(X[m], y[m], seeds=(0,))[k] for m in draws if m.sum() >= 16]))
                                          for k in ("dbcv", "ari", "n_clusters", "frac_clustered")},
                     "knn_top1": knn1(X, y)}
        res[name]["all_classes"]["knn_top1"] = res[name]["knn_top1"]
    res["heldout"] = sorted(held)
    print(json.dumps(res, indent=1))
    json.dump(res, open(ROOT / "outputs/image_embedding_compare.json", "w"), indent=1)

if __name__ == "__main__":
    main()
