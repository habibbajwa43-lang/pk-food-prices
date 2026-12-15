"""
export_web.py — packs the pipeline outputs into one JSON file for the static website
in web/ (deployed on Vercel). The website does no modelling: every number it shows
comes from reports/model_outputs/ and data/clean/.

Run after the rest of the pipeline:   python src/export_web.py
Output: web/data/site.json
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

O = Path("reports/model_outputs")
STAPLES = ["Onions", "Tomatoes", "Potatoes", "Sugar Refined", "Wheat Flour Bag",
           "Eggs Hen (Farm)", "Chicken Farm Broiler (Live)", "Pulse Masoor (Washed)"]
MODELS = ["naive", "arima", "ets", "linear_lags", "xgboost_lags", "seasonal_naive"]


def r2(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 2)


nat = pd.read_csv("data/clean/spi_national_weekly.csv", parse_dates=["week_ending"])
weeks = sorted(nat.week_ending.unique())
wk = [pd.Timestamp(w).strftime("%Y-%m-%d") for w in weeks]
piv = nat.pivot(index="item", columns="week_ending", values="price_avg").reindex(columns=weeks)
units = nat.groupby("item").unit.first()
items = sorted(nat.item.unique())

fc = pd.read_csv(O / "forecast_next_weeks.csv")
bt = pd.read_csv(O / "backtest_predictions.csv", parse_dates=["target_week"])
bt_weeks = {h: sorted(bt[bt.h == h].target_week.unique()) for h in [1, 2, 3, 4]}
s = pd.read_csv(O / "metrics_summary.csv")
cov = pd.read_csv(O / "interval_coverage.csv")
ap = pd.read_csv(O / "alert_performance.csv")
al = pd.read_csv(O / "alerts_next_week.csv")
bi = pd.read_csv(O / "metrics_by_item.csv")
live = pd.read_csv(O / "live_check.csv")
lived = pd.read_csv(O / "live_check_detail.csv")
abl = pd.read_csv(O / "calendar_ablation.csv")
adf = pd.read_csv(O / "stationarity.csv")
lb = pd.read_csv(O / "residual_check.csv")
orders = pd.read_csv(O / "arima_orders.csv")
pred = pd.read_csv(O / "item_predictability.csv")
season = pd.read_csv(O / "seasonality.csv")
city = pd.read_csv("data/clean/spi_weekly_long.csv", parse_dates=["week_ending"])
city = city[city.reported]

site = {
    "meta": {"weeks": len(wk), "first": wk[0], "last": wk[-1], "items": len(items), "retrieved": "16 December 2026",
             "test_weeks": int(bt[bt.h == 1].origin_week.nunique()),
             "test_from": str(pd.Timestamp(bt_weeks[1][0]).date()), "test_to": str(pd.Timestamp(bt_weeks[1][-1]).date())},
    "staples": STAPLES,
    "weeks": wk,
    "items": [{"name": i, "unit": units[i], "staple": i in STAPLES} for i in items],
    "prices": {i: [r2(v) for v in piv.loc[i].values] for i in items},
    "forecast": {}, "backtest": {}, "bt_weeks": {h: [str(pd.Timestamp(w).date()) for w in v] for h, v in bt_weeks.items()},
}
for i in items:
    site["forecast"][i] = {}
    site["backtest"][i] = {}
    for m in MODELS:
        f = fc[(fc.item == i) & (fc.model == m)].sort_values("h")
        site["forecast"][i][m] = [[r.forecast_week, r2(r.forecast), r2(r.lo80), r2(r.hi80)] for r in f.itertuples()]
        site["backtest"][i][m] = {}
        for h in [1, 2, 3, 4]:
            b = bt[(bt.item == i) & (bt.model == m) & (bt.h == h)].set_index("target_week").predicted
            site["backtest"][i][m][h] = [r2(b.get(w, np.nan)) for w in bt_weeks[h]]

site["summary"] = [{k: (r2(v) if isinstance(v, float) else v) for k, v in r.items()} for r in s.to_dict("records")]
site["coverage"] = [{k: (r2(v) if isinstance(v, float) else v) for k, v in r.items()} for r in cov.to_dict("records")]
site["alert_perf"] = [{k: (r2(v) if isinstance(v, float) else v) for k, v in r.items()} for r in ap.to_dict("records")]
site["alerts"] = {m: {r.item: r2(r._3) for r in g.itertuples()} for m, g in al.groupby("model")}
site["by_item"] = {i: {r.model: r2(r.MAE) for r in g.itertuples()} for i, g in bi.groupby("item")}
site["live"] = [{k: (r2(v) if isinstance(v, float) else v) for k, v in r.items()} for r in live.to_dict("records")]
site["live_detail"] = {i: {m: [[r.forecast_week, r2(r.forecast), r2(r.actual), r2(r.lo80), r2(r.hi80)]
                               for r in gg.sort_values("h").itertuples()] for m, gg in g.groupby("model")}
                       for i, g in lived.groupby("item")}
site["ablation"] = [{k: (r2(v) if isinstance(v, float) else v) for k, v in r.items()} for r in abl[abl.h == 1].to_dict("records")]
site["adf"] = {r.item: [None if pd.isna(r.adf_p_log_price) else round(r.adf_p_log_price, 3),
                        None if pd.isna(r.adf_p_weekly_change) else round(r.adf_p_weekly_change, 3)] for r in adf.itertuples()}
site["ljung_box"] = {m: r2((g.ljung_box_p > 0.05).mean() * 100) for m, g in lb.groupby("model")}
site["arima_orders"] = dict(zip(orders.item, orders.arima_order))
site["volatility"] = {r.item: r2(r.weekly_change_sd_pct) for r in pred.itertuples()}
site["season"] = {i: [r2(g.set_index("month").avg_weekly_change_pct.get(mo, np.nan)) for mo in range(1, 13)]
                  for i, g in season.groupby("item")}
cw = sorted(city.week_ending.unique())
site["city_weeks"] = [str(pd.Timestamp(w).date()) for w in cw]
site["cities"] = {i: {c: [r2(v) for v in gg.set_index("week_ending").price_avg.reindex(cw).values]
                      for c, gg in g.groupby("city")} for i, g in city.groupby("item")}
out = Path("web/data/site.json")
out.write_text(json.dumps(site, separators=(",", ":"), allow_nan=False))
print(f"saved {out} ({out.stat().st_size / 1e6:.2f} MB)")
