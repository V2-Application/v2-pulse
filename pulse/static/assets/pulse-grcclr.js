/* pulse-grcclr.js - T&A GRC PEND "GRC PEND CLR" table: an attractive, Excel-like look (20-Nov-2026, for Pinku).
   Only on the two T&A GRC reports, only on their "Rows by" Excel tables (S.NO first). Styling only: nothing is saved,
   no data or report setting changes. It adds CSS classes to the table cells the app already draws.
   - block headings in colour (PART-A navy, PART-B teal, GRID / OTB purple) and the Excel's yellow / green key columns
   - zebra rows, row highlight on hover, frozen S.NO column with an accent edge, dark Total row
   - CRNT STAT as a coloured stage tag (pre-production / fabric & making / QC / ASN / dispatch & DC / hold-reject)
   - STG_..._STATUS: DONE green, IN_PROGRESS amber, NOT_STARTED grey
   - delay days (DEL-OVR-AGING, CRNT-STAT OVER-AGING, MAX_STAGE_DELAY): 0 green, 1-3 yellow, 4-7 amber, 8-15 orange, >15 red
   - OTB: negative red, positive green; GRID-OTB-NEG-COUNT > 0 red; DELAYED_STAGE red; PEND PO QTY / VAL bold blue
   PREVIEW: paste this whole file in the Console of the report tab (only your browser, until you reload).
   LIVE for everyone: copy to \\192.168.151.27\Python\v2pulse\pulse\static\assets\ and add to index.html:
     <script defer src="/assets/pulse-grcclr.js?v=20261120gc1"></script>      Undo: remove that tag. */
