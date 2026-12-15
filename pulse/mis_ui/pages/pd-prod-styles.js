// PRODUCTION STYLES - APPROVED (B&M > PRODUCT DEVELOPMENT > DETAILED) - MIS page, link-only (no sidebar tab). 15-Dec-2026 piyush.
// Data: Desktop "PRODUCTION STYLES- APPROVED.xlsx" - Sheet2 (approved styles: APP DT, STYLE NO, DIV, SUB DIV, MAJ CAT, FG ARTICLE) and
// Sheet1 (received styles: RECD DT ...), loaded into Snowflake PULSE.PD_PROD_STYLE_XL; master pd-prod-styles = PULSE.V_MST_PD_PROD_STYLES
// (snowflake/pd-prod-styles/). The Excel's empty FG DESCRIPTION is filled from SAP (MAKT), its #N/A DIV / SUB DIV / MAJ CAT from the
// article's merchandise category. PHOTO HYPERLINK = the style's photo on the PO COMMITEE share
// \\File\0-v2\04-DEPARTMENT\02-PO COMMITEE\13-PRESENTATION\02-P-PHOTOS (file name = style no), copied resized into
// PULSE.PD_PROD_STYLE_PHOTO and served by /api/v1/pd-style-photo (pulse/modules/pd_style_photo.py).
// Look and use as BODY FABRIC CONSUMPTION - PD (report 40330b25): Excel colours, PIC column with the photo, click a photo = big photo
// with every detail of the style, click a MAJ CAT = every style photo of that category. Filters, move / resize / hide columns and
// Excel download as on WEAVE WISE REPORT (pd-weave-wise.js).
(function () {
  "use strict";
  var M = window.MIS, el = M.el, NPH = 3, PAPI = "/api/v1/pd-style-photo/";
  var COMMON = [
    { f: "STYLE_NO", h: "STYLE NO", k: "t", w: 22, tot: "count" }, { f: "DIV", h: "DIV", k: "t", w: 8 }, { f: "SUB_DIV", h: "SUB DIV", k: "t", w: 9 },
    { f: "MAJ_CAT", h: "MAJ CAT", k: "mc", w: 18 }, { f: "FG_ARTICLE", h: "FG ARTICLE", k: "t", w: 11 },
    { f: "FG_DESCRIPTION", h: "FG DESCRIPTION", k: "t", w: 34 }];
  var PHOTO = [{ f: "PIC", h: "PIC", k: "p", w: 26 }, { f: "PHOTOS", h: "PHOTOS", k: "n", w: 7, tot: "sum" },
    { f: "PHOTO_PATH", h: "PHOTO HYPERLINK", k: "path", w: 40 }];
  var CFG = {
    id: "pd-prod-styles", title: "PRODUCTION STYLES - APPROVED", file: "PRODUCTION STYLES - APPROVED", refreshed: "LAST_REFRESHED",
    sub: "PRODUCTION STYLES- APPROVED.xlsx · FG DESCRIPTION from SAP · PIC = the style's photo from the PO COMMITEE photo folder (02-P-PHOTOS) · click a photo for the big photo and details, a MAJ CAT for all its photos · PHOTO HYPERLINK: click to copy the file path · drag a heading to move it, its edge to resize, ▾ to filter, ☰ to hide columns",
    searchHint: "Search style / FG article / category / description…",
    tabs: [
      { id: "approved", label: "APPROVED STYLES", sheet: "APPROVED", cols: [{ f: "APP_DT", h: "APP DT", k: "d", w: 10 }, { f: "RECD_DT", h: "RECD DT", k: "d", w: 10 }].concat(COMMON, PHOTO) },
      { id: "received", label: "RECEIVED STYLES", sheet: "RECEIVED", cols: [{ f: "RECD_DT", h: "RECD DT", k: "d", w: 10 }].concat(COMMON,
        [{ f: "STATUS", h: "STATUS", k: "st", w: 13 }, { f: "APP_DT", h: "APP DT", k: "d", w: 10 }], PHOTO) }]
  };
  CFG.rowsFor = function (t, all) { return all.filter(function (r) { return r.SHEET === t.sheet; }); };
  var API = "/api/v1/masters/pd-prod-styles", SIZE = 500, PAR = 4, LS = "mis." + CFG.id + ".";
  var HEAD = "#DDEBF7", TOT = "#FCE4D6", CLR = { ok: ["#C6EFCE", "#006100"], warn: ["#FFEB9C", "#9C5700"], bad: ["#FFC7CE", "#9C0006"] };
  var STC = { "APPROVED": CLR.ok, "NOT APPROVED": CLR.bad };

  function rate(v, r) {
    if (!r || v === null || v === undefined || v === "") return null;
    var n = Number(v); if (!isFinite(n)) return null;
    var a = r.at.slice().sort(function (x, y) { return x - y; }), lo = a[0], hi = a[a.length - 1];
    return n <= lo ? "ok" : (a.length > 1 && n <= hi ? "warn" : "bad");
  }
  function num(v) { if (v === null || v === undefined || v === "") return null; var n = Number(v); return isFinite(n) ? n : null; }
  function fmt(v, k) {
    if (v === null || v === undefined || v === "") return "";
    if (k === "n") { var n = num(v); return n === null ? String(v) : n.toLocaleString("en-IN", { maximumFractionDigits: 0 }); }
    if (k === "d") { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v)); return m ? m[3] + "-" + m[2] + "-" + m[1] : String(v); }
    return String(v);
  }
  function ls(k, v) { try { if (v === undefined) return JSON.parse(localStorage.getItem(LS + k) || "null"); localStorage.setItem(LS + k, JSON.stringify(v)); } catch (e) { return null; } return null; }
  function src(r, seq, big) { return PAPI + encodeURIComponent(r.STYLE_NO) + "/" + seq + "?s=" + (big ? "b" : "t"); }

  function css() {
    if (document.getElementById("pst-css")) return;
    var s = document.createElement("style"); s.id = "pst-css";
    s.textContent = [
      ".pp-card .card-b{padding:8px 10px}",
      ".pp-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 8px}",
      ".pp-bar input[type=search]{min-width:260px}",
      ".ww-pg{display:inline-flex;gap:4px;align-items:center}",
      "table.pp td.ph{padding:2px 3px;white-space:nowrap}",
      "table.pp .pb{display:inline-block;width:56px;height:56px;margin:0 3px 0 0;border:2px solid #9DC3E6;border-radius:3px;vertical-align:middle;background:#fafafa;box-sizing:border-box;overflow:hidden;cursor:zoom-in}",
      "table.pp .pb img{width:100%;height:100%;object-fit:cover;display:block}",
      "table.pp .pb.none{border:2px dashed #c9ced6;cursor:default;font:700 8px/52px Calibri,Arial,sans-serif;color:#999;text-align:center}",
      "table.pp .pb.rej{border-color:#C00000}",
      "table.pp tbody td{height:62px}",
      "table.pp td.mc{color:#1f4e79;font-weight:700;cursor:pointer;text-decoration:underline dotted}",
      "table.pp td.path{color:#1f6fd1;cursor:copy}",
      ".ww-modal{position:fixed;inset:0;z-index:2000;background:rgba(0,0,0,.6);display:flex;align-items:center;justify-content:center}",
      ".ww-modal .bx{background:#fff;color:#111;border-radius:8px;max-width:min(1200px,96vw);max-height:94vh;overflow:auto;display:flex;gap:14px;padding:12px;font:12px/1.4 Calibri,Carlito,'Segoe UI',Arial,sans-serif}",
      ".ww-modal .bx>img{max-width:min(640px,60vw);max-height:86vh;object-fit:contain;border:4px solid #BDD7EE;border-radius:4px;background:#fafafa}",
      ".ww-modal table{border-collapse:collapse;min-width:320px} .ww-modal th,.ww-modal td{border:1px solid #c0c0c0;padding:3px 8px;text-align:left;vertical-align:top}",
      ".ww-modal th{background:#DDEBF7;color:#1F3864;white-space:nowrap} .ww-modal td{word-break:break-word;max-width:360px}",
      ".ww-modal .x{float:right;border:0;background:none;font-size:20px;cursor:pointer}",
      ".ww-modal .nav{display:flex;gap:6px;align-items:center;margin:8px 0}",
      ".ww-galbox{flex-direction:column;width:min(1240px,96vw);gap:8px}",
      ".ww-galbox .hd{display:flex;justify-content:space-between;align-items:center;font-size:14px;background:#BDD7EE;padding:6px 10px;border-radius:4px}",
      ".ww-gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:12px;padding:4px 2px;overflow:auto;max-height:76vh}",
      ".ww-card{border:1px solid #9DC3E6;border-radius:6px;padding:6px;background:#fff;display:flex;flex-direction:column;gap:4px}",
      ".ww-card .ph{height:190px;border:1px solid #DDEBF7;border-radius:4px;overflow:hidden;background:#f2f2f2;cursor:zoom-in;display:flex;align-items:center;justify-content:center;color:#999;font-weight:700}",
      ".ww-card .ph img{width:100%;height:100%;object-fit:contain;display:block}",
      ".ww-card .t1{font-weight:700;color:#C00000} .ww-card .t2{font-size:11px;color:#444;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}",
      ".ww-st{margin:0 0 8px;overflow:auto}",
      ".ww-st table{border-collapse:collapse;font:12px Calibri,Carlito,'Segoe UI',Arial,sans-serif;color:#000;background:#fff;font-variant-numeric:tabular-nums}",
      ".ww-st th,.ww-st td{border:1px solid #8c8c8c;padding:2px 10px;white-space:nowrap;min-width:70px}",
      ".ww-st th{background:" + HEAD + ";font-weight:700;text-align:left} .ww-st th.grp{background:#92D050;text-align:center}",
      ".ww-st td.n{text-align:right} .ww-st tr.t td{background:" + TOT + ";font-weight:700}",
      ".ww-st tbody tr.d{cursor:pointer} .ww-st tbody tr.d:hover td{filter:brightness(.95)} .ww-st tbody tr.on td{background:#F3F8FF;box-shadow:inset 0 0 0 1px #1f6fd1}",
      ".pp-tabs{display:inline-flex;border:1px solid #9aa4b2;border-radius:4px;overflow:hidden}",
      ".pp-tabs button{border:0;background:#fff;color:#111;padding:4px 14px;font-weight:600;cursor:pointer}",
      ".pp-tabs button.on{background:" + HEAD + ";color:#000}",
      ".pp-wrap{overflow:auto;height:calc(100vh - 230px);min-height:360px;background:#fff;border:1px solid var(--border,#d0d7e2)}",
      "table.pp{border-collapse:separate;border-spacing:0;table-layout:fixed;font-family:Calibri,Carlito,'Segoe UI',Arial,sans-serif;font-size:12px;color:#000;background:#fff;font-variant-numeric:tabular-nums}",
      "table.pp th,table.pp td{border-right:1px solid #8c8c8c;border-bottom:1px solid #8c8c8c;padding:2px 6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.3}",
      "table.pp tr>*:first-child{border-left:1px solid #8c8c8c} table.pp thead tr:first-child>*{border-top:1px solid #8c8c8c}",
      "table.pp thead th{position:sticky;z-index:3;background:" + HEAD + ";font-weight:700;text-align:center;vertical-align:middle;white-space:normal;padding-right:18px;cursor:grab}",
      "table.pp thead th.dragover{box-shadow:inset 3px 0 0 #1f6fd1}",
      "table.pp thead tr.t th{background:" + TOT + ";text-align:right;cursor:default}",
      "table.pp thead tr.t th.l{text-align:left}",
      "table.pp td.n{text-align:right} table.pp td.d{text-align:center} table.pp td.sn{text-align:center;background:#F2F2F2;color:#555}",
      "table.pp tbody tr:hover td{background:#FFF2CC}",
      "table.pp .fb{position:absolute;right:3px;top:50%;transform:translateY(-50%);border:1px solid #9aa4b2;background:#fff;border-radius:2px;width:14px;height:14px;line-height:11px;font-size:9px;padding:0;cursor:pointer;color:#333}",
      "table.pp .fb.on{background:#1f6fd1;border-color:#1f6fd1;color:#fff}",
      "table.pp .rz{position:absolute;right:-3px;top:0;bottom:0;width:7px;cursor:col-resize;z-index:4}",
      "table.pp .rz:hover{background:rgba(31,111,209,.35)}",
      ".pp-pop{position:fixed;z-index:1000;background:var(--surface,#fff);color:var(--text,#111);border:1px solid #9aa4b2;border-radius:6px;box-shadow:0 8px 24px rgba(0,0,0,.25);width:290px;padding:8px;font:12px/1.3 'Segoe UI',Arial,sans-serif}",
      ".pp-pop input[type=search]{width:100%;box-sizing:border-box;margin:0 0 6px;padding:4px 6px}",
      ".pp-pop .lst{max-height:300px;overflow:auto;border:1px solid #d0d7e2;padding:4px;background:#fff;color:#111}",
      ".pp-pop label{display:flex;gap:6px;align-items:center;white-space:nowrap;padding:1px 0;cursor:pointer}",
      ".pp-pop .ft{display:flex;gap:6px;justify-content:flex-end;margin-top:8px}",
      ".pp-pop .hd{font-weight:600;margin:0 0 6px}"].join("\n");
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
    '<numFmts count="2"><numFmt numFmtId="164" formatCode="dd-mm-yyyy"/><numFmt numFmtId="165" formatCode="#,##0"/></numFmts>' +
    '<fonts count="5"><font><sz val="10"/><name val="Calibri"/></font><font><b/><sz val="10"/><name val="Calibri"/></font>' +
    '<font><sz val="10"/><color rgb="FF006100"/><name val="Calibri"/></font><font><sz val="10"/><color rgb="FF9C5700"/><name val="Calibri"/></font><font><sz val="10"/><color rgb="FF9C0006"/><name val="Calibri"/></font></fonts>' +
    '<fills count="7"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFDDEBF7"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFC6EFCE"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFFEB9C"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFFC7CE"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFCE4D6"/><bgColor indexed="64"/></patternFill></fill></fills>' +
    '<borders count="2"><border/><border><left style="thin"><color rgb="FF8C8C8C"/></left><right style="thin"><color rgb="FF8C8C8C"/></right><top style="thin"><color rgb="FF8C8C8C"/></top><bottom style="thin"><color rgb="FF8C8C8C"/></bottom></border></borders>' +
    '<cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="11"><xf/>' +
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
      if (c.tot && tot[c.f] !== null && tot[c.f] !== undefined) return '<c r="' + ref + '" s="10"><v>' + tot[c.f] + "</v></c>";
      if (first && !c.tot) { first = false; return istr(ref, 9, "TOTAL"); }
      return '<c r="' + ref + '" s="9"/>';
    }).join("") + "</row>");
    rows.forEach(function (r, j) {
      var rn = j + 4;
      x.push('<row r="' + rn + '">' + cols.map(function (c, i) {
        var ref = colName(i) + rn, v = r[c.f];
        if (v === null || v === undefined || v === "") return '<c r="' + ref + '" s="3"/>';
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
      var all = [], tab = ls("tab") || CFG.tabs[0].id, q = "", filters = {}, pop = null;
      if (!CFG.tabs.some(function (t) { return t.id === tab; })) tab = CFG.tabs[0].id;
      var T = function () { return CFG.tabs.filter(function (t) { return t.id === tab; })[0]; };
      var st = function (k, v) { return ls(tab + "." + k, v); };   // per tab: order, hidden, widths
      var tabs = el("span", { "class": "pp-tabs" }), tabB = {};
      CFG.tabs.forEach(function (t) { tabB[t.id] = el("button", { type: "button", text: t.label }); tabB[t.id].addEventListener("click", function () { tab = t.id; ls("tab", tab); filters = {}; pg = 0; draw(); }); tabs.appendChild(tabB[t.id]); });
      var search = el("input", { type: "search", "class": "input", placeholder: CFG.searchHint || "Search…", "aria-label": "Search" });
      var info = el("span", { "class": "muted" }), clr = el("button", { type: "button", "class": "btn sm", text: "Clear filters" });
      var colB = el("button", { type: "button", "class": "btn sm", text: "☰ Columns", title: "Show / hide columns" });
      var rst = el("button", { type: "button", "class": "btn sm", text: "Reset layout", title: "Column order, widths and hidden columns back to standard" });
      var xl = el("button", { type: "button", "class": "btn primary sm", text: "⭳ Download Excel" });
      var box = el("div", { "class": "pp-wrap" }), PG = 300, pg = 0;
      var pPrev = el("button", { type: "button", "class": "btn sm", text: "‹ Prev" }), pNext = el("button", { type: "button", "class": "btn sm", text: "Next ›" }), pInfo = el("span", { "class": "muted" });
      var pgBox = el("span", { "class": "ww-pg" }, [pPrev, pInfo, pNext]);
      pPrev.addEventListener("click", function () { if (pg > 0) { pg--; draw(); box.scrollTop = 0; } });
      pNext.addEventListener("click", function () { pg++; draw(); box.scrollTop = 0; });
      var statsBox = el("div", { "class": "ww-st" });
      M.setHeader({ title: CFG.title, sub: CFG.sub, actions: [], tiles: [], crumbs: [{ label: "B&M › PRODUCT DEVELOPMENT › DETAILED", href: "/" }, { label: CFG.title, href: "/mis/" + CFG.id }] });
      ctx.main.appendChild(el("div", { "class": "card pp-card" }, el("div", { "class": "card-b" }, [el("div", { "class": "pp-bar" }, [tabs, search, info, clr, el("span", { style: { flex: "1" } }), pgBox, colB, rst, xl]), statsBox, box])));
      ctx.onLeave(function () { closePop(); closeModals(); });
      var tm = null; search.addEventListener("input", function () { clearTimeout(tm); tm = setTimeout(function () { q = search.value.trim().toLowerCase(); pg = 0; draw(); }, 200); });
      clr.addEventListener("click", function () { filters = {}; q = ""; search.value = ""; pg = 0; draw(); });
      rst.addEventListener("click", function () { st("order", null); st("hidden", null); st("widths", null); draw(); });

      function cols() {   // tab columns in the user's order, without hidden ones
        var t = T(), order = st("order") || [], hid = st("hidden") || {};
        var cs = t.cols.slice().sort(function (a, b) { var ia = order.indexOf(a.f), ib = order.indexOf(b.f); return (ia < 0 ? 999 + t.cols.indexOf(a) : ia) - (ib < 0 ? 999 + t.cols.indexOf(b) : ib); });
        return cs.filter(function (c) { return !hid[c.f]; });
      }
      function base() { return CFG.rowsFor(T(), all); }
      function colOf(f) { return T().cols.filter(function (c) { return c.f === f; })[0] || {}; }
      function view(except) {
        var cs = T().cols;
        return base().filter(function (r) {
          if (q && !cs.some(function (c) { return String(r[c.f] == null ? "" : r[c.f]).toLowerCase().indexOf(q) >= 0; })) return false;
          return Object.keys(filters).every(function (f) { return f === except || filters[f][fmt(r[f], colOf(f).k) || "(Blanks)"]; });
        });
      }
      function totals(rows) { var o = {}; T().cols.forEach(function (c) { if (c.tot === "sum") { var s = 0; rows.forEach(function (r) { s += num(r[c.f]) || 0; }); o[c.f] = s; } else if (c.tot === "count") { var u = {}; rows.forEach(function (r) { if (r[c.f] != null && r[c.f] !== "") u[r[c.f]] = 1; }); o[c.f] = Object.keys(u).length; } }); return o; }
      function closePop() { if (pop) { pop.remove(); pop = null; document.removeEventListener("mousedown", outside, true); } }
      function closeModals() { Array.prototype.forEach.call(document.querySelectorAll(".ww-modal.pst"), function (m) { m.remove(); }); }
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
          ok.addEventListener("click", function () { var on = boxes.filter(function (b) { return b.checked; }); if (on.length === boxes.length) delete filters[c.f]; else { var m = {}; on.forEach(function (b) { m[b._k] = 1; }); filters[c.f] = m; } pg = 0; closePop(); draw(); });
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
        var cs = cols().filter(function (c) { return c.k !== "p"; }), rows = view(), t = T();
        var title = CFG.title + " - " + t.label + " (" + rows.length + " rows)" + (Object.keys(filters).length || q ? " - filtered" : "");
        var blob = xlsx(t.label, sheetXml(title, cs, rows, totals(rows), st("widths") || {}));
        var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = CFG.file + " - " + t.label + ".xlsx";
        document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000);
      });

      // ── photos (as BODY FABRIC CONSUMPTION - PD): PIC thumbs, big photo + details, MAJ CAT gallery ──
      function nPh(r) { return Math.min(NPH, Number(r.PHOTOS) || 0); }
      function modal(content, cls) {
        var mo = el("div", { "class": "ww-modal pst" });
        mo.appendChild(el("div", { "class": "bx" + (cls ? " " + cls : "") }, content));
        var esc = function (e) { if (e.key === "Escape" && document.querySelectorAll(".ww-modal.pst")[document.querySelectorAll(".ww-modal.pst").length - 1] === mo) close(); };
        var close = function () { mo.remove(); document.removeEventListener("keydown", esc); };
        mo.addEventListener("click", function (e) { if (e.target === mo) close(); }); document.addEventListener("keydown", esc);
        document.body.appendChild(mo);
        return close;
      }
      function copyPath(p) {
        if (!p) return;
        var done = function () { M.toast("Photo path copied - paste it in File Explorer to open the original.", "ok"); };
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(p).then(done, function () { window.prompt("Photo path:", p); });
        else window.prompt("Photo path:", p);
      }
      var DET = [["SHEET", "SHEET"], ["STATUS", "STATUS"], ["RECD_DT", "RECD DT", "d"], ["APP_DT", "APP DT", "d"], ["STYLE_NO", "STYLE NO"], ["DIV", "DIV"], ["SUB_DIV", "SUB DIV"],
        ["MAJ_CAT", "MAJ CAT"], ["FG_ARTICLE", "FG ARTICLE"], ["FG_DESCRIPTION", "FG DESCRIPTION"], ["PHOTOS", "PHOTOS"], ["PHOTO_PATH", "PHOTO HYPERLINK"], ["PHOTO_NOTE", "NOTE"]];
      function openPhoto(list, idx, seq) {   // list = rows (gallery order); big photo + every detail; ‹ › = previous / next style
        var r, s, img = el("img", { alt: "" }), side = el("div", { style: { minWidth: "330px" } }), x = el("button", { type: "button", "class": "x", text: "×", title: "Close" });
        var close = modal([img, side]);
        x.addEventListener("click", close);
        function paint() {
          r = list[idx]; s = Math.min(Math.max(1, seq || 1), Math.max(1, nPh(r)));
          if (nPh(r)) img.src = src(r, s, true); else img.removeAttribute("src");
          img.style.display = nPh(r) ? "" : "none"; img.alt = r.STYLE_NO;
          var tb = el("table");
          DET.forEach(function (d) { var v = fmt(r[d[0]], d[2]); if (v === "" && d[0] === "PHOTO_NOTE") return; tb.appendChild(el("tr", {}, [el("th", { text: d[1] }), el("td", { text: v || (d[0] === "PHOTO_PATH" ? "no photo on the share" : "") })])); });
          var prev = el("button", { type: "button", "class": "btn sm", text: "‹ Prev style", disabled: idx <= 0 }), next = el("button", { type: "button", "class": "btn sm", text: "Next style ›", disabled: idx >= list.length - 1 });
          prev.addEventListener("click", function () { idx--; seq = 1; paint(); }); next.addEventListener("click", function () { idx++; seq = 1; paint(); });
          var thumbs = el("span");
          for (var i = 1; i <= nPh(r); i++) (function (i) { var b = el("button", { type: "button", "class": "btn sm" + (i === s ? " primary" : ""), text: "Photo " + i }); b.addEventListener("click", function () { seq = i; paint(); }); thumbs.appendChild(b); })(i);
          var cp = el("button", { type: "button", "class": "btn sm", text: "Copy photo path", disabled: !r.PHOTO_PATH }); cp.addEventListener("click", function () { copyPath(r.PHOTO_PATH); });
          M.clear(side);
          [x, el("div", { style: { fontWeight: "800", fontSize: "14px", color: "#C00000", marginBottom: "4px" }, text: r.STYLE_NO }),
           el("div", { "class": "muted", text: (idx + 1) + " of " + list.length + (list.length > 1 ? " in this list" : "") }),
           el("div", { "class": "nav" }, [prev, next]), nPh(r) > 1 ? el("div", { "class": "nav" }, thumbs) : null, tb, el("div", { "class": "nav" }, cp)
          ].forEach(function (n) { if (n) side.appendChild(n); });
        }
        paint();
      }
      function openCat(mc) {   // every style of the MAJ CAT in this tab (all rows, not only the filtered ones), photo first
        var rows = base().filter(function (r) { return String(r.MAJ_CAT || "") === mc; });
        var withP = rows.filter(function (r) { return nPh(r); }).length;
        rows = rows.slice().sort(function (a, b) { return (nPh(b) ? 1 : 0) - (nPh(a) ? 1 : 0) || String(a.STYLE_NO).localeCompare(String(b.STYLE_NO)); });
        var grid = el("div", { "class": "ww-gal" }), x = el("button", { type: "button", "class": "x", text: "×", title: "Close" });
        rows.forEach(function (r, i) {
          var ph = el("div", { "class": "ph" }, nPh(r) ? el("img", { src: src(r, 1), alt: r.STYLE_NO, loading: "lazy" }) : "NO PHOTO");
          ph.addEventListener("click", function () { openPhoto(rows, i, 1); });
          grid.appendChild(el("div", { "class": "ww-card" }, [ph, el("div", { "class": "t1", text: r.STYLE_NO }),
            el("div", { "class": "t2", text: [r.FG_ARTICLE, r.SUB_DIV].filter(Boolean).join(" · "), title: r.FG_DESCRIPTION || "" })]));
        });
        var close = modal([el("div", { "class": "hd" }, [el("b", { text: mc + " · " + rows.length + " style(s), " + withP + " with photo (" + T().label + ")" }), x]), grid], "ww-galbox");
        x.addEventListener("click", close);
      }
      function photoCell(r, list, idx) {
        var td = el("td", { "class": "ph" }), n = nPh(r);
        if (!n) { td.appendChild(el("span", { "class": "pb none", text: "NO PHOTO", title: "No photo of " + r.STYLE_NO + " in 02-P-PHOTOS" })); return td; }
        for (var i = 1; i <= n; i++) (function (i) {
          var b = el("span", { "class": "pb" + (r.PHOTO_NOTE && i === 1 ? " rej" : ""), title: r.STYLE_NO + " - photo " + i + " of " + n + (r.PHOTO_NOTE ? " (" + r.PHOTO_NOTE + ")" : "") + " - click for the big photo" },
            el("img", { src: src(r, i), alt: r.STYLE_NO, loading: "lazy", decoding: "async" }));
          b.addEventListener("click", function () { openPhoto(list, idx, i); });
          td.appendChild(b);
        })(i);
        return td;
      }

      // Summary by DIV (as the T&A / weave status tables): click a DIV to filter the grid to it, again to show all
      function stats() {
        M.clear(statsBox);
        if (!all.length) return;
        var rec = T().sheet === "RECEIVED";
        var SC = rec ? [{ k: "N", h: "STYLES" }, { k: "AP", h: "APPROVED" }, { k: "NA", h: "NOT APPROVED" }, { k: "P", h: "WITH PHOTO" }, { k: "NP", h: "NO PHOTO" }]
                     : [{ k: "N", h: "STYLES" }, { k: "FG", h: "WITH FG ARTICLE" }, { k: "P", h: "WITH PHOTO" }, { k: "NP", h: "NO PHOTO" }];
        var by = {}, z = function () { return { N: 0, AP: 0, NA: 0, FG: 0, P: 0, NP: 0 }; }, tot = z();
        view("DIV").forEach(function (r) {
          var d = fmt(r.DIV, "t") || "(Blanks)", o = by[d] = by[d] || z();
          o.N++; if (r.STATUS === "APPROVED") o.AP++; else o.NA++; if (r.FG_ARTICLE) o.FG++; if (nPh(r)) o.P++; else o.NP++;
        });
        var divs = Object.keys(by).sort(), sel = filters.DIV;
        divs.forEach(function (d) { Object.keys(tot).forEach(function (k) { tot[k] += by[d][k]; }); });
        var nf = function (v) { return Number(v || 0).toLocaleString("en-IN"); };
        var thead = el("thead", {}, [el("tr", {}, [el("th", { rowspan: "2", text: "DIV" }), el("th", { "class": "grp", colspan: String(SC.length), text: T().label })]),
          el("tr", {}, SC.map(function (s) { return el("th", { text: s.h }); }))]);
        var body = el("tbody", {}, el("tr", { "class": "t" }, [el("td", { text: "TOTAL" })].concat(SC.map(function (s) { return el("td", { "class": "n", text: nf(tot[s.k]) }); }))));
        divs.forEach(function (d) {
          var o = by[d], tr = el("tr", { "class": "d" + (sel && sel[d] ? " on" : ""), title: "Click to show only " + d + " (click again to show all)" },
            [el("td", { text: d })].concat(SC.map(function (s) { return el("td", { "class": "n", text: nf(o[s.k]) }); })));
          tr.addEventListener("click", function () { if (sel && sel[d] && Object.keys(sel).length === 1) delete filters.DIV; else { filters.DIV = {}; filters.DIV[d] = 1; } pg = 0; draw(); });
          body.appendChild(tr);
        });
        statsBox.appendChild(el("table", {}, [thead, body]));
      }
      function fmtTs(v) { var m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/.exec(String(v || "")); return m ? m[3] + "-" + m[2] + "-" + m[1] + " " + m[4] + ":" + m[5] : String(v || ""); }
      function pin(t) { if (!t || !t.tHead) return; var top = 0; Array.prototype.forEach.call(t.tHead.rows, function (tr) { Array.prototype.forEach.call(tr.cells, function (th) { th.style.top = Math.floor(top) + "px"; }); top += tr.getBoundingClientRect().height; }); }
      function draw() {
        closePop(); stats();
        Object.keys(tabB).forEach(function (k) { tabB[k].className = k === tab ? "on" : ""; });
        var cs = cols(), rows = view(), tot = totals(rows), W = st("widths") || {};
        info.textContent = rows.length.toLocaleString("en-IN") + " of " + base().length.toLocaleString("en-IN") + " styles" + (CFG.refreshed && all[0] ? " · loaded " + fmtTs(all[0][CFG.refreshed]) : "");
        var pages = Math.max(1, Math.ceil(rows.length / PG)); if (pg >= pages) pg = pages - 1;
        pInfo.textContent = "page " + (pg + 1) + " of " + pages; pPrev.disabled = pg === 0; pNext.disabled = pg >= pages - 1; pgBox.style.display = pages > 1 ? "" : "none";
        clr.style.display = Object.keys(filters).length || q ? "" : "none";
        var t = el("table", { "class": "pp" }), cg = el("colgroup"), tw = 44;
        cg.appendChild(el("col", { style: { width: "44px" } }));
        cs.forEach(function (c) { var w = W[c.f] || Math.max(50, Math.round(c.w * 7.5)); tw += w; cg.appendChild(el("col", { style: { width: w + "px" } })); });
        t.style.width = tw + "px"; t.appendChild(cg);
        var th = el("thead"), hr = el("tr"), trT = el("tr", { "class": "t" }), first = true, dragF = null;
        var sn = el("th", { text: "S.NO", title: "Row number" }); sn.style.position = "sticky"; hr.appendChild(sn); trT.appendChild(el("th"));
        cs.forEach(function (c, i) {
          var fb = c.k === "p" ? el("span") : el("button", { type: "button", "class": "fb" + (filters[c.f] ? " on" : ""), text: "▾", title: "Filter" });
          var rz = el("span", { "class": "rz", title: "Drag to resize, double-click to reset" });
          var h = el("th", { draggable: "true", title: c.h + " - drag to move the column" }, [c.h, fb, rz]);
          h.style.position = "sticky";
          fb.addEventListener("click", function (e) { e.stopPropagation(); filterPop(c, fb); });
          fb.addEventListener("mousedown", function (e) { e.stopPropagation(); });
          rz.addEventListener("mousedown", function (e) {
            e.preventDefault(); e.stopPropagation(); h.draggable = false;
            var x0 = e.clientX, col = cg.children[i + 1], w0 = parseFloat(col.style.width);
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
            var o = (st("order") || cur).filter(function (f) { return order.indexOf(f) >= 0; }); order.forEach(function (f) { if (o.indexOf(f) < 0) o.push(f); });
            o.splice(o.indexOf(from), 1); o.splice(o.indexOf(c.f), 0, from); st("order", o); draw();
          });
          hr.appendChild(h);
          var v = tot[c.f];
          if (first && c.tot && v !== undefined) { first = false; trT.appendChild(el("th", { "class": "l", text: "TOTAL  " + fmt(v, "n") })); }
          else if (c.tot && v !== undefined) trT.appendChild(el("th", { text: fmt(v, "n") }));
          else if (first && !c.tot) { first = false; trT.appendChild(el("th", { "class": "l", text: "TOTAL" })); }
          else trT.appendChild(el("th"));
        });
        th.appendChild(hr); th.appendChild(trT); t.appendChild(th);
        var tb = el("tbody");
        rows.slice(pg * PG, pg * PG + PG).forEach(function (r, j) {
          var tr = el("tr"), idx = pg * PG + j;
          tr.appendChild(el("td", { "class": "sn", text: String(idx + 1) }));
          cs.forEach(function (c) {
            if (c.k === "p") { tr.appendChild(photoCell(r, rows, idx)); return; }
            var v = r[c.f], td = el("td", { "class": c.k === "n" ? "n" : c.k === "d" ? "d" : c.k === "mc" && v ? "mc" : c.k === "path" && v ? "path" : "", text: fmt(v, c.k === "n" || c.k === "d" ? c.k : "t"), title: v ? String(v) : null });
            if (c.k === "mc" && v) { td.title = "Click to see every photo of " + v; td.addEventListener("click", function () { openCat(String(v)); }); }
            if (c.k === "path" && v) { td.title = v + " - click to copy the path"; td.addEventListener("click", function () { copyPath(String(v)); }); }
            if (c.k === "st" && STC[v]) { td.style.background = STC[v][0]; td.style.color = STC[v][1]; td.style.fontWeight = "700"; }
            var g = c.rule ? rate(v, c.rule) : null; if (g) { td.style.background = CLR[g][0]; td.style.color = CLR[g][1]; }
            tr.appendChild(td);
          });
          tb.appendChild(tr);
        });
        if (!rows.length) tb.appendChild(el("tr", {}, el("td", { colspan: cs.length + 1, text: all.length ? "No rows." : "Loading…" })));
        t.appendChild(tb);
        var sl = box.scrollLeft; M.clear(box).appendChild(t); box.scrollLeft = sl;
        pin(t); requestAnimationFrame(function () { pin(t); });
      }

      info.textContent = "Loading…";
      draw();
      return loadAll(function (n) { info.textContent = "Loading… " + n.toLocaleString("en-IN") + " rows"; }).then(function (rows) {
        all = rows;
        if (ctx.alive()) draw();
      }, function (e) { info.textContent = ""; M.toast("Could not load PRODUCTION STYLES: " + ((e && e.message) || e), "bad"); });
    }
  });
})();
