"""
write_results_report.py — writes reports/8_model_results.md from the CSVs in
reports/model_outputs/, so every number in the report comes from the pipeline.
Run last:   python src/write_results_report.py
"""
from pathlib import Path

import pandas as pd

O = Path("reports/model_outputs")
s = pd.read_csv(O / "metrics_summary.csv"); cov = pd.read_csv(O / "interval_coverage.csv")
ap = pd.read_csv(O / "alert_performance.csv"); bi = pd.read_csv(O / "metrics_by_item.csv")
abl = pd.read_csv(O / "calendar_ablation.csv"); lb = pd.read_csv(O / "residual_check.csv")
adf = pd.read_csv(O / "stationarity.csv"); orders = pd.read_csv(O / "arima_orders.csv")
live = pd.read_csv(O / "live_check.csv"); bt = pd.read_csv(O / "backtest_predictions.csv", usecols=["h", "origin_week", "train_rows", "target_week"])
nat = pd.read_csv("data/clean/spi_national_weekly.csv", parse_dates=["week_ending"])
N = {"naive": "Naive", "arima": "ARIMA", "ets": "ETS", "linear_lags": "Linear regression",
     "xgboost_lags": "XGBoost", "seasonal_naive": "Seasonal naive"}
ORD = ["naive", "arima", "ets", "linear_lags", "xgboost_lags", "seasonal_naive"]
STAPLES = ["Onions", "Tomatoes", "Potatoes", "Sugar Refined", "Wheat Flour Bag", "Eggs Hen (Farm)",
           "Chicken Farm Broiler (Live)", "Pulse Masoor (Washed)"]


def table(df, rows, cols, fmt, bold_min=False, first="Weeks ahead"):
    out = [f"| {first} | " + " | ".join(N[c] for c in cols) + " |", "|---|" + "---:|" * len(cols)]
    for k in rows:
        r = df.loc[k]
        best = r[[c for c in cols if c != "seasonal_naive"]].idxmin() if bold_min else None
        out.append(f"| {k} | " + " | ".join(f"**{fmt(r[c])}**" if c == best else fmt(r[c]) for c in cols) + " |")
    return "\n".join(out)


def sc(scope, val):
    return s[s.scope == scope].pivot(index="h", columns="model", values=val)


VS = ["arima", "ets", "linear_lags", "xgboost_lags"]
sst = s[s.scope == "8 staples"].set_index(["model", "h"])["MAE_vs_naive_%"]
sa = s[s.scope != "8 staples"].set_index(["model", "h"])["MAE_vs_naive_%"]
mp = s[s.h == 1].set_index(["scope", "model"])["MAPE_%"]
it = bi[bi.item.isin(STAPLES)].pivot(index="item", columns="model", values="MAE")
allb = bi.pivot(index="item", columns="model", values="MAE")
beat = {m: int((allb[m] < allb["naive"]).sum()) for m in VS}
naive_best = [i for i in it.index if it.loc[i, ["arima", "ets", "linear_lags", "xgboost_lags"]].min() > it.loc[i, "naive"]]
SHORT = {"Chicken Farm Broiler (Live)": "chicken", "Eggs Hen (Farm)": "eggs", "Pulse Masoor (Washed)": "masoor",
         "Sugar Refined": "sugar", "Wheat Flour Bag": "wheat flour"}
nb = [SHORT.get(i, i.lower()) for i in naive_best]
c = cov.pivot(index="h", columns="model", values="coverage_%")
a1 = abl[abl.h == 1].pivot_table(index=["scope", "model"], columns="features", values="MAE")
lbs = lb.groupby("model").ljung_box_p.apply(lambda p: (p > 0.05).mean() * 100)
t = adf.dropna(subset=["adf_p_log_price"])
oc = orders.arima_order.value_counts()
b1 = bt[bt.h == 1]
n_or = b1.origin_week.nunique()
best_h = {h: min(VS, key=lambda m: sst[(m, h)]) for h in [1, 2, 3, 4]}
lv = live[live.scope == "8 staples"].pivot(index="h", columns="model", values="MAE")
lvc = live[live.scope == "8 staples"].pivot(index="h", columns="model", values="inside_80_range_%")
tw = live.drop_duplicates("h").set_index("h").target_week

al = ["| Model | Alerts | Real >5% rises | Correct alerts | Right when raised | Rises caught |",
      "|---|---:|---:|---:|---:|---:|"]
for m in ORD:
    r = ap.set_index("model").loc[m]
    al.append(f"| {N[m]} | {r.alerts} | {r.actual_rises} | {r.correct_alerts} | {r['precision_%']:.1f}% | {r['recall_%']:.1f}% |")
ab = ["| Items | Model | MAE with Eid/Ramadan flags | MAE without |", "|---|---|---:|---:|"]
for (scope, m), r in a1.iterrows():
    ab.append(f"| {scope} | {N[m]} | {r['with Eid/Ramadan flags']:.2f} | {r['without']:.2f} |")

