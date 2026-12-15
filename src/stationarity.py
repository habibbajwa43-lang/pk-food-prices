"""
stationarity.py — the checks from the Week 10 lecture (slides 9, 10 and 16):

  1. Is the series steady (stationary)?  ADF test on each item's log price (level)
     and on its weekly log change. Small p (< 0.05) = steady.
  2. ACF: how alike is a week to the weeks before it? Shown for wheat flour
     (strong trend) and tomatoes (most volatile), level vs weekly change.
  3. Do the misses look random?  Ljung-Box test (4 lags) on each item's
     one-week-ahead backtest errors. p > 0.05 = no pattern left in the misses.

Run after src/forecast.py:   python src/stationarity.py
Outputs: reports/model_outputs/stationarity.csv, residual_check.csv,
         reports/figures/results_5_stationarity_acf.png
"""
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.stattools import acf, adfuller

warnings.simplefilter("ignore")
OUT, FIG = Path("reports/model_outputs"), Path("reports/figures")
INK, MUTED, GRID, SURF = "#0b0b0b", "#52514e", "#e6e5e0", "#fcfcfb"
SRC = "Source: Pakistan Bureau of Statistics, Weekly SPI (national average, 17 cities)."

nat = pd.read_csv("data/clean/spi_national_weekly.csv", parse_dates=["week_ending"])
rows = []
for item, g in nat.sort_values("week_ending").groupby("item"):
    lp = np.log(g.price_avg.values)
    ch = np.diff(lp)
    if np.ptp(lp) == 0:          # price never changed (administered price)
        rows.append({"item": item, "adf_p_log_price": np.nan, "adf_p_weekly_change": np.nan,
                     "level_steady": np.nan, "change_steady": np.nan, "note": "price never changed"})
        continue
    p_lvl = adfuller(lp, autolag="AIC")[1]
    p_chg = adfuller(ch, autolag="AIC")[1] if np.ptp(ch) > 0 else np.nan
    rows.append({"item": item, "adf_p_log_price": p_lvl, "adf_p_weekly_change": p_chg,
                 "level_steady": p_lvl < 0.05, "change_steady": p_chg < 0.05 if pd.notna(p_chg) else np.nan})
st = pd.DataFrame(rows)
st.to_csv(OUT / "stationarity.csv", index=False)

bt = pd.read_csv(OUT / "backtest_predictions.csv", parse_dates=["target_week"])
res_rows = []
for (m, item), g in bt[(bt.h == 1) & bt.model.isin(["naive", "arima", "ets", "linear_lags", "xgboost_lags"])] \
        .dropna(subset=["log_err"]).sort_values("target_week").groupby(["model", "item"]):
    e = g.log_err.values
    if np.ptp(e) == 0:
        continue
    p = acorr_ljungbox(e, lags=[4], return_df=True).lb_pvalue.iloc[0]
    res_rows.append({"model": m, "item": item, "ljung_box_p": p})
rc = pd.DataFrame(res_rows)
rc.to_csv(OUT / "residual_check.csv", index=False)

t = st.dropna(subset=["adf_p_log_price"])
print(f"ADF, {len(t)} items that changed price ({len(st) - len(t)} never changed): "
      f"log price steady for {int((t.adf_p_log_price < 0.05).sum())}, "
      f"weekly change steady for {int((t.adf_p_weekly_change < 0.05).sum())}")
print("Share of items whose 1-week misses look random (Ljung-Box p > 0.05):")
print((rc.groupby("model").ljung_box_p.apply(lambda p: (p > 0.05).mean() * 100)).round(1).to_string())

# Figure: level vs change, and their ACF bars
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.facecolor": SURF,
                     "figure.facecolor": SURF, "axes.spines.top": False, "axes.spines.right": False})
fig, axes = plt.subplots(2, 2, figsize=(13, 7))
for col, item in enumerate(["Wheat Flour Bag", "Tomatoes"]):
    g = nat[nat.item == item].sort_values("week_ending")
    lp = np.log(g.price_avg.values)
    ch = np.diff(lp)
    r = st.set_index("item").loc[item]
    ax = axes[0, col]
    ax.plot(g.week_ending, g.price_avg, color=INK, lw=1.8)
    ax.set_title(f"{item}: price level (ADF p = {r.adf_p_log_price:.2f}, not steady)" if r.adf_p_log_price >= 0.05
                 else f"{item}: price level (ADF p = {r.adf_p_log_price:.2f})", loc="left", color=INK, fontsize=11)
    ax.set_ylabel("Rs per unit")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.tick_params(axis="x", labelrotation=30, labelsize=8)
    ax = axes[1, col]
    lags = np.arange(1, 27)
    a_lvl, a_chg = acf(lp, nlags=26)[1:], acf(ch, nlags=26)[1:]
    ax.bar(lags - 0.2, a_lvl, width=0.4, color="#8a8984", label="price level")
    ax.bar(lags + 0.2, a_chg, width=0.4, color="#2a78d6", label="weekly change")
    band = 1.96 / np.sqrt(len(ch))
    ax.axhspan(-band, band, color="#2a78d6", alpha=0.08)
    ax.axhline(0, color=INK, lw=0.8)
    ax.set_ylim(-0.6, 1.05)
    ax.set_xlabel("weeks apart")
    ax.set_ylabel("ACF (1 = identical)")
    ax.set_title(f"ACF: level stays high for months; change is near 0 (ADF p = {r.adf_p_weekly_change:.3f}, steady)",
                 loc="left", color=INK, fontsize=10)
    ax.legend(frameon=False, loc="upper right")
    ax.grid(axis="y", color=GRID, lw=0.8)
fig.suptitle("Prices are not steady, but their weekly changes are, so the models work on log changes",
             x=0.01, ha="left", fontsize=14, color=INK)
fig.tight_layout(rect=(0, 0.04, 1, 0.95))
fig.text(0.01, 0.01, f"ADF = Augmented Dickey-Fuller test (small p = steady). Shaded band = no real link. {SRC}",
         fontsize=9, color=MUTED)
fig.savefig(FIG / "results_5_stationarity_acf.png", dpi=150, bbox_inches="tight")
print("saved", FIG / "results_5_stationarity_acf.png")
