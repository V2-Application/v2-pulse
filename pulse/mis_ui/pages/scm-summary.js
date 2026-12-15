// CENTRAL SCM SUMMARY RPT (24-Nov-2026, piyush / SCM > RDC-OPS > REPORTS > CENTRAL REPORTS): laid out as the SCM Excel
// CENTRAL SCM-SUMMRY-RPT.xlsb - two sheets REGULAR and GRT, title row, the 4 heading rows with their merges and colours
// (dark blue band #B7DEE8, light blue #DAEEF3, yellow #FFFF00 headings + yellow divider columns), section rows peach #FDE9D9
// with blue text, bold Cambria, thin black grid, S.NO + PROCESS frozen on the left, Excel's hidden rows / columns hidden.
// Data: master scm-central-summary (Snowflake PULSE.V_MST_SCM_CENTRAL_SUMMARY = GOLD.SCM_CENTRAL_SUMMARY_DAILY, last 31 days,
// built daily 09:45 IST by GOLD.TASK_SCM_CENTRAL_SUMMARY). One row per Excel row x RDC x report date; the page picks the date and
// the RDC (DH24 + DW01 = sum; productivity % = average). TD = report date, MTD = 1st..report date, closing = at build time. VAL in Rs lakh.
// "Download Excel" writes both sheets in the same layout for the chosen date + RDC.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, CODE = "scm-central-summary", API = "/api/v1/masters/" + CODE, SIZE = 500, PAR = 4;
  var DARK = "#B7DEE8", LIGHT = "#DAEEF3", YEL = "#FFFF00", PEACH = "#FDE9D9", BLUE = "#0070C0", LS = "mis.scm-summary.";
  // columns: [field, kind, excel width]; kind: s = S.NO, p = PROCESS, n0 whole, n1 one decimal, pc percent, t text, "|" = yellow divider
  var SHEETS = {
    REGULAR: {
      title: "INWORD LOT/PROCESS WISE STOCK AND PROCESS SUMMARY RPT-",
      cols: [["SNO", "s", 5.1], ["PROCESS", "p", 31.1], "|",
        ["CL_LOT", "n0", 4.6], ["CL_HU", "n0", 4.6], ["CL_QTY", "n0", 6.4], ["CL_VAL", "n1", 7.5],
        ["OA_LOT", "n0", 3.8], ["OA_HU", "n0", 3.8], ["OA_QTY", "n0", 3.8], ["OA_VAL", "n1", 6.6], "|",
        ["TD_LOT_BGT", "n0", 5.9], ["TD_LOT_ACT", "n0", 5.9], ["TD_QTY_BGT", "n0", 6.2], ["TD_QTY_ACT", "n0", 7.6],
        ["TD_VAL_BGT", "n1", 7.6], ["TD_VAL_ACT", "n1", 7.6], ["TD_HU_BGT", "n0", 7.6], ["TD_HU_ACT", "n0", 5.5], "|",
        ["MTD_LOT_BGT", "n0", 5.5], ["MTD_LOT_ACT", "n0", 5.5], ["MTD_QTY_BGT", "n0", 8.2], ["MTD_QTY_ACT", "n0", 8.1],
        ["MTD_VAL_BGT", "n1", 8.1], ["MTD_VAL_ACT", "n1", 8.1], ["MTD_HU_BGT", "n0", 8.1], ["MTD_HU_ACT", "n0", 8.1], "|",
        ["REMARKS", "t", 47.9]],
      // heading cells: [first heading row 0-3, last row, first col, last col, text, fill]  (rows 0-3 = Excel rows 2-5)
      head: [[0, 3, 0, 0, ".", LIGHT], [0, 3, 1, 1, "PROCESS", LIGHT],
        [0, 0, 3, 6, "DAY CLOSING(PND)", DARK], [1, 2, 3, 3, "NO OF LOT", LIGHT], [1, 2, 4, 4, "NO OF HU", LIGHT], [1, 2, 5, 5, "QTY", LIGHT], [1, 2, 6, 6, "VAL", YEL],
        [3, 3, 3, 3, "", LIGHT], [3, 3, 4, 4, "", LIGHT], [3, 3, 5, 5, "", LIGHT], [3, 3, 6, 6, "", LIGHT],
        [0, 0, 7, 10, "OVERAGEING>2", DARK], [1, 2, 7, 7, "NO OF LOT", LIGHT], [1, 2, 8, 8, "NO OF HU", LIGHT], [1, 2, 9, 9, "QTY", LIGHT], [1, 2, 10, 10, "VAL", YEL],
        [3, 3, 7, 7, "", LIGHT], [3, 3, 8, 8, "", LIGHT], [3, 3, 9, 9, "", LIGHT], [3, 3, 10, 10, "", LIGHT],
        [0, 0, 12, 30, "PROCESS DONE", DARK], [1, 1, 12, 19, "TD", LIGHT], [1, 1, 21, 28, "MTD", LIGHT], [1, 3, 30, 30, "REMARKS", LIGHT],
        [2, 2, 12, 13, "LOT", YEL], [2, 2, 14, 15, "QTY", LIGHT], [2, 2, 16, 17, "VAL", YEL], [2, 2, 18, 19, "NO OF HU", YEL],
        [2, 2, 21, 22, "LOT", LIGHT], [2, 2, 23, 24, "Q", LIGHT], [2, 2, 25, 26, "VAL", YEL], [2, 2, 27, 28, "NO OF HU", YEL]],
      bgt: [[12, YEL], [14, LIGHT], [16, YEL], [18, YEL], [21, LIGHT], [23, LIGHT], [25, YEL], [27, YEL]]   // BGT | ACT pairs in heading row 3
    },
    GRT: {
      title: "INWORD LOT/PROCESS WISE STOCK AND GRT PROCESS SUMMARY RPT-",
      cols: [["SNO", "s", 4.1], ["PROCESS", "p", 38.4], "|",
        ["OP_LOT", "n0", 4.4], ["OP_QTY", "n0", 6.4], ["OP_VAL", "n1", 4.6], "|",
        ["CL_LOT", "n0", 5.6], ["CL_QTY", "n0", 6.2], ["CL_VAL", "n1", 5.5], "|",
        ["TD_LOT_ACT", "n0", 5.6], ["TD_QTY_BGT", "n0", 5.6], ["TD_QTY_ACT", "n0", 6.9], ["TD_BOX", "n0", 5.5], ["TD_BORA", "n0", 4.1], ["TD_VAL_ACT", "n1", 3.1],
        ["MP_BENCH", "n0", 4.4], ["MP_BGT_HRS", "n0", 5.5], ["MP_ACT_HRS", "n0", 8.4], ["MP_BGT_MP", "n0", 2.1], ["MP_ACT_MP", "n0", 2.1], ["MP_PROD", "pc", 4.1], "|",
        ["MTD_LOT_ACT", "n0", 5.9], ["MTD_QTY_BGT", "n0", 6.6], ["MTD_QTY_ACT", "n0", 6.9], ["MTD_BOX", "n0", 5.5], ["MTD_BORA", "n0", 5.5], ["MTD_VAL_ACT", "n1", 5.1],
        ["MTDMP_BENCH", "n0", 3.8], ["MTDMP_BGT_QTY", "n0", 6.4], ["MTDMP_ACT_QTY", "n0", 5.5], ["MTDMP_BGT_CNT", "n0", 3.8], ["MTDMP_ACT_CNT", "n0", 3.8], ["MTDMP_PROD", "pc", 3.8]],
      head: [[0, 3, 0, 0, "", LIGHT], [0, 3, 1, 1, "PROCESS", LIGHT],
        [0, 0, 3, 5, "OPENING PEND QTY", DARK], [1, 2, 3, 3, "NO OF LOT", LIGHT], [1, 2, 4, 4, "Q", LIGHT], [1, 2, 5, 5, "V", LIGHT],
        [3, 3, 3, 3, "", LIGHT], [3, 3, 4, 4, "", LIGHT], [3, 3, 5, 5, "", LIGHT],
        [0, 0, 7, 9, "NORMAL CL-PEND QTY", DARK], [1, 2, 7, 7, "NO OF LOT", LIGHT], [1, 2, 8, 8, "Q", LIGHT], [1, 2, 9, 9, "V", LIGHT],
        [3, 3, 7, 7, "", LIGHT], [3, 3, 8, 8, "", LIGHT], [3, 3, 9, 9, "", LIGHT],
        [0, 0, 11, 35, "PROCESS DONE", DARK], [1, 1, 11, 22, "TD", LIGHT], [1, 1, 24, 35, "MTD", LIGHT],
        [2, 2, 11, 11, "LOT", LIGHT], [2, 2, 12, 13, "Q", LIGHT], [2, 2, 14, 14, "", LIGHT], [2, 2, 15, 15, "", LIGHT], [2, 2, 16, 16, "VAL", LIGHT], [2, 2, 17, 22, "Manpower", LIGHT],
        [2, 2, 24, 24, "LOT", LIGHT], [2, 2, 25, 26, "Q", LIGHT], [2, 2, 27, 27, "", LIGHT], [2, 2, 28, 28, "", LIGHT], [2, 2, 29, 29, "VAL", LIGHT], [2, 2, 30, 35, "Manpower", LIGHT]],
      row3: { 11: "ACT", 12: "BGT", 13: "ACT", 14: "BOX", 15: "BORA", 16: "ACT", 17: "BENCHMARK", 18: "BGT", 19: "ACT", 20: "BGT-Count", 21: "ACT-Count", 22: "Productivity",
        24: "ACT", 25: "BGT", 26: "ACT", 27: "BOX", 28: "BORA", 29: "ACT", 30: "BENCHMARK", 31: "BGT", 32: "ACT", 33: "BGT-Count", 34: "ACT-Count", 35: "Productivity" }
    }
  };
  Object.keys(SHEETS).forEach(function (k) {
    var S = SHEETS[k];
    S.C = S.cols.map(function (c) { return c === "|" ? { div: true, w: 1.1 } : { f: c[0], k: c[1], w: c[2] }; });
    if (S.bgt) { S.row3 = {}; S.bgt.forEach(function (b) { S.row3[b[0]] = "BGT"; S.row3[b[0] + 1] = "ACT"; }); }
    // heading grid: cell at [row][col] = the heading cell that starts there, or "x" when covered by a merge
    var g = [[], [], [], []];
    S.head.forEach(function (h) { for (var r = h[0]; r <= h[1]; r++) for (var c = h[2]; c <= h[3]; c++) g[r][c] = (r === h[0] && c === h[2]) ? { t: h[4], fill: h[5], rs: h[1] - h[0] + 1, cs: h[3] - h[2] + 1 } : { x: true, fill: h[5] }; });
    var fill3 = {}; (S.bgt || []).forEach(function (b) { fill3[b[0]] = fill3[b[0] + 1] = b[1]; });
    S.C.forEach(function (c, i) {
      for (var r = 0; r < 4; r++) if (!g[r][i]) {
        if (c.div) g[r][i] = { div: true, rs: 1, cs: 1 };
        else if (r === 3) g[r][i] = { t: S.row3[i] || "", fill: fill3[i] || LIGHT, rs: 1, cs: 1 };
        else g[r][i] = { t: "", fill: LIGHT, rs: 1, cs: 1 };
      }
    });
    S.grid = g;
  });

  function css() {
    if (document.getElementById("scs-css")) return;
    var s = document.createElement("style"); s.id = "scs-css";
    s.textContent = [
      ".scs-wrap{overflow:auto;height:calc(100vh - 170px);min-height:420px;background:#fff;border:1px solid var(--border,#d0d7e2)}",
      ".scs-card .card-b{padding:8px 10px}",
      ".scs-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 8px}",
      ".scs-bar label{display:flex;gap:4px;align-items:center;font-size:12px}",
      ".scs-tabs{display:inline-flex;border:1px solid #9aa4b2;border-radius:4px;overflow:hidden}",
      ".scs-tabs button{border:0;background:#fff;color:#111;padding:4px 14px;font-weight:600;cursor:pointer}",
      ".scs-tabs button.on{background:" + DARK + ";color:#000}",
      ".scs-title{font:700 13px Cambria,'Times New Roman',serif;color:#000;padding:4px 2px 6px}",
      "table.scs{border-collapse:separate;border-spacing:0;table-layout:fixed;font-family:Cambria,'Times New Roman',serif;font-size:12px;font-weight:700;color:#000;background:#fff;font-variant-numeric:tabular-nums}",
      "table.scs th,table.scs td{border-right:1px solid #000;border-bottom:1px solid #000;padding:1px 4px;white-space:nowrap;line-height:1.25;overflow:hidden;text-overflow:ellipsis}",
      "table.scs tr>*:first-child{border-left:1px solid #000} table.scs thead tr:first-child>*{border-top:1px solid #000}",
      "table.scs thead th{position:sticky;z-index:4;font-weight:700;text-align:center;vertical-align:middle;white-space:normal;line-height:1.15}",
      "table.scs td{background:#fff} table.scs td.n{text-align:right} table.scs td.s{text-align:center}",
      "table.scs .dv{background:" + YEL + "!important;padding:0!important}",
      "table.scs .fz{position:sticky;z-index:2} table.scs thead th.fz{z-index:6}",
      "table.scs tr.sec td.p{background:" + PEACH + ";color:" + BLUE + "}",
      "table.scs td.rm{font-weight:400;white-space:normal}",
      "table.scs tbody tr:hover td:not(.dv){background:#F3F7FD}",
      "table.scs tbody tr.sec:hover td.p{background:" + PEACH + "}"].join("\n");
    document.head.appendChild(s);
  }

  // ── values ──
  function num(v) { if (v === null || v === undefined || v === "") return null; var n = typeof v === "number" ? v : Number(String(v).replace(/,/g, "")); return isFinite(n) ? n : null; }
  function fmt(v, k) {   // as the Excel: number format 0 / 0.0 / 0%, no thousands separator
    if (v === null || v === undefined || v === "") return "";
    if (k === "n0" || k === "n1" || k === "pc") {
      var n = num(v); if (n === null) return String(v);
      if (k === "pc") return Math.round(n * 100) + "%";
      return k === "n1" ? n.toFixed(1) : String(Math.round(n));
    }
    return String(v);
  }
  var NUMF = {}; Object.keys(SHEETS).forEach(function (k) { SHEETS[k].C.forEach(function (c) { if (c.k === "n0" || c.k === "n1" || c.k === "pc") NUMF[c.f] = c.k; }); });
  // rows of one date + RDC choice ("ALL" = DH24 + DW01 + DK04 summed; DK04 added 07-Dec-2026), Excel order; lorry KM rows (RDC FLEET (KM)) show in every choice
  function pick(all, sheet, date, rdc) {
    var by = {}, order = [];
    all.forEach(function (r) {
      if (r.SHEET !== sheet || r.RPT_DATE !== date) return;
      var fleet = /^FLEET/.test(r.RDC || "");
      if (!fleet && rdc !== "ALL" && r.RDC !== rdc) return;
      var key = r.XL_ROW + "|" + r.SEQ, o = by[key];
      if (!o) { o = by[key] = { _n: {}, _rm: [] }; ["SNO", "PROCESS", "ROW_TYPE", "XL_HIDDEN", "XL_ROW", "SEQ", "SECTION", "BUILT_IST"].forEach(function (f) { o[f] = r[f]; }); order.push(o); }
      Object.keys(NUMF).forEach(function (f) {
        var n = num(r[f]); if (n === null) return;
        if (NUMF[f] === "pc") { o._n[f] = (o._n[f] || []).concat([n]); } else o[f] = (o[f] || 0) + n;
      });
      if (r.REMARKS) o._rm.push((rdc === "ALL" && !fleet ? r.RDC + ": " : "") + r.REMARKS);
      if (r.BUILT_IST && (!o.BUILT_IST || r.BUILT_IST > o.BUILT_IST)) o.BUILT_IST = r.BUILT_IST;
    });
    order.forEach(function (o) {
      Object.keys(o._n).forEach(function (f) { var a = o._n[f]; o[f] = a.reduce(function (s, x) { return s + x; }, 0) / a.length; });
      o.REMARKS = o._rm.join(" | ");
    });
    order.sort(function (a, b) { return (num(a.XL_ROW) - num(b.XL_ROW)) || (num(a.SEQ) - num(b.SEQ)); });
    return order;
  }
  function dmy(d) { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(d || "")); return m ? m[3] + "-" + m[2] + "-" + m[1] : String(d || ""); }

  // ── Excel (.xlsx): stored zip, both sheets in the Excel's layout (title row 1, headings rows 2-5, data from row 6) ──
  var CRC = (function () { var t = new Uint32Array(256); for (var n = 0; n < 256; n++) { var c = n; for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  function crc32(b) { var c = 0xFFFFFFFF; for (var i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }
  function zip(files) {
    var enc = new TextEncoder(), parts = [], central = [], off = 0;
    function u16(v) { return [v & 255, (v >>> 8) & 255]; } function u32(v) { return [v & 255, (v >>> 8) & 255, (v >>> 16) & 255, (v >>> 24) & 255]; }
    files.forEach(function (f) {
      var nm = enc.encode(f.name), crc = crc32(f.data), sz = f.data.length;
      var head = [].concat(u32(0x04034b50), u16(20), u16(0x0800), u16(0), u16(0), u16(0x21), u32(crc), u32(sz), u32(sz), u16(nm.length), u16(0));
      parts.push(new Uint8Array(head), nm, f.data);
      central.push(new Uint8Array([].concat(u32(0x02014b50), u16(20), u16(20), u16(0x0800), u16(0), u16(0), u16(0x21), u32(crc), u32(sz), u32(sz), u16(nm.length), u16(0), u16(0), u16(0), u16(0), u32(0), u32(off))), nm);
      off += head.length + nm.length + sz;
    });
    var cdSize = 0; central.forEach(function (p) { cdSize += p.length; });
    var end = new Uint8Array([].concat(u32(0x06054b50), u16(0), u16(0), u16(files.length), u16(files.length), u32(cdSize), u32(off), u16(0)));
    return new Blob(parts.concat(central, [end]), { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  }
  function esc(s) { return String(s).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function colName(i) { var s = ""; i++; while (i > 0) { var m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = Math.floor((i - 1) / 26); } return s; }
  // fills: 2 dark blue, 3 light blue, 4 yellow, 5 peach. fonts: 0 Cambria 8 bold, 1 blue bold, 2 Cambria 8 regular
  // styles: 0 default, 1 title, 2 head dark, 3 head light, 4 head yellow, 5 divider, 6 text, 7 n0, 8 n1, 9 pc, 10 section (peach blue), 11 remark, 12 s.no
  var STYLES = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
    '<numFmts count="1"><numFmt numFmtId="164" formatCode="0.0"/></numFmts>' +
    '<fonts count="3"><font><b/><sz val="8"/><name val="Cambria"/></font><font><b/><sz val="8"/><color rgb="FF0070C0"/><name val="Cambria"/></font><font><sz val="8"/><name val="Cambria"/></font></fonts>' +
    '<fills count="6"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFB7DEE8"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFDAEEF3"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFFFF00"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFDE9D9"/><bgColor indexed="64"/></patternFill></fill></fills>' +
    '<borders count="2"><border/><border><left style="thin"><color auto="1"/></left><right style="thin"><color auto="1"/></right><top style="thin"><color auto="1"/></top><bottom style="thin"><color auto="1"/></bottom></border></borders>' +
    '<cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="13">' +
    '<xf fontId="0"/>' +
    '<xf fontId="0" applyFont="1"/>' +
    '<xf fontId="0" fillId="2" borderId="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>' +
    '<xf fontId="0" fillId="3" borderId="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>' +
    '<xf fontId="0" fillId="4" borderId="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>' +
    '<xf fontId="0" fillId="4" borderId="1" applyFill="1" applyBorder="1"/>' +
    '<xf fontId="0" borderId="1" applyBorder="1"/>' +
    '<xf fontId="0" numFmtId="1" borderId="1" applyNumberFormat="1" applyBorder="1"/>' +
    '<xf fontId="0" numFmtId="164" borderId="1" applyNumberFormat="1" applyBorder="1"/>' +
    '<xf fontId="0" numFmtId="9" borderId="1" applyNumberFormat="1" applyBorder="1"/>' +
    '<xf fontId="1" fillId="5" borderId="1" applyFont="1" applyFill="1" applyBorder="1"/>' +
    '<xf fontId="2" borderId="1" applyFont="1" applyBorder="1"><alignment wrapText="1"/></xf>' +
    '<xf fontId="0" borderId="1" applyBorder="1"><alignment horizontal="center"/></xf>' +
    '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>';
  var FILL_S = {}; FILL_S[DARK] = 2; FILL_S[LIGHT] = 3; FILL_S[YEL] = 4;
  function istr(ref, s, t) { return '<c r="' + ref + '" s="' + s + '" t="inlineStr"><is><t xml:space="preserve">' + esc(t) + "</t></is></c>"; }
  function sheetXml(S, rows, title) {
    var x = [], merges = [], n = S.C.length;
    x.push('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">');
    x.push('<sheetViews><sheetView workbookViewId="0" zoomScale="130"><pane xSplit="2" ySplit="5" topLeftCell="C6" activePane="bottomRight" state="frozen"/></sheetView></sheetViews>');
    x.push('<sheetFormatPr defaultRowHeight="10.5"/><cols>');
    S.C.forEach(function (c, i) { x.push('<col min="' + (i + 1) + '" max="' + (i + 1) + '" width="' + c.w + '" customWidth="1"/>'); });
    x.push("</cols><sheetData>");
    x.push('<row r="1" ht="15" customHeight="1">' + istr("A1", 1, title) + "</row>");
    for (var r = 0; r < 4; r++) {
      var rr = r + 2, cells = [];
      for (var i = 0; i < n; i++) {
        var g = S.grid[r][i], ref = colName(i) + rr;
        if (g.x) { cells.push('<c r="' + ref + '" s="' + (FILL_S[g.fill] || 3) + '"/>'); continue; }
        if (g.div) { cells.push('<c r="' + ref + '" s="5"/>'); continue; }
        cells.push(g.t ? istr(ref, FILL_S[g.fill] || 3, g.t) : '<c r="' + ref + '" s="' + (FILL_S[g.fill] || 3) + '"/>');
        if (g.rs > 1 || g.cs > 1) merges.push(ref + ":" + colName(i + g.cs - 1) + (rr + g.rs - 1));
      }
      x.push('<row r="' + rr + '" ht="' + (r === 2 ? 15 : 12) + '" customHeight="1">' + cells.join("") + "</row>");
    }
    rows.forEach(function (o, j) {
      var rn = j + 6, sec = o.ROW_TYPE === "HEADING", cells = [];
      S.C.forEach(function (c, i) {
        var ref = colName(i) + rn;
        if (c.div) return cells.push('<c r="' + ref + '" s="5"/>');
        var v = o[c.f];
        if (c.k === "p") return cells.push(istr(ref, sec ? 10 : 6, v || ""));
        if (c.k === "s") return cells.push(v ? istr(ref, 12, v) : '<c r="' + ref + '" s="12"/>');
        if (c.k === "t") return cells.push(v ? istr(ref, 11, v) : '<c r="' + ref + '" s="11"/>');
        var nv = num(v);
        cells.push(nv === null ? '<c r="' + ref + '" s="6"/>' : '<c r="' + ref + '" s="' + (c.k === "n1" ? 8 : c.k === "pc" ? 9 : 7) + '"><v>' + nv + "</v></c>");
      });
      x.push('<row r="' + rn + '"' + (o.XL_HIDDEN === "Y" ? ' hidden="1"' : "") + ">" + cells.join("") + "</row>");
    });
    x.push("</sheetData>");
    if (merges.length) x.push('<mergeCells count="' + merges.length + '">' + merges.map(function (m) { return '<mergeCell ref="' + m + '"/>'; }).join("") + "</mergeCells>");
    x.push('<pageSetup orientation="landscape"/></worksheet>');
    return x.join("");
  }
  function xlsx(sheets) {   // sheets: [{name, xml}]
    var enc = new TextEncoder(), H = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', F = function (name, s) { return { name: name, data: enc.encode(s) }; };
    var ov = sheets.map(function (s, i) { return '<Override PartName="/xl/worksheets/sheet' + (i + 1) + '.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'; }).join("");
    var files = [
      F("[Content_Types].xml", H + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' + ov + '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'),
      F("_rels/.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'),
      F("xl/workbook.xml", H + '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>' +
        sheets.map(function (s, i) { return '<sheet name="' + esc(s.name) + '" sheetId="' + (i + 1) + '" r:id="rId' + (i + 1) + '"/>'; }).join("") + "</sheets></workbook>"),
      F("xl/_rels/workbook.xml.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
        sheets.map(function (s, i) { return '<Relationship Id="rId' + (i + 1) + '" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet' + (i + 1) + '.xml"/>'; }).join("") +
        '<Relationship Id="rId' + (sheets.length + 1) + '" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'),
      F("xl/styles.xml", STYLES)];
    sheets.forEach(function (s, i) { files.push(F("xl/worksheets/sheet" + (i + 1) + ".xml", s.xml)); });
    return zip(files);
  }

  // ── data ──
  function rowsOf(b) { var d = b && b.data !== undefined ? b.data : b; return Array.isArray(d) ? d : (d && (d.rows || d.items)) || []; }
  function pagesOf(b) { var m = (b && b.meta) || (b && b.data && !Array.isArray(b.data) && b.data.meta) || b || {}; return m.pages || 1; }
  function loadAll(progress) {
    var url = function (p) { return API + "/rows?page=" + p + "&size=" + SIZE + "&sort=ROW_NO&dir=asc"; };
    return M.get(url(1)).then(function (b1) {
      var pages = pagesOf(b1), got = { 1: rowsOf(b1) }, next = 2, n = got[1].length;
      progress(n);
      function worker() {
        if (next > pages) return Promise.resolve();
        var p = next++;
        return M.get(url(p)).then(function (b) { got[p] = rowsOf(b); n += got[p].length; progress(n); return worker(); });
      }
      var ws = []; for (var i = 0; i < PAR; i++) ws.push(worker());
      return Promise.all(ws).then(function () { var all = []; for (var p = 1; p <= pages; p++) all = all.concat(got[p] || []); return all; });
    });
  }
  function ls(k, v) { try { if (v === undefined) return localStorage.getItem(LS + k); localStorage.setItem(LS + k, v); } catch (e) { return null; } return null; }

  M.page("scm-summary", {
    render: function (ctx) {
      // 10-Dec-2026: opened inside its V2Pulse report page (?embed=1, report scm-central-summary-all-rpt): no MIS menu, like the explorers
      if (/[?&]embed=1(&|$)/.test(location.search) && !document.getElementById("scm-embed-css")) {
        document.documentElement.classList.add("mis-embed");
        document.head.appendChild(el("style", { id: "scm-embed-css", text: "html.mis-embed .side,html.mis-embed .mast-top,html.mis-embed #pa-root,html.mis-embed .title-row .sub{display:none!important}" +
          "html.mis-embed .app{grid-template-columns:minmax(0,1fr)!important}html.mis-embed .mast-in{padding-top:8px!important;padding-bottom:8px!important}html.mis-embed .content{padding:8px 10px 16px!important}" }));
      }
      css();
      var all = [], dates = [], sheet = ls("sheet") === "GRT" ? "GRT" : "REGULAR", rdc = ls("rdc") || "ALL", date = "", showHid = ls("hid") === "1";
      var tabs = el("span", { "class": "scs-tabs" }), tabB = {};
      ["REGULAR", "GRT"].forEach(function (s) { tabB[s] = el("button", { type: "button", text: s }); tabB[s].addEventListener("click", function () { sheet = s; ls("sheet", s); draw(); }); tabs.appendChild(tabB[s]); });
      var dSel = el("select", { "class": "input", "aria-label": "Report date" }), rSel = el("select", { "class": "input", "aria-label": "RDC" });
      [["ALL", "DH24 + DW01 + DK04"], ["DH24", "DH24"], ["DW01", "DW01"], ["DK04", "DK04 (Bangalore RDC)"]].forEach(function (o) { rSel.appendChild(el("option", { value: o[0], text: o[1] })); });
      rSel.value = rdc;
      var hid = el("input", { type: "checkbox" }); hid.checked = showHid;
      var info = el("span", { "class": "muted" }), xl = el("button", { type: "button", "class": "btn primary sm", text: "⭳ Download Excel" });
      var title = el("div", { "class": "scs-title" }), box = el("div", { "class": "scs-wrap" });
      M.setHeader({ title: "CENTRAL SCM SUMMARY RPT", sub: "SCM Excel layout · REGULAR + GRT · TD = report date, MTD = 1st to report date, closing / overageing = at build time · VAL in Rs lakh · built daily 09:45 IST",
        actions: [], tiles: [], crumbs: [{ label: "SCM › RDC-OPS › Central Reports", href: "/" }, { label: "Central SCM Summary", href: "/mis/scm-summary" }] });
      ctx.main.appendChild(el("div", { "class": "card scs-card" }, el("div", { "class": "card-b" }, [
        el("div", { "class": "scs-bar" }, [tabs, el("label", {}, ["Date ", dSel]), el("label", {}, ["RDC ", rSel]), el("label", { title: "Rows the SCM Excel keeps hidden" }, [hid, " Show Excel's hidden rows"]), info, el("span", { style: { flex: "1" } }), xl]),
        title, box])));
      dSel.addEventListener("change", function () { date = dSel.value; draw(); });
      rSel.addEventListener("change", function () { rdc = rSel.value; ls("rdc", rdc); draw(); });
      hid.addEventListener("change", function () { showHid = hid.checked; ls("hid", showHid ? "1" : "0"); draw(); });
      xl.addEventListener("click", function () {
        if (!all.length) return;
        var nm = function (s) { return SHEETS[s].title + dmy(date) + (rdc === "ALL" ? " (DH24 + DW01 + DK04)" : " (" + rdc + ")"); };
        var blob = xlsx(["REGULAR", "GRT"].map(function (s) { return { name: "SUMMARY-RPT (" + s + ")", xml: sheetXml(SHEETS[s], pick(all, s, date, rdc), nm(s)) }; }));
        var a = document.createElement("a"); a.href = URL.createObjectURL(blob);
        a.download = "CENTRAL SCM-SUMMRY-RPT " + dmy(date) + " " + (rdc === "ALL" ? "DH24+DW01+DK04" : rdc) + ".xlsx";
        document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000);
      });

      function pin(t) {   // heading rows: top = heights of the rows above; S.NO + PROCESS: left = widths of the columns before
        if (!t || !t.tHead) return;
        var top = 0;
        Array.prototype.forEach.call(t.tHead.rows, function (tr, i) {
          Array.prototype.forEach.call(tr.cells, function (th) { if (th.dataset.r === String(i)) th.style.top = Math.floor(top) + "px"; });
          top += tr.getBoundingClientRect().height;
        });
        var w0 = t.querySelector("col") ? t.querySelector("col").getBoundingClientRect().width || parseFloat(t.querySelector("col").style.width) : 0;
        Array.prototype.forEach.call(t.querySelectorAll(".fz1"), function (c) { c.style.left = Math.floor(w0) + "px"; });
      }
      function draw() {
        Object.keys(tabB).forEach(function (s) { tabB[s].className = s === sheet ? "on" : ""; });
        var S = SHEETS[sheet], rows = pick(all, sheet, date, rdc), shown = rows.filter(function (o) { return showHid || o.XL_HIDDEN !== "Y"; });
        title.textContent = S.title + dmy(date) + "  ·  " + (rdc === "ALL" ? "DH24 + DW01 + DK04" : rdc);
        var built = rows.reduce(function (m, o) { return o.BUILT_IST && o.BUILT_IST > m ? o.BUILT_IST : m; }, "");
        info.textContent = shown.length + " rows" + (built ? " · built " + built + " IST" : "");
        var t = el("table", { "class": "scs" }), cg = el("colgroup"), tw = 0;
        S.C.forEach(function (c) { var w = c.div ? 8 : c.k === "p" ? Math.max(230, Math.round(c.w * 8)) : c.k === "t" ? 320 : c.k === "s" ? 38 : Math.max(60, Math.round(c.w * 9)); tw += w; cg.appendChild(el("col", { style: { width: w + "px" } })); });
        t.style.width = tw + "px"; t.appendChild(cg);
        var th = el("thead");
        for (var r = 0; r < 4; r++) {
          var tr = el("tr");
          S.grid[r].forEach(function (g, i) {
            if (g.x) return;
            var cell = el("th", { colspan: g.cs > 1 ? g.cs : null, rowspan: g.rs > 1 ? g.rs : null, "class": (g.div ? "dv" : "") + (i === 0 ? " fz" : i === 1 ? " fz fz1" : ""), text: g.div ? "" : g.t });
            cell.dataset.r = String(r);
            if (!g.div) cell.style.background = g.fill;
            if (i === 0) cell.style.left = "0px";
            tr.appendChild(cell);
          });
          th.appendChild(tr);
        }
        t.appendChild(th);
        var tb = el("tbody");
        shown.forEach(function (o) {
          var tr = el("tr", { "class": o.ROW_TYPE === "HEADING" ? "sec" : "" });
          S.C.forEach(function (c, i) {
            if (c.div) return tr.appendChild(el("td", { "class": "dv" }));
            var v = o[c.f], cls = c.k === "p" ? "p" : c.k === "s" ? "s" : c.k === "t" ? "rm" : "n";
            if (i === 0) cls += " fz"; if (i === 1) cls += " fz fz1";
            var td = el("td", { "class": cls, text: fmt(v, c.k), title: c.k === "t" || c.k === "p" ? (v || "") : null });
            if (i === 0) td.style.left = "0px";
            tr.appendChild(td);
          });
          tb.appendChild(tr);
        });
        if (!shown.length) tb.appendChild(el("tr", {}, el("td", { colspan: S.C.length, text: all.length ? "No rows for this date." : "" })));
        t.appendChild(tb);
        var keep = box.scrollLeft; M.clear(box).appendChild(t); box.scrollLeft = keep;
        pin(t); requestAnimationFrame(function () { pin(t); });
      }

      info.textContent = "Loading…";
      return loadAll(function (n) { if (ctx.alive()) info.textContent = "Loading… " + n.toLocaleString("en-IN") + " rows"; }).then(function (rows) {
        if (!ctx.alive()) return;
        all = rows;
        var seen = {}; rows.forEach(function (r) { if (r.RPT_DATE) seen[r.RPT_DATE] = 1; });
        dates = Object.keys(seen).sort().reverse();
        M.clear(dSel); dates.forEach(function (d) { dSel.appendChild(el("option", { value: d, text: dmy(d) })); });
        date = dates[0] || ""; dSel.value = date;
        draw();
      }).catch(function (e) {
        info.textContent = "Could not load the data: " + (e && e.message || e);
        if (M.toast) M.toast("Could not load the SCM summary", "error");
      });
    }
  });
})();
