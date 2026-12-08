/* pulse-scrapxl.js - Excel features on "AUDIT SCRAP SALE REPORT - Consolidate" ONLY (23-Nov-2026, Soumya).
   Scope: the dynamic report whose name is exactly that (read once from /api/v1/bi/reports/<id>); nothing else changes.
   1. "Download Excel": a real .xlsx of the rows the table shows - same filters the table last asked V2Pulse for (date range,
      zone/region/store, bill type, article and the column filters on the text columns), block headings merged on row 1,
      headings on row 2, TOTAL on row 3, Excel filter + frozen panes. Number-column filters (qty/value) and "Find a row"
      are screen-only and not applied to the file.
   2. Sum / Count / Average bar (like Excel's status bar): click a cell, shift+click or drag to select a range.
      Ctrl+C copies the selected range (tab separated, pastes into Excel). Esc clears.
   3. "Freeze up to <column>" (remembered in this browser) + Excel look: coloured block headings, zebra rows,
      Total row highlighted, negative numbers red.
   No server change, no data change. Loaded from index.html with ?v=. Undo: remove the script tag. Source: REPORTS\reports. */
(function () {
  "use strict";
  if (window.__scrapXL) return;
  window.__scrapXL = true;
  var TITLE = "AUDIT SCRAP SALE REPORT - Consolidate";
  var DS = "audit_scrap_sale_consolidate_xl";
  var FKEY = "pulse.scrapxl.freeze";
  var names = {};          // report id -> name
  var lastFilters = null;  // filters of the table's latest line-level query

  /* ---------- remember the filters the table sends (the app keeps slicers in its own state) ---------- */
  var of = window.fetch;
  window.fetch = function (input, init) {
    try {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      if (/\/api\/v1\/bi\/query/.test(url) && init && typeof init.body === "string") {
        var b = JSON.parse(init.body);
        if (b && b.dataset === DS && Array.isArray(b.filters) && Array.isArray(b.dims) && (b.dims[0] === "line" || !b.dims.length)) {
          var f = b.filters.filter(function (x) { return x && x.dim !== "line"; });   // drop the table's own paging filters
          if (b.dims[0] === "line" || !lastFilters) lastFilters = f;
        }
      }
    } catch (e) { /* never break the app's own request */ }
    return of.apply(this, arguments);
  };

  function rid() { var m = /^\/reports\/dynamic\/([0-9a-f-]{36})/i.exec(location.pathname); return m ? m[1] : null; }
  function ours() {
    var id = rid(); if (!id) return false;
    if (names[id] === undefined) {
      names[id] = "?";
      of("/api/v1/bi/reports/" + id, { credentials: "same-origin", headers: { Accept: "application/json" } })
        .then(function (r) { return r.json(); }).then(function (j) { var d = j && j.data ? j.data : j; names[id] = (d && d.name) || ""; tick(); })
        .catch(function () { names[id] = ""; });
      return false;
    }
    return names[id] === TITLE;
  }

  /* ---------- styles ---------- */
  var css = document.createElement("style");
  css.textContent = [
    "table.sx-xl thead tr:first-child th{color:#fff;font-weight:700;letter-spacing:.03em}",
    "table.sx-xl thead th.sx-b0{background:#1e3a8a!important}table.sx-xl thead th.sx-b1{background:#0f766e!important}",
    "table.sx-xl thead th.sx-b2{background:#15803d!important}table.sx-xl thead th.sx-b3{background:#6d28d9!important}",
    "table.sx-xl thead th.sx-b0 button,table.sx-xl thead th.sx-b1 button,table.sx-xl thead th.sx-b2 button,table.sx-xl thead th.sx-b3 button{color:#fff}",
    "table.sx-xl tbody tr:nth-child(even) td{background-color:var(--surface-2)}",
    "table.sx-xl tbody tr:hover td{background-color:rgba(59,130,246,.10)}",
    "table.sx-xl tr.sx-tot td{background:#fde68a!important;color:#111!important;font-weight:700}",
    "table.sx-xl td.sx-neg{color:#dc2626!important}",
    "table.sx-xl td.sx-sel{background:rgba(59,130,246,.28)!important;outline:1px solid rgba(59,130,246,.9);outline-offset:-1px}",
    "table.sx-xl.sx-drag{user-select:none}",
    ".sx-bar{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:0 0 6px;font-size:12px}",
    ".sx-bar button,.sx-bar select{font:inherit;font-size:12px;padding:3px 10px;border-radius:6px;border:1px solid var(--border);background:var(--surface);color:var(--fg,inherit);cursor:pointer}",
    ".sx-bar button.sx-dl{background:#15803d;border-color:#15803d;color:#fff;font-weight:600}",
    ".sx-bar button:disabled{opacity:.6;cursor:default}",
    ".sx-stat{position:fixed;right:16px;bottom:10px;z-index:60;background:#111827;color:#f9fafb;border-radius:8px;padding:6px 12px;font-size:12px;",
    "box-shadow:0 6px 20px rgba(0,0,0,.3);display:flex;gap:14px;font-variant-numeric:tabular-nums}.sx-stat[hidden]{display:none}",
  ].join("");
  document.head.appendChild(css);

  /* ---------- helpers ---------- */
  function table() { return document.querySelector("table.data.compact.xl.tree"); }
  function num(td) {
    var s = (td.textContent || "").trim().replace(/[,\s]/g, "").replace(/^−/, "-");
    if (!s || s === "—" || !/^-?\d*\.?\d+(e[-+]?\d+)?%?$/i.test(s)) return null;
    var n = parseFloat(s); return isFinite(n) ? n : null;
  }
  function fmt(n) { return n.toLocaleString("en-IN", { maximumFractionDigits: 2 }); }
  function grid(t) {   // body rows as arrays of cells (skips the "Show more" row)
    return Array.prototype.filter.call(t.tBodies[0] ? t.tBodies[0].rows : [], function (r) { return r.cells.length > 2; })
      .map(function (r) { return Array.prototype.slice.call(r.cells); });
  }

  /* ---------- 1. Excel look ---------- */
  function look(t) {
    t.classList.add("sx-xl");
    var hr = t.tHead && t.tHead.rows;
    if (hr && hr.length > 1) {
      var k = 0;
      Array.prototype.forEach.call(hr[0].cells, function (th, i) { if (i === 0) return; th.classList.add("sx-b" + (k++ % 4)); });
    }
    grid(t).forEach(function (cells) {
      var tr = cells[0].parentNode;
      if (/^Total$/i.test((cells[0].textContent || "").trim())) tr.classList.add("sx-tot");
      cells.forEach(function (td) { var n = num(td); td.classList.toggle("sx-neg", n !== null && n < 0); });
    });
  }

  /* ---------- 2. Freeze up to a column ---------- */
  function headRow(t) { return t.tHead.rows[t.tHead.rows.length - 1]; }
  function freeze(t) {
    var upto = +(localStorage.getItem(FKEY) || 0) || 0;   // index in the heading row (0 = only the row column)
    var hr = headRow(t), lefts = [], x = 0;
    for (var i = 0; i < hr.cells.length; i++) { lefts.push(x); x += hr.cells[i].offsetWidth; }
    var rows = Array.prototype.slice.call(t.tHead.rows).concat(Array.prototype.slice.call(t.tBodies[0] ? t.tBodies[0].rows : []));
    rows.forEach(function (tr) {
      var c = 0, inHead = tr.parentNode === t.tHead;
      Array.prototype.forEach.call(tr.cells, function (cell) {
        var span = cell.colSpan || 1, on = c > 0 && c + span - 1 <= upto;
        if (on) {
          cell.style.position = "sticky"; cell.style.left = lefts[c] + "px"; cell.style.zIndex = inHead ? "4" : "2";
          if (!inHead && !cell.classList.contains("sx-sel")) cell.style.backgroundColor = cell.style.backgroundColor || "var(--surface)";
          cell.dataset.sxf = "1";
        } else if (cell.dataset.sxf) {
          cell.style.position = ""; cell.style.left = ""; cell.style.zIndex = ""; cell.style.backgroundColor = ""; delete cell.dataset.sxf;
        }
        c += span;
      });
    });
  }

  /* ---------- 3. Selection: Sum / Count / Average, Ctrl+C ---------- */
  var sel = null, drag = false, stat = document.createElement("div");
  stat.className = "sx-stat"; stat.hidden = true; document.body.appendChild(stat);
  function pos(td) { var tr = td.parentNode; return { r: Array.prototype.indexOf.call(tr.parentNode.rows, tr), c: td.cellIndex }; }
  function paint(t) {
    Array.prototype.forEach.call(t.querySelectorAll("td.sx-sel"), function (td) { td.classList.remove("sx-sel"); });
    if (!sel) { stat.hidden = true; return; }
    var r0 = Math.min(sel.a.r, sel.b.r), r1 = Math.max(sel.a.r, sel.b.r), c0 = Math.min(sel.a.c, sel.b.c), c1 = Math.max(sel.a.c, sel.b.c);
    var body = t.tBodies[0].rows, sum = 0, n = 0, cnt = 0, cells = 0;
    for (var r = r0; r <= r1 && r < body.length; r++) for (var c = c0; c <= c1 && c < body[r].cells.length; c++) {
      var td = body[r].cells[c]; td.classList.add("sx-sel"); cells++;
      var txt = (td.textContent || "").trim(); if (txt && txt !== "—") cnt++;
      var v = num(td); if (v !== null) { sum += v; n++; }
    }
    if (cells < 2) { stat.hidden = true; return; }
    var html = "<span>Count <b>" + cnt + "</b></span>" + (n ? "<span>Sum <b>" + fmt(sum) + "</b></span><span>Average <b>" + fmt(sum / n) + "</b></span>" : "");
    if (stat.innerHTML !== html) stat.innerHTML = html;     // only when it changes (the page observer would loop otherwise)
    stat.hidden = false;
  }
  document.addEventListener("mousedown", function (e) {
    var t = table(); if (!t || !t.classList.contains("sx-xl")) return;
    var td = e.target.closest && e.target.closest("td");
    if (!td || !t.tBodies[0] || !t.tBodies[0].contains(td) || e.target.closest("button,a,input")) { if (e.isTrusted && !(e.target.closest && e.target.closest(".sx-bar,.sx-stat"))) { sel = null; paint(t); } return; }
    var p = pos(td);
    if (e.shiftKey && sel) sel.b = p; else sel = { a: p, b: p };
    drag = e.isTrusted && e.button === 0; if (drag) t.classList.add("sx-drag");
    paint(t);
  }, true);
  document.addEventListener("mouseover", function (e) {
    if (!drag || !sel) return;
    var t = table(), td = e.target.closest && e.target.closest("td");
    if (t && td && t.tBodies[0] && t.tBodies[0].contains(td)) { sel.b = pos(td); paint(t); }
  }, true);
  document.addEventListener("mouseup", function () { if (drag) { drag = false; var t = table(); if (t) t.classList.remove("sx-drag"); } }, true);
  document.addEventListener("keydown", function (e) {
    var t = table(); if (!t || !sel || !t.classList.contains("sx-xl")) return;
    var tag = e.target && e.target.tagName; if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    if (e.key === "Escape") { sel = null; paint(t); return; }
    if ((e.ctrlKey || e.metaKey) && (e.key === "c" || e.key === "C")) {
      var r0 = Math.min(sel.a.r, sel.b.r), r1 = Math.max(sel.a.r, sel.b.r), c0 = Math.min(sel.a.c, sel.b.c), c1 = Math.max(sel.a.c, sel.b.c), out = [], body = t.tBodies[0].rows;
      for (var r = r0; r <= r1 && r < body.length; r++) {
        var line = [];
        for (var c = c0; c <= c1 && c < body[r].cells.length; c++) { var v = num(body[r].cells[c]); var s = (body[r].cells[c].textContent || "").trim(); line.push(v !== null ? String(v) : s === "—" ? "" : s); }
        out.push(line.join("\t"));
      }
      try { navigator.clipboard.writeText(out.join("\r\n")); e.preventDefault(); } catch (er) { /* clipboard blocked */ }
    }
  }, true);

  /* ---------- 4. Download Excel (.xlsx built in the browser) ---------- */
  var CRC = (function () { var t = new Uint32Array(256); for (var n = 0; n < 256; n++) { var c = n; for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  function crc32(b) { var c = 0xFFFFFFFF; for (var i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }
  function zip(files) {
    var enc = new TextEncoder(), parts = [], central = [], off = 0;
    function u16(v) { return [v & 255, (v >>> 8) & 255]; }
    function u32(v) { return [v & 255, (v >>> 8) & 255, (v >>> 16) & 255, (v >>> 24) & 255]; }
    files.forEach(function (f) {
      var nm = enc.encode(f.name), crc = crc32(f.data), sz = f.data.length;
      var head = [].concat(u32(0x04034b50), u16(20), u16(0x0800), u16(0), u16(0), u16(0x21), u32(crc), u32(sz), u32(sz), u16(nm.length), u16(0));
      parts.push(new Uint8Array(head), nm, f.data);
      central.push(new Uint8Array([].concat(u32(0x02014b50), u16(20), u16(20), u16(0x0800), u16(0), u16(0), u16(0x21), u32(crc), u32(sz), u32(sz),
        u16(nm.length), u16(0), u16(0), u16(0), u16(0), u32(0), u32(off))), nm);
      off += head.length + nm.length + sz;
    });
    var cdSize = 0; central.forEach(function (p) { cdSize += p.length; });
    var end = new Uint8Array([].concat(u32(0x06054b50), u16(0), u16(0), u16(files.length), u16(files.length), u32(cdSize), u32(off), u16(0)));
    return new Blob(parts.concat(central, [end]), { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  }
  function esc(s) { return String(s).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function colName(i) { var s = ""; i++; while (i > 0) { var m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = Math.floor((i - 1) / 26); } return s; }
  // [measure key, band, heading, type]
  var COLS = [["date_x", "BILL", "DATE", "date"], ["st_cd_x", "BILL", "ST CD", "text"], ["reg_x", "BILL", "REG", "text"], ["st_nm_x", "BILL", "ST NM", "text"],
    ["zone_x", "BILL", "ZONE", "text"], ["bill_no_x", "BILL", "BILL NO", "text"], ["art_x", "ARTICLE", "ART", "text"], ["art_des_x", "ARTICLE", "ART DES", "text"],
    ["sale_qty", "SALE", "SALE QTY", "number"], ["value", "SALE", "VALUE", "number"], ["bill_type_x", "BILL TYPE", "BILL TYPE", "text"]];
  function c(ref, v, type, style) {
    if (v === null || v === undefined || v === "") return style ? '<c r="' + ref + '" s="' + style + '"/>' : "";
    if (type === "number") { var n = Number(v); if (isFinite(n)) return '<c r="' + ref + '" s="' + (style || 2) + '"><v>' + n + "</v></c>"; }
    if (type === "date") { var d = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v)); if (d) return '<c r="' + ref + '" s="3"><v>' + (Date.UTC(+d[1], +d[2] - 1, +d[3]) / 86400000 + 25569) + "</v></c>"; }
    return '<c r="' + ref + '" t="inlineStr"' + (style ? ' s="' + style + '"' : "") + '><is><t xml:space="preserve">' + esc(v) + "</t></is></c>";
  }
  function xlsx(rows, freezeCols) {
    var enc = new TextEncoder(), x = [], last = colName(COLS.length - 1), n = rows.length;
    var tq = 0, tv = 0; rows.forEach(function (r) { tq += Number(r.sale_qty) || 0; tv += Number(r.value) || 0; });
    var fx = Math.max(0, Math.min(freezeCols, COLS.length)), tl = colName(fx) + "4";
    x.push('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">');
    x.push('<sheetViews><sheetView workbookViewId="0"><pane ' + (fx ? 'xSplit="' + fx + '" ' : "") + 'ySplit="3" topLeftCell="' + tl + '" activePane="bottomRight" state="frozen"/></sheetView></sheetViews><cols>');
    COLS.forEach(function (k, i) { var w = k[2] === "ART DES" || k[2] === "ST NM" ? 28 : k[2] === "BILL NO" ? 22 : 12; x.push('<col min="' + (i + 1) + '" max="' + (i + 1) + '" width="' + w + '" customWidth="1"/>'); });
    x.push("</cols><sheetData>");
    var merges = [], r1 = [], s = 0;
    COLS.forEach(function (k, i) { r1.push(c(colName(i) + "1", (i === 0 || COLS[i - 1][1] !== k[1]) ? k[1] : "", "text", 4 + (["BILL", "ARTICLE", "SALE", "BILL TYPE"].indexOf(k[1]) % 4)));
      if (i === COLS.length - 1 || COLS[i + 1][1] !== k[1]) { if (i > s) merges.push(colName(s) + "1:" + colName(i) + "1"); s = i + 1; } });
    x.push('<row r="1">' + r1.join("") + "</row>");
    x.push('<row r="2">' + COLS.map(function (k, i) { return c(colName(i) + "2", k[2], "text", 1); }).join("") + "</row>");
    x.push('<row r="3">' + COLS.map(function (k, i) { return c(colName(i) + "3", i === 0 ? "TOTAL" : k[0] === "sale_qty" ? tq : k[0] === "value" ? tv : "", k[0] === "sale_qty" || k[0] === "value" ? "number" : "text", 8); }).join("") + "</row>");
    rows.forEach(function (r, j) { var rn = j + 4; x.push('<row r="' + rn + '">' + COLS.map(function (k, i) { return c(colName(i) + rn, r[k[0]], k[3]); }).join("") + "</row>"); });
    x.push('</sheetData><autoFilter ref="A2:' + last + (n + 3) + '"/>');
    if (merges.length) x.push('<mergeCells count="' + merges.length + '">' + merges.map(function (m) { return '<mergeCell ref="' + m + '"/>'; }).join("") + "</mergeCells>");
    x.push("</worksheet>");
    var F = function (name, str) { return { name: name, data: enc.encode(str) }; }, H = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
    var fill = function (rgb) { return '<fill><patternFill patternType="solid"><fgColor rgb="FF' + rgb + '"/><bgColor indexed="64"/></patternFill></fill>'; };
    var hx = function (fid) { return '<xf fontId="1" fillId="' + fid + '" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'; };
    return zip([
      F("[Content_Types].xml", H + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'),
      F("_rels/.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'),
      F("xl/workbook.xml", H + '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="SALES CONSOLIDATE" sheetId="1" r:id="rId1"/></sheets><definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">\'SALES CONSOLIDATE\'!$A$2:$' + last + "$" + (n + 3) + "</definedName></definedNames></workbook>"),
      F("xl/_rels/workbook.xml.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'),
      F("xl/styles.xml", H + '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="2"><numFmt numFmtId="164" formatCode="dd-mm-yyyy"/><numFmt numFmtId="165" formatCode="#,##0.00;[Red]-#,##0.00"/></numFmts>' +
        '<fonts count="3"><font><sz val="10"/><name val="Calibri"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font><font><b/><sz val="10"/><name val="Calibri"/></font></fonts>' +
        '<fills count="8"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>' + fill("374151") + fill("1E3A8A") + fill("0F766E") + fill("15803D") + fill("6D28D9") + fill("FDE68A") + "</fills>" +
        '<borders count="2"><border/><border><left style="thin"><color rgb="FFBFBFBF"/></left><right style="thin"><color rgb="FFBFBFBF"/></right><top style="thin"><color rgb="FFBFBFBF"/></top><bottom style="thin"><color rgb="FFBFBFBF"/></bottom></border></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>' +
        '<cellXfs count="9"><xf borderId="1" applyBorder="1"/>' + hx(2) + '<xf numFmtId="165" borderId="1" applyNumberFormat="1" applyBorder="1"/><xf numFmtId="164" borderId="1" applyNumberFormat="1" applyBorder="1"/>' +
        hx(3) + hx(4) + hx(5) + hx(6) + '<xf numFmtId="165" fontId="2" fillId="7" borderId="1" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1"/></cellXfs>' +
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'),
      F("xl/worksheets/sheet1.xml", x.join("")),
    ]);
  }
  function download(btn) {
    var csrf = (document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/) || [])[1];
    var headers = { Accept: "application/json", "Content-Type": "application/json" };
    if (csrf) headers["X-CSRF-Token"] = decodeURIComponent(csrf);
    var body = { dataset: DS, dims: ["line"], measures: ["row_no_m"].concat(COLS.map(function (k) { return k[0]; })), filters: lastFilters || [], sort: null, limit: 5000 };
    btn.disabled = true; btn.textContent = "Preparing...";
    of("/api/v1/bi/query", { method: "POST", credentials: "same-origin", headers: headers, body: JSON.stringify(body) })
      .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error((j && j.detail) || ("HTTP " + r.status)); return j; }); })
      .then(function (j) {
        var d = j && j.data ? j.data : j, keys = (d.columns || []).map(function (k) { return k.key; });
        var rows = (d.rows || []).map(function (a) { var o = {}; keys.forEach(function (k, i) { o[k] = a[i]; }); return o; })
          .sort(function (a, b) { return (Number(a.row_no_m) || 0) - (Number(b.row_no_m) || 0); });
        var a = document.createElement("a"), now = new Date();
        a.href = URL.createObjectURL(xlsx(rows, +(localStorage.getItem(FKEY) || 0) || 0));
        a.download = "SCRAP SALE CONSOLIDATE " + now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0") + "-" + String(now.getDate()).padStart(2, "0") + ".xlsx";
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000);
        if (rows.length >= 5000) alert("Downloaded the first 5,000 lines. Narrow the date range or filters for the rest.");
      })
      .catch(function (e) { alert("Download Excel failed: " + e.message); })
      .then(function () { btn.disabled = false; btn.textContent = "Download Excel"; });
  }

  /* ---------- bar above the table: Download Excel + Freeze ---------- */
  function bar(t) {
    var box = t.closest(".overflow-auto"); if (!box) return;
    var b = box.previousElementSibling && box.previousElementSibling.classList.contains("sx-bar") ? box.previousElementSibling : null;
    var hr = headRow(t), labels = Array.prototype.map.call(hr.cells, function (th) { return (th.textContent || "").replace(/[▲▼]/g, "").trim(); });
    if (!b) {
      b = document.createElement("div"); b.className = "sx-bar";
      b.innerHTML = '<button type="button" class="sx-dl" title="Download the lines that match your filters as an Excel file (.xlsx)">Download Excel</button>' +
        '<label>Freeze up to <select class="sx-fz" title="Columns up to this one stay on the left while you scroll sideways"></select></label>' +
        '<span class="muted">Select cells (click, shift+click or drag) for Sum / Count / Average; Ctrl+C copies.</span>';
      box.parentNode.insertBefore(b, box);
      b.querySelector(".sx-dl").addEventListener("click", function () { download(this); });
      b.querySelector(".sx-fz").addEventListener("change", function () { try { localStorage.setItem(FKEY, this.value); } catch (e) {} freeze(t); tick(); });
    }
    var s = b.querySelector(".sx-fz"), sig = labels.join("|");
    if (s.dataset.sig !== sig) {
      s.dataset.sig = sig;
      s.innerHTML = labels.map(function (l, i) { return '<option value="' + i + '">' + (i === 0 ? "(none)" : esc(l)) + "</option>"; }).join("");
      s.value = String(Math.min(+(localStorage.getItem(FKEY) || 0) || 0, labels.length - 1));
    }
  }

  /* ---------- run on every change of the page ---------- */
  var queued = false;
  function tick() {
    if (queued) return; queued = true;
    requestAnimationFrame(function () {
      queued = false;
      try {
        if (!ours()) { stat.hidden = true; return; }
        var t = table(); if (!t || !t.tHead) return;
        look(t); bar(t); freeze(t); if (sel) paint(t);
      } catch (e) { /* never break the page */ }
    });
  }
  new MutationObserver(tick).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", tick);
  tick();
})();
