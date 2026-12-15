"""
live_check.py — "someone watches the error after launch" (Week 10 lecture, slide 16).

The dashboard went live with forecasts made on the week ending 05-11-2026 for the
next four weeks (12-11, 19-11, 26-11 and 03-12-2026). Those forecasts were saved in
reports/model_outputs/archive/forecast_made_2026-11-05.csv before any of these weeks
were known. PBS has since published them, so here we score the forecasts against
the real prices. Nothing in this check was refitted or tuned after seeing the new weeks.

Run after src/parse_reports.py:   python src/live_check.py
Output: reports/model_outputs/live_check.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("reports/model_outputs")
STAPLES = ["Onions", "Tomatoes", "Potatoes", "Sugar Refined", "Wheat Flour Bag",
           "Eggs Hen (Farm)", "Chicken Farm Broiler (Live)", "Pulse Masoor (Washed)"]

fc = pd.read_csv(OUT / "archive/forecast_made_2026-11-05.csv", parse_dates=["forecast_week"])
nat = pd.read_csv("data/clean/spi_national_weekly.csv", parse_dates=["week_ending"])
m = fc.merge(nat[["item", "week_ending", "price_avg"]].rename(
    columns={"week_ending": "forecast_week", "price_avg": "actual"}), on=["item", "forecast_week"], how="inner")
m["abs_err"] = (m.forecast - m.actual).abs()
m["inside80"] = (m.actual >= m.lo80) & (m.actual <= m.hi80)
rows = []
for scope, d in (("8 staples", m[m.item.isin(STAPLES)]), ("all 51 items", m)):
    for (model, h), g in d.dropna(subset=["forecast"]).groupby(["model", "h"]):
        rows.append({"scope": scope, "model": model, "h": h, "target_week": g.forecast_week.iloc[0].date(),
                     "MAE": g.abs_err.mean(), "MAPE_%": (g.abs_err / g.actual).mean() * 100,
                     "inside_80_range_%": g.inside80.mean() * 100 if g.lo80.notna().any() else np.nan,
                     "n": len(g)})
res = pd.DataFrame(rows)
base = res[res.model == "naive"].set_index(["scope", "h"]).MAE
res["MAE_vs_naive_%"] = [(r.MAE / base[(r.scope, r.h)] - 1) * 100 for r in res.itertuples()]
res.to_csv(OUT / "live_check.csv", index=False)
m.to_csv(OUT / "live_check_detail.csv", index=False)
print(res.round(2).to_string(index=False))
