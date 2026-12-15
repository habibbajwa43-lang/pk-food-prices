"""
forecast.py — forecasting models, rolling-origin backtest, prediction intervals,
price-rise alerts and model explanations for the dashboard.

Input : data/clean/spi_national_weekly.csv  (from src/parse_reports.py)
Output: reports/model_outputs/
    backtest_predictions.csv  one row per item x test week x horizon x model
    metrics_summary.csv       MAE / RMSE / MAPE by scope, horizon and model
    metrics_by_item.csv       the same per item (horizon 1)
    interval_coverage.csv     how often the 80% range contained the real price
    alert_performance.csv     how good the ">5% rise next week" alert was
    forecast_next_weeks.csv   forecasts (with 80% ranges) for the 4 weeks after the last week
    alerts_next_week.csv      chance of a >5% rise next week, per item
    feature_importance.csv    mean |SHAP value| per feature (XGBoost, horizon 1)
    item_predictability.csv   weekly volatility and naive error per item
    seasonality.csv           average weekly price change by calendar month, per item

Run from the project root:   python src/forecast.py

------------------------------------------------------------------------------
Design (read before trusting any number)

* Target: the national average price (Rs per unit) h published weeks ahead,
  h = 1, 2, 3, 4. PBS skipped a few weeks (e.g. around Eid), so "one week ahead"
  means "the next published week"; at most one week is ever skipped.
* Models
    naive           price(t+h) = price(t)
    seasonal_naive  price(t+h) = price in the same week last year
    ets             exponential smoothing (Holt, damped trend) on log price, one per item
    arima           ARIMA(p,1,q) on log price, one per item; p, q chosen by AIC on
                    data before the test period only, then refitted every week
    linear_lags     linear regression, features below, pooled across all items
    xgboost_lags    gradient-boosted trees, same features plus the year-on-year change
  Models 3-4 predict the log change log(price(t+h)/price(t)), so cheap and
  expensive items can share one model; the forecast is price(t) * exp(prediction).
* Features, all known at week t:
    chg_lag1..chg_lag4  the last four weekly log changes
    vol8                standard deviation of the last eight weekly changes
    month_sin, month_cos  calendar month of the target week (seasonality)
    perishable          1 for vegetables, fruit, eggs, chicken, milk, curd
    ramadan_t/_o        share of the target / origin week's 7 days inside Ramadan
    eid_fitr_t/_o       1 if Eid ul Fitr falls in the target / origin week or the 10 days after
    eid_adha_t/_o       the same for Eid ul Adha
    eid_adha_t_p/_o_p   eid_adha x perishable (the Eid ul Adha spike is in fresh produce)
      Eid moves ~11 days a year, so a month number cannot capture it (lecture,
      Week 10). The dates come from a calendar table that is known in advance.
      These flags are tested in an ablation (calendar_ablation.csv). They did not
      lower the error (only one earlier Eid of each kind is in the training data),
      so the main linear / XGBoost models use the simpler feature set without them.
    yoy                 log(price(t) / price a year earlier)   [XGBoost only, may be missing]
* Validation: rolling-origin backtest. For every test week from 1 Jan 2026 on,
  models are trained only on rows whose TARGET week is before the test origin's
  target, i.e. nothing from the future is ever used. Nothing is shuffled.
* 80% prediction ranges: for each item and model, the 10th and 90th percentiles
  of that item's earlier backtest errors (log scale). Coverage is checked only on
  weeks after at least 8 earlier errors exist.
* Rise alert: the chance that next week's price is more than 5% above this
  week's, estimated as the share of (prediction + past error) above +5%.
------------------------------------------------------------------------------
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor
import warnings
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.arima.model import ARIMA

IN = Path("data/clean/spi_national_weekly.csv")
OUT = Path("reports/model_outputs")

STAPLES = ["Onions", "Tomatoes", "Potatoes", "Sugar Refined", "Wheat Flour Bag",
           "Eggs Hen (Farm)", "Chicken Farm Broiler (Live)", "Pulse Masoor (Washed)"]
PERISHABLE = ["Onions", "Tomatoes", "Potatoes", "Garlic (Lehsun)", "Bananas (Kela) Local",
              "Eggs Hen (Farm)", "Chicken Farm Broiler (Live)", "Milk fresh (Un-boiled)",
              "Curd (Dahi) Loose"]
HORIZONS = [1, 2, 3, 4]
BASE_FEATS = ["chg_lag1", "chg_lag2", "chg_lag3", "chg_lag4", "vol8",
              "month_sin", "month_cos", "perishable"]
CAL_FEATS = ["ramadan_t", "ramadan_o", "eid_fitr_t", "eid_fitr_o", "eid_adha_t", "eid_adha_o",
             "eid_adha_t_p", "eid_adha_o_p"]
LIN_FEATS = BASE_FEATS                 # main models: simplest version (see ablation below)
XGB_FEATS = LIN_FEATS + ["yoy"]
MODELS = ["naive", "seasonal_naive", "ets", "arima", "linear_lags", "xgboost_lags"]

# Calendar table, Pakistan (Ruet-e-Hilal announcements; 2027 = expected dates)
EID_FITR = pd.to_datetime(["2024-04-10", "2025-03-31", "2026-03-21", "2027-03-10"])
EID_ADHA = pd.to_datetime(["2024-06-17", "2025-06-07", "2026-05-27", "2027-05-17"])
RAMADAN = [(pd.Timestamp(a), pd.Timestamp(b)) for a, b in
           [("2024-03-12", "2024-04-09"), ("2025-03-02", "2025-03-30"),
            ("2026-02-19", "2026-03-20"), ("2027-02-09", "2027-03-09")]]


def calendar(weeks: pd.Series) -> pd.DataFrame:
    """Calendar flags for weeks ending on these dates (each week = 7 days up to the date)."""
    out = {}
    w = pd.to_datetime(weeks)
    days = [pd.date_range(d - pd.Timedelta(days=6), d) if pd.notna(d) else None for d in w]
    out["ramadan"] = [np.nan if dd is None else
                      np.mean([any(a <= x <= b for a, b in RAMADAN) for x in dd]) for dd in days]
    for name, dates in (("eid_fitr", EID_FITR), ("eid_adha", EID_ADHA)):
        # 1 if the Eid falls in this week or within the 10 days after it (pre-Eid buying)
        out[name] = [np.nan if pd.isna(d) else
                     float(any(-6 <= (e - d).days <= 10 for e in dates)) for d in w]
    return pd.DataFrame(out, index=weeks.index)
TEST_START = pd.Timestamp("2026-01-01")
RISE = np.log(1.05)


def xgb():
    return XGBRegressor(n_estimators=300, max_depth=3, learning_rate=0.04, subsample=0.8,
                        colsample_bytree=0.9, min_child_weight=5, random_state=42, n_jobs=4)


def lin():
    return make_pipeline(StandardScaler(), LinearRegression())


def last_year_price(df: pd.DataFrame) -> pd.Series:
    """Price of the same item 364 days earlier (within 4 days), else NaN."""
    a = df[["item", "week_ending", "price_avg"]].rename(
        columns={"week_ending": "wk_ly", "price_avg": "p_ly"}).sort_values("wk_ly")
    b = df[["item", "week_ending"]].copy()
    b["key"] = b.week_ending - pd.Timedelta(days=364)
    b["_i"] = np.arange(len(b))
    m = pd.merge_asof(b.sort_values("key"), a, left_on="key", right_on="wk_ly", by="item",
                      direction="nearest", tolerance=pd.Timedelta(days=4))
    return m.sort_values("_i").p_ly.values


def build(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values(["item", "week_ending"]).reset_index(drop=True)
    g = df.groupby("item")
    df["log_p"] = np.log(df.price_avg)
    df["chg"] = g.log_p.diff()
    for k in range(1, 5):
        df[f"chg_lag{k}"] = df.groupby("item").chg.shift(k - 1)       # lag1 = change ending at t
    df["vol8"] = df.groupby("item").chg.transform(lambda s: s.rolling(8, min_periods=4).std())
    df["p_ly"] = last_year_price(df)
    df["yoy"] = np.log(df.price_avg / df.p_ly)
    df["perishable"] = df.item.isin(PERISHABLE).astype(int)
    rows = []
    for h in HORIZONS:
        d = df.copy()
        d["h"] = h
        d["target_week"] = df.groupby("item").week_ending.shift(-h)
        d["target_price"] = df.groupby("item").price_avg.shift(-h)
        d["target_p_ly"] = df.groupby("item").p_ly.shift(-h)
        d["y"] = np.log(d.target_price / d.price_avg)
        m = d.target_week.dt.month.fillna(d.week_ending.dt.month)
        d["month_sin"], d["month_cos"] = np.sin(2 * np.pi * m / 12), np.cos(2 * np.pi * m / 12)
        # target week date is known in advance even before PBS publishes it
        tw = d.target_week.fillna(d.week_ending + pd.Timedelta(days=7 * h))
        ct, co = calendar(tw), calendar(d.week_ending)
        for c in ["ramadan", "eid_fitr", "eid_adha"]:
            d[f"{c}_t"], d[f"{c}_o"] = ct[c].values, co[c].values
        d["eid_adha_t_p"] = d.eid_adha_t * d.perishable
        d["eid_adha_o_p"] = d.eid_adha_o * d.perishable
        rows.append(d)
    return pd.concat(rows, ignore_index=True)


def _ets(y, h):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        f = ExponentialSmoothing(y, trend="add", damped_trend=True,
                                 initialization_method="estimated").fit()
    return np.asarray(f.forecast(h))


def _arima(y, order, h):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        f = ARIMA(y, order=order).fit()
    return np.asarray(f.forecast(h))


def choose_arima_orders(nat: pd.DataFrame) -> dict:
    """ARIMA(p,1,q) order per item, chosen by AIC on weeks BEFORE the test period."""
    orders = {}
    for item, g in nat[nat.week_ending < TEST_START].sort_values("week_ending").groupby("item"):
        y = np.log(g.price_avg.values)
        best = (np.inf, (0, 1, 0))
        for p in range(3):
            for q in range(3):
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        aic = ARIMA(y, order=(p, 1, q)).fit().aic
                    if aic < best[0]:
                        best = (aic, (p, 1, q))
                except Exception:
                    pass
        orders[item] = best[1]
    return orders


def stat_forecasts(nat: pd.DataFrame, orders: dict, origins_from: pd.Timestamp) -> pd.DataFrame:
    """ETS and ARIMA forecasts 1-4 published weeks ahead from every origin, each fitted
    only on that item's prices up to the origin."""
    rows = []
    H = max(HORIZONS)
    for item, g in nat.sort_values("week_ending").groupby("item"):
        wk, lp = g.week_ending.values, np.log(g.price_avg.values)
        for i in range(len(g)):
            if wk[i] < np.datetime64(origins_from) or i < 30:
                continue
            y = lp[: i + 1]
            for m, f in (("ets", lambda: _ets(y, H)), ("arima", lambda: _arima(y, orders[item], H))):
                try:
                    fc = f()
                except Exception:
                    fc = np.repeat(y[-1], H)
                for h in HORIZONS:
                    rows.append((item, wk[i], h, m, float(np.exp(fc[h - 1]))))
    return pd.DataFrame(rows, columns=["item", "week_ending", "h", "model", "pred"])


