# %% [markdown]
# # 02 · Exploratory data analysis and visualization
# **Aggregation Air** (Quinn McCarthy, Itay Shemesh)
#
# This notebook (task T17) describes the cleaned PM2.5 data before any modeling. It uses
# `cleaned.parquet`, the measured daily values from notebook 01, **not** the imputed feature table, so
# that no figure shows a filled-in value. The one exception is the STL decomposition, which needs a gap-free
# series: there, and only there, gaps at one site are interpolated.
#
# It draws seven figures, runs Kruskal–Wallis tests across seasons and regions, and ends with **Gate 3**.
# Maps use the matplotlib route recorded at Gate 1 (longitude/latitude scatter), because kaleido timed out.

# %%
from src.checks import gate0
_ = gate0("02_eda_and_visualization")

# %%
import time
import numpy as np
import pandas as pd
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from IPython.display import Image, display
from scipy.stats import kruskal
from statsmodels.tsa.seasonal import STL

from src import config as C
from src.io import write_csv, write_json, save_fig, append_line
from src.models import load_panel

T_START = time.time()
np.random.seed(C.SEED)
LOG = C.LOGS / "lane_C.md"

# Plot style: recessive grid and axes, labels >= 11 pt, colorblind-safe palette.
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]          # categorical slots 1-4, fixed order
BLUE_SEQ = LinearSegmentedColormap.from_list(
    "blue_seq", ["#84b9f3", "#519ced", "#2370cd", "#1757ac", "#0e3d7e"])
DIVERGING = LinearSegmentedColormap.from_list(
    "blue_gray_orange", ["#1757ac", "#84b9f3", "#efefef", "#f9b99a", "#c4501a"])
plt.rcParams.update({
    "figure.dpi": 100, "savefig.dpi": C.FIG_DPI, "font.size": 11,
    "axes.labelsize": 12, "axes.titlesize": 13, "xtick.labelsize": 11, "ytick.labelsize": 11,
    "legend.fontsize": 11, "axes.edgecolor": AXIS, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
})
UNIT = "µg/m³"
FIG_FINITE = {}


def finish(fig, name, arrays):
    """Record whether every plotted array is finite, save at >= 150 dpi, show the saved PNG."""
    ok = all(np.isfinite(np.asarray(a, dtype=float)).all() for a in arrays)
    FIG_FINITE[name] = {"finite": bool(ok)}
    save_fig(fig, C.FIGURES / name, dpi=C.FIG_DPI)
    display(Image(filename=str(C.FIGURES / name)))
    print(f"{name}: plotted arrays finite = {ok}")


d = pd.read_parquet(C.PROCESSED / "cleaned.parquet",
                    columns=["site_id", "region", "lat", "lon", "date", "pm25",
                             "o3", "co", "no2", "so2", "temp", "rh", "u", "v"])
d["season"] = C.season_of_month(d["date"].dt.month)
d["season_name"] = pd.Categorical(np.array(C.SEASON_NAMES)[d["season"]], categories=C.SEASON_NAMES)
print(f"cleaned: {len(d):,} site-days, {d['site_id'].nunique()} sites, {d['date'].min().date()} to {d['date'].max().date()}")
print(f"site-days >= {C.UNHEALTHY} {UNIT}: {(d['pm25'] >= C.UNHEALTHY).sum():,} ({(d['pm25'] >= C.UNHEALTHY).mean():.2%})")
d["pm25"].describe().round(2)

# %% [markdown]
# ## Figure 1. National daily mean PM2.5
# For each calendar day, the mean over every site that reported that day, with a trailing 30-day rolling mean
# (at least 15 days present).

# %%
full = pd.date_range(C.DATA_START, C.DATA_END, freq="D")
nat = d.groupby("date")["pm25"].mean().reindex(full)
missing = nat.isna()
runs = missing.groupby((~missing).cumsum()).sum()
max_gap = int(runs.max()) if missing.any() else 0
observed = nat.dropna()
national_series = {"start": str(observed.index.min().date()), "end": str(observed.index.max().date()),
                   "n_days": int(observed.size), "max_gap_days": max_gap}
