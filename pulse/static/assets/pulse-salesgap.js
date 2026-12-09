/* pulse-salesgap.js - Planning > MRDC SALES + MRST SALES + MRST ALC GAP gap pages (02-Dec-2026, V64150).
   sg3 (02-Dec): + MRST ALC GAP fill-rate pages /masters/view/dgap-mrst-fr-* (<70% and >110%).
   sg4 (02-Dec): quick filter dropdowns ZONE / REGION / STATE / RDC above the table (store-level pages only; they set
        V2Pulse's own ?f= filter, so the filter chip, Clear all, paging and Excel download follow them).
   sg5 (02-Dec): + MRST Display pages (quick filters + full screen; their own red/green colours kept); quick filters now
        ZONE / REGION / STATE / RDC / HUB / ST STATUS / SEG / DIV / SUB-DIV / SSN where the page has the column - most of
        these columns are hidden in the table (page definitions) to make it narrower; the dropdowns still filter them.
   sg6 (02-Dec): MONTH dropdown first on all 18 pages (MONTH column hidden), newest month selected on opening.
   Scope: Masters pages /masters/view/dgap-mrdc-* and /masters/view/dgap-mrst-sale-* only (today 6 pages:
     BGT VS ACT HIGH / LOW SALE ACH% (CO), BGT VS LYSP HIGH / LOW GROWTH% (SAME STORE-CO LEVEL) 12M OLD STORES,
     BGT VS AUTO HIGH / LOW SALE ACH% (STORE)). Nothing else changes.
   1. RED: every row on these pages is a gap, so every "... %" value is red. pulse-dgapfmt.js paints a % value green
      when it is within +/-20 (class dg-ok); here dg-ok is drawn red too (CSS only, pulse-dgapfmt.js is not touched).
   2. REFRESHED: shown next to the Filter button ("Refreshed 02-Dec-2026 13:14"), read from the page's LAST_REFRESHED
      value (the REFRESHED column itself is hidden on the page definition).
   3. FULL SCREEN: a "Full screen" button next to it; the table fills the whole screen (filters, sort, paging,
      Excel download keep working). Esc or the button again = back.
   sg9 (03-Dec): + Planning > SALE PLAN grid plan gap page(s) /masters/view/dgap-grid-plan-* (MRST / MRDC month vs avg):
        dropdowns + full screen (not all-red: a row is a gap on at least one of SALE / DISP / STK); a LEVEL dropdown (MRST /
        MRDC) where a page has a LEVEL column (no other page has one); on these pages the MONTH auto-pick takes the CURRENT
        month (the plan runs a year ahead), else the newest. Other pages unchanged.
        + GAP TYPE dropdown (SALE / DISPLAY / STOCK) on these pages: sets the page filter GAP <type> = GAP (rows with that
        gap only) and hides the other two grids' columns and GAP COUNT, so only that grid's data shows. All = every column.
        LEVEL opens on MRST (the LEVEL column itself is hidden on the page definition; the dropdown switches MRST / MRDC).
   sg10 (03-Dec): grid plan page: typed GAP % box ("GAP % (ABOVE)", default 25) next to GAP TYPE. The page reads ALL rows
        (PULSE.V_RPT_GRID_PLAN_AVG_ALL); the box + GAP TYPE set one page filter "<% column> > X" (All = MAX_VS_AVG_PCT,
        the highest of the three %); % values above X are red. Clear keeps the typed %, GAP TYPE back to All.
   sg11 (03-Dec): grid plan page: month columns SALE/DISP/STK M01..M15 (plan qty of each plan month = the months behind
        the AVG) shown as SALE OCT-26 ... from the page's MONTH list; spare positions hidden.
   sg12 (03-Dec): expanded page description keeps its line breaks (grid plan page description is written in points).
   Display only: no data or app code changes. Loaded from index.html with ?v=. Undo: remove the script tag.
   sg25 (04-Dec): column-heading filter lists (MAJ_CAT etc.) count rows under the page's other filters, not the whole source.
   sg26 (04-Dec): AUDIT SCRAP CHECKLIST vs BILL GAP (Detailed) opens newest DATE first (DESC_SORT list).
   sg27 (04-Dec): 10 AUDIT (Detailed) library reports (scrap / vehicle / customer return) skip the "External report - Open"
        card and open straight away in the same tab (DIRECT_OPEN list; the open is still recorded).
   sg28 (04-Dec): grid plan pages got AUTO L7D columns - saved column layouts dropped once more (flag sg-gp-cols28).
   sg29 (04-Dec): grid plan all-data page got AUTO SALE_Q / AUTO SALE_V (FINAL Q/V = MRST auto sale) - saved column layouts dropped once more (flag sg-gp-cols29).
   sg30 (04-Dec): grid plan all-data page - AUTO L7D cols hidden, order = all Q then all V - saved column layouts dropped once more (flag sg-gp-cols30).
   sg31 (04-Dec): grid plan pages got SSN (+ SSN dropdown, already in SLICERS) and hidden SSN AVG SALE/DISP/STK_Q - saved column layouts dropped once more (flag sg-gp-cols31).
   sg53 (07-Dec): Views dropdown shows "00. ALL COLUMNS (DEFAULT)" when no view is picked.
   sg54 (08-Dec): SCM VEHICLE TAT / VEHICLE TAT REPORT - column-heading filter lists of number / date / time columns
        (DELAY DAYS, TAT days, EXIT DT, EXIT TIME ...) sorted by value instead of by count (VSORT_RE).
   sg55 (08-Dec): VEHICLE TAT KPI cards reworded to "drops" (page is one row per drop; KPI_TXT).
   sg52 (07-Dec): saved VIEWS keep their own column order (writes pulse.tbl.master.<code> order; V2Pulse showed page order).
   sg51 (07-Dec): DIRECT_OPEN + Display MBQ - Betia (HB09) - L_KURTI_ST (SALE PLAN > Detailed) opens straight away.
   sg50 (07-Dec): AUTO VS ACTUAL SALE GAP - compact filter area (2 rows, GAP box, quiet units note) + ACT-AUTO / ACT-AUTO % always red (below AUTO) / green (above).
   sg49 (07-Dec): GAP ON "All (Q and V)" = the condition on both ACT/AUTO % Q and V (both red); "Select" = no gap filter.
   sg48 (07-Dec): gap filter on -> the chosen ACT/AUTO % column red.
   sg47 (07-Dec): AUTO VS ACTUAL SALE GAP page - GAP ON (ACT/AUTO % Q / V) + CONDITION (Above / Below / Between) + typed % filter.
   sg46 (07-Dec): Views list shows only the saved views (no "Views (N)" / "Default columns").
   sg45 (07-Dec): Views dropdown no longer wiped to "loading..." by the filter refresh (saved views could not be picked).
   sg44 (05-Dec): AUTO VS ACTUAL SALE GAP page (dgap-grid-plan-auto-act-gap) treated like the all-data page (no month picked on open, fit, views).
   sg43 (05-Dec): GROUP BY dropdown (GRP_LEVEL) after LEVEL, hierarchy order; default MAJ CAT set by pulse-gpa-extra.js.
   sg42 (05-Dec): SSN BGT RATIO Q / V columns added - saved layouts dropped once more (flag sg-gp-cols42).
   sg41 (05-Dec): 12 value (V) SSN / 12 MTH columns added, all Q then all V - saved layouts dropped once more (flag sg-gp-cols41).
   sg40 (05-Dec): fit-to-screen - all number columns one even width; headers also break after "/" and "-".
   sg39 (05-Dec): GAP page restored to original format, no Create/Delete view there; saved layouts + column order dropped once (flag sg-gp-cols39).
   sg38 (05-Dec): grid plan pages - PRODUCT SSN dropdown removed (user); P SSN column itself unchanged.
   sg37 (05-Dec): 12M TOT / 12M AVG columns replace P TOT / P AVG - saved column layouts dropped once more (flag sg-gp-cols37).
   sg36 (05-Dec): all-data grid plan page - % sign on AUTO/BGT Q % / V % cells too (values = (auto/bgt - 1) x 100).
   sg35 (05-Dec): fit-to-screen - headers wrap after '_' (BUDGET_SALE_Q etc. had no break point).
   sg33/34 (05-Dec): sg33 layout-drop flag for AUTO VS BGT cols; sg34 grid plan pages - shared column VIEWS: 'Views' dropdown
        + 'Create view' (saves the columns open now, name asked) + 'Delete view' (own views). Server: GET/POST/DELETE
        /api/v1/masters/<code>/views (masters.py). Applying a view = V2Pulse's own saved layout (localStorage
        pulse.master.cols.<code>) + reload. 'Default columns' = page definition.
   sg32 (05-Dec): grid plan pages - PRODUCT SSN + CALENDAR SSN dropdowns (CAL_SSN), SSN TOT / AVG for both season types - saved column layouts dropped once more (flag sg-gp-cols32).
   Source: Desktop\REPORTS\reports\pulse-salesgap.js */