(function () {
  "use strict";
  var IDS = ["d6911d0e-fdbd-4e8a-b8f9-ef793ad7c26f", "b7398d21-a501-5a9f-9cbb-84835c9d2efe"];
  if (window.__grcClr && window.__grcClr.stop) window.__grcClr.stop();   // re-paste = restart with this version

  var STAGE = [
    [/rejected|on hold|hold/i, "gx-st-bad"],
    [/po created|po acknowledged|^pp |pp approval|pp making|pp send|pp packed|pp dispatch|pp rejected/i, "gx-st-pre"],
    [/fabric|cutting|stitching|printing|embroidery|value addition|finishing|barcoding|in production/i, "gx-st-make"],
    [/rfqc|qc done|quality/i, "gx-st-qc"],
    [/asn/i, "gx-st-asn"],
    [/dispatch|packing|packed|transit|port|gate entry|staging|sorting|grc/i, "gx-st-move"]
  ];
  var DELAY_COLS = /^(DEL-OVR-AGING|CRNT-STAT OVER-AGING|MAX_STAGE_DELAY)$/i;
  var KEY_YELLOW = /^(PO NO\.|VND NM|MAJ CAT|PEND PO QTY|PEND PO VAL|CRNT STAT|SEG|SUB DIV|DIV)$/i;
  var KEY_GREEN = /^(FABRIC MAIN MVGR 0[12])$/i;
  var DATE_COL = /(DT\.?$|DATE|extend|BUDGETED$|^STG_(?!.*STATUS$))/i;
  var AMOUNT = /^(PEND PO QTY|PEND PO VAL)$/i;
  // Columns with NO value on any line (blank / "-" / "NA" / 0), checked in Snowflake 20-Nov-2026 per report's own data:
  // hidden by default; the "Show empty columns" button brings them back (remembered per browser).
  var EMPTY = {"b7398d21-a501-5a9f-9cbb-84835c9d2efe": ["COMB", "CREATION CHECK", "Del extend-10", "Del extend-12", "Del extend-9", "Del extend11", "EXTEND-10 ON", "EXTEND-10 REASON", "EXTEND-10 REMARK", "EXTEND-11 ON", "EXTEND-11 REASON", "EXTEND-11 REMARK", "EXTEND-12 ON", "EXTEND-12 REASON", "EXTEND-12 REMARK", "EXTEND-9 ON", "EXTEND-9 REASON", "EXTEND-9 REMARK", "M-VND CD", "MIN GRC", "MTH-2", "NO. OF EXTENSION", "REMARKS", "STG_DC_GRC_DONE", "STG_DC_GRC_DONE_STATUS", "STG_DC_GRT", "STG_DC_GRT_STATUS", "STG_DC_PUT01_SCANNING", "STG_DC_PUT01_SCANNING_STATUS", "STG_DC_TRANSFER_TO_MSA", "STG_DC_TRANSFER_TO_MSA_STATUS", "STG_GRC", "STG_MRN", "STG_MRN_STATUS", "STG_PO_HOLD_V2", "STG_QUALITY_DONE", "STG_QUALITY_DONE_STATUS", "STG_SBATING", "STG_SBATING_STATUS", "TAGGED OPTION ART", "WORKING"], "d6911d0e-fdbd-4e8a-b8f9-ef793ad7c26f": ["AUG +VE OTB", "AUG -VE OTB", "CREATION CHECK", "JUL +VE OTB", "JUL -VE OTB", "MIN GRC", "STG_DC_GRC_DONE", "STG_DC_GRC_DONE_STATUS", "STG_DC_GRT", "STG_DC_GRT_STATUS", "STG_DC_PUT01_SCANNING", "STG_DC_PUT01_SCANNING_STATUS", "STG_DC_TRANSFER_TO_MSA", "STG_DC_TRANSFER_TO_MSA_STATUS", "STG_GRC", "STG_MRN", "STG_MRN_STATUS", "STG_PO_HOLD_V2", "STG_QUALITY_DONE", "STG_QUALITY_DONE_STATUS", "STG_SBATING", "STG_SBATING_STATUS", "TAGGED OPTION ART", "WORKING"]};
  var norm = function (s) { return String(s || "").toUpperCase().replace(/[^A-Z0-9+\-]/g, "").replace(/-/g, ""); };
  var EMPTY_N = {}; Object.keys(EMPTY).forEach(function (k) { EMPTY_N[k] = {}; EMPTY[k].forEach(function (l) { EMPTY_N[k][norm(l)] = 1; }); });
  var SHOW_KEY = "pulse.grcclr.showEmpty";
  function showEmpty() { try { return localStorage.getItem(SHOW_KEY) === "1"; } catch (e) { return false; } }
  // centred columns (short codes + the delivery ageing days ORG.DEL.AGING / CRNT.DEL-AGING, Pinku 20-Nov)
  var SHORT = /^(SITE CD|SSN|SEG|SZ|M_FIT|RNG SEG|VEND TYPE|MTH|YEAR|MARKA-NO|ZONE STAT|Delivery Count|PO TYPE|MRP|SAP_PACKING_LIST|ART PIC|ORG\.DEL\.AGING|CRNT\.DEL-AGING)$/i;
  var LONG = /^(VND NM|V2 AFS VND NAME|GEN-ART DESC|ASN_REMARKS|TRANSPORTER_NAME|REMARKS|MC DESC|ZONE ASSISTANT HEAD|ZONE HEAD|DELAYED_STAGE|COMB)$/i;
  var MID = /^(CLR|VND CITY|MAJ CAT|VND-DZN\.NO|FABRIC MAIN MVGR 0[12]|LR_NO|VEHICLE_NUMBER|TA_NAME|CRNT STAT)$/i;

  // the card follows the rows: shrinks when a filter leaves few rows, grows up to one screen (then scroll inside)
  function fitCard(table) {
    var box = table.parentElement, card = table.closest("section.card") || table.closest(".card");
    if (!box || !card || !/span/.test(card.style.gridRow || "")) return;
    var cur = parseInt((card.style.gridRow || "").replace(/\D+/g, ""), 10) || 0;
    var chrome = card.offsetHeight - box.clientHeight;                       // title, find bar, padding
    var skel = null; for (var si = 0; si < box.children.length; si++) if (box.children[si].classList.contains("gx-skel")) skel = box.children[si];
    // 16 px is always kept for the sideways scrollbar, so the card does not jump when the scrollbar comes and goes
    var need = chrome + table.offsetHeight + (skel ? skel.offsetHeight : 0) + 16 + 6;
    var maxRows = Math.max(5, Math.floor((window.innerHeight - 110 + 12) / 68));
    var span = Math.min(maxRows, Math.max(4, Math.ceil((need + 12) / 68)));
    if (span === cur) return;
    // no blinking: grow at once, shrink only when the rows fit with room to spare, and never change twice within 1.5 s
    if (span < cur && need > (cur - 1) * 68 - 12 - 30) return;
    var now = Date.now(); if (card.__gxFitT && now - card.__gxFitT < 1500) return;
    card.__gxFitT = now;
    card.style.gridRow = "span " + span;
  }
  // 23-Nov-2026 (Pinku): summary table card ends just below its table (the box is a fixed 50vh, so this settles at once -
  // no blinking). Grid rows are 56 px + 12 px gap: span n = n*68-12 px.
  function fitAggCard(table) {
    var box = table.parentElement, card = table.closest("section.card") || table.closest(".card");
    if (!box || !card || !/span/.test(card.style.gridRow || "")) return;
    var cr = card.getBoundingClientRect(), br = box.getBoundingClientRect();
    if (!br.height) return;
    var padB = parseFloat(getComputedStyle(card).paddingBottom) || 0;
    var need = br.bottom - cr.top + padB + 4;
    var span = Math.max(3, Math.ceil((need + 12) / 68));
    var cur = parseInt((card.style.gridRow || "").replace(/\D+/g, ""), 10) || 0;
    if (span !== cur) card.style.gridRow = "span " + span;
  }
  function rid() { var m = /^\/reports\/dynamic\/([^\/?#]+)/.exec(location.pathname); return m ? decodeURIComponent(m[1]) : null; }
  function on() { return IDS.indexOf(rid() || "") >= 0; }
  function txt(el) { return ((el && el.textContent) || "").replace(/\s+/g, " ").trim(); }
  // the original heading (kept in data-gxo once the add-on has put it on two lines)
  function label(th) { var b = th.querySelector(".th-btn"); if (b && b.getAttribute("data-gxo") !== null) return b.getAttribute("data-gxo").replace(/\s+/g, " ").trim(); return txt(b || th).replace(/\s*[▼▲]\s*$/, ""); }
  // 'PO RAISED DEL AGEING' -> 'PO Raised\nDEL Ageing': short codes stay in capitals, words in title case, two balanced lines
  var ABBR = /^(PO|DEL|DT|CD|NM|VND|CAT|OTB|MJ|SZ|QTY|VAL|NO|MRP|SSN|SEG|DIV|CLR|GRC|ASN|QC|DC|PP|V2|AFS|LR|TAT|STG|MVGR|RNG|MTH|SAP|HU|CRNT|ORG|INT|MSA|GRT|MRN|RFQC|TA|ID|JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC|FIT|GEN|ART|PIC|HL|M|S|VE|DZN|GRID|NEG|MC|BGT|EXF|MAJ|OVR|SUB|NA)$/;
  function caseWord(w) {
    return w.split(/([-.+])/).map(function (p) {
      if (!/[A-Za-z]/.test(p)) return p;
      var u = p.toUpperCase();
      return ABBR.test(u) || /\d/.test(p) ? u : u.charAt(0) + u.slice(1).toLowerCase();
    }).join("");
  }
  function fmtHead(lab) {
    // pieces: words, and parts of EX-FACTORY / ORG.DEL.AGING (glued back without a space)
    var parts = [];
    String(lab || "").replace(/_/g, " ").replace(/\s+/g, " ").trim().split(" ").filter(Boolean).forEach(function (w) {
      var ps = w.split(/(?<=[-.])(?=[A-Za-z])/);
      ps.forEach(function (p, i) { parts.push({ t: caseWord(p), glue: i < ps.length - 1 }); });
    });
    var join = function (a) { return a.map(function (p, i) { return p.t + (i < a.length - 1 ? (p.glue ? "" : " ") : ""); }).join(""); };
    var one = join(parts);
    if (parts.length < 2 || one.length <= 12) return one;                 // short headings stay on one line
    var best = 1, bestLen = 1e9;
    for (var k = 1; k < parts.length; k++) {
      var m = Math.max(join(parts.slice(0, k)).length, join(parts.slice(k)).length);
      if (m < bestLen) { bestLen = m; best = k; }
    }
    return join(parts.slice(0, best)) + "\n" + join(parts.slice(best));
  }
  function num(s) { if (!s || s === "—" || s === "-") return null; var v = Number(s.replace(/,/g, "")); return isNaN(v) ? null : v; }

  var style = document.getElementById("gx-style");
  if (!style) { style = document.createElement("style"); style.id = "gx-style"; document.head.appendChild(style); }
  style.textContent = [
    /* 20-Nov 14:50 (Pinku): NO colour anywhere - neutral app colours only; widths follow the content; 2-line headings */
    "table.tree.gx{font-size:12px;border-collapse:separate;border-spacing:0;table-layout:auto;width:max-content}",
    "div.overflow-auto:has(> table.tree.gx:not(.gx-agg):not(.gx-fix)){max-height:none!important;height:100%}",
    /* 23-Nov-2026: summary tables (no PO NO. column, e.g. ROUTING (CRNT STAT) DASHBOARD) stay full width and keep the app's
       own fixed height (scroll inside, headings stay on screen) */
    "table.tree.gx.gx-agg{width:100%}",
    /* 23-Nov-2026 (Pinku): summary table box = half the screen height, rows scroll inside */
    "div.overflow-auto:has(> table.tree.gx.gx-agg),div.overflow-auto:has(> table.tree.gx.gx-fix){max-height:50vh!important;height:50vh}",
    "table.tree.gx td,table.tree.gx th{border-right:1px solid var(--border);border-bottom:1px solid var(--border)}",
    "table.tree.gx thead th{position:sticky;z-index:2;background:var(--surface-2)!important;color:var(--text)!important;box-shadow:none!important}",
    "table.tree.gx thead th .th-btn{color:var(--text)!important}",
    "table.tree.gx thead th:first-child{z-index:4}",
    "table.tree.gx thead tr:first-child th{font-size:11px;font-weight:700;letter-spacing:.03em;text-transform:uppercase}",
    "table.tree.gx thead tr:last-child th{font-size:11px;font-weight:700;vertical-align:bottom;min-width:0!important;max-width:130px!important;width:auto!important;white-space:normal!important;overflow-wrap:anywhere;line-height:14px;padding:4px 6px;border-bottom:2px solid var(--border)}",
    /* heading text shown on two balanced lines: 'PO Raised' / 'DEL Ageing' (set by the script as data-gxl) */
    /* only when our two-line text is present: if the app redraws a heading without it, its own text simply shows */
    "table.tree.gx th.gx-hl .th-btn{white-space:pre-line!important;line-height:14px;text-align:inherit}",

    /* cells: one compact row height, width = content */
    "table.tree.gx td{padding:3px 7px;line-height:18px;height:24px;white-space:nowrap;font-variant-numeric:tabular-nums;color:var(--text)!important;background-color:var(--surface)}",
    "table.tree.gx td.gx-short{text-align:center!important}",
    "table.tree.gx td.gx-long{max-width:220px;overflow:hidden;text-overflow:ellipsis}",
    "table.tree.gx td.gx-mid{max-width:150px;overflow:hidden;text-overflow:ellipsis}",
    "table.tree.gx td.gx-dash{color:var(--muted,#94a3b8)!important}",
    "table.tree.gx tbody tr:nth-child(even) td{background-color:var(--surface-2)}",
    "table.tree.gx tbody tr:hover td{background-color:var(--surface-2)!important}",
    "table.tree.gx tbody tr:first-child td{font-weight:700;background:var(--surface-2)!important;border-bottom:2px solid var(--border)}",
    "table.tree.gx .tg-div{box-shadow:none!important}",
    /* hidden columns (extra S.NO) collapse to 0 px */
    "table.tree.gx .gx-x,table.tree.gx thead tr:last-child th.gx-x,table.tree.gx thead tr th.gx-x,table.tree.gx tbody tr td.gx-x{width:0!important;min-width:0!important;max-width:0!important;padding:0!important;border:0!important;font-size:0!important;line-height:0!important;overflow:hidden!important;box-shadow:none!important;background:transparent!important}",
    "table.tree.gx .gx-x *{display:none!important}",
    "table.tree.gx.gx-nokey > thead > tr > th:first-child,table.tree.gx.gx-nokey > tbody > tr > td:first-child{display:none!important}",
    "table.tree.gx.gx-nokey tbody tr:first-child td.gx-totlab::before{content:attr(data-gxt) '  ';font-weight:800}",
    /* Total / Subtotal amounts shown in crore (the exact number stays in the cell, only the display changes) */
    "table.tree.gx tbody tr:first-child td.gx-ov{font-size:0!important}",
    "table.tree.gx tbody tr:first-child td.gx-ov::before{content:attr(data-gxv);font-size:12px;font-weight:700}",
    ".gx-hidebar{display:none!important}",
    /* skeleton while the rows load (neutral grey) */
    "@keyframes gxShimmer{0%{background-position:-400px 0}100%{background-position:400px 0}}",
    ".gx-skel{padding:2px 0 8px}",
    ".gx-skel-row{display:flex;height:24px;align-items:center;border-bottom:1px solid var(--border)}",
    ".gx-skel-cell{flex:none;padding:0 7px;box-sizing:border-box}",
    ".gx-skel-bar,table.tree.gx.gx-loading tbody tr:first-child td{background:linear-gradient(90deg,rgba(148,163,184,.25) 0%,rgba(148,163,184,.10) 40%,rgba(148,163,184,.25) 80%) 0 0/800px 100%!important;animation:gxShimmer 1.3s linear infinite}",
    ".gx-skel-bar{height:10px;border-radius:5px}",
    "table.tree.gx.gx-loading tbody tr:first-child td{color:transparent!important}",
    "table.tree.gx.gx-loading tbody tr:first-child td::before{content:none!important}"
  ].join("\n");

  function bandsOf(table) {
    var rows = table.tHead ? table.tHead.rows : []; if (rows.length < 2) return null;
    var out = [], cells = rows[0].cells;
    for (var i = 0; i < cells.length; i++) {
      var n = cells[i].colSpan || 1, name = txt(cells[i]).replace(/^[▸▾]\s*/, "").replace(/\s*\(\d+\)\s*$/, "");
      var cls = /^PART-A/i.test(name) ? "a" : /^PART-B/i.test(name) ? "b" : /GRID/i.test(name) ? "g" : /OTB/i.test(name) ? "o" : name ? "x" : "";
      if (cls) cells[i].classList.add("gx-b-" + cls);
      for (var j = 0; j < n; j++) out.push({ name: name, cls: cls });
    }
    return out;
  }

  function paint(table) {
    var hr = table.tHead && table.tHead.rows[table.tHead.rows.length - 1]; if (!hr) return;
    var labels = []; for (var i = 0; i < hr.cells.length; i++) labels.push(i ? label(hr.cells[i]) : txt(hr.cells[i]));
    if (labels.indexOf("PEND PO QTY") < 0 && labels.indexOf("PO NO.") < 0) return;     // not the GRC PEND CLR table
    table.classList.add("gx");
    var isAgg = labels.indexOf("PO NO.") < 0;
    if (table.classList.contains("gx-agg") !== isAgg) table.classList.toggle("gx-agg", isAgg);
    // 23-Nov-2026 (Pinku): STAGE TRACKING (PART-B) table also gets the fixed half-screen height + fitted card
    var cardT = table.closest("section.card") || table.closest(".card");
    var isFix = !isAgg && !!cardT && /^\s*STAGE TRACKING/i.test(cardT.textContent || "");
    if (table.classList.contains("gx-fix") !== isFix) table.classList.toggle("gx-fix", isFix);
    // two-line title-case headings: the heading's own text is rewritten ('PO RAISED DEL AGEING' -> 'PO Raised' / 'DEL Ageing');
    // if the app redraws a heading, its normal text shows until the next pass - a heading can never be blank
    var TWO_LINE = false;   // 20-Nov 16:15: off - rewriting heading text after the app draws it made the page flicker
    if (TWO_LINE)     for (var hi = 1; hi < hr.cells.length; hi++) {
      var hb = hr.cells[hi].querySelector(".th-btn"); if (!hb) continue;
      var tn = null; for (var ci = 0; ci < hb.childNodes.length; ci++) if (hb.childNodes[ci].nodeType === 3 && hb.childNodes[ci].nodeValue.trim() && !/^[\s▼▲]+$/.test(hb.childNodes[ci].nodeValue)) { tn = hb.childNodes[ci]; break; }
      if (!tn) continue;
      var curT = tn.nodeValue, orig = hb.getAttribute("data-gxo");
      if (orig === null || curT !== fmtHead(orig)) { orig = curT.replace(/\s*[▼▲]\s*$/, ""); hb.setAttribute("data-gxo", orig); }
      var wantT = fmtHead(orig);
      if (curT !== wantT) tn.nodeValue = wantT;
      if (!hr.cells[hi].classList.contains("gx-hl")) hr.cells[hi].classList.add("gx-hl");
      hb.removeAttribute("data-gxl");
    }
    labels = []; for (var li = 0; li < hr.cells.length; li++) labels.push(li ? label(hr.cells[li]) : txt(hr.cells[li]));
    var bands = bandsOf(table) || [];
    var kind = labels.map(function (l, i) {
      var b = bands[i] ? bands[i].cls : "";
      var th = hr.cells[i];
      if (i) {
        th.classList.toggle("gx-h-b", b === "b"); th.classList.toggle("gx-h-o", b === "o"); th.classList.toggle("gx-h-g", b === "g");
        th.classList.toggle("gx-y", KEY_YELLOW.test(l)); th.classList.toggle("gx-gr", KEY_GREEN.test(l));
      }
      if (i === 0) return "";
      if (/^CRNT STAT$/i.test(l)) return "stage";
      if (/_STATUS$/i.test(l)) return "status";
      if (DELAY_COLS.test(l)) return "delay";
      if (/^DELAYED_STAGE$/i.test(l)) return "flag";
      if (b === "g") return "grid";
      if (b === "o") return "otb";
      if (AMOUNT.test(l)) return "amt";
      if (DATE_COL.test(l)) return "date";
      return "";
    });
    // columns to collapse: empty on every line in this report's data (unless "Show empty columns" is on) + an extra S.NO
    // value column (the first, frozen column is the row key and always stays)
    // (20-Nov 14:20: empty columns are hidden with the table's own "Columns" button now - Pinku's choice; the add-on no
    //  longer hides them itself and has no extra button. Only an extra S.NO value column is collapsed.)
    // 23-Nov-2026: always a true/false - an undefined made classList.toggle("gx-x") FLIP every heading on each page change
    // (hovering a chart bar hid / showed the GRC PEND CLR headings)
    var hide = labels.map(function (l, i) { return !!(i > 0 && (norm(l) === "SNO" || (window.__gxPoHideNow && norm(l) === "POTYPE"))); });
    // 20-Nov 14:25 (Pinku): no S.NO at all - the first, frozen column is the row key; while it is the only level and is
    // S.NO it is collapsed too, so the table starts at PO NO. like the Excel. With "Add level" (S.NO > ...) it shows again.
    // 20-Nov 14:40: same on STAGE TRACKING (row key PO-ART LINE) - any single row key S.NO / PO-ART LINE / PO LINE is hidden
    hide[0] = /^(SNO|POARTLINE|POLINE)$/.test(norm(labels[0]));
    table.classList.toggle("gx-nokey", hide[0]);
    // 20-Nov 14:35 (Pinku): only the report - the "Rows by | 1. S.NO | + Add level | Reset" bar is hidden too (it is the
    // first child of the TreeTable box; only hidden while the single S.NO level is in use, so nothing else changes)
    var tt = table.closest("div.flex.flex-col"), rbar = tt && tt.firstElementChild;
    if (rbar && rbar !== table && /Rows by/i.test(rbar.textContent || "") && /Add level/i.test(rbar.textContent || "")) rbar.classList.toggle("gx-hidebar", hide[0]);
    if (hr.cells[0]) hr.cells[0].classList.toggle("gx-x", hide[0]);
    for (var h = 1; h < hr.cells.length; h++) hr.cells[h].classList.toggle("gx-x", hide[h]);
    var brow = table.tHead.rows.length > 1 ? table.tHead.rows[0] : null;
    if (brow) {
      for (var bi = 0, pos = 0; bi < brow.cells.length; bi++) {
        var span = brow.cells[bi].colSpan || 1, allHid = true;
        for (var q2 = pos; q2 < pos + span; q2++) if (!hide[q2]) allHid = false;
        brow.cells[bi].classList.toggle("gx-x", allHid);
        pos += span;
      }
    }
    var oldBtn = (table.closest("section.card") || document).querySelector("button.gx-emptybtn"); if (oldBtn) oldBtn.remove();
    // the TOTAL label goes on the first column that is still visible (the row key that said "Total" is hidden)
    var firstVis = 1; while (firstVis < hide.length && hide[firstVis]) firstVis++;
    var trow = table.tBodies[0] && table.tBodies[0].rows[0];
    if (trow) for (var tc = 0; tc < trow.cells.length; tc++) trow.cells[tc].classList.toggle("gx-totlab", hide[0] && tc === firstVis);
    // 20-Nov 16:30: no per-cell work any more (it re-checked every cell of every row on each update = flicker / slow rows).
    // Column rules (collapsed columns, content widths, centred columns) are ONE small stylesheet per table, by column number.
    var width = labels.map(function (l) { return SHORT.test(l) ? "short" : LONG.test(l) ? "long" : MID.test(l) ? "mid" : ""; });
    var sig = hide.join(",") + "|" + width.join(",");
    if (table.__gxSig !== sig) {
      table.__gxSig = sig;
      if (!table.getAttribute("data-gxid")) table.setAttribute("data-gxid", String(++gxSeq));
      var sel = 'table.tree.gx[data-gxid="' + table.getAttribute("data-gxid") + '"] > tbody > tr > td:nth-child(';
      var rules = [];
      for (var c = 0; c < labels.length; c++) {
        var n = c + 1;
        if (hide[c]) rules.push(sel + n + "){width:0!important;min-width:0!important;max-width:0!important;padding:0!important;border:0!important;font-size:0!important;overflow:hidden!important}");
        else if (width[c] === "short") rules.push(sel + n + "){text-align:center!important}");
        else if (width[c] === "long") rules.push(sel + n + "){max-width:220px;overflow:hidden;text-overflow:ellipsis}");
        else if (width[c] === "mid") rules.push(sel + n + "){max-width:150px;overflow:hidden;text-overflow:ellipsis}");
      }
      var st = document.getElementById("gx-cols-" + table.getAttribute("data-gxid"));
      if (!st) { st = document.createElement("style"); st.id = "gx-cols-" + table.getAttribute("data-gxid"); document.head.appendChild(st); }
      st.textContent = rules.join("\n");
    }
    /* skeleton(table, hr); - off 20-Nov 16:15 (flicker on reload / tab change) */
    subtotal(table, hr, labels);
    if (isAgg || isFix) fitAggCard(table);
    /* fitCard(table); - off 20-Nov 16:15: resizing the card after load made the page flicker on reload / tab change */
  }

  // Total row: PO QTY / PO VAL / PEND PO QTY / PEND PO VAL in crore. While a column filter or "Find a row" is on, it is an
  // Excel SUBTOTAL: the sum of the rows still shown (report filters at the top are already in the server total).
  var CR_COLS = /^(PEND PO QTY|PEND PO VAL|PO QTY|PO VAL)$/i;
  function fmtCr(v) { return (v / 1e7).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " Cr"; }
  // quantity = pieces: in lakh pieces (515.17 L pcs), so it is never read as rupees
  function fmtQty(v) { return (v / 1e5).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " L pcs"; }
  function subtotal(table, hr, labels) {
    var body = table.tBodies[0]; if (!body || !body.rows.length) return;
    var trow = body.rows[0]; if (trow.cells.length !== hr.cells.length) return;
    var card = table.closest("section.card") || table.closest(".card") || document;
    var find = card.querySelector('input[type="search"]');
    var filtered = !!(find && find.value.trim()) || Array.prototype.some.call(card.querySelectorAll("button"), function (b) { return /Clear column filters/i.test(b.textContent || ""); });
    var data = [];
    for (var r = 1; r < body.rows.length; r++) if (body.rows[r].cells.length === hr.cells.length) data.push(body.rows[r]);
    for (var c = 1; c < labels.length; c++) {
      if (!CR_COLS.test(labels[c])) continue;
      var td = trow.cells[c], v;
      if (filtered) { v = 0; for (var i = 0; i < data.length; i++) { var x = num(txt(data[i].cells[c])); if (x !== null) v += x; } }
      else v = num(txt(td));
      var want = v === null ? "" : (/QTY/i.test(labels[c]) ? fmtQty(v) : fmtCr(v));
      if (!want) { td.classList.remove("gx-ov"); continue; }
      if (td.getAttribute("data-gxv") !== want) td.setAttribute("data-gxv", want);
      if (!td.classList.contains("gx-ov")) td.classList.add("gx-ov");
    }
    var lab = filtered ? "SUBTOTAL (" + data.length.toLocaleString("en-IN") + " rows)" : "TOTAL";
    for (var k = 0; k < trow.cells.length; k++) if (trow.cells[k].getAttribute("data-gxt") !== lab) trow.cells[k].setAttribute("data-gxt", lab);
  }

  // skeleton rows under the frozen headings while the lines are loading (not when a filter really returns nothing)
  function skeleton(table, hr) {
    var box = table.parentElement, body = table.tBodies[0]; if (!box) return;
    var n = 0, emptyMsg = false;
    if (body) for (var r = 1; r < body.rows.length; r++) {
      var row = body.rows[r];
      if (row.cells.length === hr.cells.length) n++;
      else if (/no (rows|data|lines|values)|nothing|0 rows/i.test(row.textContent || "")) emptyMsg = true;
    }
    var loading = n === 0 && !emptyMsg;
    if (loading) {
      if (!table.__gxSkelT) { table.__gxSkelT = Date.now(); setTimeout(function () { if (!raf) raf = requestAnimationFrame(run); }, 25100); }
      if (Date.now() - table.__gxSkelT > 25000) loading = false;          // give up after 25 s (slow query / no data)
    } else table.__gxSkelT = 0;
    var sk = null;
    for (var i = 0; i < box.children.length; i++) if (box.children[i].classList.contains("gx-skel")) sk = box.children[i];
    table.classList.toggle("gx-loading", loading);
    if (!loading) { if (sk) sk.remove(); return; }
    if (sk) return;
    var widths = [];
    for (var c = 0; c < hr.cells.length && widths.length < 40; c++) { var w = hr.cells[c].offsetWidth; if (w > 4) widths.push(w); }
    if (!widths.length) widths = [120, 90, 160, 90, 120, 90, 160, 90];
    sk = document.createElement("div"); sk.className = "gx-skel"; sk.setAttribute("aria-label", "Loading rows");
    for (var rr = 0; rr < 12; rr++) {
      var line = document.createElement("div"); line.className = "gx-skel-row"; line.style.width = table.offsetWidth + "px";
      for (var cc = 0; cc < widths.length; cc++) {
        var cell = document.createElement("div"); cell.className = "gx-skel-cell"; cell.style.width = widths[cc] + "px";
        var bar = document.createElement("div"); bar.className = "gx-skel-bar"; bar.style.width = (55 + ((rr * 7 + cc * 13) % 40)) + "%";
        cell.appendChild(bar); line.appendChild(cell);
      }
      sk.appendChild(line);
    }
    box.appendChild(sk);
  }
  /* (resize re-fit removed with fitCard) */

  // "Show empty columns (N)" / "Hide empty columns" next to the table's Find box
  function addEmptyButton(table, n, show) {
    var card = table.closest("section.card") || table.closest(".card"); if (!card) return;
    var btn = card.querySelector("button.gx-emptybtn");
    if (!n) { if (btn) btn.remove(); return; }
    if (!btn) {
      var find = card.querySelector('input[type="search"]'); if (!find || !find.parentElement) return;
      btn = document.createElement("button"); btn.type = "button"; btn.className = "gx-emptybtn";
      btn.addEventListener("click", function () {
        try { localStorage.setItem(SHOW_KEY, showEmpty() ? "0" : "1"); } catch (e) { /* private mode */ }
        run();
      });
      find.parentElement.insertBefore(btn, find.nextSibling);
    }
    var t = show ? "Hide empty columns (" + n + ")" : "Show empty columns (" + n + ")";
    if (btn.textContent !== t) { btn.textContent = t; btn.title = show ? "Hide the columns that have no value on any line" : n + " columns have no value on any line - they are hidden. Click to show them."; }
  }

  // 20-Nov 16:00 (Pinku): PO TYPE hidden by default through the app's OWN "Columns" setting. Once per browser and report,
  // PO TYPE is added to this browser's saved hidden-columns list for the tables (the same key the Columns button writes),
  // so it shows as unticked under Columns and the user can tick it back any time (their choice is kept after that).
  var seeded = {};
  function hashKey(defaults) { var h = 5381, s = defaults.join(","); for (var i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) | 0; return (h >>> 0).toString(36); }
  function seedPoType() {
    var id = rid(); if (!id || seeded[id]) return; seeded[id] = true;
    var flag = "pulse.grcclr.potype." + id;
    try { if (localStorage.getItem(flag)) return; } catch (e) { return; }
    fetch("/api/v1/bi/reports/" + id, { credentials: "include" }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      var rep = j && (j.data || j); if (!rep || !rep.definition) return;
      var changed = false;
      (rep.definition.pages || []).forEach(function (p) {
        (p.visuals || []).forEach(function (v) {
          if (v.type !== "table" || !v.tree || !Array.isArray(v.tree.columns)) return;
          var po = v.tree.columns.find(function (c) { return norm(c.label) === "POTYPE"; });
          if (!po || po.hidden) return;                                   // no PO TYPE, or already hidden by the report
          var defaults = v.tree.columns.filter(function (c) { return c.hidden; }).map(function (c) { return c.key; });
          var store = "pulse.tree." + id + "." + v.id;
          var key = store + ".hidden" + (defaults.length ? "." + hashKey(defaults) : "");
          var cur = null; try { cur = JSON.parse(localStorage.getItem(key) || "null"); } catch (e) { /* */ }
          if (!Array.isArray(cur)) cur = defaults.slice();
          if (cur.indexOf(po.key) < 0) { cur.push(po.key); localStorage.setItem(key, JSON.stringify(cur)); changed = true; }
        });
      });
      localStorage.setItem(flag, new Date().toISOString());
      if (changed) { window.__gxPoHideNow = true; if (!raf) raf = requestAnimationFrame(run); }   // this visit: collapse it now; from the next load the app hides it itself
    }).catch(function () { /* never break the page */ });
  }

  // 23-Nov-2026 (Pinku): B&M DASHBOARD - its "Rows by" table cards end just below the table (no white space under it).
  // The card grows when a level is opened (up to one screen; then the table scrolls inside). Only the card height changes.
  // The size depends only on the table's own height (not on the card), so it settles at once - no blinking.
  var FIT_IDS = ["6297b3ba-db95-41b6-b237-12af98ed21f3", "3eb46e73-e7bd-4d08-b4b4-e3764b7a72a4"];   // B&M DASHBOARD, GRC TRACKER
  function fitToTable(table) {
    var box = table.parentElement, card = table.closest("section.card") || table.closest(".card");
    if (!box || !card || !/span/.test(card.style.gridRow || "")) return;
    var cr = card.getBoundingClientRect(), br = box.getBoundingClientRect();
    if (!table.offsetHeight) return;                                        // tab hidden / still loading
    var sideBar = box.scrollWidth > box.clientWidth + 1 ? 17 : 0;          // sideways scroll bar under the rows
    var content = Math.min(table.offsetHeight + sideBar + 2, Math.max(200, window.innerHeight - 140));
    var padB = parseFloat(getComputedStyle(card).paddingBottom) || 0;
    var need = (br.top - cr.top) + content + padB + 4;
    var span = Math.max(3, Math.ceil((need + 12) / 68));
    var cur = parseInt((card.style.gridRow || "").replace(/\D+/g, ""), 10) || 0;
    if (span !== cur) card.style.gridRow = "span " + span;
  }
  function runFit() {
    var id = rid(); if (!id || FIT_IDS.indexOf(id) < 0) return;
    var ts = document.querySelectorAll("table.tree");
    for (var i = 0; i < ts.length; i++) { try { fitToTable(ts[i]); } catch (e) { /* never break the page */ } }
  }

  // 26-Nov-2026 (Pinku: "GRC PEND PO WISE exactly like the Excel, with colours, filter and sorting like Excel"):
  // on report d6911d0e the GRC PEND CLR tab's table card shows the MIS explorer grid (/mis/tna-grc-explorer?rpt=clr) in a
  // frame - Excel headings / colours / red > 7 days (its admin format, saved 26-Nov), Excel filter (Sort A-Z, Z-A, value
  // list with Select all, Text / Number filters), TOTAL + SUB TOTAL rows, Columns, Excel download. The KPI tiles and the
  // chart above stay. Only once the server lets that page be framed (web.py list, after a V2Pulse restart).
  // EMB_ALL = false: only viewers matching EMB_PREVIEW see it (preview); true = everyone.
  // "Old table" / "Excel view" button on the card switches per viewer (localStorage pulse.grcx.off).
  var EMB_ID = "d6911d0e-fdbd-4e8a-b8f9-ef793ad7c26f", EMB_URL = "/mis/tna-grc-explorer?rpt=clr&embed=1";
  var EMB_ALL = true, EMB_PREVIEW = /pinku/i;   // 26-Nov-2026: Pinku - "enable for everyone"
  var embMe = null, embOk = null;
  function sumOn() { try { return localStorage.getItem("pulse.grcx.sum") !== "0"; } catch (e) { return true; } }
  function embOff() { try { return localStorage.getItem("pulse.grcx.off") === "1"; } catch (e) { return false; } }
  function embCard() {
    var ts = document.querySelectorAll("table.tree");
    for (var i = 0; i < ts.length; i++) {
      var card = ts[i].closest("section.card") || ts[i].closest(".card");
      if (card && /^\s*GRC PEND CLR\b/.test((card.firstElementChild && card.firstElementChild.textContent) || "")) return card;
    }
    return document.querySelector("section.card[data-grcx]");
  }
  function embFit(card, f) {
    // 26-Nov-2026 (testing: "complete utilisation of screen, max rows visible"): the table box = the whole window below the
    // app's top bar, less the card's title row (was 75%)
    var headH = card.firstElementChild ? card.firstElementChild.offsetHeight : 30;
    var h = Math.max(420, window.innerHeight - 56 - headH - 40);
    if (f.getAttribute("data-full") !== "1" && !f.style.height) f.style.height = h + "px";
    // the card ends just below the frame (grid rows are 56 px + 12 px gap: span n = n*68-12 px)
    var top = f.getBoundingClientRect().top - card.getBoundingClientRect().top;
    var padB = parseFloat(getComputedStyle(card).paddingBottom) || 0;
    var n = Math.max(4, Math.ceil((top + h + padB + 12) / 68)), want = "span " + n;
    if (card.style.gridRow && card.style.gridRow !== want) card.style.gridRow = want;
    // the frame fills the card to its bottom (no white strip; at most a few px over 75%)
    var fill = n * 68 - 12 - top - padB;
    if (f.getAttribute("data-full") !== "1" && card.style.gridRow === want && f.style.height !== fill + "px") f.style.height = fill + "px";
  }
  function embed() {
    if (rid() !== EMB_ID) return;
    var pg = new URLSearchParams(location.search).get("page");
    var card = embCard();
    if (pg && pg !== "0") return;
    if (!EMB_ALL) {
      if (embMe === null) { embMe = "?"; fetch("/api/v1/me", { credentials: "include" }).then(function (r) { return r.json(); }).then(function (j) { embMe = String((j && j.user && j.user.display_name) || ""); if (!raf) raf = requestAnimationFrame(run); }, function () { embMe = ""; }); return; }
      if (embMe === "?" || !EMB_PREVIEW.test(embMe)) return;
    }
    // the frame needs (1) the server to allow it and (2) this viewer to be allowed to read the grid's data - a viewer who
    // may see the report but not the MIS grid (403) keeps the report's own table
    if (embOk === null) {
      embOk = "?";
      Promise.all([
        fetch("/mis/tna-grc-explorer", { method: "HEAD", credentials: "same-origin" }).then(function (r) { return /sameorigin/i.test(r.headers.get("x-frame-options") || ""); }),
        fetch("/api/v1/mis/tna-grc-explorer/meta", { credentials: "same-origin" }).then(function (r) { return r.ok; })
      ]).then(function (a) { embOk = a[0] && a[1] ? "y" : "n"; if (!raf) raf = requestAnimationFrame(run); }, function () { embOk = "n"; });
      return;
    }
    if (embOk !== "y" || !card) return;
    // 26-Nov-2026 (Pinku: "remove old table and add download excel button"): the grid only - no switch back to the old
    // table; the card's "Download Excel" runs the grid's own Excel download (rows, columns, filters and colours as shown)
    var off = false, kids = card.children, f = card.querySelector("iframe.grcx-frame");
    var btn = card.querySelector("button.grcx-xl");
    if (!btn && card.firstElementChild) {
      btn = document.createElement("button"); btn.type = "button"; btn.className = "grcx-xl";
      btn.textContent = "Download Excel"; btn.title = "Download this table to Excel - the rows, columns, filters and colours on screen";
      btn.style.cssText = "margin-left:auto;margin-right:8px;font-size:12px;font-weight:600;padding:3px 12px;border:1px solid #1D6F42;border-radius:6px;background:#1D6F42;color:#fff;cursor:pointer";
      btn.addEventListener("click", function () {
        var fr = card.querySelector("iframe.grcx-frame"), d = null;
        try { d = fr && fr.contentDocument; } catch (e) { d = null; }
        var xb = d && Array.prototype.filter.call(d.querySelectorAll("button.sx-xlb"), function (b) { return b.offsetParent !== null; })[0];
        if (xb) xb.click();
        else { btn.textContent = "Table still loading…"; setTimeout(function () { btn.textContent = "Download Excel"; }, 2500); }
      });
      var hd = card.firstElementChild; if (getComputedStyle(hd).display !== "flex") { hd.style.display = "flex"; hd.style.alignItems = "center"; }
      hd.insertBefore(btn, hd.lastElementChild && hd.lastElementChild !== hd.firstElementChild ? hd.lastElementChild : null);
    }
    // the card's own download icon (the old table's CSV) is hidden - "Download Excel" replaces it
    var oldDl = btn && btn.nextElementSibling; if (oldDl && oldDl.style.display !== "none") oldDl.style.display = "none";
    // 26-Nov-2026 (testing: "upper summary to be made collapsible"): "Hide summary" / "Show summary" folds the KPI tiles and
    // chart above this table (this tab only; remembered per viewer, localStorage pulse.grcx.sum = "0" folded)
    var sumBtn = card.querySelector("button.grcx-sum");
    if (!sumBtn && btn) {
      sumBtn = document.createElement("button"); sumBtn.type = "button"; sumBtn.className = "grcx-sum";
      sumBtn.style.cssText = "margin-right:8px;font-size:12px;font-weight:600;padding:3px 12px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);cursor:pointer";
      sumBtn.addEventListener("click", function () {
        try { localStorage.setItem("pulse.grcx.sum", sumOn() ? "0" : "1"); } catch (e) { /* private mode */ }
        if (!raf) raf = requestAnimationFrame(run);
        // folded: bring the card's title row up just under the app's top bar (56 px)
        setTimeout(function () { var c = embCard(); if (c && !sumOn()) window.scrollTo({ top: Math.max(0, c.getBoundingClientRect().top + window.scrollY - 64), behavior: "smooth" }); }, 80);
      });
      btn.parentNode.insertBefore(sumBtn, btn);
    }
    var showSum = sumOn();
    if (sumBtn) { var st0 = showSum ? "▲ Hide summary" : "▼ Show summary"; if (sumBtn.textContent !== st0) { sumBtn.textContent = st0; sumBtn.title = showSum ? "Fold the summary tiles and chart above the table - more rows on screen" : "Show the summary tiles and chart above the table"; } }
    // the chart sits next to this card; the KPI tiles one level up (the block that holds both)
    var wantD = showSum ? "" : "none", lvl = card;
    for (var up = 0; up < 2 && lvl && lvl.parentElement; up++) {
      var sibs = lvl.parentElement.children;
      for (var si2 = 0; si2 < sibs.length; si2++) { var sb = sibs[si2]; if (sb !== lvl && sb.style.display !== wantD) sb.style.display = wantD; }
      lvl = lvl.parentElement;
    }
    if (!f && !off) {
      f = document.createElement("iframe"); f.className = "alcx-frame grcx-frame"; f.src = EMB_URL; f.title = "GRC PEND CLR - Excel view";
      f.style.cssText = "display:block;width:100%;border:1px solid var(--border,#dde3ea);border-radius:8px;background:#fff";
      card.appendChild(f);
      f.addEventListener("load", function () { if (!raf) raf = requestAnimationFrame(run); });   // re-style after the frame (re)loads
      window.addEventListener("resize", function () { var c = embCard(), fr = c && c.querySelector("iframe.grcx-frame"); if (c && fr) embFit(c, fr); });
    }
    if (!card.hasAttribute("data-grcx-row")) card.setAttribute("data-grcx-row", card.style.gridRow || "");
    if (off && card.style.gridRow !== card.getAttribute("data-grcx-row")) card.style.gridRow = card.getAttribute("data-grcx-row");
    card.setAttribute("data-grcx", off ? "off" : "on");
    for (var i = 1; i < kids.length; i++) {
      var k = kids[i], isF = k.classList.contains("grcx-frame"), want = isF ? (off ? "none" : "block") : (off ? "" : "none");
      if (k.style.display !== want) k.style.display = want;
    }
    if (f && !off) embFit(card, f);
    // 26-Nov-2026 (testing: "max possible rows visible"): inside the frame - no MIS page header strip, less padding, and a
    // one-line toolbar (narrower search, no "Icons" caption, tighter gaps)
    var fd = null; try { fd = f && f.contentDocument; } catch (e) { fd = null; }
    if (fd && fd.head && !fd.getElementById("grcx-in")) {
      var sx = fd.createElement("style"); sx.id = "grcx-in";
      sx.textContent = "header.mast{display:none!important}.content{padding:4px 6px 4px!important}" +
        ".sx-tb{gap:4px!important;flex-wrap:nowrap!important}.sx-tb .lbl{display:none!important}.sx-tb input[type=search],.sx-tb input[type=text]{width:120px!important;min-width:0!important}" +
        ".sx-tb .btn.sm{padding-left:7px!important;padding-right:7px!important}";
      fd.head.appendChild(sx);
    }
  }

  // 26-Nov-2026 (Pinku: "filter PO TYPE - PEND PO VAL / QTY do not change"): the report's summary tiles on the GRC PEND
  // CLR tab follow the grid's filters. The grid (P.postTotals) posts its TOTAL / SUB TOTAL tile figures after every read;
  // while a filter is on, each tile shows the filtered figure ("Filtered in the table below"), otherwise the report's own.
  // Only once the server sends every tile figure (T_PO etc.), so the tiles never mix filtered and unfiltered numbers.
  var TILES = [["PENDING LINES", "T_LINES", "n"], ["PENDING POs", "T_PO", "n"], ["PEND PO QTY", "T_Q", "q"], ["PEND PO VAL (Rs)", "T_V", "v"],
    ["DEL OVERDUE > 3 DAYS", "T_O3", "n"], ["DEL OVERDUE > 7 DAYS", "T_O7", "n"], ["DEL OVERDUE > 15 DAYS", "T_O15", "n"], ["STAGE OVER-AGEING", "T_SO", "n"]];
  var lastTot = null;
  function tileFmt(v, kind) {
    var n = Number(v) || 0, a = Math.abs(n);
    if (kind === "n") return Math.round(n).toLocaleString("en-IN");
    if (a >= 1e10) return Math.round(n / 1e7).toLocaleString("en-IN") + " Cr";
    if (a >= 1e7) return (n / 1e7).toFixed(2) + " Cr";
    if (a >= 1e5) return (n / 1e5).toFixed(2) + " L";
    return Math.round(n).toLocaleString("en-IN");
  }
  function applyTiles() {
    if (rid() !== EMB_ID) return;
    var pg = new URLSearchParams(location.search).get("page"); if (pg && pg !== "0") return;
    var t = lastTot, on = !!(t && t.filtered && t.sub && t.sub.T_PO !== undefined);
    TILES.forEach(function (x) {
      var card = document.querySelector('section.card[aria-label="' + x[0] + '"]'); if (!card) return;
      var val = card.querySelector(".num"); if (!val) return;
      var sub = val.nextElementSibling;
      if (on) {
        if (!val.hasAttribute("data-grcx-o")) { val.setAttribute("data-grcx-o", val.textContent); if (sub) sub.setAttribute("data-grcx-o", sub.textContent); }
        var want = tileFmt(t.sub[x[1]], x[2]);
        if (val.textContent !== want) { val.textContent = want; val.title = Number(t.sub[x[1]] || 0).toLocaleString("en-IN") + " (filtered)"; }
        if (sub && sub.textContent !== "Filtered in the table below") sub.textContent = "Filtered in the table below";
        card.style.outline = "2px solid #1D6F42"; card.style.outlineOffset = "-2px";
      } else if (val.hasAttribute("data-grcx-o")) {
        val.textContent = val.getAttribute("data-grcx-o"); val.removeAttribute("data-grcx-o");
        if (sub && sub.hasAttribute("data-grcx-o")) { sub.textContent = sub.getAttribute("data-grcx-o"); sub.removeAttribute("data-grcx-o"); }
        card.style.outline = ""; card.style.outlineOffset = "";
      }
    });
  }
  window.addEventListener("message", function (ev) {
    if (ev.origin !== location.origin || !ev.data || ev.data.type !== "sx-totals") return;
    var f = document.querySelector("iframe.grcx-frame"); if (!f || f.contentWindow !== ev.source) return;
    lastTot = ev.data; try { applyTiles(); } catch (e) { /* never break the page */ }
  });

  var raf = 0, gxSeq = 0;
  function run() {
    raf = 0;
    try { embed(); } catch (e) { /* never break the page */ }
    try { applyTiles(); } catch (e) { /* never break the page */ }
    runFit();
    if (!on()) return; seedPoType();
    var ts = document.querySelectorAll("table.tree");
    for (var i = 0; i < ts.length; i++) paint(ts[i]);
  }
  var obs = new MutationObserver(function () { if (!raf) raf = requestAnimationFrame(run); });
  obs.observe(document.body, { childList: true, subtree: true, characterData: true });
  run();
  window.__grcClr = { stop: function () { obs.disconnect(); var t = document.querySelectorAll("table.tree.gx"); for (var i = 0; i < t.length; i++) t[i].classList.remove("gx"); } };
  if (window.console) console.log("[grcclr] attractive GRC PEND CLR table ON (" + (on() ? "this report" : "waiting for a T&A GRC report") + ")");
})();