print(national_series)
roll = nat.rolling(30, min_periods=15).mean().dropna()

fig, ax = plt.subplots(figsize=(11, 4.6))
ax.plot(observed.index, observed.values, color="#84b9f3", lw=1, label="Daily national mean")
ax.plot(roll.index, roll.values, color="#1757ac", lw=2, label="30-day rolling mean")
ax.set_xlabel("Date")
ax.set_ylabel(f"PM2.5 ({UNIT})")
ax.set_title(f"Figure 1. National daily mean PM2.5 across {d['site_id'].nunique()} sites, 2021–2024")
ax.set_xlim(full[0], full[-1])
ax.set_ylim(bottom=0)
ax.legend(frameon=False, loc="upper left")
top = observed.nlargest(3)
print("highest national days:\n" + top.round(2).to_string())
print(f"national mean of daily means: {observed.mean():.2f}; median {observed.median():.2f}")
finish(fig, "eda_national_daily.png", [observed.values, roll.values])
yearly = observed.groupby(observed.index.year).mean().round(2)
print("yearly mean of the national series:\n" + yearly.to_string())

# %% [markdown]
# **Interpretation.** On a typical day the national average sits between about 5 and 10 µg/m³, far below the
# 35.5 µg/m³ Unhealthy line, and the yearly mean of the series falls from 8.51 µg/m³ in 2021 to 7.08 µg/m³ in 2024.
# Two summer episodes stand out: July–August 2021, and June 2023, when the national mean reached 34.64 µg/m³ on
# 28 June. Both match the timing of the large wildfire-smoke events of those summers. All 1,461 days have data, so the
# series has no gaps.

# %% [markdown]
# ## Figure 2. PM2.5 by season and region
# Box plots of site-day values. Boxes span the 25th–75th percentiles, the line is the median and whiskers reach
# 1.5 × IQR; points beyond the whiskers are not drawn, because with ~350k site-days they would cover the plot.
# Seasons are meteorological: winter is December–February.

# %%
fig, ax = plt.subplots(figsize=(13, 5.6))
w = 0.19
arrays, rows = [], []
for i, reg in enumerate(C.REGIONS):
    for j, sname in enumerate(C.SEASON_NAMES):
        x = d.loc[(d["region"] == reg) & (d["season"] == j), "pm25"].to_numpy()
        arrays.append(x)
        rows.append({"region": reg, "season": sname, "n": x.size, "mean": x.mean(), "median": np.median(x),
                     "p75": np.percentile(x, 75), "share_unhealthy": (x >= C.UNHEALTHY).mean()})
        bp = ax.boxplot(x, positions=[i + (j - 1.5) * (w + 0.02)], widths=w, showfliers=False, patch_artist=True,
                        medianprops=dict(color=INK, lw=1.5), whiskerprops=dict(color=INK2, lw=1),
                        capprops=dict(color=INK2, lw=1), boxprops=dict(edgecolor="white", lw=1))
        bp["boxes"][0].set_facecolor(SERIES[j])
ax.set_xticks(range(len(C.REGIONS)))
SHORT = {"Northern Rockies and Plains": "N. Rockies\n& Plains", "Upper Midwest": "Upper\nMidwest",
         "Ohio Valley": "Ohio\nValley"}
ax.set_xticklabels([SHORT.get(r, r) for r in C.REGIONS])
ax.set_xlabel("NOAA climate region")
ax.set_ylabel(f"Daily mean PM2.5 ({UNIT})")
ax.set_title("Figure 2. Daily PM2.5 by region and season, 2021–2024", pad=34)
ax.grid(axis="x", visible=False)
ax.set_ylim(bottom=0)
handles = [plt.Rectangle((0, 0), 1, 1, color=SERIES[j]) for j in range(4)]
ax.legend(handles, C.SEASON_NAMES, title=None, frameon=False, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0))
season_region = pd.DataFrame(rows)
write_csv(C.TABLES / "eda_season_region.csv", season_region.round(4))
finish(fig, "eda_season_region.png", arrays)
print(season_region.pivot(index="region", columns="season", values="median").reindex(C.REGIONS)[C.SEASON_NAMES].round(1).to_string())

