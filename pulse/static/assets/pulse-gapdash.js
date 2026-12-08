/* pulse-gapdash.js - 07-Dec-2026 (user: "add a dashboard summary tab with all summary and insights")
   Only on the masters page AUTO VS ACTUAL SALE GAP - ROLLING MONTHS (dgap-grid-plan-auto-act-gap).
   Adds a "Dashboard" tab after Data / Columns / About. Read-only: every number comes from the page's own rows API
   (the view's pre-totalled rows: LEVEL MRDC x GROUP BY TOTAL / DIV / MAJ CAT, LEVEL MRST x TOTAL / STATE / RDC).
   No SQL, no page-definition change. Values in lakhs (L), qty in thousands (K), as on the Data tab.
   Gap = ACT - AUTO TD; % = (ACT / AUTO TD - 1) x 100. Red = actual below AUTO, green = above (sign always shown).
   LIVE: \\192.168.151.27\Python\v2pulse\pulse\static\assets\pulse-gapdash.js + tag in index.html after pulse-salesgap.js.
   gd2 (07-Dec): states merged across spellings (data has Telangana and TELANGANA); other add-ons' "Show wide table" button hidden on the dashboard.
   Undo: remove the tag. Source: Desktop\REPORTS\reports\pulse-gapdash.js */
