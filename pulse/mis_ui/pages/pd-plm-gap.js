// PD gap reports from the PLM app (B&M > PRODUCT DEVELOPMENT) - MIS pages, link-only, one per sheet 3-19 of Desktop
// "GAP REPORTS (1).xlsx" (user, 22-Dec-2026; sheets 1-2 = insp-pic.js). Data: master pd-plm-gap (PULSE.V_MST_PD_PLM_GAP), one row
// per PLM techpack article with a 1/0 flag per report, from the V2RETAIL.PLM mirror (07:00 + 12:00 IST). Every number opens the
// articles behind it, with an Excel download. Built from insp-pic.js. 22-Dec-2026 piyush: built as shells - PLM had no data for
// these steps yet, so they show 0 and the rules (see snowflake/pd-plm-gap/v_mst_pd_plm_gap.sql) still need checking on real data.
(function () {
  "use strict";
  var M = window.MIS, el = M.el;
  var KEYS = ["DIVISION", "SUB_DIVISION", "MAJ_CAT", "MVGR_1"], VKEYS = ["WEAVE_01", "MVGR_2", "VEND_CODE", "VEND_NAME"];
  var KCOLS = [{ f: "DIVISION", h: "DIV", k: "t", w: 9 }, { f: "SUB_DIVISION", h: "SUB DIV", k: "t", w: 10 }, { f: "MAJ_CAT", h: "MAJ CAT", k: "t", w: 18 }, { f: "MVGR_1", h: "MVGR 1", k: "t", w: 14 }];
  var VCOLS = [{ f: "WEAVE_01", h: "WEAVE01", k: "t", w: 12 }, { f: "MVGR_2", h: "MVGR2", k: "t", w: 14 }, { f: "VEND_CODE", h: "VEND CODE", k: "t", w: 10 }, { f: "VEND_NAME", h: "VEND NAME", k: "t", w: 24 }];
  var NOTE = " · rule from the PLM schema, to be checked once PLM is in use (22-Dec-2026: no PLM data yet)";
  function cfg(id, title, file, sub, v, kpis, band, cs) {
    var nums = cs.filter(function (c) { return c.k === "n"; }), lead = v ? VCOLS : KCOLS;
    return { id: id, title: title, file: file, refreshed: "LAST_SYNC", sub: sub + NOTE, searchHint: v ? "Search weave / MVGR2 / vendor…" : "Search div / sub div / maj cat / MVGR 1…",
      kpis: [{ h: "TOT ARTICLES", f: "_ALL" }].concat(kpis), band: band ? { from: lead.length, span: nums.length, h: band } : null,
      tabs: [{ id: "all", label: v ? "WEAVE01 / MVGR2 / VENDOR" : "DIV / SUB DIV / MAJ CAT / MVGR 1", keys: v ? VKEYS : KEYS, sums: nums.map(function (c) { return c.f; }),
        joins: cs.filter(function (c) { return c.k === "j"; }).map(function (c) { return c.f; }),
        cols: lead.concat(cs.map(function (c) { return c.k === "j" ? { f: c.f, h: c.h, k: "t", w: 30 } : { f: c.f, h: c.h, k: "n", w: 13, tot: "sum" }; })) }] };
  }
  var CFGS = {};
  [
    cfg("pd-tp-plan", "TECH PACK PREPARATION - PLAN VS ACTUAL DELAY GAP REPORT", "TECH PACK PREP PLAN VS ACTUAL", "Tech pack created more than 2 days after its season milestone date (tech pack creation)", false, [{"h": "TOT PLAN", "f": "TP_PLAN"}, {"h": ">02 DAYS AGEING DELAY", "f": "TP_PREP_DELAY"}], null, [{"f": "TP_PREP_DELAY", "h": ">02 DAYS AGEING", "k": "n"}]),
    cfg("pd-tp-app-delay", "TECHPACK APP. DELAY GAP REPORT", "TECHPACK APP DELAY", "Tech packs waiting more than 2 days at their approval level: DES. HEAD (level 1) -> PD MGR (level 2); PLM has no CAT HEAD level for tech packs", false, [{"h": "TOT APP PENDING", "f": "TP_PEND"}, {"h": "DES. HEAD", "f": "TP_PEND_DES_HEAD"}, {"h": "PD MGR", "f": "TP_PEND_PD_MGR"}, {"h": "CAT HEAD", "f": "TP_PEND_CAT_HEAD"}], "NO. OF PIC >02 DAYS AGEING", [{"f": "TP_DELAY_DES_HEAD", "h": "DES. HEAD", "k": "n"}, {"f": "TP_DELAY_PD_MGR", "h": "PD MGR", "k": "n"}, {"f": "TP_DELAY_CAT_HEAD", "h": "CAT HEAD", "k": "n"}]),
    cfg("pd-fab-ident", "FABRIC IDENTIFICATION - PLAN VS ACTUAL DELAY GAP REPORT", "FABRIC IDENTIFICATION PLAN VS ACTUAL", "Articles whose fabric was aligned more than 2 days after it was marked awaited (or still not aligned)", false, [{"h": "TOT FABRIC AWAITED", "f": "FAB_ID_PLAN"}, {"h": ">02 DAYS DELAY", "f": "FAB_ID_DELAY"}], null, [{"f": "FAB_ID_DELAY", "h": ">02 DAYS AGEING", "k": "n"}]),
    cfg("pd-final-samp", "FINAL SAMPLE APPROVAL PENDING GAP REPORT", "FINAL SAMPLE APP PENDING", "Recorded samples in approval for more than 1 day: DES. HEAD (level 1) -> PD MGR (level 2)", false, [{"h": "TOT FINAL SAMPLE", "f": "FS_TOT"}, {"h": "APP PENDING", "f": "FS_PEND"}], "NO. OF PIC >01 DAYS AGEING", [{"f": "FS_DELAY_DES_HEAD", "h": "DES. HEAD", "k": "n"}, {"f": "FS_DELAY_PD_MGR", "h": "PD MGR", "k": "n"}, {"f": "FS_DELAY_CAT_HEAD", "h": "CAT HEAD", "k": "n"}]),
    cfg("pd-samp-dev", "SAMPLE APPROVAL WITH DEVIATIONS GAP REPORT", "SAMPLE APP WITH DEVIATIONS", "Samples approved although differences from the tech pack were recorded", false, [{"h": "TOT", "f": "APP_DEV"}], null, [{"f": "APP_DEV", "h": "QTY", "k": "n"}, {"f": "APP_DEV_RMK", "h": "REMARKS", "k": "j"}]),
    cfg("pd-samp-app-rej", "SAMPLE APPROVAL REJECTION GAP REPORT", "SAMPLE APP REJECTION", "Samples sent back at approval (changes requested by DES. HEAD / PD MGR)", false, [{"h": "TOT", "f": "APP_REJ"}], null, [{"f": "APP_REJ", "h": "QTY", "k": "n"}, {"f": "APP_REJ_BY", "h": "REJ APP BY", "k": "j"}, {"f": "APP_REJ_RMK", "h": "REMARKS", "k": "j"}]),
    cfg("pd-samp-rej", "SAMPLE REJECTION GAP REPORT", "SAMPLE REJECTION", "Samples failed at receipt from sampling", false, [{"h": "TOT", "f": "SAMP_REJ"}], null, [{"f": "SAMP_REJ", "h": "QTY", "k": "n"}, {"f": "SAMP_REJ_RMK", "h": "REMARKS", "k": "j"}]),
    cfg("pd-des-chg", "DESIGN CHANGED AFTER SAMPLE APPROVAL GAP REPORT", "DESIGN CHANGED AFTER SAMP APP", "Tech pack changes (not fabric) raised after the sample was approved", false, [{"h": "TOT", "f": "DES_CHG"}], null, [{"f": "DES_CHG", "h": "QTY", "k": "n"}, {"f": "DES_CHG_RMK", "h": "REMARKS", "k": "j"}, {"f": "DES_CHG_BY", "h": "CHANGED BY", "k": "j"}]),
    cfg("pd-fab-opt", "FABRIC OPTIONS SUBMISSION DELAY GAP REPORT", "FABRIC OPTIONS SUBMISSION DELAY", "Fabric options not submitted within 3 days - no PLM record reaches Snowflake for this yet, so it shows 0", true, [{"h": "TOT", "f": "FAB_OPT_DELAY"}], null, [{"f": "FAB_OPT_DELAY", "h": "SUBMISSION DELAY >03 DAYS", "k": "n"}]),
    cfg("pd-trim-ident", "TRIM & ACCESSORIES IDENTIFICATION DELAY GAP REPORT", "TRIM ACCESSORIES IDENTIFICATION DELAY", "Trims and accessories not identified within 3 days - PLM has no field for this yet, so it shows 0", true, [{"h": "TOT", "f": "TRIM_DELAY"}], null, [{"f": "TRIM_DELAY", "h": "IDENTIFICATION DELAY >03 DAYS", "k": "n"}]),
    cfg("pd-samp-qc", "SAMPLE QUALITY FAILURE GAP REPORT", "SAMPLE QUALITY FAILURE", "Samples failed at approval more than 3 days ago and not passed since", false, [{"h": "TOT", "f": "SAMP_QC_FAIL"}], null, [{"f": "SAMP_QC_FAIL", "h": ">03 DAYS", "k": "n"}, {"f": "SAMP_QC_RMK", "h": "REMARKS", "k": "j"}]),
    cfg("pd-tp-mismatch", "APPROVED SAMPLE AND TECH PACK MISMATCH GAP REPORT", "APPROVED SAMPLE TECH PACK MISMATCH", "Approved samples whose latest tech pack is newer than the approved one", false, [{"h": "TOT", "f": "TP_MISMATCH"}], null, [{"f": "TP_MISMATCH", "h": "QTY", "k": "n"}, {"f": "TP_MISMATCH_RMK", "h": "REMARKS", "k": "j"}]),
    cfg("pd-fab-chg", "FABRIC CHANGED AFTER SAMPLE APPROVAL GAP REPORT", "FABRIC CHANGED AFTER SAMPLE APP", "Fabric changes in the tech pack raised after the sample was approved", false, [{"h": "TOT", "f": "FAB_CHG"}], null, [{"f": "FAB_CHG", "h": "QTY", "k": "n"}, {"f": "FAB_CHG_RMK", "h": "REMARKS", "k": "j"}]),
    cfg("pd-handover-delay", "APPROVED SAMPLE HANDOVER TO PRODUCTION DELAY GAP REPORT", "APPROVED SAMPLE HANDOVER DELAY", "Approved samples not sent to buying (production) within 2 days of approval", false, [{"h": "TOT", "f": "HANDOVER_DELAY"}], null, [{"f": "HANDOVER_DELAY", "h": "QTY", "k": "n"}, {"f": "DEV_STAGE", "h": "REMARKS (STAGE NOW)", "k": "j"}]),
    cfg("pd-samp-sub", "SAMPLE SUBMISSION - PLAN VS ACTUAL DELAY GAP REPORT", "SAMPLE SUBMISSION PLAN VS ACTUAL", "Samples received more than 2 days after their season milestone date (sample received), or still not received", false, [{"h": "TOT PLAN", "f": "SS_PLAN"}, {"h": "DELAY ABOVE 02 DAYS", "f": "SS_DELAY"}], null, [{"f": "SS_DELAY", "h": "DELAY ABOVE 02 DAYS", "k": "n"}, {"f": "STAGE", "h": "REMARKS (STAGE NOW)", "k": "j"}]),
    cfg("pd-tna-not-upd", "PRODUCT DEVELOPMENT TNA NOT UPDATED GAP REPORT", "PD TNA NOT UPDATED", "Started articles (not yet approved / handed to PO) whose PLM stage has not changed for more than 7 days", false, [{"h": "TOT", "f": "TNA_NOT_UPD"}], null, [{"f": "TNA_NOT_UPD", "h": "NOT UPDATED IN TNA", "k": "n"}]),
    cfg("pd-no-bulk-ref", "FINAL APPROVED SAMPLE NOT AVAILABLE FOR BULK REFERENCE GAP REPORT", "FINAL APPROVED SAMPLE NOT AVAILABLE", "Approved samples sent to buying with no sample handover recorded", false, [{"h": "TOT", "f": "NO_BULK_REF"}], null, [{"f": "NO_BULK_REF", "h": "QTY", "k": "n"}])
  ].forEach(function (c) { CFGS[c.id] = c; });
  // groups of the articles by the tab keys; only groups with a gap (one of the sums > 0) are shown; joins = the texts of those articles
  function rowsFor(t, all) {
    var g = {}, out = [];
    all.forEach(function (r) {
      if (!t.sums.some(function (f) { return Number(r[f]) === 1; })) return;
      var key = t.keys.map(function (k) { return r[k] == null ? "" : r[k]; }).join("|");
      var o = g[key]; if (!o) { o = g[key] = {}; t.keys.forEach(function (k) { o[k] = r[k]; }); t.sums.forEach(function (f) { o[f] = 0; }); o._rows = []; o._j = {}; out.push(o); }
      o._rows.push(r); t.sums.forEach(function (f) { o[f] += Number(r[f]) || 0; });
      (t.joins || []).forEach(function (f) { if (r[f] != null && r[f] !== "") o._j[f + "|" + r[f]] = 1; });
    });
    out.forEach(function (o) { (t.joins || []).forEach(function (f) { o[f] = Object.keys(o._j).filter(function (x) { return x.indexOf(f + "|") === 0; }).map(function (x) { return x.slice(f.length + 1); }).join("; "); }); });
    return out.sort(function (a, b) { for (var i = 0; i < t.keys.length; i++) { var c = String(a[t.keys[i]] || "").localeCompare(String(b[t.keys[i]] || "")); if (c) return c; } return 0; });
  }
  function build(CFG) {
  var API = "/api/v1/masters/pd-plm-gap", SIZE = 500, PAR = 4, LS = "mis." + CFG.id + ".";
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
    if (document.getElementById("pg-css")) return;
    var s = document.createElement("style"); s.id = "pg-css";
    s.textContent = [
      ".pp-card .card-b{padding:8px 10px}",
      ".pp-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 8px}",
      ".pp-bar input[type=search]{min-width:240px}",
      ".pp-tabs{display:inline-flex;border:1px solid #9aa4b2;border-radius:4px;overflow:hidden}",
      ".pp-ttl{font:700 14px Calibri,Carlito,'Segoe UI',Arial,sans-serif;background:" + HEAD + ";border:1px solid #8c8c8c;text-align:center;padding:4px;margin:0 0 8px}",
      ".pp-kpi{margin:0 0 10px} .pp-kpi table.pp{table-layout:auto} .pp-kpi table.pp th{min-width:110px;padding:3px 8px}",
      ".pp-kpi table.pp td{font-size:14px;font-weight:700;text-align:center}",
      "table.pp thead tr.b th{background:" + HEAD + "}",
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

  // ── the articles behind a clicked number ──
  var DCOLS = [["ARTICLE_NO", "ARTICLE NO.", "t", 12], ["DIVISION", "DIV", "t", 8], ["SUB_DIVISION", "SUB DIV", "t", 9], ["MAJ_CAT", "MAJ CAT", "t", 18],
    ["MVGR_1", "MVGR 1", "t", 12], ["MVGR_2", "MVGR 2", "t", 14], ["WEAVE_01", "WEAVE01", "t", 11], ["VEND_CODE", "VEND CODE", "t", 10], ["VEND_NAME", "VEND NAME", "t", 20],
    ["STAGE", "PLM STAGE", "t", 12], ["DEV_STAGE", "DEV STAGE", "t", 12], ["DESIGNER", "DESIGNER", "t", 16], ["STAGE_CHANGED_AT", "STAGE CHANGED", "t", 15],
    ["TP_PLAN_DATE", "TECH PACK PLAN", "d", 11], ["TP_ACT_DATE", "TECH PACK ACT", "d", 11], ["SS_PLAN_DATE", "SAMPLE PLAN", "d", 11], ["SS_ACT_DATE", "SAMPLE RECEIVED", "d", 11]
  ].map(function (c, i) { return { f: c[0], h: c[1], k: c[2], w: c[3], tot: i === 0 ? "count" : null, rule: null }; });
  function drill(title, list) {
    var old = document.getElementById("pp-drill"); if (old) old.remove();
    list = list.slice().sort(function (a, b) { return String(a.ARTICLE_NO).localeCompare(String(b.ARTICLE_NO)); });
    var t = el("table", { "class": "pp" }), cg = el("colgroup"), tw = 0;
    DCOLS.forEach(function (c) { var w = Math.max(50, Math.round(c.w * 7.5)); tw += w; cg.appendChild(el("col", { style: { width: w + "px" } })); });
    t.style.width = tw + "px"; t.appendChild(cg);
    t.appendChild(el("thead", {}, el("tr", {}, DCOLS.map(function (c) { return el("th", { style: { position: "sticky", top: "0", cursor: "default", paddingRight: "6px" }, text: c.h }); }))));
    var tb = el("tbody");
    list.forEach(function (r) { tb.appendChild(el("tr", {}, DCOLS.map(function (c) { var v = r[c.f];
      if (c.k === "u") return el("td", { "class": "d" }, v && /^https?:\/\//i.test(String(v)) ? el("a", { href: v, target: "_blank", rel: "noopener noreferrer", text: "Photo" }) : null);
      return el("td", { "class": c.k === "n" ? "n" : "", text: fmt(v, c.k), title: c.k === "t" && v ? String(v) : null }); }))); });
    t.appendChild(tb);
    var xl = el("button", { type: "button", "class": "btn primary sm", text: "⭳ Download Excel" }), x = el("button", { type: "button", "class": "btn sm", text: "Close" });
    var panel = el("div", { style: { background: "var(--surface,#fff)", color: "var(--text,#111)", borderRadius: "8px", width: "94vw", maxHeight: "86vh", display: "flex", flexDirection: "column", boxShadow: "0 12px 40px rgba(0,0,0,.35)" } }, [
      el("div", { style: { display: "flex", gap: "8px", alignItems: "center", padding: "10px 12px", borderBottom: "1px solid #d0d7e2" } },
        [el("b", { text: title + " · " + list.length + " article" + (list.length === 1 ? "" : "s") }), el("span", { style: { flex: "1" } }), xl, x]),
      el("div", { style: { overflow: "auto", background: "#fff", margin: "8px" } }, t)]);
    var ov = el("div", { id: "pp-drill", style: { position: "fixed", inset: "0", zIndex: "1100", background: "rgba(0,0,0,.45)", display: "flex", alignItems: "center", justifyContent: "center" } }, panel);
    function close() { ov.remove(); document.removeEventListener("keydown", esc, true); }
    function esc(e) { if (e.key === "Escape") close(); }
    x.addEventListener("click", close);
    ov.addEventListener("mousedown", function (e) { if (e.target === ov) close(); });
    document.addEventListener("keydown", esc, true);
    xl.addEventListener("click", function () {
      var blob = xlsx("Articles", sheetXml(title + " (" + list.length + " articles)", DCOLS, list, { ARTICLE_NO: list.length }, {}));
      var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = CFG.file + " - " + title.replace(/[\\/:*?"<>|]/g, " ").slice(0, 90) + ".xlsx";
      document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000);
    });
    document.body.appendChild(ov);
  }
  // articles of a group (or of all shown groups) that count in column f (its 1/0 flag)
  function behind(groups, f) {
    var out = [];
    groups.forEach(function (o) { (o._rows || []).forEach(function (r) { if (Number(r[f]) === 1) out.push(r); }); });
    return out;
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
      var box = el("div", { "class": "pp-wrap" }), kbox = el("div", { "class": "pp-kpi" });
      M.setHeader({ title: CFG.title, sub: CFG.sub, actions: [], tiles: [], crumbs: [{ label: "B&M › PRODUCT DEVELOPMENT", href: "/" }, { label: CFG.title, href: "/mis/" + CFG.id }] });
      ctx.main.appendChild(el("div", { "class": "card pp-card" }, el("div", { "class": "card-b" }, [el("div", { "class": "pp-ttl", text: CFG.title }), kbox, el("div", { "class": "pp-bar" }, [tabs, search, info, clr, el("span", { style: { flex: "1" } }), colB, rst, xl]), box])));
      ctx.onLeave(function () { closePop(); var d = document.getElementById("pp-drill"); if (d) d.remove(); });
      var tm = null; search.addEventListener("input", function () { clearTimeout(tm); tm = setTimeout(function () { q = search.value.trim().toLowerCase(); draw(); }, 200); });
      clr.addEventListener("click", function () { filters = {}; q = ""; search.value = ""; draw(); });
      rst.addEventListener("click", function () { st("order", null); st("hidden", null); st("widths", null); draw(); });

      function cols() {   // tab columns in the user's order, without hidden ones
        var t = T(), order = st("order") || [], hid = st("hidden") || {};
        var cs = t.cols.slice().sort(function (a, b) { var ia = order.indexOf(a.f), ib = order.indexOf(b.f); return (ia < 0 ? 999 + t.cols.indexOf(a) : ia) - (ib < 0 ? 999 + t.cols.indexOf(b) : ib); });
        return cs.filter(function (c) { return !hid[c.f]; });
      }
      function base() { return rowsFor(T(), all); }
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
        var title = CFG.title + " - " + t.label + " (" + rows.length + " rows)" + (Object.keys(filters).length || q ? " - filtered" : "");
        var blob = xlsx(t.label, sheetXml(title, cs, rows, totals(rows), st("widths") || {}));
        var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = CFG.file + " - " + t.label + ".xlsx";
        document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000);
      });

      function pin(t) { if (!t || !t.tHead) return; var top = 0; Array.prototype.forEach.call(t.tHead.rows, function (tr) { Array.prototype.forEach.call(tr.cells, function (th) { th.style.top = Math.floor(top) + "px"; }); top += tr.getBoundingClientRect().height; }); }
      function kpis() {   // the top boxes of the Excel: all articles, not the filters; a number opens its articles
        var t = el("table", { "class": "pp" }), h = el("tr"), v = el("tr");
        CFG.kpis.forEach(function (k) {
          var list = k.f === "_ALL" ? all : all.filter(function (r) { return Number(r[k.f]) === 1; });
          h.appendChild(el("th", { text: k.h, style: { cursor: "default", paddingRight: "6px", position: "static" } }));
          var td = el("td", { "class": "n", text: fmt(list.length, "n") });
          if (list.length) { td.style.cursor = "pointer"; td.style.textDecoration = "underline"; td.title = "Click to see these " + fmt(list.length, "n") + " articles";
            td.addEventListener("click", function () { drill(k.h, list); }); }
          v.appendChild(td);
        });
        t.appendChild(el("thead", {}, h)); t.appendChild(el("tbody", {}, v));
        M.clear(kbox).appendChild(t);
      }
      function draw() {
        closePop(); kpis();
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
          else if (c.tot && v !== undefined) {
            var tc = el("th", { text: fmt(v, "n") });
            if (num(v) > 0) { tc.style.cursor = "pointer"; tc.style.textDecoration = "underline"; tc.title = "Click to see these " + fmt(v, "n") + " articles";
              tc.addEventListener("click", function () { drill("TOTAL · " + c.h, behind(view(), c.f)); }); }
            trT.appendChild(tc);
          }
          else if (first && !c.tot) { first = false; trT.appendChild(el("th", { "class": "l", text: "TOTAL" })); }
          else trT.appendChild(el("th"));
        });
        if (CFG.band) {   // the band heading over the level columns, as in the Excel
          var inBand = function (c) { return T().cols.indexOf(c) >= CFG.band.from && T().cols.indexOf(c) < CFG.band.from + CFG.band.span; };
          var br = el("tr", { "class": "b" }), j = 0;
          while (j < cs.length) {
            if (inBand(cs[j])) { var n = 0; while (j + n < cs.length && inBand(cs[j + n])) n++; br.appendChild(el("th", { colspan: n, text: CFG.band.h, style: { position: "sticky", cursor: "default" } })); j += n; }
            else { br.appendChild(el("th", { style: { position: "sticky", cursor: "default" } })); j++; }
          }
          th.appendChild(br);
        }
        th.appendChild(hr); th.appendChild(trT); t.appendChild(th);
        var tb = el("tbody"), LIM = 3000;
        rows.slice(0, LIM).forEach(function (r) {
          var tr = el("tr");
          cs.forEach(function (c) {
            var v = r[c.f], td = el("td", { "class": c.k === "n" ? "n" : c.k === "d" ? "d" : "", text: fmt(v, c.k), title: c.k === "t" && v ? String(v) : null });
            var g = c.rule ? rate(v, c.rule) : null; if (g) { td.style.background = CLR[g][0]; td.style.color = CLR[g][1]; }
            if (c.k === "n" && num(v) > 0 && r._rows) {   // click a number = its articles
              td.style.cursor = "pointer"; td.style.textDecoration = "underline"; td.title = "Click to see these " + fmt(v, "n") + " articles";
              td.addEventListener("click", function () { drill(T().keys.map(function (k) { return r[k] || "(blank)"; }).join(" · ") + " · " + c.h, behind([r], c.f)); });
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
  }
  Object.keys(CFGS).forEach(function (k) { build(CFGS[k]); });
})();
