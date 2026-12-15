/* Bazaar Rates: static dashboard. All numbers come from web/data/site.json,
   which src/export_web.py builds from the project's model outputs. */
(async function () {
  const D = await (await fetch("data/site.json")).json();

  const M = {
    naive: { name: "Naive", long: "Naive (same as last week)", color: "#2a78d6" },
    arima: { name: "ARIMA", long: "ARIMA", color: "#8a5cd6" },
    ets: { name: "ETS", long: "ETS (exponential smoothing)", color: "#d6457f" },
    linear_lags: { name: "Linear reg.", long: "Linear regression", color: "#eb6834" },
    xgboost_lags: { name: "XGBoost", long: "XGBoost", color: "#1baf7a" },
    seasonal_naive: { name: "Seasonal naive", long: "Seasonal naive (same week last year)", color: "#eda100" },
  };
  const PICK = ["naive", "arima", "ets", "linear_lags", "xgboost_lags"];
  const INK = "#182230", MUTED = "#566173", GRID = "#e6eaf0";
  const FONT = '"Public Sans", system-ui, sans-serif';
  const SHORT = {
    "Chicken Farm Broiler (Live)": "Chicken (live)", "Eggs Hen (Farm)": "Eggs", "Pulse Masoor (Washed)": "Masoor dal",
    "Sugar Refined": "Sugar", "Wheat Flour Bag": "Wheat flour",
  };
  const state = { item: "Tomatoes", model: "arima", h: 1, scope: "8 staples" };

  const rs = (v, d = 2) => v == null ? "–" : "Rs " + Number(v).toLocaleString("en-PK", { minimumFractionDigits: d, maximumFractionDigits: d });
  const pct = (v, d = 1) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d) + "%";
  const fmtDate = (s) => new Date(s + "T00:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  const shortDate = (s) => new Date(s + "T00:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short" });
  const unitOf = (i) => D.items.find((x) => x.name === i).unit;
  const sum = (o) => D.summary.filter((r) => Object.entries(o).every(([k, v]) => r[k] === v));
  const cov = (m, h) => D.coverage.find((r) => r.model === m && r.h === h)["coverage_%"];
  const lastIdx = D.weeks.length - 1;

  const charts = {};
  function chart(id) {
    if (!charts[id]) charts[id] = echarts.init(document.getElementById(id), null, { renderer: "svg" });
    return charts[id];
  }
  window.addEventListener("resize", () => Object.values(charts).forEach((c) => c.resize()));
  const base = {
    textStyle: { fontFamily: FONT, color: INK },
    grid: { left: 8, right: 16, top: window.innerWidth < 560 ? 76 : 44, bottom: 8, containLabel: true },
    tooltip: { trigger: "axis", backgroundColor: "#fff", borderColor: "#cfd6df", textStyle: { color: INK, fontSize: 13 } },
  };
  const axisCommon = {
    axisLine: { lineStyle: { color: "#b9c3cf" } }, axisTick: { show: false },
    axisLabel: { color: MUTED, fontSize: 12 }, splitLine: { lineStyle: { color: GRID } },
  };

  /* ---------- Hero facts and rate board ---------- */
  const st1 = sum({ scope: "8 staples", h: 1, model: "arima" })[0];
  document.getElementById("facts").innerHTML = `
    <div><dt>weeks of official prices</dt><dd>${D.meta.weeks}</dd></div>
    <div><dt>essential items</dt><dd>${D.meta.items}</dd></div>
    <div><dt>lower error than “same as last week”, staples</dt><dd>${Math.abs(st1["MAE_vs_naive_%"]).toFixed(1)}%</dd></div>`;
  document.getElementById("board-date").textContent = "Week ending " + fmtDate(D.meta.last);
  const body = document.getElementById("board-body");
  D.staples.forEach((it, n) => {
    const p = D.prices[it], now = p[lastIdx], prev = p[lastIdx - 1];
    const ch = (now / prev - 1) * 100;
    const cls = Math.abs(ch) < 0.05 ? "flat" : ch > 0 ? "up" : "down";
    const arrow = cls === "flat" ? "■" : cls === "up" ? "▲" : "▼";
    const f = D.forecast[it].arima[0];
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><span class="b-item">${SHORT[it] || it}</span><span class="b-unit">per ${unitOf(it).replace(/^1 /, "")}</span></td>
      <td class="num"><span class="b-price flip" style="animation-delay:${n * 70}ms">${Math.round(now).toLocaleString("en-PK")}</span></td>
      <td class="num"><span class="b-chg ${cls}"><span aria-hidden="true">${arrow}</span> ${pct(ch)}</span></td>
      <td class="num"><span class="b-next">${Math.round(f[2]).toLocaleString("en-PK")}–${Math.round(f[3]).toLocaleString("en-PK")}<small>forecast ${Math.round(f[1]).toLocaleString("en-PK")}</small></span></td>`;
    tr.style.cursor = "pointer";
    tr.tabIndex = 0;
    tr.title = "Explore " + it;
    const go = () => { setItem(it); document.getElementById("explore").scrollIntoView(); };
    tr.addEventListener("click", go);
    tr.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
    body.appendChild(tr);
  });

  /* ---------- Controls ---------- */
  const sel = document.getElementById("item-select");
  const grp = (label, list) => `<optgroup label="${label}">` + list.map((i) => `<option value="${i}">${i}</option>`).join("") + "</optgroup>";
  sel.innerHTML = grp("Staples", D.staples) + grp("All other items", D.items.filter((x) => !x.staple).map((x) => x.name));
  sel.value = state.item;
  sel.addEventListener("change", () => setItem(sel.value));

  function seg(id, options, current, onPick) {
    const el = document.getElementById(id);
    el.innerHTML = options.map(([v, label, color]) =>
      `<button type="button" role="radio" aria-checked="${v === current}" data-v="${v}">${color ? `<span class="swatch" style="background:${color}"></span>` : ""}${label}</button>`).join("");
    el.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      el.querySelectorAll("button").forEach((x) => x.setAttribute("aria-checked", x === b));
      onPick(isNaN(+b.dataset.v) ? b.dataset.v : +b.dataset.v);
    }));
  }
  seg("model-seg", PICK.map((m) => [m, M[m].name, M[m].color]), state.model, (v) => { state.model = v; renderItem(); });
  seg("h-seg", [1, 2, 3, 4].map((h) => [h, h === 1 ? "1 week ahead" : h + " weeks"]), state.h, (v) => { state.h = v; renderBacktest(); });
  seg("scope-seg", [["8 staples", "8 staples"], ["all 51 items", "All 51 items"]], state.scope, (v) => { state.scope = v; renderAccuracy(); });

  function setItem(i) { state.item = i; sel.value = i; renderItem(); }

  /* ---------- Explore: history + forecast ---------- */
  function renderItem() {
    const it = state.item, m = state.model, u = unitOf(it);
    const p = D.prices[it];
    const hist = D.weeks.map((w, k) => [w, p[k]]);
    const f = D.forecast[it][m];
    const last = [D.meta.last, p[lastIdx]];
    const fcLine = [last, ...f.map((r) => [r[0], r[1]])];
    const lo = [last, ...f.map((r) => [r[0], r[2]])];
    const band = [[D.meta.last, 0], ...f.map((r) => [r[0], r[3] - r[2]])];
    document.getElementById("hist-title").textContent = `${it}: price per ${u.replace(/^1 /, "")}, and the next four weeks`;
    const c = chart("chart-hist");
    c.setOption({
      ...base,
      tooltip: { ...base.tooltip, valueFormatter: (v) => rs(v) },
      legend: { top: 0, left: 0, itemWidth: 18, textStyle: { color: MUTED, fontSize: 12 }, data: ["Official PBS price", "Forecast: " + M[m].long] },
      xAxis: { type: "time", ...axisCommon, splitLine: { show: false } },
      yAxis: { type: "value", scale: true, ...axisCommon, axisLabel: { color: MUTED, formatter: (v) => v.toLocaleString("en-PK") } },
      series: [
        { name: "Official PBS price", type: "line", data: hist, showSymbol: false, lineStyle: { color: INK, width: 2.2 }, itemStyle: { color: INK }, z: 3 },
        { name: "lo", type: "line", data: lo, stack: "band", lineStyle: { opacity: 0 }, showSymbol: false, tooltip: { show: false }, silent: true },
        { name: "80% range", type: "line", data: band, stack: "band", lineStyle: { opacity: 0 }, showSymbol: false, areaStyle: { color: M[m].color, opacity: 0.16 }, tooltip: { show: false }, silent: true },
        { name: "Forecast: " + M[m].long, type: "line", data: fcLine, lineStyle: { color: M[m].color, width: 2.2, type: "dashed" }, itemStyle: { color: M[m].color }, symbolSize: 7, z: 4 },
      ],
    }, true);
    c.getDom().setAttribute("aria-label", `${it} weekly price with a four-week ${M[m].long} forecast`);

    const now = p[lastIdx], prev = p[lastIdx - 1], first = p.find((v) => v != null);
    const vol = D.volatility[it];
    const f1 = f[0];
    const by = D.by_item[it] || {};
    const best = Object.entries(by).filter(([k]) => k !== "seasonal_naive").sort((a, b) => a[1] - b[1])[0];
    const chg = (now / prev - 1) * 100;
    document.getElementById("item-stats").innerHTML = `
      <div><div class="stat-label">This week</div><div class="stat-val">${rs(now)}</div>
        <div class="stat-sub ${chg > 0 ? "up" : chg < 0 ? "down" : ""}">${pct(chg)} vs last week</div></div>
      <div><div class="stat-label">Next week, ${M[m].name}</div><div class="stat-val">${rs(f1[1])}</div>
        <div class="stat-sub">80% range ${rs(f1[2], 0)} to ${rs(f1[3], 0)}</div></div>
      <div><div class="stat-label">Over two years</div><div class="stat-val">${pct((now / first - 1) * 100, 0)}</div>
        <div class="stat-sub">from ${rs(first)} in ${shortDate(D.meta.first)} ${D.meta.first.slice(0, 4)}</div></div>
      <div><div class="stat-label">Typical weekly move</div><div class="stat-val">±${vol.toFixed(1)}%</div>
        <div class="stat-sub">Best method here, 1 week ahead: ${best ? M[best[0]].long : "–"}</div></div>`;
    renderBacktest();
    renderPatterns();
    renderLiveItem();
  }

  /* ---------- Explore: backtest ---------- */
  function renderBacktest() {
    const it = state.item, m = state.model, h = state.h;
    const wks = D.bt_weeks[h];
    const idx = Object.fromEntries(D.weeks.map((w, k) => [w, k]));
    const actual = wks.map((w) => [w, D.prices[it][idx[w]]]);
    const ser = (mm) => wks.map((w, k) => [w, D.backtest[it][mm][h][k]]);
    const show = m === "naive" ? ["naive"] : ["naive", m];
    const errs = (mm) => {
      const a = D.backtest[it][mm][h].map((v, k) => v == null ? null : Math.abs(v - actual[k][1])).filter((v) => v != null);
      return a.reduce((s, v) => s + v, 0) / a.length;
    };
    document.getElementById("bt-title").textContent = `${it}: forecast vs what happened`;
    document.getElementById("bt-note").innerHTML = `Each point is a forecast made ${h === 1 ? "one week" : h + " weeks"} earlier, using only data available then. Average error: ` +
      show.map((mm) => `<b>${M[mm].long}</b> ${rs(errs(mm))}`).join(", ") + ".";
    const c = chart("chart-bt");
    c.setOption({
      ...base,
      tooltip: { ...base.tooltip, valueFormatter: (v) => rs(v) },
      legend: { top: 0, left: 0, textStyle: { color: MUTED, fontSize: 12 } },
      xAxis: { type: "time", ...axisCommon, splitLine: { show: false } },
      yAxis: { type: "value", scale: true, ...axisCommon, axisLabel: { color: MUTED, formatter: (v) => v.toLocaleString("en-PK") } },
      series: [
        { name: "Actual PBS price", type: "line", data: actual, lineStyle: { color: INK, width: 2.4 }, itemStyle: { color: INK }, symbolSize: 5 },
        ...show.map((mm) => ({ name: "Forecast: " + M[mm].long, type: "line", data: ser(mm), showSymbol: false,
          lineStyle: { color: M[mm].color, width: 2, type: "dashed" }, itemStyle: { color: M[mm].color } })),
      ],
    }, true);
    c.getDom().setAttribute("aria-label", `${it}: actual price against forecasts made ${h} week(s) earlier`);
  }

  /* ---------- Accuracy ---------- */
  const sa1 = sum({ scope: "all 51 items", h: 1, model: "arima" })[0];
  document.getElementById("acc-intro").textContent =
    `Every method was tested on ${D.meta.test_weeks} weeks of 2026 it had never seen: each week it was refitted on earlier data only and asked to forecast 1–4 weeks ahead. ` +
    `For the 8 staples ARIMA had ${Math.abs(st1["MAE_vs_naive_%"]).toFixed(1)}% lower error than “same as last week” one week ahead; across all 51 items it was level (${pct(sa1["MAE_vs_naive_%"])}), because most items barely change from week to week. Most of the staples gain comes from wheat flour.`;

  function renderAccuracy() {
    const vs = ["arima", "ets", "linear_lags", "xgboost_lags"];
    const c = chart("chart-acc");
    c.setOption({
      ...base,
      tooltip: { ...base.tooltip, valueFormatter: (v) => pct(v) },
      legend: { top: 0, left: 0, textStyle: { color: MUTED, fontSize: 12 } },
      xAxis: { type: "category", data: ["1 week", "2 weeks", "3 weeks", "4 weeks"], ...axisCommon, splitLine: { show: false } },
      yAxis: { type: "value", ...axisCommon, axisLabel: { color: MUTED, formatter: (v) => v + "%" } },
      series: vs.map((m) => ({
        name: M[m].long, type: "bar", barGap: "12%", barCategoryGap: "28%",
        itemStyle: { color: M[m].color, borderRadius: [3, 3, 3, 3] },
        data: [1, 2, 3, 4].map((h) => sum({ scope: state.scope, h, model: m })[0]["MAE_vs_naive_%"]),
      })),
    }, true);
    c.getDom().setAttribute("aria-label", "Change in error compared with the naive forecast, by method and horizon");
  }
  renderAccuracy();

  (function () {
    const c = chart("chart-cov");
    c.setOption({
      ...base,
      tooltip: { ...base.tooltip, valueFormatter: (v) => v.toFixed(1) + "%" },
      legend: { top: 0, left: 0, textStyle: { color: MUTED, fontSize: 12 } },
      xAxis: { type: "category", data: ["1 week", "2 weeks", "3 weeks", "4 weeks"], ...axisCommon, splitLine: { show: false } },
      yAxis: { type: "value", min: 0, max: 100, ...axisCommon, axisLabel: { color: MUTED, formatter: (v) => v + "%" } },
      series: PICK.map((m, k) => ({
        name: M[m].name, type: "bar", barGap: "10%", barCategoryGap: "24%", itemStyle: { color: M[m].color, borderRadius: [3, 3, 0, 0] },
        data: [1, 2, 3, 4].map((h) => cov(m, h)),
        markLine: k === 0 ? { symbol: "none", silent: true, lineStyle: { color: INK, type: "dashed" }, label: { formatter: "target 80%", color: INK, position: "insideEndTop" }, data: [{ yAxis: 80 }] } : undefined,
      })),
    });
    c.getDom().setAttribute("aria-label", "Share of real prices inside each method's 80% range");
  })();

  (function () {
    const t = document.getElementById("mae-table");
    const ms = ["naive", "arima", "ets", "linear_lags", "xgboost_lags", "seasonal_naive"];
    let html = "<thead><tr><th>Items</th><th>Weeks ahead</th>" + ms.map((m) => `<th>${M[m].name}</th>`).join("") + "</tr></thead><tbody>";
    ["8 staples", "all 51 items"].forEach((sc) => [1, 2, 3, 4].forEach((h) => {
      const row = Object.fromEntries(ms.map((m) => [m, sum({ scope: sc, h, model: m })[0].MAE]));
      const best = ms.filter((m) => m !== "seasonal_naive").sort((a, b) => row[a] - row[b])[0];
      html += `<tr><td>${h === 1 ? (sc === "8 staples" ? "8 staples" : "All 51 items") : ""}</td><td>${h}</td>` +
        ms.map((m) => `<td>${m === best ? "<b>" + row[m].toFixed(2) + "</b>" : row[m].toFixed(2)}</td>`).join("") + "</tr>";
    }));
    t.innerHTML = html + "</tbody>";
  })();

  /* ---------- After launch ---------- */
  (function () {
    const lv = D.live.filter((r) => r.scope === "8 staples");
    const hs = [1, 2, 3, 4];
    const tw = hs.map((h) => lv.find((r) => r.h === h).target_week);
    const c = chart("chart-live");
    c.setOption({
      ...base,
      tooltip: { ...base.tooltip, valueFormatter: (v) => rs(v, 1) },
      legend: { top: 0, left: 0, textStyle: { color: MUTED, fontSize: 12 } },
      xAxis: { type: "category", data: tw.map((w, k) => `${shortDate(w)} (${k + 1} wk)`), ...axisCommon, splitLine: { show: false } },
      yAxis: { type: "value", ...axisCommon, axisLabel: { color: MUTED, formatter: (v) => "Rs " + v } },
      series: PICK.map((m) => ({
        name: M[m].name, type: "bar", barGap: "10%", barCategoryGap: "24%", itemStyle: { color: M[m].color, borderRadius: [3, 3, 0, 0] },
        data: hs.map((h) => lv.find((r) => r.h === h && r.model === m).MAE),
      })),
    });
    c.getDom().setAttribute("aria-label", "Average error of the 5 November forecasts for staples, by week");
  })();

  function renderLiveItem() {
    const it = state.item, m = state.model;
    const rows = (D.live_detail[it] || {})[m] || [];
    document.getElementById("live-item-title").textContent = `${it}: ${M[m].long} forecasts made on 5 Nov`;
    document.getElementById("live-table").innerHTML = "<thead><tr><th>Week</th><th>Forecast</th><th>Actual</th><th>80% range</th><th>Inside range</th></tr></thead><tbody>" +
      rows.map((r) => {
        const inside = r[2] >= r[3] && r[2] <= r[4];
        return `<tr><td>${fmtDate(r[0])}</td><td>${rs(r[1])}</td><td>${rs(r[2])}</td><td>${rs(r[3], 0)}–${Math.round(r[4]).toLocaleString("en-PK")}</td>` +
          `<td><span class="pill ${inside ? "yes" : "no"}">${inside ? "Yes" : "No"}</span></td></tr>`;
      }).join("") + "</tbody>";
    document.getElementById("live-note").textContent = "Change the item or method above to see its forecasts.";
  }

  /* ---------- Checks ---------- */
  (function () {
    const adf = Object.values(D.adf).filter((v) => v[0] != null);
    const lvl = adf.filter((v) => v[0] < 0.05).length, chg = adf.filter((v) => v[1] < 0.05).length;
    document.getElementById("chk-adf").textContent =
      `Mostly no, and that is expected. In the ADF test (small p = steady), the price level is steady for only ${lvl} of ${adf.length} items whose price changed, but the weekly change is steady for ${chg}. ` +
      `So every model works on weekly percentage changes, and ARIMA differences the series once (d = 1).`;
    const lb = D.ljung_box;
    document.getElementById("chk-lb").innerHTML = `<p>Share of items whose one-week-ahead misses show no pattern (Ljung-Box test). Higher is better: a pattern means something predictable was missed.</p>
      <div class="bars">` + ["arima", "ets", "xgboost_lags", "naive", "linear_lags"].map((m) =>
      `<span>${M[m].long}</span><span class="bar"><span style="width:${lb[m]}%;background:${M[m].color}"></span></span><span>${Math.round(lb[m])}%</span>`).join("") + "</div>";
    const a = (sc, m, f) => D.ablation.find((r) => r.scope === sc && r.model === m && r.features === f).MAE;
    document.getElementById("chk-eid").textContent =
      `Not yet. Eid moves about 11 days each year, so a month number cannot capture it, and we tested flags for Ramadan and the weeks before each Eid. ` +
      `For linear regression on staples the error went from Rs ${a("8 staples", "linear_lags", "without").toFixed(2)} without the flags to Rs ${a("8 staples", "linear_lags", "with Eid/Ramadan flags").toFixed(2)} with them. ` +
      `With only one earlier Eid of each kind in the data there is too little to learn from, so the simpler models were kept.`;
  })();

  /* ---------- Patterns ---------- */
  function renderPatterns() {
    const it = state.item;
    const top = Object.entries(D.volatility).sort((a, b) => b[1] - a[1]).slice(0, 22);
    if (!top.find(([k]) => k === it)) top.push([it, D.volatility[it]]);
    const vs = top.reverse();
    const cv = chart("chart-vol");
    cv.setOption({
      ...base, grid: { ...base.grid, top: 8 },
      tooltip: { ...base.tooltip, trigger: "item", formatter: (p) => `${p.name}<br>±${p.value.toFixed(1)}% in a typical week` },
      xAxis: { type: "value", ...axisCommon, axisLabel: { color: MUTED, formatter: (v) => v + "%" } },
      yAxis: { type: "category", data: vs.map(([k]) => SHORT[k] || k), ...axisCommon, axisLabel: { color: INK, fontSize: 12, width: 190, overflow: "truncate" } },
      series: [{ type: "bar", barWidth: "62%", data: vs.map(([k, v]) => ({ value: v, itemStyle: { color: k === it ? "#16233a" : "#9fb0c6", borderRadius: [0, 3, 3, 0] } })),
        label: { show: true, position: "right", color: MUTED, fontSize: 11, formatter: (p) => p.value.toFixed(1) + "%" } }],
    }, true);
    cv.getDom().setAttribute("aria-label", "Items with the largest typical weekly price moves");

    document.getElementById("season-title").textContent = `${it}: when does it usually rise?`;
    const sv = D.season[it] || [];
    const cs = chart("chart-season");
    cs.setOption({
      ...base, grid: { ...base.grid, top: 12 },
      tooltip: { ...base.tooltip, valueFormatter: (v) => v == null ? "no data" : pct(v, 2) + " per week" },
      xAxis: { type: "category", data: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], ...axisCommon, splitLine: { show: false } },
      yAxis: { type: "value", ...axisCommon, axisLabel: { color: MUTED, formatter: (v) => v + "%" } },
      series: [{ type: "bar", data: sv.map((v) => ({ value: v, itemStyle: { color: v > 0 ? "#b3412f" : "#237a57", borderRadius: 3 } })) }],
    }, true);
    cs.getDom().setAttribute("aria-label", `${it}: average weekly price change by month`);

    const cdat = D.cities[it];
    const cc = chart("chart-city");
    const titleEl = document.getElementById("city-title");
    if (!cdat) { titleEl.textContent = `${it}: no city prices`; cc.clear(); return; }
    const k = D.city_weeks.length - 1;
    const rows = Object.entries(cdat).map(([c, v]) => [c, v[k]]).filter((r) => r[1] != null).sort((a, b) => a[1] - b[1]);
    titleEl.textContent = `${it}: price by city, week ending ${fmtDate(D.city_weeks[k])}`;
    cc.setOption({
      ...base, grid: { ...base.grid, top: 4 },
      tooltip: { ...base.tooltip, trigger: "item", formatter: (p) => `${p.name}<br>${rs(p.value)}` },
      xAxis: { type: "value", scale: true, ...axisCommon, axisLabel: { color: MUTED } },
      yAxis: { type: "category", data: rows.map((r) => r[0]), ...axisCommon, axisLabel: { color: INK, fontSize: 11 } },
      series: [{ type: "bar", barWidth: "60%", data: rows.map((r) => r[1]), itemStyle: { color: "#5d7393", borderRadius: [0, 3, 3, 0] } }],
    }, true);
    cc.getDom().style.height = Math.max(300, rows.length * 20 + 40) + "px";
    cc.resize();
  }

  /* ---------- Method text ---------- */
  document.getElementById("m-data").textContent =
    `Pakistan Bureau of Statistics, Weekly Sensitive Price Indicator: 51 essential items in 50 markets of 17 cities. National averages for ${D.meta.weeks} weeks, ` +
    `${fmtDate(D.meta.first)} to ${fmtDate(D.meta.last)}, from the weekly SPI Report files (including their “same week last year” column). City prices come from the weekly annexure files (six weeks, September–October 2026). Retrieved ${D.meta.retrieved}.`;
  document.getElementById("m-test").textContent =
    `Walk-forward backtest over ${D.meta.test_weeks} weeks of 2026, horizons of 1 to 4 weeks. Every forecast uses only data published before it. ` +
    `Scores: MAE (average miss in rupees), RMSE and MAPE (average miss in percent). The 80% range comes from each item's own earlier forecast errors. ` +
    `After launch, the forecasts shown on 5 November were kept and later scored against the real prices.`;
  document.getElementById("f-date").textContent = `Data to the week ending ${fmtDate(D.meta.last)}; retrieved ${D.meta.retrieved}.`;

  renderItem();
})();
