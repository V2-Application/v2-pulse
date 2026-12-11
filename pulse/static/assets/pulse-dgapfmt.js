/* pulse-dgapfmt.js - DISPLAY GAP reports (Planning > MRST, 23-Nov-2026, V65022): % sign on percentage columns and GAP in red.
   Only on the Display GAP pages: Masters pages dgap-* (/masters/view/dgap-..., /reports/view/dgap-...) and the dynamic report
   "DISPLAY GAP - SUMMARY" (/reports/dynamic/4cd5ddf9-4fed-46cb-968b-8407ee3ba12c). Display only: nothing is saved, the data stays
   numeric (sorting, filters and the Excel / CSV download are unchanged).
   - a column whose heading ends in "%" (BGT VS ... %): its numbers show with a % sign (CSS, the cell text is not touched)
   - its value is red when beyond +/-20% (the BRD GAP threshold)
   - a "GAP (...)" column: the cell "GAP" is red and bold on a light red background
   - all these pages: tables fit the screen width (wrapped headings, compact cells, font 12 -> min 10 px);
     a "Show wide table" button (bottom right) switches back, remembered per browser
   PREVIEW: paste this file in the Console of a Display GAP page (only your browser, until you reload).
   LIVE: \\192.168.151.27\Python\v2pulse\pulse\static\assets\pulse-dgapfmt.js + in pulse/static/index.html
     <script defer src="/assets/pulse-dgapfmt.js?v=20261202dg13"></script>      Undo: remove that tag.
   dg11 (1-Dec, V65778): DIV-BGT CONTB% VS AUTO CONTB% page (dgap-div-auto-contb) green -30..+30 inclusive; AUTO CONTB % = % sign only.
   dg12 (2-Dec, V65778): + FL SUB DIV-BGT CONTB% VS AUTO CONTB% page (dgap-fl-subdiv-auto-contb), same rule as dg11.
   dg14 (10-Dec, V64150): fit / wide button also on the 4 Retail HR gap reports (hr-seat-bgt-vs-act, hr-naps-bgt-vs-act,
     hr-geo-attendance, hr-punch-location-gap), without the % / red-green formatting. index.html tag ?v=20261210dg14
   dg13 (2-Dec, V65778): AUTO pages - GAP TYPE text green for ">= -30% TO <= +30%", red for "< -30%" / "> +30%".
   Backup of dg10: \\192.168.151.27\D\V2PulseData\backup\dgapfmt-before-auto-contb-20261201 */
