/* Retail Head Dashboard (/retail-head). Data: GET /api/v1/retail-head/sales (store rows in the caller's scope, store x season
   rows, festival tags) and GET /api/v1/retail-head/range?from=&to= (any date range: Custom period, Custom LY dates, the Annual
   Sale Plan period, the two Store Sale Comparison ranges). Filters, periods, Top/Bottom lists are computed here.
   Tabs = SECTIONS: Sales, Annual Sale Plan (budget vs LYSP only), Store Sale Comparison (picked stores, current vs any LY dates). */
(function () {
  "use strict";
  // Same light / dark choice as the V2Pulse web app (it stores "light" | "dark"; absent = follow the system).
  try { var th = localStorage.getItem("pulse.theme"); if (th === "light" || th === "dark") document.documentElement.setAttribute("data-theme", th); } catch (e) {}
  var $ = function (s) { return document.querySelector(s); };
  var STORES = [], SEASONS = [], META = {};
  var F = { zone: "all", region: "all", cluster: "all", state: "all", store: "all", type: "all" };   // type: all | old | new
  var U = "lakh";                      // amount unit: lakh | cr
  var P = "MTD";                       // TD | MTD | QTD (financial quarter) | MC (last closed month) | YTD (financial year) | CUS (custom dates)
  var CMP = "lysp";                    // compare with: lysp (festival-aligned LYSP) | custom (LY dates picked by the user)
  var SCALE = true;                    // custom LY range of a different length: scale LY to the current period's days
  var CYR = null, LYR = null;          // {from, to} of the custom period / the custom LY dates
  var QN = null;                       // Quarter period: financial quarter of this FY shown (1 Apr-Jun, 2 Jul-Sep, 3 Oct-Dec, 4 Jan-Mar)
  var EP = "MTD";                      // effective field prefix: a preset period, or X (computed for custom dates)
  var RANGE = {}, OPEN = {};           // range API results by "from|to"; store opening dates seen in them
  var XI = null;                       // info on the computed comparison: cy/ly dates, days, scale
  var FIRST = "2025-04-01";            // sales history starts here
  var tab = "sales";                   // sales | plan (Annual Sale Plan) | cmp (Store Sale Comparison)
  // Annual Sale Plan tab: budget vs LYSP only (no actual sale). Period FY | Q (quarter PLQ) | M (month PLM "YYYY-MM") | CUS (PLR)
  var PLP = "FY", PLQ = null, PLM = null, PLR = null, PLI = null;
  var PLANP = [["FY", "Full year"], ["Q", "Quarter"], ["M", "Month"], ["CUS", "Custom"]];
  // Store Sale Comparison tab: stores picked by festival tag / zone / store, sale on two date ranges.
  var FEST = {};                       // store -> [festival tag codes]
  var FESTS = [["DIWALI", "Diwali"], ["D_PUJA", "Durga Puja"], ["CHHAT", "Chhath"], ["EID", "Eid"], ["B_EID", "Bakrid"],
    ["HOLI", "Holi"], ["UGADI", "Ugadi"], ["G_PUJA", "Ganesh Puja"], ["S_PUJA", "Saraswati Puja"], ["P_ASTHMI", "Prathamastami"],
    ["PONGAL", "Pongal"], ["RAJJO", "Raja"], ["BIHU", "Bihu"], ["CHAITRO", "Chaitra"]];
  var C = { cy: null, ly: null, scale: true, fest: [], zones: [], stores: [], lvl: "store", sort: "cy", dir: -1, q: "" };
  var CI = null;                       // comparison data: {cy, ly maps, cyDays, lyDays, sc}
  var B = {};                          // per-block UI state: lvl, mode, n, season
  var LEVELS = [["store", "Store"], ["cluster", "Cluster"], ["region", "Region"], ["zone", "Zone"], ["state", "State"]];
  var PERIODS = [["TD", "TD"], ["MTD", "MTD"], ["QTD", "Quarter"], ["MC", "Month Close"], ["YTD", "YTD"], ["CUS", "Custom"]];
  var UNITS = [["lakh", "Lakh"], ["cr", "Cr"]];
  var TYPES = [["all", "All"], ["old", "Old"], ["new", "New"]];
  var CMPS = [["lysp", "LYSP (festival dates)"], ["custom", "Custom LY dates"]];
  var KEYMAP = { store: "STORE_CODE", cluster: "CLUSTER", region: "REGION", zone: "ZONE", state: "STATE" };
  // Growth / De-growth Analysis tab: stores of the period split by sale vs LYSP; the chosen group (all growth stores,
  // all de-growth stores, or one store) is posted to /api/v1/retail-head/growth for the major category / grid / fabric
  // breakdown; /growth/ai asks Claude for action points on the same figures.
  var GA = { mode: "growth", store: "all", n: 10, side: {}, grid: "SEG", fab: "FAB", view: { grid: "val", fab: "val" }, data: null, key: "", ai: {}, busy: false, err: "" };
  var GRIDS = [["SEG", "Range segment"], ["FIT", "Fit"], ["MRP", "MRP band"], ["VND", "Vendor"]];
  var FABS = [["FAB", "Fabric (MVGR)"], ["WVE", "Weave"]];
  var SEGNAME = { E: "E · Economy", V: "V · Value", P: "P · Premium", SP: "SP · Super premium" };

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function num(v) { var n = Number(v); return Number.isFinite(n) ? n : 0; }
  var fmtN = function (v) { return Math.round(v).toLocaleString("en-IN"); };
  function ds(s) { return s ? String(s).slice(0, 10) : ""; }
  function fmtD(s) {
    if (!s) return "—";
    var d = new Date(ds(s) + "T00:00:00");
    return isNaN(d) ? String(s) : d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
  }
  function fmtM(s) {
    if (!s) return "";
    var d = new Date(ds(s) + "T00:00:00");
    return isNaN(d) ? "" : d.toLocaleDateString("en-GB", { month: "short", year: "numeric" });
  }
  function shiftYear(s, n) { var d = new Date(ds(s) + "T00:00:00Z"); d.setUTCFullYear(d.getUTCFullYear() + n); return d.toISOString().slice(0, 10); }
  // Financial quarters of the current FY. The running quarter uses the snapshot QTD columns; a closed quarter is
  // read through the range API (full quarter); a quarter that has not started yet cannot be picked.
  function curQ() { var m = Number(ds(META.as_of).slice(5, 7)); return m >= 4 ? Math.floor((m - 4) / 3) + 1 : 4; }
  function qRange(n) {
    var y = Number(ds(META.fy_start).slice(0, 4)), m = 4 + 3 * (n - 1);
    if (m > 12) { m -= 12; y += 1; }
    var from = y + "-" + String(m).padStart(2, "0") + "-01";
    var end = new Date(Date.UTC(y, m + 2, 0)).toISOString().slice(0, 10);   // last day of the quarter's third month
    return { from: from, to: n === curQ() ? ds(META.as_of) : end };
  }
  function qFull(n) { var q = qRange(n); return { from: q.from, to: lastDay(shiftMonth(q.from, 2)) }; }
  function shiftMonth(s, n) { var y = Number(s.slice(0, 4)), m = Number(s.slice(5, 7)) - 1 + n; y += Math.floor(m / 12); m = ((m % 12) + 12) % 12; return y + "-" + String(m + 1).padStart(2, "0") + "-01"; }
  function lastDay(s) { var y = Number(s.slice(0, 4)), m = Number(s.slice(5, 7)); return new Date(Date.UTC(y, m, 0)).toISOString().slice(0, 10); }
  function fyEnd() { return (Number(ds(META.fy_start).slice(0, 4)) + 1) + "-03-31"; }
  function qClosed() { return P === "QTD" && QN !== curQ(); }
  function qLabel(n) {
    var y = Number(ds(META.fy_start).slice(0, 4));
    return "Q" + n + " FY" + String(y).slice(2) + "-" + String(y + 1).slice(2);
  }
  var QTRS = [[1, "Q1 Apr–Jun"], [2, "Q2 Jul–Sep"], [3, "Q3 Oct–Dec"], [4, "Q4 Jan–Mar"]];
  function days(r) { return Math.round((new Date(r.to + "T00:00:00Z") - new Date(r.from + "T00:00:00Z")) / 864e5) + 1; }
  function fmtVal(b, v) {
    if (!Number.isFinite(v)) return "—";
    if (b.fmt === "gpct") return (v >= 0 ? "▲ " : "▼ ") + (v * 100).toFixed(1) + "%";
    if (b.fmt === "amt") return U === "cr"
      ? v.toLocaleString("en-IN", { minimumFractionDigits: v >= 100 ? 1 : 2, maximumFractionDigits: v >= 100 ? 1 : 2 }) + " Cr"
      : v.toLocaleString("en-IN", { maximumFractionDigits: v >= 100 ? 0 : 1 }) + " lakh";
    return fmtN(v);
  }

  /* ---------- period fields ---------- */
  function fld(r, f) { return num(r[(tab === "plan" ? "PL" : EP) + "_" + f]); }
  function ssFlag(r) {   // old (same) store for the period
    if (tab === "plan") return num(r.SS_PL) === 1;
    var v = EP === "X" ? r.SS_X : EP === "MC" ? r.SS_MC : EP === "YTD" ? r.SS_YTD : EP === "QTD" ? r.SS_QTD : r.SS_MTD;
    return num(v) === 1;
  }
  function lyName() { return CMP === "custom" ? "LY (custom dates)" : "LYSP"; }
  function agg(rows) {
    var a = { n: rows.length, sale: 0, lysp: 0, gm: 0, lyspgm: 0, bgt: 0, area: 0, lyarea: 0 };
    rows.forEach(function (r) {
      a.sale += fld(r, "SALE"); a.lysp += fld(r, "LYSP"); a.gm += fld(r, "GM"); a.lyspgm += fld(r, "LYSP_GM"); a.bgt += fld(r, "BGT");
      a.area += num(r.AREA_SQFT); a.lyarea += num(r.LY_AREA_SQFT);
    });
    return a;
  }
  // GM growth as in the MIS RXL summary: GM per sq ft (this year's area) vs LYSP GM per sq ft (last year's area).
  // With all store types MIS also counts the last-year area of stores with no sale or LY sale in the period (stores
  // closed since), so those rows are added here, for GM growth only, with their last-year area alone.
  function gmRows(rows) {
    if (F.type !== "all") return rows;
    var have = new Set(rows.map(function (r) { return r.STORE_CODE; }));
    return rows.concat(STORES.filter(function (s) { return !have.has(s.STORE_CODE) && match(s) && num(s.LY_AREA_SQFT) > 0; })
      .map(function (s) { return { STORE_CODE: s.STORE_CODE, ZONE: s.ZONE, REGION: s.REGION, CLUSTER: s.CLUSTER, STATE: s.STATE, LY_AREA_SQFT: s.LY_AREA_SQFT }; }));
  }
  function calc(b, a) {
    if (!a || !a.n) return NaN;
    var unit = U === "cr" ? 1e7 : 1e5;
    if (b.k === "sale") return a.sale / unit;
    if (b.k === "bgt") return a.bgt ? a.bgt / unit : NaN;
    if (b.k === "lysale") return a.lysp / unit;
    if (b.k === "growth") return a.lysp ? a.sale / a.lysp - 1 : NaN;
    if (b.k === "gmgrowth") return a.lyspgm && a.area && a.lyarea ? (a.gm / a.area) / (a.lyspgm / a.lyarea) - 1 : NaN;
    return NaN;
  }

  /* ---------- custom dates ---------- */
  function presetDates(p) {
    if (p === "TD") return { from: ds(META.as_of), to: ds(META.as_of) };
    if (p === "MTD") return { from: ds(META.month_start), to: ds(META.as_of) };
    if (p === "QTD") return QN && QN !== curQ() ? qRange(QN) : { from: ds(META.qtr_start), to: ds(META.as_of) };
    if (p === "MC") return { from: ds(META.last_month_start), to: ds(META.last_month_end) };
    if (p === "YTD") return { from: ds(META.fy_start), to: ds(META.as_of) };
    return CYR;
  }
  function getJSON(url) {
    return fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (r.status === 401) { location.href = "/"; throw new Error("Please sign in."); }
      if (r.status === 403) throw new Error("You do not have access to the Retail Head Dashboard.");
      if (!r.ok) return r.text().then(function (t) { var m = t; try { var j = JSON.parse(t); m = j.detail || j.title || t; } catch (e) {} throw new Error(m || ("HTTP " + r.status)); });
      return r.json();
    });
  }
  function getRange(r) {
    var key = r.from + "|" + r.to;
    if (RANGE[key]) return Promise.resolve(RANGE[key]);
    return getJSON("/api/v1/retail-head/range?from=" + encodeURIComponent(r.from) + "&to=" + encodeURIComponent(r.to)).then(function (j) {
      var rows = (j.data && j.data.stores) || [];
      var have = new Set(STORES.map(function (s) { return s.STORE_CODE; }));
      rows.forEach(function (x) {
        if (x.OPENING_DATE) OPEN[x.STORE_CODE] = ds(x.OPENING_DATE);
        if (!have.has(x.STORE_CODE)) {   // a store outside the preset periods (closed since, e.g.): add it with its attributes
          STORES.push({ STORE_CODE: x.STORE_CODE, STORE_NAME: x.STORE_NAME || x.STORE_CODE, ZONE: x.ZONE, REGION: x.REGION, CLUSTER: x.CLUSTER, STATE: x.STATE,
                        AREA_SQFT: x.AREA_SQFT, LY_AREA_SQFT: x.LY_AREA_SQFT });
          have.add(x.STORE_CODE);
        }
      });
      var m = new Map(rows.map(function (x) { return [x.STORE_CODE, x]; }));
      RANGE[key] = m;
      return m;
    });
  }
  // Presets compared with LYSP use the snapshot columns as they are. Otherwise build the X_ columns: the current
  // period's sale / GM (preset columns, or the custom range) against LYSP (festival-aligned) or the custom LY range.
  function recompute() {
    var useRange = P === "CUS" || qClosed();
    if (!useRange && CMP === "lysp") { EP = P; XI = null; return Promise.resolve(); }
    var cy = presetDates(P);
    var jobs = [useRange ? getRange(cy) : Promise.resolve(null), CMP === "custom" ? getRange(LYR) : Promise.resolve(null)];
    return Promise.all(jobs).then(function (res) {
      var cyMap = res[0], lyMap = res[1];
      var cyDays = days(cy), lyDays = lyMap ? days(LYR) : cyDays;
      var sc = lyMap && SCALE && lyDays !== cyDays ? cyDays / lyDays : 1;
      var lyStart = lyMap ? LYR.from : shiftYear(cy.from, -1);
      STORES.forEach(function (s) {
        var c = cyMap ? cyMap.get(s.STORE_CODE) : null;
        s.X_SALE = cyMap ? num(c && c.SALE) : num(s[P + "_SALE"]);
        s.X_GM = cyMap ? num(c && c.GM) : num(s[P + "_GM"]);
        s.X_BGT = cyMap ? num(c && c.BGT) : num(s[P + "_BGT"]);
        if (lyMap) {
          var l = lyMap.get(s.STORE_CODE);
          s.X_LYSP = num(l && l.SALE) * sc; s.X_LYSP_GM = num(l && l.GM) * sc;
        } else {
          s.X_LYSP = cyMap ? num(c && c.LYSP) : num(s[P + "_LYSP"]);
          s.X_LYSP_GM = cyMap ? num(c && c.LYSP_GM) : num(s[P + "_LYSP_GM"]);
        }
        var od = OPEN[s.STORE_CODE];
        s.SS_X = s.X_LYSP > 0 && (!od || od < lyStart) ? 1 : 0;
      });
      EP = "X";
      XI = { cy: cy, ly: lyMap ? LYR : null, cyDays: cyDays, lyDays: lyDays, sc: sc };
    });
  }
  function refresh() {
    var msg = function (t) { var m = $("#cmpmsg"); if (m) m.textContent = t; };
    msg("Loading…");
    (tab === "plan" ? loadPlan() : tab === "cmp" ? loadCmp() : recompute())
      .then(function () { buildFilters(); render(); msg(""); })
      .catch(function (err) { msg(err.message || String(err)); });
  }

  /* ---------- Annual Sale Plan: budget vs LYSP over a FY / quarter / month / custom dates (future days included) ---------- */
  function planRange() {
    if (PLP === "Q") return qFull(PLQ);
    if (PLP === "M") return { from: PLM + "-01", to: lastDay(PLM + "-01") };
    if (PLP === "CUS") return PLR;
    return { from: ds(META.fy_start), to: fyEnd() };
  }
  function planText() {
    var r = PLI || planRange(), y = Number(ds(META.fy_start).slice(0, 4)), fy = "FY" + String(y).slice(2) + "-" + String(y + 1).slice(2);
    var t = PLP === "FY" ? "Full year " + fy : PLP === "Q" ? qLabel(PLQ) : PLP === "M" ? "Month " + fmtM(r.from) : "Custom";
    return t + " " + fmtD(r.from) + " – " + fmtD(r.to) + " · Budget vs LYSP (festival dates)";
  }
  function loadPlan() {
    var r = planRange();
    return getRange(r).then(function (m) {
      var lyStart = shiftYear(r.from, -1);
      STORES.forEach(function (s) {
        var c = m.get(s.STORE_CODE);
        s.PL_SALE = s.PL_BGT = num(c && c.BGT); s.PL_LYSP = num(c && c.LYSP); s.PL_GM = 0; s.PL_LYSP_GM = 0;
        var od = OPEN[s.STORE_CODE];
        s.SS_PL = s.PL_LYSP > 0 && (!od || od < lyStart) ? 1 : 0;
      });
      PLI = r;
    });
  }

  /* ---------- Store Sale Comparison: picked stores, sale on a current range vs any LY range ---------- */
  function loadCmp() {
    return Promise.all([getRange(C.cy), getRange(C.ly)]).then(function (res) {
      var cyDays = days(C.cy), lyDays = days(C.ly);
      CI = { cy: res[0], ly: res[1], cyDays: cyDays, lyDays: lyDays, sc: C.scale && cyDays !== lyDays ? cyDays / lyDays : 1 };
    });
  }
  function cmpPicked(s, skip) {   // store matches the festival / zone / store picks (skip: ignore that pick, for its own list)
    return (skip === "fest" || !C.fest.length || (FEST[s.STORE_CODE] || []).some(function (f) { return C.fest.indexOf(f) >= 0; })) &&
      (skip === "zones" || !C.zones.length || C.zones.indexOf(s.ZONE) >= 0) &&
      (skip === "stores" || !C.stores.length || C.stores.indexOf(s.STORE_CODE) >= 0);
  }
  function cmpRows() {
    if (!CI) return [];
    return STORES.filter(function (s) { return cmpPicked(s); }).map(function (s) {
      var c = CI.cy.get(s.STORE_CODE), l = CI.ly.get(s.STORE_CODE);
      return { s: s, cy: num(c && c.SALE), ly: num(l && l.SALE) * CI.sc };
    }).filter(function (x) { return x.cy !== 0 || x.ly !== 0; });
  }
  function msHTML(id, label, opts, picked, search) {   // multi-select dropdown with checkboxes
    var summ = picked.length ? picked.length + " selected" : "All";
    return '<label>' + esc(label) + '<details class="ms" id="ms-' + id + '"><summary>' + esc(summ) + "</summary><div class=\"pop\">" +
      (search ? '<input type="search" class="msq" data-ms="' + id + '" placeholder="Search store code or name" value="' + esc(C.q) + '">' : "") +
      '<div class="acts"><button type="button" class="lnk" data-act="msall" data-ms="' + id + '">Select shown</button>' +
      '<button type="button" class="lnk" data-act="msnone" data-ms="' + id + '">Clear</button></div>' +
      opts.map(function (o) {
        return '<label class="opt" data-txt="' + esc((o[0] + " " + o[1]).toLowerCase()) + '"><input type="checkbox" data-ms="' + id + '" value="' + esc(o[0]) + '"' +
          (picked.indexOf(o[0]) >= 0 ? " checked" : "") + "> " + esc(o[1]) + (o[2] != null ? ' <span class="cnt">' + o[2] + "</span>" : "") + "</label>";
      }).join("") + "</div></details></label>";
  }
  function buildCmpFilters() {
    var open = Array.from(document.querySelectorAll("details.ms[open]")).map(function (d) { return d.id; });
    var pool = STORES.filter(function (s) { return active(s) || (CI && (CI.cy.has(s.STORE_CODE) || CI.ly.has(s.STORE_CODE))); });
    var fs = FESTS.map(function (f) {
      return [f[0], f[1], pool.filter(function (s) { return cmpPicked(s, "fest") && (FEST[s.STORE_CODE] || []).indexOf(f[0]) >= 0; }).length];
    }).filter(function (f) { return f[2] > 0 || C.fest.indexOf(f[0]) >= 0; });
    var zs = uniq(pool.filter(function (s) { return cmpPicked(s, "zones"); }).map(function (s) { return s.ZONE; })).map(function (z) {
      return [z, z, pool.filter(function (s) { return s.ZONE === z && cmpPicked(s, "zones"); }).length];
    });
    var ss = pool.filter(function (s) { return cmpPicked(s, "stores") || C.stores.indexOf(s.STORE_CODE) >= 0; })
      .sort(function (a, b) { return a.STORE_CODE.localeCompare(b.STORE_CODE, "en", { numeric: true }); })
      .map(function (s) { return [s.STORE_CODE, s.STORE_CODE + " · " + s.STORE_NAME]; });
    $("#filters").innerHTML = msHTML("fest", "Festival tagged", fs, C.fest) + msHTML("zones", "Zone", zs, C.zones) +
      msHTML("stores", "Stores", ss, C.stores, true) +
      '<div class="period">Show by' + seg("cmplvl", "cmplvl", LEVELS, C.lvl) + "</div>";
    open.forEach(function (id) { var d = document.getElementById(id); if (d) d.open = true; });
    msFilter();
    var asof = ds(META.as_of);
    $("#cmp").innerHTML = '<span class="lbl">Current</span>' + dateInput("ccf", "From", C.cy.from, FIRST, asof) + dateInput("cct", "To", C.cy.to, FIRST, asof) +
      '<span class="lbl">LY (any dates)</span>' + dateInput("clf", "From", C.ly.from, FIRST, asof) + dateInput("clt", "To", C.ly.to, FIRST, asof) +
      seg("cscale", "cscale", [["1", "Scale to same days"], ["0", "Totals"]], C.scale ? "1" : "0") +
      '<button type="button" class="apply" data-act="capply">Apply</button><span class="note" id="cmpmsg"></span>';
  }
  function msFilter() {   // store search box: hide non-matching options without rebuilding the list
    var q = (C.q || "").trim().toLowerCase();
    document.querySelectorAll("#ms-stores label.opt").forEach(function (l) { l.hidden = !!q && l.dataset.txt.indexOf(q) < 0; });
  }
  function kpiBox(l, txt, sub, cls) {
    return '<div class="kpi' + (cls || "") + '"><div class="l">' + esc(l) + '</div><div class="v' + (cls || "") + '">' + esc(txt) + "</div>" +
      (sub ? '<div class="s">' + esc(sub) + "</div>" : "") + "</div>";
  }
  function renderCmp() {
    var rows = cmpRows(), unit = U === "cr" ? 1e7 : 1e5, AMT = { fmt: "amt" }, PCT = { fmt: "gpct" };
    var cy = 0, ly = 0; rows.forEach(function (x) { cy += x.cy; ly += x.ly; });
    var g = ly ? cy / ly - 1 : NaN, tone = Number.isFinite(g) ? (g < 0 ? " neg" : " pos") : "";
    var picks = [C.fest.length ? C.fest.map(function (f) { return (FESTS.find(function (x) { return x[0] === f; }) || [f, f])[1]; }).join(" / ") + " stores" : "",
      C.zones.length ? C.zones.join(", ") : "", C.stores.length ? C.stores.length + " picked stores" : ""].filter(Boolean).join(" · ") || "All stores";
    $("#sub").textContent = "Store Sale Comparison · " + picks + " · Current " + fmtD(C.cy.from) + " – " + fmtD(C.cy.to) + " (" + (CI ? CI.cyDays : "") + " days) vs LY " +
      fmtD(C.ly.from) + " – " + fmtD(C.ly.to) + " (" + (CI ? CI.lyDays : "") + " days" + (CI && CI.sc !== 1 ? ", LY scaled to " + CI.cyDays + " days" : "") + ") · Stores: " + rows.length;
    var unitL = " (" + (U === "cr" ? "Cr" : "lakh") + ")";
    $("#kpis").innerHTML =
      kpiBox("Stores", fmtN(rows.length), rows.filter(function (x) { return !x.ly; }).length + " without LY sale") +
      kpiBox("Current Sale" + unitL, fmtVal(AMT, cy / unit), fmtD(C.cy.from) + " – " + fmtD(C.cy.to)) +
      kpiBox("LY Sale" + unitL, fmtVal(AMT, ly / unit), fmtD(C.ly.from) + " – " + fmtD(C.ly.to) + (CI && CI.sc !== 1 ? " · scaled" : "")) +
      kpiBox("Growth", fmtVal(PCT, g), "current vs LY", tone) +
      kpiBox("Sale per day" + unitL, CI ? fmtVal(AMT, cy / unit / CI.cyDays) : "—", CI ? "LY " + fmtVal(AMT, ly / unit / CI.cyDays) + " per day" : "") +
      kpiBox("Growth Stores", fmtN(rows.filter(function (x) { return x.ly > 0 && x.cy > x.ly; }).length), "current above LY") +
      kpiBox("De-growth Stores", fmtN(rows.filter(function (x) { return x.ly > 0 && x.cy <= x.ly; }).length), "current at or below LY");
    // table by the chosen level
    var col = KEYMAP[C.lvl], m = new Map();
    rows.forEach(function (x) {
      var k = x.s[col];
      if (!m.has(k)) m.set(k, { name: C.lvl === "store" ? x.s.STORE_CODE + " · " + x.s.STORE_NAME : k, n: 0, cy: 0, ly: 0,
        fest: C.lvl === "store" ? (FEST[x.s.STORE_CODE] || []).map(function (f) { return (FESTS.find(function (z) { return z[0] === f; }) || [f, f])[1]; }).join(", ") : "" });
      var e = m.get(k); e.n++; e.cy += x.cy; e.ly += x.ly;
    });
    var items = Array.from(m.values()).map(function (e) { e.g = e.ly ? e.cy / e.ly - 1 : NaN; e.d = e.cy - e.ly; return e; });
    var key = C.sort, dir = C.dir;
    items.sort(function (a, b) {
      var x = key === "name" ? a.name : a[key === "growth" ? "g" : key], y = key === "name" ? b.name : b[key === "growth" ? "g" : key];
      if (key === "name") return dir * String(x).localeCompare(String(y), "en", { numeric: true });
      var fx = Number.isFinite(x), fy = Number.isFinite(y);
      if (!fx || !fy) return fx === fy ? 0 : fx ? -1 : 1;   // no LY: last
      return dir * (x - y);
    });
    var th = function (k, t) { return '<th data-act="csort" data-v="' + k + '"' + (C.sort === k ? ' aria-sort="' + (C.dir > 0 ? "ascending" : "descending") + '"' : "") + ">" + esc(t) + (C.sort === k ? (C.dir > 0 ? " ▲" : " ▼") : "") + "</th>"; };
    var cell = function (v, f) { return f === "g" ? '<td class="' + (Number.isFinite(v) ? (v < 0 ? "neg" : "pos") : "") + '">' + fmtVal(PCT, v) + "</td>" : "<td>" + fmtVal(AMT, v / unit) + "</td>"; };
    var lvlName = (LEVELS.find(function (l) { return l[0] === C.lvl; }) || [0, "Store"])[1];
    var html = '<section class="card wide"><h2>Sale comparison by ' + esc(lvlName.toLowerCase()) + '</h2><div class="ctrl"><button type="button" class="lnk" data-act="ccsv">Download CSV</button></div>' +
      '<div class="tblwrap"><table class="cmpt"><thead><tr>' + th("name", lvlName) + (C.lvl === "store" ? "<th>Festivals</th>" : th("n", "Stores")) +
      th("cy", "Current") + th("ly", "LY") + th("growth", "Growth") + th("d", "Difference") + "</tr></thead><tbody>" +
      '<tr class="tot"><td>Total</td><td>' + (C.lvl === "store" ? "" : fmtN(rows.length)) + "</td>" + cell(cy) + cell(ly) + cell(g, "g") + cell(cy - ly) + "</tr>" +
      items.map(function (e) {
        return "<tr><td>" + esc(e.name) + "</td><td" + (C.lvl === "store" ? ' class="fest"' : "") + ">" + (C.lvl === "store" ? esc(e.fest) : fmtN(e.n)) + "</td>" +
          cell(e.cy) + cell(e.ly) + cell(e.g, "g") + cell(e.d) + "</tr>";
      }).join("") + "</tbody></table></div>" + (items.length ? "" : '<div class="note">No store sold in these dates with these picks.</div>') + "</section>";
    $("#blocks").innerHTML = html;
    CI && (CI.items = items, CI.lvlName = lvlName);
  }
  function cmpCSV() {
    if (!CI || !CI.items) return;
    // 08-Dec-2026 security: CSV formula injection - text cells starting = + - @ TAB CR get a leading ' (numbers untouched)
    var q = function (v) { v = String(v == null ? "" : v); if (/^[=+\-@\t\r]/.test(v) && !/^[-+]?\d+(\.\d+)?$/.test(v)) v = "'" + v; return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
    var lines = [[CI.lvlName, C.lvl === "store" ? "Festivals" : "Stores", "Current sale (Rs)", "LY sale (Rs)", "Growth %", "Difference (Rs)"].join(",")];
    CI.items.forEach(function (e) {
      lines.push([q(e.name), q(C.lvl === "store" ? e.fest : e.n), Math.round(e.cy), Math.round(e.ly), Number.isFinite(e.g) ? (e.g * 100).toFixed(2) : "", Math.round(e.d)].join(","));
    });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([lines.join("\r\n")], { type: "text/csv" }));
    a.download = "store-sale-comparison_" + C.cy.from + "_" + C.cy.to + "_vs_" + C.ly.from + "_" + C.ly.to + ".csv";
    document.body.appendChild(a); a.click(); a.remove();
  }

  /* ---------- Sections (tabs) ---------- */
  var SECTIONS = [
    { id: "sales", label: "Sales",
      kpis: [
        { l: "Total Sales", k: "sale", fmt: "amt" },
        { l: "Budget Sale", k: "bgt", fmt: "amt",
          subf: function (a) { return a.bgt ? "Achievement " + (a.sale / a.bgt * 100).toFixed(1) + "%" : "no budget for these days"; },
          tone: function (a) { return a.bgt ? (a.sale >= a.bgt ? " pos" : " neg") : ""; } },
        { l: "LY Sale", k: "lysale", fmt: "amt", subf: function () { return CMP === "custom" ? "LY on the dates you picked" : "LYSP (festival dates)"; } },
        { l: "Company Growth", k: "growth", fmt: "gpct", sub: "vs LYSP" },
        { l: "Same Store Growth", k: "growth", fmt: "gpct", ss: true, sub: "old stores vs LYSP" },
        { l: "GM Growth", k: "gmgrowth", fmt: "gpct", sub: "GM per sq ft vs LYSP (MIS basis)" },
        { l: "Growth Stores", count: function (r) { return fld(r, "LYSP") > 0 && fld(r, "SALE") > fld(r, "LYSP"); } },
        { l: "De-growth Stores", count: function (r) { return fld(r, "LYSP") > 0 && fld(r, "SALE") <= fld(r, "LYSP"); } },
        { l: "New Stores", sub: "no LYSP · not in growth counts", count: function (r) { return !(fld(r, "LYSP") > 0); } }
      ],
      blocks: [
        { t: "Sales Growth / De-growth %", k: "growth", fmt: "gpct" },
        { t: "Sales Value", k: "sale", fmt: "amt" },
        { t: "Same Store Growth %", k: "growth", fmt: "gpct", ss: true },
        { t: "GM Growth % (per sq ft)", k: "gmgrowth", fmt: "gpct" },
        { t: "Company Season-wise Sales Growth", src: "season", fmt: "gpct" },
        { t: "State-wise Season Sales Growth", src: "stateSeason", fmt: "gpct" }
      ] },
    // Budget vs last year only: "SALE" fields of this tab carry the budget (PL_SALE), "LYSP" the festival-aligned LY sale.
    { id: "plan", label: "Annual Sale Plan",
      kpis: [
        { l: "Budget Sale", k: "sale", fmt: "amt", subf: function () { var r = PLI || planRange(); return "plan for " + days(r) + " days"; } },
        { l: "LY Sale", k: "lysale", fmt: "amt", subf: function () { return "LYSP (festival dates)"; } },
        { l: "Planned Growth", k: "growth", fmt: "gpct", subf: function () { return "budget vs LYSP"; } },
        { l: "Same Store Planned Growth", k: "growth", fmt: "gpct", ss: true, subf: function () { return "old stores: budget vs LYSP"; } },
        { l: "Growth Stores", subf: function () { return "budget above LYSP"; }, count: function (r) { return fld(r, "LYSP") > 0 && fld(r, "SALE") > fld(r, "LYSP"); } },
        { l: "De-growth Stores", subf: function () { return "budget at or below LYSP"; }, count: function (r) { return fld(r, "LYSP") > 0 && fld(r, "SALE") <= fld(r, "LYSP"); } },
        { l: "New Stores", subf: function () { return "no LYSP · not in growth counts"; }, count: function (r) { return !(fld(r, "LYSP") > 0); } }
      ],
      blocks: [
        { t: "Planned Growth / De-growth %", k: "growth", fmt: "gpct" },
        { t: "Budget Value", k: "sale", fmt: "amt" },
        { t: "Same Store Planned Growth %", k: "growth", fmt: "gpct", ss: true },
        { t: "LY Sale Value (LYSP)", k: "lysale", fmt: "amt" }
      ] },
    { id: "cmp", label: "Store Sale Comparison" },
    { id: "ga", label: "Growth/De-Growth Analysis" }
  ];

  /* ---------- Growth / De-growth Analysis ---------- */
  function gaGroups() {   // stores of the period under the filters, split like the Sales tab counts
    var rows = filtered(), g = [], d = [], nw = [];
    rows.forEach(function (r) {
      var s = fld(r, "SALE"), l = fld(r, "LYSP");
      if (!(l > 0)) nw.push(r); else if (s > l) g.push(r); else d.push(r);
    });
    var gr = function (r) { return fld(r, "SALE") / fld(r, "LYSP") - 1; };
    g.sort(function (a, b) { return gr(b) - gr(a); });
    d.sort(function (a, b) { return gr(a) - gr(b); });
    return { all: rows, growth: g, degrowth: d, nw: nw, gr: gr };
  }
  function gaPicked(G) {
    var list = G[GA.mode];
    if (GA.store !== "all") {
      var one = list.filter(function (r) { return r.STORE_CODE === GA.store; });
      if (one.length) return one;
      GA.store = "all";
    }
    return list;
  }
  function gaLabel(G, picked) {
    if (GA.store !== "all" && picked.length === 1) return storeLabel(picked[0].STORE_CODE) + " (" + (GA.mode === "growth" ? "growth" : "de-growth") + " store)";
    return "all " + picked.length + " " + (GA.mode === "growth" ? "growth" : "de-growth") + " stores" + (filterText() ? " · " + filterText() : "");
  }
  function filterText() {
    return ["zone", "region", "cluster", "state"].filter(function (k) { return F[k] !== "all"; }).map(function (k) { return F[k]; })
      .concat(F.store !== "all" ? [F.store] : []).concat(F.type !== "all" ? [F.type === "old" ? "old stores" : "new stores"] : []).join(", ");
  }
  function postJSON(url, body) {
    return fetch(url, { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json", Accept: "application/json", "X-CSRF-Token": csrf() }, body: JSON.stringify(body) })
      .then(function (r) {
        if (r.status === 401) { location.href = "/"; throw new Error("Please sign in."); }
        if (!r.ok) return r.text().then(function (t) { var m = t; try { var j = JSON.parse(t); m = j.detail || j.title || t; } catch (e) {} if (typeof m !== "string") m = JSON.stringify(m); throw new Error(m || ("HTTP " + r.status)); });
        return r.json();
      });
  }
  function gaKey(G, picked) { var b = gaBody(G, picked); delete b.label; return JSON.stringify(b); }
  function gaLoad(G, picked) {
    var key = gaKey(G, picked);
    if (!picked.length) { GA.data = null; GA.key = key; GA.err = ""; return; }
    if (GA.key === key && (GA.data || GA.busy)) return;
    GA.key = key; GA.data = null; GA.busy = true; GA.err = "";
    postJSON("/api/v1/retail-head/growth", gaBody(G, picked))
      .then(function (j) { if (GA.key === key) { GA.data = j.data; GA.busy = false; if (tab === "ga") renderGA(); } })
      .catch(function (err) { if (GA.key === key) { GA.busy = false; GA.err = err.message || String(err); if (tab === "ga") renderGA(); } });
  }
  function lakh(v) { var u = U === "cr" ? 1e7 : 1e5; return fmtVal({ fmt: "amt" }, v / u); }
  function sgn(v) { return (v >= 0 ? "+" : "−") + lakh(Math.abs(v)); }
  function pctTxt(cy, ly) { return ly ? (cy / ly - 1 >= 0 ? "+" : "") + ((cy / ly - 1) * 100).toFixed(1) + "%" : "new"; }
  function gaName(dim, n) { return dim === "SEG" ? (SEGNAME[n] || n) : dim === "MRP" && n !== "NA" ? "₹ " + n : n === "NA" ? "Not tagged" : n; }
  function gaCard(id, title, dims, cur, view) {
    var side = GA.side[id] || (GA.mode === "growth" ? "up" : "down");
    var dim = cur, lv = GA.data.levels[dim], byMc = view === "mc" && dim !== "MC";
    var items = (byMc ? lv.by_mc : lv.by_val).filter(function (x) { return side === "up" ? x.d > 0 : x.d < 0; });
    items.sort(function (a, b) { return side === "up" ? b.d - a.d : a.d - b.d; });
    var shown = items.slice(0, GA.n);
    var max = Math.max.apply(null, [1].concat(shown.map(function (x) { return Math.abs(x.d); })));
    var good = side === "up";
    var ctrl = '<div class="ctrl">' + (dims ? seg(id, "ga_dim", dims, dim) : "") +
      seg(id, "ga_side", [["up", "Working well ▲"], ["down", "Not working ▼"]], side) +
      (dims ? seg(id, "ga_view", [["val", "Overall"], ["mc", "Within major category"]], view) : "") + "</div>";
    var body = shown.length ? shown.map(function (x) {
      var nm = (x.mc ? x.mc + " · " : "") + gaName(dim, x.n);
      var w = (Math.abs(x.d) / max * 100).toFixed(1);
      return '<div class="row ga' + (x.d < 0 ? " neg" : " up") + '"><span class="name" title="' + esc(nm) + '">' + esc(nm) +
        '<small>LY ' + esc(lakh(x.ly)) + " → " + esc(lakh(x.cy)) + " · " + esc(pctTxt(x.cy, x.ly)) + (x.lyq ? " · qty " + esc(pctTxt(x.cyq, x.lyq)) : "") + "</small></span>" +
        '<span class="bar"><i data-w="' + w + '"></i></span><span class="val">' + esc(sgn(x.d)) + "</span></div>";
    }).join("") : '<div class="note">' + (good ? "Nothing here grew vs LYSP." : "Nothing here fell vs LYSP.") + "</div>";
    return '<section class="card"><h2>' + esc(title) + ' <span class="hint">' + (good ? "what is working well" : "what is not working") + "</span></h2>" + ctrl +
      '<div class="total">' + esc((byMc ? "Major category × value" : (dims ? (dims.find(function (d) { return d[0] === dim; }) || [0, ""])[1] : "Major category")) +
        " · sorted by change in sale vs LYSP" + (lv.n_val > 80 && !byMc ? " · biggest 40 gains / losses of " + lv.n_val : "")) + "</div>" + body + "</section>";
  }
  function mdLite(t) {   // the AI answer: "- " bullets, **bold**, "Watch:" line
    var lines = String(t || "").split(/\r?\n/), out = [], inList = false;
    lines.forEach(function (l) {
      var s = esc(l.trim()).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
      if (!s) return;
      if (/^[-*•]\s+/.test(l.trim())) { if (!inList) { out.push("<ul>"); inList = true; } out.push("<li>" + s.replace(/^[-*•]\s+/, "") + "</li>"); }
      else { if (inList) { out.push("</ul>"); inList = false; } out.push("<p>" + s + "</p>"); }
    });
    if (inList) out.push("</ul>");
    return out.join("");
  }
  function renderGA() {
    var G = gaGroups(), picked = gaPicked(G), unit = U === "cr" ? " (Cr)" : " (lakh)";
    var sum = function (rs, f) { var t = 0; rs.forEach(function (r) { t += fld(r, f); }); return t; };
    var gs = sum(G.growth, "SALE"), gl = sum(G.growth, "LYSP"), dsl = sum(G.degrowth, "SALE"), dl = sum(G.degrowth, "LYSP");
    var withLy = G.growth.length + G.degrowth.length;
    $("#sub").textContent = "Data as of " + fmtD(META.as_of) + " · " + periodText() + " · Analysing " + gaLabel(G, picked);
    $("#kpis").innerHTML =
      kpiBox("Stores", fmtN(G.all.length), withLy + " with LYSP · " + G.nw.length + " new") +
      kpiBox("Growth Stores", fmtN(G.growth.length), (withLy ? Math.round(G.growth.length / withLy * 100) + "% of stores with LYSP · " : "") + "sale " + pctTxt(gs, gl), " pos") +
      kpiBox("De-growth Stores", fmtN(G.degrowth.length), (withLy ? Math.round(G.degrowth.length / withLy * 100) + "% of stores with LYSP · " : "") + "sale " + pctTxt(dsl, dl), " neg") +
      kpiBox("New Stores", fmtN(G.nw.length), "no LYSP · not analysed") +
      kpiBox("Growth stores: gain" + unit, sgn(gs - gl), "sale vs LYSP") +
      kpiBox("De-growth stores: loss" + unit, sgn(dsl - dl), "sale vs LYSP");
    var html = "";
    if (!picked.length) {
      html = '<div class="card wide"><div class="note">No ' + (GA.mode === "growth" ? "growth" : "de-growth") + " stores under these filters and period.</div></div>";
    } else if (GA.err) {
      html = '<div class="card wide"><div class="note">Could not load the analysis: ' + esc(GA.err) + "</div></div>";
    } else if (!GA.data) {
      html = '<div class="loading">Analysing ' + esc(gaLabel(G, picked)) + "…</div>";
    } else {
      var d = GA.data, t = d.total, aiKey = GA.key, ai = GA.ai[aiKey];
      var head = GA.mode === "growth" ? "What is working well" : "What is not working";
      var tq = t.lyq ? pctTxt(t.cyq, t.lyq) : "—";
      var aspC = t.cyq ? t.cy / t.cyq : 0, aspL = t.lyq ? t.ly / t.lyq : 0;
      $("#kpis").innerHTML +=
        kpiBox("Selected: sale" + unit, lakh(t.cy), "LYSP " + lakh(t.ly) + " · " + pctTxt(t.cy, t.ly), t.cy >= t.ly ? " pos" : " neg") +
        kpiBox("Selected: qty growth", tq, fmtN(t.cyq) + " vs " + fmtN(t.lyq) + " pieces") +
        kpiBox("Selected: price per piece", aspC ? "₹ " + fmtN(aspC) : "—", aspL ? "LYSP ₹ " + fmtN(aspL) + " · " + pctTxt(aspC, aspL) : "");
      html += '<section class="card wide"><h2>' + esc(head) + " · action points</h2>" +
        '<ul class="pts">' + (d.points || []).map(function (p) { return "<li>" + esc(p) + "</li>"; }).join("") + "</ul>" +
        '<div class="aibox">' + (ai && ai.text ? '<div class="aitxt">' + mdLite(ai.text) + '</div><div class="note">AI suggestions by Claude (' + esc(ai.model || "") + ") from the figures on this tab. Check before acting.</div>"
          : ai && ai.err ? '<div class="note">' + esc(ai.err) + "</div>" : "") +
        '<button type="button" class="apply" data-act="ga_ai"' + (ai && ai.busy ? " disabled" : "") + ">" +
        (ai && ai.busy ? "Claude is thinking…" : ai && ai.text ? "Ask again" : (GA.mode === "growth" ? "AI suggestions: sustain and replicate" : "AI suggestions: turnaround plan")) + "</button></div></section>";
      html += gaCard("gamc", "Major category", null, "MC", "val") +
        gaCard("gagrid", "Grid", GRIDS, GA.grid, GA.view.grid) +
        gaCard("gafab", "Fabric", FABS, GA.fab, GA.view.fab);
      if (GA.store === "all") {   // the stores of the group, best / worst first: click one to analyse it alone
        var list = (GA.mode === "growth" ? G.growth : G.degrowth).slice(0, GA.n);
        var mx = Math.max.apply(null, [1e-9].concat(list.map(function (r) { return Math.abs(G.gr(r)); })));
        html += '<section class="card"><h2>' + (GA.mode === "growth" ? "Top growth stores" : "Biggest de-growth stores") + ' <span class="hint">click to analyse one store</span></h2>' +
          '<div class="total">Sale vs LYSP · ' + (GA.mode === "growth" ? G.growth.length : G.degrowth.length) + " stores</div>" +
          list.map(function (r) {
            var g = G.gr(r), nm = storeLabel(r.STORE_CODE);
            return '<div class="row pick' + (g < 0 ? " neg" : " up") + '" data-act="ga_pick" data-v="' + esc(r.STORE_CODE) + '" role="button" tabindex="0"><span class="name" title="' + esc(nm) + '">' + esc(nm) +
              "<small>LYSP " + esc(lakh(fld(r, "LYSP"))) + " → " + esc(lakh(fld(r, "SALE"))) + "</small></span>" +
              '<span class="bar"><i data-w="' + (Math.abs(g) / mx * 100).toFixed(1) + '"></i></span><span class="val">' + esc(fmtVal({ fmt: "gpct" }, g)) + "</span></div>";
          }).join("") + "</section>";
      }
    }
    $("#blocks").innerHTML = html;
    document.querySelectorAll(".bar i[data-w]").forEach(function (el) { el.style.width = el.dataset.w + "%"; });
    gaLoad(G, picked);
  }
  function gaBarHTML() {   // second line of the compare bar on this tab: group + store pick + list length
    var G = gaGroups(), list = G[GA.mode];
    if (GA.store !== "all" && !list.some(function (r) { return r.STORE_CODE === GA.store; })) GA.store = "all";
    var opts = '<option value="all">All ' + list.length + " " + (GA.mode === "growth" ? "growth" : "de-growth") + " stores</option>" +
      list.map(function (r) {
        return '<option value="' + esc(r.STORE_CODE) + '"' + (r.STORE_CODE === GA.store ? " selected" : "") + ">" + esc(storeLabel(r.STORE_CODE) + " (" + fmtVal({ fmt: "gpct" }, G.gr(r)) + ")") + "</option>";
      }).join("");
    return '<span class="lbl">Analyse</span>' +
      seg("gamode", "ga_mode", [["growth", "Growth stores (" + G.growth.length + ")"], ["degrowth", "De-growth stores (" + G.degrowth.length + ")"]], GA.mode) +
      '<label>Store<select id="gastore">' + opts + "</select></label>" +
      '<div class="period">Show' + seg("gan", "ga_n", [[5, "5"], [10, "10"], [20, "20"]], GA.n) + "</div>";
  }
  // Request for the chosen stores: a preset period vs LYSP reads the daily snapshot; a custom period, a closed quarter
  // or custom LY dates send the dates and are computed live.
  function gaBody(G, picked) {
    var b = { period: P, mode: GA.mode, stores: picked.map(function (r) { return r.STORE_CODE; }), label: gaLabel(G, picked) };
    if (P === "CUS" || qClosed() || CMP === "custom") {
      var c = presetDates(P);
      b.date_from = c.from; b.date_to = c.to;
      if (CMP === "custom" && LYR) { b.ly_from = LYR.from; b.ly_to = LYR.to; b.scale = SCALE; }
    }
    return b;
  }

  /* ---------- Filters ---------- */
  function uniq(a) { return Array.from(new Set(a)).sort(function (x, y) { return String(x).localeCompare(String(y), "en", { numeric: true }); }); }
  function match(s, skip) {
    return (skip === "zone" || F.zone === "all" || s.ZONE === F.zone) &&
      (skip === "region" || F.region === "all" || s.REGION === F.region) &&
      (skip === "cluster" || F.cluster === "all" || s.CLUSTER === F.cluster) &&
      (skip === "state" || F.state === "all" || s.STATE === F.state) &&
      (skip === "store" || F.store === "all" || s.STORE_CODE === F.store) &&
      (skip === "type" || F.type === "all" || (F.type === "old") === ssFlag(s));
  }
  // A store counts in a period when it sold or has LY sale in it (closed / not yet open stores drop out).
  function active(r) { return fld(r, "SALE") !== 0 || fld(r, "LYSP") !== 0; }
  function filtered() { return STORES.filter(function (s) { return active(s) && match(s); }); }
  function storeLabel(code) { var s = STORES.find(function (x) { return x.STORE_CODE === code; }); return s ? code + " · " + s.STORE_NAME : code; }

  function dateInput(id, label, val, min, max) {
    return '<label>' + label + '<input type="date" id="' + id + '" value="' + esc(val || "") + '" min="' + esc(min) + '" max="' + esc(max) + '"></label>';
  }
  function buildFilters() {
    $("#unit").innerHTML = seg("unit", "unit", UNITS, U);
    if (tab === "cmp") { buildCmpFilters(); return; }
    // Each list offers the values that exist under the other filters, so the dropdowns cascade.
    var defs = [["zone", "Zone", "ZONE"], ["region", "Region", "REGION"], ["cluster", "Cluster", "CLUSTER"], ["state", "State", "STATE"], ["store", "Store", "STORE_CODE"]];
    var html = defs.map(function (d) {
      var vals = uniq(STORES.filter(function (s) { return active(s) && match(s, d[0]); }).map(function (s) { return s[d[2]]; }));
      if (F[d[0]] !== "all" && vals.indexOf(F[d[0]]) < 0) vals.unshift(F[d[0]]);
      var opts = '<option value="all">All</option>' + vals.map(function (v) {
        var lbl = d[0] === "store" ? storeLabel(v) : v;
        return '<option value="' + esc(v) + '"' + (v === F[d[0]] ? " selected" : "") + ">" + esc(lbl) + "</option>";
      }).join("");
      return '<label>' + d[1] + '<select data-f="' + d[0] + '">' + opts + "</select></label>";
    }).join("");
    html += '<label>Store type<select data-f="type">' + TYPES.map(function (t) {
      return '<option value="' + t[0] + '"' + (t[0] === F.type ? " selected" : "") + ">" + t[1] + "</option>";
    }).join("") + "</select></label>";
    if (tab === "plan") {
      html += '<div class="period">Period' + seg("plp", "plp", PLANP, PLP) + "</div>";
      $("#filters").innerHTML = html;
      var pb = "";
      if (PLP === "Q") pb += '<span class="lbl">Quarter</span>' + seg("plq", "plq", QTRS, PLQ);
      if (PLP === "M") {
        var y0 = Number(ds(META.fy_start).slice(0, 4)), mo = [];
        for (var i = 0; i < 12; i++) { var d = shiftMonth(y0 + "-04-01", i); mo.push('<option value="' + d.slice(0, 7) + '"' + (d.slice(0, 7) === PLM ? " selected" : "") + ">" + esc(fmtM(d)) + "</option>"); }
        pb += '<label>Month<select id="plm">' + mo.join("") + "</select></label>";
      }
      if (PLP === "CUS") pb += '<span class="lbl">Period</span>' + dateInput("plf", "From", PLR.from, FIRST, fyEnd()) + dateInput("plt", "To", PLR.to, FIRST, fyEnd()) +
        '<button type="button" class="apply" data-act="plapply">Apply</button>';
      pb += '<span class="note">Budget (RXL basis) vs LYSP, the festival-aligned last-year sale · no actual sale on this tab</span><span class="note" id="cmpmsg"></span>';
      $("#cmp").innerHTML = pb;
      return;
    }
    html += '<div class="period">Period' + seg("period", "period", PERIODS, P) + "</div>";
    $("#filters").innerHTML = html;
    // Compare bar: custom period dates and the LY comparison (LYSP, or LY dates picked by the user).
    var asof = ds(META.as_of), cb = "";
    if (P === "CUS") cb += '<span class="lbl">Period</span>' + dateInput("cyf", "From", CYR.from, FIRST, asof) + dateInput("cyt", "To", CYR.to, FIRST, asof);
    if (P === "QTD") cb += '<span class="lbl">Quarter</span>' + seg("qtr", "qtr", QTRS.map(function (q) {
      return q[0] > curQ() ? [q[0], q[1], "Not started yet"] : q;
    }), QN);
    cb += '<span class="lbl">Compare with</span>' + seg("cmp", "cmp", CMPS, CMP);
    if (CMP === "custom") {
      cb += dateInput("lyf", "LY from", LYR.from, FIRST, asof) + dateInput("lyt", "LY to", LYR.to, FIRST, asof);
      cb += seg("scale", "scale", [["1", "Scale to same days"], ["0", "Totals"]], SCALE ? "1" : "0");
    }
    if (P === "CUS" || CMP === "custom") cb += '<button type="button" class="apply" data-act="apply">Apply</button>';
    cb += '<span class="note" id="cmpmsg"></span>';
    if (tab === "ga") cb += '<div class="brk"></div>' + gaBarHTML();   // second line: which stores to analyse
    $("#cmp").innerHTML = cb;
  }
  document.addEventListener("click", function (e) {   // a click outside an open multi-select dropdown closes it
    document.querySelectorAll("details.ms[open]").forEach(function (d) { if (!d.contains(e.target)) d.open = false; });
  });
  document.addEventListener("input", function (e) {
    if (e.target.classList && e.target.classList.contains("msq")) { C.q = e.target.value; msFilter(); }
  });
  document.addEventListener("change", function (e) {
    if (e.target.id === "plm") { PLM = e.target.value; refresh(); return; }
    if (e.target.id === "gastore") { GA.store = e.target.value; render(); return; }
    if (e.target.matches && e.target.matches('.ms input[type="checkbox"]')) {
      var id = e.target.dataset.ms, v = e.target.value, list = C[id];
      if (e.target.checked) { if (list.indexOf(v) < 0) list.push(v); } else C[id] = list.filter(function (x) { return x !== v; });
      buildCmpFilters(); renderCmp(); return;
    }
    var s = e.target.closest("select[data-f]");
    if (!s) return;
    F[s.dataset.f] = s.value;
    buildFilters();
    render();
  });

  /* ---------- Rendering ---------- */
  function seg(key, act, opts, cur) {
    return '<div class="seg" role="group">' + opts.map(function (o) {
      return '<button type="button" aria-pressed="' + (String(o[0]) === String(cur)) + '" data-act="' + act + '" data-k="' + esc(key) + '" data-v="' + esc(o[0]) + '"' +
        (o[2] ? ' disabled title="' + esc(o[2]) + '"' : "") + ">" + esc(o[1]) + "</button>";
    }).join("") + "</div>";
  }
  function groups(rows, lvl) {
    var col = KEYMAP[lvl], m = new Map();
    rows.forEach(function (r) { var k = r[col]; if (!m.has(k)) m.set(k, []); m.get(k).push(r); });
    return Array.from(m, function (e) {
      var name = lvl === "store" ? storeLabel(e[0]) : e[0];
      return { key: name, a: agg(e[1]) };
    });
  }
  function kpiHTML(k, rows) {
    var base = k.k === "gmgrowth" ? gmRows(rows) : rows;
    var src = k.ss ? base.filter(ssFlag) : base, v, txt, cls = "", card = "", a = null;
    if (k.count) { v = src.filter(k.count).length; txt = fmtN(v); }
    else {
      a = agg(src); v = calc(k, a); txt = fmtVal(k, v);
      if (k.fmt === "gpct" && Number.isFinite(v)) cls = v < 0 ? " neg" : " pos";
      card = k.tone ? k.tone(a) : cls;
    }
    var sub = k.subf ? k.subf(a || agg(src)) : k.sub ? k.sub.replace(/LYSP/g, CMP === "custom" ? "LY" : "LYSP") : "";
    return '<div class="kpi' + card + '"><div class="l">' + esc(k.l + (k.fmt === "amt" ? " (" + (U === "cr" ? "Cr" : "lakh") + ")" : "")) + '</div><div class="v' + cls + '">' + esc(txt) + "</div>" +
      (sub ? '<div class="s">' + esc(sub) + "</div>" : "") + "</div>";
  }
  function rowHTML(b, x, max) {
    var w = (Math.abs(x.v) / max * 100).toFixed(1);
    return '<div class="row' + (x.v < 0 ? " neg" : b.fmt === "gpct" && x.v > 0 ? " up" : "") + '"><span class="name" title="' + esc(x.name) + '">' + esc(x.name) + "</span>" +
      '<span class="bar"><i data-w="' + w + '"></i></span><span class="val">' + esc(fmtVal(b, x.v)) + "</span></div>";
  }
  function seasonAgg(rs) {
    var a = { n: rs.length, sale: 0, lysp: 0 };
    rs.forEach(function (r) { a.sale += num(r.SSN_SALE_PD); a.lysp += num(r.SSN_LYSP_PD); });
    return a;
  }
  function seasonList() {
    var tot = {};
    SEASONS.forEach(function (r) { tot[r.SEASON] = (tot[r.SEASON] || 0) + num(r.SSN_SALE_PD); });
    return Object.keys(tot).sort(function (x, y) { return tot[y] - tot[x]; });
  }
  function blockHTML(sec, b, i, rows) {
    var key = sec.id + i;
    var st = B[key] || (B[key] = { lvl: b.lvl || "store", mode: "top", n: b.n || 5, season: null });
    var items, label, total, ctrlLevel = "";
    if (b.src === "season" || b.src === "stateSeason") {
      var codes = new Set(rows.map(function (r) { return r.STORE_CODE; }));
      var base = SEASONS.filter(function (r) { return codes.has(r.STORE_CODE); });
      var growth = function (a) { return a.lysp ? a.sale / a.lysp - 1 : NaN; };
      if (b.src === "season") {
        var bySsn = new Map();
        base.forEach(function (r) { if (!bySsn.has(r.SEASON)) bySsn.set(r.SEASON, []); bySsn.get(r.SEASON).push(r); });
        items = Array.from(bySsn, function (e) { return { name: e[0], v: growth(seasonAgg(e[1])) }; });
        label = "All seasons · season to date vs LYSP season";
        total = growth(seasonAgg(base));
      } else {
        var list = seasonList();
        if (!st.season || list.indexOf(st.season) < 0) st.season = list[0] || null;
        var sb = base.filter(function (r) { return r.SEASON === st.season; });
        var state = new Map(STORES.map(function (s) { return [s.STORE_CODE, s.STATE]; }));
        var bySt = new Map();
        sb.forEach(function (r) { var k = state.get(r.STORE_CODE) || "UNMAPPED"; if (!bySt.has(k)) bySt.set(k, []); bySt.get(k).push(r); });
        items = Array.from(bySt, function (e) { return { name: e[0], v: growth(seasonAgg(e[1])) }; });
        label = (st.season || "—") + " · all states";
        total = growth(seasonAgg(sb));
        ctrlLevel = seg(key, "season", list.map(function (s) { return [s, s]; }), st.season);
      }
    } else {
      var base = b.k === "gmgrowth" ? gmRows(rows) : rows;
      var src = b.ss ? base.filter(ssFlag) : base;
      items = groups(src, st.lvl).map(function (g) { return { name: g.key, v: calc(b, g.a) }; });
      label = b.ss ? "Same stores in selected area" : "Selected area";
      total = calc(b, agg(src));
      ctrlLevel = seg(key, "lvl", LEVELS, st.lvl);
    }
    var vals = items.filter(function (x) { return Number.isFinite(x.v); });
    vals.sort(function (x, y) { return st.mode === "top" ? y.v - x.v : x.v - y.v; });
    var shown = vals.slice(0, st.n);
    var max = Math.max.apply(null, [1e-9].concat(shown.map(function (x) { return Math.abs(x.v); })));
    var ctrl = '<div class="ctrl">' + ctrlLevel + seg(key, "mode", [["top", "Top"], ["bottom", "Bottom"]], st.mode) +
      seg(key, "n", [[2, "2"], [5, "5"], [10, "10"], [20, "20"]], st.n) + "</div>";
    var body = shown.length ? shown.map(function (x) { return rowHTML(b, x, max); }).join("") : '<div class="note">No data</div>';
    return '<section class="card"><h2>' + esc(b.t) + "</h2>" + ctrl +
      '<div class="total">' + esc(label) + " · " + esc(fmtVal(b, total)) + "</div>" + body + "</section>";
  }
  function periodText() {
    var t;
    if (P === "TD") t = "TD " + fmtD(META.as_of);
    else if (P === "MTD") t = "MTD " + fmtD(META.month_start) + " – " + fmtD(META.as_of);
    else if (P === "YTD") t = "YTD " + fmtD(META.fy_start) + " – " + fmtD(META.as_of);
    else if (P === "QTD") { var qr = presetDates("QTD"); t = qLabel(QN) + " " + fmtD(qr.from) + " – " + fmtD(qr.to) + (QN === curQ() ? " (to date)" : ""); }
    else if (P === "MC") t = "Month Close " + fmtM(META.last_month_start);
    else t = "Custom " + fmtD(CYR.from) + " – " + fmtD(CYR.to);
    if (XI && XI.ly) {
      t += " vs LY " + fmtD(XI.ly.from) + " – " + fmtD(XI.ly.to) + " (" + XI.lyDays + " vs " + XI.cyDays + " days" +
        (XI.sc !== 1 ? ", LY scaled to " + XI.cyDays + " days" : "") + ")";
    } else t += " vs LYSP (festival dates)";
    return t;
  }
  function render() {
    $("#tabs").innerHTML = SECTIONS.map(function (s) {
      return '<button type="button" class="tab" role="tab" aria-selected="' + (s.id === tab) + '" data-act="tab" data-v="' + s.id + '">' + esc(s.label) + "</button>";
    }).join("");
    foot();
    if (tab === "cmp") { renderCmp(); return; }
    if (tab === "ga") { renderGA(); return; }
    var rows = filtered();
    var sec = SECTIONS.find(function (s) { return s.id === tab; });
    $("#sub").textContent = (tab === "plan" ? "Annual Sale Plan · " + planText() : "Data as of " + fmtD(META.as_of) + " · " + periodText()) +
      " · Stores: " + rows.length + " / " + STORES.filter(active).length;
    $("#kpis").innerHTML = sec.kpis.map(function (k) { return kpiHTML(k, rows); }).join("");
    $("#blocks").innerHTML = sec.blocks.map(function (b, i) { return blockHTML(sec, b, i, rows); }).join("");
    // bar widths via CSSOM (the page CSP may not allow inline style attributes)
    document.querySelectorAll(".bar i[data-w]").forEach(function (el) { el.style.width = el.dataset.w + "%"; });
  }
  function readDates(fid, tid) {
    var f = ($("#" + fid) || {}).value, t = ($("#" + tid) || {}).value;
    if (!f || !t) throw new Error("Pick both dates.");
    if (f > t) throw new Error("The start date must be on or before the end date.");
    if (f < FIRST) throw new Error("Sales history starts on " + fmtD(FIRST) + ".");
    if (t > ds(META.as_of)) throw new Error("Data is available up to " + fmtD(META.as_of) + ".");
    return { from: f, to: t };
  }

  document.addEventListener("click", function (e) {
    var t = e.target.closest("[data-act]");
    if (!t) return;
    var a = t.dataset.act;
    if (a === "tab") { tab = t.dataset.v; buildFilters(); refresh(); return; }
    if (a === "ga_mode") { GA.mode = t.dataset.v; GA.store = "all"; GA.side = {}; buildFilters(); render(); return; }
    if (a === "ga_n") { GA.n = Number(t.dataset.v); buildFilters(); render(); return; }
    if (a === "ga_side") { GA.side[t.dataset.k] = t.dataset.v; render(); return; }
    if (a === "ga_dim") { if (t.dataset.k === "gagrid") GA.grid = t.dataset.v; else GA.fab = t.dataset.v; render(); return; }
    if (a === "ga_view") { GA.view[t.dataset.k === "gagrid" ? "grid" : "fab"] = t.dataset.v; render(); return; }
    if (a === "ga_pick") { GA.store = t.dataset.v; buildFilters(); render(); window.scrollTo({ top: 0, behavior: "smooth" }); return; }
    if (a === "ga_ai") {
      var key = GA.key, G0 = gaGroups(), pk = gaPicked(G0);
      if (!GA.data || !pk.length) return;
      GA.ai[key] = { busy: true };
      render();
      postJSON("/api/v1/retail-head/growth/ai", gaBody(G0, pk))
        .then(function (j) { GA.ai[key] = { text: j.data.text, model: j.data.model }; })
        .catch(function (err) { GA.ai[key] = { err: err.message || String(err) }; })
        .then(function () { if (tab === "ga") render(); });
      return;
    }
    if (a === "plp") {
      PLP = t.dataset.v;
      if (PLP === "CUS" && !PLR) PLR = { from: ds(META.month_start), to: lastDay(ds(META.month_start)) };
      buildFilters(); refresh(); return;
    }
    if (a === "plq") { PLQ = Number(t.dataset.v); buildFilters(); refresh(); return; }
    if (a === "plapply") {
      var pf = ($("#plf") || {}).value, pt = ($("#plt") || {}).value;
      if (!pf || !pt || pf > pt || pf < FIRST || pt > fyEnd()) { $("#cmpmsg").textContent = "Pick dates from " + fmtD(FIRST) + " to " + fmtD(fyEnd()) + ", start on or before end."; return; }
      if (days({ from: pf, to: pt }) > 400) { $("#cmpmsg").textContent = "Pick up to 400 days."; return; }
      PLR = { from: pf, to: pt }; buildFilters(); refresh(); return;
    }
    if (a === "cmplvl") { C.lvl = t.dataset.v; buildFilters(); renderCmp(); return; }
    if (a === "cscale") { C.scale = t.dataset.v === "1"; buildFilters(); refresh(); return; }
    if (a === "csort") { var sk = t.dataset.v; if (C.sort === sk) C.dir = -C.dir; else { C.sort = sk; C.dir = sk === "name" ? 1 : -1; } renderCmp(); return; }
    if (a === "ccsv") { cmpCSV(); return; }
    if (a === "msall" || a === "msnone") {
      var id = t.dataset.ms;
      if (a === "msnone") C[id] = [];
      else document.querySelectorAll('#ms-' + id + ' label.opt:not([hidden]) input').forEach(function (cb) { if (C[id].indexOf(cb.value) < 0) C[id].push(cb.value); });
      buildCmpFilters(); renderCmp(); return;
    }
    if (a === "capply") {
      try {
        var ncy = readDates("ccf", "cct"), nly = readDates("clf", "clt");
        if (days(ncy) > 400 || days(nly) > 400) throw new Error("Pick up to 400 days.");
        C.cy = ncy; C.ly = nly;
      } catch (err) { $("#cmpmsg").textContent = err.message; return; }
      buildFilters(); refresh(); return;
    }
    if (a === "unit") { U = t.dataset.v; buildFilters(); render(); return; }
    if (a === "period") {   // Old / New follows the period; custom LY dates restart from the new period a year back
      P = t.dataset.v;
      if (P === "QTD" && !QN) QN = curQ();
      if (P === "CUS" && !CYR) CYR = presetDates("MTD");
      if (CMP === "custom") { var c = presetDates(P); LYR = { from: shiftYear(c.from, -1), to: shiftYear(c.to, -1) }; }
      buildFilters(); refresh(); return;
    }
    if (a === "cmp") {
      CMP = t.dataset.v;
      if (CMP === "custom" && !LYR) { var p = presetDates(P); LYR = { from: shiftYear(p.from, -1), to: shiftYear(p.to, -1) }; }
      buildFilters(); refresh(); return;
    }
    if (a === "qtr") {
      if (t.disabled) return;
      QN = Number(t.dataset.v);
      if (CMP === "custom") { var q = presetDates(P); LYR = { from: shiftYear(q.from, -1), to: shiftYear(q.to, -1) }; }
      buildFilters(); refresh(); return;
    }
    if (a === "scale") { SCALE = t.dataset.v === "1"; buildFilters(); refresh(); return; }
    if (a === "apply") {
      try {
        if (P === "CUS") CYR = readDates("cyf", "cyt");
        if (CMP === "custom") LYR = readDates("lyf", "lyt");
      } catch (err) { $("#cmpmsg").textContent = err.message; return; }
      buildFilters(); refresh(); return;
    }
    var st = B[t.dataset.k];
    if (!st) return;
    st[a] = a === "n" ? Number(t.dataset.v) : t.dataset.v;
    render();
  });

  /* ---------- Favourite (same list as the star on Pulse report pages: catalogue report RETAIL_HEAD_DASHBOARD) ---------- */
  var FAV = { kind: "report", ref: "RETAIL_HEAD_DASHBOARD" };
  function csrf() { var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/); return m ? decodeURIComponent(m[1]) : ""; }
  function favShow(on) {
    var b = $("#fav"); if (!b) return;
    b.hidden = false; b.setAttribute("aria-pressed", String(on));
    b.querySelector(".star").textContent = on ? "★" : "☆";
    b.title = on ? "Remove from My workspace on Home" : "Add to My workspace on Home";
  }
  function favInit() {
    getJSON("/api/v1/me/favorites").then(function (j) {
      favShow((j.data || []).some(function (f) { return f.kind === FAV.kind && f.ref === FAV.ref; }));
    }).catch(function () {});
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("#fav");
    if (!b || b.disabled) return;
    var on = b.getAttribute("aria-pressed") === "true";
    b.disabled = true;
    var req = on
      ? fetch("/api/v1/me/favorites/" + FAV.kind + "/" + encodeURIComponent(FAV.ref), { method: "DELETE", credentials: "same-origin", headers: { "X-CSRF-Token": csrf() } })
      : fetch("/api/v1/me/favorites", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() }, body: JSON.stringify(FAV) });
    req.then(function (r) { if (r.ok) favShow(!on); }).finally(function () { b.disabled = false; });
  });

  function foot() {
    var scope = META.user ? "<p>Showing your stores: " + esc(META.user.scope || "") + ". Refreshed every 15 minutes.</p>" : "";
    if (tab === "plan") {
      $("#foot").innerHTML =
        "<p><b>Annual Sale Plan</b> compares the <b>budget</b> with <b>last year</b> only; no actual sale is shown. Budget = GOLD.MIS_STORE_DAY.BUDGET_DAY_V (RXL basis: monthly RXL target split by the approved day-wise plan; full financial year available). LY Sale = LYSP: last year's sale on the festival-aligned date of each store (planning LYSP calendar), the same LY as the Sales tab.</p>" +
        "<p><b>Planned Growth</b> = budget / LYSP − 1. Periods: Full year (1 Apr – 31 Mar), Quarter Q1–Q4 (full quarters), Month, or Custom dates up to " + esc(fmtD(fyEnd())) + ". <b>Old store</b> = opened before the same start date a year back and has LYSP; stores with budget but no LYSP are <b>New Stores</b>. Stores closed since last year have LYSP but no budget, so they show as de-growth. GM is not planned in the budget, so there is no GM tile here.</p>" + scope;
      return;
    }
    if (tab === "ga") {
      $("#foot").innerHTML =
        "<p><b>Growth / De-growth Analysis</b>: stores are split as on the Sales tab for the chosen period and filters: <b>growth</b> = sale above LYSP, <b>de-growth</b> = sale at or below LYSP, <b>new</b> = no LYSP (not analysed). Analyse all growth stores, all de-growth stores, or one store (pick it in the Store list, or click it in the store card).</p>" +
        "<p>The breakdown compares the group's net sale with LYSP (the same festival-aligned dates as the Sales tab) by <b>major category</b>, <b>grid</b> (range segment E / V / P / SP, fit, MRP band, vendor) and <b>fabric</b> (fabric pattern MVGR-2, weave), overall or within each major category, sorted by the change in sale. It comes from article-level sales (SILVER.HERO_SALE_DAILY with the article master attributes), so its totals can differ from the Sales tab by up to about 3% (LY) — the store split and the tiles above the line use the Sales tab figures. Colour and size are not in this data. GM is not compared here (no reliable last-year GM at article level); see GM Growth on the Sales tab.</p>" +
        "<p><b>Action points</b> are rules on these figures (biggest drivers and losses, volume vs price per piece). <b>AI suggestions</b> sends the same figures to Claude (Snowflake Cortex) for a written plan; check them before acting. Period and <b>Compare with</b> work as on the Sales tab: TD, MTD, Quarter, Month Close, YTD or Custom dates, against LYSP (festival dates) or <b>Custom LY dates</b> you pick, with <b>Scale to same days</b> (LY scaled to the current days) or <b>Totals</b>. Presets vs LYSP read a copy rebuilt when new sales arrive; custom dates, closed quarters and custom LY dates are computed live (a few seconds).</p>" + scope;
      return;
    }
    if (tab === "cmp") {
      $("#foot").innerHTML =
        "<p><b>Store Sale Comparison</b>: pick stores by <b>festival tag</b> (store master AKS_SILVER.SLV_DIM_STORE: a store matches if it has any of the picked festivals), by <b>zone</b> and / or by <b>store</b> (the picks combine), then compare net sale (GOLD.MIS_STORE_DAY) on the <b>Current</b> dates with sale on any <b>LY</b> dates you pick, from " + esc(fmtD(FIRST)) + ". When the two ranges have a different number of days, <b>Scale to same days</b> scales LY to the current days (per-day comparison), <b>Totals</b> compares plain totals.</p>" +
        "<p>A store is listed when it sold in either range. Click a column heading to sort; Download CSV saves the table as shown (values in rupees).</p>" + scope;
      return;
    }
    $("#foot").innerHTML =
      "<p><b>Sales</b>: net sale value (GOLD.MIS_STORE_DAY, same as the MIS RXL summary), in lakh or crore (toggle at the top). TD = latest sales day; MTD = 1st of the month to that day; Quarter = a financial quarter of this financial year, picked as Q1 (Apr–Jun) / Q2 (Jul–Sep) / Q3 (Oct–Dec) / Q4 (Jan–Mar): the running quarter runs from its 1st day to that day, a closed quarter is shown in full, a quarter that has not started cannot be picked; Month Close = last closed month; YTD = 1st April (financial year) to that day; Custom = any dates from " + esc(fmtD(FIRST)) + ".</p>" +
      "<p><b>Growth</b> is against LYSP by default: last year's sale on the festival-aligned date of each store (planning LYSP calendar). <b>Custom LY dates</b> compares with last year's sale on the dates you pick instead (to line up a season, festival or event); when the two ranges have a different number of days, <b>Scale to same days</b> scales LY to the current period's days (per-day comparison), <b>Totals</b> compares the plain totals. Stores without LY sale are left out of growth lists and of the Growth / De-growth counts; they are the New Stores tile, so Growth + De-growth + New = Stores. A store counts in a period only if it sold or has LY sale in it.</p>" +
      "<p><b>Old store</b> (same store) = opened before the start of the LY period (LYSP: the 1st of the month for TD / MTD / Month Close, 1st April for YTD, the custom start a year back; custom LY: the LY start you picked) and has LY sale; all others are <b>New</b>. The Store type filter follows the period. <b>GM Growth</b> follows the MIS RXL summary: GM per sq ft (this year's store area) vs LY GM per sq ft (last year's store area), areas as in the MIS file; with all store types it also counts the last-year area of stores that have since closed, as MIS does.</p>" +
      "<p><b>Budget Sale</b> = budget for the same days as the period (RXL basis: monthly RXL target split by the approved day-wise plan); Achievement = sale / budget. <b>LY Sale</b> = the LY sale the growth is measured against (LYSP festival dates, or your custom LY dates).</p>" +
      "<p><b>Season</b> blocks: season-to-date average sale per day vs the LYSP season (GOLD.ST_MJ_SALE, as of " + esc(fmtD(META.season_as_of)) + "), by the season of each major category; they do not follow the period or the custom dates.</p>" +
      (META.user ? "<p>Showing your stores: " + esc(META.user.scope || "") + ". Refreshed every 15 minutes" + (META.cached_at ? " (this copy " + esc(String(META.cached_at).slice(0, 16).replace("T", " ")) + ")" : "") + ".</p>" : "");
  }

  getJSON("/api/v1/retail-head/sales")
    .then(function (j) {
      META = j.data || {};
      STORES = (META.stores || []).map(function (s) { s.STORE_NAME = s.STORE_NAME || s.STORE_CODE; return s; });
      SEASONS = META.seasons || [];
      Object.keys(META.fest || {}).forEach(function (k) { FEST[k] = String(META.fest[k] || "").split(",").filter(Boolean); });
      PLQ = curQ(); PLM = ds(META.as_of).slice(0, 7);
      C.cy = { from: ds(META.month_start), to: ds(META.as_of) };
      C.ly = { from: shiftYear(C.cy.from, -1), to: shiftYear(C.cy.to, -1) };
      EP = P;
      $("#badge").textContent = (META.user && META.user.scope) || "Your stores";
      buildFilters();
      render();
      foot();
      favInit();
    })
    .catch(function (err) {
      $("#badge").textContent = "Data error";
      $("#badge").classList.add("err");
      $("#sub").textContent = "Could not load data";
      $("#blocks").innerHTML = '<div class="note">' + esc(err.message || err) + "</div>";
    });
})();
