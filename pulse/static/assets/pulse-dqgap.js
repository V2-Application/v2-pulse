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
  var RID = "63c71492-d577-4294-89ee-503685699ab6";
  var DS = "dq_gap";
  // source measure -> its gap measure
  var PAIR = {
    inv_sf_rows: "inv_g_rows", inv_sf_val: "inv_g_val", inv_sf_qty: "inv_g_qty",
    sal_sap_val: "sal_g_sap_val", sal_sf_val: "sal_g_sf_val",
    po_sap_rows: "po_g_sap_rows", po_sap_val: "po_g_sap_val", po_sap_qty: "po_g_sap_qty",
    po_sf_rows: "po_g_sf_rows", po_sf_val: "po_g_sf_val", po_sf_qty: "po_g_sf_qty"
  };
  var OK = "dqgap-ok", BAD = "dqgap-bad";

  function on() { return location.pathname.indexOf("/reports/dynamic/" + RID) === 0; }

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
        if (req.dataset === DS) {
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

  // the answer that holds every visible heading of this table (labels), newest first
  function answerFor(heads) {
    for (var i = 0; i < answers.length; i++) {
      var a = answers[i], labels = a.columns.map(function (c) { return c.label; });
      if (heads.every(function (h) { return labels.indexOf(h) >= 0; })) {
        var hasGap = a.columns.some(function (c) { return PAIR[c.key] && labels.indexOf(c.label) >= 0; });
        if (hasGap) return a;
      }
    }
    return null;
  }

  function paint(table) {
    var hr = table.querySelectorAll("thead tr"), headRow = null;
    for (var i = hr.length - 1; i >= 0; i--) if (hr[i].querySelector("th")) { headRow = hr[i]; break; }
    if (!headRow) return;
    var ths = [].slice.call(headRow.querySelectorAll("th")), heads = ths.map(txt);
    var a = answerFor(heads);
    if (!a) return;
    var byLabel = {}, idx = {};
    a.columns.forEach(function (c, k) { byLabel[c.label] = c; idx[c.key] = k; });
    var dimPos = [], dimIdx = [], srcPos = [];
    heads.forEach(function (h, p) {
      var c = byLabel[h];
      if (!c) return;
      if (c.kind === "dim") { dimPos.push(p); dimIdx.push(idx[c.key]); }
      else if (PAIR[c.key] && idx[PAIR[c.key]] !== undefined) srcPos.push({ p: p, g: idx[PAIR[c.key]] });
    });
    if (!srcPos.length) return;
    var map = {}, tot = {};
    a.rows.forEach(function (r) {
      map[dimIdx.map(function (k) { return r[k] === null ? "" : String(r[k]); }).join("\u0001")] = r;
      srcPos.forEach(function (s) { tot[s.g] = (tot[s.g] || 0) + (Number(r[s.g]) || 0); });
    });
    [].forEach.call(table.querySelectorAll("tbody tr"), function (tr) {
      var tds = tr.children;
      var key = dimPos.map(function (p) { return tds[p] ? txt(tds[p]) : ""; }).join("\u0001");
      var r = map[key];
      if (!r && dimPos.length) {   // dims shown with formatting (e.g. blank as "-"): fall back to a loose match
        var k2 = key.replace(/\u2014|-/g, "");
        for (var kk in map) if (kk.replace(/\u2014|-/g, "") === k2) { r = map[kk]; break; }
      }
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
    if (!answers.length) return;
    [].forEach.call(document.querySelectorAll("section.card table"), function (t) { try { paint(t); } catch (e) { /* next */ } });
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
