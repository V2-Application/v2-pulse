/* 18-Nov-2026: EXCEL KEYS on the PLANOGRAM LIVE tables (Planning > PLANNOGRAM & DPN: 4 SUMMARY reports + 4 DETAIL pages).
   Click a cell, then: arrows move (the table scrolls so the cell stays in view, also past the frozen first column),
   Shift+arrows extend, Ctrl+arrows jump to the table edge, Tab/Shift+Tab right/left, Enter/Shift+Enter down/up,
   Home = first column, Ctrl+Home / Ctrl+End = first / last cell, PageUp/PageDown = one screen. Hidden columns are skipped.
   It moves the app's own selection (same as clicking the cell), so Ctrl+C copy works as before. Nothing is saved.
   If the table does not follow twice it switches itself off and the app's own keys come back.
   Loaded from index.html: <script defer src="/assets/pulse-xlkeys.js?v=20261118xk1"></script>
   To use it on more reports, add the report id to REPORT_IDS or a Masters code prefix to MASTER_PREFIX. */
(function () {
  "use strict";
  if (window.__pulseXlKeys43) { return; }
  window.__pulseXlKeys43 = true;
  var REPORT_IDS = ["5a75a6c3-a091-491b-b287-0b4b2084d266", "41b9ad96-8387-42b0-9852-0bee5dd499be",
    "f89bb05f-2af6-42c3-b69a-72ffef30e692", "8cee10da-a69f-40f3-aac8-7070c6bda624"];   // the 4 PLANOGRAM LIVE SUMMARY reports
  var MASTER_PREFIX = "planogram-live-";                                                 // the 4 PLANOGRAM LIVE DETAIL pages
  var corner = null, broken = false, ours = 0, fails = 0;   // ours = time we last moved the cursor ourselves

  function onPage() {
    var p = location.pathname, m = /\/reports\/dynamic\/([^\/?#]+)/.exec(p);
    if (m && REPORT_IDS.indexOf(m[1]) >= 0) return true;
    if (p.indexOf(MASTER_PREFIX) >= 0) return true;
    var els = document.querySelectorAll("code");
    for (var i = 0; i < els.length; i++) if ((els[i].textContent || "").trim().indexOf(MASTER_PREFIX) === 0) return true;
    return false;
  }
  function bodyCell(el) {
    var td = el && el.closest ? el.closest("td") : null;
    if (!td || !td.closest("table.data")) return null;
    var sec = td.parentElement && td.parentElement.parentElement;
    return sec && sec.tagName === "TBODY" ? td : null;
  }
  function shown(el) { return getComputedStyle(el).display !== "none"; }
  function selected(td) { return /9999px/.test(td.style.boxShadow || ""); }

  // data rows of the corner's table (same number of cells as the corner's row)
  function grid(td) {
    var tb = td.parentElement.parentElement, n = td.parentElement.cells.length, rows = [];
    for (var i = 0; i < tb.rows.length; i++) if (tb.rows[i].cells.length === n) rows.push(tb.rows[i]);
    return { rows: rows, n: n, r: rows.indexOf(td.parentElement), c: td.cellIndex };
  }
  function visCols(g) {   // column indexes that are not hidden (judged on the first row)
    var out = [], row = g.rows[0];
    for (var c = 0; c < g.n; c++) if (shown(row.cells[c])) out.push(c);
    return out.length ? out : [g.c];
  }
  function pageRows(g) {
    var sc = scroller(g.rows[0], "y"), h = sc === document.scrollingElement ? window.innerHeight : sc.clientHeight;
    var rh = g.rows[0].getBoundingClientRect().height || 30;
    return Math.max(1, Math.floor(h / rh) - 2);
  }

  // where should the cursor go for this key? -> {r, c, extend} or null (let the app handle it)
  function target(e, g) {
    var cols = visCols(g), ci = cols.indexOf(g.c), last = g.rows.length - 1, k = e.key, ctrl = e.ctrlKey || e.metaKey;
    if (ci < 0) { ci = 0; for (var j = 0; j < cols.length; j++) if (cols[j] < g.c) ci = j; }
    var R = g.r, C = ci, ext = e.shiftKey;
    if (k === "ArrowRight") C = ctrl ? cols.length - 1 : ci + 1;
    else if (k === "ArrowLeft") C = ctrl ? 0 : (cols[ci] === g.c ? ci - 1 : ci);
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

  function scroller(el, axis) {
    for (var p = el.parentElement; p && p !== document.body; p = p.parentElement) {
      var cs = getComputedStyle(p), o = axis === "x" ? cs.overflowX : cs.overflowY;
      if (/(auto|scroll)/.test(o) && (axis === "x" ? p.scrollWidth > p.clientWidth : p.scrollHeight > p.clientHeight)) return p;
    }
    return document.scrollingElement || document.documentElement;
  }
  function sticky(el) { return getComputedStyle(el).position === "sticky"; }
  function reveal(td) {   // scroll so the cell is fully visible, not under the frozen columns / fixed header
    var r = td.getBoundingClientRect(), row = td.parentElement, i;
    if (!sticky(td)) {
      var sx = scroller(td, "x"), page = sx === document.scrollingElement, cl = page ? 0 : sx.getBoundingClientRect().left;
      var left = cl + (page ? 0 : sx.clientLeft), right = left + (page ? window.innerWidth : sx.clientWidth);
      for (i = 0; i < td.cellIndex; i++) { var s = row.cells[i]; if (shown(s) && sticky(s)) left = Math.max(left, s.getBoundingClientRect().right); }
      if (r.left < left) sx.scrollLeft -= left - r.left + 1;
      else if (r.right > right) sx.scrollLeft += Math.min(r.right - right + 1, r.left - left);
    }
    var sy = scroller(td, "y"), pg = sy === document.scrollingElement, top = pg ? 0 : sy.getBoundingClientRect().top + sy.clientTop;
    var bottom = top + (pg ? window.innerHeight : sy.clientHeight), t = td.closest("table");
    var h = t.tHead && t.tHead.rows.length ? t.tHead.rows[t.tHead.rows.length - 1].cells[0] : null;
    if (h && sticky(h)) top = Math.max(top, h.getBoundingClientRect().bottom);
    var f = t.tFoot && t.tFoot.rows.length ? t.tFoot.rows[0].cells[0] : null;
    if (f && sticky(f)) bottom = Math.min(bottom, f.getBoundingClientRect().top);
    if (r.top < top) { if (pg) window.scrollBy(0, r.top - top - 1); else sy.scrollTop -= top - r.top + 1; }
    else if (r.bottom > bottom) { if (pg) window.scrollBy(0, r.bottom - bottom + 1); else sy.scrollTop += r.bottom - bottom + 1; }
  }

  // remember the moving corner of the selection: the cell you click / drag to / Shift+click
  document.addEventListener("mousedown", function (e) { var td = bodyCell(e.target); if (td && e.button === 0) corner = td; }, true);
  document.addEventListener("mouseover", function (e) { if (e.buttons === 1) { var td = bodyCell(e.target); if (td) corner = td; } }, true);

  window.addEventListener("keydown", function (e) {
    try {
      if (broken || e.altKey || !onPage()) return;
      if (e.key === "Escape") { corner = null; return; }
      if (!corner || !document.contains(corner) || (!selected(corner) && Date.now() - ours > 4000)) { corner = null; return; }   // just moved: the table may still be redrawing
      var a = document.activeElement;
      if (!a || !a.contains(corner)) return;                                   // keys typed elsewhere (search box, filters)
      if (e.target !== a && e.target.closest && e.target.closest("input, textarea, select, [contenteditable='true']")) return;
      var g = grid(corner);
      if (g.r < 0) return;
      var to = target(e, g);
      if (!to) return;
      e.preventDefault(); e.stopPropagation();
      var td = g.rows[to.r].cells[to.c];
      td.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true, button: 0, buttons: 0, shiftKey: to.extend, view: window }));
      corner = td; ours = Date.now();
      reveal(td);
      var t0 = Date.now();
      (function check() {                                                       // big tables take a moment to redraw
        if (!document.contains(td) || selected(td)) { fails = 0; return; }
        if (corner !== td) return;                                               // you already moved on
        if (Date.now() - t0 < 4000) { setTimeout(check, 200); return; }
        if (++fails >= 2) { broken = true; console.log("[xlkeys] the table did not follow after 4 s, twice - Excel keys switched off, app keys back. Send this line to Claude."); }
        else console.log("[xlkeys] slow: the table had not moved after 4 s");
      })();
    } catch (err) { console.log("[xlkeys] error: " + (err && err.message)); }
  }, true);
  console.log("[xlkeys] Excel keys ON for PLANOGRAM LIVE tables - click a cell, then use the arrow keys" + (onPage() ? "" : " (open one of those reports)"));
})();
