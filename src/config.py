"""Central configuration for the Zippto Night Owl analytics pipeline."""

from pathlib import Path
import json

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
PARQUET_DIR = DATA_DIR / "parquet"
SQL_DIR = ROOT_DIR / "sql"
OUTPUTS_DIR = ROOT_DIR / "outputs"
FIGURES_DIR = OUTPUTS_DIR / "figures"
REPORTS_DIR = ROOT_DIR / "reports"
NOTEBOOKS_DIR = ROOT_DIR / "notebooks"

# Raw input files (located in repository root)
RAW_FILES = {
    "orders": ROOT_DIR / "orders.csv",
    "customers": ROOT_DIR / "customers.csv",
    "stores": ROOT_DIR / "stores.csv",
    "riders": ROOT_DIR / "riders.csv",
    "experiment": ROOT_DIR / "experiment_assignment.csv",
    "cost_rider_by_hour": ROOT_DIR / "cost_rider_by_hour.csv",
    "cost_sheet": ROOT_DIR / "cost_sheet.json",
}

DB_PATH = DATA_DIR / "zippto.db"
DUCKDB_PATH = DATA_DIR / "zippto.duckdb"

# Business definitions (from questions.md)
LAUNCH_DATE_IST = "2026-09-28"
LAUNCH_TS_IST = "2026-09-28 00:00:00"
DATASET_START_DATE = "2026-08-03"
DATASET_END_DATE = "2026-11-22"  # 16 weeks = 112 days; 8 post-launch weeks = 56 nights
NIGHT_START_HOUR = 0
NIGHT_END_HOUR_EXCLUSIVE = 4  # 00:00 to 03:59:59 IST

# Explicit canonical city mapping (lowercased + trimmed -> canonical)
CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

CANONICAL_CITIES = ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad")


def load_cost_sheet() -> dict:
    """Load unit-economics assumptions from cost_sheet.json."""
    with RAW_FILES["cost_sheet"].open("r", encoding="utf-8") as f:
        return json.load(f)


def ensure_dirs() -> None:
    """Create generated artifact directories if missing."""
    for d in (DATA_DIR, PARQUET_DIR, OUTPUTS_DIR, FIGURES_DIR, REPORTS_DIR, NOTEBOOKS_DIR):
        d.mkdir(parents=True, exist_ok=True)
