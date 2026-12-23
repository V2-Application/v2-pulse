/* pulse-asnholdtheme.js - 07-Dec-2026 Pinku ("T&A GAP - ASN ON HOLD: change the theme same like GRC PEND PO WISE - only
   the theme, not the data"). LOOK ONLY: the report's own tables (same dataset, rows, columns, filters, slicers, tabs) are
   painted like the T&A - GRC PEND PO WISE Excel grid (/mis/tna-grc-explorer, colours read from it on 07-Dec-2026):
     - Calibri 8 pt, thin black grid lines, white body, black text
     - band row (GAP / PART-A ...) light blue #DBEEF4, bold, centred
     - headings #DDEBF7, the grid's key columns yellow #FFFF00 (PO NO., VND NM, SEG, DIV, SUB DIV, MAJ CAT, INT. DEL DT.,
       Delivery Count), bold, centred, wrapping
     - Total row peach #FCE4D6, bold, navy text #1F3864
     - yellow divider (4 px) before PEND PO QTY, as the grid
   Only on reports ece07ba3 (T&A GAP - ASN ON HOLD) e81b66ad (T&A GAP - CITY WISE STATUS OVERDUE) ,
   750cd43e (T&A GAP - GATE ENTRY ABOVE 02 DAYS) c40fbe99 (T&A GAP - INTRANSIT ABOVE 03 BGT DAYS),
   87016e06 (T&A GAP - PO DEL OVERAGING), 05445e9e (T&A GAP - PO DELIVERY DATE EXT. MORE THAN 3 DAYS),
   05f2a274 (T&A GAP - PROCESS STATUS AGEING GREATER THAN 7 DAYS), 40330b25 (BODY FABRIC CONSUMPTION - PD),
   6297b3ba (B&M DASHBOARD, 17-Dec-2026), every tab. Nothing is sent to the server.
   Loaded from static/index.html: <script defer src="/assets/pulse-asnholdtheme.js?v=..."></script>. Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulseAsnHoldTheme) return;
  window.__pulseAsnHoldTheme = true;
  // reports that get this look: T&A GAP - ASN ON HOLD; 07-Dec-2026 (user: "T&A GAP - CITY WISE STATUS OVERDUE same
  // create this report") T&A GAP - CITY WISE STATUS OVERDUE; 07-Dec-2026 ("T&A GAP - GATE ENTRY OVERAGEING > 2 DAYS")
  // T&A GAP - GATE ENTRY ABOVE 02 DAYS; 07-Dec-2026 ("T&A GAP - IN-TRANSIT OVERAGEING > 3 DAYS") T&A GAP - INTRANSIT
  // ABOVE 03 BGT DAYS
  // 21-Dec-2026: ASN ON HOLD, CITY WISE STATUS OVERDUE, GATE ENTRY ABOVE 02 DAYS, INTRANSIT ABOVE 03 BGT DAYS and PROCESS STATUS
  // AGEING GREATER THAN 7 DAYS deleted from V2Pulse (V65022: "delete all this report") - removed from this list
  // 21-Dec-2026 (later): + PO DEL OVERAGING, PO DELIVERY DATE EXT. MORE THAN 3 DAYS, PO RAISED WITH DEL AGEING LESS THAN 7 DAYS,
  // VEND PO CONF PENDING GREATER THAN 2 DAYS removed (reports deleted)
  var RIDS = [
    "cfdd57ae-322c-4ff4-bde6-588482364e79",    // 22-Dec-2026: STITCHING > 20 DAYS (B&M > T&A)
    "c8d4d4cd-4bc8-4869-a15b-9951a60dcad5",    // 22-Dec-2026: PRINTING > 4 DAYS (B&M > T&A)
    "e95e8f6c-df77-44be-990c-5c0cab7d3f3c",    // 22-Dec-2026: EMBROIDERY > 4 DAYS (B&M > T&A)
    "3fb598e1-acd3-441b-90a7-4a237c49d646",    // 22-Dec-2026: VALUE ADDITION > 4 DAYS (B&M > T&A)
    "33130bcc-a134-4acd-8bd5-5ecfa8a3737e",    // 23-Dec-2026: FINISHING > 5 DAYS (B&M > T&A)
    "ed2a302c-2e29-4eb9-b03b-89352f59312f",    // 23-Dec-2026: BARCODING > 1 DAYS (B&M > T&A)
    "36f4a206-99a8-4475-8e6d-fa44f203ce31",    // 23-Dec-2026: PO DEL EXT MORE THAN 3 TIMES (B&M > T&A)
    "764025ce-0a4d-48d0-95d6-f706ca06e036",    // 23-Dec-2026: PO DELIVERY OVER AGING > 1 DAYS (B&M > T&A)
    "9138fd7d-2a94-4977-92d1-707cd2ffb80f",    // 22-Dec-2026: CUTTING > 4 DAYS (B&M > T&A)
    "7cb4aa3a-c68a-4714-a4c0-6f211003029b",    // 21-Dec-2026: FABRIC RECEIVED > 3 DAYS (B&M > T&A)
    "5c264847-9faf-4520-92b5-c870b7ce3ffc",    // 21-Dec-2026: FABRIC ORDER > 45 DAYS (B&M > T&A)
    "281d2df0-d9bd-41e1-8da6-c1934f27c4d7",    // 21-Dec-2026: PO CREATED > 1 DAYS (B&M > T&A)
    "41a3352e-c24b-4f16-82be-a8b4520464ab",    // 21-Dec-2026: GATE ENTRY > 2 DAYS BUT GOODS NOT GRC (B&M > T&A > SCM)
    "380fe69e-cffa-4253-94e7-28c6b16e4f9c",    // 21-Dec-2026: GOODS IN TRANSIT > 4 DAYS BUT GOODS NOT RECEIVED (B&M > T&A > SCM)
    "94855a42-2657-4e24-be39-b7425c60fa5c",    // 21-Dec-2026: QC DONE > 1 DAYS BUT ASN NOT APPLY (B&M > T&A > QC)
    "ce9c0f16-6477-4ed1-8e6e-3f39b6be519b",    // 21-Dec-2026: RFQC > 2 DAYS BUT GOODS NOT QC (B&M > T&A > QC)
    "4c2ea5bb-810a-406b-91d0-73e16b448cb6",    // 21-Dec-2026: ASN REJECTED > 2 DAYS (B&M > T&A > ASN)
    "926dfa83-3753-48b6-a6fa-0e5f7d901f1c",    // 21-Dec-2026: ASN ON HOLD > 2 DAYS (B&M > T&A > ASN)
    "4ba49b92-a27a-401b-bf38-716f043ff5eb",    // 21-Dec-2026: ASN APPROVED > 2 DAYS BUT GOODS NOT IN TRANSIT (B&M > T&A > ASN)
    "f85138e1-49fe-49d6-839a-76d61894cfb0",    // 21-Dec-2026: ASN APPLY > 1 DAYS BUT ASN NOT APPROVED (B&M > T&A > ASN)
    "e69273c5-22ef-4eea-976a-c80ed1362f36",    // 18-Dec-2026: PP DISPATCH BY V2 > 03 DAYS (B&M > T&A > PP)
    "41e11f23-d944-43c1-a04b-a60ed7e0c75c",    // 18-Dec-2026: PP REJECTED > 1 DAYS (B&M > T&A > PP)
    "a0b99176-aebe-4838-a822-77a380fe5901",    // 18-Dec-2026: PP APPROVAL DONE > 1 DAY (B&M > T&A > PP)
    "b6afeb88-290c-4b2d-8d9a-810b59c47519",    // 18-Dec-2026: PP RECEIVE AT V2 > 02 DAYS (B&M > T&A > PP)
    "40330b25-ea72-4625-8dd3-5f2444eba7b3",    // 07-Dec-2026 (Pinku: "same theme"): BODY FABRIC CONSUMPTION - PD (with pulse-pdbody.js)
    "6297b3ba-db95-41b6-b237-12af98ed21f3"];   // 17-Dec-2026 (Pinku: "new theme grid excel sheet format same like grc po pend"):
                                               // B&M DASHBOARD, DIV and SUB-DIV tabs (with pulse-bmprpo.js's "+" month buttons)
  // the grid's yellow headings (GRC PEND PO WISE, 07-Dec-2026); matched on the heading text without spaces / dots / dashes
  var YELLOW = { PONO: 1, VNDNM: 1, SEG: 1, DIV: 1, SUBDIV: 1, MAJCAT: 1, INTDELDT: 1, DELIVERYCOUNT: 1 };
  var DIVIDER = "PENDPOQTY";
  var FITC = "/reports/dynamic/6297b3ba-db95-41b6-b237-12af98ed21f3";   // columns sized to their content (22-Dec-2026)
  function key(s) { return String(s || "").toUpperCase().replace(/[^A-Z0-9]+/g, ""); }
  function on() {
    for (var i = 0; i < RIDS.length; i++) if (location.pathname.indexOf("/reports/dynamic/" + RIDS[i]) === 0) return true;
    return false;
  }

  if (!document.getElementById("asnholdtheme-css")) {
    var S = "html.ahx main section.card table.data";
    var cs = document.createElement("style"); cs.id = "asnholdtheme-css";
    cs.textContent =
      S + "{font-family:Calibri,Carlito,'Segoe UI',Arial,sans-serif!important;font-size:10.67px!important;color:#000!important;border-collapse:separate!important;border-spacing:0!important}" +
      S + " th," + S + " td{border-right:1px solid #000!important;border-bottom:1px solid #000!important;padding:1px 4px!important;line-height:15px!important}" +
      S + " tr>:first-child{border-left:1px solid #000!important}" +
      S + " thead tr:first-child th{border-top:1px solid #000!important}" +
      S + " tbody td{background:#fff!important;color:#000!important;font-weight:400!important}" +
      S + " tbody tr:hover td{background:#F2F7FC!important}" +
      // band row (GAP / PART-A): the grid's light blue, bold, centred
      S + " thead tr:not(.ahx-h):not(.ahx-fr) th{background:#DBEEF4!important;color:#000!important;font-weight:600!important;text-align:center!important}" +
      // headings: #DDEBF7, key columns yellow - bold, centred, wrapping
      S + " thead tr.ahx-h th{background:#DDEBF7!important;color:#000!important;font-weight:600!important;text-align:center!important;" +
      "vertical-align:middle!important;white-space:normal!important;overflow-wrap:normal!important;padding:3px 5px 2px!important}" +
      S + " thead tr.ahx-h th.ahx-y{background:#FFFF00!important}" +
      // COLUMN WIDTH = ITS CONTENT (22-Dec-2026, Pinku on B&M DASHBOARD: "fix column width according to column content"): the
      // report sets every heading to 58-110 px and the first column to 200 px, so short columns stay wide and long ones are
      // cut. On html.ahx-fitc (B&M DASHBOARD only) those limits go: a column is as wide as its widest value or its longest
      // heading word (headings still wrap). A column given its own width (dragged edge, Width / Shrink: .ahx-rs) keeps it.
      "html.ahx.ahx-fitc main section.card table.data thead th:not(.ahx-rs),html.ahx.ahx-fitc main section.card table.data tbody td:not(.ahx-rs)"
        + "{min-width:0!important;max-width:none!important;width:auto!important}" +
      // the first column (SEG › DIV ...) as narrow as its widest row label (22-Dec-2026, user picture: about half its old width)
      "html.ahx.ahx-fitc main section.card table.data thead tr:first-child>th:first-child:not(.ahx-rs),"
        + "html.ahx.ahx-fitc main section.card table.data tbody tr>td:first-child:not(.ahx-rs){width:1px!important}" +
      "html.ahx.ahx-fitc main section.card table.data tbody td:not(.ahx-rs){white-space:nowrap!important}" +
      // EXCEL AUTOFILTER ROW (as GAP REPORTS - FUNCTION WISE): under the headings, a white row with a ▼ box at the right of
      // every column; the heading's own small filter icon is hidden (kept, it still anchors the filter box)
      S + " thead tr.ahx-h th button[title^='Filter']{position:absolute!important;left:0;bottom:0;width:1px!important;height:1px!important;min-height:0!important;margin:0!important;opacity:0!important;pointer-events:none!important}" +
      S + " thead tr.ahx-fr th{position:sticky;background:#fff!important;padding:1px 2px!important;height:17px;text-align:right!important;z-index:2}" +
      S + " thead tr.ahx-fr th button{display:inline-flex;align-items:center;justify-content:center;width:15px;height:14px;padding:0;margin:0;border:1px solid #7f7f7f;border-radius:2px;background:#f3f3f3;color:#000;font-size:8px;line-height:1;cursor:pointer;vertical-align:middle}" +
      S + " thead tr.ahx-fr th button:hover{background:#E8F0FB;border-color:#1F5FBF}" +
      S + " thead tr.ahx-fr th.on button{background:#DDEBF7;border-color:#1F5FBF;color:#1F5FBF}" +
      S + " thead th svg," + S + " thead th button{color:#000!important}" +
      // Total row: peach, bold, navy
      S + " tbody tr.ahx-tot td{background:#FCE4D6!important;color:#1F3864!important;font-weight:700!important}" +
      // yellow divider before PEND PO QTY
      S + " th.ahx-d," + S + " td.ahx-d{border-left:4px solid #FFFF00!important}" +
      // Excel filter box (the heading's own popup, drawn inside the th): Calibri, left-aligned, Excel's top menu
      S + " thead th div.card.p-2{font-family:Calibri,Carlito,'Segoe UI',Arial,sans-serif;font-size:12px;font-weight:400;text-align:left;white-space:normal;color:#000;width:300px}" +
      S + " thead th div.card.p-2 label{font-weight:400}" +
      S + " .ahx-xm{display:grid;margin:0 0 6px}" + S + " .ahx-xm hr{border:0;border-top:1px solid #d0d7de;margin:3px 0}" +
      S + " .ahx-xm button{display:flex;align-items:center;gap:8px;width:100%;border:0;background:none;padding:4px 6px;border-radius:4px;font:inherit;color:#000;text-align:left;cursor:pointer}" +
      S + " .ahx-xm button:hover{background:#E8F0FB}" + S + " .ahx-xm button.on{font-weight:700;color:#1F5FBF}" +
      S + " .ahx-xm .i{width:28px;flex:none;font-size:10px;font-weight:700;color:#1F5FBF;letter-spacing:-.02em}" +
      S + " .ahx-cancel{margin-left:6px}" +
      // 3 words by default: the cell's own text is hidden, its first three words drawn over it
      // toolbar settings: row height, icons off, filter row hidden, a column jumped to
      "html.ahx main section.card table.data.ahx-rh1 tbody td{padding-top:4px!important;padding-bottom:4px!important}" +
      "html.ahx main section.card table.data.ahx-rh2 tbody td{padding-top:9px!important;padding-bottom:9px!important}" +
      "html.ahx main section.card table.data.ahx-icoff .ahx-tools,html.ahx main section.card table.data.ahx-icoff .ahx-rz{display:none!important}" +
      "html.ahx main section.card table.data.ahx-frh thead tr.ahx-fr{display:none!important}" +
      S + " thead tr.ahx-h th.ahx-flash{box-shadow:inset 0 0 0 2px #1F5FBF;background:#FFF2CC!important}" +
      // toolbar (the GRC grid's bar): 26px controls, 8pt, quiet borders
      "html.ahx .ahx-tb{display:flex;flex-wrap:wrap;align-items:center;gap:4px;padding:6px 8px;margin:0 0 6px;border:1px solid #d0d7de;border-radius:10px;background:#fff;font:10.67px/1 'Segoe UI',Calibri,Carlito,Arial,sans-serif;color:#1f2937}" +
      "html.ahx .ahx-tb>button,html.ahx .ahx-tb .seg button{display:inline-flex;align-items:center;gap:5px;height:26px;padding:0 9px;border:1px solid #cbd5e1;border-radius:6px;background:#fff;font:inherit;color:#1f2937;cursor:pointer;white-space:nowrap;box-sizing:border-box}" +
      "html.ahx .ahx-tb>button:hover,html.ahx .ahx-tb .seg button:hover{background:#EEF4FD}" +
      "html.ahx .ahx-tb>button.ic{width:28px;padding:0;justify-content:center}" +
      "html.ahx .ahx-tb>button.on{background:#EEF4FD;border-color:#1F5FBF;color:#1F5FBF}" +
      "html.ahx .ahx-tb>button.off{color:#94a3b8}" +
      "html.ahx .ahx-tb>button.pr{border-color:#1F5FBF;color:#1F5FBF;font-weight:600}" +
      "html.ahx .ahx-tb>button.fbtn .cnt{display:inline-grid;place-items:center;min-width:18px;height:18px;padding:0 4px;border-radius:999px;background:#1F5FBF;color:#fff;font-style:normal;font-weight:700;box-sizing:border-box}" +
      "html.ahx .ahx-tb>button.fbtn .car{color:#64748b;margin-left:2px}" +
      "html.ahx .ahx-tb input.ahx-jump{height:26px;width:150px;padding:0 9px;border:1px solid #cbd5e1;border-radius:6px;font:inherit;background:#fff;color:#000;box-sizing:border-box}" +
      "html.ahx .ahx-tb .sp{flex:1 1 auto}" +
      "@media (max-width:1499px){html.ahx .ahx-tb>button:not(.fbtn)>svg+span{display:none}html.ahx .ahx-tb .lab{display:none}}" +
      "html.ahx .ahx-tb .lab{color:#64748b}" +
      "html.ahx .ahx-tb .seg{display:inline-flex;padding:2px;border:1px solid #cbd5e1;border-radius:7px;background:#F1F5F9;gap:2px}" +
      "html.ahx .ahx-tb .seg button{height:20px;border:0;border-radius:5px;background:transparent;padding:0 9px}" +
      "html.ahx .ahx-tb .seg button.on{background:#DCE8F8;color:#1F5FBF;font-weight:600}" +
      "html.ahx .ahx-tb.min{padding:2px 6px;border-style:dashed}html.ahx .ahx-tb.min button.show{height:20px;border:0;color:#1F5FBF}" +
      // the report's levels bar reads "Drill path"; its find bar goes (Jump to / Columns are in the toolbar)
      "html.ahx .ahx-dp .ahx-dpl{font-size:0!important}html.ahx .ahx-dp .ahx-dpl::before{content:'Drill path';font-size:11px;font-weight:600;color:#64748b}" +
      "html.ahx .ahx-dp .chip{border-radius:999px!important}" +
      // the Drill path bar sits over the table (its Add level list is not covered by the band / headings); the report's own
      // find bar folds to nothing but stays in the page, so its Columns list (opened by the toolbar) shows at the right
      "html.ahx .ahx-dp{position:relative;z-index:1}html.ahx .ahx-dp:hover,html.ahx .ahx-dp:focus-within{z-index:90}" +
      // filters on (toolbar's second line) and the window's horizontal scroll bar
      "html.ahx .ahx-tb .frow{flex-basis:100%;display:flex;flex-wrap:wrap;align-items:center;gap:6px;padding-top:6px;margin-top:1px;border-top:1px dashed #e2e8f0}" +
      "html.ahx .ahx-tb .frow .fl{color:#64748b;font-weight:600}" +
      "html.ahx .ahx-tb .frow .chip{display:inline-flex;align-items:center;height:24px;border:1px solid #bcd0ee;border-radius:999px;background:#EEF4FD;overflow:hidden}" +
      "html.ahx .ahx-tb .frow .chip button{border:0;background:none;font:inherit;cursor:pointer;height:100%}" +
      "html.ahx .ahx-tb .frow .chip .lb{padding:0 4px 0 10px;color:#1f2937;max-width:360px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}html.ahx .ahx-tb .frow .chip .lb b{color:#1F5FBF;font-weight:600}" +
      "html.ahx .ahx-tb .frow .chip .x{padding:0 8px;color:#64748b;font-size:13px}html.ahx .ahx-tb .frow .chip .x:hover{background:#dbe7f8;color:#B42318}" +
      "html.ahx .ahx-tb .frow .clr{border:0;background:none;color:#1F5FBF;cursor:pointer;font:inherit;font-weight:600;padding:0 4px}" +
      ".ahx-hs{position:fixed;bottom:0;height:16px;overflow-x:auto;overflow-y:hidden;z-index:70;background:#f8fafc;border-top:1px solid #cbd5e1;box-shadow:0 -2px 8px rgba(15,23,42,.10);display:none}.ahx-hs>div{height:1px}" +
      "html.ahx .ahx-fdh{height:0!important;min-height:0!important;margin:0!important;padding:0!important;overflow:visible!important;position:relative;z-index:90;justify-content:flex-end}" +
      "html.ahx .ahx-fdh>:not(.relative){display:none!important}html.ahx .ahx-fdh>.relative>button{display:none!important}" +
      ".ahx-menu .pl{display:flex;align-items:center}.ahx-menu .pl button{flex:1}.ahx-menu .pl button.del{flex:none;width:26px;text-align:center;color:#B42318}" +
      ".ahx-menu .sv{display:flex;align-items:center;gap:4px;padding:4px}.ahx-menu .sv input,.ahx-menu .sv select{min-width:0;height:24px;padding:0 6px;border:1px solid #c9d2dc;border-radius:5px;font:inherit;background:#fff}.ahx-menu .sv input:not([type=number]){flex:1}.ahx-menu .sv button{width:auto;padding:3px 10px}" +
      // full screen
      "html.ahx section.card.ahx-fs{position:fixed!important;inset:8px!important;z-index:60!important;grid-row:auto!important;margin:0!important;overflow:auto;box-shadow:0 10px 40px rgba(0,0,0,.35)}" +
      "html.ahx section.card.ahx-fs .overflow-auto{max-height:calc(100vh - 150px)!important}" +
      "html.ahx-fson body{overflow:hidden}" +
      S + " tbody td.ahx-3w{font-size:0!important}" + S + " tbody td.ahx-3w::before{content:attr(data-ahx-3w);font-size:var(--ahx-fs,12px)}" +
      // column width (resize): the handle on a heading's right edge; a resized column wraps its text
      S + " thead tr.ahx-h th .ahx-rz{position:absolute;top:0;right:-3px;bottom:0;width:7px;cursor:col-resize;z-index:5}" +
      S + " thead tr.ahx-h th .ahx-rz:hover{background:rgba(31,95,191,.35)}" +
      S + " .ahx-rs{box-sizing:border-box!important;white-space:normal!important;overflow-wrap:anywhere;overflow:hidden}" +
      "html.ahx-rzing,html.ahx-rzing *{cursor:col-resize!important;user-select:none!important}" +
      // heading tools (07-Dec-2026): a small bar at the top of a heading on hover - freeze, move, +, remove, rename
      S + " thead tr.ahx-h th .ahx-tools{position:absolute;top:calc(100% - 13px);left:50%;transform:translateX(-50%);display:none;align-items:center;gap:4px;padding:4px 5px;box-sizing:border-box;background:#fff;border:1px solid #dfe4ea;border-radius:9px;box-shadow:0 4px 14px rgba(15,23,42,.16);z-index:8;white-space:nowrap}" +
      S + " thead tr.ahx-h th:hover .ahx-tools{display:flex}" + S + " thead tr.ahx-h th:hover{z-index:75!important}" +
      S + " thead tr.ahx-h th .ahx-tools button{display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;padding:0;margin:0;border:1px solid #e3e8ef;border-radius:6px;background:#f8fafc;color:#334155!important;font:600 14px/1 Arial,sans-serif;cursor:pointer;box-sizing:border-box}" +
      S + " thead tr.ahx-h th .ahx-tools button:hover{background:#EEF4FD;border-color:#bcd0ee}" + S + " thead tr.ahx-h th .ahx-tools button.on{background:#DDEBF7;border-color:#1F5FBF;color:#1F5FBF!important}" +
      S + " .ahx-tools button.grip{cursor:grab;color:#a0aec0!important}" + S + " .ahx-tools button.add{color:#1F5FBF!important}" + S + " .ahx-tools button.rm{color:#334155!important}" +
      S + " thead tr.ahx-h th.ahx-dropl{box-shadow:inset 3px 0 0 #1F5FBF}" + S + " thead tr.ahx-h th.ahx-dropr{box-shadow:inset -3px 0 0 #1F5FBF}" +
      S + " th.ahx-pinlast," + S + " td.ahx-pinlast{border-right:2px solid #000!important}" +
      S + " thead tr.ahx-bandoff{display:none!important}" +
      S + " .th-btn[data-ahx-nm]{font-size:0!important}" + S + " .th-btn[data-ahx-nm]::before{content:attr(data-ahx-nm);font-size:10.67px}" +
      S + " input.ahx-rn{position:absolute;left:2px;right:2px;top:50%;transform:translateY(-50%);z-index:7;font:600 11px Calibri,Carlito,Arial,sans-serif;padding:2px 4px;border:1px solid #1F5FBF;border-radius:3px;background:#fff;color:#000}" +
      ".ahx-menu{position:fixed;z-index:9999;min-width:220px;max-height:60vh;overflow:auto;background:#fff;border:1px solid #c9d2dc;border-radius:8px;box-shadow:0 6px 18px rgba(0,0,0,.18);padding:4px;font:12px Calibri,Carlito,'Segoe UI',Arial,sans-serif;color:#000}" +
      ".ahx-menu .hd{padding:4px 8px;color:#64748b;font-weight:600}.ahx-menu hr{border:0;border-top:1px solid #e2e8f0;margin:4px 0}" +
      ".ahx-menu button{display:block;width:100%;text-align:left;border:0;background:none;padding:5px 8px;border-radius:4px;font:inherit;color:#000;cursor:pointer}" +
      ".ahx-menu button:hover{background:#E8F0FB}.ahx-menu button.b{font-weight:600;color:#1F5FBF}";
    (document.head || document.documentElement).appendChild(cs);
  }

  function paint() {
    if (HS && HS.length) hsSoon();
    var act = on();
    document.documentElement.classList.toggle("ahx", act);
    document.documentElement.classList.toggle("ahx-fitc", act && location.pathname.indexOf(FITC) === 0);
    if (!act) return;
    var ts = document.querySelectorAll("main section.card table.data");
    for (var i = 0; i < ts.length; i++) {
      var t = ts[i], hr = null;
      if (!t.tHead) continue;
      for (var h = t.tHead.rows.length - 1; h >= 0; h--) { var tr0 = t.tHead.rows[h]; if (!tr0.classList.contains("ahx-fr") && !tr0.classList.contains("ahx-band")) { hr = tr0; break; } }
      if (!hr) continue;
      for (h = 0; h < t.tHead.rows.length; h++) { var trh = t.tHead.rows[h]; if (!trh.classList.contains("ahx-fr") && !trh.classList.contains("ahx-band")) trh.classList.toggle("ahx-h", trh === hr); }
      var natH = natOrder(hr), n = natH.length, div = -1;
      for (var j = 0; j < n; j++) {
        var k = key(thName(natH[j]));
        natH[j].classList.toggle("ahx-y", !!YELLOW[k]);
        natH[j].classList.toggle("ahx-d", k === DIVIDER);
        if (k === DIVIDER) div = j;
      }
      var rows = t.tBodies.length ? t.tBodies[0].rows : [];
      for (var r = 0; r < rows.length; r++) {
        var row = rows[r];
        if (row.cells.length !== n) { row.classList.toggle("ahx-tot", false); continue; }
        var nat = natOrder(row);
        row.classList.toggle("ahx-tot", !!nat[0] && /^(grand\s+)?total$/i.test(nat[0].textContent.trim()));
        for (var q = 0; q < n; q++) nat[q].classList.toggle("ahx-d", q === div);
      }
      filterRow(t, hr, natH, div);
      layout(t, hr, natH);
      if (rzOn()) { toolbar(t); winScroll(t); }
      fit(t);
      if (document.documentElement.classList.contains("ahx-fitc")) stickTops(t);
      var pops = t.tHead.querySelectorAll("th div.card.p-2");
      for (var p = 0; p < pops.length; p++) xlMenu(pops[p]);
    }
  }

  // NATURAL COLUMN ORDER (07-Dec-2026, for move / freeze / remove): every cell of a heading, filter or body row carries
  // data-ahx-i = its column's place in the report's own order. A row the report draws new comes in its own order; a cell
  // the report adds later (a band unfolded, Columns) went in right before its next column, so the order is rebuilt from that.
  function natOrder(row) {
    var cs = row.cells, n = cs.length, out = new Array(n), ok = true, i;
    for (i = 0; i < n; i++) {
      var v = cs[i].getAttribute("data-ahx-i");
      if (v === null || +v >= n || out[+v]) { ok = false; break; }
      out[+v] = cs[i];
    }
    if (ok) return out;
    var list = [], untagged = [];
    for (i = 0; i < n; i++) if (cs[i].getAttribute("data-ahx-i") !== null) list.push(cs[i]); else untagged.push(cs[i]);
    list.sort(function (a, b) { return +a.getAttribute("data-ahx-i") - +b.getAttribute("data-ahx-i"); });
    for (i = untagged.length - 1; i >= 0; i--) {
      var u = untagged[i], s = u.nextElementSibling, at = s ? list.indexOf(s) : -1;
      if (at < 0) list.push(u); else list.splice(at, 0, u);
    }
    for (i = 0; i < list.length; i++) list[i].setAttribute("data-ahx-i", String(i));
    return list;
  }
  function thName(th) {   // the report's own heading name (not a rename, not the sort arrow, not an open filter box)
    var sb = th.querySelector(".th-btn");
    return (sb ? sb.textContent : th.textContent).replace(/[▲▼]/g, "").trim();
  }

  // EXCEL AUTOFILTER ROW (07-Dec-2026, user picture of GAP REPORTS - FUNCTION WISE - RPT HL: "add on these filters and
  // sortings"): one ▼ box per column under the headings, sticky with them. A ▼ opens that column's own filter box (sort
  // A-Z / Z-A, clear, search, value list / range, OK, Cancel); a filtered column's box is shown blue. "Clear column
  // filters (n)" above the table (the report's own button) clears them all.
  function filterRow(t, hr, natH, div) {
    var fr = t.tHead.querySelector("tr.ahx-fr"), n = natH.length;
    if (fr && (fr.cells.length !== n || fr.previousElementSibling !== hr)) { fr.parentNode.removeChild(fr); fr = null; }
    if (!fr) {
      fr = document.createElement("tr"); fr.className = "ahx-fr";
      for (var j = 0; j < n; j++) {
        var c = document.createElement("th"), b = document.createElement("button");
        c.setAttribute("data-ahx-i", String(j));
        b.type = "button"; b.textContent = "▼";
        b.addEventListener("click", (function (jj) {
          return function (e) {
            e.preventDefault(); e.stopPropagation();
            var hc = hr.isConnected ? hr.querySelector("th[data-ahx-i='" + jj + "']") : null, fb = hc && hc.querySelector("button[title^='Filter']");
            if (fb) fb.click();
          };
        })(j));
        c.appendChild(b); fr.appendChild(c);
      }
      hr.parentNode.insertBefore(fr, hr.nextSibling);
    }
    var top = hr.offsetTop + hr.offsetHeight, natF = natOrder(fr);
    for (var q = 0; q < n; q++) {
      var hc = natH[q], fc = natF[q], fb = hc.querySelector("button[title^='Filter']");
      if (fc.style.top !== top + "px") fc.style.top = top + "px";
      fc.firstChild.style.visibility = fb ? "" : "hidden";   // a heading without a filter: empty cell, no box
      fc.firstChild.title = "Filter / sort " + thName(hc);
      fc.classList.toggle("on", !!fb && /brand-soft/.test(fb.getAttribute("style") || ""));
      fc.classList.toggle("ahx-d", q === div);
    }
  }

  // HEADING TOOLS (07-Dec-2026, user picture of the GRC PEND PO WISE grid's heading buttons: "only add on filters, sorting
  // and column drag and drop - this type of filter, pin, rename"): on hover over a heading - Freeze (pin: the column stays
  // at the left while scrolling sideways), drag (drop it on another heading to move it there), + (bring back a removed
  // column, reset), x (remove the column), rename (pencil). FOR YOU: saved in this browser per report table (localStorage)
  // - the report, its data and its saved settings are not changed. The first column (row label) stays first.
  var PIN = '<svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M6 2h4l-.5 4 2.5 2.5H4L6.5 6z"/><path d="M8 8.5V14"/></svg>';
  var GRIP = '<svg viewBox="0 0 16 16" width="12" height="12" fill="currentColor"><circle cx="6" cy="4" r="1.2"/><circle cx="10" cy="4" r="1.2"/><circle cx="6" cy="8" r="1.2"/><circle cx="10" cy="8" r="1.2"/><circle cx="6" cy="12" r="1.2"/><circle cx="10" cy="12" r="1.2"/></svg>';
  var PEN = '<svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M3 13l1-3.5L11 2.5 13.5 5 6.5 12z"/><path d="M9.5 4l2.5 2.5"/></svg>';
  function lsKey(t) {
    var c = t.closest("section.card"), h3 = c && c.querySelector("h3"), m = /\/reports\/dynamic\/([0-9a-f-]{36})/.exec(location.pathname);
    return "ahx.layout." + (m ? m[1] : "") + "." + (h3 ? h3.textContent.trim() : "table");
  }
  function lsGet(t) {
    try {
      var v = JSON.parse(localStorage.getItem(lsKey(t)) || "null");
      if (v && typeof v === "object") return { order: v.order || [], pin: v.pin || {}, hide: v.hide || {}, nm: v.nm || {}, w: v.w || {}, tx: v.tx || "", rh: v.rh || 0, ic: v.ic || 0, ufz: v.ufz || 0, fhide: v.fhide || 0, tbh: v.tbh || 0 };
    } catch (e) { /* bad value */ }
    return { order: [], pin: {}, hide: {}, nm: {}, w: {}, tx: "", rh: 0, ic: 0, ufz: 0, fhide: 0, tbh: 0 };
  }
  function lsPut(t, st) { try { localStorage.setItem(lsKey(t), JSON.stringify(st)); } catch (e) { /* private window */ } }
  function uniq(names) {   // a name twice (rare) -> NAME, NAME #2
    var seen = {};
    return names.map(function (x) { seen[x] = (seen[x] || 0) + 1; return seen[x] > 1 ? x + " #" + seen[x] : x; });
  }
  function seqOf(names, st, lock) {   // display order (natural indices): first column, frozen, the rest; saved order kept
    var res = [], i, p;
    for (i = 0; i < st.order.length; i++) { p = names.indexOf(st.order[i]); if (p >= 0 && res.indexOf(p) < 0) res.push(p); }
    for (i = 0; i < names.length; i++) {
      if (res.indexOf(i) >= 0) continue;
      var prev = -1;
      for (p = i - 1; p >= 0; p--) { prev = res.indexOf(p); if (prev >= 0) break; }
      res.splice(prev + 1, 0, i);
    }
    var head = lock ? [0] : [], pins = [], rest = [];
    res.forEach(function (x) { if (lock && x === 0) return; (st.pin[names[x]] ? pins : rest).push(x); });
    return head.concat(pins, rest);
  }
  function layout(t, hr, natH) {
    var st = lsGet(t), names = uniq(natH.map(thName)), n = names.length, i, j, r;
    if (t.__ahxLock == null) { var hs0 = getComputedStyle(natH[0]); t.__ahxLock = hs0.position === "sticky" && hs0.left !== "auto"; }
    var lock = t.__ahxLock;
    var seq = seqOf(names, st, lock), custom = false;
    for (i = 0; i < n; i++) if (seq[i] !== i || st.hide[names[i]]) { custom = true; break; }
    // rows to arrange: headings, filter row, body rows of the same width
    var rows = [hr], fr = t.tHead.querySelector("tr.ahx-fr");
    if (fr && fr.cells.length === n) rows.push(fr);
    var body = t.tBodies.length ? t.tBodies[0].rows : [];
    for (i = 0; i < body.length; i++) if (body[i].cells.length === n) rows.push(body[i]);
    var pinned = {}, lastPin = -1;
    for (i = 0; i < n; i++) if (st.pin[names[i]] && !(lock && i === 0) && !st.hide[names[i]]) pinned[i] = 1;
    for (i = seq.length - 1; i >= 0; i--) if (pinned[seq[i]]) { lastPin = seq[i]; break; }
    var nats = [];
    for (r = 0; r < rows.length; r++) {
      var row = rows[r], nat = row === hr ? natH : natOrder(row), same = true;
      nats.push(nat);
      for (j = 0; j < n; j++) if (row.cells[j] !== nat[seq[j]]) { same = false; break; }
      if (!same) for (j = 0; j < n; j++) row.appendChild(nat[seq[j]]);
      for (j = 0; j < n; j++) {
        var want = st.hide[names[j]] ? "none" : "";
        if (nat[j].style.display !== want) nat[j].style.display = want;
      }
    }
    // frozen columns: sticky at the left, after the first column, in display order
    var acc = lock ? natH[0].offsetWidth : 0, lefts = {};
    for (i = 0; i < seq.length; i++) { var x = seq[i]; if (pinned[x]) { lefts[x] = acc; acc += natH[x].offsetWidth; } }
    for (r = 0; r < rows.length; r++) {
      var rn = nats[r], isH = rows[r] === hr, isF = rows[r] === fr, z = isH ? "4" : isF ? "3" : "1";
      for (j = 0; j < n; j++) {
        var c = rn[j];
        if (pinned[j]) {
          if (!c.classList.contains("ahx-pin")) c.classList.add("ahx-pin");
          if (c.style.position !== "sticky") c.style.position = "sticky";
          if (c.style.left !== lefts[j] + "px") c.style.left = lefts[j] + "px";
          if (c.style.zIndex !== z) c.style.zIndex = z;
        } else if (c.classList.contains("ahx-pin")) {
          c.classList.remove("ahx-pin");
          c.style.left = ""; c.style.zIndex = "";
          if (!isH && !isF) c.style.position = "";
        }
        if (c.classList.contains("ahx-pinlast") !== (j === lastPin)) c.classList.toggle("ahx-pinlast", j === lastPin);
      }
    }
    if (fr && lock && fr.cells.length === n) {   // the filter row's first cell stays at the left with the first column
      var f0 = natOrder(fr)[0];
      if (f0.style.left !== "0px") f0.style.left = "0px";
      if (f0.style.zIndex !== "3") f0.style.zIndex = "3";
    }
    if (rzOn()) { widths(t, natH, names, st); words(t, natH, names, st); look(t, st); }
    bandRow(t, hr, natH, seq, names, st, custom, lock, pinned, lefts);
    tools(t, natH, names, st, lock);
    names.forEach(function (nm0, q) {   // renamed headings (drawn over the report's own name, which stays in the page)
      var sb = natH[q].querySelector(".th-btn"); if (!sb) return;
      var nn = st.nm[nm0], so = natH[q].getAttribute("aria-sort");
      var v = nn ? nn + (so === "ascending" ? " ▲" : so === "descending" ? " ▼" : "") : null;
      if (v === null) { if (sb.hasAttribute("data-ahx-nm")) sb.removeAttribute("data-ahx-nm"); }
      else if (sb.getAttribute("data-ahx-nm") !== v) sb.setAttribute("data-ahx-nm", v);
    });
  }
  // a moved / removed column breaks the report's band row (GAP / PART-A): then the band row is drawn again over the columns
  // as they now stand (same names, same colours); Reset gives the report's own band row (and its folding) back
  function bandRow(t, hr, natH, seq, names, st, custom, lock, pinned, lefts) {
    var rb = null, own = t.tHead.querySelector("tr.ahx-band"), i;
    for (i = 0; i < t.tHead.rows.length; i++) {
      var x = t.tHead.rows[i];
      // 22-Dec-2026 (B&M DASHBOARD moved up and down without end): pulse-bmppt.js's group row (tr.bm-super, FLOOR PENDING) is not
      // the report's band row - taking it hid it (ahx-bandoff) and put this band above it; pulse-bmppt.js then put its row back
      // on top, ~4 times a second, the table 19 px taller / shorter each time
      if (x !== hr && !x.classList.contains("ahx-fr") && !x.classList.contains("ahx-band") && !x.classList.contains("bm-super")) { rb = x; break; }
    }
    var lab = null;
    if (rb) {
      // 07-Dec: span = the report's own colspan (pulse-pdbody.js narrows it for the columns it hides, original in data-pdb-cs)
      var spanOf = function (c) { return parseInt(c.getAttribute("data-pdb-cs"), 10) || c.colSpan; };
      var tot = 0; for (i = 0; i < rb.cells.length; i++) tot += spanOf(rb.cells[i]);
      if (tot === natH.length) {
        lab = [];
        for (i = 0; i < rb.cells.length; i++) for (var s = 0; s < spanOf(rb.cells[i]); s++) lab.push(rb.cells[i].textContent.trim());
      }
      if (!rb.classList.contains("ahx-bandoff") && rb.offsetHeight) t.__ahxBandH = rb.offsetHeight;
    }
    if (!custom || !lab) {
      if (own) own.parentNode.removeChild(own);
      if (rb && rb.classList.contains("ahx-bandoff")) rb.classList.remove("ahx-bandoff");
      return;
    }
    var runs = [], cur = null;
    seq.forEach(function (q) {
      if (st.hide[names[q]] || natH[q].classList.contains("pdb-hide")) return;
      var fz = (lock && q === 0) || !!pinned[q];
      if (cur && cur.l === lab[q] && !fz && !cur.fz) { cur.n++; return; }
      cur = { l: lab[q], n: 1, fz: fz, q: q }; runs.push(cur);
    });
    var sig = runs.map(function (r) { return r.l + ":" + r.n + ":" + (r.fz ? (lock && r.q === 0 ? 0 : lefts[r.q]) : "-"); }).join("|");
    if (!own || own.__sig !== sig) {
      if (own) own.parentNode.removeChild(own);
      own = document.createElement("tr"); own.className = "ahx-band"; own.__sig = sig;
      runs.forEach(function (rn) {
        var th = document.createElement("th"); th.colSpan = rn.n; th.textContent = rn.l.replace(/^▾\s*/, "");
        th.style.position = "sticky"; th.style.top = "0px"; th.style.height = (t.__ahxBandH || 19) + "px"; th.style.boxSizing = "border-box";
        if (rn.fz) { th.style.left = (lock && rn.q === 0 ? 0 : lefts[rn.q]) + "px"; th.style.zIndex = "4"; } else th.style.zIndex = "2";
        own.appendChild(th);
      });
      rb.parentNode.insertBefore(own, rb);
    }
    if (!rb.classList.contains("ahx-bandoff")) rb.classList.add("ahx-bandoff");
  }
  var DRAG = null;
  function tools(t, natH, names, st, lock) {
    natH.forEach(function (th, q) {
      if (rzOn() && !th.querySelector(".ahx-rz")) grip(t, th, q, names[q]);
      if (lock && q === 0) return;
      var bar = th.querySelector(".ahx-tools"), nm0 = names[q];
      if (th.getAttribute("data-ahx-nm0") !== nm0) th.setAttribute("data-ahx-nm0", nm0);
      if (!bar) {
        bar = document.createElement("div"); bar.className = "ahx-tools";
        ["click", "mousedown", "dblclick"].forEach(function (ev) { bar.addEventListener(ev, function (e) { e.stopPropagation(); }); });
        th.appendChild(bar);
        th.addEventListener("dragover", function (e) {
          if (!DRAG) return; e.preventDefault();
          var rt = th.getBoundingClientRect(), right = e.clientX > rt.left + rt.width / 2;
          th.classList.toggle("ahx-dropl", !right); th.classList.toggle("ahx-dropr", right);
        });
        th.addEventListener("dragleave", function () { th.classList.remove("ahx-dropl", "ahx-dropr"); });
        th.addEventListener("drop", function (e) {
          if (!DRAG) return; e.preventDefault();
          var right = th.classList.contains("ahx-dropr"), d = DRAG; DRAG = null;
          th.classList.remove("ahx-dropl", "ahx-dropr");
          moveCol(th.closest("table"), d, th.getAttribute("data-ahx-nm0"), right);
        });
      }
      var sig = nm0 + "|" + (st.pin[nm0] ? 1 : 0);
      if (bar.__sig === sig) return;
      bar.__sig = sig; bar.innerHTML = "";
      function btn(html, title, cls, fn) {
        var b = document.createElement("button"); b.type = "button"; b.innerHTML = html; b.title = title; if (cls) b.className = cls;
        b.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); fn(b); });
        bar.appendChild(b); return b;
      }
      btn(PIN, st.pin[nm0] ? "Unfreeze" : "Freeze (keep on screen while scrolling)", st.pin[nm0] ? "on" : "", function () {
        edit(t, function (s) { if (s.pin[nm0]) delete s.pin[nm0]; else s.pin[nm0] = 1; });
      });
      var g = btn(GRIP, "Drag onto another column to move it", "grip", function () {});
      g.draggable = true;
      g.addEventListener("dragstart", function (e) {
        DRAG = nm0;
        try { e.dataTransfer.setData("text/plain", nm0); e.dataTransfer.effectAllowed = "move"; } catch (er) { /* old browsers */ }
      });
      g.addEventListener("dragend", function () { DRAG = null; });
      btn("+", "Bring back a removed column, or reset this table's layout", "add", function (b) { addMenu(t, b); });
      btn("×", "Remove this column (+ brings it back)", "rm", function () { edit(t, function (s) { s.hide[nm0] = 1; delete s.pin[nm0]; }); });
      btn(PEN, "Rename (for you)", "", function () { renameCol(t, th, nm0); });
    });
  }
  // COLUMN WIDTH (07-Dec-2026, user: "drag and resize column width" on ASN ON HOLD): drag the right edge of a heading to
  // set that column's width; it is kept for you (with order / freeze / names), double-click the edge = the report's own
  // width again, + > Reset clears all. A column made narrower than its text wraps the text, so the width holds.
  var RZ_RIDS = RIDS, RZ = null, RZ_T = 0;   // 07-Dec: all 7 T&A GAP reports (was ASN ON HOLD only)
  function rzOn() {
    for (var i = 0; i < RZ_RIDS.length; i++) if (location.pathname.indexOf("/reports/dynamic/" + RZ_RIDS[i]) === 0) return true;
    return false;
  }
  function setW(t, q, w) {   // every cell of the column (heading, filter row, body) by its natural index
    var px = w ? w + "px" : "", cs = t.querySelectorAll("thead tr.ahx-h > [data-ahx-i='" + q + "'], thead tr.ahx-fr > [data-ahx-i='" + q + "'], tbody > tr > [data-ahx-i='" + q + "']");
    for (var i = 0; i < cs.length; i++) {
      var c = cs[i];
      if (c.style.width !== px) { c.style.width = px; c.style.minWidth = px; c.style.maxWidth = px; }
      if (c.classList.contains("ahx-rs") !== !!w) c.classList.toggle("ahx-rs", !!w);
    }
  }
  function widths(t, natH, names, st) {
    var rows = t.tBodies.length ? t.tBodies[0].rows.length : 0, sig = JSON.stringify(st.w) + "|" + rows + "|" + names.length;
    if (t.__ahxWsig === sig || RZ) return;
    var any = false;
    for (var q = 0; q < names.length; q++) { var w = st.w[names[q]] || 0; if (w || t.__ahxWany) setW(t, q, w); if (w) any = true; }
    t.__ahxWany = any; t.__ahxWsig = sig;
  }
  function grip(t, th, q, nm0) {
    var h = document.createElement("div"); h.className = "ahx-rz"; h.title = "Drag to change the width (double-click: report's own width)";
    ["click", "dblclick"].forEach(function (ev) { h.addEventListener(ev, function (e) { e.preventDefault(); e.stopPropagation(); }); });
    h.addEventListener("dblclick", function () { t.__ahxWsig = null; setW(t, q, 0); edit(t, function (s) { delete s.w[nm0]; }); });
    h.addEventListener("mousedown", function (e) {
      if (e.button !== 0) return;
      e.preventDefault(); e.stopPropagation();
      RZ = { t: t, q: q, nm: nm0, x: e.clientX, w0: th.offsetWidth, w: th.offsetWidth };
      document.documentElement.classList.add("ahx-rzing");
    });
    th.appendChild(h);
  }
  document.addEventListener("mousemove", function (e) {
    if (!RZ) return;
    e.preventDefault();
    var w = Math.max(30, Math.round(RZ.w0 + e.clientX - RZ.x));
    if (w !== RZ.w) { RZ.w = w; setW(RZ.t, RZ.q, w); }
  }, true);
  document.addEventListener("mouseup", function () {
    if (!RZ) return;
    var r = RZ; RZ = null; RZ_T = Date.now();
    document.documentElement.classList.remove("ahx-rzing");
    r.t.__ahxWsig = null;
    if (r.w !== r.w0) edit(r.t, function (s) { s.w[r.nm] = r.w; }); else paint();
  }, true);
  // the click that ends a resize must not sort the column
  document.addEventListener("click", function (e) { if (Date.now() - RZ_T < 300) { e.preventDefault(); e.stopPropagation(); RZ_T = 0; } }, true);
  // 3 WORDS BY DEFAULT (07-Dec-2026, user: "in default mode 3 words only visible in every row"): a body cell with more than
  // three words shows its first three and "…" (the whole text on hover); a column given a width (drag its edge) shows its whole text wrapped. Look only: the cell's own text stays in the page.
  function words(t, natH, names, st) {
    var full = st.tx === "full", body = t.tBodies.length ? t.tBodies[0].rows : [], n = natH.length;
    var wide = {};
    for (var q = 0; q < n; q++) if (st.w[names[q]]) wide[q] = 1;
    if (!t.style.getPropertyValue("--ahx-fs")) {   // the body's own text size, for the 3 words drawn over a cell
      for (var r0 = 0; r0 < body.length && r0 < 30; r0++) {
        var c0 = body[r0].cells[body[r0].cells.length - 1];
        if (c0 && !c0.classList.contains("ahx-3w")) { t.style.setProperty("--ahx-fs", getComputedStyle(c0).fontSize); break; }
      }
    }
    for (var r = 0; r < body.length; r++) {
      var row = body[r];
      if (row.cells.length !== n) continue;
      for (var j = 0; j < n; j++) {
        var c = row.cells[j], qi = +c.getAttribute("data-ahx-i"), short = null;
        if (!full && !wide[qi] && !c.firstElementChild) {
          var tx = c.textContent.replace(/\s+/g, " ").trim(), wd = tx.split(" ");
          if (wd.length > 3) short = wd.slice(0, 3).join(" ").replace(/[,;]$/, "") + " …";
          if (short && c.title !== tx) c.title = tx;
        }
        if (short === null) {
          if (c.classList.contains("ahx-3w")) { c.classList.remove("ahx-3w"); c.removeAttribute("data-ahx-3w"); c.removeAttribute("title"); }
        } else {
          if (c.getAttribute("data-ahx-3w") !== short) c.setAttribute("data-ahx-3w", short);
          if (!c.classList.contains("ahx-3w")) c.classList.add("ahx-3w");
        }
      }
    }
  }

  // TOOLBAR LIKE THE GRC GRID (07-Dec-2026, user picture of the GRC PEND PO WISE bar: "i want to need this please add on all
  // 8 reports"). One bar over each table: Presets, Tree / Detail, Jump to, Filters (n), Clear all filters, Icons On / Off,
  // Fit, Width, Shrink, Rows, Reset width, Rename, Columns, Unfreeze rows, Full screen, Download, hide the bar. The
  // report's "Rows by" bar under it reads "Drill path". Everything works on the report's own rows and its own buttons
  // (levels, find, columns, download): look and layout only, the data is the report's.
  var TB_SVG = {
    fit: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 12h16M8 8l-4 4 4 4M16 8l4 4-4 4"/></svg>',
    wid: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 12h18M7 8l-4 4 4 4M17 8l4 4-4 4M12 4v16"/></svg>',
    shr: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 12h6M14 12h6M7 8l4 4-4 4M17 8l-4 4 4 4"/></svg>',
    rows: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3v18M8 7l4-4 4 4M8 17l4 4 4-4"/></svg>',
    rw: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 12h18M7 8l-4 4 4 4M17 8l4 4-4 4"/></svg>',
    pen: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 20l1.5-5L16 4.5 19.5 8 9 18.5z"/><path d="M14 6.5l3.5 3.5"/></svg>',
    cols: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="1.5"/><path d="M9 4v16M15 4v16"/></svg>',
    fs: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>',
    dl: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>',
    filt: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 5h18l-7 8.5V19l-4 2v-7.5z"/></svg>'
  };
  function presetsKey(t) { return lsKey(t).replace("ahx.layout.", "ahx.presets."); }
  function presetsGet(t) { try { var v = JSON.parse(localStorage.getItem(presetsKey(t)) || "null"); if (v && typeof v === "object") return v; } catch (e) { /* bad value */ } return {}; }
  function presetsPut(t, v) { try { localStorage.setItem(presetsKey(t), JSON.stringify(v)); } catch (e) { /* private window */ } }
  function bars(wrap) {   // the report's own bars over the table: levels ("Rows by") and find ("Find a row" + Columns)
    var o = { lv: null, fd: null };
    for (var i = 0; i < wrap.children.length; i++) {
      var c = wrap.children[i];
      if (c.classList.contains("ahx-tb") || c.querySelector("table")) continue;
      var s0 = c.firstElementChild;
      if (!o.lv && s0 && s0.tagName === "SPAN" && /^(Rows by|Drill path)$/i.test(s0.textContent.trim())) o.lv = c;
      else if (!o.fd && c.querySelector("input[placeholder^='Find']")) o.fd = c;
    }
    return o;
  }
  function ownBtn(root, re) {
    if (!root) return null;
    var bs = root.querySelectorAll("button");
    for (var i = 0; i < bs.length; i++) {
      var b = bs[i]; if (b.closest(".ahx-tb") || b.closest("table")) continue;
      if (re.test((b.textContent.trim() + " " + (b.title || "") + " " + (b.getAttribute("aria-label") || "")).trim())) return b;
    }
    return null;
  }
  function setReactValue(inp, v) {   // the report's own input (React): set its value the way typing does
    var d = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value");
    d.set.call(inp, v); inp.dispatchEvent(new Event("input", { bubbles: true }));
  }
  function stEdit(t, fn) { var st = lsGet(t); fn(st); lsPut(t, st); t.__ahxWsig = null; paint(); }
  function toolbar(t) {
    var box = t.closest(".overflow-auto"), wrap = box && box.parentElement, card = t.closest("section.card");
    if (!wrap || !card) return;
    var own = bars(wrap);
    if (own.lv) {   // the report's levels bar reads "Drill path", like the GRC grid
      var l0 = own.lv.firstElementChild;
      if (!own.lv.classList.contains("ahx-dp")) own.lv.classList.add("ahx-dp");
      if (l0 && !l0.classList.contains("ahx-dpl")) l0.classList.add("ahx-dpl");
    }
    if (own.fd && !own.fd.classList.contains("ahx-fdh")) own.fd.classList.add("ahx-fdh");   // its find + Columns: in the bar
    var tb = wrap.querySelector(":scope > .ahx-tb");
    if (!tb) {
      tb = document.createElement("div"); tb.className = "ahx-tb";
      ["mousedown", "click", "keydown"].forEach(function (ev) { tb.addEventListener(ev, function (e) { e.stopPropagation(); }); });
      wrap.insertBefore(tb, wrap.firstChild);
    } else if (wrap.firstChild !== tb) wrap.insertBefore(tb, wrap.firstChild);
    var st = lsGet(t), fr = t.querySelector("thead tr.ahx-fr");
    var nf = fr ? fr.querySelectorAll("th.on").length : 0, nw = Object.keys(st.w).length;
    var nlv = own.lv ? own.lv.querySelectorAll(".chip").length : 0;
    var fs = card.classList.contains("ahx-fs");
    var onQ = fr ? [].map.call(fr.querySelectorAll("th.on"), function (c) { return c.getAttribute("data-ahx-i"); }) : [];
    var sig = [st.tx, st.rh, st.ic, st.ufz, st.fhide, st.tbh, nf, nw, nlv, fs, Object.keys(presetsGet(t)).length, onQ.join(","), JSON.stringify(t.__ahxF || {}), JSON.stringify(st.nm)].join("|");
    if (tb.__sig === sig) return;
    var keep = tb.querySelector("input.ahx-jump"), keepV = keep ? keep.value : "", keepF = keep && document.activeElement === keep;
    tb.__sig = sig; tb.innerHTML = "";
    tb.classList.toggle("min", !!st.tbh);
    function b(html, title, fn, cls) {
      var x = document.createElement("button"); x.type = "button"; x.innerHTML = html; x.title = title; if (cls) x.className = cls;
      x.addEventListener("click", function (e) { e.preventDefault(); fn(x); }); tb.appendChild(x); return x;
    }
    function seg(items, cur) {
      var s0 = document.createElement("span"); s0.className = "seg"; tb.appendChild(s0);
      items.forEach(function (o) {
        var x = document.createElement("button"); x.type = "button"; x.textContent = o[1]; x.title = o[2]; if (o[0] === cur) x.className = "on";
        x.addEventListener("click", function (e) { e.preventDefault(); o[3](x); }); s0.appendChild(x);
      });
    }
    if (st.tbh) { b("▾ Toolbar", "Show the toolbar", function () { stEdit(t, function (s) { s.tbh = 0; }); }, "show"); return; }
    b("★ Presets ▾", "Presets - save this table's layout (order, freeze, widths, rows, text) by a name, open or delete one (yours)", function (x) { presetMenu(t, x); }, "pr");
    seg([["tree", "Tree", "Rows in levels - add a level to the drill path (the report's own levels)", function () { var a = ownBtn(own.lv, /Add level/i); if (a) a.click(); }],
         ["detail", "Detail", "The report's own rows (every line) - levels back to the report's", function () { var r = ownBtn(own.lv, /^Reset$/i); if (r) r.click(); }]],
        nlv > 1 ? "tree" : "detail");
    var jp = document.createElement("input"); jp.className = "ahx-jump"; jp.placeholder = "Jump to…"; jp.type = "search";
    jp.title = "Type a column name to go to it, or any text to find the rows (Enter)";
    var lid = "ahx-jl-" + (t.__ahxId = t.__ahxId || Math.random().toString(36).slice(2));
    jp.setAttribute("list", lid);
    var dl = document.createElement("datalist"); dl.id = lid;
    var hr = t.querySelector("thead tr.ahx-h");
    if (hr) [].forEach.call(hr.cells, function (c) { if (c.style.display === "none") return; var o = document.createElement("option"); o.value = thName(c); dl.appendChild(o); });
    jp.value = keepV;
    function go() { if (!jumpTo(t, jp.value)) findRows(own, jp.value); }
    jp.addEventListener("keydown", function (e) { if (e.key === "Enter") go(); if (e.key === "Escape") { jp.value = ""; findRows(own, ""); } });
    jp.addEventListener("search", function () { if (!jp.value) findRows(own, ""); });
    tb.appendChild(jp); tb.appendChild(dl);
    if (keepF) jp.focus();
    var fb = b(TB_SVG.filt + "<span>Filters</span>" + (nf ? '<i class="cnt">' + nf + "</i>" : "") + '<span class="car">▾</span>',
      st.fhide ? "Show the filter row (▼ under the headings)" : "Hide the filter row · ▾ = the filters on now", function (x) { filtersMenu(t, x, st, nf); }, "fbtn" + (st.fhide ? "" : " on"));
    b("✕ Clear all filters", "Clear the filter on every column", function () { clearAll(t); }, nf ? "" : "off");
    var sp = document.createElement("span"); sp.className = "sp"; tb.appendChild(sp);
    var lab = document.createElement("span"); lab.className = "lab"; lab.textContent = "Icons"; tb.appendChild(lab);
    seg([["on", "On", "Heading tools on (freeze, move, +, ×, rename, resize edge)", function () { stEdit(t, function (s) { s.ic = 0; }); }],
         ["off", "Off", "Heading tools off (a clean heading)", function () { stEdit(t, function (s) { s.ic = 1; }); }]], st.ic ? "off" : "on");
    b(TB_SVG.fit, "Fit - every column to its content (whole text, no width set)", function () { stEdit(t, function (s) { s.w = {}; s.tx = "full"; }); }, "ic");
    b(TB_SVG.wid, "Width - one width for many columns at once (number columns, text columns or all)", function (x) { widthMenu(t, x); }, "ic");
    b(TB_SVG.shr, "Shrink - every column to its data, ignoring the heading width (headings wrap)", function () { shrinkAll(t); }, "ic");
    b(TB_SVG.rows, "Rows - row height", function (x) { rowsMenu(t, x, st); }, "ic" + (st.rh ? " on" : ""));
    b(TB_SVG.rw, nw ? "Reset width - every column back to the report's own width (" + nw + " set)" : "Reset width - every column back to the report's own width", function () { stEdit(t, function (s) { s.w = {}; s.tx = ""; }); }, "ic" + (nw ? "" : " off"));
    b(TB_SVG.pen, "Rename a column (for you)", function (x) { renameMenu(t, x); }, "ic");
    b(TB_SVG.cols + "<span>Columns</span>", "Show / hide columns (the report's own list)", function () { var c = ownBtn(own.fd, /^Columns/i) || ownBtn(card, /^Columns/i); if (c) c.click(); });
    b(st.ufz ? "Freeze rows" : "Unfreeze rows", st.ufz ? "Keep the TOTAL row under the headings while the rows scroll" : "Let the TOTAL row scroll with the rows", function () { stEdit(t, function (s) { s.ufz = s.ufz ? 0 : 1; }); });
    b(TB_SVG.fs, fs ? "Leave full screen (Esc)" : "Full screen (Esc to leave)", function () { fullScreen(card, !fs); }, "ic" + (fs ? " on" : ""));
    b(TB_SVG.dl, "Download all rows (the report's own download)", function () { var c = ownBtn(card.querySelector("header") || card, /download/i); if (c) c.click(); }, "ic");
    b("▴", "Hide the toolbar (more room for the table)", function () { stEdit(t, function (s) { s.tbh = 1; }); }, "ic");
    if (onQ.length) {   // the filters on, one chip each: click = that column's filter box, × = clear it
      var row = document.createElement("div"); row.className = "frow"; tb.appendChild(row);
      var fl = document.createElement("span"); fl.className = "fl"; fl.textContent = "Filters on:"; row.appendChild(fl);
      var hr2 = t.querySelector("thead tr.ahx-h"), F = t.__ahxF || {};
      onQ.forEach(function (q) {
        var th = hr2 && hr2.querySelector("th[data-ahx-i='" + q + "']"); if (!th) return;
        var nm = thName(th), shown = (st.nm && st.nm[nm]) || nm;
        var ch = document.createElement("span"); ch.className = "chip";
        var lb = document.createElement("button"); lb.type = "button"; lb.className = "lb"; lb.title = "Change this filter";
        lb.innerHTML = "<b></b>" + (F[q] ? "<span></span>" : "");
        lb.firstChild.textContent = shown + (F[q] ? ":" : ""); if (F[q]) lb.lastChild.textContent = " " + F[q];
        lb.addEventListener("click", function (e) {
          e.preventDefault();
          var fb = fr.querySelector("th[data-ahx-i='" + q + "'] button");
          if (st.fhide || !fb) { var hb = th.querySelector('button[title^="Filter"]'); if (hb) hb.click(); } else { jumpTo(t, nm); fb.click(); }
        });
        var x = document.createElement("button"); x.type = "button"; x.className = "x"; x.textContent = "×"; x.title = "Clear this filter";
        x.addEventListener("click", function (e) { e.preventDefault(); clearOne(t, q); });
        ch.appendChild(lb); ch.appendChild(x); row.appendChild(ch);
      });
      var ca = document.createElement("button"); ca.type = "button"; ca.className = "clr"; ca.textContent = "Clear all";
      ca.addEventListener("click", function (e) { e.preventDefault(); clearAll(t); }); row.appendChild(ca);
    }
  }
  // HORIZONTAL SCROLL ON THE WINDOW (07-Dec-2026, user: "horizontal scrolling on window"): while a wide table is on screen and
  // its own scroll bar is below the window, a scroll bar fixed at the window's bottom moves the table left / right
  var HS = [], HS_RAF = 0;
  function winScroll(t) {
    var box = t.closest(".overflow-auto"); if (!box) return;
    if (!t.__ahxHs) {
      var hs = document.createElement("div"); hs.className = "ahx-hs"; hs.title = "Scroll the table left / right";
      hs.appendChild(document.createElement("div")); document.body.appendChild(hs);
      t.__ahxHs = hs; HS.push(t);
      hs.addEventListener("scroll", function () { var b0 = t.closest(".overflow-auto"); if (b0 && Math.abs(b0.scrollLeft - hs.scrollLeft) > 1) b0.scrollLeft = hs.scrollLeft; });
    }
    if (box.__ahxHsT !== t) {
      box.__ahxHsT = t;
      box.addEventListener("scroll", function () { var h = t.__ahxHs; if (h && Math.abs(h.scrollLeft - box.scrollLeft) > 1) h.scrollLeft = box.scrollLeft; });
    }
    placeHs(t);
  }
  function placeHs(t) {
    var hs = t.__ahxHs, box = t.closest(".overflow-auto"), card = t.closest("section.card");
    var show = false;
    if (box && t.isConnected && on() && rzOn() && box.offsetParent !== null) {
      var r = box.getBoundingClientRect(), vh = window.innerHeight;
      show = box.scrollWidth > box.clientWidth + 1 && r.top < vh - 60 && r.bottom > vh && !(card && card.classList.contains("ahx-fs"));
      if (show) {
        var lp = Math.max(0, r.left) + "px", wp = Math.min(box.clientWidth, window.innerWidth - Math.max(0, r.left)) + "px", iw = box.scrollWidth + "px";
        if (hs.style.left !== lp) hs.style.left = lp;
        if (hs.style.width !== wp) hs.style.width = wp;
        if (hs.firstChild.style.width !== iw) hs.firstChild.style.width = iw;
        if (Math.abs(hs.scrollLeft - box.scrollLeft) > 1) hs.scrollLeft = box.scrollLeft;
      }
    }
    var d = show ? "block" : "none";
    if (hs.style.display !== d) hs.style.display = d;
  }
  function placeAllHs() {
    HS_RAF = 0;
    for (var i = HS.length - 1; i >= 0; i--) {
      var t = HS[i];
      if (!t.isConnected) { if (t.__ahxHs && t.__ahxHs.parentNode) t.__ahxHs.parentNode.removeChild(t.__ahxHs); HS.splice(i, 1); continue; }
      placeHs(t);
    }
  }
  function hsSoon() { if (!HS_RAF) HS_RAF = requestAnimationFrame(placeAllHs); }
  document.addEventListener("scroll", hsSoon, true);
  window.addEventListener("resize", hsSoon);
  // HEADING ROWS STACK, NOT OVERLAP (22-Dec-2026, Pinku on B&M DASHBOARD: "fix ui of report move top and bottom"): when the table
  // scrolls, every heading row sticks right under the rows above it and the frozen TOTAL row under the whole heading. Three
  // scripts set these tops (the report: headings at its hidden band row's 0 px height; pulse-bmppt.js: by row position, before
  // this script's own band row; this script: filter row / TOTAL from an older layout), so the headings covered the band
  // labels, a gap opened above the filter row and TOTAL hid the first rows. Here each top = the real height of the rows
  // above it, set last and inline-important so it wins. B&M DASHBOARD (html.ahx-fitc) only.
  function stickTops(t) {
    var y = 0, rs = t.tHead ? t.tHead.rows : [];
    for (var r = 0; r < rs.length; r++) {
      for (var c = 0; c < rs[r].cells.length; c++) {
        var cell = rs[r].cells[c];
        if (cell.style.getPropertyValue("top") !== y + "px" || cell.style.getPropertyPriority("top") !== "important") cell.style.setProperty("top", y + "px", "important");
      }
      y += rs[r].offsetHeight;
    }
    var tot = t.tBodies.length ? t.tBodies[0].rows[0] : null;
    if (!tot || !tot.classList.contains("ahx-tot") || !tot.cells.length || getComputedStyle(tot.cells[tot.cells.length - 1]).position !== "sticky") return;
    for (var k = 0; k < tot.cells.length; k++) if (tot.cells[k].style.top !== y + "px") tot.cells[k].style.top = y + "px";
  }

  function look(t, st) {   // the toolbar's settings on the table: rows, icons, filter row, frozen TOTAL row
    var want = { "ahx-rh1": st.rh === 1, "ahx-rh2": st.rh === 2, "ahx-icoff": !!st.ic, "ahx-frh": !!st.fhide };
    for (var k in want) if (t.classList.contains(k) !== want[k]) t.classList.toggle(k, want[k]);
    var tot = t.tBodies.length ? t.tBodies[0].rows[0] : null, top = st.ufz ? "" : t.tHead.offsetHeight + "px";
    if (tot && tot.classList.contains("ahx-tot")) {
      for (var i = 0; i < tot.cells.length; i++) {
        var c = tot.cells[i];
        if (c.style.top !== top) c.style.top = top;
        if (top && c.style.position !== "sticky") c.style.position = "sticky";
        if (!top && c.style.position === "sticky" && !c.classList.contains("ahx-pin") && !(i === 0 && t.__ahxLock)) c.style.position = "";
        var z = top ? (c.classList.contains("ahx-pin") || (t.__ahxLock && c === tot.cells[0]) ? "3" : "2") : (c.classList.contains("ahx-pin") ? "1" : "");
        if (c.style.zIndex !== z) c.style.zIndex = z;
      }
    }
  }
  function jumpTo(t, name) {   // true when the text names a column: the table scrolls to it and it flashes
    var hr = t.querySelector("thead tr.ahx-h"), box = t.closest(".overflow-auto"), k0 = key(name);
    if (!hr || !box || !k0) return false;
    var hit = null;
    [].forEach.call(hr.cells, function (c) { if (!hit && c.style.display !== "none" && key(thName(c)) === k0) hit = c; });
    if (!hit) [].forEach.call(hr.cells, function (c) { if (!hit && c.style.display !== "none" && k0.length >= 3 && key(thName(c)).indexOf(k0) === 0) hit = c; });
    if (!hit) return false;
    var stick = 0;
    [].forEach.call(hr.cells, function (c) { if (c !== hit && getComputedStyle(c).position === "sticky" && getComputedStyle(c).left !== "auto") stick = Math.max(stick, c.offsetLeft + c.offsetWidth); });
    box.scrollLeft = Math.max(0, hit.offsetLeft - stick - 8);
    hit.classList.add("ahx-flash"); setTimeout(function () { hit.classList.remove("ahx-flash"); }, 1600);
    return true;
  }
  function findRows(own, v) {   // the report's own "Find a row"
    var inp = own.fd && own.fd.querySelector("input[placeholder^='Find']");
    if (inp) setReactValue(inp, v);
  }
  function clearOne(t, q, done) {   // one column's own filter box: Clear, then OK
    var hr = t.querySelector("thead tr.ahx-h"), th = hr && hr.querySelector("th[data-ahx-i='" + q + "']"), fb = th && th.querySelector('button[title^="Filter"]');
    if (!fb) return done && done();
    fb.click();
    setTimeout(function () {
      var pop = th.querySelector("div.card.p-2"); if (!pop) return done && done();
      var c = btnBy(pop, "CLEAR"); if (c) c.click();
      setTimeout(function () { var ok = btnBy(pop, "OK"); if (ok && pop.isConnected) ok.click(); else closePop(); setTimeout(function () { if (done) done(); }, 150); }, 80);
    }, 120);
  }
  function clearAll(t) {
    var fr = t.querySelector("thead tr.ahx-fr"); if (!fr) return;
    var qs = [].map.call(fr.querySelectorAll("th.on"), function (x) { return x.getAttribute("data-ahx-i"); });
    (function next() { var q = qs.shift(); if (q != null) clearOne(t, q, next); })();
  }
  function menuAt(x, w) {
    closeMenus();
    var m = document.createElement("div"); m.className = "ahx-menu";
    var r = x.getBoundingClientRect();
    m.style.left = Math.max(8, Math.min(r.left, window.innerWidth - (w || 260))) + "px"; m.style.top = (r.bottom + 4) + "px";
    ["mousedown", "click", "keydown"].forEach(function (ev) { m.addEventListener(ev, function (e) { e.stopPropagation(); }); });
    document.body.appendChild(m);
    return m;
  }
  function mRow(m, text, fn, cls, title) {
    var x = document.createElement("button"); x.type = "button"; x.textContent = text; if (cls) x.className = cls; if (title) x.title = title;
    x.addEventListener("click", function (e) { e.stopPropagation(); closeMenus(); fn(); }); m.appendChild(x); return x;
  }
  function mHead(m, text) { var d = document.createElement("div"); d.className = "hd"; d.textContent = text; m.appendChild(d); }
  function filtersMenu(t, x, st, nf) {
    var m = menuAt(x), fr = t.querySelector("thead tr.ahx-fr"), hr = t.querySelector("thead tr.ahx-h");
    mRow(m, st.fhide ? "Show the filter row (▼)" : "Hide the filter row (▼)", function () { stEdit(t, function (s) { s.fhide = s.fhide ? 0 : 1; }); }, "b");
    m.appendChild(document.createElement("hr"));
    mHead(m, nf ? "Filters on now - click to clear one" : "No filters on");
    if (fr && hr) [].forEach.call(fr.querySelectorAll("th.on"), function (c) {
      var q = c.getAttribute("data-ahx-i"), th = hr.querySelector("th[data-ahx-i='" + q + "']");
      mRow(m, "✕  " + (th ? thName(th) : "column " + q), function () { clearOne(t, q); });
    });
    if (nf > 1) mRow(m, "Clear all filters (" + nf + ")", function () { clearAll(t); }, "b");
  }
  function colInfo(t) {   // visible columns: natural index, name, number column or not
    var hr = t.querySelector("thead tr.ahx-h"), body = t.tBodies.length ? t.tBodies[0].rows : [], out = [];
    if (!hr) return out;
    var names = uniq([].map.call(natOrder(hr), thName));
    natOrder(hr).forEach(function (th, q) {
      if (th.style.display === "none") return;
      var num = true, seen = 0;
      for (var r = 0; r < body.length && seen < 15; r++) {
        var c = body[r].querySelector("[data-ahx-i='" + q + "']"); if (!c || body[r].classList.contains("ahx-tot")) continue;
        var v = (c.getAttribute("title") || c.textContent).trim(); if (!v || v === "—" || v === "-") continue;
        seen++; if (!/^-?[\d,]*\.?\d+%?$/.test(v)) { num = false; break; }
      }
      out.push({ q: q, name: names[q], num: seen > 0 && num, th: th });
    });
    return out;
  }
  function widthMenu(t, x) {
    var m = menuAt(x, 300);
    mHead(m, "One width for many columns");
    var line = document.createElement("div"); line.className = "sv";
    var sel = document.createElement("select");
    [["num", "Number columns"], ["txt", "Text columns"], ["all", "All columns"]].forEach(function (o) { var op = document.createElement("option"); op.value = o[0]; op.textContent = o[1]; sel.appendChild(op); });
    var inp = document.createElement("input"); inp.type = "number"; inp.min = "30"; inp.max = "600"; inp.value = "80"; inp.style.width = "64px";
    var px = document.createElement("span"); px.textContent = "px";
    var ok = document.createElement("button"); ok.type = "button"; ok.className = "b"; ok.textContent = "Set";
    function set() {
      var w = Math.max(30, Math.min(600, parseInt(inp.value, 10) || 0)), k = sel.value, cs = colInfo(t);
      stEdit(t, function (s) { cs.forEach(function (c) { if (k === "all" || (k === "num") === c.num) s.w[c.name] = w; }); });
      closeMenus();
    }
    ok.addEventListener("click", function (e) { e.stopPropagation(); set(); });
    inp.addEventListener("keydown", function (e) { if (e.key === "Enter") set(); if (e.key === "Escape") closeMenus(); });
    line.appendChild(sel); line.appendChild(inp); line.appendChild(px); line.appendChild(ok); m.appendChild(line);
    m.appendChild(document.createElement("hr"));
    mRow(m, "Reset width (the report's own widths)", function () { stEdit(t, function (s) { s.w = {}; }); });
  }
  function shrinkAll(t) {   // each column as wide as its data shows now (3 words), the heading wraps
    var cs = colInfo(t), body = t.tBodies.length ? t.tBodies[0].rows : [], cv = document.createElement("canvas").getContext("2d");
    var c0 = body.length ? body[Math.min(1, body.length - 1)].cells[0] : null, cst = c0 ? getComputedStyle(c0) : null;
    var font = cst ? cst.fontWeight + " " + cst.fontSize + " " + cst.fontFamily : "12px Calibri", pad = cst ? (parseFloat(cst.paddingLeft) || 0) + (parseFloat(cst.paddingRight) || 0) + 4 : 12;
    var ws = {};
    cs.forEach(function (c) {
      var mx = 0;
      for (var r = 0; r < body.length && r < 400; r++) {
        var cell = body[r].querySelector("[data-ahx-i='" + c.q + "']"); if (!cell) continue;
        cv.font = body[r].classList.contains("ahx-tot") ? "700 " + font.replace(/^\S+\s/, "") : font;
        var txt = cell.textContent.replace(/\s+/g, " ").trim(), wd = txt.split(" ");
        if (!cell.firstElementChild && wd.length > 3) txt = wd.slice(0, 3).join(" ").replace(/[,;]$/, "") + " …";
        mx = Math.max(mx, cv.measureText(txt).width + (cell.firstElementChild ? 30 : 0));
      }
      ws[c.name] = Math.max(34, Math.ceil(mx + pad));
    });
    stEdit(t, function (s) { s.tx = ""; for (var k in ws) s.w[k] = ws[k]; });
  }
  function rowsMenu(t, x, st) {
    var m = menuAt(x, 220);
    mHead(m, "Row height");
    [[0, "Normal"], [1, "Taller"], [2, "Tallest"]].forEach(function (o) {
      mRow(m, (st.rh === o[0] || (!st.rh && !o[0]) ? "● " : "○ ") + o[1], function () { stEdit(t, function (s) { s.rh = o[0]; }); });
    });
  }
  function renameMenu(t, x) {
    var m = menuAt(x, 260), st = lsGet(t);
    mHead(m, "Rename a column (for you)");
    colInfo(t).forEach(function (c) {
      if (t.__ahxLock && c.q === 0) return;
      mRow(m, (st.nm[c.name] ? st.nm[c.name] + "  (" + c.name + ")" : c.name), function () {
        jumpTo(t, c.name);
        setTimeout(function () { renameCol(t, c.th, c.name); }, 120);
      });
    });
  }
  function fullScreen(card, on) {
    card.classList.toggle("ahx-fs", on);
    document.documentElement.classList.toggle("ahx-fson", on);
    var tb = card.querySelector(".ahx-tb"); if (tb) tb.__sig = null;
    paint();
  }
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    var c = document.querySelector("section.card.ahx-fs"); if (c && !document.querySelector("thead th div.card.p-2")) fullScreen(c, false);
  });
  function presetMenu(t, x) {
    var all = presetsGet(t), names = Object.keys(all), m = menuAt(x);
    mHead(m, names.length ? "Saved layouts (yours)" : "No saved layouts yet");
    names.forEach(function (nm) {
      var line = document.createElement("div"); line.className = "pl";
      var a = document.createElement("button"); a.type = "button"; a.textContent = "★ " + nm; a.title = "Open this layout";
      a.addEventListener("click", function (e) { e.stopPropagation(); closeMenus(); lsPut(t, all[nm]); t.__ahxWsig = null; paint(); });
      var d = document.createElement("button"); d.type = "button"; d.className = "del"; d.textContent = "×"; d.title = "Delete this saved layout";
      d.addEventListener("click", function (e) { e.stopPropagation(); delete all[nm]; presetsPut(t, all); closeMenus(); paint(); });
      line.appendChild(a); line.appendChild(d); m.appendChild(line);
    });
    m.appendChild(document.createElement("hr"));
    var sv = document.createElement("div"); sv.className = "sv";
    var inp = document.createElement("input"); inp.placeholder = "Name this layout…";
    var ok = document.createElement("button"); ok.type = "button"; ok.className = "b"; ok.textContent = "Save preset";
    function save() {
      var v = inp.value.trim(); if (!v) { inp.focus(); return; }
      all[v] = lsGet(t); if (!all[v].order.length) all[v].order = shownOrder(t);
      presetsPut(t, all); closeMenus(); paint();
    }
    ok.addEventListener("click", function (e) { e.stopPropagation(); save(); });
    inp.addEventListener("keydown", function (e) { if (e.key === "Enter") save(); if (e.key === "Escape") closeMenus(); });
    sv.appendChild(inp); sv.appendChild(ok); m.appendChild(sv);
    m.appendChild(document.createElement("hr"));
    mRow(m, "Reset this table (the report's own layout)", function () { try { localStorage.removeItem(lsKey(t)); } catch (e) { /* ignore */ } t.__ahxWsig = null; paint(); });
    inp.focus();
  }

  function shownOrder(t) {   // the column names as they stand now, left to right (removed ones at their place)
    var hr = t.querySelector("thead tr.ahx-h");
    if (!hr) return [];
    return [].map.call(hr.cells, function (c) { return c.getAttribute("data-ahx-nm0") || uniq([thName(c)])[0]; });
  }
  function edit(t, fn) {
    var st = lsGet(t);
    if (!st.order.length) st.order = shownOrder(t);   // the saved order is by heading name
    fn(st); lsPut(t, st); paint();
  }
  function moveCol(t, from, to, after) {
    if (!t || !from || !to || from === to) return;
    edit(t, function (st) {
      var order = shownOrder(t);
      st.order.forEach(function (x) { if (order.indexOf(x) < 0) order.push(x); });
      var a = order.indexOf(from); if (a < 0) return;
      order.splice(a, 1);
      var at = order.indexOf(to); if (at < 0) return;
      order.splice(after ? at + 1 : at, 0, from);
      st.order = order;
      if (st.pin[to]) st.pin[from] = 1; else delete st.pin[from];   // dropped among the frozen columns -> frozen too
    });
  }
  function closeMenus() { var m = document.querySelectorAll(".ahx-menu"); for (var i = 0; i < m.length; i++) m[i].parentNode.removeChild(m[i]); }
  document.addEventListener("mousedown", function (e) { if (!(e.target.closest && e.target.closest(".ahx-menu"))) closeMenus(); }, true);
  function addMenu(t, b) {
    closeMenus();
    var st = lsGet(t), hid = Object.keys(st.hide), m = document.createElement("div"); m.className = "ahx-menu";
    var r = b.getBoundingClientRect();
    m.style.left = Math.max(8, Math.min(r.left, window.innerWidth - 260)) + "px"; m.style.top = (r.bottom + 4) + "px";
    function row(text, fn, cls) {
      var x = document.createElement("button"); x.type = "button"; x.textContent = text; if (cls) x.className = cls;
      x.addEventListener("click", function (e) { e.stopPropagation(); closeMenus(); fn(); }); m.appendChild(x);
    }
    var hd = document.createElement("div"); hd.className = "hd"; hd.textContent = hid.length ? "Bring back a removed column" : "No removed columns"; m.appendChild(hd);
    hid.forEach(function (nm) { row("+ " + nm, function () { edit(t, function (s) { delete s.hide[nm]; }); }); });
    if (hid.length > 1) row("Bring back all (" + hid.length + ")", function () { edit(t, function (s) { s.hide = {}; }); }, "b");
    m.appendChild(document.createElement("hr"));
    row("Reset this table (order, freeze, removed, names, widths)", function () {
      try { localStorage.removeItem(lsKey(t)); } catch (e) { /* ignore */ }
      paint();
    }, "b");
    document.body.appendChild(m);
  }
  function renameCol(t, th, nm0) {
    if (th.querySelector("input.ahx-rn")) return;
    var st = lsGet(t), inp = document.createElement("input");
    inp.className = "ahx-rn"; inp.value = st.nm[nm0] || nm0; inp.placeholder = nm0; inp.maxLength = 60;
    inp.title = "Enter = save · Esc = cancel · empty = the report's own name (" + nm0 + ")";
    ["click", "mousedown", "dblclick"].forEach(function (ev) { inp.addEventListener(ev, function (e) { e.stopPropagation(); }); });
    var done = false;
    function close() { done = true; if (inp.parentNode) inp.parentNode.removeChild(inp); }
    function save() {
      if (done) return;
      var v = inp.value.trim(); close();
      edit(t, function (s) { if (v && v !== nm0) s.nm[nm0] = v; else delete s.nm[nm0]; });
    }
    inp.addEventListener("keydown", function (e) {
      e.stopPropagation();
      if (e.key === "Enter") { e.preventDefault(); save(); } else if (e.key === "Escape") { e.preventDefault(); close(); }
    });
    inp.addEventListener("blur", save);
    th.appendChild(inp); inp.focus(); inp.select();
  }

  // EXCEL FILTER BOX (07-Dec-2026, user: "same like Excel filter sorting"): the heading's own filter box (search, Select
  // all, value list, Clear / OK) gets Excel's top menu, as the GRC PEND PO WISE grid: Sort A to Z / Z to A (Smallest to
  // Largest / Largest to Smallest for number columns), Clear Filter From "<column>", and a Cancel button. The menu only
  // presses the report's own sort heading and Clear / OK buttons - same data, same filters, nothing new is fetched.
  function btnBy(root, txt) {
    var bs = root.querySelectorAll("button");
    for (var i = 0; i < bs.length; i++) if (bs[i].textContent.trim().toUpperCase() === txt) return bs[i];
    return null;
  }
  function closePop() {
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    document.body.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
  }
  function sortTo(th, dir) {   // dir "ascending" / "descending": the heading toggles, so press it until it matches
    var n = 0;
    (function step() {
      if (th.getAttribute("aria-sort") === dir || n++ > 2 || !th.isConnected) return;
      var b = th.querySelector(".th-btn"); if (!b) return;
      b.click(); setTimeout(step, 250);
    })();
  }
  function xlMenu(pop) {
    if (pop.querySelector(".ahx-xm")) return;
    var th = pop.closest("th"); if (!th || !pop.querySelector("input")) return;
    var title = pop.firstElementChild, col = title ? title.textContent.trim() : "";
    // number column = a range box (At least / At most), or every listed value is a number
    var vals = pop.querySelectorAll(".overflow-y-auto label span"), num = vals.length > 0;
    for (var i = 0; i < vals.length && num; i++) num = /^-?[\d,]*\.?\d+%?$/.test(vals[i].textContent.trim());
    if (!vals.length && /at least/i.test(pop.textContent)) num = true;
    var cur = th.getAttribute("aria-sort") || "";
    var menu = document.createElement("div"); menu.className = "ahx-xm";
    function item(icon, text, on, fn) {
      var b = document.createElement("button"); b.type = "button"; if (on) b.className = "on";
      var s1 = document.createElement("span"); s1.className = "i"; s1.textContent = icon;
      var s2 = document.createElement("span"); s2.textContent = text;
      b.appendChild(s1); b.appendChild(s2);
      b.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); fn(); });
      menu.appendChild(b);
    }
    item("A↓Z", num ? "Sort Smallest to Largest" : "Sort A to Z", cur === "ascending", function () { closePop(); setTimeout(function () { sortTo(th, "ascending"); }, 60); });
    item("Z↓A", num ? "Sort Largest to Smallest" : "Sort Z to A", cur === "descending", function () { closePop(); setTimeout(function () { sortTo(th, "descending"); }, 60); });
    menu.appendChild(document.createElement("hr"));
    item("✕", "Clear Filter From “" + col + "”", false, function () {
      var c = btnBy(pop, "CLEAR"); if (c) c.click();
      setTimeout(function () { var ok = btnBy(pop, "OK"); if (ok && pop.isConnected) ok.click(); else closePop(); }, 60);
    });
    if (title && title.nextSibling) pop.insertBefore(menu, title.nextSibling); else pop.appendChild(menu);
    var ok = btnBy(pop, "OK");
    if (ok && !btnBy(pop, "CANCEL")) {
      var cn = document.createElement("button"); cn.type = "button"; cn.className = ok.className.replace(/btn-primary/g, "") + " ahx-cancel"; cn.textContent = "Cancel";
      cn.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); closePop(); });
      ok.parentNode.insertBefore(cn, ok.nextSibling);
    }
    if (ok && !ok.__ahxRec) { ok.__ahxRec = 1; ok.addEventListener("click", function () { recordF(th, pop); }, true); }
  }
  // FILTERS ON (07-Dec-2026, user: "i want to show filters"): what was picked in a column's filter box, for the strip under
  // the toolbar - ticked values when not all are ticked, or the At least / At most range
  function recordF(th, pop) {
    var t = th.closest("table"), q = th.getAttribute("data-ahx-i"); if (!t || q == null) return;
    var labs = pop.querySelectorAll(".overflow-y-auto label"), vals = [], all = 0;
    for (var i = 0; i < labs.length; i++) {
      var tx = labs[i].textContent.trim(), cb = labs[i].querySelector("input[type=checkbox]");
      if (!cb || /^\(select all\)$/i.test(tx)) continue;
      all++; if (cb.checked) vals.push(tx);
    }
    var rng = [];
    [].forEach.call(pop.querySelectorAll("input"), function (x) {
      if (x.type === "checkbox" || x.type === "search" || !x.value) return;
      var ph = (x.placeholder || x.getAttribute("aria-label") || "").toLowerCase();
      rng.push((/most|max|to/.test(ph) ? "≤ " : /least|min|from/.test(ph) ? "≥ " : "") + x.value);
    });
    t.__ahxF = t.__ahxF || {};
    if (rng.length && !(all && vals.length < all)) t.__ahxF[q] = rng.join(" , ");
    else if (all && vals.length < all) t.__ahxF[q] = vals.length > 3 ? vals.slice(0, 3).join(", ") + " +" + (vals.length - 3) + " more" : vals.join(", ");
    else delete t.__ahxF[q];
  }
  // card height fits its table: the card's saved grid span (e.g. 14 rows = 940 px) is taller than the table's scroll box
  // (capped at 100dvh - 140px), which left a big empty area under the table. Same sum as fit() in pulse-tnagaprpt.js;
  // the grid is 56 px rows + 12 px gap = 68 px a row. Look only - the saved report layout is not changed.
  function fit(t) {
    var card = t.closest("section.card"), box = t.closest(".overflow-auto");
    if (!card || !box || !card.contains(box)) return;
    var mh = parseFloat(getComputedStyle(box).maxHeight);
    var want = t.offsetHeight + (box.offsetHeight - box.clientHeight);   // table + horizontal scrollbar
    if (mh > 0) want = Math.min(want, mh);
    var top = box.getBoundingClientRect().top - card.getBoundingClientRect().top;
    if (top < 0) return;
    var padB = parseFloat(getComputedStyle(card).paddingBottom) || 0;
    var n = Math.max(4, Math.ceil((top + want + padB + 12) / 68));
    var gr = card.style.gridRow || "", m = /^\s*(\d+)\s*\//.exec(gr);
    var v = (m ? m[1] + " / " : "") + "span " + n;
    if (card.dataset.ahxRow === v && gr.replace(/\s+/g, "") === v.replace(/\s+/g, "")) return;
    card.dataset.ahxRow = v;
    card.style.gridRow = v;
  }
  window.addEventListener("resize", function () { later(); });
  // throttle, not debounce (a restarting debounce on a MutationObserver can starve while React draws - 02-Dec lesson)
  var due = false;
  function later() { if (due) return; due = true; setTimeout(function () { due = false; paint(); }, 120); }
  new MutationObserver(later).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", later);
  later();
})();