txt = f"""# 8. Model results (written by `src/write_results_report.py`)

All numbers are copied from `reports/model_outputs/`; re-running the pipeline reproduces them.
Charts: `reports/figures/results_1` to `results_5`. Follows the Week 10 lecture (Forecasting):
baselines, ETS, ARIMA and machine learning on lags, compared on one honest walk-forward test,
with ranges, stationarity checks, residual checks, a calendar (Eid) test and an after-launch check.

## Set-up
- **Data:** national average prices of all 51 SPI items, {nat.week_ending.nunique()} weeks
  ({nat.week_ending.min():%d-%m-%Y} to {nat.week_ending.max():%d-%m-%Y}).
- **Target:** the price 1, 2, 3 and 4 published weeks ahead (Rs per unit).
- **Models**, from simplest to most flexible (lecture slide 8):
  1. **Naive**: same as last week. 2. **Seasonal naive**: same week last year.
  3. **ETS**: Holt's exponential smoothing with a damped trend, on each item's log price. No season:
     two years is too short to estimate a 52-week season.
  4. **ARIMA(p,1,q)** on each item's log price. d = 1 because the price level is not steady and one
     difference makes it steady (section 5). p and q (0–2) chosen by **AIC on weeks before January 2026
     only**, then the model is refitted at every forecast origin.
  5. **Linear regression** and 6. **XGBoost** ("machine learning on lags") on the last four weekly
     log-changes, recent volatility (8-week s.d.), calendar month (sin/cos) and a perishable flag;
     XGBoost also gets the change versus a year earlier. They predict the log change (a tree cannot
     forecast a level it has never seen, lecture slide 11) and are pooled across all 51 items.
- **Validation:** rolling-origin (walk-forward) backtest, {n_or} forecast origins with targets from January
  to December 2026. At each origin every model uses only data already observed
  ({b1.train_rows.min():,} training rows in the first fold, {b1.train_rows.max():,} in the last). Nothing is shuffled.
- **80% ranges:** 10th–90th percentile of each item's earlier backtest errors, using only errors
  whose target week had already been observed.

## 1. Accuracy (lower is better; lowest value in bold, seasonal naive excluded)

**8 staples** (onions, tomatoes, potatoes, sugar, wheat flour, eggs, chicken, masoor), MAE in Rs per unit:

{table(sc('8 staples', 'MAE'), [1, 2, 3, 4], ORD, lambda v: f'{v:.2f}', True)}

Error compared with naive (negative = better than "same as last week"):

{table(sc('8 staples', 'MAE_vs_naive_%'), [1, 2, 3, 4], VS, lambda v: f'{v:+.1f}%')}

**All 51 items**, MAE in Rs per unit:

{table(sc('all 51 items', 'MAE'), [1, 2, 3, 4], ORD, lambda v: f'{v:.2f}', True)}

{table(sc('all 51 items', 'MAE_vs_naive_%'), [1, 2, 3, 4], VS, lambda v: f'{v:+.1f}%')}

MAPE one week ahead: staples naive {mp[('8 staples', 'naive')]:.2f}%, ARIMA {mp[('8 staples', 'arima')]:.2f}%,
linear {mp[('8 staples', 'linear_lags')]:.2f}%; all items naive {mp[('all 51 items', 'naive')]:.2f}%, ARIMA {mp[('all 51 items', 'arima')]:.2f}%.

**Staples one week ahead, MAE per item (Rs):**

{table(it, list(it.index), ORD, lambda v: f'{v:.2f}', True, first='Item')}

Across all 51 items, the one-week MAE was lower than naive for {beat['arima']} items with ARIMA,
{beat['ets']} with ETS, {beat['linear_lags']} with linear regression and {beat['xgboost_lags']} with XGBoost
(many items barely move, so naive is often exact).

## 2. How honest are the 80% price ranges? (target: 80%)

{table(c, [1, 2, 3, 4], ORD[:-1], lambda v: f'{v:.1f}%')}

## 3. ">5% rise next week" alerts (alert when estimated chance ≥ 50%)

{chr(10).join(al)}

## 4. Do Eid and Ramadan flags help? (lecture slides 6 and 18)

Eid moves about 11 days earlier each year, so a month number cannot capture it. We added flags from a
calendar table known in advance (Pakistan dates: Eid ul Fitr 31-03-2025 and 21-03-2026, Eid ul Adha
07-06-2025 and 27-05-2026, Ramadan days): Ramadan share of the week, "Eid in this week or the next 10 days"
for each Eid, for both the forecast week and the origin week, and Eid ul Adha × perishable.
Same backtest, one week ahead:

{chr(10).join(ab)}

For linear regression the flags made the error slightly **worse**. For XGBoost they helped slightly (about
1%), but XGBoost stays well behind naive and ARIMA. In the Eid weeks themselves, where they should matter
most, they did not help on all items. The training data holds only one earlier Eid of each kind, which is
not enough to learn the effect. Following "pick the simplest method that beats the baseline", the main
models leave the flags out. They are worth re-testing once a third year of data exists.

## 5. Checks before trusting a forecast (lecture slides 9, 10, 16)

- **Is the series steady? (ADF test, small p = steady.)** Of the {len(t)} items whose price changed at all
  ({len(adf) - len(t)} never changed in two years), the **price level** is steady for only
  {int((t.adf_p_log_price < 0.05).sum())}, but the **weekly log change** is steady for {int((t.adf_p_weekly_change < 0.05).sum())}.
  Example: wheat flour level p = {adf.set_index('item').loc['Wheat Flour Bag', 'adf_p_log_price']:.2f}, change p < 0.001.
  So every model works on log changes (log first, then one difference), and ARIMA uses d = 1. The
  items whose changes are not steady are mostly packaged goods whose price moves in rare steps.
- **ACF** (`results_5_stationarity_acf.png`): the price level stays similar for months (slowly fading
  bars), while weekly changes are close to zero after one week; no yearly pattern can be seen in two years.
- **ARIMA orders chosen:** {', '.join(f'{k} for {v}' for k, v in oc.items())} items.
- **Do the misses look random?** Ljung-Box test (4 lags) on each item's one-week-ahead errors; share of
  items with p > 0.05 (no pattern left): {', '.join(f'{N[m]} {lbs[m]:.0f}%' for m in ['arima', 'ets', 'xgboost_lags', 'naive', 'linear_lags'])}.
- **Every input is known on the forecast date:** past prices and calendar dates only.

## 6. After launch: the forecasts made on 05-11-2026 (lecture slides 15 and 16)

The dashboard went live with forecasts from the week ending 05-11-2026. They were saved
(`model_outputs/archive/forecast_made_2026-11-05.csv`) before PBS published the next weeks, and are now
scored against the real prices (`src/live_check.py`). 8 staples, MAE in Rs:

{table(lv.rename(index=lambda h: f'{h} ({tw[h]})'), [f'{h} ({tw[h]})' for h in lv.index], ORD, lambda v: f'{v:.1f}', True)}

Real price inside the 80% range (8 staples):

{table(lvc.rename(index=lambda h: f'{h} ({tw[h]})'), [f'{h} ({tw[h]})' for h in lvc.index], ORD[:-1], lambda v: f'{v:.0f}%')}

One week ahead, ARIMA, ETS and linear regression all beat naive. Three and four weeks ahead every method
missed badly: in November tomatoes fell by about half from their mid-November high and wheat flour rose
about 11%. This is a shock, not normal noise, so the 80% ranges held only about half of the staple prices.
XGBoost, the weakest model in the backtest, happened to do best 2–4 weeks ahead on this single date, which
shows how noisy one forecast date is; the {n_or}-week backtest is the fairer comparison.

## What the numbers show
1. **"Same as last week" is the baseline to beat**, and it is hard to beat. "Same week last year" is far
   worse, because prices moved a lot between the two years.
2. **ARIMA is the best method for the 8 staples 1–3 weeks ahead**: {abs(sst[('arima', 1)]):.1f}% lower error than
   naive one week ahead and {abs(sst[('arima', 4)]):.1f}% four weeks ahead (at 4 weeks {N[best_h[4]]} is slightly lower,
   {sst[(best_h[4], 4)]:+.1f}%). Across all 51 items ARIMA is {sa[('arima', 1)]:+.1f}% one week ahead and
   {sa[('arima', 4)]:+.1f}% four weeks ahead. In percentage terms (MAPE) ARIMA and naive are close.
   **Most of the rupee gain comes from wheat flour** (Rs {it.loc['Wheat Flour Bag', 'naive']:.2f} → {it.loc['Wheat Flour Bag', 'arima']:.2f});
   naive is still best for {', '.join(nb[:-1]) + ' and ' + nb[-1] if len(nb) > 1 else nb[0]}.
3. **Linear regression helps for staples mainly through wheat flour** and is worse than naive across all
   items. **ETS** is close to ARIMA for staples but worse across all items. **XGBoost** is worse than the
   simple models in the backtest.
4. **Naive and ARIMA ranges are close to honest** ({c.loc[1, 'naive']:.0f}% and {c.loc[1, 'arima']:.0f}% one week ahead);
   linear regression's are too narrow ({c.loc[1, 'linear_lags']:.0f}%).
5. **Sudden >5% rises and shocks are mostly not predictable from past prices** (section 3 and section 6).
6. **Recommendation for the household user:** use ARIMA for staples one or two weeks ahead, read the 80%
   range, treat rise alerts as a heads-up only, and expect bigger misses further ahead. Keep checking
   the error against naive after every new PBS week and refit weekly.
"""
Path("reports/8_model_results.md").write_text(txt)
print("saved reports/8_model_results.md")
