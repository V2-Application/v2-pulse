// Vendor PPT (B&M > PPT TO PO) - MIS page, link-only (no sidebar tab). 16-Dec-2026 piyush. The buying portal's PPT -> PO routing table
// (buying.v2retail.net/ppt-routing) for vendor (PRES-) and app (APP-) presentations: PENDING / DONE / ON HOLD / REJECTED / ALL, the
// portal's 14-step routing (LAST DONE, CURRENT STATUS, PROGRESS x/14), lot and process ageing, photos. Same engine as PPT TO PO REPORT
// (ppt-to-po.js): filters, hide / move / resize columns, Excel download. Data: master bm-vendor-ppt (PULSE.V_MST_VENDOR_PPT, daily 07:00 IST
// SRM snapshot); IMAGE = /api/v1/vendor-ppt/photo (SRM PPT feed, pulse/modules/vendor_ppt.py).
(function () {
  "use strict";
  var M = window.MIS, el = M.el, CFG = {
  id: "vendor-ppt", title: "VENDOR PPT - ROUTING WISE REPORT PPT TO PO", file: "VENDOR PPT - ROUTING WISE", refreshed: "LAST_REFRESHED",
  sub: "Buying portal PPT → PO routing (vendor PRES- and app APP- presentations), 14-step routing · Lot ageing = days since PPT received (green <= 7, amber 8-15, red > 15) · Process ageing = days at the current step (green <= 3, amber 4-7, red > 7) · click a photo to enlarge · drag a heading to move it, its edge to resize, ▾ to filter, ☰ to hide columns",
  searchHint: "Search PPT / vendor / design no / category…",
  rowsFor: function (t, all) {
    var r = all.filter(function (x) { return t.status ? x.STATUS === t.status : true; });
    var s = t.sort;
    return r.sort(function (a, b) { var va = a[s.f], vb = b[s.f]; if (va == null || va === "") return 1; if (vb == null || vb === "") return -1; var na = Number(va), nb = Number(vb); var c = isFinite(na) && isFinite(nb) && s.num ? na - nb : String(va).localeCompare(String(vb)); return s.dir === "desc" ? -c : c; });
  },
  tabs: (function () {
    var LOT = { good: "down", at: [7, 15] }, PR = { good: "down", at: [3, 7] };
    var C = {
      STATUS: ["STATUS", "t", 11], PPT_REC_DATE: ["PPT REC. DATE", "d", 11], PPT_NUMBER: ["PPT NUMBER", "t", 13, "count"], SUBMISSION_TYPE: ["SUBMISSION TYPE", "t", 11],
      IMAGE: ["IMAGE", "img", 12], VENDOR_NAME: ["VENDOR", "t", 26], VENDOR_CODE: ["VENDOR CODE", "t", 9], DIVISION: ["DIVISION", "t", 9],
      SUB_DIVISION: ["SUB DIVISION", "t", 10], MAJ_CAT: ["MAJ_CAT", "t", 16], LAST_DONE: ["LAST DONE", "t", 26], CURRENT_STATUS: ["CURRENT STATUS", "t", 30],
      LOT_AGEING_DAYS: ["LOT AGEING (days)", "n", 8, null, LOT], PROCESS_AGEING_DAYS: ["PROCESS AGEING (days)", "n", 9, null, PR], PROGRESS: ["PROGRESS", "t", 8],
      LAST_UPDATE: ["LAST UPDATE", "t", 14], PO_NUMBER: ["PO NUMBER", "t", 13], PO_DATE: ["PO DATE", "d", 11] };
    var mk = function (fs) { return fs.map(function (f) { var c = C[f]; return { f: f, h: c[0], k: c[1], w: c[2], tot: c[3] || null, rule: c[4] || null }; }); };
    var BASE = ["PPT_REC_DATE", "PPT_NUMBER", "SUBMISSION_TYPE", "IMAGE", "VENDOR_NAME", "VENDOR_CODE", "DIVISION", "SUB_DIVISION", "MAJ_CAT"];
    var NEW = { f: "ROW_NO", dir: "asc", num: true };   // newest PPT first, as on the portal
    return [
      { id: "pending", label: "PENDING", status: "PENDING", sort: NEW, cols: mk(BASE.concat(["LAST_DONE", "CURRENT_STATUS", "LOT_AGEING_DAYS", "PROCESS_AGEING_DAYS", "PROGRESS", "LAST_UPDATE"])) },
      { id: "done", label: "DONE", status: "DONE", sort: NEW, cols: mk(BASE.concat(["LAST_DONE", "CURRENT_STATUS", "LOT_AGEING_DAYS", "PROGRESS", "PO_NUMBER", "PO_DATE", "LAST_UPDATE"])) },
      { id: "hold", label: "ON HOLD", status: "ON HOLD", sort: NEW, cols: mk(BASE.concat(["CURRENT_STATUS", "LAST_UPDATE"])) },
      { id: "rejected", label: "REJECTED", status: "REJECTED", sort: NEW, cols: mk(BASE.concat(["CURRENT_STATUS", "LAST_UPDATE"])) },
      { id: "all", label: "ALL", status: null, sort: NEW, cols: mk(["STATUS"].concat(BASE, ["LAST_DONE", "CURRENT_STATUS", "LOT_AGEING_DAYS", "PROCESS_AGEING_DAYS", "PROGRESS", "PO_NUMBER", "PO_DATE", "LAST_UPDATE"])) }];
  })()
};
  var API = "/api/v1/masters/bm-vendor-ppt", PHOTO = "/api/v1/vendor-ppt/photo", SIZE = 500, PAR = 4, LS = "mis." + CFG.id + ".";
  var SAPI = "/api/v1/ppt-cost/rows", SRM = "/api/v1/ppt-cost/srm", COSTS = ["CUT_COST", "ST_COST", "IR_COST", "FIN_COST"];
  // 09-Dec-2026 (user): the DETAILS sheet is read-only in V2Pulse (its data is entered in the source app and fetched here later).
  // RO comes from the server (locked on GET /rows) and is on until it says otherwise: same columns, saved rows shown as text,
  // no typing / add / delete / move / PPT picker, and nothing is saved by a look-up either.
  var RO = true, RO_TXT = "read-only in V2Pulse: the data is entered in the source app";
  var MCS = null, MCX = [], MCMAP = {}, LOOK = {}, VENDORS = [], CB = null;   // MCX = SRM categories outside the B&M master
  function passDt(x) { return x && String(x.status || "").toLowerCase() === "approved" && x.approved_at ? ymd(x.approved_at) : ""; }   // PASS DT of an approved PPT   // SRM major categories (drop-down), MAJ CAT -> DIV / SUB DIV, PPT look-ups by vendor|mc|date
  function ymd(v) { var d = new Date(v); if (isNaN(d)) return String(v || "").slice(0, 10); var z = function (n) { return (n < 10 ? "0" : "") + n; }; return d.getFullYear() + "-" + z(d.getMonth() + 1) + "-" + z(d.getDate()); }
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
  // ── IMAGE: the PPT's photos from the SRM feed, fetched when the row comes into view (one request per PPT, kept for the page) ──
  var PHC = {}, IO = null;
  function photosOf(r) {
    var k = r.PPT_NUMBER;
    if (!PHC[k]) PHC[k] = M.get(PHOTO + "?ppt=" + encodeURIComponent(r.PPT_NUMBER || "") + "&vendor=" + encodeURIComponent(r.VENDOR_NAME || "") +
      "&date=" + encodeURIComponent(String(r.PPT_REC_DATE || "").slice(0, 10))).then(function (b) { return (b && b.data) || []; }, function () { delete PHC[k]; return []; });
    return PHC[k];
  }
  function lightbox(r, ph, i) {
    var lb = el("div", { "class": "pp-lb" }), big = el("img", { src: ph[i].url, alt: r.PPT_NUMBER }), cap = el("div", { style: { textAlign: "center" } });
    function show(j) { i = j; big.src = ph[j].url; cap.textContent = r.PPT_NUMBER + " · " + (r.VENDOR_NAME || "") + (ph[j].design_number ? " · design " + ph[j].design_number : "") + " · " + (j + 1) + " / " + ph.length; }
    var th = el("div", { "class": "th" }); ph.forEach(function (p, j) { var t = el("img", { src: p.url, alt: "" }); t.addEventListener("click", function (e) { e.stopPropagation(); show(j); }); th.appendChild(t); });
    var bx = el("div", { "class": "bx" }, [cap, big, th]); lb.appendChild(bx); show(i);
    lb.addEventListener("click", function (e) { if (e.target === lb) lb.remove(); });
    document.addEventListener("keydown", function k(e) { if (!document.body.contains(lb)) { document.removeEventListener("keydown", k); return; } if (e.key === "Escape") lb.remove(); else if (e.key === "ArrowRight") show((i + 1) % ph.length); else if (e.key === "ArrowLeft") show((i - 1 + ph.length) % ph.length); });
    document.body.appendChild(lb);
  }
  function photoCell(td, r) {
    td.className = "sph"; td._r = r; td.appendChild(el("span", { "class": "muted", text: "…" }));
    if (!IO) IO = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (!e.isIntersecting) return; IO.unobserve(e.target); var c = e.target, rr = c._r;
        photosOf(rr).then(function (ph) {
          M.clear(c);
          if (!ph.length) { c.appendChild(el("span", { "class": "muted", text: "-" })); return; }
          ph.slice(0, 2).forEach(function (p, j) { var im = el("img", { src: p.url, alt: rr.PPT_NUMBER, loading: "lazy", title: (p.design_number ? "design " + p.design_number + " · " : "") + "click to enlarge" }); im.addEventListener("click", function () { lightbox(rr, ph, j); }); c.appendChild(im); });
          if (ph.length > 2) c.appendChild(el("span", { "class": "muted", text: "+" + (ph.length - 2) }));
        });
      });
    }, { rootMargin: "200px" });
    IO.observe(td);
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
      "table.pp td.ce select{width:100%;box-sizing:border-box;border:0;background:#fff;font:inherit;color:#000;height:auto;min-height:22px;padding:1px 2px;line-height:18px;outline:none;cursor:pointer}",
      "table.pp td.ce.auto input{color:#666;font-style:italic}",
      "table.pp td.calc.t{text-align:left;font-weight:400;color:#222}",
      "table.pp td.ce .pk{position:absolute;right:2px;top:2px;border:1px solid #9aa4b2;background:#fff;border-radius:3px;font-size:10px;line-height:14px;padding:0 4px;cursor:pointer;color:#1f6fd1}",
      "table.pp td.ce.vn{position:relative} table.pp td.ce.vn input{padding-right:44px}",
      ".pp-cb{position:fixed;z-index:1600;background:#fff;color:#111;border:1px solid #9aa4b2;border-radius:4px;box-shadow:0 6px 18px rgba(0,0,0,.25);max-height:260px;overflow:auto;font:12px Calibri,'Segoe UI',Arial,sans-serif}",
      ".pp-cb .it{display:flex;justify-content:space-between;gap:12px;padding:4px 8px;cursor:pointer;white-space:nowrap}",
      ".pp-cb .it small{color:#666} .pp-cb .it:hover,.pp-cb .it.on{background:#DDEBF7}",
      ".pp-pk{position:fixed;z-index:1500;background:#fff;color:#111;border:1px solid #9aa4b2;border-radius:6px;box-shadow:0 8px 24px rgba(0,0,0,.3);padding:8px;max-height:70vh;overflow:auto;font:12px 'Segoe UI',Arial,sans-serif;min-width:640px}",
      ".pp-pk table{border-collapse:collapse;width:100%} .pp-pk th,.pp-pk td{border-bottom:1px solid #e3e6ea;padding:4px 6px;text-align:left;white-space:nowrap}",
      ".pp-pk th{background:#DDEBF7;position:sticky;top:0} .pp-pk tbody tr{cursor:pointer} .pp-pk tbody tr:hover td{background:#EEF5FF}",
      ".pp-pk img{width:30px;height:30px;object-fit:cover;border:1px solid #ccc;margin-right:2px;vertical-align:middle}"
      ,
      "table.pp td.ce select:focus{box-shadow:inset 0 0 0 2px #217346;background:#fff}",
      "table.pp td.sph{padding:1px 3px;white-space:nowrap;height:38px} table.pp td.sph img{width:34px;height:34px;object-fit:cover;border:1px solid #9aa4b2;border-radius:2px;margin-right:2px;cursor:zoom-in;vertical-align:middle}",
      "table.pp td.sph .muted{font-size:11px} table.pp td.ce.hint input{background:#FFF2CC}",
      ".pp-lb{position:fixed;inset:0;z-index:2000;background:rgba(0,0,0,.7);display:flex;align-items:center;justify-content:center}",
      ".pp-lb .bx{background:#fff;color:#111;border-radius:8px;padding:10px;max-width:96vw;max-height:94vh;overflow:auto;font:12px 'Segoe UI',Arial,sans-serif}",
      ".pp-lb .bx img{max-width:min(900px,90vw);max-height:78vh;object-fit:contain;display:block;margin:6px auto}",
      ".pp-lb .th{display:flex;gap:4px;flex-wrap:wrap;justify-content:center} .pp-lb .th img{width:60px;height:60px;object-fit:cover;cursor:pointer;border:2px solid #ddd}",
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
      var all = [], tab = (M.qs && M.qs("tab")) || ls("tab") || CFG.tabs[0].id, q = "", filters = {}, pop = null, loadErr = "";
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
      if (RO) addB.style.display = "none";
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
      function asRow(r) { var o = { _id: r.id, _sk: r.sort_key, _by: r.updated_by, _at: r.updated_at }; Object.keys(r.data || {}).forEach(function (k) { o[k] = r.data[k]; });
        o._totAuto = o.TOT_COST == null || String(o.TOT_COST).trim() === "";   // 08-Dec-2026: TOT typed by the user, else CUT + ST + IR + FIN
        if (o._totAuto) o.TOT_COST = totOf(o); return o; }
      function sheetRows() { return (sheet || []).slice().sort(function (a, b) { return a._sk - b._sk || a._id - b._id; }); }
      function loadSheet() {
        sheetErr = "";
        var rows = M.get(SAPI).then(function (b) { sheet = ((b && b.data) || []).map(asRow); RO = !b || b.locked !== false; addB.style.display = RO ? "none" : ""; },
          function (e) { sheet = []; sheetErr = (e && e.message) || String(e); });
        var mst = MCS ? Promise.resolve() : M.get(SRM + "/masters").then(function (b) {
          var d = (b && b.data) || {};
          MCS = (d.major_categories || []).map(function (m) { MCMAP[String(m.major_category).toUpperCase()] = m; return m.major_category; }).filter(Boolean);
          MCX = (d.srm_major_categories || []).map(function (m) { var k = String(m.major_category || ""); if (k && !MCMAP[k.toUpperCase()]) MCMAP[k.toUpperCase()] = m; return k; }).filter(Boolean).sort();
          var seen = {}; VENDORS = (d.vendors || []).filter(function (v) { var k = String(v.vendor_name || "").toUpperCase(); if (!k || seen[k]) return false; seen[k] = 1; return true; })
            .map(function (v) { return { v: v.vendor_name, sub: String(v.vendor_code || "").replace(/^0+/, "") }; }).sort(function (a, b) { return a.v.localeCompare(b.v); });
        }, function (e) { MCS = null; M.toast("SRM look-up not available yet (" + ((e && e.message) || e) + ") - MAJ CAT stays free text", "bad"); });
        return Promise.all([rows, mst]);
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
          info.textContent = view().length.toLocaleString("en-IN") + " of " + base().length.toLocaleString("en-IN") + " rows · " + (RO ? RO_TXT : "saved for everyone");
        }
        function link(td, v) {
          var a = td.querySelector("a"); if (a) a.remove();
          if (/^https?:\/\//i.test(v || "")) td.appendChild(el("a", { href: v, target: "_blank", rel: "noopener noreferrer", text: "↗", title: "Open the photo" }));
        }
        function move(tr, dir, td) {
          var nx = dir > 0 ? tr.nextElementSibling : tr.previousElementSibling;
          var inp = nx && nx.cells[td.cellIndex] && nx.cells[td.cellIndex].querySelector("input"); if (inp) { inp.focus(); inp.select && inp.select(); }
        }
        function save(tr, c, td, inp, extra) {
          var v = inp.value.trim();
          if (c.k === "n2" && v !== "") {
            var n = num(v.replace(/,/g, ""));
            if (n === null) { td.classList.add("err"); M.toast(c.h + ": type a number", "bad"); return; }
            v = String(n); inp.value = v;
          }
          td.classList.remove("err"); td.classList.add("sv");
          var d = {}; d[c.f] = v;
          if (extra) Object.keys(extra).forEach(function (k) { d[k] = extra[k]; });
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
            var o = upsert(b.data); tr._id = o._id; tr._row = o; tr.classList.remove("ghost"); inp._orig = v;
            Object.keys(tr._calc || {}).forEach(function (f) { tr._calc[f].textContent = fmt(o[f], "t"); });
            Object.keys(d).forEach(function (f) {   // other fields saved with this one (PASS DT, DIV ...) show their new value
              if (f === c.f) return; var col = T().cols.filter(function (x) { return x.f === f; })[0];
              var ip = col && Array.prototype.filter.call(tr.querySelectorAll("input"), function (x) { return x.getAttribute("aria-label") === col.h; })[0];
              if (ip && document.activeElement !== ip) { ip.value = o[f] == null ? "" : String(o[f]); ip._orig = ip.value; }
            });
            if (c.f === "VENDOR_NAME" && v && !o.PPT_NO && !o.MAJ_CAT) picker(tr, td);
            else if (["REC_DT", "VENDOR_NAME", "MAJ_CAT"].indexOf(c.f) >= 0 || d.REC_DT) lookup(tr, true);
            if (c.f === "PPT_NO") photos(tr);
            td.classList.remove("sv");
            var ti = Array.prototype.filter.call(tr.querySelectorAll("input"), function (x) { return x.getAttribute("aria-label") === "TOT. CUT TO PACK COST"; })[0];
            if (ti && document.activeElement !== ti) { ti.value = o.TOT_COST == null ? "" : String(o.TOT_COST); ti._orig = ti.value; ti.parentNode.classList.toggle("auto", !!o._totAuto); }
            if (tr._hn) { tr._hn.draggable = true; tr._hn.style.cursor = ""; }
            if (c.k === "u") link(td, v);
            refreshTot();
          }, function (e) { td.classList.remove("sv"); td.classList.add("err"); M.toast("Not saved (" + c.h + "): " + e.message, "bad"); });
        }
        function lookup(tr, auto) {   // SRM PPTs of REC DT + VENDOR NAME + MAJ CAT; auto = fill PPT NO when one PPT matches the date
          var o = tr._row || {};
          if (!o.REC_DT || !o.VENDOR_NAME || !o.MAJ_CAT) { photos(tr); return; }
          var key = [o.VENDOR_NAME.toUpperCase(), String(o.MAJ_CAT).toUpperCase(), o.REC_DT].join("|");
          LOOK[key] = LOOK[key] || M.get(SRM + "/ppts?vendor=" + encodeURIComponent(o.VENDOR_NAME) + "&mc=" + encodeURIComponent(o.MAJ_CAT) + "&date=" + o.REC_DT)
            .then(function (b) { return (b && b.data) || []; }, function (e) { delete LOOK[key]; throw e; });
          LOOK[key].then(function (list) {
            tr._ppts = list;
            tr._pptItems = list.map(function (x) { return { v: x.ppt_no, sub: fmt(ymd(x.created_at || x.received_at), "d") + " · " + (x.status || "") + " · " + ((x.photos || []).length) + " photos" }; });
            var ptd = tr._pptTd, pin = ptd && ptd.querySelector("input");
            if (ptd) { ptd.classList.toggle("hint", !o.PPT_NO && list.length > 1); ptd.title = list.length ? list.length + " PPT(s) of this vendor / category around " + o.REC_DT + " in SRM" : "No PPT of this vendor / category around " + o.REC_DT + " in SRM"; }
            if (auto && !o.PPT_NO && pin) {
              var same = list.filter(function (x) { return ymd(x.created_at || x.received_at) === o.REC_DT; });
              var pick = same.length === 1 ? same[0] : (!same.length && list.length === 1 ? list[0] : null);
              if (pick) { pin.value = pick.ppt_no; save(tr, tr._pptCol, ptd, pin, passDt(pick) && !o.PASS_DT ? { PASS_DT: passDt(pick) } : null); M.toast("PPT NO " + pick.ppt_no + " from SRM", "ok"); }
              else if (list.length > 1) M.toast(list.length + " PPTs in SRM for this vendor / category - pick one in PPT NO", "ok");
              else if (!list.length) M.toast("No PPT in SRM for " + o.VENDOR_NAME + " / " + o.MAJ_CAT + " around " + o.REC_DT, "bad");
            }
            var cur = list.filter(function (x) { return String(x.ppt_no) === String(o.PPT_NO || ""); })[0];
            if (!RO && cur && passDt(cur) && !o.PASS_DT && tr._id && !tr._passing) {   // approved PPT -> PASS DT = approval date
              tr._passing = true;
              M.api("PATCH", SAPI + "/" + tr._id, { data: { PASS_DT: passDt(cur) } }).then(function (b) {
                var o2 = upsert(b.data); tr._row = o2; var pi = Array.prototype.filter.call(tr.querySelectorAll("input"), function (x) { return x.getAttribute("aria-label") === "PASS DT"; })[0];
                if (pi) { pi.value = o2.PASS_DT || ""; pi._orig = pi.value; }
              }, function () { /* PASS DT stays empty */ }).then(function () { tr._passing = false; });
            }
            photos(tr);
          }, function (e) { if (auto) M.toast("SRM look-up failed: " + ((e && e.message) || e), "bad"); });
        }
        function combo(inp, items, onPick) {   // searchable white drop-down under the cell; items() = [{v, sub}]
          var all = false;
          function close() { if (CB) { CB.remove(); CB = null; } }
          function open() {
            close();
            var q = all ? "" : inp.value.trim().toUpperCase(), list = items(!!q).filter(function (x) { return !q || x.v.toUpperCase().indexOf(q) >= 0 || String(x.sub || "").toUpperCase().indexOf(q) >= 0; }).slice(0, q ? 150 : 1000);
            if (!list.length) return;
            CB = el("div", { "class": "pp-cb" }); CB._list = list; CB._act = -1; CB._inp = inp;
            list.forEach(function (x, i) {
              var it = el("div", { "class": "it" }, [el("span", { text: x.v }), x.sub ? el("small", { text: x.sub }) : ""]);
              it.addEventListener("mousedown", function (e) { e.preventDefault(); pick(x); });
              CB.appendChild(it);
            });
            var r = inp.getBoundingClientRect(); CB.style.left = r.left + "px"; CB.style.minWidth = Math.max(r.width, 220) + "px";
            var below = window.innerHeight - r.bottom; if (below < 200 && r.top > below) CB.style.bottom = (window.innerHeight - r.top + 2) + "px"; else CB.style.top = (r.bottom + 2) + "px";
            document.body.appendChild(CB);
          }
          function hi(k) { if (!CB) return; var its = CB.children; if (CB._act >= 0 && its[CB._act]) its[CB._act].className = "it"; CB._act = Math.max(0, Math.min(its.length - 1, k)); its[CB._act].className = "it on"; its[CB._act].scrollIntoView({ block: "nearest" }); }
          function pick(x) { inp.value = x.v; inp._pend = x.v; close(); onPick(x); }
          inp.setAttribute("autocomplete", "off");
          inp.addEventListener("focus", function () { all = true; open(); });
          inp.addEventListener("click", function () { if (!CB) { all = true; open(); } });
          inp.addEventListener("input", function () { all = false; open(); });
          inp.addEventListener("blur", function () { setTimeout(function () { if (CB && CB._inp === inp) close(); }, 150); });
          inp.addEventListener("keydown", function (e) {
            if (!CB || CB._inp !== inp) return;
            if (e.key === "ArrowDown") { e.preventDefault(); e.stopImmediatePropagation(); hi(CB._act + 1); }
            else if (e.key === "ArrowUp") { e.preventDefault(); e.stopImmediatePropagation(); hi(CB._act - 1); }
            else if (e.key === "Enter" && CB._act >= 0) { e.preventDefault(); e.stopImmediatePropagation(); pick(CB._list[CB._act]); }
            else if (e.key === "Escape") { e.stopImmediatePropagation(); close(); }
          });
        }
        function picker(tr, td) {   // the vendor's recent PPTs in SRM (all categories); a click fills REC DT, MAJ CAT, DIV, SUB DIV, PPT NO
          var o = tr._row || {}; if (!o.VENDOR_NAME) { M.toast("Type the vendor name first", "bad"); return; }
          document.querySelectorAll(".pp-pk").forEach(function (x) { x.remove(); });
          var box = el("div", { "class": "pp-pk" }, el("div", { "class": "muted", text: "Looking up " + o.VENDOR_NAME + " in SRM…" }));
          document.body.appendChild(box);
          var rc = td.getBoundingClientRect(); box.style.left = Math.max(4, Math.min(window.innerWidth - 660, rc.left)) + "px"; box.style.top = Math.min(window.innerHeight - 200, rc.bottom + 2) + "px";
          var close = function () { box.remove(); document.removeEventListener("mousedown", out, true); document.removeEventListener("keydown", esc); };
          var out = function (e) { if (!box.contains(e.target)) close(); }, esc = function (e) { if (e.key === "Escape") close(); };
          setTimeout(function () { document.addEventListener("mousedown", out, true); document.addEventListener("keydown", esc); }, 0);
          M.get(SRM + "/ppts?vendor=" + encodeURIComponent(o.VENDOR_NAME) + "&date=" + (o.REC_DT || ymd(new Date())) + "&days=30").then(function (b) {
            var list = (b && b.data) || []; M.clear(box);
            box.appendChild(el("div", { style: { fontWeight: "700", marginBottom: "6px" }, text: o.VENDOR_NAME + " · " + list.length + " PPT(s) in SRM, last 30 days - click one to fill the row" }));
            if (!list.length) { box.appendChild(el("div", { "class": "muted", text: "No PPT of this vendor in SRM in the last 30 days. Check the name (pick it from the suggestions) or choose MAJ CAT and type PPT NO." })); return; }
            var t = el("table"), tb = el("tbody");
            t.appendChild(el("thead", {}, el("tr", {}, ["DATE", "PPT NO", "MAJ CAT", "DIV / SUB DIV", "STATUS", "PHOTOS"].map(function (h) { return el("th", { text: h }); }))));
            list.forEach(function (x) {
              var ph = el("td"); (x.photos || []).slice(0, 4).forEach(function (p) { ph.appendChild(el("img", { src: p.url, loading: "lazy" })); });
              if ((x.photos || []).length > 4) ph.appendChild(document.createTextNode(" +" + (x.photos.length - 4)));
              if (!(x.photos || []).length) ph.appendChild(document.createTextNode("-"));
              var row = el("tr", { title: "Fill this row with " + x.ppt_no }, [el("td", { text: fmt(ymd(x.received_at || x.created_at), "d") }), el("td", { text: x.ppt_no, style: { fontWeight: "600" } }),
                el("td", { text: x.major_category || "" }), el("td", { text: (x.division || "") + " / " + (x.sub_division || "") }), el("td", { text: x.status || "" }), ph]);
              row.addEventListener("click", function () { close(); apply(tr, x); });
              tb.appendChild(row);
            });
            t.appendChild(tb); box.appendChild(t);
          }, function (e) { M.clear(box); box.appendChild(el("div", { "class": "muted", text: "SRM look-up by vendor is not available yet (" + ((e && e.message) || e) + "). Choose MAJ CAT and the PPT NO is found from REC DT + vendor + category." })); });
        }
        function apply(tr, x) {
          if (!tr._id) return;
          var m0 = MCMAP[String(x.major_category || "").toUpperCase()] || {};
          var d = { REC_DT: ymd(x.received_at || x.created_at), MAJ_CAT: x.major_category || "", DIV: m0.division || x.division || "", SUB_DIV: m0.sub_division || x.sub_division || "", PPT_NO: x.ppt_no };
          if (passDt(x) && !(tr._row || {}).PASS_DT) d.PASS_DT = passDt(x);
          M.api("PATCH", SAPI + "/" + tr._id, { data: d }).then(function (b) { upsert(b.data); var key = [String(tr._row.VENDOR_NAME || "").toUpperCase(), String(d.MAJ_CAT).toUpperCase(), d.REC_DT].join("|"); delete LOOK[key]; draw(); M.toast("Row filled from SRM: " + x.ppt_no, "ok"); },
            function (e) { M.toast("Not saved: " + ((e && e.message) || e), "bad"); });
        }
        function photos(tr) {   // PHOTO = photos of the PPT in PPT NO
          var td = tr._phTd, o = tr._row || {}; if (!td) return;
          M.clear(td);
          var x = (tr._ppts || []).filter(function (p) { return String(p.ppt_no) === String(o.PPT_NO || ""); })[0], ph = (x && x.photos) || [];
          if (!o.PPT_NO) return;
          if (!x) { td.appendChild(el("span", { "class": "muted", text: tr._ppts ? "not in SRM look-up" : "…" })); return; }
          ph.slice(0, 4).forEach(function (p, i) { var im = el("img", { src: p.url, alt: p.design_number || "", loading: "lazy", title: (p.design_number || "") + " - click to open" }); im.addEventListener("click", function () { lightbox(x, i); }); td.appendChild(im); });
          if (ph.length > 4) td.appendChild(el("span", { "class": "muted", text: " +" + (ph.length - 4) }));
          if (!ph.length) td.appendChild(el("span", { "class": "muted", text: "no photos" }));
        }
        function lightbox(x, i) {
          var ph = x.photos || [], mo = el("div", { "class": "pp-lb" }), big = el("img"), cap = el("div", { style: { textAlign: "center", fontWeight: "600" } });
          var th = el("div", { "class": "th" }), show = function (k) { i = k; big.src = ph[k].url; cap.textContent = x.ppt_no + " · " + (x.vendor_name || "") + " · " + (x.major_category || "") + " · " + (k + 1) + " / " + ph.length + (ph[k].design_number ? " · design " + ph[k].design_number : ""); };
          ph.forEach(function (p, k) { var t = el("img", { src: p.url, loading: "lazy" }); t.addEventListener("click", function () { show(k); }); th.appendChild(t); });
          mo.appendChild(el("div", { "class": "bx" }, [cap, big, th])); show(i || 0);
          var esc = function (e) { if (e.key === "Escape") close(); else if (e.key === "ArrowRight") show((i + 1) % ph.length); else if (e.key === "ArrowLeft") show((i - 1 + ph.length) % ph.length); };
          var close = function () { mo.remove(); document.removeEventListener("keydown", esc); };
          mo.addEventListener("click", function (e) { if (e.target === mo) close(); }); document.addEventListener("keydown", esc); document.body.appendChild(mo);
        }
        function rowTr(r, no) {
          var tr = el("tr", { "class": r ? "" : "ghost" }); tr._id = r ? r._id : null; tr._row = r || null; tr._calc = {};
          var rx = el("button", { type: "button", "class": "rx", text: "x", title: "Delete this row" });
          var hn = el("td", { "class": "hn", title: RO ? "" : r ? "Drag to move the row" : "Type in this row to add it", style: RO ? { cursor: "default" } : null }, [el("span", { "class": "rn", text: r ? String(no) : "" }), r && !RO ? rx : ""]);
          hn.draggable = !!r && !RO; tr._hn = hn; tr.appendChild(hn);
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
            if (c.k === "sph") { var tdp = el("td", { "class": "sph" }); tr._phTd = tdp; tr.appendChild(tdp); return; }
            if (!c.ed) { var tdc = el("td", { "class": "calc" + (c.k === "t" ? " t" : ""), text: fmt(v, c.k) }); if (c.f === "TOT_COST") tr._tot = tdc; else tr._calc[c.f] = tdc; tr.appendChild(tdc); return; }
            if (RO) {   // read-only: the saved value as text, aligned like its column
              var tdr = el("td", { "class": c.k === "n2" ? "n" : c.k === "d" ? "d" : "", text: fmt(v, c.k === "n2" || c.k === "d" ? c.k : "t"), title: v ? String(v) : null });
              if (c.f === "TOT_COST" && r && r._totAuto) { tdr.style.color = "#666"; tdr.style.fontStyle = "italic"; tdr.title = "CUT + ST + IR + FIN"; }
              if (c.k === "ppt") tr._pptTd = tdr;
              if (c.k === "u") link(tdr, v);
              tr.appendChild(tdr); return;
            }
            var inp;
            inp = el("input", { type: c.k === "d" ? "date" : "text", value: v == null ? "" : String(v), "aria-label": c.h, spellcheck: "false" });
            if (c.k === "mc") inp.setAttribute("placeholder", MCS ? "pick…" : "");
            if (c.k === "n2") inp.setAttribute("inputmode", "decimal");
            inp._orig = inp.value;
            var td = el("td", { "class": "ce" + (c.k === "n2" ? " n" : c.k === "d" ? " d" : c.k === "u" ? " u" : ""), title: c.k === "t" && v ? String(v) : null }, inp);
            if (c.f === "TOT_COST") { if (r && r._totAuto) td.classList.add("auto"); td.title = "Worked out as CUT + ST + IR + FIN - type a value to replace it, clear it to go back to the sum"; }
            if (c.k === "u") link(td, v);
            if (c.f === "VENDOR_NAME") { td.classList.add("vn"); var pk = el("button", { type: "button", "class": "pk", text: "PPTs", title: "This vendor's PPTs in SRM (date, PPT NO, category, photos) - pick one to fill the row" }); pk.addEventListener("mousedown", function (e) { e.preventDefault(); }); pk.addEventListener("click", function () { picker(tr, td); }); td.appendChild(pk); tr._vnTd = td; }
            if (c.k === "ppt") { tr._pptTd = td; tr._pptCol = c; combo(inp, function () { return tr._pptItems || []; }, function () { if (inp.value !== inp._orig) save(tr, c, td, inp); }); }
            if (c.f === "VENDOR_NAME") combo(inp, function () { return VENDORS; }, function () { if (inp.value !== inp._orig) save(tr, c, td, inp); });
            var saveMc = function () {   // MAJ CAT only from the list; it fills DIV / SUB DIV
              var val = inp.value.trim(), m = MCMAP[val.toUpperCase()];
              if (val && MCS && !m) { inp.value = inp._orig; td.classList.add("err"); M.toast("Pick the major category from the list (type to search, also SRM fabric categories)", "bad"); setTimeout(function () { td.classList.remove("err"); }, 1500); return; }
              if (m) inp.value = m.major_category;
              if (inp.value === inp._orig) return;
              save(tr, c, td, inp, { DIV: (m && m.division) || "", SUB_DIV: (m && m.sub_division) || "" });
            };
            if (c.k === "mc" && MCS) combo(inp, function (typed) {   // the B&M master; typed text also finds SRM's other categories (fabric PPTs)
              var row = function (k, x) { var m = MCMAP[k.toUpperCase()] || {}; return { v: k, sub: (x ? "SRM · " : "") + [m.division, m.sub_division].filter(Boolean).join(" / ") }; };
              return MCS.map(function (k) { return row(k); }).concat(typed ? MCX.map(function (k) { return row(k, true); }) : []);
            }, saveMc);
            inp.addEventListener("change", function () {
              if (inp._pend === inp.value) return;   // just saved by a pick from the drop-down
              if (c.k === "mc") saveMc(); else if (inp.value !== inp._orig) save(tr, c, td, inp);
            });
            inp.addEventListener("keydown", function (e) {
              if (e.key === "Enter") { e.preventDefault(); if (inp.value !== inp._orig) save(tr, c, td, inp); move(tr, e.shiftKey ? -1 : 1, td); }
              else if (e.key === "Escape") { inp.value = inp._orig; td.classList.remove("err"); inp.blur(); }
              else if (c.k !== "d" && (e.key === "ArrowDown" || e.key === "ArrowUp")) { e.preventDefault(); move(tr, e.key === "ArrowDown" ? 1 : -1, td); }
            });
            tr.appendChild(td);
          });
          return tr;
        }
        rows.forEach(function (r, j) { var tr0 = rowTr(r, j + 1); tb.appendChild(tr0); lookup(tr0, false); });
        if (!RO && !Object.keys(filters).length && !q) for (var g = 0; g < 5; g++) tb.appendChild(rowTr(null, 0));
        if (!rows.length && (RO || Object.keys(filters).length || q)) tb.appendChild(el("tr", {}, el("td", { colspan: cs.length + 1, text: "No rows." })));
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
          (S ? (sheetErr ? " · could not load the sheet: " + sheetErr : (RO ? " · " + RO_TXT : " · type in a cell, it is saved for everyone")) : (CFG.refreshed && all[0] ? " · data " + (all[0][CFG.refreshed] || "") : ""));
        if (!S && loadErr) info.textContent = loadErr;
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
            if (c.k === "img") { var tdi = el("td"); photoCell(tdi, r); tr.appendChild(tdi); return; }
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
      }).catch(function (e) {   
        if (!ctx.alive()) return;
        all = []; loadErr = "Could not load the data: " + (e && e.message || e);
        if (T().sheet) draw(); else info.textContent = loadErr;
        if (M.toast) M.toast("Could not load " + CFG.title, "error");
      });
    }
  });
})();