(function () {
  "use strict";
  if (window.__salesGap && window.__salesGap.stop) window.__salesGap.stop();   // re-paste = restart with this version
  // sg5: + MRST Display pages (fix-*, qty-*, div-*, fl-subdiv-*, disp-no-sale, sale-no-disp): quick filters + full screen only
  var PATH_RE = /^\/masters\/view\/(dgap-(?:mrdc-|mrst-sale-|mrst-fr-|mrst-aging-|mrst-c-art-|grid-plan-|fix-|qty-|div-|fl-subdiv-|disp-no-sale|sale-no-disp)[a-z0-9-]*|pln-grid-plan-avg-all)(?![a-z0-9-])/i;
  // all-red only where every row is a gap; Display pages keep pulse-dgapfmt.js colours (green there = within range = no gap)
  var RED_RE = /^dgap-(?:mrdc|mrst-sale|mrst-fr|mrst-aging|mrst-c-art)-/i;   // sg8: + MRST C-ARTICLE pages
  function code() { var m = PATH_RE.exec(location.pathname); return m ? m[1].toLowerCase() : null; }

  var CSS =
    "html.sg-on td.dg-ok{color:#c62828 !important;font-weight:600;background:#fdecea !important}" +
    "html.sg-on td.dg-ok span{color:#c62828 !important}" +
    "html.sg-on td.sg-red,html.sg-on td.sg-red span{color:#c62828 !important;font-weight:600}" +
    "html.sg-on td.sg-red{background:#fdecea !important}" +
    "#sg-bar{display:inline-flex;align-items:center;gap:8px;margin-left:8px;font:12px system-ui,sans-serif;color:var(--text-muted,#666)}" +
    "#sg-bar .sg-ref{white-space:nowrap}" +
    "#sg-bar button{white-space:nowrap}" +
    "#sg-sl{display:flex;flex-wrap:wrap;align-items:flex-end;gap:10px;margin:0 0 8px;font:12px system-ui,sans-serif}" +
    "#sg-sl label{display:flex;flex-direction:column;gap:2px;font-weight:600;color:var(--text-muted,#555);font-size:11px}" +
    "#sg-sl select{min-width:118px;max-width:220px;height:30px;padding:2px 6px;font:12.5px system-ui,sans-serif;color:var(--text,#222);" +
      "background:var(--surface,#fff);border:1px solid var(--border-strong,#bbb);border-radius:6px}" +
    "#sg-sl select.sg-act{border-color:var(--brand,#2563eb);box-shadow:0 0 0 1px var(--brand,#2563eb);font-weight:600}" +
    "#sg-sl .sg-clr{height:30px}" +
    "#sg-sl option.sg-zero{color:#9aa3ad}" +
    "td.sg-pcts::after{content:'%'}" +
    "#sg-sl .sg-views{align-self:flex-end;height:30px;max-width:240px;border:1px solid #c9d1db;border-radius:6px;font-size:12px;padding:0 6px}" +
    "#sg-sl .sg-unit{align-self:flex-end;height:30px;display:inline-flex;align-items:center;padding:0 10px;border:1px solid #c9d1db;border-radius:6px;font-size:12px;font-weight:600;color:#1F3864;background:#f3f6fa;white-space:nowrap}" +
    "html.sg-fs main#main>div:first-child{position:fixed !important;inset:0 !important;z-index:1000 !important;margin:0 !important;" +
      "padding:10px 16px !important;background:var(--bg,var(--surface,#fff)) !important;display:flex !important;flex-direction:column !important;" +
      "max-width:none !important;width:100vw !important;height:100vh !important;overflow:hidden !important}" +
    "html.sg-fs main#main>div:first-child>header,html.sg-fs main#main>div:first-child>div:nth-child(2){display:none !important}" +
    "html.sg-fs main#main>div:first-child>div:last-child{flex:1 1 auto !important;min-height:0 !important;display:flex !important;flex-direction:column !important}" +
    "html.sg-fs main#main>div:first-child>div:last-child>div:first-child{flex:1 1 auto !important;min-height:0 !important}" +
    "html.sg-fs main#main>div:first-child .overflow-auto{max-height:calc(100vh - 110px) !important;height:calc(100vh - 110px) !important}" +
    "html.sg-fs body{overflow:hidden !important}" +
    // sg7: pulse-dgapfmt.js "fit to screen" (html.dg-fit) forces td padding 3px 5px !important, so the page's S / M / L
    // row-size buttons (table.compact / table.comfy) did nothing; these more specific rules let S and L win again.
    "html.sg-pg.dg-fit table.data.compact td{padding:1px 5px !important;font-size:calc(var(--dg-fs,12px) - 1px) !important;line-height:1.2}" +
    "html.sg-pg.dg-fit table.data.compact th{padding:2px 5px !important}" +
    "html.sg-pg.dg-fit table.data.comfy td{padding:8px 6px !important;font-size:calc(var(--dg-fs,12px) + 1px) !important}" +
    "html.sg-pg.dg-fit table.data.comfy th{padding:7px 6px !important}" +
    "html.sg-pg .sg-hid{display:none !important}" +
    // sg12: page description written in points (one per line) - the expanded description ("more") keeps its line breaks
    "html.sg-pg main#main header > div.muted > span:not(.truncate){white-space:pre-line}" +
    "html.sg-pg td.sg-gp,html.sg-pg td.sg-gp span{color:#c62828 !important;font-weight:600}html.sg-pg td.sg-gp{background:#fdecea !important}" +
    // sg16: grid plan page - teammates' pulse-dgapfmt.js colours every "%" column (dg-red / dg-ok); there only the gap cells (sg-gp) stay red
    "html.sg-gpp td.dg-red:not(.sg-gp),html.sg-gpp td.dg-red:not(.sg-gp) span,html.sg-gpp td.dg-ok:not(.sg-gp),html.sg-gpp td.dg-ok:not(.sg-gp) span{color:inherit !important;font-weight:inherit !important;background:transparent !important}" +
    "#sg-sl input.sg-pct{width:96px;height:30px;padding:2px 6px;font:12.5px system-ui,sans-serif;color:var(--text,#222);" +
      "background:var(--surface,#fff);border:1px solid var(--border-strong,#bbb);border-radius:6px}" +
    "#sg-sl input.sg-pct.sg-act{border-color:var(--brand,#2563eb);box-shadow:0 0 0 1px var(--brand,#2563eb);font-weight:600}" +
    "#sg-sl .sg-ag{display:contents}#sg-sl input.sg-agp{width:90px;height:30px;padding:2px 6px;font:12.5px system-ui,sans-serif;color:var(--text,#222);" +
      "background:var(--surface,#fff);border:1px solid var(--border-strong,#bbb);border-radius:6px}" +
    "#sg-sl .sg-ag .sg-act{border-color:var(--brand,#2563eb);box-shadow:0 0 0 1px var(--brand,#2563eb);font-weight:600}" +
    // sg50: AUTO VS ACTUAL SALE GAP page - compact filter area (2 rows) + gap colours on ACT-AUTO / ACT/AUTO % columns
    "html.sg-agpg #sg-sl{gap:6px 8px;align-items:flex-end}" +
    "html.sg-agpg #sg-sl select[data-col]{min-width:0;width:112px}" +
    "html.sg-agpg #sg-sl select[data-col=LEVEL],html.sg-agpg #sg-sl select[data-col=GRP_LEVEL]{width:150px}" +
    "html.sg-agpg #sg-sl .sg-ag{display:inline-flex;align-items:flex-end;gap:6px;padding:3px 8px 4px;border:1px solid var(--border-strong,#c9d1db);border-radius:8px;background:rgba(37,99,235,.07)}" +
    "html.sg-agpg #sg-sl .sg-ag select{width:auto;min-width:0}html.sg-agpg #sg-sl .sg-ag-on{width:130px}html.sg-agpg #sg-sl .sg-ag-cond{width:96px}" +
    "html.sg-agpg #sg-sl input.sg-agp{width:72px}" +
    "html.sg-agpg #sg-sl .sg-unit{border:0;background:none;padding:0 4px;font-weight:500;font-size:11.5px;color:var(--text-muted,#8a94a3)}" +
    "html.sg-agpg #sg-sl .sg-views{max-width:210px}" +
    "html.sg-agpg #sg-sl .sg-clr{padding:0 10px}" +
    "html.sg-pg td.sg-neg.sg-neg.sg-neg,html.sg-pg td.sg-neg.sg-neg.sg-neg span{color:#e05252 !important;font-weight:600 !important}" +
    "html.sg-pg td.sg-pos.sg-pos.sg-pos,html.sg-pg td.sg-pos.sg-pos.sg-pos span{color:#2e9e57 !important;font-weight:600 !important}" +
    "html.sg-pg td.sg-agr.sg-agr.sg-agr,html.sg-pg td.sg-agr.sg-agr.sg-agr span{color:#c62828 !important;font-weight:600 !important}" +
    "html.sg-pg td.sg-agr.sg-agr.sg-agr{background:#fdecea !important}" +
    "html.sg-fs #dgap-fit-btn{z-index:1001 !important;right:auto !important;left:50% !important;bottom:8px !important;transform:translateX(-50%)}";

  var refCache = {};   // code -> "02-Dec-2026 13:14"
  function loadRef(c) {
    if (refCache[c] !== undefined) return;
    refCache[c] = null;
    fetch("/api/v1/masters/" + encodeURIComponent(c) + "/rows?size=1", { credentials: "include", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        var rows = d && (Array.isArray(d.data) ? d.data : (d.data && d.data.rows) || d.rows) || [];
        refCache[c] = rows.length && rows[0].LAST_REFRESHED ? String(rows[0].LAST_REFRESHED) : "";
        sched();
      })
      .catch(function () { refCache[c] = ""; });
  }

  function isFs() { return document.documentElement.classList.contains("sg-fs"); }
  function setFs(on) {
    document.documentElement.classList.toggle("sg-fs", on);
    try {
      if (on && !document.fullscreenElement && document.documentElement.requestFullscreen) document.documentElement.requestFullscreen().catch(function () {});
      if (!on && document.fullscreenElement && document.exitFullscreen) document.exitFullscreen().catch(function () {});
    } catch (e) { /* not allowed: the in-page full view still works */ }
    setTimeout(function () { try { window.dispatchEvent(new Event("resize")); } catch (e) {} }, 60);
    sched();
  }
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && isFs() && !document.fullscreenElement) setFs(false); });
  document.addEventListener("fullscreenchange", function () { if (!document.fullscreenElement && isFs()) setFs(false); });

  function filterBtn() {
    var tb = document.querySelector("main#main div.toolbar");
    if (!tb) return null;
    var bs = tb.querySelectorAll(":scope > button");
    for (var i = 0; i < bs.length; i++) if (/^\s*Filter/i.test(bs[i].textContent || "")) return bs[i];
    return null;
  }

  // ---- sg4: quick filters ZONE / REGION / STATE / RDC above the table (only where the page has the column) ----
  // Uses V2Pulse's own filter: the ?f=[...] link parameter (same as the column funnel; shows as a chip, Clear all works).
  // sg6: MONTH first (the MONTH column is hidden in the table); newest month on top; on opening a page with no MONTH
  // filter the newest month is selected once (choose "All" to see every month).
  var MON = { JAN: 1, FEB: 2, MAR: 3, APR: 4, MAY: 5, JUN: 6, JUL: 7, AUG: 8, SEP: 9, OCT: 10, NOV: 11, DEC: 12 };
  function monKey(v) {
    var s = String(v).toUpperCase(), m = /^([A-Z]{3})[- ]?(\d{2,4})$/.exec(s);
    if (m && MON[m[1]]) { var y = +m[2]; if (y < 100) y += 2000; return y * 100 + MON[m[1]]; }
    return /^\d{6}$/.test(s) ? +s : 0;
  }
  var autoDone = {};
  // a column layout the viewer saved earlier (localStorage pulse.master.cols.<code>) overrides the hidden MONTH column:
  // take MONTH out of it once per browser and page (the dropdown replaces it).
  function dropSavedMonth(c) {
    try {
      // sg11: grid plan page got new month columns - a column layout saved before them would hide them: drop it once
      if (GP_RE.test(c) && !localStorage.getItem("sg-gp-cols42:" + c)) {
        localStorage.setItem("sg-gp-cols42:" + c, "1");
        localStorage.removeItem("pulse.tbl.master." + c);   // sg39: saved column order dropped too (new default layouts)
        if (localStorage.getItem("pulse.master.cols." + c)) { localStorage.removeItem("pulse.master.cols." + c); return true; }
      }
      var k = "pulse.master.cols." + c, done = "sg-mon-hid:" + c;
      if (localStorage.getItem(done)) return false;
      localStorage.setItem(done, "1");
      var a = JSON.parse(localStorage.getItem(k) || "null");
      if (!Array.isArray(a) || a.indexOf("MONTH") < 0) return false;
      localStorage.setItem(k, JSON.stringify(a.filter(function (x) { return x !== "MONTH"; })));
      return true;
    } catch (e) { return false; }
  }
  var SLICERS = [["LEVEL", "LEVEL"], ["GRP_LEVEL", "GROUP BY"], ["MONTH", "MONTH"], ["ZONE", "ZONE"], ["REG", "REGION"], ["STATE", "STATE"], ["RDC", "RDC"], ["HUB_NM", "HUB"], ["ST_STATUS", "ST STATUS"],
                 ["SEG", "SEG"], ["DIV", "DIV"], ["SUB_DIV", "SUB-DIV"], ["SSN", "PRODUCT SSN"], ["CAL_SSN", "CALENDAR SSN"]];
  // sg9: grid plan pages - GAP TYPE dropdown + typed GAP % (sg10) -> one page filter "<pct column> > X":
  //   All = MAX_VS_AVG_PCT (highest of the three %), SALE / DISPLAY / STOCK = that grid's % column. Other grids' columns hidden.
  // sg43: GROUP BY dropdown (all-data grid plan page, column GRP_LEVEL of PULSE.V_RPT_GRID_PLAN_AVG_LVL) in hierarchy order
  var GRP_ORD = ["MAJ CAT", "SUB DIV", "DIV", "TOTAL", "STATE x MAJ CAT", "STATE x SUB DIV", "STATE x DIV", "STATE", "RDC x MAJ CAT", "RDC x SUB DIV", "RDC x DIV", "RDC"];
  var GP_RE = /^(?:dgap-grid-plan-|pln-grid-plan-avg-all$)/i;
  // sg20: ALL-DATA version (every row, months from the current month): same format, no GAP TYPE / GAP % filter, no month
  //   picked on open, MONTH list current month first; no red % (sg21).
  var GPA_RE = /^(?:pln-grid-plan-avg-all|dgap-grid-plan-auto-act-gap)$/i;   // sg44: + AUTO VS ACTUAL SALE GAP (all months, fit, views)   // sg24: MONTH list current month first on BOTH grid plan pages (gap page now also from the current month)
  var GAPT = [["SALE", "SALE_VS_AVG_PCT", "SALE"], ["DISPLAY", "DISP_VS_AVG_PCT", "DISP"], ["STOCK", "STK_VS_AVG_PCT", "STK"]];
  var GP_ALL = "MAX_VS_AVG_PCT", GP_DEF = 25;
  var GAPT_COLS = GAPT.map(function (g) { return g[1]; }).concat([GP_ALL]);
  function gapState(f) {   // -> { type: "" | "SALE" | "DISPLAY" | "STOCK" | "__multi", x: number | null }
    var on = f.filter(function (x) { return GAPT_COLS.indexOf(x.col) >= 0; });
    if (!on.length) return { type: "", x: null };
    if (on.length > 1 || on[0].op !== "gt" || !isFinite(+on[0].value)) return { type: "__multi", x: null };
    var t = ""; GAPT.forEach(function (g) { if (g[1] === on[0].col) t = g[0]; });
    return { type: t, x: +on[0].value };
  }
  function gapType(f) { return gapState(f).type; }
  function gapFilter(type, x) {
    var col = GP_ALL; GAPT.forEach(function (g) { if (g[0] === type) col = g[1]; });
    return { col: col, op: "gt", value: x };
  }
  var VAL_TTL = 10 * 60 * 1000;   // value lists cached per browser tab for 10 min (big Display pages take 2-4 s per list)
  var colsCache = {}, valsCache = {};
  // sg25 (04-Dec): the table's column-heading filter lists (and the Filter dialog's value list) ask
  //   /masters/<code>/values?column=X with no filters, so their counts were for the WHOLE source (e.g. every MAJ_CAT
  //   7,953 on the grid plan page whatever LEVEL / MONTH was picked). On this add-on's pages the request now carries the
  //   page's ?f= filters minus column X (same rule as the sg19 dropdown counts; server masters.py values(filters=)).
  //   The add-on's own full-list calls use the original fetch (fetch0) and stay unfiltered.
  var fetch0 = window.__sgFetch0 || window.fetch; window.__sgFetch0 = fetch0;
  var VALS_PATH_RE = /^\/api\/v1\/masters\/([^\/?#]+)\/values$/;
  function valsFetch(input, init) {
    try {
      if (typeof input === "string") {
        var u = new URL(input, location.href), m = VALS_PATH_RE.exec(u.pathname), c = code();
        if (m && c && decodeURIComponent(m[1]).toLowerCase() === c && !u.searchParams.has("filters")) {
          var col = u.searchParams.get("column");
          var fx = getF().filter(function (x) { return x && x.col !== col; });
          if (fx.length) { u.searchParams.set("filters", JSON.stringify(fx)); input = u.pathname + u.search; }
        }
      }
    } catch (e) { /* leave the request as it was */ }
    var p = fetch0.call(window, input, init);
    return vsortWanted(input) ? p.then(vsortResp) : p;
  }
  // sg54 (08-Dec): on VSORT_RE pages a column-heading filter list whose values are ALL numbers (DELAY DAYS, TAT days,
  //   DROPS, QTY ...), dates / date-times (EXIT DT, G.E) or times (EXIT TIME) is sorted by value, smallest first.
  //   The server sends the 100 most common values by count (0, 1, -1, 2, 3, -2 ...); the same values come back, only in order.
  //   Text lists (vehicle no., status, transporter ...) keep the count order.
  var VSORT_RE = /^scm-(logi-)?vehicle-tat$/;
  var VS_NUM = /^-?\d+(\.\d+)?$/, VS_DATE = /^\d{4}-\d{2}-\d{2}/, VS_TIME = /^\d{2}:\d{2}(:\d{2})?$/;
  function vsortWanted(input) {
    try {
      var pm = /^\/masters\/view\/([^\/?#]+)/.exec(location.pathname);
      if (!pm || !VSORT_RE.test(decodeURIComponent(pm[1]).toLowerCase())) return false;
      var s = typeof input === "string" ? input : (input && input.url) || "";
      return VALS_PATH_RE.test(new URL(s, location.href).pathname);
    } catch (e) { return false; }
  }
  function vsortResp(r) {
    if (!r || !r.ok) return r;
    return r.clone().json().then(function (j) {
      var d = j && j.data;
      if (!Array.isArray(d)) return r;
      // sg56 (08-Dec): server lists empty cells as "(Blanks)" (masters.py values2); keep it last, like Excel.
      var blk = d.filter(function (x) { return x && x.value === "(Blanks)"; });
      d = d.filter(function (x) { return !(x && x.value === "(Blanks)"); });
      if (d.length < 2) { if (!blk.length) return r; j.data = d.concat(blk);
        return new Response(JSON.stringify(j), { status: r.status, statusText: r.statusText, headers: r.headers }); }
      var v = d.map(function (x) { return x && x.value != null ? String(x.value).trim() : ""; });
      var num = v.every(function (s) { return VS_NUM.test(s); });
      var str = !num && (v.every(function (s) { return VS_DATE.test(s); }) || v.every(function (s) { return VS_TIME.test(s); }));
      if (!num && !str) { if (!blk.length) return r; j.data = d.concat(blk);
        return new Response(JSON.stringify(j), { status: r.status, statusText: r.statusText, headers: r.headers }); }
      var ix = d.map(function (x, i) { return i; });
      ix.sort(function (a, b) { return num ? (+v[a]) - (+v[b]) : (v[a] < v[b] ? -1 : v[a] > v[b] ? 1 : 0); });
      j.data = ix.map(function (i) { return d[i]; }).concat(blk);
      return new Response(JSON.stringify(j), { status: r.status, statusText: r.statusText, headers: r.headers });
    }).catch(function () { return r; });
  }
  window.fetch = valsFetch;
  // sg55 (08-Dec): VEHICLE TAT page is one row per DROP since 08-Dec (trip x store/hub), so the KPI cards (built-in,
  //   Masters chunk) count drops: their labels are reworded to say so (text only; values / clicks unchanged).
  //   "Trips dispatched month to date" really is trips (TRIP_CNT = 1 on the first drop of each trip) and keeps its name.
  var KPI_PAGE_RE = /^\/masters\/view\/scm-vehicle-tat\/?$/i;
  var KPI_TXT = [
    ["Trips in transit now", "Drops in transit now"],
    ["Late in transit now", "Late drops in transit now"],
    [" of trips in transit", " of drops in transit"],
    ["No SAP gate entry yet at every drop", "Store / hub not reached yet (SAP G.E or GPS)"],
    ["On-time delivery % month to date", "On-time drops % month to date"],
    ["Last drop gate entry by EXP DEL date", "Drop reached by its own EXP DEL date"],
    ["Delivered this month (exits from 1st)", "Drops delivered this month (exits from 1st)"],
    ["Delivered: ", "Delivered drops: "],
    ["Avg transit: ", "Avg transit per drop: "]
  ];
  function kpiRelabel() {
    if (!KPI_PAGE_RE.test(location.pathname) || !document.body) return;
    var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
      acceptNode: function (n) {
        var p = n.parentElement;
        if (!p || p.closest("table, input, textarea, select, #sg-bar, #sg-sl")) return NodeFilter.FILTER_REJECT;
        return /transit|Delivered|delivery|gate entry/.test(n.nodeValue) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP;
      }
    }), n, todo = [];
    while ((n = w.nextNode())) todo.push(n);
    todo.forEach(function (t) {
      var s = t.nodeValue, o = s;
      KPI_TXT.forEach(function (p) { if (s.indexOf(p[0]) >= 0) s = s.split(p[0]).join(p[1]); });
      if (s !== o) t.nodeValue = s;
    });
  }
  // the app caches each value list 5 min under a key without the filters -> drop those lists when ?f= changes
  var qClient = null, lastFv = null;
  function findQC() {
    if (qClient) return qClient;
    var el = document.getElementById("root"), k = el && Object.keys(el).filter(function (x) { return x.indexOf("__reactContainer$") === 0; })[0];
    var stack = k && el[k] ? [el[k]] : [], n = 0;
    while (stack.length && n++ < 5000) {
      var fb = stack.pop(), p = fb && fb.memoizedProps;
      if (p && p.client && typeof p.client.removeQueries === "function") return (qClient = p.client);
      if (fb && fb.sibling) stack.push(fb.sibling);
      if (fb && fb.child) stack.push(fb.child);
    }
    return null;
  }
  function dropVals(c) {
    var fv = c ? c + "|" + JSON.stringify(getF()) : null;
    if (fv === lastFv) return;
    var first = lastFv === null; lastFv = fv;
    if (first && !c) return;
    try { var qc = findQC(); if (qc) qc.removeQueries({ queryKey: ["master-values"] }); } catch (e) { /* ignore */ }
  }
  // ---- sg34: shared column views (grid plan pages) ----
  function jsonH() {
    var ck = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/);
    return { Accept: "application/json", "Content-Type": "application/json", "X-CSRF-Token": ck ? decodeURIComponent(ck[1]) : "" };
  }
  function openCols(c) {   // the columns open now: the viewer's saved layout, else the page definition
    try { var a = JSON.parse(localStorage.getItem("pulse.master.cols." + c) || "null"); if (Array.isArray(a) && a.length) return Promise.resolve(a); } catch (e) { /* ignore */ }
    return api("/api/v1/masters/" + encodeURIComponent(c)).then(function (j) {
      var d = j && (j.data || j);
      return ((d && d.columns) || []).filter(function (x) { return !x.hidden; }).map(function (x) { return x.name; });
    });
  }
  // sg52: a view keeps its own column order - V2Pulse shows picked columns in page order, but its table keeps a
  // per-browser order in pulse.tbl.master.<code> (drag to reorder); write the view's order there.
  function setOrder(c, cols) {
    var k = "pulse.tbl.master." + c, t = {};
    try { t = JSON.parse(localStorage.getItem(k) || "{}") || {}; } catch (e) { t = {}; }
    var same = Array.isArray(t.order) && t.order.join("|") === cols.join("|");
    t.order = cols.slice(); if (!Array.isArray(t.hidden)) t.hidden = []; if (!t.widths) t.widths = {}; if (t.filters === undefined) t.filters = true;
    try { localStorage.setItem(k, JSON.stringify(t)); } catch (e) { /* ignore */ }
    return !same;
  }
  function addViews(row, c) {
    var base = "/api/v1/masters/" + encodeURIComponent(c) + "/views", views = [];
    var sel = document.createElement("select"); sel.className = "sg-views"; sel.title = "Saved column views - shared with everyone who opens this page";
    var add = document.createElement("button"); add.type = "button"; add.className = "btn sg-clr"; add.textContent = "Create view";
    add.title = "Save the columns open now as a view everyone can pick";
    var del = document.createElement("button"); del.type = "button"; del.className = "btn sg-clr"; del.textContent = "Delete view"; del.style.display = "none";
    function pick() { return views.filter(function (v) { return String(v.id) === sel.value; })[0]; }
    function upd() { var v = pick(); del.style.display = v && v.mine ? "" : "none"; }
    function fill() {
      api(base).then(function (j) {
        views = (j && j.data) || [];
        var cur = localStorage.getItem("sg-view:" + c) || "";
        // sg53: nothing picked and no own layout -> show the "00." (all columns) view as the one in use (same columns as the page default)
        if (!views.some(function (v) { return String(v.id) === cur; }) && !localStorage.getItem("pulse.master.cols." + c)) {
          var dv = views.filter(function (v) { return /^00\./.test(v.name); })[0]; if (dv) cur = String(dv.id);
        }
        sel.innerHTML = "";
        // sg46: no "Views (N)" / "Default columns" entries (user 07-Dec); a hidden placeholder only when no view is applied
        if (!views.some(function (v) { return String(v.id) === cur; })) {
          var o0 = document.createElement("option"); o0.value = ""; o0.textContent = views.length ? "Select view" : "No views";
          o0.hidden = true; o0.selected = true; sel.appendChild(o0);
        }
        views.forEach(function (v) {
          var o = document.createElement("option"); o.value = String(v.id);
          o.textContent = v.name + " (" + v.columns.length + " cols" + (v.by ? " · " + v.by : "") + ")";
          if (String(v.id) === cur) o.selected = true;
          sel.appendChild(o);
        });
        var cv = views.filter(function (v) { return String(v.id) === cur; })[0];   // sg52
        if (cv && setOrder(c, cv.columns) && sessionStorage.getItem("sg-vord:" + c) !== cur) { sessionStorage.setItem("sg-vord:" + c, cur); location.reload(); return; }
        upd();
      });
    }
    sel.addEventListener("change", function () {
      if (sel.value === "__def") { localStorage.removeItem("pulse.tbl.master." + c); localStorage.removeItem("pulse.master.cols." + c); localStorage.removeItem("sg-view:" + c); location.reload(); return; }
      var v = pick(); upd();
      if (!v) return;
      localStorage.setItem("pulse.master.cols." + c, JSON.stringify(v.columns));
      setOrder(c, v.columns);   // sg52
      localStorage.setItem("sg-view:" + c, String(v.id));
      location.reload();
    });
    add.addEventListener("click", function () {
      openCols(c).then(function (cols) {
        if (!cols.length) { window.alert("No columns are open."); return; }
        var v = pick(), name = window.prompt("Name for this view (" + cols.length + " columns open now).\nEveryone who opens this page can pick it.", v && v.mine ? v.name : "");
        if (name === null || !name.trim()) return;
        fetch0(base, { method: "POST", credentials: "include", headers: jsonH(), body: JSON.stringify({ name: name.trim(), columns: cols }) })
          .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
          .then(function (x) {
            if (!x.ok) { window.alert((x.j && (x.j.detail || x.j.message)) || "Could not save the view."); return; }
            localStorage.setItem("sg-view:" + c, String(x.j.data.id)); fill();
          });
      });
    });
    del.addEventListener("click", function () {
      var v = pick();
      if (!v || !window.confirm("Delete the view '" + v.name + "' for everyone?")) return;
      fetch0(base + "/" + v.id, { method: "DELETE", credentials: "include", headers: jsonH() }).then(function () {
        localStorage.removeItem("sg-view:" + c); fill();
      });
    });
    row.appendChild(sel); row.appendChild(add); row.appendChild(del);
    fill();
  }
  function api(url) {
    return fetch0(url, { credentials: "include", headers: { Accept: "application/json" } }).then(function (r) { return r.ok ? r.json() : null; });
  }
  function loadCols(c) {
    if (colsCache[c] !== undefined) return;
    colsCache[c] = null;
    api("/api/v1/masters/" + encodeURIComponent(c)).then(function (d) {
      var m = d && (d.data || d), have = {};
      ((m && m.columns) || []).forEach(function (x) { have[x.name] = 1; });
      colsCache[c] = SLICERS.filter(function (s) { return have[s[0]] && !(GP_RE.test(c) && s[0] === "SSN"); });   // sg38: no PRODUCT SSN dropdown on grid plan pages
      if (GP_RE.test(c) && !GPA_RE.test(c) && have[GP_ALL]) {
        var at = colsCache[c].findIndex(function (s) { return s[0] === "MONTH"; }) + 1;
        colsCache[c].splice(at, 0, ["__GAPTYPE", "GAP TYPE"], ["__GAPPCT", "GAP % (ABOVE)"]);
        valsCache[c + "|__GAPTYPE"] = GAPT.map(function (g) { return { value: g[0] }; });
      }
      colsCache[c].forEach(function (s) {
        if (s[0].indexOf("__") === 0) return;
        var k = c + "|" + s[0], sk = "sg-vals2:" + k;
        try {
          var hit = JSON.parse(sessionStorage.getItem(sk) || "null");
          if (hit && Date.now() - hit.t < VAL_TTL) { valsCache[k] = hit.v; return; }
        } catch (e) { /* storage blocked: load from the server */ }
        api("/api/v1/masters/" + encodeURIComponent(c) + "/values?column=" + encodeURIComponent(s[0])).then(function (v) {
          valsCache[k] = ((v && v.data) || []).filter(function (x) { return x && x.value !== null && x.value !== ""; })
            .sort(s[0] === "GRP_LEVEL" ? function (a, b) { return GRP_ORD.indexOf(String(a.value)) - GRP_ORD.indexOf(String(b.value)); } : s[0] === "MONTH" ? (GP_RE.test(c) ? function (a, b) { return monKey(a.value) - monKey(b.value); } : function (a, b) { return monKey(b.value) - monKey(a.value); })
                  : function (a, b) { return String(a.value).localeCompare(String(b.value), undefined, { numeric: true }); });
          try { sessionStorage.setItem(sk, JSON.stringify({ t: Date.now(), v: valsCache[k] })); } catch (e) { /* ignore */ }
          sched();
        }).catch(function () { valsCache[k] = []; });
      });
      sched();
    }).catch(function () { colsCache[c] = []; });
  }
  // sg19: counts of one dropdown under the page's OTHER filters (its own filter left out, so you can still switch value).
  //   -> null = no other filter (use the full list's counts), undefined = loading, { __k, m: {value: count} } = filtered.
  var facetCache = {};
  function facetCounts(c, col, f) {
    var fx = f.filter(function (x) { return x.col !== col; });
    if (!fx.length) return null;
    var fs = JSON.stringify(fx), k = c + "|" + col + "|" + fs;
    if (k in facetCache) return facetCache[k] === "ERR" ? null : facetCache[k] || undefined;
    facetCache[k] = null;
    api("/api/v1/masters/" + encodeURIComponent(c) + "/values?column=" + encodeURIComponent(col) + "&filters=" + encodeURIComponent(fs))
      .then(function (v) {
        if (!v || !Array.isArray(v.data)) { facetCache[k] = "ERR"; sched(); return; }   // refused / rate limit -> full-list counts
        var m = {}; v.data.forEach(function (x) { if (x && x.value != null) m[String(x.value)] = x.count; });
        facetCache[k] = { __k: fs, m: m, full: v.data.length < 100 }; sched();   // 100 = server cap: a value past it is unknown, not 0
      }).catch(function () { facetCache[k] = "ERR"; sched(); });
    return undefined;
  }
  // ---- sg47: AUTO VS ACTUAL SALE GAP page - GAP filter (user 07-Dec): GAP ON (ACT/AUTO % Q or V) -> CONDITION
  //   (ABOVE / BELOW / BETWEEN) -> typed % (BETWEEN: from and to). Values are whole % (42 = +42 %, -10 = -10 %).
  //   Sets page filters ACT_AUTO_PCT_x gt X / lt X / gte A + lte B (server has no "between"). Enter or leaving a box applies.
  var AG_RE = /^dgap-grid-plan-auto-act-gap$/i;
  var AG_ON = [["ACT_AUTO_PCT_Q", "ACT/AUTO % Q"], ["ACT_AUTO_PCT_V", "ACT/AUTO % V"]];
  var AG_COLS = AG_ON.map(function (a) { return a[0]; });
  var AG_OPS = ["gt", "gte", "lt", "lte"];
  function agIs(x) { return x && AG_COLS.indexOf(x.col) >= 0 && AG_OPS.indexOf(x.op) >= 0; }
  function agState(f) {   // -> { col, cond: "" | "above" | "below" | "between", a, b }
    var on = f.filter(agIs);
    if (!on.length) return { col: "", cond: "", a: "", b: "" };
    var col = on[0].col, mine = on.filter(function (x) { return x.col === col; });
    if (on.some(function (x) { return x.col !== col; })) col = "__all";   // sg49: same condition on Q and V = "All"
    var lo = mine.filter(function (x) { return x.op === "gt" || x.op === "gte"; })[0];
    var hi = mine.filter(function (x) { return x.op === "lt" || x.op === "lte"; })[0];
    if (lo && hi) return { col: col, cond: "between", a: String(lo.value), b: String(hi.value) };
    if (lo) return { col: col, cond: "above", a: String(lo.value), b: "" };
    return { col: col, cond: "below", a: String(hi.value), b: "" };
  }
  function addActGap(row, before) {
    var wrap = document.createElement("span"); wrap.className = "sg-ag";
    wrap.innerHTML =
      '<label title="Which % to look at for the gap. All = Q % and V % must both meet the condition"><span>GAP ON</span><select class="sg-ag-on"><option value="">Select</option><option value="__all">All (Q and V)</option></select></label>' +
      '<label title="ABOVE = more than the %, BELOW = less than the %, BETWEEN = from .. to (both included)"><span>CONDITION</span>' +
      '<select class="sg-ag-cond"><option value="above">Above</option><option value="below">Below</option><option value="between">Between</option></select></label>' +
      '<label title="Whole %: 30 = +30 %, -20 = -20 %. Press Enter."><span class="sg-ag-l1">GAP %</span><input type="number" step="any" class="sg-agp sg-ag-a" placeholder="e.g. 30"></label>' +
      '<label class="sg-ag-to" title="Upper % (included). Press Enter."><span>TO %</span><input type="number" step="any" class="sg-agp sg-ag-b" placeholder="e.g. 50"></label>';
    var on = wrap.querySelector(".sg-ag-on");
    AG_ON.forEach(function (a) { var o = document.createElement("option"); o.value = a[0]; o.textContent = a[1]; on.appendChild(o); });
    var cond = wrap.querySelector(".sg-ag-cond"), ia = wrap.querySelector(".sg-ag-a"), ib = wrap.querySelector(".sg-ag-b");
    function apply() {
      var col = on.value, cd = cond.value, a = parseFloat(ia.value), b = parseFloat(ib.value);
      var rest = getF().filter(function (x) { return !agIs(x); }), add = [];
      if (col) {
        if (cd === "between" ? !isFinite(a) || !isFinite(b) : !isFinite(a)) { agShow(wrap, cd); return; }   // wait for the number(s)
        (col === "__all" ? AG_COLS : [col]).forEach(function (cc) {   // sg49: All = Q and V
          if (cd === "between") add.push({ col: cc, op: "gte", value: Math.min(a, b) }, { col: cc, op: "lte", value: Math.max(a, b) });
          else add.push({ col: cc, op: cd === "above" ? "gt" : "lt", value: a });
        });
      }
      var now = getF().filter(agIs);
      if (JSON.stringify(now) === JSON.stringify(add)) { agShow(wrap, cd); return; }
      setF(rest.concat(add));
    }
    on.addEventListener("change", function () { if (on.value && !ia.value) { agShow(wrap, cond.value); ia.focus(); } apply(); });
    cond.addEventListener("change", function () { agShow(wrap, cond.value); if (on.value) apply(); });
    [ia, ib].forEach(function (inp) {
      inp.addEventListener("keydown", function (ev) { if (ev.key === "Enter") { ev.preventDefault(); apply(); } });
      inp.addEventListener("change", apply);
    });
    row.insertBefore(wrap, before);
    agShow(wrap, "above");
  }
  function agShow(wrap, cd) {
    wrap.querySelector(".sg-ag-to").style.display = cd === "between" ? "" : "none";
    wrap.querySelector(".sg-ag-l1").textContent = cd === "between" ? "FROM %" : "GAP %";
  }
  function agSync(row) {   // URL -> controls (back / forward, chip removed, Clear all)
    var wrap = row.querySelector(".sg-ag"); if (!wrap) return;
    var st = agState(getF()), on = wrap.querySelector(".sg-ag-on"), cond = wrap.querySelector(".sg-ag-cond");
    var ia = wrap.querySelector(".sg-ag-a"), ib = wrap.querySelector(".sg-ag-b"), act = document.activeElement;
    var sig = JSON.stringify(st);
    if (wrap.getAttribute("data-sig") === sig) return;
    wrap.setAttribute("data-sig", sig);
    on.value = st.col;
    if (st.cond) { cond.value = st.cond; if (act !== ia) ia.value = st.a; if (act !== ib) ib.value = st.b; }
    else if (wrap.getAttribute("data-was")) { cond.value = "above"; ia.value = ""; ib.value = ""; }   // filter cleared -> boxes empty
    wrap.setAttribute("data-was", st.col ? "1" : "");
    agShow(wrap, cond.value);
    [on, cond, ia, ib].forEach(function (el) { el.classList.toggle("sg-act", !!st.col); });
  }
  function getF() {
    try { var f = new URL(location.href).searchParams.get("f"); var a = f ? JSON.parse(f) : []; return Array.isArray(a) ? a : []; } catch (e) { return []; }
  }
  function setF(arr) {
    var u = new URL(location.href);
    if (arr.length) u.searchParams.set("f", JSON.stringify(arr)); else u.searchParams.delete("f");
    u.searchParams.delete("page");
    history.pushState(history.state, "", u.toString());
    try { window.dispatchEvent(new PopStateEvent("popstate", { state: history.state })); } catch (e) { location.href = u.toString(); }
  }
  function slicerRow(c) {
    var row = document.getElementById("sg-sl"), cols = colsCache[c];
    var tb = document.querySelector("main#main div.toolbar");
    if (!cols || !cols.length || !tb) { if (row) row.remove(); return; }
    if (!row || row.nextElementSibling !== tb || row.getAttribute("data-code") !== c) {
      if (row) row.remove();
      row = document.createElement("div");
      row.id = "sg-sl"; row.setAttribute("data-code", c);
      cols.forEach(function (s) {
        var lab = document.createElement("label");
        if (s[0] === "__GAPPCT") {   // sg10: typed GAP % - Enter / leaving the box applies it; empty or not a number = 25
          lab.innerHTML = '<span></span><input type="number" step="any" class="sg-pct">';
          lab.firstChild.textContent = s[1];
          lab.title = "Rows where the % vs average is ABOVE this value (e.g. 25 = more than +25 %). Type and press Enter.";
          var inp = lab.lastChild, apply = function () {
            var x = parseFloat(inp.value); if (!isFinite(x)) x = GP_DEF;
            var f0 = getF(), st = gapState(f0);
            if (st.x === x && st.type !== "__multi") { inp.value = x; return; }
            var ga = f0.filter(function (y) { return GAPT_COLS.indexOf(y.col) < 0; });
            ga.push(gapFilter(st.type === "__multi" ? "" : st.type, x));
            setF(ga);
          };
          inp.addEventListener("keydown", function (ev) { if (ev.key === "Enter") { ev.preventDefault(); apply(); } });
          inp.addEventListener("change", apply);
          row.appendChild(lab);
          return;
        }
        lab.innerHTML = "<span></span><select></select>";
        lab.firstChild.textContent = s[1];
        lab.lastChild.setAttribute("data-col", s[0]);
        lab.lastChild.addEventListener("change", function (ev) {
          var col = ev.target.getAttribute("data-col"), val = ev.target.value;
          if (val === "__multi") return;
          if (col === "__GAPTYPE") {
            var f1 = getF(), x1 = gapState(f1).x;
            var ga = f1.filter(function (x) { return GAPT_COLS.indexOf(x.col) < 0; });
            ga.push(gapFilter(val, x1 === null ? GP_DEF : x1));
            setF(ga); return;
          }
          var arr = getF().filter(function (x) { return x.col !== col; });
          if (val !== "") arr.push({ col: col, op: "in", value: [val] });
          setF(arr);
        });
        row.appendChild(lab);
      });
      var clr = document.createElement("button");
      clr.type = "button"; clr.className = "btn sg-clr"; clr.textContent = "Clear";
      clr.title = "Clear the filters above (other column filters stay)";
      clr.addEventListener("click", function () {
        var gp = GP_RE.test(c), f2 = getF(), x2 = gapState(f2).x;
        var names = cols.map(function (s) { return s[0]; }).concat(gp ? GAPT_COLS : []);
        var left = f2.filter(function (x) { return names.indexOf(x.col) < 0 && !(AG_RE.test(c) && agIs(x)); });   // sg47
        if (gp && colsCache[c].some(function (s) { return s[0] === "__GAPPCT"; })) left.push(gapFilter("", x2 === null ? GP_DEF : x2));   // keep the typed %, GAP TYPE back to All
        setF(left);
      });
      row.appendChild(clr);
      if (AG_RE.test(c)) addActGap(row, clr);   // sg47: GAP ON / CONDITION / % before Clear
      // sg17: grid plan pages - the units beside the dropdowns (user 03-Dec: "values in lakhs and qty in thousands ... side of filter drop down box")
      if (GP_RE.test(c)) { var un = document.createElement("span"); un.className = "sg-unit"; un.textContent = "Values in lakhs · Qty in thousands"; row.appendChild(un); }
      if (GPA_RE.test(c)) addViews(row, c);   // sg34; sg39: views only on the all-data page (user: GAP page no views)
      tb.insertAdjacentElement("beforebegin", row);
    }
    var f = getF(), any = false;
    var mv = valsCache[c + "|MONTH"];
    if (!autoDone[c] && mv) {
      autoDone[c] = true;
      if (dropSavedMonth(c)) { location.reload(); return; }
      var lvAdd = false, has = function (n) { return (colsCache[c] || []).some(function (s) { return s[0] === n; }); };
      if (GP_RE.test(c)) {   // sg9/sg10: grid plan pages open on MRST and GAP % above 25 (All grids)
        if (has("LEVEL") && !f.some(function (x) { return x.col === "LEVEL"; })) { f.push({ col: "LEVEL", op: "in", value: ["MRST"] }); lvAdd = true; }
        if (has("__GAPPCT") && gapState(f).type !== "__multi" && gapState(f).x === null) { f.push(gapFilter("", GP_DEF)); lvAdd = true; }
      }
      var autoMon = !GPA_RE.test(c) && mv.length && !f.some(function (x) { return x.col === "MONTH"; });
      if (lvAdd && !autoMon) {
        var u0 = new URL(location.href);
        u0.searchParams.set("f", JSON.stringify(f)); u0.searchParams.delete("page");
        history.replaceState(history.state, "", u0.toString());
        try { window.dispatchEvent(new PopStateEvent("popstate", { state: history.state })); } catch (e) { /* ignore */ }
      }
      if (autoMon) {
        var u = new URL(location.href);
        var pick = mv[0];
        if (/^dgap-grid-plan-/.test(c)) {   // sg9: plan pages run a year ahead - open on the current month when it is there
          var now = new Date(), ym = now.getFullYear() * 100 + now.getMonth() + 1;
          mv.some(function (x) { if (monKey(x.value) === ym) { pick = x; return true; } return false; });
        }
        f.push({ col: "MONTH", op: "in", value: [String(pick.value)] });
        u.searchParams.set("f", JSON.stringify(f)); u.searchParams.delete("page");
        history.replaceState(history.state, "", u.toString());
        try { window.dispatchEvent(new PopStateEvent("popstate", { state: history.state })); } catch (e) { /* ignore */ }
      }
    }
    if (AG_RE.test(c)) agSync(row);   // sg47
    var pin = row.querySelector("input.sg-pct");
    if (pin && document.activeElement !== pin) {
      var gx = gapState(f).x, gv = gx === null ? "" : String(gx);
      if (pin.value !== gv) pin.value = gv;
      pin.classList.toggle("sg-act", gx !== null);
    }
    var sels = row.querySelectorAll("select[data-col]");   // sg45: never the Views list (it was reset to "loading...")
    for (var i = 0; i < sels.length; i++) {
      var sel = sels[i], col = sel.getAttribute("data-col"), vals = valsCache[c + "|" + col];
      var cur = f.filter(function (x) { return x.col === col; })[0], want = "", multi = "";
      if (col === "__GAPTYPE") { cur = null; want = gapType(f); if (want === "__multi") multi = "(column filter)"; if (want) any = true; }
      if (cur) {
        if (cur.op === "in" && Array.isArray(cur.value) && cur.value.length === 1) want = String(cur.value[0]);
        else { want = "__multi"; multi = cur.op === "in" && Array.isArray(cur.value) ? "(" + cur.value.length + " selected)" : "(column filter)"; }
        any = true;
      }
      // sg19: the (count) beside each option follows the OTHER filters on the page (user 03-Dec: "make the counts follow the
      //   filters"); a value the current filters leave empty shows (0). Needs the server's values?filters= (masters.py 03-Dec).
      var fc = col === "__GAPTYPE" ? null : facetCounts(c, col, f);
      var sig = (vals ? vals.length : -1) + "|" + want + "|" + multi + "|" + (fc === undefined ? "-" : fc ? fc.__k : "all");
      if (sel.getAttribute("data-sig") !== sig) {
        sel.setAttribute("data-sig", sig);
        var html = '<option value="">' + (vals ? "All" : "loading...") + "</option>";
        if (want === "__multi") html += '<option value="__multi"></option>';
        sel.innerHTML = html;
        if (want === "__multi") sel.options[1].textContent = multi;
        (vals || []).forEach(function (v) {
          var o = document.createElement("option");
          o.value = String(v.value);
          var n = fc ? (String(v.value) in fc.m ? fc.m[String(v.value)] : fc.full ? 0 : null) : fc === undefined ? null : v.count;
          o.textContent = v.value + (n != null ? "  (" + Number(n).toLocaleString("en-IN") + ")" : "");
          if (fc && n === 0) o.className = "sg-zero";
          sel.appendChild(o);
        });
        if (want && want !== "__multi" && !(vals || []).some(function (v) { return String(v.value) === want; })) {
          var o2 = document.createElement("option"); o2.value = want; o2.textContent = want; sel.appendChild(o2);
        }
        sel.value = want;
      } else if (sel.value !== want) sel.value = want;
      sel.classList.toggle("sg-act", !!want);
    }
    row.querySelector(".sg-clr").style.visibility = any ? "visible" : "hidden";
  }

  // sg5: on the all-gap pages colour every "... %" / "... PCT" value red ourselves (pulse-dgapfmt.js reads a heading that
  // starts with "GAP" as a status column, so "GAP %" was never coloured; "ACH PCT" has no "%" at all)
  var PCT_RE = /%|\bPCT\b/i, SKIP_RE = /THRESHOLD/i;
  function heading(th) {
    var t = (th.getAttribute("title") || "").replace(/\s+-\s+drag to move.*$/i, "").trim();
    return t || (th.textContent || "").replace(/\s+/g, " ").trim();
  }
  function redCols(on) {
    var ts = document.querySelectorAll("main#main table.data");
    for (var i = 0; i < ts.length; i++) {
      var t = ts[i], hr = t.tHead && t.tHead.rows[t.tHead.rows.length - 1];
      if (!hr) continue;
      var idx = [];
      for (var h = 0; h < hr.cells.length; h++) { var x = heading(hr.cells[h]); if (on && PCT_RE.test(x) && !SKIP_RE.test(x)) idx.push(h); }
      var rows = t.tBodies.length ? t.tBodies[0].rows : [];
      for (var r = 0; r < rows.length; r++) for (var c = 0; c < rows[r].cells.length; c++) {
        var td = rows[r].cells[c], want = idx.indexOf(c) >= 0 && /\d/.test(td.textContent || "");
        if (td.classList.contains("sg-red") !== want) td.classList.toggle("sg-red", want);
      }
    }
  }

  // sg9: GAP TYPE chosen -> hide the other two grids' columns (+ GAP COUNT) in the table
  // sg13: also plan-report style headings with underscores (BGT_SALE_Q, BGT_CL_ST_STK_Q, BGT_CL_STK_V)
  var GRID_RE = /(?:^|[\s_])(SALE|DISP|STK)(?=[\s_]|$)/i;
  // sg13: LEVEL = MRDC (company rows) -> ST_CD / ST_NM columns hidden; sg14: + STATE / RDC_CD (always CO there)
  var STCOL_RE = /^(ST[ _]?(CD|NM|CODE|NAME)|STORE[ _](CODE|NAME)|STATE|RDC([ _]CD)?)$/i;
  // sg10: and every "... VS AVG PCT" value above the typed GAP % is red (the gap cells)
  // sg11: month columns "SALE M01".."STK M15" (plan qty of the 1st..15th plan month, the months behind the AVG) are shown
  //   as "SALE OCT-26" etc. from the page's own MONTH list (oldest first); positions beyond the months in the data are hidden.
  var MPOS_RE = /^(SALE|DISP|STK) M(\d{2})$/i;
  function monthsAsc(c) {
    var mv = valsCache[c + "|MONTH"];
    return mv ? mv.map(function (v) { return String(v.value); }).sort(function (a, b) { return monKey(a) - monKey(b); }) : null;
  }
  function relabel(th, text) {
    var w = document.createTreeWalker(th, NodeFilter.SHOW_TEXT), n;
    while ((n = w.nextNode())) {
      var s = n.nodeValue.trim();
      if (s && (MPOS_RE.test(s) || /^(SALE|DISP|STK) [A-Z]{3}-\d{2}$/i.test(s))) { if (s !== text) n.nodeValue = text; return; }
    }
  }
  // sg48: gap filter on -> every value of the chosen % column (ACT/AUTO Q % or V %) red (user 07-Dec)
  function agPaint(c) {
    var st = c && AG_RE.test(c) ? agState(getF()) : { col: "" }, want = [];
    AG_ON.forEach(function (a) { if (a[0] === st.col || st.col === "__all") want.push(a[1].replace(/^ACT\/AUTO % (Q|V)$/, "ACT/AUTO $1 %")); });
    var ts = document.querySelectorAll("main#main table.data");
    for (var i = 0; i < ts.length; i++) {
      var t = ts[i], hr = t.tHead && t.tHead.rows[t.tHead.rows.length - 1], idx = [];
      if (!hr) continue;
      var gcol = [];   // sg50: ACT-AUTO Q/V + ACT/AUTO Q/V % - red below AUTO, green above (always, this page only)
      if (c && AG_RE.test(c)) for (var h2 = 0; h2 < hr.cells.length; h2++) {
        var hn = heading(hr.cells[h2]).replace(/[​­]/g, "").replace(/\s+/g, " ").toUpperCase();
        if (/^ACT[-\/]AUTO [QV]( %)?$/.test(hn)) gcol.push(h2);
      }
      if (want.length) for (var h = 0; h < hr.cells.length; h++) {
        if (want.indexOf(heading(hr.cells[h]).replace(/[​­]/g, "").replace(/\s+/g, " ").toUpperCase()) >= 0) idx.push(h);
      }
      var rows = t.tBodies.length ? t.tBodies[0].rows : [];
      for (var r = 0; r < rows.length; r++) for (var k = 0; k < rows[r].cells.length; k++) {
        var td = rows[r].cells[k], on = idx.indexOf(k) >= 0 && /\d/.test(td.textContent || "");
        if (td.classList.contains("sg-agr") !== on) td.classList.toggle("sg-agr", on);
        var sgn = 0;
        if (gcol.indexOf(k) >= 0) { var nv = parseFloat((td.textContent || "").replace(/[,%\s]/g, "")); if (isFinite(nv) && Math.abs(nv) >= 0.005) sgn = nv < 0 ? -1 : 1; }
        if (td.classList.contains("sg-neg") !== (sgn < 0)) td.classList.toggle("sg-neg", sgn < 0);
        if (td.classList.contains("sg-pos") !== (sgn > 0)) td.classList.toggle("sg-pos", sgn > 0);
      }
    }
  }
  function gridCols(c) {
    var gp = !!(c && GP_RE.test(c)), st = gp ? gapState(getF()) : { type: "", x: null }, t0 = st.type, keep = "";
    // sg21: all-data page - no red (user 03-Dec: "remove the red from the all data report"); st.x stays null -> no sg-gp cells
    GAPT.forEach(function (g) { if (g[0] === t0) keep = g[2]; });
    var mons = gp ? monthsAsc(c) : null;
    var mrdc = gp && getF().some(function (f) { var v = [].concat(f.value); return f.col === "LEVEL" && v.length === 1 && String(v[0]).toUpperCase() === "MRDC"; });
    var ts = document.querySelectorAll("main#main table.data");
    for (var i = 0; i < ts.length; i++) {
      var t = ts[i], hr = t.tHead && t.tHead.rows[t.tHead.rows.length - 1];
      if (!hr) continue;
      var hide = [], pct = [], pcs = [], gpa = gp && GPA_RE.test(c);
      for (var h = 0; h < hr.cells.length; h++) {
        var th = hr.cells[h], x = heading(th), m = GRID_RE.exec(x);
        var mp = th.getAttribute("data-sg-pos") || (MPOS_RE.exec(x) || [])[2];
        if (gp && mp) {
          th.setAttribute("data-sg-pos", mp);
          var gname = th.getAttribute("data-sg-grid") || MPOS_RE.exec(x)[1].toUpperCase();
          th.setAttribute("data-sg-grid", gname);
          if (mons && +mp > mons.length) hide.push(h);
          else if (mons) relabel(th, gname + " " + mons[+mp - 1].replace(/-(\d{2})(\d{2})$/, "-$2"));
        }
        if (keep && ((m && m[1].toUpperCase() !== keep) || /^GAP COUNT$/i.test(x))) hide.push(h);
        if (gp && st.x !== null && /VS[ _]AVG[ _](PCT|%)/i.test(x)) pct.push(h);   // sg15: labels now "SALE VS AVG %"
        if (mrdc && STCOL_RE.test(x)) hide.push(h);
        if (gpa && /VS[ _]AVG[ _](PCT|%)|AUTO\/BGT.*%/i.test(x)) pcs.push(h);   // sg22: % sign like the gap page (there pulse-dgapfmt.js adds it); sg36: + AUTO/BGT Q % / V %
      }
      var all = [];
      for (var a = 0; a < t.tHead.rows.length; a++) if (t.tHead.rows[a].cells.length === hr.cells.length) all.push(t.tHead.rows[a]);
      var nh = all.length, body = t.tBodies.length ? t.tBodies[0].rows : [];
      for (var r = 0; r < body.length; r++) all.push(body[r]);
      for (var k = 0; k < all.length; k++) for (var q = 0; q < all[k].cells.length; q++) {
        var cell = all[k].cells[q], w = hide.indexOf(q) >= 0;
        if (cell.classList.contains("sg-hid") !== w) cell.classList.toggle("sg-hid", w);
        if (k < nh) continue;
        var v = pct.indexOf(q) >= 0 ? parseFloat(String(cell.textContent || "").replace(/[^0-9.\-]/g, "")) : NaN;
        var red = isFinite(v) && v > st.x;
        if (cell.classList.contains("sg-gp") !== red) cell.classList.toggle("sg-gp", red);
        var ps = pcs.indexOf(q) >= 0 && /\d/.test(cell.textContent || "") && !/%\s*$/.test(cell.textContent || "");
        if (cell.classList.contains("sg-pcts") !== ps) cell.classList.toggle("sg-pcts", ps);
      }
    }
  }

  // sg22: FIT TO SCREEN / SHOW WIDE TABLE on the all-data grid plan page (user 03-Dec: "show wide table format is not implemented
  //   yet?") - same toggle, look and remembered choice (localStorage dgapFit) as pulse-dgapfmt.js gives the dgap-* pages
  //   (that add-on only runs on dgap-* codes, so it never reached pln-grid-plan-avg-all). Own ids / classes: no clash.
  var FIT_KEY = "dgapFit", FS_MAX = 12, FS_MIN = 10, FS_STEP = 0.5, fitOn = null;
  var FIT_CSS =
    "html.sg-fit table.data{width:100% !important}" +
    "html.sg-fit table.data th{white-space:normal !important;overflow-wrap:break-word;word-break:normal;line-height:1.15;" +
      "padding:4px 5px !important;vertical-align:bottom;font-size:calc(var(--sg-fs,12px) - 0.5px) !important}" +
    "html.sg-fit table.data th button{white-space:normal !important;text-align:inherit}" +
    "html.sg-fit table.data th *{white-space:normal !important}" +   // sg35: inner spans wrap too
    "html.sg-fit table.data th[style*='min-width: 200px'],html.sg-fit table.data th[style*='min-width: 160px']{min-width:110px !important}" +
    // sg23: the row height follows S / M / L (V2Pulse's compact / normal / comfy) - only the sides stay narrow so it still fits
    "html.sg-fit table.data td{padding:5px 5px !important;font-size:var(--sg-fs,12px) !important}" +
    "html.sg-fit table.data.compact td{padding:2px 5px !important}" +
    "html.sg-fit table.data.comfy td{padding:9px 5px !important}" +
    "html.sg-fit table.data td.sg-wrap{white-space:normal !important;overflow-wrap:break-word}" +
    "#sg-fit-btn{position:fixed;right:84px;bottom:18px;z-index:9999;font:600 12px system-ui,sans-serif;padding:6px 10px;" +
      "border-radius:6px;border:1px solid var(--border-strong,#999);background:var(--surface,#fff);color:var(--text,#222);" +
      "cursor:pointer;box-shadow:0 2px 6px rgba(0,0,0,.18)}";
  function fitOff() {
    document.documentElement.classList.remove("sg-fit");
    var b = document.getElementById("sg-fit-btn"); if (b) b.remove();
  }
  function fitRun() {
    if (!document.getElementById("sg-fit-css")) { var s = document.createElement("style"); s.id = "sg-fit-css"; s.textContent = FIT_CSS; document.head.appendChild(s); }
    if (fitOn === null) { try { fitOn = localStorage.getItem(FIT_KEY) !== "0"; } catch (e) { fitOn = true; } }
    var root = document.documentElement;
    if (root.classList.contains("sg-fit") !== fitOn) root.classList.toggle("sg-fit", fitOn);
    var b = document.getElementById("sg-fit-btn");
    if (!b) {
      b = document.createElement("button"); b.id = "sg-fit-btn"; b.type = "button";
      b.onclick = function () { fitOn = !fitOn; try { localStorage.setItem(FIT_KEY, fitOn ? "1" : "0"); } catch (e) { /* only this visit */ } sched(); };
      document.body.appendChild(b);
    }
    var label = fitOn ? "↔ Show wide table" : "⤢ Fit table to screen";
    if (b.textContent !== label) {   // only on change, or the observer wakes again
      b.textContent = label;
      b.title = fitOn ? "Back to V2Pulse's normal wide table (scrolls sideways)" : "Fit all columns on the screen without sideways scrolling";
    }
    var ts = document.querySelectorAll("main#main table.data");
    for (var i = 0; i < ts.length; i++) {
      var t = ts[i];
      if (!fitOn) { t.style.removeProperty("--sg-fs"); t.removeAttribute("data-sg-sig"); continue; }
      // sg35 (user 05-Dec: "why all columns are not wrapping in fit screen view"): labels like BUDGET_SALE_Q have no
      // spaces, so they could not wrap - a zero-width break after every "_" in the headers lets them wrap there
      var hs = t.tHead ? t.tHead.querySelectorAll("th") : [];
      for (var h = 0; h < hs.length; h++) {
        var tw = document.createTreeWalker(hs[h], NodeFilter.SHOW_TEXT), tn;
        while ((tn = tw.nextNode())) if (/[_\/-](?!​)/.test(tn.nodeValue)) tn.nodeValue = tn.nodeValue.replace(/([_\/-])(?!​)/g, "$1​");   // sg40: also after "/" and "-" (AUTO/BGT, AUTO-BGT)
      }
      var rows = t.tBodies.length ? t.tBodies[0].rows : [];
      for (var r = 0; r < rows.length; r++) for (var c = 0; c < rows[r].cells.length; c++) {
        var td = rows[r].cells[c], tx = (td.textContent || "").trim();
        var wrap = tx.length > 24 && !/^[-+]?[\d,.\s%]+$/.test(tx);
        if (td.classList.contains("sg-wrap") !== wrap) td.classList.toggle("sg-wrap", wrap);
      }
      var box = t.parentElement;
      while (box && box !== document.body && box.clientWidth === 0) box = box.parentElement;
      if (!box) continue;
      // re-size only when the table really changed (a re-size scrolls, and V2Pulse closes an open column filter on scroll)
      var head = t.tHead && t.tHead.rows.length ? t.tHead.rows[t.tHead.rows.length - 1].cells.length : 0;
      var sig = rows.length + "x" + head + "@" + box.clientWidth;
      if (t.style.getPropertyValue("--sg-fs") && t.getAttribute("data-sg-sig") === sig) continue;
      t.setAttribute("data-sg-sig", sig);
      var fs = FS_MAX; t.style.setProperty("--sg-fs", fs + "px");
      while (t.scrollWidth > box.clientWidth + 1 && fs > FS_MIN) { fs -= FS_STEP; t.style.setProperty("--sg-fs", fs + "px"); }
      // sg40 (user 05-Dec: "all columns does not have the correct size in fit screen view"): every number column gets
      //   the same width (the widest one needs), so the figures line up in an even grid; text columns keep their own size
      var hc = t.tHead && t.tHead.rows.length ? t.tHead.rows[0].cells : [], num = [], wmax = 0;
      for (var k = 0; k < hc.length; k++) {
        hc[k].style.removeProperty("min-width"); hc[k].style.removeProperty("width");
        var nn = 0, nt = 0;
        for (var q = 0; q < rows.length && q < 40; q++) { var x = rows[q].cells[k], v = x ? (x.textContent || "").trim() : ""; if (v && v !== "—" && v !== "-") { nt++; if (/^[-+]?[\d,.\s%]+$/.test(v)) nn++; } }
        if (nt && nn / nt > 0.8) num.push(hc[k]);
      }
      for (k = 0; k < num.length; k++) wmax = Math.max(wmax, num[k].getBoundingClientRect().width);
      for (k = 0; k < num.length; k++) { num[k].style.setProperty("min-width", Math.ceil(wmax) + "px", "important"); num[k].style.setProperty("width", Math.ceil(wmax) + "px", "important"); }
    }
  }

  // sg26 (04-Dec): pages that open with the newest date first. A page definition stores only the sort COLUMN
  //   (always ascending), so when such a page opens with no sort in the link, set ?sort=<col>&dir=desc once per visit.
  //   A heading click (or clearing the sort) afterwards is left alone.
  var DESC_SORT = { "audit-scrap-checklist-gap-det": "DATE" };   // AUDIT SCRAP SALE REPORT - CHECKLIST vs BILL GAP (Detailed)
  var sortDone = {}, sortPath = null;
  function descSort() {
    var m = /^\/masters\/view\/([^\/?#]+)\/?$/.exec(location.pathname), k = m ? decodeURIComponent(m[1]).toLowerCase() : null;
    if (k !== sortPath) { sortDone = {}; sortPath = k; }
    var col = k && DESC_SORT[k];
    if (!col || sortDone[k]) return;
    sortDone[k] = 1;
    var u = new URL(location.href);
    if (u.searchParams.get("sort")) return;
    u.searchParams.set("sort", col); u.searchParams.set("dir", "desc");
    history.replaceState(history.state, "", u.toString());
    try { window.dispatchEvent(new PopStateEvent("popstate", { state: history.state })); } catch (e) { /* ignore */ }
  }
  // sg27 (04-Dec): AUDIT (Detailed) library reports open in ONE click. A library report of kind "link" stops on its
  //   /reports/view/<code> card ("External report" + Open). For these codes the add-on records the open (same POST the
  //   Open button sends) and goes straight to the report page in the same tab (history replace: Back = the folder).
  var DIRECT_OPEN = {
    "audit-scrap-sale-consolidate": "/masters/view/audit-scrap-sale-consolidate",
    "audit-scrap-sale-summary-detailed": "/reports/dynamic/c11f3d56-3ef8-4fdf-a7d8-1bb011c75c58",
    "audit-vehicle-summary-detail": "/reports/dynamic/a7fb12d8-debb-4c8e-841e-d4b8c45c8b55",
    "audit-vehicle-hu-details-detail": "/reports/dynamic/4612a4bf-85e0-4301-b378-5435a924164f",
    "audit-vehicle-one-liner-detail": "/masters/view/audit-vehicle-one-liner",
    "audit-cust-return-summary-detail": "/reports/dynamic/64586703-e8cb-459b-8d0b-53760f4a0d55",
    "audit-cust-return-datewise-detail": "/reports/dynamic/1b42aa97-0c96-4a7b-b9fb-3d55626567dc",
    "audit-cust-return-category-detail": "/reports/dynamic/75338db7-6283-4de6-b4ba-8dfc363cbef4",
    "audit-cust-return-details-detail": "/masters/view/audit-cust-return-details",
    "audit-cust-return-trf-detail": "/masters/view/audit-cust-return-trf",
    "pln-disp-mbq-betia-l-kurti-st": "/reports/dynamic/24dc4efe-5723-4cfe-afed-f9d8ed29570c"   // sg51
  };
  var directBusy = null;
  function directOpen() {
    var m = /^\/reports\/view\/([^\/?#]+)\/?$/.exec(location.pathname), k = m ? decodeURIComponent(m[1]).toLowerCase() : null;
    if (!k || !DIRECT_OPEN[k]) { directBusy = null; return; }
    if (directBusy === k) return;
    directBusy = k;
    var ck = /(?:^|;\s*)pulse_csrf=([^;]+)/.exec(document.cookie || "");
    fetch0("/api/v1/reports/" + encodeURIComponent(k) + "/open", { method: "POST", credentials: "include",
      headers: { Accept: "application/json", "X-CSRF-Token": ck ? decodeURIComponent(ck[1]) : "" } })
      .then(function (r) { return r.ok ? r.json() : null; }, function () { return null; })
      .then(function (j) {
        var d = j && (j.data || j), u = (d && d.url) || DIRECT_OPEN[k];
        if (/^https?:\/\//i.test(u)) { if (u.indexOf(location.origin + "/") === 0) u = u.slice(location.origin.length); else u = DIRECT_OPEN[k]; }
        if (location.pathname.replace(/\/$/, "").toLowerCase() !== "/reports/view/" + k) return;   // user already moved on
        history.replaceState(null, "", u);
        try { window.dispatchEvent(new PopStateEvent("popstate", { state: null })); } catch (e) { location.replace(u); }
      });
  }
  function run() {
    timer = null;
    directOpen();   // sg27
    descSort();   // sg26
    var c = code(), root = document.documentElement;
    if (c !== lastCode) { if (lastCode) delete autoDone[lastCode]; lastCode = c; }
    dropVals(c);   // sg25
    kpiRelabel();   // sg55
    if (root.classList.contains("sg-pg") !== !!c) root.classList.toggle("sg-pg", !!c);
    var gpp = !!(c && GP_RE.test(c)); if (root.classList.contains("sg-gpp") !== gpp) root.classList.toggle("sg-gpp", gpp);
    if (c && GPA_RE.test(c)) fitRun(); else if (root.classList.contains("sg-fit") || document.getElementById("sg-fit-btn")) fitOff();   // sg22
    if (!c) {
      if (root.classList.contains("sg-on")) root.classList.remove("sg-on");
      redCols(false);
      gridCols(null);
      agPaint(null);
      root.classList.remove("sg-agpg");
      if (isFs()) setFs(false);
      var ob = document.getElementById("sg-bar"); if (ob) ob.remove();
      var os = document.getElementById("sg-sl"); if (os) os.remove();
      return;
    }
    if (!document.getElementById("sg-css")) { var s = document.createElement("style"); s.id = "sg-css"; s.textContent = CSS; document.head.appendChild(s); }
    var red = RED_RE.test(c);
    if (root.classList.contains("sg-on") !== red) root.classList.toggle("sg-on", red);
    redCols(red);
    gridCols(c);
    agPaint(c);   // sg48
    var agpg = !!(c && AG_RE.test(c)); if (root.classList.contains("sg-agpg") !== agpg) root.classList.toggle("sg-agpg", agpg);   // sg50
    loadRef(c);
    loadCols(c);
    slicerRow(c);
    var fb = filterBtn();
    if (!fb) return;
    var bar = document.getElementById("sg-bar");
    if (!bar || bar.previousElementSibling !== fb || bar.getAttribute("data-code") !== c) {
      if (bar) bar.remove();
      bar = document.createElement("span");
      bar.id = "sg-bar";
      bar.setAttribute("data-code", c);
      bar.innerHTML = '<span class="sg-ref"></span><button type="button" class="btn sg-fsbtn"></button>';
      bar.querySelector("button").addEventListener("click", function (ev) { ev.preventDefault(); setFs(!isFs()); });
      fb.insertAdjacentElement("afterend", bar);
    }
    var ref = refCache[c], rt = ref ? "Refreshed " + ref : "";
    var rs = bar.querySelector(".sg-ref"); if (rs.textContent !== rt) rs.textContent = rt;
    var bt = bar.querySelector("button"), lab = c === "pln-grid-plan-avg-all" ? (isFs() ? "✕" : "⛶") : (isFs() ? "✕ Exit full screen" : "⛶ Full screen");   // sg57: icon only on ROLLING MONTH PLAN
    if (bt.textContent !== lab) { bt.textContent = lab; bt.title = isFs() ? "Back to the normal page (Esc)" : "Show the table on the whole screen"; }
  }
  var timer = null, lastCode = null;
  function sched() { if (!timer) timer = setTimeout(run, 150); }
  var obs = new MutationObserver(function (recs) {
    for (var i = 0; i < recs.length; i++) { var t = recs[i].target; if (!(t && t.closest && t.closest("#sg-bar, #sg-sl"))) { sched(); return; } }
  });
  obs.observe(document.body || document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", sched);
  sched();
  window.__salesGap = { stop: function () {
    obs.disconnect();
    if (window.fetch === valsFetch) window.fetch = fetch0;   // sg25
    if (isFs()) setFs(false);
    document.documentElement.classList.remove("sg-on", "sg-pg", "sg-gpp");
    fitOff();
    redCols(false);
    gridCols(null);
    var b = document.getElementById("sg-bar"); if (b) b.remove();
    var sl = document.getElementById("sg-sl"); if (sl) sl.remove();
    var s = document.getElementById("sg-css"); if (s) s.remove();
  }, run: run, version: "20261208sg56" };
})();