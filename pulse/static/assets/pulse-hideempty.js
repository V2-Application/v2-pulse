/* 17-Nov-2026: HIDE EMPTY COLUMNS AFTER FILTERING - "PLANOGRAM LIVE - NATIONAL MODEL (DPN) DETAIL" (Planning, dynamic report)
   Request: when the viewer filters the report (slicers at the top, or a column's own filter), any column whose values are
   ALL zero / null / blank in the rows that are left is hidden. Unfilter and it comes back.
   - Plain tables only (table.data.zebra.xl). "Rows by" tree tables load level by level, so they are left alone.
   - Empty cell = "", "—", "-", "(blank)" or a zero ("0", "0.00", "0.0%", "₹0", "0 L", "0 Cr").
   - Never hidden: the first column (row label), and a column with its own filter on (its funnel stays reachable).
   - No rows left -> nothing is hidden. The Total row does not count.
   - The table header shows "N empty columns hidden · Show"; "Show" brings them back for that table until reload.
   Loaded from index.html: <script defer src="/assets/pulse-hideempty.js?v=20261118he4"></script>
   (18-Nov-2026: the second block below does the same on the Masters page.)
   To use it on another dynamic report, add its id to REPORT_IDS or its title to TITLES. */
(function () {
  "use strict";
  var REPORT_IDS = [];                                          // optional: "/reports/dynamic/<id>" ids
  var TITLES = [/NATIONAL\s+MODEL\s*\(\s*DPN\s*\)\s*DETAIL/i];  // matched against the page title (h1)
  var EMPTY = /^(?:|—|-|\(blank\)|[₹(+\-\s]*0+(?:[.,]0+)?\s*(?:%|L|Cr|K|lakh|lakhs|crore|crores)?\)?)$/i;

  function onReport() {
    var m = /^\/reports\/dynamic\/([^\/?#]+)/.exec(location.pathname);
    if (!m) return false;
    if (REPORT_IDS.indexOf(decodeURIComponent(m[1])) >= 0) return true;
    var h = document.querySelector("main h1") || document.querySelector("h1");
    var t = h ? (h.textContent || "").trim() : "";
    for (var i = 0; i < TITLES.length; i++) if (TITLES[i].test(t)) return true;
    return false;
  }

  function txt(c) { return (c.textContent || "").replace(/\s+/g, " ").trim(); }
  function isEmpty(c) { return EMPTY.test(txt(c)); }

  function setShown(cell, show) {
    if (show) { if (cell.hasAttribute("data-he")) { cell.removeAttribute("data-he"); cell.style.display = ""; } }
    else if (cell.style.display !== "none") { cell.setAttribute("data-he", "1"); cell.style.display = "none"; }
  }

  function note(sec, n, showing, names) {
    var hd = sec.querySelector(":scope > header");
    var el = sec.querySelector(":scope > header > .he-note");
    if (!n) { if (el) el.style.display = "none"; return; }
    if (!hd) return;
    if (!el) {
      el = document.createElement("span");
      el.className = "he-note";
      el.style.cssText = "display:inline-flex;align-items:center;gap:4px;font-size:11px;color:var(--text-3);white-space:nowrap";
      var s = document.createElement("span");
      var b = document.createElement("button");
      b.type = "button"; b.className = "btn btn-sm btn-ghost";
      b.style.cssText = "min-height:20px;font-size:11px;padding:0 6px";
      b.addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (sec.getAttribute("data-he-show") === "1") sec.removeAttribute("data-he-show"); else sec.setAttribute("data-he-show", "1");
        sched();
      });
      el.appendChild(s); el.appendChild(b);
      var h3 = hd.querySelector("h3");
      if (h3 && h3.nextSibling) hd.insertBefore(el, h3.nextSibling); else hd.appendChild(el);
    }
    el.style.display = "inline-flex";
    var label = showing ? n + " column" + (n === 1 ? " is" : "s are") + " all zero / blank"
                        : n + " empty column" + (n === 1 ? "" : "s") + " hidden";
    var btn = showing ? "Hide" : "Show";
    if (el.firstChild.textContent !== label) el.firstChild.textContent = label;
    if (el.lastChild.textContent !== btn) el.lastChild.textContent = btn;
    var tip = names.join(", ");
    if (el.title !== tip) el.title = tip;
  }

  function doTable(t) {
    var sec = t.closest("section.card");
    var head = t.tHead && t.tHead.rows[0];
    var body = t.tBodies[0];
    if (!head || !body) return;
    var nCol = head.cells.length, rows = body.rows, hide = [], names = [], i, j;
    for (j = 0; j < nCol; j++) hide.push(false);
    if (rows.length > 0) {
      for (j = 1; j < nCol; j++) {                      // column 0 (row label) always stays
        var th = head.cells[j];
        if (th.querySelector('button[title^="Filtered"]')) continue;   // its own filter is on
        var all = true;
        for (i = 0; i < rows.length && all; i++) { var c = rows[i].cells[j]; if (c && !isEmpty(c)) all = false; }
        if (all) { hide[j] = true; names.push(txt(th)); }
      }
    }
    var showing = !!sec && sec.getAttribute("data-he-show") === "1";
    var groups = [t.tHead, body].concat(t.tFoot ? [t.tFoot] : []);
    for (var g = 0; g < groups.length; g++) {
      var rs = groups[g].rows;
      for (i = 0; i < rs.length; i++) {
        if (rs[i].cells.length !== nCol) continue;        // only rows laid out like the header row
        for (j = 0; j < nCol; j++) setShown(rs[i].cells[j], showing || !hide[j]);
      }
    }
    if (sec) note(sec, names.length, showing, names);
  }

  function clearAll() {
    var cs = document.querySelectorAll("[data-he]");
    for (var i = 0; i < cs.length; i++) { cs[i].removeAttribute("data-he"); cs[i].style.display = ""; }
    var ns = document.querySelectorAll(".he-note");
    for (var k = 0; k < ns.length; k++) ns[k].style.display = "none";
  }

  function run() {
    if (!onReport()) { if (document.querySelector("[data-he]")) clearAll(); return; }
    var ts = document.querySelectorAll("main section.card table.data.zebra.xl:not(.tree)");
    for (var i = 0; i < ts.length; i++) doTable(ts[i]);
  }

  var timer = 0;
  function sched() { if (timer) return; timer = setTimeout(function () { timer = 0; try { run(); } catch (e) { /* never break the page */ } }, 120); }
  function start() { new MutationObserver(sched).observe(document.body, { childList: true, subtree: true, characterData: true }); sched(); }
  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
})();

