// NOMINATED FABRIC TO PO CREATION (20-Nov-2026, piyush / B&M > PRODUCT DEVELOPMENT): laid out as
// NOMINATED FABRIC TO PO CREAT-DASHBOARD.xlsx - band row FABRIC | FG | BODY | COSTING BY V2 | PO (merged, light blue),
// the peach row (= TOTALS of the filtered rows), the column headings, yellow divider columns, thin black grid, Calibri.
// Like Excel: drag a heading's right edge to resize the column (remembered in this browser); the ▾ on a heading opens a
// value list with search + tick boxes (Excel AutoFilter; lists show only values left by the other filters).
// All rows are loaded once (the master's rows API, the viewer's own access) and filtered / totalled in the browser; 500 rows a page.
// "Download Excel" writes the filtered rows in the same layout (merges, fills, borders, yellow columns, totals in row 4) from B3.
// Rows: fabric x FG article x PO, built 11:00 + 16:00 IST in Snowflake GOLD.PD_NOM_FAB_TO_PO (master pd-nominated-fab-to-po).
(function () {
  "use strict";
  var M = window.MIS, el = M.el, CODE = "pd-nominated-fab-to-po", API = "/api/v1/masters/" + CODE, SIZE = 500, PAGE_ROWS = 500, PAR = 4;
  var BLUE = "#D9E1F2", PEACH = "#FCE4D6", YEL = "#FFFF00", LSW = "mis.pd-nomfab.widths";
  // [field, heading, kind, excel width]; kind: t text, n2 number 2 dp, n3 number 3 dp, n0 whole number, d date, u photo link; "|" = yellow divider
  var BANDS = [
    { t: "FABRIC", cols: [["NOM_TYPE", "TYPE", "t", 16], ["FAB_ART_NO", "ART.NO.", "t", 11], ["FAB_ART_DESC", "ART. DESC", "t", 34],
      // 03-Dec-2026 (user): the FG article's FAB grid in Article Creation (card rows 1-10 + M_OUNZ, shown for denim only);
      // 5th item = group: hidden until the + on its anchor DESC column opens it (GROUPS below)
      ["FG_FAB_DIV", "M_FAB_DIV", "t", 9, "FABGRID"], ["FG_YARN", "M_YARN", "t", 8, "FABGRID"], ["FG_FAB_MVGR_1", "M_FAB_MAIN_MVGR_1", "t", 12, "FABGRID"],
      ["FG_FAB_MVGR_2", "M_FAB_MAIN_MVGR_2", "t", 12, "FABGRID"], ["FG_WEAVE_01", "M_WEAVE_01", "t", 10, "FABGRID"], ["FG_WEAVE_02", "M_WEAVE_02", "t", 10, "FABGRID"],
      ["FG_COUNT", "M_COUNT", "t", 9, "FABGRID"], ["FG_GSM", "M_GSM", "t", 9, "FABGRID"], ["FG_OUNZ", "M_OUNZ", "t", 8, "FABGRID"],
      ["FG_CONSTRUCTION", "M_CONSTRUCTION", "t", 12, "FABGRID"], ["FG_COMPOSITION", "M_COMPOSITION", "t", 14, "FABGRID"],
      ["FAB_UOM", "UOM", "t", 5], ["FAB_RATE", "FAB RATE", "n2", 8],
      ["FAB_VENDOR", "VENDOR", "t", 20], ["FAB_WEAVE01", "WEAVE01", "t", 8], ["FAB_VEND_DES_NO", "VEND DES NO.", "t", 18], ["FAB_PHOTO_HYP", "PHOTO HYP", "u", 9],
      ["FAB_CREATED_DATE", "CREATED DATE", "d", 11]] },
    "|",
    { t: "FG", cols: [["FG_ART_NO", "ART.NO", "t", 11], ["FG_ART_DESC", "ART DESC", "t", 30], ["FG_IMP_ATBT", "M_IMP_ATBT", "t", 11, "OTHGRID"], ["FG_DIV", "DIV", "t", 7], ["FG_MAJ_CAT", "MAJ CAT", "t", 14], ["FG_PHOTO_HYP", "PHOTO HYP", "u", 9],
      ["FG_CREATED_DATE", "CREATED DATE", "d", 11]] },
    "|",
    { t: "BODY", cols: [["BODY_NO", "NO.", "t", 11], ["BODY_DESC", "DESC", "t", 26],
      ["FG_COLLAR_TYPE", "M_COLLAR_TYPE", "t", 11, "BODYGRID"], ["FG_COLLAR_STYLE", "M_COLLAR_STYLE", "t", 11, "BODYGRID"], ["FG_PLACKET", "M_PLACKET", "t", 11, "BODYGRID"],
      ["FG_SLEEVES_MAIN_STYLE", "M_SLEEVES_MAIN_STYLE", "t", 13, "BODYGRID"], ["FG_SLEEVE_FOLD", "M_SLEEVE_FOLD", "t", 11, "BODYGRID"], ["FG_NO_OF_POCKET", "M_NO_OF_POCKET", "t", 11, "BODYGRID"],
      ["FG_EXTRA_POCKET", "M_EXTRA_POCKET", "t", 11, "BODYGRID"], ["FG_FIT", "M_FIT", "t", 11, "BODYGRID"], ["FG_BODY_STYLE", "M_BODY_STYLE", "t", 11, "BODYGRID"], ["FG_LENGTH", "M_LENGTH", "t", 11, "BODYGRID"],
      ["BODY_CREATED_DATE", "CREATED DATE", "d", 11]] },
    { t: "COSTING BY V2", cols: [["COST_FAB", "FAB", "n2", 8], ["COST_BODY", "BODY", "n2", 8], ["COST_BTRIM", "BTRIM", "n2", 7], ["COST_VAL", "VAL", "n2", 7],
      ["COST_PKG_COST", "PKG COST", "n2", 8], ["COST_TOT_COST", "TOT COST", "n2", 9], ["COST_DATE", "COSTING DATE", "d", 11]] },
    { t: "", cols: [["FAB_CON", "FAB CON", "n3", 8]] },
    "|",
    { t: "PO", cols: [["PO_NO", "NO.", "t", 11], ["PO_QTY", "QTY", "n0", 8], ["PO_VENDOR", "VENDOR", "t", 22], ["PO_FAB_QTY", "FAB QTY", "n2", 9],
      ["PO_DEL_DT", "PO DEL DT", "d", 11], ["FAB_DEL_DT", "FAB DEL DT", "d", 11],
      // buying-portal (PO Wise) PO creation details
      ["PO_PRE_PO_NO", "PRE-PO NO.", "t", 26], ["PO_CREATED_DATE", "PO CREATED DT", "d", 11], ["PO_CREATED_BY", "CREATED BY", "t", 16],
      ["PO_STATUS", "STATUS", "t", 20], ["PO_SAP_STATUS", "SAP STATUS", "t", 11], ["PO_SITE", "SITE", "t", 6],
      ["PO_COST", "PO COST", "n2", 8], ["PO_MRP", "MRP", "n2", 8], ["PO_VALUE", "PO VALUE", "n2", 12],
      // 20-Nov-2026 (user): from the buying portal only; FAB DELIVERY DATE = PO DELIVERY DATE - 60 days (30-Nov-2026 user; worked out in this page, see derive())
      ["PO_DELIVERY_DT", "PO DELIVERY DATE", "d", 12], ["FAB_DELIVERY_DT", "FAB DELIVERY DATE", "d", 12]] }];
  var FAB_LEAD_DAYS = 60, SAP_ONLY = "SAP (not in buying portal)";
  function derive(r) {   // buying-portal POs only: PO delivery date as the portal has it, fabric delivery = 60 days earlier
    var m = r.PO_NO && r.PO_STATUS && r.PO_STATUS !== SAP_ONLY ? /^(\d{4})-(\d{2})-(\d{2})/.exec(String(r.PO_DEL_DT || "")) : null;
    if (!m) { r.PO_DELIVERY_DT = null; r.FAB_DELIVERY_DT = null; return r; }
    r.PO_DELIVERY_DT = m[1] + "-" + m[2] + "-" + m[3];
    r.FAB_DELIVERY_DT = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]) - FAB_LEAD_DAYS * 86400000).toISOString().slice(0, 10);
    return r;
  }
  // totals in the peach row: cnt = number of different values, sum = sum
  var TOT = { FAB_ART_NO: "cnt", FG_ART_NO: "cnt", BODY_NO: "cnt", PO_NO: "cnt", PO_PRE_PO_NO: "cnt", PO_QTY: "sum", PO_FAB_QTY: "sum", PO_VALUE: "sum" };
  var COLS = [];   // {f, h, k, w} or {div: true}
  BANDS.forEach(function (b) { if (b === "|") COLS.push({ div: true }); else b.cols.forEach(function (c) { COLS.push({ f: c[0], h: c[1], k: c[2], w: c[3] }); }); });
  var BYF = {}; COLS.forEach(function (c) { if (!c.div) BYF[c.f] = c; });
  // hidden columns (Columns box), remembered per browser; a band with every column hidden disappears, dividers never double up
  var LSH = "mis.pd-nomfab.hidden";
  // column groups opened / closed with a +/− button on their anchor heading (closed by default), remembered per browser
  var GROUPS = { FABGRID: { anchor: "FAB_ART_DESC", title: "FG article FAB grid (Article Creation)" },
    OTHGRID: { anchor: "FG_ART_DESC", title: "FG article OTH GRID-1 M_IMP_ATBT (Article Creation)" },
    BODYGRID: { anchor: "BODY_DESC", title: "FG article BODY grid (Article Creation)" } }, LSO = "mis.pd-nomfab.open", OPEN = {};
  try { OPEN = JSON.parse(localStorage.getItem(LSO) || "{}") || {}; } catch (e) { OPEN = {}; }
  var ANCHOR = {}; Object.keys(GROUPS).forEach(function (g) { ANCHOR[GROUPS[g].anchor] = g; });
  function toggleGroup(g) { OPEN[g] = !OPEN[g]; try { localStorage.setItem(LSO, JSON.stringify(OPEN)); } catch (e) { /* private mode */ } }
  function visBands(H) {
    var out = [], lastDiv = true;
    BANDS.forEach(function (b) {
      if (b === "|") { if (!lastDiv) { out.push("|"); lastDiv = true; } return; }
      var cols = b.cols.filter(function (c) { return !H[c[0]] && (!c[4] || OPEN[c[4]]); });
      if (cols.length) { out.push({ t: b.t, cols: cols }); lastDiv = false; }
    });
    if (out[out.length - 1] === "|") out.pop();
    return out;
  }
  function colsOf(bands) { var a = []; bands.forEach(function (b) { if (b === "|") a.push({ div: true }); else b.cols.forEach(function (c) { a.push(BYF[c[0]]); }); }); return a; }

  function css() {
    if (document.getElementById("nf-css")) return;
    var s = document.createElement("style"); s.id = "nf-css";
    s.textContent = [
      ".nf-wrap{overflow:auto;height:calc(100vh - 150px);min-height:420px;background:#fff;border:1px solid var(--border,#d0d7e2)}",
      ".nf-card .card-b{padding:8px 10px}",
      "table.nf{border-collapse:separate;border-spacing:0;table-layout:fixed;font-family:Calibri,Carlito,'Segoe UI',Arial,sans-serif;font-size:12px;color:#000;background:#fff;font-variant-numeric:tabular-nums}",
      "table.nf th,table.nf td{border-right:1px solid #000;border-bottom:1px solid #000;padding:2px 6px;white-space:nowrap;line-height:1.25;overflow:hidden;text-overflow:ellipsis}",
      "table.nf tr>*:first-child{border-left:1px solid #000} table.nf thead tr:first-child>*{border-top:1px solid #000}",
      "table.nf thead th{position:sticky;z-index:2;font-weight:400;text-align:center;vertical-align:middle;background:#fff}",
      "table.nf thead tr.b th{top:0;height:20px;background:" + BLUE + "}",
      "table.nf thead tr.p th{top:25px;height:18px;background:" + PEACH + ";font-weight:700;text-align:right}",
      "table.nf thead tr.p th.lbl{text-align:left}",
      "table.nf thead tr.h th{top:48px;background:#fff;font-weight:600;padding-right:18px}",
      "table.nf th.dv,table.nf td.dv{background:" + YEL + "!important;padding:0!important}",
      "table.nf td{background:#fff} table.nf td.n{text-align:right} table.nf td.c{text-align:center}",
      "table.nf tbody tr:hover td:not(.dv){background:#F3F7FD}",
      // +/− of a column group: right-hand corner of its anchor heading (on the column line), the ▾ moves left of it
      "table.nf .gb{position:absolute;right:5px;top:50%;transform:translateY(-50%);z-index:4;border:1px solid #1f4e79;background:#1f4e79;color:#fff;border-radius:2px;width:15px;height:15px;line-height:12px;font-size:12px;font-weight:700;padding:0;cursor:pointer}",
      "table.nf thead tr.h th.ga{padding-right:40px}",
      "table.nf th.ga .fb{right:24px}",
      "table.nf .fb{position:absolute;right:5px;top:50%;transform:translateY(-50%);border:1px solid #9aa4b2;background:#fff;border-radius:2px;width:14px;height:14px;line-height:11px;font-size:9px;padding:0;cursor:pointer;color:#333}",
      "table.nf .fb.on{background:#1f6fd1;border-color:#1f6fd1;color:#fff}",
      "table.nf .rz{position:absolute;right:-3px;top:0;bottom:0;width:7px;cursor:col-resize;z-index:3}",
      "table.nf .rz:hover,table.nf .rz.on{background:rgba(31,111,209,.35)}",
      ".nf-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 8px}",
      ".nf-bar input[type=search]{min-width:240px}",
      ".nf-bar .muted{font-size:12px}",
      ".nf-pop{position:fixed;z-index:1000;background:var(--surface,#fff);color:var(--text,#111);border:1px solid #9aa4b2;border-radius:6px;box-shadow:0 8px 24px rgba(0,0,0,.25);width:290px;padding:8px;font:12px/1.3 'Segoe UI',Arial,sans-serif}",
      ".nf-pop input[type=search]{width:100%;box-sizing:border-box;margin:0 0 6px;padding:4px 6px}",
      ".nf-pop .lst{max-height:300px;overflow:auto;border:1px solid #d0d7e2;padding:4px;background:#fff;color:#111}",
      ".nf-pop label{display:flex;gap:6px;align-items:center;white-space:nowrap;padding:1px 0;cursor:pointer}",
      ".nf-pop .ft{display:flex;gap:6px;justify-content:flex-end;margin-top:8px}",
      ".nf-pop .hd{font-weight:600;margin:0 0 6px}",
      ".nf-pop .grp{font-weight:700;margin:6px 0 2px;color:#1f3864}",
      ".nf-tot{display:flex;flex-wrap:wrap;gap:6px 18px;align-items:center;margin:0 0 8px;padding:6px 10px;background:" + PEACH + ";border:1px solid #000;color:#000;font:12px Calibri,Carlito,'Segoe UI',Arial,sans-serif}",
      ".nf-tot b{font-size:14px} .nf-tot .t{font-weight:700;letter-spacing:.5px}"].join("\n");
    document.head.appendChild(s);
  }

  // ── values ──
  function num(v) { if (v === null || v === undefined || v === "") return null; var n = typeof v === "number" ? v : Number(String(v).replace(/,/g, "")); return isFinite(n) ? n : null; }
  function fmt(v, k) {
    if (v === null || v === undefined || v === "") return "";
    if (k === "n0" || k === "n2" || k === "n3") {
      var n = num(v); if (n === null) return String(v);
      var d = k === "n0" ? 0 : k === "n2" ? 2 : 3;
      return n.toLocaleString("en-IN", { minimumFractionDigits: k === "n3" ? 0 : d, maximumFractionDigits: d });
    }
    if (k === "d") { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v)); return m ? m[3] + "-" + m[2] + "-" + m[1] : String(v); }
    return String(v);
  }
  var BLANK = "(Blanks)";
  function fkey(v, k) { var s = fmt(v, k); return s === "" ? BLANK : s; }   // the value as the filter list shows it
  // 02-Dec-2026: PO qty / fabric qty / PO value = final SAP POs (51 series) only, same as the 3 one-liner pages;
  // PRE-PO = buying-portal pre-PO rows with no 51 PO yet, totalled separately (PRE-PO NO. count here, PRE_QTY / PRE_FAB_QTY / PRE_VALUE in the strip)
  var PO_ONLY = { PO_QTY: 1, PO_FAB_QTY: 1, PO_VALUE: 1 };
  function isPre(r) { return !r.PO_NO && num(r.PO_QTY) !== null; }
  function totals(rows) {
    var out = {};
    Object.keys(TOT).forEach(function (f) {
      if (TOT[f] === "sum") { var t = 0, any = false; rows.forEach(function (r) { if (PO_ONLY[f] && !r.PO_NO) return; var n = num(r[f]); if (n !== null) { t += n; any = true; } }); out[f] = any ? t : null; }
      else { var s = {}; rows.forEach(function (r) { if (f === "PO_PRE_PO_NO" && !isPre(r)) return; var v = r[f]; if (v !== null && v !== undefined && v !== "") s[v] = 1; }); out[f] = Object.keys(s).length; }
    });
    ["PO_QTY", "PO_FAB_QTY", "PO_VALUE"].forEach(function (f) { var t = 0; rows.forEach(function (r) { if (isPre(r)) { var n = num(r[f]); if (n !== null) t += n; } }); out["PRE_" + f.slice(3)] = t; });
    return out;
  }
  function totText(f, v) { if (v === null || v === undefined) return ""; return TOT[f] === "sum" ? fmt(v, BYF[f].k === "n0" ? "n0" : "n2") : Number(v).toLocaleString("en-IN"); }

  // ── widths (px), remembered per browser ──
  function loadW() { try { return JSON.parse(localStorage.getItem(LSW) || "{}") || {}; } catch (e) { return {}; } }
  function saveW(w) { try { localStorage.setItem(LSW, JSON.stringify(w)); } catch (e) { /* private mode */ } }
  function defW(c) { return c.div ? 8 : Math.max(46, Math.round(c.w * 7.2)); }

  // ── Excel (.xlsx): stored zip, styles, merges, the Excel's layout from B3, totals in row 4 ──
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
  // styles: 0 default, 1 band, 2 peach, 3 heading, 4 yellow, 5 text, 6 num 2dp, 7 num 3dp, 8 whole, 9 date, 10 link, 11 peach number bold, 12 peach text bold
  var STYLES = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
    '<numFmts count="3"><numFmt numFmtId="164" formatCode="dd-mm-yyyy"/><numFmt numFmtId="165" formatCode="#,##0.00"/><numFmt numFmtId="166" formatCode="0.000"/></numFmts>' +
    '<fonts count="3"><font><sz val="8"/><name val="Calibri"/></font><font><b/><sz val="8"/><name val="Calibri"/></font><font><u/><sz val="8"/><color rgb="FF0563C1"/><name val="Calibri"/></font></fonts>' +
    '<fills count="5"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFD9E1F2"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFCE4D6"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFFFF00"/><bgColor indexed="64"/></patternFill></fill></fills>' +
    '<borders count="2"><border/><border><left style="thin"><color auto="1"/></left><right style="thin"><color auto="1"/></right><top style="thin"><color auto="1"/></top><bottom style="thin"><color auto="1"/></bottom></border></borders>' +
    '<cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="13">' +
    '<xf/>' +
    '<xf fontId="0" fillId="2" borderId="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="center"/></xf>' +
    '<xf fontId="0" fillId="3" borderId="1" applyFill="1" applyBorder="1"/>' +
    '<xf fontId="0" borderId="1" applyBorder="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>' +
    '<xf fontId="0" fillId="4" borderId="1" applyFill="1" applyBorder="1"/>' +
    '<xf fontId="0" borderId="1" applyBorder="1"/>' +
    '<xf fontId="0" numFmtId="165" borderId="1" applyNumberFormat="1" applyBorder="1"/>' +
    '<xf fontId="0" numFmtId="166" borderId="1" applyNumberFormat="1" applyBorder="1"/>' +
    '<xf fontId="0" numFmtId="3" borderId="1" applyNumberFormat="1" applyBorder="1"/>' +
    '<xf fontId="0" numFmtId="164" borderId="1" applyNumberFormat="1" applyBorder="1"><alignment horizontal="center"/></xf>' +
    '<xf fontId="2" borderId="1" applyFont="1" applyBorder="1"><alignment horizontal="center"/></xf>' +
    '<xf fontId="1" fillId="3" numFmtId="3" borderId="1" applyFont="1" applyFill="1" applyNumberFormat="1" applyBorder="1"/>' +
    '<xf fontId="1" fillId="3" borderId="1" applyFont="1" applyFill="1" applyBorder="1"/>' +
    '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>';
  function xcell(ref, v, k) {
    if (k === "div") return '<c r="' + ref + '" s="4"/>';
    if (v === null || v === undefined || v === "") return '<c r="' + ref + '" s="5"/>';
    if (k === "n0" || k === "n2" || k === "n3") { var n = num(v); if (n !== null) return '<c r="' + ref + '" s="' + (k === "n0" ? 8 : k === "n2" ? 6 : 7) + '"><v>' + n + "</v></c>"; }
    if (k === "d") { var d = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v)); if (d) return '<c r="' + ref + '" s="9"><v>' + (Date.UTC(+d[1], +d[2] - 1, +d[3]) / 86400000 + 25569) + "</v></c>"; }
    // 08-Dec-2026 security: the photo HYPERLINK formula only for http(s) URLs; anything else goes in as plain text
    if (k === "u" && /^https?:\/\//i.test(String(v))) return '<c r="' + ref + '" s="10" t="str"><f>HYPERLINK("' + esc(String(v).replace(/"/g, '""')) + '","Photo")</f><v>Photo</v></c>';
    return '<c r="' + ref + '" s="5" t="inlineStr"><is><t xml:space="preserve">' + esc(v) + "</t></is></c>";
  }
  function xlsx(rows, W, H) {
    var BANDS = visBands(H || {}), COLS = colsOf(BANDS);   // only the columns shown on screen
    var enc = new TextEncoder(), x = [], C0 = 1, R0 = 3, merges = [], tt = totals(rows);   // column B, row 3 (as the original)
    var last = colName(C0 + COLS.length - 1);
    x.push('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">');
    x.push('<sheetViews><sheetView workbookViewId="0" zoomScale="100"><pane xSplit="' + (C0 + 1) + '" ySplit="' + (R0 + 2) + '" topLeftCell="' + colName(C0 + 1) + (R0 + 3) + '" activePane="bottomRight" state="frozen"/></sheetView></sheetViews>');
    x.push('<sheetFormatPr defaultRowHeight="12"/><cols><col min="1" max="1" width="3" customWidth="1"/>');
    COLS.forEach(function (c, i) {
      var w = c.div ? 1.14 : (W && W[c.f] ? Math.round(W[c.f] / 7.2 * 10) / 10 : c.w);
      x.push('<col min="' + (C0 + i + 1) + '" max="' + (C0 + i + 1) + '" width="' + w + '" customWidth="1"/>');
    });
    x.push("</cols><sheetData>");
    var rB = ['<row r="' + R0 + '">'], rP = ['<row r="' + (R0 + 1) + '">'], rH = ['<row r="' + (R0 + 2) + '" ht="24" customHeight="1">'], ci = C0, firstTot = true;
    BANDS.forEach(function (b) {
      if (b === "|") { var ref = colName(ci); rB.push('<c r="' + ref + R0 + '" s="4"/>'); rP.push('<c r="' + ref + (R0 + 1) + '" s="4"/>'); rH.push('<c r="' + ref + (R0 + 2) + '" s="4"/>'); ci++; return; }
      var a = ci, z = ci + b.cols.length - 1;
      for (var k = a; k <= z; k++) {
        var f = b.cols[k - a][0], rp = colName(k) + (R0 + 1);
        rB.push('<c r="' + colName(k) + R0 + '" s="1"' + (k === a && b.t ? ' t="inlineStr"><is><t>' + esc(b.t) + '</t></is></c>' : "/>"));
        if (TOT[f] && tt[f] !== null && tt[f] !== undefined) rP.push('<c r="' + rp + '" s="11"><v>' + tt[f] + "</v></c>");
        else if (firstTot) { firstTot = false; rP.push('<c r="' + rp + '" s="12" t="inlineStr"><is><t>TOTAL</t></is></c>'); }   // first column without a total, as on screen
        else rP.push('<c r="' + rp + '" s="2"/>');
        rH.push('<c r="' + colName(k) + (R0 + 2) + '" s="3" t="inlineStr"><is><t>' + esc(b.cols[k - a][1]) + "</t></is></c>");
      }
      if (z > a) merges.push(colName(a) + R0 + ":" + colName(z) + R0);
      ci = z + 1;
    });
    x.push(rB.join("") + "</row>", rP.join("") + "</row>", rH.join("") + "</row>");
    rows.forEach(function (r, j) {
      var rn = R0 + 3 + j; x.push('<row r="' + rn + '">');
      COLS.forEach(function (c, i) { x.push(xcell(colName(C0 + i) + rn, c.div ? null : r[c.f], c.div ? "div" : c.k)); });
      x.push("</row>");
    });
    x.push("</sheetData>");
    x.push('<autoFilter ref="' + colName(C0) + (R0 + 2) + ":" + last + (R0 + 2 + rows.length) + '"/>');
    x.push('<mergeCells count="' + merges.length + '">' + merges.map(function (m) { return '<mergeCell ref="' + m + '"/>'; }).join("") + "</mergeCells>");
    x.push('<pageSetup orientation="landscape"/></worksheet>');
    var F = function (name, s) { return { name: name, data: enc.encode(s) }; }, H = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
    return zip([
      F("[Content_Types].xml", H + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'),
      F("_rels/.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'),
      F("xl/workbook.xml", H + '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets><definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">Sheet1!$' + colName(C0) + "$" + (R0 + 2) + ":$" + last + "$" + (R0 + 2 + rows.length) + "</definedName></definedNames></workbook>"),
      F("xl/_rels/workbook.xml.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'),
      F("xl/styles.xml", STYLES),
      F("xl/worksheets/sheet1.xml", x.join(""))]);
  }

  // ── data ──
  function rowsOf(b) { var d = b && b.data !== undefined ? b.data : b; return Array.isArray(d) ? d : (d && (d.rows || d.items)) || []; }
  function pagesOf(b) { var m = (b && b.meta) || (b && b.data && !Array.isArray(b.data) && b.data.meta) || b || {}; return m.pages || 1; }
  function qs(o) { return Object.keys(o).filter(function (k) { return o[k] !== "" && o[k] != null; }).map(function (k) { return k + "=" + encodeURIComponent(o[k]); }).join("&"); }
  // 03-Dec-2026 (user: new view columns must show without anyone clicking anything): the rows API only returns the
  // master's known columns. If the master does not list every page column yet, the page asks Pulse to re-read the view
  // (Admin "Read from Snowflake" - works only for users with masters.manage; others get a quiet 403 and the page goes on).
  // Rows are read with an always-true filter ROW_NO > -<number of master columns>: the rows cache key holds the filter, so
  // each column set of the master gets its own key and rows cached before a re-read (fewer columns) are never served.
  var NEED = []; BANDS.forEach(function (b) { if (b !== "|") b.cols.forEach(function (c) { if (c[4]) NEED.push(c[0]); }); });
  function ensureCols() {
    var names = function (b) { return (((b && b.data) || {}).columns || []).map(function (c) { return c.name; }); };
    return M.get(API).then(function (b) {
      var n = names(b);
      if (NEED.every(function (f) { return n.indexOf(f) >= 0; })) return n.length;
      return M.post("/api/v1/admin/masters/" + CODE + "/profile", {})
        .then(function () { return M.get(API); }, function () { return b; })
        .then(function (b2) { return names(b2).length; }, function () { return n.length; });
    }, function () { return 0; });
  }
  function loadAll(progress) {
    return ensureCols().then(function (nc) { return loadRows(progress, nc); });
  }
  function loadRows(progress, nc) {
    var f = nc ? JSON.stringify([{ col: "ROW_NO", op: "gt", value: String(-nc) }]) : "";
    var url = function (p) { return API + "/rows?" + qs({ page: p, size: SIZE, sort: "ROW_NO", dir: "asc", filters: f }); };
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

  M.page("pd-nomfab", {
    render: function (ctx) {
      css();
      var all = [], view = [], filters = {}, q = "", page = 1, W = loadW(), pop = null, H = {};
      try { H = JSON.parse(localStorage.getItem(LSH) || "{}") || {}; } catch (e) { H = {}; }
      function saveH() { try { localStorage.setItem(LSH, JSON.stringify(H)); } catch (e) { /* private mode */ } }
      var colB = el("button", { type: "button", "class": "btn sm", text: "☰ Columns", title: "Show / hide columns" });
      var totBar = el("div", { "class": "nf-tot" });
      var search = el("input", { type: "search", "class": "input", placeholder: "Search fabric / FG / vendor / PO…", "aria-label": "Search" });
      var prev = el("button", { type: "button", "class": "btn sm", text: "‹ Prev" }), next = el("button", { type: "button", "class": "btn sm", text: "Next ›" });
      var info = el("span", { "class": "muted" }), clr = el("button", { type: "button", "class": "btn sm hidden", text: "Clear all filters" });
      var fitB = el("button", { type: "button", "class": "btn sm", text: "Reset widths", title: "Put every column back to its standard width" });
      var xl = el("button", { type: "button", "class": "btn primary sm", text: "⭳ Download Excel" });
      var box = el("div", { "class": "nf-wrap" });
      M.setHeader({ title: "NOMINATED FABRIC TO PO CREATION", sub: "TYPE = the FG article's type in Article Creation (fabric vendor NOMINATED = FABRIC NOMINATED, STYLE-NOMINATED = STYLE NOMINATED, NON-NOMINATED = NON NOMINATED); a fabric created in Article Creation with no FG yet = FABRIC NOMINATED · COSTING BY V2 = ACT-V2 · POs from the buying portal · refreshed 11:00 and 16:00 IST · drag a heading edge to resize, ▾ to filter, ☰ Columns to hide",
        actions: [], tiles: [], crumbs: [{ label: "B&M › Product Development", href: "/" }, { label: "Nominated Fabric to PO", href: "/mis/pd-nomfab" }] });
      ctx.main.appendChild(el("div", { "class": "card nf-card" }, el("div", { "class": "card-b" }, [el("div", { "class": "nf-bar" }, [search, prev, next, info, clr, el("span", { style: { flex: "1" } }), colB, fitB, xl]), totBar, box])));
      ctx.onLeave(function () { closePop(); });

      function apply() {
        var ql = q.toLowerCase(), fs = Object.keys(filters);
        view = all.filter(function (r) {
          for (var i = 0; i < fs.length; i++) { var c = BYF[fs[i]]; if (!filters[fs[i]].has(fkey(r[fs[i]], c.k))) return false; }
          if (!ql) return true;
          for (var f in BYF) { var v = r[f]; if (v !== null && v !== undefined && String(v).toLowerCase().indexOf(ql) >= 0) return true; }
          return false;
        });
        var pages = Math.max(1, Math.ceil(view.length / PAGE_ROWS));
        if (page > pages) page = pages;
        clr.classList.toggle("hidden", !fs.length && !q);
        draw();
      }

      function draw() {
        var keepL = box.scrollLeft, keepT = box.scrollTop;
        var pages = Math.max(1, Math.ceil(view.length / PAGE_ROWS));
        info.textContent = view.length.toLocaleString("en-IN") + (view.length !== all.length ? " of " + all.length.toLocaleString("en-IN") : "") + " rows · page " + page + " of " + pages;
        prev.disabled = page <= 1; next.disabled = page >= pages;
        var tt = totals(view), cg = el("colgroup"), tw = 0, BANDS = visBands(H), COLS = colsOf(BANDS);
        // totals strip above the grid (always visible)
        M.clear(totBar).appendChild(el("span", { "class": "t", text: "TOTAL" + (view.length !== all.length ? " (filtered)" : "") }));
        [["FAB_ART_NO", "Fabrics"], ["FG_ART_NO", "FG articles"], ["BODY_NO", "Bodies"], ["PO_NO", "POs"], ["PO_QTY", "PO qty"], ["PO_FAB_QTY", "Fabric qty"], ["PO_VALUE", "PO value (Rs)"]].forEach(function (x) {
          totBar.appendChild(el("span", { title: PO_ONLY[x[0]] ? "final SAP POs (51 series) only" : "" }, [x[1] + ": ", el("b", { text: totText(x[0], tt[x[0]]) || "0" })]));
        });
        [["PO_PRE_PO_NO", "Pre-POs", null], ["PRE_QTY", "Pre-PO qty", "n0"], ["PRE_FAB_QTY", "Pre-PO fabric qty", "n2"], ["PRE_VALUE", "Pre-PO value (Rs)", "n2"]].forEach(function (x) {
          var v = tt[x[0]], txt = x[2] ? (fmt(v, x[2]) || "0") : Number(v || 0).toLocaleString("en-IN");
          totBar.appendChild(el("span", { title: "buying-portal pre-POs with no final 51 PO yet" }, [x[1] + ": ", el("b", { text: txt })]));
        });
        totBar.appendChild(el("span", {}, ["Rows: ", el("b", { text: view.length.toLocaleString("en-IN") })]));
        COLS.forEach(function (c) { var w = c.div ? 8 : (W[c.f] || defW(c)); tw += w; cg.appendChild(el("col", { style: { width: w + "px" } })); });
        var trB = el("tr", { "class": "b" }), trP = el("tr", { "class": "p" }), trH = el("tr", { "class": "h" }), ci = 0, labelled = false;
        BANDS.forEach(function (b) {
          if (b === "|") { trB.appendChild(el("th", { "class": "dv", rowSpan: 3 })); ci++; return; }
          trB.appendChild(el("th", { colSpan: b.cols.length, text: b.t }));
          b.cols.forEach(function (cc) {
            var f = cc[0], idx = ci++;
            var tv = TOT[f] ? totText(f, tt[f]) : "";
            if (!tv && !labelled) { trP.appendChild(el("th", { "class": "lbl", text: "TOTAL" })); labelled = true; }
            else trP.appendChild(el("th", { text: tv, title: f === "PO_PRE_PO_NO" ? "pre-POs with no final 51 PO yet" : PO_ONLY[f] ? "sum of final SAP POs (51 series) only - pre-PO totals are in the strip above" : TOT[f] === "cnt" ? "number of different values" : (TOT[f] ? "sum" : "") }));
            var fb = el("button", { type: "button", "class": "fb" + (filters[f] ? " on" : ""), title: filters[f] ? "Filtered - click to change" : "Filter", text: "▾" });
            fb.addEventListener("click", function (e) { e.stopPropagation(); openPop(f, fb); });
            var rz = el("div", { "class": "rz", title: "Drag to resize" });
            rz.addEventListener("mousedown", function (e) { startResize(e, idx, f, rz); });
            rz.addEventListener("dblclick", function () { delete W[f]; saveW(W); draw(); });
            var gk = ANCHOR[f], gb = null;
            if (gk) {   // + / − opens or closes the column group after this heading
              gb = el("button", { type: "button", "class": "gb", text: OPEN[gk] ? "−" : "+", title: (OPEN[gk] ? "Hide " : "Show ") + GROUPS[gk].title });
              gb.addEventListener("click", function (e) { e.stopPropagation(); toggleGroup(gk); draw(); });
            }
            trH.appendChild(el("th", gb ? { title: cc[1], "class": "ga" } : { title: cc[1] }, gb ? [el("span", { text: cc[1] }), fb, gb, rz] : [el("span", { text: cc[1] }), fb, rz]));
          });
        });
        var tb = el("tbody"), from = (page - 1) * PAGE_ROWS, rows = view.slice(from, from + PAGE_ROWS);
        rows.forEach(function (r) {
          var tr = el("tr");
          COLS.forEach(function (c) {
            if (c.div) { tr.appendChild(el("td", { "class": "dv" })); return; }
            var v = r[c.f];
            // 08-Dec-2026 security: the photo link only for http(s) / same-site URLs (no javascript:/data:)
            if (c.k === "u") { tr.appendChild(el("td", { "class": "c" }, v && /^(https?:\/\/|\/(?!\/))/i.test(String(v)) ? el("a", { href: v, target: "_blank", rel: "noopener noreferrer", text: "Photo" }) : null)); return; }
            var t = fmt(v, c.k);
            tr.appendChild(el("td", { "class": c.k === "t" ? "" : (c.k === "d" ? "c" : "n"), text: t, title: c.k === "t" && t.length > 12 ? t : null }));
          });
          tb.appendChild(tr);
        });
        if (!rows.length) tb.appendChild(el("tr", {}, el("td", { colSpan: COLS.length, text: "No rows match the filters.", style: { padding: "10px" } })));
        var t = el("table", { "class": "nf", style: { width: tw + "px" } }, [cg, el("thead", {}, [trB, trP, trH]), tb]);
        M.clear(box).appendChild(t);
        pinHead(t); requestAnimationFrame(function () { pinHead(t); });
        box.scrollLeft = keepL; box.scrollTop = keepT;
      }

      // 23-Nov-2026: pin the 3 heading rows at their REAL heights (fixed 25/48px tops let the rows overlap, left a gap and
      // showed scrolled rows through it). Each row's top = sum of the measured heights above it, rounded down (never a gap).
      function pinHead(t) {
        if (!t || !t.tHead) return;
        var top = 0;
        Array.prototype.forEach.call(t.tHead.rows, function (tr, i) {
          Array.prototype.forEach.call(tr.cells, function (th) { if (i === 0 || th.rowSpan === 1) { th.style.top = Math.floor(top) + "px"; th.style.zIndex = String(5 - i); } });
          top += tr.getBoundingClientRect().height;
        });
      }

      // ── column resize (drag the heading's right edge; double-click = standard width) ──
      function startResize(e, idx, f, rz) {
        e.preventDefault(); e.stopPropagation();
        var t = box.querySelector("table.nf"), col = t.querySelectorAll("col")[idx], x0 = e.clientX, w0 = col.getBoundingClientRect().width, tw0 = t.getBoundingClientRect().width;
        rz.classList.add("on");
        function mv(ev) { var w = Math.max(28, Math.round(w0 + ev.clientX - x0)); col.style.width = w + "px"; t.style.width = (tw0 + w - w0) + "px"; W[f] = w; }
        function up() { document.removeEventListener("mousemove", mv); document.removeEventListener("mouseup", up); rz.classList.remove("on"); saveW(W); }
        document.addEventListener("mousemove", mv); document.addEventListener("mouseup", up);
      }

      // ── Excel-style filter list ──
      function closePop() { if (pop) { pop.remove(); pop = null; document.removeEventListener("mousedown", outside, true); } }
      function outside(e) { if (pop && !pop.contains(e.target)) closePop(); }
      function openPop(f, btn) {
        closePop();
        var c = BYF[f], others = Object.keys(filters).filter(function (k) { return k !== f; }), counts = {};
        all.forEach(function (r) {
          for (var i = 0; i < others.length; i++) if (!filters[others[i]].has(fkey(r[others[i]], BYF[others[i]].k))) return;
          var k = fkey(r[f], c.k); counts[k] = (counts[k] || 0) + 1;
        });
        var keys = Object.keys(counts).sort(function (a, b) {
          if (a === BLANK) return 1; if (b === BLANK) return -1;
          if (c.k === "n0" || c.k === "n2" || c.k === "n3") return (num(a) || 0) - (num(b) || 0);
          if (c.k === "d") { var p = function (s) { return s.split("-").reverse().join(""); }; return p(a) < p(b) ? -1 : 1; }
          return a.localeCompare(b, undefined, { numeric: true });
        });
        var cur = filters[f], sel = {}; keys.forEach(function (k) { sel[k] = cur ? cur.has(k) : true; });
        var sch = el("input", { type: "search", placeholder: "Search " + c.h + "…" }), lst = el("div", { "class": "lst" });
        var allBox = el("input", { type: "checkbox" }), MAXL = 2000;
        function shown() { var s = sch.value.trim().toLowerCase(); return keys.filter(function (k) { return !s || k.toLowerCase().indexOf(s) >= 0; }); }
        function paint() {
          M.clear(lst); var sh = shown();
          allBox.checked = sh.length > 0 && sh.every(function (k) { return sel[k]; });
          sh.slice(0, MAXL).forEach(function (k) {
            var cb = el("input", { type: "checkbox" }); cb.checked = !!sel[k];
            cb.addEventListener("change", function () { sel[k] = cb.checked; allBox.checked = shown().every(function (x) { return sel[x]; }); });
            lst.appendChild(el("label", {}, [cb, el("span", { text: k + "  (" + counts[k].toLocaleString("en-IN") + ")" })]));
          });
          if (sh.length > MAXL) lst.appendChild(el("div", { "class": "muted", text: (sh.length - MAXL).toLocaleString("en-IN") + " more - type to narrow the list" }));
          if (!sh.length) lst.appendChild(el("div", { "class": "muted", text: "No values" }));
        }
        allBox.addEventListener("change", function () { shown().forEach(function (k) { sel[k] = allBox.checked; }); paint(); });
        sch.addEventListener("input", paint);
        var ok = el("button", { type: "button", "class": "btn primary sm", text: "OK" }), cl = el("button", { type: "button", "class": "btn sm", text: "Clear filter" }), cn = el("button", { type: "button", "class": "btn sm", text: "Cancel" });
        ok.addEventListener("click", function () {
          var s = sch.value.trim(), pick = keys.filter(function (k) { return sel[k] && (!s || k.toLowerCase().indexOf(s.toLowerCase()) >= 0); });
          if (pick.length === keys.length) delete filters[f]; else filters[f] = new Set(pick);
          closePop(); page = 1; apply();
        });
        cl.addEventListener("click", function () { delete filters[f]; closePop(); page = 1; apply(); });
        cn.addEventListener("click", closePop);
        pop = el("div", { "class": "nf-pop" }, [el("div", { "class": "hd", text: c.h + " - " + keys.length.toLocaleString("en-IN") + " values" }), sch,
          el("label", {}, [allBox, el("span", { text: "(Select all" + (sch.value ? " shown" : "") + ")" })]), lst, el("div", { "class": "ft" }, [cl, cn, ok])]);
        document.body.appendChild(pop);
        var r = btn.getBoundingClientRect(), left = Math.min(window.innerWidth - 300, Math.max(4, r.right - 290));
        pop.style.left = left + "px"; pop.style.top = Math.min(window.innerHeight - 420, r.bottom + 4) + "px";
        paint(); sch.focus();
        setTimeout(function () { document.addEventListener("mousedown", outside, true); }, 0);
      }

      // ── Columns box: tick = shown; grouped by band; remembered per browser; also applies to Download Excel ──
      function openCols() {
        closePop();
        var lst = el("div", { "class": "lst" }), boxes = [];
        BANDS.forEach(function (b) {
          if (b === "|") return;
          lst.appendChild(el("div", { "class": "grp", text: b.t || "COSTING BY V2 (FAB CON)" }));
          b.cols.forEach(function (c) {
            if (c[4]) return;   // grouped columns are opened / closed with their + button
            var cb = el("input", { type: "checkbox" }); cb.checked = !H[c[0]]; boxes.push([c[0], cb]);
            lst.appendChild(el("label", {}, [cb, el("span", { text: c[1] })]));
          });
        });
        var showAll = el("button", { type: "button", "class": "btn sm", text: "Show all" }), ok = el("button", { type: "button", "class": "btn primary sm", text: "OK" }), cn = el("button", { type: "button", "class": "btn sm", text: "Cancel" });
        showAll.addEventListener("click", function () { boxes.forEach(function (x) { x[1].checked = true; }); });
        ok.addEventListener("click", function () {
          var nh = {}; boxes.forEach(function (x) { if (!x[1].checked) nh[x[0]] = 1; });
          if (boxes.every(function (x) { return nh[x[0]]; })) { M.toast && M.toast("Keep at least one column", "bad"); return; }
          H = nh; saveH(); closePop(); draw();
        });
        cn.addEventListener("click", closePop);
        pop = el("div", { "class": "nf-pop" }, [el("div", { "class": "hd", text: "Show / hide columns" }), lst, el("div", { "class": "ft" }, [showAll, cn, ok])]);
        document.body.appendChild(pop);
        var r = colB.getBoundingClientRect();
        pop.style.left = Math.min(window.innerWidth - 300, Math.max(4, r.right - 290)) + "px"; pop.style.top = (r.bottom + 4) + "px";
        setTimeout(function () { document.addEventListener("mousedown", outside, true); }, 0);
      }
      colB.addEventListener("click", function (e) { e.stopPropagation(); openCols(); });

      var t0 = null;
      search.addEventListener("input", function () { clearTimeout(t0); t0 = setTimeout(function () { q = search.value.trim(); page = 1; apply(); }, 300); });
      prev.addEventListener("click", function () { if (page > 1) { page--; draw(); box.scrollTop = 0; } });
      next.addEventListener("click", function () { if (page < Math.ceil(view.length / PAGE_ROWS)) { page++; draw(); box.scrollTop = 0; } });
      clr.addEventListener("click", function () { filters = {}; q = ""; search.value = ""; page = 1; apply(); });
      fitB.addEventListener("click", function () { W = {}; saveW(W); draw(); });
      xl.addEventListener("click", function () {
        if (!all.length) return;
        M.action(xl, "Preparing…", function () {
          var d = new Date(), nm = "NOMINATED FABRIC TO PO CREAT-DASHBOARD " + String(d.getDate()).padStart(2, "0") + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + d.getFullYear() + ".xlsx";
          var a = el("a", { href: URL.createObjectURL(xlsx(view, W, H)), download: nm }); document.body.appendChild(a); a.click();
          setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 5000);
          return view.length;
        }, function (n) { return "Downloaded " + Number(n).toLocaleString("en-IN") + " rows"; });
      });

      M.clear(box).appendChild(el("div", { "class": "muted", style: { padding: "14px" }, html: '<span class="spin"></span> Loading rows…' }));
      return loadAll(function (n) { if (ctx.alive()) box.firstChild && (box.firstChild.innerHTML = '<span class="spin"></span> Loading rows… ' + n.toLocaleString("en-IN")); })
        .then(function (rows) { if (!ctx.alive()) return; all = rows.map(derive); apply(); },
              function (e) { if (ctx.alive()) M.clear(box).appendChild(el("div", { "class": "notice bad", text: e.message })); });
    }
  });
})();
