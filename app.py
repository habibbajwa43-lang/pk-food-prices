"""
app.py — Streamlit dashboard "Bazaar Rates": Pakistan food price forecasts (PBS weekly SPI).

Run from the project root:
    pip install -r requirements.txt
    streamlit run app.py
(The CSVs it reads are committed. To rebuild them from the raw PBS files, run the
pipeline in README.md.) Theme and fonts: .streamlit/config.toml and static/.

Official PBS prices are always solid dark lines; forecasts are dashed, coloured and
labelled "Forecast", so a forecast is never mistaken for an official price.
"""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).parent
OUT = ROOT / "reports" / "model_outputs"
RETRIEVED = "16 December 2026"
WEBSITE = "https://pk-food-price-forecasts.vercel.app/"
REPO = "https://github.com/habibbajwa43-lang/pk-food-prices"
STAPLES = ["Onions", "Tomatoes", "Potatoes", "Sugar Refined", "Wheat Flour Bag",
           "Eggs Hen (Farm)", "Chicken Farm Broiler (Live)", "Pulse Masoor (Washed)"]
SHORT = {"Chicken Farm Broiler (Live)": "Chicken (live)", "Eggs Hen (Farm)": "Eggs",
         "Pulse Masoor (Washed)": "Masoor dal", "Sugar Refined": "Sugar", "Wheat Flour Bag": "Wheat flour"}
NAME = {"naive": "Naive (same as last week)", "arima": "ARIMA", "ets": "ETS (exponential smoothing)",
        "linear_lags": "Linear regression", "xgboost_lags": "XGBoost",
        "seasonal_naive": "Seasonal naive (same week last year)"}
SHORTM = {"naive": "Naive", "arima": "ARIMA", "ets": "ETS", "linear_lags": "Linear reg.",
          "xgboost_lags": "XGBoost", "seasonal_naive": "Seasonal naive"}
COL = {"naive": "#2a78d6", "arima": "#8a5cd6", "ets": "#d6457f", "linear_lags": "#eb6834",
       "xgboost_lags": "#1baf7a", "seasonal_naive": "#eda100"}
PICK = ["naive", "arima", "ets", "linear_lags", "xgboost_lags"]
INK, MUTED, GRID, BOARD = "#182230", "#566173", "#e6eaf0", "#16233a"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

st.set_page_config(page_title="Bazaar Rates: Pakistan food price forecasts", page_icon="📊", layout="wide")

