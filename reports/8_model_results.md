# 8. Model results (written by `src/write_results_report.py`)

All numbers are copied from `reports/model_outputs/`; re-running the pipeline reproduces them.
Charts: `reports/figures/results_1` to `results_5`. Follows the Week 10 lecture (Forecasting):
baselines, ETS, ARIMA and machine learning on lags, compared on one honest walk-forward test,
with ranges, stationarity checks, residual checks, a calendar (Eid) test and an after-launch check.

## Set-up
- **Data:** national average prices of all 51 SPI items, 107 weeks
  (24-10-2024 to 10-12-2026).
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
- **Validation:** rolling-origin (walk-forward) backtest, 48 forecast origins with targets from January
  to December 2026. At each origin every model uses only data already observed
  (2,754 training rows in the first fold, 5,151 in the last). Nothing is shuffled.
- **80% ranges:** 10th–90th percentile of each item's earlier backtest errors, using only errors
  whose target week had already been observed.

## 1. Accuracy (lower is better; lowest value in bold, seasonal naive excluded)

**8 staples** (onions, tomatoes, potatoes, sugar, wheat flour, eggs, chicken, masoor), MAE in Rs per unit:

| Weeks ahead | Naive | ARIMA | ETS | Linear regression | XGBoost | Seasonal naive |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 13.48 | **12.81** | 13.18 | 13.06 | 16.55 | 135.75 |
| 2 | 22.42 | **21.55** | 21.99 | 22.01 | 25.46 | 135.75 |
| 3 | 30.15 | **28.38** | 29.21 | 28.90 | 34.65 | 135.75 |
| 4 | 36.45 | 35.00 | 34.90 | **34.66** | 40.17 | 135.75 |

Error compared with naive (negative = better than "same as last week"):

| Weeks ahead | ARIMA | ETS | Linear regression | XGBoost |
|---|---:|---:|---:|---:|
| 1 | -4.9% | -2.2% | -3.1% | +22.8% |
| 2 | -3.9% | -2.0% | -1.8% | +13.6% |
| 3 | -5.9% | -3.1% | -4.2% | +14.9% |
| 4 | -4.0% | -4.2% | -4.9% | +10.2% |

**All 51 items**, MAE in Rs per unit:

| Weeks ahead | Naive | ARIMA | ETS | Linear regression | XGBoost | Seasonal naive |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 7.70 | **7.63** | 8.15 | 8.48 | 8.96 | 91.65 |
| 2 | 12.92 | **12.68** | 13.75 | 14.29 | 14.08 | 91.65 |
| 3 | 17.31 | **16.73** | 18.57 | 19.21 | 19.21 | 91.65 |
| 4 | 20.81 | **20.16** | 22.40 | 23.60 | 23.55 | 91.65 |

| Weeks ahead | ARIMA | ETS | Linear regression | XGBoost |
|---|---:|---:|---:|---:|
| 1 | -0.9% | +5.8% | +10.1% | +16.4% |
| 2 | -1.9% | +6.4% | +10.6% | +9.0% |
| 3 | -3.3% | +7.3% | +11.0% | +11.0% |
| 4 | -3.1% | +7.6% | +13.4% | +13.2% |

MAPE one week ahead: staples naive 4.70%, ARIMA 4.60%,
linear 4.69%; all items naive 1.22%, ARIMA 1.21%.

**Staples one week ahead, MAE per item (Rs):**

| Item | Naive | ARIMA | ETS | Linear regression | XGBoost | Seasonal naive |
|---|---:|---:|---:|---:|---:|---:|
| Chicken Farm Broiler (Live) | **20.55** | 21.32 | 20.64 | 22.17 | 24.96 | 69.40 |
| Eggs Hen (Farm) | 8.81 | 8.18 | 8.52 | **8.17** | 8.23 | 51.28 |
| Onions | 7.65 | **7.61** | 7.69 | 7.63 | 10.68 | 44.92 |
| Potatoes | 1.65 | 1.58 | **1.48** | 1.53 | 1.62 | 29.97 |
| Pulse Masoor (Washed) | **1.14** | 1.14 | 1.15 | 1.16 | 1.15 | 31.66 |
| Sugar Refined | 0.60 | **0.46** | 0.47 | 0.75 | 0.63 | 28.64 |
| Tomatoes | **23.55** | 24.05 | 23.70 | 24.61 | 25.44 | 67.03 |
| Wheat Flour Bag | 43.86 | **38.18** | 41.74 | 38.49 | 59.67 | 763.10 |