# %% [markdown]
# **Interpretation.** Typical (median) values differ more between regions than between seasons. The South has the
# highest medians (7.0–9.0 µg/m³) and the Northern Rockies and Plains the lowest (3.5–5.8 µg/m³). Summer has the highest
# median in 7 of the 9 regions and spring the lowest in 6. The Northwest and West are the exceptions, with winter and fall
# as high as or higher than summer. Within each box the spread is large compared with the gaps between boxes, which is
# why the Kruskal–Wallis effect sizes below are small.

# %% [markdown]
# ## Figures 3 and 4. Site maps
# Each point is one monitoring site, placed by longitude and latitude (contiguous US). Figure 3 colors sites by
# their mean PM2.5 over 2021–2024; Figure 4 by the share of their observed days at or above 35.5 µg/m³
# (the "Unhealthy for Sensitive Groups" breakpoint used as the classification label).

# %%
site = (d.groupby("site_id")
          .agg(region=("region", "first"), lat=("lat", "first"), lon=("lon", "first"),
               n_days=("pm25", "size"), mean_pm25=("pm25", "mean"),
               share_unhealthy=("pm25", lambda s: (s >= C.UNHEALTHY).mean()))
          .reset_index())
write_csv(C.TABLES / "eda_site_summary.csv", site.round(5))
print(f"{len(site)} sites; mean PM2.5 ranges {site.mean_pm25.min():.2f}–{site.mean_pm25.max():.2f} {UNIT}")
print(f"sites with no day >= 35.5: {(site.share_unhealthy == 0).sum()}; highest share {site.share_unhealthy.max():.2%}")
print("highest-mean sites:\n" + site.nlargest(5, "mean_pm25")[["site_id", "region", "mean_pm25", "share_unhealthy"]].round(3).to_string(index=False))
print("region means of site means:\n" + site.groupby("region")[["mean_pm25", "share_unhealthy"]].mean().reindex(C.REGIONS).round(3).to_string())


def site_map(values, label, title, name, pct=False):
    fig, ax = plt.subplots(figsize=(11, 6.2))
    v = values * 100 if pct else values
    order = np.argsort(v.to_numpy())  # draw high values on top
    sc = ax.scatter(site["lon"].to_numpy()[order], site["lat"].to_numpy()[order], c=v.to_numpy()[order],
                    cmap=BLUE_SEQ, s=55, edgecolors="white", linewidths=0.8)
    cb = fig.colorbar(sc, ax=ax, shrink=0.8, pad=0.02)
    cb.set_label(label, fontsize=12)
    cb.outline.set_visible(False)
    ax.set_aspect(1 / np.cos(np.deg2rad(site["lat"].mean())))
    ax.set_xlabel("Longitude (°E)")
    ax.set_ylabel("Latitude (°N)")
    ax.set_title(title)
    finish(fig, name, [site["lon"], site["lat"], v])


site_map(site["mean_pm25"], f"Mean daily PM2.5 ({UNIT})",
         "Figure 3. Mean PM2.5 by monitoring site, 2021–2024", "eda_map_mean.png")

# %% [markdown]
# **Interpretation.** Site means range from 2.29 to 15.24 µg/m³. The four highest-mean sites are all in California's
# San Joaquin Valley (county codes 029, 019 and 031), at 13.6–15.2 µg/m³. The lightest points, the cleanest sites, are in
# the interior mountain West and the far north of the Upper Midwest, and sites in the East are moderate and fairly
# uniform.

# %%
site_map(site["share_unhealthy"], f"Share of days ≥ 35.5 {UNIT} (%)",
         "Figure 4. Share of days at or above 35.5 µg/m³ by monitoring site", "eda_map_unhealthy_share.png", pct=True)

# %% [markdown]
# **Interpretation.** Days at or above 35.5 µg/m³ are rare: 0.65% of all site-days, and 7 sites never reached
# that level. The highest shares, up to 7.19% of days, are again in the San Joaquin Valley, followed by sites in the
# Northwest and northern Rockies. This map does not simply repeat Figure 3. The South has the highest average of site
# means (8.98 µg/m³) but one of the lowest Unhealthy shares (0.2%), so a high average and frequent extreme days are
# different things. Extremes come from episodes such as smoke, and this is why the classification task is hard.

