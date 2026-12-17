"""EPA AirData download and raw readers (spec §4, Step 2).

Download rules [E11][E12]: requests with stream=True, timeout=60, generic User-Agent;
write <file>.part, run testzip(), then rename; 3 retries with 10/30/90 s backoff;
log size, SHA-256 and seconds per file. Existing zips are skipped only if they open.
"""
from __future__ import annotations

import hashlib
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from src import config as C
from src.io import opens, write_csv


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_one(name: str, raw: Path = C.RAW) -> dict:
    import requests
    dst = raw / name
    if opens(dst):
        return {"file": name, "bytes": dst.stat().st_size, "sha256": sha256(dst), "seconds": 0.0, "status": "existing"}
    if dst.exists():  # failed Gate 1b style check -> allowed to delete and re-download [E11]
        dst.unlink()
    part = dst.with_name(dst.name + ".part")
    url = C.EPA_BASE + name
    last = None
    for attempt, backoff in enumerate([0, 10, 30, 90]):
        if backoff:
            time.sleep(backoff)
        t = time.time()
        try:
            with requests.get(url, stream=True, timeout=60, headers={"User-Agent": C.USER_AGENT}) as r:
                r.raise_for_status()
                with open(part, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            with zipfile.ZipFile(part) as z:
                bad = z.testzip()
                if bad is not None:
                    raise IOError(f"testzip failed at {bad}")
            part.replace(dst)
            return {"file": name, "bytes": dst.stat().st_size, "sha256": sha256(dst),
                    "seconds": round(time.time() - t, 2), "status": f"downloaded (attempt {attempt + 1})"}
        except Exception as e:
            last = e
            if part.exists():
                part.unlink()
    raise RuntimeError(f"download failed for {name}: {last}")


def download_all(raw: Path = C.RAW, workers: int = 4):
    """Download every zip (4 parallel streams), log sizes/hashes to <OUT>/tables/raw_files.csv."""
    import pandas as pd
    raw.mkdir(parents=True, exist_ok=True)
    t = time.time()
    with ThreadPoolExecutor(workers) as ex:
        rows = list(ex.map(lambda n: download_one(n, raw), C.ZIP_NAMES))
    df = pd.DataFrame(rows)
    write_csv(C.TABLES / "raw_files.csv", df)
    print(df.to_string(index=False))
    print(f"total {df['bytes'].sum():,} bytes in {time.time() - t:.1f}s")
    return df


def zip_header(name: str, raw: Path = C.RAW) -> list[str]:
    """Column names of the CSV inside a raw zip, without reading the data."""
    import pandas as pd
    with zipfile.ZipFile(raw / name) as z:
        (csv,) = [n for n in z.namelist() if n.lower().endswith(".csv")]
        with z.open(csv) as f:
            return pd.read_csv(f, nrows=0).columns.tolist()


def read_zip_csv(name: str, usecols=None, raw: Path = C.RAW):
    """Read the single CSV inside a raw zip. Code columns stay zero-padded strings."""
    import pandas as pd
    dtype = {"State Code": str, "County Code": str, "Site Num": str, "Parameter Code": str,
             "POC": "int64", "Sample Duration": str, "Pollutant Standard": str, "Event Type": str}
    with zipfile.ZipFile(raw / name) as z:
        (csv,) = [n for n in z.namelist() if n.lower().endswith(".csv")]
        with z.open(csv) as f:
            df = pd.read_csv(f, usecols=usecols, dtype={k: v for k, v in dtype.items() if usecols is None or k in usecols},
                             low_memory=False)
    for col, width in C.CODE_COLS.items():
        if col in df:
            df[col] = df[col].str.strip().str.zfill(width)
    if "Parameter Code" in df:
        df["Parameter Code"] = df["Parameter Code"].str.strip()
    if "Event Type" in df:
        # pandas reads the literal string "None" as NaN; EPA uses "None" as a real event type
        df["Event Type"] = df["Event Type"].fillna("None").str.strip()
    if "Sample Duration" in df:
        df["Sample Duration"] = df["Sample Duration"].str.strip()
    return df


# --------------------------------------------------------------------------- shared helpers
RAW_USECOLS = ["State Code", "County Code", "Site Num", "Parameter Code", "POC", "Latitude", "Longitude",
               "Date Local", "Sample Duration", "Pollutant Standard", "Event Type", "Observation Count",
               "Arithmetic Mean"]
SITE_KEYS = ["State Code", "County Code", "Site Num"]


def add_site_id(df):
    df["site_id"] = df["State Code"] + df["County Code"] + df["Site Num"]
    return df


def dedup_event_standard(df, keys):
    """Step 2.3 (a) and (b).

    (a) Within each `keys` group (site, POC, date, Sample Duration) keep only the
        highest-priority Event Type: Included > None > Excluded. Wildfire-affected
        "Included" and "Excluded" versions of the same sample are never averaged [D1].
    (b) The rows left differ only in Pollutant Standard: keep the first after sorting.
    """
    pr = df["Event Type"].map(C.EVENT_PRIORITY)
    unknown = df.loc[pr.isna(), "Event Type"].unique().tolist()
    if unknown:
        raise ValueError(f"unknown Event Type values: {unknown}")
    df = df.assign(_ev=pr.astype("int8"))
    df = df[df["_ev"] == df.groupby(keys, sort=False)["_ev"].transform("min")]
    n_a = len(df)
    df = df.sort_values(keys + ["Pollutant Standard"], na_position="last", kind="mergesort")
    df = df.drop_duplicates(keys, keep="first").drop(columns="_ev")
    return df, n_a


# --------------------------------------------------------------------------- PM2.5 (Step 2)
def dedup_duration(df):
    """Step 2.3 (c): drop 1 HOUR rows with Observation Count < 18 [D17], then keep the
    highest-priority Sample Duration per (site, date): 24 HOUR > 24-HR BLK AVG > 1 HOUR."""
    unknown = sorted(set(df["Sample Duration"].unique()) - set(C.DURATION_PRIORITY))
    if unknown:
        raise ValueError(f"STOP: Sample Duration not on the priority list: {unknown}")
    partial = (df["Sample Duration"] == "1 HOUR") & (df["Observation Count"] < C.MIN_OBS_1HOUR)
    n_partial = int(partial.sum())
    df = df[~partial]
    dp = df["Sample Duration"].map({d: i for i, d in enumerate(C.DURATION_PRIORITY)}).astype("int8")
    keep = dp == dp.groupby([df["site_id"], df["Date Local"]], sort=False).transform("min")
    return df[keep], n_partial


def poc_mean(df):
    """Step 2.3 (d): average across POCs per (site, date)."""
    g = df.groupby(["site_id", "Date Local"], sort=False)
    out = g.agg(pm25=("Arithmetic Mean", "mean"), n_poc=("POC", "nunique"),
                duration=("Sample Duration", "first")).reset_index()
    return out


def site_attributes(df):
    """Static site attributes from the raw rows: codes, and the most common lat/lon."""
    s = (df.groupby("site_id")
           .agg(state=("State Code", "first"), county=("County Code", "first"), site=("Site Num", "first"),
                lat=("Latitude", lambda x: x.round(6).mode().iat[0]),
                lon=("Longitude", lambda x: x.round(6).mode().iat[0]))
           .reset_index())
    s["region"] = s["state"].map(C.STATE_TO_REGION)
    return s


def outliers(df):
    """Step 2.5 [D16]: clamp [-5, 0) to 0, drop < -5 or > 1000, flag 3xIQR per site (kept, never a feature)."""
    clamp = (df["pm25"] >= C.CLAMP_LOW) & (df["pm25"] < 0)
    below, above, nan = df["pm25"] < C.CLAMP_LOW, df["pm25"] > C.MAX_PM25, df["pm25"].isna()
    drop = below | above | nan
    counts = {"clamped_to_zero": int(clamp.sum()), "dropped_below_-5": int(below.sum()),
              "dropped_above_1000": int(above.sum()), "dropped_nan": int(nan.sum())}
    df = df.copy()
    df.loc[clamp, "pm25"] = 0.0
    df = df[~drop].copy()
    q = df.groupby("site_id")["pm25"].quantile([0.25, 0.75]).unstack()
    iqr = q[0.75] - q[0.25]
    lo = df["site_id"].map(q[0.25] - C.IQR_K * iqr)
    hi = df["site_id"].map(q[0.75] + C.IQR_K * iqr)
    df["iqr_flag"] = ((df["pm25"] < lo) | (df["pm25"] > hi)).astype("int8")
    counts["iqr_flagged"] = int(df["iqr_flag"].sum())
    return df, counts


def allocate_subset(elig, rows_per_site, rng_seed=C.SEED, target=C.SUBSET_TARGET):
    """Step 2.7 [D4][D21]. elig: DataFrame(site_id, region) of eligible sites;
    rows_per_site: Series site_id -> rows. Returns (selected site ids, log dict)."""
    import numpy as np
    log = {}
    rbar = float(rows_per_site.loc[elig["site_id"]].mean())
    K = int(round(target / rbar))
    counts = elig.groupby("region")["site_id"].nunique().reindex(C.REGIONS, fill_value=0)
    log.update(rbar=rbar, K=K, eligible_per_region=counts.to_dict())
    total_rows_all = int(rows_per_site.loc[elig["site_id"]].sum())
    if total_rows_all < C.ROWS_MIN:  # 7.8: keep everything
        log["rule"] = "all eligible rows < 300k: kept every eligible site"
        return sorted(elig["site_id"]), log
    base = counts.clip(upper=C.MIN_SITES_PER_REGION)
    alloc = base.copy()
    remaining = max(K - int(base.sum()), 0)
    # 7.3: split the remaining slots in proportion to eligible counts (largest remainder), capped by availability
    while remaining > 0:
        room = counts - alloc
        if room.sum() == 0:
            break
        w = counts.where(room > 0, 0).astype(float)
        share = w / w.sum() * remaining
        add = np.minimum(np.floor(share).astype(int), room)
        if add.sum() == 0:  # hand out single slots by largest fractional part
            frac = (share - np.floor(share)).where(room > 0, -1)
            add = (frac.rank(ascending=False, method="first") <= remaining).astype(int) * (room > 0)
            add = np.minimum(add, room)
        alloc += add
        remaining -= int(add.sum())
    rng = np.random.default_rng(rng_seed)
    chosen, pools = {}, {}
    for r in C.REGIONS:  # fixed region order, sorted site ids -> deterministic with seed 42
        ids = sorted(elig.loc[elig["region"] == r, "site_id"])
        perm = list(rng.permutation(ids)) if ids else []
        chosen[r], pools[r] = perm[:alloc[r]], perm[alloc[r]:]
        if 0 < len(ids) < C.MIN_SITES_PER_REGION:
            log.setdefault("sparse_regions", {})[r] = len(ids)
        if len(ids) == 0:
            log.setdefault("empty_regions", []).append(r)
    largest = counts.idxmax()

    def total():
        return int(sum(rows_per_site.loc[s].sum() for s in chosen.values() if s))

    adj = 0
    while total() > C.ROWS_MAX and len(chosen[largest]) > C.MIN_SITES_PER_REGION:
        pools[largest].insert(0, chosen[largest].pop())
        adj -= 1
    while total() < C.ROWS_MIN and pools[largest]:
        chosen[largest].append(pools[largest].pop(0))
        adj += 1
    log.update(alloc={r: len(v) for r, v in chosen.items()}, largest_region=largest,
               adjust_sites_in_largest=adj, rows_selected=total())
    return sorted(s for v in chosen.values() for s in v), log


# --------------------------------------------------------------------------- covariates (§4)
def choose_duration(df):
    """[D2] one Sample Duration per parameter: '1 HOUR' if present, else the most common."""
    vc = df["Sample Duration"].value_counts()
    return "1 HOUR" if "1 HOUR" in vc.index else vc.idxmax()


def load_param(prefix, code, counties=None):
    """Load one parameter across the 4 years, contiguous US, optionally only some (state, county)."""
    import pandas as pd
    cols = ["State Code", "County Code", "Site Num", "Parameter Code", "POC", "Date Local",
            "Sample Duration", "Pollutant Standard", "Event Type", "Arithmetic Mean"]
    parts = []
    for y in C.YEARS:
        d = read_zip_csv(f"daily_{prefix}_{y}.zip", usecols=cols)
        d = d[(d["Parameter Code"] == code) & (~d["State Code"].isin(C.NON_CONTIGUOUS))]
        if counties is not None:
            d = d[(d["State Code"] + d["County Code"]).isin(counties)]
        parts.append(d)
    return add_site_id(pd.concat(parts, ignore_index=True))


def site_daily_covariate(df):
    """Dedup a covariate per [D2]: chosen duration -> (a),(b) -> POC mean. Returns (site_id, date, value), log."""
    vc = df.value_counts(["Sample Duration", "Pollutant Standard"], dropna=False)
    dur = choose_duration(df)
    d = df[df["Sample Duration"] == dur]
    d, _ = dedup_event_standard(d, ["site_id", "POC", "Date Local", "Sample Duration"])
    out = d.groupby(["site_id", "Date Local"], sort=False)["Arithmetic Mean"].mean().rename("value").reset_index()
    log = {"duration_chosen": dur, "value_counts": {f"{k[0]} | {k[1]}": int(v) for k, v in vc.items()}}
    return out, log


def site_daily_wind(ws, wd):
    """[D3] u/v at (site, POC, date), then averaged across POCs. Never averages degrees."""
    import numpy as np
    k = ["site_id", "POC", "Date Local"]
    m = ws[k + ["Arithmetic Mean"]].rename(columns={"Arithmetic Mean": "ws"}).merge(
        wd[k + ["Arithmetic Mean"]].rename(columns={"Arithmetic Mean": "wd"}), on=k, how="inner")
    th = np.deg2rad(m["wd"])
    m["u"] = -m["ws"] * np.sin(th)
    m["v"] = -m["ws"] * np.cos(th)
    return m.groupby(["site_id", "Date Local"], sort=False)[["u", "v"]].mean().reset_index()


def join_with_county_fallback(base, cov, cols):
    """Join site-level covariate columns; fill gaps with the county's daily mean of the same columns.
    base needs site_id, county_key, Date Local. Returns base with cols + <col>_src (0 site, 1 county, 2 none)."""
    cov = cov.copy()
    cov["county_key"] = cov["site_id"].str[:5]
    county = cov.groupby(["county_key", "Date Local"], sort=False)[cols].mean().reset_index()
    out = base.merge(cov[["site_id", "Date Local", *cols]], on=["site_id", "Date Local"], how="left")
    cf = out[["county_key", "Date Local"]].merge(county, on=["county_key", "Date Local"], how="left")
    rates = {}
    for c in cols:
        site_ok = out[c].notna()
        fill = (~site_ok) & cf[c].notna().values
        out.loc[fill, c] = cf.loc[fill.values, c].values
        out[f"{c}_src"] = np.where(site_ok, 0, np.where(fill, 1, 2)).astype("int8")
        rates[c] = {"site": float(site_ok.mean()), "county": float(fill.mean()),
                    "total": float(out[c].notna().mean())}
    return out, rates


import numpy as np  # noqa: E402  (used by join_with_county_fallback)


if __name__ == "__main__":
    if sys.argv[1:] == ["download"]:
        download_all()
    else:
        print("usage: python -m src.data download")
