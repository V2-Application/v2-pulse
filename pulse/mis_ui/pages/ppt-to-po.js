// PPT TO PO REPORT (B&M > PPT TO PO) - MIS page, link-only (no sidebar tab). PENDING / DONE / ALL in the Excel column order, coloured ageing, filters, hide / move / resize columns, Excel download. Data: master bm-ppt-to-po (PULSE.V_MST_PPT_TO_PO). 26-Nov-2026 piyush.
// 07-Dec-2026 piyush: + tab DETAILS = VENDOR PPT TO PRESENTATION sheet (Desktop "PRESENTATION  CMP COST FORMAT.xlsx"), filled in by users
// like Excel: type in a cell (saved at once, one sheet shared by everyone), drag the row number to move a row, x to delete it, filters /
// columns / Excel as on the other tabs. Rows: /api/v1/ppt-cost (Postgres ops.ppt_cost_row, pulse/modules/ppt_cost.py).
// TOT. CUT TO PACK COST = CUT + ST + IR + FIN, worked out on the page.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, CFG = {
  id: "ppt-to-po", title: "PPT TO PO REPORT", file: "PPT TO PO REPORT", refreshed: "LAST_REFRESHED",
  sub: "Vendor presentations from the buying portal routing (B&M) · PENDING / DONE / ALL · Lot ageing = days since PPT received (green <= 7, amber 8-15, red > 15) · Process ageing = days at the current step (green <= 3, amber 4-7, red > 7) · drag a heading to move it, its edge to resize, ▾ to filter, ☰ to hide columns",
  searchHint: "Search PPT / vendor / category / status / PO…",
  rowsFor: function (t, all) {
    if (t.sheet) return all;
    var r = all.filter(function (x) { return t.status ? x.STATUS === t.status : true; });
    var s = t.sort;
    return r.sort(function (a, b) { var va = a[s.f], vb = b[s.f]; if (va == null || va === "") return 1; if (vb == null || vb === "") return -1; var na = Number(va), nb = Number(vb); var c = isFinite(na) && isFinite(nb) && s.num ? na - nb : String(va).localeCompare(String(vb)); return s.dir === "desc" ? -c : c; });
  },
  tabs: (function () {
    var LOT = { good: "down", at: [7, 15] }, PR = { good: "down", at: [3, 7] };
    var C = {
      STATUS: ["STATUS", "t", 12], PPT_NUMBER: ["PPT Number", "t", 18, "count"], PPT_TYPE: ["PPT Type", "t", 9], VENDOR_CODE: ["Vendor Code", "t", 11], VENDOR_NAME: ["Vendor Name", "t", 26],
      DIVISION: ["Division", "t", 9], SUB_DIVISION: ["Sub Division", "t", 10], MAJOR_CATEGORY: ["Major Category", "t", 18], PPT_REC_DATE: ["PPT Rec. Date", "t", 12],
      LAST_DONE: ["Last Done", "t", 22], CURRENT_STATUS: ["Current Status", "t", 24], STEPS_DONE: ["Steps Done", "t", 8], LOT_AGEING_DAYS: ["Lot Ageing (days)", "n", 9, null, LOT],
      PROCESS_AGEING_DAYS: ["Process Ageing (days)", "n", 10, null, PR], LAST_UPDATE: ["Last Update", "t", 14], GAP: ["GAP", "t", 16], ATR: ["ATR", "t", 16],
      PO_OFFICER: ["PO OFFICER/ SUB DIV", "t", 18], PO_NUMBER: ["PO NUMBER", "t", 14], PO_DATE: ["PO DATE", "d", 11] };
    var mk = function (fs) { return fs.map(function (f) { var c = C[f]; return { f: f, h: c[0], k: c[1], w: c[2], tot: c[3] || null, rule: c[4] || null }; }); };
    var BASE = ["PPT_NUMBER", "PPT_TYPE", "VENDOR_CODE", "VENDOR_NAME", "DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY", "PPT_REC_DATE", "LAST_DONE", "CURRENT_STATUS", "STEPS_DONE", "LOT_AGEING_DAYS", "PROCESS_AGEING_DAYS", "LAST_UPDATE"];
    return [
      { id: "pending", label: "PENDING", status: "PENDING", sort: { f: "PROCESS_AGEING_DAYS", dir: "desc", num: true }, cols: mk(BASE.concat(["GAP", "ATR", "PO_OFFICER"])) },
      { id: "done", label: "DONE", status: "DONE", sort: { f: "PO_DATE", dir: "desc" }, cols: mk(["PPT_NUMBER", "PPT_TYPE", "VENDOR_CODE", "VENDOR_NAME", "DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY", "PPT_REC_DATE", "CURRENT_STATUS", "LOT_AGEING_DAYS", "LAST_UPDATE", "PO_NUMBER", "PO_DATE"]) },
      { id: "all", label: "ALL", status: null, sort: { f: "PPT_NUMBER", dir: "desc" }, cols: mk(["STATUS"].concat(BASE, ["GAP", "ATR", "PO_OFFICER", "PO_NUMBER", "PO_DATE"])) },
      { id: "details", label: "DETAILS", sheet: true, title: "VENDOR PPT TO PRESENTATION", cols: [
        ["REC_DT", "REC DT", "d", 12], ["VENDOR_NAME", "VENDOR NAME", "t", 26], ["DIV", "DIV", "t", 9], ["SUB_DIV", "SUB DIV", "t", 10], ["MAJ_CAT", "MAJ CAT", "t", 16],
        ["CUT_COST", "CUT. COST", "n2", 10, "sum"], ["ST_COST", "ST. COST", "n2", 10, "sum"], ["IR_COST", "IR . COST", "n2", 10, "sum"], ["FIN_COST", "FIN. COST", "n2", 10, "sum"],
        ["TOT_COST", "TOT. CUT TO PACK COST", "n2", 13, "sum", true], ["PASS_DT", "PASS DT", "d", 12], ["PPT_NO", "PPT NO", "t", 16, "count"], ["PHOTO", "PHOTO", "u", 16],
        ["REMARKS", "REMARKS", "t", 30]
      ].map(function (c) { return { f: c[0], h: c[1], k: c[2], w: c[3], tot: c[4] || null, rule: null, ed: !c[5] }; }) }];
  })()
};
  var API = "/api/v1/masters/bm-ppt-to-po", SIZE = 500, PAR = 4, LS = "mis." + CFG.id + ".";
  var SAPI = "/api/v1/ppt-cost/rows", COSTS = ["CUT_COST", "ST_COST", "IR_COST", "FIN_COST"];
  var HEAD = "#DDEBF7", TOT = "#FCE4D6", CLR = { ok: ["#C6EFCE", "#006100"], warn: ["#FFEB9C", "#9C5700"], bad: ["#FFC7CE", "#9C0006"] };

  // ── colour rule: {good:'down', at:[a,b]} -> ok / warn / bad (same as the V2Pulse report rules) ──
  function rate(v, r) {
    if (!r || v === null || v === undefined || v === "") return null;
    var n = Number(v); if (!isFinite(n)) return null;
    var a = r.at.slice().sort(function (x, y) { return x - y; }), lo = a[0], hi = a[a.length - 1];
    return n <= lo ? "ok" : (a.length > 1 && n <= hi ? "warn" : "bad");
  }
  function num(v) { if (v === null || v === undefined || v === "") return null; var n = Number(v); return isFinite(n) ? n : null; }
  function fmt(v, k) {
    if (v === null || v === undefined || v === "") return "";
    if (k === "n" || k === "n2") { var n = num(v); return n === null ? String(v) : n.toLocaleString("en-IN", { maximumFractionDigits: k === "n2" ? 2 : 0 }); }
    if (k === "d") { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v)); return m ? m[3] + "-" + m[2] + "-" + m[1] : String(v); }
    return String(v);
  }
  function ls(k, v) { try { if (v === undefined) return JSON.parse(localStorage.getItem(LS + k) || "null"); localStorage.setItem(LS + k, JSON.stringify(v)); } catch (e) { return null; } return null; }

  function css() {
    if (document.getElementById("pp-css")) return;
    var s = document.createElement("style"); s.id = "pp-css";
    s.textContent = [
      ".pp-card .card-b{padding:8px 10px}",
      ".pp-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 8px}",
      ".pp-bar input[type=search]{min-width:240px}",
      ".pp-tabs{display:inline-flex;border:1px solid #9aa4b2;border-radius:4px;overflow:hidden}",
      ".pp-tabs button{border:0;background:#fff;color:#111;padding:4px 14px;font-weight:600;cursor:pointer}",
      ".pp-tabs button.on{background:" + HEAD + ";color:#000}",
      ".pp-wrap{overflow:auto;height:calc(100vh - 190px);min-height:360px;background:#fff;border:1px solid var(--border,#d0d7e2)}",
      "table.pp{border-collapse:separate;border-spacing:0;table-layout:fixed;font-family:Calibri,Carlito,'Segoe UI',Arial,sans-serif;font-size:12px;color:#000;background:#fff;font-variant-numeric:tabular-nums}",
      "table.pp th,table.pp td{border-right:1px solid #8c8c8c;border-bottom:1px solid #8c8c8c;padding:2px 6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.3}",
      "table.pp tr>*:first-child{border-left:1px solid #8c8c8c} table.pp thead tr:first-child>*{border-top:1px solid #8c8c8c}",
      "table.pp thead th{position:sticky;z-index:3;background:" + HEAD + ";font-weight:700;text-align:center;vertical-align:middle;white-space:normal;padding-right:18px;cursor:grab}",
      "table.pp thead th.dragover{box-shadow:inset 3px 0 0 #1f6fd1}",
      "table.pp thead tr.t th{background:" + TOT + ";text-align:right;cursor:default}",
      "table.pp thead tr.t th.l{text-align:left}",
      "table.pp td.n{text-align:right} table.pp td.d{text-align:center}",
      "table.pp tbody tr:hover td{filter:brightness(.96)}",
      "table.pp .fb{position:absolute;right:3px;top:50%;transform:translateY(-50%);border:1px solid #9aa4b2;background:#fff;border-radius:2px;width:14px;height:14px;line-height:11px;font-size:9px;padding:0;cursor:pointer;color:#333}",
      "table.pp .fb.on{background:#1f6fd1;border-color:#1f6fd1;color:#fff}",
      "table.pp .rz{position:absolute;right:-3px;top:0;bottom:0;width:7px;cursor:col-resize;z-index:4}",
      "table.pp .rz:hover{background:rgba(31,111,209,.35)}",
      ".pp-pop{position:fixed;z-index:1000;background:var(--surface,#fff);color:var(--text,#111);border:1px solid #9aa4b2;border-radius:6px;box-shadow:0 8px 24px rgba(0,0,0,.25);width:290px;padding:8px;font:12px/1.3 'Segoe UI',Arial,sans-serif}",
      ".pp-pop input[type=search]{width:100%;box-sizing:border-box;margin:0 0 6px;padding:4px 6px}",
      ".pp-pop .lst{max-height:300px;overflow:auto;border:1px solid #d0d7e2;padding:4px;background:#fff;color:#111}",
      ".pp-pop label{display:flex;gap:6px;align-items:center;white-space:nowrap;padding:1px 0;cursor:pointer}",
      ".pp-pop .ft{display:flex;gap:6px;justify-content:flex-end;margin-top:8px}",
      ".pp-pop .hd{font-weight:600;margin:0 0 6px}",
      "table.pp td.ce{padding:0} table.pp td.ce input{width:100%;box-sizing:border-box;border:0;background:transparent;font:inherit;color:inherit;padding:2px 6px;height:20px;outline:none}",
      "table.pp td.ce input:focus{box-shadow:inset 0 0 0 2px #217346;background:#fff}",
      "table.pp td.ce.n input{text-align:right} table.pp td.ce.d input{text-align:center}",
      "table.pp td.ce.err input{background:#FFC7CE;color:#9C0006} table.pp td.ce.sv input{background:#FFF8E1}",
      "table.pp td.ce.u{position:relative} table.pp td.ce.u input{padding-right:18px} table.pp td.ce.u a{position:absolute;right:4px;top:2px;text-decoration:none;font-size:11px}",
      "table.pp td.calc{background:#F2F2F2;font-weight:600;text-align:right}",
      "table.pp .hn{text-align:center;padding:0 2px;color:#555;background:#F2F2F2;cursor:grab;user-select:none;font-size:11px}",
      "table.pp .hn .rx{display:none;border:0;background:none;color:#c00;cursor:pointer;padding:0 2px;font-size:12px;font-weight:700}",
      "table.pp tbody tr:hover .hn .rx{display:inline} table.pp tbody tr:hover .hn .rn{display:none}",
      "table.pp tr.ghost .hn{cursor:default;color:#aaa}",
      "table.pp tr.dropto td{box-shadow:inset 0 2px 0 #217346}",
      "table.pp thead tr.tt th{background:#fff;font-size:14px;font-weight:700;text-align:center;cursor:default;padding:4px}",
      ".pp-bar .sheet-only{display:none} .pp-bar.sheet .sheet-only{display:inline-flex}"].join("\n");
    document.head.appendChild(s);
  }

  // ── Excel (.xlsx): stored zip, header fill, totals row, green / amber / red cells ──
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
    var cd = 0; central.forEach(function (p) { cd += p.length; });
    var end = new Uint8Array([].concat(u32(0x06054b50), u16(0), u16(0), u16(files.length), u16(files.length), u32(cd), u32(off), u16(0)));
    return new Blob(parts.concat(central, [end]), { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  }
  function esc(s) { return String(s).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function colName(i) { var s = ""; i++; while (i > 0) { var m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = Math.floor((i - 1) / 26); } return s; }
  // styles: 0 default, 1 title, 2 heading, 3 text, 4 number, 5 date, 6 ok, 7 warn, 8 bad, 9 total label, 10 total number
  var STYLES = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
    '<numFmts count="3"><numFmt numFmtId="164" formatCode="dd-mm-yyyy"/><numFmt numFmtId="165" formatCode="#,##0"/><numFmt numFmtId="166" formatCode="#,##0.00"/></numFmts>' +
    '<fonts count="5"><font><sz val="10"/><name val="Calibri"/></font><font><b/><sz val="10"/><name val="Calibri"/></font>' +
    '<font><sz val="10"/><color rgb="FF006100"/><name val="Calibri"/></font><font><sz val="10"/><color rgb="FF9C5700"/><name val="Calibri"/></font><font><sz val="10"/><color rgb="FF9C0006"/><name val="Calibri"/></font></fonts>' +
    '<fills count="7"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFDDEBF7"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFC6EFCE"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFFEB9C"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFFC7CE"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFCE4D6"/><bgColor indexed="64"/></patternFill></fill></fills>' +
    '<borders count="2"><border/><border><left style="thin"><color rgb="FF8C8C8C"/></left><right style="thin"><color rgb="FF8C8C8C"/></right><top style="thin"><color rgb="FF8C8C8C"/></top><bottom style="thin"><color rgb="FF8C8C8C"/></bottom></border></borders>' +
    '<cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="13"><xf/>' +
    '<xf fontId="1" applyFont="1"/>' +
    '<xf fontId="1" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>' +
    '<xf fontId="0" borderId="1" applyBorder="1"/>' +
    '<xf fontId="0" numFmtId="165" borderId="1" applyNumberFormat="1" applyBorder="1"/>' +
    '<xf fontId="0" numFmtId="164" borderId="1" applyNumberFormat="1" applyBorder="1"><alignment horizontal="center"/></xf>' +
    '<xf fontId="2" fillId="3" numFmtId="165" borderId="1" applyFont="1" applyFill="1" applyNumberFormat="1" applyBorder="1"/>' +
    '<xf fontId="3" fillId="4" numFmtId="165" borderId="1" applyFont="1" applyFill="1" applyNumberFormat="1" applyBorder="1"/>' +
    '<xf fontId="4" fillId="5" numFmtId="165" borderId="1" applyFont="1" applyFill="1" applyNumberFormat="1" applyBorder="1"/>' +
    '<xf fontId="1" fillId="6" borderId="1" applyFont="1" applyFill="1" applyBorder="1"/>' +
    '<xf fontId="1" fillId="6" numFmtId="165" borderId="1" applyFont="1" applyFill="1" applyNumberFormat="1" applyBorder="1"/>' +
    '<xf fontId="0" numFmtId="166" borderId="1" applyNumberFormat="1" applyBorder="1"/>' +
    '<xf fontId="1" fillId="6" numFmtId="166" borderId="1" applyFont="1" applyFill="1" applyNumberFormat="1" applyBorder="1"/>' +
    '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>';
  var RS = { ok: 6, warn: 7, bad: 8 };
  function istr(ref, s, t) { return '<c r="' + ref + '" s="' + s + '" t="inlineStr"><is><t xml:space="preserve">' + esc(t) + "</t></is></c>"; }
  function sheetXml(title, cols, rows, tot, W) {
    var x = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'];
    x.push('<sheetViews><sheetView workbookViewId="0"><pane ySplit="3" topLeftCell="A4" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>');
    cols.forEach(function (c, i) { var w = W[c.f] ? Math.round(W[c.f] / 7) : c.w; x.push('<col min="' + (i + 1) + '" max="' + (i + 1) + '" width="' + w + '" customWidth="1"/>'); });
    x.push("</cols><sheetData>");
    x.push('<row r="1">' + istr("A1", 1, title) + "</row>");
    x.push('<row r="2" ht="30" customHeight="1">' + cols.map(function (c, i) { return istr(colName(i) + "2", 2, c.h); }).join("") + "</row>");
    var first = true;
    x.push('<row r="3">' + cols.map(function (c, i) {
      var ref = colName(i) + "3";
      if (i === 0 && c.tot && tot[c.f] !== null && tot[c.f] !== undefined) { first = false; return istr(ref, 9, "TOTAL  " + Number(tot[c.f]).toLocaleString("en-IN")); }
      if (c.tot && tot[c.f] !== null && tot[c.f] !== undefined) return '<c r="' + ref + '" s="' + (c.k === "n2" ? 12 : 10) + '"><v>' + tot[c.f] + "</v></c>";
      if (first && !c.tot) { first = false; return istr(ref, 9, "TOTAL"); }
      return '<c r="' + ref + '" s="9"/>';
    }).join("") + "</row>");
    rows.forEach(function (r, j) {
      var rn = j + 4;
      x.push('<row r="' + rn + '">' + cols.map(function (c, i) {
        var ref = colName(i) + rn, v = r[c.f];
        if (v === null || v === undefined || v === "") return '<c r="' + ref + '" s="3"/>';
        if (c.k === "n2") { var n2 = num(v); if (n2 !== null) return '<c r="' + ref + '" s="11"><v>' + n2 + "</v></c>"; }
        if (c.k === "n") { var n = num(v); if (n !== null) return '<c r="' + ref + '" s="' + (RS[rate(n, c.rule)] || 4) + '"><v>' + n + "</v></c>"; }
        if (c.k === "d") { var d = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v)); if (d) return '<c r="' + ref + '" s="5"><v>' + (Date.UTC(+d[1], +d[2] - 1, +d[3]) / 86400000 + 25569) + "</v></c>"; }
        return istr(ref, 3, v);
      }).join("") + "</row>");
    });
    x.push("</sheetData>");
    x.push('<autoFilter ref="A2:' + colName(cols.length - 1) + (rows.length + 3) + '"/><pageSetup orientation="landscape"/></worksheet>');
    return x.join("");
  }
  function xlsx(name, xml) {
    var enc = new TextEncoder(), H = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', F = function (n, s) { return { name: n, data: enc.encode(s) }; };
    return zip([
      F("[Content_Types].xml", H + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'),
      F("_rels/.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'),
      F("xl/workbook.xml", H + '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="' + esc(name.slice(0, 31)) + '" sheetId="1" r:id="rId1"/></sheets></workbook>'),
      F("xl/_rels/workbook.xml.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'),
      F("xl/styles.xml", STYLES), F("xl/worksheets/sheet1.xml", xml)]);
  }

  // ── data: all rows of the master (the viewer's own access) ──
  function rowsOf(b) { var d = b && b.data !== undefined ? b.data : b; return Array.isArray(d) ? d : (d && (d.rows || d.items)) || []; }
  function pagesOf(b) { var m = (b && b.meta) || (b && b.data && !Array.isArray(b.data) && b.data.meta) || b || {}; return m.pages || 1; }
  function loadAll(progress) {
    var url = function (p) { return API + "/rows?page=" + p + "&size=" + SIZE + "&sort=ROW_NO&dir=asc"; };
    return M.get(url(1)).then(function (b1) {
      var pages = pagesOf(b1), got = { 1: rowsOf(b1) }, next = 2, n = got[1].length; progress(n);
      function worker() { if (next > pages) return Promise.resolve(); var p = next++; return M.get(url(p)).then(function (b) { got[p] = rowsOf(b); n += got[p].length; progress(n); return worker(); }); }
      var ws = []; for (var i = 0; i < PAR; i++) ws.push(worker());
      return Promise.all(ws).then(function () { var all = []; for (var p = 1; p <= pages; p++) all = all.concat(got[p] || []); return all; });
    });
  }

  M.page(CFG.id, {
    render: function (ctx) {
      css();
      var all = [], tab = (M.qs && M.qs("tab")) || ls("tab") || CFG.tabs[0].id, q = "", filters = {}, pop = null;
      if (!CFG.tabs.some(function (t) { return t.id === tab; })) tab = CFG.tabs[0].id;
      var T = function () { return CFG.tabs.filter(function (t) { return t.id === tab; })[0]; };
      var st = function (k, v) { return ls(tab + "." + k, v); };   // per tab: order, hidden, widths
      var tabs = el("span", { "class": "pp-tabs" }), tabB = {};
      CFG.tabs.forEach(function (t) { tabB[t.id] = el("button", { type: "button", text: t.label }); tabB[t.id].addEventListener("click", function () { tab = t.id; ls("tab", tab); filters = {}; draw(); }); tabs.appendChild(tabB[t.id]); });
      var search = el("input", { type: "search", "class": "input", placeholder: CFG.searchHint || "Search…", "aria-label": "Search" });
      var info = el("span", { "class": "muted" }), clr = el("button", { type: "button", "class": "btn sm", text: "Clear filters" });
      var colB = el("button", { type: "button", "class": "btn sm", text: "☰ Columns", title: "Show / hide columns" });
      var rst = el("button", { type: "button", "class": "btn sm", text: "Reset layout", title: "Column order, widths and hidden columns back to standard" });
      var xl = el("button", { type: "button", "class": "btn primary sm", text: "⭳ Download Excel" });
      var box = el("div", { "class": "pp-wrap" });
      // DETAILS sheet: rows from /api/v1/ppt-cost (null until the tab is first opened)
      var sheet = null, sheetErr = "";
      var addB = el("button", { type: "button", "class": "btn sm sheet-only", text: "+ Add row", title: "Add an empty row at the end" });
      var relB = el("button", { type: "button", "class": "btn sm sheet-only", text: "↻ Reload", title: "Show what others saved since you opened the page" });
      var bar = el("div", { "class": "pp-bar" }, [tabs, search, info, clr, el("span", { style: { flex: "1" } }), addB, relB, colB, rst, xl]);
      M.setHeader({ title: CFG.title, sub: CFG.sub, actions: [], tiles: [], crumbs: [{ label: "B&M › PPT TO PO", href: "/" }, { label: CFG.title, href: "/mis/" + CFG.id }] });
      ctx.main.appendChild(el("div", { "class": "card pp-card" }, el("div", { "class": "card-b" }, [bar, box])));
      ctx.onLeave(function () { closePop(); });
      var tm = null; search.addEventListener("input", function () { clearTimeout(tm); tm = setTimeout(function () { q = search.value.trim().toLowerCase(); draw(); }, 200); });
      clr.addEventListener("click", function () { filters = {}; q = ""; search.value = ""; draw(); });
      rst.addEventListener("click", function () { st("order", null); st("hidden", null); st("widths", null); draw(); });

      function cols() {   // tab columns in the user's order, without hidden ones
        var t = T(), order = st("order") || [], hid = st("hidden") || {};
        var cs = t.cols.slice().sort(function (a, b) { var ia = order.indexOf(a.f), ib = order.indexOf(b.f); return (ia < 0 ? 999 + t.cols.indexOf(a) : ia) - (ib < 0 ? 999 + t.cols.indexOf(b) : ib); });
        return cs.filter(function (c) { return !hid[c.f]; });
      }
      function base() { return CFG.rowsFor(T(), T().sheet ? sheetRows() : all); }
      // ── DETAILS sheet: rows as objects (cells + _id / _sk), TOT_COST worked out ──
      function totOf(d) { var s = 0, any = false; COSTS.forEach(function (f) { var n = num(String(d[f] == null ? "" : d[f]).replace(/,/g, "")); if (n !== null) { s += n; any = true; } }); return any ? Math.round(s * 100) / 100 : null; }
      function asRow(r) { var o = { _id: r.id, _sk: r.sort_key, _by: r.updated_by, _at: r.updated_at }; Object.keys(r.data || {}).forEach(function (k) { o[k] = r.data[k]; }); o.TOT_COST = totOf(o); return o; }
      function sheetRows() { return (sheet || []).slice().sort(function (a, b) { return a._sk - b._sk || a._id - b._id; }); }
      function loadSheet() {
        sheetErr = "";
        return M.get(SAPI).then(function (b) { sheet = ((b && b.data) || []).map(asRow); }, function (e) { sheet = []; sheetErr = (e && e.message) || String(e); });
      }
      function upsert(r) { var o = asRow(r), i = -1; sheet.forEach(function (x, j) { if (x._id === o._id) i = j; }); if (i >= 0) sheet[i] = o; else sheet.push(o); return o; }
      function lastKey() { var k = 0; (sheet || []).forEach(function (x) { if (x._sk > k) k = x._sk; }); return k; }
      addB.addEventListener("click", function () {
        addB.disabled = true;
        M.post(SAPI, { sort_key: lastKey() + 1024, data: {} }).then(function (b) { upsert(b.data); filters = {}; q = ""; search.value = ""; draw(); box.scrollTop = box.scrollHeight; },
          function (e) { M.toast("Could not add a row: " + e.message, "bad"); }).then(function () { addB.disabled = false; });
      });
      relB.addEventListener("click", function () { sheet = null; draw(); });
      function view(except) {
        var cs = T().cols;
        return base().filter(function (r) {
          if (q && !cs.some(function (c) { return String(r[c.f] == null ? "" : r[c.f]).toLowerCase().indexOf(q) >= 0; })) return false;
          return Object.keys(filters).every(function (f) { return f === except || filters[f][fmt(r[f], (T().cols.filter(function (c) { return c.f === f; })[0] || {}).k) || "(Blanks)"]; });
        });
      }
      function totals(rows) { var o = {}; T().cols.forEach(function (c) { if (c.tot === "sum") { var s = 0; rows.forEach(function (r) { s += num(r[c.f]) || 0; }); o[c.f] = s; } else if (c.tot === "count") { var u = {}; rows.forEach(function (r) { if (r[c.f] != null && r[c.f] !== "") u[r[c.f]] = 1; }); o[c.f] = Object.keys(u).length; } }); return o; }
      function closePop() { if (pop) { pop.remove(); pop = null; document.removeEventListener("mousedown", outside, true); } }
      function outside(e) { if (pop && !pop.contains(e.target)) closePop(); }
      function openPop(anchor, build) {
        closePop(); pop = el("div", { "class": "pp-pop" }); build(pop); document.body.appendChild(pop);
        var r = anchor.getBoundingClientRect(); pop.style.left = Math.max(4, Math.min(window.innerWidth - 300, r.left)) + "px"; pop.style.top = Math.min(window.innerHeight - 380, r.bottom + 4) + "px";
        setTimeout(function () { document.addEventListener("mousedown", outside, true); }, 0);
      }
      function filterPop(c, anchor) {
        openPop(anchor, function (p) {
          var vals = {}; view(c.f).forEach(function (r) { var k = fmt(r[c.f], c.k) || "(Blanks)"; vals[k] = (vals[k] || 0) + 1; });
          var keys = Object.keys(vals).sort(function (a, b) { var na = num(String(a).replace(/,/g, "")), nb = num(String(b).replace(/,/g, "")); return na !== null && nb !== null ? na - nb : a.localeCompare(b); });
          var cur = filters[c.f], s = el("input", { type: "search", placeholder: "Search values" }), lst = el("div", { "class": "lst" }), boxes = [];
          var all1 = el("input", { type: "checkbox" }); all1.checked = !cur;
          lst.appendChild(el("label", {}, [all1, "(Select all)"]));
          keys.forEach(function (k) { var cb = el("input", { type: "checkbox" }); cb.checked = !cur || !!cur[k]; cb._k = k; boxes.push(cb); lst.appendChild(el("label", {}, [cb, k + "  (" + vals[k] + ")"])); });
          all1.addEventListener("change", function () { boxes.forEach(function (b) { if (b.parentNode.style.display !== "none") b.checked = all1.checked; }); });
          s.addEventListener("input", function () { var t = s.value.toLowerCase(); boxes.forEach(function (b) { b.parentNode.style.display = b._k.toLowerCase().indexOf(t) >= 0 ? "" : "none"; }); });
          var ok = el("button", { type: "button", "class": "btn primary sm", text: "OK" }), no = el("button", { type: "button", "class": "btn sm", text: "Cancel" });
          ok.addEventListener("click", function () { var on = boxes.filter(function (b) { return b.checked; }); if (on.length === boxes.length) delete filters[c.f]; else { var m = {}; on.forEach(function (b) { m[b._k] = 1; }); filters[c.f] = m; } closePop(); draw(); });
          no.addEventListener("click", closePop);
          [el("div", { "class": "hd", text: c.h }), s, lst, el("div", { "class": "ft" }, [no, ok])].forEach(function (n) { p.appendChild(n); });
        });
      }
      colB.addEventListener("click", function () {
        openPop(colB, function (p) {
          var hid = st("hidden") || {}, boxes = [];
          var lst = el("div", { "class": "lst" });
          T().cols.forEach(function (c) { var cb = el("input", { type: "checkbox" }); cb.checked = !hid[c.f]; cb._f = c.f; boxes.push(cb); lst.appendChild(el("label", {}, [cb, c.h])); });
          var ok = el("button", { type: "button", "class": "btn primary sm", text: "OK" }), no = el("button", { type: "button", "class": "btn sm", text: "Cancel" });
          ok.addEventListener("click", function () { var h = {}; boxes.forEach(function (b) { if (!b.checked) h[b._f] = 1; }); if (Object.keys(h).length >= T().cols.length) return; st("hidden", h); closePop(); draw(); });
          no.addEventListener("click", closePop);
          [el("div", { "class": "hd", text: "Show columns (" + T().label + ")" }), lst, el("div", { "class": "ft" }, [no, ok])].forEach(function (n) { p.appendChild(n); });
        });
      });
      xl.addEventListener("click", function () {
        var cs = cols(), rows = view(), t = T();
        var title = (t.title || CFG.title + " - " + t.label) + " (" + rows.length + " rows)" + (Object.keys(filters).length || q ? " - filtered" : "");
        var blob = xlsx(t.label, sheetXml(title, cs, rows, totals(rows), st("widths") || {}));
        var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = CFG.file + " - " + t.label + ".xlsx";
        document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000);
      });

      // ── DETAILS sheet body: one input per cell, saved on change; 5 empty rows at the end become rows when typed in ──
      var dragRow = null;
      function drawSheetBody(tb, cs, rows, totTh) {
        function refreshTot() {
          var tt = totals(view());
          Object.keys(totTh).forEach(function (f) { var x = totTh[f]; x.th.textContent = x.pre + fmt(tt[f], x.k); });
          info.textContent = view().length.toLocaleString("en-IN") + " of " + base().length.toLocaleString("en-IN") + " rows · saved for everyone";
        }
        function link(td, v) {
          var a = td.querySelector("a"); if (a) a.remove();
          if (/^https?:\/\//i.test(v || "")) td.appendChild(el("a", { href: v, target: "_blank", rel: "noopener noreferrer", text: "↗", title: "Open the photo" }));
        }
        function move(tr, dir, td) {
          var nx = dir > 0 ? tr.nextElementSibling : tr.previousElementSibling;
          var inp = nx && nx.cells[td.cellIndex] && nx.cells[td.cellIndex].querySelector("input"); if (inp) { inp.focus(); inp.select && inp.select(); }
        }
        function save(tr, c, td, inp) {
          var v = inp.value.trim();
          if (c.k === "n2" && v !== "") {
            var n = num(v.replace(/,/g, ""));
            if (n === null) { td.classList.add("err"); M.toast(c.h + ": type a number", "bad"); return; }
            v = String(n); inp.value = v;
          }
          td.classList.remove("err"); td.classList.add("sv");
          var d = {}; d[c.f] = v;
          // 08-Dec-2026 (user): editing a row fills REC DT with today when it is still empty (a typed REC DT is kept)
          var rd = c.f !== "REC_DT" && Array.prototype.filter.call(tr.querySelectorAll("input"), function (x) { return x.getAttribute("aria-label") === "REC DT"; })[0];
          if (rd && !rd.value) {
            var now = new Date(), z = function (x) { return (x < 10 ? "0" : "") + x; };
            d.REC_DT = now.getFullYear() + "-" + z(now.getMonth() + 1) + "-" + z(now.getDate());
            rd.value = d.REC_DT; rd._orig = d.REC_DT;
          }
          tr._p = (tr._p || Promise.resolve()).then(function () {
            return tr._id ? M.api("PATCH", SAPI + "/" + tr._id, { data: d }) : M.post(SAPI, { sort_key: lastKey() + 1024, data: d });
          }).then(function (b) {
            var o = upsert(b.data); tr._id = o._id; tr.classList.remove("ghost"); inp._orig = v;
            td.classList.remove("sv"); if (tr._tot) tr._tot.textContent = fmt(o.TOT_COST, "n2");
            if (tr._hn) { tr._hn.draggable = true; tr._hn.style.cursor = ""; }
            if (c.k === "u") link(td, v);
            refreshTot();
          }, function (e) { td.classList.remove("sv"); td.classList.add("err"); M.toast("Not saved (" + c.h + "): " + e.message, "bad"); });
        }
        function rowTr(r, no) {
          var tr = el("tr", { "class": r ? "" : "ghost" }); tr._id = r ? r._id : null;
          var rx = el("button", { type: "button", "class": "rx", text: "x", title: "Delete this row" });
          var hn = el("td", { "class": "hn", title: r ? "Drag to move the row" : "Type in this row to add it" }, [el("span", { "class": "rn", text: r ? String(no) : "" }), r ? rx : ""]);
          hn.draggable = !!r; tr._hn = hn; tr.appendChild(hn);
          rx.addEventListener("click", function (e) {
            e.stopPropagation(); if (!tr._id) return;
            if (!window.confirm("Delete row " + no + "? Everyone will stop seeing it.")) return;
            M.api("DELETE", SAPI + "/" + tr._id).then(function () { sheet = sheet.filter(function (x) { return x._id !== tr._id; }); draw(); },
              function (e2) { M.toast("Could not delete: " + e2.message, "bad"); });
          });
          hn.addEventListener("dragstart", function (e) { if (!tr._id) { e.preventDefault(); return; } dragRow = tr._id; try { e.dataTransfer.setData("text/plain", "row:" + tr._id); e.dataTransfer.effectAllowed = "move"; } catch (x) { /* old browsers */ } });
          hn.addEventListener("dragend", function () { dragRow = null; });
          tr.addEventListener("dragover", function (e) { if (dragRow && tr._id && tr._id !== dragRow) { e.preventDefault(); tr.className = "dropto"; } });
          tr.addEventListener("dragleave", function () { if (tr.className === "dropto") tr.className = ""; });
          tr.addEventListener("drop", function (e) {
            if (!dragRow || !tr._id) return; e.preventDefault(); tr.className = "";
            var id = dragRow; dragRow = null; if (id === tr._id) return;
            var list = sheetRows().filter(function (x) { return x._id !== id; }), at = -1;
            list.forEach(function (x, j) { if (x._id === tr._id) at = j; });
            if (at < 0) return;
            var key = at > 0 ? (list[at - 1]._sk + list[at]._sk) / 2 : list[at]._sk - 1024;   // dropped row goes above this one
            M.api("PATCH", SAPI + "/" + id + "/move", { sort_key: key }).then(function (b) { upsert(b.data); draw(); }, function (e2) { M.toast("Could not move the row: " + e2.message, "bad"); });
          });
          cs.forEach(function (c) {
            var v = r ? r[c.f] : null;
            if (!c.ed) { var tdc = el("td", { "class": "calc", text: fmt(v, c.k) }); if (c.f === "TOT_COST") tr._tot = tdc; tr.appendChild(tdc); return; }
            var inp = el("input", { type: c.k === "d" ? "date" : "text", value: v == null ? "" : String(v), "aria-label": c.h, spellcheck: "false" });
            if (c.k === "n2") inp.setAttribute("inputmode", "decimal");
            inp._orig = inp.value;
            var td = el("td", { "class": "ce" + (c.k === "n2" ? " n" : c.k === "d" ? " d" : c.k === "u" ? " u" : ""), title: c.k === "t" && v ? String(v) : null }, inp);
            if (c.k === "u") link(td, v);
            inp.addEventListener("change", function () { save(tr, c, td, inp); });
            inp.addEventListener("keydown", function (e) {
              if (e.key === "Enter") { e.preventDefault(); if (inp.value !== inp._orig) save(tr, c, td, inp); move(tr, e.shiftKey ? -1 : 1, td); }
              else if (e.key === "Escape") { inp.value = inp._orig; td.classList.remove("err"); inp.blur(); }
              else if (c.k !== "d" && (e.key === "ArrowDown" || e.key === "ArrowUp")) { e.preventDefault(); move(tr, e.key === "ArrowDown" ? 1 : -1, td); }
            });
            tr.appendChild(td);
          });
          return tr;
        }
        rows.forEach(function (r, j) { tb.appendChild(rowTr(r, j + 1)); });
        if (!Object.keys(filters).length && !q) for (var g = 0; g < 5; g++) tb.appendChild(rowTr(null, 0));
        else if (!rows.length) tb.appendChild(el("tr", {}, el("td", { colspan: cs.length + 1, text: "No rows." })));
      }
      function pin(t) { if (!t || !t.tHead) return; var top = 0; Array.prototype.forEach.call(t.tHead.rows, function (tr) { Array.prototype.forEach.call(tr.cells, function (th) { th.style.top = Math.floor(top) + "px"; }); top += tr.getBoundingClientRect().height; }); }
      function draw() {
        closePop();
        Object.keys(tabB).forEach(function (k) { tabB[k].className = k === tab ? "on" : ""; });
        var S = !!T().sheet;
        bar.className = "pp-bar" + (S ? " sheet" : "");
        if (S && sheet === null) {
          info.textContent = "Loading the sheet…"; M.clear(box);
          loadSheet().then(function () { if (ctx.alive() && T().sheet) draw(); });
          return;
        }
        var cs = cols(), rows = view(), tot = totals(rows), W = st("widths") || {};
        info.textContent = rows.length.toLocaleString("en-IN") + " of " + base().length.toLocaleString("en-IN") + " rows" +
          (S ? (sheetErr ? " · could not load the sheet: " + sheetErr : " · type in a cell, it is saved for everyone") : (CFG.refreshed && all[0] ? " · data " + (all[0][CFG.refreshed] || "") : ""));
        clr.style.display = Object.keys(filters).length || q ? "" : "none";
        var t = el("table", { "class": "pp" }), cg = el("colgroup"), tw = 0;
        if (S) { tw += 36; cg.appendChild(el("col", { style: { width: "36px" } })); }
        cs.forEach(function (c) { var w = W[c.f] || Math.max(50, Math.round(c.w * 7.5)); tw += w; cg.appendChild(el("col", { style: { width: w + "px" } })); });
        t.style.width = tw + "px"; t.appendChild(cg);
        var th = el("thead"), hr = el("tr"), trT = el("tr", { "class": "t" }), first = true, dragF = null, totTh = {};
        if (S) {
          var tt = el("tr", { "class": "tt" }); tt.appendChild(el("th", { colspan: cs.length + 1, text: T().title })); th.appendChild(tt);
          hr.appendChild(el("th", { "class": "hn", text: "#", title: "Drag a row number to move the row, x deletes the row" }));
          trT.appendChild(el("th", { "class": "hn" }));
        }
        cs.forEach(function (c, i) {
          var fb = el("button", { type: "button", "class": "fb" + (filters[c.f] ? " on" : ""), text: "▾", title: "Filter" });
          var rz = el("span", { "class": "rz", title: "Drag to resize, double-click to reset" });
          var h = el("th", { draggable: "true", title: c.h + " - drag to move the column" }, [c.h, fb, rz]);
          h.style.position = "sticky";
          fb.addEventListener("click", function (e) { e.stopPropagation(); filterPop(c, fb); });
          fb.addEventListener("mousedown", function (e) { e.stopPropagation(); });
          rz.addEventListener("mousedown", function (e) {
            e.preventDefault(); e.stopPropagation(); h.draggable = false;
            var x0 = e.clientX, col = cg.children[i], w0 = parseFloat(col.style.width);
            function mv(ev) { var w = Math.max(40, w0 + ev.clientX - x0); col.style.width = w + "px"; t.style.width = (tw - w0 + w) + "px"; }
            function up(ev) { document.removeEventListener("mousemove", mv); document.removeEventListener("mouseup", up); var ww = st("widths") || {}; ww[c.f] = Math.max(40, w0 + ev.clientX - x0); st("widths", ww); draw(); }
            document.addEventListener("mousemove", mv); document.addEventListener("mouseup", up);
          });
          rz.addEventListener("dblclick", function (e) { e.stopPropagation(); var ww = st("widths") || {}; delete ww[c.f]; st("widths", ww); draw(); });
          h.addEventListener("dragstart", function (e) { dragF = c.f; try { e.dataTransfer.setData("text/plain", c.f); e.dataTransfer.effectAllowed = "move"; } catch (x) { /* old browsers */ } });
          h.addEventListener("dragover", function (e) { e.preventDefault(); h.className = "dragover"; });
          h.addEventListener("dragleave", function () { h.className = ""; });
          h.addEventListener("drop", function (e) {
            e.preventDefault(); h.className = "";
            var from = dragF || (e.dataTransfer && e.dataTransfer.getData("text/plain")); if (!from || from === c.f) return;
            var order = T().cols.map(function (x) { return x.f; }), cur = cols().map(function (x) { return x.f; });
            if (order.indexOf(from) < 0) return;   // not a column (e.g. a sheet row dragged onto the heading)
            var o = (st("order") || cur).filter(function (f) { return order.indexOf(f) >= 0; }); order.forEach(function (f) { if (o.indexOf(f) < 0) o.push(f); });
            o.splice(o.indexOf(from), 1); o.splice(o.indexOf(c.f), 0, from); st("order", o); draw();
          });
          hr.appendChild(h);
          var v = tot[c.f];
          var tk = c.k === "n2" ? "n2" : "n";
          if (i === 0 && c.tot && v !== undefined) { first = false; totTh[c.f] = { th: el("th", { "class": "l", text: "TOTAL  " + fmt(v, tk) }), pre: "TOTAL  ", k: tk }; trT.appendChild(totTh[c.f].th); }
          else if (c.tot && v !== undefined) { totTh[c.f] = { th: el("th", { text: fmt(v, tk) }), pre: "", k: tk }; trT.appendChild(totTh[c.f].th); }
          else if (first && !c.tot) { first = false; trT.appendChild(el("th", { "class": "l", text: "TOTAL" })); }
          else trT.appendChild(el("th"));
        });
        th.appendChild(hr); th.appendChild(trT); t.appendChild(th);
        var tb = el("tbody"), LIM = 3000;
        if (S) {
          drawSheetBody(tb, cs, rows, totTh);
          t.appendChild(tb);
          var sl0 = box.scrollLeft, st0 = box.scrollTop; M.clear(box).appendChild(t); box.scrollLeft = sl0; box.scrollTop = st0;
          pin(t); requestAnimationFrame(function () { pin(t); });
          return;
        }
        rows.slice(0, LIM).forEach(function (r) {
          var tr = el("tr");
          cs.forEach(function (c) {
            var v = r[c.f], td = el("td", { "class": c.k === "n" ? "n" : c.k === "d" ? "d" : "", text: fmt(v, c.k), title: c.k === "t" && v ? String(v) : null });
            var g = c.rule ? rate(v, c.rule) : null; if (g) { td.style.background = CLR[g][0]; td.style.color = CLR[g][1]; }
            tr.appendChild(td);
          });
          tb.appendChild(tr);
        });
        if (!rows.length) tb.appendChild(el("tr", {}, el("td", { colspan: cs.length, text: all.length ? "No rows." : "" })));
        t.appendChild(tb);
        var sl = box.scrollLeft; M.clear(box).appendChild(t); box.scrollLeft = sl;
        pin(t); requestAnimationFrame(function () { pin(t); });
      }

      info.textContent = "Loading…";
      return loadAll(function (n) { if (ctx.alive()) info.textContent = "Loading… " + n.toLocaleString("en-IN") + " rows"; }).then(function (rows) {
        if (!ctx.alive()) return; all = rows; draw();
      }).catch(function (e) { info.textContent = "Could not load the data: " + (e && e.message || e); if (M.toast) M.toast("Could not load " + CFG.title, "error"); });
    }
  });
})();