(function () {
  "use strict";
  if (window.__gapDash) return;
  window.__gapDash = true;
  var CODE = "dgap-grid-plan-auto-act-gap", SK = "sgd-open:" + CODE;
  var F0 = function () { return window.__sgFetch0 || window.fetch; };
  function on() { return location.pathname.replace(/\/+$/, "") === "/masters/view/" + CODE; }

  // ---------- data ----------
  var cache = {};
  function rowsAll(filters, sort, dir, maxPages) {
    var key = JSON.stringify([filters, sort, dir, maxPages]);
    if (cache[key]) return cache[key];
    var out = [];
    function page(p) {
      var q = new URLSearchParams({ filters: JSON.stringify(filters), size: "100", page: String(p) });
      if (sort) { q.set("sort", sort); q.set("dir", dir || "asc"); }
      return F0().call(window, "/api/v1/masters/" + CODE + "/rows?" + q, { credentials: "include", headers: { Accept: "application/json" } })
        .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
        .then(function (j) {
          out = out.concat(j.data || []);
          var pages = (j.meta && j.meta.pages) || 1;
          if (p < pages && p < (maxPages || 20)) return page(p + 1);
          return out;
        });
    }
    cache[key] = page(1).catch(function (e) { delete cache[key]; throw e; });
    return cache[key];
  }
  function f(col, v) { return { col: col, op: "in", value: [v] }; }
  function monKey(m) {
    var a = /^([A-Z]{3})-(\d{2,4})$/.exec(String(m || "")); if (!a) return 0;
    var y = +a[2]; if (y < 100) y += 2000;
    return y * 100 + "JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC".indexOf(a[1]) / 3 + 1;
  }

  // ---------- format ----------
  function n(x) { return x == null || !isFinite(+x) ? null : +x; }
  function fmt(x, d) { x = n(x); if (x === null) return "—"; return x.toLocaleString("en-IN", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }); }
  function sgn(x, d) { x = n(x); if (x === null) return "—"; var s = fmt(Math.abs(x), d); return (x > 0.0001 ? "+" : x < -0.0001 ? "−" : "") + s; }
  function pct(gap, base) { gap = n(gap); base = n(base); return gap === null || !base ? null : gap / base * 100; }
  function L(x) { return sgn(x, Math.abs(n(x) || 0) < 10 ? 2 : 0) + " L"; }
  function Lp(x) { x = n(x); if (x === null) return "—"; return fmt(x, x < 10 ? 2 : 0) + " L"; }
  function K(x) { x = n(x); if (x === null) return "—"; return fmt(x, x < 10 ? 2 : 0) + " K"; }
  function P(x) { return n(x) === null ? "—" : sgn(x, Math.abs(x) < 10 ? 1 : 0) + "%"; }
  function tone(x) { x = n(x); return x === null || Math.abs(x) < 0.05 ? "" : x < 0 ? "sgd-neg" : "sgd-pos"; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  // ---------- styles (V2Pulse theme variables, works in dark and light) ----------
  var CSS =
    "html.sg-dash [role=tablist] ~ *:not(#sgd){display:none !important}" +
    "html:not(.sg-dash) #sgd{display:none !important}" +
    "html.sg-dash #dgap-fit-btn,html.sg-dash #sg-fit-btn{display:none !important}" +
    "html.sg-dash [role=tablist] [role=tab]:not(#sgd-tab){border-bottom-color:transparent !important;color:var(--text-2) !important;font-weight:500 !important;background:transparent !important}" +
    "#sgd{--sgd-neg:#e5484d;--sgd-pos:#30a46c;--sgd-mid:#8b95a5;font:13px system-ui,'Segoe UI',sans-serif;color:var(--text,#222)}" +
    "#sgd .sgd-top{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:2px 0 12px}" +
    "#sgd .sgd-top .sgd-lab{font-size:11px;font-weight:600;color:var(--text-2,#666);letter-spacing:.3px}" +
    "#sgd .sgd-chip{height:28px;padding:0 12px;border-radius:14px;border:1px solid var(--border,#ccd);background:var(--surface,#fff);color:var(--text,#222);cursor:pointer;font:600 12px system-ui,sans-serif}" +
    "#sgd .sgd-chip.on{background:var(--brand,#2563eb);border-color:var(--brand,#2563eb);color:#fff}" +
    "#sgd .sgd-note{margin-left:auto;font-size:11.5px;color:var(--text-2,#666)}" +
    "#sgd .sgd-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:10px;margin-bottom:12px}" +
    "#sgd .sgd-kpi{background:var(--surface,#fff);border:1px solid var(--border,#dde);border-radius:10px;padding:10px 12px;border-top:3px solid var(--sgd-k,var(--brand,#2563eb))}" +
    "#sgd .sgd-kpi .t{font-size:11px;font-weight:700;color:var(--text-2,#666);letter-spacing:.3px;text-transform:uppercase}" +
    "#sgd .sgd-kpi .v{font-size:22px;font-weight:700;margin-top:4px;font-variant-numeric:tabular-nums}" +
    "#sgd .sgd-kpi .s{font-size:11.5px;color:var(--text-2,#666);margin-top:2px}" +
    "#sgd .sgd-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:12px;margin-bottom:12px}" +
    "#sgd .sgd-card{background:var(--surface,#fff);border:1px solid var(--border,#dde);border-radius:10px;padding:12px 14px;min-width:0}" +
    "#sgd .sgd-card h3{margin:0 0 2px;font-size:13px;font-weight:700}" +
    "#sgd .sgd-card .sub{font-size:11.5px;color:var(--text-2,#666);margin-bottom:10px}" +
    "#sgd .sgd-ins ul{margin:4px 0 0;padding-left:18px}#sgd .sgd-ins li{margin:5px 0;line-height:1.45}" +
    "#sgd .sgd-ins b{font-weight:700}" +
    "#sgd .sgd-neg{color:var(--sgd-neg) !important}#sgd .sgd-pos{color:var(--sgd-pos) !important}" +
    // diverging bars: label | negative half | positive half | value
    "#sgd .sgd-bars{display:flex;flex-direction:column;gap:3px}" +
    "#sgd .sgd-bars.scroll{max-height:330px;overflow:auto;padding-right:4px}" +
    "#sgd .sgd-br{display:grid;grid-template-columns:minmax(70px,130px) 1fr 1fr minmax(118px,auto);align-items:center;gap:0 6px;min-height:22px;border-radius:4px;padding:1px 2px}" +
    "#sgd .sgd-br:hover{background:var(--surface-2,#f3f5f8)}" +
    "#sgd .sgd-br .nm{font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
    "#sgd .sgd-br .hn{display:flex;justify-content:flex-end;border-right:1px solid var(--sgd-mid)}#sgd .sgd-br .hp{display:flex}" +
    "#sgd .sgd-br i{display:block;height:12px;min-width:2px}" +
    "#sgd .sgd-br .hn i{background:var(--sgd-neg);border-radius:4px 0 0 4px}#sgd .sgd-br .hp i{background:var(--sgd-pos);border-radius:0 4px 4px 0}" +
    "#sgd .sgd-br .vl{font-size:11.5px;text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}" +
    // store bands (columns)
    "#sgd .sgd-hist{display:grid;grid-template-columns:repeat(6,1fr);gap:8px;align-items:end;height:190px;padding-top:6px}" +
    "#sgd .sgd-hc{display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%;gap:4px}" +
    "#sgd .sgd-hc b{font-size:12px;font-variant-numeric:tabular-nums}" +
    "#sgd .sgd-hc i{display:block;width:70%;border-radius:4px 4px 0 0;min-height:2px}" +
    "#sgd .sgd-hl{display:grid;grid-template-columns:repeat(6,1fr);gap:8px;margin-top:4px;font-size:11px;color:var(--text-2,#666);text-align:center;border-top:1px solid var(--border,#dde);padding-top:4px}" +
    // tables
    "#sgd table.sgd-t{width:100%;border-collapse:collapse;font-size:12px}" +
    "#sgd table.sgd-t th{text-align:left;font-size:11px;color:var(--text-2,#666);font-weight:700;padding:4px 6px;border-bottom:1px solid var(--border,#dde);white-space:nowrap}" +
    "#sgd table.sgd-t td{padding:4px 6px;border-bottom:1px solid var(--border,#eef);font-variant-numeric:tabular-nums;white-space:nowrap}" +
    "#sgd table.sgd-t td.r,#sgd table.sgd-t th.r{text-align:right}" +
    "#sgd table.sgd-t tr:hover td{background:var(--surface-2,#f3f5f8)}" +
    "#sgd table.sgd-t td.nm{max-width:190px;overflow:hidden;text-overflow:ellipsis}" +
    "#sgd .sgd-msg{padding:40px;text-align:center;color:var(--text-2,#666)}" +
    "#sgd .sgd-sk{height:84px;border-radius:10px;background:linear-gradient(90deg,var(--surface,#eee) 25%,var(--surface-2,#f6f6f6) 50%,var(--surface,#eee) 75%);background-size:200% 100%;animation:sgdsk 1.2s infinite}" +
    "@keyframes sgdsk{0%{background-position:200% 0}100%{background-position:-200% 0}}";

  // ---------- pieces ----------
  function kpi(title, value, sub, color, cls) {
    return '<div class="sgd-kpi" style="--sgd-k:' + color + '"><div class="t">' + esc(title) + '</div><div class="v ' + (cls || "") + '">' + value + '</div><div class="s">' + sub + "</div></div>";
  }
  // rows: [{name, gap, pct, tip}] -> diverging bars on gap (or pct when byPct)
  function bars(rows, byPct, valFn, scroll) {
    var key = byPct ? "pct" : "gap", mx = 0;
    rows.forEach(function (r) { mx = Math.max(mx, Math.abs(n(r[key]) || 0)); });
    if (!mx) mx = 1;
    return '<div class="sgd-bars' + (scroll ? " scroll" : "") + '">' + rows.map(function (r) {
      var v = n(r[key]) || 0, w = Math.round(Math.abs(v) / mx * 100);
      return '<div class="sgd-br" title="' + esc(r.tip || "") + '"><div class="nm">' + esc(r.name) + "</div>" +
        '<div class="hn">' + (v < 0 ? '<i style="width:' + w + '%"></i>' : "") + "</div>" +
        '<div class="hp">' + (v > 0 ? '<i style="width:' + w + '%"></i>' : "") + "</div>" +
        '<div class="vl ' + tone(r.pct) + '">' + valFn(r) + "</div></div>";
    }).join("") + "</div>";
  }
  function table(cols, rows) {
    return '<table class="sgd-t"><thead><tr>' + cols.map(function (c) { return '<th class="' + (c.r ? "r" : "") + '">' + esc(c.h) + "</th>"; }).join("") +
      "</tr></thead><tbody>" + rows.map(function (r) {
        return "<tr>" + cols.map(function (c) { var v = c.v(r); return '<td class="' + (c.r ? "r " : "") + (c.cls ? c.cls(r) : "") + (c.nm ? " nm" : "") + '"' + (c.nm ? ' title="' + esc(v) + '"' : "") + ">" + (c.html ? v : esc(v)) + "</td>"; }).join("") + "</tr>";
      }).join("") + "</tbody></table>";
  }
  function card(title, sub, body, cls) {
    return '<div class="sgd-card ' + (cls || "") + '"><h3>' + esc(title) + '</h3><div class="sub">' + sub + "</div>" + body + "</div>";
  }

  // ---------- build ----------
  var state = { month: null, months: null };
  function load(month) {
    var M = f("MONTH", month), MRDC = f("LEVEL", "MRDC"), MRST = f("LEVEL", "MRST");
    return Promise.all([
      rowsAll([MRDC, f("GRP_LEVEL", "TOTAL")]),                                   // company, every month
      rowsAll([MRDC, f("GRP_LEVEL", "DIV"), M]),
      rowsAll([MRDC, f("GRP_LEVEL", "MAJ CAT"), M], "ACT_AUTO_GAP_V", "asc", 10),
      rowsAll([MRST, f("GRP_LEVEL", "STATE"), M]),
      rowsAll([MRST, f("GRP_LEVEL", "RDC"), M]),
      rowsAll([MRST, f("GRP_LEVEL", "TOTAL"), M], "ACT_AUTO_GAP_V", "asc", 10)    // every store (470)
    ]);
  }
  function render(box, month, d) {
    var co = d[0], div = d[1], mj = d[2], st = d[3], rdc = d[4], sto = d[5];
    var c = co.filter(function (r) { return r.MONTH === month; })[0];
    if (!c) { box.querySelector(".sgd-body").innerHTML = '<div class="sgd-msg">No data for ' + esc(month) + ".</div>"; return; }
    var cur = n(c.DAYS_DONE) !== null && n(c.DAYS_IN_M) !== null && +c.DAYS_DONE < +c.DAYS_IN_M;
    var when = cur ? month + " till date (" + c.DAYS_DONE + " of " + c.DAYS_IN_M + " days)" : month + " (full month)";
    var gV = pct(c.ACT_AUTO_GAP_V, c.AUTO_TD_V), gQ = pct(c.ACT_AUTO_GAP_Q_K, c.AUTO_TD_Q_K);
    var withAuto = function (r) { return n(r.AUTO_TD_V) > 0; };
    var stores = sto.filter(withAuto), below = stores.filter(function (r) { return n(r.ACT_AUTO_GAP_V) < 0; });
    var mjA = mj.filter(withAuto), mjBelow = mjA.filter(function (r) { return n(r.ACT_AUTO_GAP_V) < 0; });
    var bands = [[-1e9, -30, "below −30%"], [-30, -10, "−30 to −10%"], [-10, 0, "−10 to 0%"], [0, 10, "0 to +10%"], [10, 30, "+10 to +30%"], [30, 1e9, "above +30%"]];
    var bandN = bands.map(function (b) { return stores.filter(function (r) { var p = pct(r.ACT_AUTO_GAP_V, r.AUTO_TD_V); return p !== null && p >= b[0] && p < b[1]; }).length; });

    // KPIs
    var k = '<div class="sgd-kpis">' +
      kpi(cur ? "AUTO sale V (till date)" : "AUTO sale V", Lp(c.AUTO_TD_V), cur ? "full month AUTO " + Lp(c.AUTO_SALE_V) : "approved auto run", "#5B9BD5") +
      kpi("Actual sale V", Lp(c.ACT_SALE_V), when, "#7aa2ff") +
      kpi("Gap V (ACT − AUTO)", L(c.ACT_AUTO_GAP_V), P(gV) + " vs AUTO", gV < 0 ? "var(--sgd-neg)" : "var(--sgd-pos)", tone(gV)) +
      kpi(cur ? "AUTO qty (till date)" : "AUTO qty", K(c.AUTO_TD_Q_K), "actual " + K(c.ACT_SALE_Q_K), "#5B9BD5") +
      kpi("Gap Q (ACT − AUTO)", sgn(c.ACT_AUTO_GAP_Q_K, 0) + " K", P(gQ) + " vs AUTO", gQ < 0 ? "var(--sgd-neg)" : "var(--sgd-pos)", tone(gQ)) +
      kpi("Stores below AUTO (V)", fmt(below.length) + " / " + fmt(stores.length), fmt(below.length / Math.max(1, stores.length) * 100) + "% of stores", "#FFC000") +
      kpi("MAJ CATs below AUTO (V)", fmt(mjBelow.length) + " / " + fmt(mjA.length), "company level", "#FFC000") +
      "</div>";

    // insights
    var ins = [];
    ins.push("<b>" + esc(when) + ":</b> actual sale " + Lp(c.ACT_SALE_V) + " vs AUTO " + Lp(c.AUTO_TD_V) + " → <b class='" + tone(gV) + "'>" + P(gV) + "</b> (" + L(c.ACT_AUTO_GAP_V) + "); qty <b class='" + tone(gQ) + "'>" + P(gQ) + "</b>.");
    var prev = co.filter(function (r) { return monKey(r.MONTH) < monKey(month); }).sort(function (a, b) { return monKey(b.MONTH) - monKey(a.MONTH); })[0];
    if (prev) { var pp = pct(prev.ACT_AUTO_GAP_V, prev.AUTO_TD_V); ins.push("Versus " + esc(prev.MONTH) + " (" + P(pp) + "): the value gap " + (Math.abs(gV) > Math.abs(pp) ? "widened" : "narrowed") + " to " + P(gV) + "."); }
    var negDiv = div.filter(withAuto).filter(function (r) { return n(r.ACT_AUTO_GAP_V) < 0; }).sort(function (a, b) { return a.ACT_AUTO_GAP_V - b.ACT_AUTO_GAP_V; });
    var negSum = negDiv.reduce(function (s, r) { return s + (+r.ACT_AUTO_GAP_V); }, 0);
    if (negDiv.length) {
      var top3 = negDiv.slice(0, 3), t3 = top3.reduce(function (s, r) { return s + (+r.ACT_AUTO_GAP_V); }, 0);
      ins.push("Shortfall is led by " + top3.map(function (r) { return "<b>" + esc(r.DIV) + "</b> (" + L(r.ACT_AUTO_GAP_V) + ", " + P(pct(r.ACT_AUTO_GAP_V, r.AUTO_TD_V)) + ")"; }).join(", ") + " – " + fmt(t3 / negSum * 100) + "% of the divisions' total shortfall.");
    }
    var posDiv = div.filter(function (r) { return n(r.AUTO_TD_V) >= 1 && n(r.ACT_AUTO_GAP_V) > 0; }).sort(function (a, b) { return pct(b.ACT_AUTO_GAP_V, b.AUTO_TD_V) - pct(a.ACT_AUTO_GAP_V, a.AUTO_TD_V); });
    if (posDiv.length) ins.push("Ahead of AUTO: " + posDiv.slice(0, 3).map(function (r) { return "<b>" + esc(r.DIV) + "</b> <span class='sgd-pos'>" + P(pct(r.ACT_AUTO_GAP_V, r.AUTO_TD_V)) + "</span>"; }).join(", ") + ".");
    var deep = bandN[0];
    ins.push("<b>" + fmt(below.length) + " of " + fmt(stores.length) + "</b> stores are below AUTO; <b class='sgd-neg'>" + fmt(deep) + "</b> are more than 30% below, " + fmt(bandN[5]) + " are more than 30% above.");
    if (mjBelow.length) { var w = mjBelow[0]; ins.push("Largest MAJ CAT shortfall: <b>" + esc(w.MAJ_CAT) + "</b> (" + esc(w.DIV) + ") " + L(w.ACT_AUTO_GAP_V) + ", " + P(pct(w.ACT_AUTO_GAP_V, w.AUTO_TD_V)) + "; " + fmt(mjBelow.length) + " of " + fmt(mjA.length) + " MAJ CATs are below AUTO."); }
    // gd2: the data has some states in two spellings (Telangana / TELANGANA) -> one row per state (sums)
    var stM = {};
    st.forEach(function (r) {
      var k = String(r.STATE || "").trim().toUpperCase(); if (!k) return;
      var a = stM[k] || (stM[k] = { STATE: k, AUTO_TD_V: 0, ACT_SALE_V: 0, ACT_AUTO_GAP_V: 0 });
      a.AUTO_TD_V += +r.AUTO_TD_V || 0; a.ACT_SALE_V += +r.ACT_SALE_V || 0; a.ACT_AUTO_GAP_V += +r.ACT_AUTO_GAP_V || 0;
    });
    st = Object.keys(stM).map(function (k) { return stM[k]; });
    var stA = st.filter(function (r) { return n(r.AUTO_TD_V) >= 1; }).map(function (r) { return { r: r, p: pct(r.ACT_AUTO_GAP_V, r.AUTO_TD_V) }; }).sort(function (a, b) { return a.p - b.p; });
    if (stA.length > 1) ins.push("Weakest state: <b>" + esc(stA[0].r.STATE) + "</b> <span class='sgd-neg'>" + P(stA[0].p) + "</span>; strongest: <b>" + esc(stA[stA.length - 1].r.STATE) + "</b> <span class='" + tone(stA[stA.length - 1].p) + "'>" + P(stA[stA.length - 1].p) + "</span>.");
    if (rdc.length) ins.push("By RDC: " + rdc.map(function (r) { var p = pct(r.ACT_AUTO_GAP_V, r.AUTO_TD_V); return "<b>" + esc(r.RDC) + "</b> <span class='" + tone(p) + "'>" + P(p) + "</span> (" + L(r.ACT_AUTO_GAP_V) + ")"; }).join(", ") + ".");
    var insH = card("Key insights", esc(when) + " · company level unless stated", '<div class="sgd-ins"><ul>' + ins.map(function (s) { return "<li>" + s + "</li>"; }).join("") + "</ul></div>");

    // division + state bars
    var divRows = div.filter(withAuto).map(function (r) { var p = pct(r.ACT_AUTO_GAP_V, r.AUTO_TD_V); return { name: r.DIV, gap: +r.ACT_AUTO_GAP_V, pct: p, tip: r.DIV + ": ACT " + Lp(r.ACT_SALE_V) + " vs AUTO " + Lp(r.AUTO_TD_V) + " (" + P(p) + ")" }; })
      .sort(function (a, b) { return a.gap - b.gap; });
    var divH = card("Division – gap in value", "ACT − AUTO (lakhs), largest shortfall first · hover a bar for ACT / AUTO",
      bars(divRows, false, function (r) { return L(r.gap) + " (" + P(r.pct) + ")"; }));
    var stRows = stA.map(function (x) { var r = x.r; return { name: r.STATE, gap: +r.ACT_AUTO_GAP_V, pct: x.p, tip: r.STATE + ": ACT " + Lp(r.ACT_SALE_V) + " vs AUTO " + Lp(r.AUTO_TD_V) + " (" + L(r.ACT_AUTO_GAP_V) + ")" }; });
    var stH = card("State – ACT vs AUTO %", "value, weakest first · " + stRows.length + " states", bars(stRows, true, function (r) { return P(r.pct) + " · " + L(r.gap); }, true));

    // store bands
    var mx = Math.max.apply(null, bandN.concat([1]));
    var col = ["var(--sgd-neg)", "var(--sgd-neg)", "var(--sgd-neg)", "var(--sgd-pos)", "var(--sgd-pos)", "var(--sgd-pos)"], op = [1, 0.7, 0.4, 0.4, 0.7, 1];
    var hist = '<div class="sgd-hist">' + bandN.map(function (v, i) {
      return '<div class="sgd-hc" title="' + v + " stores " + bands[i][2] + '"><b>' + fmt(v) + '</b><i style="height:' + Math.round(v / mx * 150) + "px;background:" + col[i] + ";opacity:" + op[i] + '"></i></div>';
    }).join("") + '</div><div class="sgd-hl">' + bands.map(function (b) { return "<div>" + b[2] + "</div>"; }).join("") + "</div>";
    var histH = card("Stores by ACT vs AUTO % (value)", fmt(stores.length) + " stores with AUTO · count per band", hist);

    // month trend table
    var mt = co.slice().sort(function (a, b) { return monKey(a.MONTH) - monKey(b.MONTH); });
    var trendH = card("Company by month", "till date for the current month", table([
      { h: "MONTH", v: function (r) { return r.MONTH + (r.MONTH === month ? "  ◀" : ""); } },
      { h: "AUTO V", r: 1, v: function (r) { return Lp(r.AUTO_TD_V); } },
      { h: "ACT V", r: 1, v: function (r) { return Lp(r.ACT_SALE_V); } },
      { h: "GAP V", r: 1, v: function (r) { return L(r.ACT_AUTO_GAP_V); }, cls: function (r) { return tone(r.ACT_AUTO_GAP_V); } },
      { h: "V %", r: 1, v: function (r) { return P(pct(r.ACT_AUTO_GAP_V, r.AUTO_TD_V)); }, cls: function (r) { return tone(r.ACT_AUTO_GAP_V); } },
      { h: "Q %", r: 1, v: function (r) { return P(pct(r.ACT_AUTO_GAP_Q_K, r.AUTO_TD_Q_K)); }, cls: function (r) { return tone(r.ACT_AUTO_GAP_Q_K); } }
    ], mt) + '<div style="height:10px"></div>' + table([
      { h: "RDC", v: function (r) { return r.RDC; } },
      { h: "AUTO V", r: 1, v: function (r) { return Lp(r.AUTO_TD_V); } },
      { h: "ACT V", r: 1, v: function (r) { return Lp(r.ACT_SALE_V); } },
      { h: "GAP V", r: 1, v: function (r) { return L(r.ACT_AUTO_GAP_V); }, cls: function (r) { return tone(r.ACT_AUTO_GAP_V); } },
      { h: "V %", r: 1, v: function (r) { return P(pct(r.ACT_AUTO_GAP_V, r.AUTO_TD_V)); }, cls: function (r) { return tone(r.ACT_AUTO_GAP_V); } }
    ], rdc));

    // top 10 lists
    var gapCols = function (nameH, nameF) {
      return [{ h: nameH, nm: 1, v: nameF },
        { h: "AUTO V", r: 1, v: function (r) { return Lp(r.AUTO_TD_V); } },
        { h: "ACT V", r: 1, v: function (r) { return Lp(r.ACT_SALE_V); } },
        { h: "GAP V", r: 1, v: function (r) { return L(r.ACT_AUTO_GAP_V); }, cls: function (r) { return tone(r.ACT_AUTO_GAP_V); } },
        { h: "%", r: 1, v: function (r) { return P(pct(r.ACT_AUTO_GAP_V, r.AUTO_TD_V)); }, cls: function (r) { return tone(r.ACT_AUTO_GAP_V); } }];
    };
    var mjLow = mjBelow.slice(0, 10);
    var sLow = below.slice().sort(function (a, b) { return a.ACT_AUTO_GAP_V - b.ACT_AUTO_GAP_V; }).slice(0, 10);
    var sHigh = stores.filter(function (r) { return n(r.ACT_AUTO_GAP_V) > 0; }).sort(function (a, b) { return b.ACT_AUTO_GAP_V - a.ACT_AUTO_GAP_V; }).slice(0, 10);
    var t1 = card("Top 10 MAJ CAT below AUTO", "company level · by value gap", table(gapCols("MAJ CAT", function (r) { return r.MAJ_CAT; }), mjLow));
    var t2 = card("Top 10 stores below AUTO", "by value gap", table(gapCols("STORE", function (r) { return r.ST_CD + " " + r.ST_NM; }), sLow));
    var t3 = card("Top 10 stores above AUTO", "by value gap", table(gapCols("STORE", function (r) { return r.ST_CD + " " + r.ST_NM; }), sHigh));

    box.querySelector(".sgd-body").innerHTML = k +
      '<div class="sgd-grid">' + insH + divH + "</div>" +
      '<div class="sgd-grid">' + stH + histH + "</div>" +
      '<div class="sgd-grid">' + trendH + t1 + "</div>" +
      '<div class="sgd-grid">' + t2 + t3 + "</div>";
  }
  function show(box, month) {
    state.month = month;
    var chips = box.querySelectorAll(".sgd-chip");
    for (var i = 0; i < chips.length; i++) chips[i].classList.toggle("on", chips[i].getAttribute("data-m") === month);
    box.querySelector(".sgd-body").innerHTML = '<div class="sgd-kpis">' + "<div class='sgd-sk'></div>".repeat(7) + '</div><div class="sgd-grid"><div class="sgd-sk" style="height:260px"></div><div class="sgd-sk" style="height:260px"></div></div>';
    load(month).then(function (d) { if (state.month === month && document.contains(box)) render(box, month, d); })
      .catch(function () { if (state.month === month) box.querySelector(".sgd-body").innerHTML = '<div class="sgd-msg">Could not load the dashboard – please try again (Refresh the page).</div>'; });
  }
  function build(tl) {
    var box = document.createElement("div"); box.id = "sgd";
    box.innerHTML = '<div class="sgd-top"><span class="sgd-lab">MONTH</span><span class="sgd-ms"></span>' +
      '<span class="sgd-note">Values in lakhs (L) · Qty in thousands (K) · Gap = ACT − AUTO TD · red = below AUTO, green = above</span></div><div class="sgd-body"></div>';
    tl.insertAdjacentElement("afterend", box);
    rowsAll([f("LEVEL", "MRDC"), f("GRP_LEVEL", "TOTAL")]).then(function (co) {
      var ms = co.map(function (r) { return r.MONTH; }).filter(function (m, i, a) { return a.indexOf(m) === i; }).sort(function (a, b) { return monKey(b) - monKey(a); });
      var wrap = box.querySelector(".sgd-ms");
      ms.forEach(function (m) {
        var b = document.createElement("button"); b.type = "button"; b.className = "sgd-chip"; b.textContent = m; b.setAttribute("data-m", m);
        b.addEventListener("click", function () { show(box, m); });
        wrap.appendChild(b);
      });
      show(box, state.month && ms.indexOf(state.month) >= 0 ? state.month : ms[0]);
    }).catch(function () { box.querySelector(".sgd-body").innerHTML = '<div class="sgd-msg">Could not load the dashboard – please try again.</div>'; });
    return box;
  }

  // ---------- tab ----------
  var ACT = "border-bottom:3px solid var(--brand);color:var(--brand);font-weight:700;background:var(--brand-soft);border-radius:6px 6px 0 0;min-height:36px;cursor:pointer";
  var OFF = "border-bottom:3px solid transparent;color:var(--text-2);font-weight:500;background:transparent;border-radius:6px 6px 0 0;min-height:36px;cursor:pointer";
  function setOpen(open) {
    var root = document.documentElement, tab = document.getElementById("sgd-tab"), tl = tab && tab.parentElement;
    root.classList.toggle("sg-dash", open);
    try { if (open) sessionStorage.setItem(SK, "1"); else sessionStorage.removeItem(SK); } catch (e) { /* ignore */ }
    if (tab) { tab.setAttribute("style", open ? ACT : OFF); tab.setAttribute("aria-selected", open ? "true" : "false"); }
    if (open && tl && !document.getElementById("sgd")) build(tl);
  }
  function ensure() {
    var root = document.documentElement;
    if (!on()) { root.classList.remove("sg-dash"); var o = document.getElementById("sgd"); if (o) o.remove(); return; }
    if (!document.getElementById("sgd-css")) { var s = document.createElement("style"); s.id = "sgd-css"; s.textContent = CSS; document.head.appendChild(s); }
    var tl = document.querySelector("main#main [role=tablist]"); if (!tl) return;
    var tab = document.getElementById("sgd-tab");
    if (!tab || tab.parentElement !== tl) {
      if (tab) tab.remove();
      var ref = tl.querySelector("[role=tab]");
      tab = document.createElement("button"); tab.type = "button"; tab.id = "sgd-tab"; tab.setAttribute("role", "tab");
      tab.className = ref ? ref.className : "px-3 py-1.5 -mb-px whitespace-nowrap"; tab.textContent = "Dashboard";
      tab.setAttribute("style", OFF);
      tab.addEventListener("click", function () { setOpen(true); });
      tl.appendChild(tab);
      // any other tab = leave the dashboard
      tl.addEventListener("click", function (e) { var t = e.target.closest && e.target.closest("[role=tab]"); if (t && t.id !== "sgd-tab") setOpen(false); });
      var want = false; try { want = sessionStorage.getItem(SK) === "1"; } catch (e) { /* ignore */ }
      if (want) setOpen(true);
    }
    var box = document.getElementById("sgd");
    if (box && box.previousElementSibling !== tl) tl.insertAdjacentElement("afterend", box);
  }
  var tm = null;
  new MutationObserver(function () { if (!tm) tm = setTimeout(function () { tm = null; ensure(); }, 150); })
    .observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", function () { setTimeout(ensure, 50); });
  ensure();
})();