# %% [markdown]
# ## Figure 5. Spearman correlations
# Rank correlations between PM2.5, the previous day's PM2.5 at the same site, and the same-day co-pollutants and
# weather. Same-day values appear **only** here, for description; the models use them only at *t−1*. Each pair uses
# every site-day where both values are present (pairwise complete, at least 1,000 pairs).

# %%
lag = d[["site_id", "date", "pm25"]].assign(date=lambda x: x["date"] + pd.to_timedelta(1, unit="D")).rename(columns={"pm25": "pm25_prev"})
dd = d.merge(lag, on=["site_id", "date"], how="left")
cols = {"pm25": f"PM2.5 ({UNIT})", "pm25_prev": f"PM2.5 t−1 ({UNIT})", "o3": "O3 (ppm)", "co": "CO (ppm)",
        "no2": "NO2 (ppb)", "so2": "SO2 (ppb)", "temp": "Temperature (°F)", "rh": "RH (%)",
        "u": "Wind u (knots)", "v": "Wind v (knots)"}
corr = dd[list(cols)].corr(method="spearman", min_periods=1000)
npairs = dd[list(cols)].notna().astype(int).T @ dd[list(cols)].notna().astype(int)
corr_out = corr.copy(); corr_out.index.name = "variable"
write_csv(C.TABLES / "eda_spearman.csv", corr_out.round(4), index=True)
print("pairs with PM2.5 per variable:\n" + npairs["pm25"].to_string())
print("Spearman rho with PM2.5:\n" + corr["pm25"].drop("pm25").sort_values(key=np.abs, ascending=False).round(3).to_string())

fig, ax = plt.subplots(figsize=(10.5, 8.5))
im = ax.imshow(corr.to_numpy(), cmap=DIVERGING, vmin=-1, vmax=1)
labels = list(cols.values())
ax.set_xticks(range(len(labels))); ax.set_xticklabels(labels, rotation=40, ha="right")
ax.set_yticks(range(len(labels))); ax.set_yticklabels(labels)
ax.grid(False)
for s in ax.spines.values():
    s.set_visible(False)
for i in range(len(labels)):
    for j in range(len(labels)):
        ax.text(j, i, f"{corr.iat[i, j]:.2f}", ha="center", va="center", fontsize=10, color=INK)
cb = fig.colorbar(im, ax=ax, shrink=0.8, pad=0.02)
cb.set_label("Spearman ρ", fontsize=12); cb.outline.set_visible(False)
ax.set_xlabel("Variable (same day unless marked t−1)")
ax.set_ylabel("Variable (same day unless marked t−1)")
ax.set_title("Figure 5. Spearman rank correlations, site-days 2021–2024")
finish(fig, "eda_spearman.png", [corr.to_numpy()])

# %% [markdown]
# **Interpretation.** Yesterday's PM2.5 at the same site has by far the strongest link to today's (ρ = 0.68), which
# is why the lag features matter most in the forecasting models. Among same-day measurements, CO (ρ = 0.39) and NO2
# (ρ = 0.35) rise and fall with PM2.5, consistent with shared combustion sources. Temperature is weakly positive
# (ρ = 0.25) and ozone is unrelated (ρ = 0.00). These same-day values are shown only to describe the data; the models use
# the covariates only at *t−1*.

# %% [markdown]
# ## Figure 6. STL decomposition of the most complete panel site
# The site is the forecasting-panel site with the highest completeness (ties broken by the lowest `site_id`).
# Its missing days are linearly interpolated **for this figure only**; STL uses `period=365`.
#
# Four years give only four values for each day of the year, so the default local-linear seasonal smoother can
# pass almost exactly through them, and the first and last years then end up with a residual of nearly zero (we saw
# this in a draft run). Setting `seasonal_deg=0` makes the seasonal component a smoothed average of each calendar
# day across the four years instead. Robust fitting is off, because with it the June 2023 smoke spike was pushed
# into the seasonal component rather than the residual.

