"""Species-name normalisation against the GBIF Backbone (no API key needed).

normalise("Nilgiri Flycatcher") / ("Eumyias albicaudatus") / ("eumyias  albicaudata")
  -> canonical accepted scientific name + GBIF key + rank, cached on disk.
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

import requests

from .config import DATA

API = "https://api.gbif.org/v1"
_CACHE_PATH = DATA / "cache" / "gbif_match.json"
_lock = threading.Lock()
_cache: dict | None = None
_session = requests.Session()
_session.headers["User-Agent"] = "canopy-hackathon/0.1"


def _load() -> dict:
    global _cache
    if _cache is None:
        _cache = json.loads(_CACHE_PATH.read_text("utf-8")) if _CACHE_PATH.exists() else {}
    return _cache


def save_cache() -> None:
    with _lock:
        _CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        _CACHE_PATH.write_text(json.dumps(_load(), ensure_ascii=False, indent=0), "utf-8")


def clean(name: str) -> str:
    name = re.sub(r"[_\-]+", " ", str(name))
    name = re.sub(r"\(.*?\)", "", name)          # drop authorities in brackets
    return re.sub(r"\s+", " ", name).strip()


BACKBONE = "d7dddbf4-2cf0-4f39-9b2a-bb099caae36c"
_BINOMIAL = re.compile(r"^[A-Z][a-z]+( [a-z\-]+){0,2}$")
_VAGUE = {"KINGDOM", "PHYLUM"}
# Generic field words -> correct higher taxon (vernacular search gets these wrong).
# Extend from the organisers' label list / Adaption Improve output.
ALIASES = {
    "bird": "Aves", "birds": "Aves", "bat": "Chiroptera", "lizard": "Squamata", "snake": "Serpentes",
    "frog": "Anura", "toad": "Anura", "insect": "Insecta", "cricket": "Gryllidae", "cicada": "Cicadidae",
    "rodent": "Rodentia", "rat": "Rattus", "mouse": "Mus", "squirrel": "Sciuridae", "deer": "Cervidae",
    "monkey": "Primates", "primate": "Primates", "civet": "Viverridae", "mongoose": "Herpestidae",
    "cat": "Felis catus", "dog": "Canis familiaris", "cow": "Bos taurus", "cattle": "Bos taurus",
    "pig": "Sus scrofa", "wild boar": "Sus scrofa", "goat": "Capra hircus", "buffalo": "Bubalus bubalis",
    "rabbit": "Leporidae", "hare": "Lepus", "fox": "Vulpes", "skunk": "Mephitidae", "badger": "Taxidea taxus",
    "raccoon": "Procyon lotor", "opossum": "Didelphis virginiana", "elephant": "Elephas maximus", "gaur": "Bos gaurus",
    "tiger": "Panthera tigris", "leopard": "Panthera pardus", "sambar": "Rusa unicolor",
}


# GBIF's backbone still lists these under their old genus; IOC / eBird (and Adaption's A1 audit) use the
# current name. Applied on top of the GBIF match (taxon_key is kept), so both old and new spellings converge.
CURRENT_NAMES = {
    "Cuculus varius": "Hierococcyx varius", "Pycnonotus gularis": "Rubigula gularis",
    "Luscinia brunnea": "Larvivora brunnea", "Muscicapa latirostris": "Muscicapa dauurica",
}
# Squamata is an ORDER inside class Reptilia (GBIF's vernacular match files it as a CLASS).
RANK_FIXES = {"Squamata": {"rank": "ORDER", "class": "Reptilia", "order": "Squamata"}}


def postfix(out: dict) -> dict:
    """Apply CURRENT_NAMES / RANK_FIXES to a match result (idempotent, safe on cached/empty entries)."""
    if not out:
        return out
    out = dict(out)
    out["label"] = CURRENT_NAMES.get(out.get("label"), out.get("label"))
    out.update(RANK_FIXES.get(out.get("label"), {}))
    return out


def _vernacular(name: str) -> str | None:
    """Common name ("bobcat", "Nilgiri flycatcher") -> scientific name via GBIF vernacular search."""
    r = _session.get(f"{API}/species/search", params={
        "q": name, "qField": "VERNACULAR", "datasetKey": BACKBONE, "limit": 20}, timeout=30)
    r.raise_for_status()
    hits = [h for h in r.json().get("results", []) if h.get("kingdom") == "Animalia"
            and h.get("taxonomicStatus") in ("ACCEPTED", "DOUBTFUL") and h.get("canonicalName")]
    if not hits:
        return None
    exact = [h for h in hits if any(v.get("vernacularName", "").lower() == name.lower()
                                    for v in h.get("vernacularNames", []))]
    best = (exact or hits)[0]
    return best["canonicalName"]


def match(name: str, kingdom: str = "Animalia") -> dict:
    """Scientific or common name -> accepted GBIF taxon. Returns {} if no confident match."""
    key = f"{kingdom}|{clean(name).lower()}"
    cache = _load()
    if key in cache:
        return postfix(cache[key])
    query = clean(name)
    query = ALIASES.get(query.lower(), query)
    if not _BINOMIAL.match(query):           # looks like a common name
        query = _vernacular(query) or query
    r = _session.get(f"{API}/species/match", params={"name": query, "kingdom": kingdom}, timeout=30)
    r.raise_for_status()
    m = r.json()
    out: dict = {}
    ok = (m.get("matchType") in ("EXACT", "FUZZY") and m.get("usageKey")
          and m.get("rank") not in _VAGUE and (m.get("confidence") or 0) >= 80)
    if ok:
        accepted_key = m.get("acceptedUsageKey") or m["usageKey"]
        canonical = m.get("canonicalName")
        if m.get("rank") in ("SUBSPECIES", "VARIETY", "FORM") and m.get("speciesKey"):
            accepted_key, canonical = m["speciesKey"], m.get("species", canonical)
            m["rank"] = "SPECIES"
        if m.get("acceptedUsageKey"):  # synonym -> look up accepted name
            a = _session.get(f"{API}/species/{accepted_key}", timeout=30).json()
            canonical = a.get("canonicalName", canonical)
        out = {
            "label": canonical, "taxon_key": accepted_key, "rank": m.get("rank"),
            "status": m.get("status"), "match_type": m.get("matchType"),
            "confidence": m.get("confidence"),
            **{k: m.get(k) for k in ("class", "order", "family", "genus")},
        }
    with _lock:
        cache[key] = out
    return postfix(out)


def normalise_frame(df, name_col: str = "label_raw", prefer_col: str = "label", workers: int = 8):
    """Fill label / taxon_key / label_rank for every row using GBIF.
    Uses `prefer_col` (e.g. scientific name) when present, else `name_col`."""
    from concurrent.futures import ThreadPoolExecutor

    names = df[prefer_col].fillna(df[name_col]) if prefer_col in df else df[name_col]
    uniq = sorted({n for n in names.dropna().unique() if str(n).strip()})
    with ThreadPoolExecutor(workers) as ex:
        results = dict(zip(uniq, ex.map(match, uniq)))
    save_cache()
    m = names.map(lambda n: results.get(n, {}) if isinstance(n, str) else {})
    df = df.copy()
    df["label"] = m.map(lambda x: x.get("label"))
    df["taxon_key"] = m.map(lambda x: x.get("taxon_key"))
    df["label_rank"] = m.map(lambda x: x.get("rank"))
    df["missing_label"] = df["label"].isna()
    return df
