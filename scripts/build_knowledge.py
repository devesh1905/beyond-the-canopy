"""Build and validate the Nilgiris species knowledge table.

Usage:
    python scripts/build_knowledge.py --select
    python scripts/build_knowledge.py --build
    python scripts/build_knowledge.py --validate
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = REPO_ROOT / "knowledge"
SPECIES_LIST_CSV = KNOWLEDGE_DIR / "species_list.csv"
OUTPUT_CSV = KNOWLEDGE_DIR / "nilgiris_species.csv"
CACHE_DIR = Path(r"C:\Users\8adev\.gemini\antigravity\brain\01584181-e7e1-48a2-9438-3b651048752a\scratch\knowledge_cache")

USER_AGENT = "BeyondTheCanopyBot/1.0 (Nilgiris biodiversity hackathon; read-only research)"

GBIF_CSV = Path(r"D:\Downloads\Ooty hacks\data\gbif\nilgiris_checklist.csv")
BIRDCLEF_CSV = Path(r"D:\Downloads\Ooty hacks\data\birdclef2024\train_metadata.csv")

MUST_HAVES = [
    ("Nilgiritragus hylocrius", "Nilgiri tahr", "Mammalia", "Bovidae"),
    ("Semnopithecus johnii", "Nilgiri langur", "Mammalia", "Cercopithecidae"),
    ("Martes gwatkinsii", "Nilgiri marten", "Mammalia", "Mustelidae"),
    ("Eumyias albicaudatus", "Nilgiri flycatcher", "Aves", "Muscicapidae"),
    ("Montecincla cachinnans", "Nilgiri laughingthrush", "Aves", "Leiothrichidae"),
    ("Sholicola major", "Nilgiri blue robin", "Aves", "Muscicapidae"),
    ("Anthus nilghiriensis", "Nilgiri pipit", "Aves", "Motacillidae"),
    ("Columba elphinstonii", "Nilgiri wood pigeon", "Aves", "Columbidae"),
    ("Macaca silenus", "Lion-tailed macaque", "Mammalia", "Cercopithecidae"),
    ("Panthera tigris", "Tiger", "Mammalia", "Felidae"),
    ("Elephas maximus", "Asian elephant", "Mammalia", "Elephantidae"),
    ("Bos gaurus", "Gaur", "Mammalia", "Bovidae"),
    ("Raorchestes tinniens", "Nilgiri bush frog", "Amphibia", "Rhacophoridae"),
    ("Nyctibatrachus indraneili", "Indraneil's night frog", "Amphibia", "Nyctibatrachidae"),
    ("Calotes grandisquamis", "Large-scaled forest lizard", "Squamata", "Agamidae"),
]

REQUIRED_COLUMNS = [
    "scientific_name",
    "common_name",
    "group",
    "family",
    "gbif_n_records",
    "in_birdclef2024",
    "endemic",
    "iucn_status",
    "habitats",
    "elev_min_m",
    "elev_max_m",
    "active_time",
    "active_months",
    "migratory_status",
    "vocal",
    "call_description",
    "visual_description",
    "similar_species",
    "sensitive",
    "sources",
    "confidence",
]

ALLOWED_GROUPS = {"Aves", "Mammalia", "Amphibia", "Squamata"}
ALLOWED_ENDEMIC = {"nilgiris", "western_ghats", "india", "none"}
ALLOWED_IUCN = {"LC", "NT", "VU", "EN", "CR", "DD", "NE"}
ALLOWED_HABITATS = {
    "shola_forest",
    "montane_grassland",
    "evergreen_forest",
    "moist_deciduous",
    "dry_deciduous",
    "scrub",
    "plantation",
    "wetland_riparian",
    "rocky_cliff",
    "urban_village",
}
ALLOWED_ACTIVE_TIME = {"diurnal", "nocturnal", "crepuscular", "cathemeral"}
ALLOWED_MIGRATORY = {"resident", "winter_migrant", "summer_migrant", "passage"}
ALLOWED_CONFIDENCE = {"high", "medium", "low"}
ALLOWED_BOOL = {"true", "false"}

FACTUAL_COLS = [
    "endemic",
    "iucn_status",
    "habitats",
    "elev_min_m",
    "elev_max_m",
    "active_time",
    "active_months",
    "migratory_status",
    "vocal",
    "call_description",
    "visual_description",
    "similar_species",
]


def _clean_str(val) -> str:
    if pd.isna(val):
        return ""
    return str(val).strip()


def _is_binomial(name: str) -> bool:
    parts = name.strip().split()
    return len(parts) == 2 and all(p.isalpha() for p in parts)


def select_species(target_total: int = 300) -> pd.DataFrame:
    KNOWLEDGE_DIR.mkdir(parents=True, exist_ok=True)

    gbif = pd.read_csv(GBIF_CSV)
    bc = pd.read_csv(BIRDCLEF_CSV)

    # Normalize GBIF group/class mapping
    def map_group(row) -> str:
        g = _clean_str(row.get("group"))
        c = _clean_str(row.get("class"))
        if g in ALLOWED_GROUPS:
            return g
        if c in ALLOWED_GROUPS:
            return c
        if g == "Reptilia" or c in ("Squamata", "Reptilia"):
            return "Squamata"
        return g

    gbif["norm_group"] = gbif.apply(map_group, axis=1)
    gbif["scientific_name"] = gbif["label"].apply(_clean_str)
    gbif["common_name"] = gbif["vernacular"].apply(_clean_str)
    gbif["family_clean"] = gbif["family"].apply(_clean_str)
    gbif["n_occ"] = pd.to_numeric(gbif["n_occ"], errors="coerce").fillna(0).astype(int)

    # Skip Insecta and keep only valid binomials in target groups
    gbif = gbif[gbif["norm_group"].isin(ALLOWED_GROUPS)].copy()
    gbif = gbif[gbif["scientific_name"].apply(_is_binomial)].copy()
    gbif = gbif.sort_values("n_occ", ascending=False).drop_duplicates("scientific_name", keep="first")

    bc_names = set(bc["scientific_name"].dropna().astype(str).str.strip())
    bc_common = (
        bc[["scientific_name", "common_name"]]
        .dropna(subset=["scientific_name"])
        .drop_duplicates("scientific_name")
        .set_index("scientific_name")["common_name"]
        .to_dict()
        if "common_name" in bc.columns
        else {}
    )

    gbif_by_name = gbif.set_index("scientific_name").to_dict(orient="index")

    selected: dict[str, dict] = {}

    def add_row(sci: str, common: str, grp: str, fam: str, n_occ: int, in_bc: bool, reason: str) -> None:
        if sci in selected:
            if reason not in selected[sci]["selection_reason"]:
                selected[sci]["selection_reason"] += f";{reason}"
            selected[sci]["in_birdclef2024"] = selected[sci]["in_birdclef2024"] or in_bc
            if not selected[sci]["common_name"] and common:
                selected[sci]["common_name"] = common
            return
        selected[sci] = {
            "scientific_name": sci,
            "common_name": common,
            "group": grp,
            "family": fam,
            "gbif_n_records": int(n_occ),
            "in_birdclef2024": bool(in_bc),
            "selection_reason": reason,
        }

    # 1. Must-haves (even if missing from GBIF)
    for sci, com, grp, fam in MUST_HAVES:
        if sci in gbif_by_name:
            row = gbif_by_name[sci]
            add_row(
                sci,
                row["common_name"] or com,
                row["norm_group"],
                row["family_clean"] or fam,
                row["n_occ"],
                sci in bc_names,
                "must_have",
            )
        else:
            add_row(sci, com, grp, fam, 0, sci in bc_names, "must_have")

    # 2. Every Amphibia, Mammalia, and Squamata with >= 3 records
    for grp in ("Amphibia", "Mammalia", "Squamata"):
        sub = gbif[(gbif["norm_group"] == grp) & (gbif["n_occ"] >= 3)]
        for _, row in sub.iterrows():
            sci = row["scientific_name"]
            add_row(
                sci,
                row["common_name"],
                grp,
                row["family_clean"],
                row["n_occ"],
                sci in bc_names,
                f"{grp.lower()}_ge3",
            )

    # 3. Every BirdCLEF 2024 species that also appears in the GBIF checklist
    for _, row in gbif[gbif["scientific_name"].isin(bc_names)].iterrows():
        sci = row["scientific_name"]
        add_row(
            sci,
            row["common_name"] or _clean_str(bc_common.get(sci, "")),
            row["norm_group"],
            row["family_clean"],
            row["n_occ"],
            True,
            "birdclef2024_x_gbif",
        )

    # 4. Top Aves by GBIF record count to fill up to target_total
    aves_sorted = gbif[gbif["norm_group"] == "Aves"].sort_values("n_occ", ascending=False)
    for _, row in aves_sorted.iterrows():
        if len(selected) >= target_total:
            break
        sci = row["scientific_name"]
        if sci not in selected:
            add_row(
                sci,
                row["common_name"],
                "Aves",
                row["family_clean"],
                row["n_occ"],
                sci in bc_names,
                "top_aves_fill",
            )

    out = pd.DataFrame(selected.values())
    out = out.sort_values(
        by=["group", "gbif_n_records", "scientific_name"],
        ascending=[True, False, True],
    ).reset_index(drop=True)
    out.to_csv(SPECIES_LIST_CSV, index=False, encoding="utf-8")

    print(f"Wrote {len(out)} species to {SPECIES_LIST_CSV}")
    print("By group:")
    for grp, cnt in out["group"].value_counts().items():
        print(f"  {grp:10s}: {cnt}")
    print(f"In BirdCLEF 2024: {int(out['in_birdclef2024'].sum())}")
    print(f"Must-haves included: {len(MUST_HAVES)}")
    return out


def validate_table(path: Path = OUTPUT_CSV) -> int:
    if not path.exists():
        print(f"ERROR: {path} does not exist.", file=sys.stderr)
        return 1

    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    errors: list[str] = []

    if list(df.columns) != REQUIRED_COLUMNS:
        errors.append(f"Column mismatch.\n  Got:      {list(df.columns)}\n  Expected: {REQUIRED_COLUMNS}")

    if len(df) < 250:
        errors.append(f"Row count {len(df)} < minimum 250.")

    # Duplicate check
    dups = df["scientific_name"][df["scientific_name"].duplicated()].tolist()
    if dups:
        errors.append(f"Duplicate scientific_name values: {dups[:10]}")

    url_re = re.compile(r"^https?://\S+$")

    for idx, row in df.iterrows():
        sci = row["scientific_name"].strip()
        row_tag = f"Row {idx+2} ({sci})"

        if not _is_binomial(sci):
            errors.append(f"{row_tag}: scientific_name is not a binomial.")

        grp = row["group"].strip()
        if grp not in ALLOWED_GROUPS:
            errors.append(f"{row_tag}: invalid group '{grp}'.")

        end = row["endemic"].strip()
        if end and end not in ALLOWED_ENDEMIC:
            errors.append(f"{row_tag}: invalid endemic '{end}'.")

        iucn = row["iucn_status"].strip()
        if iucn and iucn not in ALLOWED_IUCN:
            errors.append(f"{row_tag}: invalid iucn_status '{iucn}'.")

        habs = [h.strip() for h in row["habitats"].split(";") if h.strip()]
        bad_habs = [h for h in habs if h not in ALLOWED_HABITATS]
        if bad_habs:
            errors.append(f"{row_tag}: invalid habitats {bad_habs}.")

        emin_s, emax_s = row["elev_min_m"].strip(), row["elev_max_m"].strip()
        emin = emax = None
        if emin_s:
            try:
                emin = int(float(emin_s))
            except ValueError:
                errors.append(f"{row_tag}: elev_min_m '{emin_s}' not int.")
        if emax_s:
            try:
                emax = int(float(emax_s))
            except ValueError:
                errors.append(f"{row_tag}: elev_max_m '{emax_s}' not int.")
        if emin is not None and emax is not None and emin > emax:
            errors.append(f"{row_tag}: elev_min_m ({emin}) > elev_max_m ({emax}).")

        at = row["active_time"].strip()
        if at and at not in ALLOWED_ACTIVE_TIME:
            errors.append(f"{row_tag}: invalid active_time '{at}'.")

        months = [m.strip() for m in row["active_months"].split(";") if m.strip()]
        for m in months:
            if not m.isdigit() or not (1 <= int(m) <= 12):
                errors.append(f"{row_tag}: invalid active_months value '{m}'.")

        mig = row["migratory_status"].strip()
        if mig and mig not in ALLOWED_MIGRATORY:
            errors.append(f"{row_tag}: invalid migratory_status '{mig}'.")

        for bcol in ("in_birdclef2024", "vocal", "sensitive"):
            bv = row[bcol].strip().lower()
            if bv and bv not in ALLOWED_BOOL:
                errors.append(f"{row_tag}: invalid {bcol} '{bv}' (expected true/false).")

        conf = row["confidence"].strip()
        if conf and conf not in ALLOWED_CONFIDENCE:
            errors.append(f"{row_tag}: invalid confidence '{conf}'.")

        # Source requirement for any row with factual content
        has_fact = any(row[c].strip() for c in FACTUAL_COLS)
        sources = [s.strip() for s in row["sources"].split(";") if s.strip()]
        if has_fact:
            if not sources:
                errors.append(f"{row_tag}: has factual fields but empty sources.")
            bad_urls = [s for s in sources if not url_re.match(s)]
            if bad_urls:
                errors.append(f"{row_tag}: invalid source URL(s) {bad_urls}.")

    # Print coverage stats
    n = len(df)
    print(f"\nValidated {n} rows in {path}")
    print("By group:")
    for grp, cnt in df["group"].value_counts().items():
        print(f"  {grp:10s}: {cnt}")
    print("\nColumn coverage (% non-empty):")
    for col in REQUIRED_COLUMNS:
        non_empty = int((df[col].astype(str).str.strip() != "").sum())
        pct = (non_empty / n * 100.0) if n else 0.0
        print(f"  {col:20s}: {non_empty:3d}/{n} ({pct:5.1f}%)")

    for req_col in ("habitats", "iucn_status", "endemic"):
        non_empty = int((df[req_col].astype(str).str.strip() != "").sum())
        pct = (non_empty / n * 100.0) if n else 0.0
        if pct < 80.0:
            errors.append(f"Coverage for '{req_col}' is {pct:.1f}% (< 80.0%).")

    if errors:
        print(f"\nVALIDATION FAILED with {len(errors)} error(s):", file=sys.stderr)
        for err in errors[:30]:
            print(f"  - {err}", file=sys.stderr)
        if len(errors) > 30:
            print(f"  ... and {len(errors)-30} more.", file=sys.stderr)
        return 1

    print("\nVALIDATION PASSED ✅")
    return 0


# ── Source-grounded fetcher & parser ──────────────────────────────────────────

WIKIDATA_IUCN_MAP = {
    "Q211005": "LC",
    "Q719675": "NT",
    "Q278113": "VU",
    "Q11394": "EN",
    "Q96377276": "EN",
    "Q219127": "CR",
    "Q3245245": "DD",
    "Q3350324": "NE",
}

POACHING_PRONE = {
    "Panthera tigris",
    "Panthera pardus",
    "Elephas maximus",
    "Bos gaurus",
    "Manis crassicaudata",
    "Melursus ursinus",
    "Cuon alpinus",
    "Martes gwatkinsii",
    "Python molurus",
    "Ophiophagus hannah",
    "Varanus bengalensis",
    "Hystrix indica",
    "Rusa unicolor",
    "Muntiacus muntjak",
}

MONTH_MAP = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}

HABITAT_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("shola_forest", re.compile(r"\bshola(s|\s+forest|\s+woodland)?\b", re.I)),
    ("montane_grassland", re.compile(r"\b(montane\s+grassland|high[- ]altitude\s+grassland|montane\s+meadow|grassland\s+above|alpine\s+grassland|shola[- ]grassland|grasslands?|meadows?|pastures?|open\s+grass)\b", re.I)),
    ("evergreen_forest", re.compile(r"\b(evergreen\s+forest|tropical\s+evergreen|rainforest|rain\s+forest|wet\s+evergreen|montane\s+forest|cloud\s+forest|dense\s+forest|closed[- ]canopy|tropical\s+forest|subtropical\s+forest|primary\s+forest|hill\s+forest|moist\s+forest|wet\s+forest|forests?|forest\s+floor|tree\s+hollows?|wooded\s+areas?|jungles?|leaf[- ]litter)\b", re.I)),
    ("moist_deciduous", re.compile(r"\b(moist\s+deciduous|semi[- ]evergreen|monsoon\s+forest|broadleaf\s+forest|mixed\s+deciduous|deciduous\s+forest)\b", re.I)),
    ("dry_deciduous", re.compile(r"\b(dry\s+deciduous|dry\s+forest|open\s+woodland|savanna|savannah|woodlands?|thorn\s+scrub|arid|semi[- ]arid|open\s+country|dry\s+country|steppe)\b", re.I)),
    ("scrub", re.compile(r"\b(scrub|shrubland|shrubs?|thorn\s+forest|bushes|thicket|secondary\s+growth|undergrowth|edge\s+habitat|forest\s+edge|bamboo|hedgerow|heather)\b", re.I)),
    ("plantation", re.compile(r"\b(plantation|tea\s+estates?|coffee\s+estates?|estates?|cardamom|orchards?|cultivat(?:ed|ion)|agricultural|farmland|paddy|crops?|cropland)\b", re.I)),
    ("wetland_riparian", re.compile(r"\b(wetland|riparian|streams?|rivers?|marsh|swamp|ponds?|lakes?|marshy|aquatic|semi[- ]?aquatic|water\s+bod|brook|creek|waterfall|torrent|puddle|pools?|reservoir|water\s*birds?|waterfowl|waders?|shorebirds?|freshwater|inland\s+waters?|reed\s*beds?|floodplains?|estuar(?:y|ies|ine))\b", re.I)),
    ("rocky_cliff", re.compile(r"\b(cliffs?|rocky|rock\s+outcrop|boulders?|crag|escarpment|steep\s+slope|precipice|crevice|caves?|rock\s+faces?|quarries|stony)\b", re.I)),
    ("urban_village", re.compile(r"\b(urban|villages?|gardens?|human\s+habitation|human\s+settlement|suburb(?:s|an)?|residential|city\s+parks?|public\s+parks?|buildings?|habitations?|backyards?)\b", re.I)),
]


def _http_get_json(url: str, timeout: int = 18, retries: int = 2) -> dict | None:
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    return json.loads(resp.read().decode("utf-8"))
        except Exception:
            if attempt < retries:
                time.sleep(0.5 * (attempt + 1))
    return None


def _safe_filename(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name)


def _fetch_one_species(sci: str) -> dict:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_fp = CACHE_DIR / f"{_safe_filename(sci)}.json"
    if cache_fp.exists():
        try:
            return json.loads(cache_fp.read_text(encoding="utf-8"))
        except Exception:
            pass

    data: dict = {"scientific_name": sci, "gbif": None, "gbif_iucn": None, "wiki_summary": None, "wiki_text": "", "wikidata_iucn": ""}

    # 1. GBIF species match + IUCN Red List category
    q = urllib.parse.quote(sci)
    gbif_match = _http_get_json(f"https://api.gbif.org/v1/species/match?name={q}&strict=false")
    if gbif_match and gbif_match.get("usageKey"):
        data["gbif"] = gbif_match
        key = gbif_match["usageKey"]
        iucn = _http_get_json(f"https://api.gbif.org/v1/species/{key}/iucnRedListCategory")
        if not iucn and gbif_match.get("acceptedUsageKey"):
            iucn = _http_get_json(f"https://api.gbif.org/v1/species/{gbif_match['acceptedUsageKey']}/iucnRedListCategory")
        if iucn and iucn.get("code"):
            data["gbif_iucn"] = iucn

    # 2. Wikipedia summary (full plain-text extract fetched in fast batches below)
    title_q = urllib.parse.quote(sci.replace(" ", "_"))
    summary = _http_get_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{title_q}")
    if summary and summary.get("type") == "standard" and summary.get("title"):
        data["wiki_summary"] = summary

    # 3. Wikidata P141 fallback for IUCN status if GBIF didn't have it
    if not data["gbif_iucn"] and data["wiki_summary"] and data["wiki_summary"].get("wikibase_item"):
        qid = data["wiki_summary"]["wikibase_item"]
        wd = _http_get_json(f"https://www.wikidata.org/w/api.php?action=wbgetentities&ids={qid}&props=claims&format=json")
        if wd:
            claims = wd.get("entities", {}).get(qid, {}).get("claims", {})
            p141 = claims.get("P141", [])
            for c in p141:
                dv = c.get("mainsnak", {}).get("datavalue", {}).get("value", {})
                if isinstance(dv, dict) and dv.get("id") in WIKIDATA_IUCN_MAP:
                    data["wikidata_iucn"] = WIKIDATA_IUCN_MAP[dv["id"]]
                    break

    cache_fp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def _strip_wikitext(raw: str) -> str:
    """Convert MediaWiki markup into clean plain text suitable for sentence extraction."""
    if not raw:
        return ""
    s = raw
    # Remove HTML comments and <ref>...</ref>
    s = re.sub(r"<!--.*?-->", " ", s, flags=re.S)
    s = re.sub(r"<ref[^>]*>.*?</ref>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<ref[^>]*/>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    # Remove nested {{templates}} iteratively (max 16 passes)
    for _ in range(16):
        ns = re.sub(r"\{\{[^{}]*\}\}", " ", s)
        if ns == s:
            break
        s = ns
    # Remove File:/Image:/Category: wikilinks
    s = re.sub(r"\[\[(?:File|Image|Category):[^\]]*\]\]", " ", s, flags=re.I)
    # Convert [[Target|Display]] -> Display and [[Target]] -> Target
    s = re.sub(r"\[\[[^\]|]+\|([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)
    # Remove external links [http... text] -> text
    s = re.sub(r"\[https?://\S+\s+([^\]]+)\]", r"\1", s)
    s = re.sub(r"\[https?://\S+\]", " ", s)
    # Drop References / External links / See also sections at end
    s = re.split(r"\n==\s*(?:References|External links|See also|Further reading|Gallery)\s*==", s, maxsplit=1, flags=re.I)[0]
    # Remove headings & formatting quotes
    s = re.sub(r"=+[^=\n]+=+", " ", s)
    s = s.replace("'''", "").replace("''", "")
    # Clean whitespace and stray punctuation
    s = re.sub(r"\|[^\n|]{0,40}=", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _backfill_wiki_texts_batched(records: list[dict], batch_size: int = 25) -> int:
    """Fetch full Wikipedia articles via prop=revisions in batches of 25 titles."""
    todo: list[tuple[str, str]] = []  # (sci, query_title)
    for r in records:
        sci = r["scientific_name"]
        cache_fp = CACHE_DIR / f"{_safe_filename(sci)}.json"
        if not cache_fp.exists():
            todo.append((sci, sci))
            continue
        d = json.loads(cache_fp.read_text(encoding="utf-8"))
        # Skip only if we already have a substantial plain-text article
        if len(d.get("wiki_text") or "") >= 400:
            continue
        ws = d.get("wiki_summary") or {}
        title = ws.get("title") or sci
        todo.append((sci, title))

    updated = 0
    for start in range(0, len(todo), batch_size):
        chunk = todo[start : start + batch_size]
        titles_param = urllib.parse.quote("|".join(t for _, t in chunk))
        url = (
            "https://en.wikipedia.org/w/api.php?action=query&prop=revisions"
            "&rvprop=content&rvslots=main&formatversion=2&redirects=1"
            f"&titles={titles_param}&format=json"
        )
        res = _http_get_json(url, timeout=30)
        if not res:
            time.sleep(1.5)
            continue
        qdata = res.get("query", {})
        norm = {n["from"]: n["to"] for n in qdata.get("normalized", [])}
        redir = {rd["from"]: rd["to"] for rd in qdata.get("redirects", [])}
        pages_by_title: dict[str, dict] = {}
        for p in qdata.get("pages", []):
            if p.get("missing"):
                continue
            revs = p.get("revisions") or []
            if not revs:
                continue
            raw_content = revs[0].get("slots", {}).get("main", {}).get("content", "")
            if raw_content:
                pages_by_title[p["title"]] = {
                    "title": p["title"],
                    "text": _strip_wikitext(raw_content),
                }

        for sci, title in chunk:
            t = norm.get(title, title)
            t = redir.get(t, t)
            info = pages_by_title.get(t) or pages_by_title.get(title)
            if info and len(info["text"]) >= 80:
                cache_fp = CACHE_DIR / f"{_safe_filename(sci)}.json"
                if cache_fp.exists():
                    d = json.loads(cache_fp.read_text(encoding="utf-8"))
                else:
                    d = {"scientific_name": sci, "gbif": None, "gbif_iucn": None, "wiki_summary": None, "wiki_text": "", "wikidata_iucn": ""}
                d["wiki_text"] = info["text"]
                if not d.get("wiki_summary"):
                    slug = urllib.parse.quote(info["title"].replace(" ", "_"))
                    d["wiki_summary"] = {
                        "title": info["title"],
                        "extract": info["text"][:500],
                        "content_urls": {"desktop": {"page": f"https://en.wikipedia.org/wiki/{slug}"}},
                    }
                cache_fp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
                updated += 1
        print(f"Fetched Wikipedia full articles {start + 1}-{min(start + batch_size, len(todo))}/{len(todo)} (updated={updated})", flush=True)
        time.sleep(0.5)
    return updated


def _backfill_missing_gbif_and_wiki(records: list[dict], batch_size: int = 20) -> None:
    """Retry missing GBIF matches and try common-name Wikipedia fallback."""
    # 1. Retry GBIF for any species where gbif is None
    gbif_todo = []
    for r in records:
        sci = r["scientific_name"]
        fp = CACHE_DIR / f"{_safe_filename(sci)}.json"
        if not fp.exists():
            continue
        d = json.loads(fp.read_text(encoding="utf-8"))
        if not d.get("gbif") or not d.get("gbif", {}).get("usageKey"):
            gbif_todo.append(sci)

    if gbif_todo:
        print(f"Retrying GBIF for {len(gbif_todo)} species...", flush=True)
        for sci in gbif_todo:
            fp = CACHE_DIR / f"{_safe_filename(sci)}.json"
            d = json.loads(fp.read_text(encoding="utf-8"))
            q = urllib.parse.quote(sci)
            gm = _http_get_json(f"https://api.gbif.org/v1/species/match?name={q}&strict=false")
            if gm and gm.get("usageKey"):
                d["gbif"] = gm
                key = gm["usageKey"]
                iucn = _http_get_json(f"https://api.gbif.org/v1/species/{key}/iucnRedListCategory")
                if not iucn and gm.get("acceptedUsageKey"):
                    iucn = _http_get_json(f"https://api.gbif.org/v1/species/{gm['acceptedUsageKey']}/iucnRedListCategory")
                if iucn and iucn.get("code"):
                    d["gbif_iucn"] = iucn
                fp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

    # 2. Try common-name Wikipedia lookup for species still missing wiki_text
    wiki_todo = []
    for r in records:
        sci = r["scientific_name"]
        com = str(r.get("common_name") or "").strip()
        if not com:
            continue
        fp = CACHE_DIR / f"{_safe_filename(sci)}.json"
        if not fp.exists():
            continue
        d = json.loads(fp.read_text(encoding="utf-8"))
        if len(d.get("wiki_text") or "") >= 120:
            continue
        wiki_todo.append((sci, com))

    if wiki_todo:
        print(f"Trying common-name Wikipedia fallback for {len(wiki_todo)} species...", flush=True)
        updated = 0
        for start in range(0, len(wiki_todo), batch_size):
            chunk = wiki_todo[start : start + batch_size]
            titles_param = urllib.parse.quote("|".join(com for _, com in chunk))
            url = (
                "https://en.wikipedia.org/w/api.php?action=query&prop=revisions"
                "&rvprop=content&rvslots=main&formatversion=2&redirects=1"
                f"&titles={titles_param}&format=json"
            )
            res = _http_get_json(url, timeout=30)
            if not res:
                time.sleep(1.0)
                continue
            qdata = res.get("query", {})
            norm = {n["from"]: n["to"] for n in qdata.get("normalized", [])}
            redir = {rd["from"]: rd["to"] for rd in qdata.get("redirects", [])}
            pages_by_title = {}
            for p in qdata.get("pages", []):
                if p.get("missing") or not p.get("revisions"):
                    continue
                raw_content = p["revisions"][0].get("slots", {}).get("main", {}).get("content", "")
                if raw_content:
                    pages_by_title[p["title"]] = {
                        "title": p["title"],
                        "text": _strip_wikitext(raw_content),
                    }
            for sci, com in chunk:
                t = norm.get(com, com)
                t = redir.get(t, t)
                info = pages_by_title.get(t) or pages_by_title.get(com)
                if not info or len(info["text"]) < 120:
                    continue
                genus = sci.split()[0].lower()
                epithet = sci.split()[1].lower()
                low_txt = info["text"].lower()
                # Verify the fetched page really matches this taxon
                if epithet not in low_txt and genus not in low_txt:
                    continue
                fp = CACHE_DIR / f"{_safe_filename(sci)}.json"
                d = json.loads(fp.read_text(encoding="utf-8"))
                d["wiki_text"] = info["text"]
                if not d.get("wiki_summary"):
                    slug = urllib.parse.quote(info["title"].replace(" ", "_"))
                    d["wiki_summary"] = {
                        "title": info["title"],
                        "extract": info["text"][:500],
                        "content_urls": {"desktop": {"page": f"https://en.wikipedia.org/wiki/{slug}"}},
                    }
                fp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
                updated += 1
            time.sleep(0.4)
        print(f"Common-name Wikipedia fallback updated {updated} species.", flush=True)


def _sentences(text: str) -> list[str]:
    clean = re.sub(r"\n+", " ", text or "")
    clean = re.sub(r"&nbsp;", " ", clean, flags=re.I)
    clean = re.sub(r"=+[^=]+=", " ", clean)
    clean = re.sub(r"\{\{[^}]*\}\}", " ", clean)
    # Strip unclosed leading templates like "{{Speciesbox ... DD The species"
    clean = re.sub(r"\{\{.*?(?=(?:The|It|This|Male|Female|Adults?|A|An)\s+[a-z])", " ", clean)
    clean = re.sub(r"\{\{[^.]*$", " ", clean)
    clean = re.sub(r"\s*,?\s*[^.]{0,50}\]\]\s*", " ", clean)
    clean = re.sub(r"[\[\]{}]+", " ", clean)
    clean = re.sub(r"\s*=\s+[A-Z][a-z]+\s*$", "", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    if not clean:
        return []
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z])", clean)
    return [re.sub(r"\s*=\s+.*$", "", p).strip() for p in parts if len(p.strip()) > 20]


def _trim_sentence(s: str, max_len: int = 220) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) <= max_len:
        return s
    cut = s[:max_len].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "."


def _extract_elevation(text: str) -> tuple[str, str]:
    if not text:
        return "", ""
    # Prefer explicit meter ranges: "between 1,200 and 2,400 m" or "900–2,000 m"
    m_range = re.search(
        r"\b(?:between\s+|from\s+|at\s+elevations?\s+(?:of|from)\s+|at\s+altitudes?\s+(?:of|from)\s+)?(\d{1,2},?\d{2,3})\s*(?:to|[-–—]|and)\s*(\d{1,2},?\d{2,3})\s*(?:m\b|metres?\b|meters?\b)",
        text,
        re.I,
    )
    if m_range:
        lo = int(m_range.group(1).replace(",", ""))
        hi = int(m_range.group(2).replace(",", ""))
        if 0 <= lo <= hi <= 5500 and hi >= 100:
            return str(lo), str(hi)

    # Feet range converted to meters
    ft_range = re.search(
        r"\b(?:between\s+|from\s+)?(\d{1,2},?\d{3})\s*(?:to|[-–—]|and)\s*(\d{1,2},?\d{3})\s*(?:ft\b|feet\b)",
        text,
        re.I,
    )
    if ft_range:
        lo = int(round(int(ft_range.group(1).replace(",", "")) * 0.3048))
        hi = int(round(int(ft_range.group(2).replace(",", "")) * 0.3048))
        if 0 <= lo <= hi <= 5500 and hi >= 100:
            return str(lo), str(hi)

    # "found/occurs/mostly above 1,200 m" (exclude "move up above X m")
    m_above = re.search(
        r"\b(?:mostly|usually|generally|only|occurs?|found|lives?|breeds?|inhabits?|restricted|elevation|altitude)[^.]{0,25}\babove\s+(\d{1,2},?\d{2,3})\s*(?:m\b|metres?\b|meters?\b)",
        text,
        re.I,
    )
    if m_above:
        lo = int(m_above.group(1).replace(",", ""))
        if 100 <= lo <= 4000:
            return str(lo), ""

    # "move up above 3,000 m" / "up to 2,000 m"
    m_upto = re.search(r"\b(?:up\s+to|move\s+up\s+(?:to|above)|as\s+high\s+as)\s+(\d{1,2},?\d{2,3})\s*(?:m\b|metres?\b|meters?\b)", text, re.I)
    if m_upto:
        hi = int(m_upto.group(1).replace(",", ""))
        if 100 <= hi <= 5500:
            return "", str(hi)

    return "", ""


def _extract_endemic(text: str, summary_text: str = "") -> str:
    if not text and not summary_text:
        return ""
    for chunk in (summary_text, text):
        if not chunk:
            continue
        low = chunk.lower()
        if re.search(r"endemic\s+to\s+(?:the\s+)?[^.]{0,45}nilgiri[^.]{0,80}(?:western\s+ghats|sahyadri)", low):
            return "western_ghats"
        if re.search(r"endemic\s+to\s+(?:the\s+)?[^.]{0,55}(?:western\s+ghats|sahyadri)", low):
            return "western_ghats"
        if re.search(r"endemic\s+to\s+(?:the\s+)?[^.]{0,45}nilgiri", low):
            return "nilgiris"
        if re.search(r"endemic\s+to\s+(?:the\s+)?[^.]{0,60}(?:southern|south|peninsular)\s+india\b", low):
            return "india"
        if re.search(r"endemic\s+to\s+(?:the\s+)?india\b", low):
            return "india"
        if re.search(r"\b(?:only|restricted|confined)\s+(?:found\s+)?(?:in|to)\s+(?:the\s+)?nilgiri[^.]{0,80}western\s+ghats", low):
            return "western_ghats"
        if re.search(r"\b(?:only|restricted|confined)\s+(?:found\s+)?(?:in|to)\s+(?:the\s+)?(?:western\s+ghats|sahyadri)", low):
            return "western_ghats"
        if re.search(r"\b(?:only|restricted|confined)\s+(?:found\s+)?(?:in|to)\s+(?:the\s+)?nilgiri", low):
            return "nilgiris"
        if chunk is summary_text and re.search(
            r"\b(sri\s+lanka|bangladesh|nepal|bhutan|myanmar|burma|thailand|vietnam|china|indonesia|malaysia|"
            r"pakistan|africa|europe|australia|eurasia|south[- ]?east\s+asia|indian\s+subcontinent|widespread|"
            r"palearctic|pantropical|cosmopolitan|introduced|native\s+to\s+asia|south\s+asia)\b",
            low,
        ):
            return "none"
    low = text.lower()
    if re.search(
        r"\b(sri\s+lanka|bangladesh|nepal|bhutan|myanmar|burma|thailand|vietnam|china|indonesia|malaysia|"
        r"pakistan|africa|europe|australia|eurasia|south[- ]?east\s+asia|indian\s+subcontinent|widespread|"
        r"palearctic|pantropical|cosmopolitan|introduced|native\s+to\s+asia|south\s+asia)\b",
        low,
    ):
        return "none"
    return ""


def _extract_active_time(text: str) -> str:
    if not text:
        return ""
    low = text.lower()
    if "cathemeral" in low:
        return "cathemeral"
    if "crepuscular" in low and "nocturnal" not in low:
        return "crepuscular"
    has_diu = bool(re.search(r"\bdiurnal\b|\bactive\s+(?:during\s+the\s+day|by\s+day)\b", low))
    has_noc = bool(re.search(r"\bnocturnal\b|\bactive\s+at\s+night\b", low))
    if has_diu and has_noc:
        return "cathemeral"
    if has_noc:
        return "nocturnal"
    if has_diu:
        return "diurnal"
    return ""


def _extract_migratory(text: str, group: str) -> str:
    if not text:
        return ""
    # Skip comparative sentences referring to another species
    skip_pat = re.compile(r"\b(similarity\s+to|resembles|unlike|compared\s+to|formerly\s+referred|confused\s+with)\b", re.I)
    filtered = " ".join(s for s in _sentences(text) if not skip_pat.search(s))
    low = (filtered or text).lower()
    if re.search(r"\b(non[- ]?migratory|sedentary|year[- ]round\s+resident|resident\s+breeder)\b", low):
        return "resident"
    if re.search(r"\b(winter\s+migrant|winters?\s+in|migrates?\s+(?:south\s+)?(?:for|in)\s+(?:the\s+)?winter|non[- ]?breeding\s+visitor|winter\s+visitor)\b", low):
        return "winter_migrant"
    if re.search(r"\b(summer\s+migrant|breeding\s+visitor|summer\s+visitor)\b", low):
        return "summer_migrant"
    if re.search(r"\bpassage\s+migrant\b", low):
        return "passage"
    if re.search(r"\bresident\b", low):
        return "resident"
    if group in ("Mammalia", "Amphibia", "Squamata"):
        return "resident"
    return ""


def _extract_active_months(text: str, mig: str) -> str:
    if not text or mig == "resident":
        return ""
    m = re.search(
        r"\b(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)"
        r"\s*(?:to|[-–—]|through)\s*"
        r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\b",
        text,
        re.I,
    )
    if not m:
        return ""
    m1 = MONTH_MAP[m.group(1).lower()]
    m2 = MONTH_MAP[m.group(2).lower()]
    months = []
    cur = m1
    for _ in range(12):
        months.append(str(cur))
        if cur == m2:
            break
        cur = 1 if cur == 12 else cur + 1
    if 1 <= len(months) <= 10:
        return ";".join(months)
    return ""


def _extract_call_sentence(sents: list[str]) -> str:
    pat = re.compile(
        r"\b(call|calls|calling|song|songs|sings|whistle|whistles|whistling|chirp|chirps|trill|trills|"
        r"croak|croaks|bark|barks|roar|roars|grunt|grunts|howl|howls|hoot|hoots|screech|screeches|"
        r"vocaliz|vocalis|alarm\s+call|advertisement\s+call)\b",
        re.I,
    )
    skip = re.compile(r"\b(also\s+called|was\s+called|is\s+called|locally\s+called)\b", re.I)
    for s in sents:
        if pat.search(s) and not skip.search(s) and "==" not in s:
            return _trim_sentence(s)
    return ""


def _extract_visual_sentence(sents: list[str], summary_ext: str) -> str:
    pat = re.compile(
        r"\b(plumage|fur|coat|skin|dorsal|ventral|throat|belly|underparts|upperparts|tail|wings?|bill|beak|"
        r"crown|stripe|striped|spotted|patch|eyebrow|lores|scales?|horns?|tusks?|trunk|ears?|mane|crest|"
        r"snout|iris|legs?|feathers?|cm|mm|weighs?|body\s+length|snout[- ]vent)\b",
        re.I,
    )
    skip = re.compile(r"\b(iucn\s+red\s+list|red\s+list|conservation\s+status|also\s+known\s+as|formerly\s+referred\s+to)\b", re.I)
    for s in sents:
        if len(s) >= 35 and pat.search(s) and not skip.search(s):
            return _trim_sentence(s)
    if summary_ext:
        first = _sentences(summary_ext)
        for s in first:
            if not skip.search(s):
                return _trim_sentence(s)
        if first:
            return _trim_sentence(first[0])
    return ""


def _parse_row(meta: dict, fetched: dict, all_species_set: set[str]) -> dict:
    sci = meta["scientific_name"]
    group = meta["group"]
    wiki_sum = fetched.get("wiki_summary") or {}
    wiki_text = fetched.get("wiki_text") or ""
    sum_ext = wiki_sum.get("extract") or ""
    full_text = f"{sum_ext}\n{wiki_text}".strip()
    sents = _sentences(full_text)

    gbif = fetched.get("gbif") or {}
    gbif_iucn = fetched.get("gbif_iucn") or {}

    # Sources
    sources: list[str] = []
    wiki_url = (wiki_sum.get("content_urls") or {}).get("desktop", {}).get("page")
    if wiki_url:
        sources.append(wiki_url)
    if gbif.get("usageKey"):
        sources.append(f"https://www.gbif.org/species/{gbif['usageKey']}")
    if gbif_iucn.get("iucnTaxonID"):
        tid = str(gbif_iucn["iucnTaxonID"]).split("_")[0]
        if tid.isdigit():
            sources.append(f"https://www.iucnredlist.org/species/{tid}")

    # Common name & family
    common = meta.get("common_name") or ""
    if not common and wiki_sum.get("title") and wiki_sum["title"].lower() != sci.lower():
        common = wiki_sum["title"]
    family = meta.get("family") or gbif.get("family") or ""

    # IUCN status
    iucn_status = ""
    raw_code = str(gbif_iucn.get("code", "")).upper().strip()
    if raw_code in ALLOWED_IUCN:
        iucn_status = raw_code
    elif fetched.get("wikidata_iucn") in ALLOWED_IUCN:
        iucn_status = fetched["wikidata_iucn"]

    # Endemism, habitats, elevation, activity, migration
    endemic = _extract_endemic(full_text, sum_ext)
    habs = [h for h, pat in HABITAT_PATTERNS if pat.search(full_text)]
    habitats = ";".join(habs)
    elev_min, elev_max = _extract_elevation(full_text)
    active_time = _extract_active_time(full_text)
    mig = _extract_migratory(full_text, group)
    active_months = _extract_active_months(full_text, mig)

    # Vocalization (only populate when we have a real source URL)
    call_desc = _extract_call_sentence(sents) if sources else ""
    if not sources:
        vocal = ""
    elif call_desc or re.search(r"\b(vocali[sz]ations?|roars?|purrs?|growls?|barks?|hoots?|croaks?|chirps?|trills?|whistles?)\b", full_text, re.I):
        vocal = "true"
    elif group == "Aves":
        vocal = "true"
    elif re.search(r"\b(is\s+silent|mute|non[- ]?vocal|no\s+voice)\b", full_text, re.I):
        vocal = "false"
        call_desc = ""
    else:
        vocal = ""

    visual_desc = _extract_visual_sentence(sents, sum_ext)

    # Similar species mentioned in the text (only other checklist binomials)
    sim = []
    if full_text:
        for other in sorted(all_species_set):
            if other != sci and other in full_text:
                sim.append(other)
            if len(sim) >= 4:
                break
    similar_species = ";".join(sim)

    sensitive = "true" if (iucn_status in ("VU", "EN", "CR") or sci in POACHING_PRONE) else "false"

    # Confidence scoring
    rich = sum(
        bool(v)
        for v in (endemic, iucn_status, habitats, elev_min or elev_max, active_time, visual_desc)
    )
    if wiki_url and iucn_status and rich >= 4:
        confidence = "high"
    elif sources and rich >= 2:
        confidence = "medium"
    else:
        confidence = "low"

    return {
        "scientific_name": sci,
        "common_name": common,
        "group": group,
        "family": family,
        "gbif_n_records": str(meta.get("gbif_n_records", 0)),
        "in_birdclef2024": "true" if str(meta.get("in_birdclef2024", "")).lower() == "true" else "false",
        "endemic": endemic,
        "iucn_status": iucn_status,
        "habitats": habitats,
        "elev_min_m": elev_min,
        "elev_max_m": elev_max,
        "active_time": active_time,
        "active_months": active_months,
        "migratory_status": mig,
        "vocal": vocal,
        "call_description": call_desc,
        "visual_description": visual_desc,
        "similar_species": similar_species,
        "sensitive": sensitive,
        "sources": ";".join(sources),
        "confidence": confidence,
    }


def build_knowledge_table(batch_size: int = 25, workers: int = 8) -> pd.DataFrame:
    if not SPECIES_LIST_CSV.exists():
        select_species()

    sp_df = pd.read_csv(SPECIES_LIST_CSV)
    # Process must-haves first!
    sp_df["is_must"] = sp_df["selection_reason"].astype(str).str.contains("must_have")
    sp_df = sp_df.sort_values(["is_must", "group", "gbif_n_records"], ascending=[False, True, False]).reset_index(drop=True)
    all_species_set = set(sp_df["scientific_name"].astype(str).tolist())
    records = sp_df.to_dict(orient="records")

    total = len(records)
    # Phase 1: fetch GBIF + IUCN + Wikipedia summary + Wikidata P141 (cached)
    for start in range(0, total, batch_size):
        batch = records[start : start + batch_size]
        with cf.ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(lambda r: _fetch_one_species(r["scientific_name"]), batch))
        print(f"Cached metadata {start + 1}-{min(start + batch_size, total)} / {total}", flush=True)

    # Phase 2: fetch full Wikipedia plain-text extracts in batches of 20 titles
    _backfill_wiki_texts_batched(records, batch_size=20)

    # Phase 2b: retry missing GBIF + common-name Wikipedia fallback
    _backfill_missing_gbif_and_wiki(records, batch_size=20)

    # Phase 3: parse all rows from cache and save nilgiris_species.csv
    rows: list[dict] = []
    for meta in records:
        cache_fp = CACHE_DIR / f"{_safe_filename(meta['scientific_name'])}.json"
        fetched = json.loads(cache_fp.read_text(encoding="utf-8")) if cache_fp.exists() else {}
        rows.append(_parse_row(meta, fetched, all_species_set))

    out_df = pd.DataFrame(rows, columns=REQUIRED_COLUMNS)
    out_df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")
    print(f"Wrote {len(out_df)} rows -> {OUTPUT_CSV}", flush=True)
    return out_df


def _parse_only() -> pd.DataFrame:
    sp_df = pd.read_csv(SPECIES_LIST_CSV)
    sp_df["is_must"] = sp_df["selection_reason"].astype(str).str.contains("must_have")
    sp_df = sp_df.sort_values(["is_must", "group", "gbif_n_records"], ascending=[False, True, False]).reset_index(drop=True)
    all_species_set = set(sp_df["scientific_name"].astype(str).tolist())
    records = sp_df.to_dict(orient="records")
    rows = []
    for meta in records:
        cache_fp = CACHE_DIR / f"{_safe_filename(meta['scientific_name'])}.json"
        fetched = json.loads(cache_fp.read_text(encoding="utf-8")) if cache_fp.exists() else {}
        rows.append(_parse_row(meta, fetched, all_species_set))
    out_df = pd.DataFrame(rows, columns=REQUIRED_COLUMNS)
    out_df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")
    print(f"Re-parsed {len(out_df)} rows from cache -> {OUTPUT_CSV}", flush=True)
    return out_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Build/validate Nilgiris species knowledge table.")
    parser.add_argument("--select", action="store_true", help="Select ~300 species into knowledge/species_list.csv")
    parser.add_argument("--build", action="store_true", help="Fetch authoritative sources and write knowledge/nilgiris_species.csv")
    parser.add_argument("--parse-only", action="store_true", help="Re-parse nilgiris_species.csv from local cache without HTTP requests")
    parser.add_argument("--validate", action="store_true", help="Validate knowledge/nilgiris_species.csv")
    parser.add_argument("--target", type=int, default=300, help="Target total species count for --select")
    parser.add_argument("--workers", type=int, default=6, help="Concurrent HTTP workers for --build")
    args = parser.parse_args()

    if not args.select and not args.build and not args.parse_only and not args.validate:
        parser.print_help()
        sys.exit(1)

    rc = 0
    if args.select:
        select_species(target_total=args.target)
    if args.build:
        build_knowledge_table(workers=args.workers)
    elif args.parse_only:
        _parse_only()
    if args.validate:
        rc = validate_table()
    sys.exit(rc)


if __name__ == "__main__":
    main()
