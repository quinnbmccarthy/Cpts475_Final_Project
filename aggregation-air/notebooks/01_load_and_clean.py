# %% [markdown]
# # 01 · Load and clean EPA AirData PM2.5 (2021–2024)
# **Aggregation Air** (Quinn McCarthy, Itay Shemesh) · CPTS 475 final project
#
# This notebook turns the 32 raw EPA AirData daily zips into one tidy site-day table
# (`cleaned.parquet`). It covers tasks T04–T08:
#
# 1. Load the `daily_88101` PM2.5 files and record the raw size.
# 2. Keep the contiguous US, then deduplicate in the fixed order: event type → pollutant standard → sample duration → POC mean.
# 3. Handle outliers, keep sites with ≥85% complete days, and assign NOAA climate regions.
# 4. Select a site subset of about 350k rows that covers every region.
# 5. Join the co-pollutant and weather covariates, with a county fallback, and record match rates.
#
# The last cell runs **Gate 2**.

# %%
# Gate 0: preflight (absolute OUT, thread limits, venv interpreter)
from src.checks import gate0
_ = gate0("01_load_and_clean")

# %%
import time, json
import numpy as np
import pandas as pd
from src import config as C
from src import data as D
from src.io import write_csv, write_parquet, write_json

T_START = time.time()
pd.set_option("display.width", 160)
C.ensure_dirs()
meta = {"_meta": {"cores": C.AA_CORES, "notebook": "01_load_and_clean", "run_mode": C.RUN_MODE}}
funnel = []  # (step, rows): must never increase


def step(name, n):
    funnel.append({"step": name, "rows": int(n)})
    print(f"{name:<55} {n:>12,}")

# %% [markdown]
# ## Data access
# The files come from the EPA AirData pre-generated daily files
# (<https://aqs.epa.gov/aqsweb/airdata/download_files.html>). This cell downloads any zip that is
# missing or broken into `data/raw/`. Zips that are already present and open are skipped.
# Each file's size and SHA-256 are logged, because EPA regenerates these files.

# %%
raw_files = D.download_all()

# %% [markdown]
# ## 1. Load the PM2.5 files (T04)
# We read only the columns we need. Code columns are read as zero-padded strings, because
# `State Code` includes the non-numeric value "CC" (Canada). Rows are filtered on **Parameter Code** 88101,
# never on the parameter name.

# %%
t = time.time()
parts, raw_rows = [], 0
raw_cols = len(D.zip_header("daily_88101_2021.zip"))
for y in C.YEARS:
    name = f"daily_88101_{y}.zip"
    d = D.read_zip_csv(name, usecols=D.RAW_USECOLS)
    raw_rows += len(d)
    parts.append(d)
pm = pd.concat(parts, ignore_index=True)
del parts
print(f"raw: {raw_rows:,} rows x {raw_cols} columns  (proposal stated 3,242,020 x 29)  [{time.time()-t:.1f}s]")
meta["raw"] = {"rows": raw_rows, "columns": raw_cols, "proposal_rows": 3242020, "proposal_columns": 29,
               "matches_proposal": bool(raw_rows == 3242020 and raw_cols == 29)}
step("raw rows (4 x daily_88101)", raw_rows)
pm = pm[pm["Parameter Code"] == "88101"]
step("Parameter Code == 88101", len(pm))

# %%
# Value counts that drive the dedup rules
vc = {c: pm[c].value_counts(dropna=False).to_dict() for c in ["Sample Duration", "Pollutant Standard", "Event Type"]}
for c, v in vc.items():
    print(c, v)
meta["raw_value_counts"] = {c: {str(k): int(n) for k, n in v.items()} for c, v in vc.items()}

# %% [markdown]
# ## 2. Contiguous US and deduplication (T05)
# A single site-day can appear on several rows: different POCs (instruments), sample durations,
# pollutant standards and event types. The order of the steps matters:
#
# - **(a)** Within one sample (site, POC, date, duration), keep the highest-priority event type
#   (Included > None > Excluded). Wildfire "Included" and "Excluded" copies of the same sample are never averaged.
# - **(b)** The copies left differ only in Pollutant Standard: keep the first.
# - **(c)** Per site-day, keep the best sample duration present (24 HOUR > 24-HR BLK AVG > 1 HOUR).
#   1-hour daily means need at least 18 hourly observations.
# - **(d)** Average across POCs.

# %%
pm = pm[~pm["State Code"].isin(C.NON_CONTIGUOUS)]
step("contiguous US (drop AK, HI, PR, VI, GU, MP, AS, CC, 80)", len(pm))
pm = D.add_site_id(pm)
sites_raw = D.site_attributes(pm)

