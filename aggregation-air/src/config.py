"""Single source for paths, dates, thresholds, regions and core budgets (spec §0.2).

Everything that can differ between the normal run and the Lane R re-run comes from
environment variables set by src/run_nb.py:
  AA_OUTPUT_DIR  absolute output directory (outputs/ or outputs_rerun/)
  AA_RUN_MODE    "normal" or "rerun"
  AA_CORES       this notebook's core budget
  AA_LANE        lane letter (M = main, A/B/C, R)
"""
from __future__ import annotations

import os
from pathlib import Path

# ---------------------------------------------------------------- paths
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"  # never under OUT: Lane R reads the same raw zips [E18]

RUN_MODE = os.environ.get("AA_RUN_MODE", "normal")
OUT = Path(os.environ.get("AA_OUTPUT_DIR", str(ROOT / "outputs"))).resolve()
LANE = os.environ.get("AA_LANE", "M")

PROCESSED = OUT / "processed"
TABLES = OUT / "tables"
FIGURES = OUT / "figures"
METRICS = OUT / "metrics"
FLAGS = OUT / "flags"
LOGS = OUT / "logs"

# Routes chosen at Gate 1 are environment facts, so both runs read them from outputs/.
ROUTES_FILE = ROOT / "outputs" / "logs" / "routes.json"

# ---------------------------------------------------------------- compute
N_CORES = 24  # os.cpu_count() recorded at T02 (2026-12-16)
CORES = {
    "A": max(1, N_CORES // 2),                                   # nb 04
    "B": max(1, (3 * N_CORES) // 10),                            # nb 05
    "C": max(1, N_CORES - N_CORES // 2 - (3 * N_CORES) // 10),   # nb 02, 06
    "M": N_CORES,                                                # nb 01, 03, 07
}
NB_CORES = {"01": CORES["M"], "02": CORES["C"], "03": CORES["M"], "04": CORES["A"],
            "05": CORES["B"], "06": CORES["C"], "07": CORES["M"]}
AA_CORES = int(os.environ.get("AA_CORES", N_CORES))
THREAD_VARS = ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"]

SEED = 42

# ---------------------------------------------------------------- data
YEARS = [2021, 2022, 2023, 2024]
EPA_BASE = "https://aqs.epa.gov/aqsweb/airdata/"
USER_AGENT = "Mozilla/5.0 (compatible; generic-data-client/1.0)"

# file prefix -> parameter codes expected inside (spec §4)
FILE_PARAMS = {
    "88101": ["88101"],
    "44201": ["44201"],
    "42101": ["42101"],
    "42602": ["42602"],
    "42401": ["42401"],
    "TEMP": ["62101"],
    "WIND": ["61103", "61104"],   # fallback 61101/61102 is checked in nb 01
    "RH_DP": ["62201"],
}
WIND_FALLBACK = ("61101", "61102")
COVARIATES = {  # feature name -> (file prefix, parameter code, unit)
    "o3": ("44201", "44201", "ppm"),
    "co": ("42101", "42101", "ppm"),
    "no2": ("42602", "42602", "ppb"),
    "so2": ("42401", "42401", "ppb"),
    "temp": ("TEMP", "62101", "°F"),
    "rh": ("RH_DP", "62201", "%"),
}
ZIP_NAMES = [f"daily_{p}_{y}.zip" for p in FILE_PARAMS for y in YEARS]

REQUIRED_COLUMNS = ["State Code", "County Code", "Site Num", "Parameter Code", "Date Local",
                    "Arithmetic Mean", "Latitude", "Longitude", "Sample Duration",
                    "Pollutant Standard", "POC", "Event Type", "Observation Count"]
CODE_COLS = {"State Code": 2, "County Code": 3, "Site Num": 4}  # zero-padded widths

# ---------------------------------------------------------------- cleaning (Step 2)
NON_CONTIGUOUS = {"02", "15", "72", "78", "66", "69", "60", "CC", "80"}
EVENT_PRIORITY = {"Included": 0, "None": 1, "Excluded": 2}
DURATION_PRIORITY = ["24 HOUR", "24-HR BLK AVG", "1 HOUR"]
MIN_OBS_1HOUR = 18
CLAMP_LOW = -5.0       # values in [-5, 0) -> 0
MAX_PM25 = 1000.0      # drop above
IQR_K = 3.0            # flag only, never a feature
DAYS_TOTAL = 1461      # 2021-01-01 .. 2024-12-31
COMPLETENESS = 0.85
SUBSET_TARGET = 350_000
ROWS_MIN, ROWS_MAX, ROWS_FLOOR = 300_000, 400_000, 250_000
MIN_SITES_PER_REGION = 5

# ---------------------------------------------------------------- task (§5.2)
UNHEALTHY = 35.5
TRAIN_END = "2023-06-30"
VAL_START, VAL_END = "2023-07-01", "2024-06-30"
TEST_START, TEST_END = "2024-07-01", "2024-12-31"
DATA_START, DATA_END = "2021-01-01", "2024-12-31"
PANEL_PER_REGION = 2

# ---------------------------------------------------------------- regions (NOAA 9 climate regions)
REGION_STATES = {
    "Northwest": ["53", "41", "16"],                                  # WA OR ID
    "West": ["06", "32"],                                             # CA NV
    "Southwest": ["49", "08", "04", "35"],                            # UT CO AZ NM
    "Northern Rockies and Plains": ["30", "56", "38", "46", "31"],    # MT WY ND SD NE
    "Upper Midwest": ["27", "55", "26", "19"],                        # MN WI MI IA
    "Ohio Valley": ["17", "18", "39", "21", "47", "29", "54"],        # IL IN OH KY TN MO WV
    "South": ["20", "40", "48", "05", "22", "28"],                    # KS OK TX AR LA MS
    "Southeast": ["01", "13", "12", "45", "37", "51"],                # AL GA FL SC NC VA
    "Northeast": ["23", "33", "50", "36", "25", "44", "09", "34",
                  "42", "10", "24", "11"],                            # ME NH VT NY MA RI CT NJ PA DE MD DC
}
STATE_TO_REGION = {s: r for r, ss in REGION_STATES.items() for s in ss}
REGIONS = list(REGION_STATES)

# ---------------------------------------------------------------- tools
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
FIG_DPI = 150


def season_of_month(m):
    """Meteorological season index: 0 winter (DJF), 1 spring, 2 summer, 3 fall."""
    return (m % 12) // 3


SEASON_NAMES = ["Winter", "Spring", "Summer", "Fall"]


def ensure_dirs():
    for d in (PROCESSED, TABLES, FIGURES, METRICS, FLAGS, LOGS):
        d.mkdir(parents=True, exist_ok=True)
