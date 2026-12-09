// WEAVE WISE REPORT (B&M > PRODUCT DEVELOPMENT > DETAILED) - MIS page, link-only (no sidebar tab). Format of Desktop "WEAVE WISE REPORT.xlsx"
// sheet OUT PUT REPORT: WEAVE01 WISE_MVGR-02 WISE_MAJ CAT WISE_PHOTO WISE_APPROVAL STATUS. One row per WEAVE01 + MVGR-2 + MAJ CAT of the
// FG articles in Article Creation, within the masters of the xlsx (PULSE.PD_WEAVE_WISE_MASTER). Data: master pd-weave-wise
// (PULSE.V_MST_PD_WEAVE_WISE, snowflake/pd-weave-wise/). 08-Dec-2026 (user: a fresh flow, only the photos uploaded for this report):
// PHOTO = the photos uploaded in Article Creation for the combination (table weave_wise_image, files on Cloudflare R2), read live through
// /api/v1/weave-photos (pulse/modules/weave_photo.py) - a new upload shows on the next refresh. Combinations with uploads but no FG
// article are added as rows. ALL PHOTO = uploaded photos. Click a photo = big photo + approval tick boxes (APP 1ST LEVEL, APP 2ND LEVEL,
// APP FINAL CAT HEAD LEVEL, REJECT) saved in Pulse, with the routing (uploaded / each level: who, when, remark).
// 08-Dec-2026 (b), user: rows = ONLY the folders that have uploaded photos (any WEAVE01 x MVGR-2 x MAJ CAT), built from the uploads;
// DIV / SUB DIV looked up by MAJ CAT from the FG data (master pd-weave-wise). Photos refresh every 60 s and with Refresh photos. Filters, move / resize / hide columns, Excel download as on PPT TO PO. 07-Dec-2026 piyush.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, NPH = 8, CFG = {
  id: "pd-weave-wise", title: "WEAVE01 WISE_MVGR-02 WISE_MAJ CAT WISE_PHOTO WISE_APPROVAL STATUS", file: "WEAVE WISE REPORT", refreshed: "LAST_REFRESHED",
  sub: "FG articles of Article Creation by WEAVE01 + MVGR-2 + MAJ CAT (masters: WEAVE WISE REPORT.xlsx) · Only folders with uploaded photos · ALL PHOTO = photos uploaded for the combination · PHOTO = those photos with their approval status (click one to see the routing; read-only - approvals are given in the source app) · drag a heading to move it, its edge to resize, ▾ to filter, ☰ to hide columns",
  searchHint: "Search weave / MVGR-2 / category / folder…",
  rowsFor: function (t, all) { return all; },
  tabs: [{ id: "all", label: "WEAVE WISE", cols: [
    { f: "WEAVE01", h: "WEAVE01", k: "t", w: 12, tot: "count" }, { f: "MVGR_2", h: "MVGR-2", k: "t", w: 12 }, { f: "DIV", h: "DIV", k: "t", w: 9 },
    { f: "SUB_DIV", h: "SUB DIV", k: "t", w: 9 }, { f: "MAJ_CAT", h: "MAJ CAT", k: "t", w: 18 }, { f: "FOLDER_NAME", h: "FOLDER NAME", k: "t", w: 34 },
    { f: "ALL_PHOTO", h: "ALL PHOTO", k: "n", w: 8, tot: "sum" }, { f: "PHOTO", h: "PHOTO", k: "p", w: NPH * 9 }] }]
};
  // Photos: uploaded in Article Creation (weave_wise_image), live through Pulse; approvals saved in Pulse (ops.weave_photo_approval)
  var WAPI = "/api/v1/weave-photos", PHOTOS = null, PCONF = true, OPTS = { by_div: {} };
  // 09-Dec-2026 (user): approvals are read-only in V2Pulse (given in the source app, fetched here later). RO comes from the
  // server (data.locked) and is on until it says otherwise; the ticks already saved stay visible, nothing can be changed.
  var RO = true, RO_TXT = "Read-only in V2Pulse: approvals are given in the source app.";
  function fmtT(v) { var m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/.exec(String(v || "")); if (!m) return v ? String(v) : ""; var d = new Date(String(v).replace(" ", "T")); if (isNaN(d)) return m[3] + "-" + m[2] + "-" + m[1] + " " + m[4] + ":" + m[5]; var z = function (n) { return (n < 10 ? "0" : "") + n; }; return z(d.getDate()) + "-" + z(d.getMonth() + 1) + "-" + d.getFullYear() + " " + z(d.getHours()) + ":" + z(d.getMinutes()); }
  var STATUS = [   // legend of the xlsx (I19:I22)
    { k: "L1", label: "APP 1ST LEVEL", bg: "#FFEB9C", bd: "#C9A100" }, { k: "L2", label: "APP 2ND LEVEL", bg: "#BDD7EE", bd: "#2F75B5" },
    { k: "FINAL", label: "APP FINAL CAT HEAD LEVEL", bg: "#C6EFCE", bd: "#2E7D32" }, { k: "REJECT", label: "REJECT", bg: "#FFC7CE", bd: "#C00000" }];
  var LEVELS = ["L1", "L2", "FINAL"];
  function stOf(s) { s = String(s || "").toUpperCase(); for (var i = 0; i < STATUS.length; i++) if (STATUS[i].k === s || STATUS[i].label === s) return STATUS[i]; return null; }
  var API = "/api/v1/masters/pd-weave-wise", SIZE = 500, PAR = 4, LS = "mis." + CFG.id + ".";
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
    if (k === "n") { var n = num(v); return n === null ? String(v) : n.toLocaleString("en-IN", { maximumFractionDigits: 0 }); }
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
      ".ww-leg{display:inline-flex;gap:6px;align-items:center;font-size:11px;font-weight:600}",
      ".ww-leg span{border:1px solid #8c8c8c;padding:2px 8px;border-radius:2px;color:#000}",
      ".ww-pg{display:inline-flex;gap:4px;align-items:center}",
      "table.pp td.ph{padding:2px 3px;white-space:nowrap}",
      "table.pp .pb{display:inline-block;width:56px;height:56px;margin:0 3px 0 0;border:2px dashed #c9ced6;border-radius:3px;vertical-align:middle;background:#fafafa center/cover no-repeat;position:relative;box-sizing:border-box}",
      "table.pp .pb.on,.ww-grid .pb.on{border-style:solid;cursor:zoom-in}",
      ".pb img{width:100%;height:100%;object-fit:cover;display:block}",
      ".ww-ticks{display:flex;flex-direction:column;gap:4px;margin:2px 0 4px}",
      ".ww-ticks label{display:flex;align-items:center;gap:6px;border:1px solid #8c8c8c;border-radius:3px;padding:3px 8px;font-weight:600;color:#000;cursor:pointer}",
      ".ww-ticks input:disabled{cursor:not-allowed} .ww-ticks label:has(input:disabled){opacity:.6;cursor:not-allowed}",
      ".ww-galbox{flex-direction:column;width:min(1200px,96vw);gap:8px}",
      ".ww-galbox .hd{display:flex;justify-content:space-between;align-items:center;font-size:14px}",
      ".ww-bulk{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:6px 8px;background:#F4F7FB;border:1px solid #d0d7e2;border-radius:6px;position:sticky;top:0;z-index:2}",
      ".ww-bulk .btn{font-weight:700} .ww-bulk .btn:disabled{opacity:.45;cursor:not-allowed}",
      ".ww-gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:14px;padding:4px 2px;overflow:auto;max-height:68vh}",
      ".ww-card{border:1px solid #d0d7e2;border-radius:8px;padding:8px;background:#fff;display:flex;flex-direction:column;gap:6px}",
      ".ww-card.on{border-color:#1f6fd1;box-shadow:0 0 0 2px #1f6fd1 inset;background:#F3F8FF}",
      ".ww-card .ph{height:190px;border:3px solid #c9ced6;border-radius:6px;overflow:hidden;background:#fafafa;cursor:zoom-in}",
      ".ww-card .ph img{width:100%;height:100%;object-fit:contain;display:block}",
      ".ww-card .ft{display:flex;justify-content:space-between;align-items:center} .ww-card label{cursor:pointer;font-weight:600}",
      ".ww-card .chip{font-size:10px;padding:2px 6px;border-radius:3px;border:1px solid #8c8c8c}",
      ".ww-card .fn{font-size:11px;color:#555;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}",
      "table.pp td.ww-all a{font-weight:700;color:#1f6fd1;text-decoration:underline;cursor:pointer}",
      ".ww-grid{display:flex;flex-wrap:wrap;gap:6px;max-height:80vh;overflow:auto;padding:4px}",
      ".ww-grid .pb{display:inline-block;width:110px;height:110px;border:3px solid #c9ced6;border-radius:3px;position:relative;box-sizing:border-box;background:#fafafa}",
      ".ww-grid .pb i{position:absolute;left:0;right:0;bottom:0;font:700 9px/13px Calibri,Arial,sans-serif;font-style:normal;text-align:center;color:#000}",
      "table.pp .pb i{position:absolute;left:0;right:0;bottom:0;font:700 8px/12px Calibri,Arial,sans-serif;font-style:normal;text-align:center;color:#000}",
      "table.pp tbody td{height:62px}",
      ".ww-modal{position:fixed;inset:0;z-index:2000;background:rgba(0,0,0,.6);display:flex;align-items:center;justify-content:center}",
      ".ww-modal .bx{background:#fff;color:#111;border-radius:8px;max-width:min(1100px,96vw);max-height:94vh;overflow:auto;display:flex;gap:14px;padding:12px;font:12px/1.4 'Segoe UI',Arial,sans-serif}",
      ".ww-modal img{max-width:min(620px,60vw);max-height:86vh;object-fit:contain;border:4px solid #ccc;border-radius:4px}",
      ".ww-modal table{border-collapse:collapse;min-width:300px} .ww-modal th,.ww-modal td{border:1px solid #c0c0c0;padding:3px 6px;text-align:left}",
      ".ww-modal th{background:#DDEBF7} .ww-modal .x{float:right;border:0;background:none;font-size:18px;cursor:pointer}",
      ".ww-st{margin:0 0 8px;overflow:auto}",
      ".ww-st table{border-collapse:collapse;font:12px Calibri,Carlito,'Segoe UI',Arial,sans-serif;color:#000;background:#fff;font-variant-numeric:tabular-nums}",
      ".ww-st th,.ww-st td{border:1px solid #8c8c8c;padding:2px 10px;white-space:nowrap;min-width:70px}",
      ".ww-st th{background:" + HEAD + ";font-weight:700;text-align:left} .ww-st th.grp{background:#FFFF00;text-align:center}",
      ".ww-st td.n{text-align:right} .ww-st tr.t td{background:" + TOT + ";font-weight:700}",
      ".ww-st tbody tr.d{cursor:pointer} .ww-st tbody tr.d:hover td{filter:brightness(.95)} .ww-st tbody tr.on td{background:#F3F8FF;box-shadow:inset 0 0 0 1px #1f6fd1}",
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
      CFG.tabs.forEach(function (t) { tabB[t.id] = el("button", { type: "button", text: t.label }); tabB[t.id].addEventListener("click", function () { tab = t.id; ls("tab", tab); filters = {}; draw(); }); tabs.appendChild(tabB[t.id]); });
      var search = el("input", { type: "search", "class": "input", placeholder: CFG.searchHint || "Search…", "aria-label": "Search" });
      var info = el("span", { "class": "muted" }), clr = el("button", { type: "button", "class": "btn sm", text: "Clear filters" });
      var colB = el("button", { type: "button", "class": "btn sm", text: "☰ Columns", title: "Show / hide columns" });
      var rst = el("button", { type: "button", "class": "btn sm", text: "Reset layout", title: "Column order, widths and hidden columns back to standard" });
      var xl = el("button", { type: "button", "class": "btn primary sm", text: "⭳ Download Excel" });
      var box = el("div", { "class": "pp-wrap" }), PG = 500, pg = 0;
      var pPrev = el("button", { type: "button", "class": "btn sm", text: "‹ Prev" }), pNext = el("button", { type: "button", "class": "btn sm", text: "Next ›" }), pInfo = el("span", { "class": "muted" });
      var pgBox = el("span", { "class": "ww-pg" }, [pPrev, pInfo, pNext]);
      pPrev.addEventListener("click", function () { if (pg > 0) { pg--; draw(); box.scrollTop = 0; } });
      pNext.addEventListener("click", function () { pg++; draw(); box.scrollTop = 0; });
      var onlyB = el("button", { type: "button", "class": "btn sm", text: "↻ Refresh photos", title: "Read the uploads again now (also every 60 seconds)" });
      onlyB.addEventListener("click", function () { onlyB.disabled = true; loadPhotos().then(function () { onlyB.disabled = false; if (ctx.alive()) draw(); }); });
      var statsBox = el("div", { "class": "ww-st" });   // 09-Dec-2026: STATUS table by DIV (see stats())
      function legend() { return el("span", { "class": "ww-leg", title: "Photo border / label colour = current approval status" }, STATUS.map(function (x) { return el("span", { style: { background: x.bg, borderColor: x.bd }, text: x.label }); })); }
      M.setHeader({ title: "WEAVE WISE REPORT", sub: CFG.sub, actions: [], tiles: [], crumbs: [{ label: "B&M › PRODUCT DEVELOPMENT › DETAILED", href: "/" }, { label: "WEAVE WISE REPORT", href: "/mis/" + CFG.id }] });
      ctx.main.appendChild(el("div", { "class": "card pp-card" }, el("div", { "class": "card-b" }, [el("div", { "class": "pp-bar" }, [legend(), search, info, clr, onlyB, el("span", { style: { flex: "1" } }), pgBox, colB, rst, xl]), statsBox, box])));
      ctx.onLeave(function () { closePop(); });
      var tm = null; search.addEventListener("input", function () { clearTimeout(tm); tm = setTimeout(function () { q = search.value.trim().toLowerCase(); pg = 0; draw(); }, 200); });
      clr.addEventListener("click", function () { filters = {}; q = ""; search.value = ""; pg = 0; draw(); });
      rst.addEventListener("click", function () { st("order", null); st("hidden", null); st("widths", null); draw(); });

      function cols() {   // tab columns in the user's order, without hidden ones
        var t = T(), order = st("order") || [], hid = st("hidden") || {};
        var cs = t.cols.slice().sort(function (a, b) { var ia = order.indexOf(a.f), ib = order.indexOf(b.f); return (ia < 0 ? 999 + t.cols.indexOf(a) : ia) - (ib < 0 ? 999 + t.cols.indexOf(b) : ib); });
        return cs.filter(function (c) { return !hid[c.f]; });
      }
      function base() { return CFG.rowsFor(T(), all); }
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
        var title = CFG.title + " (" + rows.length + " rows)" + (Object.keys(filters).length || q ? " - filtered" : "");
        var blob = xlsx("WEAVE WISE", sheetXml(title, cs, rows, totals(rows), st("widths") || {}));
        var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = CFG.file + ".xlsx";
        document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000);
      });

      function fmtTs(v) { var m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/.exec(String(v || "")); return m ? m[3] + "-" + m[2] + "-" + m[1] + " " + m[4] + ":" + m[5] : String(v || ""); }
      function photoBox(r, p) {
        var b = el("span", { "class": "pb" + (p ? " on" : "") });
        if (p) {
          var s0 = stOf(p.status), im = el("img", { src: p.url, alt: p.file || "", loading: "lazy", decoding: "async" });
          b.appendChild(im); b.title = (p.file || "") + " · " + (s0 ? s0.label : "PENDING") + (RO ? " - click to see the approval routing" : " - click to approve / see the routing");
          if (s0) b.style.borderColor = s0.bd;
          b.appendChild(el("i", { text: s0 ? s0.label.replace("APP ", "").replace(" CAT HEAD LEVEL", "") : "PENDING", style: { background: s0 ? s0.bg : "#EDEDED" } }));
          b.addEventListener("click", function () { openPhoto(r, p); });
        }
        return b;
      }
      function photoCell(r) {
        var ps = (PHOTOS && PHOTOS[r.FOLDER_NAME]) || [], td = el("td", { "class": "ph" });
        td._f = r.FOLDER_NAME; td._r = r;
        if (!PHOTOS) { td.title = PCONF ? "Loading photos…" : "Photos not connected yet"; return td; }
        for (var i = 0; i < NPH; i++) td.appendChild(photoBox(r, ps[i]));
        if (ps.length > NPH) { var all2 = el("button", { type: "button", "class": "btn sm", text: "+" + (ps.length - NPH), title: "Show all " + ps.length + " photos" }); all2.addEventListener("click", function () { openAll(r); }); td.appendChild(all2); }
        return td;
      }
      function refreshCell(folder) { Array.prototype.forEach.call(box.querySelectorAll("td.ph"), function (td) { if (td._f === folder) td.parentNode.replaceChild(photoCell(td._r), td); }); stats(); }
      function loadPhotos() {   // every uploaded photo with its approvals (one call), then merge into the rows
        return M.get(WAPI).then(function (b) {
          var d = (b && b.data) || {}, by = {};
          PCONF = d.configured !== false; if (d.options) OPTS = d.options; RO = d.locked !== false;
          (d.photos || []).forEach(function (p) { if (p.folder) (by[p.folder] = by[p.folder] || []).push(p); });
          PHOTOS = by;
          var now = new Date(), z = function (n) { return (n < 10 ? "0" : "") + n; };
          var stamp = now.getFullYear() + "-" + z(now.getMonth() + 1) + "-" + z(now.getDate()) + " " + z(now.getHours()) + ":" + z(now.getMinutes());
          all = Object.keys(by).map(function (f) {   // one row per folder that has photos
            var p0 = by[f][0], mc = MCMAP[String(p0.maj_cat || "").toUpperCase()] || {};
            return { WEAVE01: p0.weave, MVGR_2: p0.mvgr, DIV: p0.division || mc.DIV || "", SUB_DIV: p0.sub_division || mc.SUB_DIV || "", MAJ_CAT: p0.maj_cat, FOLDER_NAME: f, ALL_PHOTO: by[f].length, LAST_REFRESHED: stamp };
          }).sort(function (a, b) { return String(a.MAJ_CAT).localeCompare(String(b.MAJ_CAT)) || String(a.WEAVE01).localeCompare(String(b.WEAVE01)) || String(a.MVGR_2).localeCompare(String(b.MVGR_2)); });
          if (!PCONF) M.toast("Photos are not connected yet (server setting PULSE_AC_SUPABASE_KEY).", "bad");
        }, function (e) { if (!PHOTOS) PHOTOS = {}; M.toast("Could not load the photos: " + ((e && e.message) || e), "bad"); });
      }
      function openAll(r) {   // 08-Dec-2026 (user): every photo of the folder, roomy cards; tick several and approve them in one go
        var ps = (PHOTOS && PHOTOS[r.FOLDER_NAME]) || [], mo = el("div", { "class": "ww-modal" }), x = el("button", { type: "button", "class": "x", text: "×", title: "Close" });
        var sel = {}, grid = el("div", { "class": "ww-gal" }), remark = el("input", { type: "text", "class": "input", placeholder: "Remark (optional, for all selected)", maxlength: "500" });
        var cnt = el("span", { "class": "muted" }), allCb = el("input", { type: "checkbox" }), busy = false;
        var acts = STATUS.map(function (st0) { var b = el("button", { type: "button", "class": "btn sm", text: st0.label, style: { background: st0.bg, borderColor: st0.bd, color: "#000" } }); b.addEventListener("click", function () { bulk(st0); }); return b; });
        function count() { var n = Object.keys(sel).length; cnt.textContent = n ? n + " selected" : "tick photos to approve several at once"; acts.forEach(function (b) { b.disabled = !n || busy; }); allCb.checked = n > 0 && n === ps.length; }
        function card(p) {
          var s0 = stOf(p.status), cb = el("input", { type: "checkbox" }); cb.checked = !!sel[p.id];
          var im = el("img", { src: p.url, alt: p.file || "", loading: "lazy" });
          var c = el("div", { "class": "ww-card" + (sel[p.id] ? " on" : "") }, [
            el("div", { "class": "ph", style: { borderColor: s0 ? s0.bd : "#c9ced6" } }, im),
            el("div", { "class": "ft" }, [RO ? el("span") : el("label", {}, [cb, el("span", { text: " select" })]),
              el("b", { "class": "chip", text: s0 ? s0.label.replace("APP ", "").replace(" CAT HEAD LEVEL", "") : "PENDING", style: { background: s0 ? s0.bg : "#EDEDED" } })]),
            el("div", { "class": "fn", text: p.file || "", title: (p.file || "") + (p.uploaded_by ? " · " + p.uploaded_by : "") })]);
          cb.addEventListener("change", function () { if (cb.checked) sel[p.id] = p; else delete sel[p.id]; c.classList.toggle("on", cb.checked); count(); });
          im.addEventListener("click", function () { openPhoto(r, p, function () { paint(); }); });
          return c;
        }
        function paint() { M.clear(grid); ps.forEach(function (p) { grid.appendChild(card(p)); }); count(); }
        allCb.addEventListener("change", function () { sel = {}; if (allCb.checked) ps.forEach(function (p) { sel[p.id] = p; }); paint(); });
        function bulk(st0) {   // tick this level on every selected photo (one call each; the server keeps the order rules)
          var list = Object.keys(sel).map(function (k) { return sel[k]; }), ok = 0, skip = [];
          if (!list.length || busy) return;
          busy = true; count(); cnt.textContent = "Saving " + list.length + "…";
          list.reduce(function (pr, p) {
            return pr.then(function () {
              if ((p.approvals || {})[st0.k]) { ok++; return; }
              return M.post(WAPI + "/" + p.id + "/approval", { level: st0.k, checked: true, remark: remark.value }).then(function (b) {
                var np = b && b.data; if (np) { p.approvals = np.approvals; p.status = np.status; } ok++;
              }, function (e) { skip.push((p.file || p.id) + ": " + ((e && e.message) || e)); });
            });
          }, Promise.resolve()).then(function () {
            busy = false; sel = {}; paint(); refreshCell(r.FOLDER_NAME);
            M.toast(st0.label + ": " + ok + " photo(s)" + (skip.length ? " · " + skip.length + " not done - " + skip[0] : ""), skip.length ? "bad" : "ok");
          });
        }
        var bar = RO ? el("div", { "class": "ww-bulk" }, el("span", { "class": "muted", text: RO_TXT + " Click a photo to see its approval routing." }))
          : el("div", { "class": "ww-bulk" }, [el("label", {}, [allCb, el("b", { text: " Select all" })]), cnt, el("span", { style: { flex: "1" } }), el("span", { "class": "muted", text: "Approve selected:" })].concat(acts));
        mo.appendChild(el("div", { "class": "bx ww-galbox" }, [el("div", { "class": "hd" }, [el("b", { text: r.FOLDER_NAME + " · " + ps.length + " photo(s)" }), x]), bar, RO ? null : remark, grid]));
        paint();
        var esc = function (e) { if (e.key === "Escape" && !document.querySelectorAll(".ww-modal")[1]) close(); };
        var close = function () { mo.remove(); document.removeEventListener("keydown", esc); };
        x.addEventListener("click", close); mo.addEventListener("click", function (e) { if (e.target === mo) close(); }); document.addEventListener("keydown", esc);
        document.body.appendChild(mo);
      }
      function openPhoto(r, p, after) {
        var mo = el("div", { "class": "ww-modal" }), x = el("button", { type: "button", "class": "x", text: "×", title: "Close" });
        var img = el("img", { src: p.url, alt: p.file || r.FOLDER_NAME });
        var side = el("div", { style: { minWidth: "320px" } });
        function paint() {
          var s0 = stOf(p.status), ap = p.approvals || {};
          img.style.borderColor = s0 ? s0.bd : "#ccc";
          var remark = el("input", { type: "text", "class": "input", placeholder: "Remark (optional)", maxlength: "500", style: { width: "100%", boxSizing: "border-box", margin: "4px 0 8px" } });
          var boxes = el("div", { "class": "ww-ticks" });
          STATUS.forEach(function (st0, i) {
            var on = !!ap[st0.k], cb = el("input", { type: "checkbox" }); cb.checked = on;
            var lvI = LEVELS.indexOf(st0.k);
            var allowed = !RO && (st0.k === "REJECT" || (on ? !(lvI < LEVELS.length - 1 && ap[LEVELS[lvI + 1]]) : (lvI === 0 || !!ap[LEVELS[lvI - 1]])));
            cb.disabled = !allowed;
            if (!RO) cb.addEventListener("change", function () {
              cb.disabled = true;
              M.post(WAPI + "/" + p.id + "/approval", { level: st0.k, checked: cb.checked, remark: remark.value }).then(function (b) {
                var np = b && b.data; if (np) { p.approvals = np.approvals; p.status = np.status; }
                paint(); refreshCell(r.FOLDER_NAME); if (after) after(); M.toast((cb.checked ? "Ticked " : "Unticked ") + st0.label, "ok");
              }, function (e) { cb.checked = !cb.checked; cb.disabled = false; M.toast("Not saved: " + ((e && e.message) || e), "bad"); });
            });
            boxes.appendChild(el("label", { style: { background: st0.bg, borderColor: st0.bd }, title: RO ? RO_TXT : allowed ? "" : (on ? "Untick the next level first" : "Tick the level before first") }, [cb, " " + st0.label]));
          });
          var tb = el("table", {}, [el("tr", {}, ["STEP", "BY", "DATE", "REMARK"].map(function (h) { return el("th", { text: h }); }))]);
          tb.appendChild(el("tr", {}, ["UPLOADED", p.uploaded_by || "", fmtT(p.uploaded_at), p.file || ""].map(function (v) { return el("td", { text: String(v) }); })));
          STATUS.forEach(function (st0) { var a = ap[st0.k]; tb.appendChild(el("tr", {}, [st0.label, a ? a.by || "" : "", a ? fmtT(a.at) : "", a ? a.remark || "" : ""].map(function (v) { return el("td", { text: String(v) }); }))); });
          M.clear(side);
          [x, el("div", { style: { fontWeight: "700", marginBottom: "6px" }, text: r.FOLDER_NAME }),
           el("a", { href: /^(https?:\/\/|\/(?!\/))/i.test(String(p.url)) ? p.url : "#", /* 08-Dec-2026 security: http(s) / same-site only */ target: "_blank", rel: "noopener noreferrer", text: "Open the full photo ↗", style: { display: "inline-block", marginBottom: "6px" } }),
           el("div", { style: { marginBottom: "8px" } }, ["Current status: ", el("b", { text: s0 ? s0.label : "PENDING", style: { background: s0 ? s0.bg : "#EDEDED", padding: "1px 6px" } })]),
           el("div", { style: { fontWeight: "600", margin: "6px 0 2px" }, text: "APPROVAL" }), boxes, RO ? el("div", { "class": "muted", style: { margin: "2px 0 8px" }, text: RO_TXT }) : remark,
           el("div", { style: { fontWeight: "600", margin: "6px 0 4px" }, text: "APPROVAL ROUTING" }), tb].forEach(function (n) { side.appendChild(n); });
        }
        paint();
        mo.appendChild(el("div", { "class": "bx" }, [img, side]));
        var esc = function (e) { if (e.key === "Escape") close(); };
        var close = function () { mo.remove(); document.removeEventListener("keydown", esc); };
        x.addEventListener("click", close); mo.addEventListener("click", function (e) { if (e.target === mo) close(); }); document.addEventListener("keydown", esc);
        document.body.appendChild(mo);
      }
      // 09-Dec-2026 (user, format "STATUS" sheet): one row per DIV (MENS / LADIES / KIDS) - TOT. OP = options of the DIV from Deepak's
      // OPT WORKING sheet (server pd_weave_opt.json), then every uploaded photo of the DIV once, by its current status. All photos,
      // not only the filtered grid; click a DIV to filter the grid to it (again to show all).
      var SC = [{ k: "UP", h: "TOT PHOTO UPLOAD" }, { k: "PENDING", h: "PENDING" }, { k: "L1", h: "1ST APPROVAL" }, { k: "L2", h: "2ND APPROVAL" },
                { k: "FINAL", h: "FINAL APPROVAL" }, { k: "REJECT", h: "REJECT" }];
      function stats() {
        M.clear(statsBox);
        if (!PHOTOS) return;
        var by = {}, z = function () { return { UP: 0, PENDING: 0, L1: 0, L2: 0, FINAL: 0, REJECT: 0, OP: 0 }; }, tot = z();
        ["MENS", "LADIES", "KIDS"].concat(Object.keys(OPTS.by_div || {})).forEach(function (d) { if (!by[d]) by[d] = z(); });
        Object.keys(OPTS.by_div || {}).forEach(function (d) { by[d].OP = Number(OPTS.by_div[d]) || 0; });
        all.forEach(function (r) {
          var d = String(r.DIV || "").toUpperCase() || "(Blanks)", o = by[d] = by[d] || z();
          o.key = fmt(r.DIV, "t") || "(Blanks)";   // the grid's own DIV value, for the click filter
          ((PHOTOS && PHOTOS[r.FOLDER_NAME]) || []).forEach(function (p) { var s0 = stOf(p.status), k = s0 ? s0.k : "PENDING"; o.UP++; o[k]++; });
        });
        var divs = Object.keys(by), sel = filters.DIV;
        divs.forEach(function (d) { Object.keys(tot).forEach(function (k) { tot[k] += by[d][k]; }); if (!by[d].key) by[d].key = d; });
        var nf = function (v) { return Number(v || 0).toLocaleString("en-IN"); };
        var thead = el("thead", {}, [
          el("tr", {}, [el("th", { rowspan: "2", text: "DIV" }), el("th", { rowspan: "2", text: "TOT. OP", title: "Options from OPT WORKING - PD" + (OPTS.period ? " (" + OPTS.period + ")" : "") }),
            el("th", { "class": "grp", colspan: String(SC.length), text: "STATUS" })]),
          el("tr", {}, SC.map(function (s) { return el("th", { text: s.h }); }))]);
        var body = el("tbody", {}, el("tr", { "class": "t" }, [el("td", { text: "TOTAL" }), el("td", { "class": "n", text: nf(tot.OP) })]
          .concat(SC.map(function (s) { return el("td", { "class": "n", text: nf(tot[s.k]) }); }))));
        divs.forEach(function (d) {
          var o = by[d], k = o.key, tr = el("tr", { "class": "d" + (sel && sel[k] ? " on" : ""), title: "Click to show only " + d + " in the grid (click again to show all)" },
            [el("td", { text: d }), el("td", { "class": "n", text: nf(o.OP) })].concat(SC.map(function (s) { return el("td", { "class": "n", text: nf(o[s.k]) }); })));
          tr.addEventListener("click", function () { if (sel && sel[k] && Object.keys(sel).length === 1) delete filters.DIV; else { filters.DIV = {}; filters.DIV[k] = 1; } pg = 0; draw(); });
          body.appendChild(tr);
        });
        statsBox.appendChild(el("table", {}, [thead, body]));
      }
      function pin(t) { if (!t || !t.tHead) return; var top = 0; Array.prototype.forEach.call(t.tHead.rows, function (tr) { Array.prototype.forEach.call(tr.cells, function (th) { th.style.top = Math.floor(top) + "px"; }); top += tr.getBoundingClientRect().height; }); }
      function draw() {
        closePop(); stats();
        Object.keys(tabB).forEach(function (k) { tabB[k].className = k === tab ? "on" : ""; });
        var cs = cols(), rows = view(), tot = totals(rows), W = st("widths") || {};
        info.textContent = rows.length.toLocaleString("en-IN") + " of " + base().length.toLocaleString("en-IN") + " rows" + (CFG.refreshed && all[0] ? " · data " + fmtTs(all[0][CFG.refreshed]) : "");
        var pages = Math.max(1, Math.ceil(rows.length / PG)); if (pg >= pages) pg = pages - 1;
        pInfo.textContent = "page " + (pg + 1) + " of " + pages; pPrev.disabled = pg === 0; pNext.disabled = pg >= pages - 1; pgBox.style.display = pages > 1 ? "" : "none";
        clr.style.display = Object.keys(filters).length || q ? "" : "none";
        var t = el("table", { "class": "pp" }), cg = el("colgroup"), tw = 0;
        cs.forEach(function (c) { var w = W[c.f] || Math.max(50, Math.round(c.w * 7.5)); tw += w; cg.appendChild(el("col", { style: { width: w + "px" } })); });
        t.style.width = tw + "px"; t.appendChild(cg);
        var th = el("thead"), hr = el("tr"), trT = el("tr", { "class": "t" }), first = true, dragF = null;
        cs.forEach(function (c, i) {
          var fb = c.k === "p" ? el("span") : el("button", { type: "button", "class": "fb" + (filters[c.f] ? " on" : ""), text: "▾", title: "Filter" });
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
            var o = (st("order") || cur).filter(function (f) { return order.indexOf(f) >= 0; }); order.forEach(function (f) { if (o.indexOf(f) < 0) o.push(f); });
            o.splice(o.indexOf(from), 1); o.splice(o.indexOf(c.f), 0, from); st("order", o); draw();
          });
          hr.appendChild(h);
          var v = tot[c.f];
          if (i === 0 && c.tot && v !== undefined) { first = false; trT.appendChild(el("th", { "class": "l", text: "TOTAL  " + fmt(v, "n") })); }
          else if (c.tot && v !== undefined) trT.appendChild(el("th", { text: fmt(v, "n") }));
          else if (first && !c.tot) { first = false; trT.appendChild(el("th", { "class": "l", text: "TOTAL" })); }
          else trT.appendChild(el("th"));
        });
        th.appendChild(hr); th.appendChild(trT); t.appendChild(th);
        var tb = el("tbody");
        rows.slice(pg * PG, pg * PG + PG).forEach(function (r) {
          var tr = el("tr");
          cs.forEach(function (c) {
            if (c.k === "p") { tr.appendChild(photoCell(r)); return; }
            if (c.f === "ALL_PHOTO" && Number(r.ALL_PHOTO) > 0) { var ta = el("td", { "class": "n ww-all", title: "Open all " + r.ALL_PHOTO + " photo(s) of this folder" + (RO ? "" : " - approve several at once") }, el("a", { href: "#", text: fmt(r.ALL_PHOTO, "n") })); ta.addEventListener("click", function (e) { e.preventDefault(); openAll(r); }); tr.appendChild(ta); return; }
            var v = r[c.f], td = el("td", { "class": c.k === "n" ? "n" : c.k === "d" ? "d" : "", text: fmt(v, c.k), title: c.k === "t" && v ? String(v) : null });
            var g = c.rule ? rate(v, c.rule) : null; if (g) { td.style.background = CLR[g][0]; td.style.color = CLR[g][1]; }
            tr.appendChild(td);
          });
          tb.appendChild(tr);
        });
        if (!rows.length) tb.appendChild(el("tr", {}, el("td", { colspan: cs.length, text: !PHOTOS ? "Loading photos…" : !PCONF ? "Photos are not connected yet - Pulse needs a restart to read the Article Creation uploads." : all.length ? "No rows." : "No photos uploaded yet." })));
        t.appendChild(tb);
        var sl = box.scrollLeft; M.clear(box).appendChild(t); box.scrollLeft = sl;
        pin(t); requestAnimationFrame(function () { pin(t); });
      }

      info.textContent = "Loading…";
      var MCMAP = {};   // MAJ CAT -> most common DIV / SUB DIV of the FG data (for the DIV / SUB DIV columns)
      var mcLoad = loadAll(function () {}).then(function (rows) {
        var cnt = {};
        rows.forEach(function (r) { var k = String(r.MAJ_CAT || "").toUpperCase(), key = (r.DIV || "") + "|" + (r.SUB_DIV || ""); cnt[k] = cnt[k] || {}; cnt[k][key] = (cnt[k][key] || 0) + (Number(r.ALL_PHOTO) || 1); });
        Object.keys(cnt).forEach(function (k) { var best = Object.keys(cnt[k]).sort(function (a, b) { return cnt[k][b] - cnt[k][a]; })[0].split("|"); MCMAP[k] = { DIV: best[0], SUB_DIV: best[1] }; });
      }, function () { /* DIV / SUB DIV stay empty */ });
      draw();
      var timer = setInterval(function () {   // live: read the uploads again every 60 s while nothing is open
        if (!ctx.alive()) { clearInterval(timer); return; }
        if (document.hidden || pop || document.querySelector(".ww-modal")) return;
        loadPhotos().then(function () { if (ctx.alive() && !pop && !document.querySelector(".ww-modal")) draw(); });
      }, 60000);
      ctx.onLeave(function () { clearInterval(timer); });
      return Promise.all([mcLoad, loadPhotos()]).then(function () {
        all.forEach(function (r) { var mc = MCMAP[String(r.MAJ_CAT || "").toUpperCase()] || {}; if (!r.DIV) r.DIV = mc.DIV || ""; if (!r.SUB_DIV) r.SUB_DIV = mc.SUB_DIV || ""; });
        if (ctx.alive()) draw();
      });
    }
  });
})();