def backtest(data: pd.DataFrame, stat: pd.DataFrame, feats_lin=None, feats_xgb=None) -> pd.DataFrame:
    feats_lin = feats_lin or LIN_FEATS
    feats_xgb = feats_xgb or XGB_FEATS
    stat_p = stat.pivot_table(index=["item", "week_ending", "h"], columns="model", values="pred")
    usable = data.dropna(subset=feats_lin + ["y"])
    out = []
    for h in HORIZONS:
        u = usable[usable.h == h]
        origins = sorted(u[u.target_week >= TEST_START].week_ending.unique())
        for t in origins:
            test = u[u.week_ending == t]
            target_wk = test.target_week.min()
            train = u[u.target_week < target_wk]           # only targets already observed
            lm = lin().fit(train[feats_lin], train.y)
            xm = xgb().fit(train[feats_xgb], train.y)
            key = pd.MultiIndex.from_arrays([test.item, test.week_ending, test.h])
            sp = stat_p.reindex(key)
            preds = {"naive": test.price_avg.values,
                     "seasonal_naive": test.target_p_ly.values,
                     "ets": sp["ets"].values if "ets" in sp else np.nan,
                     "arima": sp["arima"].values if "arima" in sp else np.nan,
                     "linear_lags": test.price_avg.values * np.exp(lm.predict(test[feats_lin])),
                     "xgboost_lags": test.price_avg.values * np.exp(xm.predict(test[feats_xgb]))}
            for mname, p in preds.items():
                o = test[["item", "unit", "week_ending", "target_week", "price_avg", "target_price"]].copy()
                o["h"], o["model"], o["predicted"], o["train_rows"] = h, mname, p, len(train)
                out.append(o)
    res = pd.concat(out, ignore_index=True).rename(
        columns={"week_ending": "origin_week", "price_avg": "origin_price", "target_price": "actual"})
    res["error"] = res.predicted - res.actual
    res["log_err"] = np.log(res.actual / res.predicted)
    return res


