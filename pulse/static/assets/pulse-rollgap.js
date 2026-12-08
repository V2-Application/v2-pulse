/* pulse-rollgap.js - ROLLING CURRENT VS LYSP GAP REPORT (Planning > STK PLAN, Masters page pln-rolling-lysp-fix-gap), 28-Nov-2026, V65022.
   Display only: nothing is saved, the data stays as it is (sorting, filters, Excel / CSV download unchanged).
   1. FREEZE: every column from the first one up to MAJ-CAT stays fixed on the left while the month columns scroll sideways.
   2. GAP COLOUR: on the GAP rows (GAP FIX, GAP DISP Q, GAP SALE Q) each month cell is GREEN when the gap is within -30% .. +30%
      of LYSP, otherwise RED. Gap % = GAP / LYSP x 100 (= the GROWTH % row of the same store x maj-cat, which gets the same colour).
      It is read from the GROWTH % row (or the LYSP row) shown on the same page; no LYSP (blank %) = no colour.
   3. % SIGN (rg2, 28-Nov): numbers on the GROWTH % rows show with a % sign (CSS only; the value stays a number).
   rg3 (30-Nov): also the layout with months as rows and measures as columns (GAP X coloured from GROWTH % X in the same row; MONTH frozen).
   PREVIEW: paste this file in the Console on the report page (only your browser, until you reload).
   LIVE: copy to \\192.168.151.27\Python\v2pulse\pulse\static\assets\pulse-rollgap.js and add to pulse/static/index.html
     <script defer src="/assets/pulse-rollgap.js?v=20261130rg5"></script>      Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__rollGap && window.__rollGap.stop) window.__rollGap.stop();   // re-paste = restart with this version
  var PATH_RE = /^\/(?:masters|reports)\/view\/pln-rolling-lysp-fix-gap(?:[\/?#]|$)/i;
  var FREEZE_TO = "MAJ-CAT";
  var LOW = -30, HIGH = 30;
  var MONTH_RE = /^(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)$/;
  var TITLE_SUFFIX = /\s+-\s+drag to move.*$/i;

  function onPage() { return PATH_RE.test(location.pathname); }
  function grid() { return document.querySelector("table.data.zebra.xl"); }
  function headText(th) {
    var t = (th.getAttribute("title") || "").replace(TITLE_SUFFIX, "").trim();
    return t || (th.textContent || "").replace(/\s+/g, " ").trim();
  }
  function num(s) {
    var t = String(s || "").replace(/\u2212/g, "-").replace(/[,\s%]/g, "");
    if (!/^[-+]?\d*\.?\d+(e[-+]?\d+)?$/i.test(t)) return null;
    return parseFloat(t);
  }
  function styleEl(id) {
    var s = document.getElementById(id);
    if (!s) { s = document.createElement("style"); s.id = id; document.head.appendChild(s); }
    return s;
  }
  var BASE_CSS =
    "table.rg-t td.rg-ok{color:#1b7f3b !important;font-weight:600;background:#e8f5ec !important}" +
    "table.rg-t td.rg-bad{color:#c62828 !important;font-weight:600;background:#fdecea !important}" +
    "table.rg-t td.rg-pct::after{content:'%'}" +
    // rg4 (30-Nov): a column filter box is drawn inside its (frozen) heading cell; lift that cell above the other frozen headings and
    // cells while the box is open, or they cover the box (same fix as pulse-dgapfmt.js dg5)
    "table.rg-t thead th:has([role=dialog]){z-index:70 !important;overflow:visible !important}" +
    "table.rg-t thead th [role=dialog]{z-index:71 !important}";

  var lastFreeze = "";
  function freeze(t, ths) {
    var k = -1, i;
    for (i = 0; i < ths.length; i++) if (headText(ths[i]).toUpperCase() === FREEZE_TO) { k = i; break; }
    if (k >= 0 && ths[k + 1] && headText(ths[k + 1]).toUpperCase() === "MONTH") k++;   // rg3: months-as-rows layout - MONTH stays fixed too
    var rules = "";
    if (k >= 0) {
      var base = "table.data.zebra.xl.rg-t ", left = 0, sel = [];
      for (i = 0; i <= k; i++) {
        var n = i + 1;
        rules += base + "thead th:nth-child(" + n + ")," + base + "tbody td:nth-child(" + n + "){position:sticky;left:" + left + "px}";
        left += ths[i].getBoundingClientRect().width;
      }
      rules += base + "thead th:nth-child(-n+" + (k + 1) + "){z-index:6;background:var(--surface-2,var(--surface,#fff))}" +
        base + "tbody td:nth-child(-n+" + (k + 1) + "){z-index:3;background:var(--surface,#fff)}" +
        base + "tbody tr:nth-child(even) td:nth-child(-n+" + (k + 1) + "){background:var(--surface-2,#f6f8fa)}" +
        base + "thead th:nth-child(" + (k + 1) + ")," + base + "tbody td:nth-child(" + (k + 1) + "){box-shadow:2px 0 0 var(--border-strong,#c9d1dd)}";
    }
    if (rules !== lastFreeze) { styleEl("rg-freeze-css").textContent = rules; lastFreeze = rules; }
  }

  function colour(t, ths) {
    var idx = {}, months = [], i;
    for (i = 0; i < ths.length; i++) {
      var h = headText(ths[i]).toUpperCase();
      if (h === "ST-CD" || h === "MAJ-CAT" || h === "MEASURE") idx[h] = i;
      else if (MONTH_RE.test(h)) months.push(i);
    }
    var rows = t.tBodies.length ? t.tBodies[0].rows : [];
    if (idx.MEASURE === undefined) return colourCols(ths, rows);   // rg3: months as rows, measures as columns
    if (!months.length) return;
    var key = function (r) {
      var c = r.cells;
      return (idx["ST-CD"] !== undefined && c[idx["ST-CD"]] ? c[idx["ST-CD"]].textContent.trim() : "") + "|" +
             (idx["MAJ-CAT"] !== undefined && c[idx["MAJ-CAT"]] ? c[idx["MAJ-CAT"]].textContent.trim() : "");
    };
    var map = {}, r;
    for (r = 0; r < rows.length; r++) {
      var mc = rows[r].cells[idx.MEASURE];
      if (mc) map[key(rows[r]) + "|" + mc.textContent.trim().toUpperCase()] = rows[r];
    }
    for (r = 0; r < rows.length; r++) {
      var row = rows[r], cell = row.cells[idx.MEASURE];
      if (!cell) continue;
      var meas = cell.textContent.trim().toUpperCase(), k = key(row), gapRow = null, pctRow = null, lyRow = null, mode = "";
      if (/^GAP /.test(meas)) { mode = "gap"; gapRow = row; pctRow = map[k + "|GROWTH % " + meas.slice(4)]; lyRow = map[k + "|LYSP " + meas.slice(4)]; }
      else if (/^GROWTH % /.test(meas)) { mode = "pct"; pctRow = row; }
      for (var j = 0; j < months.length; j++) {
        var m = months[j], td = row.cells[m], want = "";
        if (td && mode) {
          var p = pctRow && pctRow.cells[m] ? num(pctRow.cells[m].textContent) : null;
          if (p === null && mode === "gap" && lyRow && lyRow.cells[m]) {
            var g = num(td.textContent), ly = num(lyRow.cells[m].textContent);
            if (g !== null && ly) p = g / ly * 100;
          }
          if (p !== null && (mode === "pct" || num(td.textContent) !== null)) want = p >= LOW - 1e-9 && p <= HIGH + 1e-9 ? "rg-ok" : "rg-bad";
        }
        if (td) {
          var pct = mode === "pct" && num(td.textContent) !== null && !/%\s*$/.test(td.textContent);   // rg2: % sign on GROWTH % rows
          if (td.classList.contains("rg-pct") !== pct) td.classList.toggle("rg-pct");
          if (td.classList.contains("rg-ok") !== (want === "rg-ok")) td.classList.toggle("rg-ok");
          if (td.classList.contains("rg-bad") !== (want === "rg-bad")) td.classList.toggle("rg-bad");
        }
      }
    }
  }

  function setCls(td, want, pct) {
    if (td.classList.contains("rg-pct") !== pct) td.classList.toggle("rg-pct");
    if (td.classList.contains("rg-ok") !== (want === "rg-ok")) td.classList.toggle("rg-ok");
    if (td.classList.contains("rg-bad") !== (want === "rg-bad")) td.classList.toggle("rg-bad");
  }
  // rg3 (30-Nov): layout with one row per month and the measures as columns: "GAP X" is coloured from "GROWTH % X" in the same row
  // (or GAP / "LYSP X"), "GROWTH % X" gets the same colour and a % sign.
  function colourCols(ths, rows) {
    var col = {}, i, pairs = [];
    for (i = 0; i < ths.length; i++) col[headText(ths[i]).toUpperCase()] = i;
    Object.keys(col).forEach(function (h) {
      var m = /^GAP (.+)$/.exec(h);
      if (m) pairs.push({ gap: col[h], pct: col["GROWTH % " + m[1]], ly: col["LYSP " + m[1]], sign: 1 });
      // rg5 (30-Nov): season average columns - SSN GAP X = SSN AVG X - X, coloured from SSN GROWTH % X (or -SSN GAP / SSN AVG)
      var s = /^SSN GAP (.+)$/.exec(h);
      if (s) pairs.push({ gap: col[h], pct: col["SSN GROWTH % " + s[1]], ly: col["SSN AVG " + s[1]], sign: -1 });
    });
    if (!pairs.length) return;
    for (var r = 0; r < rows.length; r++) {
      var c = rows[r].cells;
      for (var j = 0; j < pairs.length; j++) {
        var pr = pairs[j], gtd = c[pr.gap], ptd = pr.pct !== undefined ? c[pr.pct] : null;
        var p = ptd ? num(ptd.textContent) : null, g = gtd ? num(gtd.textContent) : null;
        if (p === null && g !== null && pr.ly !== undefined && c[pr.ly]) { var ly = num(c[pr.ly].textContent); if (ly) p = pr.sign * g / ly * 100; }
        var want = p === null ? "" : (p >= LOW - 1e-9 && p <= HIGH + 1e-9 ? "rg-ok" : "rg-bad");
        if (gtd) setCls(gtd, g === null ? "" : want, false);
        if (ptd) setCls(ptd, num(ptd.textContent) === null ? "" : want, num(ptd.textContent) !== null && !/%\s*$/.test(ptd.textContent));
      }
    }
  }

  function clearAll() {
    var t = document.querySelectorAll("table.rg-t");
    for (var i = 0; i < t.length; i++) t[i].classList.remove("rg-t");
    var cs = document.querySelectorAll("td.rg-ok, td.rg-bad, td.rg-pct");
    for (var j = 0; j < cs.length; j++) cs[j].classList.remove("rg-ok", "rg-bad", "rg-pct");
    if (lastFreeze) { styleEl("rg-freeze-css").textContent = ""; lastFreeze = ""; }
  }

  var busy = false;
  function run() {
    if (busy) return;
    busy = true;
    try {
      if (!onPage()) { clearAll(); return; }
      styleEl("rg-css").textContent === BASE_CSS || (styleEl("rg-css").textContent = BASE_CSS);
      var t = grid();
      if (!t || !t.tHead || !t.tHead.rows.length) return;
      if (!t.classList.contains("rg-t")) t.classList.add("rg-t");
      var ths = Array.prototype.slice.call(t.tHead.rows[t.tHead.rows.length - 1].cells);
      freeze(t, ths);
      colour(t, ths);
    } catch (e) { /* never break the page */ }
    finally { busy = false; }
  }
  var timer = 0;
  function soon() { if (timer) return; timer = setTimeout(function () { timer = 0; run(); }, 150); }
  var mo = new MutationObserver(soon);
  mo.observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("resize", soon);
  window.addEventListener("popstate", soon);
  soon();
  window.__rollGap = { stop: function () { mo.disconnect(); window.removeEventListener("resize", soon); window.removeEventListener("popstate", soon); clearAll(); }, run: run };
})();
