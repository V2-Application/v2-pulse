/* Retail Ops Dashboard page script (/retail-ops-dashboard/app.js): external, as V2Pulse's CSP allows no inline script. */
(function () {
  "use strict";
  // ── the reports: api = the report's own API (same scope / TOTAL rules as its page), page = its page.
  // lv = sheet per level (hierarchy sheets); store = a store-wise sheet rolled up by the server (?lvl=) instead.
  // depth = how many header-group levels make one group (chip); skip = groups left out; strip = text cut from group names;
  // split = groups are the values of this column (rows), total = the label of the all-zones rows.
  var LV4 = { TERRITORY: "REGION", ZONE: "ZONE", CLUSTER: "CLUSTER", STORE: "STORE" };
  var VLV = ["TERRITORY", "ZONE", "STATE", "CLUSTER", "STORE"];
  var CARDS = [
    { id: "rxl", sec: "SALES", title: "Sale vs Budget & LYSD (RXL)", page: "/rxl", virtual: "rxl", levels: VLV, depth: 1,
      lists: [{ label: "STATE · TD SALE", level: "STATE", mets: ["TD SALE|ACT", "TD SALE|ACH %", "TD SALE|G/DG %"] },
              { label: "STATE · MTD SALE", level: "STATE", mets: ["MTD SALE|ACT", "MTD SALE|ACH %", "MTD SALE|G/DG %"] },
              { label: "ZONE · TD SALE", level: "ZONE", mets: ["TD SALE|ACT", "TD SALE|ACH %", "TD SALE|G/DG %"] },
              { label: "ZONE · MTD SALE", level: "ZONE", mets: ["MTD SALE|ACT", "MTD SALE|ACH %", "MTD SALE|G/DG %"] }] },
    { id: "mrst", sec: "SALES", title: "MRST One Liner", page: "", virtual: "mrst", levels: VLV, depth: 1,
      lists: [{ label: "STATE · TD SALE", level: "STATE", mets: ["SALE TD|SALE VAL", "SALE TD|GM %"] },
              { label: "STATE · MTD SALE", level: "STATE", mets: ["SALE MTD|SALE VAL", "SALE MTD|GM %"] },
              { label: "ZONE · MTD SALE", level: "ZONE", mets: ["SALE MTD|SALE VAL", "SALE MTD|GM %"] },
              { label: "ZONE · STOCK", level: "ZONE", mets: ["STOCK|TTL VAL", "STOCK|TTL QTY"] }] },
    { id: "sop", sec: "SOP & YES/NO", title: "SOP Checklist", api: "/api/v1/sop-checklist", page: "/sop-checklist", lv: LV4, depth: 2, skip: /FILL COUNT/ },
    { id: "yn", sec: "SOP & YES/NO", title: "Yes/No · All roles", api: "/api/v1/yes-no", page: "/yes-no",
      lv: { TERRITORY: "ALL_REGION", ZONE: "ALL_ZONE", CLUSTER: "ALL_CLUSTER", STORE: "ALL_STORE" }, depth: 2 },
    { id: "eyn", sec: "SOP & YES/NO", title: "Emp Wise Yes/No", api: "/api/v1/emp-wise-yn", page: "/emp-wise-yn", lv: { ZONE: "SUMMARY" },
      split: "GROUP", total: "PAN INDIA", depth: 1,
      // 15-Dec-2026 (user, point 6): zone wise and cluster wise compliance (all staff); clusters summed from the EMP WISE sheet by the server
      lists: [{ label: "ZONE WISE", level: "ZONE", group: "ALL", mets: ["T-1D", "L7D", "MTD", "EMP COUNT"] },
              { label: "CLUSTER WISE", level: "CLUSTER", group: "ALL", api: "/api/v1/retail-ops-dashboard/eyncl", sheet: "CLUSTER", mets: ["T-1D", "L7D", "MTD", "EMP COUNT"] }] },
    // 14-Dec-2026 (user): ZM, CM and territory heads' Yes/No from the Karma (issue tracker) app, after Emp Wise Yes/No
    { id: "kmyn", sec: "SOP & YES/NO", title: "ZM / CM / Territory Yes/No", api: "/api/v1/retail-ops-dashboard/kmyn", page: "/karma-detailed", asof: 1,
      lv: { ZONE: "SUMMARY" }, split: "GROUP", total: "PAN INDIA", depth: 1 },
    { id: "gnd", sec: "GND & PLANNING", title: "GND Tracker", api: "/api/v1/gnd-tracker", page: "/gnd-tracker", lv: LV4, depth: 1, skip: /REMARKS/,
      lists: [{ label: "ZONE WISE", level: "ZONE" }, { label: "CLUSTER WISE", level: "CLUSTER" }] },   // 15-Dec-2026 (user, point 4)
    { id: "stfx", sec: "GND & PLANNING", title: "ST FLR FIX Details", api: "/api/v1/st-flr-fix-details", page: "/st-flr-fix-details", store: "ST", depth: 2 },
    { id: "lart", sec: "GND & PLANNING", title: "L-ART Tagging", api: "/api/v1/lart-tagging", page: "/lart-tagging", lv: LV4, depth: 1, flat: "TAGGING" },
    { id: "vvx", sec: "VV WORKING", title: "VV Article Report", api: "/api/v1/vv-article-report", page: "/vv-article-report", asof: 1,
      lv: { TERRITORY: "REGION", ZONE: "ZONE", CLUSTER: "CLUSTER", STORE: "ST" }, depth: 2, flat: "BUDGET" },
    { id: "vvm", sec: "VV WORKING", title: "VV Maj Cat Report", api: "/api/v1/vv-majcat-report", page: "/vv-majcat-report", asof: 1,
      lv: { TERRITORY: "REGION", ZONE: "ZONE", CLUSTER: "CLUSTER", STORE: "ST" }, depth: 2, flat: "BUDGET" },
    { id: "ops", sec: "OPS DASHBOARD", title: "Retail Ops", api: "/api/v1/ops-dashboard", page: "/ops-dashboard", store: "OPS", depth: 1 },
    { id: "dc", sec: "OPS DASHBOARD", title: "0002 DC Retail Ops", api: "/api/v1/ops-dashboard", page: "/ops-dashboard", store: "DC", depth: 1 },
    { id: "aud", sec: "OPS DASHBOARD", title: "Retail Audit", api: "/api/v1/ops-dashboard", page: "/ops-dashboard", store: "AUDIT", depth: 1 },
    { id: "pln", sec: "OPS DASHBOARD", title: "Retail Planning", api: "/api/v1/ops-dashboard", page: "/ops-dashboard", store: "PLANNING", depth: 1 },
    { id: "adm", sec: "OPS DASHBOARD", title: "Retail Admin", api: "/api/v1/ops-dashboard", page: "/ops-dashboard", store: "ADMIN", depth: 1 },
    { id: "fin", sec: "OPS DASHBOARD", title: "Retail Finance", api: "/api/v1/ops-dashboard", page: "/ops-dashboard", store: "FINANCE", depth: 1 },
    { id: "prodx", sec: "MANPOWER & HR", title: "Productivity Report", api: "/api/v1/productivity-report", page: "/productivity-report",
      lv: { TERRITORY: "REGION", ZONE: "ZONE", CLUSTER: "CLUSTER" }, depth: 1, strip: /^0001 DAILY MANPOWER\s*-\s*/ },
    { id: "hrd", sec: "MANPOWER & HR", title: "HR Dashboard One Liner", api: "/api/v1/hr-dashboard", page: "/hr-dashboard",
      lv: { TERRITORY: "REG", ZONE: "ZONE", CLUSTER: "CLUSTER", STORE: "DASH" }, depth: 2 },
    // 15-Dec-2026 (user, point 3): department wise projects and their tasks on the card; every sheet of the report in its Details
    { id: "rprj", sec: "TRACKERS", title: "Project Tracker", api: "/api/v1/retail-ops-project-tracker", page: "/retail-ops-project-tracker",
      lv: { DEPT: "DEPT", OWNER: "OWNER", MODULE: "MODULE", ACTIVE: "ACTIVE", COMPLETED: "COMPLETED" }, tabs: ["DEPT", "OWNER", "MODULE", "ACTIVE", "COMPLETED"],
      depth: 1, flat: "SUMMARY", noscope: true,
      lists: [{ label: "DEPT WISE TASKS", level: "DEPT", mets: [["SUMMARY|TOTAL PROJECTS", "PROJECTS"], ["PENDING|COUNT", "OPEN"], ["PENDING|DELAYED", "DELAYED"],
                                                                ["TASKS|TOTAL", "TASKS"], ["TASKS|DONE", "TASKS DONE"]] }] },
    // 15-Dec-2026 (user, points 1-2): zone / cluster / store / department wise from the Karma rows on the store master
    // (/api/v1/retail-ops-dashboard/rotrk); issues also by the department they went to (a page per department)
    { id: "rtsk", sec: "TRACKERS", title: "Task Tracker", api: "/api/v1/retail-ops-dashboard/rotrk/rtsk", page: "/retail-ops-task-tracker", plink: { DEPT: "DEPT" },
      lv: { ZONE: "ZONE", CLUSTER: "CLUSTER", STORE: "STORE", DEPT: "DEPT" }, depth: 1, flat: "SUMMARY", total: "PAN INDIA",
      lists: [{ label: "ZONE WISE", level: "ZONE", mets: ["TOTAL", "COMPLETED", "PENDING", "WIP", "OVERDUE (AGEING)"] },
              { label: "CLUSTER WISE", level: "CLUSTER", mets: ["TOTAL", "COMPLETED", "PENDING", "WIP", "OVERDUE (AGEING)"] }] },
    { id: "riss", sec: "TRACKERS", title: "Issue Tracker", api: "/api/v1/retail-ops-dashboard/rotrk/riss", page: "/retail-ops-issue-tracker", plink: { DEPT: "DEPT", STORE: "STORE" },
      lv: { ZONE: "ZONE", CLUSTER: "CLUSTER", STORE: "STORE", DEPT: "DEPT" }, depth: 1, split: "DEPARTMENT", total: "PAN INDIA",
      lists: [{ label: "ZONE WISE", level: "ZONE", group: "ALL", mets: ["TOTAL", "PENDING", "IN PROGRESS", "OVERAGED (>2 DAYS)", "COMPLETED %"] },
              { label: "CLUSTER WISE", level: "CLUSTER", group: "ALL", mets: ["TOTAL", "PENDING", "IN PROGRESS", "OVERAGED (>2 DAYS)", "COMPLETED %"] }] }
  ];
  // 11-Dec-2026 (user): these report cards are not shown on the page. They stay defined because the KPI cards read their data.
  var HIDE = { rxl: 1, mrst: 1, sop: 1, yn: 1, stfx: 1, vvx: 1, vvm: 1, ops: 1, dc: 1, aud: 1, pln: 1, adm: 1, fin: 1, prodx: 1, hrd: 1 };
  function libShown(c) { return !HIDE[c.id]; }
  var SECS = [];
  CARDS.filter(libShown).forEach(function (c) { if (SECS.indexOf(c.sec) < 0) SECS.push(c.sec); });
  var LEVELS = ["TERRITORY", "ZONE", "CLUSTER", "STORE", "DEPT"];
  var TOTALS = ["TOTAL", "TTL", "SUB TOTAL", "PAN INDIA"];
  var EMBED = /[?&]embed=1/.test(location.search);
  var st = { q: "", g: "", sec: "", scope: "", month: "", sort: "" };   // month "" = live (the latest sale day), else a picked day "YYYY-MM-DD" (sale cards only; 14-Dec-2026 date picker)   // scope "" = TOTAL, "T:<territory>", "Z:<zone>"
  var CACHE = {}, META = {}, SEL = {};            // SEL[card id] = the picked group key

  if (EMBED) document.body.classList.add("embed");
  try {   // the portal's light / dark choice, when shown inside it
    var pd = window.parent !== window && window.parent.document.documentElement;
    if (pd && (pd.classList.contains("dark") || pd.getAttribute("data-theme") === "dark")) document.documentElement.setAttribute("data-theme", "dark");
    else if (pd && (pd.classList.contains("light") || pd.getAttribute("data-theme") === "light")) document.documentElement.setAttribute("data-theme", "light");
  } catch (e) { /* not the portal */ }
  try { var savedTheme = localStorage.getItem("rodash-theme"); if (savedTheme === "dark" || savedTheme === "light") document.documentElement.setAttribute("data-theme", savedTheme); } catch (e) { /* no storage */ }
  function isDark() {
    var t = document.documentElement.getAttribute("data-theme");
    return t ? t === "dark" : !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
  }
  function themeBtn() { var b = document.getElementById("theme"); if (b) { var d = isDark(); b.textContent = d ? "☀ Light" : "☾ Dark"; b.setAttribute("aria-label", d ? "Switch to light theme" : "Switch to dark theme"); } }

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function norm(s) { return String(s == null ? "" : s).replace(/\s+/g, " ").trim(); }
  function up(s) { return norm(s).toUpperCase(); }
  function get(url, tries) {
    tries = tries === undefined ? 2 : tries;
    return fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload.");
      if (r.status === 403) throw new Error("No access to this report.");
      if ((r.status === 502 || r.status === 503 || r.status === 504) && tries > 0)
        return new Promise(function (res) { setTimeout(res, 2500); }).then(function () { return get(url, tries - 1); });
      if (!r.ok) return r.json().catch(function () { return {}; }).then(function (j) { throw new Error(j.detail || "Could not load (" + r.status + ")."); });
      return r.json();
    });
  }
  // at most 6 report calls at a time
  var queue = [], running = 0;
  function limited(url) {
    if (PARTS[url]) return part(PARTS[url]);
    return new Promise(function (res, rej) { queue.push([url, res, rej]); pump(); });
  }
  function pump() {
    while (running < 6 && queue.length) {
      var j = queue.shift(); running++;
      get(j[0]).then(j[1], j[2]).then(function () { running--; pump(); }, function () { running--; pump(); });
    }
  }

  // ── a level of a card: which sheet, which server roll-up
  function levelsOf(c) { if (c.virtual) return c.levels; if (c.tabs) return c.tabs; return c.store ? ["TERRITORY", "ZONE", "CLUSTER", "STORE"] : LEVELS.filter(function (l) { return c.lv[l]; }); }
  function src(c, l) {
    if (c.virtual) return c.levels.indexOf(l) >= 0 ? { sheet: "", lvl: "", v: 1 } : null;
    if (c.store) return { sheet: c.store, lvl: l === "STORE" ? "" : l };
    return c.lv[l] ? { sheet: c.lv[l], lvl: "" } : null;
  }
  function baseLevel(c) { return c.virtual || c.store ? "ZONE" : c.lv.ZONE ? "ZONE" : levelsOf(c)[0]; }
  // 14-Dec-2026 (user: VV cards did not match the retail app): a report with dated copies (asof) is read for the dashboard's date
  // (the Date picker, by default yesterday) - its latest build is today's, where TD is only the morning's working
  function cday(c) { return c && c.asof ? ((document.getElementById("rdate") || {}).value || "") : ""; }
  function dq(c, sep) { var d = cday(c); return d ? (sep || "&") + "date=" + d : ""; }   // the report page's link: the same date
  function load(c, l) {
    var s = src(c, l); if (!s) return Promise.resolve(null);
    if (c.virtual) {
      if (!CACHE["v:" + c.id + l]) CACHE["v:" + c.id + l] = vrows(c).then(function (rows) { return vmodel(c, rows, l); },
        function (e) { delete CACHE["v:" + c.id + l]; throw e; });
      return CACHE["v:" + c.id + l];
    }
    var qs = [], dd = cday(c);
    if (s.lvl) qs.push("lvl=" + s.lvl);
    if (dd) qs.push("d=" + dd);
    var url = c.api + "/" + encodeURIComponent(s.sheet) + (qs.length ? "?" + qs.join("&") : "");
    if (!CACHE[url]) CACHE[url] = limited(url).then(model, function (e) { delete CACHE[url]; throw e; });
    return CACHE[url];
  }
  function meta(c) {
    if (c.virtual) return vrows(c).then(function () { return { report: { td: c.__date || "" }, loaded_at: c.__built || "" }; }, function () { return {}; });
    var mu = c.api + (cday(c) ? "?d=" + cday(c) : "");
    if (!META[mu]) META[mu] = limited(mu).then(function (j) { return j; }, function () { return {}; });
    return META[mu];
  }

  // ── SALES: store rows (RXL page API: TD = last sale date, MTD = month to that date, LY = same date last year;
  //    MRST one liner: /api/v1/retail-ops-dashboard/mrst, its latest day) summed per territory / zone / state / cluster / store
  function dv(a, b) { var x = b ? a / b : null; return x === null || isFinite(x) ? x : null; }   // 11-Dec-2026: no NaN on screen
  function gr(a, b) { var x = b ? a / b - 1 : null; return x === null || isFinite(x) ? x : null; }
  // PSF slab of a store (08-Dec-2026, user: slab = MTD sale per sq ft per day, as RXL's PSF / day)
  var SLABS = ["1. PSF < 20", "2. PSF 20-30", "3. PSF 30-40", "4. PSF 40+"];
  function slabOf(sale, areaDays) {
    if (!(sale > 0)) return "5. NO MTD SALE";
    var p = dv(sale, areaDays); if (p === null) return "6. NO AREA";
    return SLABS[p < 20 ? 0 : p < 30 ? 1 : p < 40 ? 2 : 3];
  }
  var RXLF = ["MONTH_BUDGET", "BUDGET", "ACTUAL", "ACTUAL_BGT", "BUDGET_ACH", "LYSP", "GM", "SSCY", "SSLY", "QTY"];
  var VDEF = {
    rxl: [
      ["TD SALE", "BGT", "m", function (o) { return o.TD_BUDGET; }], ["TD SALE", "ACT", "m", function (o) { return o.TD_ACTUAL; }],
      ["TD SALE", "ACH %", "p", function (o) { return dv(o.TD_ACTUAL_BGT, o.TD_BUDGET_ACH || o.TD_BUDGET); }], ["TD SALE", "LYSD", "m", function (o) { return o.TD_LYSP; }],
      ["TD SALE", "G/DG %", "g", function (o) { return gr(o.TD_ACTUAL, o.TD_LYSP); }], ["TD SALE", "GM %", "p", function (o) { return dv(o.TD_GM, o.TD_ACTUAL); }],
      ["TD SALE", "QTY", "n", function (o) { return o.TD_QTY; }],
      ["TD SAME STORE SALE", "SS ACT", "m", function (o) { return o.TD_SSCY; }], ["TD SAME STORE SALE", "SS LYSD", "m", function (o) { return o.TD_SSLY; }],
      ["TD SAME STORE SALE", "SS G/DG %", "g", function (o) { return gr(o.TD_SSCY, o.TD_SSLY); }],
      ["MTD SALE", "MONTH BGT", "m", function (o) { return o.MTD_MONTH_BUDGET; }], ["MTD SALE", "MTD BGT", "m", function (o) { return o.MTD_BUDGET; }],
      ["MTD SALE", "ACT", "m", function (o) { return o.MTD_ACTUAL; }], ["MTD SALE", "ACH %", "p", function (o) { return dv(o.MTD_ACTUAL_BGT, o.MTD_BUDGET_ACH || o.MTD_BUDGET); }],
      ["MTD SALE", "LYSP", "m", function (o) { return o.MTD_LYSP; }], ["MTD SALE", "G/DG %", "g", function (o) { return gr(o.MTD_ACTUAL, o.MTD_LYSP); }],
      ["MTD SALE", "GM %", "p", function (o) { return dv(o.MTD_GM, o.MTD_ACTUAL); }], ["MTD SALE", "QTY", "n", function (o) { return o.MTD_QTY; }],
      ["MTD SAME STORE SALE", "SS ACT", "m", function (o) { return o.MTD_SSCY; }], ["MTD SAME STORE SALE", "SS LYSP", "m", function (o) { return o.MTD_SSLY; }],
      ["MTD SAME STORE SALE", "SS G/DG %", "g", function (o) { return gr(o.MTD_SSCY, o.MTD_SSLY); }]],
    mrst: [
      ["SALE TD", "SALE VAL", "m", function (o) { return o.SALE_V_TD; }], ["SALE TD", "QTY", "n", function (o) { return o.SALE_Q_TD; }],
      ["SALE TD", "GM %", "p", function (o) { return dv(o.GM_V_TD, o.SALE_V_TD); }],
      ["SALE L7D", "SALE VAL", "m", function (o) { return o.SALE_V_L7D; }], ["SALE L7D", "QTY", "n", function (o) { return o.SALE_Q_L7D; }],
      ["SALE L7D", "GM %", "p", function (o) { return dv(o.GM_V_L7D, o.SALE_V_L7D); }],
      ["SALE MTD", "SALE VAL", "m", function (o) { return o.SALE_V_MTD; }], ["SALE MTD", "QTY", "n", function (o) { return o.SALE_Q_MTD; }],
      ["SALE MTD", "GM %", "p", function (o) { return dv(o.GM_V_MTD, o.SALE_V_MTD); }], ["SALE MTD", "LY FULL MONTH", "m", function (o) { return o.SALE_V_LYSP_MTH; }],
      ["SALE PERIODS", "QTR", "m", function (o) { return o.SALE_V_QTR; }], ["SALE PERIODS", "L4W", "m", function (o) { return o.SALE_V_L4W; }],
      ["SALE PERIODS", "YTD", "m", function (o) { return o.SALE_V_YTD; }], ["SALE PERIODS", "L6M", "m", function (o) { return o.SALE_V_L6M; }],
      ["SALE PERIODS", "LY SEASON", "m", function (o) { return o.SALE_V_LYSP_SSN; }],
      ["STOCK", "0001 VAL", "m", function (o) { return o.K0001_V; }], ["STOCK", "0001 QTY", "n", function (o) { return o.K0001_Q; }],
      ["STOCK", "0006 VAL", "m", function (o) { return o.K0006_V; }], ["STOCK", "0006 QTY", "n", function (o) { return o.K0006_Q; }],
      ["STOCK", "0017 VAL", "m", function (o) { return o.K0017_V; }], ["STOCK", "0017 QTY", "n", function (o) { return o.K0017_Q; }],
      ["STOCK", "TTL VAL", "m", function (o) { return o.KTTL_V; }], ["STOCK", "TTL QTY", "n", function (o) { return o.KTTL_Q; }],
      ["STOCK", "STR TD (AVG)", "n", function (o) { return dv(o.STR_TD, o.__N); }],
      ["H/V RATING", "RATED", "n", function (o) { return o.HV_RATED; }], ["H/V RATING", "G", "n", function (o) { return o.HV_G; }],
      ["H/V RATING", "HH", "n", function (o) { return o.HV_HH; }], ["H/V RATING", "H", "n", function (o) { return o.HV_H; }],
      ["H/V RATING", "N", "n", function (o) { return o.HV_N; }], ["H/V RATING", "V", "n", function (o) { return o.HV_V; }],
      ["H/V RATING", "VV", "n", function (o) { return o.HV_VV; }], ["H/V RATING", "D", "n", function (o) { return o.HV_D; }],
      ["H/V RATING", "NA", "n", function (o) { return o.HV_NA; }]]
  };
  var MRSTF = ["SALE_V_TD", "SALE_Q_TD", "GM_V_TD", "SALE_V_L7D", "SALE_Q_L7D", "GM_V_L7D", "SALE_V_MTD", "SALE_Q_MTD", "GM_V_MTD", "SALE_V_QTR",
               "SALE_V_L4W", "SALE_V_YTD", "SALE_V_L6M", "SALE_V_LYSP_MTH", "SALE_V_LYSP_SSN", "K0001_V", "K0001_Q", "K0006_V", "K0006_Q",
               "K0017_V", "K0017_Q", "KTTL_V", "KTTL_Q", "STR_TD", "STR_NUM", "STR_DEN", "HV_RATED", "HV_G", "HV_HH", "HV_H", "HV_N", "HV_V", "HV_VV", "HV_D", "HV_NA"];
  function iso(d) { return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2); }
  var BUNDLE = null, NAMES = { ZONE: {}, CLUSTER: {}, STORE: {} };
  var ACTIVE = null;   // 10-Dec-2026 (user): active store codes (MIS store status ACTIVE); null = not known (nothing cut)
  function bundle() {
    if (!BUNDLE) (BUNDLE = limited("/api/v1/retail-ops-dashboard/bundle").then(function (j) {
      var d = j.data || {};
      if (d.active_filter && d.active && (d.active.stores || []).length) { ACTIVE = {}; d.active.stores.forEach(function (r) { ACTIVE[up(r.ST)] = 1; }); }
      ((d.names || {}).stores || []).forEach(function (r) {
        if (r.Z && r.ZN) NAMES.ZONE[up(r.Z)] = norm(r.ZN);
        if (r.C && r.CN) NAMES.CLUSTER[up(r.C)] = norm(r.CN);
      });
      ((d.mrst || {}).stores || []).forEach(function (r) { if (r.ST_CD && r.ST_NM) NAMES.STORE[up(r.ST_CD)] = norm(r.ST_NM); });
      ((d.rxl || {}).stores || []).forEach(function (r) { if (r.STORE_CODE && r.STORE_NAME) NAMES.STORE[up(r.STORE_CODE)] = norm(r.STORE_NAME); });
      return d;
    })).catch(function () { BUNDLE = null; });
    return BUNDLE;
  }
  // zone / cluster code -> its name (the head's name, as in the retail app); the code when no name is known
  function dname(L, code) { var m = NAMES[L]; return (m && m[up(code)]) || code; }
  // a store as "STORE NAME (CODE)" (07-Dec-2026: every card and report grid); the code alone when no name is known
  function sname(code, nm) { var c = norm(code); if (!c) return code; nm = norm(nm) || NAMES.STORE[up(c)]; return nm && up(nm) !== up(c) ? nm + " (" + c + ")" : c; }
  function dlabels(L, codes) {   // names for a list of codes; a name used by two codes keeps its code
    if (L === "STORE") return codes.map(function (c) { return sname(c); });
    var ns = codes.map(function (c) { return dname(L, c); }), seen = {};
    ns.forEach(function (x) { seen[x] = (seen[x] || 0) + 1; });
    return ns.map(function (x, i) { return seen[x] > 1 && x !== codes[i] ? x + " (" + codes[i] + ")" : x; });
  }
  var HIST = {};
  function hist(m) {
    if (!HIST[m]) (HIST[m] = limited("/api/v1/retail-ops-dashboard/rxl-date?d=" + encodeURIComponent(m)).then(function (j) { return j.data || {}; }))
      .catch(function () { delete HIST[m]; });
    return HIST[m];
  }
  function part(k) {   // one dataset of the bundle, as {data: {stores, date, ...}} like its own endpoint
    if (st.month && (k === "rxl" || k === "rxld")) return hist(st.month).then(function (b) {
      var v = b[k] || {};
      return { data: { stores: v.stores || [], date: v.date, td_date: v.date, as_of: v.date, ly_date: v.ly_date, fy: v.fy, lfy: v.lfy, ly_to: v.ly_to, cached_at: "" } };
    });
    return bundle().then(function (b) {
      var v = b[k] || {};
      if (v.error && !(v.stores || []).length) throw new Error(v.error);
      return { data: { stores: v.stores || [], date: v.date, td_date: v.date, as_of: v.date, report_url: b.mrst_report, cached_at: b.built_at,
                       fy: v.fy, lfy: v.lfy, ly_to: v.ly_to } };
    });
  }
  var PARTS = { "/api/v1/retail-ops-dashboard/cart": "cart", "/api/v1/retail-ops-dashboard/ssn": "ssn", "/api/v1/retail-ops-dashboard/prd0005": "prd0005",
                "/api/v1/retail-ops-dashboard/joined": "joined", "/api/v1/retail-ops-dashboard/stock": "stock", "/api/v1/retail-ops-dashboard/v01": "v01", "/api/v1/retail-ops-dashboard/cctv": "cctv", "/api/v1/retail-ops-dashboard/cctvm": "cctvm",
                "/api/v1/retail-ops-dashboard/trf0617": "trf0617",
                "/api/v1/retail-ops-dashboard/mclose": "mclose", "/api/v1/retail-ops-dashboard/score": "score", "/api/v1/retail-ops-dashboard/gaprel": "gaprel", "/api/v1/retail-ops-dashboard/mrst": "mrst", "/api/v1/retail-ops-dashboard/v02": "v02", "/api/v1/retail-ops-dashboard/cstr": "cstr", "/api/v1/retail-ops-dashboard/v02s": "v02s", "/api/v1/retail-ops-dashboard/mgrsc": "mgrsc", "/api/v1/retail-ops-dashboard/grts": "grts", "/api/v1/retail-ops-dashboard/sdress": "sdress", "/api/v1/retail-ops-dashboard/sdressm": "sdressm", "/api/v1/retail-ops-dashboard/bci": "bci", "/api/v1/retail-ops-dashboard/miss": "miss", "/api/v1/retail-ops-dashboard/cmv": "cmv", "/api/v1/retail-ops-dashboard/dti": "dti" };
  function vrows(c) {
    if (c.__rows) return c.__rows;
    setTimeout(function () { if (c.__rows) c.__rows.catch(function () { c.__rows = null; }); }, 0);
    if (c.virtual === "rxl") {
      c.__rows = part("rxl").then(function (j) {
        var d = j.data;
        if (!d.date) throw new Error("RXL has no sale date yet.");
        c.__date = d.date; c.__built = d.cached_at || ""; c.__fy = d.fy || ""; c.__lfy = d.lfy || ""; c.__lyTo = d.ly_to || "";
        return d.stores.map(function (s) {
          var o = { code: s.STORE_CODE, name: s.STORE_NAME, state: s.STATE, zone: s.ZONE, cluster: s.CLUSTER, open: s.OPENING_DATE ? String(s.OPENING_DATE).slice(0, 10) : "", f: {} };
          for (var k in s) if (/^(TD_|MTD_|YTD_|LFY_|LFYTD_)/.test(k) || k === "AREA_SQFT") { var v = n(s[k]); if (v !== null) o.f[k] = v; }
          o.slab = slabOf(o.f.MTD_ACTUAL, o.f.MTD_AREA_DAY);
          return o;
        });
      });
    } else {
      c.__rows = part("mrst").then(function (j) {
        var d = j.data || {};
        // 08-Dec-2026 security: report_url becomes a link href - only a same-site path or http(s) URL (no javascript: etc.)
        c.__date = d.as_of || ""; c.__built = d.cached_at || ""; if (d.report_url && /^(\/(?![\/\\])|https?:\/\/)/i.test(String(d.report_url))) c.page = d.report_url;
        return (d.stores || []).map(function (s) {
          var o = { code: s.ST_CD, name: s.ST_NM, state: s.STATE, zone: s.ZONE_CODE, cluster: s.CLUSTER_CODE, f: {} };
          MRSTF.forEach(function (f) { var v = n(s[f]); if (v !== null) o.f[f] = v; });
          return o;
        });
      });
    }
    return c.__rows;
  }
  function terr(z) { z = norm(z); return /^T\d+-/.test(z) ? z.split("-")[0] : ""; }
  var VLAB = { TERRITORY: ["TERRITORY"], ZONE: ["TERRITORY", "ZONE"], STATE: ["STATE"], CLUSTER: ["ZONE", "CLUSTER"], STORE: ["ZONE", "CLUSTER", "ST CD", "ST NM", "STATE"] };
  function vkey(r, l) { return l === "TERRITORY" ? terr(r.zone) : l === "ZONE" ? norm(r.zone) : l === "STATE" ? norm(r.state) : l === "CLUSTER" ? norm(r.cluster) : r.code; }
  function vlab(r, l) {
    return VLAB[l].map(function (h) { return h === "TERRITORY" ? terr(r.zone) : h === "ZONE" ? dname("ZONE", r.zone) : h === "CLUSTER" ? dname("CLUSTER", r.cluster) : h === "STATE" ? r.state : h === "ST CD" ? r.code : r.name; });
  }
  function inScope(rows) {   // store rows of the picked territory / zone / cluster / store (17-Dec-2026: cluster and store added)
    var sc = st.scope, v = sc.slice(2);
    return sc ? rows.filter(function (r) {
      return sc[0] === "T" ? terr(r.zone) === v : sc[0] === "S" ? up(r.state) === up(v) : sc[0] === "C" ? norm(r.cluster) === v
           : sc[0] === "P" ? up(r.code) === up(v) : norm(r.zone) === v;
    }) : rows;
  }
  // 17-Dec-2026 (user): the hierarchy levels a card still breaks down by under the picked filter - a territory shows state, zone, cluster,
  // store; a zone shows state, cluster, store; a cluster (or a store) shows stores only. Other breakdowns (season, role ...) stay.
  var HIDE_LV = { T: ["TERRITORY"], Z: ["TERRITORY", "ZONE"], C: ["TERRITORY", "ZONE", "CLUSTER", "STATE", "SLAB"], P: ["TERRITORY", "ZONE", "CLUSTER", "STATE", "SLAB"] };
  function lvHidden(L) { return !!st.scope && (HIDE_LV[st.scope[0]] || []).indexOf(L) >= 0; }
  // a model like a report sheet's: label columns, then one column per measure (its group = the chip), TOTAL row first
  function vmodel(c, rows, l) {
    var defs = VDEF[c.virtual], lab = VLAB[l], groups = {}, order = [], tot = { __N: 0 };
    function add(o, r) { o.__N = (o.__N || 0) + 1; for (var f in r.f) o[f] = (o[f] || 0) + r.f[f]; }
    rows.forEach(function (r) {
      var k = vkey(r, l) || "(BLANK)";
      if (!groups[k]) { groups[k] = { lab: vlab(r, l), o: {} }; order.push(k); }
      add(groups[k].o, r); add(tot, r);
    });
    var cols = lab.map(function (h) { return { name: h, fmt: "tex" }; }).concat(defs.map(function (d) {
      return { name: d[1], groups: [d[0]], fmt: d[2] === "p" || d[2] === "g" ? "pct" : "num", money: d[2] === "m", growth: d[2] === "g" };
    }));
    function line(labs, o) { return labs.concat(defs.map(function (d) { var v = d[3](o); return v === undefined ? null : v; })); }
    var body = order.map(function (k) { return line(groups[k].lab, groups[k].o); });
    var si = lab.length + defs.map(function (d) { return d[2]; }).indexOf("m");
    body.sort(function (a, b) { return (n(b[si]) || 0) - (n(a[si]) || 0); });
    var t = line(lab.map(function (h, i) { return i ? "" : "TOTAL"; }), tot);
    var m = { j: {}, cols: cols, hide: {}, first: lab.length, lab: lab.map(function (h, i) { return i; }), rows: rows.length ? [t].concat(body) : [],
              total: body.length, sub: null, zc: lab.indexOf("ZONE"), tc: lab.indexOf("TERRITORY"), cc: lab.indexOf("CLUSTER"), v: 1 };
    m.__src = rows;
    return m;
  }

  // ── a sheet as the dashboard sees it: label columns (text before the first measure), measures, the groups (chips)
  function model(j) {
    var cols = j.columns || [], hide = {}, i;
    (j.hide || []).forEach(function (k) { hide[k] = 1; });
    var first = -1;
    for (i = 0; i < cols.length; i++) if (!hide[i] && !cols[i].omit && (cols[i].fmt === "num" || cols[i].fmt === "pct") && !/^(S ?\.? ?NO|SR\.? ?NO|ROW)$/i.test(norm(cols[i].name))) { first = i; break; }
    var lab = [];
    for (i = 0; i < cols.length; i++) if (!hide[i] && !cols[i].omit && (first < 0 || i < first) && !/^(S ?\.? ?NO|SR\.? ?NO|ROW)$/i.test(norm(cols[i].name))) lab.push(i);
    function find(re) { for (var k = 0; k < lab.length; k++) if (re.test(up(cols[lab[k]].name))) return lab[k]; return -1; }
    return { j: j, cols: cols, hide: hide, first: first, lab: lab, rows: j.rows || [], total: j.total || 0, sub: j.subtotal || null,
             zc: find(/^ZONE$/), tc: find(/^TERRITORY$/), cc: find(/^(CLUSTER|CL)$/) };
  }
  function isTot(m, r) {
    for (var k = 0; k < Math.min(3, m.cols.length); k++) {
      var v = up(r[k]); if (!v) continue;
      return TOTALS.indexOf(v) >= 0;
    }
    return false;
  }
  // the groups of a card: [{key, label, mets: [{i, label, pct}]}] from a model
  function groups(c, m) {
    var out = [], by = {}, lead = null, i, measures = [];
    for (i = 0; i < m.cols.length; i++) {
      var col = m.cols[i];
      if (m.hide[i] || col.omit || i < m.first || m.first < 0 || (col.fmt !== "num" && col.fmt !== "pct")) continue;
      if (/^(S ?\.? ?NO|SR\.? ?NO|ROW)$/i.test(norm(col.name))) continue;
      var p = (col.groups || []).map(norm).filter(Boolean);
      measures.push([i, p]);
    }
    // a group every measure sits under (VV ARTICLE's NEW BGT) says nothing: dropped
    if (measures.length && measures.every(function (x) { return x[1].length > 1; })) {
      lead = measures[0][1][0];
      if (!measures.every(function (x) { return x[1][0] === lead; })) lead = null;
    }
    measures.forEach(function (x) {
      var p = lead ? x[1].slice(1) : x[1], col = m.cols[x[0]];
      var key = c.split ? "" : (p.slice(0, c.depth).join(" · ") || c.flat || "SUMMARY");
      if (c.skip && c.skip.test(up(key))) return;
      var lbl = p.slice(c.depth).concat([norm(col.name)]).join(" ").replace(/\s+/g, " ");
      if (!by[key]) { by[key] = { key: key, label: c.strip ? key.replace(c.strip, "") : key, mets: [] }; out.push(by[key]); }
      by[key].mets.push({ i: x[0], label: lbl, pct: col.fmt === "pct", money: !!col.money, growth: !!col.growth });
    });
    if (c.split) {   // EMP WISE YN: a group per GROUP value (ALL, SM, ASM ...), the same measures in each
      var sc = -1;
      m.lab.forEach(function (k) { if (up(m.cols[k].name) === c.split) sc = k; });
      var all = out[0] ? out[0].mets : [], vals = [];
      m.rows.forEach(function (r) { var v = norm(r[sc]); if (v && vals.indexOf(v) < 0) vals.push(v); });
      vals.sort(function (a, b) { return (a === "ALL" ? -1 : 0) - (b === "ALL" ? -1 : 0); });
      return vals.map(function (v) { return { key: v, label: v, split: sc, mets: all }; });
    }
    return out;
  }

  // ── numbers
  function n(v) { if (v === null || v === undefined || v === "") return null; var x = Number(v); return isNaN(x) ? null : x; }
  function fmtv(v, pct, money) {
    var x = n(v);
    if (money && x !== null && Math.abs(x) >= 1e5) return esc((Math.abs(x) >= 1e7 ? (x / 1e7).toFixed(2) + " Cr" : (x / 1e5).toFixed(2) + " L"));
    if (x === null) return v === null || v === undefined || v === "" ? '<span class="dash">–</span>' : esc(v);
    if (pct) return esc((x * 100).toFixed(1) + "%");
    return esc(Math.abs(x) >= 100 || x % 1 === 0 ? Math.round(x).toLocaleString("en-IN") : x.toLocaleString("en-IN", { maximumFractionDigits: 2 }));
  }
  function tone(v, pct, growth) { var x = n(v); if (growth && x !== null) return x >= 0 ? "good" : "bad"; if (!pct || x === null) return ""; return x >= 0.95 ? "good" : x < 0.9 ? (x < 0.6 ? "bad" : "warn") : ""; }
  // rows summed (several zones of a territory with no sheet of its own; a scoped user's zones): % from the group's ACT / BGT, else weighted
  function aggregate(m, rows, g) {
    var out = [];
    g.mets.forEach(function (mt) {
      if (mt.pct) return;
      var s = 0, any = false;
      rows.forEach(function (r) { var x = n(r[mt.i]); if (x !== null) { s += x; any = true; } });
      out[mt.i] = any ? s : null;
    });
    g.mets.forEach(function (mt, k) {
      if (!mt.pct) return;
      var a = null, b = null;
      if (/\bY %$/.test(up(mt.label))) {   // EMP WISE YN: EMP Y % = Y / (Y + N)
        var y = g.mets.filter(function (o) { return /\bY \(/.test(up(o.label)); })[0], no = g.mets.filter(function (o) { return /\bN \(/.test(up(o.label)); })[0];
        if (y && no) { var dd = (out[y.i] || 0) + (out[no.i] || 0); out[mt.i] = dd ? (out[y.i] || 0) / dd : null; return; }
      }
      for (var j = k - 1; j >= 0 && (a === null || b === null); j--) {
        var o = g.mets[j]; if (o.pct) break;
        if (a === null && /\bACT|WORKING|ACH|DONE|\bY\b/.test(up(o.label))) a = o.i;
        else if (b === null && /BGT|TGT|TARGET|PLAN|TOTAL|COUNT/.test(up(o.label))) b = o.i;
      }
      if (a !== null && b !== null && out[b]) { out[mt.i] = out[a] / out[b]; return; }
      var w = g.mets.filter(function (o) { return !o.pct; })[0], sw = 0, sx = 0;
      rows.forEach(function (r) { var x = n(r[mt.i]), ww = w ? n(r[w.i]) : 1; if (x !== null) { ww = ww === null ? 1 : ww; sw += ww; sx += x * ww; } });
      out[mt.i] = sw ? sx / sw : null;
    });
    return out;
  }

  // ── the figures of a card for the picked scope: {row, label, note} (row = values by column index)
  function scopeRow(c, g) {
    var sc = st.scope, tz = sc.slice(0, 2), v = sc.slice(2);
    if (!sc || c.noscope) {
      return load(c, baseLevel(c)).then(function (m) {
        var rows = rowsOf(m, g), t = rows.filter(function (r) { return isTot(m, r); })[0];
        if (t) return { row: t, m: m, label: c.noscope ? "ALL DEPTS" : "TOTAL" };
        if (m.sub && !c.split) return { row: m.sub, m: m, label: "TOTAL" };
        var body = rows.filter(function (r) { return !isTot(m, r); });
        if (body.length === 1) return { row: body[0], m: m, label: "TOTAL" };
        return body.length ? { row: aggregate(m, body, g), m: m, label: "TOTAL", note: "≈ summed over " + body.length + " rows" }
                           : { row: null, m: m, label: "TOTAL" };
      });
    }
    if (tz === "S:") return Promise.resolve({ row: null, label: v, none: true });   // report sheets are kept by territory / zone, not state
    if (tz === "C:" || tz === "P:") {   // 17-Dec-2026: a cluster from the cluster sheet (else its stores summed); a store from the store sheet
      var L2 = tz === "C:" && src(c, "CLUSTER") ? "CLUSTER" : src(c, "STORE") ? "STORE" : null;
      if (!L2) return Promise.resolve({ row: null, label: v, none: true });
      return Promise.all([L2 === "STORE" ? loadStoreAll(c) : load(c, L2), storeMap()]).then(function (z) {
        var m = z[0], at = z[1] || {};
        if (!m) return { row: null, label: v, none: true };
        g = regroup(c, m, g);
        if (!g) return { row: null, m: m, label: v, none: true };
        var sc2 = -1; m.lab.forEach(function (k) { if (sc2 < 0 && SCD.test(up(norm(m.cols[k].name)))) sc2 = k; });
        var hit = rowsOf(m, g).filter(function (r) {
          if (isTot(m, r)) return false;
          if (L2 === "CLUSTER") return m.cc >= 0 && norm(r[m.cc]) === v;
          if (sc2 < 0) return false;
          var code = up(norm(r[sc2]));
          return tz === "P:" ? code === up(v) : m.cc >= 0 && norm(r[m.cc]) ? norm(r[m.cc]) === v : (at[code] || {}).cluster === v;
        });
        var lab = tz === "P:" ? sname(v) : v;
        if (!hit.length) return { row: null, m: m, g: g, label: lab };
        if (hit.length === 1) return { row: hit[0], m: m, g: g, label: lab };
        return { row: aggregate(m, hit, g), m: m, g: g, label: lab, note: "≈ summed over " + hit.length + " stores" };
      });
    }
    var lvl = tz === "T:" ? "TERRITORY" : "ZONE";
    var has = !!src(c, lvl);
    return load(c, has ? lvl : "ZONE").then(function (m) {
      if (!m) return { row: null, label: v, none: true };
      g = regroup(c, m, g);
      if (!g) return { row: null, m: m, label: v, none: true };
      var rows = rowsOf(m, g), key = has ? (lvl === "TERRITORY" ? m.tc : m.zc) : m.zc;
      if (key < 0) return { row: null, m: m, label: v, none: true };
      var hit = rows.filter(function (r) {
        var x = norm(r[key]);
        return has ? x === v : x.indexOf(v + "-") === 0;   // a territory from its zones (zone codes start with it: T1-Z2)
      });
      if (!hit.length) return { row: null, m: m, g: g, label: v };
      if (hit.length === 1) return { row: hit[0], m: m, g: g, label: v };
      return { row: aggregate(m, hit, g), m: m, g: g, label: v, note: "≈ summed over " + hit.length + " zones" };
    });
  }
  // the same group on another sheet of the report (territory / cluster sheets have their columns elsewhere): matched by name
  function regroup(c, m, g) {
    if (!m || m === c.__m) return g;
    var h = groups(c, m).filter(function (x) { return x.key === g.key; })[0];
    if (!h) return null;
    return { key: h.key, label: h.label, split: h.split, mets: h.mets.filter(function (x) { return g.mets.some(function (y) { return y.label === x.label; }); }) };
  }
  function rowsOf(m, g) { return g && g.split !== undefined ? m.rows.filter(function (r) { return norm(r[g.split]) === g.key; }) : m.rows; }

  // ── page
  function visible(c) {
    if (!libShown(c)) return false;
    if (st.month && c.id !== "rxl") return false;   // a picked past day: only the RXL card has history
    if (st.sec && c.sec !== st.sec) return false;
    if (!st.q) return true;
    var gs = (c.__g || []).map(function (g) { return g.label + " " + g.mets.map(function (x) { return x.label; }).join(" "); }).join(" ");
    return (c.title + " " + c.sec + " " + gs).toLowerCase().indexOf(st.q) >= 0;
  }
  // the group filter (TD / MTD) and the search: which groups, and which of their measures, a card shows
  function shown(c) {
    var re = st.g === "TD" ? /(^|[^M])\bTD\b|T-1D|\bYD\b/ : st.g === "MTD" ? /\bMTD\b|L7D|L30D/ : null;
    var q = st.q;
    return (c.__g || []).map(function (g) {
      var hitG = !q || (g.label + " " + c.title).toLowerCase().indexOf(q) >= 0;
      var mets = g.mets.filter(function (x) {
        return (!re || re.test(up(g.key)) || re.test(up(x.label))) && (hitG || x.label.toLowerCase().indexOf(q) >= 0);
      });
      return mets.length ? { key: g.key, label: g.label, split: g.split, mets: mets, all: g } : null;
    }).filter(Boolean).concat((c.__g && c.lists || []).filter(function (L) {
      return !lvHidden(L.level) && (!re || re.test(up(L.label))) && (!q || (L.label + " " + c.title).toLowerCase().indexOf(q) >= 0);
    }).map(function (L) { return { key: "LIST:" + L.label, label: L.label, list: L, mets: [] }; }));
  }

  function render() {
    var main = document.getElementById("main"), cs = st.sec === "OPS KPI" ? [] : CARDS.filter(visible);
    main.hidden = st.sec === "OPS KPI";
    renderKpi();
    document.getElementById("empty").hidden = cs.length > 0 || st.sec === "OPS KPI";
    main.innerHTML = SECS.filter(function (s) { return !st.sec || s === st.sec; }).map(function (s) {
      var items = cs.filter(function (c) { return c.sec === s; });
      if (!items.length) return "";
      return '<section class="sec" aria-labelledby="h-' + esc(s.replace(/\W+/g, "")) + '"><div class="sec-h"><h2 id="h-' + esc(s.replace(/\W+/g, "")) + '">' + esc(s) +
        "</h2><span>" + items.length + " report" + (items.length > 1 ? "s" : "") + '</span></div><div class="cards">' +
        items.map(function (c) { return '<article class="kcard" data-id="' + c.id + '" id="card-' + c.id + '"></article>'; }).join("") + "</div></section>";
    }).join("");
    cs.forEach(drawCard);
    watch();
    tiles();
  }
  function tiles() {
    var t = [{ k: "", label: "All reports", n: CARDS.filter(libShown).length, s: SECS.length + " sections" }, { k: "OPS KPI", label: "OPS KPI · 1 PAGE", n: XL.length, s: "KPI from the Excel" }].concat(SECS.map(function (s) {
      return { k: s, label: s, n: CARDS.filter(function (c) { return libShown(c) && c.sec === s; }).length, s: "reports" };
    }));
    document.getElementById("tiles").innerHTML = t.map(function (x) {
      return '<button type="button" class="tile" data-sec="' + esc(x.k) + '" aria-pressed="' + (st.sec === x.k) + '"><span class="k">' + esc(x.label) +
        '</span><span class="v cu" data-cu="sec:' + esc(x.k) + '" data-to="' + x.n + '">' + x.n + '</span><span class="s">' + esc(x.s) + "</span></button>";
    }).join("");
    countUp(document.querySelectorAll("#tiles .cu"));
  }

  function drawCard(c) {
    var el = document.getElementById("card-" + c.id);
    if (!el) return;
    var head = '<div class="ktop"><span class="idx">' + esc(c.sec) + '</span><span class="pill" data-pill>…</span></div>' +
      '<div><h3><button type="button" data-open>' + esc(c.title) + '</button></h3><div class="sub" data-sub>&nbsp;</div></div>';
    if (!c.__g) {
      el.innerHTML = head + '<div class="msg" data-body>' + (c.__err ? esc(c.__err) : "Loading…") + "</div>";
      if (c.__err) { el.querySelector(".msg").classList.add("err"); pill(el, "n/a", "na"); }
      return;
    }
    var gs = shown(c);
    if (!gs.length) { el.innerHTML = head + '<div class="msg">No group of this report matches the filter.</div>'; sub(c, el); pill(el, "–", "na"); return; }
    var pick = gs.filter(function (g) { return g.key === SEL[c.id]; })[0] ? SEL[c.id] : gs[0].key;
    el.innerHTML = head +
      '<div class="chips" role="group" aria-label="' + esc(c.title) + ' groups">' + gs.map(function (g, k) {
        return '<button type="button" class="chip" data-k="' + k + '" aria-pressed="' + (g.key === pick) + '" title="' + esc(g.label) + '">' + esc(g.label) + "</button>";
      }).join("") + "</div>" +
      '<div class="panels" tabindex="0" aria-label="' + esc(c.title) + ' figures, one group at a time">' + gs.map(function (g, k) {
        return '<div class="panel" data-k="' + k + '"><h4>' + esc(g.label) + "<span>" + (k + 1) + " / " + gs.length + '</span></h4><div class="mets"><div class="msg">Loading…</div></div></div>';
      }).join("") + "</div>" +
      '<div class="kfoot"><div class="nav2"><button type="button" data-step="-1" aria-label="Previous group">‹</button><button type="button" data-step="1" aria-label="Next group">›</button></div>' +
      '<span data-note></span><button type="button" class="open" data-open>Details ›</button></div>';
    c.__shown = gs;
    sub(c, el);
    var panels = el.querySelector(".panels"), idx = Math.max(0, gs.map(function (g) { return g.key; }).indexOf(pick));
    requestAnimationFrame(function () { panels.style.scrollBehavior = "auto"; panels.scrollLeft = idx * (panels.clientWidth + 10); panels.style.scrollBehavior = ""; navState(el, idx, gs.length); });
    panels.addEventListener("scroll", function () {
      var k = Math.round(panels.scrollLeft / (panels.clientWidth + 10));
      if (gs[k] && SEL[c.id] !== gs[k].key) { SEL[c.id] = gs[k].key; chipOn(el, k); }
      navState(el, k, gs.length);
    }, { passive: true });
    gs.forEach(function (g, k) { fill(c, el, g, k); });
  }
  function sub(c, el) {
    meta(c).then(function (j) {
      var r = j && j.report || {}, d = r.td || j.date || "", s = el.querySelector("[data-sub]");
      if (s) s.textContent = d ? "Report date " + d : "";
    });
  }
  function pill(el, t, cls) { var p = el.querySelector("[data-pill]"); if (p) { p.textContent = t; p.className = "pill" + (cls ? " " + cls : ""); } }
  function chipOn(el, k) {
    Array.prototype.forEach.call(el.querySelectorAll(".chips .chip"), function (b) {
      var on = Number(b.getAttribute("data-k")) === k; b.setAttribute("aria-pressed", String(on));
      if (on) { var row = b.parentNode; if (b.offsetLeft < row.scrollLeft || b.offsetLeft + b.offsetWidth > row.scrollLeft + row.clientWidth) row.scrollLeft = b.offsetLeft - 20; }
    });
  }
  function navState(el, k, len) {
    var b = el.querySelectorAll(".nav2 button");
    if (b.length) { b[0].disabled = k <= 0; b[1].disabled = k >= len - 1; }
  }
  function fill(c, el, g, k) {
    if (g.list) return fillList(c, el, g, k);
    scopeRow(c, g.all || g).then(function (res) {
      var box = el.querySelector('.panel[data-k="' + k + '"] .mets');
      if (!box) return;
      if (k === 0 || !el.__pilled) {
        el.__pilled = 1;
        pill(el, res.none ? "n/a at this scope" : res.label, res.none ? "na" : st.scope && !c.noscope ? "z" : "");
      }
      if (res.g) {   // the scope's sheet: its own column positions, the picked measures kept
        var labs = res.g.mets.map(function (x) { return x.label; });
        g = { key: g.key, label: g.label, mets: g.mets.map(function (x) { var k = labs.indexOf(x.label); return k < 0 ? null : res.g.mets[k]; }).filter(Boolean) };
      }
      if (!res.row) { box.innerHTML = '<div class="msg" style="grid-column:1/-1">' + (res.none ? "This report has no " + ({ T: "territory", S: "state", C: "cluster", P: "store" }[st.scope[0]] || "zone") + " view." : "No rows for " + esc(res.label) + ".") + "</div>"; return; }
      var bar = null;
      box.innerHTML = g.mets.map(function (x) {
        var v = res.row[x.i];
        if (x.pct && !x.growth && bar === null && n(v) !== null) bar = n(v);
        return '<div class="m" title="' + esc(g.label + " · " + x.label) + '"><div class="l">' + esc(x.label) + '</div><div class="x ' + tone(v, x.pct, x.growth) + '">' + fmtv(v, x.pct, x.money) + "</div></div>";
      }).join("");
      if (bar !== null) {
        var p = Math.max(0, Math.min(100, bar * 100));
        box.insertAdjacentHTML("afterend", '<div class="bar" role="img" aria-label="' + p.toFixed(0) + '%"><i style="width:' + p.toFixed(1) + '%"></i></div>');
      }
    }).catch(function (e) {
      var box = el.querySelector('.panel[data-k="' + k + '"] .mets');
      if (box) box.innerHTML = '<div class="msg err" style="grid-column:1/-1">' + esc(e.message) + "</div>";
    });
  }

  // a list panel: one line per state / zone of the picked scope, a few measures
  // 15-Dec-2026 (user, point 4): a report card's ZONE WISE / CLUSTER WISE page - the level's sheet, one row per zone / cluster with its
  // head (zonal head / CM), the card's first group's figures; limited to the picked scope
  var HEADNM = { ZONE: /^(ZONAL ?HEAD|ZM ?NAME|ZM|ZONAL ?MANAGER|ZH)$/, CLUSTER: /^(CM_?NM|CM ?NAME|CM|CLUSTER ?MANAGER)$/ };
  function fillPackList(c, el, g, k) {
    var L = g.list;
    var lc = L.api ? { id: c.id + ":" + L.label, api: L.api, lv: {}, split: c.split, total: c.total, depth: c.depth, flat: c.flat } : c;
    if (L.api) lc.lv[L.level] = L.sheet;
    load(lc, L.level).then(function (m) {
      var box = el.querySelector('.panel[data-k="' + k + '"] .mets');
      if (!box) return;
      if (!m) { box.innerHTML = '<div class="msg">This report has no ' + esc(L.level.toLowerCase()) + " wise sheet.</div>"; return; }
      var g0 = groups(lc, m).filter(function (x) { return !L.group || x.key === L.group; })[0];
      var kc = L.level === "CLUSTER" ? m.cc : L.level === "ZONE" ? m.zc : m.lab[0];
      if (!g0 || kc < 0) { box.innerHTML = '<div class="msg">No ' + esc(L.level.toLowerCase()) + " wise figures.</div>"; return; }
      var hc = HEADNM[L.level] ? m.lab.filter(function (i) { return i !== kc && HEADNM[L.level].test(up(norm(m.cols[i].name))); })[0] : undefined;
      var gall = groups(lc, m);
      var mets = L.mets ? L.mets.map(function (w) {
        var nmw = typeof w === "string" ? w : w[0], hd = typeof w === "string" ? null : w[1], gk = nmw.indexOf("|") > 0 ? nmw.split("|") : null;
        var gs = gk ? gall.filter(function (x) { return x.key === gk[0]; }) : [g0], lb = gk ? gk[1] : nmw, hit = null;
        gs.forEach(function (x) { x.mets.forEach(function (y) { if (!hit && y.label === lb) hit = y; }); });
        return hit && hd ? { i: hit.i, label: hd, pct: hit.pct, money: hit.money, growth: hit.growth } : hit;
      }).filter(Boolean) : g0.mets.slice(0, L.n || 4);
      var sc = st.scope, v = sc.slice(2), all = rowsOf(m, g0.split !== undefined ? g0 : null);
      var rows = all.filter(function (r) { return !isTot(m, r) && norm(r[kc]); });
      if (sc && !c.noscope && sc[0] !== "S" && m.zc >= 0) rows = rows.filter(function (r) { var z = norm(r[m.zc]); return sc[0] === "T" ? z.indexOf(v + "-") === 0 : z === v; });
      var tot = !sc ? all.filter(function (r) { return isTot(m, r); })[0] : null;
      box.className = "mets lst";
      function cells(r) { return mets.map(function (x) { return '<td class="' + tone(r[x.i], x.pct, x.growth) + '">' + fmtv(r[x.i], x.pct, x.money) + "</td>"; }).join(""); }
      box.innerHTML = rows.length ? '<table><thead><tr><th class="t">' + esc(L.level) + "</th>" + (hc !== undefined ? '<th class="t">' + (L.level === "CLUSTER" ? "CM" : "ZONAL HEAD") + "</th>" : "") +
        mets.map(function (x) { return "<th>" + esc((!L.mets && g0.label && g0.label !== "SUMMARY" && g0.split === undefined ? g0.label + " " : "") + x.label) + "</th>"; }).join("") + "</tr></thead><tbody>" +
        (tot ? '<tr class="tot"><td class="t">TOTAL</td>' + (hc !== undefined ? "<td></td>" : "") + cells(tot) + "</tr>" : "") +
        rows.map(function (r) { return '<tr><td class="t">' + esc(norm(r[kc])) + "</td>" + (hc !== undefined ? '<td class="t">' + esc(norm(r[hc])) + "</td>" : "") + cells(r) + "</tr>"; }).join("") +
        "</tbody></table>" : '<div class="msg">No ' + esc(L.level.toLowerCase()) + " rows" + (sc ? " in " + esc(v) : "") + ".</div>";
      if (k === 0 || !el.__pilled) { el.__pilled = 1; pill(el, sc ? v : "TOTAL", sc ? "z" : ""); }
    }).catch(function (e) {
      var box = el.querySelector('.panel[data-k="' + k + '"] .mets');
      if (box) box.innerHTML = '<div class="msg err">' + esc(e.message) + "</div>";
    });
  }
  function fillList(c, el, g, k) {
    var L = g.list;
    if (!c.virtual) return fillPackList(c, el, g, k);
    vrows(c).then(function (rows) {
      var sc = st.scope, v = sc.slice(2);
      rows = inScope(rows);
      var m = vmodel(c, rows, L.level), want = L.mets.map(function (x) { return x.split("|"); });
      var idx = want.map(function (w) { for (var i = 0; i < m.cols.length; i++) if (m.cols[i].groups && m.cols[i].groups[0] === w[0] && m.cols[i].name === w[1]) return i; return -1; });
      var box = el.querySelector('.panel[data-k="' + k + '"] .mets');
      if (!box) return;
      box.className = "mets lst";
      var nc = L.level === "ZONE" ? 1 : 0;
      box.innerHTML = m.rows.length ? '<table><thead><tr><th class="t">' + esc(L.level) + "</th>" + want.map(function (w) { return "<th>" + esc(w[1]) + "</th>"; }).join("") + "</tr></thead><tbody>" +
        m.rows.map(function (r, i) {
          return "<tr" + (i ? "" : ' class="tot"') + '><td class="t">' + esc(i ? r[nc] : "TOTAL") + "</td>" + idx.map(function (j) {
            var col = m.cols[j] || {};
            return j < 0 ? "<td></td>" : '<td class="' + tone(r[j], col.fmt === "pct", col.growth) + '">' + fmtv(r[j], col.fmt === "pct", col.money) + "</td>";
          }).join("") + "</tr>";
        }).join("") + "</tbody></table>" : '<div class="msg">No stores' + (sc ? " in " + esc(v) : "") + ".</div>";
      if (k === 0 || !el.__pilled) { el.__pilled = 1; pill(el, sc ? v : "TOTAL", sc ? "z" : ""); }
    }).catch(function (e) {
      var box = el.querySelector('.panel[data-k="' + k + '"] .mets');
      if (box) box.innerHTML = '<div class="msg err">' + esc(e.message) + "</div>";
    });
  }

  // ── OPS KPI (1 PAGE): the rows of OPS DASHBOARD IN 1 PAGE.xlsx (layout only: KRA, KPI, qualifier, measurement, frequency), each
  //    filled from a V2Pulse source: RXL sale, MRST stock, the OPS DC / HR / VV / Productivity / Yes-No / CCTV reports. "T2" in the
  //    Excel = the territory the sheet was made for -> here the picked Scope (TOTAL when none).
  var XL0 = [
    [1, "SALE", "SAME STORE SALE", "SALE", "TD-SALE", "TD-SALE", "LYSD", "TOTAL"],
    [2, "SALE", "T2 SALE", "SALE", "TD-SALE", "TD-SALE", "LYSD", "TOTAL"],
    [3, "SALE", "SAME STORE SALE", "SALE", "TD-SALE", "TD-SALE", "LYSD", "STATE WISE"],
    [4, "SALE", "T2 SALE", "SALE", "TD-SALE", "TD-SALE", "LYSD", "STATE WISE"],
    [5, "SALE", "SAME STORE SALE", "SALE", "TD-SALE", "TD-SALE", "LYSD", "ZONE WISE"],
    [6, "SALE", "T2 SALE", "SALE", "TD-SALE", "TD-SALE", "LYSD", "ZONE WISE"],
    [7, "SALE", "SAME STORE SALE", "SALE", "TD-SALE", "TD-SALE", "LYSD", "SSN WISE"],
    [8, "SALE", "T2 SALE", "SALE", "TD-SALE", "TD-SALE", "LYSD", "SSN WISE"],
    [9, "SALE", "SAME STORE SALE", "SALE", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "TOTAL"],
    [10, "SALE", "T2 SALE", "SALE", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "TOTAL"],
    [11, "SALE", "SAME STORE SALE", "SALE", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "STATE WISE"],
    [12, "SALE", "T2 SALE", "SALE", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "STATE WISE"],
    [13, "SALE", "T2 SALE", "SALE", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "ZONE WISE"],
    [14, "SALE", "SAME STORE SALE", "SALE", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "ZONE WISE"],
    [15, "SALE", "T2 SALE", "SALE", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "SSN WISE"],
    [16, "SALE", "SAME STORE SALE", "SALE", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "SSN WISE"],
    [17, "SALE", "SAME STORE SALE", "C-ART", "TD-SALE", "TD-SALE", "LYSD", "TOTAL"],
    [18, "SALE", "T2 SALE", "C-ART", "TD-SALE", "TD-SALE", "LYSD", "TOTAL"],
    [19, "SALE", "SAME STORE SALE", "C-ART", "TD-SALE", "TD-SALE", "LYSD", "STATE WISE"],
    [20, "SALE", "T2 SALE", "C-ART", "TD-SALE", "TD-SALE", "LYSD", "STATE WISE"],
    [21, "SALE", "SAME STORE SALE", "C-ART", "TD-SALE", "TD-SALE", "LYSD", "ZONE WISE"],
    [22, "SALE", "T2 SALE", "C-ART", "TD-SALE", "TD-SALE", "LYSD", "ZONE WISE"],
    [23, "SALE", "SAME STORE SALE", "C-ART", "TD-SALE", "TD-SALE", "LYSD", "SSN WISE"],
    [24, "SALE", "T2 SALE", "C-ART", "TD-SALE", "TD-SALE", "LYSD", "SSN WISE"],
    [25, "SALE", "SAME STORE SALE", "C-ART", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "TOTAL"],
    [26, "SALE", "T2 SALE", "C-ART", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "TOTAL"],
    [27, "SALE", "SAME STORE SALE", "C-ART", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "STATE WISE"],
    [28, "SALE", "T2 SALE", "C-ART", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "STATE WISE"],
    [29, "SALE", "SAME STORE SALE", "C-ART", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "ZONE WISE"],
    [30, "SALE", "T2 SALE", "C-ART", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "ZONE WISE"],
    [31, "SALE", "SAME STORE SALE", "C-ART", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "SSN WISE"],
    [32, "SALE", "T2 SALE", "C-ART", "MTD-SALE", "MTD-SALE", "MTD-LYSP", "SSN WISE"],
    // 08-Dec-2026 (user list): new sale cards from RXL (weekday-aligned last year)
    [301, "SALE", "DAY WISE SALE", "SALE", "TD-SALE", "TD-SALE", "TD-DAY WISE", "DAY WISE"],
    [302, "SALE", "SALE GROWTH", "SALE", "TD-SALE", "TD-SALE", "TD-GROWTH", "TOTAL"],
    [303, "SALE", "SALE GROWTH", "SALE", "MTD-SALE", "MTD-SALE", "MTD-GROWTH", "TOTAL"],
    [304, "SALE", "PSF · GM · AREA · OFF STORES", "SALE", "MTD-SALE", "MTD-SALE", "MTD-PSF", "TOTAL"],
    [305, "SALE", "SLAB WISE SALE & STR", "SALE", "MTD-SALE", "MTD-SALE", "MTD-SLAB", "SLAB WISE"],
    [307, "SALE", "HIGH STR C-ARTICLE", "SALE", "TD-SALE", "TD-SALE", "L7D-HIGH STR C-ART", "ZONE WISE"],
    [33, "INVENTORY", "INVENTORY", "0017 STOCK", "TD-STOCK", "TD-STOCK", "TD-STOCK-LYSD", "T2"],
    [34, "INVENTORY", "INVENTORY", "0017 STOCK", "TD-STOCK", "TD-STOCK", "TD-STOCK-LYSD", "ZONE WISE"],
    [35, "INVENTORY", "INVENTORY", "0017 STOCK", "TD-STOCK", "TD-STOCK", "TD-STOCK-LYSD", "STATE WISE"],
    [36, "INVENTORY", "INVENTORY", "0017 STOCK", "TD-STOCK", "TD-STOCK", "TD-STOCK-LYSD", "SSN WISE"],
    [37, "INVENTORY", "INVENTORY", "0017 STOCK", "TD-STOCK", "TD-STOCK", "TD-STOCK-LYSD", "SLAB WISE"],
    [38, "INVENTORY", "INVENTORY", "0017 STOCK", "MTD-STOCK", "MTD-STOCK", "MTD-STOCK-LYSP", "T2"],
    [39, "INVENTORY", "INVENTORY", "0017 STOCK", "MTD-STOCK", "MTD-STOCK", "MTD-STOCK-LYSP", "ZONE WISE"],
    [40, "INVENTORY", "INVENTORY", "0017 STOCK", "MTD-STOCK", "MTD-STOCK", "MTD-STOCK-LYSP", "STATE WISE"],
    [41, "INVENTORY", "INVENTORY", "0017 STOCK", "MTD-STOCK", "MTD-STOCK", "MTD-STOCK-LYSP", "SSN WISE"],
    [42, "INVENTORY", "INVENTORY", "0017 STOCK", "MTD-STOCK", "MTD-STOCK", "MTD-STOCK-LYSP", "SLAB WISE"],
    [43, "INVENTORY", "INVENTORY", "0006 STOCK", "TD-STOCK", "TD-STOCK", "TD-STOCK-LYSD", "T2"],
    [44, "INVENTORY", "INVENTORY", "0006 STOCK", "TD-STOCK", "TD-STOCK", "TD-STOCK-LYSD", "ZONE WISE"],
    [45, "INVENTORY", "INVENTORY", "0006 STOCK", "TD-STOCK", "TD-STOCK", "TD-STOCK-LYSD", "STATE WISE"],
    [46, "INVENTORY", "INVENTORY", "0006 STOCK", "TD-STOCK", "TD-STOCK", "TD-STOCK-LYSD", "SSN WISE"],
    [47, "INVENTORY", "INVENTORY", "0006 STOCK", "TD-STOCK", "TD-STOCK", "TD-STOCK-LYSD", "SLAB WISE"],
    [48, "INVENTORY", "INVENTORY", "0006 STOCK", "MTD-STOCK", "MTD-STOCK", "MTD-STOCK-LYSP", "T2"],
    [49, "INVENTORY", "INVENTORY", "0006 STOCK", "MTD-STOCK", "MTD-STOCK", "MTD-STOCK-LYSP", "ZONE WISE"],
    [50, "INVENTORY", "INVENTORY", "0006 STOCK", "MTD-STOCK", "MTD-STOCK", "MTD-STOCK-LYSP", "STATE WISE"],
    [51, "INVENTORY", "INVENTORY", "0006 STOCK", "MTD-STOCK", "MTD-STOCK", "MTD-STOCK-LYSP", "SSN WISE"],
    [52, "INVENTORY", "INVENTORY", "0006 STOCK", "MTD-STOCK", "MTD-STOCK", "MTD-STOCK-LYSP", "SLAB WISE"],
    [53, "INVENTORY", "INVENTORY", "V01>1DAY'S", "TD", "V01", "V01", "TOTAL"],
    [54, "INVENTORY", "INVENTORY", "V01>1DAY'S", "TD", "V01", "V01", "ZONE WISE"],
    [55, "INVENTORY", "INVENTORY", "V01>1DAY'S", "TD", "V01", "V01", "SSN WISE"],
    [56, "INVENTORY", "INVENTORY", "V01>1DAY'S", "TD", "V01", "V01", "STATE WISE"],
    [57, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "TD", "V01", "TOTAL MAN POWER PLAN", "T2"],
    [58, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "TD", "V01", "TOTAL TARGET V01 TO 0001 TRANSFER", "T2"],
    [59, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "TD", "V01", "TOTAL ACT SCANNING", "T2"],
    [60, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "TD", "V01", "PRODUCTIVITY COMP", "T2"],
    [61, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "TD", "V01", "TOTAL MAN POWER PLAN", "ZONE WISE"],
    [62, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "TD", "V01", "TOTAL TARGET V01 TO 0001 TRANSFER", "ZONE WISE"],
    [63, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "TD", "V01", "TOTAL ACT SCANNING", "ZONE WISE"],
    [64, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "TD", "V01", "PRODUCTIVITY COMP", "ZONE WISE"],
    [65, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "TD", "V01", "TOTAL MAN POWER PLAN", "STATE WISE"],
    [66, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "TD", "V01", "TOTAL TARGET V01 TO 0001 TRANSFER", "STATE WISE"],
    [67, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "TD", "V01", "TOTAL ACT SCANNING", "STATE WISE"],
    [68, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "TD", "V01", "PRODUCTIVITY COMP", "STATE WISE"],
    [69, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "MTD", "V01", "TOTAL MAN POWER PLAN", "T2"],
    [70, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "MTD", "V01", "TOTAL TARGET V01 TO 0001 TRANSFER", "T2"],
    [71, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "MTD", "V01", "TOTAL ACT SCANNING", "T2"],
    [72, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "MTD", "V01", "PRODUCTIVITY COMP", "T2"],
    [73, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "MTD", "V01", "TOTAL MAN POWER PLAN", "ZONE WISE"],
    [74, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "MTD", "V01", "TOTAL TARGET V01 TO 0001 TRANSFER", "ZONE WISE"],
    [75, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "MTD", "V01", "TOTAL ACT SCANNING", "ZONE WISE"],
    [76, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "MTD", "V01", "PRODUCTIVITY COMP", "ZONE WISE"],
    [77, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "MTD", "V01", "TOTAL MAN POWER PLAN", "STATE WISE"],
    [78, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "MTD", "V01", "TOTAL TARGET V01 TO 0001 TRANSFER", "STATE WISE"],
    [79, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "MTD", "V01", "TOTAL ACT SCANNING", "STATE WISE"],
    [80, "MANPOWER & PRODUCTIVITY", "INVENTORY", "V01", "MTD", "V01", "PRODUCTIVITY COMP", "STATE WISE"],
    [81, "INVENTORY", "INVENTORY", "GRT", "TD", "T2", "0005 HU MADE", "TOTAL"],
    [82, "INVENTORY", "INVENTORY", "GRT", "TD", "T2", "0005 HU MADE", "ZONE WISE"],
    [83, "INVENTORY", "INVENTORY", "GRT", "TD", "T2", "0005 HU MADE", "STATE WISE"],
    [84, "INVENTORY", "INVENTORY", "GRT", "MTD", "T2", "0005 HU MADE", "STATE WISE"],
    [85, "INVENTORY", "INVENTORY", "GRT", "MTD", "T2", "0005 HU MADE", "TOTAL"],
    [86, "INVENTORY", "INVENTORY", "GRT", "MTD", "T2", "0005 HU MADE", "ZONE WISE"],
    [87, "INVENTORY", "INVENTORY", "GRT", "TD", "T2", "0005 DISPATCH HU", "TOTAL"],
    [88, "INVENTORY", "INVENTORY", "GRT", "TD", "T2", "0005 DISPATCH HU", "ZONE WISE"],
    [89, "INVENTORY", "INVENTORY", "GRT", "TD", "T2", "0005 DISPATCH HU", "STATE WISE"],
    [90, "INVENTORY", "INVENTORY", "GRT", "MTD", "T2", "0005 DISPATCH HU", "TOTAL"],
    [91, "INVENTORY", "INVENTORY", "GRT", "MTD", "T2", "0005 DISPATCH HU", "ZONE WISE"],
    [92, "INVENTORY", "INVENTORY", "GRT", "MTD", "T2", "0005 DISPATCH HU", "STATE WISE"],
    // 22-Dec-2026: BARCODE ISSUE (retail app Barcode Issue module, PULSE.V_BARCODE_ISSUE; report /barcode-issue-report), TD and MTD
    [322, "INVENTORY", "BARCODE ISSUE", "BARCODE ISSUE", "TD", "T2", "BARCODE ISSUE", "ZONE WISE"],
    [323, "INVENTORY", "BARCODE ISSUE", "BARCODE ISSUE", "MTD", "T2", "BARCODE ISSUE", "ZONE WISE"],
    // 29-Dec-2026 (user): a card per issue type, no TD / MTD - the current month (the 1st to today IST), each with its report tab
    [330, "INVENTORY", "BARCODE ISSUE", "NBC", "MONTHLY", "T2", "BARCODE ISSUE · NBC", "ZONE WISE"],
    [331, "INVENTORY", "BARCODE ISSUE", "WBC", "MONTHLY", "T2", "BARCODE ISSUE · WBC", "ZONE WISE"],
    [332, "INVENTORY", "BARCODE ISSUE", "POS NOT SCAN ARTICLE (BILLING)", "MONTHLY", "T2", "BARCODE ISSUE · POS NOT SCAN ARTICLE (BILLING)", "ZONE WISE"],
    // 23-Dec-2026: MERCHANDISE ISSUES (Karma All Issues of B&M SUPPORT, PULSE.KISS_ISSUES; report /merch-issues-report), TD and MTD
    // 29-Dec-2026 (user): in their own section B&M (was INVENTORY), with a SUB CAT card - every issue to date (period ALL, no TD / MTD)
    [324, "B&M", "MERCHANDISE ISSUES", "MERCHANDISE ISSUES", "TD", "T2", "MERCHANDISE ISSUES", "ZONE WISE"],
    [325, "B&M", "MERCHANDISE ISSUES", "MERCHANDISE ISSUES", "MTD", "T2", "MERCHANDISE ISSUES", "ZONE WISE"],
    [333, "B&M", "MERCHANDISE ISSUES", "SUB CAT WISE", "ALL", "T2", "MERCHANDISE ISSUES · SUB CAT", "ZONE WISE"],
    // 24-Dec-2026: CM VISIT STORE (Karma CM VISIT CHECKLIST DAY 1 / DAY 2, PULSE.V_CM_VISIT; report /ro-card/cmv), TD and MTD
    [326, "STORE VISIT", "CM VISIT", "CM VISIT STORE", "TD", "T2", "CM VISIT STORE", "ZONE WISE"],
    [327, "STORE VISIT", "CM VISIT", "CM VISIT STORE", "MTD", "T2", "CM VISIT STORE", "ZONE WISE"],
    // 24-Dec-2026: DISCOUNT TABLE (Karma DISCOUNT TABLE IMPLEMENTATION, PULSE.V_DISCOUNT_TABLE_*; report /discount-table-report), TD and MTD
    [328, "PROJECTS", "DISCOUNT TABLE", "DISCOUNT TABLE IMPLEMENTATION", "TD", "T2", "DISCOUNT TABLE", "ZONE WISE"],
    [329, "PROJECTS", "DISCOUNT TABLE", "DISCOUNT TABLE IMPLEMENTATION", "MTD", "T2", "DISCOUNT TABLE", "ZONE WISE"],
    [306, "MANPOWER & PRODUCTIVITY", "MANPOWER", "SHORTAGE", "TD", "T2", "MANPOWER SHORTAGE", "TOTAL"],
    [309, "MANPOWER & PRODUCTIVITY", "GRT", "GRT BGT VS ACT", "TD", "T2", "GRT BGT VS ACT", "ZONE WISE"],
    [310, "MANPOWER & PRODUCTIVITY", "GRT", "GRT BGT VS ACT", "MTD", "T2", "GRT BGT VS ACT", "ZONE WISE"],
    // 21-Dec-2026: STAFF DRESS (retail app checklist DAILY ATTENDANCE SUMMURY dress answers, PULSE.V_STAFF_DRESS_DAY), TD and MTD
    // 23-Dec-2026 (user): one card, all to date (period "ALL", shown under TD and MTD too): the retail app Staff Dress module (rodash "sdressm")
    [320, "MANPOWER & PRODUCTIVITY", "STAFF DRESS", "STAFF DRESS", "ALL", "T2", "STAFF DRESS", "ZONE WISE"],
    [308, "MONTH CLOSING", "SCORE CARD", "CM / ZM SCORECARD", "MTD", "T2", "CM / ZM SCORECARD STATUS", "TOTAL"],   // 08-Dec-2026 (user list); 10-Dec-2026: RM dropped (no RM hierarchy)
    [93, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "NON-MANAGEMENT VACANT", "TOTAL"],
    [94, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "NON-MANAGEMENT VACANT", "ZONE WISE"],
    [95, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "NON-MANAGEMENT VACANT", "STATE WISE"],
    [96, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "SM VACANT", "TOTAL"],
    [97, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "ASM VACANT", "TOTAL"],
    [98, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "FM VACANT", "TOTAL"],
    [99, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "DCH VACANT", "TOTAL"],
    [100, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "LP VACANT", "TOTAL"],
    [101, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "SM VACANT", "ZONE WISE"],
    [102, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "ASM VACANT", "ZONE WISE"],
    [103, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "FM VACANT", "ZONE WISE"],
    [104, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "DCH VACANT", "ZONE WISE"],
    [105, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "LP VACANT", "ZONE WISE"],
    [106, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "SM VACANT", "STATE WISE"],
    [107, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "ASM VACANT", "STATE WISE"],
    [108, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "FM VACANT", "STATE WISE"],
    [109, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "DCH VACANT", "STATE WISE"],
    [110, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "VACANT", "TD", "T2", "LP VACANT", "STATE WISE"],
    [111, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "SM JOINED", "TOTAL"],
    [112, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "ASM JOINED", "TOTAL"],
    [113, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "FM JOINED", "TOTAL"],
    [114, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "DCH JOINED", "TOTAL"],
    [115, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "LP JOINED", "TOTAL"],
    [116, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "SM JOINED", "ZONE WISE"],
    [117, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "ASM JOINED", "ZONE WISE"],
    [118, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "FM JOINED", "ZONE WISE"],
    [119, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "DCH JOINED", "ZONE WISE"],
    [120, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "LP JOINED", "ZONE WISE"],
    [121, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "SM JOINED", "STATE WISE"],
    [122, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "ASM JOINED", "STATE WISE"],
    [123, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "FM JOINED", "STATE WISE"],
    [124, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "DCH JOINED", "STATE WISE"],
    [125, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "TD", "T2", "LP JOINED", "STATE WISE"],
    [126, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "SM JOINED", "TOTAL"],
    [127, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "ASM JOINED", "TOTAL"],
    [128, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "FM JOINED", "TOTAL"],
    [129, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "DCH JOINED", "TOTAL"],
    [130, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "LP JOINED", "TOTAL"],
    [131, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "SM JOINED", "ZONE WISE"],
    [132, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "ASM JOINED", "ZONE WISE"],
    [133, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "FM JOINED", "ZONE WISE"],
    [134, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "DCH JOINED", "ZONE WISE"],
    [135, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "LP JOINED", "ZONE WISE"],
    [136, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "SM JOINED", "STATE WISE"],
    [137, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "ASM JOINED", "STATE WISE"],
    [138, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "FM JOINED", "STATE WISE"],
    [139, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "DCH JOINED", "STATE WISE"],
    [140, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "JOINING", "MTD", "T2", "LP JOINED", "STATE WISE"],
    [141, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "SM SEPERATED", "TOTAL"],
    [142, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "ASM SEPERATED", "TOTAL"],
    [143, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "FM SEPERATED", "TOTAL"],
    [144, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "DCH SEPERATED", "TOTAL"],
    [145, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "LP SEPERATED", "TOTAL"],
    [146, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "SM SEPERATED", "ZONE WISE"],
    [147, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "ASM SEPERATED", "ZONE WISE"],
    [148, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "FM SEPERATED", "ZONE WISE"],
    [149, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "DCH SEPERATED", "ZONE WISE"],
    [150, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "LP SEPERATED", "ZONE WISE"],
    [151, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "SM SEPERATED", "STATE WISE"],
    [152, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "ASM SEPERATED", "STATE WISE"],
    [153, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "FM SEPERATED", "STATE WISE"],
    [154, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "DCH SEPERATED", "STATE WISE"],
    [155, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "TD", "T2", "LP SEPERATED", "STATE WISE"],
    [156, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "SM SEPERATED", "TOTAL"],
    [157, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "ASM SEPERATED", "TOTAL"],
    [158, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "FM SEPERATED", "TOTAL"],
    [159, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "DCH SEPERATED", "TOTAL"],
    [160, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "LP SEPERATED", "TOTAL"],
    [161, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "SM SEPERATED", "ZONE WISE"],
    [162, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "ASM SEPERATED", "ZONE WISE"],
    [163, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "FM SEPERATED", "ZONE WISE"],
    [164, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "DCH SEPERATED", "ZONE WISE"],
    [165, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "LP SEPERATED", "ZONE WISE"],
    [166, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "SM SEPERATED", "STATE WISE"],
    [167, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "ASM SEPERATED", "STATE WISE"],
    [168, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "FM SEPERATED", "STATE WISE"],
    [169, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "DCH SEPERATED", "STATE WISE"],
    [170, "MANPOWER & PRODUCTIVITY", "NON-MANAGEMENT", "SEPERATION", "MTD", "T2", "LP SEPERATED", "STATE WISE"],
    [171, "VV ART WORKING", "VV ART WORKING", "WORKING", "TD", "T2", "VV ART WORKING", "TOTAL"],
    [172, "VV ART WORKING", "VV ART WORKING", "WORKING", "MTD", "T2", "VV ART WORKING", "TOTAL"],
    [173, "VV ART WORKING", "VV ART WORKING", "WORKING", "TD", "T2", "VV ART WORKING", "ZONE WISE"],
    [174, "VV ART WORKING", "VV ART WORKING", "WORKING", "MTD", "T2", "VV ART WORKING", "ZONE WISE"],
    [175, "VV ART WORKING", "VV ART WORKING", "APPROVAL", "TD", "T2", "VV ART CM APPROVAL PENDING", "TOTAL"],
    [176, "VV ART WORKING", "VV ART WORKING", "APPROVAL", "TD", "T2", "VV ART CM APPROVAL PENDING", "ZONE WISE"],
    [177, "VV ART WORKING", "VV ART WORKING", "APPROVAL", "MTD", "T2", "VV ART CM APPROVAL PENDING", "TOTAL"],
    [178, "VV ART WORKING", "VV ART WORKING", "APPROVAL", "MTD", "T2", "VV ART CM APPROVAL PENDING", "ZONE WISE"],
    [179, "VV ART WORKING", "VV ART WORKING", "CONVERTED", "TD", "T2", "VV ART CONVERTED INTO H/HH/G/N", "TOTAL"],
    [180, "VV ART WORKING", "VV ART WORKING", "CONVERTED", "TD", "T2", "VV ART CONVERTED INTO H/HH/G/N", "ZONE WISE"],
    [181, "VV ART WORKING", "VV ART WORKING", "CONVERTED", "MTD", "T2", "VV ART CONVERTED INTO H/HH/G/N", "TOTAL"],
    [182, "VV ART WORKING", "VV ART WORKING", "CONVERTED", "MTD", "T2", "VV ART CONVERTED INTO H/HH/G/N", "ZONE WISE"],
    [183, "VV MAJ CAT WORKING", "VV ART WORKING", "WORKING", "TD", "T2", "VV MAJ CAT WORKING", "TOTAL"],
    [184, "VV MAJ CAT WORKING", "VV ART WORKING", "WORKING", "MTD", "T2", "VV MAJ CAT WORKING", "TOTAL"],
    [185, "VV MAJ CAT WORKING", "VV ART WORKING", "WORKING", "TD", "T2", "VV MAJ CAT WORKING", "ZONE WISE"],
    [186, "VV MAJ CAT WORKING", "VV ART WORKING", "WORKING", "MTD", "T2", "VV MAJ CAT WORKING", "ZONE WISE"],
    [187, "VV MAJ CAT WORKING", "VV ART WORKING", "CONVERTED", "TD", "T2", "VV MAJ CAT CONVERTED INTO H/HH/G/N", "TOTAL"],
    [188, "VV MAJ CAT WORKING", "VV ART WORKING", "CONVERTED", "MTD", "T2", "VV MAJ CAT CONVERTED INTO H/HH/G/N", "TOTAL"],
    [189, "VV MAJ CAT WORKING", "VV ART WORKING", "CONVERTED", "TD", "T2", "VV MAJ CAT CONVERTED INTO H/HH/G/N", "ZONE WISE"],
    [190, "VV MAJ CAT WORKING", "VV ART WORKING", "CONVERTED", "MTD", "T2", "VV MAJ CAT CONVERTED INTO H/HH/G/N", "ZONE WISE"],
    [191, "CCTV C-GRADE", "CCTV C-GRADE", "FLOOR HYGINE", "MTD", "T2", "CCTV C-GRADE", "TOTAL"],
    [192, "CCTV C-GRADE", "CCTV C-GRADE", "FLOOR HYGINE", "MTD", "T2", "CCTV C-GRADE", "ZONE WISE"],
    [193, "CCTV C-GRADE", "CCTV C-GRADE", "FLOOR HYGINE", "MTD", "T2", "CCTV C-GRADE", "STATE WISE"],
    [194, "CCTV C-GRADE", "CCTV C-GRADE", "FLOOR HYGINE", "MTD", "T2", "CCTV C-GRADE", "CLUSTER WISE"],
    [195, "CCTV C-GRADE", "CCTV C-GRADE", "FLOOR HYGINE", "MTD", "T2", "CCTV C-GRADE", "STORE WISE"],
    [196, "CCTV C-GRADE", "CCTV C-GRADE", "FLOOR HYGINE", "MONTH WISE", "T2", "CCTV C-GRADE", "TOTAL"],
    [197, "CCTV C-GRADE", "CCTV C-GRADE", "FLOOR HYGINE", "MONTH WISE", "T2", "CCTV C-GRADE", "ZONE WISE"],
    [198, "CCTV C-GRADE", "CCTV C-GRADE", "FLOOR HYGINE", "MONTH WISE", "T2", "CCTV C-GRADE", "STATE WISE"],
    [199, "CCTV C-GRADE", "CCTV C-GRADE", "FLOOR HYGINE", "MONTH WISE", "T2", "CCTV C-GRADE", "CLUSTER WISE"],
    [200, "CCTV C-GRADE", "CCTV C-GRADE", "FLOOR HYGINE", "MONTH WISE", "T2", "CCTV C-GRADE", "STORE WISE"],
    [201, "GAP REPORT", "GAP REPORT", "RELESASE", "TD", "T2", "GAP REPORT RELEASE", "TOTAL"],
    [202, "GAP REPORT", "GAP REPORT", "RELESASE", "TD", "T2", "GAP REPORT RELEASE", "ZONE WISE"],
    [203, "GAP REPORT", "GAP REPORT", "RELESASE", "MTD", "T2", "GAP REPORT RELEASE", "TOTAL"],
    [204, "GAP REPORT", "GAP REPORT", "RELESASE", "MTD", "T2", "GAP REPORT RELEASE", "ZONE WISE"],
    [205, "GAP REPORT", "GAP REPORT", "WORKING", "TD", "T2", "GAP REPORT WORKING COMP", "T2"],
    [206, "GAP REPORT", "GAP REPORT", "WORKING", "TD", "T2", "GAP REPORT WORKING COMP", "ZONE WISE"],
    [207, "GAP REPORT", "GAP REPORT", "WORKING", "MTD", "T2", "GAP REPORT WORKING COMP", "T2"],
    [208, "GAP REPORT", "GAP REPORT", "WORKING", "MTD", "T2", "GAP REPORT WORKING COMP", "ZONE WISE"],
    [209, "VV ART WORKING", "VV ART WORKING", "DR", "TD", "T2", "DR RAISED", "TOTAL"],
    [210, "VV ART WORKING", "VV ART WORKING", "DR", "TD", "T2", "DR RAISED", "ZONE WISE"],
    [211, "VV ART WORKING", "VV ART WORKING", "DR", "MTD", "T2", "DR RAISED", "TOTAL"],
    [212, "VV ART WORKING", "VV ART WORKING", "DR", "MTD", "T2", "DR RAISED", "ZONE WISE"],
    [213, "VV ART WORKING", "VV ART WORKING", "DR", "TD", "T2", "DR APPROVED", "TOTAL"],
    [214, "VV ART WORKING", "VV ART WORKING", "DR", "TD", "T2", "DR APPROVED", "ZONE WISE"],
    [215, "VV ART WORKING", "VV ART WORKING", "DR", "MTD", "T2", "DR APPROVED", "TOTAL"],
    [216, "VV ART WORKING", "VV ART WORKING", "DR", "MTD", "T2", "DR APPROVED", "ZONE WISE"],
    [217, "VV ART WORKING", "VV ART WORKING", "DR", "TD", "T2", "DR TRANSFER IN 0006", "TOTAL"],
    [218, "VV ART WORKING", "VV ART WORKING", "DR", "TD", "T2", "DR TRANSFER IN 0006", "ZONE WISE"],
    [219, "VV ART WORKING", "VV ART WORKING", "DR", "MTD", "T2", "DR TRANSFER IN 0006", "TOTAL"],
    [220, "VV ART WORKING", "VV ART WORKING", "DR", "MTD", "T2", "DR TRANSFER IN 0006", "ZONE WISE"],
    [221, "MONTH CLOSING", "MONTH CLOSING", "MONTH CLOSING CHEKCLIST", "MONTHLY", "T2", "MONTH CLOSING CHECKLIST", "T2"],
    [222, "MONTH CLOSING", "MONTH CLOSING", "MONTH CLOSING CHEKCLIST", "MONTHLY", "T2", "MONTH CLOSING CHECKLIST", "ZONE WISE"],
    [223, "MONTH CLOSING", "MONTH CLOSING", "SCORE CARD", "MONTHLY", "T2", "SCORE CARD", "T2"],
    [224, "MONTH CLOSING", "MONTH CLOSING", "SCORE CARD", "MONTHLY", "T2", "SCORE CARD", "ZONE WISE"],
    [225, "MONTH CLOSING", "MONTH CLOSING", "SCORE CARD", "MONTHLY", "T2", "SCORE CARD", "CLUSTER WISE"],
    [226, "MONTH CLOSING", "MONTH CLOSING", "SCORE CARD", "MONTHLY", "T2", "SCORE CARD", "STORE WISE"],
    [227, "MONTH CLOSING", "MONTH CLOSING", "HIT MISS", "MONTHLY", "T2", "HIT MISS", "T2"],
    [228, "MONTH CLOSING", "MONTH CLOSING", "HIT MISS", "MONTHLY", "T2", "HIT MISS", "ZONE WISE"],
    [229, "MONTH CLOSING", "MONTH CLOSING", "HIT MISS", "MONTHLY", "T2", "HIT MISS", "CLUSTER WISE"],
    [230, "MONTH CLOSING", "MONTH CLOSING", "HIT MISS", "MONTHLY", "T2", "HIT MISS", "STORE WISE"],
    [231, "INVENTORY", "INVENTORY", "V02", "TD", "T2", "V02 STOCK", "T2"],
    [232, "INVENTORY", "INVENTORY", "V02", "TD", "T2", "V02 STOCK", "ZONE WISE"],
    [233, "INVENTORY", "INVENTORY", "V02", "TD", "T2", "V02 STOCK", "SSN WISE"],
    [234, "INVENTORY", "INVENTORY", "V02", "TD", "T2", "V02 STOCK", "STATE WISE"]
  ];
  // one card per KPI and period: the TOTAL / ZONE / STATE / SSN / CLUSTER / STORE WISE rows of a KPI are its breakdown tabs, not separate cards
  var XL = [], XIX = {};
  var DROP = { 179: 1, 180: 1, 187: 1, 189: 1, 301: 1, 302: 1, 303: 1, 304: 1, 305: 1, 307: 1, 306: 1 };   // 11-Dec-2026 (user): VV ART / VV MAJ CAT CONVERTED INTO H/HH/G/N TD cards removed (MTD kept). 10-Dec-2026 (user): MANPOWER SHORTAGE removed. 08-Dec-2026 (user): DAY WISE SALE, SALE GROWTH TD/MTD, PSF · GM · AREA, SLAB WISE, HIGH STR C-ARTICLE removed
  XL0.forEach(function (x) {
    if (DROP[x[0]]) return;
    if (x[1] === "GAP REPORT") return;   // 07-Dec-2026: GAP REPORT release / working cards removed (user)
    var cart = x[1] === "SALE" && x[3] === "C-ART";
    // manpower KPIs grouped by their last word: one VACANT, one JOINED (TD + MTD) and one SEPARATED (TD + MTD) card
    var hrg = x[1] === "MANPOWER & PRODUCTIVITY" && /^(NON-MANAGEMENT|SM|ASM|FM|DCH|LP) (VACANT|JOINED|SEPERATED)$/.exec(x[6]);   // C-article has no same-store split: same store = total, one card
    // KPIs read from the same figures (all their numbers on one card): V01 manpower plan / target / scanning / productivity,
    // DR raised / approved / transfer in 0006, gap report release / working
    var same = x[1] === "MANPOWER & PRODUCTIVITY" && x[3] === "V01" ? "V01 TO 0001 · MANPOWER PLAN, TARGET, SCANNING & PRODUCTIVITY"
             : x[3] === "DR" ? "DR RAISED · APPROVED · TRANSFER IN 0006"
             : x[3] === "GRT" ? "0005 HU MADE VS DISPATCHED"
             : hrg ? "MANPOWER " + (hrg[2] === "SEPERATED" ? "SEPARATED" : hrg[2] === "VACANT" ? "SHORT / EXCESS" : hrg[2]) : "";
    var period = hrg && hrg[2] !== "VACANT" ? "TD / MTD" : x[4];
    var k = [x[1], cart ? "T2 SALE" : x[2], same ? "" : x[3], period, same || x[6]].join("|"), c = XIX[k];
    if (!c) { c = XIX[k] = x.slice(0, 8).concat([[], []]); c[7] = "TOTAL"; c[4] = period; if (cart) c[2] = "T2 SALE"; if (same) c[6] = same; XL.push(c); }
    if (c[8].indexOf(x[7]) < 0) c[8].push(x[7]);
    c[9].push(x[0]);
  });
  var KRAS = [];   // SUB DEPT sections, in the Excel's order
  XL.forEach(function (x) { if (KRAS.indexOf(x[1]) < 0) KRAS.push(x[1]); });
  var kst = { kra: "", freq: "" };
  // report sheets read only for the KPIs (not shown as cards)
  var KX = {
    ynsm: { id: "ynsm", api: "/api/v1/yes-no", page: "/yes-no", store: "SM_STORE" },
    cctv: { id: "cctv", api: "/api/v1/cctv-monitoring", page: "/cctv-monitoring", lv: { ZONE: "GAP_CGRADE" } }
  };
  function cardOf(id) { return KX[id] || CARDS.filter(function (c) { return c.id === id; })[0]; }
  var PENDING = {
  };
  function scopeName() {
    var v = st.scope.slice(2);
    return !st.scope ? "TOTAL" : st.scope[0] === "Z" ? dname("ZONE", v) : st.scope[0] === "S" ? "STATE " + v : st.scope[0] === "C" ? v + (NAMES.CLUSTER[up(v)] ? " · " + NAMES.CLUSTER[up(v)] : "")
         : st.scope[0] === "P" ? sname(v) : v;
  }
  function pathOf(c) { return (c.groups || []).map(norm).filter(Boolean).concat([norm(c.name)]).join(" / ").toUpperCase(); }
  // 17-Dec-2026 (user: MANPOWER SHORT / EXCESS showed "columns not found"): the HR Dashboard's 13-Dec layout heads the total
  // "TOTAL STAFF AS PER SEAT MASTER" (was TOTAL)
  var HRTOT = "HIERARCHY BGT VS ACT / TOTAL STAFF AS PER SEAT MASTER";
  function colOf(m, p) {
    p = up(p);
    for (var i = 0; i < m.cols.length; i++) if (pathOf(m.cols[i]) === p) return i;
    for (i = 0; i < m.cols.length; i++) { var q = pathOf(m.cols[i]); if (q.slice(-p.length) === p) return i; }
    return -1;
  }
  // ── every KPI card: its figures for the scope + a breakdown by STATE / ZONE / CLUSTER (and SEASON / GAP REPORT where it has one)
  // store -> {zone, state, cluster} from the bundle's RXL (else MRST) rows
  var SMAP = null;
  function storeMap() {
    if (!SMAP) (SMAP = Promise.all([vrows(cardOf("rxl")).catch(function () { return []; }), vrows(cardOf("mrst")).catch(function () { return []; })]).then(function (ls) {
      var at = {}; ls[1].concat(ls[0]).forEach(function (r) { at[up(r.code)] = r; });
      return at;
    })).catch(function () { SMAP = null; });
    return SMAP;
  }
  function lkey(r, L) { return norm(L === "STATE" ? r.state : L === "CLUSTER" ? r.cluster : L === "SSN" ? r.ssn : L === "STORE" ? r.code : L === "SLAB" ? r.slab : L === "SUB CAT" ? r.sc : r.zone) || "(BLANK)"; }
  function byLevel(rows, L, agg, sortKey) {
    var g = {}; rows.forEach(function (r) { var k = lkey(r, L); (g[k] = g[k] || []).push(r); });
    var out = Object.keys(g).map(function (k) { return [k, agg(g[k])]; });
    if (sortKey) out.sort(function (a, b) { return (n(b[1][sortKey]) || 0) - (n(a[1][sortKey]) || 0); });
    else out.sort(function (a, b) { return a[0].localeCompare(b[0], "en", { numeric: true }); });
    return out;
  }
  // a report's figures: TOTAL / scope from its zone-wise sheet, the breakdown from its zone- or cluster-wise sheet
  // a report's figures from its store-wise sheet, each store placed by the store map (zone / state / cluster): the state scope and STATE WISE
  var SCD = /^(ST ?[-_]? ?CD|ST ?CODE|STORE ?CODE|STORE ?CD|STOREID|STORE ID|EMP WORK LOC-CD)$/, SCD0 = SCD;   // SCD0: the same, for functions that declare their own SCD
  // 10-Dec-2026: a report's store sheet comes 200 rows a page - every page is read (before, only the first 200 stores were summed)
  var STALL = {};
  function loadStoreAll(c) {
    var s = src(c, "STORE"); if (!s) return Promise.resolve(null);
    var key = c.id + "|" + s.sheet + "|" + s.lvl + "|" + cday(c);
    if (STALL[key]) return STALL[key];
    STALL[key] = load(c, "STORE").then(function (m) {
      if (!m || !(m.total > m.rows.length) || c.virtual) return m;
      var base = c.api + "/" + encodeURIComponent(s.sheet) + "?" + (s.lvl ? "lvl=" + s.lvl + "&" : "") + (cday(c) ? "d=" + cday(c) + "&" : ""), size = m.rows.length, calls = [];
      for (var off = size; off < m.total && calls.length < 40; off += size) calls.push(limited(base + "offset=" + off));
      return Promise.all(calls).then(function (js) {
        var all = m.rows.slice(); js.forEach(function (j) { all = all.concat(j.rows || []); });
        var o = {}; for (var k in m) o[k] = m[k]; o.rows = all; return o;
      });
    }).catch(function (e) { delete STALL[key]; throw e; });
    return STALL[key];
  }
  function packStore(c, want, L, strict) {
    return Promise.all([loadStoreAll(c), storeMap(), bundle()]).then(function (r) {
      var m = r[0], at = r[1];
      if (!m) throw new Error("No store view.");
      var sc = -1; m.lab.forEach(function (k) { if (sc < 0 && SCD.test(up(norm(m.cols[k].name)))) sc = k; });
      if (sc < 0) throw new Error("The report's store sheet has no store code column.");
      var ix = {}; Object.keys(want).forEach(function (k) { ix[k] = colOf(m, want[k]); });
      var miss = Object.keys(ix).filter(function (k) { return ix[k] < 0; });   // a column the store sheet lacks stays blank
      if (strict && miss.length) { var er = new Error("store sheet lacks " + want[miss[0]]); er.fallback = true; throw er; }
      if (miss.length === Object.keys(ix).length) throw new Error("Column not found in the report's store sheet: " + want[miss[0]]);
      var rows = inScope(m.rows.filter(function (x) { return !isTot(m, x) && norm(x[sc]) && (!ACTIVE || ACTIVE[up(x[sc])]); }).map(function (x) {
        var a = at[up(x[sc])] || {}; return { code: up(x[sc]), zone: a.zone || "", state: a.state || "", cluster: a.cluster || "", slab: a.slab || "", x: x };
      }));
      function sum(rs) { var o = {}; Object.keys(ix).forEach(function (k) { var s = null; if (ix[k] >= 0) rs.forEach(function (q) { var v = n(q.x[ix[k]]); if (v !== null) s = (s || 0) + v; }); o[k] = s; }); return o; }
      return { tot: sum(rows), rows: byLevel(rows, L === "TERRITORY" ? "ZONE" : L, sum),
               page: c.page + "?sheet=" + encodeURIComponent(src(c, "STORE").sheet) + dq(c), state: true };
    });
  }
  function packVals(id, want, L, scope) {   // scope: overrides the picked Scope (09-Dec-2026: GRT cards = territory 2 only)
    var c = cardOf(id), lv = L === "CLUSTER" ? "CLUSTER" : "ZONE", sc0 = scope !== undefined ? scope : st.scope;
    if ((sc0[0] === "S" || sc0[0] === "C" || sc0[0] === "P" || L === "STATE" || L === "STORE") && levelsOf(c).indexOf("STORE") >= 0) return packStore(c, want, L);
    if (sc0[0] === "P") return Promise.reject(new Error("This report has no store-wise sheet: pick a cluster or zone."));
    // 10-Dec-2026 (user): active stores only - a report with a store sheet is summed from it (closed stores left out);
    // when that sheet lacks a column the zone / cluster sheet is used as before (it cannot leave out a closed store)
    if (scope === undefined && levelsOf(c).indexOf("STORE") >= 0)
      return packStore(c, want, L, true).catch(function (e) { if (e && e.fallback) return packZone(); throw e; });
    return packZone();
    function packZone() { return Promise.all([load(c, sc0[0] === "C" && src(c, "CLUSTER") ? "CLUSTER" : "ZONE"), lv === "ZONE" ? null : load(c, lv)]).then(function (ms) {
      var m = ms[0], mb = ms[1] || ms[0];
      if (!m) throw new Error("No zone view.");
      function cols(mm) {
        var ix = {}; Object.keys(want).forEach(function (k) { ix[k] = colOf(mm, want[k]); });
        var miss = Object.keys(ix).filter(function (k) { return ix[k] < 0; });
        if (miss.length) throw new Error("Column not found in the report: " + want[miss[0]]);
        return ix;
      }
      var ix = cols(m), ib = cols(mb);
      function pick(r, x) { var o = {}; Object.keys(x).forEach(function (k) { o[k] = n(r[x[k]]); }); return o; }
      function sum(rs, x) { var o = {}; Object.keys(x).forEach(function (k) { var s = null; rs.forEach(function (r) { var v = n(r[x[k]]); if (v !== null) s = (s || 0) + v; }); o[k] = s; }); return o; }
      var sc = sc0, v = sc.slice(2);
      if (sc[0] === "S") throw new Error("State view: this report has no store-wise sheet, so it can't be cut by state. Pick TOTAL or a zone.");
      function inSc(mm, r) {
        if (!sc) return true;
        if (sc[0] === "C") return mm.cc >= 0 && norm(r[mm.cc]) === v;
        var z = mm.zc >= 0 ? norm(r[mm.zc]) : "";
        if (!z && mm.tc >= 0 && sc[0] === "T") return norm(r[mm.tc]) === v;
        return sc[0] === "T" ? z.indexOf(v + "-") === 0 : z === v;
      }
      var body = m.rows.filter(function (r) { return !isTot(m, r) && (m.zc >= 0 && norm(r[m.zc]) || sc[0] === "C") && inSc(m, r); });
      var t = !sc ? (m.rows.filter(function (r) { return isTot(m, r); })[0] || m.sub) : null;
      var kc = lv === "CLUSTER" ? mb.cc : mb.zc;
      var rows = kc < 0 ? [] : mb.rows.filter(function (r) { return !isTot(mb, r) && norm(r[kc]) && inSc(mb, r); })
        .map(function (r) { return [norm(r[kc]), pick(r, ib)]; });
      return { tot: t ? pick(t, ix) : sum(body, ix), rows: rows,
               page: c.page + "?sheet=" + encodeURIComponent(src(c, lv).sheet) + (c.store ? "&lvl=" + lv : "") + dq(c) };
    }); }
  }
  function rxlVals(per, ss, L) {
    return vrows(cardOf("rxl")).then(function (rows) {
      rows = inScope(rows);
      function agg(rs) {
        var o = {}; rs.forEach(function (r) { for (var f in r.f) o[f] = (o[f] || 0) + r.f[f]; });
        var a = ss ? o[per + "_SSCY"] : o[per + "_ACTUAL"], l = ss ? o[per + "_SSLY"] : o[per + "_LYSP"];
        var ba = o[per + "_BUDGET_ACH"] !== undefined ? o[per + "_BUDGET_ACH"] : o[per + "_BUDGET"];
        var nss = rs.filter(function (r) { return (r.f[per + "_SSLY"] || 0) > 0; }).length;
        return { bgt: o[per + "_BUDGET"], act: a, ly: l, gr: gr(a, l), ach: dv(o[per + "_ACTUAL_BGT"], ba),
                 gap: (o[per + "_ACTUAL_BGT"] || 0) - (ba || 0), lgap: a === undefined || l === undefined ? null : (a || 0) - (l || 0), nss: nss, n: rs.length };
      }
      return { tot: agg(rows), rows: byLevel(rows, L, agg, "act"), page: "/rxl" };
    });
  }
  // C-article sale per store from the bundle, in QTY (value alongside)
  var CARTP = null;
  function cartVals(per, L) {
    if (!CARTP) (CARTP = Promise.all([limited("/api/v1/retail-ops-dashboard/cart"), storeMap()]).then(function (r) {
      var d = r[0].data || {}, at = r[1];
      return { date: d.td_date, rows: (d.stores || []).map(function (s) {
        var a = at[up(s.PLANT)] || {}, f = {};
        ["TD_V", "TD_Q", "PD_V", "PD_Q", "MTD_V", "MTD_Q", "LMTD_V", "LMTD_Q"].forEach(function (k) { f[k] = n(s[k]) || 0; });
        f.LW_Q = n(s.LW_Q) || 0; f.LW_V = n(s.LW_V) || 0;
        return { code: s.PLANT, zone: a.zone || "", state: a.state || "", cluster: a.cluster || "", ssn: norm(s.SSN), f: f };
      }), lwDate: (d.stores || []).map(function (s) { return s.LW_DATE; }).filter(Boolean)[0] };
    }).then(function (d) {   // last year: a separate bundle part (its own view); missing -> no LY
      return Promise.all([part("cartly").catch(function () { return null; }), storeMap()]).then(function (r) {
        var j = r[0], at = r[1];
        d.hasLy = !!(j && (j.data.stores || []).length); d.lyDate = j && j.data.date;
        if (d.hasLy) j.data.stores.forEach(function (s) {
          var a = at[up(s.PLANT)] || {};
          d.rows.push({ code: s.PLANT, zone: a.zone || "", state: a.state || "", cluster: a.cluster || "", ssn: "", ly: true,
                        f: { LY_TD_Q: n(s.LY_TD_Q) || 0, LY_TD_V: n(s.LY_TD_V) || 0, LY_MTD_Q: n(s.LY_MTD_Q) || 0, LY_MTD_V: n(s.LY_MTD_V) || 0 } });
        });
        return d;
      });
    })).catch(function () { CARTP = null; });
    return CARTP.then(function (d) {
      // 10-Dec-2026 (user): as the C-ARTICLE REPORT - TD vs the previous day (P-day), MTD vs last month's same days (L-MTD); growth on value
      var rows = inScope(d.rows), cp = per === "TD" ? "PD" : "LMTD", lk = "LY_" + per + "_Q", lkv = "LY_" + per + "_V";
      function agg(rs) {
        var o = {}; rs.forEach(function (r) { for (var f in r.f) o[f] = (o[f] || 0) + r.f[f]; });
        var q = o[per + "_Q"] || 0, c = o[cp + "_Q"] || 0, l = d.hasLy ? o[lk] || 0 : null;
        var v = o[per + "_V"] || 0, cv = o[cp + "_V"] || 0, lv = d.hasLy ? o[lkv] || 0 : null;
        var lw = per === "TD" ? o.LW_Q || 0 : null;   // 15-Dec-2026 (user, point 10): last week's same day (TD - 7), quantity
        return { q: q, cq: c, ly: l, v: v, cv: cv, lyv: lv, lw: lw, gc: gr(v, cv), gl: lv === null ? null : gr(v, lv), gcq: gr(q, c), glq: l === null ? null : gr(q, l),
                 glw: lw === null ? null : gr(q, lw) };
      }
      var lv = L === "SSN" ? rows.filter(function (r) { return !r.ly; }) : rows;   // last year has no season split
      return { tot: agg(rows), rows: byLevel(lv, L, agg, "q"), date: d.date, lwDate: d.lwDate, lyDate: d.lyDate, hasLy: d.hasLy, ssnNoLy: L === "SSN" };
    });
  }
  // season sale per store x SSN from the bundle
  var SSNP = null;
  function ssnVals(per, ss, L, allSeasons) {
    if (!SSNP) (SSNP = Promise.all([limited("/api/v1/retail-ops-dashboard/ssn"), storeMap()]).then(function (r) {
      var d = r[0].data || {}, at = r[1];
      return { date: d.date, rows: (d.stores || []).map(function (s) {
        var a = at[up(s.ST_CD)] || {};
        return { code: s.ST_CD, zone: s.ZONE_CODE || a.zone || "", state: s.STATE || a.state || "", cluster: a.cluster || "", ssn: norm(s.SSN) || "(BLANK)",
                 f: { TD_V: n(s.TD_V) || 0, TD_LY: n(s.TD_LY) || 0, MTD_V: n(s.MTD_V) || 0, MTD_LY: n(s.MTD_LY) || 0 } };
      }) };
    })).catch(function () { SSNP = null; });
    return SSNP.then(function (d) {
      var rows = inScope(d.rows), all = 0;
      if (ss) {   // same store: the store sold something last year in the period (any season)
        var lyst = {}; rows.forEach(function (r) { lyst[r.code] = (lyst[r.code] || 0) + r.f[per + "_LY"]; });
        rows = rows.filter(function (r) { return lyst[r.code] > 0; });
      }
      rows.forEach(function (r) { all += r.f[per + "_V"]; });
      var sr = allSeasons ? rows : rows.filter(function (r) { return r.ssn !== "A"; });
      function agg(rs) { var a = 0, l = 0; rs.forEach(function (r) { a += r.f[per + "_V"]; l += r.f[per + "_LY"]; }); return { act: a, ly: l, gr: gr(a, l) }; }
      var t = agg(sr); t.share = dv(t.act, all);
      var seasons = []; sr.forEach(function (r) { if (seasons.indexOf(r.ssn) < 0) seasons.push(r.ssn); });
      var out;
      if (L === "SEASON") {
        var g = {}; sr.forEach(function (r) { (g[r.ssn] = g[r.ssn] || []).push(r); });
        out = Object.keys(g).map(function (k) { return [k, agg(g[k])]; }).sort(function (a, b) { return b[1].act - a[1].act; });
      } else out = byLevel(sr, L, agg, "act");
      return { tot: t, date: d.date, seasons: seasons.sort(), rows: out };
    });
  }
  // a per-store dataset of the bundle summed for the scope + by level
  var SAGG = {};
  function upper(v) { return up(v); }
  function storeAgg(url, pick, L) {
    if (!SAGG[url]) (SAGG[url] = Promise.all([limited(url), storeMap(), bundle()]).then(function (r) {
      var d = r[0].data || {}, at = r[1], hasMap = Object.keys(at).length > 0;   // no RXL / MRST access: every store counts (no split)
      return { date: d.date, raw: (d.stores || []).map(function (s) {
        var k = upper(s.ST_CD || s.STORE_CODE || s.ST || s.PLANT), a = at[k] || {};
        return { s: s, code: k, zone: a.zone || "", state: a.state || "", cluster: a.cluster || "", slab: a.slab || "", ssn: norm(s.SSN), sc: norm(s.SC),
                 known: (!hasMap || !!at[k]) && (!ACTIVE || !!ACTIVE[k]) };   // 10-Dec-2026: active stores only
      }) };
    })).catch(function () { delete SAGG[url]; });
    return SAGG[url].then(function (d) {
      var rows = inScope(d.raw.filter(function (r) { return r.known; })).map(function (r) { r.o = pick(r.s); return r; }).filter(function (r) { return r.o; });
      function agg(rs) { var o = {}; rs.forEach(function (r) { for (var k in r.o) o[k] = (o[k] || 0) + r.o[k]; }); return o; }
      return { date: d.date, tot: agg(rows), rows: L ? byLevel(rows, L, agg) : [] };
    });
  }
  // ── OPS DASHBOARD IN 1 PAGE 2.xlsx (layout only): [no, SUB DEPT, KRA, KPI MEASUREMENT, TARGET (period), ACTUAL, LAST YEAR / KPI, TYPE]
  // every row -> a source in V2Pulse; TYPE picks the card's first breakdown (T2 / TOTAL = the picked Scope's total)
  var ST3 = ["STATE", "ZONE", "CLUSTER"], ZC = ["ZONE", "CLUSTER"];
  var TYPELV = { "DAY WISE": "DAY", "ZONE WISE": "ZONE", "STATE WISE": "STATE", "SSN WISE": "SSN", "CLUSTER WISE": "CLUSTER", "STORE WISE": "STORE", "SLAB WISE": "SLAB" };
  function kpiOf(x) {   // what the row measures: {k: kind, per: TD|MTD, ...}
    var sub = x[1], kra = x[2], meas = x[3], period = x[4], q = x[6], per = /^MTD/.test(period) ? "MTD" : "TD";
    var desg = (q.match(/^(SM|ASM|FM|DCH|LP) (VACANT|JOINED|SEPERATED)$/) || []);
    if (q === "GRT BGT VS ACT") return { k: "grtbgt", per: per };   // 10-Dec-2026 (user): back to SAP 0005, season S, 01-date BGT (grtbgt_prodx = the retail app version, kept)
    if (q === "0005 HU MADE VS DISPATCHED") return { k: "grt2", per: per };
    if (q === "STAFF DRESS") return { k: "sdress", per: per };
    if (q === "BARCODE ISSUE") return { k: "bci", per: per };
    var bt = /^BARCODE ISSUE · (NBC|WBC|POS NOT SCAN ARTICLE \(BILLING\))$/.exec(q);
    if (bt) return { k: "bcit", per: "CM", t: bt[1] === "NBC" || bt[1] === "WBC" ? bt[1] : "BIL", tab: bt[1] === "NBC" || bt[1] === "WBC" ? bt[1] : "BILLING", lab: bt[1] };
    if (q === "MERCHANDISE ISSUES") return { k: "miss", per: per };
    if (q === "MERCHANDISE ISSUES · SUB CAT") return { k: "missc", per: "ALL" };
    if (q === "CM VISIT STORE") return { k: "cmv", per: per };
    if (q === "DISCOUNT TABLE") return { k: "dti", per: per };
    var hg = /^MANPOWER (SHORT \/ EXCESS|SHORTAGE|JOINED|SEPARATED)$/.exec(q);
    if (hg) return { k: "hrgrp", what: hg[1] === "SHORT / EXCESS" ? "VACANT" : hg[1], per: per };
    if (q === "L7D-HIGH STR C-ART") return { k: "cstr", per: "L7D" };
    if (q === "TD-DAY WISE") return { k: "saleday", per: "TD" };
    if (/^(TD|MTD)-GROWTH$/.test(q)) return { k: "grow", per: per };
    if (q === "MTD-PSF") return { k: "psf", per: "MTD" };
    if (q === "MTD-SLAB") return { k: "slab", per: "MTD" };
    if (q === "L7D-HIGH STR C-ART") return { k: "cstr", per: "L7D" };
    if (sub === "SALE") return { k: meas === "C-ART" ? "cart" : "sale", ss: /SAME STORE/.test(kra), per: per };
    if (meas === "0017 STOCK" || meas === "0006 STOCK") return { k: "stock", sloc: meas.slice(0, 4), per: per };
    if (/^V01>1/.test(meas)) return { k: "v01", per: per };
    if (sub === "MANPOWER & PRODUCTIVITY" && meas === "V01") return { k: "v01prod", per: per, q: q };
    if (meas === "GRT") return { k: "grt", made: /MADE/.test(q), per: per };
    if (q === "NON-MANAGEMENT VACANT" || desg[2] === "VACANT") return { k: "vacant", d: desg[1] || "", per: per };
    if (desg[2] === "JOINED" || desg[2] === "SEPERATED") return { k: "hrmove", d: desg[1], sep: desg[2] === "SEPERATED", per: per };
    if (sub === "VV ART WORKING" && meas === "WORKING") return { k: "vvwork", id: "vvx", per: per };
    if (sub === "VV MAJ CAT WORKING" && meas === "WORKING") return { k: "vvwork", id: "vvm", per: per };
    if (meas === "APPROVAL") return { k: "vvappr", per: per };
    if (meas === "CONVERTED") return { k: "vvconv", id: sub === "VV MAJ CAT WORKING" ? "vvm" : "vvx", per: per };
    if (meas === "DR") return { k: "dr", q: q, per: per };
    if (sub === "CCTV C-GRADE") return { k: period === "MONTH WISE" ? "cctvm" : "cctv", per: per };
    if (sub === "GAP REPORT") return { k: "gap", rel: /RELEASE/.test(q), per: per };
    if (meas === "V02") return { k: "v02", per: per };
    if (q === "CM / ZM SCORECARD STATUS") return { k: "mgrsc", per: "MTD" };
    if (sub === "MONTH CLOSING" && meas === "SCORE CARD") return { k: "score", per: "MTD" };
    if (sub === "MONTH CLOSING" && /CHE?C?KLIST|CHEKCLIST/.test(meas)) return { k: "mclose", per: "MTD" };
    if (sub === "MONTH CLOSING") return { k: "pending", why: meas === "SCORE CARD"
      ? "Found the source: the Karma checklists 'STORE SCORECARD REVIEW' (store) and 'SCORECARD FOR CM / RM / ZM' in the retail app data. They are not yet built into a V2Pulse report; tell me how the score card total is worked out (marks out of what) and I'll add it."
      : "No source found for '" + q + "' in Snowflake, the retail app (Karma) or V2Pulse. Tell me where the team records it (app screen, checklist or sheet) and I'll trace it." };
    return { k: "pending", why: "No source mapped yet." };
  }
  function kpiLevels(x) {   // 17-Dec-2026: the card's breakdowns less the levels above the picked filter; a cluster / store adds STORE
    var lv = kpiLevels0(x).filter(function (l) { return !lvHidden(l); }), sc = st.scope[0];
    if ((sc === "C" || sc === "P") && lv.indexOf("STORE") < 0 && kpiLevels0(x).length) lv.push("STORE");
    return lv;
  }
  function kpiLevels0(x) {
    var o = kpiOf(x);
    switch (o.k) {
      case "sale": return st.month ? ST3.concat(["SLAB"]) : ST3.concat(["SSN", "SLAB"]);
      case "cart": return ST3.concat(["SSN"]);
      case "saleday": return ["DAY"];
      case "grow": case "psf": return ST3.concat(["SLAB", "STORE"]);
      case "slab": return ["SLAB", "ZONE", "STATE"];
      case "stock": return ["SSN"].concat(ST3).concat(["SLAB"]);
      case "v01": return ["SSN"].concat(ST3, ["STORE"]);   // 10-Dec-2026 (user): STORE tab after CLUSTER
      case "v01prod": return ZC.concat(["SSN"]);
      case "grt": case "hrmove": case "grt2": return ST3;
      case "grtbgt": return ["ZONE", "STATE", "CLUSTER", "STORE", "SSN"];   // 10-Dec-2026 (user): STORE after CLUSTER, SSN tab
      case "grtbgt_prodx": return ["ZONE", "CLUSTER", "STORE"];   // 10-Dec-2026 (user): STORE tab after CLUSTER
      case "hrgrp": return o.what === "VACANT" ? ["DESIGNATION", "ZONE", "STATE", "CLUSTER", "STORE"] : o.what === "SHORTAGE" ? ["DESIGNATION", "ZONE", "STATE", "CLUSTER", "STORE"]
                                                 : ["DESIGNATION", "STATE", "ZONE", "CLUSTER"];
      case "cstr": return ST3.concat(["SLAB", "STORE"]);
      case "gap": return ["GAP REPORT"].concat(ST3);
      case "cctv": case "cctvm": return ["ZONE", "CLUSTER", "STATE", "STORE"];
      case "mclose": case "score": return ["ZONE", "CLUSTER", "STATE", "STORE"];
      case "sdress": return ["ZONE", "STATE", "CLUSTER", "STORE"];
      case "bci": case "bcit": return ["ZONE", "STATE", "CLUSTER", "STORE"];
      case "cmv": return ["ZONE", "STATE", "CLUSTER", "STORE"];
      case "dti": return ["ZONE", "STATE", "CLUSTER", "STORE"];
      case "missc": return ["SUB CAT", "ZONE", "STATE", "CLUSTER", "STORE"];
      case "miss": return ["ZONE", "STATE", "CLUSTER", "STORE", "SUB CAT"];   // 23-Dec-2026 (user): SUB CAT tab after STORE
      case "v02": return ["ZONE", "STATE", "CLUSTER", "SSN", "STORE"];
      case "mgrsc": return ["ROLE", "MANAGER", "ZONE", "CLUSTER", "STATE"];
      case "pending": return [];
      case "vvwork": case "vvappr": case "vvconv": case "vacant": return ZC.concat(["STATE"]);   // 08-Dec-2026: state-wise from the store sheet
      default: return ZC;
    }
  }
  function defLevel(x, levels) {
    if (kpiOf(x).k === "hrgrp") return "DESIGNATION";
    if (kpiOf(x).k === "cstr") return "ZONE";
    if (kpiOf(x).k === "mgrsc") return "ROLE";
    if (kpiOf(x).k === "missc") return "SUB CAT";
    var want = (x[8] || []).map(function (t) { return TYPELV[t]; }).filter(function (l) { return l && levels.indexOf(l) >= 0; })[0];   // the Excel's first breakdown
    return want || levels[0];
  }
  function lvNote(x, levels) {   // the card's Excel TYPEs the source cannot split by
    return (x[8] || []).map(function (t) {
      var want = TYPELV[t];
      if (!want || levels.indexOf(want) >= 0 || !levels.length) return "";
      return want === "SLAB"
        ? "SLAB WISE: the stock data in Snowflake has no price / ageing slab for 0017 / 0006 stock. Tell me which slab (MRP or ageing) and its source."
        : t + ": this source has no " + want.toLowerCase() + " split.";
    }).filter(Boolean).join(" ");
  }
  // stores in the picked scope per level (the base for "filled by x of y stores")
  function storeCount(L) {
    return storeMap().then(function (at) {
      var rows = inScope(Object.keys(at).map(function (k) { return at[k]; })), g = {};
      rows.forEach(function (r) { var k = lkey(r, L); g[k] = (g[k] || 0) + 1; });
      return { tot: rows.length, by: g };
    });
  }
  // MONTH CLOSING CHECKLIST (SM + ASM monthly review checklists) and SCORE CARD (STORE SCORECARD REVIEW), this month vs last month
  function kMonth(o, L, done) {
    var mc = o.k === "mclose";
    var pick = mc ? function (s) { return { F: n(s.SM_M) > 0 || n(s.ASM_M) > 0 ? 1 : 0, FL: n(s.SM_L) > 0 || n(s.ASM_L) > 0 ? 1 : 0 }; }
                  : function (s) { var o2 = { R: n(s.N_M) > 0 ? 1 : 0, RL: n(s.N_L) > 0 ? 1 : 0 }; ["N", "DONE", "PEND", "SCN", "ACT_SUM", "ACT_PAIR", "BGT_PAIR"].forEach(function (f) { o2[f] = n(s[f + "_M"]) || 0; o2[f + "L"] = n(s[f + "_L"]) || 0; }); return o2; };
    return Promise.all([storeAgg("/api/v1/retail-ops-dashboard/" + o.k, pick, L), storeCount(L)]).then(function (a) {
      var v = a[0], t = v.tot, cnt = a[1], ST = cnt.tot;
      // every zone / cluster / state / store of the scope, also those with nothing filled (BGT = its number of stores)
      var got = {}; v.rows.forEach(function (r) { got[r[0]] = r[1]; });
      v.rows = Object.keys(cnt.by).sort(function (x, y) { return x.localeCompare(y, "en", { numeric: true }); }).map(function (k) { return [k, got[k] || {}]; });
      function srt(rows) { return L === "STORE" ? rows.sort(function (a, b) { return (a[1][1] || 0) - (b[1][1] || 0) || a[0].localeCompare(b[0], "en", { numeric: true }); }) : rows; }
      var mon = v.date ? ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"][Number(String(v.date).slice(5, 7)) - 1] : "THIS MONTH";
      if (mc) return done({ tiles: [["BGT (STORES)", ST, "n"], ["ACT (FILLED " + mon + ")", t.F || 0, "n"], ["PENDING", Math.max(0, ST - (t.F || 0)), "n"],
                                    ["FILLED LAST MONTH", t.FL || 0, "n"]],
                             ach: dv(t.F, ST),
                             head: ["BGT", "ACT", "PENDING", "ACH %"], kinds: ["n", "n", "n", "p"],
                             rows: srt(v.rows.map(function (r) { var s = cnt.by[r[0]] || 0, f = r[1].F || 0; return [r[0], [s, f, Math.max(0, s - f), dv(f, s)]]; })),
                             page: "/emp-wise-yn",
                             note: "Store wise: BGT = stores in scope; ACT = stores with the month closing checklist filled this month (" + mon + ") in the retail app ('14. SM Y/N MONTHLY TASK & REVIEW (1M)' or '7.ASM Y/N MONTHLY REPORT REVIEW'). Ach % = ACT / BGT." });
      var avg = t.SCN ? t.ACT_SUM / t.SCN / 100 : null;
      return done({ tiles: [["BGT (STORES)", ST, "n"], ["ACT (REVIEWED " + mon + ")", t.R || 0, "n"], ["PENDING", Math.max(0, ST - (t.R || 0)), "n"],
                            ["AVG SCORE (OF 100)", avg === null ? null : Math.round(avg * 1000) / 10, "n"], ["REVIEWED LAST MONTH", t.RL || 0, "n"]],
                   ach: dv(t.R, ST),
                   head: ["BGT", "ACT", "PENDING", "ACH %", "AVG SCORE"], kinds: ["n", "n", "n", "p", "p"],
                   rows: srt(v.rows.map(function (r) { var s = cnt.by[r[0]] || 0, q = r[1], a = q.R || 0; return [r[0], [s, a, Math.max(0, s - a), dv(a, s), q.SCN ? q.ACT_SUM / q.SCN / 100 : null]]; })),
                   page: "",
                   note: "Store wise: BGT = stores in scope; ACT = stores with the retail app checklist 'STORE SCORECARD REVIEW' done this month (" + mon + "). Ach % = ACT / BGT. Avg score = ACT score after CM review, out of 100." });
    });
  }
  // 21-Dec-2026 STAFF DRESS: retail app checklist DAILY ATTENDANCE SUMMURY (store, daily) dress answers. TD = the latest day 100+ stores
  // filled; MTD sums staff-days from the 1st. Every store of the scope is in the BGT, also those that filled nothing. Same figures as the
  // STAFF DRESS report (/ro-card/sdress, rocards.py).
  function kDress(o, L, done) {
    var td = o.per === "TD", F = ["UNIF_BGT", "DRESS_AVL", "PRES", "IN_UNIF", "WO_UNIF", "MG_UNIF_BGT", "MG_UNIF_ACT", "MG_IN_UNIF"], MF = ["PRES", "IN_UNIF", "WO_UNIF", "MG_IN_UNIF"];
    var pick = function (s) { var r = { F: n(s.TD_F) || 0, MF: n(s.MTD_F) || 0 }; F.forEach(function (f) { r["T_" + f] = n(s["TD_" + f]) || 0; }); MF.forEach(function (f) { r["M_" + f] = n(s["MTD_" + f]) || 0; }); return r; };
    return Promise.all([storeAgg("/api/v1/retail-ops-dashboard/sdress", pick, L), storeCount(L)]).then(function (a) {
      var v = a[0], t = v.tot, cnt = a[1], ST = cnt.tot, days = v.date ? Number(String(v.date).slice(8, 10)) : 0;
      var got = {}; v.rows.forEach(function (r) { got[r[0]] = r[1]; });
      var keys = Object.keys(cnt.by).sort(function (x, y) { return x.localeCompare(y, "en", { numeric: true }); });
      var day = v.date ? String(v.date).slice(0, 10) : "-";
      if (td) return done({
        tiles: [["STORES FILLED", t.F || 0, "n"], ["OF STORES", ST, "n"], ["UNIFORM BGT", t.T_UNIF_BGT || 0, "n"], ["DRESS AVAILABLE", t.T_DRESS_AVL || 0, "n"],
                ["DRESS AVL %", dv(t.T_DRESS_AVL, t.T_UNIF_BGT), "p"], ["PRESENT STAFF", t.T_PRES || 0, "n"], ["IN UNIFORM", t.T_IN_UNIF || 0, "n"],
                ["WITHOUT UNIFORM", t.T_WO_UNIF || 0, "n"], ["IN UNIFORM %", dv(t.T_IN_UNIF, t.T_PRES), "p"]],
        ach: dv(t.T_IN_UNIF, t.T_PRES),
        head: ["STORES", "FILLED", "UNIF BGT", "DRESS AVL", "AVL %", "PRESENT", "IN UNIF", "W/O UNIF", "IN UNIF %"], kinds: ["n", "n", "n", "n", "p", "n", "n", "n", "p"],
        rows: keys.map(function (k) { var q = got[k] || {}; return [k, [cnt.by[k] || 0, q.F || 0, q.T_UNIF_BGT || 0, q.T_DRESS_AVL || 0, dv(q.T_DRESS_AVL, q.T_UNIF_BGT),
                                                                         q.T_PRES || 0, q.T_IN_UNIF || 0, q.T_WO_UNIF || 0, dv(q.T_IN_UNIF, q.T_PRES)]]; }),
        note: "TD " + day + ": retail app checklist DAILY ATTENDANCE SUMMURY, filled by each store daily (staff dress questions from 23-Nov-2026). Uniform BGT = 2 per staff as per hierarchy; dress available = the store's count; IN UNIFORM % = staff in uniform / present staff. TD = the latest day at least 100 stores filled." });
      var bgt = ST * days;
      return done({
        tiles: [["STORE-DAYS FILLED", t.MF || 0, "n"], ["OF STORE-DAYS", bgt, "n"], ["FILLED %", dv(t.MF, bgt), "p"], ["PRESENT STAFF-DAYS", t.M_PRES || 0, "n"],
                ["IN UNIFORM STAFF-DAYS", t.M_IN_UNIF || 0, "n"], ["WITHOUT UNIFORM STAFF-DAYS", t.M_WO_UNIF || 0, "n"], ["IN UNIFORM %", dv(t.M_IN_UNIF, t.M_PRES), "p"]],
        ach: dv(t.M_IN_UNIF, t.M_PRES),
        head: ["STORE-DAYS", "FILLED", "FILLED %", "PRESENT", "IN UNIF", "W/O UNIF", "IN UNIF %"], kinds: ["n", "n", "p", "n", "n", "n", "p"],
        rows: keys.map(function (k) { var q = got[k] || {}, b = (cnt.by[k] || 0) * days; return [k, [b, q.MF || 0, dv(q.MF, b), q.M_PRES || 0, q.M_IN_UNIF || 0, q.M_WO_UNIF || 0, dv(q.M_IN_UNIF, q.M_PRES)]]; }),
        note: "MTD: the 1st of the month to " + day + ", retail app checklist DAILY ATTENDANCE SUMMURY. Store-days = stores x days; staff-days = the daily present / in-uniform counts added up. IN UNIFORM % = in-uniform staff-days / present staff-days." });
    });
  }
  // 23-Dec-2026 (user) STAFF DRESS, one card, all to date: the retail app Staff Dress module (copied every 2 hours), the STAFF DRESS DETAILS
  // report's figures. Every active store of the scope is in STORES; FILLED = stores where staff dress was received (any staff row).
  function kDressAll(o, L, done) {
    var F = ["S_BGT", "S_ACT", "W_BGT", "W_ACT", "B_BGT", "B_ACT"];
    var pick = function (s) { var r = { F: n(s.GOT) > 0 ? 1 : 0 }; F.forEach(function (f) { r[f] = n(s[f]) || 0; }); return r; };
    return Promise.all([storeAgg("/api/v1/retail-ops-dashboard/sdressm", pick, L), storeCount(L)]).then(function (a) {
      var v = a[0], t = v.tot, cnt = a[1], ST = cnt.tot;
      var got = {}; v.rows.forEach(function (r) { got[r[0]] = r[1]; });
      var keys = Object.keys(cnt.by).sort(function (x, y) { return x.localeCompare(y, "en", { numeric: true }); });
      return done({
        // 23-Dec-2026 (user): received against budget - BGT, RECEIVED and REC % for summer, winter and blazer
        tiles: [["ACTIVE STORES", ST, "n"], ["FILLED STORES", t.F || 0, "n"], ["FILLED %", dv(t.F, ST), "p"],
                ["SUMMER BGT", t.S_BGT || 0, "n"], ["SUMMER RECEIVED", t.S_ACT || 0, "n"], ["SUMMER REC %", dv(t.S_ACT, t.S_BGT), "p"],
                ["WINTER BGT", t.W_BGT || 0, "n"], ["WINTER RECEIVED", t.W_ACT || 0, "n"], ["WINTER REC %", dv(t.W_ACT, t.W_BGT), "p"],
                ["BLAZER BGT", t.B_BGT || 0, "n"], ["BLAZER RECEIVED", t.B_ACT || 0, "n"], ["BLAZER REC %", dv(t.B_ACT, t.B_BGT), "p"]],
        ach: dv(t.F, ST),
        head: ["STORES", "FILLED", "FILLED %", "SUMMER BGT", "SUMMER REC", "SUMMER %", "WINTER BGT", "WINTER REC", "WINTER %", "BLAZER BGT", "BLAZER REC", "BLAZER %"],
        kinds: ["n", "n", "p", "n", "n", "p", "n", "n", "p", "n", "n", "p"],
        rows: keys.map(function (k) { var q = got[k] || {}, s = cnt.by[k] || 0;
          return [k, [s, q.F || 0, dv(q.F, s), q.S_BGT || 0, q.S_ACT || 0, dv(q.S_ACT, q.S_BGT), q.W_BGT || 0, q.W_ACT || 0, dv(q.W_ACT, q.W_BGT),
                      q.B_BGT || 0, q.B_ACT || 0, dv(q.B_ACT, q.B_BGT)]]; }),
        note: "All to date, retail app Staff Dress module (copied every 2 hours" + (v.date ? ", last copy " + String(v.date).slice(0, 16) : "") + "). Active stores = the dashboard's active stores in scope; " +
              "filled stores = those where staff dress was received for any staff; summer / winter received = staff, blazer received = management (SM, ASM, FM, LP). " +
              "BGT = the app's budget (2 summer + 2 winter per staff, blazer per manager, unless the app sets another); REC % = received / BGT." });
    });
  }
  // 22-Dec-2026 BARCODE ISSUE: retail app Barcode Issue requests (copied every 2 hours) by the IST day raised - TD = today, MTD = the 1st
  // to today - and the step each request is at now, as the app's Reports page tiles. Same figures as the BARCODE ISSUE report
  // (/barcode-issue-report, bci.py) for the same dates and filter. ACH % = closed / raised.
  function kBci(o, L, done) {
    var P = o.per === "TD" ? "TD_" : "MTD_", F = ["T", "NBC", "WBC", "BIL", "SM", "LP", "AUD", "PAS", "INV", "CLO", "RET", "REJ"];
    var pick = function (s) { var r = {}; F.forEach(function (f) { r[f] = n(s[P + f]) || 0; }); return r; };
    return storeAgg("/api/v1/retail-ops-dashboard/bci", pick, L).then(function (v) {
      var t = v.tot, day = v.date ? String(v.date).slice(0, 10) : "";
      var frm = day ? (o.per === "TD" ? day : day.slice(0, 8) + "01") : "";
      return done({
        tiles: [["RAISED", t.T || 0, "n"], ["NBC", t.NBC || 0, "n"], ["WBC", t.WBC || 0, "n"], ["POS NOT SCAN ARTICLE (BILLING)", t.BIL || 0, "n"],
                ["TO REVIEW BY SM/ASM", t.SM || 0, "n"], ["TO APPROVE AUDIT", t.AUD || 0, "n"], ["BARCODE PASTING", t.PAS || 0, "n"],
                ["STOCK UPDATE INVENTORY", t.INV || 0, "n"], ["CLOSED", t.CLO || 0, "n"], ["SENT BACK", t.RET || 0, "n"], ["REJECTED", t.REJ || 0, "n"]],
        ach: dv(t.CLO, t.T),
        head: ["RAISED", "NBC", "WBC", "POS NOT SCAN ARTICLE (BILLING)", "TO REVIEW BY SM/ASM", "TO APPROVE AUDIT", "PASTING", "STOCK UPDATE INVENTORY", "CLOSED", "REJECTED"],
        kinds: ["n", "n", "n", "n", "n", "n", "n", "n", "n", "n"],
        rows: v.rows.map(function (r) { var q = r[1]; return [r[0], [q.T || 0, q.NBC || 0, q.WBC || 0, q.BIL || 0, q.SM || 0, q.AUD || 0, q.PAS || 0, q.INV || 0, q.CLO || 0, q.REJ || 0]]; })
          .sort(function (a, b) { return b[1][0] - a[1][0]; }),
        page: "/barcode-issue-report?tab=ALL" + (frm ? "&frm=" + frm + "&to=" + day : ""),
        note: (o.per === "TD" ? "TD " + day : "MTD: the 1st of the month to " + day) + ": barcode issue requests raised in the retail app (Barcode Issue module, " +
              "copied every 2 hours), by the step each is at now - the app's Reports page tiles. NBC = non barcode, WBC = wrong barcode, POS NOT SCAN ARTICLE (BILLING) = billing issues; TO REVIEW BY SM/ASM = waiting for the SM / ASM review, TO APPROVE AUDIT = waiting for Audit approval, STOCK UPDATE INVENTORY = waiting for the inventory stock update. " +
              "ACH % = closed / raised. Active stores only." });
    });
  }
  // 29-Dec-2026 (user): one issue type (NBC / WBC / POS NOT SCAN ARTICLE (BILLING)), the current month = the 1st of this month to today IST
  // (today's requests included), by the step each is at now; the same as its tab in the Barcode Issue report for those dates
  function kBciType(o, L, done) {
    var P = "CM_" + o.t + "_", F = ["T", "SM", "AUD", "PAS", "INV", "CLO", "RET", "REJ"];
    var pick = function (s) { var r = {}; F.forEach(function (f) { r[f] = n(s[P + f]) || 0; }); return r; };
    return storeAgg("/api/v1/retail-ops-dashboard/bci", pick, L).then(function (v) {
      var t = v.tot, now = new Date(Date.now() + 330 * 60000), day = now.toISOString().slice(0, 10), frm = day.slice(0, 8) + "01";
      return done({
        tiles: [["RAISED", t.T || 0, "n"], ["TO REVIEW BY SM/ASM", t.SM || 0, "n"], ["TO APPROVE AUDIT", t.AUD || 0, "n"], ["BARCODE PASTING", t.PAS || 0, "n"],
                ["STOCK UPDATE INVENTORY", t.INV || 0, "n"], ["CLOSED", t.CLO || 0, "n"], ["SENT BACK", t.RET || 0, "n"], ["REJECTED", t.REJ || 0, "n"]],
        ach: dv(t.CLO, t.T),
        head: ["RAISED", "TO REVIEW BY SM/ASM", "TO APPROVE AUDIT", "PASTING", "STOCK UPDATE INVENTORY", "CLOSED", "SENT BACK", "REJECTED"],
        kinds: ["n", "n", "n", "n", "n", "n", "n", "n"],
        rows: v.rows.map(function (r) { var q = r[1]; return [r[0], [q.T || 0, q.SM || 0, q.AUD || 0, q.PAS || 0, q.INV || 0, q.CLO || 0, q.RET || 0, q.REJ || 0]]; })
          .filter(function (r) { return r[1][0] > 0 || L !== "STORE"; }).sort(function (a, b) { return b[1][0] - a[1][0]; }),
        page: "/barcode-issue-report?tab=" + o.tab + "&frm=" + frm + "&to=" + day,
        note: "This month, " + frm + " to " + day + " (today included): " + o.lab + " barcode issue requests raised in the retail app (Barcode Issue module, " +
              "copied every 2 hours), by the step each is at now - the report's " + o.lab + " tab for these dates. ACH % = closed / raised. Active stores only." });
    });
  }
  // 23-Dec-2026 MERCHANDISE ISSUES: the Karma issues that went to B&M SUPPORT (Central > KARMA > All Issues, copy daily ~04:00 IST) by the
  // day created - TD = the copy's latest day, MTD = the 1st to TD - and their status now. Same figures as the MERCHANDISE ISSUES report
  // (/merch-issues-report, miss.py) for the same dates and filter, active stores only. ACH % = completed / raised.
  function kMiss(o, L, done) {
    var P = o.per === "TD" ? "TD_" : "MTD_", F = ["T", "PEN", "WIP", "DONE", "OVA"];
    var pick = function (s) { var r = {}; F.forEach(function (f) { r[f] = n(s[P + f]) || 0; }); return r; };
    // 24-Dec-2026 (user): on the ZONE and CLUSTER tabs the dialog also shows a zone / cluster x SUB CAT table (issues raised) below the grid
    var xl = L === "ZONE" || L === "CLUSTER";
    var pickSc = function (s) { var r = {}; r["SC:" + (norm(s.SC) || "(BLANK)")] = n(s[P + "T"]) || 0; return r; };
    return Promise.all([storeAgg("/api/v1/retail-ops-dashboard/miss", pick, L), xl ? storeAgg("/api/v1/retail-ops-dashboard/miss", pickSc, L) : null]).then(function (vv) {
      var v = vv[0], t = v.tot, day = v.date ? String(v.date).slice(0, 10) : "", extra;
      if (vv[1]) {
        var sct = vv[1].tot, scs = Object.keys(sct).filter(function (k) { return sct[k] > 0; })
          .sort(function (a, b) { return (sct[b] - sct[a]) || a.localeCompare(b); });
        var xr = vv[1].rows.map(function (r) {
          var q = r[1], tt = 0; scs.forEach(function (k) { tt += q[k] || 0; });
          return [r[0], scs.map(function (k) { return q[k] || 0; }).concat([tt])];
        }).filter(function (r) { return r[1][r[1].length - 1] > 0; }).sort(function (a, b) { return b[1][b[1].length - 1] - a[1][a[1].length - 1]; });
        if (scs.length && xr.length) extra = { title: "ISSUES RAISED · " + L + " WISE x SUB CAT", lvl: L,
          head: scs.map(function (k) { return k.slice(3); }).concat(["TOTAL"]), kinds: scs.map(function () { return "n"; }).concat(["n"]),
          rows: xr.concat([["TOTAL", scs.map(function (k) { return sct[k]; }).concat([scs.reduce(function (a, k) { return a + sct[k]; }, 0)])]]) };
      }
      var frm = day ? (o.per === "TD" ? day : day.slice(0, 8) + "01") : "";
      return done({
        tiles: [["RAISED", t.T || 0, "n"], ["PENDING", t.PEN || 0, "n"], ["IN PROGRESS", t.WIP || 0, "n"], ["COMPLETED", t.DONE || 0, "n"],
                ["OVERAGED (>2 DAYS)", t.OVA || 0, "n"], ["DONE %", dv(t.DONE, t.T), "p"]],
        ach: dv(t.DONE, t.T),
        head: ["RAISED", "PENDING", "IN PROGRESS", "COMPLETED", "OVERAGED", "DONE %"], kinds: ["n", "n", "n", "n", "n", "p"],
        rows: v.rows.map(function (r) { var q = r[1]; return [r[0], [q.T || 0, q.PEN || 0, q.WIP || 0, q.DONE || 0, q.OVA || 0, dv(q.DONE, q.T)]]; })
          .sort(function (a, b) { return b[1][0] - a[1][0]; }),
        extra: extra,
        page: "/merch-issues-report?view=" + (L === "STORE" ? "STORE" : "HO") + (frm ? "&frm=" + frm + "&to=" + day : ""),
        note: (o.per === "TD" ? "TD " + day : "MTD: the 1st of the month to " + day) + ": Karma issues raised to B&M SUPPORT (Central > KARMA > All Issues, " +
              "Karma copy daily ~04:00 IST, so TD = the copy's latest day), by their status now. OVERAGED = pending / in progress and older than 2 days. " +
              "ACH % = completed / raised. SUB CAT = the issue's sub-category in Karma. Active stores only (issues raised by a non-store code are in the report as NON-STORE)." });
    });
  }
  // 29-Dec-2026 (user): MERCHANDISE ISSUES · SUB CAT - every B&M SUPPORT issue to date (no TD / MTD): a small tile per sub-category
  // (issues raised); SUB CAT tab = each sub-category's raised / status; ZONE / STATE / CLUSTER / STORE tabs = the place x sub-category
  function kMissSc(o, L, done) {
    var F = ["T", "PEN", "WIP", "DONE", "OVA"];
    var pick = function (s) { var r = {}; F.forEach(function (f) { r[f] = n(s["ALL_" + f]) || 0; }); return r; };
    var pickSc = function (s) { var r = {}; r["SC:" + (norm(s.SC) || "(BLANK)")] = n(s.ALL_T) || 0; return r; };
    return Promise.all([storeAgg("/api/v1/retail-ops-dashboard/miss", pick, "SUB CAT"), storeAgg("/api/v1/retail-ops-dashboard/miss", pickSc, L === "SUB CAT" ? null : L)]).then(function (vv) {
      var sub = vv[0], t = sub.tot, day = sub.date ? String(sub.date).slice(0, 10) : "";
      var scs = sub.rows.filter(function (r) { return (r[1].T || 0) > 0; }).sort(function (a, b) { return (b[1].T - a[1].T) || a[0].localeCompare(b[0]); });
      var res = { small: true, tiles: [["ALL SUB CAT", t.T || 0, "n"]].concat(scs.map(function (r) { return [r[0], r[1].T, "n"]; })), ach: dv(t.DONE, t.T),
        page: "/merch-issues-report?view=HO",
        note: "All to date" + (day ? " (to " + day + ")" : "") + ": every Karma issue raised to B&M SUPPORT (Central > KARMA > All Issues, Karma copy daily ~04:00 IST), " +
              "by sub-category; status now. OVERAGED = pending / in progress and older than 2 days. ACH % = completed / raised. Active stores only." };
      if (L === "SUB CAT") {
        res.head = ["RAISED", "PENDING", "IN PROGRESS", "COMPLETED", "OVERAGED", "DONE %"]; res.kinds = ["n", "n", "n", "n", "n", "p"];
        res.rows = scs.map(function (r) { var q = r[1]; return [r[0], [q.T || 0, q.PEN || 0, q.WIP || 0, q.DONE || 0, q.OVA || 0, dv(q.DONE, q.T)]]; });
      } else {
        var keys = scs.map(function (r) { return "SC:" + r[0]; });
        res.head = scs.map(function (r) { return r[0]; }).concat(["TOTAL"]); res.kinds = keys.map(function () { return "n"; }).concat(["n"]);
        res.rows = vv[1].rows.map(function (r) { var q = r[1], tt = 0; keys.forEach(function (k) { tt += q[k] || 0; }); return [r[0], keys.map(function (k) { return q[k] || 0; }).concat([tt])]; })
          .filter(function (r) { return r[1][r[1].length - 1] > 0; }).sort(function (a, b) { return b[1][b[1].length - 1] - a[1][a[1].length - 1]; });
      }
      return done(res);
    });
  }
  // 24-Dec-2026 CM VISIT STORE: the retail app Karma checklists CM VISIT CHECKLIST DAY 1 / DAY 2 (the cluster manager at a store: DAY 1,
  // then DAY 2 there the next day; Karma copy daily, TD = its latest day, MTD = the 1st to TD). Every active store of the scope is in STORES;
  // VISITED = stores with a DAY 1 or DAY 2 checklist; CMS = e-codes that filled one; clusters not visited = clusters in scope with no
  // visited store; DAY 2 DONE % = DAY 1 visits with their DAY 2 (same store, same e-code, within 2 days); score % = marks / max marks.
  // Same figures as the CM VISIT STORE report (/ro-card/cmv, rocards.py).
  function kCmv(o, L, done) {
    var P = o.per === "TD" ? "TD_" : "MTD_", F = ["V", "D1", "D2", "P", "M1", "X1", "M2", "X2"];
    var pick = function (s) {
      var r = {}; F.forEach(function (f) { r[f] = n(s[P + f]) || 0; });
      String(s[P + "E"] || "").split(",").forEach(function (e) { e = up(e); if (e) r["E:" + e] = 1; });
      return r;
    };
    function cms(q) { return Object.keys(q || {}).filter(function (k) { return k.indexOf("E:") === 0; }).length; }
    function sc(m, x) { return dv(m, x); }
    return Promise.all([storeAgg("/api/v1/retail-ops-dashboard/cmv", pick, L), storeCount(L), storeAgg("/api/v1/retail-ops-dashboard/cmv", pick, "CLUSTER"), storeCount("CLUSTER")]).then(function (a) {
      var v = a[0], t = v.tot, cnt = a[1], ST = cnt.tot, day = v.date ? String(v.date).slice(0, 10) : "";
      var clv = a[2].rows.filter(function (r) { return (r[1].V || 0) > 0; }).length, CL = Object.keys(a[3].by).length;
      var got = {}; v.rows.forEach(function (r) { got[r[0]] = r[1]; });
      var keys = Object.keys(cnt.by).sort(function (x, y) { return x.localeCompare(y, "en", { numeric: true }); });
      var rows = keys.map(function (k) { var q = got[k] || {}, s = cnt.by[k] || 0;
        return [k, [s, q.V || 0, dv(q.V, s), q.D1 || 0, q.D2 || 0, dv(q.P, q.D1), cms(q), sc(q.M1, q.X1), sc(q.M2, q.X2)]]; });
      if (L === "STORE") rows.sort(function (x, y) { return (y[1][1] - x[1][1]) || x[0].localeCompare(y[0], "en", { numeric: true }); });
      return done({
        tiles: [["ACTIVE STORES", ST, "n"], ["STORES VISITED", t.V || 0, "n"], ["VISIT %", dv(t.V, ST), "p"], ["CMS VISITING", cms(t), "n"],
                ["CLUSTERS", CL, "n"], ["CLUSTERS NOT VISITED", Math.max(0, CL - clv), "n"],
                ["DAY 1 CHECKLISTS", t.D1 || 0, "n"], ["DAY 2 CHECKLISTS", t.D2 || 0, "n"], ["DAY 2 DONE %", dv(t.P, t.D1), "p"],
                ["DAY 1 SCORE %", sc(t.M1, t.X1), "p"], ["DAY 2 SCORE %", sc(t.M2, t.X2), "p"]],
        ach: dv(t.V, ST),
        head: ["STORES", "VISITED", "VISIT %", "DAY 1", "DAY 2", "DAY 2 DONE %", "CMS", "DAY 1 SCORE %", "DAY 2 SCORE %"],
        kinds: ["n", "n", "p", "n", "n", "p", "n", "p", "p"],
        rows: rows,
        page: "/ro-card/cmv?sheet=" + (L === "STORE" ? "STORE" : L === "CLUSTER" ? "CLUSTER" : "ZONE"),
        note: (o.per === "TD" ? "TD " + day : "MTD: the 1st of the month to " + day) + ": retail app Karma checklists CM VISIT CHECKLIST DAY 1 / DAY 2, filled by the " +
              "cluster manager at the store visited (DAY 1, then DAY 2 there the next day); Karma copy daily, so TD = its latest day. Visited = active stores in scope " +
              "with a DAY 1 or DAY 2 checklist (the store code typed in the checklist); CMS = e-codes that filled one; clusters not visited = clusters in scope " +
              "with no store visited. DAY 2 DONE % = DAY 1 visits with their DAY 2 (same store, same e-code, within 2 days). Score % = marks given / max marks " +
              "(DAY 1 out of 131, DAY 2 out of 175)." });
    });
  }
  // 24-Dec-2026 DISCOUNT TABLE: the retail app Karma checklist DISCOUNT TABLE IMPLEMENTATION (copied every 2 hours) by the IST day submitted -
  // TD = today, MTD = the 1st to today. ASSIGNED = active stores the checklist is assigned to; FILLED = stores with a checklist; NOT FILLED =
  // assigned stores without one; FILLED % = assigned stores filled / assigned; TEMPORARY / PERMANENT = stores that entered temporary / permanent
  // discount table numbers. Same figures as the DISCOUNT TABLE report (/discount-table-report, dti.py) for the same dates and active stores.
  function kDti(o, L, done) {
    var P = o.per === "TD" ? "TD_" : "MTD_", F = ["A", "C", "F", "NF", "TT", "PT"];
    var pick = function (s) { var r = {}; F.forEach(function (f) { r[f] = n(s[P + f]) || 0; }); return r; };
    return storeAgg("/api/v1/retail-ops-dashboard/dti", pick, L).then(function (v) {
      var t = v.tot, day = v.date ? String(v.date).slice(0, 10) : "";
      var frm = day ? (o.per === "TD" ? day : day.slice(0, 8) + "01") : "";
      var fa = function (q) { return (q.A || 0) - (q.NF || 0); };
      return done({
        tiles: [["ASSIGNED STORES", t.A || 0, "n"], ["FILLED STORES", t.F || 0, "n"], ["NOT FILLED", t.NF || 0, "n"], ["FILLED %", dv(fa(t), t.A), "p"],
                ["CHECKLISTS", t.C || 0, "n"], ["TEMPORARY TABLE STORES", t.TT || 0, "n"], ["PERMANENT TABLE STORES", t.PT || 0, "n"]],
        ach: dv(fa(t), t.A),
        head: ["ASSIGNED", "FILLED", "NOT FILLED", "FILLED %", "CHECKLISTS", "TEMPORARY", "PERMANENT"],
        kinds: ["n", "n", "n", "p", "n", "n", "n"],
        rows: v.rows.map(function (r) { var q = r[1]; return [r[0], [q.A || 0, q.F || 0, q.NF || 0, dv(fa(q), q.A), q.C || 0, q.TT || 0, q.PT || 0]]; })
          .sort(function (a, b) { return (b[1][2] - a[1][2]) || a[0].localeCompare(b[0], "en", { numeric: true }); }),
        page: "/discount-table-report" + (frm ? "?frm=" + frm + "&to=" + day : ""),
        note: (o.per === "TD" ? "TD " + day : "MTD: the 1st of the month to " + day) + ": retail app Karma checklist DISCOUNT TABLE IMPLEMENTATION (copied every 2 hours). " +
              "ASSIGNED = stores the checklist is assigned to; FILLED = stores with a checklist submitted; NOT FILLED = assigned stores without one; " +
              "FILLED % = assigned stores filled / assigned. TEMPORARY / PERMANENT = stores that entered temporary / permanent (GND) discount table numbers. Active stores only." });
    });
  }
  // ── 08-Dec-2026 sale cards (RXL, last year = same weekday, 364 days back)
  var LYD = "";
  function addDays(s, k) { var d = new Date(s + "T00:00:00Z"); d.setUTCDate(d.getUTCDate() + k); return d.toISOString().slice(0, 10); }
  var DOW = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"], MON3 = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];
  function monLab(m) { return ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"][Number(m.slice(5, 7)) - 1] + "-" + m.slice(0, 4); }
  function dayLab(s) { var d = new Date(s + "T00:00:00Z"); return s.slice(8, 10) + "-" + MON3[d.getUTCMonth()] + " " + DOW[d.getUTCDay()]; }
  function kSale2(o, L, done) {
    var td = o.per === "TD";
    (st.month ? hist(st.month) : bundle()).then(function (b) { LYD = ((b.rxl || {}).ly_date) || ""; }).catch(function () {});
    if (o.k === "saleday") {
      return Promise.all([part("rxld"), storeMap()]).then(function (r) {
        var d = r[0].data, at = r[1], hasMap = Object.keys(at).length > 0, L0 = d.date;
        if (!L0) throw new Error("RXL has no sale date yet.");
        var rows = inScope(d.stores.map(function (s) { var a = at[up(s.STORE_CODE)] || {}; return { code: up(s.STORE_CODE), zone: a.zone || "", state: a.state || "", s: s, known: !hasMap || !!at[up(s.STORE_CODE)] }; })
          .filter(function (x) { return x.known; }));
        var S = {}, B = {};
        rows.forEach(function (x) { var k = String(x.s.D).slice(0, 10); S[k] = (S[k] || 0) + (n(x.s.S) || 0); B[k] = (B[k] || 0) + (n(x.s.B) || 0); });
        var days = [], f1 = L0.slice(0, 8) + "01";
        for (var dd = L0; dd >= f1; dd = addDays(dd, -1)) days.push(dd);
        function fig(dd) {
          var a = S[dd] || 0, b = B[dd] || 0, w = S[addDays(dd, -7)], y = S[addDays(dd, -364)];
          return { a: a, b: b, ach: dv(a, b), w: w, gw: gr(a, w), y: y, gy: gr(a, y), dy: addDays(dd, -364) };
        }
        var t = fig(L0);
        return done({ tiles: [["TD ACT", t.a, "m"], ["TD BGT", t.b, "m"], ["LWSD", t.w, "m"], ["G/DG VS LWSD", t.gw, "g"], ["LYSD", t.y, "m"], ["G/DG VS LYSD", t.gy, "g"]],
                 growth: t.gy, ach: t.ach,
                 head: ["ACT", "BGT", "ACH %", "LWSD", "G/DG VS LW", "LYSD", "G/DG VS LY"], kinds: ["m", "m", "p", "m", "g", "m", "g"],
                 rows: days.map(function (dd) { var q = fig(dd); return [dayLab(dd), [q.a, q.b, q.ach, q.w, q.gw, q.y, q.gy]]; }), page: "/rxl",
                 note: "Each day of the month (latest first), RXL net sale. ACH % = sale / budget of the day. LWSD = the same weekday last week (7 days back); LYSD = the same weekday last year (364 days back: TD " + dayLab(L0) + " vs " + dayLab(t.dy) + " " + t.dy.slice(0, 4) + ")." });
      });
    }
    var strP = o.k === "slab" ? vrows(cardOf("mrst")).catch(function () { return []; }) : Promise.resolve([]);
    return Promise.all([vrows(cardOf("rxl")), strP]).then(function (r) {
      var rows = inScope(r[0]), str = {};
      r[1].forEach(function (m) { str[up(m.code)] = m.f; });
      function agg(rs) {
        var o2 = { n: rs.length, off: 0, sn: 0, sd: 0 };
        rs.forEach(function (x) {
          for (var f in x.f) o2[f] = (o2[f] || 0) + x.f[f];
          if (!(x.f.TD_ACTUAL > 0)) o2.off++;
          var s = str[up(x.code)]; if (s) { o2.sn += s.STR_NUM || 0; o2.sd += s.STR_DEN || 0; }
        });
        if (td) { o2.act = o2.TD_ACTUAL; o2.c = o2.TD_LW; o2.ly = o2.TD_LYSP; }
        else { o2.act = o2.MTD_ACTUAL; o2.c = o2.MTD_LM; o2.ly = o2.MTD_LYSP; }
        o2.gc = gr(o2.act, o2.c); o2.gl = gr(o2.act, o2.ly);
        o2.psfm = dv(o2.MTD_ACTUAL, o2.MTD_AREA_DAY); o2.psfy = dv(o2.YTD_ACTUAL, o2.YTD_AREA_DAY);
        o2.ach = dv(o2.MTD_ACTUAL_BGT, o2.MTD_BUDGET_ACH !== undefined ? o2.MTD_BUDGET_ACH : o2.MTD_BUDGET);
        o2.str = o2.sd ? o2.sn / o2.sd : null;
        return o2;
      }
      var tt = agg(rows), lv = byLevel(rows, L, agg), C = td ? "LWSD" : "LMTD", Y = td ? "LYSD" : "LYSP";
      if (o.k === "grow") return done({
        tiles: [["ACT", tt.act, "m"], [C, tt.c, "m"], ["G/DG VS " + C, tt.gc, "g"], [Y, tt.ly, "m"], ["G/DG VS " + Y, tt.gl, "g"]], growth: tt.gl,
        head: ["ACT", C, "G/DG VS " + C, Y, "G/DG VS " + Y], kinds: ["m", "m", "g", "m", "g"],
        rows: lv.map(function (x) { var q = x[1]; return [x[0], [q.act, q.c, q.gc, q.ly, q.gl]]; })
          .sort(function (a, b) { return (a[1][4] === null) - (b[1][4] === null) || (a[1][4] || 0) - (b[1][4] || 0); }),
        page: "/rxl",
        note: (td ? "TD vs LWSD (the same weekday last week) and LYSD (the same weekday last year" + (LYD ? ", " + LYD : "") + ")."
                  : "MTD vs LMTD (last month's same dates) and LYSP (the same weekdays last year, 364 days back).") + " RXL net sale; growth = ACT / that figure - 1, de-growth listed first." });
      if (o.k === "psf") return done({
        tiles: [["MTD PSF / DAY", tt.psfm, "n"], ["YTD PSF / DAY", tt.psfy, "n"], ["MTD GM", tt.MTD_GM, "m"], ["MTD GM %", dv(tt.MTD_GM, tt.MTD_ACTUAL), "p"],
                ["MTD AREA (SQ FT)", tt.AREA_SQFT, "n"], ["OFF STORES (NO SALE TD)", tt.off, "n"]],
        head: ["MTD SALE", "MTD PSF/DAY", "YTD PSF/DAY", "GM %", "AREA SQ FT", "OFF TD"], kinds: ["m", "n", "n", "p", "n", "n"],
        rows: lv.map(function (x) { var q = x[1]; return [x[0], [q.MTD_ACTUAL, q.psfm, q.psfy, dv(q.MTD_GM, q.MTD_ACTUAL), q.AREA_SQFT, q.off]]; }), page: "/rxl",
        note: "PSF / day = net sale / (store sq ft x days with sale), as RXL's PSF / day; YTD from 1-Apr. GM % = MTD GM / MTD sale. Area = sq ft of the stores with sale this month. Off stores = stores with sale this month but none on TD." });
      return done({   // slab
        tiles: SLABS.map(function (s) { var g = rows.filter(function (x) { return x.slab === s; }); return [s.slice(3) + " STORES", g.length, "n"]; }),
        head: ["STORES", "MTD SALE", "PSF/DAY", "ACH %", "STR %"], kinds: ["n", "m", "n", "p", "p"], ach: tt.ach,
        rows: lv.map(function (x) { var q = x[1]; return [x[0], [q.n, q.MTD_ACTUAL, q.psfm, q.ach, q.str]]; }), page: "/rxl",
        note: "Stores grouped by MTD sale per sq ft per day (slabs < 20, 20-30, 30-40, 40+). STR % = MRST sell-through of the latest day (STR numerator / denominator summed). ACH % = RXL MTD achievement." });
    });
  }
  var RCARD = { cart: "cart", v01: "v01", grt2: "prd0005", v02: "v02", v01prod: "v01prod", grtbgt: "grtbgt", score: "score", mgrsc: "mgrsc", sdress: "sdress" };
  function kpiEval(x, L) {
    var o = kpiOf(x), per = o.per, levels = kpiLevels(x);
    L = levels.indexOf(L) >= 0 ? L : defLevel(x, levels);
    function done(r) {
      r.levels = levels; r.lvl = L; var nt = lvNote(x, levels); if (nt) r.note = (r.note ? r.note + " " : "") + nt;
      // 17-Dec-2026: cards without a report of their own open their Retail Ops card report (/ro-card/<card>, rocards.py) at this level
      var rc = o.k === "stock" ? "stock" + o.sloc : RCARD[o.k];
      if (!r.page && !r.pending && rc) r.page = "/ro-card/" + rc + "?sheet=" + (o.k === "sdress" ? "STORE"   // 22-Dec-2026: STAFF DRESS DETAILS (STORE SUMMARY + STAFF WISE)
        : ["TERRITORY", "ZONE", "CLUSTER", "STORE"].indexOf(L) >= 0 ? L : "ZONE");
      return r;
    }
    var ly = per === "TD" ? "LYSD" : "LYSP";
    if (o.k === "pending") return Promise.resolve(done({ pending: o.why }));
    if (o.k === "saleday" || o.k === "grow" || o.k === "psf" || o.k === "slab") return kSale2(o, L, done);
    if (o.k === "sale") {
      // 11-Dec-2026 (user): the SLAB tab of the TOTAL SALE card shows MTD figures (also on the TD card)
      var slabMtd = L === "SLAB" && per === "TD";
      if (slabMtd) { per = "MTD"; ly = "LYSP"; var done0 = done; done = function (r) { r = done0(r); r.note = "SLAB tab: MTD figures (month to date). " + (r.note || ""); return r; }; }
      if (L === "SSN") return ssnVals(per, o.ss, "SEASON", true).then(function (v) {
        return rxlVals(per, o.ss, "ZONE").then(function (r) {
          var t = r.tot;
          return done({ tiles: o.ss ? [["SS ACT", t.act, "m"], [ly, t.ly, "m"], ["SHORT / EXCESS VS " + ly, t.lgap, "sm"], ["SAME STORES", t.nss, "n"]]
                                    : [["BGT", t.bgt, "m"], ["ACT", t.act, "m"], [ly, t.ly, "m"], ["SHORT / EXCESS VS BGT", t.gap, "sm"]],
                   growth: t.gr, ach: o.ss ? undefined : t.ach, head: ["ACT", ly, "G/DG %", "+/- " + ly], kinds: ["m", "m", "g", "sm"],
                   rows: v.rows.map(function (q) { return [q[0], [q[1].act, q[1].ly, q[1].gr, q[1].act - q[1].ly]]; }), page: "/rxl",
                   note: "Season split from the hero sales report (all seasons incl. A = all-season); RXL has no season." });
        });
      });
      return rxlVals(per, o.ss, L).then(function (v) {
        var t = v.tot;
        return done({ tiles: o.ss ? [["SS ACT", t.act, "m"], [ly, t.ly, "m"], ["SHORT / EXCESS VS " + ly, t.lgap, "sm"], ["SAME STORES", t.nss, "n"]]
                                  : [["BGT", t.bgt, "m"], ["ACT", t.act, "m"], [ly, t.ly, "m"], ["SHORT / EXCESS VS BGT", t.gap, "sm"]],
                 growth: t.gr, ach: o.ss ? undefined : t.ach,
                 head: o.ss ? ["SS ACT", ly, "G/DG %", "+/- " + ly] : ["BGT", "ACT", "ACH %", "+/- BGT", "G/DG %"],
                 kinds: o.ss ? ["m", "m", "g", "sm"] : ["m", "m", "p", "sm", "g"],
                 rows: v.rows.map(function (r) { var q = r[1]; return [r[0], o.ss ? [q.act, q.ly, q.gr, q.lgap] : [q.bgt, q.act, q.ach, q.gap, q.gr]]; }), page: v.page,
                 note: o.ss ? "Same-store sale: stores opened on or before the last-year day and with sale on it. " + ly + " = the same weekday last year (364 days back" + (LYD ? ", TD vs " + LYD : "") + "). Growth = SS ACT / " + ly + " - 1."
                            : "RXL: ACT = net sale; BGT = budget of the days; Ach % = actual of budgeted stores / their budget of the days with sales (RXL Ach%); short / excess = that actual - that budget (RXL sale gap); Growth = ACT / " + ly + " - 1. " + ly + " = the same weekday last year (364 days back" + (LYD ? ", TD vs " + LYD : "") + "), counting the stores that had sale then." });
      });
    }
    if (o.k === "cart") return cartVals(per, L).then(function (v) {
      // 15-Dec-2026 (user, points 10-11): compared on quantity, not value - TD vs LWSD (last week's same day) and LYSD, MTD vs L-MTD
      // (last month's same days) and LYSP; value kept alongside. Figures from the C-ARTICLE REPORT (PULSE.V_CO_C_ARTICLE_BI)
      var t = v.tot, td = per === "TD", C = td ? "LWSD" : "L-MTD", Y = td ? "LYSD" : "LYSP", ly = !v.ssnNoLy;
      var cq = function (q) { return td ? q.lw : q.cq; }, gq = function (q) { return td ? q.glw : q.gcq; };
      return done({ tiles: [[per + " SALE QTY", t.q, "n"], [C + " QTY", cq(t), "n"], ["G/DG % VS " + C, gq(t), "g"],
                            [Y + " QTY", t.ly, "n"], ["G/DG % VS " + Y, t.glq, "g"], [per + " SALE VALUE", t.v, "m"]],
               growth: v.hasLy ? t.glq : gq(t),
               head: [per + " QTY", C + " QTY", "G/DG % " + C, Y + " QTY", "G/DG % " + Y, per + " VALUE"], kinds: ["n", "n", "g", "n", "g", "m"],
               rows: v.rows.map(function (r) { var q = r[1]; return [r[0], [q.q, cq(q), gq(q), ly ? q.ly : null, ly ? q.glq : null, q.v]]; }), page: "",
               note: "C-article sale quantity from the C-ARTICLE REPORT (SAP ZDISC_ARTL C-articles, PULSE.V_CO_C_ARTICLE_BI)" + (v.date ? ", TD " + v.date : "") + ". " +
                 (td ? "LWSD = last week's same day (TD - 7 days" + (v.lwDate ? ", " + v.lwDate : "") + ")" : "L-MTD = last month's same days") +
                 "; " + Y + " = " + (td ? "the same date last year" : "the same days last year") + (v.lyDate ? " (" + v.lyDate + ")" : "") +
                 (v.hasLy ? "" : " - not loaded yet") + ". G/DG % = sale qty / that qty - 1 (+ growth, - de-growth); value shown alongside. Active stores only." });
    });
    if (o.k === "stock") {
      return storeAgg("/api/v1/retail-ops-dashboard/stock", function (s) {
        return s.SLOC === o.sloc ? { Q: n(s.TD_Q) || 0, V: n(s.TD_V) || 0, MQ: n(s.MS_Q) || 0, MV: n(s.MS_V) || 0 } : null;
      }, L).catch(function (e) {   // stock not readable: the 0017 card still shows the transfer
        if (o.sloc !== "0017") throw e;
        return { tot: { Q: null, V: null, MQ: null }, rows: [], date: "", err: e.message };
      }).then(function (v) {
        var t = v.tot, td = per === "TD";
        // 10-Dec-2026 (user): 0017 cards also show the C-article transfer 0017 -> 0006 (C-ARTICLE REPORT tab 'Transfer 0017 -> 0006'), TD / MTD
        var trf = o.sloc === "0017" ? storeAgg("/api/v1/retail-ops-dashboard/trf0617", function (s) {
          return { TQ: n(s[per + "_Q"]) || 0, TV: n(s[per + "_V"]) || 0 };
        }, L === "SSN" ? "ZONE" : L).catch(function () { return null; }) : Promise.resolve(null);
        return trf.then(function (tr) {
          if (v.err && !tr) throw new Error(v.err);
          var tt = tr ? tr.tot : null, tb = {}, has = !!tr && L !== "SSN";
          if (tr) tr.rows.forEach(function (r) { tb[r[0]] = r[1]; });
          if (v.err && L !== "SSN") v.rows = tr.rows.map(function (r) { return [r[0], {}]; });   // stock missing: one row per transfer area
          var TL = "TRF 0017→0006 " + per;
          var tiles = td ? [[o.sloc + " QTY", t.Q, "n"], [o.sloc + " VALUE", t.V, "m"]]
                         : [[o.sloc + " QTY NOW", t.Q, "n"], ["QTY 1ST OF MONTH", t.MQ, "n"], ["CHANGE", (t.Q || 0) - (t.MQ || 0), "n"]];
          if (tr) tiles = tiles.concat([[TL + " QTY", tt.TQ || 0, "n"], [TL + " VALUE", tt.TV || 0, "m"]]);
          var head = td ? ["QTY", "VALUE"] : ["QTY NOW", "1ST OF MONTH", "VALUE"], kinds = td ? ["n", "m"] : ["n", "n", "m"];
          if (has) { head = head.concat(["TRF→0006 QTY", "TRF→0006 VALUE"]); kinds = kinds.concat(["n", "m"]); }
          return done({ tiles: tiles, head: head, kinds: kinds,
                   rows: v.rows.map(function (r) {
                     var a = td ? [r[1].Q, r[1].V] : [r[1].Q, r[1].MQ, r[1].V], b = tb[r[0]] || {};
                     return [r[0], has ? a.concat([b.TQ || 0, b.TV || 0]) : a];
                   }), page: "",
                   note: (v.err ? "Stock: " + v.err + " " : "") + o.sloc + " stock from the MIS stock report (store x maj cat, " + (v.date || "latest day") + "). " + (td ? "TD-STOCK-LYSD" : "MTD-STOCK-LYSP") +
                     ": the stock history in Snowflake starts 29-Oct-2026, so last year's stock is not available." +
                     (tr ? " Transfer 0017 → 0006 = C-article qty moved from 0017 back to 0006 (C-ARTICLE REPORT, tab Transfer 0017 -> 0006), value at MRP, " +
                           (td ? "on " : "this month to ") + (tr.date || "the latest day") + (L === "SSN" ? "; it has no season split." : ".") : "") });
        });
      });
    }
    if (o.k === "v01") {
      return storeAgg("/api/v1/retail-ops-dashboard/v01", function (s) { return { Q1: n(s.Q1) || 0, V1: n(s.V1) || 0, HU1: n(s.HU1) || 0, Q: n(s.Q) || 0 }; }, L).then(function (v) {
        var t = v.tot;
        return done({ tiles: [["V01 >1 DAY QTY", t.Q1, "n"], ["V01 >1 DAY HU", t.HU1, "n"], ["V01 >1 DAY VALUE", t.V1, "m"], ["V01 TOTAL QTY", t.Q, "n"]],
                 head: [">1D QTY", ">1D HU", "TOTAL QTY"], kinds: ["n", "n", "n"],
                 rows: (function (rs) { return L === "STORE" ? rs.sort(function (a, b) { return (b[1][0] || 0) - (a[1][0] || 0); }) : rs; })(v.rows.map(function (r) { return [r[0], [r[1].Q1, r[1].HU1, r[1].Q]]; })), page: "",   // stores: most >1 day qty first
                 note: "Store V01 pending stock older than 1 day (V01 pending report, HU rows), as of " + (v.date || "the latest refresh") + "." });
      });
    }
    if (o.k === "grt2") {   // 0005: BGT = HUs made (packed), ACT = HUs dispatched (gate exit), same period
      return storeAgg("/api/v1/retail-ops-dashboard/prd0005", function (s) {
        return { M: n(s[per + "_PACK_HU"]) || 0, D: n(s[per + "_DISP_HU"]) || 0, IP: n(s.INPROC_HU) || 0,
                 MQ: n(s[per + "_PACK_Q"]) || 0, DQ: n(s[per + "_DISP_Q"]) || 0, IPQ: n(s.INPROC_Q) || 0 };
      }, L).then(function (v) {
        var t = v.tot;
        // 10-Dec-2026 (user): HU quantity (pieces) made / dispatched alongside the HU counts
        return done({ tiles: [["BGT · HU MADE " + per, t.M || 0, "n"], ["ACT · HU DISPATCHED " + per, t.D || 0, "n"],
                              ["PENDING DISPATCH", Math.max(0, (t.M || 0) - (t.D || 0)), "n"], ["IN PROCESS HU (NOW)", t.IP || 0, "n"],
                              ["HU MADE QTY " + per, t.MQ || 0, "n"], ["HU DISPATCHED QTY " + per, t.DQ || 0, "n"],
                              ["PENDING QTY", Math.max(0, (t.MQ || 0) - (t.DQ || 0)), "n"], ["IN PROCESS QTY (NOW)", t.IPQ || 0, "n"]],
                 ach: dv(t.D, t.M), head: ["MADE HU", "DISP HU", "PEND HU", "ACH %", "MADE QTY", "DISP QTY", "PEND QTY", "QTY ACH %"], kinds: ["n", "n", "n", "p", "n", "n", "n", "p"],
                 rows: v.rows.map(function (r) {
                   var q = r[1];
                   return [r[0], [q.M || 0, q.D || 0, Math.max(0, (q.M || 0) - (q.D || 0)), dv(q.D, q.M), q.MQ || 0, q.DQ || 0, Math.max(0, (q.MQ || 0) - (q.DQ || 0)), dv(q.DQ, q.MQ)]];
                 }), page: "",
                 note: "Store 0005 (GRT) PRD report, " + (per === "TD" ? "on " : "this month to ") + (v.date || "the latest day") +
                   ": BGT = HUs made (packed / created), ACT = HUs dispatched (gate exit). Ach % = dispatched / made. QTY = pieces in those HUs (created qty / dispatched qty). In process = HUs not yet dispatched now." });
      });
    }
    if (o.k === "hrgrp" && o.what === "SHORTAGE") {   // 08-Dec-2026: per store BGT - ACT where short, summed (an excess elsewhere does not offset it)
      var SD = [["SM", "SM"], ["ASM", "ASM"], ["FM", "FM"], ["DCH", "DC HEAD"], ["LP", "LP"], ["TOTAL", "TOTAL STAFF AS PER SEAT MASTER"]], sw = {};
      SD.forEach(function (g, i) { sw["b" + i] = "HIERARCHY BGT VS ACT / " + g[1] + " / BGT"; sw["a" + i] = "HIERARCHY BGT VS ACT / " + g[1] + " / ACT"; });
      var hc = cardOf("hrd");
      return Promise.all([load(hc, "STORE"), storeMap()]).then(function (r) {
        var m = r[0], at = r[1];
        if (!m) throw new Error("HR Dashboard has no store sheet.");
        var sc = -1; m.lab.forEach(function (k) { if (sc < 0 && SCD.test(up(norm(m.cols[k].name)))) sc = k; });
        var ix = {}; Object.keys(sw).forEach(function (k) { ix[k] = colOf(m, sw[k]); });
        if (sc < 0 || ix.b5 < 0 || ix.a5 < 0) throw new Error("HR Dashboard store sheet: store code or HIERARCHY BGT VS ACT columns not found.");
        var rows = inScope(m.rows.filter(function (x) { return !isTot(m, x) && norm(x[sc]); }).map(function (x) {
          var a = at[up(x[sc])] || {}, o2 = {};
          SD.forEach(function (g, i) {
            var b = ix["b" + i] >= 0 ? n(x[ix["b" + i]]) : null, c = ix["a" + i] >= 0 ? n(x[ix["a" + i]]) : null;
            o2["B" + i] = b || 0; o2["A" + i] = c || 0; o2["S" + i] = b !== null && c !== null ? Math.max(0, b - c) : 0; o2["E" + i] = b !== null && c !== null ? Math.max(0, c - b) : 0;
          });
          o2.ST = o2.S5 > 0 ? 1 : 0;
          return { code: up(x[sc]), zone: a.zone || "", state: a.state || "", cluster: a.cluster || "", slab: a.slab || "", o: o2 };
        }));
        function agg(rs) { var s = {}; rs.forEach(function (q) { for (var k in q.o) s[k] = (s[k] || 0) + q.o[k]; }); return s; }
        var t = agg(rows), dsg = L === "DESIGNATION", lv = dsg ? [] : byLevel(rows, L, agg);
        var drows = SD.map(function (g, i) { return [g[0], [t["B" + i] || 0, t["A" + i] || 0, t["S" + i] || 0, t["E" + i] || 0]]; });
        var SH = SD.map(function (g) { return g[0] + " SHORT"; }), SK = SH.map(function () { return "n"; });
        var lrows = function (rs) { return rs.map(function (q) { return [q[0], SD.map(function (g, i) { return q[1]["S" + i] || 0; })]; }).sort(function (a, b) { return b[1][5] - a[1][5]; }); };
        return done({ tiles: [["BGT", t.B5 || 0, "n"], ["ACT (ON ROLL)", t.A5 || 0, "n"], ["SHORTAGE", t.S5 || 0, "n"], ["STORES SHORT", t.ST || 0, "n"]], ach: dv(t.A5, t.B5),
                 head: dsg ? ["BGT", "ACT", "SHORTAGE", "EXCESS"] : SH, kinds: dsg ? ["n", "n", "n", "n"] : SK,
                 rows: dsg ? drows : lrows(lv), page: hc.page + "?sheet=" + encodeURIComponent(src(hc, "STORE").sheet),
                 extra: dsg ? { title: "SHORTAGE · ZONE WISE x DESIGNATION", lvl: "ZONE", head: SH, kinds: SK, rows: lrows(byLevel(rows, "ZONE", agg)) } : undefined,
                 note: "HR Dashboard store sheet, HIERARCHY BGT VS ACT (seat budget vs employees on roll). Shortage = BGT - ACT of each store where it is short, added up; an excess in one store does not cover a shortage in another (excess shown separately)." });
      });
    }
    if (o.k === "cstr") {   // 08-Dec-2026: C-articles with L7D sell-through >= 50 % (L7D sale qty / (L7D sale + stock now)), per store
      return storeAgg("/api/v1/retail-ops-dashboard/cstr", function (s) {
        return { HA: n(s.HI_ARTS) || 0, HQ: n(s.HI_Q) || 0, HV: n(s.HI_V) || 0, HS: n(s.HI_S) || 0, SA: n(s.SOLD_ARTS) || 0, Q: n(s.L7_Q) || 0 };
      }, L).then(function (v) {
        var t = v.tot;
        return done({ tiles: [["HIGH STR ARTICLES", t.HA, "n"], ["ARTICLES SOLD L7D", t.SA, "n"], ["HIGH STR L7D QTY", t.HQ, "n"], ["HIGH STR L7D VALUE", t.HV, "m"],
                              ["HIGH STR STOCK LEFT", t.HS, "n"], ["STR OF HIGH STR ARTS", dv(t.HQ, t.HQ + t.HS), "p"]],
                 head: ["HIGH STR ARTS", "SOLD ARTS", "L7D QTY", "L7D VALUE", "STOCK LEFT", "STR %"], kinds: ["n", "n", "n", "m", "n", "p"],
                 rows: v.rows.map(function (r) { var q = r[1]; return [r[0], [q.HA, q.SA, q.HQ, q.HV, q.HS, dv(q.HQ, q.HQ + q.HS)]]; }).sort(function (a, b) { return b[1][0] - a[1][0]; }),
                 page: "", note: "C-article report: store x article sell-through over the last 7 days (" + (v.date || "") + ") = L7D sale qty / (L7D sale qty + stock now). High STR = 50 % or more (user). Stock left = what those articles still have in the store - candidates for replenishment." });
      });
    }
    if (o.k === "hrgrp" && o.what === "VACANT") {   // one card: BGT / ACT / SHORT / EXCESS per designation (HR Dashboard hierarchy BGT vs ACT)
      // 10-Dec-2026 (user): SHORT and EXCESS shown apart (tiles + grid columns), worked out store by store: a store's short is not offset by another's excess
      var DG = [["NON-MGMT", null], ["SM", "SM"], ["ASM", "ASM"], ["FM", "FM"], ["DCH", "DC HEAD"], ["LP", "LP"]], hw = {};
      hw.b = HRTOT + " / BGT"; hw.a = HRTOT + " / ACT";
      DG.forEach(function (g, i) { if (g[1]) { hw["b" + i] = "HIERARCHY BGT VS ACT / " + g[1] + " / BGT"; hw["a" + i] = "HIERARCHY BGT VS ACT / " + g[1] + " / ACT"; } });
      var hcard = cardOf("hrd");
      return Promise.all([loadStoreAll(hcard), storeMap(), bundle()]).then(function (r) {
        var m = r[0], at = r[1];
        if (!m) throw new Error("HR Dashboard has no store sheet.");
        var sc = -1; m.lab.forEach(function (k) { if (sc < 0 && SCD.test(up(norm(m.cols[k].name)))) sc = k; });
        var ix = {}; Object.keys(hw).forEach(function (k) { ix[k] = colOf(m, hw[k]); });
        if (sc < 0 || ix.b < 0 || ix.a < 0) throw new Error("HR Dashboard store sheet: store code or HIERARCHY BGT VS ACT columns not found.");
        var rows = inScope(m.rows.filter(function (x) { return !isTot(m, x) && norm(x[sc]) && (!ACTIVE || ACTIVE[up(x[sc])]); }).map(function (x) {
          var a = at[up(x[sc])] || {}, o2 = {}, v = {};
          Object.keys(ix).forEach(function (k) { v[k] = ix[k] >= 0 ? n(x[ix[k]]) || 0 : 0; });
          DG.forEach(function (g, i) {
            var b = v["b" + i], c = v["a" + i];
            if (!g[1]) { b = v.b; c = v.a; DG.forEach(function (h, j) { if (h[1]) { b -= v["b" + j]; c -= v["a" + j]; } }); }
            o2["B" + i] = b; o2["A" + i] = c; o2["S" + i] = Math.max(0, b - c); o2["E" + i] = Math.max(0, c - b);
          });
          var tb = 0, ta = 0, ts = 0, te = 0;
          DG.forEach(function (g, i) { tb += o2["B" + i]; ta += o2["A" + i]; ts += o2["S" + i]; te += o2["E" + i]; });
          o2.B = tb; o2.A = ta; o2.S = ts; o2.E = te; o2.NS = ts > 0 ? 1 : 0; o2.NE = te > 0 ? 1 : 0;
          return { code: up(x[sc]), zone: a.zone || "", state: a.state || "", cluster: a.cluster || "", slab: a.slab || "", o: o2 };
        }));
        function agg(rs) { var s = {}; rs.forEach(function (q) { for (var k in q.o) s[k] = (s[k] || 0) + q.o[k]; }); return s; }
        var t = agg(rows), dsg = L === "DESIGNATION", lv = dsg ? [] : byLevel(rows, L, agg);
        var DH = ["BGT", "ACT", "SHORT", "EXCESS", "ACH %"], DK = ["n", "n", "n", "n", "p"];
        var desgRows = DG.map(function (g, i) { return [g[0], [t["B" + i] || 0, t["A" + i] || 0, t["S" + i] || 0, t["E" + i] || 0, dv(t["A" + i], t["B" + i])]]; });
        var lvlRows = function (rs) { return rs.map(function (q) { var b = q[1]; return [q[0], [b.B || 0, b.A || 0, b.S || 0, b.E || 0, dv(b.A, b.B)]]; }); };
        var XH = [], XK = []; DG.forEach(function (g) { XH.push(g[0] + " SHORT", g[0] + " EXCESS"); XK.push("n", "n"); });
        var xRows = function (rs) { return rs.map(function (q) { var b = q[1], a = []; DG.forEach(function (g, i) { a.push(b["S" + i] || 0, b["E" + i] || 0); }); return [q[0], a]; }); };
        return done({ tiles: [["BGT", t.B || 0, "n"], ["ACT", t.A || 0, "n"], ["SHORT", t.S || 0, "n"], ["EXCESS", t.E || 0, "n"],
                              ["STORES SHORT", t.NS || 0, "n"], ["STORES EXCESS", t.NE || 0, "n"]], ach: dv(t.A, t.B),
                 head: DH, kinds: DK, rows: dsg ? desgRows : lvlRows(lv), page: hcard.page + "?sheet=" + encodeURIComponent(src(hcard, "STORE").sheet),
                 extra: dsg ? { title: "SHORT / EXCESS · ZONE WISE x DESIGNATION", lvl: "ZONE", head: XH, kinds: XK, rows: xRows(byLevel(rows, "ZONE", agg)) }
                            : { title: "DESIGNATION WISE", lvl: "DESIGNATION", head: DH, kinds: DK, rows: desgRows },
                 note: "HR Dashboard store sheet, HIERARCHY BGT VS ACT (seat master budget vs employees on roll), active stores only. SHORT = BGT - ACT of every store and designation where it is short, added up; " +
                   "EXCESS = ACT - BGT where it is over, added up - an excess in one store does not cover a shortage in another. NON-MGMT = all designations except SM, ASM, FM, LP and DC HEAD." });
      });
    }
    if (o.k === "hrgrp") {   // one card: joined / separated per designation, TD and MTD
      var sep = o.what === "SEPARATED", JD = [["SM", "SM"], ["ASM", "ASM"], ["FM", "FM"], ["DCH", "DC HEAD"], ["LP", "LP"]];
      var jrows = function (b) { return JD.map(function (g) { return [g[0], [b[g[0] + "_TD"] || 0, b[g[0] + "_MTD"] || 0]]; }); };
      var jlv = function (rs) { return rs.map(function (r) { var b = r[1]; return [r[0], JD.map(function (g) { return b[g[0] + "_MTD"] || 0; }).concat([b.TD || 0, b.MTD || 0])]; }); };
      var JH = JD.map(function (g) { return g[0] + " MTD"; }).concat(["TOTAL TD", "TOTAL MTD"]), JK = JH.map(function () { return "n"; });
      return storeAgg("/api/v1/retail-ops-dashboard/joined", function (s) {
        var ds = upper(s.DS), g = JD.filter(function (x) { return x[1] === ds; })[0];
        if (!g) return null;
        var o2 = {}, a = n(s[(sep ? "SEP_" : "") + "TD"]) || 0, m = n(s[(sep ? "SEP_" : "") + "MTD"]) || 0;
        o2[g[0] + "_TD"] = a; o2[g[0] + "_MTD"] = m; o2.TD = a; o2.MTD = m;
        return o2;
      }, L === "DESIGNATION" ? "ZONE" : L).then(function (v) {
        var t = v.tot, dsg = L === "DESIGNATION";
        return done({ tiles: [[o.what + " TD", t.TD || 0, "n"], [o.what + " MTD", t.MTD || 0, "n"]],
                 head: dsg ? ["TD", "MTD"] : JH, kinds: dsg ? ["n", "n"] : JK,
                 rows: dsg ? jrows(t) : jlv(v.rows), page: "/hr-dashboard",
                 extra: dsg ? { title: o.what + " · ZONE WISE x DESIGNATION", lvl: "ZONE", head: JH, kinds: JK, rows: jlv(v.rows) }
                            : { title: "DESIGNATION WISE", lvl: "DESIGNATION", head: ["TD", "MTD"], kinds: ["n", "n"], rows: jrows(t) },
                 note: "HRMS employee master, store locations: " + (sep ? "status LEFT with date of leaving" : "date of joining") + " = " + (v.date || "the report day") +
                   " (TD) or this month to it (MTD), designations SM, ASM, FM, DC HEAD and LP." });
      });
    }
    if (o.k === "grt" || o.k === "hrmove") {
      var url = o.k === "grt" ? "/api/v1/retail-ops-dashboard/prd0005" : "/api/v1/retail-ops-dashboard/joined", DS = o.d === "DCH" ? "DC HEAD" : o.d;
      return storeAgg(url, function (s) {
        if (o.k === "grt") return o.made ? { A: n(s[per + "_PACK_HU"]) || 0 } : { A: n(s[per + "_DISP_HU"]) || 0, Q: n(s[per + "_DISP_Q"]) || 0, IP: n(s.INPROC_HU) || 0 };
        return upper(s.DS) === DS ? { A: n(s[(o.sep ? "SEP_" : "") + per]) || 0 } : null;
      }, L).then(function (v) {
        var t = v.tot, lab = o.k === "grt" ? (o.made ? "0005 HU MADE" : "0005 HU DISPATCHED") : DS + (o.sep ? " SEPARATED" : " JOINED");
        var tiles = [[lab + " " + per, t.A || 0, "n"]];
        if (o.k === "grt" && !o.made) tiles.push(["DISPATCHED QTY", t.Q || 0, "n"], ["IN PROCESS HU (NOW)", t.IP || 0, "n"]);
        return done({ tiles: tiles, head: [per], kinds: ["n"], rows: v.rows.map(function (r) { return [r[0], [r[1].A || 0]]; }), page: o.k === "grt" ? "" : "/hr-dashboard",
                 note: o.k === "grt" ? "Store 0005 (GRT) HUs " + (o.made ? "packed / created" : "gate-exited") + " " + (per === "TD" ? "on " : "this month to ") + (v.date || "the latest day") + " (store 0005 PRD report)."
                                     : "HRMS employee master, designation " + DS + ": " + (o.sep ? "status LEFT with date of leaving" : "date of joining") + " = " + (v.date || "the report day") + (per === "TD" ? "" : " month to date") + ", store locations." });
      });
    }
    function simple(id, want, tiles, achOf, head, extra) {
      return packVals(id, want, L).then(function (v) {
        function val(ob, k) { return typeof k === "function" ? k(ob) : ob[k]; }
        return done(Object.assign({ tiles: tiles.map(function (t) { return [t[0], val(v.tot, t[1]), t[2]]; }), ach: achOf ? achOf(v.tot) : undefined,
                 head: head.map(function (h) { return h[0]; }), kinds: head.map(function (h) { return h[2]; }),
                 rows: v.rows.map(function (r) { return [r[0], head.map(function (h) { return val(r[1], h[1]); })]; }), page: v.page }, extra || {}));
      });
    }
    if (o.k === "grtbgt") {   // SAP YWM_PRDNEW (store PRD 0005), season S, territory 2 stores only
      // 10-Dec-2026 (user): BGT = season-S SAP MB52 stock in 0001/0006/0017 on the 1st (PULSE.RODASH_GRT_BGT_MB52, frozen); TD BGT = month BGT / days;
      // ACT = season-S qty dispatched TD / MTD; ACH % = ACT / BGT; BALANCE = month BGT - MTD ACT; tabs ZONE, STATE, CLUSTER, STORE, SSN
      return Promise.all([part("grts"), storeMap()]).then(function (r) {
        var d = r[0].data, at = r[1], td = per === "TD";
        var rows = inScope(d.stores.map(function (s) {
          var a = at[up(s.STORE_CODE)] || {}, bm = n(s.BGT) || 0, mtd = n(s.MTD) || 0;
          return { code: up(s.STORE_CODE), zone: a.zone || "", state: a.state || "", cluster: a.cluster || "", slab: a.slab || "", ssn: "S",
                   o: { A: n(td ? s.TD : s.MTD) || 0, B: bm / (td ? (n(s.DIM) || 30) : 1), BAL: bm - mtd, Q1: n(s.Q0001) || 0, Q6: n(s.Q0006) || 0, Q17: n(s.Q0017) || 0 } };
        }).filter(function (x) { return terr(x.zone) === "T2"; }));
        function agg(rs) { var o2 = { A: 0, B: 0, BAL: 0, Q1: 0, Q6: 0, Q17: 0, N: rs.length }; rs.forEach(function (x) { o2.A += x.o.A; o2.B += x.o.B; o2.BAL += x.o.BAL; o2.Q1 += x.o.Q1; o2.Q6 += x.o.Q6; o2.Q17 += x.o.Q17; }); o2.B = Math.round(o2.B); return o2; }
        var t = agg(rows), lv = byLevel(rows, L === "TERRITORY" ? "ZONE" : L, agg);
        var mon = d.date ? ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"][Number(String(d.date).slice(5, 7)) - 1] : "";
        return done({ tiles: [[(td ? "BGT TD (MB52 01-" + mon + " / DAYS)" : "BGT (MB52 01-" + mon + ")"), t.B, "n"], ["ACT DISPATCHED " + per, t.A, "n"],
                              ["BALANCE (BGT - MTD ACT)", t.BAL, "n"], ["BGT 0001", t.Q1, "n"], ["BGT 0006", t.Q6, "n"], ["BGT 0017", t.Q17, "n"], ["T2 STORES", t.N, "n"]],
                 ach: dv(t.A, t.B),
                 head: ["BGT", "ACT", "ACH %", "BALANCE"], kinds: ["n", "n", "p", "n"],
                 rows: lv.map(function (x) { var q = x[1]; return [x[0], [q.B, q.A, dv(q.A, q.B), q.BAL]]; }).sort(function (a, b) { return (b[1][3] || 0) - (a[1][3] || 0); }),
                 page: "",
                 note: "Season S only, territory 2 stores only. BGT = season-S stock in SAP MB52 (MARD), storage locations 0001 + 0006 + 0017, on the 1st of the month, " +
                   "pulled straight from SAP and frozen per store" + (td ? " (TD BGT = month BGT / days in the month)" : "") + ". ACT = season-S qty dispatched from store 0005 (HU gate exit, SAP YWM_PRDNEW) " +
                   (td ? "on " + (d.date || "the latest day") : "this month to " + (d.date || "the latest day")) + ". ACH % = ACT / BGT. BALANCE = month BGT - MTD ACT. " +
                   "BGT 0001 / 0006 / 0017 = the month BGT split by storage location. Stock on the 1st = SAP MARDH (end of the previous period) for articles moved since, else MARD. " +
                   "Season = the article's category season in SAP (ZMC master)." });
      });
    }
    if (o.k === "grtbgt_prodx") {   // 08-Dec-2026 (user): GRT BGT from the retail app's Manpower Planning dashboard (SOMPS GRT blocks, Productivity report)
      var G = "0001 DAILY MANPOWER - GRT ", ST = [["SEARCHING", "SRCH"], ["SCANNING", "SCAN"], ["PROCESSING", "PROC"]], gw = {};
      ST.forEach(function (s) {
        var b = G + s[0] + " / QTY TGT / ";
        gw[s[1] + "B"] = b + "BGT"; gw[s[1] + "P"] = b + "TD / PLAN"; gw[s[1] + "T"] = b + "TD / ACT"; gw[s[1] + "M"] = b + "MTD / ACT"; gw[s[1] + "L"] = b + "BALANCE QTY"; gw[s[1] + "Q"] = b + "MTD / PLAN";
      });
      // 09-Dec-2026 (user): territory 2 only. TOTAL -> T2; a T1 territory / zone has nothing to show; a T2 zone stays as picked
      var gsc = st.scope || "T:T2", gz = scopeZone();
      if ((gsc[0] === "T" && gsc !== "T:T2") || ((gsc[0] === "Z" || gsc[0] === "C" || gsc[0] === "P") && gz.indexOf("T2-") !== 0))
        return Promise.reject(new Error("GRT BGT VS ACT is for territory 2 stores only: pick TOTAL, TERRITORY T2 or a T2 zone."));
      // 10-Dec-2026 (user): STORE tab = the report's store sheet (MAIN, one row per store, 200 a page), T2 stores of the scope
      function grtStores() {
        var base = "/api/v1/productivity-report/MAIN", all = [];
        function page(off) {
          return limited(base + "?offset=" + off).then(function (d) {
            all = all.concat(d.rows || []);
            return off + (d.page_rows || 200) < (d.total || 0) ? page(off + (d.page_rows || 200)) : d;
          });
        }
        return page(0).then(function (d) {
          var cols = d.columns || [];
          function ci(path) { for (var i = 0; i < cols.length; i++) if (cols[i].groups.concat([cols[i].name]).join(" / ") === path) return i; return -1; }
          function li(nm) { for (var i = 0; i < cols.length; i++) if (!cols[i].groups.length && up(norm(cols[i].name)) === nm) return i; return -1; }
          var tc = li("TERRITORY"), zc = li("ZONE"), sc = li("ST CD"), nc = li("ST NM"), ix = {};
          Object.keys(gw).forEach(function (k) { ix[k] = ci(gw[k]); });
          if (sc < 0 || tc < 0) throw new Error("Productivity report store sheet: store code or territory column not found.");
          return all.filter(function (r) {
            var a = HFAT[up(norm(r[sc]))] || {};
            return norm(r[sc]) && up(norm(r[tc])) === "T2" && (gsc[0] !== "Z" || up(norm(r[zc])) === up(gsc.slice(2))) &&
                   (gsc[0] !== "C" || a.cluster === gsc.slice(2)) && (gsc[0] !== "P" || up(norm(r[sc])) === up(gsc.slice(2)));
          }).map(function (r) {
            var o = {}; Object.keys(ix).forEach(function (k) { o[k] = ix[k] >= 0 ? n(r[ix[k]]) : null; });
            return [sname(r[sc], nc >= 0 ? r[nc] : ""), o];
          });
        });
      }
      return Promise.all([packVals("prodx", gw, L, gsc), L === "STORE" ? grtStores() : null]).then(function (pr) {
        var v = pr[0], td = per === "TD", t = v.tot;
        if (pr[1]) v.rows = pr[1];
        function a(b, k) { return td ? b[k + "T"] : b[k + "M"]; }
        var bgt = function (b) { return td ? b.PROCP : b.PROCB; };   // TD: today's target (plan); MTD: the GRT budget
        var pl = function (b) { return td ? b.PROCP : b.PROCQ; };     // 09-Dec-2026 (user): ACH % against the plan (TD plan / MTD plan)
        return done({ tiles: [[td ? "BGT TD (DAY PLAN)" : "TTL BGT (MONTH)", bgt(t), "n"], td ? ["TTL BGT (MONTH)", t.PROCB, "n"] : ["MTD PLAN", t.PROCQ, "n"], ["SEARCHING ACT", a(t, "SRCH"), "n"], ["SCANNING ACT", a(t, "SCAN"), "n"],
                              ["PROCESSING ACT", a(t, "PROC"), "n"], ["SHORT / EXCESS VS PLAN", (a(t, "PROC") || 0) - (pl(t) || 0), "s"]].concat(td ? [] : [["BALANCE QTY", t.PROCL, "n"]]),
                 ach: dv(a(t, "PROC"), pl(t)),
                 head: (td ? ["TGT"] : ["BGT", "MTD PLAN"]).concat(["SEARCH", "SCAN", "PROCESS", "ACH %"]).concat(td ? [] : ["BALANCE"]),
                 kinds: (td ? ["n"] : ["n", "n"]).concat(["n", "n", "n", "p"]).concat(td ? [] : ["n"]),
                 rows: (L === "STORE" ? v.rows.slice().sort(function (x, y) { return (pl(y[1]) || 0) - (pl(x[1]) || 0); }) : v.rows).map(function (r) { var b = r[1]; return [r[0], (td ? [bgt(b)] : [bgt(b), pl(b)]).concat([a(b, "SRCH"), a(b, "SCAN"), a(b, "PROC"), dv(a(b, "PROC"), pl(b))]).concat(td ? [] : [b.PROCL])]; }),
                 page: v.page,
                 note: "Territory 2 stores. Retail app Manpower Planning (SOMPS) GRT blocks, via the Productivity report (refreshed every 2 hours): " + (td ? "TGT = today's GRT plan (day-wise BGT), ACT = today's qty per step; TTL BGT = the month's GRT budget." :
                   "BGT = the store's GRT budget, ACT = qty done this month per step (searching > scanning > processing), BALANCE = budget still to do.") +
                   " ACH % = processing ACT / " + (td ? "TGT" : "MTD PLAN") + "." });
      });
    }
    if (o.k === "v01prod") {
      var P = "0002 DAILY MANPOWER - V01 TO 0001 STK TRANSFER / ";
      // 08-Dec-2026 (user): target = V01 stock at the start of the period + V01 received in it = V01 pending now + transferred to 0001 in it
      var pw = { mp: P + "MANPOWER PLAN / " + per + " / PLAN", ma: P + "MANPOWER PLAN / " + per + " / ACT", tp: P + "QTY TGT / " + per + " / PLAN", ta: P + "QTY TGT / " + per + " / ACT" };
      var vq = storeAgg("/api/v1/retail-ops-dashboard/v01", function (s) { return { Q: n(s.Q) || 0, Q1: n(s.Q1) || 0 }; }, L);
      if (L === "SSN") return vq.then(function (v) {
        var t = v.tot;
        return done({ tiles: [["V01 PENDING NOW", t.Q, "n"], ["OF IT >1 DAY", t.Q1, "n"]], head: ["V01 NOW", ">1 DAY"], kinds: ["n", "n"],
                 rows: v.rows.map(function (r) { return [r[0], [r[1].Q, r[1].Q1]]; }), page: "",
                 note: "V01 pending stock by season (V01 pending report, " + (v.date || "latest") + "). The transfer to 0001 (Productivity report) has no season split, so target / ACT are not shown here." });
      });
      return Promise.all([packVals("prodx", pw, L).catch(function () { return null; }), vq]).then(function (r) {
        var pv = r[0], v = r[1], pr = {};
        (pv ? pv.rows : []).forEach(function (x) { pr[x[0]] = x[1]; });
        function fig(p2, q) { p2 = p2 || {}; var act = n(p2.ta), tg = (q.Q || 0) + (act || 0); return [q.Q || 0, act, tg, act === null ? null : dv(act, tg), n(p2.tp), n(p2.mp), n(p2.ma)]; }
        var t = fig(pv && pv.tot, v.tot);
        return done({ tiles: [["V01 NOW", t[0], "n"], ["TRANSFERRED " + per, t[1], "n"], ["TARGET (V01 + RECEIVED)", t[2], "n"], ["PRODX PLAN TGT", t[4], "n"],
                              ["MANPOWER PLAN", t[5], "n"], ["MANPOWER ACT", t[6], "n"]], ach: t[3],
                 head: ["V01 NOW", "TRANSFERRED", "TARGET", "ACH %", "PRODX TGT"], kinds: ["n", "n", "n", "p", "n"],
                 rows: v.rows.map(function (x) { var f = fig(pr[x[0]], x[1]); return [x[0], [f[0], f[1], f[2], f[3], f[4]]]; }), page: "/productivity-report",
                 note: "Target = V01 stock at the start of the " + (per === "TD" ? "day" : "month") + " + V01 received since = V01 pending now (V01 pending report, " + (v.date || "latest") +
                   ") + qty transferred V01 > 0001 " + per + " (Productivity report ACT). ACH % = transferred / target. PRODX TGT = the Productivity report's own plan, for reference." });
      });
    }
    if (o.k === "v01prod_old") {
      return simple("prodx", { mp: P + "MANPOWER PLAN / " + per + " / PLAN", ma: P + "MANPOWER PLAN / " + per + " / ACT", tp: P + "QTY TGT / " + per + " / PLAN", ta: P + "QTY TGT / " + per + " / ACT" },
        [["MANPOWER PLAN", "mp", "n"], ["MANPOWER ACT", "ma", "n"], ["TARGET V01 > 0001", "tp", "n"], ["ACT SCANNING", "ta", "n"]], function (b) { return dv(b.ta, b.tp); },
        [["MP PLAN", "mp", "n"], ["TARGET", "tp", "n"], ["ACT", "ta", "n"], ["PROD %", function (b) { return dv(b.ta, b.tp); }, "p"]],
        { note: "Productivity report, activity '0002 DAILY MANPOWER - V01 TO 0001 STK TRANSFER' (" + per + "). Productivity comp = act scanning / target." + (x[7] === "STATE WISE" ? "" : "") });
    }
    if (o.k === "vacant") {
      var D = o.d === "DCH" ? "DC HEAD" : o.d, MG = ["SM", "ASM", "FM", "LP", "DC HEAD"], want = {};
      if (D) { want.b = "HIERARCHY BGT VS ACT / " + D + " / BGT"; want.a = "HIERARCHY BGT VS ACT / " + D + " / ACT"; }
      else {
        want.b = HRTOT + " / BGT"; want.a = HRTOT + " / ACT";
        MG.forEach(function (g, i) { want["b" + i] = "HIERARCHY BGT VS ACT / " + g + " / BGT"; want["a" + i] = "HIERARCHY BGT VS ACT / " + g + " / ACT"; });
      }
      var bg = function (b) { var s = b.b; if (!D) MG.forEach(function (g, i) { s -= b["b" + i] || 0; }); return s; };
      var ac = function (b) { var s = b.a; if (!D) MG.forEach(function (g, i) { s -= b["a" + i] || 0; }); return s; };
      var vac = function (b) { var p = bg(b), a = ac(b); return p === null || a === null ? null : Math.max(0, p - a); };
      return simple("hrd", want, [["BGT", bg, "n"], ["ACT", ac, "n"], ["VACANT", vac, "n"]], function (b) { return dv(ac(b), bg(b)); },
        [["BGT", bg, "n"], ["ACT", ac, "n"], ["VACANT", vac, "n"]], { note: D ? "" : "Non-management = all designations except SM, ASM, FM, LP and DC HEAD." });
    }
    if (o.k === "vvwork") {
      return simple(o.id, { b: "WORKING VS APPROVED STATUS / " + per + " BGT", a: "WORKING VS APPROVED STATUS / " + per + " WORKING" },
        [["BGT", "b", "n"], ["WORKING", "a", "n"]], function (b) { return dv(b.a, b.b); }, [["BGT", "b", "n"], ["WORKING", "a", "n"], ["COMP %", function (b) { return dv(b.a, b.b); }, "p"]]);
    }
    if (o.k === "vvappr") {
      return simple("vvx", { w: "WORKING VS APPROVED STATUS / " + per + " WORKING", a: "WORKING VS APPROVED STATUS / " + per + " APPROVE (CM)", p: "WORKING VS APPROVED STATUS / APPROVAL PENDING (CM)" },
        [["CM APPROVAL PENDING", "p", "n"], ["WORKED " + per, "w", "n"], ["CM APPROVED " + per, "a", "n"]], function (b) { return dv(b.a, b.w); },
        [["PENDING", "p", "n"], ["WORKED", "w", "n"], ["APPROVED", "a", "n"]], { note: "VV Article report: CM approval pending is the report's current pending count (not split TD / MTD)." });
    }
    if (o.k === "vvconv") {
      var CV = o.id === "vvx" ? "CONVERT STATUS / " : "CONVERT STATUS / " + (per === "TD" ? "L7D" : "L30D") + " CONVERT STATUS / ";
      var keys = o.id === "vvx" ? ["G", "HH", "H", "NA"] : ["HH", "H", "NA", "V"], w = {};
      keys.forEach(function (k) { w[k] = CV + k; });
      w.T = CV + (o.id === "vvx" ? "TTL CONVERT VV TO HH,G,NA,H" : "TTL CONVERT VV TO HH,H,NA,V");
      return simple(o.id, w, [["TTL CONVERTED", "T", "n"]].concat(keys.map(function (k) { return [k, k, "n"]; })), null,
        [["TTL", "T", "n"]].concat(keys.map(function (k) { return [k, k, "n"]; })),
        { note: o.id === "vvx" ? "VV Article report convert status (current)." : "VV Maj Cat report convert status, " + (per === "TD" ? "last 7 days" : "last 30 days") + "." });
    }
    if (o.k === "dr") {
      var RAISE = per === "TD" ? "STR DR RAISE / TD RAISE QTY" : "STR DR RAISE / MTD RAISE FROM 1 OCT",
          APPR = per === "TD" ? "STR DR RAISE / CM TD APPROVE" : "STR DR RAISE / CM MTD APPROVE",
          SCAN = per === "TD" ? "DR APPROVED SCANNING / TD SCAN QTY" : "DR APPROVED SCANNING / MTD SCAN QTY";
      var dw = { r: RAISE, a: APPR, s: SCAN };
      var head = /RAISED/.test(o.q) ? "r" : /APPROVED/.test(o.q) ? "a" : "s";
      var lbl = { r: "DR RAISED QTY", a: "DR CM APPROVED QTY", s: "DR SCANNED INTO 0006 QTY" };
      return simple("pln", dw, [[lbl[head], head, "n"]].concat(["r", "a", "s"].filter(function (k) { return k !== head; }).map(function (k) { return [lbl[k], k, "n"]; })),
        head === "a" ? function (b) { return dv(b.a, b.r); } : head === "s" ? function (b) { return dv(b.s, b.a); } : null,
        [["RAISED", "r", "n"], ["APPROVED", "a", "n"], ["SCANNED", "s", "n"]],
        { note: "OPS Dashboard - Retail Planning: STR DR RAISE and DR APPROVED SCANNING (" + per + "). 'DR transfer in 0006' = approved DR quantity scanned." });
    }
    if (o.k === "cctv") {
      var cctvMon = "";
      return storeAgg("/api/v1/retail-ops-dashboard/cctv", function (s) {
        if (s.MON) cctvMon = String(s.MON).slice(0, 7);
        var g = up(s.GRADE); return { A: g === "A" ? 1 : 0, B: g === "B" ? 1 : 0, C: g === "C" ? 1 : 0, N: n(s.N) || 0, TDN: n(s.TDN) || 0, PEND: n(s.PEND) || 0, DONE: n(s.DONE) || 0 };
      }, L).then(function (v) {
        var t = v.tot, MN = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], mo = cctvMon;
        return done({ tiles: [["C-GRADE STORES", t.C || 0, "n"], ["B-GRADE STORES", t.B || 0, "n"], ["A-GRADE STORES", t.A || 0, "n"], ["MTD OBSERVATIONS", t.N || 0, "n"],
                              ["ATR DONE", t.DONE || 0, "n"], ["ATR PENDING", t.PEND || 0, "n"]], ach: dv(t.DONE, t.N),
                 head: ["C", "B", "A", "OBS", "ATR PEND"], kinds: ["n", "n", "n", "n", "n"],
                 rows: v.rows.map(function (r) { return [r[0], [r[1].C || 0, r[1].B || 0, r[1].A || 0, r[1].N || 0, r[1].PEND || 0]]; })
                   .sort(function (a, b) { return b[1][0] - a[1][0] || b[1][1] - a[1][1] || b[1][3] - a[1][3]; }),
                 page: "/cctv-monitoring?sheet=GAP_CGRADE",
                 note: "CCTV MONITORING REPORT " + (mo ? MN[Number(mo.slice(5, 7)) - 1] + "-" + mo.slice(0, 4) : "") + " (//file/01-RETAIL OPERATION/99-MISC/CCTV, sheet WEEK WISE): each store's MTD grade and observations as in the file, file saved " + (v.date || "-") + ". Ach % = ATR done / observations." });
      });
    }
    if (o.k === "cctvm") {
      return storeAgg("/api/v1/retail-ops-dashboard/cctvm", function (s) {
        var o2 = {}, mo = String(s.MON || "").slice(0, 7); if (!mo) return null;
        o2["C" + mo] = up(s.GRADE) === "C" ? 1 : 0; o2["N" + mo] = n(s.N) || 0; return o2;
      }, L).then(function (v) {
        var t = v.tot, ms = Object.keys(t).filter(function (k) { return k[0] === "C"; }).map(function (k) { return k.slice(1); }).sort();   // every month in the files (2026); the card shows the last 3
        var MN = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];
        function ml(m) { return MN[Number(m.slice(5, 7)) - 1] + "-" + m.slice(2, 4); }
        // 10-Dec-2026 (user): a small card per month (every month in the files, latest first)
        return done({ small: true, tiles: ms.slice().reverse().map(function (m) { return [ml(m), t["C" + m] || 0, "n"]; }),
                 head: ms.map(ml), kinds: ms.map(function () { return "n"; }),
                 rows: v.rows.map(function (r) { return [r[0], ms.map(function (m) { return r[1]["C" + m] || 0; })]; })
                   .filter(function (r) { return L !== "STORE" || r[1].some(function (x) { return x > 0; }); })
                   .sort(function (a, b) { return b[1].reduce(function (s, x) { return s + x; }, 0) - a[1].reduce(function (s, x) { return s + x; }, 0); }),
                 page: "/cctv-monitoring?sheet=GAP_CGRADE",
                 note: "C-grade stores per month = stores graded C in that month's CCTV MONITORING REPORT file (//file/01-RETAIL OPERATION/99-MISC/CCTV/<MON>-2026/CCTV REPORT). The current month is month to date; latest file saved " + (v.date || "-") + "." });
      });
    }
    if (o.k === "mclose" || o.k === "score") return kMonth(o, L, done);
    if (o.k === "sdress") return kDressAll(o, L, done);
    if (o.k === "bci") return kBci(o, L, done);
    if (o.k === "bcit") return kBciType(o, L, done);
    if (o.k === "miss") return kMiss(o, L, done);
    if (o.k === "missc") return kMissSc(o, L, done);
    if (o.k === "cmv") return kCmv(o, L, done);
    if (o.k === "dti") return kDti(o, L, done);
    if (o.k === "cctv_old") {
      if (o.month) return Promise.resolve(done({ pending: "CCTV C-grade month wise: the CCTV report keeps the current month only (weekly grades), so month-on-month counts are not available yet." }));
      return load(cardOf("cctv"), "ZONE").then(function (m) {
        var gi = colOf(m, "MTD GRADE"), zi = colOf(m, "ZONE"), si = colOf(m, "ST CD"), ni = colOf(m, "ST NM"), sc = st.scope, v = sc.slice(2);
        var rs = m.rows.filter(function (r) { return up(r[gi]) === "C"; });
        if (sc) rs = rs.filter(function (r) { var z = norm(r[zi]); return sc[0] === "T" ? z.indexOf(v + "-") === 0 : z === v; });
        var g = {}; rs.forEach(function (r) { var z = L === "STORE" ? norm(r[si]) + " " + norm(r[ni]) : norm(r[zi]) || "(BLANK)"; g[z] = (g[z] || 0) + 1; });
        return done({ tiles: [["C-GRADE STORES", rs.length, "n"]], head: ["STORES"], kinds: ["n"],
                 rows: Object.keys(g).sort().map(function (z) { return [z, [g[z]]]; }), page: "/cctv-monitoring?sheet=GAP_CGRADE",
                 note: rs.length ? "CCTV report, C GRADE STORES sheet (MTD grade C)." : "No store is graded C this month (CCTV report, C GRADE STORES)." });
      });
    }
    if (o.k === "gap") {
      var NG = 5, names = ["GND DIFF", "PARAS PATHAR PHOTO", "VV-C ARTICLE", "VILLAIN MAJ CAT", "VV ARTICLE"];
      return storeAgg("/api/v1/retail-ops-dashboard/gaprel", function (s) {
        var b = { B: 0, A: 0 };
        for (var i = 0; i < NG; i++) { var bb = n(s[per + "_B" + i]) || 0, a = n(s[per + "_A" + i]) || 0; b.B += bb; b.A += a; b["B" + i] = bb; b["A" + i] = a; }
        return b;
      }, L === "GAP REPORT" ? null : L).then(function (v) {
        var t = v.tot;
        var rows = L === "GAP REPORT" ? names.map(function (nm, i) { return [nm, [t["B" + i] || 0, t["A" + i] || 0, dv(t["A" + i], t["B" + i])]]; })
                                      : v.rows.map(function (r) { return [r[0], [r[1].B, r[1].A, dv(r[1].A, r[1].B)]]; });
        return done({ tiles: o.rel ? [["RELEASED", t.B || 0, "n"], ["WORKED", t.A || 0, "n"], ["PENDING", Math.max(0, (t.B || 0) - (t.A || 0)), "n"]]
                                   : [["RELEASED", t.B || 0, "n"], ["WORKED", t.A || 0, "n"]],
                 ach: dv(t.A, t.B), head: ["RELEASED", "WORKED", "WORKED %"], kinds: ["n", "n", "p"], rows: rows, page: "/yes-no?sheet=FM_6_GAP_REPORT_WORKING",
                 note: "Gap line items released to stores (BGT) and worked (ACT) " + (per === "TD" ? "on " : "this month to ") + (v.date || "the latest day") +
                   ", from the FM Yes/No checklist '6. GAP REPORT WORKING'." });
      });
    }
    if (o.k === "mgrsc") {   // 08-Dec-2026 (user): CM / RM / ZM scorecard status, Karma 'SCORECARD FOR CM / RM / ZM', this month (last month alongside)
      return Promise.all([part("mgrsc"), storeMap()]).then(function (r) {
        var d = r[0].data, at = r[1], hasMap = Object.keys(at).length > 0;
        // 10-Dec-2026 (user): MTD = this calendar month (IST) from the 1st to today, not the latest month that has data; RM left out (no RM hierarchy)
        // 15-Dec-2026 (user, point 8: MTD status wrong): MTD = the month of the dashboard's date; and a scorecard a CM / ZM submits for
        // themself has no store code (only its area and the manager) - those were dropped, so the card counted only store-filed ones.
        // Each row is now placed by its store, else its area (cluster / zone code, also without the territory: Z7-C04 = T2-Z7-C04),
        // else the manager's name as the store master's CM / zonal head; a row still not placed counts in TOTAL only (NOT MAPPED)
        var pd = (document.getElementById("rdate") || {}).value || "";
        var now = new Date(Date.now() + 330 * 60000), cur = pd ? pd.slice(0, 7) : now.getUTCFullYear() + "-" + ("0" + (now.getUTCMonth() + 1)).slice(-2);
        var CL = {}, ZN = {};
        Object.keys(at).forEach(function (k) { var a = at[k]; if (a.cluster && !CL[up(a.cluster)]) CL[up(a.cluster)] = a; if (a.zone && !ZN[up(a.zone)]) ZN[up(a.zone)] = a; });
        function byCode(idx, v) {
          v = up(norm(v)); if (!v) return null; if (idx[v]) return idx[v];
          var hit = Object.keys(idx).filter(function (k) { return k.slice(-v.length - 1) === "-" + v; });
          return hit.length === 1 ? idx[hit[0]] : null;
        }
        function byHead(L, idx, nm) {
          nm = up(norm(nm)); if (!nm) return null;
          var hit = Object.keys(NAMES[L]).filter(function (k) { return up(NAMES[L][k]) === nm && idx[k]; });
          return hit.length === 1 ? idx[hit[0]] : null;
        }
        function place(s) {
          var a = at[up(s.ST)]; if (a) return { zone: a.zone, cluster: a.cluster, state: a.state };
          var R = up(s.ROLE);
          if (R === "ZM") { a = byCode(ZN, s.AREA) || byHead("ZONE", ZN, s.EMP_NAME); return a ? { zone: a.zone, cluster: "", state: a.state } : null; }
          a = byCode(CL, s.AREA) || byHead("CLUSTER", CL, s.EMP_NAME);
          return a ? { zone: a.zone, cluster: a.cluster, state: a.state } : null;
        }
        var all = d.stores.filter(function (s) { return up(s.ROLE) !== "RM"; }).map(function (s) {
          var pl = hasMap ? place(s) : null;
          return { s: s, code: up(s.ST), zone: pl ? pl.zone || "" : "", state: pl ? pl.state || "" : "", cluster: pl ? pl.cluster || "" : "", known: !!pl };
        });
        var rows = st.scope ? inScope(all.filter(function (x) { return x.known; })) : all;
        // expected managers in scope: CM = clusters, ZM = zones (from the store map); RM has no master, so it shows the managers who submitted
        var stores = inScope(Object.keys(at).map(function (k) { return at[k]; })), ncl = {}, nz = {};
        stores.forEach(function (x) { if (x.cluster) ncl[x.cluster] = 1; if (x.zone) nz[x.zone] = 1; });
        function mgr(x) {   // a store-filed scorecard without the manager: the CM / zonal head of that store's cluster / zone
          return norm(x.s.EMP_NAME) || (up(x.s.ROLE) === "ZM" ? NAMES.ZONE[up(x.zone)] : NAMES.CLUSTER[up(x.cluster)]) || "";
        }
        function key(x) { return L === "ROLE" ? up(x.s.ROLE) : L === "MANAGER" ? up(x.s.ROLE) + " · " + (mgr(x) || "(NO NAME)") + (x.s.EMP_ID ? " (" + x.s.EMP_ID + ")" : "")
                                 : x.known ? lkey(x, L) : "(NOT MAPPED)"; }
        function agg(rs) {
          var o2 = { N: 0, DONE: 0, PEND: 0, LN: 0, bs: 0, bn: 0, as: 0, an: 0, emp: {} };
          rs.forEach(function (x) {
            var s = x.s, now = String(s.MON).slice(0, 7) === cur;
            if (!now) { o2.LN += n(s.N) || 0; return; }
            o2.N += n(s.N) || 0; o2.DONE += n(s.DONE) || 0; o2.PEND += n(s.PEND) || 0;
            if (n(s.BGT) !== null) { o2.bs += n(s.BGT); o2.bn++; }
            var a = n(s.ACT_REV) !== null ? n(s.ACT_REV) : n(s.ACT); if (a !== null) { o2.as += a; o2.an++; }
            o2.emp[up(s.ROLE) + (up(mgr(x)) || s.EMP_ID || s.ST)] = 1;   // by name: the same manager is filed with and without an ID, or under several IDs
          });
          o2.M = Object.keys(o2.emp).length; o2.B = o2.bn ? o2.bs / o2.bn : null; o2.A = o2.an ? o2.as / o2.an : null;
          return o2;
        }
        var g = {}; rows.forEach(function (x) { var k = key(x); (g[k] = g[k] || []).push(x); });
        var lv = Object.keys(g).sort().map(function (k) { return [k, agg(g[k])]; }), t = agg(rows);
        var exp = { CM: Object.keys(ncl).length, ZM: Object.keys(nz).length };
        var role = function (R) { return agg(rows.filter(function (x) { return up(x.s.ROLE) === R; })); };
        var ML = monLab(cur);
        return done({ tiles: [["CM SUBMITTED MTD", role("CM").M, "n"], ["CLUSTERS (CM BGT)", exp.CM, "n"], ["ZM SUBMITTED MTD", role("ZM").M, "n"], ["ZONES (ZM BGT)", exp.ZM, "n"],
                              ["REVIEW DONE MTD", t.DONE, "n"], ["REVIEW PENDING MTD", t.PEND, "n"], ["LAST MONTH SUBMISSIONS", t.LN, "n"]],
                 ach: dv(t.DONE, t.N),
                 head: ["MANAGERS MTD", "SUBMISSIONS MTD", "DONE MTD", "PENDING MTD", "AVG BGT SCORE", "AVG ACT SCORE", "LAST MONTH SUBS"], kinds: ["n", "n", "n", "n", "n", "n", "n"],
                 rows: lv.map(function (x) { var q = x[1]; return [x[0], [q.M, q.N, q.DONE, q.PEND, q.B, q.A, q.LN]]; })
                   .sort(function (a, b) { return (b[1][3] || 0) - (a[1][3] || 0); }), page: "",
                 note: "Karma checklists SCORECARD FOR CM / ZM, month to date: " + ML + " from the 1st to the dashboard's date (last month's submissions alongside). A scorecard is placed by its store, else its cluster / zone, else its manager as the store master's CM / zonal head; one not placed counts in TOTAL only (NOT MAPPED). BGT for CM = clusters in the scope, for ZM = zones. RM is left out: there is no RM level in the store hierarchy. ACH % = reviews DONE / submissions. ACT score = after reportee review, else as per scorecard (0-100 only)." });
      });
    }
    if (o.k === "v02") {
      // 07-Dec-2026 (user): stores only = each store's own MSA storage type in SAP warehouse SDC (LX03), view PULSE.V_RODASH_STORE_MSA
      return storeAgg(L === "SSN" ? "/api/v1/retail-ops-dashboard/v02s" : "/api/v1/retail-ops-dashboard/v02", function (s) { return { Q: n(s.Q) || 0, V: n(s.V) || 0, N: 1 }; }, L).then(function (v) {
        var t = v.tot;
        return done({ tiles: [["STORE MSA QTY", t.Q || 0, "n"], ["STORE MSA VALUE", t.V || 0, "m"]].concat(L === "SSN" ? [] : [["STORES WITH STOCK", t.N || 0, "n"]]),
                 head: L === "STORE" ? ["QTY", "VALUE"] : ["STORES", "QTY", "VALUE"], kinds: L === "STORE" ? ["n", "m"] : ["n", "n", "m"],
                 rows: v.rows.map(function (r) { return [r[0], L === "STORE" ? [r[1].Q, r[1].V] : [r[1].N, r[1].Q, r[1].V]]; })
                   .sort(function (a, b) { return (b[1][b[1].length - 2] || 0) - (a[1][a[1].length - 2] || 0); }), page: "",
                 note: "Store MSA stock from SAP LX03 (warehouse SDC, each store's own MSA storage type), " + (v.date || "latest load") +
                   ". DC stock (DH24 / DW01 MSA-V02) is left out. Value = qty x the store's moving average price in SAP." +
                   (L === "SSN" ? " Season per article from the DC bin stock class (else the MIS grid season of its category); NA = the source's own label; STORES = stores holding that season." : "") });
      });
    }
    return Promise.resolve(done({ pending: "No source mapped yet." }));
  }
  function kfmt(v, k) {
    if (k === "s" || k === "sm") { var x = n(v); return x === null ? fmtv(v) : (x > 0 ? "+" : x < 0 ? "−" : "") + fmtv(Math.abs(x), false, k === "sm"); }
    return fmtv(v, k === "p" || k === "g", k === "m");
  }
  function ktone(v, k) { if (k === "s" || k === "sm") { var x = n(v); return x === null || x === 0 ? "" : x > 0 ? "good" : "bad"; } return tone(v, k === "p" || k === "g", k === "g"); }
  var HISTK = { sale: 1, saleday: 1, grow: 1, psf: 1, slab: 1 };
  function kvisible(x) {
    if (st.month && !HISTK[kpiOf(x).k]) return false;
    if (kst.kra && x[1] !== kst.kra) return false;
    if (st.g === "TD" && !/^TD/.test(x[4]) && x[4] !== "ALL") return false;   // "ALL": a card with no period (STAFF DRESS, 23-Dec-2026)
    if (st.g === "MTD" && !/^MTD/.test(x[4]) && x[4] !== "TD / MTD" && x[4] !== "ALL") return false;
    if (st.q && (x.slice(1).join(" ") + " OPS KPI").toLowerCase().indexOf(st.q) < 0) return false;
    return true;
  }
  function ktitle(x) {
    if (x[1] === "SALE") return x[2].replace(/^T2\b/, scopeName()) + (x[3] === "SALE" ? "" : " · " + x[3]);
    if (/LYSD|LYSP|^V01$/.test(x[6]) || !x[6]) return x[3];
    return x[6];
  }
  function ksub(x) { return [x[1], x[4], x[1] === "SALE" ? x[6] : x[3] !== ktitle(x) ? x[3] : ""].filter(Boolean).join(" · "); }
  // TD <-> MTD partner of each KPI card (same KPI, other period), for the paired view and the dialog's jump button
  var PARTNER = {};
  (function () {
    function pk(x) { return [x[1], x[2], x[3], String(x[6]).replace(/^(TD|MTD)-?/, "").replace(/LYS[DP]$/, "LY")].join("|"); }
    var td = {};
    XL.forEach(function (x) { if (/^TD/.test(x[4])) td[pk(x)] = x; });
    XL.forEach(function (x) { var t = /^MTD/.test(x[4]) && td[pk(x)]; if (t && !PARTNER[t[0]]) { PARTNER[t[0]] = x[0]; PARTNER[x[0]] = t[0]; } });
  })();
  function xOf(no) { return XL.filter(function (r) { return String(r[0]) === String(no); })[0]; }
  kst.view = "pair";
  function perTag(x) { return x[4] === "TD / MTD" ? x[4] : /^MTD/.test(x[4]) ? "MTD" : /^TD/.test(x[4]) ? "TD" : x[4]; }
  function kcardHtml(x) {
    var t = perTag(x);
    return '<article class="kcard kpi" data-no="' + x[0] + '" tabindex="0" title="Excel rows ' + x[9].join(", ") + '"><div class="ktop"><span class="idx">' + esc(x[1]) +
      '</span><span class="pill per' + (t === "MTD" ? " mtd" : t === "TD" ? "" : " na") + '">' + esc(t) +
      '</span></div><div><h3><button type="button" data-kopen>' + esc(ktitle(x)) + '</button></h3></div><div data-kbody><div class="msg">Loading…</div></div></article>';
  }
  // the summary tiles above OPS KPI (08-Dec-2026, user): from the RXL rows of the picked scope / month
  function kstat() {
    var el = document.getElementById("kstat"); if (!el) return;
    vrows(cardOf("rxl")).then(function (rows) {
      rows = inScope(rows);
      // 14-Dec-2026 (user): OLD = opened at least one year before the TD date, NEW = opened within the last year
      var td0 = cardOf("rxl").__date || "", y1 = td0 ? (Number(td0.slice(0, 4)) - 1) + td0.slice(4, 10) : "", old = 0, nw = 0, nod = 0;
      var s = {}, n2 = 0, off = 0, pm = { a: 0, n: 0, ms: 0, ys: 0 };
      rows.forEach(function (r) {
        if (r.f.MTD_ACTUAL > 0) { n2++; if (r.open && r.open <= y1) old++; else if (r.open) nw++; else nod++; } if (!(r.f.TD_ACTUAL > 0)) off++; for (var k in r.f) s[k] = (s[k] || 0) + r.f[k];
        if (r.f.AREA_SQFT > 0) { pm.a += r.f.AREA_SQFT; pm.n++; pm.ms += r.f.MTD_ACTUAL || 0; pm.ys += r.f.YTD_ACTUAL || 0; }
      });
      var dt = cardOf("rxl").__date || "";
      // 08-Dec-2026 security: the third cell goes to innerHTML - escape the server's date
      // 10-Dec-2026 (user): last financial year (full) and this financial year to date, after TOTAL STORES
      var rc = cardOf("rxl"), fy0 = rc.__fy ? Number(rc.__fy.slice(0, 4)) : null;
      function fyl(y) { return y === null ? "FY" : "FY " + y + "-" + String(y + 1).slice(2); }
      var hd = el.querySelectorAll(".tile .k");
      if (hd.length >= 4) { hd[1].textContent = fyl(fy0 === null ? null : fy0 - 1) + " SALE"; hd[2].textContent = fyl(fy0 === null ? null : fy0 - 1) + " SALE (YTD)"; hd[3].textContent = fyl(fy0) + " SALE (YTD)"; }
      var lyS = String(rc.__lyTo || ""), lyTo = lyS.length >= 10 ? Number(lyS.slice(8, 10)) + "-" + ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][Number(lyS.slice(5, 7)) - 1] + "-" + lyS.slice(0, 4) : "";
      var gy = gr(s.YTD_ACTUAL, s.LFYTD_ACTUAL);
      var ytdMon = null;   // months from the FY start (1-Apr) to the TD date, the TD month counted as days / days in month
      if (dt.length >= 10 && fy0 !== null) {
        var dy = Number(dt.slice(0, 4)), dm = Number(dt.slice(5, 7)), dd = Number(dt.slice(8, 10)), dim = new Date(Date.UTC(dy, dm, 0)).getUTCDate();
        ytdMon = (dy * 12 + dm) - (fy0 * 12 + 4) + dd / dim;
        if (!(ytdMon > 0)) ytdMon = null;
      }
      // 14-Dec-2026 (user): last FY's sale to the same date after last FY's full year; the sq ft line under TOTAL STORES;
      // 15-Dec-2026 (user, point 9): PSF = the period's figure - MTD (YTD) sale / store sq ft, stores with a known area; not per day
      var v = [[n2, "n", "<b>OLD " + kfmt(old, "n") + "</b> · <b>NEW " + kfmt(nw, "n") + "</b>" + (nod ? " · " + nod + " no opening date" : "") + "<br>" +
                 off + " with no sale on TD" + (dt ? " (" + esc(dt) + ")" : "") + " · " + kfmt(pm.a, "n") + " sq ft (" + pm.n + " stores)"],
               [s.LFY_ACTUAL, "m", "1-Apr-" + (fy0 === null ? "" : fy0 - 1) + " to 31-Mar-" + (fy0 === null ? "" : fy0) + ", full year"],
               [s.LFYTD_ACTUAL, "m", "1-Apr-" + (fy0 === null ? "" : fy0 - 1) + " to " + esc(lyTo) + ", same dates last FY"],
               [s.YTD_ACTUAL, "m", "1-Apr to " + esc(dt) + (gy === null ? "" : ' · <b class="' + ktone(gy, "g") + '">' + kfmt(gy, "g") + "</b> vs LY same dates")],
               [dv(pm.ms, pm.a), "n", "MTD sale / sq ft (1st of the month to " + esc(dt) + ")"],
               // 22-Dec-2026 (user: "this card display MTD data not YTD and MTD in the sense MTD avg"): YTD PSF = a month's average, comparable
               // with MTD PSF: YTD sale / sq ft / months from 1-Apr (whole months + the TD month's days / its days in month, e.g. 8 + 21/31)
               [ytdMon ? dv(pm.ys, pm.a * ytdMon) : null, "n", "avg per month: YTD sale / sq ft / " + (ytdMon ? (Math.round(ytdMon * 100) / 100) : "–") + " months (1-Apr to " + esc(dt) + ")"],
               [s.MTD_GM, "m", "GM " + kfmt(dv(s.MTD_GM, s.MTD_ACTUAL), "p") + " of MTD sale " + kfmt(s.MTD_ACTUAL, "m")]];
      Array.prototype.forEach.call(el.children, function (t, i) {
        t.querySelector(".v").innerHTML = v[i][0] === null || v[i][0] === undefined ? '<span class="dash">–</span>' : kfmt(v[i][1] === "n" && v[i][0] % 1 ? Math.round(v[i][0] * 100) / 100 : v[i][0], v[i][1]);
        t.querySelector(".s").innerHTML = v[i][2];
      });
    }).catch(function (e) { Array.prototype.forEach.call(el.querySelectorAll(".v"), function (x) { x.innerHTML = '<span class="dash">–</span>'; }); el.title = e.message; });
  }
  function renderKpi() {
    var box = document.getElementById("kpi");
    if (!box) return;
    box.hidden = !!(st.sec && st.sec !== "OPS KPI");
    if (box.hidden) return;
    var vis = XL.filter(kvisible), vno = {};
    vis.forEach(function (x) { vno[x[0]] = 1; });
    var tiles = [{ k: "", label: "ALL KPI", n: XL.length }].concat(KRAS.map(function (k) { return { k: k, label: k, n: XL.filter(function (x) { return x[1] === k; }).length }; }));
    var filtered = !!(kst.kra || st.q || st.g);
    box.innerHTML = '<div class="tiles kstat" id="kstat" aria-label="Store summary">' + ["TOTAL STORES", "LAST FY SALE", "LAST FY SALE (YTD)", "THIS FY SALE", "MTD PSF", "YTD AVG PSF / MONTH", "MTD GM"].map(function (k) {
        return '<div class="tile"><span class="k">' + k + '</span><span class="v">…</span><span class="s">&nbsp;</span></div>'; }).join("") + "</div>" +
      '<div class="sec-h"><h2>OPS KPI · 1 PAGE</h2><span>' + vis.length + " of " + XL.length + " KPI · scope " + esc(scopeName()) + (st.month ? " · <b>" + esc(dayLab(st.month)) + "</b> (TD = that day, MTD = the 1st of its month to that day; only sale cards keep day-wise history)" : "") + "</span></div>" +
      '<div class="kbar"><div class="seg" id="kkra" role="group" aria-label="Sub department">' + tiles.map(function (t) {
        return '<button type="button" data-kra="' + esc(t.k) + '" aria-pressed="' + (kst.kra === t.k) + '">' + esc(t.label) + ' · <b class="cu" data-cu="kra:' + esc(t.k) + '" data-to="' + t.n + '">' + t.n + "</b></button>";
      }).join("") + '</div><div class="seg" id="kview" role="group" aria-label="View">' +
        '<button type="button" data-view="pair" aria-pressed="' + (kst.view === "pair") + '">Paired TD + MTD</button>' +
        '<button type="button" data-view="kra" aria-pressed="' + (kst.view === "kra") + '">Grouped by KRA</button></div>' +
        (filtered ? '<button type="button" class="btn sm" data-kreset>Reset filters</button>' : "") + "</div>" +
      (vis.length ? KRAS.filter(function (k) { return vis.some(function (x) { return x[1] === k; }); }).map(function (k) {
        var items = vis.filter(function (x) { return x[1] === k; }), used = {}, h = "";
        items.forEach(function (x) {
          if (used[x[0]]) return;
          var p = kst.view === "pair" && PARTNER[x[0]], px = p && vno[p] && xOf(p);
          if (px && px[1] === k) {
            var a = /^TD/.test(x[4]) ? x : px, b = a === x ? px : x;
            used[a[0]] = used[b[0]] = 1;
            h += '<div class="kpair" role="group" aria-label="' + esc(ktitle(a)) + ', TD and MTD">' + kcardHtml(a) + kcardHtml(b) + "</div>";
          } else { used[x[0]] = 1; h += kcardHtml(x); }
        });
        return '<h3 class="kra">' + esc(k) + " <span>" + items.length + ' KPI</span></h3><div class="cards">' + h + "</div>";
      }).join("") : '<div class="msg kempty">No KPI matches the filters. <button type="button" class="btn sm" data-kreset>Reset filters</button></div>');
    countUp(box.querySelectorAll(".cu"));
    kstat();
    if (!window.IntersectionObserver) vis.forEach(function (x) { kfill(x); });   // else watch() fills them when they come near
    if (IO) watch();   // a section / type pick redraws only this block
  }
  // summary numbers count up once, on first show; the final value is in the markup already, so nothing is ever hidden
  var CU_DONE = {};
  function countUp(els) {
    var rm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (rm || !window.requestAnimationFrame) return;
    Array.prototype.forEach.call(els, function (el) {
      var to = Number(el.getAttribute("data-to")), id = el.getAttribute("data-cu");
      if (!(to > 0) || CU_DONE[id]) return;
      CU_DONE[id] = 1;
      var t0 = null;
      function step(ts) {
        if (t0 === null) t0 = ts;
        var p = Math.min(1, (ts - t0) / 650), e = 1 - Math.pow(1 - p, 3);
        el.textContent = p < 1 ? Math.round(to * e).toLocaleString("en-IN") : to.toLocaleString("en-IN");
        if (p < 1) requestAnimationFrame(step);
      }
      requestAnimationFrame(step);
    });
  }
  var KRES = {}, KLV = {};
  function kres(x) {
    var key = x[0] + "|" + st.scope + "|" + st.month + "|" + (KLV[x[0]] || "");
    var p = KRES[key] || (KRES[key] = kpiEval(x, KLV[x[0]]));
    p.catch(function () { if (KRES[key] === p) delete KRES[key]; });
    return p;
  }
  // 10-Dec-2026 (user): sort for the card grids - the Sort control (all cards) or a click on a column heading (that card)
  var KSORT = {};
  function sortSpec(no) {
    if (KSORT[no]) return KSORT[no];
    return st.sort === "desc" ? { c: 0, d: -1 } : st.sort === "asc" ? { c: 0, d: 1 } : st.sort === "az" ? { c: -1, d: 1 } : st.sort === "za" ? { c: -1, d: -1 } : null;
  }
  function sortRows(rows, sp, names) {
    if (!sp) return rows;
    var ix = rows.map(function (r, i) { return i; });
    ix.sort(function (a, b) {
      if (sp.c < 0) return sp.d * String(names ? names[a] : rows[a][0]).localeCompare(String(names ? names[b] : rows[b][0]), "en", { numeric: true });
      var x = n(rows[a][1][sp.c]), y = n(rows[b][1][sp.c]);
      if (x === null && y === null) return 0; if (x === null) return 1; if (y === null) return -1;   // blanks last
      return sp.d * (x - y);
    });
    return ix;
  }
  function sortHead(sp, c) { return ' data-ks="' + c + '" aria-sort="' + (sp && sp.c === c ? (sp.d > 0 ? "ascending" : "descending") : "none") + '" title="Sort"'; }
  // a KPI's figures: tiles, growth / ach bar, breakdown tabs + table (the card and the dialog share it)
  function kbody(r, full, no) {
    var h = "";
    if (r.tiles) h += '<div class="mets' + (full ? " big" : "") + (r.small ? " small" : "") + '">' + r.tiles.map(function (t) {
      return '<div class="m"><div class="l" title="' + esc(t[0]) + '">' + esc(t[0]) + '</div><div class="x ' + ktone(t[1], t[2]) + '">' + kfmt(t[1], t[2]) + "</div></div>";
    }).join("") + "</div>";
    if (!r.pending && (r.growth !== undefined || r.ach !== undefined)) {
      h += '<div class="kfoot">' + (r.growth !== undefined ? '<span>Growth <b class="' + ktone(r.growth, "g") + '">' + kfmt(r.growth, "g") + "</b></span>" : "<span></span>") +
        (r.ach !== undefined ? "<span>Ach % <b>" + kfmt(r.ach, "p") + "</b></span>" : "") + "</div>";
      if (n(r.ach) !== null) { var pc = Math.max(0, Math.min(100, r.ach * 100)); h += '<div class="bar" role="img" aria-label="Achievement ' + kfmt(r.ach, "p") + '"><i style="width:' + pc.toFixed(1) + '%"></i></div>'; }
    }
    if (r.levels && r.levels.length > 1) {
      h += '<div class="seg lvt" role="group" aria-label="Breakdown">' + r.levels.map(function (l) {
        return '<button type="button" data-kl="' + esc(l) + '" aria-pressed="' + (l === r.lvl) + '" title="' + esc(l) + ' wise">' + esc(l) + "</button>";
      }).join("") + "</div>";
    }
    if (r.rows && !r.rows.length && !r.pending) h += '<div class="msg">No ' + esc((r.lvl || "").toLowerCase()) + " rows for this scope.</div>";
    if (r.rows && r.rows.length) {
      var sp = sortSpec(no);
      h += '<div class="mets lst' + (full ? " full" : "") + '"><table><thead><tr><th class="t"' + sortHead(sp, -1) + ">" + esc(r.lvl) + "</th>" + r.head.map(function (c, i) { return "<th" + sortHead(sp, i) + ">" + esc(c) + "</th>"; }).join("") + "</tr></thead><tbody>" +
        (function () {
          var nm = r.lvl === "ZONE" || r.lvl === "CLUSTER" || r.lvl === "STORE" ? dlabels(r.lvl, r.rows.map(function (row) { return row[0]; })) : null;
          var order = sortRows(r.rows, sp, nm);
          return (order === r.rows ? r.rows.map(function (row, j) { return j; }) : order).map(function (j) { var row = r.rows[j];
            return '<tr><td class="t"' + (nm && nm[j] !== row[0] ? ' title="' + esc(row[0]) + '"' : "") + ">" + esc(nm ? nm[j] : row[0]) + "</td>" +
              row[1].map(function (v, i) { return '<td class="' + ktone(v, r.kinds[i]) + '">' + kfmt(v, r.kinds[i]) + "</td>"; }).join("") + "</tr>";
          }).join("");
        })() +
        "</tbody></table></div>";
    }
    if (full && r.extra && r.extra.rows && r.extra.rows.length) {
      var ex = r.extra, enm = ex.lvl === "ZONE" || ex.lvl === "CLUSTER" || ex.lvl === "STORE" ? dlabels(ex.lvl, ex.rows.map(function (row) { return row[0]; })) : null;
      h += '<h4 class="kx">' + esc(ex.title) + '</h4><div class="mets lst full"><table><thead><tr><th class="t">' + esc(ex.lvl) + "</th>" +
        ex.head.map(function (c) { return "<th>" + esc(c) + "</th>"; }).join("") + "</tr></thead><tbody>" +
        ex.rows.map(function (row, j) {
          return '<tr><td class="t">' + esc(enm ? enm[j] : row[0]) + "</td>" + row[1].map(function (v, i) { return '<td class="' + ktone(v, ex.kinds[i]) + '">' + kfmt(v, ex.kinds[i]) + "</td>"; }).join("") + "</tr>";
        }).join("") + "</tbody></table></div>";
    }
    if (r.pending) h += '<div class="msg pend"' + (full ? "" : ' title="' + esc(r.pending) + '"') + ">Source pending" + (full ? ": " + esc(r.pending) : "") + "</div>";
    return h;
  }
  function kfill(x) {
    kres(x).then(function (r) {
      var el = document.querySelector('.kpi[data-no="' + x[0] + '"] [data-kbody]');
      if (!el) return;
      var h = kbody(r, false, x[0]);
      if (r.page) h += '<div class="kfoot"><span></span><a class="open" href="' + esc(r.page) + '" target="_top">Open report ›</a></div>';
      el.innerHTML = h;
    }).catch(function (e) {
      var el = document.querySelector('.kpi[data-no="' + x[0] + '"] [data-kbody]');
      if (el) el.innerHTML = '<div class="msg err">' + esc(e.message) + "</div>";
    });
  }
  // ── the KPI dialog: what the KPI is, all its figures, the full breakdown, the source note, a jump to its TD / MTD pair
  var KD = { no: null };
  function openKdlg(no) {
    var x = xOf(no); if (!x) return;
    KD.no = x[0];
    var dl = document.getElementById("kdlg"), p = PARTNER[x[0]], px = p && xOf(p);
    document.getElementById("kdlg-eb").textContent = x[1] + " · " + x[4] + " · " + scopeName();
    document.getElementById("kdlg-title").textContent = ktitle(x);
    var meta = [["Sub dept", x[1]], ["KRA", x[2]], ["Measurement", x[3]], ["Period", x[4]], ["Compared with", x[6]],
                ["Breakdowns", x[8].map(function (t) { return t === "T2" ? "TOTAL" : t; }).join(", ")], ["Excel rows", x[9].join(", ")]];
    document.getElementById("kdlg-meta").innerHTML = meta.map(function (m) { return "<div><dt>" + esc(m[0]) + "</dt><dd>" + esc(m[1]) + "</dd></div>"; }).join("");
    var j = document.getElementById("kdlg-pair");
    j.hidden = !px; if (px) j.textContent = "Go to " + perTag(px) + " card ›";
    if (!dl.open) { if (dl.showModal) dl.showModal(); else dl.setAttribute("open", ""); }
    kdlgFill(x);
  }
  function kdlgFill(x) {
    var box = document.getElementById("kdlg-body"), note = document.getElementById("kdlg-note"), lnk = document.getElementById("kdlg-open");
    box.innerHTML = '<div class="msg">Loading…</div>'; note.textContent = ""; lnk.hidden = true;
    kres(x).then(function (r) {
      if (KD.no !== x[0]) return;
      box.innerHTML = kbody(r, true, x[0]);
      note.textContent = r.note || "";
      if (r.page) { lnk.hidden = false; lnk.href = r.page; }
    }).catch(function (e) { if (KD.no === x[0]) box.innerHTML = '<div class="msg err">' + esc(e.message) + "</div>"; });
  }
  (function () {
    var dl = document.getElementById("kdlg");
    if (!dl) return;
    dl.addEventListener("click", function (e) {
      if (e.target === dl || e.target.closest("[data-close]")) { dl.close(); return; }
      var x = xOf(KD.no), kl = e.target.closest("button[data-kl]");
      if (kl && x) { KLV[x[0]] = kl.getAttribute("data-kl"); kdlgFill(x); kfill(x); return; }
      if (e.target.closest("#kdlg-pair") && x && PARTNER[x[0]]) {
        var p = PARTNER[x[0]], card = document.querySelector('.kpi[data-no="' + p + '"]');
        if (!card) { openKdlg(p); return; }   // filtered off the page: show it here
        dl.close();
        if (card.scrollIntoView) card.scrollIntoView({ behavior: "smooth", block: "center" });
        card.classList.remove("flash"); void card.offsetWidth; card.classList.add("flash");
        if (card.focus) card.focus({ preventScroll: true });
      }
    });
  })();
  function kreset() {
    kst.kra = ""; st.q = ""; st.g = "";
    var q = document.getElementById("q"); if (q) q.value = "";
    Array.prototype.forEach.call(document.querySelectorAll("#gf button"), function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-g") === "")); });
    render();
  }
  document.addEventListener("click", function (e) {
    if (!e.target.closest) return;
    if (e.target.closest("[data-kreset]")) { kreset(); return; }
    var th = e.target.closest(".mets.lst th[data-ks]"), host = th && (th.closest(".kpi[data-no]") || th.closest("#kdlg"));
    if (th && host) {
      var sno = host.id === "kdlg" ? KD.no : host.getAttribute("data-no"), sx = xOf(sno), c0 = Number(th.getAttribute("data-ks")), cur = sortSpec(sno);
      KSORT[sno] = cur && cur.c === c0 ? { c: c0, d: -cur.d } : { c: c0, d: c0 < 0 ? 1 : -1 };
      if (sx) { kfill(sx); if (host.id === "kdlg") kdlgFill(sx); }
      return;
    }
    var v = e.target.closest("#kview button[data-view]");
    if (v) { kst.view = v.getAttribute("data-view"); renderKpi(); return; }
    var kl = e.target.closest(".kpi button[data-kl]");
    if (kl) {
      var no = kl.closest(".kpi").getAttribute("data-no"), xx = xOf(no);
      KLV[no] = kl.getAttribute("data-kl"); if (xx) kfill(xx); return;
    }
    var a = e.target.closest("#kkra button[data-kra]");
    if (a) { kst.kra = a.getAttribute("data-kra"); renderKpi(); return; }
    // anywhere else on a KPI card (not its link, its tabs or its table) opens the dialog
    var card = e.target.closest(".kpi[data-no]");
    if (card && !e.target.closest("a, .seg, .mets.lst")) openKdlg(card.getAttribute("data-no"));
  });
  document.addEventListener("keydown", function (e) {
    if ((e.key === "Enter" || e.key === " ") && e.target.matches && e.target.matches(".kpi[data-no]")) { e.preventDefault(); openKdlg(e.target.getAttribute("data-no")); }
  });

  // ── loading: a card's sheet when it first comes near the screen (lazy), the bundle first of all
  function ensure(c) {
    if (c.__g || c.__err || c.__loading) return;
    c.__loading = 1;
    load(c, baseLevel(c)).then(function (m) {
      c.__loading = 0; c.__g = groups(c, m); c.__m = m;
      if (!c.__g.length) c.__err = "No figures in this report yet.";
      if (visible(c)) drawCard(c);
    }, function (e) { c.__loading = 0; c.__err = e.message; if (visible(c)) drawCard(c); });
  }
  var IO = null;
  function watch() {
    if (IO) IO.disconnect();
    function go(el) {
      var id = el.getAttribute("data-id"), no = el.getAttribute("data-no");
      if (id) { var c = CARDS.filter(function (x) { return x.id === id; })[0]; if (c) ensure(c); }
      else if (no && !el.__filled) { el.__filled = 1; var x = XL.filter(function (r) { return String(r[0]) === no; })[0]; if (x) kfill(x); }
    }
    var els = document.querySelectorAll(".kcard[data-id], .kpi[data-no]");
    if (!window.IntersectionObserver) { Array.prototype.forEach.call(els, go); return; }
    IO = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { go(e.target); IO.unobserve(e.target); } });
    }, { rootMargin: "600px 0px" });
    Array.prototype.forEach.call(els, function (el) { IO.observe(el); });
  }
  function start() {
    setTimeout(stateScopes, 0);
    // the scope list from the bundle's store rows (zones, and their territories T1 / T2 ...)
    bundle().then(function (b) {
      var zs = [];
      ["rxl", "mrst"].forEach(function (k) { ((b[k] || {}).stores || []).forEach(function (s) { zs.push(s.ZONE || s.ZONE_CODE); }); });
      zs.forEach(function (z) { z = norm(z); if (!z || z.charAt(0) === "(") return; ZS[z] = 1; if (terr(z)) TS[terr(z)] = 1; });
      scopes(null, null, false, true);
    }, function () {});
  }
  var ZS = {}, TS = {};
  // states for the scope picker (08-Dec-2026: state-wise dashboard), from the store map once it is loaded
  var SB = {};
  function stateScopes() {
    storeMap().then(function (at) {
      Object.keys(at).forEach(function (k) { var s = up(at[k].state); if (s) SB[s] = 1; });
      scopes(null, null, false, true);
    });
  }
  function scopes(c, m, terr, fill) {
    if (fill) { c = { noscope: false }; m = { rows: [], tc: 0, zc: 0 }; }
    if (c.noscope || !m) return;
    var col = terr ? m.tc : m.zc, add = !!fill;
    if (col < 0) return;
    m.rows.forEach(function (r) {
      if (isTot(m, r)) return;
      var v = norm(r[col]); if (!v || /^\(NO/.test(v) || TOTALS.indexOf(v.toUpperCase()) >= 0) return;
      var bag = terr ? TS : ZS; if (!bag[v]) { bag[v] = 1; add = true; }
    });
    if (!add) return;
    var sel = document.getElementById("scope"); if (!sel) return;
    var cur = sel.value;
    function opts(bag, p, lab) {
      var ks = Object.keys(bag).sort(function (a, b) { return a.localeCompare(b, "en", { numeric: true }); });
      var one = lab === "TERRITORIES" ? "TERRITORY" : lab === "STATES" ? "STATE" : "ZONE";
      var nm = one === "ZONE" ? dlabels("ZONE", ks) : one === "STATE" ? ks : ks.map(function (k) { return one + " " + k; });
      return ks.length ? '<optgroup label="' + lab + '">' + ks.map(function (k, i) { return '<option value="' + p + esc(k) + '">' + esc(nm[i]) + "</option>"; }).join("") + "</optgroup>" : "";
    }
    sel.innerHTML = '<option value="">TOTAL (all my stores)</option>' + opts(TS, "T:", "TERRITORIES") + opts(ZS, "Z:", "ZONES") + opts(SB, "S:", "STATES");
    sel.value = cur;
  }

  // ── the dialog: the report's rows at a level, one group's columns, a button to the full report
  var D = { c: null, lvl: "", g: 0, sort: null };
  var ZMRE = /^(ZONAL ?HEAD|ZM ?NAME|ZM_?NM|ZM|ZONAL ?MANAGER|ZH)$/, CMRE = /^(CM_?NM|CM ?NAME|CM|CLUSTER ?MANAGER)$/;   // sort: {k: column index, d: 1 asc / -1 desc} (15-Dec-2026, point 7)
  function openDlg(c) {
    if (!c.__g) return;
    D.c = c; D.sort = null;
    var lv0 = levelsOf(c), lv = lv0.filter(function (l) { return !lvHidden(l); }), sk = st.scope[0];
    if (!lv.length) lv = lv0;
    var want = sk === "T" ? "ZONE" : sk === "Z" ? (lv.indexOf("CLUSTER") >= 0 ? "CLUSTER" : "STORE") : sk === "C" || sk === "P" ? "STORE" : baseLevel(c);
    if (lv.indexOf(want) < 0) want = lv[0];
    D.lvl = st.__dl || (lv.indexOf(want) >= 0 ? want : baseLevel(c));
    var gs = (c.__shown && c.__shown.length ? c.__shown : c.__g).filter(function (g) { return !g.list; });
    if (!gs.length) gs = c.__g;
    var pk = (c.__shown || []).filter(function (g) { return g.key === SEL[c.id]; })[0];
    if (pk && pk.list && levelsOf(c).indexOf(pk.list.level) >= 0) { st.__dl = pk.list.level; } else st.__dl = "";
    D.gs = gs; D.g = Math.max(0, gs.map(function (g) { return g.key; }).indexOf(SEL[c.id]));
    document.getElementById("dlg-eb").textContent = c.sec + " · " + (st.scope ? st.scope.slice(2) : c.noscope ? "ALL DEPTS" : "TOTAL");
    document.getElementById("dlg-title").textContent = c.title;
    document.getElementById("dlg-sub").textContent = "";
    meta(c).then(function (j) { var r = j && j.report || {}; document.getElementById("dlg-sub").textContent = r.td ? "Report date " + r.td : ""; });
    document.getElementById("dlg-lv").innerHTML = lv.map(function (l) {
      return '<button type="button" data-l="' + l + '" aria-pressed="' + (l === D.lvl) + '">' + (l === "ACTIVE" || l === "COMPLETED" ? l + " PROJECTS" : l + " WISE") + "</button>";
    }).join("");
    document.getElementById("dlg-chips").innerHTML = gs.map(function (g, k) {
      return '<button type="button" class="chip" data-k="' + k + '" aria-pressed="' + (k === D.g) + '" title="' + esc(g.label) + '">' + esc(g.label) + "</button>";
    }).join("");
    var dlg = document.getElementById("dlg");
    if (!dlg.open) { if (dlg.showModal) dlg.showModal(); else dlg.setAttribute("open", ""); }
    grid();
  }
  function grid() {
    var c = D.c, box = document.getElementById("dlg-grid"), stat = document.getElementById("dlg-stat"), lnk = document.getElementById("dlg-open");
    box.innerHTML = '<div class="msg">Loading…</div>'; stat.textContent = "";
    var key = D.c.id + D.lvl + D.g;
    D.key = key;
    Promise.all([c.virtual && st.scope ? vrows(c).then(function (rows) { return vmodel(c, inScope(rows), D.lvl); }) : load(c, D.lvl),
                 storeMap().catch(function () { return {}; })]).then(function (z) {
      var m = z[0], SM = z[1] || {};
      if (D.key !== key) return;
      var s = src(c, D.lvl), gsel = D.gs[D.g], g = groups(c, m).filter(function (x) { return x.key === gsel.key; })[0];
      if (!g) { box.innerHTML = '<div class="msg">' + esc(gsel.label) + " is not on the " + esc(D.lvl.toLowerCase()) + " wise sheet. Pick another level or group.</div>"; return; }
      var mets = gsel.mets.length && gsel.all ? g.mets.filter(function (x) { return gsel.mets.some(function (y) { return y.label === x.label; }); }) : g.mets;
      var rows = rowsOf(m, g.split !== undefined ? g : null), f = null;
      if (st.scope && !c.noscope) {   // the picked territory / zone / cluster / store: its rows (TOTAL kept); 17-Dec-2026: cluster and store,
        // a row placed by its own zone / cluster column, else by its store code on the store master
        var v = st.scope.slice(2), K = st.scope[0], scc = -1;
        m.lab.forEach(function (k) { if (scc < 0 && SCD0.test(up(norm(m.cols[k].name)))) scc = k; });
        if (m.tc >= 0 || m.zc >= 0 || m.cc >= 0 || scc >= 0) {
          rows = rows.filter(function (r) {
            if (isTot(m, r)) return true;
            var code = scc >= 0 ? up(norm(r[scc])) : "", a = code ? HFAT[code] || {} : {};
            var z = m.zc >= 0 ? norm(r[m.zc]) : norm(a.zone), cl = m.cc >= 0 ? norm(r[m.cc]) : norm(a.cluster);
            if (K === "T") return m.tc >= 0 ? norm(r[m.tc]) === v : z.indexOf(v + "-") === 0;
            if (K === "Z") return z === v;
            if (K === "C") return cl === v;
            if (K === "P") return code === up(v);
            return K === "S" ? up(a.state) === up(v) : true;
          });
          var fc = K === "T" ? m.tc : K === "Z" ? m.zc : K === "C" ? m.cc : K === "P" ? scc : -1;
          if (fc >= 0) { f = {}; f[fc] = [v]; }
        }
      }
      var tot = rows.filter(function (r) { return isTot(m, r); }), body = rows.filter(function (r) { return !isTot(m, r); });
      if (!tot.length && m.sub && !st.scope && !g.split) tot = [m.sub];
      var lab = m.lab.filter(function (k) { return k !== g.split; });
      var SCD = /^(ST ?[-_]? ?CD|ST ?CODE|STORE ?CODE|STORE ?CD|STOREID|STORE ID|EMP WORK LOC-CD)$/, SNM = /^(ST ?[-_]? ?NM|ST ?[-_]? ?NAME|STORE ?NAME|STORE|LOC NAME|LOCATION)$/;
      var scd = lab.filter(function (k) { return SCD.test(up(norm(m.cols[k].name))); })[0], snm = scd === undefined ? undefined : lab.filter(function (k) { return k !== scd && SNM.test(up(norm(m.cols[k].name))); })[0];
      if (scd !== undefined && snm !== undefined) lab = lab.filter(function (k) { return k !== snm; });
      // 15-Dec-2026 (user, point 5): the zone tab shows each zone's zonal head, the cluster tab its CM, the store tab the store's CM and
      // zonal head - added after the level column when the sheet has no such column (names: the store master, as the cards' lists)
      var cols = m.cols.slice(), xs = [];
      function hasCol(re) { return m.lab.some(function (k) { return re.test(up(norm(m.cols[k].name))); }); }
      function nm(L, v) { var x = norm(v), y = x ? NAMES[L][up(x)] : ""; return y || ""; }
      function stOf(r) { return scd === undefined ? {} : SM[up(norm(r[scd]))] || {}; }
      var kcol = D.lvl === "ZONE" ? m.zc : D.lvl === "CLUSTER" ? m.cc : D.lvl === "STORE" ? scd : undefined;
      if (D.lvl === "ZONE" && m.zc >= 0 && !hasCol(ZMRE)) xs.push(["ZONAL HEAD", function (r) { return nm("ZONE", r[m.zc]); }]);
      if (D.lvl === "CLUSTER" && m.cc >= 0 && !hasCol(CMRE)) xs.push(["CM", function (r) { return nm("CLUSTER", r[m.cc]); }]);
      if (D.lvl === "STORE" && scd !== undefined) {
        if (!hasCol(CMRE)) xs.push(["CM", function (r) { return nm("CLUSTER", m.cc >= 0 && norm(r[m.cc]) ? r[m.cc] : stOf(r).cluster); }]);
        if (!hasCol(ZMRE)) xs.push(["ZONAL HEAD", function (r) { return nm("ZONE", m.zc >= 0 && norm(r[m.zc]) ? r[m.zc] : stOf(r).zone); }]);
      }
      if (xs.length && kcol !== undefined && kcol >= 0) {
        var x0 = cols.length, at = lab.indexOf(kcol);
        xs.forEach(function (x) { cols.push({ name: x[0], fmt: "text" }); });
        Array.prototype.splice.apply(lab, [at < 0 ? lab.length : at + 1, 0].concat(xs.map(function (x, i) { return x0 + i; })));
        var ext = function (r) { return isTot(m, r) ? r.concat(xs.map(function () { return ""; })) : r.concat(xs.map(function (x) { return x[1](r); })); };
        tot = tot.map(ext); body = body.map(ext);
      }
      function lcell(r, k) { return k === scd && r[k] != null && r[k] !== "" ? sname(r[k], snm === undefined ? "" : r[snm]) : r[k]; }
      // 15-Dec-2026 (user, point 7): a heading click sorts the rows (TOTAL stays on top); numbers high first, text A-Z, third click = report order
      var sp = D.sort && (lab.indexOf(D.sort.k) >= 0 || mets.some(function (x) { return x.i === D.sort.k; })) ? D.sort : null;
      if (sp) {
        body = body.map(function (r, i) { return [r, i]; }).sort(function (a, b) {
          var x = a[0][sp.k], y = b[0][sp.k], nx = n(x), ny = n(y);
          if (nx === null && ny === null) { x = String(lcell(a[0], sp.k) == null ? "" : lcell(a[0], sp.k)); y = String(lcell(b[0], sp.k) == null ? "" : lcell(b[0], sp.k)); }
          else { x = nx; y = ny; }
          if (x === null || x === "") return (y === null || y === "") ? a[1] - b[1] : 1;
          if (y === null || y === "") return -1;
          var c0 = typeof x === "number" ? x - y : x.localeCompare(y, "en", { numeric: true });
          return c0 ? c0 * sp.d : a[1] - b[1];
        }).map(function (z) { return z[0]; });
      }
      function sh(k) { return ' data-sk="' + k + '" aria-sort="' + (sp && sp.k === k ? (sp.d > 0 ? "ascending" : "descending") : "none") + '" title="Sort"'; }
      var head = '<table><thead><tr>' + lab.map(function (k) { return '<th class="t" scope="col"' + sh(k) + ">" + esc(k === scd ? "STORE" : norm(cols[k].name)) + "</th>"; }).join("") +
        mets.map(function (x) { return '<th scope="col"' + sh(x.i) + '><span class="g">' + esc(g.label) + "</span>" + esc(x.label) + "</th>"; }).join("") + "</tr></thead><tbody>";
      function tr(r, t) {
        return "<tr" + (t ? ' class="tot"' : "") + ">" + lab.map(function (k, i) { var v = lcell(r, k); return '<td class="t">' + esc(v == null ? (t && i === 0 ? "TOTAL" : "") : v) + "</td>"; }).join("") +
          mets.map(function (x) { return '<td class="' + tone(r[x.i], x.pct, x.growth) + '">' + fmtv(r[x.i], x.pct, x.money) + "</td>"; }).join("") + "</tr>";
      }
      box.innerHTML = (body.length || tot.length) ? head + tot.map(function (r) { return tr(r, 1); }).join("") + body.map(function (r) { return tr(r); }).join("") + "</tbody></table>"
        : '<div class="msg">No rows at this level' + (st.scope ? " for " + esc(st.scope.slice(2)) : "") + ".</div>";
      stat.textContent = body.length + " row" + (body.length === 1 ? "" : "s") + (m.total > m.rows.length ? " shown of " + m.total.toLocaleString("en-IN") + " — the full report has all" : "") +
        (st.scope && !c.noscope ? " · " + st.scope.slice(2) : "");
      var u = c.virtual ? (c.page || "/reports?tree=dept:RETAIL_OPS") : c.plink ? c.page + (c.plink[D.lvl] ? "?sheet=" + c.plink[D.lvl] : "") : c.page + "?sheet=" + encodeURIComponent(s.sheet) + (s.lvl ? "&lvl=" + s.lvl : "") + (f ? "&f=" + encodeURIComponent(JSON.stringify(f)) : "") + dq(c);
      lnk.href = u;
    }).catch(function (e) { if (D.key === key) box.innerHTML = '<div class="msg err">' + esc(e.message) + "</div>"; });
  }

  // ── events
  document.getElementById("q").addEventListener("input", function (e) { st.q = e.target.value.trim().toLowerCase(); render(); });
  themeBtn();
  document.getElementById("theme").addEventListener("click", function () {
    var t = isDark() ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", t);
    try { localStorage.setItem("rodash-theme", t); } catch (e) { /* no storage */ }
    themeBtn();
  });
  // 17-Dec-2026 (user): Territory / Zone / Cluster / Store filters instead of the Scope and Sort lists. Each list holds what the one above
  // allows (from the store master, active stores); the deepest pick is the scope every card follows.
  var HF = { T: "", Z: "", C: "", P: "" }, HFAT = {};
  function scopeZone() {   // the zone of the picked zone / cluster / store ("" for TOTAL or a territory)
    var k = st.scope[0], v = st.scope.slice(2);
    if (k === "Z") return v;
    if (k === "C") { for (var c in HFAT) if (HFAT[c].cluster === v) return HFAT[c].zone || ""; return ""; }
    return k === "P" ? ((HFAT[up(v)] || {}).zone || "") : "";
  }
  // 17-Dec-2026: the lists, cascade and auto-fill are the shared component /theme/hier-filter.js (the same on every Retail Operations
  // report); this page keeps HFAT (its store map) for its own figures and follows the pick. The pick is remembered for the browser
  // tab and kept in the address (?h=), so a report opened from here opens on the same Territory / Zone / Cluster / Store.
  function hfApply(sc) {
    var p = window.HierFilter ? HierFilter.picks() : HF;
    HF.T = p.T; HF.Z = p.Z; HF.C = p.C; HF.P = p.P;
    if (sc === st.scope) return;
    st.scope = sc || ""; KLV = {}; render();
  }
  (function () {
    Promise.all([storeMap(), bundle()]).then(function (r) { HFAT = r[0] || {}; }).catch(function () {});
    if (!window.HierFilter) return;
    HierFilter.mount(null, { ids: { T: "fT", Z: "fZ", C: "fC", P: "fP" }, onChange: hfApply }).then(hfApply);
  })();
  (function () {   // 10-Dec-2026: Sort control - every card grid (a heading click on a card overrides it for that card)
    var ss = document.getElementById("ksort"); if (!ss) return;
    ss.addEventListener("change", function () { st.sort = ss.value; KSORT = {}; XL.forEach(function (x) { if (document.querySelector('.kpi[data-no="' + x[0] + '"]')) kfill(x); }); });
  })();
  (function () {   // 14-Dec-2026 (user): a date picker instead of the month list - by default yesterday (IST); the data follows the picked day
    var inp = document.getElementById("rdate"); if (!inp) return;
    var ist = function (k) { return new Date(Date.now() + 330 * 60000 - k * 86400000).toISOString().slice(0, 10); };
    var yday = ist(1), live = "";
    inp.min = "2025-04-01"; inp.max = ist(0); inp.value = yday;
    function apply(v) {
      var want = v === live ? "" : v;   // the latest sale day = the live data (every card); any other day: the sale cards for that day
      if (want === st.month) return;
      st.month = want;
      var c = cardOf("rxl"); c.__rows = null;
      Object.keys(CACHE).forEach(function (k) { if (k.indexOf("v:rxl") === 0) delete CACHE[k]; });
      render();
    }
    var hint = document.getElementById("rdate-hint"), picked = false;
    inp.addEventListener("change", function () { picked = true; if (hint) hint.textContent = ""; if (!inp.value) inp.value = yday; apply(inp.value); });
    bundle().then(function (b) {
      live = ((b.rxl || {}).date) || "";
      // 16-Dec-2026 (user: blank page in the morning): yesterday's sale reaches Snowflake later in the day; until then the page opens on the
      // latest day that has sale and says so (a date the user picks is kept as it is)
      if (!picked && live && /^\d{4}-\d{2}-\d{2}$/.test(live) && live < inp.value) {
        if (hint) hint.textContent = Number(yday.slice(8, 10)) + "-" + ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][Number(yday.slice(5, 7)) - 1] +
          " sale not loaded yet · showing the latest day";
        inp.value = live;
      }
      apply(inp.value);
    }).catch(function () {});
  })();
  document.getElementById("gf").addEventListener("click", function (e) {
    var b = e.target.closest("button[data-g]"); if (!b) return;
    st.g = b.getAttribute("data-g");
    Array.prototype.forEach.call(this.querySelectorAll("button"), function (x) { x.setAttribute("aria-pressed", String(x === b)); });
    render();
  });
  document.getElementById("tiles").addEventListener("click", function (e) {
    var t = e.target.closest("button[data-sec]"); if (!t) return;
    st.sec = t.getAttribute("data-sec"); render();
  });
  document.getElementById("main").addEventListener("click", function (e) {
    var card = e.target.closest(".kcard"); if (!card) return;
    var c = CARDS.filter(function (x) { return x.id === card.getAttribute("data-id"); })[0];
    var chip = e.target.closest(".chip"), step = e.target.closest("[data-step]");
    var panels = card.querySelector(".panels");
    if (chip && panels) {
      var k = Number(chip.getAttribute("data-k"));
      SEL[c.id] = c.__shown[k].key; chipOn(card, k);
      panels.scrollLeft = k * (panels.clientWidth + 10);
      return;
    }
    if (step && panels) { panels.scrollLeft += Number(step.getAttribute("data-step")) * (panels.clientWidth + 10); return; }
    if (e.target.closest("[data-open]") || e.target.closest(".panel")) openDlg(c);
  });
  var dlg = document.getElementById("dlg");
  dlg.addEventListener("click", function (e) {
    if (e.target === dlg || e.target.closest("[data-close]")) { dlg.close(); return; }
    var l = e.target.closest("#dlg-lv button[data-l]");
    if (l) { D.lvl = l.getAttribute("data-l"); Array.prototype.forEach.call(document.querySelectorAll("#dlg-lv button"), function (b) { b.setAttribute("aria-pressed", String(b === l)); }); grid(); return; }
    var sth = e.target.closest("#dlg-grid th[data-sk]");
    if (sth) {
      var k = Number(sth.getAttribute("data-sk")), num = !sth.classList.contains("t");
      D.sort = !D.sort || D.sort.k !== k ? { k: k, d: num ? -1 : 1 } : D.sort.d === (num ? -1 : 1) ? { k: k, d: -D.sort.d } : null;
      grid(); return;
    }
    var ch = e.target.closest("#dlg-chips .chip");
    if (ch) { D.g = Number(ch.getAttribute("data-k")); Array.prototype.forEach.call(document.querySelectorAll("#dlg-chips .chip"), function (b) { b.setAttribute("aria-pressed", String(b === ch)); }); grid(); }
  });

  render();
  start();
})();
