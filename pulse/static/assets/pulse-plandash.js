/* pulse-plandash.js - 07-Dec-2026 (user: "ROLLING MONTH PLAN – SALE / DISPLAY / STOCK of this report make a summary dashboard tab in this same report")
   Only on the masters page ROLLING MONTH PLAN – SALE / DISPLAY / STOCK (pln-grid-plan-avg-all).
   Adds a "Dashboard" tab after Data / Columns / About. Read-only: every number comes from the page's own rows API
   (pre-totalled rows of V_RPT_GRID_PLAN_AVG_LVL). No SQL, no page-definition change. Values in lakhs (L), qty in thousands (K).
   BGT = SALE_Q_K / SALE_V (budget plan). AUTO vs BGT % = (AUTO / BGT - 1) x 100. vs 12M avg % = month / AVG12 - 1.
   Stock cover = STK / BGT sale of the month (months). Gap flag = more than 25% away from the 12M avg.
   pd2 (07-Dec): px-fixhead (frozen-header add-on) hidden on the dashboard; empty RDC row dropped.
   pd3 (07-Dec, user: "make the dashboard follow the LEVEL and GROUP BY filters"):
     - reads LEVEL / GROUP BY from the page's ?f= filter (same filter as the Data tab dropdowns); LEVEL + GROUP BY
       dropdowns in the dashboard bar write back to ?f=, so both tabs stay in step. No LEVEL = MRST (the page default).
     - LEVEL MRDC: company rows (MRDC TOTAL / DIV / MAJ CAT). LEVEL MRST: store rows summed (RDC, RDC x DIV, RDC x MAJ CAT);
       state + store sections only at MRST (MRDC has no state / store rows).
     - GROUP BY: "By <GROUP BY>" table (top 50 rows of LEVEL x GROUP BY for the month, by BGT sale).
     - gap-flag KPI = the view's FLAG_* columns, which exist only at MRDC x MAJ CAT / MRST x store x MAJ CAT (follows LEVEL);
       MAJ CAT insights + top 10 use the plain |% vs 12M avg| > 25 rule (the view's flag rule is stricter: 140 vs 316 at MRDC Dec).
   pd5 (07-Dec, user: table visuals on the dashboard have no saving option): every table card gets an "Excel" button =
     .xlsx of exactly the rows shown (numbers as numbers, unit K / L / % / months moved into the heading).
   LIVE: \\192.168.151.27\Python\v2pulse\pulse\static\assets\pulse-plandash.js + tag in index.html after pulse-gapdash.js.
   Undo: remove the tag. Source: Desktop\REPORTS\reports\pulse-plandash.js */