/* 18-Nov-2026: SAME RULE ON THE MASTERS PAGE - Masters > MERCH > PLANNOGRAM & DPN > "PLANOGRAM LIVE - NATIONAL MODEL (DPN) DETAIL"
   (/masters/view/planogram-live-model).
   No filter -> the table stays exactly as it is. Only while a filter (chip, column funnel or search) is on:
   the check is done on the rows the user sees in the grid: the grid shows the
   filtered rows, so every column that is zero / null / blank in all of those rows is hidden. Remove the filter and the
   columns that have data again come back by themselves.
   - Never hidden: the first column (PLAN MONTH), and a column whose own funnel filter is on.
   - Empty cell = "", "-", "—", "(blank)", "null" or a zero ("0", "0.00", "0%", "₹0", "0 L", "0 Cr").
   - No rows on screen -> nothing is hidden.
   - Next to "Clear all" (or above the grid): "N empty columns hidden · Show" ("Show" / "Hide" toggles; hover lists them).
   - Only hides with CSS; the Columns picker, CSV export and the row pop-up are not changed.
   To use it on another master, add its code to MASTER_CODES (or "*" for every master). */
(function () {
  "use strict";
  var MASTER_CODES = ["planogram-live-model"];
  var TITLES = [/NATIONAL\s+MODEL\s*\(\s*DPN\s*\)\s*DETAIL/i];
  var EMPTY = /^(?:|—|-|\(blank\)|null|nan|[₹(+\-\s]*0+(?:[.,]0+)?\s*(?:%|L|Cr|K|lakh|lakhs|crore|crores)?\)?)$/i;
  var TITLE_SUFFIX = /\s+-\s+drag to move.*$/i;

  var styleEl = null, noteEl = null, showAll = false, lastSig = "";

  function onMaster() {
    if (MASTER_CODES.indexOf("*") >= 0 && /^\/masters\//.test(location.pathname)) return true;
    var path = decodeURIComponent(location.pathname);
    for (var c = 0; c < MASTER_CODES.length; c++) if (MASTER_CODES[c] !== "*" && path.indexOf("/" + MASTER_CODES[c]) >= 0) return true;
    var h = document.querySelector("main h1") || document.querySelector("h1");
    var t = h ? (h.textContent || "").trim() : "";
    for (var i = 0; i < TITLES.length; i++) if (TITLES[i].test(t)) return true;
    return false;
  }

  function txt(c) { return (c.textContent || "").replace(/\s+/g, " ").trim(); }
  function headLabel(th) { return (th.getAttribute("title") || "").replace(TITLE_SUFFIX, "").trim() || txt(th); }

  function ensureStyle() {
    if (!styleEl) { styleEl = document.createElement("style"); styleEl.id = "he-master-style"; document.head.appendChild(styleEl); }
    return styleEl;
  }

  function clearAll() {
    if (styleEl && styleEl.textContent) styleEl.textContent = "";
    if (noteEl) noteEl.style.display = "none";
    var g = document.querySelectorAll("th[data-he-cs]");
    for (var i = 0; i < g.length; i++) { g[i].colSpan = Number(g[i].getAttribute("data-he-cs")); g[i].style.display = ""; g[i].removeAttribute("data-he-cs"); }
    lastSig = "";
  }

  function placeNote(t, n, names) {
    if (!n) { if (noteEl) noteEl.style.display = "none"; return; }
    if (!noteEl) {
      noteEl = document.createElement("span");
      noteEl.className = "he-note";
      noteEl.style.cssText = "display:inline-flex;align-items:center;gap:4px;font-size:12px;color:var(--text-3);white-space:nowrap";
      noteEl.appendChild(document.createElement("span"));
      var b = document.createElement("button");
      b.type = "button"; b.className = "btn btn-sm btn-ghost";
      b.style.cssText = "min-height:22px;font-size:12px;padding:0 6px";
      b.addEventListener("click", function (ev) { ev.stopPropagation(); showAll = !showAll; lastSig = ""; sched(); });
      noteEl.appendChild(b);
    }
    // next to "Clear all"; if that button is not there, just above the grid card
    var clear = null, bs = document.querySelectorAll("main button");
    for (var i = 0; i < bs.length; i++) if (txt(bs[i]) === "Clear all") { clear = bs[i]; break; }
    if (clear) { if (clear.nextSibling !== noteEl) clear.parentNode.insertBefore(noteEl, clear.nextSibling); noteEl.style.margin = ""; }
    else {
      var card = t.closest(".card") || t.parentNode;
      if (card.previousSibling !== noteEl) card.parentNode.insertBefore(noteEl, card);
      noteEl.style.margin = "0 0 6px";
    }
    noteEl.style.display = "inline-flex";
    var label = showAll ? n + " column" + (n === 1 ? " is" : "s are") + " all zero / blank" : n + " empty column" + (n === 1 ? "" : "s") + " hidden";
    if (noteEl.firstChild.textContent !== label) noteEl.firstChild.textContent = label;
    var bt = showAll ? "Hide" : "Show";
    if (noteEl.lastChild.textContent !== bt) noteEl.lastChild.textContent = bt;
    var tip = names.join(", ");
    if (noteEl.title !== tip) noteEl.title = tip;
  }

  // the data grid = the table with the most header cells (works whatever classes the live build gives it)
  function findTable() {
    var ts = document.querySelectorAll("table"), best = null, bestN = 0;
    for (var i = 0; i < ts.length; i++) {
      if (!ts[i].tHead || !ts[i].tBodies[0]) continue;
      var hr = ts[i].tHead.querySelector("tr:not(.grp-row)");
      var n = hr ? hr.cells.length : 0;
      if (n > bestN) { best = ts[i]; bestN = n; }
    }
    return best;
  }

  // filtered = a filter chip / search in the address (?f=[...] or ?q=...) or a column funnel that is on
  function isFiltered(hr) {
    // the page draws "Clear all" only while a filter chip or search is on - the surest sign
    var bs = document.querySelectorAll("button");
    for (var b = 0; b < bs.length; b++) if (txt(bs[b]) === "Clear all") return true;
    if (document.querySelector("main .chip, main [class*='chip']") && /is one of|contains|=|≠|>|<|is not|starts with|on or/i.test(txt(document.querySelector("main .chip, main [class*='chip']")))) return true;
    try {
      var p = new URLSearchParams(location.search);
      if ((p.get("q") || "").trim()) return true;
      var f = JSON.parse(p.get("f") || "[]");
      if (Array.isArray(f) && f.length) return true;
    } catch (e) { /* bad address value: fall through to the funnel check */ }
    if (hr && hr.querySelector('button[title^="Filtered"]')) return true;
    var inp = document.querySelector('main input[type="search"]');
    return !!(inp && inp.value.trim());
  }

  var lastLog = "";
  function log(msg) { if (msg !== lastLog) { lastLog = msg; try { console.info("[hide-empty] " + msg); } catch (e) { /* no console */ } } }

  function run() {
    if (!onMaster()) { log("not on the DPN DETAIL master page (" + location.pathname + ")"); clearAll(); return; }
    var t = findTable();
    if (!t) { log("no data table found on the page - send this to Claude: tables=" + document.querySelectorAll("table").length); clearAll(); return; }
    t.setAttribute("data-he-grid", "1");
    var hr = t.tHead.querySelector("tr:not(.grp-row)");
    if (!hr) return;
    var nCol = hr.cells.length, rows = t.tBodies[0].rows, hide = [], names = [], i, j;

    // not filtered -> keep the table exactly as it is (nothing hidden)
    if (!isFiltered(hr)) { clearAll(); log("no filter on - table shown as it is (url: " + location.search + ")"); return; }

    // decide from the rows on screen (= the filtered rows)
    var data = [];
    for (i = 0; i < rows.length; i++) if (rows[i].cells.length === nCol) data.push(rows[i]);
    if (data.length) {
      for (j = 1; j < nCol; j++) {                                  // column 0 always stays
        var th = hr.cells[j];
        if (th.querySelector('button[title^="Filtered"]')) continue;   // its own funnel filter is on
        var all = true;
        for (i = 0; i < data.length && all; i++) if (!EMPTY.test(txt(data[i].cells[j]))) all = false;
        if (all) { hide.push(j); names.push(headLabel(th)); }
      }
    }

    var on = showAll ? [] : hide;
    var sig = nCol + "|" + on.join(",") + "|" + showAll;
    if (sig !== lastSig) {
      lastSig = sig;
      var css = on.map(function (k) {
        return "table[data-he-grid]>thead>tr:not(.grp-row)>th:nth-child(" + (k + 1) + "),table[data-he-grid]>tbody>tr>td:nth-child(" + (k + 1) + ")";
      }).join(",");
      ensureStyle().textContent = css ? css + "{display:none!important}" : "";
    }

    // group header row ("A | B" labels): shrink each group's span by its hidden columns
    var grp = t.tHead.querySelector("tr.grp-row");
    if (grp) {
      var pos = 0, hid = {};
      on.forEach(function (k) { hid[k] = 1; });
      for (var g = 0; g < grp.cells.length; g++) {
        var c = grp.cells[g];
        var full = c.hasAttribute("data-he-cs") ? Number(c.getAttribute("data-he-cs")) : c.colSpan;
        var gone = 0; for (var k = pos; k < pos + full; k++) if (hid[k]) gone++;
        pos += full;
        if (gone) {
          if (!c.hasAttribute("data-he-cs")) c.setAttribute("data-he-cs", String(full));
          if (c.colSpan !== Math.max(1, full - gone)) c.colSpan = Math.max(1, full - gone);
          var d = gone >= full ? "none" : ""; if (c.style.display !== d) c.style.display = d;
        } else if (c.hasAttribute("data-he-cs")) { c.colSpan = full; c.style.display = ""; c.removeAttribute("data-he-cs"); }
      }
    }
    placeNote(t, names.length, names);
    log("grid: " + nCol + " columns, " + data.length + " rows on screen -> " + names.length + " empty column(s)" +
        (names.length ? (showAll ? " (shown: Show is on)" : " hidden: " + names.join(", ")) : ""));
  }

  var timer = 0;
  function sched() { if (timer) return; timer = setTimeout(function () { timer = 0; try { run(); } catch (e) { log("error: " + (e && e.message)); } }, 150); }
  function start() {
    new MutationObserver(sched).observe(document.body, { childList: true, subtree: true, characterData: true });
    window.addEventListener("popstate", sched);
    setInterval(sched, 1000);            // safety net: re-check every second (cheap) in case a change is missed
    sched();
  }
  if (window.__heMasterOn) { log("already running in this tab - press F5 and paste again"); return; }
  window.__heMasterOn = true;
  log("started");
  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
})();