pm, n_after_a = D.dedup_event_standard(pm, ["site_id", "POC", "Date Local", "Sample Duration"])
step("(a) one Event Type per sample", n_after_a)
step("(b) drop Pollutant Standard duplicates", len(pm))
pm, n_partial = D.dedup_duration(pm)
step("(c) best Sample Duration per site-day (1 HOUR needs >=18 obs)", len(pm))
meta["dedup"] = {"partial_1hour_rows_dropped": n_partial}
pmd = D.poc_mean(pm)
step("(d) mean across POCs -> site-days", len(pmd))
print("site-days by duration used:", pmd["duration"].value_counts().to_dict())
meta["dedup"]["duration_used"] = {k: int(v) for k, v in pmd["duration"].value_counts().items()}
del pm

# %% [markdown]
# ## 3. Tidy, outliers, completeness, regions (T06)

# %%
pmd["date"] = pd.to_datetime(pmd["Date Local"])
pmd = pmd.drop(columns="Date Local").drop_duplicates(["site_id", "date"]).sort_values(["site_id", "date"])
pmd = pmd[(pmd["date"] >= C.DATA_START) & (pmd["date"] <= C.DATA_END)]
step("tidy: parsed dates, unique (site, date), sorted", len(pmd))

pmd, out_counts = D.outliers(pmd)
step("outliers: drop < -5 or > 1000 (clamp [-5,0) to 0)", len(pmd))
print(out_counts)
meta["outliers"] = out_counts

valid_days = pmd.groupby("site_id")["date"].nunique()
completeness = valid_days / C.DAYS_TOTAL
keep_sites = completeness[completeness >= C.COMPLETENESS].index
pmd = pmd[pmd["site_id"].isin(keep_sites)]
step(f"sites with >= {C.COMPLETENESS:.0%} of {C.DAYS_TOTAL} days valid", len(pmd))
meta["completeness"] = {"sites_before": int(len(valid_days)), "sites_eligible": int(len(keep_sites))}

sites = sites_raw.set_index("site_id")
pmd = pmd.join(sites[["state", "county", "site", "lat", "lon", "region"]], on="site_id")
assert pmd["region"].notna().all(), "a contiguous state is missing from STATE_TO_REGION"
print(pmd.groupby("region")["site_id"].nunique().reindex(C.REGIONS))

# %% [markdown]
# ## 4. Site subset (T07)
# The instructor asked for a manageable subset with at least 250,000 rows that covers all years and
# a range of locations. We target about 350k rows:
#
# - K = round(350,000 / r̄) sites, where r̄ is the mean number of rows per eligible site.
# - Every region first gets min(5, its eligible sites).
# - The remaining slots are split in proportion to each region's eligible count.
# - Sites are sampled from sorted IDs with seed 42.

# %%
rows_per_site = pmd.groupby("site_id").size()
elig = pmd[["site_id", "region"]].drop_duplicates()
selected, sub_log = D.allocate_subset(elig, rows_per_site)
print(json.dumps(sub_log, indent=1, default=str))
pmd = pmd[pmd["site_id"].isin(selected)].reset_index(drop=True)
step("subset: allocated sites (seed 42)", len(pmd))
meta["subset"] = sub_log
meta["region_failure"] = {"empty_regions": sub_log.get("empty_regions", []),
                          "occurred": bool(sub_log.get("empty_regions"))}

# %% [markdown]
# ## 5. Covariates (T08)
# Covariates are co-pollutants (O3 and CO in ppm, NO2 and SO2 in ppb) and weather (temperature in °F,
# relative humidity in %, wind as u/v components in knots). For each parameter:
#
# - Keep one sample duration: "1 HOUR" if present, otherwise the most common one.
# - Apply dedup steps (a) and (b), then average across POCs.
# - Join on (site, date). If the site has no value, use the county's daily mean.
#
# Weather monitors are rarer than PM2.5 monitors, which is why the county fallback exists.
# Covariates enter the models only at *t−1* (see notebook 03).

# %%
pmd["county_key"] = pmd["state"] + pmd["county"]
pmd["Date Local"] = pmd["date"].dt.strftime("%Y-%m-%d")
counties = set(pmd["county_key"])
cov_log, rates = {}, {}
for feat, (prefix, code, unit) in C.COVARIATES.items():
    t = time.time()
    raw = D.load_param(prefix, code, counties=None)
    daily, lg = D.site_daily_covariate(raw)
    del raw
    daily = daily.rename(columns={"value": feat})
    pmd, r = D.join_with_county_fallback(pmd, daily, [feat])
    cov_log[feat] = {**lg, "unit": unit, "site_days": int(len(daily))}
    rates.update(r)
    print(f"{feat:<5} duration={lg['duration_chosen']!r:<12} site={r[feat]['site']:.3f} county={r[feat]['county']:.3f} total={r[feat]['total']:.3f} [{time.time()-t:.0f}s]")