(function () {
  "use strict";
  if (window.__planDash) return;
  window.__planDash = true;
  var CODE = "pln-grid-plan-avg-all", SK = "spd-open:" + CODE;
  var F0 = function () { return window.__sgFetch0 || window.fetch; };
  function on() { return location.pathname.replace(/\/+$/, "") === "/masters/view/" + CODE; }
  var GROUPS = {
    MRDC: ["TOTAL", "DIV", "SUB DIV", "MAJ CAT"],
    MRST: ["TOTAL", "DIV", "SUB DIV", "MAJ CAT", "STATE", "STATE x DIV", "STATE x SUB DIV", "STATE x MAJ CAT", "RDC", "RDC x DIV", "RDC x SUB DIV", "RDC x MAJ CAT"]
  };
  function gLabel(lv, g) { return g === "TOTAL" ? (lv === "MRDC" ? "TOTAL (company)" : "TOTAL (store)") : lv === "MRST" && /^(DIV|SUB DIV|MAJ CAT)$/.test(g) ? "STORE x " + g : g; }

  // ---------- page filter (?f=) ----------
  function getF() { try { var a = JSON.parse(new URL(location.href).searchParams.get("f") || "[]"); return Array.isArray(a) ? a : []; } catch (e) { return []; } }
  function fval(col) { var x = getF().filter(function (z) { return z.col === col; })[0]; return x && Array.isArray(x.value) && x.value.length === 1 ? String(x.value[0]) : null; }
  function sel() {
    var lv = fval("LEVEL") === "MRDC" ? "MRDC" : "MRST", g = fval("GRP_LEVEL");
    return { lv: lv, g: GROUPS[lv].indexOf(g) >= 0 ? g : null };
  }
  function selKey() { var s = sel(); return s.lv + "|" + (s.g || ""); }
  function setF(lv, g) {
    var a = getF().filter(function (z) { return z.col !== "LEVEL" && z.col !== "GRP_LEVEL"; });
    a.push({ col: "LEVEL", op: "in", value: [lv] });
    if (g) a.push({ col: "GRP_LEVEL", op: "in", value: [g] });
    var u = new URL(location.href);
    u.searchParams.set("f", JSON.stringify(a)); u.searchParams.delete("page");
    history.replaceState(history.state, "", u.toString());
    try { window.dispatchEvent(new PopStateEvent("popstate", { state: history.state })); } catch (e) { /* ignore */ }
    setTimeout(ensure, 0);
  }

  // ---------- data ----------
  var cache = {};
  function get(filters, size, p, sort, dir) {
    var q = new URLSearchParams({ filters: JSON.stringify(filters), size: String(size || 100), page: String(p || 1) });
    if (sort) { q.set("sort", sort); q.set("dir", dir || "asc"); }
    return F0().call(window, "/api/v1/masters/" + CODE + "/rows?" + q, { credentials: "include", headers: { Accept: "application/json" } })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); });
  }
  function memo(key, fn) { if (!cache[key]) cache[key] = fn().catch(function (e) { delete cache[key]; throw e; }); return cache[key]; }
  function rowsAll(filters, maxPages) {
    return memo(JSON.stringify(["rows", filters, maxPages]), function () {
      return get(filters, 100, 1).then(function (j) {
        var pages = Math.min((j.meta && j.meta.pages) || 1, maxPages || 20), more = [];
        for (var p = 2; p <= pages; p++) more.push(get(filters, 100, p));
        return Promise.all(more).then(function (js) { return js.reduce(function (o, x) { return o.concat(x.data || []); }, j.data || []); });
      });
    });
  }
  function topRows(filters, size, sort) {
    return memo(JSON.stringify(["top", filters, size, sort]), function () {
      return get(filters, size, 1, sort, "desc").then(function (j) { return { rows: j.data || [], total: (j.meta && j.meta.total) || 0 }; });
    });
  }
  function count(filters) {
    return memo(JSON.stringify(["n", filters]), function () { return get(filters, 1, 1).then(function (j) { return (j.meta && j.meta.total) || 0; }); });
  }
  function f(col, v) { return { col: col, op: "in", value: [v] }; }

  // sum pre-totalled rows (MRST: RDC -> company, RDC x DIV -> DIV, ...) and recompute the % columns
  var SUMS = ["AUTO_SALE_Q_K", "ACT_SALE_Q_K", "SALE_Q_K", "DISP_Q_K", "STK_Q_K", "CAL_SSN_TOT_SALE_Q_K", "CAL_SSN_AVG_SALE_Q_K",
    "AVG12_SALE_Q_K", "AVG12_DISP_Q_K", "AVG12_STK_Q_K", "AUTO_SALE_V", "ACT_SALE_V", "SALE_V", "DISP_V", "STK_V"];
  function agg(rows, keyFn) {
    var m = {}, order = [];
    rows.forEach(function (r) {
      var k = keyFn(r); if (k == null || k === "") return;
      var a = m[k];
      if (!a) { a = m[k] = {}; Object.keys(r).forEach(function (c) { if (SUMS.indexOf(c) < 0) a[c] = r[c]; }); SUMS.forEach(function (c) { a[c] = null; }); order.push(k); }
      SUMS.forEach(function (c) { if (n(r[c]) !== null) a[c] = (a[c] || 0) + (+r[c]); });
    });
    return order.map(function (k) {
      var a = m[k];
      a.SALE_VS_AVG_PCT = pct(a.SALE_Q_K, a.AVG12_SALE_Q_K); a.DISP_VS_AVG_PCT = pct(a.DISP_Q_K, a.AVG12_DISP_Q_K); a.STK_VS_AVG_PCT = pct(a.STK_Q_K, a.AVG12_STK_Q_K);
      a.FLAG_SALE = far(a.SALE_VS_AVG_PCT) ? "GAP" : null; a.FLAG_DISP = far(a.DISP_VS_AVG_PCT) ? "GAP" : null; a.FLAG_STK = far(a.STK_VS_AVG_PCT) ? "GAP" : null;
      a.AUTO_VS_BGT_SALE_V_GAP = a.AUTO_SALE_V === null ? null : a.AUTO_SALE_V - (a.SALE_V || 0);
      a.AUTO_VS_BGT_SALE_Q_GAP_K = a.AUTO_SALE_Q_K === null ? null : a.AUTO_SALE_Q_K - (a.SALE_Q_K || 0);
      return a;
    });
  }
  var MON = "JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC";
  function monKey(m) {
    var a = /^([A-Z]{3})-(\d{2,4})$/.exec(String(m || "")); if (!a) return 0;
    var y = +a[2]; if (y < 100) y += 2000;
    return y * 100 + MON.indexOf(a[1]) / 3 + 1;
  }
  function monShort(m) { var a = /^([A-Z]{3})-\d{2}(\d{2})$/.exec(String(m || "")); return a ? a[1] + "-" + a[2] : String(m || ""); }

  // ---------- format ----------
  function n(x) { return x == null || x === "" || !isFinite(+x) ? null : +x; }
  function fmt(x, d) { x = n(x); if (x === null) return "—"; return x.toLocaleString("en-IN", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }); }
  function sgn(x, d) { x = n(x); if (x === null) return "—"; var s = fmt(Math.abs(x), d); return (x > 0.0001 ? "+" : x < -0.0001 ? "−" : "") + s; }
  function pct(a, b) { a = n(a); b = n(b); return a === null || !b ? null : (a / b - 1) * 100; }
  function L(x) { return n(x) === null ? "—" : sgn(x, Math.abs(+x) < 10 ? 2 : 0) + " L"; }
  function Lp(x) { x = n(x); if (x === null) return "—"; return fmt(x, Math.abs(x) < 10 ? 2 : 0) + " L"; }
  function K(x) { x = n(x); if (x === null) return "—"; return fmt(x, Math.abs(x) < 10 ? 2 : 0) + " K"; }
  function Kg(x) { return n(x) === null ? "—" : sgn(x, Math.abs(+x) < 10 ? 2 : 0) + " K"; }
  function P(x) { return n(x) === null ? "—" : sgn(x, Math.abs(x) < 10 ? 1 : 0) + "%"; }
  function cov(stk, sale) { stk = n(stk); sale = n(sale); return stk === null || !sale ? null : stk / sale; }
  function C(x) { return n(x) === null ? "—" : fmt(x, 1) + " m"; }
  function tone(x) { x = n(x); return x === null || Math.abs(x) < 0.05 ? "" : x < 0 ? "spd-neg" : "spd-pos"; }
  function far(x) { x = n(x); return x !== null && Math.abs(x) > 25 ? "spd-far" : ""; }   // beyond the 25% gap threshold
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  // ---------- styles (V2Pulse theme variables, dark + light) ----------
  var CSS =
    "html.sp-dash [role=tablist] ~ *:not(#spd){display:none !important}" +
    "html:not(.sp-dash) #spd{display:none !important}" +
    "html.sp-dash #dgap-fit-btn,html.sp-dash #sg-fit-btn,html.sp-dash .px-fixhead{display:none !important}" +
    "html.sp-dash [role=tablist] [role=tab]:not(#spd-tab){border-bottom-color:transparent !important;color:var(--text-2) !important;font-weight:500 !important;background:transparent !important}" +
    "#spd{--spd-neg:#e5484d;--spd-pos:#30a46c;--spd-mid:#8b95a5;--s1:#257de0;--s2:#f47230;--s3:#00b894;font:13px system-ui,'Segoe UI',sans-serif;color:var(--text,#222)}" +
    "html.dark #spd,[data-theme=dark] #spd{--s1:#338ced;--s2:#e76624;--s3:#00a888}" +
    "#spd .spd-top{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin:2px 0 8px}" +
    "#spd .spd-lab{font-size:11px;font-weight:600;color:var(--text-2,#666);letter-spacing:.3px;margin:0 2px 0 6px}" +
    "#spd select.spd-sel{height:28px;padding:0 8px;border-radius:8px;border:1px solid var(--border,#ccd);background:var(--surface,#fff);color:var(--text,#222);font:600 12px system-ui,sans-serif;cursor:pointer}" +
    "#spd .spd-chip{height:28px;padding:0 10px;border-radius:14px;border:1px solid var(--border,#ccd);background:var(--surface,#fff);color:var(--text,#222);cursor:pointer;font:600 12px system-ui,sans-serif}" +
    "#spd .spd-chip.on{background:var(--brand,#2563eb);border-color:var(--brand,#2563eb);color:#fff}" +
    "#spd .spd-note{font-size:11.5px;color:var(--text-2,#666);margin:0 0 12px}" +
    "#spd .spd-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:12px}#spd #spd-flags .v{font-size:17px}" +
    "#spd .spd-kpi{background:var(--surface,#fff);border:1px solid var(--border,#dde);border-radius:10px;padding:10px 12px;border-top:3px solid var(--spd-k,var(--brand,#2563eb))}" +
    "#spd .spd-kpi .t{font-size:11px;font-weight:700;color:var(--text-2,#666);letter-spacing:.3px;text-transform:uppercase}" +
    "#spd .spd-kpi .v{font-size:22px;font-weight:700;margin-top:4px;font-variant-numeric:tabular-nums}" +
    "#spd .spd-kpi .s{font-size:11.5px;color:var(--text-2,#666);margin-top:2px;line-height:1.45}" +
    "#spd .spd-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(400px,1fr));gap:12px;margin-bottom:12px}" +
    "#spd .spd-card{background:var(--surface,#fff);border:1px solid var(--border,#dde);border-radius:10px;padding:12px 14px;min-width:0;overflow:auto}" +
    "#spd .spd-card.wide{grid-column:1/-1}" +
    "#spd .spd-card h3{margin:0 0 2px;font-size:13px;font-weight:700;display:flex;align-items:center;gap:8px}" +
    "#spd .spd-xl{margin-left:auto;height:24px;padding:0 10px;border-radius:6px;border:1px solid var(--border,#ccd);background:var(--surface,#fff);color:var(--text,#222);font:600 11.5px system-ui,sans-serif;cursor:pointer;white-space:nowrap}" +
    "#spd .spd-xl:hover{border-color:var(--brand,#2563eb);color:var(--brand,#2563eb)}" +
    "#spd .spd-card .sub{font-size:11.5px;color:var(--text-2,#666);margin-bottom:10px}" +
    "#spd .spd-ins ul{margin:4px 0 0;padding-left:18px}#spd .spd-ins li{margin:5px 0;line-height:1.45}" +
    "#spd .spd-neg{color:var(--spd-neg) !important}#spd .spd-pos{color:var(--spd-pos) !important}" +
    "#spd .spd-far{font-weight:700;text-decoration:underline dotted}" +
    "#spd .spd-leg{display:flex;gap:14px;font-size:11.5px;color:var(--text-2,#666);margin:-4px 0 8px}#spd .spd-leg i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px;vertical-align:-1px}" +
    "#spd .spd-cols{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;gap:6px;align-items:end;height:200px;border-bottom:1px solid var(--spd-mid);position:relative}" +
    "#spd .spd-mo{display:flex;align-items:flex-end;justify-content:center;gap:2px;height:100%;border-radius:4px 4px 0 0;cursor:pointer;padding:0 2px}" +
    "#spd .spd-mo:hover{background:var(--surface-2,#f3f5f8)}#spd .spd-mo.on{background:var(--brand-soft,#e8efff)}" +
    "#spd .spd-mo i{display:block;flex:1;max-width:14px;min-height:1px;border-radius:4px 4px 0 0}" +
    "#spd .spd-ml{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;gap:6px;margin-top:4px;font-size:11px;color:var(--text-2,#666);text-align:center}#spd .spd-ml .on{color:var(--text,#222);font-weight:700}" +
    "#spd .spd-bars{display:flex;flex-direction:column;gap:3px}#spd .spd-bars.scroll{max-height:330px;overflow:auto;padding-right:4px}" +
    "#spd .spd-br{display:grid;grid-template-columns:minmax(70px,130px) 1fr 1fr minmax(120px,auto);align-items:center;gap:0 6px;min-height:22px;border-radius:4px;padding:1px 2px}" +
    "#spd .spd-br:hover{background:var(--surface-2,#f3f5f8)}" +
    "#spd .spd-br .nm{font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
    "#spd .spd-br .hn{display:flex;justify-content:flex-end;border-right:1px solid var(--spd-mid)}#spd .spd-br .hp{display:flex}" +
    "#spd .spd-br i{display:block;height:12px;min-width:2px}" +
    "#spd .spd-br .hn i{background:var(--spd-neg);border-radius:4px 0 0 4px}#spd .spd-br .hp i{background:var(--spd-pos);border-radius:0 4px 4px 0}" +
    "#spd .spd-br .vl{font-size:11.5px;text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}" +
    "#spd table.spd-t{width:100%;border-collapse:collapse;font-size:12px}" +
    "#spd table.spd-t th{text-align:left;font-size:11px;color:var(--text-2,#666);font-weight:700;padding:4px 6px;border-bottom:1px solid var(--border,#dde);white-space:nowrap}" +
    "#spd table.spd-t td{padding:4px 6px;border-bottom:1px solid var(--border,#eef);font-variant-numeric:tabular-nums;white-space:nowrap}" +
    "#spd table.spd-t td.r,#spd table.spd-t th.r{text-align:right}" +
    "#spd table.spd-t tr:hover td{background:var(--surface-2,#f3f5f8)}#spd table.spd-t tr.on td{background:var(--brand-soft,#e8efff);font-weight:600}" +
    "#spd table.spd-t td.nm{max-width:220px;overflow:hidden;text-overflow:ellipsis}" +
    "#spd .spd-scroll{max-height:360px;overflow:auto}" +
    "#spd .spd-msg{padding:40px;text-align:center;color:var(--text-2,#666)}#spd .spd-card .spd-msg{padding:20px}" +
    "#spd .spd-sk{height:84px;border-radius:10px;background:linear-gradient(90deg,var(--surface,#eee) 25%,var(--surface-2,#f6f6f6) 50%,var(--surface,#eee) 75%);background-size:200% 100%;animation:spdsk 1.2s infinite}" +
    "@keyframes spdsk{0%{background-position:200% 0}100%{background-position:-200% 0}}";

  // ---------- pieces ----------
  function kpi(title, value, sub, color, cls, id) {
    return '<div class="spd-kpi"' + (id ? ' id="' + id + '"' : "") + ' style="--spd-k:' + color + '"><div class="t">' + esc(title) + '</div><div class="v ' + (cls || "") + '">' + value + '</div><div class="s">' + sub + "</div></div>";
  }
  function bars(rows, valFn, scroll) {
    var mx = 0;
    rows.forEach(function (r) { mx = Math.max(mx, Math.abs(n(r.v) || 0)); });
    if (!mx) mx = 1;
    return '<div class="spd-bars' + (scroll ? " scroll" : "") + '">' + rows.map(function (r) {
      var v = n(r.v) || 0, w = Math.round(Math.abs(v) / mx * 100);
      return '<div class="spd-br" title="' + esc(r.tip || "") + '"><div class="nm">' + esc(r.name) + "</div>" +
        '<div class="hn">' + (v < 0 ? '<i style="width:' + w + '%"></i>' : "") + "</div>" +
        '<div class="hp">' + (v > 0 ? '<i style="width:' + w + '%"></i>' : "") + "</div>" +
        '<div class="vl ' + tone(r.v) + '">' + valFn(r) + "</div></div>";
    }).join("") + "</div>";
  }
  function table(cols, rows, onRow) {
    return '<table class="spd-t"><thead><tr>' + cols.map(function (c) { return '<th class="' + (c.r ? "r" : "") + '"' + (c.t ? ' title="' + esc(c.t) + '"' : "") + ">" + esc(c.h) + "</th>"; }).join("") +
      "</tr></thead><tbody>" + rows.map(function (r) {
        return '<tr class="' + (onRow && onRow(r) ? "on" : "") + '">' + cols.map(function (c) { var v = c.v(r); return '<td class="' + (c.r ? "r " : "") + (c.cls ? c.cls(r) : "") + (c.nm ? " nm" : "") + '"' + (c.nm ? ' title="' + esc(v) + '"' : "") + ">" + (c.html ? v : esc(v)) + "</td>"; }).join("") + "</tr>";
      }).join("") + "</tbody></table>";
  }
  function card(title, sub, body, cls) {
    return '<div class="spd-card ' + (cls || "") + '"><h3><span>' + esc(title) + '</span>' + (/class="spd-t"/.test(body) ? '<button type="button" class="spd-xl" title="Download this table as an Excel file (.xlsx)">&#x2913; Excel</button>' : "") + '</h3><div class="sub">' + sub + "</div>" + body + "</div>";
  }
  function avgCol(h, k) { return { h: h, r: 1, t: "vs 12-month average; underlined = beyond the 25% gap threshold", v: function (r) { return P(r[k]); }, cls: function (r) { return tone(r[k]) + " " + far(r[k]); } }; }
  function exactAuto(rows) {   // the view's AUTO vs BGT % columns are whole numbers
    rows.forEach(function (r) {
      if (n(r.AUTO_SALE_V) !== null) r.AUTO_VS_BGT_SALE_V_PCT = pct(r.AUTO_SALE_V, r.SALE_V);
      if (n(r.AUTO_SALE_Q_K) !== null) r.AUTO_VS_BGT_SALE_Q_PCT = pct(r.AUTO_SALE_Q_K, r.SALE_Q_K);
    });
    return rows;
  }

  // ---------- build ----------
  var state = { month: null };
  function totals(lv) {
    return lv === "MRDC" ? rowsAll([f("LEVEL", "MRDC"), f("GRP_LEVEL", "TOTAL")])
      : rowsAll([f("LEVEL", "MRST"), f("GRP_LEVEL", "RDC")]).then(function (rs) { return agg(rs, function (r) { return r.MONTH; }); });
  }
  function load(S, month) {
    var M = f("MONTH", month), LV = f("LEVEL", S.lv), MRST = f("LEVEL", "MRST"), st = S.lv === "MRST";
    var none = Promise.resolve([]);
    return Promise.all([
      totals(S.lv),
      st ? rowsAll([MRST, f("GRP_LEVEL", "RDC x DIV"), M]).then(function (rs) { return agg(rs, function (r) { return r.DIV; }); }) : rowsAll([LV, f("GRP_LEVEL", "DIV"), M]),
      st ? rowsAll([MRST, f("GRP_LEVEL", "RDC x MAJ CAT"), M], 20).then(function (rs) { return agg(rs, function (r) { return r.MAJ_CAT; }); }) : rowsAll([LV, f("GRP_LEVEL", "MAJ CAT"), M], 10),
      st ? rowsAll([MRST, f("GRP_LEVEL", "STATE"), M]) : none,
      st ? rowsAll([MRST, f("GRP_LEVEL", "RDC"), M]) : none,
      st ? rowsAll([MRST, f("GRP_LEVEL", "TOTAL"), M], 10) : none
    ]);
  }
  // official GAP flags (FLAG_SALE / _DISP / _STK) - the view sets them only at the base grain of each LEVEL
  // (MRDC x MAJ CAT, MRST x store x MAJ CAT), so this KPI follows LEVEL; slow ~6 s at MRST, filled in after the rest
  function loadFlags(box, S, month) {
    var g = "MAJ CAT", base = [f("LEVEL", S.lv), f("GRP_LEVEL", g), f("MONTH", month)], key = selKey();
    Promise.all([count(base), count(base.concat([f("FLAG_SALE", "GAP")])), count(base.concat([f("FLAG_DISP", "GAP")])), count(base.concat([f("FLAG_STK", "GAP")]))])
      .then(function (c) {
        var el = box.querySelector("#spd-flags"); if (!el || state.month !== month || selKey() !== key) return;
        var tot = c[0] || 1;
        el.querySelector(".v").innerHTML = fmt(c[1]) + " / " + fmt(c[2]) + " / " + fmt(c[3]);
        el.querySelector(".s").innerHTML = "sale / display / stock rows flagged GAP vs their 12M avg · " +
          fmt(c[1] / tot * 100, 1) + "% / " + fmt(c[2] / tot * 100, 1) + "% / " + fmt(c[3] / tot * 100, 1) + "% of " + fmt(c[0]) + " " + esc(S.lv + " × " + gLabel(S.lv, g)) + " rows (GAP flags exist only at this grain)";
      }).catch(function () { var el = box.querySelector("#spd-flags"); if (el) el.querySelector(".s").textContent = "could not load the counts"; });
  }
  // "By <GROUP BY>" table (top 50 by BGT sale value)
  function groupCols(lv, g) {
    var cols = [];
    if (lv === "MRDC" && g === "TOTAL") cols.push({ h: "LEVEL", v: function () { return "COMPANY"; } });
    if (lv === "MRST" && /^(TOTAL|DIV|SUB DIV|MAJ CAT)$/.test(g)) cols.push({ h: "STORE", nm: 1, v: function (r) { return (r.ST_CD || "") + " " + (r.ST_NM || ""); } }, { h: "STATE", v: function (r) { return r.STATE || ""; } });
    if (/^STATE/.test(g)) cols.push({ h: "STATE", v: function (r) { return r.STATE || ""; } });
    if (/^RDC/.test(g)) cols.push({ h: "RDC", v: function (r) { return r.RDC || ""; } });
    if (/DIV|MAJ CAT/.test(g)) cols.push({ h: "DIV", v: function (r) { return r.DIV || ""; } });
    if (/SUB DIV/.test(g)) cols.push({ h: "SUB DIV", v: function (r) { return r.SUB_DIV || ""; } });
    if (/MAJ CAT/.test(g)) cols.push({ h: "MAJ CAT", nm: 1, v: function (r) { return r.MAJ_CAT || ""; } });
    return cols.concat([
      { h: "BGT SALE V", r: 1, v: function (r) { return Lp(r.SALE_V); } },
      { h: "AUTO vs BGT", r: 1, v: function (r) { return P(r.AUTO_VS_BGT_SALE_V_PCT); }, cls: function (r) { return tone(r.AUTO_VS_BGT_SALE_V_PCT); } },
      { h: "SALE Q", r: 1, v: function (r) { return K(r.SALE_Q_K); } },
      { h: "DISP Q", r: 1, v: function (r) { return K(r.DISP_Q_K); } },
      { h: "STK Q", r: 1, v: function (r) { return K(r.STK_Q_K); } },
      { h: "COVER", r: 1, v: function (r) { return C(cov(r.STK_Q_K, r.SALE_Q_K)); } },
      avgCol("SALE %", "SALE_VS_AVG_PCT"), avgCol("DISP %", "DISP_VS_AVG_PCT"), avgCol("STK %", "STK_VS_AVG_PCT")]);
  }
  function loadGroup(box, S, month) {
    var el = box.querySelector("#spd-grp"); if (!el) return;
    if (!S.g) { el.innerHTML = card("By GROUP BY", "", '<div class="spd-msg">Pick a GROUP BY above (or on the Data tab) to list its rows here.</div>', "wide"); return; }
    var key = selKey(), nm = gLabel(S.lv, S.g);
    el.innerHTML = card("By " + nm + " – " + month, "loading…", '<div class="spd-sk" style="height:160px"></div>', "wide");
    topRows([f("LEVEL", S.lv), f("GRP_LEVEL", S.g), f("MONTH", month)], 50, "SALE_V").then(function (t) {
      if (state.month !== month || selKey() !== key || !document.contains(el)) return;
      var rows = exactAuto(t.rows);
      el.innerHTML = card("By " + nm + " – " + month, S.lv + " × " + esc(nm) + " · " + (t.total > rows.length ? "top " + rows.length + " of " + fmt(t.total) + " rows" : fmt(t.total) + " rows") +
        " by BGT sale value · % = vs 12-month average · the Data tab lists every row", '<div class="spd-scroll">' + table(groupCols(S.lv, S.g), rows) + "</div>", "wide");
    }).catch(function () { el.innerHTML = card("By " + nm, "", '<div class="spd-msg">Could not load these rows.</div>', "wide"); });
  }
  function mergeStates(st) {
    return agg(st, function (r) { var k = String(r.STATE || "").trim().toUpperCase(); r.STATE = k; return k; });
  }
  function render(box, S, month, d) {
    var co = exactAuto(d[0].slice().sort(function (a, b) { return monKey(a.MONTH) - monKey(b.MONTH); })), div = exactAuto(d[1]), mj = exactAuto(d[2]);
    var isST = S.lv === "MRST", st = isST ? exactAuto(mergeStates(d[3])) : [], rdc = d[4], sto = exactAuto(d[5]);
    var lvTxt = isST ? "MRST · store plan summed" : "MRDC · company plan";
    var c = co.filter(function (r) { return r.MONTH === month; })[0];
    if (!c) { box.querySelector(".spd-body").innerHTML = '<div class="spd-msg">No data for ' + esc(month) + ".</div>"; return; }
    var hasAuto = n(c.AUTO_SALE_V) !== null, hasAct = n(c.ACT_SALE_V) !== null;
    var cover = cov(c.STK_Q_K, c.SALE_Q_K);

    // KPIs
    var k = '<div class="spd-kpis">' +
      kpi("BGT sale (plan)", Lp(c.SALE_V), K(c.SALE_Q_K) + " qty · " + P(c.SALE_VS_AVG_PCT) + " vs 12M avg", "var(--s1)") +
      kpi("AUTO sale", hasAuto ? Lp(c.AUTO_SALE_V) : "—", hasAuto ? "<span class='" + tone(c.AUTO_VS_BGT_SALE_V_PCT) + "'>" + P(c.AUTO_VS_BGT_SALE_V_PCT) + "</span> vs BGT (" + L(c.AUTO_VS_BGT_SALE_V_GAP) + ") · qty " + K(c.AUTO_SALE_Q_K) : "no approved AUTO run for this month", "#5B9BD5", hasAuto ? tone(c.AUTO_VS_BGT_SALE_V_PCT) : "") +
      (hasAct ? kpi("Actual sale (till date)", Lp(c.ACT_SALE_V), "qty " + K(c.ACT_SALE_Q_K) + " · " + fmt(n(c.ACT_SALE_V) / n(c.SALE_V) * 100) + "% of BGT", "#7aa2ff") : "") +
      kpi("Display", K(c.DISP_Q_K), Lp(c.DISP_V) + " · <span class='" + tone(c.DISP_VS_AVG_PCT) + "'>" + P(c.DISP_VS_AVG_PCT) + "</span> vs 12M avg", "var(--s2)") +
      kpi("Stock", K(c.STK_Q_K), Lp(c.STK_V) + " · <span class='" + tone(c.STK_VS_AVG_PCT) + "'>" + P(c.STK_VS_AVG_PCT) + "</span> vs 12M avg", "var(--s3)") +
      kpi("Stock cover", C(cover), "stock ÷ BGT sale qty of " + esc(month), "#8b95a5") +
      kpi("Season " + esc(c.CAL_SSN || ""), K(c.CAL_SSN_TOT_SALE_Q_K), "BGT sale qty of the season (" + esc(c.CAL_SSN_MONTHS || "") + ") · avg " + K(c.CAL_SSN_AVG_SALE_Q_K) + "/month", "#FFC000") +
      kpi(gLabel(S.lv, "MAJ CAT") + " gap flags", "…", "loading counts…", "#e5484d", "", "spd-flags") +
      "</div>";

    // insights
    var ins = [];
    ins.push("<b>" + esc(month) + "</b> plan (" + lvTxt + "): BGT sale " + K(c.SALE_Q_K) + " (" + Lp(c.SALE_V) + "), display " + K(c.DISP_Q_K) + ", stock " + K(c.STK_Q_K) + " → stock cover <b>" + C(cover) + "</b>.");
    if (hasAuto) ins.push("AUTO sale is <b class='" + tone(c.AUTO_VS_BGT_SALE_V_PCT) + "'>" + P(c.AUTO_VS_BGT_SALE_V_PCT) + "</b> vs BGT in value (" + L(c.AUTO_VS_BGT_SALE_V_GAP) + ") and " + P(c.AUTO_VS_BGT_SALE_Q_PCT) + " in qty (" + Kg(c.AUTO_VS_BGT_SALE_Q_GAP_K) + ").");
    var autoMs = co.filter(function (r) { return n(r.AUTO_SALE_V) !== null; }).map(function (r) { return monShort(r.MONTH); });
    if (autoMs.length) ins.push("AUTO runs exist for " + autoMs.length + " month" + (autoMs.length > 1 ? "s" : "") + " (" + autoMs.join(", ") + "); later months show BGT only.");
    var pk = function (kk) { var a = co.filter(function (r) { return n(r[kk]) !== null; }); return a.length ? a.reduce(function (x, y) { return +y[kk] > +x[kk] ? y : x; }) : null; };
    var pS = pk("SALE_Q_K"), pD = pk("DISP_Q_K"), pT = pk("STK_Q_K");
    if (pS && pD && pT) ins.push("Peak months – sale <b>" + esc(monShort(pS.MONTH)) + "</b> (" + K(pS.SALE_Q_K) + "), display <b>" + esc(monShort(pD.MONTH)) + "</b> (" + K(pD.DISP_Q_K) + "), stock <b>" + esc(monShort(pT.MONTH)) + "</b> (" + K(pT.STK_Q_K) + ").");
    var farM = co.filter(function (r) { return [r.SALE_VS_AVG_PCT, r.DISP_VS_AVG_PCT, r.STK_VS_AVG_PCT].some(function (x) { return far(x); }); });
    if (farM.length) ins.push("Months beyond ±25% of the 12M avg: " + farM.map(function (r) {
      var p = []; if (far(r.SALE_VS_AVG_PCT)) p.push("sale " + P(r.SALE_VS_AVG_PCT)); if (far(r.DISP_VS_AVG_PCT)) p.push("display " + P(r.DISP_VS_AVG_PCT)); if (far(r.STK_VS_AVG_PCT)) p.push("stock " + P(r.STK_VS_AVG_PCT));
      return "<b>" + esc(monShort(r.MONTH)) + "</b> (" + p.join(", ") + ")";
    }).join("; ") + ".");
    if (hasAuto) {
      var dNeg = div.filter(function (r) { return n(r.AUTO_VS_BGT_SALE_V_GAP) < 0; }).sort(function (a, b) { return a.AUTO_VS_BGT_SALE_V_GAP - b.AUTO_VS_BGT_SALE_V_GAP; });
      if (dNeg.length) ins.push("AUTO below BGT most in " + dNeg.slice(0, 3).map(function (r) { return "<b>" + esc(r.DIV) + "</b> (" + L(r.AUTO_VS_BGT_SALE_V_GAP) + ", " + P(r.AUTO_VS_BGT_SALE_V_PCT) + ")"; }).join(", ") + ".");
    }
    var dCov = div.filter(function (r) { return n(r.SALE_Q_K) > 0; }).map(function (r) { return { r: r, c: cov(r.STK_Q_K, r.SALE_Q_K) }; }).sort(function (a, b) { return b.c - a.c; });
    if (dCov.length > 1) ins.push("Stock cover by division: highest <b>" + esc(dCov[0].r.DIV) + "</b> " + C(dCov[0].c) + ", lowest <b>" + esc(dCov[dCov.length - 1].r.DIV) + "</b> " + C(dCov[dCov.length - 1].c) + ".");
    var mjF = { s: 0, d: 0, t: 0 }; mj.forEach(function (r) { if (far(r.SALE_VS_AVG_PCT)) mjF.s++; if (far(r.DISP_VS_AVG_PCT)) mjF.d++; if (far(r.STK_VS_AVG_PCT)) mjF.t++; });
    ins.push("MAJ CATs beyond ±25% of their 12M avg: sale <b>" + fmt(mjF.s) + "</b>, display <b>" + fmt(mjF.d) + "</b>, stock <b>" + fmt(mjF.t) + "</b> of " + fmt(mj.length) + ".");
    var stS = st.filter(function (r) { return r.SALE_Q_K > 0 && n(r.SALE_VS_AVG_PCT) !== null; }).sort(function (a, b) { return a.SALE_VS_AVG_PCT - b.SALE_VS_AVG_PCT; });
    if (stS.length > 1) ins.push("By state, sale vs 12M avg ranges from <b>" + esc(stS[0].STATE) + "</b> " + P(stS[0].SALE_VS_AVG_PCT) + " to <b>" + esc(stS[stS.length - 1].STATE) + "</b> " + P(stS[stS.length - 1].SALE_VS_AVG_PCT) + ".");
    var insH = card("Key insights", esc(month) + " · " + lvTxt, '<div class="spd-ins"><ul>' + ins.map(function (s) { return "<li>" + s + "</li>"; }).join("") + "</ul></div>");

    // 12-month grouped columns (one axis: qty K)
    var mx = 1; co.forEach(function (r) { mx = Math.max(mx, +r.SALE_Q_K || 0, +r.DISP_Q_K || 0, +r.STK_Q_K || 0); });
    var h = function (v) { return Math.max(1, Math.round((+v || 0) / mx * 190)); };
    var colsH = '<div class="spd-leg"><span><i style="background:var(--s1)"></i>BGT sale</span><span><i style="background:var(--s2)"></i>Display</span><span><i style="background:var(--s3)"></i>Stock</span></div>' +
      '<div class="spd-cols">' + co.map(function (r) {
        var tip = r.MONTH + " · " + (r.CAL_SSN || "") + "\nBGT sale " + K(r.SALE_Q_K) + " (" + P(r.SALE_VS_AVG_PCT) + " vs avg)\nDisplay " + K(r.DISP_Q_K) + " (" + P(r.DISP_VS_AVG_PCT) + ")\nStock " + K(r.STK_Q_K) + " (" + P(r.STK_VS_AVG_PCT) + ")" + (n(r.AUTO_SALE_Q_K) !== null ? "\nAUTO sale " + K(r.AUTO_SALE_Q_K) : "") + "\nclick to open this month";
        return '<div class="spd-mo' + (r.MONTH === month ? " on" : "") + '" data-m="' + esc(r.MONTH) + '" title="' + esc(tip) + '">' +
          '<i style="height:' + h(r.SALE_Q_K) + 'px;background:var(--s1)"></i><i style="height:' + h(r.DISP_Q_K) + 'px;background:var(--s2)"></i><i style="height:' + h(r.STK_Q_K) + 'px;background:var(--s3)"></i></div>';
      }).join("") + '</div><div class="spd-ml">' + co.map(function (r) { return '<div class="' + (r.MONTH === month ? "on" : "") + '">' + esc(monShort(r.MONTH)) + "</div>"; }).join("") + "</div>";
    var chartH = card("12-month plan – qty (K)", lvTxt + " · max " + K(mx) + " · hover a month for numbers, click to switch month", colsH);

    // month table
    var mtH = card("By month", lvTxt + " · BGT = budget plan · cover = stock ÷ BGT sale · % = vs 12-month average", '<div class="spd-scroll">' + table([
      { h: "MONTH", v: function (r) { return r.MONTH; } },
      { h: "SEASON", v: function (r) { return r.CAL_SSN || ""; } },
      { h: "BGT SALE Q", r: 1, v: function (r) { return K(r.SALE_Q_K); } },
      { h: "AUTO SALE Q", r: 1, v: function (r) { return K(r.AUTO_SALE_Q_K); } },
      { h: "AUTO vs BGT V", r: 1, v: function (r) { return P(r.AUTO_VS_BGT_SALE_V_PCT); }, cls: function (r) { return tone(r.AUTO_VS_BGT_SALE_V_PCT); } },
      { h: "DISP Q", r: 1, v: function (r) { return K(r.DISP_Q_K); } },
      { h: "STK Q", r: 1, v: function (r) { return K(r.STK_Q_K); } },
      { h: "COVER", r: 1, v: function (r) { return C(cov(r.STK_Q_K, r.SALE_Q_K)); } },
      avgCol("SALE %", "SALE_VS_AVG_PCT"), avgCol("DISP %", "DISP_VS_AVG_PCT"), avgCol("STK %", "STK_VS_AVG_PCT"),
      { h: "BGT SALE V", r: 1, v: function (r) { return Lp(r.SALE_V); } },
      { h: "STK V", r: 1, v: function (r) { return Lp(r.STK_V); } }
    ], co, function (r) { return r.MONTH === month; }) + "</div>", "wide");

    // division
    var divS = div.slice().sort(function (a, b) { return (+b.SALE_V || 0) - (+a.SALE_V || 0); });
    var divT = card("Division – " + month, lvTxt + " · % = vs 12-month average", '<div class="spd-scroll">' + table([
      { h: "DIV", v: function (r) { return r.DIV; } },
      { h: "BGT SALE V", r: 1, v: function (r) { return Lp(r.SALE_V); } },
      { h: "AUTO vs BGT", r: 1, v: function (r) { return P(r.AUTO_VS_BGT_SALE_V_PCT); }, cls: function (r) { return tone(r.AUTO_VS_BGT_SALE_V_PCT); } },
      { h: "SALE Q", r: 1, v: function (r) { return K(r.SALE_Q_K); } },
      { h: "DISP Q", r: 1, v: function (r) { return K(r.DISP_Q_K); } },
      { h: "STK Q", r: 1, v: function (r) { return K(r.STK_Q_K); } },
      { h: "COVER", r: 1, v: function (r) { return C(cov(r.STK_Q_K, r.SALE_Q_K)); } },
      avgCol("SALE %", "SALE_VS_AVG_PCT"), avgCol("DISP %", "DISP_VS_AVG_PCT"), avgCol("STK %", "STK_VS_AVG_PCT")
    ], divS) + "</div>");
    var divB = hasAuto
      ? card("Division – AUTO vs BGT sale (value)", "AUTO − BGT (lakhs), largest shortfall first · hover a bar for both values",
        bars(div.filter(function (r) { return n(r.AUTO_VS_BGT_SALE_V_GAP) !== null; }).map(function (r) { return { name: r.DIV, v: +r.AUTO_VS_BGT_SALE_V_GAP, p: r.AUTO_VS_BGT_SALE_V_PCT, tip: r.DIV + ": AUTO " + Lp(r.AUTO_SALE_V) + " vs BGT " + Lp(r.SALE_V) }; })
          .sort(function (a, b) { return a.v - b.v; }), function (r) { return L(r.v) + " (" + P(r.p) + ")"; }))
      : card("Division – display vs 12M avg", "% · weakest first (no AUTO run for this month)",
        bars(div.filter(function (r) { return n(r.DISP_VS_AVG_PCT) !== null; }).map(function (r) { return { name: r.DIV, v: +r.DISP_VS_AVG_PCT, tip: r.DIV + ": display " + K(r.DISP_Q_K) + " vs avg " + K(r.AVG12_DISP_Q_K) }; })
          .sort(function (a, b) { return a.v - b.v; }), function (r) { return P(r.v); }));

    // MAJ CAT top 10s
    var mjCols = [
      { h: "MAJ CAT", nm: 1, v: function (r) { return r.MAJ_CAT; } },
      { h: "DIV", v: function (r) { return r.DIV; } },
      { h: "SALE Q", r: 1, v: function (r) { return K(r.SALE_Q_K); } },
      { h: "DISP Q", r: 1, v: function (r) { return K(r.DISP_Q_K); } },
      { h: "STK Q", r: 1, v: function (r) { return K(r.STK_Q_K); } },
      avgCol("SALE %", "SALE_VS_AVG_PCT"), avgCol("DISP %", "DISP_VS_AVG_PCT"), avgCol("STK %", "STK_VS_AVG_PCT")];
    var qg = function (r) { return Math.max(Math.abs((+r.SALE_Q_K || 0) - (+r.AVG12_SALE_Q_K || 0)), Math.abs((+r.DISP_Q_K || 0) - (+r.AVG12_DISP_Q_K || 0)), Math.abs((+r.STK_Q_K || 0) - (+r.AVG12_STK_Q_K || 0))); };
    var big = mj.filter(function (r) { return far(r.SALE_VS_AVG_PCT) || far(r.DISP_VS_AVG_PCT) || far(r.STK_VS_AVG_PCT); }).sort(function (a, b) { return qg(b) - qg(a); }).slice(0, 10);
    var m1 = card("Top 10 MAJ CAT – biggest gap vs 12M avg", lvTxt + " · MAJ CATs beyond ±25% ranked by qty difference from their avg", table(mjCols, big));
    var m2;
    if (hasAuto) {
      var mjA = mj.filter(function (r) { return n(r.AUTO_VS_BGT_SALE_V_GAP) < 0; }).sort(function (a, b) { return a.AUTO_VS_BGT_SALE_V_GAP - b.AUTO_VS_BGT_SALE_V_GAP; }).slice(0, 10);
      m2 = card("Top 10 MAJ CAT – AUTO below BGT", lvTxt + " · by value gap", table([
        { h: "MAJ CAT", nm: 1, v: function (r) { return r.MAJ_CAT; } },
        { h: "DIV", v: function (r) { return r.DIV; } },
        { h: "BGT V", r: 1, v: function (r) { return Lp(r.SALE_V); } },
        { h: "AUTO V", r: 1, v: function (r) { return Lp(r.AUTO_SALE_V); } },
        { h: "GAP V", r: 1, v: function (r) { return L(r.AUTO_VS_BGT_SALE_V_GAP); }, cls: function (r) { return tone(r.AUTO_VS_BGT_SALE_V_GAP); } },
        { h: "%", r: 1, v: function (r) { return P(r.AUTO_VS_BGT_SALE_V_PCT); }, cls: function (r) { return tone(r.AUTO_VS_BGT_SALE_V_PCT); } }], mjA));
    } else {
      var hiCov = mj.filter(function (r) { return (+r.SALE_Q_K || 0) >= 1; }).map(function (r) { r._c = cov(r.STK_Q_K, r.SALE_Q_K); return r; }).sort(function (a, b) { return b._c - a._c; }).slice(0, 10);
      m2 = card("Top 10 MAJ CAT – highest stock cover", lvTxt + " · stock ÷ BGT sale, MAJ CATs with sale ≥ 1 K", table([
        { h: "MAJ CAT", nm: 1, v: function (r) { return r.MAJ_CAT; } }, { h: "DIV", v: function (r) { return r.DIV; } },
        { h: "SALE Q", r: 1, v: function (r) { return K(r.SALE_Q_K); } }, { h: "STK Q", r: 1, v: function (r) { return K(r.STK_Q_K); } },
        { h: "COVER", r: 1, v: function (r) { return C(r._c); } }], hiCov));
    }

    // state / RDC / stores: store rows only exist at MRST
    var stRow = "", stoRow = "";
    if (isST) {
      var stB = card("State – sale vs 12M avg", "BGT sale qty, % vs the state's own 12-month avg · " + stS.length + " states",
        bars(stS.map(function (r) { return { name: r.STATE, v: r.SALE_VS_AVG_PCT, tip: r.STATE + ": sale " + K(r.SALE_Q_K) + " · display " + K(r.DISP_Q_K) + " (" + P(r.DISP_VS_AVG_PCT) + ") · stock " + K(r.STK_Q_K) + " (" + P(r.STK_VS_AVG_PCT) + ")" }; }),
          function (r) { return P(r.v); }, true));
      var stT = card("State & RDC – " + month, "store level summed · % = vs 12-month average", '<div class="spd-scroll">' + table([
        { h: "STATE / RDC", v: function (r) { return r.STATE || ("RDC " + (r.RDC || "")); } },
        { h: "SALE Q", r: 1, v: function (r) { return K(r.SALE_Q_K); } },
        { h: "DISP Q", r: 1, v: function (r) { return K(r.DISP_Q_K); } },
        { h: "STK Q", r: 1, v: function (r) { return K(r.STK_Q_K); } },
        { h: "COVER", r: 1, v: function (r) { return C(cov(r.STK_Q_K, r.SALE_Q_K)); } },
        avgCol("SALE %", "SALE_VS_AVG_PCT"), avgCol("DISP %", "DISP_VS_AVG_PCT"), avgCol("STK %", "STK_VS_AVG_PCT")
      ], rdc.filter(function (r) { return r.RDC && (+r.SALE_Q_K || +r.STK_Q_K); }).map(function (r) { return { RDC: r.RDC, SALE_Q_K: r.SALE_Q_K, DISP_Q_K: r.DISP_Q_K, STK_Q_K: r.STK_Q_K, SALE_VS_AVG_PCT: r.SALE_VS_AVG_PCT, DISP_VS_AVG_PCT: r.DISP_VS_AVG_PCT, STK_VS_AVG_PCT: r.STK_VS_AVG_PCT }; })
        .concat(st.slice().sort(function (a, b) { return b.SALE_Q_K - a.SALE_Q_K; }))) + "</div>");
      var stoCols = [
        { h: "STORE", nm: 1, v: function (r) { return r.ST_CD + " " + (r.ST_NM || ""); } },
        { h: "STATE", v: function (r) { return r.STATE || ""; } },
        { h: "SALE Q", r: 1, v: function (r) { return K(r.SALE_Q_K); } },
        { h: "STK Q", r: 1, v: function (r) { return K(r.STK_Q_K); } },
        { h: "COVER", r: 1, v: function (r) { return C(r._c); } },
        avgCol("SALE %", "SALE_VS_AVG_PCT"), avgCol("STK %", "STK_VS_AVG_PCT")];
      var sv = sto.filter(function (r) { return (+r.SALE_Q_K || 0) > 0.05; }).map(function (r) { r._c = cov(r.STK_Q_K, r.SALE_Q_K); return r; });
      var s1 = card("Top 10 stores – highest stock cover", fmt(sv.length) + " stores with BGT sale · stock ÷ BGT sale", table(stoCols, sv.slice().sort(function (a, b) { return b._c - a._c; }).slice(0, 10)));
      var s2 = card("Top 10 stores – lowest stock cover", "possible shortage for " + esc(month), table(stoCols, sv.slice().sort(function (a, b) { return a._c - b._c; }).slice(0, 10)));
      stRow = '<div class="spd-grid">' + stB + stT + "</div>";
      stoRow = '<div class="spd-grid">' + s1 + s2 + "</div>";
    } else {
      stRow = '<div class="spd-grid">' + card("State / RDC / store sections", "", '<div class="spd-msg">LEVEL MRDC is the company plan – it has no state or store rows. Pick LEVEL MRST to see them.</div>', "wide") + "</div>";
    }

    box.querySelector(".spd-body").innerHTML = k +
      '<div class="spd-grid">' + insH + chartH + "</div>" +
      '<div class="spd-grid" id="spd-grp"></div>' +
      '<div class="spd-grid">' + mtH + "</div>" +
      '<div class="spd-grid">' + divT + divB + "</div>" +
      stRow +
      '<div class="spd-grid">' + m1 + m2 + "</div>" +
      stoRow;
    var mos = box.querySelectorAll(".spd-mo");
    for (var i = 0; i < mos.length; i++) mos[i].addEventListener("click", function () { show(box, this.getAttribute("data-m")); });
    loadGroup(box, S, month);
    loadFlags(box, S, month);
  }
  function show(box, month) {
    state.month = month;
    var S = sel(), key = selKey();
    var chips = box.querySelectorAll(".spd-chip");
    for (var i = 0; i < chips.length; i++) chips[i].classList.toggle("on", chips[i].getAttribute("data-m") === month);
    box.querySelector(".spd-body").innerHTML = '<div class="spd-kpis">' + "<div class='spd-sk'></div>".repeat(7) + '</div><div class="spd-grid"><div class="spd-sk" style="height:260px"></div><div class="spd-sk" style="height:260px"></div></div>';
    load(S, month).then(function (d) { if (state.month === month && selKey() === key && document.contains(box)) render(box, S, month, d); })
      .catch(function () { if (state.month === month) box.querySelector(".spd-body").innerHTML = '<div class="spd-msg">Could not load the dashboard – please try again (Refresh the page).</div>'; });
  }
  function build(tl) {
    var S = sel();
    var box = document.createElement("div"); box.id = "spd"; box.setAttribute("data-fk", selKey());
    var lvOpts = ["MRST", "MRDC"].map(function (v) { return '<option value="' + v + '"' + (v === S.lv ? " selected" : "") + ">" + v + "</option>"; }).join("");
    var gOpts = '<option value=""' + (S.g ? "" : " selected") + ">— pick —</option>" + GROUPS[S.lv].map(function (v) { return '<option value="' + esc(v) + '"' + (v === S.g ? " selected" : "") + ">" + esc(gLabel(S.lv, v)) + "</option>"; }).join("");
    box.innerHTML = '<div class="spd-top"><span class="spd-lab" style="margin-left:0">LEVEL</span><select class="spd-sel" data-k="lv">' + lvOpts + "</select>" +
      '<span class="spd-lab">GROUP BY</span><select class="spd-sel" data-k="g">' + gOpts + "</select>" +
      '<span class="spd-lab">MONTH</span><span class="spd-ms"></span></div>' +
      '<div class="spd-note">LEVEL and GROUP BY are the same filters as on the Data tab · Values in lakhs (L) · Qty in thousands (K) · % vs 12-month avg · red = below, green = above · underlined = beyond ±25%</div><div class="spd-body"></div>';
    box.querySelector("select[data-k=lv]").addEventListener("change", function () {
      var lv = this.value, g = sel().g; setF(lv, GROUPS[lv].indexOf(g) >= 0 ? g : null);
    });
    box.querySelector("select[data-k=g]").addEventListener("change", function () { setF(sel().lv, this.value || null); });
    tl.insertAdjacentElement("afterend", box);
    totals(S.lv).then(function (co) {
      var ms = co.map(function (r) { return r.MONTH; }).filter(function (m, i, a) { return a.indexOf(m) === i; }).sort(function (a, b) { return monKey(a) - monKey(b); });
      var wrap = box.querySelector(".spd-ms");
      ms.forEach(function (m) {
        var b = document.createElement("button"); b.type = "button"; b.className = "spd-chip"; b.textContent = monShort(m); b.setAttribute("data-m", m);
        b.addEventListener("click", function () { show(box, m); });
        wrap.appendChild(b);
      });
      show(box, state.month && ms.indexOf(state.month) >= 0 ? state.month : ms[0]);   // first month = current month
    }).catch(function () { box.querySelector(".spd-body").innerHTML = '<div class="spd-msg">Could not load the dashboard – please try again.</div>'; });
    return box;
  }

  // ---------- tab ----------
  var ACT = "border-bottom:3px solid var(--brand);color:var(--brand);font-weight:700;background:var(--brand-soft);border-radius:6px 6px 0 0;min-height:36px;cursor:pointer";
  var OFF = "border-bottom:3px solid transparent;color:var(--text-2);font-weight:500;background:transparent;border-radius:6px 6px 0 0;min-height:36px;cursor:pointer";
  function setOpen(open) {
    var root = document.documentElement, tab = document.getElementById("spd-tab"), tl = tab && tab.parentElement;
    root.classList.toggle("sp-dash", open);
    try { if (open) sessionStorage.setItem(SK, "1"); else sessionStorage.removeItem(SK); } catch (e) { /* ignore */ }
    if (tab) { tab.setAttribute("style", open ? ACT : OFF); tab.setAttribute("aria-selected", open ? "true" : "false"); }
    if (open && tl && !document.getElementById("spd")) build(tl);
  }
  function ensure() {
    var root = document.documentElement;
    if (!on()) { root.classList.remove("sp-dash"); var o = document.getElementById("spd"); if (o) o.remove(); return; }
    if (!document.getElementById("spd-css")) { var s = document.createElement("style"); s.id = "spd-css"; s.textContent = CSS; document.head.appendChild(s); }
    var tl = document.querySelector("main#main [role=tablist]"); if (!tl) return;
    var tab = document.getElementById("spd-tab");
    if (!tab || tab.parentElement !== tl) {
      if (tab) tab.remove();
      var ref = tl.querySelector("[role=tab]");
      tab = document.createElement("button"); tab.type = "button"; tab.id = "spd-tab"; tab.setAttribute("role", "tab");
      tab.className = ref ? ref.className : "px-3 py-1.5 -mb-px whitespace-nowrap"; tab.textContent = "Dashboard";
      tab.setAttribute("style", OFF);
      tab.addEventListener("click", function () { setOpen(true); });
      tl.appendChild(tab);
      tl.addEventListener("click", function (e) { var t = e.target.closest && e.target.closest("[role=tab]"); if (t && t.id !== "spd-tab") setOpen(false); });
      var want = false; try { want = sessionStorage.getItem(SK) === "1"; } catch (e) { /* ignore */ }
      if (want) setOpen(true);
    }
    var box = document.getElementById("spd");
    // LEVEL / GROUP BY changed (here or on the Data tab) -> rebuild for the new filter
    if (box && box.getAttribute("data-fk") !== selKey()) {
      box.remove(); box = null;
      if (root.classList.contains("sp-dash")) box = build(tl);
    }
    if (box && box.previousElementSibling !== tl) tl.insertAdjacentElement("afterend", box);
  }

  /* ---------- pd5: "Excel" button on every table card (.xlsx built in the browser, same builder as pulse-drill.js) ---------- */
  var CRC = (function () { var t = new Uint32Array(256); for (var i = 0; i < 256; i++) { var c = i; for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[i] = c >>> 0; } return t; })();
  function crc32(b) { var c = 0xFFFFFFFF; for (var i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }
  function zip(files) {
    var enc = new TextEncoder(), parts = [], central = [], off = 0;
    function u16(v) { return [v & 255, (v >>> 8) & 255]; }
    function u32(v) { return [v & 255, (v >>> 8) & 255, (v >>> 16) & 255, (v >>> 24) & 255]; }
    files.forEach(function (fl) {
      var nm = enc.encode(fl.name), data = enc.encode(fl.text), crc = crc32(data), sz = data.length;
      var head = [].concat(u32(0x04034b50), u16(20), u16(0x0800), u16(0), u16(0), u16(0x21), u32(crc), u32(sz), u32(sz), u16(nm.length), u16(0));
      parts.push(new Uint8Array(head), nm, data);
      central.push(new Uint8Array([].concat(u32(0x02014b50), u16(20), u16(20), u16(0x0800), u16(0), u16(0), u16(0x21), u32(crc), u32(sz), u32(sz),
        u16(nm.length), u16(0), u16(0), u16(0), u16(0), u32(0), u32(off))), nm);
      off += head.length + nm.length + sz;
    });
    var cd = 0; central.forEach(function (q) { cd += q.length; });
    var end = new Uint8Array([].concat(u32(0x06054b50), u16(0), u16(0), u16(files.length), u16(files.length), u32(cd), u32(off), u16(0)));
    return new Blob(parts.concat(central, [end]), { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  }
  function xe(s) { return String(s).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function xcol(i) { var s = ""; i++; while (i > 0) { var m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = Math.floor((i - 1) / 26); } return s; }
  function xcell(ref, v, style) {
    if (v === null || v === undefined || v === "") return "";
    if (typeof v === "number") return '<c r="' + ref + '" s="' + (style || 2) + '"><v>' + v + "</v></c>";
    return '<c r="' + ref + '" t="inlineStr"' + (style ? ' s="' + style + '"' : "") + '><is><t xml:space="preserve">' + xe(v) + "</t></is></c>";
  }
  var UNIT = { K: " (K)", L: " (L)", "%": " (%)", m: " (months)" };
  function parseCell(t) {   // "1,234 K" / "+12%" / "−3.5 L" / "4.2 m" / "—" -> { v, u }
    t = String(t || "").trim();
    if (t === "—" || t === "") return { v: null, u: null };
    var a = /^([+\u2212-]?)([\d,]+(?:\.\d+)?)\s*(K|L|m|%)?$/.exec(t);
    if (!a) return { v: t, u: null };
    var v = +a[2].replace(/,/g, ""); if (a[1] === "-" || a[1] === "\u2212") v = -v;
    return { v: v, u: a[3] || "" };
  }
  function tableXlsx(card) {
    var t = card.querySelector("table.spd-t"); if (!t) return null;
    var title = (card.querySelector("h3 span") || card.querySelector("h3")).textContent.trim();
    var sub = (card.querySelector(".sub") || {}).textContent || "";
    var heads = [].map.call(t.tHead.rows[0].cells, function (c) { return c.textContent.trim(); });
    var rows = [].map.call(t.tBodies[0].rows, function (r) { return [].map.call(r.cells, function (c) { return parseCell(c.textContent); }); });
    heads = heads.map(function (h, i) { var u = null; rows.some(function (r) { if (r[i] && r[i].u !== null) { u = r[i].u; return true; } return false; }); return h + (u && UNIT[u] ? UNIT[u] : ""); });
    var nc = heads.length, last = xcol(nc - 1), x = [];
    x.push('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
      '<sheetViews><sheetView workbookViewId="0"><pane ySplit="3" topLeftCell="A4" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>');
    heads.forEach(function (h, i) { x.push('<col min="' + (i + 1) + '" max="' + (i + 1) + '" width="' + Math.max(12, Math.min(40, h.length + 4)) + '" customWidth="1"/>'); });
    x.push('</cols><sheetData><row r="1">' + xcell("A1", title, 3) + '</row><row r="2">' + xcell("A2", sub, 0) + "</row>");
    x.push('<row r="3">' + heads.map(function (h, i) { return xcell(xcol(i) + "3", h, 1); }).join("") + "</row>");
    rows.forEach(function (r, j) {
      var rn = j + 4;
      x.push('<row r="' + rn + '">' + r.map(function (c, i) { return xcell(xcol(i) + rn, c.v, typeof c.v === "number" ? 2 : 4); }).join("") + "</row>");
    });
    x.push('</sheetData><autoFilter ref="A3:' + last + (rows.length + 3) + '"/></worksheet>');
    var H = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
    return zip([
      { name: "[Content_Types].xml", text: H + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>' },
      { name: "_rels/.rels", text: H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>' },
      { name: "xl/workbook.xml", text: H + '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="TABLE" sheetId="1" r:id="rId1"/></sheets><definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">TABLE!$A$3:$' + last + "$" + (rows.length + 3) + "</definedName></definedNames></workbook>" },
      { name: "xl/_rels/workbook.xml.rels", text: H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>' },
      { name: "xl/styles.xml", text: H + '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="1"><numFmt numFmtId="165" formatCode="#,##0.##;[Red]-#,##0.##"/></numFmts>' +
        '<fonts count="3"><font><sz val="10"/><name val="Calibri"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font><font><b/><sz val="12"/><name val="Calibri"/></font></fonts>' +
        '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF1E3A8A"/><bgColor indexed="64"/></patternFill></fill></fills>' +
        '<borders count="2"><border/><border><left style="thin"><color rgb="FFBFBFBF"/></left><right style="thin"><color rgb="FFBFBFBF"/></right><top style="thin"><color rgb="FFBFBFBF"/></top><bottom style="thin"><color rgb="FFBFBFBF"/></bottom></border></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>' +
        '<cellXfs count="5"><xf/><xf fontId="1" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>' +
        '<xf numFmtId="165" borderId="1" applyNumberFormat="1" applyBorder="1"/><xf fontId="2" applyFont="1"/><xf borderId="1" applyBorder="1"/></cellXfs>' +
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>' },
      { name: "xl/worksheets/sheet1.xml", text: x.join("") }
    ]);
  }
  document.addEventListener("click", function (e) {
    var b = e.target && e.target.closest && e.target.closest("#spd .spd-xl"); if (!b) return;
    e.preventDefault();
    try {
      var card = b.closest(".spd-card"), blob = tableXlsx(card); if (!blob) return;
      var s = sel(), nm = (card.querySelector("h3 span") || {}).textContent || "TABLE";
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = ("ROLLING MONTH PLAN - " + nm + " - " + s.lv + (s.g ? " " + s.g : "")).replace(/[\\\/:*?"<>|]+/g, " ").replace(/\s+/g, " ").trim().slice(0, 120) + ".xlsx";
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000);
    } catch (err) { console.log("[plandash] excel: " + (err && err.message)); }
  });
  var tm = null;
  new MutationObserver(function () { if (!tm) tm = setTimeout(function () { tm = null; ensure(); }, 150); })
    .observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", function () { setTimeout(ensure, 50); });
  ensure();
})();