(function () {
  "use strict";
  if (window.__dgapFmt && window.__dgapFmt.stop) window.__dgapFmt.stop();   // re-paste = restart with this version
  var REPORT_IDS = ["4cd5ddf9-4fed-46cb-968b-8407ee3ba12c"];
  var PATH_RE = /^\/(?:masters|reports)\/view\/dgap-/i;
  var TITLE_RE = /^\s*DISPLAY(?:-FIXTURE|-QUANTITY)?\s+GAP\b/i;
  var THRESHOLD = 20;
  // dg9 (1-Dec): DIV-MODEL CONTB% VS BGT CONTB% page uses the parameter-sheet degree 30% (>= 30 = red); "... CONTB %" = % sign only
  // [path, threshold, red AT the threshold (true: >= T red) or only beyond it (false: green from -T to +T inclusive)]
  // dg11 (1-Dec, V65778): + DIV-BGT CONTB% VS AUTO CONTB% page: green from -30 to +30 inclusive, red outside
  var PAGE_THR = [[/\/view\/dgap-(?:div|fl-subdiv)-contb/i, 30, true],   // dg10: + FL SUB DIV page
                  [/\/view\/dgap-(?:div|fl-subdiv)-auto-contb/i, 30, false]];   // dg12: + FL SUB DIV AUTO page
  var NOCOL_HEAD = /^\s*(?:BGT|MODEL|AUTO)\s+CONTB\s*%[^A-Za-z0-9]*$/i;   // BGT / MODEL / AUTO CONTB % only (not ... VS BGT CONTB %)
  function pageRule() { for (var i = 0; i < PAGE_THR.length; i++) if (PAGE_THR[i][0].test(location.pathname)) return PAGE_THR[i]; return null; }
  function thr() { var p = pageRule(); return p ? p[1] : THRESHOLD; }
  function thrGE() { var p = pageRule(); return p ? p[2] : false; }
  var PCT_HEAD = /%[^A-Za-z0-9]*$/;              // "... %" (a sort / filter icon after it is ignored)
  var FLAG_HEAD = /^[^A-Za-z0-9]*GAP\b/i;
  var TITLE_SUFFIX = /\s+-\s+drag to move.*$/i;   // Masters headings: the real name is in the tooltip

  function onPage() {
    var p = location.pathname;
    if (PATH_RE.test(p)) return true;
    for (var i = 0; i < REPORT_IDS.length; i++) if (p.indexOf("/reports/dynamic/" + REPORT_IDS[i]) === 0) return true;
    if (/^\/(?:masters|reports)\//.test(p)) {
      var h = document.querySelector("main h1") || document.querySelector("h1");
      if (h && TITLE_RE.test(h.textContent || "")) return true;
    }
    return false;
  }
  function css() {
    if (document.getElementById("dgap-fmt-css")) return;
    var s = document.createElement("style");
    s.id = "dgap-fmt-css";
    s.textContent = "td.dg-pct::after{content:'%'}" +
      // dg8 (24-Nov, user choice): V2Pulse paints a growth % green when positive and red when negative, as if higher
      // were better. In a gap report both directions are a gap: within +/-20% = GREEN (no gap), beyond +/-20% up or
      // down = RED (GAP). The arrow stays (it shows the direction).
      "td.dg-red{color:#c62828 !important;font-weight:600;background:#fdecea !important}" +
      "td.dg-red span{color:#c62828 !important}" +
      "td.dg-ok{color:#1b7f3b !important;font-weight:600;background:#e8f5ec !important}" +
      "td.dg-ok span{color:#1b7f3b !important}" +
      "td.dg-flag{color:#b71c1c !important;font-weight:700;background:#fdecea !important}";
    document.head.appendChild(s);
  }
  // the heading text of a header cell, without its sort / filter button labels
  function headText(th) {
    var tt = (th.getAttribute("title") || "").replace(TITLE_SUFFIX, "").trim();
    if (tt) return tt;
    var t = "";
    for (var n = th.firstChild; n; n = n.nextSibling) {
      if (n.nodeType === 3) t += n.nodeValue;
      else if (n.nodeType === 1 && n.tagName !== "BUTTON" && !n.querySelector("button")) t += n.textContent;
      else if (n.nodeType === 1 && n.tagName !== "BUTTON") {             // a wrapper that also holds the buttons
        for (var m = n.firstChild; m; m = m.nextSibling) if (!(m.nodeType === 1 && m.tagName === "BUTTON")) t += m.textContent;
      }
    }
    return t.replace(/\s+/g, " ").trim();
  }
  function num(s) {
    // dg7: V2Pulse writes a growth % with an arrow in front ("\u25b2 16.2%", "\u25bc -3.0%"): still a number
    var t = String(s || "").replace(/\u2212/g, "-").replace(/[,\s%\u20b9\u25b2\u25bc\u25b4\u25be]/g, "");
    if (/^\(.*\)$/.test(t)) t = "-" + t.slice(1, -1);
    if (!/^[-+]?\d*\.?\d+(e[-+]?\d+)?$/i.test(t)) return null;
    return parseFloat(t);
  }
  function fmtTable(t) {
    var head = t.tHead && (t.tHead.querySelector("tr:not(.grp-row)") || t.tHead.rows[t.tHead.rows.length - 1]);
    if (!head) return "-";
    var pct = [], flag = [], nocol = [], T = thr(), GE = thrGE(), INCL = !!pageRule() && !GE;
    for (var i = 0; i < head.cells.length; i++) {
      var h = headText(head.cells[i]);
      if (FLAG_HEAD.test(h)) flag.push(i);
      else if (PCT_HEAD.test(h)) { pct.push(i); if (NOCOL_HEAD.test(h)) nocol.push(i); }
    }
    if (!pct.length && !flag.length) return "0/0";
    var n = 0, rows = t.tBodies.length ? t.tBodies[0].rows : [];
    for (var r = 0; r < rows.length; r++) {
      var cells = rows[r].cells;
      for (var c = 0; c < cells.length; c++) {
        var td = cells[c], want = [];
        if (pct.indexOf(c) >= 0) {
          var txt = (td.textContent || "").trim(), v = num(txt);
          if (v !== null) {
            if (!/%\s*$/.test(txt)) want.push("dg-pct");
            if (nocol.indexOf(c) < 0) want.push((GE ? Math.abs(v) >= T - 1e-9 : Math.abs(v) > T + 1e-9) ? "dg-red" : "dg-ok");
          }
        } else if (flag.indexOf(c) >= 0) {
          var ft = (td.textContent || "").trim();
          if (/^GAP$/i.test(ft)) want.push("dg-flag");
          // dg13 (2-Dec, V65778): AUTO pages - GAP TYPE text green when in range (">= -30% TO <= +30%"), red when beyond
          else if (INCL) { if (/^>=\s*-/.test(ft)) want.push("dg-ok"); else if (/^[<>]\s*[-+]?\d|^AUTO, NO BGT$/i.test(ft)) want.push("dg-red"); }
        }
        ["dg-pct", "dg-red", "dg-ok", "dg-flag"].forEach(function (k) {
          var on = want.indexOf(k) >= 0;
          if (td.classList.contains(k) !== on) { td.classList.toggle(k, on); n++; }
        });
      }
    }
    return pct.length + "/" + flag.length;
  }
  function clearAll() {
    var cs = document.querySelectorAll("td.dg-pct, td.dg-red, td.dg-ok, td.dg-flag");
    for (var i = 0; i < cs.length; i++) cs[i].classList.remove("dg-pct", "dg-red", "dg-ok", "dg-flag");
  }
  // ---- FIT TO SCREEN (all DISPLAY GAP pages): wrapped headings, compact cells, font shrinks until the table fits ----
  var FIT_KEY = "dgapFit", FS_MAX = 12, FS_MIN = 10, FS_STEP = 0.5;
  // dg14 (10-Dec, V64150): + the Retail HR gap reports (Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR)) - fit / wide
  // button only, without the DISPLAY GAP % / red-green formatting
  var FIT_ONLY_RE = /^\/(?:masters|reports)\/view\/hr-(?:seat-bgt-vs-act|naps-bgt-vs-act|geo-attendance|punch-location-gap)(?:[\/?#]|$)/i;
  function fitPage() { return onPage() || FIT_ONLY_RE.test(location.pathname); }   // dg4: summary + every DISPLAY GAP page
  function fitWanted() { try { return localStorage.getItem(FIT_KEY) !== "0"; } catch (e) { return true; } }
  function fitCss() {
    if (document.getElementById("dgap-fit-css")) return;
    var s = document.createElement("style");
    s.id = "dgap-fit-css";
    s.textContent =
      "html.dg-fit table.data{width:100% !important}" +
      "html.dg-fit table.data th{white-space:normal !important;overflow-wrap:break-word;word-break:normal;line-height:1.15;" +
        "padding:4px 5px !important;vertical-align:bottom;font-size:calc(var(--dg-fs,12px) - 0.5px) !important}" +
      "html.dg-fit table.data th button{white-space:normal !important;text-align:inherit}" +
      "html.dg-fit table.data th[style*='min-width: 200px'],html.dg-fit table.data th[style*='min-width: 160px']{min-width:110px !important}" +
      "html.dg-fit table.data td{padding:3px 5px !important;font-size:var(--dg-fs,12px) !important}" +
      "html.dg-fit table.data td.dg-wrap{white-space:normal !important;overflow-wrap:break-word}" +
      // a column filter popup is drawn inside its heading cell: lift that cell above the other (sticky) headings and the frozen
      // first column while the popup is open, or they cover its bottom part (Clear / OK) - 24-Nov dg5
      "table.data thead th:has([role=dialog]){z-index:60 !important;overflow:visible !important}" +
      "table.data thead th [role=dialog]{white-space:normal;text-align:left;font-size:12.5px;line-height:1.35}" +
      "#dgap-fit-btn{position:fixed;right:84px;bottom:18px;z-index:9999;font:600 12px system-ui,sans-serif;padding:6px 10px;" +
        "border-radius:6px;border:1px solid var(--border-strong,#999);background:var(--surface,#fff);color:var(--text,#222);" +
        "cursor:pointer;box-shadow:0 2px 6px rgba(0,0,0,.18)}";
    document.head.appendChild(s);
  }
  function fitBtn(on) {
    var b = document.getElementById("dgap-fit-btn");
    if (!b) {
      b = document.createElement("button");
      b.id = "dgap-fit-btn"; b.type = "button";
      b.onclick = function () {
        var now = !document.documentElement.classList.contains("dg-fit");
        try { localStorage.setItem(FIT_KEY, now ? "1" : "0"); } catch (e) { /* storage blocked: only this visit */ }
        fitState = now; run();
      };
      document.body.appendChild(b);
    }
    var label = on ? "↔ Show wide table" : "⤢ Fit table to screen";
    if (b.textContent !== label) {   // only on change: rewriting it every run would wake the observer again (endless loop)
      b.textContent = label;
      b.title = on ? "Back to V2Pulse's normal wide table (scrolls sideways)" : "Fit all columns on the screen without sideways scrolling";
    }
  }
  function fitTable(t) {
    // text cells (store name etc.) may wrap; numbers stay on one line
    var rows = t.tBodies.length ? t.tBodies[0].rows : [];
    for (var r = 0; r < rows.length; r++) for (var c = 0; c < rows[r].cells.length; c++) {
      var td = rows[r].cells[c], tx = (td.textContent || "").trim();
      var wrap = tx.length > 12 && num(tx) === null;
      if (td.classList.contains("dg-wrap") !== wrap) td.classList.toggle("dg-wrap", wrap);
    }
    var box = t.parentElement;
    while (box && box !== document.body && box.clientWidth === 0) box = box.parentElement;
    if (!box) return "-";
    // 24-Nov dg6: re-size only when the table really changed (rows / columns / width). Re-sizing on every page change made the
    // table jump, the browser fired a scroll, and V2Pulse closes a column filter popup on any scroll -> filters could not be used.
    var head = t.tHead && t.tHead.rows.length ? t.tHead.rows[t.tHead.rows.length - 1].cells.length : 0;
    var sig = rows.length + "x" + head + "@" + box.clientWidth;
    var had = t.style.getPropertyValue("--dg-fs");
    if (had && t.getAttribute("data-dg-sig") === sig) return had + " (kept)";
    t.setAttribute("data-dg-sig", sig);
    var fs = FS_MAX;
    t.style.setProperty("--dg-fs", fs + "px");
    while (t.scrollWidth > box.clientWidth + 1 && fs > FS_MIN) {   // synchronous: no flicker between steps
      fs -= FS_STEP;
      t.style.setProperty("--dg-fs", fs + "px");
    }
    return fs + "px" + (t.scrollWidth > box.clientWidth + 1 ? " (still " + (t.scrollWidth - box.clientWidth) + "px wide)" : "");
  }
  var fitState = null;
  function fitRun() {
    var root = document.documentElement;
    if (!fitPage()) {
      if (root.classList.contains("dg-fit")) root.classList.remove("dg-fit");
      var ob = document.getElementById("dgap-fit-btn"); if (ob) ob.remove();
      return "";
    }
    if (fitState === null) fitState = fitWanted();
    fitCss(); fitBtn(fitState);
    if (root.classList.contains("dg-fit") !== fitState) root.classList.toggle("dg-fit", fitState);
    if (!fitState) return " | fit off";
    if (document.querySelector("[role=dialog]")) return " | fit paused (filter open)";   // never move the table under an open popup
    var ts = document.querySelectorAll("table.data"), out = [];
    for (var i = 0; i < ts.length; i++) out.push(fitTable(ts[i]));
    return " | fit " + JSON.stringify(out);
  }
  var lastLog = "";
  function log(m) { if (m !== lastLog) { lastLog = m; try { console.info("[dgap-fmt] " + m); } catch (e) { /* no console */ } } }
  function run() {
    timer = null;
    var fit = fitRun();
    if (!onPage()) { if (document.querySelector("td.dg-pct, td.dg-red, td.dg-ok, td.dg-flag")) clearAll(); return; }
    css();
    var ts = document.querySelectorAll("main table, table");
    var seen = [], info = [];
    for (var i = 0; i < ts.length; i++) { if (seen.indexOf(ts[i]) < 0) { seen.push(ts[i]); info.push(fmtTable(ts[i])); } }
    log("on " + location.pathname + ": tables " + seen.length + ", % / GAP columns per table " + JSON.stringify(info) + fit);
  }
  var timer = null;
  function sched() { if (!timer) timer = setTimeout(run, 120); }
  // typing / ticking inside a filter popup is not a table change: ignore those mutations
  function inPopup(n) { var e = n && (n.nodeType === 1 ? n : n.parentElement); return !!(e && e.closest && e.closest("[role=dialog]")); }
  var obs = new MutationObserver(function (recs) {
    for (var i = 0; i < recs.length; i++) if (!inPopup(recs[i].target)) { sched(); return; }
  });
  obs.observe(document.body || document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", sched);
  window.addEventListener("resize", sched);
  sched();
  window.__dgapFmt = { stop: function () {
    obs.disconnect(); clearAll();
    document.documentElement.classList.remove("dg-fit");
    var b = document.getElementById("dgap-fit-btn"); if (b) b.remove();
  }, run: run, version: "20261210dg14" };
})();
