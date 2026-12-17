// PPT TO PO GAP REPORTS (B&M > PRESENTATION > PPT TO PO, GAP side) - MIS page, link-only (no sidebar tab), ?r=1..7 picks the report.
// The 7 formats of Desktop "PPT TO PO - ALL REPORTS IN PULSE.xlsx" (Dec-2026), drawn like the sheets: Calibri 8 pt, thin black borders,
// title band light gold (#FFF2CC), heading row light blue (#DDEBF7), total row light orange (#FCE4D6). Counts are PPTs.
// Data: the PPT TO PO REPORT itself (master bm-ppt-to-po, PULSE.V_MST_PPT_TO_PO), its PENDING rows; lot ageing = days since the PPT was
// received, process ageing = days at the current step. Click a row to list its PPTs. Excel download in the same style. 16-Dec-2026 piyush.
// 17-Dec-2026 piyush (user): the TOTAL count opens its PPTs too, the PPT list has vendor code, PPT type, last done, steps and PO officer,
// and scrolls into view.
(function () {
  "use strict";
  var M = window.MIS, el = M.el;
  var API = "/api/v1/masters/bm-ppt-to-po", SIZE = 500, PAR = 4, ID = "ppt-gap";
  var GOLD = "#FFF2CC", BLUE = "#DDEBF7", ORANGE = "#FCE4D6";
  var LOT = { f: "LOT_AGEING_DAYS", gt: 7 }, PR = { f: "PROCESS_AGEING_DAYS", gt: 2 };
  var DET = "GAP REPORT DETAILS", ONE = "GAP REPORT ONE LINER";
  // n, section, title (sheet band), title size (pt), group columns [field, heading], count heading, rule
  var REPORTS = [
    [1, DET, "SUB DIV WISE LOT AGEING REPORT", 8, [["SUB_DIVISION", "SUB DIV"]], "LOT AGE >07 DAYS", LOT],
    [2, DET, "ROUTING WISE PR AGEING REPORT", 10, [["CURRENT_STATUS", "CRTN STATUS"]], "PR AGE ABOVE 02 DAYS", PR],
    [3, DET, "VENDOR WISE ROUTING WISE PR AGEING REPORT", 10, [["VENDOR_NAME", "VENDOR NAME"], ["CURRENT_STATUS", "CRTN STATUS"]], "PR AGE ABOVE 02 DAYS", PR],
    [4, DET, "MAJ CAT WISE LOT AGEING REPORT", 8, [["MAJOR_CATEGORY", "MAJ CAT"]], "LOT AGEING > 07 DAYS", LOT],
    [5, DET, "VENDOR WISE MAJ CAT WISE LOT AGEING REPORT", 8, [["VENDOR_NAME", "VENDOR NAME"], ["MAJOR_CATEGORY", "MAJ CAT"]], "LOT AGE ABOVE 07 DAYS", LOT],
    [6, ONE, "DIV WISE LOT AGEING REPORT", 8, [["DIVISION", "DIV"]], "ABOVE 07 DAYS", LOT],
    [7, ONE, "VENDOR WISE LOT AGEING REPORT", 8, [["VENDOR_NAME", "VEND. NAME"]], "ABOVE 07 DAYS", LOT]
  ].map(function (r) { return { n: r[0], sec: r[1], title: r[2], tsz: r[3], groups: r[4], count: r[5], rule: r[6] }; });
  // the PPTs behind a clicked row
  var DCOLS = [["PPT_NUMBER", "PPT NUMBER"], ["PPT_TYPE", "PPT TYPE"], ["VENDOR_CODE", "VENDOR CODE"], ["VENDOR_NAME", "VENDOR NAME"], ["DIVISION", "DIV"], ["SUB_DIVISION", "SUB DIV"],
    ["MAJOR_CATEGORY", "MAJ CAT"], ["PPT_REC_DATE", "PPT REC. DATE"], ["LAST_DONE", "LAST DONE"], ["CURRENT_STATUS", "CRTN STATUS"], ["STEPS_DONE", "STEPS DONE"],
    ["LOT_AGEING_DAYS", "LOT AGEING (DAYS)"], ["PROCESS_AGEING_DAYS", "PROCESS AGEING (DAYS)"], ["LAST_UPDATE", "LAST UPDATE"], ["PO_OFFICER", "PO OFFICER"]];

  function css() {
    if (document.getElementById("pg-css")) return;
    var s = document.createElement("style"); s.id = "pg-css";
    s.textContent = [
      ".pg-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 10px}",
      ".pg-bar select{font-size:13px;padding:4px 6px;max-width:320px}",
      ".pg-sheet{overflow:auto;max-height:calc(100vh - 230px);background:#fff;padding:6px}",
      ".pg-x{border-collapse:collapse;font-family:Calibri,'Segoe UI',Arial,sans-serif;font-size:8pt;color:#000;background:#fff}",
      ".pg-x td,.pg-x th{border:1px solid #000;padding:1px 4px;white-space:nowrap;text-align:left;font-weight:400;vertical-align:bottom}",
      ".pg-x .tt{background:" + GOLD + ";font-weight:700;text-align:center}",
      ".pg-x .hd{background:" + BLUE + ";font-weight:700;white-space:normal;vertical-align:bottom}",
      ".pg-x .tot{background:" + ORANGE + ";font-weight:700}",
      ".pg-x .num{text-align:right}",
      ".pg-x tbody tr.r{cursor:pointer} .pg-x tbody tr.r:hover td{background:#F2F2F2} .pg-x tbody tr.on td{background:#FFFF00}",
      ".pg-x thead tr.r{cursor:pointer} .pg-x thead tr.r td.tot{text-decoration:underline} .pg-x thead tr.on td{background:#FFFF00}",
      ".pg-gap{height:14px}",
      ".pg-note{font-size:12px;color:#666;margin:8px 0 0}"
    ].join("\n");
    document.head.appendChild(s);
  }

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
  function num(v) { if (v === null || v === undefined || v === "") return null; var n = Number(v); return isFinite(n) ? n : null; }
  function txt(v) { return v === null || v === undefined || String(v).trim() === "" ? "(blank)" : String(v).trim(); }
  function dmy(v) { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v || "")); return m ? m[3] + "-" + m[2] + "-" + m[1] : (v == null ? "" : String(v)); }

  // one report: PPTs over the rule, grouped by its columns, biggest count first
  function build(rep, pend) {
    var hit = pend.filter(function (r) { var n = num(r[rep.rule.f]); return n !== null && n > rep.rule.gt; });
    var by = {};
    hit.forEach(function (r) {
      var key = rep.groups.map(function (g) { return txt(r[g[0]]); });
      var k = key.join("\u0001"), b = by[k] || (by[k] = { key: key, ppts: {}, rows: [] });
      var p = String(r.PPT_NUMBER || ""); if (!b.ppts[p]) { b.ppts[p] = 1; b.rows.push(r); }
    });
    var out = Object.keys(by).map(function (k) { var b = by[k]; return { key: b.key, n: b.rows.length, rows: b.rows }; });
    out.sort(function (a, b) { return b.n - a.n || a.key.join(" ").localeCompare(b.key.join(" ")); });
    var tot = {}; hit.forEach(function (r) { tot[String(r.PPT_NUMBER || "")] = 1; });
    return { lines: out, total: Object.keys(tot).length };
  }

  // ── Excel (.xlsx) in the sheet's style ──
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
  // styles: 0 default, 1 title 8, 2 title 10, 3 heading, 4 total text, 5 total number, 6 text, 7 number
  var B = '<border><left style="thin"><color rgb="FF000000"/></left><right style="thin"><color rgb="FF000000"/></right><top style="thin"><color rgb="FF000000"/></top><bottom style="thin"><color rgb="FF000000"/></bottom></border>';
  var STYLES = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
    '<fonts count="3"><font><sz val="8"/><name val="Calibri"/></font><font><b/><sz val="8"/><name val="Calibri"/></font><font><b/><sz val="10"/><name val="Calibri"/></font></fonts>' +
    '<fills count="5"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFFF2CC"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFDDEBF7"/><bgColor indexed="64"/></patternFill></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFCE4D6"/><bgColor indexed="64"/></patternFill></fill></fills>' +
    '<borders count="2"><border/>' + B + '</borders>' +
    '<cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="8"><xf/>' +
    '<xf fontId="1" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment horizontal="center"/></xf>' +
    '<xf fontId="2" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment horizontal="center"/></xf>' +
    '<xf fontId="1" fillId="3" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment wrapText="1"/></xf>' +
    '<xf fontId="1" fillId="4" borderId="1" applyFont="1" applyFill="1" applyBorder="1"/>' +
    '<xf fontId="1" fillId="4" borderId="1" applyFont="1" applyFill="1" applyBorder="1"/>' +
    '<xf fontId="0" borderId="1" applyBorder="1"/>' +
    '<xf fontId="0" borderId="1" applyBorder="1"/>' +
    '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>';
  function istr(ref, s, t) { return '<c r="' + ref + '" s="' + s + '" t="inlineStr"><is><t xml:space="preserve">' + esc(t) + "</t></is></c>"; }
  function nc(ref, s, v) { return '<c r="' + ref + '" s="' + s + '"><v>' + v + "</v></c>"; }
  function sheetXml(rep, res, asOf) {
    var heads = rep.groups.map(function (g) { return g[1]; }).concat([rep.count]), nc0 = heads.length, last = colName(nc0); // column A left empty, as in the sheets
    var x = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'];
    x.push('<sheetViews><sheetView workbookViewId="0" showGridLines="0"><pane ySplit="5" topLeftCell="A6" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>');
    x.push('<sheetFormatPr defaultRowHeight="11.25"/><cols><col min="1" max="1" width="3" customWidth="1"/>');
    rep.groups.forEach(function (g, i) {
      var w = g[1].length; res.lines.forEach(function (l) { w = Math.max(w, l.key[i].length); });
      x.push('<col min="' + (i + 2) + '" max="' + (i + 2) + '" width="' + Math.min(60, Math.round(w * 0.95 + 2)) + '" customWidth="1"/>');
    });
    x.push('<col min="' + (nc0 + 1) + '" max="' + (nc0 + 1) + '" width="9" customWidth="1"/></cols><sheetData>');
    var ts = rep.tsz === 10 ? 2 : 1;
    x.push('<row r="2">' + heads.map(function (h, i) { return i === 0 ? istr("B2", ts, rep.title) : '<c r="' + colName(i + 1) + '2" s="' + ts + '"/>'; }).join("") + "</row>");
    x.push('<row r="3">' + istr("B3", 0, "PPT TO PO REPORT · PENDING PPTs" + (asOf ? " · as of " + asOf : "")) + "</row>");
    x.push('<row r="5" ht="34" customHeight="1">' + heads.map(function (h, i) { return istr(colName(i + 1) + "5", 3, h); }).join("") + "</row>");
    x.push('<row r="6">' + heads.map(function (h, i) {
      var ref = colName(i + 1) + "6";
      return i === nc0 - 1 ? nc(ref, 5, res.total) : i === 0 ? istr(ref, 4, "TOTAL") : '<c r="' + ref + '" s="4"/>';
    }).join("") + "</row>");
    res.lines.forEach(function (l, j) {
      var rn = j + 7;
      x.push('<row r="' + rn + '">' + l.key.map(function (k, i) { return istr(colName(i + 1) + rn, 6, k); }).join("") + nc(colName(nc0) + rn, 7, l.n) + "</row>");
    });
    x.push('</sheetData><mergeCells count="1"><mergeCell ref="B2:' + last + '2"/></mergeCells><pageSetup orientation="portrait"/></worksheet>');
    return x.join("");
  }
  function xlsx(name, xml) {
    var enc = new TextEncoder(), H = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', F = function (n, s) { return { name: n, data: enc.encode(s) }; };
    return zip([
      F("[Content_Types].xml", H + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'),
      F("_rels/.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'),
      F("xl/workbook.xml", H + '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="' + esc(name.replace(/[\\\/\?\*\[\]:]/g, " ").slice(0, 31)) + '" sheetId="1" r:id="rId1"/></sheets></workbook>'),
      F("xl/_rels/workbook.xml.rels", H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'),
      F("xl/styles.xml", STYLES), F("xl/worksheets/sheet1.xml", xml)]);
  }

  M.page(ID, {
    render: function (ctx) {
      css();
      var rq = parseInt((M.qs && M.qs("r")) || "1", 10), rep = REPORTS.filter(function (r) { return r.n === rq; })[0] || REPORTS[0];
      var all = [], pend = [], asOf = "", sel = null, f = { div: "", sub: "", q: "" };
      var pick = el("select", { "aria-label": "Report" });
      [DET, ONE].forEach(function (sec) {
        var og = el("optgroup", { label: sec });
        REPORTS.filter(function (r) { return r.sec === sec; }).forEach(function (r) { var o = el("option", { value: String(r.n), text: r.n + ". " + r.title }); if (r === rep) o.selected = true; og.appendChild(o); });
        pick.appendChild(og);
      });
      var divS = el("select", { "aria-label": "Division" }), subS = el("select", { "aria-label": "Sub division" });
      var search = el("input", { type: "search", "class": "input", placeholder: "Search vendor / category / status…", "aria-label": "Search" });
      var xl = el("button", { type: "button", "class": "btn primary sm", text: "⭳ Download Excel" });
      var info = el("span", { "class": "muted" }), box = el("div", { "class": "pg-sheet" }), det = el("div");
      var bar = el("div", { "class": "pg-bar" }, [pick, divS, subS, search, info, el("span", { style: { flex: "1" } }), xl]);
      function head() {
        M.setHeader({ title: rep.n + ". " + rep.title, sub: rep.sec + " · PPT TO PO REPORT, pending PPTs · " + (rep.rule === LOT ? "lot ageing (days since the PPT was received) above 7 days" : "process ageing (days at the current routing step) above 2 days") + " · counts are PPTs · click a row to see its PPTs",
          actions: [], tiles: [], crumbs: [{ label: "B&M › PRESENTATION › PPT TO PO", href: "/" }, { label: rep.title, href: "/mis/" + ID + "?r=" + rep.n }] });
      }
      head();
      ctx.main.appendChild(el("div", { "class": "card" }, el("div", { "class": "card-b" }, [bar, box, det,
        el("p", { "class": "pg-note", text: "Source: PPT TO PO REPORT (buying portal routing, loaded 07:00 IST daily), PENDING tab. Routing steps as the portal shows them." })])));
      pick.addEventListener("change", function () {
        rep = REPORTS.filter(function (r) { return String(r.n) === pick.value; })[0] || rep; sel = null; head();
        try { history.replaceState(null, "", "/mis/" + ID + "?r=" + rep.n); } catch (e) { /* ignore */ }
        draw();
      });
      function opts(s, label, vals, cur) {
        s.innerHTML = ""; s.appendChild(el("option", { value: "", text: label }));
        vals.forEach(function (v) { var o = el("option", { value: v, text: v }); if (v === cur) o.selected = true; s.appendChild(o); });
      }
      function uniq(rows, k) { var m = {}; rows.forEach(function (r) { if (r[k]) m[r[k]] = 1; }); return Object.keys(m).sort(); }
      function filtered() {
        return pend.filter(function (r) {
          if (f.div && r.DIVISION !== f.div) return false;
          if (f.sub && r.SUB_DIVISION !== f.sub) return false;
          if (f.q) { var s = [r.VENDOR_NAME, r.VENDOR_CODE, r.MAJOR_CATEGORY, r.CURRENT_STATUS, r.PPT_NUMBER, r.SUB_DIVISION].join(" ").toLowerCase(); if (s.indexOf(f.q) < 0) return false; }
          return true;
        });
      }
      divS.addEventListener("change", function () { f.div = divS.value; f.sub = ""; sel = null; fill(); draw(); });
      subS.addEventListener("change", function () { f.sub = subS.value; sel = null; draw(); });
      var tm = null; search.addEventListener("input", function () { clearTimeout(tm); tm = setTimeout(function () { f.q = search.value.trim().toLowerCase(); sel = null; draw(); }, 200); });
      function fill() {
        opts(divS, "All divisions", uniq(pend, "DIVISION"), f.div);
        opts(subS, "All sub divisions", uniq(f.div ? pend.filter(function (r) { return r.DIVISION === f.div; }) : pend, "SUB_DIVISION"), f.sub);
      }
      var res = null;
      function draw() {
        res = build(rep, filtered());
        var heads = rep.groups.map(function (g) { return g[1]; }).concat([rep.count]);
        var t = el("table", { "class": "pg-x" });
        var th = el("thead");
        th.appendChild(el("tr", {}, el("td", { "class": "tt", colspan: String(heads.length), style: { fontSize: rep.tsz + "pt" }, text: rep.title })));
        th.appendChild(el("tr", {}, el("td", { colspan: String(heads.length), style: { border: "0", height: "10px" } })));
        th.appendChild(el("tr", {}, heads.map(function (h, i) { return el("td", { "class": "hd" + (i === heads.length - 1 ? " num" : ""), style: { maxWidth: i === heads.length - 1 ? "70px" : null }, text: h }); })));
        var totR = el("tr", { "class": res.total ? "r" + (sel === "T" ? " on" : "") : "", title: res.total ? "Click to see all " + res.total + " PPTs" : null },
          heads.map(function (h, i) { return el("td", { "class": "tot" + (i === heads.length - 1 ? " num" : ""), text: i === heads.length - 1 ? String(res.total) : (i === 0 ? "TOTAL" : "") }); }));
        if (res.total) totR.addEventListener("click", function () { sel = sel === "T" ? null : "T"; draw(); });
        th.appendChild(totR);
        t.appendChild(th);
        var tb = el("tbody");
        if (!res.lines.length) tb.appendChild(el("tr", {}, el("td", { colspan: String(heads.length), text: pend.length ? "No PPT over the limit for this selection." : "Loading…" })));
        res.lines.forEach(function (l, j) {
          var tr = el("tr", { "class": "r" + (sel === j ? " on" : ""), title: "Click to see the " + l.n + " PPT" + (l.n === 1 ? "" : "s") }, l.key.map(function (k) { return el("td", { text: k }); }).concat([el("td", { "class": "num", text: String(l.n) })]));
          tr.addEventListener("click", function () { sel = sel === j ? null : j; draw(); });
          tb.appendChild(tr);
        });
        t.appendChild(tb);
        box.innerHTML = ""; box.appendChild(t);
        det.innerHTML = "";
        var l = sel === "T" ? { key: ["TOTAL"], n: res.total, rows: res.lines.reduce(function (a, x) { return a.concat(x.rows); }, []) } : (sel !== null ? res.lines[sel] : null);
        if (l) {
          var d = el("table", { "class": "pg-x" });
          d.appendChild(el("thead", {}, [
            el("tr", {}, el("td", { "class": "tt", colspan: String(DCOLS.length), text: "PPTs · " + l.key.join(" · ") + " (" + l.n + ")" })),
            el("tr", {}, DCOLS.map(function (c) { return el("td", { "class": "hd", text: c[1] }); }))]));
          var db = el("tbody");
          l.rows.slice().sort(function (a, b) { return (num(b[rep.rule.f]) || 0) - (num(a[rep.rule.f]) || 0); }).forEach(function (r) {
            db.appendChild(el("tr", {}, DCOLS.map(function (c) { var v = r[c[0]]; return el("td", { "class": /AGEING/.test(c[0]) ? "num" : "", text: c[0] === "PPT_REC_DATE" ? dmy(v) : (v == null ? "" : String(v)) }); })));
          });
          d.appendChild(db);
          det.appendChild(el("div", { "class": "pg-sheet", style: { marginTop: "12px", maxHeight: "none" } }, d));
          setTimeout(function () { try { det.scrollIntoView({ behavior: "smooth", block: "start" }); } catch (e) { /* old browsers */ } }, 0);
        }
        info.textContent = pend.length ? res.lines.length + " rows · " + res.total + " PPTs over the limit of " + filtered().length + " pending" + (asOf ? " · as of " + asOf : "") : "";
      }
      xl.addEventListener("click", function () {
        if (!res) return;
        var blob = xlsx(rep.title, sheetXml(rep, res, asOf));
        var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = rep.n + ". " + rep.title + ".xlsx";
        document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
      });
      draw();
      info.textContent = "Loading the PPT TO PO report…";
      loadAll(function (n) { info.textContent = "Loading the PPT TO PO report… " + n + " rows"; }).then(function (rows) {
        all = rows; pend = all.filter(function (r) { return r.STATUS === "PENDING"; });
        all.forEach(function (r) { if (r.LAST_REFRESHED && String(r.LAST_REFRESHED) > asOf) asOf = String(r.LAST_REFRESHED); });
        fill(); draw();
      }).catch(function (e) { info.textContent = "Could not load the PPT TO PO report: " + ((e && e.message) || e); });
    }
  });
})();
