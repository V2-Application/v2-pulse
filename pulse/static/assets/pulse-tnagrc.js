/* 19-Nov-2026: T&A GRC PEND PO WISE report (Dynamic report b7398d21) - Vaibhav's UI mail of 19-Nov, points 1a, 6, 7, 9, 12, 17,
   on THIS report only (every other report is left alone). Works on the report's "Rows by" tables (table.data.tree):
   - 1a  a yellow divider line before PEND PO QTY and before GRID-OTB-NEG-COUNT, as the MIS Excel's yellow columns;
   - 6   a horizontal scroll bar pinned to the bottom of the window while the table is on screen (moves with the table);
   - 7   a small "x" in each column heading (on hover) hides that column - the same as unticking it under "Columns";
   - 9   "Freeze up to" - pick a column: it and every column before it stay on the left while the rest scroll sideways
         (remembered per tab in this browser);
   - 12  the report's filter bar stays at the top of the screen while the page scrolls;
   - 17  a row count above the table: "N of M PO lines" on the PO-line tabs (M = every pending line), "N rows" elsewhere.
   Only adds a stylesheet and small controls around the app's own table; nothing is saved on the server.
   Loaded from index.html: <script defer src="/assets/pulse-tnagrc.js?v=20261119tg1"></script>. Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulseTnaGrc) return;
  window.__pulseTnaGrc = true;
  var IDS = ["b7398d21-a501-5a9f-9cbb-84835c9d2efe", "tna-demo"];   // tna-demo = the offline mock of the same report
  var DATASET = "tna_grc_pend", LINES_MEASURE = "rows";
  var DIVIDE_BEFORE_LABEL = /^PEND PO QTY$/i, DIVIDE_BEFORE_BAND = /^GRID-OTB-NEG-COUNT$/i;
  var TOP_BAR = 56;   // the app's own top bar (h-14)
  var obs = null, raf = 0, bar = null, barBox = null, totalLines = null, totalAsked = false, style = null;

  function rid() { var m = /^\/reports\/dynamic\/([^\/?#]+)/.exec(location.pathname); return m ? decodeURIComponent(m[1]) : null; }
  function on() { return IDS.indexOf(rid() || "") >= 0; }
  function tabKey() { return rid() + ":" + (new URLSearchParams(location.search).get("page") || "0"); }
  function load(k, d) { try { var v = localStorage.getItem(k); return v === null ? d : v; } catch (e) { return d; } }
  function save(k, v) { try { if (v) localStorage.setItem(k, v); else localStorage.removeItem(k); } catch (e) { /* private mode */ } }
  function labelOf(th) {
    var b = th.querySelector(".th-btn"); var t = (b ? b.textContent : th.textContent) || "";
    return t.replace(/\s*[▼▲]\s*$/, "").replace(/\s+/g, " ").trim();
  }

  function css() {
    if (style) return;
    style = document.createElement("style");
    style.textContent = [
      "body[data-tnagrc] .toolbar.mb-2{position:sticky;top:" + TOP_BAR + "px;z-index:25;background:var(--bg);padding-top:4px;padding-bottom:4px}",
      "body[data-tnagrc] table.tree thead tr:last-child th{position:sticky}",
      ".tg-x{display:none;position:absolute;top:1px;right:1px;width:15px;height:15px;line-height:13px;padding:0;border:1px solid var(--border);border-radius:3px;background:var(--surface);color:var(--muted);font-size:11px;cursor:pointer;z-index:4}",
      "body[data-tnagrc] table.tree thead tr:last-child th:hover .tg-x{display:block}",
      ".tg-x:hover{color:var(--bad,#c00);border-color:currentColor}",
      ".tg-div{box-shadow:inset 4px 0 0 #facc15}",
      ".tg-tools{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center;font-size:12px;margin:0 0 4px}",
      ".tg-tools select{font-size:12px;min-height:24px;max-width:240px}",
      ".tg-bar{position:fixed;bottom:0;height:16px;overflow-x:auto;overflow-y:hidden;z-index:40;background:var(--surface);border-top:1px solid var(--border);display:none}",
      ".tg-bar>div{height:1px}"
    ].join("\n");
    document.head.appendChild(style);
  }

  // the column index -> band name, from the band heading row (colSpans)
  function bandsOf(table) {
    var rows = table.tHead ? table.tHead.rows : []; if (rows.length < 2) return null;
    var out = [], cells = rows[0].cells;
    for (var i = 0; i < cells.length; i++) {
      var n = cells[i].colSpan || 1, name = (cells[i].textContent || "").replace(/^[▸▾]\s*/, "").replace(/\s*\(\d+\)\s*$/, "").trim();
      for (var j = 0; j < n; j++) out.push(name);
    }
    return out;
  }
  function headRow(table) { var r = table.tHead && table.tHead.rows; return r && r.length ? r[r.length - 1] : null; }
  function bodyRows(table, n) {
    var out = [], b = table.tBodies[0]; if (!b) return out;
    for (var i = 0; i < b.rows.length; i++) if (b.rows[i].cells.length === n) out.push(b.rows[i]);
    return out;
  }

  // 1a: yellow dividers
  function dividers(table, hr, bands) {
    var idx = [];
    for (var i = 1; i < hr.cells.length; i++) {
      var lab = labelOf(hr.cells[i]);
      if (DIVIDE_BEFORE_LABEL.test(lab)) idx.push(i);
      else if (bands && DIVIDE_BEFORE_BAND.test(bands[i] || "") && !DIVIDE_BEFORE_BAND.test(bands[i - 1] || "")) idx.push(i);
    }
    var rows = [hr].concat(bodyRows(table, hr.cells.length));
    rows.forEach(function (r) {
      for (var i = 1; i < r.cells.length; i++) {
        var want = idx.indexOf(i) >= 0, has = r.cells[i].classList.contains("tg-div");
        if (want !== has) r.cells[i].classList.toggle("tg-div", want);
      }
    });
  }

  // 7: hide a column from its heading - ticks it off under the table's own "Columns" box
  function hideCol(root, th, band) {
    var lab = labelOf(th);
    var btn = Array.prototype.find.call(root.querySelectorAll("button"), function (b) { return /^Columns/.test((b.textContent || "").trim()); });
    if (!btn) return;
    if (btn.getAttribute("aria-expanded") !== "true") btn.click();
    setTimeout(function () {
      var dlg = root.querySelector('[role="dialog"][aria-label="Columns"]'); if (!dlg) return;
      var groups = dlg.querySelectorAll(".mb-1\\.5"), labels = [];
      Array.prototype.forEach.call(groups, function (g) {
        var head = g.querySelector("span.uppercase");
        if (band && head && head.textContent.trim().toUpperCase() !== band.toUpperCase()) return;
        Array.prototype.forEach.call(g.querySelectorAll("label"), function (l) { labels.push(l); });
      });
      var hit = labels.find(function (l) { var s = l.querySelector(".truncate"); return s && s.textContent.trim() === lab; });
      if (hit) { var box = hit.querySelector("input[type=checkbox]"); if (box && box.checked) box.click(); }
      if (btn.getAttribute("aria-expanded") === "true") btn.click();
    }, 0);
  }
  function hideButtons(root, hr, bands) {
    for (var i = 1; i < hr.cells.length; i++) {
      var th = hr.cells[i]; if (!th.querySelector(".th-btn") || th.querySelector(".tg-x")) continue;
      var x = document.createElement("button");
      x.type = "button"; x.className = "tg-x"; x.textContent = "×"; x.title = "Hide this column (bring it back under Columns)";
      x.setAttribute("aria-label", "Hide column " + labelOf(th));
      (function (cell, band) { x.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); hideCol(root, cell, band); }); })(th, bands ? bands[i] : null);
      th.appendChild(x);
    }
  }

  // 9: freeze the first n columns after the row label
  function freeze(table, hr, n) {
    var cells = hr.cells, lefts = [], acc = cells[0] ? cells[0].offsetWidth : 0;
    for (var i = 1; i < cells.length; i++) { lefts[i] = acc; acc += cells[i].offsetWidth; }
    // the block headings above: one that lies wholly over frozen columns stays with them
    var head = table.tHead.rows;
    if (head.length > 1) {
      var col = 1, bc = head[0].cells;
      for (var b = 1; b < bc.length; b++) {
        var span = bc[b].colSpan || 1, inside = n > 0 && col + span - 1 <= n, th = bc[b];
        if (inside) { th.style.position = "sticky"; th.style.left = lefts[col] + "px"; th.style.zIndex = "3"; th.setAttribute("data-tgf", "1"); }
        else if (th.getAttribute("data-tgf")) { th.style.position = ""; th.style.left = ""; th.style.zIndex = ""; th.removeAttribute("data-tgf"); }
        col += span;
      }
    }
    var rows = [hr].concat(bodyRows(table, cells.length));
    rows.forEach(function (r, ri) {
      for (var i = 1; i < r.cells.length; i++) {
        var c = r.cells[i], want = i <= n;
        if (want) {
          var l = lefts[i] + "px";
          if (c.style.left !== l) { c.style.position = "sticky"; c.style.left = l; c.style.zIndex = ri === 0 ? "3" : "1"; }
          if (ri > 0 && !c.getAttribute("data-tgf")) {
            var bg = getComputedStyle(r).backgroundColor;
            c.style.background = bg && bg !== "rgba(0, 0, 0, 0)" && bg !== "transparent" ? bg : "var(--surface)";
          }
          c.style.boxShadow = i === n ? "2px 0 0 var(--border)" : "";
          c.setAttribute("data-tgf", "1");
        } else if (c.getAttribute("data-tgf")) {
          c.style.position = ""; c.style.left = ""; c.style.zIndex = ""; c.style.boxShadow = "";
          if (ri > 0) c.style.background = "";
          c.removeAttribute("data-tgf");
        }
      }
    });
  }

  // 17 + 9: the line above the table (row count, Freeze up to)
  function tools(root, box, table, hr) {
    var t = root.querySelector(":scope > .tg-tools");
    if (!t) {
      t = document.createElement("div"); t.className = "tg-tools";
      t.innerHTML = '<span class="tg-count muted"></span><label class="muted">Freeze up to <select class="input tg-frz"></select></label>';
      root.insertBefore(t, box);
      t.querySelector(".tg-frz").addEventListener("change", function (e) { save("pulse.tnagrc.freeze:" + tabKey(), e.target.value); schedule(); });
    }
    // freeze choices = the column headings now shown
    var sel = t.querySelector(".tg-frz"), labs = [];
    for (var i = 1; i < hr.cells.length; i++) labs.push(labelOf(hr.cells[i]) || "(folded)");
    var sig = labs.join("|");
    if (sel.getAttribute("data-sig") !== sig) {
      sel.innerHTML = "";
      var o0 = document.createElement("option"); o0.value = ""; o0.textContent = "(only the row label)"; sel.appendChild(o0);
      labs.forEach(function (l, k) { var o = document.createElement("option"); o.value = String(k + 1); o.textContent = (k + 1) + ". " + l; sel.appendChild(o); });
      sel.setAttribute("data-sig", sig);
    }
    var n = Math.min(Number(load("pulse.tnagrc.freeze:" + tabKey(), "")) || 0, labs.length);
    if (sel.value !== String(n || "")) sel.value = n ? String(n) : "";
    // row count: the rows of the deepest level on screen
    var rows = bodyRows(table, hr.cells.length).slice(1), pads = rows.map(function (r) { return parseFloat(r.cells[0].style.paddingLeft) || 0; });
    var deep = pads.length ? Math.max.apply(null, pads) : 0, shown = pads.filter(function (p) { return p === deep; }).length, matching = shown;
    // each group that pages its rows says "x of y rows shown": the y - x rows not drawn yet are matching too
    Array.prototype.forEach.call(table.querySelectorAll("tbody td[colspan] span"), function (sp) {
      var m = /([\d,]+) of ([\d,]+) rows shown/.exec(sp.textContent || "");
      if (m) matching += Number(m[2].replace(/,/g, "")) - Number(m[1].replace(/,/g, ""));
    });
    // "PO lines" only when the rows on screen are the PO-line level (every level down to it is open)
    var levels = (hr.cells[0].textContent || "").split("›"), nPads = pads.filter(function (p, k) { return pads.indexOf(p) === k; }).length;
    var isLines = /PO line/i.test(levels[levels.length - 1]) && nPads === levels.length;
    var txt = isLines ? matching.toLocaleString("en-IN") + (totalLines !== null ? " of " + totalLines.toLocaleString("en-IN") : "") + " PO lines" + (matching > shown ? " (" + shown.toLocaleString("en-IN") + " shown)" : "")
                      : matching.toLocaleString("en-IN") + " rows";
    var cnt = t.querySelector(".tg-count"); if (cnt.textContent !== txt) cnt.textContent = txt;
    if (isLines && !totalAsked) askTotal();
    return n;
  }
  function askTotal() {
    totalAsked = true;
    var csrf = decodeURIComponent((document.cookie.match(/(?:^|; )pulse_csrf=([^;]*)/) || [])[1] || "");
    fetch("/api/v1/bi/query", { method: "POST", credentials: "include", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
      body: JSON.stringify({ dataset: DATASET, dims: [], measures: [LINES_MEASURE], filters: [] }) })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { var rows = j && (j.data || j).rows; var v = rows && rows[0] && Number(rows[0][0]); if (v > 0) { totalLines = v; schedule(); } })
      .catch(function () { /* the count just shows without "of M" */ });
  }

  // 6: the pinned scroll bar for the table on screen
  function pinBar(box) {
    if (!bar) {
      bar = document.createElement("div"); bar.className = "tg-bar"; bar.appendChild(document.createElement("div"));
      bar.addEventListener("scroll", function () { if (barBox && Math.abs(barBox.scrollLeft - bar.scrollLeft) > 1) barBox.scrollLeft = bar.scrollLeft; });
      document.body.appendChild(bar);
    }
    if (barBox !== box) {
      if (barBox) barBox.removeEventListener("scroll", syncBar);
      barBox = box; if (box) box.addEventListener("scroll", syncBar);
    }
    placeBar();
  }
  function syncBar() { if (bar && barBox && Math.abs(barBox.scrollLeft - bar.scrollLeft) > 1) bar.scrollLeft = barBox.scrollLeft; }
  function placeBar() {
    if (!bar) return;
    var b = barBox, show = false;
    if (b && b.isConnected && on()) {
      var r = b.getBoundingClientRect();
      show = b.scrollWidth > b.clientWidth + 2 && r.top < innerHeight - 40 && r.bottom > innerHeight - 2;
      if (show) {
        bar.style.left = r.left + "px"; bar.style.width = b.clientWidth + "px";
        bar.firstChild.style.width = b.scrollWidth + "px"; syncBar();
      }
    }
    bar.style.display = show ? "block" : "none";
  }

  function apply() {
    raf = 0;
    if (!on()) { document.body.removeAttribute("data-tnagrc"); if (bar) bar.style.display = "none"; return; }
    css();
    if (obs) obs.disconnect();
    try {
      document.body.setAttribute("data-tnagrc", "1");
      var tables = document.querySelectorAll("table.data.tree"), shownBox = null;
      Array.prototype.forEach.call(tables, function (table) {
        var box = table.parentElement, root = box && box.parentElement, hr = headRow(table);
        if (!root || !hr || hr.cells.length < 2) return;
        var bands = bandsOf(table);
        dividers(table, hr, bands);
        hideButtons(root, hr, bands);
        var n = tools(root, box, table, hr);
        freeze(table, hr, n);
        var r = box.getBoundingClientRect(); if (!shownBox && r.height > 0) shownBox = box;
      });
      pinBar(shownBox);
    } finally {
      if (obs) obs.observe(document.body, { childList: true, subtree: true, characterData: true });
    }
  }
  function schedule() { if (!raf) raf = setTimeout(apply, 60); }   // a timer, not requestAnimationFrame: it also runs in a background tab

  obs = new MutationObserver(schedule);
  obs.observe(document.body, { childList: true, subtree: true, characterData: true });
  window.addEventListener("scroll", placeBar, { passive: true });
  window.addEventListener("resize", schedule);
  window.addEventListener("popstate", schedule);
  schedule();
})();