st.markdown("""
<style>
.block-container { padding-top: 2.2rem; max-width: 1240px; }
h1, h2, h3 { letter-spacing: -0.015em; }
.hero-title { font-family: "Bricolage Grotesque", sans-serif; font-weight: 800; font-size: clamp(38px, 4.6vw, 60px);
  line-height: 1.02; letter-spacing: -0.025em; margin: 0 0 16px; color: #182230; max-width: 11ch; }
.lede { font-size: 18px; line-height: 1.55; color: #2c3747; max-width: 34em; margin-bottom: 22px; }
.facts { display: flex; gap: 28px; flex-wrap: wrap; margin-bottom: 18px; }
.facts .v { font-family: "Bricolage Grotesque", sans-serif; font-weight: 700; font-size: 30px; line-height: 1.1; }
.facts .l { font-size: 13px; color: #566173; max-width: 15em; }
.small { font-size: 14px; color: #566173; max-width: 34em; }
.board { background: #16233a; color: #e9edf3; border-radius: 14px; padding: 20px 22px 12px; position: relative;
  box-shadow: 0 24px 48px -28px rgba(22,35,58,.55); }
.board::before { content: ""; position: absolute; inset: 8px; border: 1px solid #2a3a56; border-radius: 9px; pointer-events: none; }
.board-head { display: flex; justify-content: space-between; align-items: baseline; padding: 2px 8px 10px; }
.board-head b { font-family: "Bricolage Grotesque", sans-serif; font-size: 21px; color: #fff; }
.board-head span { font-size: 13px; color: #a9b4c6; }
.board table { width: 100%; border-collapse: collapse; border: 0; }
.board th { font-size: 12px; font-weight: 500; color: #a9b4c6; text-align: left; padding: 7px 8px;
  border: 0; border-bottom: 1px solid #2a3a56; background: transparent; }
.board td { padding: 8px 8px; border: 0; border-bottom: 1px dashed #2a3a56; background: transparent; vertical-align: baseline; }
.board tr:last-child td { border-bottom: 0; }
.board .num { text-align: right; }
.b-item { font-weight: 600; color: #fff; } .b-unit { display: block; font-size: 12px; color: #93a0b5; }
.b-price { font-family: "Bricolage Grotesque", sans-serif; font-weight: 700; font-size: 23px; color: #e3a21a; }
.b-up { color: #f08a78; font-weight: 600; font-size: 14px; white-space: nowrap; }
.b-down { color: #6fd3a4; font-weight: 600; font-size: 14px; white-space: nowrap; }
.b-flat { color: #a9b4c6; font-weight: 600; font-size: 14px; }
.b-next { font-size: 14px; white-space: nowrap; } .b-next small { display: block; color: #93a0b5; font-size: 12px; }
.board-foot { font-size: 12px; color: #93a0b5; margin: 8px 8px 4px; }
.callout { background: #16233a; color: #e9edf3; border-radius: 8px; padding: 16px 20px; font-size: 15px; margin: 8px 0 4px; }
.stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin: 4px 0 16px; }
.stats > div { background: #fff; border: 1px solid #d7dde5; border-radius: 8px; padding: 14px 16px; }
.sl { font-size: 13px; color: #566173; } .sv { font-family: "Bricolage Grotesque", sans-serif; font-weight: 700; font-size: 28px; line-height: 1.2; }
.ss { font-size: 13px; color: #566173; }
@media (max-width: 900px) { .stats { grid-template-columns: repeat(2, 1fr); } }
.note { font-size: 14px; color: #566173; margin: -4px 0 8px; }
div[data-testid="stMetricValue"] { font-family: "Bricolage Grotesque", sans-serif; font-weight: 700; }
button[data-baseweb="tab"] p { font-size: 15px; font-weight: 600; }
section[data-testid="stSidebar"] a { color: #e3a21a; }
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load():
    r = lambda f, **k: pd.read_csv(OUT / f, **k)
    return {
        "nat": pd.read_csv(ROOT / "data/clean/spi_national_weekly.csv", parse_dates=["week_ending"]),
        "city": pd.read_csv(ROOT / "data/clean/spi_weekly_long.csv", parse_dates=["week_ending"]),
        "bt": r("backtest_predictions.csv", parse_dates=["origin_week", "target_week"]),
        "summary": r("metrics_summary.csv"), "by_item": r("metrics_by_item.csv"),
        "cov": r("interval_coverage.csv"), "alert_perf": r("alert_performance.csv"),
        "fc": r("forecast_next_weeks.csv", parse_dates=["forecast_week", "last_week"]),
        "alerts": r("alerts_next_week.csv"), "shap": r("feature_importance.csv"),
        "pred": r("item_predictability.csv"), "season": r("seasonality.csv"),
        "adf": r("stationarity.csv"), "lb": r("residual_check.csv"),
        "abl": r("calendar_ablation.csv"), "orders": r("arima_orders.csv"),
        "live": r("live_check.csv"), "live_d": r("live_check_detail.csv", parse_dates=["forecast_week"]),
    }


try:
    D = load()
except FileNotFoundError as e:
    st.error(f"Missing file: {e.filename}. Run the pipeline first (see README.md).")
    st.stop()

nat = D["nat"]
last_wk = nat.week_ending.max()
weeks = sorted(nat.week_ending.unique())
n_test = D["bt"][D["bt"].h == 1].origin_week.nunique()
s = D["summary"]
sst = s[s.scope == "8 staples"].set_index(["model", "h"])["MAE_vs_naive_%"]
sa = s[s.scope != "8 staples"].set_index(["model", "h"])["MAE_vs_naive_%"]
cvi = D["cov"].set_index(["model", "h"])["coverage_%"]


def style(fig, height=380, legend=True, title=None):
    """One look for every chart: quiet grid, readable labels, legend on top."""
    fig.update_layout(
        height=height, template="plotly_white", font=dict(family="Public Sans, sans-serif", color=INK, size=13),
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        margin=dict(l=8, r=16, t=(46 if title else 8) + (52 if legend else 0), b=8),
        title=dict(text=title, x=0, xanchor="left", y=1, yref="container", yanchor="top", pad=dict(t=12),
                   font=dict(size=16, color=INK)) if title else None,
        hoverlabel=dict(bgcolor="#ffffff", bordercolor="#cfd6df", font=dict(color=INK)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(color=MUTED, size=12))
        if legend else None, showlegend=legend)
    fig.update_xaxes(showgrid=False, linecolor="#b9c3cf", tickfont=dict(color=MUTED))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor="#b9c3cf", tickfont=dict(color=MUTED))
    return fig


def rs(v, d=2):
    return "–" if pd.isna(v) else f"Rs {v:,.{d}f}"


# ---------------- Sidebar ----------------
with st.sidebar:
    st.markdown("### Bazaar Rates")
    items = STAPLES + sorted(set(nat.item.unique()) - set(STAPLES))
    item = st.selectbox("Item", items, index=items.index("Tomatoes"),
                        help="The 8 staples come first, then the other 43 items.")
    unit = nat.loc[nat.item == item, "unit"].iloc[0]
    model = st.radio("Forecasting method", PICK, format_func=NAME.get, index=1,
                     help="ARIMA had the lowest error for the 8 staples 1–3 weeks ahead in testing.")
    st.caption(f"Prices are Rs per **{unit}**.")
    st.divider()
    st.caption(f"Source: Pakistan Bureau of Statistics, Weekly Sensitive Price Indicator (SPI), national average "
               f"of 17 cities. Data to the week ending {last_wk:%d %b %Y}. Retrieved {RETRIEVED}.")
    st.caption(f"[Website version]({WEBSITE})  \n[Code and data on GitHub]({REPO})")

# ---------------- Hero: question + rate board ----------------
left, right = st.columns([5, 7], gap="large")
with left:
    st.markdown('<div class="hero-title">What will staples cost next week?</div>', unsafe_allow_html=True)
    st.markdown('<div class="lede">Official weekly prices from the Pakistan Bureau of Statistics for 17 cities, '
                'a forecast for the coming weeks, and an honest record of how often those forecasts were right.</div>',
                unsafe_allow_html=True)
    st.markdown(f"""<div class="facts">
      <div><div class="v">{nat.week_ending.nunique()}</div><div class="l">weeks of official prices</div></div>
      <div><div class="v">{nat.item.nunique()}</div><div class="l">essential items</div></div>
      <div><div class="v">{abs(sst[('arima', 1)]):.1f}%</div><div class="l">lower error than “same as last week”, staples</div></div>
    </div>
    <div class="small">Forecasts are model estimates, not PBS prices. The board uses ARIMA, the method with the
    lowest error for staples in testing.</div>""", unsafe_allow_html=True)

with right:
    piv = nat.pivot(index="item", columns="week_ending", values="price_avg")
    fca = D["fc"][(D["fc"].model == "arima") & (D["fc"].h == 1)].set_index("item")
    rows = []
    for it in STAPLES:
        now, prev = piv.loc[it, weeks[-1]], piv.loc[it, weeks[-2]]
        ch = (now / prev - 1) * 100
        cls, arrow = ("b-flat", "■") if abs(ch) < 0.05 else (("b-up", "▲") if ch > 0 else ("b-down", "▼"))
        f = fca.loc[it]
        u = nat.loc[nat.item == it, "unit"].iloc[0].replace("1 ", "")
        rows.append(f"<tr><td><span class='b-item'>{SHORT.get(it, it)}</span><span class='b-unit'>per {u}</span></td>"
                    f"<td class='num'><span class='b-price'>{now:,.0f}</span></td>"
                    f"<td class='num'><span class='{cls}'>{arrow} {ch:+.1f}%</span></td>"
                    f"<td class='num'><span class='b-next'>{f.lo80:,.0f}–{f.hi80:,.0f}<small>forecast {f.forecast:,.0f}</small></span></td></tr>")
    st.markdown(f"""<div class="board"><div class="board-head"><b>This week’s rates</b>
      <span>Week ending {last_wk:%d %b %Y}</span></div>
      <table><thead><tr><th>Item</th><th class="num">This week</th><th class="num">vs last week</th>
      <th class="num">Next week, likely</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
      <div class="board-foot">Rupees, national average of 17 cities. “Likely” = 80% range.</div></div>""",
                unsafe_allow_html=True)

st.write("")
t_exp, t_acc, t_live, t_chk, t_pat, t_about = st.tabs(
    ["Explore an item", "How accurate?", "After launch", "Model checks", "Patterns", "Method and limits"])

# ---------------- Explore an item ----------------
with t_exp:
    h = nat[nat.item == item].sort_values("week_ending")
    f = D["fc"][(D["fc"].item == item) & (D["fc"].model == model)].sort_values("h")
    p0 = h.price_avg.iloc[-1]
    chg = (p0 / h.price_avg.iloc[-2] - 1) * 100
    vol = D["pred"].set_index("item").loc[item, "weekly_change_sd_pct"]
    tone = "#b3412f" if chg > 0 else "#237a57" if chg < 0 else "#566173"
    st.markdown(f"""<div class="stats">
      <div><div class="sl">This week</div><div class="sv">{rs(p0)}</div>
        <div class="ss" style="color:{tone}">{'▲' if chg > 0 else '▼' if chg < 0 else '■'} {chg:+.1f}% vs last week</div></div>
      <div><div class="sl">Next week, {SHORTM[model]}</div><div class="sv">{rs(f.forecast.iloc[0])}</div>
        <div class="ss">80% range {f.lo80.iloc[0]:,.0f} to {f.hi80.iloc[0]:,.0f}</div></div>
      <div><div class="sl">Over two years</div><div class="sv">{(p0 / h.price_avg.iloc[0] - 1) * 100:+.0f}%</div>
        <div class="ss">from {rs(h.price_avg.iloc[0])} on {h.week_ending.iloc[0]:%d %b %Y}</div></div>
      <div><div class="sl">Typical weekly move</div><div class="sv">±{vol:.1f}%</div>
        <div class="ss">{'the most volatile item' if vol == D['pred'].weekly_change_sd_pct.max() else 'standard deviation of weekly change'}</div></div>
    </div>""", unsafe_allow_html=True)

    with st.container(border=True):
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=h.week_ending, y=h.price_avg, name="Official PBS price", mode="lines",
                                 line=dict(color=INK, width=2.4), hovertemplate="%{x|%d %b %Y}<br>Rs %{y:,.2f}<extra></extra>"))
        xs = [last_wk] + list(f.forecast_week)
        fig.add_trace(go.Scatter(x=xs + xs[::-1], y=[p0] + list(f.hi80) + list(f.lo80)[::-1] + [p0], fill="toself",
                                 fillcolor="rgba(138,92,214,0.14)" if model == "arima" else "rgba(42,120,214,0.12)",
                                 line=dict(width=0), mode="lines", name="80% range", hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=xs, y=[p0] + list(f.forecast), name=f"Forecast: {NAME[model]}", mode="lines+markers",
                                 line=dict(color=COL[model], width=2.4, dash="dash"), marker=dict(size=7),
                                 hovertemplate="%{x|%d %b %Y}<br>Forecast Rs %{y:,.2f}<extra></extra>"))
        st.plotly_chart(style(fig, 420, title=f"{item}: price per {unit.replace('1 ', '')}, and the next four weeks"),
                        width="stretch")
        tbl = f.assign(**{"Week ending": f.forecast_week.dt.strftime("%d %b %Y"), "Weeks ahead": f.h,
                          "Forecast": f.forecast.map(rs),
                          "80% range": f.lo80.map(lambda v: f"{v:,.0f}") + " – " + f.hi80.map(lambda v: f"{v:,.0f}"),
                          "Change vs this week": ((f.forecast / f.last_price - 1) * 100).map(lambda v: f"{v:+.1f}%")})
        st.dataframe(tbl[["Week ending", "Weeks ahead", "Forecast", "80% range", "Change vs this week"]],
                     hide_index=True, width="stretch")
        st.caption(f"In testing, {NAME[model]}'s 80% range held the real price {cvi[(model, 1)]:.0f}% of the time one week "
                   f"ahead and {cvi[(model, 4)]:.0f}% four weeks ahead. Forecasts are model estimates, not PBS prices.")

    with st.container(border=True):
        hz = st.segmented_control("Forecast made", [1, 2, 3, 4], default=1,
                                  format_func=lambda x: f"{x} week{'s' if x > 1 else ''} earlier", key="hz") or 1
        b = D["bt"][(D["bt"].item == item) & (D["bt"].h == hz)]
        act = b[b.model == "naive"].sort_values("target_week")
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=act.target_week, y=act.actual, name="Actual PBS price", mode="lines+markers",
                                 line=dict(color=INK, width=2.6), marker=dict(size=5)))
        for m in ["naive", "arima", "ets", "linear_lags", "xgboost_lags", "seasonal_naive"]:
            pm = b[b.model == m].sort_values("target_week")
            fig.add_trace(go.Scatter(x=pm.target_week, y=pm.predicted, name=f"Forecast: {SHORTM[m]}", mode="lines",
                                     line=dict(color=COL[m], dash="dash", width=2),
                                     visible=True if m in ("naive", model) else "legendonly"))
        st.plotly_chart(style(fig, 400, title=f"{item}: forecast vs what happened ({n_test} test weeks of 2026)"),
                        width="stretch")
        tab = b.dropna(subset=["error"]).groupby("model").apply(lambda d: pd.Series({
            "MAE (Rs)": d.error.abs().mean(), "RMSE (Rs)": (d.error ** 2).mean() ** 0.5,
            "MAPE (%)": (d.error.abs() / d.actual).mean() * 100}), include_groups=False).round(2).sort_values("MAE (Rs)")
        tab.index = tab.index.map(NAME)
        st.markdown(f'<div class="note">Each point is a forecast made {hz} week(s) earlier using only data available then. '
                    f'Click a method in the legend to show or hide it. Lowest error here: <b>{tab.index[0]}</b>.</div>',
                    unsafe_allow_html=True)
        st.dataframe(tab, width="stretch")

# ---------------- How accurate? ----------------
with t_acc:
    st.markdown(f"Every method was tested on **{n_test} weeks of 2026** it had never seen: each week it was refitted on "
                f"earlier data only and asked to forecast 1–4 weeks ahead. For the 8 staples, ARIMA had "
                f"**{abs(sst[('arima', 1)]):.1f}% lower error** than “same as last week” one week ahead; across all 51 items "
                f"it was level ({sa[('arima', 1)]:+.1f}%), because most items barely change from week to week. "
                f"Most of the staples gain comes from wheat flour.")
    scope = st.segmented_control("Items", ["8 staples", "all 51 items"], default="8 staples",
                                 format_func=lambda x: x.capitalize()) or "8 staples"
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        fig = go.Figure([go.Bar(x=["1 week", "2 weeks", "3 weeks", "4 weeks"], name=SHORTM[m], marker_color=COL[m],
                                y=[s[(s.scope == scope) & (s.model == m) & (s.h == hh)]["MAE_vs_naive_%"].iloc[0] for hh in [1, 2, 3, 4]])
                         for m in ["arima", "ets", "linear_lags", "xgboost_lags"]])
        fig.update_layout(barmode="group", bargap=0.25)
        fig.update_yaxes(ticksuffix="%", zeroline=True, zerolinecolor=INK)
        st.plotly_chart(style(fig, 380, title="Error compared with “same as last week”"), width="stretch")
        st.markdown('<div class="note">Below zero means the method beat the simple guess.</div>', unsafe_allow_html=True)
    with c2, st.container(border=True):
        cov = D["cov"]
        fig = go.Figure([go.Bar(x=["1 week", "2 weeks", "3 weeks", "4 weeks"], name=SHORTM[m], marker_color=COL[m],
                                y=[cov[(cov.model == m) & (cov.h == hh)]["coverage_%"].iloc[0] for hh in [1, 2, 3, 4]])
                         for m in PICK])
        fig.add_hline(y=80, line_dash="dash", line_color=INK, annotation_text="target 80%", annotation_position="top right")
        fig.update_layout(barmode="group", bargap=0.22)
        fig.update_yaxes(range=[0, 100], ticksuffix="%")
        st.plotly_chart(style(fig, 380, title="Did the 80% range hold the real price?"), width="stretch")
        st.markdown('<div class="note">An honest 80% range holds the real price about 8 times in 10.</div>',
                    unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("**Average error in rupees (MAE), all methods**")
        mt = s.pivot_table(index=["scope", "h"], columns="model", values="MAE")[list(NAME)].round(2)
        mt.columns = [SHORTM[c] for c in mt.columns]
        mt.index = [f"{'8 staples' if sc == '8 staples' else 'All 51 items'}, {hh} wk ahead" for sc, hh in mt.index]
        st.dataframe(mt.style.format("{:.2f}").highlight_min(axis=1, subset=[SHORTM[m] for m in PICK],
                                                             props="font-weight:700;"), width="stretch")
        st.caption("MAE = average miss in rupees per unit (bold = lowest). RMSE punishes big misses more; MAPE is the miss "
                   "in percent. Seasonal naive (“same week last year”) is shown for completeness.")
    with st.container(border=True):
        st.markdown("**Price-rise alerts: how often a “>5% rise next week” warning was right**")
        ap = D["alert_perf"].set_index("model").loc[PICK].reset_index()
        ap["model"] = ap.model.map(NAME)
        st.dataframe(ap.rename(columns={"model": "Method", "alerts": "Alerts raised", "actual_rises": "Real >5% rises",
                                        "correct_alerts": "Correct alerts", "precision_%": "Right when raised (%)",
                                        "recall_%": "Rises caught (%)"}).round(1), hide_index=True, width="stretch")
        st.caption("Sudden jumps are the hardest thing to predict from past prices alone: treat alerts as a heads-up only.")

# ---------------- After launch ----------------
with t_live:
    st.markdown("The dashboard first went live with forecasts made from the week ending **5 November 2026**. They were "
                "saved before PBS published the next weeks, and nothing was refitted before this check.")
    lv = D["live"][D["live"].scope == "8 staples"]
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        tw = lv.drop_duplicates("h").sort_values("h")
        labels = [f"{pd.Timestamp(w):%d %b} ({hh} wk)" for w, hh in zip(tw.target_week, tw.h)]
        fig = go.Figure([go.Bar(x=labels, name=SHORTM[m], marker_color=COL[m],
                                y=[lv[(lv.model == m) & (lv.h == hh)].MAE.iloc[0] for hh in tw.h]) for m in PICK])
        fig.update_layout(barmode="group", bargap=0.22)
        fig.update_yaxes(tickprefix="Rs ")
        st.plotly_chart(style(fig, 380, title="8 staples, average error by week"), width="stretch")
    with c2, st.container(border=True):
        ld = D["live_d"][(D["live_d"].item == item) & (D["live_d"].model == model)].sort_values("h")
        st.markdown(f"**{item}: {NAME[model]} forecasts made on 5 Nov**")
        if not ld.empty:
            st.dataframe(ld.assign(**{"Week": ld.forecast_week.dt.strftime("%d %b %Y"), "Forecast": ld.forecast.map(rs),
                                      "Actual": ld.actual.map(rs),
                                      "80% range": ld.lo80.map(lambda v: f"{v:,.0f}") + " – " + ld.hi80.map(lambda v: f"{v:,.0f}"),
                                      "Inside range": ld.inside80.map({True: "✅ Yes", False: "❌ No"})})
                         [["Week", "Forecast", "Actual", "80% range", "Inside range"]], hide_index=True, width="stretch")
        st.caption("Change the item or method in the sidebar to see its forecasts.")
    st.markdown('<div class="callout">One week ahead, ARIMA, ETS and linear regression all beat “same as last week”. '
                'Three and four weeks ahead every method missed badly: in November tomatoes fell by about half from their '
                'mid-month high and wheat flour rose about 11%. A forecast range covers normal ups and downs, not shocks, '
                'which is why the error is checked every week. XGBoost happened to do best 2–4 weeks ahead on this single '
                f'date, but it was the weakest in the {n_test}-week backtest, which is the fairer test.</div>',
                unsafe_allow_html=True)

# ---------------- Model checks ----------------
with t_chk:
    st.markdown("The tests a forecast has to pass before we trust it, following the course's Week 10 forecasting lecture.")
    adf = D["adf"].dropna(subset=["adf_p_log_price"])
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.markdown("**Is the series steady?** (ADF test, small p = steady)")
        a1, a2 = st.columns(2)
        a1.metric("Price level steady", f"{(adf.adf_p_log_price < 0.05).sum()} of {len(adf)}")
        a2.metric("Weekly change steady", f"{(adf.adf_p_weekly_change < 0.05).sum()} of {len(adf)}")
        r = D["adf"].set_index("item").loc[item]
        st.caption(("Price never changed in two years. " if pd.isna(r.adf_p_log_price)
                    else f"{item}: p = {r.adf_p_log_price:.3f} for the level, {r.adf_p_weekly_change:.3f} for the weekly change. ")
                   + "Prices drift, so every model works on weekly log changes and ARIMA differences once (d = 1).")
    with c2, st.container(border=True):
        st.markdown("**Do the misses look random?** (Ljung-Box test, one week ahead)")
        lb = D["lb"].groupby("model").ljung_box_p.apply(lambda p: (p > 0.05).mean() * 100).loc[
            ["arima", "ets", "xgboost_lags", "naive", "linear_lags"]]
        fig = go.Figure(go.Bar(x=lb.values, y=[NAME[m] for m in lb.index], orientation="h",
                               marker_color=[COL[m] for m in lb.index], text=[f"{v:.0f}%" for v in lb.values],
                               textposition="outside"))
        fig.update_xaxes(range=[0, 105], ticksuffix="%")
        fig.update_yaxes(autorange="reversed")
        st.plotly_chart(style(fig, 230, legend=False), width="stretch")
        st.caption("Share of items whose misses show no pattern. Higher is better.")
    with st.container(border=True):
        st.markdown("**Prices drift, weekly changes don't** (ADF and ACF)")
        img = ROOT / "reports/figures/results_5_stationarity_acf.png"
        if img.exists():
            st.image(str(img), width="stretch")
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.markdown("**Do Eid and Ramadan flags help?**")
        ab = D["abl"][D["abl"].h == 1].copy()
        ab["model"] = ab.model.map(SHORTM)
        ab["features"] = ab.features.map({"with Eid/Ramadan flags": "With flags", "without": "Without"})
        ab["scope"] = ab.scope.str.replace("all items", "All items").str.replace("8 staples", "Staples")
        abp = ab.pivot_table(index=["scope", "model"], columns="features", values="MAE").round(2)[["Without", "With flags"]]
        abp.index.names = ["Items", "Method"]
        st.dataframe(abp, width="stretch")
        st.caption("MAE in rupees, one week ahead. Eid moves about 11 days a year, so a month number cannot capture it. "
                   "With only one earlier Eid of each kind in the data, the flags did not help yet, so the simpler models were kept.")
    with c2, st.container(border=True):
        st.markdown("**How ARIMA was set up**")
        st.markdown(f"""
- One ARIMA per item on the log price, with **d = 1**.
- **p and q chosen by AIC** on weeks before January 2026 only, so the test stays honest.
- Refitted every week of the backtest on the data up to that week.
- **{item}** uses ARIMA{D['orders'].set_index('item').loc[item, 'arima_order']}.
- **ETS**: Holt's exponential smoothing, damped trend, no season (two years is too short).
- **Every input is known in advance**: only past prices and calendar dates.
""")

# ---------------- Patterns ----------------
with t_pat:
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        p = D["pred"].head(20).iloc[::-1]
        fig = go.Figure(go.Bar(x=p.weekly_change_sd_pct, y=[SHORT.get(i, i) for i in p.item], orientation="h",
                               marker_color=[BOARD if i == item else "#9fb0c6" for i in p.item],
                               text=p.weekly_change_sd_pct.map(lambda v: f"{v:.1f}%"), textposition="outside"))
        fig.update_xaxes(range=[0, p.weekly_change_sd_pct.max() * 1.28], ticksuffix="%")
        fig.update_traces(cliponaxis=False)
        st.plotly_chart(style(fig, 640, legend=False, title="Which prices jump the most? (typical weekly move)"),
                        width="stretch")
    with c2:
        with st.container(border=True):
            se = D["season"][D["season"].item == item].set_index("month").reindex(range(1, 13))
            fig = go.Figure(go.Bar(x=MONTHS, y=se.avg_weekly_change_pct,
                                   marker_color=["#b3412f" if v > 0 else "#237a57" for v in se.avg_weekly_change_pct.fillna(0)]))
            fig.update_yaxes(ticksuffix="%")
            st.plotly_chart(style(fig, 290, legend=False, title=f"{item}: when does it usually rise?"), width="stretch")
            st.caption("Average weekly change in each month. Two years only, so a hint rather than a rule.")
        with st.container(border=True):
            c = D["city"][(D["city"].item == item) & D["city"].reported]
            if c.empty:
                st.info("No city prices for this item.")
            else:
                cw_list = sorted(c.week_ending.dt.date.unique())
                wk = st.select_slider("Week", options=cw_list, value=cw_list[-1], format_func=lambda d: f"{d:%d %b %Y}")
                cw = c[c.week_ending.dt.date == wk].sort_values("price_avg")
                fig = go.Figure(go.Bar(x=cw.price_avg, y=cw.city, orientation="h", marker_color="#5d7393",
                                       hovertemplate="%{y}<br>Rs %{x:,.2f}<extra></extra>"))
                fig.update_yaxes(dtick=1)
                st.plotly_chart(style(fig, 470, legend=False, title=f"{item}: price by city"), width="stretch")
                lo, hi = cw.iloc[0], cw.iloc[-1]
                st.caption(f"Cheapest {lo.city} ({rs(lo.price_avg)}), dearest {hi.city} ({rs(hi.price_avg)}), "
                           f"{hi.price_avg / lo.price_avg * 100 - 100:.0f}% higher. City prices: Sep–Oct 2026 only.")

# ---------------- Method and limits ----------------
with t_about:
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"""
#### Question
Can past weekly prices predict the price of essential items in urban Pakistan 1–4 weeks ahead,
and does any method beat the simple guess that next week will be the same as this week?

#### Who it is for
Households planning their food budget; policymakers and consumer-protection groups watching prices.

#### Data
Pakistan Bureau of Statistics, Weekly Sensitive Price Indicator: 51 essential items in 50 markets of
17 cities. National averages for {nat.week_ending.nunique()} weeks ({nat.week_ending.min():%d %b %Y} to
{last_wk:%d %b %Y}) from the weekly SPI Report files, including their “same week last year” column.
City prices from the weekly annexure files (six weeks, Sep–Oct 2026).

#### Methods compared
- **Naive**: next week = this week. The baseline every method must beat.
- **Seasonal naive**: same week last year.
- **ETS**: exponential smoothing with a damped trend, one per item.
- **ARIMA (p,1,q)**: one per item; p and q chosen by AIC before the test period.
- **Linear regression** and **XGBoost** on recent weekly changes, volatility, month and a fresh-food flag, shared across all items.
""")
    with c2:
        st.markdown(f"""
#### How it was tested
Walk-forward backtest over {n_test} weeks of 2026, 1 to 4 weeks ahead. Every forecast uses only data
published before it, and nothing is shuffled. Scores: MAE (average miss in rupees), RMSE and MAPE.
The 80% range comes from each item's own earlier forecast errors. After launch, the forecasts shown
on 5 November were kept and later scored against the real prices.

#### Limits
- 17 urban cities only; rural households are not covered.
- PBS does not document how the 50 markets were chosen.
- Two years of data: one earlier Eid of each kind, too short for a yearly season.
- Past prices can predict but not explain: floods, fuel and import changes are not in the data.
- Ranges cover normal ups and downs, not shocks the models have never seen.
- PBS prices are official averages, not what every household pays.

#### Links
[Website version]({WEBSITE}) and [code and data on GitHub]({REPO}).

Made by Laiba Amir and Habib Javaid Bajwa for Problem Solving with Data Science, ITU, Fall 2026.
""")