# %%
panel = load_panel()
stl_row = panel.sort_values(["completeness", "site_id"], ascending=[False, True]).iloc[0]
stl_site = stl_row["site_id"]
s = d.loc[d["site_id"] == stl_site].set_index("date")["pm25"].reindex(full)
n_interp = int(s.isna().sum())
s_f = s.interpolate(method="time", limit_direction="both")
print(f"STL site {stl_site} ({stl_row['region']}), completeness {stl_row['completeness']:.4f}, interpolated days: {n_interp}")
res = STL(s_f, period=365, seasonal_deg=0).fit()
comp = {"Observed": s_f, "Trend": res.trend, "Seasonal (period 365 d)": res.seasonal, "Residual": res.resid}

fig, axes = plt.subplots(4, 1, figsize=(11, 9), sharex=True)
for ax, (name, ser) in zip(axes, comp.items()):
    ax.plot(ser.index, ser.values, color="#257de0", lw=1 if name in ("Observed", "Residual") else 2)
    ax.set_ylabel(f"{name.split(' (')[0]}\n({UNIT})")
    if name == "Residual":
        ax.axhline(0, color=AXIS, lw=1)
axes[-1].set_xlabel("Date")
axes[0].set_title(f"Figure 6. STL decomposition of PM2.5 at site {stl_site} ({stl_row['region']}); "
                  f"{n_interp} missing day(s) interpolated")
fig.align_ylabels(axes)
finish(fig, "eda_stl.png", [v.values for v in comp.values()])
var_share = {k: float(np.var(v) / np.var(s_f)) for k, v in comp.items() if k != "Observed"}
print("variance of each component / variance of the series:", {k: round(v, 3) for k, v in var_share.items()})
print(f"trend range {res.trend.min():.2f}–{res.trend.max():.2f}; seasonal range {res.seasonal.min():.2f}–{res.seasonal.max():.2f}")
seas_month = res.seasonal.groupby(res.seasonal.index.month).mean().round(2)
print("mean seasonal component by month:\n" + seas_month.to_string())

# %% [markdown]
# **Interpretation.** At this Upper Midwest site (Iowa, state code 19; no days needed interpolating), the long-run
# trend stays between about 6 and 10 µg/m³ and accounts for only about 3% of the day-to-day variance. The seasonal pattern
# accounts for about a third and the residual for most of the rest. The seasonal component is highest in June–July and
# lowest in April; the exact values are printed above. The largest residuals are the smoke days of 27–28 June and
# 16 July 2023, which no seasonal pattern can anticipate; this is why one-day-ahead forecasts depend on yesterday's
# value more than on the calendar. With only four years, part of that episode also leaks into the seasonal estimate,
# so the same late-June and mid-July spikes repeat in every year of the seasonal panel.

# %% [markdown]
# ## Figure 7. PM2.5 by day of week
# Mean of all site-days for each day of the week, with a 95% confidence interval (mean ± 1.96 standard errors).

# %%
DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
g = d.groupby(d["date"].dt.dayofweek)["pm25"].agg(["mean", "std", "size", "median"])
g["ci"] = 1.96 * g["std"] / np.sqrt(g["size"])
g.index = DOW
dow_tab = g.round(4).reset_index(names="dow")
write_csv(C.TABLES / "eda_dow.csv", dow_tab)
print(g.round(3).to_string())

fig, ax = plt.subplots(figsize=(9, 4.8))
ax.errorbar(range(7), g["mean"], yerr=g["ci"], fmt="o", ms=8, color="#257de0", ecolor="#257de0",
            elinewidth=2, capsize=5, mec="white", mew=1.5, label="Mean with 95% CI")
ax.axhline(d["pm25"].mean(), color=INK2, lw=1, ls="--", label="Overall mean")
ax.set_xticks(range(7)); ax.set_xticklabels(DOW)
ax.set_xlabel("Day of week")
ax.set_ylabel(f"Mean daily PM2.5 ({UNIT})")
ax.set_title("Figure 7. Mean PM2.5 by day of week, all site-days 2021–2024")
ax.legend(frameon=False)
finish(fig, "eda_dow.png", [g["mean"].values, g["ci"].values])
print(f"weekday range of means: {g['mean'].max() - g['mean'].min():.3f} {UNIT} (max {g['mean'].idxmax()}, min {g['mean'].idxmin()})")

