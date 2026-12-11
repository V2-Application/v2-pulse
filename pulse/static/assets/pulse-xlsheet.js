/* pulse-xlsheet.js - 08-Dec-2026 (user, Allocation gap reports: "ST-ONE LINEAR GAP ... i need in excel format", like the
   MR-ST-MJ-ALC 01-ST-ONE-LINER CMD explorer). Masters page (/masters/view/<code>) of the codes in CODES gets an Excel look:
   black grid lines, bold wrapped centred headings, blue colour scale on the number columns (per column, rows on screen),
   and a yellow TOTAL row under the heading.
   TOTAL = all rows that match the page's own search / filters (re-reads the page's last /rows request, every page of it,
   up to 20 x 500 rows). Several report dates in the result -> TOTAL of the newest report date only (label says which).
   Sums, except the per-store ratio / count columns in AVG (average, like the explorer's TOTAL).
   No server change. Loaded from index.html: <script defer src="/assets/pulse-xlsheet.js?v=..."></script>. Undo: remove the tag. */
(function () {
  "use strict";
  if (window.__pulseXlSheet) return;
  window.__pulseXlSheet = true;
  var CODES = { "alc-st-one-linear-gap": { date: "REPORT_DATE", avg: ["C_CN", "C_CW"] },   // 11-Dec-2026: LOW / HIGH FR% MJ-COUNT now summed (whole counts)
    "alc-aging-gap": { date: "REPORT_DATE", avg: ["ACC_DEN", "F_LAST_AGING_DAYS", "CO_MJ_SH"] } };   // 09-Dec-2026 AGING GAP REPORT (until its explorer is live)
  var MAX_PAGES = 20, SIZE = 500;

  function code() { var m = /^\/masters\/view\/([^\/?#]+)/.exec(location.pathname); return m ? decodeURIComponent(m[1]) : null; }

  // 08-Dec-2026 (user: "the excel layout full is not applied"): the masters page of a report that has its full Excel layout
  // (MIS allocation explorer, /api/v1/mis/alc-x/<code>) goes to the report page that shows it. ?raw=1 keeps the plain table.
  var EXPLORER = ["alc-st-one-linear-gap", "alc-co-mj-option-gap", "alc-st-mj-option-gap", "alc-st-stk-vs-mis-st-stk", "alc-aging-gap"];
  // Checked on every page change (sched below), not only on a full load: V2Pulse moves between pages without reloading.
  var goneFor = null;
  function goExplorer() {
    var c = code(), k = location.pathname + location.search;
    if (!c || EXPLORER.indexOf(c) < 0 || /[?&]raw=1\b/.test(location.search) || goneFor === k) return;
    goneFor = k;
    fetch("/api/v1/mis/alc-x/" + c + "/meta", { credentials: "same-origin" }).then(function (r) {
      if (r.ok && code() === c) location.replace("/reports/view/" + c + "-rpt");
    }).catch(function () { /* explorer not live: keep the table */ });
  }
  goExplorer();

  var css = document.createElement("style");
  css.textContent =
    "table.xl-sheet{border-collapse:collapse!important;font-family:Calibri,'Segoe UI',Arial,sans-serif;font-size:13px;color:#000}" +
    "table.xl-sheet th,table.xl-sheet td{border:1px solid #1f1f1f!important;padding:5px 8px!important;color:#000}" +
    "table.xl-sheet thead tr:first-child th{background:#fff!important;font-weight:700!important;text-align:center!important;white-space:normal!important;" +
    "vertical-align:middle!important;line-height:1.35;text-transform:none!important;letter-spacing:0!important;font-size:12.5px!important}" +
    "table.xl-sheet thead tr:first-child th>*{justify-content:center}" +
    "table.xl-sheet tbody tr:nth-child(even) td{background-color:#fff}" +
    "table.xl-sheet tbody td.num{text-align:right}" +
    "table.xl-sheet tr.xl-tot td{background:#fff2cc!important;font-weight:700;position:sticky;z-index:2;text-align:right;white-space:nowrap}" +
    "table.xl-sheet tr.xl-tot td.l{text-align:left;color:#7a4b00}";
  document.head.appendChild(css);

  function fmt(v, dec) {
    if (v == null || isNaN(v)) return "";
    return Number(v).toLocaleString("en-IN", { minimumFractionDigits: dec, maximumFractionDigits: dec });
  }

  // ---------------------------------------------------------------- master definition (labels -> column names)
  var defs = {};
  function def(c) {
    if (!defs[c]) defs[c] = fetch("/api/v1/masters/" + encodeURIComponent(c), { credentials: "same-origin" })
      .then(function (r) { return r.json(); }).then(function (j) { return j.data || j; }).catch(function () { defs[c] = null; return null; });
    return defs[c];
  }

  // ---------------------------------------------------------------- totals of the page's current query
  var tot = { key: null, val: null, busy: false };
  function lastRowsUrl(c) {
    var es = performance.getEntriesByType("resource"), re = new RegExp("/api/v1/masters/" + c.replace(/[-]/g, "\\-") + "/rows\\?");
    for (var i = es.length - 1; i >= 0; i--) if (re.test(es[i].name)) return es[i].name;
    return null;
  }
  function totals(c, spec, cb) {
    var u = lastRowsUrl(c); if (!u) return;
    var url = new URL(u, location.origin); url.searchParams.delete("page"); url.searchParams.delete("size");
    var key = url.toString();
    if (tot.key === key) { if (tot.val) cb(tot.val); return; }
    if (tot.busy === key) return;
    tot.busy = key;
    var rows = [];
    (function get(p) {
      var q = new URL(key); q.searchParams.set("page", p); q.searchParams.set("size", SIZE);
      fetch(q.toString(), { credentials: "same-origin" }).then(function (r) { return r.json(); }).then(function (j) {
        var d = j.data || j.rows || []; rows = rows.concat(d);
        var pages = (j.meta && j.meta.pages) || 1;
        if (p < pages && p < MAX_PAGES) return get(p + 1);
        var dates = {}; rows.forEach(function (r) { dates[r[spec.date]] = 1; });
        var ds = Object.keys(dates).sort(), newest = ds[ds.length - 1], several = ds.length > 1;
        var use = several ? rows.filter(function (r) { return r[spec.date] === newest; }) : rows;
        var s = {}, n = {};
        use.forEach(function (r) { for (var k in r) { var v = r[k]; if (typeof v === "number") { s[k] = (s[k] || 0) + v; n[k] = (n[k] || 0) + 1; } } });
        var out = {};
        for (var k in s) out[k] = spec.avg.indexOf(k) >= 0 ? s[k] / n[k] : s[k];
        tot.key = key; tot.busy = false;
        tot.val = { v: out, label: "TOTAL", tip: several ? "TOTAL of the newest report date " + newest + " (filter REPORT DATE / ARS SESSION for another run)" : "TOTAL of all rows that match the search / filters", partial: (j.meta && j.meta.pages > MAX_PAGES) };
        cb(tot.val);
      }).catch(function () { tot.busy = false; });
    })(1);
  }

  // ---------------------------------------------------------------- paint
  function paint() {
    var c = code(), spec = c && CODES[c]; if (!spec) return;
    var t = document.querySelector("main table.data"); if (!t || !t.tHead || !t.tBodies[0]) return;
    if (!t.classList.contains("xl-sheet")) t.classList.add("xl-sheet");
    var hr = t.tHead.rows[0], body = t.tBodies[0].rows;
    // blue colour scale per number column (rows on screen)
    var nc = hr.cells.length;
    for (var j = 0; j < nc; j++) {
      var mx = 0, vals = [];
      for (var r = 0; r < body.length; r++) {
        var td = body[r].cells[j]; if (!td || !td.classList.contains("num")) { vals.push(null); continue; }
        var v = parseFloat((td.textContent || "").replace(/,/g, "")); vals.push(isNaN(v) ? null : v); if (!isNaN(v) && Math.abs(v) > mx) mx = Math.abs(v);
      }
      for (var r2 = 0; r2 < body.length; r2++) {
        var td2 = body[r2].cells[j]; if (!td2 || vals[r2] == null || !mx) continue;
        var bg = "rgba(68,114,196," + (0.06 + 0.34 * Math.abs(vals[r2]) / mx).toFixed(3) + ")";
        if (td2.style.backgroundColor !== bg) td2.style.backgroundColor = bg;
      }
    }
    def(c).then(function (d) {
      if (!d || !d.columns) return;
      var byLabel = {}; d.columns.forEach(function (x) { byLabel[(x.label || x.name).trim()] = x; });
      totals(c, spec, function (T) {
        var t2 = document.querySelector("main table.data.xl-sheet"); if (!t2 || !t2.tHead) return;
        var h = t2.tHead.rows[0], tr = t2.tHead.querySelector("tr.xl-tot");
        if (!tr) { tr = document.createElement("tr"); tr.className = "xl-tot"; t2.tHead.appendChild(tr); }
        var top = h.getBoundingClientRect().height + "px", cells = [];
        for (var i = 0; i < h.cells.length; i++) {
          var col = byLabel[(h.cells[i].textContent || "").trim()], txt = "";
          if (i === 0) txt = T.label + (T.partial ? " (first 10,000 rows)" : "");
          else if (col && col.type === "number" && T.v[col.name] != null) txt = fmt(T.v[col.name], spec.avg.indexOf(col.name) >= 0 || /C_CN|C_CV/.test(col.name) ? 2 : 0);
          cells.push(txt);
        }
        var sig = cells.join("|") + top;
        if (tr.getAttribute("data-sig") === sig) return;
        tr.setAttribute("data-sig", sig); tr.innerHTML = "";
        cells.forEach(function (x, i) {
          var td = document.createElement("td"); td.textContent = x; td.style.top = top;
          if (i === 0) { td.className = "l"; td.title = T.tip || ""; }
          tr.appendChild(td);
        });
      });
    });
  }

  var timer = null;
  function sched() { if (timer) return; timer = setTimeout(function () { timer = null; try { goExplorer(); paint(); } catch (e) { /* never break the page */ } }, 250); }
  new MutationObserver(function (ms) {
    for (var i = 0; i < ms.length; i++) { var n = ms[i].target; if (n && n.closest && n.closest("tr.xl-tot")) continue; sched(); return; }
  }).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", sched);
  sched();
})();