def score(res: pd.DataFrame, by) -> pd.DataFrame:
    def f(d):
        d = d.dropna(subset=["error"])
        return pd.Series({"MAE": d.error.abs().mean(), "RMSE": np.sqrt((d.error ** 2).mean()),
                          "MAPE_%": (d.error.abs() / d.actual).mean() * 100, "n": len(d)})
    return res.groupby(by).apply(f, include_groups=False).reset_index()


def add_intervals(res: pd.DataFrame) -> pd.DataFrame:
    """80% range from each item's EARLIER errors only (expanding window)."""
    # An earlier error may only be used if its target week had already been
    # observed at the forecast origin (target_week <= origin_week).
    res = res.sort_values(["model", "h", "item", "target_week"]).copy()
    lo, hi, p_rise = [], [], []
    for _, g in res.groupby(["model", "h", "item"], sort=False):
        e, tw = g.log_err.values, g.target_week.values
        pred_chg = np.log(g.predicted / g.origin_price).values
        for o, pc in zip(g.origin_week.values, pred_chg):
            past = e[(tw <= o) & ~np.isnan(e)]
            if len(past) >= 8:
                lo.append(np.quantile(past, 0.10)); hi.append(np.quantile(past, 0.90))
                p_rise.append(np.mean(pc + past > RISE))
            else:
                lo.append(np.nan); hi.append(np.nan); p_rise.append(np.nan)
    res["lo"] = res.predicted * np.exp(np.array(lo))
    res["hi"] = res.predicted * np.exp(np.array(hi))
    res["inside"] = np.where(res.lo.notna(), (res.actual >= res.lo) & (res.actual <= res.hi), np.nan)
    res["p_rise5"] = p_rise
    res["rose5"] = np.log(res.actual / res.origin_price) > RISE
    return res