Across all 51 items, the one-week MAE was lower than naive for 16 items with ARIMA,
17 with ETS, 7 with linear regression and 15 with XGBoost
(many items barely move, so naive is often exact).

## 2. How honest are the 80% price ranges? (target: 80%)

| Weeks ahead | Naive | ARIMA | ETS | Linear regression | XGBoost |
|---|---:|---:|---:|---:|---:|
| 1 | 83.0% | 78.2% | 73.0% | 66.3% | 69.9% |
| 2 | 78.8% | 77.2% | 71.3% | 61.0% | 67.8% |
| 3 | 75.6% | 74.0% | 71.1% | 56.1% | 63.9% |
| 4 | 71.3% | 71.3% | 68.9% | 53.0% | 60.8% |

## 3. ">5% rise next week" alerts (alert when estimated chance ≥ 50%)

| Model | Alerts | Real >5% rises | Correct alerts | Right when raised | Rises caught |
|---|---:|---:|---:|---:|---:|
| Naive | 13.0 | 74.0 | 5.0 | 38.5% | 6.8% |
| ARIMA | 28.0 | 74.0 | 11.0 | 39.3% | 14.9% |
| ETS | 35.0 | 74.0 | 8.0 | 22.9% | 10.8% |
| Linear regression | 22.0 | 74.0 | 8.0 | 36.4% | 10.8% |
| XGBoost | 52.0 | 74.0 | 13.0 | 25.0% | 17.6% |
| Seasonal naive | 207.0 | 74.0 | 17.0 | 8.2% | 23.0% |

## 4. Do Eid and Ramadan flags help? (lecture slides 6 and 18)

Eid moves about 11 days earlier each year, so a month number cannot capture it. We added flags from a
calendar table known in advance (Pakistan dates: Eid ul Fitr 31-03-2025 and 21-03-2026, Eid ul Adha
07-06-2025 and 27-05-2026, Ramadan days): Ramadan share of the week, "Eid in this week or the next 10 days"
for each Eid, for both the forecast week and the origin week, and Eid ul Adha × perishable.
Same backtest, one week ahead:

| Items | Model | MAE with Eid/Ramadan flags | MAE without |
|---|---|---:|---:|
| 8 staples | Linear regression | 13.11 | 13.06 |
| 8 staples | XGBoost | 16.39 | 16.55 |
| 8 staples (Eid weeks only) | Linear regression | 9.48 | 9.37 |
| 8 staples (Eid weeks only) | XGBoost | 10.95 | 11.01 |
| all items | Linear regression | 8.70 | 8.48 |
| all items | XGBoost | 8.92 | 8.96 |
| all items (Eid weeks only) | Linear regression | 11.01 | 9.75 |
| all items (Eid weeks only) | XGBoost | 9.01 | 8.79 |

For linear regression the flags made the error slightly **worse**. For XGBoost they helped slightly (about
1%), but XGBoost stays well behind naive and ARIMA. In the Eid weeks themselves, where they should matter
most, they did not help on all items. The training data holds only one earlier Eid of each kind, which is
not enough to learn the effect. Following "pick the simplest method that beats the baseline", the main
models leave the flags out. They are worth re-testing once a third year of data exists.

## 5. Checks before trusting a forecast (lecture slides 9, 10, 16)

- **Is the series steady? (ADF test, small p = steady.)** Of the 49 items whose price changed at all
  (2 never changed in two years), the **price level** is steady for only
  5, but the **weekly log change** is steady for 44.
  Example: wheat flour level p = 0.95, change p < 0.001.
  So every model works on log changes (log first, then one difference), and ARIMA uses d = 1. The
  items whose changes are not steady are mostly packaged goods whose price moves in rare steps.
