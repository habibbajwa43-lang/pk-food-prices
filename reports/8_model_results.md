# 8. Model results (produced by `src/forecast.py` and `src/stationarity.py`)

All numbers are copied from `reports/model_outputs/`; re-running the pipeline reproduces them.
Charts: `reports/figures/results_1` to `results_5`. Updated 15-12-2026 to follow the Week 10
lecture (Forecasting): ETS and ARIMA added, Eid/Ramadan flags tested, ADF/ACF and residual checks added.

## Set-up
- **Data:** national average prices of all 51 SPI items, 102 weeks (24-10-2024 to 05-11-2026).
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
- **Validation:** rolling-origin (walk-forward) backtest, 43 forecast origins with targets from January
  to November 2026. At each origin every model uses only data already observed. Nothing is shuffled.
- **80% ranges:** 10th–90th percentile of each item's earlier backtest errors, using only errors
  whose target week had already been observed.

## 1. Accuracy (lower is better; lowest value in bold, seasonal naive excluded)

**8 staples** (onions, tomatoes, potatoes, sugar, wheat flour, eggs, chicken, masoor), MAE in Rs per unit:

| Weeks ahead | Naive | ARIMA | ETS | Linear regression | XGBoost | Seasonal naive |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 12.71 | **12.16** | 12.62 | 12.38 | 16.07 | 132.74 |
| 2 | 20.82 | **19.98** | 20.80 | 20.48 | 25.09 | 132.74 |
| 3 | 27.91 | **25.92** | 27.30 | 26.37 | 33.76 | 132.74 |
| 4 | 34.39 | 32.34 | 33.06 | **32.22** | 39.00 | 132.74 |

Error compared with naive (negative = better than "same as last week"):

| Weeks ahead | ARIMA | ETS | Linear regression | XGBoost |
|---|---:|---:|---:|---:|
| 1 | -4.3% | -0.7% | -2.6% | +26.4% |
| 2 | -4.0% | -0.1% | -1.6% | +20.5% |
| 3 | -7.1% | -2.2% | -5.5% | +20.9% |
| 4 | -6.0% | -3.9% | -6.3% | +13.4% |

**All 51 items**, MAE in Rs per unit:

| Weeks ahead | Naive | ARIMA | ETS | Linear regression | XGBoost | Seasonal naive |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 7.56 | **7.52** | 8.07 | 8.53 | 8.99 | 89.73 |
| 2 | 12.49 | **12.27** | 13.42 | 13.95 | 13.56 | 89.73 |
| 3 | 16.75 | **16.17** | 18.12 | 19.06 | 18.98 | 89.73 |
| 4 | 19.80 | **19.06** | 21.45 | 22.87 | 22.60 | 89.73 |

| Weeks ahead | ARIMA | ETS | Linear regression | XGBoost |
|---|---:|---:|---:|---:|
| 1 | -0.5% | +6.8% | +12.8% | +18.9% |
| 2 | -1.8% | +7.4% | +11.7% | +8.6% |
| 3 | -3.5% | +8.2% | +13.8% | +13.3% |
| 4 | -3.7% | +8.3% | +15.5% | +14.2% |

MAPE one week ahead: staples naive 4.52%, ARIMA 4.53%, linear 4.62%;
all items naive 1.20%, ARIMA 1.21%.

**Staples one week ahead, MAE per item (Rs):**

| Item | Naive | ARIMA | ETS | Linear regression | XGBoost | Seasonal naive |
|---|---:|---:|---:|---:|---:|---:|
| Chicken Farm Broiler (Live) | **20.95** | 21.72 | 21.05 | 22.92 | 25.83 | 68.03 |
| Eggs Hen (Farm) | 7.80 | 7.90 | 8.55 | **7.36** | 8.15 | 52.18 |
| Onions | **6.76** | 7.09 | 7.25 | 7.02 | 10.52 | 47.99 |
| Potatoes | 1.56 | 1.42 | **1.35** | 1.41 | 1.43 | 31.56 |
| Pulse Masoor (Washed) | 1.16 | 1.16 | **1.15** | 1.22 | 1.18 | 33.09 |
| Sugar Refined | 0.56 | **0.43** | 0.45 | 0.75 | 0.58 | 26.59 |
| Tomatoes | **22.89** | 24.20 | 23.06 | 24.76 | 23.38 | 70.57 |
| Wheat Flour Bag | 39.98 | **33.33** | 38.08 | 33.57 | 57.45 | 731.94 |

Across all 51 items, the one-week MAE was lower than naive for 13 items with ARIMA,
15 with ETS, 6 with linear regression and 14 with XGBoost.

## 2. How honest are the 80% price ranges? (target: 80%)

| Weeks ahead | Naive | ARIMA | ETS | Linear regression | XGBoost |
|---|---:|---:|---:|---:|---:|
| 1 | 83.1% | 77.8% | 72.2% | 63.6% | 69.4% |
| 2 | 78.9% | 76.8% | 70.4% | 58.0% | 67.5% |
| 3 | 75.5% | 73.7% | 70.1% | 52.7% | 62.1% |
| 4 | 70.8% | 70.9% | 67.5% | 48.9% | 58.8% |

## 3. ">5% rise next week" alerts (alert when estimated chance ≥ 50%)

