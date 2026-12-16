/* pulse-gridkeys.js - EXCEL ARROW KEYS on V2Pulse report tables (23-Nov-2026).
   Click any cell of a table, then:
     arrows = move one cell (the table scrolls so the cell stays in view, also past the frozen first column and
              the sticky heading / Total rows)      Shift+arrows = extend the selection     Ctrl+arrows = jump to the edge
     Tab / Shift+Tab = right / left   Enter / Shift+Enter = down / up   Home = first column   Ctrl+Home / Ctrl+End = first / last cell
     PageUp / PageDown = one screen   Esc = stop.   Ctrl+C copies the selection as before (app's own copy).
   Why a new file: the app's own arrow keys (and pulse-xlkeys.js) only work while the table has keyboard focus, which is
   often lost, and they do not scroll the cell into view. This one does not need focus: the last clicked table is
   "active" until you click outside a table. Nothing is saved; keys typed in search boxes / filters are left alone.
   Flat tables: the app's own selection moves (same as clicking the cell). Tree / "Rows by" tables: a blue frame moves.
   LIVE: \\192.168.151.27\Python\v2pulse\pulse\static\assets\pulse-gridkeys.js + in index.html
     <script defer src="/assets/pulse-gridkeys.js?v=20261123gk3"></script>        Undo: remove that tag.
     gk2 (23-Nov-2026): + 3 AUDIT VEHICLE REPORT ids.
     gk3 (23-Nov-2026): + reports matched by NAME (NAME_PREFIXES, name read once from /api/v1/bi/reports/<id>: every
         AUDIT CUSTOMER RETURN REPORT page, no ids needed) + Masters pages matched by code (MASTER_PREFIXES: the DETAILS and
         TRF-1 tables of the same report; the Masters grid selects on mouse-down like the report tables).
   More reports: add the report id to IDS, a name prefix to NAME_PREFIXES, a Masters code prefix to MASTER_PREFIXES
   (or set ALL_REPORTS = true for every dynamic report). */