- **ACF** (`results_5_stationarity_acf.png`): the price level stays similar for months (slowly fading
  bars), while weekly changes are close to zero after one week; no yearly pattern can be seen in two years.
- **ARIMA orders chosen:** (0, 1, 0) for 15, (1, 1, 0) for 10, (2, 1, 0) for 7, (1, 1, 1) for 6, (1, 1, 2) for 5, (2, 1, 1) for 3, (0, 1, 2) for 2, (0, 1, 1) for 2, (2, 1, 2) for 1 items.
- **Do the misses look random?** Ljung-Box test (4 lags) on each item's one-week-ahead errors; share of
  items with p > 0.05 (no pattern left): ARIMA 84%, ETS 88%, XGBoost 82%, Naive 56%, Linear regression 35%.
- **Every input is known on the forecast date:** past prices and calendar dates only.

## 6. After launch: the forecasts made on 05-11-2026 (lecture slides 15 and 16)

The dashboard went live with forecasts from the week ending 05-11-2026. They were saved
(`model_outputs/archive/forecast_made_2026-11-05.csv`) before PBS published the next weeks, and are now
scored against the real prices (`src/live_check.py`). 8 staples, MAE in Rs:

| Weeks ahead | Naive | ARIMA | ETS | Linear regression | XGBoost | Seasonal naive |
|---|---:|---:|---:|---:|---:|---:|
| 1 (2026-11-12) | 9.8 | 9.0 | 8.6 | **8.4** | 15.4 | 142.2 |
| 2 (2026-11-19) | 36.0 | 40.6 | 33.8 | 36.5 | **28.1** | 157.3 |
| 3 (2026-11-26) | 71.0 | 76.4 | 68.3 | 74.0 | **60.7** | 176.6 |
| 4 (2026-12-03) | 74.1 | 80.2 | 70.8 | 77.6 | **52.7** | 170.7 |

Real price inside the 80% range (8 staples):

| Weeks ahead | Naive | ARIMA | ETS | Linear regression | XGBoost |
|---|---:|---:|---:|---:|---:|
| 1 (2026-11-12) | 75% | 75% | 100% | 75% | 62% |
| 2 (2026-11-19) | 75% | 50% | 88% | 62% | 62% |
| 3 (2026-11-26) | 50% | 38% | 50% | 50% | 50% |
| 4 (2026-12-03) | 50% | 38% | 50% | 50% | 62% |

One week ahead, ARIMA, ETS and linear regression all beat naive. Three and four weeks ahead every method
missed badly: in November tomatoes fell by about half from their mid-November high and wheat flour rose
about 11%. This is a shock, not normal noise, so the 80% ranges held only about half of the staple prices.
XGBoost, the weakest model in the backtest, happened to do best 2–4 weeks ahead on this single date, which
shows how noisy one forecast date is; the 48-week backtest is the fairer comparison.

## What the numbers show
1. **"Same as last week" is the baseline to beat**, and it is hard to beat. "Same week last year" is far
   worse, because prices moved a lot between the two years.
2. **ARIMA is the best method for the 8 staples 1–3 weeks ahead**: 4.9% lower error than
   naive one week ahead and 4.0% four weeks ahead (at 4 weeks Linear regression is slightly lower,
   -4.9%). Across all 51 items ARIMA is -0.9% one week ahead and
   -3.1% four weeks ahead. In percentage terms (MAPE) ARIMA and naive are close.
   **Most of the rupee gain comes from wheat flour** (Rs 43.86 → 38.18);
   naive is still best for chicken, masoor and tomatoes.
3. **Linear regression helps for staples mainly through wheat flour** and is worse than naive across all
   items. **ETS** is close to ARIMA for staples but worse across all items. **XGBoost** is worse than the
   simple models in the backtest.
4. **Naive and ARIMA ranges are close to honest** (83% and 78% one week ahead);
   linear regression's are too narrow (66%).
5. **Sudden >5% rises and shocks are mostly not predictable from past prices** (section 3 and section 6).
6. **Recommendation for the household user:** use ARIMA for staples one or two weeks ahead, read the 80%
   range, treat rise alerts as a heads-up only, and expect bigger misses further ahead. Keep checking
   the error against naive after every new PBS week and refit weekly.
