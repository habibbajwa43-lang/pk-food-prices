"""
results_charts.py — charts of the forecasting results, saved to reports/figures/.
Run after src/forecast.py:   python src/results_charts.py

  results_1_staples_history.png   two years of weekly prices, 8 staples (small multiples)
  results_2_error_by_horizon.png  average error (MAE) of each model, 1–4 weeks ahead, staples
  results_3_predictability.png    how much each item's price moves in a typical week
  results_4_range_coverage.png    how often the 80% price range contained the real price
  (results_5_stationarity_acf.png is made by src/stationarity.py)
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

FIG, OUT = Path("reports/figures"), Path("reports/model_outputs")
FIG.mkdir(parents=True, exist_ok=True)
INK, MUTED, GRID, SURF = "#0b0b0b", "#52514e", "#e6e5e0", "#fcfcfb"
COL = {"naive": "#2a78d6", "linear_lags": "#eb6834", "xgboost_lags": "#1baf7a", "seasonal_naive": "#eda100",
       "arima": "#8a5cd6", "ets": "#d6457f"}
NAME = {"naive": "Naive", "linear_lags": "Linear regression", "xgboost_lags": "XGBoost",
        "seasonal_naive": "Seasonal naive", "arima": "ARIMA", "ets": "ETS"}
STAPLES = ["Onions", "Tomatoes", "Potatoes", "Sugar Refined", "Wheat Flour Bag",
           "Eggs Hen (Farm)", "Chicken Farm Broiler (Live)", "Pulse Masoor (Washed)"]
SRC = "Source: Pakistan Bureau of Statistics, Weekly SPI (national average, 17 cities)."
plt.rcParams.update({"font.size": 11, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.facecolor": SURF,
                     "figure.facecolor": SURF, "axes.spines.top": False, "axes.spines.right": False})


def finish(fig, name, caption):
    fig.text(0.01, 0.01, caption, fontsize=9, color=MUTED)
    fig.savefig(FIG / name, dpi=150, bbox_inches="tight")
    plt.close(fig)


nat = pd.read_csv("data/clean/spi_national_weekly.csv", parse_dates=["week_ending"])

# 1. Two years of staple prices
fig, axes = plt.subplots(2, 4, figsize=(15, 6.5), sharex=True)
for ax, item in zip(axes.flat, STAPLES):
    s = nat[nat.item == item].sort_values("week_ending")
    ax.plot(s.week_ending, s.price_avg, color=INK, lw=2)
    first, last = s.price_avg.iloc[0], s.price_avg.iloc[-1]
    ax.set_title(f"{item}\nRs {first:,.0f} → Rs {last:,.0f} ({(last / first - 1) * 100:+.0f}%)",
                 fontsize=10, color=INK, loc="left")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.tick_params(axis="x", labelrotation=45, labelsize=8)
    ax.set_ylabel(f"Rs per {s.unit.iloc[0]}", fontsize=8)
def _chg(it):
    v = nat[nat.item == it].sort_values("week_ending").price_avg
    return (v.iloc[-1] / v.iloc[0] - 1) * 100
fig.suptitle(f"In two years potatoes fell {abs(_chg('Potatoes')):.0f}%, wheat flour rose {_chg('Wheat Flour Bag'):.0f}%, "
             "and tomato prices spiked three times",
             fontsize=14, color=INK, x=0.01, ha="left")
fig.tight_layout(rect=(0, 0.03, 1, 0.95))
finish(fig, "results_1_staples_history.png",
       f"Weekly national average prices, {nat.week_ending.min():%d %b %Y} to {nat.week_ending.max():%d %b %Y}. {SRC}")

# 2. Error vs the naive baseline, by horizon
NT = pd.read_csv(OUT / "backtest_predictions.csv", usecols=["h", "origin_week"]).query("h == 1").origin_week.nunique()
s = pd.read_csv(OUT / "metrics_summary.csv")
s = s[s.scope == "8 staples"]
order = ["arima", "linear_lags", "ets", "xgboost_lags"]
fig, ax = plt.subplots(figsize=(10, 5.2))
w = 0.2
for i, m in enumerate(order):
    d = s[s.model == m].sort_values("h")
    x = d.h + (i - 1.5) * w
    ax.bar(x, d["MAE_vs_naive_%"], width=w - 0.02, color=COL[m], label=NAME[m])
    for xi, v in zip(x, d["MAE_vs_naive_%"]):
        ax.text(xi, v + (0.6 if v >= 0 else -0.6), f"{v:+.1f}", ha="center",
                va="bottom" if v >= 0 else "top", fontsize=8, color=INK)
ax.axhline(0, color=INK, lw=1)
ax.text(4.42, 0.6, "naive = 0", fontsize=9, color=INK)
ax.set_xticks([1, 2, 3, 4], ["1 week ahead", "2 weeks", "3 weeks", "4 weeks"])
ax.set_xlim(0.5, 4.9)
ax.set_ylim(-11, 31)
ax.set_ylabel("Error (MAE) vs “same as last week”, %\n(below 0 = better)")
ax.legend(frameon=False, ncol=4, loc="upper right")
ax.grid(axis="y", color=GRID, lw=0.8)
ar = s[s.model == "arima"]["MAE_vs_naive_%"]
ax.set_title(f"For staples, ARIMA beats “same as last week” at every horizon "
             f"({abs(ar.max()):.0f}–{abs(ar.min()):.0f}% lower error)",
             fontsize=13, color=INK, loc="left")
sn = s[(s.model == "seasonal_naive") & (s.h == 1)]["MAE_vs_naive_%"].iloc[0]
fig.tight_layout(rect=(0, 0.1, 1, 1))
finish(fig, "results_2_error_by_horizon.png",
       f"8 staples, rolling-origin backtest, {NT} test weeks (Jan–Dec 2026). Most of the gain comes from wheat flour, the costliest staple.\nSeasonal naive not shown ({sn:+.0f}%).\n{SRC}")

# 3. Predictability
p = pd.read_csv(OUT / "item_predictability.csv").head(12).iloc[::-1]
fig, ax = plt.subplots(figsize=(9, 6))
ax.barh(p.item, p.weekly_change_sd_pct, color="#2a78d6", height=0.6)
for y, v in enumerate(p.weekly_change_sd_pct):
    ax.text(v + 0.3, y, f"{v:.1f}%", va="center", color=INK, fontsize=9)
ax.set_xlabel("Typical weekly price change (standard deviation, %)")
ax.grid(axis="x", color=GRID, lw=0.8)
ax.set_title("Tomato prices move about 22% in a typical week, more than twice any other item",
             fontsize=13, color=INK, loc="left")
finish(fig, "results_3_predictability.png", f"12 most volatile of 51 SPI items, Oct 2024–Dec 2026. {SRC}")

# 4. Range coverage
c = pd.read_csv(OUT / "interval_coverage.csv")
c = c[c.model != "seasonal_naive"]
fig, ax = plt.subplots(figsize=(10, 5))
w = 0.16
for i, m in enumerate(["naive", "arima", "ets", "linear_lags", "xgboost_lags"]):
    d = c[c.model == m].sort_values("h")
    ax.bar(d.h + (i - 2) * w, d["coverage_%"], width=w - 0.02, color=COL[m], label=NAME[m])
ax.axhline(80, color=INK, lw=1, ls="--")
ax.text(4.42, 81, "target 80%", color=INK, fontsize=9)
ax.set_xlim(0.5, 4.9)
ax.set_xticks([1, 2, 3, 4], ["1 week", "2 weeks", "3 weeks", "4 weeks"])
ax.set_ylim(0, 100)
ax.set_ylabel("Real price inside the 80% range (%)")
ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=5)
ax.grid(axis="y", color=GRID, lw=0.8)
ax.set_title("Naive and ARIMA ranges are close to honest; the regression models are over-confident",
             fontsize=13, color=INK, loc="left")
fig.tight_layout(rect=(0, 0.06, 1, 1))
finish(fig, "results_4_range_coverage.png", f"All 51 items, backtest Jan–Dec 2026. {SRC}")
print("saved results charts to", FIG)
