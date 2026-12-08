/* 25-Nov-2026: LAYOUT MOTHER DASHBOARD tables (Planning > LAYOUT) - "same as the Excel MOTHER-DASHBOARD- LAYOUT.xlsx (sheet
   MOTHERDASHBOARD), when the user clicks HL open his report; UI same like the Excel" (Pinku, Pictures\03.png).
   On the two dynamic reports below only, the report's table is shown as the Excel sheet: yellow title cell, peach band, light-blue
   bold headings, a green filter row (a ▾ drop-down per column filters the rows, like Excel's AutoFilter), thin black grid, Calibri,
   HL = blue underlined link that opens that process's report (same tab). The rows are read from V2Pulse's own table (kept,
   hidden), so data / refresh / download are V2Pulse's. Loaded from index.html: <script defer src="/assets/pulse-layoutmd.js?v=…">
   To use it on another report, add its id to REPORT_IDS. */
(function () {
  "use strict";
  var REPORT_IDS = ["2535680e-98e7-4d4b-87f1-e51bf88c8d2b", "46d03d78-d327-4e67-aa08-dd5b3bf3e765"];
  var TITLE = "CATEGORY PLANNING- MAKER-CHECKER REPORT";
  // Excel columns (heading as in the sheet) -> V2Pulse table heading; align l / c / r
  var COLS = [["S.NO", "S.NO", "r", 44], ["USER ID", "USER ID", "c", 52], ["SUB\nDEPARTMENT-1", "SUB DEPARTMENT-1", "c", 120],
              ["SUBJECT", "SUBJECT", "c", 90], ["PROCESS\nNAME-PLANNING", "PROCESS NAME-PLANNING", "l", 230],
              ["HYPERLINK", "HYPERLINK", "c", 90]];   // EXCEL FILE column dropped 25-Nov (user: "remove excel file path")
  var URL_RE = /^https?:\/\/\S+$/i;
  var filt = {};

  function onReport() {
    var m = /^\/reports\/dynamic\/([^\/?#]+)/.exec(location.pathname);
    return !!m && REPORT_IDS.indexOf(decodeURIComponent(m[1])) >= 0;
  }
  function txt(c) { return (c.textContent || "").replace(/\s+/g, " ").trim(); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }

  function css() {
    if (document.getElementById("v2md-css")) return;
    var s = document.createElement("style"); s.id = "v2md-css";
    s.textContent = [
      ".v2md-hide{display:none!important}",
      ".v2md-wrap{overflow:auto;padding:6px 2px 10px;background:#fff}",
      ".v2md{border-collapse:collapse;font-family:Calibri,'Segoe UI',Arial,sans-serif;font-size:13px;color:#000;table-layout:fixed}",
      ".v2md td,.v2md th{border:1px solid #000;padding:2px 5px;height:22px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}",
      ".v2md .t1 td{border:none;height:22px}.v2md .t1 td.ttl{background:#ffff00;font-weight:700;border:1px solid #000;white-space:nowrap;overflow:visible}",
      ".v2md .t2 td{background:#fce4d6;border:none;height:18px}",
      ".v2md th{background:#ddebf7;font-weight:700;text-align:center;white-space:pre-line;vertical-align:middle;height:44px;line-height:1.15}",
      ".v2md .fr td{background:#c6e0b4;padding:0;height:20px;position:relative}",
      ".v2md .fr select{position:absolute;right:1px;top:1px;bottom:1px;width:18px;opacity:0;cursor:pointer}",
      ".v2md .fr .dd{position:absolute;right:1px;top:1px;width:16px;height:16px;border:1px solid #8c8c8c;background:#f0f0f0;font-size:9px;line-height:15px;text-align:center;pointer-events:none}",
      ".v2md .fr td.on .dd{background:#fff2cc;border-color:#bf8f00}",
      ".v2md tbody td.l{text-align:left}.v2md tbody td.c{text-align:center}.v2md tbody td.r{text-align:right}",
      ".v2md a.hl{color:#0563c1;text-decoration:underline;font-weight:600}.v2md a.hl:visited{color:#954f72}",
      ".v2md tbody tr.d:hover td{background:#f2f2f2}",
      ".v2md-note{font:12px Calibri,'Segoe UI',Arial,sans-serif;color:#555;margin:6px 2px 0}"].join("");
    document.head.appendChild(s);
  }

  // the rows of V2Pulse's own table, by heading
  function readRows(tb) {
    var heads = Array.from(tb.querySelectorAll("thead tr:last-child th")).map(txt);
    var idx = COLS.map(function (c) { return heads.indexOf(c[1]); });
    var out = [];
    Array.from(tb.querySelectorAll("tbody tr")).forEach(function (tr) {
      var tds = tr.children; if (!tds.length || txt(tds[0]) === "Total" || tds.length < 3) return;
      out.push(idx.map(function (i) {
        if (i < 0 || !tds[i]) return "";
        var a = tds[i].querySelector("a[href]"); var t = txt(tds[i]);
        return a && /^https?:/i.test(a.href) ? a.href : t;
      }));
    });
    return out;
  }

  function render(host, rows, key) {
    var shown = rows.filter(function (r) { return COLS.every(function (c, i) { return !filt[key + i] || r[i] === filt[key + i]; }); });
    var h = '<table class="v2md"><colgroup>' + COLS.map(function (c) { return '<col style="width:' + c[3] + 'px">'; }).join("") + "</colgroup>";
    h += '<thead><tr class="t1"><td class="ttl" colspan="3">' + esc(TITLE) + '</td><td colspan="' + (COLS.length - 3) + '"></td></tr>';
    h += '<tr class="t2"><td colspan="' + COLS.length + '"></td></tr>';
    h += "<tr>" + COLS.map(function (c) { return "<th>" + esc(c[0]) + "</th>"; }).join("") + "</tr>";
    h += '<tr class="fr">' + COLS.map(function (c, i) {
      var vals = rows.map(function (r) { return r[i]; }).filter(function (v, j, a) { return a.indexOf(v) === j; });
      var cur = filt[key + i] || "";
      return '<td class="' + (cur ? "on" : "") + '"><span class="dd">' + (cur ? "&#9660;" : "&#9662;") + '</span><select data-i="' + i + '" title="Filter ' + esc(c[1]) + '"><option value="">(All)</option>' +
        vals.map(function (v) { return '<option value="' + esc(v) + '"' + (v === cur ? " selected" : "") + ">" + esc(c[1] === "HYPERLINK" ? "HL" : v) + "</option>"; }).join("") + "</select></td>";
    }).join("") + "</tr></thead><tbody>";
    shown.forEach(function (r) {
      h += '<tr class="d">' + COLS.map(function (c, i) {
        var v = r[i];
        if (c[1] === "HYPERLINK" && URL_RE.test(v)) return '<td class="c"><a class="hl" href="' + esc(v) + '" title="Open the report">HL</a></td>';
        return '<td class="' + c[2] + '" title="' + esc(v) + '">' + esc(v) + "</td>";
      }).join("") + "</tr>";
    });
    for (var k = shown.length; k < 2; k++) h += '<tr class="d">' + COLS.map(function () { return "<td></td>"; }).join("") + "</tr>";
    h += "</tbody></table>";
    host.innerHTML = '<div class="v2md-wrap">' + h + '</div><div class="v2md-note">HL opens the process\'s report · ' + shown.length + " of " + rows.length + " rows</div>";
    Array.from(host.querySelectorAll(".fr select")).forEach(function (sel) {
      sel.addEventListener("change", function () { filt[key + sel.getAttribute("data-i")] = sel.value; render(host, rows, key); });
    });
  }

  var lastSig = "";
  function apply() {
    if (!onReport()) { lastSig = ""; return; }
    css();
    var tb = document.querySelector("main table.tree, main table.data");
    if (!tb) return;
    var card = tb.closest("section.card"); if (!card) return;
    var rows = readRows(tb); if (!rows.length) return;
    var key = location.pathname;
    var sig = key + "|" + JSON.stringify(rows);
    var host = card.querySelector(":scope > .v2md-host");
    if (!host) { host = document.createElement("div"); host.className = "v2md-host"; card.appendChild(host); }
    Array.from(card.children).forEach(function (c) { if (c !== host && !c.classList.contains("v2md-hide")) c.classList.add("v2md-hide"); });
    if (sig === lastSig && host.firstChild) return;
    lastSig = sig; render(host, rows, key);
  }
  var queued = false;
  function schedule() { if (queued) return; queued = true; requestAnimationFrame(function () { queued = false; try { apply(); } catch (e) { /* keep V2Pulse working */ } }); }
  function start() { schedule(); new MutationObserver(function (ms) {
    for (var i = 0; i < ms.length; i++) { var t = ms[i].target; if (t && t.closest && t.closest(".v2md-host")) continue; schedule(); return; } })
    .observe(document.body, { childList: true, subtree: true, characterData: true }); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
