/* pulse-bmxl.js - 26-Nov-2026 piyush (user: "excel download on B&M PD and PPT TO PO reports, whole data, best format with colours,
   visible to everyone who has access to the folder, incl. Arun Mahapatro"). Replaces pulse-pdxl.js (18-Nov, Mohit Kumar).

   Shows "Download Excel" on every report that is in B&M > PRODUCT DEVELOPMENT or B&M > PPT TO PO (or a sub-folder of them),
   for EVERY viewer who can see that folder: the viewer's own folder tree (/api/v1/reports/tree, which already hides folders
   and items the viewer may not see) decides, so whoever has the folder gets the button, nobody else.
     - Masters pages (/masters/view/<code>): viewers with masters.export keep the server's export (department layout, all rows),
       relabelled "Download Excel"; everyone else gets a button that builds the same kind of file in the browser from
       /api/v1/masters/<code>/rows (their own access, current search + filters + sort), up to 60,000 rows.
     - Dynamic reports (/reports/dynamic/<id>): a "Download Excel" button (bottom right) downloads the WHOLE report: one sheet
       per tab table (every row, up to 5,000 per table = the V2Pulse maximum), report filters applied, cards on top.
   File: title + date row, dark-blue header, borders, zebra rows, Indian number format, TOTAL row, frozen header, filter buttons.
   No server change (static file). Loaded from index.html: <script defer src="/assets/pulse-bmxl.js?v=..."></script>.
   Undo: put the pulse-pdxl.js tag back in its place. To add a folder: add its id to FOLDERS or its top name to NAMES. */
