/* 18-Nov-2026 (Mohit Kumar): "Download Excel" on every B&M > PRODUCT DEVELOPMENT report (Masters pages in folder b8cc0b1a-...,
   or codes pd-wip-report / crtn-wip-dd03 / routing-done-dd03 / *dd03*), for EVERY viewer of those pages.
   - Viewers WITH masters.export already have the server's export button (it returns .xlsx since 16-11-2026, but is labelled
     "Export CSV"): it is only relabelled "Download Excel".
   - Viewers WITHOUT masters.export get a "Download Excel" button that builds the .xlsx in the browser from the same
     /api/v1/masters/{code}/rows the page shows them (their own access, current search + filters + sort; at most 20 pages of 500
     = 10,000 rows). NOTE: this deliberately extends Excel download beyond the masters.export permission for these PD
     pages only - asked by the report owner (Mohit Kumar, 18-Nov-2026: "give access to all for product dev").
   No server change. Loaded from index.html with ?v=. Undo: remove the script tag. */
(function () {
  "use strict";
  var PD_FOLDER = "b8cc0b1a-f789-466d-9121-75b8d0ba3565";
  var PD_CODES = /^(pd-wip-report|crtn-wip-dd03|routing-done-dd03)$|dd03/;
  var LABEL = " Download Excel";
  var TITLE = "Download the rows that match your search and filters as an Excel file (.xlsx)";
  var MAX_PAGES = 20, SIZE = 500;

  function code() { var m = /^\/masters\/view\/([^\/?#]+)/.exec(location.pathname); return m ? decodeURIComponent(m[1]) : null; }
  function isPd() {
    var c = code(); if (!c) return false;
    if (PD_CODES.test(c)) return true;
    return !!document.querySelector('main a[href*="folder=' + PD_FOLDER + '"]');
  }

  // ------------------------------------------------------------------ minimal .xlsx writer (zip, stored, no library)
  var CRC = (function () { var t = new Uint32Array(256); for (var n = 0; n < 256; n++) { var c = n; for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  function crc32(b) { var c = 0xFFFFFFFF; for (var i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }
  function zip(files) {   // files: [{name, data: Uint8Array}]
    var enc = new TextEncoder(), parts = [], central = [], off = 0;
    function u16(v) { return [v & 255, (v >>> 8) & 255]; }
    function u32(v) { return [v & 255, (v >>> 8) & 255, (v >>> 16) & 255, (v >>> 24) & 255]; }
    files.forEach(function (f) {
      var nm = enc.encode(f.name), crc = crc32(f.data), sz = f.data.length;
      var head = [].concat(u32(0x04034b50), u16(20), u16(0x0800), u16(0), u16(0), u16(0x21), u32(crc), u32(sz), u32(sz), u16(nm.length), u16(0));
      parts.push(new Uint8Array(head), nm, f.data);
      central.push([].concat(u32(0x02014b50), u16(20), u16(20), u16(0x0800), u16(0), u16(0), u16(0x21), u32(crc), u32(sz), u32(sz),
        u16(nm.length), u16(0), u16(0), u16(0), u16(0), u32(0), u32(off)), nm);
      off += head.length + nm.length + sz;
    });
    var cdSize = 0, cd = [];
    for (var i = 0; i < central.length; i += 2) { var h = new Uint8Array(central[i]); cd.push(h, central[i + 1]); cdSize += h.length + central[i + 1].length; }
    var end = new Uint8Array([].concat(u32(0x06054b50), u16(0), u16(0), u16(files.length), u16(files.length), u32(cdSize), u32(off), u16(0)));
    return new Blob(parts.concat(cd, [end]), { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  }
  function esc(s) { return String(s).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function colName(i) { var s = ""; i++; while (i > 0) { var m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = Math.floor((i - 1) / 26); } return s; }
  function cell(ref, v, type) {
    if (v === null || v === undefined || v === "") return "";
    if (type === "number") { var n = typeof v === "number" ? v : Number(String(v).replace(/,/g, "")); if (isFinite(n)) return '<c r="' + ref + '" s="2"><v>' + n + "</v></c>"; }
    if (type === "date" || type === "datetime") {
      var d = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?/.exec(String(v));
      if (d) {
        var serial = Date.UTC(+d[1], +d[2] - 1, +d[3]) / 86400000 + 25569;
        if (type === "datetime" && d[4]) serial += (+d[4] * 3600 + +d[5] * 60 + +(d[6] || 0)) / 86400;
        return '<c r="' + ref + '" s="' + (type === "datetime" && d[4] ? 4 : 3) + '"><v>' + serial + "</v></c>";
      }
    }
    if (typeof v === "boolean") v = v ? "Yes" : "No";
    return '<c r="' + ref + '" t="inlineStr"><is><t xml:space="preserve">' + esc(v) + "</t></is></c>";
  }
  function xlsx(cols, rows) {
    var enc = new TextEncoder(), last = colName(cols.length - 1), x = [];
    x.push('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">');
    x.push('<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>');
    cols.forEach(function (c, i) { var w = Math.max(9, Math.min(40, String(c.label || c.name).length + 3)); x.push('<col min="' + (i + 1) + '" max="' + (i + 1) + '" width="' + w + '" customWidth="1"/>'); });
    x.push('</cols><sheetData><row r="1">');
    cols.forEach(function (c, i) { x.push('<c r="' + colName(i) + '1" t="inlineStr" s="1"><is><t>' + esc(c.label || c.name) + "</t></is></c>"); });
    x.push("</row>");
    rows.forEach(function (r, j) {
      var rn = j + 2; x.push('<row r="' + rn + '">');
      cols.forEach(function (c, i) { x.push(cell(colName(i) + rn, r[c.name], c.type)); });
      x.push("</row>");
    });
    x.push('</sheetData><autoFilter ref="A1:' + last + (rows.length + 1) + '"/></worksheet>');
    var F = function (name, s) { return { name: name, data: enc.encode(s) }; };
    var H = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
    return zip([
      F("[Content_Types].xml", H + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'),
      F("_rels/.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'),
      F("xl/workbook.xml", H + '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Report" sheetId="1" r:id="rId1"/></sheets><definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">Report!$A$1:$' + last + "$" + (rows.length + 1) + "</definedName></definedNames></workbook>"),
      F("xl/_rels/workbook.xml.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'),
      F("xl/styles.xml", H + '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="2"><numFmt numFmtId="164" formatCode="dd-mm-yyyy"/><numFmt numFmtId="165" formatCode="dd-mm-yyyy hh:mm"/></numFmts><fonts count="2"><font><sz val="10"/><name val="Calibri"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF1E3A8A"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="2"><border/><border><left style="thin"><color rgb="FF808080"/></left><right style="thin"><color rgb="FF808080"/></right><top style="thin"><color rgb="FF808080"/></top><bottom style="thin"><color rgb="FF808080"/></bottom></border></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="5"><xf borderId="1" applyBorder="1"/><xf fontId="1" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment wrapText="1" vertical="center" horizontal="center"/></xf><xf numFmtId="0" borderId="1" applyBorder="1"/><xf numFmtId="164" borderId="1" applyNumberFormat="1" applyBorder="1"/><xf numFmtId="165" borderId="1" applyNumberFormat="1" applyBorder="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'),
      F("xl/worksheets/sheet1.xml", x.join("")),
    ]);
  }

  // ------------------------------------------------------------------ data (the viewer's own access, as on screen)
  function getJson(url) {
    return fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (b) { if (!r.ok) throw new Error((b && (b.detail || b.error)) || ("HTTP " + r.status)); return b; });
    });
  }
  function data(b) { return b && b.data !== undefined ? b.data : b; }
  function download(btn) {
    var c = code(), sp = new URLSearchParams(location.search), qs = new URLSearchParams();
    ["q", "sort", "dir"].forEach(function (k) { if (sp.get(k)) qs.set(k, sp.get(k)); });
    if (sp.get("f")) { try { var fl = JSON.parse(sp.get("f")); if (Array.isArray(fl) && fl.length) qs.set("filters", JSON.stringify(fl)); } catch (e) {} }
    qs.set("size", SIZE);
    var old = btn.lastChild.nodeValue; btn.disabled = true; btn.lastChild.nodeValue = " Preparing...";
    var base = "/api/v1/masters/" + encodeURIComponent(c);
    getJson(base).then(function (mb) {
      var m = data(mb), cols = (m.columns || []).filter(function (x) { return !x.hidden; }), rows = [], page = 1;
      function next() {
        qs.set("page", page);
        return getJson(base + "/rows?" + qs.toString()).then(function (b) {
          var d = data(b) || [], meta = b.meta || b;
          rows = rows.concat(d);
          var pages = meta.pages || (b.pages) || 1;
          btn.lastChild.nodeValue = " Preparing... " + rows.length;
          if (page < pages && page < MAX_PAGES && d.length) { page++; return next(); }
          return { capped: page < pages };
        });
      }
      return next().then(function (st) {
        var a = document.createElement("a"), d = new Date();
        a.href = URL.createObjectURL(xlsx(cols, rows));
        a.download = c + "-" + d.getFullYear() + String(d.getMonth() + 1).padStart(2, "0") + String(d.getDate()).padStart(2, "0") + ".xlsx";
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000);
        if (st.capped) alert("Downloaded the first " + rows.length + " rows. Use filters to narrow the report for the rest.");
      });
    }).catch(function (e) { alert("Download Excel failed: " + (e && e.message || e)); })
      .then(function () { btn.disabled = false; btn.lastChild.nodeValue = old; });
  }

  // ------------------------------------------------------------------ page wiring
  function run() {
    var mine = document.querySelector("button[data-pdxl]");
    if (!isPd()) { if (mine) mine.remove(); return; }
    var as = document.querySelectorAll('main a.btn[href*="/masters/"][href*="/export"]');
    if (as.length) {   // the viewer has masters.export: the server's button already gives .xlsx - relabel it
      if (mine) mine.remove();
      for (var i = 0; i < as.length; i++) {
        var a = as[i];
        if (/[?&]format=csv\b/.test(a.getAttribute("href") || "")) continue;
        for (var n = a.firstChild; n; n = n.nextSibling) if (n.nodeType === 3 && /Export CSV/.test(n.nodeValue)) n.nodeValue = LABEL;
        if (a.title !== TITLE) a.title = TITLE;
      }
      return;
    }
    if (mine && mine.isConnected) return;
    var copy = document.querySelector('main button[title^="Copy a link to this view"]');
    if (!copy) return;
    var b = document.createElement("button");
    b.type = "button"; b.className = "btn btn-sm btn-primary"; b.setAttribute("data-pdxl", "1"); b.title = TITLE + " (up to " + (MAX_PAGES * SIZE).toLocaleString("en-IN") + " rows)";
    b.appendChild(document.createTextNode("⭳" + LABEL));
    b.addEventListener("click", function () { if (!b.disabled) download(b); });
    copy.parentNode.insertBefore(b, copy.nextSibling);
  }
  var t = null;
  function soon() { if (!t) t = setTimeout(function () { t = null; try { run(); } catch (e) {} }, 80); }
  function start() {
    soon();
    try { new MutationObserver(soon).observe(document.body, { childList: true, subtree: true, characterData: true }); } catch (e) {}
    window.addEventListener("popstate", soon);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