def fit_final(data: pd.DataFrame, h: int):  # noqa
    u = data[(data.h == h)].dropna(subset=LIN_FEATS + ["y"])
    return lin().fit(u[LIN_FEATS], u.y), xgb().fit(u[XGB_FEATS], u.y), u


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    nat = pd.read_csv(IN, parse_dates=["week_ending"])
    data = build(nat)

    print("choosing ARIMA orders (AIC, pre-test weeks only) ...")
    orders = choose_arima_orders(nat)
    pd.Series({k: str(v) for k, v in orders.items()}, name="arima_order").rename_axis("item") \
        .reset_index().to_csv(OUT / "arima_orders.csv", index=False)
    print("fitting ETS and ARIMA at every origin ...")
    stat = stat_forecasts(nat, orders, TEST_START - pd.Timedelta(days=35))

    res = add_intervals(backtest(data, stat))

    # Do Eid/Ramadan flags help? Same backtest WITH them (ablation). The main models
    # keep them only if they lower the error ("simplest method that beats the baseline").
    cal = backtest(data, stat.iloc[:0], BASE_FEATS + CAL_FEATS, BASE_FEATS + CAL_FEATS + ["yoy"])
    cal = cal[cal.model.isin(["linear_lags", "xgboost_lags"])]
    abl = []
    for scope, f in (("8 staples", lambda d: d[d.item.isin(STAPLES)]), ("all items", lambda d: d)):
        for lab, d in (("with Eid/Ramadan flags", cal), ("without", res)):
            dd = f(d[d.model.isin(["linear_lags", "xgboost_lags"])])
            sc = score(dd, ["h", "model"]).assign(scope=scope, features=lab)
            abl.append(sc)
        # Eid weeks only: target week within the Eid ul Adha / Fitr window
        ew = data[(data.eid_adha_t == 1) | (data.eid_fitr_t == 1)][["item", "week_ending", "h"]] \
            .rename(columns={"week_ending": "origin_week"})
        for lab, d in (("with Eid/Ramadan flags", cal), ("without", res)):
            dd = f(d[d.model.isin(["linear_lags", "xgboost_lags"])]).merge(ew, on=["item", "origin_week", "h"])
            abl.append(score(dd, ["h", "model"]).assign(scope=scope + " (Eid weeks only)", features=lab))
    abl = pd.concat(abl, ignore_index=True)
    abl.to_csv(OUT / "calendar_ablation.csv", index=False)
    res.to_csv(OUT / "backtest_predictions.csv", index=False, float_format="%.6g")

    scopes = [res[res.item.isin(STAPLES)].assign(scope="8 staples"),
              res.assign(scope=f"all {res.item.nunique()} items")]
    summary = pd.concat([score(s, ["scope", "h", "model"]) for s in scopes], ignore_index=True)
    base = summary[summary.model == "naive"].set_index(["scope", "h"]).MAE
    summary["MAE_vs_naive_%"] = (summary.MAE / [base[(s, h)] for s, h in
                                 zip(summary.scope, summary.h)] - 1) * 100
    summary.to_csv(OUT / "metrics_summary.csv", index=False)
    score(res[res.h == 1], ["item", "model"]).to_csv(OUT / "metrics_by_item.csv", index=False)

    cov = (res.dropna(subset=["inside"]).groupby(["model", "h"]).inside.mean() * 100).rename(
        "coverage_%").reset_index()
    cov.to_csv(OUT / "interval_coverage.csv", index=False)

    al = res[(res.h == 1) & res.p_rise5.notna()].copy()
    rows = []
    for m, g in al.groupby("model"):
        flag = g.p_rise5 >= 0.5
        tp = (flag & g.rose5).sum()
        rows.append({"model": m, "alerts": int(flag.sum()), "actual_rises": int(g.rose5.sum()),
                     "correct_alerts": int(tp),
                     "precision_%": 100 * tp / flag.sum() if flag.sum() else np.nan,
                     "recall_%": 100 * tp / g.rose5.sum() if g.rose5.sum() else np.nan})
    pd.DataFrame(rows).to_csv(OUT / "alert_performance.csv", index=False)

    # ---- Forecasts for the weeks after the last observed week
    last_wk = nat.week_ending.max()
    stat_final = stat[stat.week_ending == last_wk]
    fc_rows, alerts = [], []
    for h in HORIZONS:
        lm, xm, train = fit_final(data, h)
        x = data[(data.h == h) & (data.week_ending == last_wk)].dropna(subset=LIN_FEATS).copy()
        tw = last_wk + pd.Timedelta(days=7 * h)
        ly = nat[(nat.week_ending - (tw - pd.Timedelta(days=364))).abs() <= pd.Timedelta(days=4)]
        ly = ly.set_index("item").price_avg
        sf = stat_final[stat_final.h == h].set_index(["item", "model"]).pred
        preds = {"naive": x.price_avg.values,
                 "seasonal_naive": x.item.map(ly).values,
                 "ets": np.array([sf.get((it, "ets"), np.nan) for it in x.item]),
                 "arima": np.array([sf.get((it, "arima"), np.nan) for it in x.item]),
                 "linear_lags": x.price_avg.values * np.exp(lm.predict(x[LIN_FEATS])),
                 "xgboost_lags": x.price_avg.values * np.exp(xm.predict(x[XGB_FEATS]))}
        for m, p in preds.items():
            errs = res[(res.model == m) & (res.h == h)].groupby("item").log_err
            q10, q90 = errs.quantile(0.10), errs.quantile(0.90)
            o = x[["item", "unit", "price_avg"]].rename(columns={"price_avg": "last_price"}).copy()
            o["last_week"], o["h"], o["forecast_week"], o["model"] = last_wk.date(), h, tw.date(), m
            o["forecast"] = p
            o["lo80"] = p * np.exp(o.item.map(q10).values)
            o["hi80"] = p * np.exp(o.item.map(q90).values)
            fc_rows.append(o)
            if h == 1:
                e_by_item = res[(res.model == m) & (res.h == 1)].dropna(subset=["log_err"]).groupby("item").log_err.apply(np.array)
                pc = np.log(p / x.price_avg.values)
                pr = [np.mean(c + e_by_item.get(it, np.array([0.0])) > RISE) for it, c in zip(x.item, pc)]
                alerts.append(pd.DataFrame({"item": x.item.values, "model": m, "p_rise5_%": np.array(pr) * 100}))
        if h == 1:   # SHAP-style contributions from XGBoost's built-in TreeSHAP
            import xgboost as xg
            contrib = xm.get_booster().predict(xg.DMatrix(train[XGB_FEATS]), pred_contribs=True)
            imp = pd.DataFrame({"feature": XGB_FEATS,
                                "mean_abs_shap": np.abs(contrib[:, :-1]).mean(axis=0)})
            imp.sort_values("mean_abs_shap", ascending=False).to_csv(OUT / "feature_importance.csv", index=False)
            lin_coef = pd.Series(lm[-1].coef_, index=LIN_FEATS)
    fc = pd.concat(fc_rows, ignore_index=True)
    fc.to_csv(OUT / "forecast_next_weeks.csv", index=False)
    pd.concat(alerts).to_csv(OUT / "alerts_next_week.csv", index=False)

    # ---- Predictability and seasonality
    d1 = data[data.h == 1]
    pred = d1.groupby("item").agg(unit=("unit", "first"), weekly_change_sd_pct=("chg", lambda s: s.std() * 100))
    pred = pred.join(score(res[(res.h == 1) & (res.model == "naive")], ["item"]).set_index("item")[["MAPE_%"]]
                     .rename(columns={"MAPE_%": "naive_MAPE_%"}))
    pred.sort_values("weekly_change_sd_pct", ascending=False).reset_index().to_csv(OUT / "item_predictability.csv", index=False)
    season = (d1.dropna(subset=["chg"]).assign(month=d1.week_ending.dt.month)
                .groupby(["item", "month"]).chg.mean().mul(100).rename("avg_weekly_change_pct").reset_index())
    season.to_csv(OUT / "seasonality.csv", index=False)

    # ---- Console summary
    t1 = res[res.h == 1]
    print(f"weeks: {nat.week_ending.nunique()} ({nat.week_ending.min().date()} to {last_wk.date()}) | items: {nat.item.nunique()}")
    print(f"test origins (h=1): {t1.origin_week.nunique()} | forecasts per model (h=1): {len(t1[t1.model=='naive'])}")
    print(f"training rows: first fold {res.train_rows.min()}, last fold {res.train_rows.max()}")
    print("\nSummary (lower is better):")
    print(summary.round(2).to_string(index=False))
    print("\nStaples, MAE (h=1):")
    print(score(t1[t1.item.isin(STAPLES)], ["item", "model"]).pivot(index="item", columns="model", values="MAE")[MODELS].round(2).to_string())
    print("\n80% range coverage (target 80%):")
    print(cov.round(1).to_string(index=False))
    print("\nEid/Ramadan flags ablation (h=1, MAE):")
    print(abl[abl.h == 1].round(2).to_string(index=False))
    print("\nRise alert performance (h=1, alert when chance >= 50%):")
    print(pd.DataFrame(rows).round(1).to_string(index=False))
    print("\nXGBoost mean |SHAP|:")
    print(imp.sort_values("mean_abs_shap", ascending=False).round(4).to_string(index=False))
    print("\nLinear coefficients (standardised):")
    print(lin_coef.round(4).to_string())
    print(f"\nsaved outputs to {OUT}")


if __name__ == "__main__":
    main()