(function () {
  "use strict";
  var IDS = [
    "7115cd1f-4594-49e9-8cf5-8456de251070",   // AUDIT SCRAP SALE REPORT - Summary
    "a60d93aa-f656-414e-a553-21c2b32d8780",   // AUDIT SCRAP SALE REPORT - Detailed
    "b48bb99e-9714-4c50-9607-37349fe89b23",   // AUDIT VEHICLE REPORT - Dashboard            (23-Nov-2026)
    "a7fb12d8-debb-4c8e-841e-d4b8c45c8b55",   // AUDIT VEHICLE REPORT - SUMMARY (Detailed)
    "4612a4bf-85e0-4301-b378-5435a924164f",   // AUDIT VEHICLE REPORT - HU DETAILS (Detailed)
    "198995e1-031a-4465-8e13-71ec50c5a0b8"    // LOC._EMP._ABSCONDING GAP-REPORT - Dashboard (HR > ATTENDANCE, gk6 14-Dec-2026)
  ];
  var NAME_PREFIXES = ["AUDIT CUSTOMER RETURN REPORT",          // dynamic reports whose name starts with this
    "AUDIT SCRAP SALE REPORT"];                                 // gk4 23-Nov-2026: every scrap report incl. the One liner
  var MASTER_PREFIXES = ["audit-cust-return-"];                // Masters pages /masters/view/<code>
  var ALL_REPORTS = false;
  var XLKEYS_IDS = ["5a75a6c3-a091-491b-b287-0b4b2084d266", "41b9ad96-8387-42b0-9852-0bee5dd499be",
    "f89bb05f-2af6-42c3-b69a-72ffef30e692", "8cee10da-a69f-40f3-aac8-7070c6bda624"];   // handled by pulse-xlkeys.js
  if (window.__pulseGridKeys && window.__pulseGridKeys.stop) window.__pulseGridKeys.stop();   // re-paste = restart

  var cur = null, active = false;

  function rid() { var m = /^\/reports\/dynamic\/([^\/?#]+)/.exec(location.pathname); return m ? decodeURIComponent(m[1]) : null; }
  function mcode() { var m = /^\/masters\/view\/([^\/?#]+)/.exec(location.pathname); return m ? decodeURIComponent(m[1]) : null; }
  // report id -> report name (upper case) / "?" while loading; shared with pulse-onescroll.js (one lookup per report)
  var names = window.__pulseRptNames || (window.__pulseRptNames = {});
  function lookup(id) {
    if (names[id] !== undefined || !NAME_PREFIXES.length) return;
    names[id] = "?";
    fetch("/api/v1/bi/reports/" + encodeURIComponent(id), { credentials: "include", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { var d = j && (j.data || j); names[id] = String((d && d.name) || "").toUpperCase(); })
      .catch(function () { names[id] = ""; });
  }
  // gk5 04-Dec-2026 (user: keyboard scrolling in every SCM report and dashboard): also every dashboard of category
  // SCM / SCM reports / Warehouse / Warehouse reports / Logistics and every Masters page of owner WAREHOUSE (looked up once).
  var SCM_CATS = /^(SCM|SCM reports|Warehouse|Warehouse reports|Logistics)$/i;
  var scm = window.__pulseScmPages || (window.__pulseScmPages = {});
  function scmLookup(k, url, test) {
    if (scm[k] !== undefined) return scm[k] === true;
    scm[k] = "?";
    fetch(url, { credentials: "include", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { var d = j && (j.data || j); scm[k] = !!d && test(d); })
      .catch(function () { scm[k] = false; });
    return false;
  }
  function onPage() {
    var code = mcode();
    if (code) return MASTER_PREFIXES.some(function (p) { return code.indexOf(p) === 0; }) ||
      scmLookup("m:" + code, "/api/v1/masters/" + encodeURIComponent(code), function (d) { return /^WAREHOUSE$/i.test(d.owner_dept || ""); });
    var rid0 = rid();
    if (rid0 && XLKEYS_IDS.indexOf(rid0) < 0 && scmLookup("r:" + rid0, "/api/v1/bi/reports/" + encodeURIComponent(rid0), function (d) { return SCM_CATS.test(d.category || ""); })) return true;
    var id = rid();
    if (!id || XLKEYS_IDS.indexOf(id) >= 0) return false;
    if (ALL_REPORTS || IDS.indexOf(id) >= 0) return true;
    lookup(id);
    var n = names[id];
    return !!n && n !== "?" && NAME_PREFIXES.some(function (p) { return n.indexOf(p.toUpperCase()) === 0; });
  }
  var pre = setInterval(function () { try { onPage(); } catch (e) { /* ignore */ } }, 1000);   // read the report name before the first click
  function bodyCell(el) {
    var td = el && el.closest ? el.closest("td") : null;
    if (!td || !td.closest("table.data")) return null;
    var sec = td.parentElement && td.parentElement.parentElement;
    return sec && sec.tagName === "TBODY" ? td : null;
  }
  function shown(el) { return getComputedStyle(el).display !== "none"; }
  function isTree(td) { return td.closest("table").classList.contains("tree"); }

  var style = document.getElementById("gk-style");
  if (!style) { style = document.createElement("style"); style.id = "gk-style"; document.head.appendChild(style); }
  style.textContent = "table.data td.gk-cur{outline:2px solid var(--brand,#2563eb)!important;outline-offset:-2px}";

  function mark(td) {
    if (cur && cur !== td && cur.classList) cur.classList.remove("gk-cur");
    cur = td;
    if (td) td.classList.add("gk-cur");
  }

  function grid(td) {   // data rows of the cell's table (same number of cells as the cell's row)
    var tb = td.parentElement.parentElement, n = td.parentElement.cells.length, rows = [];
    for (var i = 0; i < tb.rows.length; i++) if (tb.rows[i].cells.length === n) rows.push(tb.rows[i]);
    return { rows: rows, n: n, r: rows.indexOf(td.parentElement), c: td.cellIndex };
  }
  function visCols(g) {
    var out = [], row = g.rows[0];
    for (var c = 0; c < g.n; c++) if (shown(row.cells[c])) out.push(c);
    return out.length ? out : [g.c];
  }
  function scroller(el, axis) {
    for (var p = el.parentElement; p && p !== document.body; p = p.parentElement) {
      var cs = getComputedStyle(p), o = axis === "x" ? cs.overflowX : cs.overflowY;
      if (/(auto|scroll)/.test(o) && (axis === "x" ? p.scrollWidth > p.clientWidth : p.scrollHeight > p.clientHeight)) return p;
    }
    return null;
  }
  function pageRows(g) {
    var sc = scroller(g.rows[0], "y"), h = sc ? sc.clientHeight : window.innerHeight;
    var rh = g.rows[0].getBoundingClientRect().height || 26;
    return Math.max(1, Math.floor(h / rh) - 3);
  }
  function target(e, g) {
    var cols = visCols(g), ci = cols.indexOf(g.c), last = g.rows.length - 1, k = e.key, ctrl = e.ctrlKey || e.metaKey;
    if (ci < 0) { ci = 0; for (var j = 0; j < cols.length; j++) if (cols[j] < g.c) ci = j; }
    var R = g.r, C = ci, ext = e.shiftKey;
    if (k === "ArrowRight") C = ctrl ? cols.length - 1 : ci + 1;
    else if (k === "ArrowLeft") C = ctrl ? 0 : ci - 1;
    else if (k === "ArrowDown") R = ctrl ? last : g.r + 1;
    else if (k === "ArrowUp") R = ctrl ? 0 : g.r - 1;
    else if (k === "Tab" && !ctrl) { C = e.shiftKey ? ci - 1 : ci + 1; ext = false; }
    else if (k === "Enter" && !ctrl) { R = e.shiftKey ? g.r - 1 : g.r + 1; ext = false; }
    else if (k === "Home") { C = 0; if (ctrl) R = 0; }
    else if (k === "End" && ctrl) { R = last; C = cols.length - 1; }
    else if (k === "PageDown" && !ctrl) R = g.r + pageRows(g);
    else if (k === "PageUp" && !ctrl) R = g.r - pageRows(g);
    else return null;
    R = Math.max(0, Math.min(last, R)); C = Math.max(0, Math.min(cols.length - 1, C));
    return { r: R, c: cols[C], extend: ext };
  }

  function sticky(el) { return getComputedStyle(el).position === "sticky"; }
  function reveal(td) {
    var row = td.parentElement, t = td.closest("table"), i, r;
    // 1. sideways, inside the table box (keep clear of frozen columns on the left)
    var sx = scroller(td, "x");
    if (sx && !sticky(td)) {
      r = td.getBoundingClientRect();
      var br = sx.getBoundingClientRect(), left = br.left + sx.clientLeft, right = left + sx.clientWidth;
      for (i = 0; i < td.cellIndex; i++) { var s = row.cells[i]; if (shown(s) && sticky(s)) left = Math.max(left, s.getBoundingClientRect().right); }
      if (r.left < left) sx.scrollLeft -= left - r.left + 2;
      else if (r.right > right) sx.scrollLeft += Math.min(r.right - right + 2, r.left - left);
    }
    // 2. up / down inside the table box (keep clear of the sticky heading / Total rows)
    var sy = scroller(td, "y");
    if (sy) {
      r = td.getBoundingClientRect();
      var by = sy.getBoundingClientRect(), top = by.top + sy.clientTop, bottom = top + sy.clientHeight;
      if (t.tHead) for (i = 0; i < t.tHead.rows.length; i++) { var h = t.tHead.rows[i].cells[0]; if (h && sticky(h)) top = Math.max(top, h.getBoundingClientRect().bottom); }
      var f = t.tFoot && t.tFoot.rows.length ? t.tFoot.rows[0].cells[0] : null;
      if (f && sticky(f) && getComputedStyle(f).bottom !== "auto") bottom = Math.min(bottom, f.getBoundingClientRect().top);
      if (r.top < top) sy.scrollTop -= top - r.top + 2;
      else if (r.bottom > bottom) sy.scrollTop += r.bottom - bottom + 2;
    }
    // 3. the page itself (cell below / above the screen; 20 px kept for the sticky bottom scroll bar)
    r = td.getBoundingClientRect();
    if (r.bottom > window.innerHeight - 20) window.scrollBy(0, r.bottom - window.innerHeight + 24);
    else if (r.top < 60) window.scrollBy(0, r.top - 64);
  }

  function onDown(e) {
    try {
      if (!onPage()) return;
      var td = bodyCell(e.target);
      if (td && e.button === 0) {
        if (!e.shiftKey) { active = true; mark(td); }
        else if (active) mark(td);
        return;
      }
      if (!(e.target.closest && e.target.closest("table.data"))) { active = false; mark(null); }
    } catch (err) { /* never block the app */ }
  }
  function onOver(e) { if (e.buttons === 1 && active && onPage()) { var td = bodyCell(e.target); if (td) mark(td); } }

  function onKey(e) {
    try {
      if (!active || e.altKey || !onPage()) return;
      if (e.key === "Escape") { active = false; mark(null); return; }
      if (!cur || !document.contains(cur)) { active = false; cur = null; return; }
      var tg = e.target;
      if (tg && tg.closest && tg.closest("input, textarea, select, [contenteditable='true'], [role='dialog'], [role='menu'], [role='listbox']")) return;
      var g = grid(cur);
      if (g.r < 0) return;
      var to = target(e, g);
      if (!to) return;
      e.preventDefault(); e.stopImmediatePropagation();
      var td = g.rows[to.r].cells[to.c];
      if (!isTree(td)) {   // flat table: move the app's own selection (Ctrl+C copies it)
        td.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true, button: 0, buttons: 0, shiftKey: to.extend, view: window }));
        td.dispatchEvent(new MouseEvent("mouseup", { bubbles: true, cancelable: true, button: 0, buttons: 0, view: window }));
      }
      mark(td);
      var w = td.closest("[tabindex]");
      if (w && document.activeElement !== w) { try { w.focus({ preventScroll: true }); } catch (x) { /* old browser */ } }
      reveal(td);
    } catch (err) { console.log("[gridkeys] " + (err && err.message)); }
  }

  document.addEventListener("mousedown", onDown, true);
  document.addEventListener("mouseover", onOver, true);
  window.addEventListener("keydown", onKey, true);
  window.__pulseGridKeys = { stop: function () {
    clearInterval(pre);
    document.removeEventListener("mousedown", onDown, true); document.removeEventListener("mouseover", onOver, true);
    window.removeEventListener("keydown", onKey, true); mark(null); active = false; } };
  console.log("[gridkeys] Excel arrow keys ON - click a table cell, then use the arrow keys" + (onPage() ? "" : " (not on this page)"));
})();