(function () {
  "use strict";
  if (window.__pulseBmXl) return;
  window.__pulseBmXl = true;
  var TREE = "dept:SOURCING";
  var FOLDERS = ["b8cc0b1a-f789-466d-9121-75b8d0ba3565", "62e8587f-d5c9-4048-9bbd-376182b017f3"];  // PRODUCT DEVELOPMENT, PPT TO PO
  var NAMES = /^(PRODUCT DEVELOPMENT|PPT TO PO)$/i;          // same folders by name (top level), in case an id changes
  var PD_CODES = /^(pd-wip-report|crtn-wip-dd03|routing-done-dd03)$|dd03/;   // pulse-pdxl.js rule, kept so nothing loses the button
  var LABEL = " Download Excel";
  var TITLE = "Download this report as an Excel file (.xlsx) - all rows, formatted";
  var SIZE = 500, MAX_MASTER_ROWS = 60000, BI_LIMIT = 5000;

  // ------------------------------------------------------------------ which reports: the viewer's own tree
  var scope = null, scopeAt = 0, scopeBusy = null;
  function getJson(url, opt) {
    return fetch(url, Object.assign({ credentials: "same-origin", headers: { Accept: "application/json" } }, opt || {})).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (b) {
        if (!r.ok) throw new Error((b && (b.detail || b.error || b.message)) || ("HTTP " + r.status)); return b;
      });
    });
  }
  function data(b) { return b && b.data !== undefined ? b.data : b; }
  function loadScope() {
    if (scope && Date.now() - scopeAt < 600000) return Promise.resolve(scope);
    if (scopeBusy) return scopeBusy;
    scopeBusy = getJson("/api/v1/reports/tree?tree=" + encodeURIComponent(TREE)).then(function (b) {
      var d = data(b) || {}, fs = d.folders || [], items = d.items || [], ok = {}, kids = {};
      fs.forEach(function (f) { (kids[f.parent_id || ""] = kids[f.parent_id || ""] || []).push(f.id); });
      fs.forEach(function (f) { if (FOLDERS.indexOf(f.id) >= 0 || (!f.parent_id && NAMES.test(String(f.name || "").trim()))) ok[f.id] = 1; });
      var stack = Object.keys(ok);
      while (stack.length) { var id = stack.pop(); (kids[id] || []).forEach(function (k) { if (!ok[k]) { ok[k] = 1; stack.push(k); } }); }
      var s = { masters: {}, reports: {} };
      items.forEach(function (it) {
        if (!ok[it.folder_id]) return;
        if (it.master && it.master.code) s.masters[it.master.code] = 1;
        var u = String(it.url || ""), m;
        if ((m = /\/reports\/dynamic\/([0-9a-f-]{36})/i.exec(u))) s.reports[m[1].toLowerCase()] = 1;
        if ((m = /\/masters\/view\/([^\/?#]+)/.exec(u))) s.masters[decodeURIComponent(m[1])] = 1;
      });
      scope = s; scopeAt = Date.now(); scopeBusy = null; return s;
    }).catch(function () { scopeBusy = null; scope = scope || { masters: {}, reports: {} }; scopeAt = Date.now() - 540000; return scope; });
    return scopeBusy;
  }
  function page() {
    var p = location.pathname, m;
    if ((m = /^\/masters\/view\/([^\/?#]+)/.exec(p))) return { kind: "master", id: decodeURIComponent(m[1]) };
    if ((m = /^\/reports\/dynamic\/([0-9a-f-]{36})/i.exec(p))) return { kind: "report", id: m[1].toLowerCase() };
    return null;
  }

  // ------------------------------------------------------------------ .xlsx writer (no library): zip + sheets + styles
  var CRC = (function () { var t = new Uint32Array(256); for (var n = 0; n < 256; n++) { var c = n; for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  function crc32(b) { var c = 0xFFFFFFFF; for (var i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }
  function deflate(u8) {   // deflate-raw where the browser has it (smaller files), else stored
    if (typeof CompressionStream !== "function") return Promise.resolve(null);
    try {
      var cs = new CompressionStream("deflate-raw");
      var out = new Blob([u8]).stream().pipeThrough(cs);
      return new Response(out).arrayBuffer().then(function (ab) { return new Uint8Array(ab); }).catch(function () { return null; });
    } catch (e) { return Promise.resolve(null); }
  }
  function zip(files) {    // files: [{name, data: Uint8Array}] -> Promise<Blob>
    var enc = new TextEncoder();
    return Promise.all(files.map(function (f) { return deflate(f.data); })).then(function (packed) {
      var parts = [], central = [], off = 0, cdSize = 0;
      function u16(v) { return [v & 255, (v >>> 8) & 255]; }
      function u32(v) { return [v & 255, (v >>> 8) & 255, (v >>> 16) & 255, (v >>> 24) & 255]; }
      files.forEach(function (f, i) {
        var nm = enc.encode(f.name), crc = crc32(f.data), raw = f.data.length, p = packed[i], meth = p ? 8 : 0, body = p || f.data;
        var head = [].concat(u32(0x04034b50), u16(20), u16(0x0800), u16(meth), u16(0), u16(0x21), u32(crc), u32(body.length), u32(raw), u16(nm.length), u16(0));
        parts.push(new Uint8Array(head), nm, body);
        var c = new Uint8Array([].concat(u32(0x02014b50), u16(20), u16(20), u16(0x0800), u16(meth), u16(0), u16(0x21), u32(crc), u32(body.length), u32(raw),
          u16(nm.length), u16(0), u16(0), u16(0), u16(0), u32(0), u32(off)));
        central.push(c, nm); cdSize += c.length + nm.length;
        off += head.length + nm.length + body.length;
      });
      var end = new Uint8Array([].concat(u32(0x06054b50), u16(0), u16(0), u16(files.length), u16(files.length), u32(cdSize), u32(off), u16(0)));
      return new Blob(parts.concat(central, [end]), { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
    });
  }
  function esc(s) { return String(s).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function colName(i) { var s = ""; i++; while (i > 0) { var m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = Math.floor((i - 1) / 26); } return s; }
  // style ids (cellXfs below): 1 title, 2 note, 3 header, 4/5 text, 6/7 integer, 8/9 decimal, 10/11 date, 12/13 date-time,
  // 14 TOTAL label, 15 TOTAL integer, 16 TOTAL decimal  (odd = zebra row)
  var STYLES = '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
    '<numFmts count="4"><numFmt numFmtId="164" formatCode="dd-mm-yyyy"/><numFmt numFmtId="165" formatCode="dd-mm-yyyy hh:mm"/>' +
    '<numFmt numFmtId="166" formatCode="#,##,##0"/><numFmt numFmtId="167" formatCode="#,##,##0.00"/></numFmts>' +
    '<fonts count="5"><font><sz val="10"/><name val="Calibri"/></font><font><b/><sz val="13"/><color rgb="FF1F4E78"/><name val="Calibri"/></font>' +
    '<font><i/><sz val="9"/><color rgb="FF595959"/><name val="Calibri"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>' +
    '<font><b/><sz val="10"/><name val="Calibri"/></font></fonts>' +
    '<fills count="5"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FF1F4E78"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFEEF3FA"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFFF2CC"/><bgColor indexed="64"/></patternFill></fill></fills>' +
    '<borders count="2"><border/><border><left style="thin"><color rgb="FFBFBFBF"/></left><right style="thin"><color rgb="FFBFBFBF"/></right>' +
    '<top style="thin"><color rgb="FFBFBFBF"/></top><bottom style="thin"><color rgb="FFBFBFBF"/></bottom></border></borders>' +
    '<cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="17">' +
    '<xf/>' +
    '<xf fontId="1" applyFont="1"/>' +
    '<xf fontId="2" applyFont="1"/>' +
    '<xf fontId="3" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment wrapText="1" vertical="center" horizontal="center"/></xf>' +
    '<xf borderId="1" applyBorder="1"/><xf fillId="3" borderId="1" applyFill="1" applyBorder="1"/>' +
    '<xf numFmtId="166" borderId="1" applyNumberFormat="1" applyBorder="1"/><xf numFmtId="166" fillId="3" borderId="1" applyNumberFormat="1" applyFill="1" applyBorder="1"/>' +
    '<xf numFmtId="167" borderId="1" applyNumberFormat="1" applyBorder="1"/><xf numFmtId="167" fillId="3" borderId="1" applyNumberFormat="1" applyFill="1" applyBorder="1"/>' +
    '<xf numFmtId="164" borderId="1" applyNumberFormat="1" applyBorder="1"><alignment horizontal="center"/></xf><xf numFmtId="164" fillId="3" borderId="1" applyNumberFormat="1" applyFill="1" applyBorder="1"><alignment horizontal="center"/></xf>' +
    '<xf numFmtId="165" borderId="1" applyNumberFormat="1" applyBorder="1"><alignment horizontal="center"/></xf><xf numFmtId="165" fillId="3" borderId="1" applyNumberFormat="1" applyFill="1" applyBorder="1"><alignment horizontal="center"/></xf>' +
    '<xf fontId="4" fillId="4" borderId="1" applyFont="1" applyFill="1" applyBorder="1"/>' +
    '<xf numFmtId="166" fontId="4" fillId="4" borderId="1" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1"/>' +
    '<xf numFmtId="167" fontId="4" fillId="4" borderId="1" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1"/>' +
    '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>';

  function str(ref, v, s) { return '<c r="' + ref + '" t="inlineStr"' + (s ? ' s="' + s + '"' : "") + '><is><t xml:space="preserve">' + esc(v) + "</t></is></c>"; }
  function num(ref, n, s) { return '<c r="' + ref + '" s="' + s + '"><v>' + n + "</v></c>"; }
  function serial(v) {
    var d = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?/.exec(String(v));
    if (!d) return null;
    var x = Date.UTC(+d[1], +d[2] - 1, +d[3]) / 86400000 + 25569;
    return { v: x + (d[4] ? (+d[4] * 3600 + +d[5] * 60 + +(d[6] || 0)) / 86400 : 0), time: !!d[4] && (+d[4] || +d[5]) };
  }
  // sheet = {name, title, note, cols: [{label, kind: "text"|"num"|"date", total: bool}], rows: [[...]]}
  function sheetXml(sh) {
    var n = sh.cols.length, last = colName(Math.max(n - 1, 0)), H = 3, x = [], dec = sh.cols.map(function () { return false; });
    sh.rows.forEach(function (r) { sh.cols.forEach(function (c, i) { var v = r[i]; if (typeof v === "number" && v % 1 !== 0) dec[i] = true; }); });
    var widths = sh.cols.map(function (c) { return Math.max.apply(null, String(c.label).split(/\s+/).map(function (w) { return w.length; }).concat([6])) + 3; });
    sh.rows.slice(0, 800).forEach(function (r) { r.forEach(function (v, i) { if (v != null) { var L = String(v).length + 2; if (L > widths[i]) widths[i] = L; } }); });
    x.push('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">');
    x.push('<sheetViews><sheetView workbookViewId="0"><pane ySplit="' + H + '" topLeftCell="A' + (H + 1) + '" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>');
    x.push('<sheetFormatPr defaultRowHeight="15"/><cols>');
    widths.forEach(function (w, i) { x.push('<col min="' + (i + 1) + '" max="' + (i + 1) + '" width="' + Math.min(Math.max(w, 8), 48) + '" customWidth="1"/>'); });
    x.push("</cols><sheetData>");
    x.push('<row r="1" ht="20" customHeight="1">' + str("A1", sh.title, 1) + "</row>");
    x.push('<row r="2">' + str("A2", sh.note, 2) + "</row>");
    x.push('<row r="3" ht="32" customHeight="1">');
    sh.cols.forEach(function (c, i) { x.push(str(colName(i) + "3", c.label, 3)); });
    x.push("</row>");
    var sums = sh.cols.map(function () { return 0; });
    sh.rows.forEach(function (r, j) {
      var rn = H + 1 + j, z = j % 2; x.push('<row r="' + rn + '">');
      sh.cols.forEach(function (c, i) {
        var ref = colName(i) + rn, v = r[i];
        if (v === null || v === undefined || v === "") { x.push('<c r="' + ref + '" s="' + (4 + z) + '"/>'); return; }
        if (c.kind === "date") { var d = serial(v); if (d) { x.push(num(ref, d.v, (d.time ? 12 : 10) + z)); return; } }
        if (typeof v === "number" || (c.kind === "num" && v !== "" && isFinite(Number(v)))) {
          var nv = Number(v); if (c.total) sums[i] += nv;
          x.push(num(ref, nv, (dec[i] ? 8 : 6) + z)); return;
        }
        if (typeof v === "boolean") v = v ? "Yes" : "No";
        x.push(str(ref, typeof v === "string" ? v.trim() : v, 4 + z));
      });
      x.push("</row>");
    });
    var lastRow = H + sh.rows.length;
    if (sh.rows.length && sh.cols.some(function (c) { return c.total; })) {
      var tr = lastRow + 1; x.push('<row r="' + tr + '">');
      sh.cols.forEach(function (c, i) {
        var ref = colName(i) + tr;
        if (c.total) x.push(num(ref, Math.round(sums[i] * 100) / 100, dec[i] ? 16 : 15));
        else x.push(i === 0 ? str(ref, "TOTAL", 14) : '<c r="' + ref + '" s="14"/>');
      });
      x.push("</row>");
    }
    x.push("</sheetData>");
    if (n) x.push('<autoFilter ref="A' + H + ":" + last + Math.max(lastRow, H) + '"/>');
    x.push('<pageMargins left="0.4" right="0.4" top="0.5" bottom="0.5" header="0.3" footer="0.3"/><pageSetup orientation="landscape" fitToWidth="1" fitToHeight="0"/></worksheet>');
    return { xml: x.join(""), filter: "$A$" + H + ":$" + last + "$" + Math.max(lastRow, H) };
  }
  function workbook(sheets) {   // -> Promise<Blob>
    var enc = new TextEncoder(), H = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', used = {};
    sheets.forEach(function (s) {
      var b = String(s.name || "Sheet").replace(/[\\\/\?\*\[\]:]/g, " ").replace(/^'+|'+$/g, "").trim().slice(0, 31) || "Sheet", nm = b, k = 2;
      while (used[nm.toLowerCase()]) { var suf = " (" + k++ + ")"; nm = b.slice(0, 31 - suf.length) + suf; }
      used[nm.toLowerCase()] = 1; s.sheetName = nm;
    });
    var built = sheets.map(sheetXml);
    var ct = '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>';
    var wbS = "", rel = "", dn = "";
    sheets.forEach(function (s, i) {
      ct += '<Override PartName="/xl/worksheets/sheet' + (i + 1) + '.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>';
      wbS += '<sheet name="' + esc(s.sheetName) + '" sheetId="' + (i + 1) + '" r:id="rId' + (i + 1) + '"/>';
      rel += '<Relationship Id="rId' + (i + 1) + '" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet' + (i + 1) + '.xml"/>';
      if (s.cols.length) dn += '<definedName name="_xlnm._FilterDatabase" localSheetId="' + i + '" hidden="1">\'' + esc(s.sheetName.replace(/'/g, "''")) + "'!" + built[i].filter + "</definedName>";
    });
    rel += '<Relationship Id="rId' + (sheets.length + 1) + '" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>';
    var F = function (name, s) { return { name: name, data: enc.encode(s) }; };
    var files = [
      F("[Content_Types].xml", H + ct + "</Types>"),
      F("_rels/.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'),
      F("xl/workbook.xml", H + '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>' + wbS + "</sheets>" + (dn ? "<definedNames>" + dn + "</definedNames>" : "") + "</workbook>"),
      F("xl/_rels/workbook.xml.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + rel + "</Relationships>"),
      F("xl/styles.xml", H + STYLES)
    ];
    built.forEach(function (b, i) { files.push(F("xl/worksheets/sheet" + (i + 1) + ".xml", b.xml)); });
    return zip(files);
  }
  function stamp() { var d = new Date(), p = function (n) { return (n < 10 ? "0" : "") + n; }; return { file: d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()), text: p(d.getDate()) + "-" + p(d.getMonth() + 1) + "-" + d.getFullYear() + " " + p(d.getHours()) + ":" + p(d.getMinutes()) }; }
  function save(blob, name) {
    var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name;
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 10000);
  }
  function fileName(s) { return String(s || "report").replace(/[^\w\- ]+/g, " ").replace(/\s+/g, " ").trim().replace(/ /g, "_").slice(0, 80) || "report"; }

  // ------------------------------------------------------------------ masters page (viewer's own rows API)
  function downloadMaster(code, say) {
    var sp = new URLSearchParams(location.search), qs = new URLSearchParams();
    ["q", "sort", "dir"].forEach(function (k) { if (sp.get(k)) qs.set(k, sp.get(k)); });
    if (sp.get("f")) { try { var fl = JSON.parse(sp.get("f")); if (Array.isArray(fl) && fl.length) qs.set("filters", JSON.stringify(fl)); } catch (e) { /* */ } }
    qs.set("size", SIZE);
    var base = "/api/v1/masters/" + encodeURIComponent(code);
    return getJson(base).then(function (mb) {
      var m = data(mb) || {}, cols = (m.columns || []).filter(function (x) { return !x.hidden; }), rows = [], pg = 1, total = 0;
      function next() {
        qs.set("page", pg);
        return getJson(base + "/rows?" + qs.toString()).then(function (b) {
          var d = data(b) || [], meta = b.meta || b;
          rows = rows.concat(d); total = meta.total || total;
          var pages = meta.pages || 1;
          say(" Preparing... " + rows.length.toLocaleString("en-IN") + (total ? " of " + Number(total).toLocaleString("en-IN") : ""));
          if (pg < pages && rows.length < MAX_MASTER_ROWS && d.length) { pg++; return next(); }
          return pg < pages;
        });
      }
      return next().then(function (capped) {
        var st = stamp();
        var kinds = cols.map(function (c) { var t = String(c.type || "").toLowerCase(); return /date|time/.test(t) ? "date" : /num|int|dec|float|money|qty/.test(t) ? "num" : "text"; });
        var sheet = { name: "DATA", title: (m.name || code).toUpperCase(),
          note: "Downloaded " + st.text + " IST  |  " + rows.length.toLocaleString("en-IN") + " rows" + (capped ? " (first " + rows.length.toLocaleString("en-IN") + " - use filters for the rest)" : "") + (sp.get("q") || sp.get("f") ? "  |  with your search / filters" : ""),
          cols: cols.map(function (c, i) { return { label: c.label || c.name, kind: kinds[i], total: false }; }),
          rows: rows.map(function (r) { return cols.map(function (c) { return r[c.name]; }); }) };
        return workbook([sheet]).then(function (blob) {
          save(blob, fileName(m.name || code) + "_" + st.file + ".xlsx");
          if (capped) alert("Downloaded the first " + rows.length.toLocaleString("en-IN") + " rows. Use filters to narrow the report for the rest.");
        });
      });
    });
  }

  // ------------------------------------------------------------------ dynamic report (whole report, every tab)
  function csrf() { var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/); return m ? decodeURIComponent(m[1]) : ""; }
  function query(body) {
    return getJson("/api/v1/bi/query", { method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json", "X-CSRF-Token": csrf() }, body: JSON.stringify(body) })
      .then(function (b) { return data(b) || {}; });
  }
  function downloadReport(rid, say) {
    return getJson("/api/v1/bi/reports/" + rid).then(function (rb) {
      var r = data(rb) || {}, def = r.definition || {}, pages = def.pages || [];
      var filters = (def.filters || []).filter(function (f) { return f && f.values && f.values.length; }).map(function (f) { return { dim: f.dim, op: f.op || "in", values: f.values }; });
      return getJson("/api/v1/bi/datasets/" + encodeURIComponent(r.dataset)).then(function (db) {
        var ds = data(db) || {}, dl = {}, ml = {};
        (ds.dimensions || []).forEach(function (d) { dl[d.key] = d; });
        (ds.measures || []).forEach(function (m) { ml[m.key] = m; });
        var jobs = [];
        pages.forEach(function (p) {
          var vis = (p.visuals || []).filter(function (v) { return v.type !== "kpi" && (v.dims || []).length + (v.measures || []).length; });
          var tables = vis.filter(function (v) { return v.type === "table" || v.type === "matrix"; });
          (tables.length ? tables : vis).forEach(function (v) { jobs.push({ page: p, v: v, n: tables.length || vis.length, kpis: (p.visuals || []).filter(function (k) { return k.type === "kpi"; }) }); });
        });
        if (!jobs.length) throw new Error("this report has no tables to download");
        var sheets = [], st = stamp(), i = 0;
        function one() {
          if (i >= jobs.length) return Promise.resolve();
          var j = jobs[i++], v = j.v, dims = v.dims || [], ms = v.measures || [];
          say(" Preparing... " + i + " of " + jobs.length);
          var kp = Promise.all(j.kpis.map(function (k) {
            return query({ dataset: r.dataset, dims: [], measures: k.measures || [], filters: filters, limit: 1 })
              .then(function (d) { var row = (d.rows || [])[0] || []; return k.title + ": " + (row[0] == null ? "-" : Number(row[0]).toLocaleString("en-IN")); })
              .catch(function () { return ""; });
          }));
          var tq = query({ dataset: r.dataset, dims: dims, measures: ms, filters: filters, sort: v.sort || undefined, limit: BI_LIMIT });
          return Promise.all([kp, tq]).then(function (res) {
            var rows = (res[1].rows || []).filter(function (row) {   // drop the blank catch-all row (other statuses folded into one)
              var blankDims = dims.every(function (d, k) { return row[k] === null || row[k] === undefined || row[k] === ""; });
              var zero = ms.every(function (m, k) { var x = row[dims.length + k]; return x === null || x === undefined || Number(x) === 0; });
              return !(dims.length && blankDims && zero);
            });
            var cols = dims.map(function (d) { var x = dl[d] || {}; return { label: x.label || d, kind: x.type === "date" || x.grain ? "date" : "text", total: false }; })
              .concat(ms.map(function (m) { var x = ml[m] || {}; return { label: x.label || m, kind: "num", total: x.agg !== "avg" && !/pct|percent|ratio|rate/i.test(x.format || "") }; }));
            var kpis = res[0].filter(Boolean).join("  |  ");
            sheets.push({ name: j.n > 1 ? j.page.name + " " + (v.title || v.id) : j.page.name,
              title: (r.name || "REPORT") + " - " + (v.title || j.page.name),
              note: "Downloaded " + st.text + " IST  |  " + rows.length.toLocaleString("en-IN") + " rows" + (res[1].rows && res[1].rows.length >= BI_LIMIT ? " (V2Pulse maximum " + BI_LIMIT.toLocaleString("en-IN") + ")" : "") + (kpis ? "  |  " + kpis : ""),
              cols: cols, rows: rows });
            return one();
          });
        }
        return one().then(function () { return workbook(sheets); }).then(function (blob) { save(blob, fileName(r.name) + "_" + st.file + ".xlsx"); });
      });
    });
  }

  // ------------------------------------------------------------------ page wiring
  function makeBtn(onClick, floating) {
    var b = document.createElement("button");
    b.type = "button"; b.className = "btn btn-sm btn-primary"; b.setAttribute("data-bmxl", "1"); b.title = TITLE;
    b.appendChild(document.createTextNode("⭳" + LABEL));
    if (floating) b.style.cssText = "position:fixed;right:18px;bottom:18px;z-index:9999;padding:8px 14px;border-radius:8px;border:0;background:#1F4E78;color:#fff;font-weight:600;font-size:13px;box-shadow:0 2px 8px rgba(0,0,0,.25);cursor:pointer";
    b.addEventListener("click", function () {
      if (b.disabled) return;
      var old = b.lastChild.nodeValue; b.disabled = true;
      var say = function (t) { b.lastChild.nodeValue = t; };
      say(" Preparing...");
      Promise.resolve().then(onClick.bind(null, say))
        .catch(function (e) { alert("Download Excel failed: " + (e && e.message || e)); })
        .then(function () { b.disabled = false; b.lastChild.nodeValue = old; });
    });
    return b;
  }
  var lastKey = "";
  function run() {
    var pg = page(), mine = document.querySelector("button[data-bmxl]");
    if (!pg) { if (mine) mine.remove(); lastKey = ""; return; }
    var key = pg.kind + ":" + pg.id;
    if (mine && mine.getAttribute("data-key") !== key) { mine.remove(); mine = null; }
    loadScope().then(function (s) {
      if (page() === null || (page().kind + ":" + page().id) !== key) return;
      var inScope = pg.kind === "master" ? (!!s.masters[pg.id] || PD_CODES.test(pg.id)) : !!s.reports[pg.id];
      var cur = document.querySelector("button[data-bmxl]");
      if (!inScope) { if (cur) cur.remove(); return; }
      if (pg.kind === "master") {
        var as = document.querySelectorAll('main a.btn[href*="/masters/"][href*="/export"]');
        if (as.length) {   // viewer has masters.export: the server export is already .xlsx in the department layout
          if (cur) cur.remove();
          for (var i = 0; i < as.length; i++) {
            var a = as[i]; if (/[?&]format=csv\b/.test(a.getAttribute("href") || "")) continue;
            for (var n = a.firstChild; n; n = n.nextSibling) if (n.nodeType === 3 && /Export CSV/.test(n.nodeValue)) n.nodeValue = LABEL;
            if (a.title !== TITLE) a.title = TITLE;
          }
          return;
        }
        if (cur && cur.isConnected) return;
        var copy = document.querySelector('main button[title^="Copy a link to this view"]');
        var b = makeBtn(function (say) { return downloadMaster(pg.id, say); }, !copy);
        b.setAttribute("data-key", key);
        if (copy) copy.parentNode.insertBefore(b, copy.nextSibling); else document.body.appendChild(b);
      } else {
        if (cur && cur.isConnected) return;
        var rb = makeBtn(function (say) { return downloadReport(pg.id, say); }, true);
        rb.setAttribute("data-key", key);
        document.body.appendChild(rb);
      }
    });
  }
  var t = null;
  function soon() { if (!t) t = setTimeout(function () { t = null; try { run(); } catch (e) { /* */ } }, 120); }
  function start() {
    soon();
    try { new MutationObserver(soon).observe(document.body, { childList: true, subtree: true }); } catch (e) { /* */ }
    window.addEventListener("popstate", soon);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
