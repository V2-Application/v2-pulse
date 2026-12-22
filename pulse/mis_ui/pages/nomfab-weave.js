// WEAVE WISE NOMINATE REPORT (B&M > NOMINATED FABRIC one liner) - MIS page, link-only (no sidebar tab). Rows of the NOMINATED FABRIC TO PO report grouped; data master pd-nomfab-oneliner (PULSE.V_MST_PD_NOMFAB_ONELINER). 01-Dec-2026 piyush.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, CFG = {
  id: "nomfab-weave", title: "WEAVE WISE NOMINATE REPORT", file: "WEAVE WISE NOMINATE REPORT", refreshed: "LAST_REFRESHED", master: "pd-nomfab-oneliner", crumb: "B&M › NOMINATED FABRIC › ONE LINER",
  sub: "From the NOMINATED FABRIC TO PO report (rebuilt 11:00 + 16:00 IST) · NO. OF BODY ALIGNED / FG CREATED / PO CR. = different body, FG and 51-series SAP POs · PO CR. QTY = PO quantity · TOTAL row counts each body / FG / PO once · tabs: ALL, FABRIC NOMINATED, STYLE NOMINATED, NON NOMINATED = the FG article's type in Article Creation (fabric vendor NOMINATED / STYLE-NOMINATED / NON-NOMINATED)",
  searchHint: "Search weave…",
  rowsFor: function (t, all) {
    var g = {}, out = [], keys = ["WEAVE01"];
    all.forEach(function (r) {
      if (t.type && r.NOM_TYPE !== t.type) return;
      if (!r.FG_ART_NO) return;                      // fabrics without FG articles have nothing to count
      var key = keys.map(function (k) { return r[k] == null ? "" : r[k]; }).join("|");
      var o = g[key]; if (!o) { o = g[key] = { _sets: { BODIES: {}, FGS: {}, POS: {}, PRES: {} }, PO_QTY: 0, PRE_QTY: 0 }; keys.forEach(function (k) { o[k] = r[k]; }); out.push(o); }
      if (r.BODY_NO) o._sets.BODIES[r.BODY_NO] = 1;
      o._sets.FGS[r.FG_ART_NO] = 1;
      if (r.PO_NO) { o._sets.POS[r.PO_NO] = 1; o.PO_QTY += Number(r.PO_QTY) || 0; }
      else if (r.PO_QTY != null && r.PO_QTY !== "") { if (r.PO_PRE_PO_NO) o._sets.PRES[r.PO_PRE_PO_NO] = 1; o.PRE_QTY += Number(r.PO_QTY) || 0; }   // 02-Dec-2026: buying-portal pre-PO, no 51 PO yet
    });
    out.forEach(function (o) { o.BODIES = Object.keys(o._sets.BODIES).length; o.FGS = Object.keys(o._sets.FGS).length; o.POS = Object.keys(o._sets.POS).length; o.PRES = Object.keys(o._sets.PRES).length; });
    return out.sort(function (a, b) { return b.FGS - a.FGS || String(a[keys[0]]).localeCompare(String(b[keys[0]])); });
  },
  tabs: (function () {
    var lead = [{ f: "WEAVE01", h: "WEAVE 1", k: "t", w: 16 }];
    var cols = lead.concat([{ f: "BODIES", h: "NO. OF BODY ALIGNED", k: "n", w: 13, tot: "union" }, { f: "FGS", h: "NO. OF FG CREATED", k: "n", w: 13, tot: "union" },
      { f: "POS", h: "NO. OF PO CR.", k: "n", w: 12, tot: "union" }, { f: "PO_QTY", h: "PO CR . QTY", k: "n", w: 13, tot: "sum" },
      { f: "PRES", h: "NO. OF PRE-PO (NO PO YET)", k: "n", w: 14, tot: "union" }, { f: "PRE_QTY", h: "PRE-PO QTY", k: "n", w: 13, tot: "sum" }]);
    return [{ id: "all", label: "ALL", type: null, cols: cols }, { id: "fab", label: "FABRIC NOMINATED", type: "FABRIC NOMINATED", cols: cols }, { id: "style", label: "STYLE NOMINATED", type: "STYLE NOMINATED", cols: cols }, { id: "non", label: "NON NOMINATED", type: "NON NOMINATED", cols: cols }];   // 22-Dec-2026: + NON NOMINATED
  })()
};
  var API = "/api/v1/masters/" + CFG.master, SIZE = 500, PAR = 4, LS = "mis." + CFG.id + ".";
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
      // 04-Dec-2026: FG photo viewer (click NO. OF FG CREATED) - on screen only, no download
      "table.pp td a.ph{color:#1f6fd1;text-decoration:underline;cursor:pointer;font-weight:600}",
      ".ph-ov{position:fixed;inset:0;z-index:2000;background:rgba(10,14,22,.92);display:flex;flex-direction:column;font:13px 'Segoe UI',Arial,sans-serif;color:#fff}",
      ".ph-hd{display:flex;align-items:center;gap:12px;padding:10px 16px;background:#111827;border-bottom:1px solid #374151}",
      ".ph-hd b{font-size:15px} .ph-hd .sp{flex:1} .ph-hd input{padding:4px 8px;border-radius:4px;border:1px solid #4b5563;background:#1f2937;color:#fff;min-width:220px}",
      ".ph-hd button{background:#374151;color:#fff;border:0;border-radius:4px;padding:5px 12px;cursor:pointer;font-weight:600}",
      ".ph-grid{flex:1;overflow:auto;padding:14px;display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:12px;align-content:start}",
      ".ph-c{background:#fff;color:#111;border-radius:6px;overflow:hidden;cursor:zoom-in;display:flex;flex-direction:column}",
      ".ph-c .im{height:220px;display:flex;align-items:center;justify-content:center;background:#f3f4f6}",
      ".ph-c img{max-width:100%;max-height:220px;object-fit:contain;user-select:none;-webkit-user-drag:none;pointer-events:none}",
      ".ph-c .cap{padding:4px 6px;font-size:11px;line-height:1.3;border-top:1px solid #e5e7eb} .ph-c .cap b{font-size:12px}",
      ".ph-c .cap span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#4b5563}",
      ".ph-no{color:#9ca3af;font-size:12px}",
      ".ph-big{position:fixed;inset:0;z-index:2001;background:rgba(0,0,0,.95);display:flex;align-items:center;justify-content:center;cursor:zoom-out;flex-direction:column;gap:8px}",
      ".ph-big img{max-width:94vw;max-height:88vh;object-fit:contain;user-select:none;-webkit-user-drag:none;pointer-events:none}",
      ".ph-big .nv{position:fixed;top:50%;transform:translateY(-50%);background:rgba(255,255,255,.15);color:#fff;border:0;font-size:30px;width:48px;height:64px;cursor:pointer;border-radius:6px}",
      ".ph-big .nv.l{left:12px} .ph-big .nv.r{right:12px}"].join("\n");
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

  // ── 04-Dec-2026: FG photos. Photo links come from the PD page's FG section (master pd-nominated-fab-to-po, FG_PHOTO_HYP);
  //    the weave row's own FG set (same rows as NO. OF FG CREATED) picks which ones to show. Shown on screen only (no download). ──
  var PH_API = "/api/v1/masters/pd-nominated-fab-to-po", phMap = null;
  function loadPhotos() {
    if (phMap) return phMap;
    var url = function (p) { return PH_API + "/rows?page=" + p + "&size=" + SIZE; };
    phMap = M.get(url(1)).then(function (b1) {
      var pages = pagesOf(b1), ps = [Promise.resolve(b1)];
      for (var p = 2; p <= pages; p++) ps.push(M.get(url(p)));
      return Promise.all(ps).then(function (bs) {
        var m = {};
        bs.forEach(function (b) { rowsOf(b).forEach(function (r) { var a = r.FG_ART_NO; if (!a) return; var o = m[a] || (m[a] = { url: "", desc: "" }); if (!o.url && r.FG_PHOTO_HYP) o.url = String(r.FG_PHOTO_HYP); if (!o.desc && r.FG_ART_DESC) o.desc = String(r.FG_ART_DESC); }); });
        return m;
      });
    }, function (e) { phMap = null; throw e; });
    return phMap;
  }
  function showPhotos(title, fgs) {
    var ov = el("div", { "class": "ph-ov" }), grid = el("div", { "class": "ph-grid" }), big = null, list = [];
    var srch = el("input", { type: "search", placeholder: "Search FG art no. / desc…" }), cnt = el("span", { "class": "ph-no", text: "Loading photos…" });
    var x = el("button", { type: "button", text: "✕ Close (Esc)" });
    ov.appendChild(el("div", { "class": "ph-hd" }, [el("b", { text: title + " · " + fgs.length + " FG" }), cnt, el("span", { "class": "sp" }), srch, x]));
    ov.appendChild(grid);
    ov.addEventListener("contextmenu", function (e) { e.preventDefault(); });
    function close() { if (big) { big.remove(); big = null; return; } ov.remove(); document.removeEventListener("keydown", key, true); }
    function key(e) {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
      else if (big && (e.key === "ArrowRight" || e.key === "ArrowLeft")) { e.preventDefault(); big._go(e.key === "ArrowRight" ? 1 : -1); }
    }
    x.addEventListener("click", function () { if (big) { big.remove(); big = null; } close(); });
    document.addEventListener("keydown", key, true);
    document.body.appendChild(ov);
    function zoom(i) {
      var vis = list.filter(function (c) { return c._it.url && !c._bad && c.style.display !== "none"; }), k = vis.indexOf(list[i]);
      if (big) big.remove();
      var it = list[i]._it, img = el("img", { src: it.url, alt: it.fg, draggable: "false" });
      big = el("div", { "class": "ph-big" }, [img, el("div", { text: it.fg + (it.desc ? "  ·  " + it.desc : "") + "   (" + (k + 1) + " / " + vis.length + ")" })]);
      var go = function (d) { if (!vis.length) return; var n = vis[(k + d + vis.length) % vis.length]; zoom(list.indexOf(n)); };
      big._go = go;
      var l = el("button", { type: "button", "class": "nv l", text: "‹" }), r = el("button", { type: "button", "class": "nv r", text: "›" });
      l.addEventListener("click", function (e) { e.stopPropagation(); go(-1); }); r.addEventListener("click", function (e) { e.stopPropagation(); go(1); });
      big.appendChild(l); big.appendChild(r);
      big.addEventListener("click", function () { big.remove(); big = null; });
      big.addEventListener("contextmenu", function (e) { e.preventDefault(); });
      document.body.appendChild(big);
    }
    loadPhotos().then(function (m) {
      var miss = 0;
      fgs.slice().sort().forEach(function (fg) {
        var p = m[fg] || {}, it = { fg: fg, url: p.url, desc: p.desc || "" }, c;
        if (!it.url) miss++;
        c = el("div", { "class": "ph-c", title: fg + (it.desc ? " - " + it.desc : "") }, [
          el("div", { "class": "im" }, it.url ? el("img", { src: it.url, alt: fg, loading: "lazy", draggable: "false" }) : el("span", { "class": "ph-no", text: "No photo" })),
          el("div", { "class": "cap" }, [el("b", { text: fg }), el("span", { text: it.desc })])]);
        c._it = it; c._s = (fg + " " + it.desc).toLowerCase();
        if (it.url) {
          var i = list.length, img0 = c.querySelector("img");
          // photo host not allowed by the page's image policy (web.py CSP img-src) -> card opens the photo in a new tab instead
          img0.addEventListener("error", function () { c._bad = true; M.clear(img0.parentNode).appendChild(el("span", { "class": "ph-no", text: "Click to open photo ↗" })); });
          // 08-Dec-2026 security: open only http(s) / same-site photo URLs in the new tab (no javascript:/data:)
          c.addEventListener("click", function () { if (c._bad) { if (/^(https?:\/\/|\/(?!\/))/i.test(String(it.url))) window.open(it.url, "_blank", "noopener"); } else zoom(i); });
        }
        list.push(c); grid.appendChild(c);
      });
      cnt.textContent = fgs.length + " photos" + (miss ? " (" + miss + " without photo)" : "") + " · click a photo to enlarge, ← → to move";
      srch.addEventListener("input", function () { var t = srch.value.trim().toLowerCase(); list.forEach(function (c) { c.style.display = !t || c._s.indexOf(t) >= 0 ? "" : "none"; }); });
    }).catch(function (e) { cnt.textContent = "Could not load photos: " + (e && e.message || e); });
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
      var box = el("div", { "class": "pp-wrap" });
      M.setHeader({ title: CFG.title, sub: CFG.sub, actions: [], tiles: [], crumbs: [{ label: CFG.crumb, href: "/" }, { label: CFG.title, href: "/mis/" + CFG.id }] });
      ctx.main.appendChild(el("div", { "class": "card pp-card" }, el("div", { "class": "card-b" }, [el("div", { "class": "pp-bar" }, [tabs, search, info, clr, el("span", { style: { flex: "1" } }), colB, rst, xl]), box])));
      ctx.onLeave(function () { closePop(); });
      var tm = null; search.addEventListener("input", function () { clearTimeout(tm); tm = setTimeout(function () { q = search.value.trim().toLowerCase(); draw(); }, 200); });
      clr.addEventListener("click", function () { filters = {}; q = ""; search.value = ""; draw(); });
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
      function totals(rows) { var o = {}; T().cols.forEach(function (c) { if (c.tot === "union") { var u = {}; rows.forEach(function (r) { Object.keys((r._sets && r._sets[c.f]) || {}).forEach(function (k) { u[k] = 1; }); }); o[c.f] = Object.keys(u).length; } else if (c.tot === "sum") { var s = 0; rows.forEach(function (r) { s += num(r[c.f]) || 0; }); o[c.f] = s; } else if (c.tot === "count") { var u = {}; rows.forEach(function (r) { if (r[c.f] != null && r[c.f] !== "") u[r[c.f]] = 1; }); o[c.f] = Object.keys(u).length; } }); return o; }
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
        var title = CFG.title + " - " + t.label + " (" + rows.length + " rows)" + (Object.keys(filters).length || q ? " - filtered" : "");
        var blob = xlsx(t.label, sheetXml(title, cs, rows, totals(rows), st("widths") || {}));
        var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = CFG.file + " - " + t.label + ".xlsx";
        document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000);
      });

      function pin(t) { if (!t || !t.tHead) return; var top = 0; Array.prototype.forEach.call(t.tHead.rows, function (tr) { Array.prototype.forEach.call(tr.cells, function (th) { th.style.top = Math.floor(top) + "px"; }); top += tr.getBoundingClientRect().height; }); }
      function draw() {
        closePop();
        Object.keys(tabB).forEach(function (k) { tabB[k].className = k === tab ? "on" : ""; });
        var cs = cols(), rows = view(), tot = totals(rows), W = st("widths") || {};
        info.textContent = rows.length.toLocaleString("en-IN") + " of " + base().length.toLocaleString("en-IN") + " rows" + (CFG.refreshed && all[0] ? " · data " + (all[0][CFG.refreshed] || "") : "");
        clr.style.display = Object.keys(filters).length || q ? "" : "none";
        var t = el("table", { "class": "pp" }), cg = el("colgroup"), tw = 0;
        cs.forEach(function (c) { var w = W[c.f] || Math.max(50, Math.round(c.w * 7.5)); tw += w; cg.appendChild(el("col", { style: { width: w + "px" } })); });
        t.style.width = tw + "px"; t.appendChild(cg);
        var th = el("thead"), hr = el("tr"), trT = el("tr", { "class": "t" }), first = true, dragF = null;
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
        var tb = el("tbody"), LIM = 3000;
        rows.slice(0, LIM).forEach(function (r) {
          var tr = el("tr");
          cs.forEach(function (c) {
            var v = r[c.f], td = el("td", { "class": c.k === "n" ? "n" : c.k === "d" ? "d" : "", text: fmt(v, c.k), title: c.k === "t" && v ? String(v) : null });
            var g = c.rule ? rate(v, c.rule) : null; if (g) { td.style.background = CLR[g][0]; td.style.color = CLR[g][1]; }
            if (c.f === "FGS" && v > 0 && r._sets) {   // 04-Dec-2026: click -> all FG photos of this weave
              var a = el("a", { "class": "ph", text: fmt(v, c.k), title: "Show the " + v + " FG photos of " + (r.WEAVE01 || "(blank)") });
              a.addEventListener("click", function () { showPhotos("WEAVE 1: " + (r.WEAVE01 || "(blank)") + (T().type ? " · " + T().label : ""), Object.keys(r._sets.FGS)); });
              M.clear(td).appendChild(a);
            }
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