| Model | Alerts | Real >5% rises | Correct alerts | Right when raised | Rises caught |
|---|---:|---:|---:|---:|---:|
| Naive | 13.0 | 66.0 | 5.0 | 38.5% | 7.6% |
| ARIMA | 27.0 | 66.0 | 10.0 | 37.0% | 15.2% |
| ETS | 34.0 | 66.0 | 8.0 | 23.5% | 12.1% |
| Linear regression | 21.0 | 66.0 | 7.0 | 33.3% | 10.6% |
| XGBoost | 46.0 | 66.0 | 12.0 | 26.1% | 18.2% |
| Seasonal naive | 168.0 | 66.0 | 15.0 | 8.9% | 22.7% |

## 4. Do Eid and Ramadan flags help? (lecture slides 6 and 18)

Eid moves about 11 days earlier each year, so a month number cannot capture it. We added flags from a
calendar table known in advance (Pakistan dates: Eid ul Fitr 31-03-2025 and 21-03-2026, Eid ul Adha
07-06-2025 and 27-05-2026, Ramadan days): Ramadan share of the week, "Eid in this week or the next 10 days"
for each Eid, for both the forecast week and the origin week, and Eid ul Adha × perishable.
Same backtest, one week ahead:

| Items | Model | MAE with Eid/Ramadan flags | MAE without |
|---|---|---:|---:|
| 8 staples | Linear regression | 12.43 | 12.38 |
| 8 staples | XGBoost | 15.87 | 16.07 |
| 8 staples (Eid weeks only) | Linear regression | 9.48 | 9.37 |
| 8 staples (Eid weeks only) | XGBoost | 10.95 | 11.01 |
| all items | Linear regression | 8.77 | 8.53 |
| all items | XGBoost | 8.86 | 8.99 |
| all items (Eid weeks only) | Linear regression | 11.01 | 9.75 |
| all items (Eid weeks only) | XGBoost | 9.01 | 8.79 |

For linear regression the flags made the error slightly **worse**. For XGBoost they helped slightly (about
1%), but XGBoost stays well behind naive and ARIMA. In the Eid weeks themselves, where they should matter
most, they did not help on all items. The training data holds only one earlier Eid of each kind, which is
not enough to learn the effect. Following "pick the simplest method that beats the baseline", the main
models leave the flags out. They are worth re-testing once a third year of data exists.

## 5. Checks before trusting a forecast (lecture slides 9, 10, 16)

- **Is the series steady? (ADF test, small p = steady.)** Of the 49 items whose price changed at all
  (2 never changed in two years), the **price level** is steady for only 5, but the
  **weekly log change** is steady for 42. Example: wheat flour level p = 0.89, change p < 0.001.
  So every model works on log changes (log first, then one difference), and ARIMA uses d = 1. The
  items whose changes are not steady are mostly packaged goods whose price moves in rare steps.
- **ACF** (`results_5_stationarity_acf.png`): the price level stays similar for months (slowly fading
  bars), while weekly changes are close to zero after one week — no strong yearly pattern can be seen
  in two years.
- **ARIMA orders chosen:** (0, 1, 0) for 15, (1, 1, 0) for 10, (2, 1, 0) for 7, (1, 1, 1) for 6, (1, 1, 2) for 5, (2, 1, 1) for 3, (0, 1, 2) for 2, (0, 1, 1) for 2, (2, 1, 2) for 1 items.
- **Do the misses look random?** Ljung-Box test (4 lags) on each item's one-week-ahead errors; share of
  items with p > 0.05 (no pattern left): ARIMA 90%, ETS 88%, XGBoost 84%, Naive 65%, Linear regression 35%.
  ARIMA leaves the least pattern in its misses.
- **Every input is known on the forecast date:** past prices and calendar dates only.
- **Structural breaks:** the ranges cover normal ups and downs, not shocks such as floods or tax changes.

## What the numbers show
1. **"Same as last week" is the baseline to beat**, and it is hard to beat. "Same week last year" is far
   worse, because prices moved a lot between the two years.
2. **ARIMA is the best method for the 8 staples**: 4.3% lower error than naive one week ahead
   and 6.0% four weeks ahead, the lowest of all methods 1–3 weeks ahead (linear regression is
   level at 4 weeks, -6.3%). Across all 51 items ARIMA is level with naive one week ahead
   (-0.5%) and better 2–4 weeks ahead (-3.7% at 4 weeks). In percentage terms (MAPE)
   ARIMA and naive are level one week ahead. **As with linear regression, most of the rupee gain comes from
   wheat flour** (Rs 39.98 → 33.33); ARIMA also helps sugar and potatoes, while naive stays best for
   chicken, onions and tomatoes.
3. **Linear regression helps for staples mainly through wheat flour**, the costliest staple, and is worse
   than naive across all items. **ETS** is close to naive. **XGBoost** is worse than the simple models:
   with about 5,000 noisy training rows the extra flexibility does not pay off.
4. **Naive and ARIMA ranges are close to honest** (83% and 78% one week ahead);
   linear regression's are too narrow (64%), so its range should not be trusted.
5. **Sudden >5% rises are mostly not predictable from past prices**: even the best alert is right only
   about a third of the time and catches a small share of real rises.
6. **Recommendation for the household user:** use ARIMA for staples, read the 80% range, and treat
   rise alerts as a heads-up only. Re-check the error against naive every month and retrain weekly.
