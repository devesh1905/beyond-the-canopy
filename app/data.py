"""Data loader, DATA_DIR toggle with fallback to mock, and feedback writer."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
REAL_DIR = REPO_ROOT / "outputs"
MOCK_DIR = REPO_ROOT / "outputs" / "mock"
FEEDBACK_CSV = REAL_DIR / "feedback.csv"

REQUIRED_FILES = (
    "results.parquet",
    "clusters.parquet",
    "umap.parquet",
    "metrics.json",
    "trends.parquet",
)

# Fallback scientific-name -> taxonomic group mapping for Trends & ecology
_KNOWN_GROUPS = {
    "Eumyias albicaudatus": "Bird",
    "Montecincla cachinnans": "Bird",
    "Sholicola major": "Bird",
    "Elachura formosa": "Bird",
    "Turdus simillimus": "Bird",
    "Ficedula nigrorufa": "Bird",
    "Columba elphinstonii": "Bird",
    "Anthus nilghiriensis": "Bird",
    "Zosterops palpebrosus": "Bird",
    "Myophonus horsfieldii": "Bird",
    "Trogon fasciatus": "Bird",
    "Lophura nycthemera": "Bird",
    "Gallus sonneratii": "Bird",
    "Cyornis pallidipes": "Bird",
    "Aegithina tiphia": "Bird",
    "Pellorneum ruficeps": "Bird",
    "Stachyridopsis rufifrons": "Bird",
    "Psilopogon viridis": "Bird",
    "Pericrocotus flammeus": "Bird",
    "Spilornis cheela": "Bird",
    "Ketupa zeylonensis": "Bird",
    "Glaucidium radiatum": "Bird",
    "Semnopithecus johnii": "Mammal",
    "Martes gwatkinsii": "Mammal",
    "Nilgiritragus hylocrius": "Mammal",
    "Rusa unicolor": "Mammal",
    "Muntiacus muntjak": "Mammal",
    "Sus scrofa": "Mammal",
    "Bos gaurus": "Mammal",
    "Panthera pardus": "Mammal",
    "Cuon alpinus": "Mammal",
    "Viverricula indica": "Mammal",
    "Ratufa indica": "Mammal",
    "Funambulus sublineatus": "Mammal",
    "Macaca radiata": "Mammal",
    "Raorchestes tinniens": "Amphibian",
    "Raorchestes signatus": "Amphibian",
    "Pseudophilautus wynaadensis": "Amphibian",
    "Ghatixalus variabilis": "Amphibian",
    "Troides minos": "Insect",
}


@dataclass
class DataBundle:
    data_dir: Path
    source_mode: str          # "real" or "mock"
    fell_back_to_mock: bool
    missing_real_files: list[str]
    results: pd.DataFrame
    clusters: pd.DataFrame
    umap: pd.DataFrame
    metrics: dict
    trends: pd.DataFrame


def missing_contract_files(directory: Path) -> list[str]:
    return [name for name in REQUIRED_FILES if not (directory / name).exists()]


def _ensure_mock_exists() -> None:
    if missing_contract_files(MOCK_DIR):
        try:
            from mock_data import generate_mock_data
        except ImportError:
            from app.mock_data import generate_mock_data

        generate_mock_data()


@st.cache_data(show_spinner=False)
def _read_parquet(path_str: str, mtime: float) -> pd.DataFrame:
    return pd.read_parquet(path_str)


@st.cache_data(show_spinner=False)
def _read_json(path_str: str, mtime: float) -> dict:
    with open(path_str, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _normalize_list_col(val) -> list[str]:
    if val is None:
        return []
    if isinstance(val, list):
        return [str(x) for x in val]
    if hasattr(val, "tolist"):
        return [str(x) for x in val.tolist()]
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return []
        try:
            parsed = json.loads(s)
            if isinstance(parsed, list):
                return [str(x) for x in parsed]
        except Exception:
            pass
        return [x.strip() for x in s.split(",") if x.strip()]
    return []


def infer_species_group(label: str | None) -> str:
    if not label:
        return "Other"
    if label in _KNOWN_GROUPS:
        return _KNOWN_GROUPS[label]
    low = label.lower()
    if any(k in low for k in ("raorchestes", "frog", "philautus", "ghatixalus")):
        return "Amphibian"
    if any(k in low for k in ("troides", "insect", "cicada", "moth")):
        return "Insect"
    return "Other"


def render_sidebar_controls() -> str:
    """Render DATA_DIR toggle in the sidebar and return selected mode."""
    st.sidebar.markdown("### Beyond the Canopy")
    st.sidebar.caption("Nilgiris Multimodal Biodiversity AI")

    if "data_dir_choice" not in st.session_state:
        st.session_state["data_dir_choice"] = (
            "Real (outputs/)" if not missing_contract_files(REAL_DIR) else "Mock (outputs/mock/)"
        )

    choice = st.sidebar.radio(
        "Data source (`DATA_DIR`)",
        options=["Mock (outputs/mock/)", "Real (outputs/)"],
        index=0 if "Mock" in st.session_state["data_dir_choice"] else 1,
        help="Switch between pipeline outputs in outputs/ and demo data in outputs/mock/. Automatically falls back to mock if real files are missing.",
    )
    st.session_state["data_dir_choice"] = choice
    return "real" if choice.startswith("Real") else "mock"


def load_bundle(requested_mode: str | None = None) -> DataBundle:
    if requested_mode is None:
        choice = st.session_state.get("data_dir_choice", "Mock (outputs/mock/)")
        requested_mode = "real" if str(choice).startswith("Real") else "mock"

    missing_real = missing_contract_files(REAL_DIR)
    fell_back = False

    if requested_mode == "real" and not missing_real:
        active_dir = REAL_DIR
        active_mode = "real"
    else:
        if requested_mode == "real" and missing_real:
            fell_back = True
        _ensure_mock_exists()
        active_dir = MOCK_DIR
        active_mode = "mock"

    def _p(name: str) -> pd.DataFrame:
        fp = active_dir / name
        return _read_parquet(str(fp), fp.stat().st_mtime).copy()

    def _j(name: str) -> dict:
        fp = active_dir / name
        return _read_json(str(fp), fp.stat().st_mtime)

    results = _p("results.parquet")
    clusters = _p("clusters.parquet")
    umap = _p("umap.parquet")
    metrics = _j("metrics.json")
    trends = _p("trends.parquet")

    # Normalize list-like columns safely
    for col in ("conformal_set", "neighbors"):
        if col in results.columns:
            results[col] = results[col].apply(_normalize_list_col)
        else:
            results[col] = [[] for _ in range(len(results))]

    if "timestamp" in results.columns:
        results["timestamp_dt"] = pd.to_datetime(results["timestamp"], errors="coerce")
    else:
        results["timestamp_dt"] = pd.NaT

    if "date" in trends.columns:
        trends["date_dt"] = pd.to_datetime(trends["date"], errors="coerce")

    if fell_back:
        st.warning(
            f"Real pipeline files missing in `outputs/` ({', '.join(missing_real)}). "
            "Falling back to `outputs/mock/`.",
            icon="⚠️",
        )

    return DataBundle(
        data_dir=active_dir,
        source_mode=active_mode,
        fell_back_to_mock=fell_back,
        missing_real_files=missing_real,
        results=results,
        clusters=clusters,
        umap=umap,
        metrics=metrics,
        trends=trends,
    )


def resolve_media(rel_path: str | None, data_dir: Path) -> Path | None:
    if not rel_path or not isinstance(rel_path, str):
        return None
    candidate = data_dir / "media" / rel_path
    if candidate.exists():
        return candidate
    # Fallback to real outputs/media/ if running in mock or vice-versa
    alt = (MOCK_DIR if data_dir == REAL_DIR else REAL_DIR) / "media" / rel_path
    if alt.exists():
        return alt
    return None


def source_badge(bundle: DataBundle) -> str:
    if bundle.source_mode == "real":
        return f"LIVE: outputs/ ({len(bundle.results)} obs)"
    return f"DEMO: outputs/mock/ ({len(bundle.results)} obs)"


def append_feedback(obs_id: str, action: str, label: str = "") -> Path:
    """Append a human-in-the-loop review row to outputs/feedback.csv."""
    FEEDBACK_CSV.parent.mkdir(parents=True, exist_ok=True)
    row = pd.DataFrame(
        [
            {
                "obs_id": obs_id,
                "action": action,
                "label": label,
                "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
        ]
    )
    write_header = not FEEDBACK_CSV.exists() or FEEDBACK_CSV.stat().st_size == 0
    row.to_csv(FEEDBACK_CSV, mode="a", header=write_header, index=False)
    return FEEDBACK_CSV


def load_feedback() -> pd.DataFrame:
    if not FEEDBACK_CSV.exists() or FEEDBACK_CSV.stat().st_size == 0:
        return pd.DataFrame(columns=["obs_id", "action", "label", "timestamp"])
    return pd.read_csv(FEEDBACK_CSV)
