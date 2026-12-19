"""Camera-trap helpers (no torch import: safe to use anywhere).

* label sets / zero-shot prompts for BioCLIP 2
* CCT (Caltech Camera Traps) dev-set label mapping, used only to sanity-check accuracy
* burst pooling: average crop embeddings per seq_id
"""
from __future__ import annotations

import numpy as np
import pandas as pd

NILGIRIS_GROUPS = ("Aves", "Mammalia", "Amphibia", "Squamata")   # skip Insecta (1000 rows, not camera-trap targets)

# CCT category -> species (scientific, common) added to the label set for the *local dev test only*.
# Several CCT classes are coarse (deer, squirrel ...) so each maps to a list of acceptable species.
CCT_SPECIES: dict[str, list[tuple[str, str]]] = {
    "bobcat": [("Lynx rufus", "bobcat")],
    "coyote": [("Canis latrans", "coyote")],
    "opossum": [("Didelphis virginiana", "Virginia opossum")],
    "raccoon": [("Procyon lotor", "raccoon")],
    "dog": [("Canis lupus familiaris", "domestic dog")],
    "cat": [("Felis catus", "domestic cat")],
    "badger": [("Taxidea taxus", "American badger")],
    "cow": [("Bos taurus", "domestic cow")],
    "pig": [("Sus scrofa", "wild boar")],
    "mountain_lion": [("Puma concolor", "mountain lion")],
    "deer": [("Odocoileus hemionus", "mule deer"), ("Odocoileus virginianus", "white-tailed deer"),
             ("Cervus canadensis", "elk")],
    "squirrel": [("Otospermophilus beecheyi", "California ground squirrel"),
                 ("Sciurus griseus", "western gray squirrel"), ("Sciurus niger", "fox squirrel")],
    "rabbit": [("Sylvilagus audubonii", "desert cottontail"), ("Lepus californicus", "black-tailed jackrabbit")],
    "skunk": [("Mephitis mephitis", "striped skunk"), ("Spilogale gracilis", "western spotted skunk")],
    "fox": [("Urocyon cinereoargenteus", "gray fox"), ("Vulpes vulpes", "red fox")],
}
# CCT classes that are not scored (too coarse / not animals in the label set)
CCT_SKIP = {"empty", "car", "bird", "lizard", "rodent", "bat", "insect"}


def cct_label_table() -> pd.DataFrame:
    rows = [(s, c, "cct_dev") for v in CCT_SPECIES.values() for s, c in v]
    return pd.DataFrame(rows, columns=["scientific", "common", "group"]).drop_duplicates("scientific")


def load_label_table(path: str | None, groups=NILGIRIS_GROUPS) -> pd.DataFrame:
    """CSV -> DataFrame[scientific, common, group]. Accepts the Nilgiris checklist (label, vernacular, group)
    or a plain CSV with scientific/common columns."""
    df = pd.read_csv(path)
    sci = next(c for c in ("scientific", "label", "scientific_name") if c in df.columns)
    com = next((c for c in ("common", "vernacular", "common_name") if c in df.columns), None)
    out = pd.DataFrame({"scientific": df[sci].astype(str),
                        "common": df[com] if com else None,
                        "group": df["group"] if "group" in df.columns else "other"})
    if groups and "group" in df.columns:
        out = out[out["group"].isin(groups)]
    return out.drop_duplicates("scientific").reset_index(drop=True)


def make_prompt(scientific: str, common) -> str:
    if isinstance(common, str) and common.strip() and common.strip().lower() != scientific.lower():
        return f"a photo of {common.strip()} ({scientific})."
    return f"a photo of {scientific}."


def pool_by_seq(df: pd.DataFrame, emb: np.ndarray, seq_col: str = "seq_id",
                include_blank: bool = False, include_noise: bool = False) -> tuple[list, np.ndarray]:
    """Average (L2-normalised) crop embeddings per burst/sequence. Rows without a seq_id fall back to obs_id.
    Blank and person/vehicle rows are excluded by default. Returns (seq keys, [n_seq, D] float32)."""
    keep = np.ones(len(df), bool)
    if not include_blank and "is_blank" in df:
        keep &= ~df["is_blank"].to_numpy(bool)
    if not include_noise and "is_noise" in df:
        keep &= ~df["is_noise"].to_numpy(bool)
    key = df[seq_col].where(df[seq_col].notna(), df["obs_id"]) if seq_col in df else df["obs_id"]
    key = key[keep]
    x = emb[keep].astype(np.float32)
    x /= np.linalg.norm(x, axis=1, keepdims=True) + 1e-9
    codes, ids = pd.factorize(key)
    out = np.zeros((len(ids), x.shape[1]), np.float32)
    np.add.at(out, codes, x)
    out /= np.bincount(codes)[:, None]
    return list(ids), out