# %% [markdown]
# **Interpretation.** Mean PM2.5 is highest mid-week (Wednesday, 8.18 µg/m³) and lowest on Sunday (7.66 µg/m³) and
# Monday (7.70 µg/m³), consistent with weekday traffic and industrial activity. The whole spread is only 0.51 µg/m³,
# about 6.5% of the overall mean, so day of week matters much less than season, region or the previous day's value.

# %% [markdown]
# ## Kruskal–Wallis tests
# Do daily PM2.5 distributions differ across the four seasons, and across the nine regions? With ~350k site-days
# almost any difference is "significant", so the effect size matters more than p: ε² = H / (n − 1), read roughly as
# the share of rank variance explained by the grouping (about 0.01 small, 0.08 medium, 0.26 large).

# %%
def kw(col, order):
    groups = [d.loc[d[col] == k, "pm25"].to_numpy() for k in order]
    H, p = kruskal(*groups)
    n = int(sum(len(x) for x in groups))
    return {"H": float(H), "p": float(p), "epsilon2": float(H / (n - 1)), "k": len(groups), "n": n,
            "group_medians": {str(k): float(np.median(x)) for k, x in zip(order, groups)}}


kruskal_res = {"season": kw("season_name", C.SEASON_NAMES), "region": kw("region", C.REGIONS)}
kw_tab = pd.DataFrame([{"factor": k, **{x: v[x] for x in ("H", "p", "epsilon2", "k", "n")}} for k, v in kruskal_res.items()])
write_csv(C.TABLES / "eda_kruskal.csv", kw_tab)
print(kw_tab.to_string(index=False))
for k, v in kruskal_res.items():
    print(k, "medians:", {g_: round(m, 2) for g_, m in v["group_medians"].items()})

# %% [markdown]
# **Interpretation.** Both tests reject the hypothesis that the groups share one distribution. With 349,428 site-days
# that is expected, and the p-values are smaller than the computer can represent, so they print as 0.0. The effect sizes
# are small: region explains about 5.0% of the rank variance (ε² = 0.050, H ≈ 17,578, k = 9) and season about 2.5%
# (ε² = 0.025, H ≈ 8,688, k = 4). Region medians range from 4.25 µg/m³ (Northern Rockies and Plains) to 7.95 µg/m³
# (South), and season medians from 5.75 µg/m³ (spring) to 7.4 µg/m³ (summer).

# %% [markdown]
# ## Save metrics and run Gate 3

# %%
runtime = time.time() - T_START
metrics = {
    "_meta": {"cores": C.AA_CORES, "notebook": "02_eda_and_visualization", "run_mode": C.RUN_MODE},
    "kruskal": kruskal_res,
    "figures": FIG_FINITE,
    "national_series": national_series,
    "stl_site": str(stl_site),
    "stl": {"region": stl_row["region"], "completeness": float(stl_row["completeness"]),
            "interpolated_days": n_interp, "period": 365, "variance_share": var_share},
    "data": {"site_days": int(len(d)), "sites": int(d["site_id"].nunique()),
             "share_unhealthy": float((d["pm25"] >= C.UNHEALTHY).mean()),
             "mean_pm25": float(d["pm25"].mean()), "median_pm25": float(d["pm25"].median())},
    "dow_mean": g["mean"].round(4).to_dict(),
    "runtime_seconds": round(runtime, 1),
}
write_json(C.METRICS / "metrics_eda.json", metrics)
append_line(LOG, f"- T17 notebook 02: {len(d):,} site-days, {d['site_id'].nunique()} sites; national series "
                 f"{national_series['start']}..{national_series['end']} max gap {max_gap} d; STL site {stl_site} "
                 f"({n_interp} days interpolated); runtime {runtime:.1f}s")
print(f"runtime {runtime:.1f}s")

# %%
from src.checks import gate3
_ = gate3()
