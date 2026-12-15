# Pakistan Food Price Forecasting (PBS Weekly SPI)

Problem Solving with Data Science · ITU · Fall 2026
Laiba Amir (BSEDS-23057) · Habib Javaid Bajwa (BSEDS-23066)

## Question
Can historical weekly prices predict the price of essential items in urban Pakistan
1–4 weeks ahead, and does any model beat the simple guess that next week's price will be
the same as this week's?

**Stakeholder:** a household planning its food budget (also policymakers and
consumer-protection groups watching prices).

## Data
Pakistan Bureau of Statistics (PBS), Weekly Sensitive Price Indicator (SPI):
https://www.pbs.gov.pk/price-statistics/ (51 items, 50 markets, 17 cities).
- **National prices:** all 52 SPI Report Excel files in PBS's archive (weeks ending
  23-10-2025 to 05-11-2026) plus their "same week last year" column, and 5 later reports
  (12-11-2026 to 10-12-2026, `data/raw/pbs_report_extract_dec2026/`) → **107 weeks,
  24-10-2024 to 10-12-2026**. See `data/raw/pbs_report_extract/README.md` and `reports/ACQUISITION.md`.
- **City prices:** 6 weekly Annexure files (10-09-2026 to 15-10-2026).
Raw files are kept unchanged in `data/raw/`.

## Results in one paragraph
Six methods were compared on a rolling-origin backtest over 48 weeks of 2026: naive ("same as
last week"), seasonal naive, ETS, ARIMA, linear regression and XGBoost. For the 8 staple foods,
ARIMA had the lowest error 1–3 weeks ahead, 4–6% below naive at 1–4 weeks ahead (most of the gain comes from
wheat flour); across all 51 items it was level with naive one week ahead and slightly better
2–4 weeks ahead. XGBoost and "same week last year" did worse. Naive and ARIMA gave close-to-honest
80% price ranges; sudden >5% rises were mostly not predictable. Eid/Ramadan flags were tested and
did not help yet (only one earlier Eid of each kind in the data). Prices are not steady but their
weekly changes are (ADF test), so all models work on log changes. Details: `reports/8_model_results.md`.

## Website (Vercel)
`web/` is a static website ("Bazaar Rates") with the same results: this week's staple prices and
forecasts, an item explorer, accuracy, the after-launch check, the model checks and patterns. It does
no modelling; `python src/export_web.py` packs the model outputs into `web/data/site.json`.
Charts use ECharts and the fonts are Bricolage Grotesque and Public Sans (all stored in `web/`).
To deploy: in Vercel, import this GitHub repository, set **Root Directory** to `web`, Framework
"Other", no build command, and deploy. To view locally: `cd web && python -m http.server`.

## Dashboard
`app.py` (Streamlit): overview and price-rise watch, two-year price history, 4-week forecasts
with 80% ranges, backtest evaluation by horizon, insights (volatility, month pattern, SHAP),
city comparison, and an About page. Forecasts are always labelled as forecasts.

## Reproduce
```
pip install -r requirements.txt
python src/clean.py              # Annexure files -> data/clean/spi_weekly_long.csv
python src/parse_reports.py      # Report files + extract -> data/clean/spi_national_weekly.csv
python src/checks.py > reports/checks_output_v2.txt   # six-things check on the full data
python src/eda_charts.py         # Assignment 1 EDA charts (pinned to the original 19 weeks)
python src/confounder_check.py
python src/forecast.py           # 6 models, backtest, Eid test, ranges, alerts -> reports/model_outputs/ (~2 min)
python src/results_charts.py     # results charts -> reports/figures/results_*.png
python src/stationarity.py       # ADF, ACF and residual checks -> results_5 chart, stationarity.csv
python src/live_check.py         # scores the forecasts saved on 05-11-2026 against the real later weeks
python src/write_results_report.py   # writes reports/8_model_results.md from the outputs
python src/export_web.py         # packs the outputs into web/data/site.json for the website
python -m pytest -q              # 7 sanity tests
streamlit run app.py             # dashboard at http://localhost:8501
```
(`reports/checks_output.txt` is the Assignment 1 version; it is not overwritten.)

## Deploy the dashboard (Streamlit Community Cloud, free)
1. Push this repository to GitHub (cleaned CSVs and `reports/model_outputs/` included).
2. Go to https://share.streamlit.io, sign in with GitHub, click **Create app**.
3. Choose this repository, branch `main`, main file `app.py`, and click **Deploy**.

## Repository layout
- `data/raw/` untouched PBS downloads and the Report extract (never edited by hand)
- `data/clean/` output of the cleaning scripts
- `src/` cleaning, checks, EDA, forecasting and chart scripts
- `app.py` Streamlit dashboard · `tests/` sanity tests
- `reports/` proposal v2, acquisition record, five questions, EDA notes, journal,
  limitations, model results, checks outputs, figures, model outputs
- `CLEANING.md`, `DATA_DICTIONARY.md`, `CONTRIBUTIONS.md`, `AI_USE_LOG.md`