# %%
# Wind: speed 61103 (knots) and direction 61104 (degrees). Averaged as u/v components, never as degrees.
t = time.time()
codes_present = set()
for y in C.YEARS:
    codes_present |= set(D.read_zip_csv(f"daily_WIND_{y}.zip", usecols=["Parameter Code"])["Parameter Code"].unique())
ws_code, wd_code = ("61103", "61104") if {"61103", "61104"} <= codes_present else C.WIND_FALLBACK
wind_fallback = ws_code != "61103"
print("wind codes:", ws_code, wd_code, "(fallback 61101/61102 used)" if wind_fallback else "")
ws = D.load_param("WIND", ws_code); wd = D.load_param("WIND", wd_code)
dur_ws, dur_wd = D.choose_duration(ws), D.choose_duration(wd)
ws_vc = ws.value_counts(["Sample Duration", "Pollutant Standard"], dropna=False)
wd_vc = wd.value_counts(["Sample Duration", "Pollutant Standard"], dropna=False)
ws, _ = D.dedup_event_standard(ws[ws["Sample Duration"] == dur_ws], ["site_id", "POC", "Date Local", "Sample Duration"])
wd, _ = D.dedup_event_standard(wd[wd["Sample Duration"] == dur_wd], ["site_id", "POC", "Date Local", "Sample Duration"])
uv = D.site_daily_wind(ws, wd)
del ws, wd
pmd, r = D.join_with_county_fallback(pmd, uv, ["u", "v"])
rates.update(r)
cov_log["wind"] = {"speed_code": ws_code, "direction_code": wd_code, "fallback_used": wind_fallback,
                   "duration_speed": dur_ws, "duration_direction": dur_wd, "site_days": int(len(uv)),
                   "value_counts_speed": {f"{k[0]} | {k[1]}": int(v) for k, v in ws_vc.items()},
                   "value_counts_direction": {f"{k[0]} | {k[1]}": int(v) for k, v in wd_vc.items()}}
print(f"wind u/v site={r['u']['site']:.3f} county={r['u']['county']:.3f} total={r['u']['total']:.3f} [{time.time()-t:.0f}s]")
meta["covariates"] = cov_log
meta["match_rates"] = rates

# %%
match_tbl = pd.DataFrame(rates).T.rename_axis("covariate").reset_index()
match_tbl["duration_chosen"] = match_tbl["covariate"].map(
    lambda c: cov_log[c]["duration_chosen"] if c in cov_log else cov_log["wind"]["duration_speed"])
write_csv(C.TABLES / "cleaning_match_rates.csv", match_tbl)
match_tbl

# %% [markdown]
# ## 6. Save

# %%
cols = ["site_id", "state", "county", "site", "county_key", "region", "lat", "lon", "date", "pm25",
        "n_poc", "duration", "iqr_flag", *C.COVARIATES, "u", "v",
        *[f"{c}_src" for c in [*C.COVARIATES, "u", "v"]]]
cleaned = pmd[cols].sort_values(["site_id", "date"]).reset_index(drop=True)
write_parquet(C.PROCESSED / "cleaned.parquet", cleaned)
funnel_df = pd.DataFrame(funnel)
write_csv(C.TABLES / "cleaning_funnel.csv", funnel_df)

by_year = cleaned["date"].dt.year.value_counts(normalize=True).sort_index()
by_region = cleaned.groupby("region")["site_id"].nunique().reindex(C.REGIONS, fill_value=0)
site_tbl = (cleaned.groupby(["region", "site_id"]).agg(state=("state", "first"), lat=("lat", "first"),
            lon=("lon", "first"), rows=("pm25", "size"), mean_pm25=("pm25", "mean")).reset_index())
write_csv(C.TABLES / "cleaning_sites.csv", site_tbl)
meta["final"] = {"rows": int(len(cleaned)), "sites": int(cleaned["site_id"].nunique()),
                 "year_share": {int(k): float(v) for k, v in by_year.items()},
                 "sites_per_region": {k: int(v) for k, v in by_region.items()},
                 "mean_pm25": float(cleaned["pm25"].mean())}
meta["funnel"] = funnel
meta["runtime_s"] = round(time.time() - T_START, 1)
write_json(C.METRICS / "metrics_data.json", meta)
print(funnel_df.to_string(index=False))
print(json.dumps(meta["final"], indent=1))

# %% [markdown]
# ## Gate 2

# %%
from src.checks import gate2
_ = gate2()
