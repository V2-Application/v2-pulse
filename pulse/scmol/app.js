/* SCM > LOG-OPS > MASTER one-liner dashboards (29-Dec-2026, V64150). One script for every report of the folder; CFG below says what each
   shows. Rows come from the detailed report's own API, its KPI cards from the same /kpi with the same search and filters, so the
   dashboard and the detailed report agree. The filters and a click on a bar recount the cards, the charts and the list. */
(function () {
  var B = document.body, CODE = B.getAttribute("data-code"), API = B.getAttribute("data-api"), DETAIL = B.getAttribute("data-detail");
  var PAPER = /^scm-vehpaper-/.test(CODE), $ = function (id) { return document.getElementById(id); };

  // per report: tabs (sheet keys, in order; not set = all) and per sheet
  //   f = filter columns, c = charts, l = the list's columns, k = cards counted here (only where the report has no /kpi)
  // a column = its heading, or "BAND>HEADING"; chart: by (count per value) + sum / avg of a column | row + val (one bar per row) |
  // exp (expired / due in 30 days / valid per date column) | yes (YES per column); month = group a date by month
  var ON = "ONLINE PAPER DETAILS>";
  var EXPS = [["FITNESS", ON + "FITNESS REGN"], ["PUCC", ON + "PUCC"], ["ROAD TAX", ON + "ROAD TAX/TAX VALID UPTO"],
              ["INSURANCE", ON + "INSURANCE VALIDITY"], ["PERMIT", ON + "PERMIT VALID UPTO:"], ["NP AUTH", ON + "NP AUTH UPTO:"]];
  var ROUTE = { f: ["FROM", "TO"], c: [{ t: "Round trip expense by route", row: ["FROM", "TO"], val: "VEHICLE TOTAL EXPENSE", inr: 1 },
                                       { t: "Round trip distance by route (km)", row: ["FROM", "TO"], val: "ROUND TRIP DIST (KM)" }],
                l: ["SL NO.", "FROM", "TO", "ONE-WAY DIST (KM)", "ROUND TRIP DIST (KM)", "ROUND TRIP TOLL (₹)", "RT DIESEL COST (₹)", "INT DAY", "VEHICLE TOTAL EXPENSE"] };
  var FREIGHT = { f: ["ORIGIN", "HUB NAME", "P1 TRANSPORTER", "STATUS"],
                  c: [{ t: "Lanes by P1 transporter", by: "P1 TRANSPORTER" }, { t: "P1 rate per km by hub (₹)", by: "HUB NAME", avg: "P1 INR / KM", inr: 1 }, { t: "P1 vs current rate: status", by: "STATUS" }, { t: "Distance by hub (km, average)", by: "HUB NAME", avg: "DISTANCE (KM)" }],
                  l: ["S. NO.", "ORIGIN", "HUB CODE", "HUB NAME", "DISTANCE (KM)", "CURRENT RATE", "P1 RATE", "P1 TRANSPORTER", "P2 RATE", "P2 TRANSPORTER", "P1 VS CURRENT (INR)", "STATUS"] };
  var CFG = {
    "scm-vehicle-master": { s: { V2: { f: ["SIZE", "FUEL", "MODEL YEAR", "MODEL NO"],
      k: [["TOTAL VEHICLES"], ["MODELS", "distinct", "MODEL NO"], ["DIESEL", "eq", "FUEL", "DIESEL"], ["ELECTRIC", "eq", "FUEL", "ELECTRIC"], ["CNG", "eq", "FUEL", "CNG"]],
      c: [{ t: "Vehicles by size", by: "SIZE" }, { t: "Vehicles by fuel", by: "FUEL" }, { t: "Vehicles by model year", by: "MODEL YEAR", az: 1 }, { t: "Vehicles by model", by: "MODEL NO" }],
      l: ["S. NO", "VEHICLE NO", "SIZE", "FUEL", "MODEL NO", "MODEL YEAR", "TANK SIZE", "VEH AVG./ KM", "REGISTRATION START DATE", "END DATE"] } } },
    "scm-route-master": { s: { MXL: ROUTE, SXL: ROUTE } },
    "scm-store-hub-mapping": { s: { "STORE-TO-HUB-MAPPING": { f: ["NEAREST HUB NAME", "REMARKS"],
      c: [{ t: "Stores by nearest hub", by: "NEAREST HUB NAME" }, { t: "Average hub to store distance (km)", by: "NEAREST HUB NAME", avg: "DISTANCE HUB TO STORE (KM)" }] },
      "HUB-SUMMARY": { f: ["HUB NAME"], c: [{ t: "Stores mapped by hub", by: "HUB NAME", sum: "STORES MAPPED" }, { t: "Longest distance by hub (km)", by: "HUB NAME", sum: "MAX DISTANCE (KM)" }] } } },
    // the driver list leaves out AADHAR, mobile / home numbers, licence no. and date of birth: those stay in the detailed report
    "scm-driver-master": { s: { "DRIVER-MASTER": { f: ["DESIGNATION", "STATUS", "CATEGORY"],
      c: [{ t: "By status", by: "STATUS" }, { t: "By designation", by: "DESIGNATION" }, { t: "Driving licence category", by: "CATEGORY" }, { t: "Joined, by month", by: "DATE OF JOINING", month: 1 }],
      l: ["S NO.", "EMP-NAME", "EMP-ID", "DESIGNATION", "DATE OF JOINING", "CATEGORY", "STATUS"] },
      "DRIVER-MASTER-OCT-2026": { f: ["DESIGNATION", "STATUS"], c: [{ t: "By designation", by: "DESIGNATION" }, { t: "Joined, by month", by: "D.O.J", month: 1 }],
      l: ["S NO", "EMP CODE", "NAME", "DESIGNATION", "STATUS", "D.O.J", "VEHICLE NO"] } } },
    "scm-freight-rate-comparison": { ol: 1, s: { "32-FT-SXL": FREIGHT, "32-FT-MXL": FREIGHT } },
    "scm-tyre-master": { s: { MASTER: { f: ["STATUS", "TYRE TYPE", "TYRE BRAND", "VEH SIZE", "FUEL TYPE"],
      c: [{ t: "Tyres by status", by: "STATUS" }, { t: "Tyres by type", by: "TYRE TYPE" }, { t: "Tyres by brand", by: "TYRE BRAND" }, { t: "Tyres by vehicle size", by: "VEH SIZE" }],
      l: ["S.NO", "VEHICLE NO", "VEH SIZE", "TYRE NO.", "TYRE TYPE", "TYRE BRAND", "TYRE PROVIDE DATE", "ACT RUNNING", "STATUS", "REMARKS"] },
      "NEW-68-TYRE": { f: ["VEHICEL NO"], c: [{ t: "Tyres changed by vehicle", by: "VEHICEL NO" }, { t: "Tyres changed by month", by: "DATE", month: 1 }] },
      "50-MXL-STEPNY-TYRE-DATA": { f: ["TYRE TYPE"], c: [{ t: "By tyre type", by: "TYRE TYPE" }, { t: "By month", by: "DATE", month: 1 }], l: ["S. NO.", "VEHICLE NO", "TYRE NUMBER", "DATE", "KM", "OLD TYRE NUMBER", "NEW TYRE NUMBER", "TYRE TYPE", "REMARK"] },
      "NEW-38-TYRE": { f: ["VEHICEL NO"], c: [{ t: "Tyres changed by vehicle", by: "VEHICEL NO" }, { t: "Tyres changed by month", by: "DATE", month: 1 }] } } },
    "scm-rdc-hub-st-master": { s: { "RDC-HUB-ST-MASTER": { f: ["RDC_NM", "HUB_NM", "ST_STATUS"],
      c: [{ t: "Stores by hub", by: "HUB_NM" }, { t: "Average hub to store distance (km)", by: "HUB_NM", avg: "HUB_ST DIS" }, { t: "Stores by RDC", by: "RDC_NM" }, { t: "Stores by status", by: "ST_STATUS" }] } } },
    "scm-hub-master": { s: { SHEET1: { f: ["RDC-CD", "HUB NAME"], c: [{ t: "Stores by hub", by: "HUB NAME" }, { t: "Stores by RDC", by: "RDC-CD" }] },
      SHEET2: { f: ["TRANSPORTERS NAME"], c: [{ t: "Rental vehicles by transporter", by: "TRANSPORTERS NAME", sum: "TTL RENTAL VEHICLE" }, { t: "Returned vehicles by transporter", by: "TRANSPORTERS NAME", sum: "TTL RETURN VEHICLE" }] } } },
    "scm-vehicle-battery-master": { s: { "BATTERY-DETAILS": { f: ["SIZE", "1ST BATTERY DETAILS>BATTERY BRAND", "1ST BATTERY DETAILS>BATTERY STATUS"],
      c: [{ t: "1st battery by brand", by: "1ST BATTERY DETAILS>BATTERY BRAND" }, { t: "Battery expiry", exp: [["1ST BATTERY", "1ST BATTERY DETAILS>EXPIRY DATE"], ["2ND BATTERY", "2ND BATTERY DETAILS>1 ST BATTERY EXP DT"]] },
          { t: "Vehicles by size", by: "SIZE" }, { t: "1st battery status", by: "1ST BATTERY DETAILS>BATTERY STATUS" }],
      l: ["S. NO", "VEHICLE NO.", "SIZE", "1ST BATTERY DETAILS>BATTERY BRAND", "1ST BATTERY DETAILS>PURCHASE DATE", "1ST BATTERY DETAILS>EXPIRY DATE", "1ST BATTERY DETAILS>BATTERY STATUS", "1ST BATTERY DETAILS>OLD BATTERY REMARKS"] } } },
    "scm-vehicle-online-paper-2025": { tabs: ["V2-MASTER", "HUB-VEHICLE-MASTER"], s: { "V2-MASTER": { f: ["SIZE", "FUEL", "VEHICLE OWNER"],
      c: [{ t: "Online papers: expired, due, valid", exp: EXPS }, { t: "Vehicles by owner", by: "VEHICLE OWNER" }, { t: "Vehicles by size", by: "SIZE" }, { t: "Vehicles by fuel", by: "FUEL" }],
      l: ["S. NO", "VEHICLE NO", "SIZE", "VEHICLE OWNER", "FUEL"].concat(EXPS.map(function (e) { return e[1]; })) },
      "HUB-VEHICLE-MASTER": { f: ["SIZE"], c: [{ t: "Online papers: expired, due, valid", exp: EXPS }, { t: "Vehicles by size", by: "SIZE" }],
      l: ["S. NO", "VEHICLE NO", "SIZE", "VEHICLE OWNER", "FUEL"].concat(EXPS.map(function (e) { return e[1]; })) } } },
    "scm-gps-lock-master": { tabs: ["NEW-GPS-LOCKS", "ISSUE"], s: { "NEW-GPS-LOCKS": { f: ["VEHICLE NO", "DRIVER NAME"], c: [{ t: "Locks handed over, by month", by: "HANDOVER DATE", month: 1 }, { t: "Locks by vehicle", by: "VEHICLE NO" }],
      l: ["SR", "ID", "VEHICLE NO", "DRIVER NAME", "HANDOVER DATE", "REPLACE VEHICLE NO", "REMAEK 1", "REMAEK 2"] },
      ISSUE: { f: ["VEHICLE NO"], c: [], l: ["SR", "ID", "VEHICLE NO", "DRIVER NAME", "HANDOVER DATE", "REMAEK 1", "REMAEK 2", "NOTE"] } } },
    "scm-gps-master": { s: { "GPS-MASTER-DATA": { f: ["VEHICLE STATION", "SIZE", "MODEL YEAR", "R-TRACK", "VLTD R-TRACK"],
      c: [{ t: "Vehicles with each device", yes: ["R-TRACK", "VLTD R-TRACK", "VLTD SK (PRAKUL)", "VLTD (MOBILFOX)"] }, { t: "Vehicles by station", by: "VEHICLE STATION" }, { t: "Vehicles by size", by: "SIZE" }, { t: "Vehicles by model year", by: "MODEL YEAR", az: 1 }],
      l: ["S. NO", "VEHICLE STATION", "VEHICLE NO", "SIZE", "MODEL YEAR", "R-TRACK", "VLTD R-TRACK", "VLTD SK (PRAKUL)", "VLTD (MOBILFOX)", "VALIDATION", "REMARKS"] },
      "VLTD-RTRACK": { f: ["STATUS", "VEH STATUS"], c: [{ t: "By status", by: "STATUS" }, { t: "By vehicle status", by: "VEH STATUS" }] },
      "VLTD-SK": { f: ["SIZE", "MODEL YEAR"], c: [{ t: "By size", by: "SIZE" }, { t: "By model year", by: "MODEL YEAR", az: 1 }] } } }
  };
  var PAPERS = { f: ["STATUS", "SUB-FOLDER", "TYPE"], k: [["FILES"], ["VEHICLES", "distinct", "VEHICLE NO."], ["ACTIVE FILES", "eq", "STATUS", "ACTIVE"], ["OLD FILES", "eq", "STATUS", "OLD"]],
    c: [{ t: "Files by status", by: "STATUS" }, { t: "Files by sub-folder", by: "SUB-FOLDER" }, { t: "Files by type", by: "TYPE" }, { t: "Files by month modified", by: "MODIFIED", month: 1 }] };
  var cfg = CFG[CODE] || {}, sheets = [], key = "", data = null, C = {}, flt = {}, q = "", sort = null, shown = 50, seq = 0, loadSeq = 0, tm = 0, loaded = "-";
  var MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], BLANK = "(Blanks)", MAXBARS = 12;
  var GOOD = "#0aac23", WARN = "#fbb315", CRIT = "#dc3c3d";

  // 31-Dec-2026 (V64150: Retail Support one-liners: a Filter button, and a click on a chart or a card opens its rows): the report that is in
  // Retail Support > MASTER too. Shares rsmp/rs-filter.js; the other reports of this page keep the click that filters
  var RSX = CODE === "scm-rdc-hub-st-master";
  if (RSX) { var fjs = document.createElement("script"); fjs.src = "/rsmp/rs-filter.js"; document.head.appendChild(fjs); }

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function norm(s) { return String(s == null ? "" : s).replace(/\s+/g, " ").trim(); }
  function up(s) { return norm(s).toUpperCase(); }
  function raw(v) { return v == null ? "" : String(v); }
  function num(v) { var x = parseFloat(raw(v).replace(/,/g, "")); return raw(v).trim() === "" || !isFinite(x) ? null : x; }
  function fmt(x, dp) { return Number(x).toLocaleString("en-IN", { maximumFractionDigits: dp == null ? (Math.abs(x) < 100 && x % 1 ? 1 : 0) : dp }); }
  function isNum(c) { return c.fmt === "num" || c.fmt === "pct"; }
  function get(url) {
    return fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
      if (!r.ok) return r.json().catch(function () { return {}; }).then(function (j) { throw new Error(j.detail || "Could not load (" + r.status + ")."); });
      return r.json();
    });
  }
  function fail(e) { $("cards").innerHTML = ""; $("ol-charts").innerHTML = ""; $("list").innerHTML = '<div class="ol-err">' + esc(e.message || e) + "</div>"; }
  function col(ref) {   // "HEADING" or "BAND>HEADING" -> its index, or -1 when the Excel no longer has it
    var at = ref.indexOf(">"), band = at < 0 ? "" : ref.slice(0, at), name = at < 0 ? ref : ref.slice(at + 1);
    for (var i = 0; i < data.columns.length; i++) {
      var c = data.columns[i];
      if (up(c.name) === name && (!band || (c.groups || []).some(function (g) { return up(g) === band; }))) return i;
    }
    return -1;
  }
  function iso(v) {   // an ISO date or an Excel date serial, else ""
    var s = raw(v).trim();
    if (/^\d{4}-\d{2}-\d{2}/.test(s)) return s.slice(0, 10);
    if (/^\d{5}(\.0+)?$/.test(s) && +s > 20000 && +s < 80000) return new Date(Date.UTC(1899, 11, 30) + Math.floor(+s) * 864e5).toISOString().slice(0, 10);
    return "";
  }
  function total(r) { return /^(TOTAL|TTL|GRAND TOTAL|SUB ?TOTAL)$/.test(up(r[0]) || up(r[1])); }

  // ---- load
  function boot() {
    if (PAPER) {
      return Promise.all([get(API), get("/api/v1/scm-vehicle-papers")]).then(function (a) {
        loaded = a[1].built_at || "-"; cfg = { s: { F: PAPERS } }; key = "F"; sheets = [{ key: "F", sheet: a[0].name }];
        data = { columns: ["VEHICLE NO.", "FILE", "STATUS", "SUB-FOLDER", "TYPE", "MODIFIED", "OPEN"].map(function (n) { return { name: n, fmt: n === "MODIFIED" ? "date" : "text" }; }),
                 rows: a[0].rows.map(function (r) { return [r.vehicle, r.file, r.status, r.sub, r.type, r.mtime, r.url]; }) };
        head("Logistics share, VEHICLE PAPER DETAILS › " + a[0].name); ready();
      });
    }
    return get(API).then(function (m) {
      loaded = m.loaded_at || "-";
      sheets = (m.sheets || []).filter(function (s) { return !s.tabof && (!cfg.tabs || cfg.tabs.indexOf(s.key) >= 0) && (!cfg.s || cfg.s[s.key]); });
      if (!sheets.length) throw new Error("This report has no sheets to show.");
      head(m.source || "-");
      var want = new URLSearchParams(location.search).get("sheet");
      key = sheets.some(function (s) { return s.key === want; }) ? want : sheets[0].key;
      tabs(); return load();
    });
  }
  function head(src) {
    var cut = src.length > 90 ? src.slice(0, 88) + "…" : src;
    $("sub").innerHTML = '<span title="' + esc(src) + '">Source <b>' + esc(cut) + "</b></span><span>Data as of <b>" + esc(loaded) + "</b></span>";
  }
  function tabs() {
    $("tabs").hidden = sheets.length < 2;
    $("tabs").innerHTML = sheets.map(function (s) { return '<button type="button" data-k="' + esc(s.key) + '" aria-pressed="' + (s.key === key) + '">' + esc(s.sheet || s.key) + "</button>"; }).join("");
  }
  $("tabs").onclick = function (e) {
    var b = e.target.closest("button[data-k]"); if (!b || b.getAttribute("data-k") === key) return;
    key = b.getAttribute("data-k"); var u = new URL(location.href); u.searchParams.set("sheet", key); history.replaceState(null, "", u);
    tabs(); load().catch(fail);
  };
  function load() {   // every row of the sheet (200 a page)
    var my = ++loadSeq, base = API + "/" + encodeURIComponent(key) + "?offset=";
    shut(); seq++; data = null; flt = {}; q = ""; sort = null; shown = 50;
    $("bar").innerHTML = ""; $("ol-charts").innerHTML = "";
    $("cards").innerHTML = new Array(5).join('<div class="ol-skel"></div>'); $("list").innerHTML = '<div class="ol-na">Loading…</div>';
    return get(base + 0).then(function (d) {
      var n = (d.rows || []).length, rest = [];
      for (var o = n; n && o < d.total; o += n) rest.push(get(base + o));
      return Promise.all(rest).then(function (ps) {
        if (my !== loadSeq) return;
        ps.forEach(function (p) { d.rows = d.rows.concat(p.rows || []); });
        d.rows = d.rows.filter(function (r) { return !total(r); });
        data = d; ready();
      });
    });
  }
  function ready() {
    C = (cfg.s || {})[key] || {};
    $("det").href = PAPER ? DETAIL : DETAIL + "?sheet=" + encodeURIComponent(key);
    refresh();
  }

  // ---- filters (the same rules as the detailed report: exact values; the search looks in the text columns)
  function rows(skip) {
    var s = q.trim().toLowerCase(), ks = Object.keys(flt).filter(function (k) { return +k !== skip; });
    var tx = data.columns.map(function (c, i) { return i; }).filter(function (i) { return data.columns[i].fmt === "text"; });
    return data.rows.filter(function (r) {
      return ks.every(function (k) { return flt[k].indexOf(raw(r[k])) >= 0; }) && (!s || tx.some(function (i) { return raw(r[i]).toLowerCase().indexOf(s) >= 0; }));
    });
  }
  function counts(rs, i) { var m = {}; rs.forEach(function (r) { var v = raw(r[i]); m[v] = (m[v] || 0) + 1; }); return m; }
  function dims() {   // the filter columns, then the ones the charts count by (a click on a bar filters on them)
    var out = [];
    (C.f || []).concat((C.c || []).filter(function (c) { return c.by && !c.month; }).map(function (c) { return c.by; })).forEach(function (n) { var i = col(n); if (i >= 0 && out.indexOf(i) < 0) out.push(i); });
    return out;
  }
  function bar() {
    var nf = Object.keys(flt).length;
    var h = RSX ? '<button type="button" class="ol-btn pri" id="flt"><span aria-hidden="true">▽</span> Filter' + (nf ? " (" + nf + ")" : "") + "</button>" : '<span class="fi" aria-hidden="true">▽</span>';
    dims().forEach(function (i) {
      var m = counts(rows(i), i), on = flt[i] !== undefined;
      var one = on && flt[i].length === 1 ? flt[i][0] : null;   // several values ticked in the table's column filter: "3 selected"
      if (one !== null && !m[one]) m[one] = 0;
      var ks = Object.keys(m).sort(function (a, b) { return !a - !b || a.localeCompare(b, "en", { numeric: true }); });
      h += '<label class="ol-chip' + (on ? " on" : "") + '">' + esc(norm(data.columns[i].name)) + ': <select data-i="' + i + '"><option value="">All</option>' + (on && one === null ? '<option value="*" selected>' + flt[i].length + " selected</option>" : "") +
        ks.map(function (v) { return '<option value="=' + esc(v) + '"' + (one === v ? " selected" : "") + ">" + esc(v || BLANK) + " (" + m[v] + ")</option>"; }).join("") + "</select></label>";
    });
    h += '<label class="ol-chip' + (q ? " on" : "") + '">Search: <input id="q" type="search" value="' + esc(q) + '" placeholder="vehicle, name, code"></label>';
    h += '<button type="button" class="ol-clear" id="clr"' + (Object.keys(flt).length || q ? "" : " disabled") + ">Clear filters</button>";
    h += '<span class="ol-show">Showing: <b>' + fmt(rows().length) + " of " + fmt(data.rows.length) + " rows</b></span>";
    $("bar").innerHTML = h;
  }
  $("bar").addEventListener("change", function (e) {
    var i = e.target.getAttribute("data-i"); if (i === null) return;
    if (e.target.value === "*") return;
    if (e.target.value) flt[i] = [e.target.value.slice(1)]; else delete flt[i];
    refresh();
  });
  $("bar").addEventListener("input", function (e) {
    if (e.target.id !== "q") return;
    var v = e.target.value; clearTimeout(tm);
    tm = setTimeout(function () { q = v; refresh(); var n = $("q"); n.focus(); n.setSelectionRange(v.length, v.length); }, 350);
  });
  // the values of any column under the other picks, and the rows behind a bar or a card
  function filterPanel() {
    var hide = {}; (data.hide || []).forEach(function (i) { hide[i] = 1; });
    RSF.panel({ cols: data.columns.map(function (c, i) { return { id: String(i), name: norm(c.name), group: (c.groups || []).filter(Boolean).join(" › "), c: c }; }).filter(function (c) { return !hide[c.id] && !c.c.xhide; }), sel: flt,
      values: function (id, rest) {
        var keep = flt, m; flt = rest || {}; try { m = counts(rows(+id), +id); } finally { flt = keep; }
        var n = isNum(data.columns[id]);
        return Promise.resolve({ values: Object.keys(m).sort(function (a, z) { return !a - !z || (n ? (num(a) || 0) - (num(z) || 0) : a.localeCompare(z, "en", { numeric: true })); }).map(function (v) { return [v, m[v]]; }) });
      },
      apply: function (s) { flt = s; refresh(); } });
  }
  function details(i, v) {
    var rs = rows(); if (i !== undefined) rs = rs.filter(function (r) { return raw(r[i]) === v; });
    var p = qs(), f = {}; Object.keys(flt).forEach(function (k) { f[k] = flt[k]; }); if (i !== undefined) f[i] = [v];
    if (Object.keys(f).length) p.set("f", JSON.stringify(f));
    RSF.details({ title: i === undefined ? "ALL ROWS" : norm(data.columns[i].name) + " · " + (v || BLANK), sub: B.getAttribute("data-name") + " · " + (Object.keys(flt).length || q ? "filtered" : "all data"), stats: [["ROWS", fmt(rs.length)]],
      get: function (off) { return Promise.resolve({ columns: data.columns, hide: data.hide || [], rows: rs.slice(off, off + 200), total: rs.length }); },
      filter: i === undefined ? null : function () { flt[i] = [v]; refresh(); scrollTo(0, 0); },
      download: API + "/" + encodeURIComponent(key) + "/export?" + p, report: { href: $("det").href, text: "Open detailed report" } });
  }
  if (RSX) $("cards").addEventListener("click", function (e) { if (data && window.RSF && e.target.closest(".ol-card")) details(); });
  if (RSX) $("cards").addEventListener("keydown", function (e) { if (data && window.RSF && (e.key === "Enter" || e.key === " ") && e.target.closest(".ol-card")) { e.preventDefault(); details(); } });
  $("bar").addEventListener("click", function (e) { if (RSX && window.RSF && e.target.closest("#flt")) return filterPanel(); if (e.target.id === "clr") { clearTimeout(tm); flt = {}; q = ""; refresh(); } });
  function refresh() { shut(); shown = 50; bar(); var rs = rows(); cards(rs); charts(rs); list(rs); }
  function qs() {
    var p = new URLSearchParams(), f = {};
    Object.keys(flt).forEach(function (k) { f[k] = flt[k]; });
    if (q.trim()) p.set("q", q.trim());
    if (Object.keys(f).length) p.set("f", JSON.stringify(f));
    return p;
  }

  // ---- cards
  function drawCards(ts) {
    $("cards").innerHTML = ts.map(function (t) {
      var c = t.c || "", k = /xbad/.test(c) ? " bad" : /xwarn/.test(c) ? " warn" : /xgood/.test(c) ? " good" : "";
      return '<div class="ol-card' + k + '"' + (RSX ? ' role="button" tabindex="0"' : "") + ' title="' + esc(t.t || t.l) + '"><div class="l">' + esc(t.l) + '</div><div class="v' + (/dcs/.test(c) ? " dcs" : "") + '">' + esc(t.v) + "</div></div>";
    }).join("");
  }
  function cards(rs) {
    var my = ++seq;
    if (C.k) {
      return drawCards(C.k.map(function (k) {
        if (!k[1]) return { l: k[0], v: fmt(rs.length) };
        var i = col(k[2]), n = 0, seen = {};
        if (i < 0) return null;
        rs.forEach(function (r) { var v = up(r[i]); if (k[1] === "eq" ? v === k[3] : v && !seen[v]) n++; seen[v] = 1; });
        return { l: k[0], v: fmt(n) };
      }).filter(Boolean));
    }
    var p = qs(); if (cfg.ol) p.set("ol", "1");
    get(API + "/" + encodeURIComponent(key) + "/kpi?" + p).then(function (j) {
      if (my !== seq) return;
      drawCards((j.tiles || []).filter(function (t) { return !/\bsm\b/.test(t.c || "") || /dcs/.test(t.c); }));   // a "top 3 values" card is a chart here
    }).catch(function (e) { if (my === seq) $("cards").innerHTML = '<div class="ol-err">The cards could not be loaded: ' + esc(e.message) + "</div>"; });
  }

  // ---- charts
  function panel(t, sub, h) { return '<section class="ic"><h2>' + esc(t) + '</h2><div class="ic-s">' + esc(sub) + "</div>" + (h || '<div class="ic-na">Nothing to show for this selection.</div>') + "</section>"; }
  function bars(L, inr, i) {   // L = [name, value, tooltip, filter value]
    var mx = Math.max.apply(null, L.map(function (x) { return x[1]; }).concat([1e-9]));
    return L.map(function (x) {
      var tag = i >= 0 ? "button" : "div", v = (inr ? "₹ " : "") + fmt(x[1]);
      return "<" + tag + ' class="ic-r"' + (i >= 0 ? ' type="button" data-i="' + i + '" data-v="' + esc(x[3]) + '" aria-pressed="' + (!!flt[i] && flt[i].indexOf(x[3]) >= 0) + '"' : "") + ' data-tip="' + esc("<b>" + esc(x[0]) + "</b><br>" + esc(x[2] || v)) + '"><span class="n">' + esc(x[0]) +
        '</span><span class="ic-sb"><b style="left:0;width:' + (Math.max(x[1], 0) / mx * 100).toFixed(2) + '%"></b></span><span class="v">' + esc(v) + "</span></" + tag + ">";
    }).join("");
  }
  function chart(o, rs) {
    if (o.exp) return expiry(o, rs);
    if (o.yes) {
      var Y = o.yes.map(function (n) { return [n, col(n)]; }).filter(function (x) { return x[1] >= 0; })
        .map(function (x) { var n = rs.filter(function (r) { return up(r[x[1]]) === "YES"; }).length; return [x[0], n, fmt(n) + " of " + fmt(rs.length) + " vehicles"]; });
      return panel(o.t, "Rows marked YES", Y.length && rs.length ? bars(Y) : "");
    }
    if (o.row) {
      var ri = o.row.map(col), vi = col(o.val);
      if (vi < 0 || ri.some(function (i) { return i < 0; })) return "";
      var R = rs.filter(function (r) { return num(r[vi]) !== null; }).map(function (r) { return [ri.map(function (i) { return norm(r[i]); }).join(" → "), num(r[vi])]; }).sort(function (a, b) { return b[1] - a[1]; });
      return panel(o.t, R.length > MAXBARS ? "Highest " + MAXBARS + " of " + R.length : "Highest first", bars(R.slice(0, MAXBARS), o.inr));
    }
    var i = col(o.by), m = o.sum || o.avg ? col(o.sum || o.avg) : -1;
    if (i < 0 || ((o.sum || o.avg) && m < 0)) return "";
    var g = {}, skip = 0;
    rs.forEach(function (r) {
      var v = raw(r[i]);
      if (o.month) { v = iso(v).slice(0, 7); if (!v) { skip++; return; } }
      var x = m >= 0 ? num(r[m]) : 1; if (x === null) return;
      var e = g[v] || (g[v] = [0, 0]); e[0] += x; e[1]++;
    });
    var L = Object.keys(g).map(function (v) {
      var x = o.avg ? g[v][0] / g[v][1] : g[v][0], nm = o.month ? MON[+v.slice(5) - 1] + "-" + v.slice(2, 4) : norm(v) || BLANK;
      return [nm, x, m >= 0 ? (o.inr ? "₹ " : "") + fmt(x, 1) + (o.avg ? " average of " + fmt(g[v][1]) + " rows" : "") : fmt(x) + " (" + Math.round(x / rs.length * 100) + "%)", v];
    });
    var n = L.length, cut = n > MAXBARS;
    if (o.month || o.az) { L.sort(function (a, b) { return a[3] < b[3] ? -1 : 1; }); L = L.slice(-MAXBARS); }
    else L.sort(function (a, b) { return b[1] - a[1] || a[0].localeCompare(b[0]); });
    return panel(o.t, (o.month || o.az ? (cut ? "Latest " + MAXBARS + " of " + n : "Oldest first") : cut ? "Highest " + MAXBARS + " of " + n : "Highest first") + (skip ? " · " + fmt(skip) + " without a date" : ""),
      bars(L.slice(0, MAXBARS), o.inr, o.month ? -1 : i));
  }
  function expiry(o, rs) {   // India's calendar day, as the EXPIRED cards
    var now = Date.now() + 198e5, t0 = new Date(now).toISOString().slice(0, 10), t1 = new Date(now + 30 * 864e5).toISOString().slice(0, 10);
    var L = o.exp.map(function (e) {
      var i = col(e[1]), p = [0, 0, 0];
      if (i < 0) return null;
      rs.forEach(function (r) { var d = iso(r[i]); if (d) p[d < t0 ? 0 : d <= t1 ? 1 : 2]++; });
      return [e[0], p, p[0] + p[1] + p[2]];
    }).filter(function (x) { return x && x[2]; });
    var mx = Math.max.apply(null, L.map(function (x) { return x[2]; }).concat([1])), S = [["Expired", CRIT], ["Due in 30 days", WARN], ["Valid", GOOD]];
    return panel(o.t, "Value = expired · rows with a date only", L.length ? '<div class="ic-lg">' + S.map(function (s) { return '<span><i style="background:' + s[1] + '"></i>' + s[0] + "</span>"; }).join("") + "</div>" + L.map(function (x) {
      return '<div class="ic-r" data-tip="' + esc("<b>" + esc(x[0]) + "</b>" + S.map(function (s, k) { return "<br>" + s[0] + ": <b>" + x[1][k] + "</b>"; }).join("")) + '"><span class="n">' + esc(x[0]) + '</span><span class="ic-bar">' +
        x[1].map(function (v, k) { return v ? '<span style="width:' + (v / mx * 100).toFixed(2) + "%;background:" + S[k][1] + '"></span>' : ""; }).join("") + '</span><span class="v">' + fmt(x[1][0]) + "</span></div>";
    }).join("") : "");
  }
  function charts(rs) { $("tip").hidden = true; $("ol-charts").innerHTML = (C.c || []).map(function (o) { return chart(o, rs); }).join(""); }
  $("ol-charts").addEventListener("click", function (e) {
    var b = e.target.closest("button[data-i]"); if (!b) return;
    var i = b.getAttribute("data-i"), v = b.getAttribute("data-v");
    if (RSX && window.RSF) return details(+i, v);
    if (flt[i] && flt[i].length === 1 && flt[i][0] === v) delete flt[i]; else flt[i] = [v];
    refresh();
  });
  $("ol-charts").addEventListener("mousemove", function (e) {
    var t = e.target.closest("[data-tip]"), T = $("tip");
    if (!t) { T.hidden = true; return; }
    T.innerHTML = t.getAttribute("data-tip"); T.hidden = false;
    T.style.left = Math.min(e.clientX + 14, innerWidth - T.offsetWidth - 8) + "px"; T.style.top = Math.min(e.clientY + 14, innerHeight - T.offsetHeight - 8) + "px";
  });
  $("ol-charts").addEventListener("mouseleave", function () { $("tip").hidden = true; });

  // ---- the list
  function list(rs) {
    var cols = data.columns, hide = {}; (data.hide || []).forEach(function (i) { hide[i] = 1; });
    var show = C.l ? C.l.map(col).filter(function (i) { return i >= 0; }) : cols.map(function (c, i) { return i; }).filter(function (i) { return !hide[i] && !cols[i].xhide; });
    if (sort) {
      var i = sort[0], s = sort[1] ? -1 : 1, n = isNum(cols[i]);
      rs = rs.slice().sort(function (a, b) {
        var x = raw(a[i]), y = raw(b[i]);
        if (!x || !y) return !x - !y;   // blanks last either way
        return s * (n ? (num(x) || 0) - (num(y) || 0) : x.localeCompare(y, "en", { numeric: true }));
      });
    }
    var p = qs(), h = '<div class="ol-bh"><h2>' + (PAPER ? "Files" : "List") + '</h2><span class="ol-n">' + fmt(Math.min(shown, rs.length)) + " of " + fmt(rs.length) + ' rows</span><span class="sp"></span>' +
      (PAPER ? "" : '<a class="ol-link" href="' + esc(API + "/" + encodeURIComponent(key) + "/export?" + p) + '" title="These rows with every column (CSV for Excel)">Download</a>') + "</div>";
    h += '<div class="ol-tw"><table class="ol-t"><thead><tr>' + show.map(function (i) {
      return '<th class="' + (isNum(cols[i]) ? "n" : "") + '"><button type="button" data-c="' + i + '">' + esc(norm(cols[i].name)) + (sort && sort[0] === i ? '<span class="ar">' + (sort[1] ? "▼" : "▲") + "</span>" : "") + "</button>" +
        (PAPER && cols[i].name === "OPEN" ? "" : '<button type="button" class="fb' + (flt[i] ? " on" : "") + '" data-f="' + i + '" aria-label="Filter ' + esc(norm(cols[i].name)) + '" title="Filter">▾</button>') + "</th>";
    }).join("") + "</tr></thead><tbody>" + (rs.length ? "" : '<tr><td colspan="' + show.length + '">No rows for this selection.</td></tr>') + rs.slice(0, shown).map(function (r) {
      return "<tr>" + show.map(function (i) {
        var c = cols[i], v = raw(r[i]), x = isNum(c) ? num(v) : null;
        if (/^https?:\/\//i.test(v)) return '<td><a href="' + esc(v) + '" target="_blank" rel="noopener">Open</a></td>';
        if (x !== null) v = c.fmt === "pct" ? (x * 100).toFixed(1) + "%" : fmt(x, c.dp == null ? 2 : c.dp);
        return '<td class="' + (isNum(c) ? "n" : /REMA|NOTE|FILE/.test(up(c.name)) ? "wide" : "") + '" title="' + esc(v) + '">' + esc(v) + "</td>";
      }).join("") + "</tr>";
    }).join("") + "</tbody></table></div>" + (rs.length > shown ? '<div class="ol-more"><button type="button" class="ol-btn" id="more">Show more</button></div>' : "");
    var tw = $("list").querySelector(".ol-tw"), left = tw ? tw.scrollLeft : 0;   // stay on the column just filtered / sorted
    $("list").innerHTML = h; $("list").querySelector(".ol-tw").scrollLeft = left;
  }

  // ---- column filter of the table (29-Dec-2026, V64150: "filter options is not in the one-liners table"), as the detailed report's:
  // the column's values under the other filters, tick the ones to keep; the cards and charts follow
  var pop = null;
  function shut() { if (pop) { pop.remove(); pop = null; } }
  function openFilter(b) {
    var i = +b.getAttribute("data-f"), again = pop && pop._i === i; shut(); if (again) return;
    var c = data.columns[i], m = counts(rows(i), i), n = isNum(c), MAXV = 500;
    (flt[i] || []).forEach(function (v) { if (!m[v]) m[v] = 0; });
    var ks = Object.keys(m).sort(function (a, z) { return !a - !z || (n ? (num(a) || 0) - (num(z) || 0) : a.localeCompare(z, "en", { numeric: true })); });
    var on = {}; (flt[i] || ks).forEach(function (v) { on[v] = 1; });
    pop = document.createElement("div"); pop.className = "fpop"; pop._i = i; pop.setAttribute("role", "dialog"); pop.setAttribute("aria-label", "Filter " + norm(c.name));
    pop.innerHTML = '<div class="fh">' + esc(norm(c.name)) + '</div><input type="search" class="fs" placeholder="Search values" aria-label="Search values"><label class="fv all"><input type="checkbox"><span>(Select all)</span></label><div class="fl"></div>' +
      '<div class="ft"><button type="button" class="ol-btn pri" data-a="ok">OK</button><button type="button" class="ol-btn" data-a="clear">Clear</button><button type="button" class="ol-btn" data-a="x">Cancel</button></div>';
    document.body.appendChild(pop);
    var fs = pop.querySelector(".fs"), fl = pop.querySelector(".fl"), all = pop.querySelector(".all input"), P = pop;
    function label(v) { var x = n ? num(v) : null; return v === "" ? BLANK : x === null ? norm(v) || BLANK : c.fmt === "pct" ? (x * 100).toFixed(1) + "%" : fmt(x, c.dp == null ? 2 : c.dp); }
    function hits() { var t = fs.value.trim().toLowerCase(); return t ? ks.filter(function (v) { return (label(v) + " " + v).toLowerCase().indexOf(t) >= 0; }) : ks; }
    function tickAll() { var h = hits(), k = h.filter(function (v) { return on[v]; }).length; all.checked = !!h.length && k === h.length; all.indeterminate = k > 0 && k < h.length; P.querySelector('[data-a="ok"]').disabled = !k; }
    function drawV() {
      var h = hits();
      fl.innerHTML = h.slice(0, MAXV).map(function (v) { return '<label class="fv"><input type="checkbox" data-k="' + ks.indexOf(v) + '"' + (on[v] ? " checked" : "") + '><span title="' + esc(label(v)) + '">' + esc(label(v)) + "</span><em>" + fmt(m[v]) + "</em></label>"; }).join("") +
        (h.length > MAXV ? '<div class="fn">First ' + MAXV + " of " + fmt(h.length) + ". Search to find the others.</div>" : h.length ? "" : '<div class="fn">No such value.</div>');
      tickAll();
    }
    function apply() {   // with a search typed: only the ticked values it found (as Excel)
      var keep = hits().filter(function (v) { return on[v]; });
      if (!keep.length) return;
      if (keep.length === ks.length) delete flt[i]; else flt[i] = keep;
      refresh();
    }
    fs.oninput = function () { on = {}; (fs.value.trim() ? hits() : flt[i] || ks).forEach(function (v) { on[v] = 1; }); drawV(); };
    all.onchange = function () { hits().forEach(function (v) { if (all.checked) on[v] = 1; else delete on[v]; }); drawV(); };
    fl.onchange = function (e) { var v = ks[+e.target.getAttribute("data-k")]; if (e.target.checked) on[v] = 1; else delete on[v]; tickAll(); };
    P.onclick = function (e) { var a = e.target.getAttribute("data-a"); if (a === "ok") apply(); else if (a === "clear") { delete flt[i]; refresh(); } else if (a === "x") shut(); };
    P.onkeydown = function (e) { if (e.key === "Escape") shut(); else if (e.key === "Enter" && e.target === fs) apply(); };
    drawV();
    var q0 = b.getBoundingClientRect(), H = P.offsetHeight;
    P.style.left = Math.max(8, Math.min(q0.left, innerWidth - P.offsetWidth - 8)) + "px";
    P.style.top = (q0.bottom + 4 + H <= innerHeight - 8 ? q0.bottom + 4 : Math.max(8, q0.top - H - 4)) + "px";
    fs.focus({ preventScroll: true });
  }
  document.addEventListener("mousedown", function (e) { if (pop && !pop.contains(e.target) && !e.target.closest(".fb")) shut(); });
  addEventListener("scroll", function (e) { if (pop && !(e.target.nodeType === 1 && pop.contains(e.target))) shut(); }, true);
  $("list").addEventListener("click", function (e) {
    var b = e.target.closest("button"); if (!b) return;
    if (b.hasAttribute("data-f")) return openFilter(b);
    if (b.id === "more") shown += 200;
    else if (b.hasAttribute("data-c")) { var i = +b.getAttribute("data-c"); sort = sort && sort[0] === i ? [i, !sort[1]] : [i, isNum(data.columns[i])]; }
    else return;
    list(rows());
  });
  $("copy").onclick = function () {
    var b = this;
    (navigator.clipboard ? navigator.clipboard.writeText(location.href) : Promise.reject()).then(function () { b.textContent = "Copied"; }, function () { b.textContent = "Copy failed"; });
    setTimeout(function () { b.textContent = "Copy link"; }, 1600);
  };
  boot().catch(fail);
})();
