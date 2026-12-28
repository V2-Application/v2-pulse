/* pulse-dqgap.js - IT > DATA GAP ACROSS PLATFORMS (report 63c71492, 28-Dec-2026, V60755).
   Colours the source cells of the report's tables: green = the source matches the primary source, red = a gap.
   Primary sources: Inventory = SAP, Sales = AX-Central while AX-Local is not connected, PO = SRM (primary cells stay plain).
   How: each table also asks for hidden "gap" measures (dataset dq_gap: inv_g_*, sal_g_*, po_g_*; 0 = within tolerance,
   tolerances in the Snowflake view PULSE.V_DQ_GAP). This add-on keeps the /bi/query answers of dataset dq_gap and, per table
   row, colours each source cell by its gap measure. Display only: nothing is saved, data / sorting / downloads unchanged.
   Also on this report: a table box shows no scroll bar when its content fits (the table's 1-2 px border overflow made a
   sideways bar that hid the one row of the summary tables).
   LIVE: pulse/static/assets/pulse-dqgap.js + in pulse/static/index.html
     <script defer src="/assets/pulse-dqgap.js?v=20261228dq1"></script>        Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulseDqGap) return;
  var answers = [];   // newest first: {columns, rows, t}
  window.__pulseDqGap = { answers: answers };
  var RIDS = ["63c71492-d577-4294-89ee-503685699ab6", "b689aadb-718f-4a58-b71a-bd9ff92cdece"];   // v1 and v2 (Master Gap Report)
  var DS = "dq_gap", DSS = ["dq_gap", "dq_gap2"];   // dataset of v1 / v2
  // source measure -> its gap measure
  var PAIR = {
    inv_sf_rows: "inv_g_rows", inv_sf_val: "inv_g_val", inv_sf_qty: "inv_g_qty",
    sal_sap_val: "sal_g_sap_val", sal_sf_val: "sal_g_sf_val",
    po_sap_rows: "po_g_sap_rows", po_sap_val: "po_g_sap_val", po_sap_qty: "po_g_sap_qty",
    po_sf_rows: "po_g_sf_rows", po_sf_val: "po_g_sf_val", po_sf_qty: "po_g_sf_qty",
    ven_sap_rows: "ven_g_sap_rows", ven_sf_rows: "ven_g_sf_rows",
    art_sap_rows: "art_g_sap_rows", art_sf_rows: "art_g_sf_rows", art_axc_rows: "art_g_axc_rows",
    art_sf_var: "art_g_sf_var", art_axc_var: "art_g_axc_var",
    ms_qty: "ms_g_qty", ms_val: "ms_g_val", ms_rows: "ms_g_rows"
  };
  var OK = "dqgap-ok", BAD = "dqgap-bad";

  function on() { return RIDS.some(function (r) { return location.pathname.indexOf("/reports/dynamic/" + r) === 0; }); }

  var st = document.createElement("style");
  st.textContent =
    "td." + OK + "{background:#DCFCE7!important;color:#14532D!important}" +
    "td." + BAD + "{background:#FEE2E2!important;color:#991B1B!important;font-weight:600}";
  (document.head || document.documentElement).appendChild(st);

  var f0 = window.fetch;
  window.fetch = function (input, init) {
    var p = f0.apply(this, arguments);
    try {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      if (on() && /\/bi\/query(\?|$)/.test(url) && init && typeof init.body === "string" && init.body.indexOf(DS) >= 0) {
        var req = JSON.parse(init.body);
        if (DSS.indexOf(req.dataset) >= 0) {
          p.then(function (r) { return r.clone().json(); }).then(function (j) {
            var d = j && j.data;
            if (!d || !d.columns || !d.rows) return;
            answers.unshift({ columns: d.columns, rows: d.rows, t: Date.now() });
            if (answers.length > 60) answers.length = 60;
            soon();
          }).catch(function (e) { window.__pulseDqGap.err = String(e); });
        }
      }
    } catch (e) { window.__pulseDqGap.err = String(e); }
    return p;
  };

  function txt(el) { return (el.textContent || "").replace(/[\u2191\u2193]/g, "").replace(/\s+/g, " ").trim(); }

  // heading -> answer column, in column order. A heading may show the label shortened to its last words
  // (the table shows "Snowflake Rows" as "Rows" next to other Snowflake columns), so a label ending in " " + heading counts.
  function matchCols(a, heads) {
    var out = [], j = 0, cols = a.columns;
    for (var h = 0; h < heads.length; h++) {
      var hit = -1;
      for (var k = j; k < cols.length; k++) {
        var l = cols[k].label;
        if (l === heads[h] || (heads[h] && l.slice(-heads[h].length - 1) === " " + heads[h])) { hit = k; break; }
      }
      if (hit < 0) return null;
      out.push(hit); j = hit + 1;
    }
    return out;
  }
  function answerFor(heads) {   // answer whose columns cover every visible heading in order, with the fewest columns left over
    var best = null, left = 1e9;   // (answers are newest first, so a tie keeps the newest)
    for (var i = 0; i < answers.length; i++) {
      var m = matchCols(answers[i], heads);
      if (!m || !answers[i].columns.some(function (c) { return PAIR[c.key]; })) continue;
      var extra = answers[i].columns.length - m.length;
      if (extra < left) { best = { a: answers[i], m: m }; left = extra; }
    }
    return best;
  }
  function norm(v) { v = v === null || v === undefined ? "" : String(v).trim(); return v === "(blank)" || v === "\u2014" || v === "-" ? "" : v; }

  function paint(table) {
    var hr = table.querySelectorAll("thead tr"), headRow = null;
    for (var i = hr.length - 1; i >= 0; i--) if (hr[i].querySelector("th")) { headRow = hr[i]; break; }
    if (!headRow) return;
    var ths = [].slice.call(headRow.querySelectorAll("th")), heads = ths.map(txt);
    var found = answerFor(heads);
    if (!found) return;
    var a = found.a, idx = {};
    a.columns.forEach(function (c, k) { idx[c.key] = k; });
    var dimPos = [], dimIdx = [], srcPos = [];
    found.m.forEach(function (k, p) {
      var c = a.columns[k];
      if (c.kind === "dim") { dimPos.push(p); dimIdx.push(k); }
      else if (PAIR[c.key] && idx[PAIR[c.key]] !== undefined) srcPos.push({ p: p, g: idx[PAIR[c.key]] });
    });
    if (!srcPos.length) return;
    var map = {}, tot = {};
    a.rows.forEach(function (r) {
      map[dimIdx.map(function (k) { return norm(r[k]); }).join("\u0001")] = r;
      srcPos.forEach(function (s) { tot[s.g] = (tot[s.g] || 0) + (Number(r[s.g]) || 0); });
    });
    [].forEach.call(table.querySelectorAll("tbody tr"), function (tr) {
      var tds = tr.children;
      var key = dimPos.map(function (p) { return tds[p] ? norm(txt(tds[p])) : ""; }).join("\u0001");
      var r = map[key];
      srcPos.forEach(function (s) {
        var td = tds[s.p];
        if (!td) return;
        var g = r ? r[s.g] : null, want = g === null || g === undefined || g === "" ? "" : Number(g) > 0 ? BAD : OK;
        mark(td, want);
      });
    });
    // Total row (thead, first cell "Total"): red when any row has a gap
    [].forEach.call(table.querySelectorAll("thead tr"), function (tr) {
      var tds = tr.querySelectorAll("td");
      if (!tds.length || txt(tds[0]) !== "Total") return;
      srcPos.forEach(function (s) { if (tds[s.p]) mark(tds[s.p], tot[s.g] > 0 ? BAD : OK); });
    });
  }
  function mark(td, want) {
    var has = td.classList.contains(OK) ? OK : td.classList.contains(BAD) ? BAD : "";
    if (has === want) return;
    td.classList.remove(OK, BAD);
    if (want) td.classList.add(want);
  }

  function run() {
    if (!on()) return;
    [].forEach.call(document.querySelectorAll("section.card"), fit);
    [].forEach.call(document.querySelectorAll("section.card table"), function (t) { try { merge(t); } catch (e) { /* next */ } });
    if (!answers.length) return;
    [].forEach.call(document.querySelectorAll("section.card table"), function (t) { try { paint(t); } catch (e) { /* next */ } });
  }
  // Master Gap Report: SN and Parameter merged like the Excel - a run of rows with the same SN shows it once, in one tall
  // cell (rowSpan on the first cell, the repeats hidden). Only tables whose first headings are SN, Parameter. Hiding keeps
  // every cell in place, so column positions used by paint() do not move. Reset each pass, so sorting or filtering is safe.
  function merge(table) {
    var hr = table.querySelectorAll("thead tr"), head = null;
    for (var i = hr.length - 1; i >= 0; i--) if (hr[i].querySelector("th")) { head = hr[i]; break; }
    if (!head) return;
    var ths = head.querySelectorAll("th");
    if (ths.length < 2 || txt(ths[0]) !== "SN" || txt(ths[1]) !== "Parameter") return;
    var rows = [].slice.call(table.querySelectorAll("tbody tr")).filter(function (r) { return r.children.length > 2; });
    var set = function (td, span, show) {
      if (td.rowSpan !== span) td.rowSpan = span;
      var d = show ? "" : "none";
      if (td.style.display !== d) td.style.display = d;
      if (show && span > 1) { td.style.verticalAlign = "middle"; td.style.background = "var(--card, #fff)"; }
      else if (td.style.verticalAlign) { td.style.verticalAlign = ""; td.style.background = ""; }
    };
    var start = 0;
    for (var r = 0; r <= rows.length; r++) {
      var same = r < rows.length && r > start && txt(rows[r].children[0]) === txt(rows[start].children[0]);
      if (same) continue;
      for (var k = start; k < r; k++) for (var c = 0; c < 2; c++) set(rows[k].children[c], k === start ? r - start : 1, k === start);
      start = r;
    }
  }
  // No scroll bar when there is nothing to scroll: the table's 1-2 px border overflow made a sideways bar, which then
  // took the height of the one-row summary tables and added an up/down bar too.
  function fit(card) {
    var b = card.querySelector("div.flex-1.min-h-0");
    if (!b || !b.querySelector("table")) return;
    var x = b.scrollWidth - b.clientWidth <= 4 ? "hidden" : "", y = b.scrollHeight - b.clientHeight <= 4 ? "hidden" : "";
    if (b.style.overflowX !== x) b.style.overflowX = x;
    if (b.style.overflowY !== y) b.style.overflowY = y;
  }
  var timer = null;
  function soon() { if (!timer) timer = setTimeout(function () { timer = null; run(); }, 120); }
  new MutationObserver(function () { if (on()) soon(); }).observe(document.documentElement, { childList: true, subtree: true });
  setInterval(function () { if (on()) run(); }, 1500);
})();
