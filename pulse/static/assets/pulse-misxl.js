/* 07-Dec-2026: hand-patched bundle chunks are served without Cache-Control, so Chrome may keep the OLD Canvas (old Time picker, no
   Date/Month/Year/Range tabs) from its heuristic cache. Once per CB version: re-download the patched chunks bypassing the cache, then reload once. */
/* 15-Dec-2026: rf1 = Canvas patched for the row-heading value filters (dashboard tree tables). */
/* 29-Dec-2026: co1 = Canvas: a table visual's "colOrder" (columns in a given order); Masters: VEHICLE TAT cards follow its filters. */
(function(){try{var V='20261229co1',K='pxChunkV',C=['/assets/Canvas-CX7P4GnH.js','/assets/ReportView-BWRR0xh7.js','/assets/Masters-Ctfe7iZu.js'];
  if(typeof localStorage==='undefined'||localStorage.getItem(K)===V||!window.fetch)return;
  Promise.all(C.map(function(u){return fetch(u,{cache:'reload',credentials:'same-origin'}).catch(function(){})})).then(function(){
    localStorage.setItem(K,V);if(performance.getEntriesByType('resource').some(function(r){return C.some(function(c){return r.name.indexOf(c)>=0})}))location.reload()})}catch(e){}})();
/* 13-Nov-2026: MIS-workspace Excel layout on allocation report tables (Masters view of alc-* / wm-zstodo5-* / mdm-art-po-vdr-gap).
   Adds class "mis-xl" to the data table (styles in index-BhTALb0-.css, block "13-Nov-2026 (3)") and shows code columns
   (GEN-ART, VAR ART, MERG V-CD, ACT VND-CD, PO MRG VDR) without thousands commas. Loaded from index.html with ?v= so browsers
   pick it up on a normal refresh. Same as the Masters bundle patch (__pulseXL); either one alone is enough. */
(function () {
  "use strict";
  var CODES = /^(GEN-ART|GEN ART|VAR ART|VAR-ART|MERG V-CD|ACT VND-CD|PO MRG VDR)$/;
  function isAlc() {
    var m = /^\/masters\/view\/([^\/?#]+)/.exec(location.pathname); if (!m) return false;
    var c = decodeURIComponent(m[1]);
    return /^alc-/.test(c) || /^wm-zstodo5-/.test(c) || c === "mdm-art-po-vdr-gap";
  }
  function run() {
    if (!isAlc()) return;
    var ts = document.querySelectorAll("table.data.xl");
    for (var i = 0; i < ts.length; i++) {
      var t = ts[i];
      if (!t.classList.contains("mis-xl")) t.classList.add("mis-xl");
      var hr = t.tHead && t.tHead.rows[t.tHead.rows.length - 1]; if (!hr || !t.tBodies[0]) continue;
      // column widths like the MIS grid: a heading wraps to at most 2 lines (Calibri 8 pt ~5.6 px a letter + room for the icons)
      for (var w = 0; w < hr.cells.length; w++) {
        var th = hr.cells[w]; if (th.style.width) continue;            // the viewer resized it: keep theirs
        var L = (th.textContent || "").trim().length, mw = L <= 12 ? L * 6 + 30 : Math.ceil(L / 2) * 6 + 34;
        mw = Math.max(48, Math.min(170, mw)) + "px"; if (th.style.minWidth !== mw) th.style.minWidth = mw;
      }
      var idx = [];
      for (var j = 0; j < hr.cells.length; j++) { if (CODES.test((hr.cells[j].textContent || "").trim())) idx.push(j); }
      if (!idx.length) continue;
      var rows = t.tBodies[0].rows;
      for (var r = 0; r < rows.length; r++) for (var k = 0; k < idx.length; k++) {
        var td = rows[r].cells[idx[k]]; if (!td) continue;
        var n = td.firstChild; if (!n || n.nodeType !== 3 || td.childNodes.length !== 1) continue;   // edit React's own text node in place
        var s = n.nodeValue; if (/^\d{1,3}(,\d{2,3})+$/.test(s)) n.nodeValue = s.replace(/,/g, "");
      }
    }
  }
  var busy = false;
  // 13-Nov-2026 (user: "open the report in v2pulse allocation folder only, not in mis workspace"): an allocation
  // "· Explorer" report (a link to /mis/alc-explorer) opens INSIDE its V2Pulse report page - the link card is replaced by
  // the explorer in a frame (embed=1: no MIS menu). The server lets only /mis/alc-explorer be framed, same origin only.
  var FRAME_OK = null;
  function embed() {
    if (!/^\/reports\/view\//.test(location.pathname)) return;
    var cards = document.querySelectorAll("main section.card");
    for (var i = 0; i < cards.length; i++) {
      var c = cards[i]; if (c.getAttribute("data-alcx")) continue;
      var u = (c.querySelector(".break-all") || {}).textContent || "";
      // 17-Nov-2026 (user: "show the report in the V2 Retail intranet, not the MIS workspace"): + the Planning Explorer
      var m = /\/mis\/(?:(?:alc|pln|stk-plan)-explorer\?[^\s]*|stk-plan-(?:dc|mrst-gap-\w+|mrdc-gap-\w+)(?:\?[^\s]*)?|hr-gap\?[^\s]*|scm-summary(?:\?[^\s]*)?|(?:asn|pp)-(?:report|dashboard|summary)(?:\?[^\s]*)?|sampling-(?:oneliner|report)(?:\?[^\s]*)?|ppt-(?:report|summary|dashboard)(?:\?[^\s]*)?|vgrt-(?:report|summary|dashboard)(?:\?[^\s]*)?|grt-report(?:\?[^\s]*)?|vmeet-(?:summary|report)(?:\?[^\s]*)?|plng-(?:nat-model|st-bom-summary|st-bom|co-bom-summary)|pln-prj-tracker)/.exec(u); if (!m) continue;   // 31-Dec-2026 V65022: + PLANNING - PROJECT TRACKER 2026-27   // 16-Dec-2026 Pinku: + ASN DETAILED REPORT (PO COMT > ASN) opens inside its report page, not the MIS workspace   // 11-Dec-2026: + CURRENT MRDC DISPLAY GAP (/mis/stk-plan-dc)   // 10-Dec-2026: + Retail HR gap grids (/mis/hr-gap?rpt=)   // 10-Dec-2026: + CENTRAL SCM SUMMARY RPT (/mis/scm-summary)   // 08-Dec-2026: + STK PLAN explorer (08-Dec fix: "if (!m) continue" had slipped into this comment -> every report card was hidden, Open button gone)
      // only once the server allows the frame (after its restart); until then the card's Open button stays
      if (FRAME_OK === null) { FRAME_OK = "?"; fetch("/mis/alc-explorer", { method: "HEAD", credentials: "same-origin" }).then(function (r) {
        FRAME_OK = /sameorigin/i.test(r.headers.get("x-frame-options") || "") ? "y" : "n"; sched(); }, function () { FRAME_OK = "n"; }); }
      if (FRAME_OK !== "y") return;
      c.setAttribute("data-alcx", "1"); c.style.display = "none";
      var p = c.previousElementSibling; if (p && p.tagName === "P") p.style.display = "none";
      var src = m[0] + (m[0].indexOf("embed=") < 0 ? (m[0].indexOf("?") < 0 ? "?embed=1" : "&embed=1") : "");
      // 18-Dec-2026: the PP SAMPLE DETAILED REPORT opened with ?rpt=<tab>&ppj=<slicers> (the PP dashboard's bars) - passed to the frame
      if (/\/mis\/pp-report/.test(m[0]) || /\/mis\/sampling-report/.test(m[0]) || /\/mis\/ppt-report/.test(m[0]) || /\/mis\/v?grt-report/.test(m[0])) { var sp0 = new URLSearchParams(location.search); ["rpt", "ppj"].forEach(function (k) { if (sp0.get(k)) src += "&" + k + "=" + encodeURIComponent(sp0.get(k)); }); }
      var f = document.createElement("iframe");
      f.src = src; f.title = /pln-prj-tracker/.test(m[0]) ? "PLANNING - PROJECT TRACKER 2026-27" : /plng-nat-model/.test(m[0]) ? "PLANOGRAM — NATIONAL MODEL" : /plng-st-bom-summary/.test(m[0]) ? "PLANOGRAM — ST BOM SUMMARY" : /plng-st-bom/.test(m[0]) ? "PLANOGRAM — ST BOM" : /plng-co-bom-summary/.test(m[0]) ? "PLANOGRAM — CO BOM SUMMARY" : /sampling-oneliner/.test(m[0]) ? "SAMPLING PRODUCTIVITY - ONE LINER" : /sampling-report/.test(m[0]) ? "SAMPLING PRODUCTIVITY - DETAIL" : /vgrt-report/.test(m[0]) ? "VENDOR GRT DETAILED REPORT - KOLKATA DC" : /grt-report/.test(m[0]) ? "VENDOR GRT DETAILED REPORT - SHED-C DC" : /vgrt-summary/.test(m[0]) ? "VENDOR GRT SUMMARY REPORT" : /vgrt-dashboard/.test(m[0]) ? "VENDOR GRT DASHBOARD" : /vmeet-summary/.test(m[0]) ? "NEXT 7 DAYS VENDOR MEETING - DIVISION WISE" : /vmeet-report/.test(m[0]) ? "VENDOR MEETING DETAILED REPORT" : /ppt-report/.test(m[0]) ? "PRESENTATION DETAILED REPORT" : /ppt-summary/.test(m[0]) ? "PRESENTATION SUMMARY REPORT" : /ppt-dashboard/.test(m[0]) ? "PRESENTATION DASHBOARD" : /pp-dashboard/.test(m[0]) ? "PP SAMPLE DASHBOARD" : /pp-summary/.test(m[0]) ? "PP SAMPLE SUMMARY REPORT" : /pp-report/.test(m[0]) ? "PP SAMPLE DETAILED REPORT" : /asn-dashboard/.test(m[0]) ? "ASN DASHBOARD" : /asn-summary/.test(m[0]) ? "ASN DAILY SUMMARY REPORT" : /asn-report/.test(m[0]) ? "ASN DETAILED REPORT" : /hr-gap/.test(m[0]) ? "Retail HR gap report" : /scm-summary/.test(m[0]) ? "CENTRAL SCM SUMMARY RPT" : /(pln|stk-plan)-explorer|stk-plan-(dc|mrst-gap-\w+|mrdc-gap-\w+)/.test(m[0]) ? "Planning explorer" : "Allocation explorer"; f.className = "alcx-frame";
      f.style.cssText = "display:block;width:100%;border:1px solid var(--border,#dde3ea);border-radius:10px;background:var(--surface,#fff)";
      c.parentNode.insertBefore(f, c.nextSibling);
      var fit = function () { var top = f.getBoundingClientRect().top + window.scrollY; f.style.height = Math.max(520, window.innerHeight - top - 16) + "px"; };
      fit(); window.addEventListener("resize", fit);
    }
  }
  // 17-Nov-2026: the framed explorer's Full screen covers the whole window (it posts {type: "sx-full", on}); Exit / Esc
  // inside the frame puts it back
  window.addEventListener("message", function (ev) {
    if (ev.origin !== location.origin || !ev.data || ev.data.type !== "sx-full") return;
    var fs = document.querySelectorAll("iframe.alcx-frame");
    for (var i = 0; i < fs.length; i++) {
      if (fs[i].contentWindow !== ev.source) continue;
      var f = fs[i];
      if (ev.data.on) {
        f.setAttribute("data-full", "1");
        f.style.position = "fixed"; f.style.left = "0"; f.style.top = "0"; f.style.width = "100vw"; f.style.height = "100vh";
        f.style.zIndex = "2147483000"; f.style.borderRadius = "0"; f.style.border = "0";
        document.documentElement.style.overflow = "hidden";
      } else {
        f.removeAttribute("data-full");
        f.style.position = ""; f.style.left = ""; f.style.top = ""; f.style.width = "100%"; f.style.zIndex = "";
        f.style.borderRadius = "10px"; f.style.border = "1px solid var(--border,#dde3ea)";
        document.documentElement.style.overflow = "";
        window.dispatchEvent(new Event("resize"));
      }
    }
  });
  // 10-Dec-2026 (V65022: "it should link to the Excel format - when I open it, it opens the report in the previous format"): the
  // 4 Retail HR gap masters of Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT open as their Excel grid (/mis/hr-gap?rpt=,
  // pulse/modules/mis_hr_gap_explorers.py) in place of the plain master table. The master page's own content is hidden, not
  // removed, so leaving the page restores it. Only once the server has the grid (HEAD /mis/hr-gap answers SAMEORIGIN).
  var HRGAP = { "hr-seat-bgt-vs-act": "hr-gap-seat", "hr-naps-bgt-vs-act": "hr-gap-naps", "hr-geo-attendance": "hr-gap-geo",
                "hr-punch-location-gap": "hr-gap-punch",
                "hr-mngmt-gap-report": "hr-gap-mngmt", "hr-non-mngmt-gap-report": "hr-gap-nonmngmt",   // 11-Dec-2026 Pinku: + MANAGEMENT GAP REPORT (GRC PEND look)
                "hr-loc-absent-gap": "hr-gap-absent", "hr-loc-attend-gap": "hr-gap-attend", "hr-loc-bgt-gap": "hr-gap-bgt",
                "hr-loc-emp-absent-gap": "hr-gap-empabs" }, HG_OK = null;   // 11-Dec-2026 Pinku: HR > ATTENDANCE > LOC._ABSENT TD/MTD GAP REPORT
  function hrGap() {
    var m = /^\/masters\/view\/([^\/?#]+)/.exec(location.pathname), code = m ? HRGAP[decodeURIComponent(m[1])] : null;
    var old = document.querySelector("iframe.hrgap-frame");
    if (old && (!code || old.getAttribute("data-rpt") !== code)) { old.parentNode.removeChild(old); }
    if (!code || (old && !old.isConnected)) {
      var hid = document.querySelectorAll("[data-hrgap-hid]");
      for (var h = 0; h < hid.length; h++) { hid[h].style.display = ""; hid[h].removeAttribute("data-hrgap-hid"); }
    }
    if (!code) return;
    if (HG_OK === null) { HG_OK = "?"; fetch("/mis/hr-gap", { method: "HEAD", credentials: "same-origin" }).then(function (r) {
      HG_OK = /sameorigin/i.test(r.headers.get("x-frame-options") || "") ? "y" : "n"; sched(); }, function () { HG_OK = "n"; }); }
    if (HG_OK !== "y") return;
    var main = document.querySelector("main"); if (!main) return;
    for (var i = 0; i < main.children.length; i++) {
      var ch = main.children[i];
      if (!ch.classList.contains("hrgap-frame") && ch.style.display !== "none") { ch.setAttribute("data-hrgap-hid", "1"); ch.style.display = "none"; }
    }
    if (document.querySelector("iframe.hrgap-frame")) return;
    var f = document.createElement("iframe");
    f.src = "/mis/hr-gap?rpt=" + code + "&embed=1"; f.title = "Retail HR gap report"; f.className = "alcx-frame hrgap-frame";
    f.setAttribute("data-rpt", code);
    f.style.cssText = "display:block;width:100%;border:1px solid var(--border,#dde3ea);border-radius:10px;background:var(--surface,#fff)";
    main.insertBefore(f, main.firstChild);
    var fit = function () { if (!f.isConnected || f.getAttribute("data-full")) return; var top = f.getBoundingClientRect().top + window.scrollY; f.style.height = Math.max(520, window.innerHeight - top - 16) + "px"; };
    fit(); window.addEventListener("resize", fit);
  }
  function sched() { if (busy) return; busy = true; requestAnimationFrame(function () { busy = false; try { run(); } catch (e) { /* never break the page */ } try { embed(); } catch (e) { /* never break the page */ } try { hrGap(); } catch (e) { /* never break the page */ } }); }
  function start() { new MutationObserver(sched).observe(document.body, { childList: true, subtree: true }); sched(); }
  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
})();

// FILTER POP-UPS: CLICK THE NAME / VALUE TICKS THE BOX (16-Nov-2026, V41797 request)
// A filter pop-up (role=dialog) sits inside the table's scroll box, which can take focus. Clicking a value's
// name (not the box itself) moved focus to that scroll box - outside the pop-up - and the pop-up closed before
// the tick landed. Making the pop-up itself focusable (tabindex -1) keeps focus inside it, so the label click
// ticks / unticks the box like clicking the box does, and the pop-up stays open.
(function () {
  document.addEventListener("mousedown", function (e) {
    try {
      var t = e.target, d = t && t.closest ? t.closest('[role="dialog"]') : null;
      if (d && !d.hasAttribute("tabindex")) { d.setAttribute("tabindex", "-1"); d.style.outline = "none"; }
    } catch (er) { /* never break the page */ }
  }, true);
})();

/* __pulseXlsx (23-Nov-2026): dashboard visual -> real .xlsx download (no library; stored zip). Used by patched Canvas download icon. */
(function(){
  var T=null;function crc(b){if(!T){T=new Uint32Array(256);for(var n=0;n<256;n++){var c=n;for(var k=0;k<8;k++)c=c&1?0xEDB88320^(c>>>1):c>>>1;T[n]=c>>>0}}var x=0xFFFFFFFF;for(var i=0;i<b.length;i++)x=T[(x^b[i])&255]^(x>>>8);return(x^0xFFFFFFFF)>>>0}
  function zip(files){var enc=new TextEncoder(),parts=[],cd=[],off=0;
    files.forEach(function(f){var nm=enc.encode(f[0]),d=enc.encode(f[1]),c=crc(d),h=new DataView(new ArrayBuffer(30));
      h.setUint32(0,0x04034b50,true);h.setUint16(4,20,true);h.setUint16(6,0x0800,true);h.setUint16(8,0,true);h.setUint32(14,c,true);h.setUint32(18,d.length,true);h.setUint32(22,d.length,true);h.setUint16(26,nm.length,true);
      parts.push(new Uint8Array(h.buffer),nm,d);
      var e=new DataView(new ArrayBuffer(46));e.setUint32(0,0x02014b50,true);e.setUint16(4,20,true);e.setUint16(6,20,true);e.setUint16(8,0x0800,true);e.setUint32(16,c,true);e.setUint32(20,d.length,true);e.setUint32(24,d.length,true);e.setUint16(28,nm.length,true);e.setUint32(42,off,true);
      cd.push(new Uint8Array(e.buffer),nm);off+=30+nm.length+d.length});
    var cs=cd.reduce(function(a,p){return a+p.length},0),z=new DataView(new ArrayBuffer(22));z.setUint32(0,0x06054b50,true);z.setUint16(8,files.length,true);z.setUint16(10,files.length,true);z.setUint32(12,cs,true);z.setUint32(16,off,true);
    return new Blob(parts.concat(cd,[new Uint8Array(z.buffer)]),{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'})}
  function esc(s){return String(s).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g,'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}
  function col(i){var s='';i++;while(i>0){var m=(i-1)%26;s=String.fromCharCode(65+m)+s;i=Math.floor((i-1)/26)}return s}
  function cell(r,c,v,st){var ref=col(c)+(r+1),sa=st?' s="'+st+'"':'';if(v==null||v==='')return'';
    if(typeof v==='number'&&isFinite(v))return'<c r="'+ref+'"'+sa+'><v>'+v+'</v></c>';
    return'<c r="'+ref+'"'+sa+' t="inlineStr"><is><t xml:space="preserve">'+esc(v)+'</t></is></c>'}
  window.__pulseXlsx=function(name,data){
    var cols=(data&&data.columns)||[],rows=(data&&data.rows)||[],x=[];
    x.push('<row r="1">'+cols.map(function(c,j){return cell(0,j,c.label!=null?c.label:c.key,1)}).join('')+'</row>');
    rows.forEach(function(r,i){x.push('<row r="'+(i+2)+'">'+r.map(function(v,j){return cell(i+1,j,v)}).join('')+'</row>')});
    var w=cols.map(function(c,j){var m=String(c.label||c.key||'').length;for(var i=0;i<Math.min(rows.length,200);i++){var v=rows[i][j];if(v!=null)m=Math.max(m,String(v).length)}return'<col min="'+(j+1)+'" max="'+(j+1)+'" width="'+Math.min(Math.max(m+2,8),60)+'" customWidth="1"/>'}).join('');
    var sheet='<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'+(w?'<cols>'+w+'</cols>':'')+'<sheetData>'+x.join('')+'</sheetData>'+(cols.length?'<autoFilter ref="A1:'+col(cols.length-1)+(rows.length+1)+'"/>':'')+'</worksheet>';
    var sn=esc(String(name||'Data').replace(/\.(csv|xlsx)$/i,'').replace(/_/g,' ').replace(/[\\\/?*\[\]:]/g,' ').slice(0,31)||'Data');
    var blob=zip([
      ['[Content_Types].xml','<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'],
      ['_rels/.rels','<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'],
      ['xl/workbook.xml','<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="'+sn+'" sheetId="1" r:id="rId1"/></sheets>'+(cols.length?'<definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">\''+sn.replace(/'/g,"''")+'\'!$A$1:$'+col(cols.length-1)+'$'+(rows.length+1)+'</definedName></definedNames>':'')+'</workbook>'],
      ['xl/_rels/workbook.xml.rels','<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'],
      ['xl/styles.xml','<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFDBEEF4"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'],
      ['xl/worksheets/sheet1.xml',sheet]]);
    var fn=String(name||'data').replace(/\.(csv|xlsx)$/i,'')+'.xlsx',u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download=fn;a.click();setTimeout(function(){URL.revokeObjectURL(u)},2000);return blob};
})();
/* Dashboard visual CSV (blob: link, *.csv) -> Excel; button labels "Download Excel". */
(function(){
  function parse(t){t=t.replace(/^\uFEFF/,'');var R=[],r=[],f='',q=false;for(var i=0;i<t.length;i++){var c=t[i];
    if(q){if(c==='"'){if(t[i+1]==='"'){f+='"';i++}else q=false}else f+=c}
    else if(c==='"')q=true;else if(c===','){r.push(f);f=''}else if(c==='\n'||c==='\r'){if(c==='\r'&&t[i+1]==='\n')i++;r.push(f);R.push(r);r=[];f=''}else f+=c}
    if(f!==''||r.length){r.push(f);R.push(r)}return R}
  function num(v){return /^-?(0|[1-9]\d{0,14})(\.\d+)?$/.test(v)?Number(v):(v===''?null:v)}
  var B=new Map(),oc=URL.createObjectURL;URL.createObjectURL=function(o){var u=oc.apply(URL,arguments);try{if(o instanceof Blob&&/csv/i.test(o.type||'')){B.set(u,o);setTimeout(function(){B.delete(u)},60000)}}catch(e){}return u};
  var orig=HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click=function(){var a=this;
    if(window.__pulseXlsx&&B.has(a.href)&&/\.csv$/i.test(a.download||'')){
      (B.has(a.href)?B.get(a.href).text():Promise.reject(0)).then(function(t){var R=parse(t),h=R.shift()||[];
        window.__pulseXlsx(a.download,{columns:h.map(function(l){return{label:l}}),rows:R.map(function(r){return r.map(num)})})})
      .catch(function(){orig.call(a)});return}
    return orig.call(a)};
  function relabel(root){(root.querySelectorAll?root:document).querySelectorAll('button[aria-label="Download CSV"]').forEach(function(b){b.setAttribute('aria-label','Download Excel');b.title="Download this visual's data (Excel)"});
    document.querySelectorAll('a[href*="/masters/"][href*="/export"]').forEach(function(a){if(a.__px)return;a.__px=1;a.title='Download the rows that match your search and filters (up to 2,00,000) as Excel, visible columns only';
      for(var n=a.lastChild;n;n=n.previousSibling)if(n.nodeType===3&&/Export CSV/.test(n.nodeValue)){n.nodeValue=n.nodeValue.replace('Export CSV','Download Excel');break}})}
  var pend=0;new MutationObserver(function(){if(pend)return;pend=1;setTimeout(function(){pend=0;relabel(document)},150)}).observe(document.documentElement,{childList:true,subtree:true});
})();

/* 24-Nov-2026: "Download Excel" on dashboard TREE tables (e.g. HUB INTRANSIT HU). The bundle shows no download icon for tree
   tables, so this adds one in the visual header. It re-runs the table's own BI query (same dataset, row level and on-screen
   filters, recorded from the page's last /api/v1/bi/query call) for ALL rows (5,000 per call, paged, max 60,000) and all columns. */
(function(){
  var LAST={},REP={},of=window.fetch;
  window.fetch=function(u,o){try{var s=String(u&&u.url||u);if(/\/api\/v1\/bi\/query(\?|$)/.test(s)&&o&&o.body&&typeof o.body==='string'){var b=JSON.parse(o.body);
    if(b.dims&&b.dims.length===1){var d=b.dims[0];if(b.measures&&b.measures.length)LAST[b.dataset+'|'+d]={dim:d,filters:(b.filters||[]).filter(function(f){return f.dim!==d}),headers:o.headers,t:Date.now()}}}}catch(e){}
    return of.apply(this,arguments)};
  function repId(){var m=location.pathname.match(/\/reports\/dynamic\/([0-9a-f-]{36})/);return m&&m[1]}
  function getRep(id){if(!REP[id])REP[id]=of('/api/v1/bi/reports/'+id,{credentials:'same-origin',headers:{Accept:'application/json'}}).then(function(r){return r.json()}).then(function(j){return j.data||j}).catch(function(){delete REP[id];return null});return REP[id]}
  function csrf(){var m=document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]*)/);return m?decodeURIComponent(m[1]):''}
  function q(body){return of('/api/v1/bi/query',{method:'POST',credentials:'same-origin',headers:{Accept:'application/json','Content-Type':'application/json','X-CSRF-Token':csrf()},body:JSON.stringify(body)})
    .then(function(r){return r.json().then(function(j){if(!r.ok)throw new Error(j.detail||('HTTP '+r.status));return j.data||j})})}
  function pull(ds,dim,ms,filters){var rows=[],go=function(cur){return q({dataset:ds,dims:[dim],measures:ms,filters:cur==null?filters:filters.concat([{dim:dim,op:'gte',values:[cur]}]),sort:{by:dim,dir:'asc'},limit:5000})
      .then(function(d){var r=d.rows||[];if(cur!=null)r=r.filter(function(x){return String(x[0])!==String(cur)});rows.push.apply(rows,r);
        var last=r.length?r[r.length-1][0]:null;if((d.rows||[]).length>=5000&&last!=null&&last!==''&&r.length&&rows.length<60000)return go(last);return rows})};return go(null)}
  function run(btn,rep,v){var ds=v.dataset||rep.dataset,tr=v.tree||{},dim=(tr.rows||v.dims||[])[0],rec=LAST[ds+'|'+dim]||{},filters=rec.filters||[];
    var cols=(tr.columns||[]).filter(function(c){return c.key&&c.key!==dim});if(!cols.length)cols=(v.measures||[]).map(function(k){return{key:k,label:k}});
    var keys=cols.map(function(c){return c.key}),chunks=[];for(var i=0;i<keys.length;i+=20)chunks.push(keys.slice(i,i+20));
    var old=btn.innerHTML;btn.disabled=true;btn.title='Preparing Excel…';btn.style.opacity=.5;
    var dimLabel=dim;
    Promise.all(chunks.map(function(ch){return pull(ds,dim,ch,filters)})).then(function(parts){
      var M=new Map(),order=[];parts.forEach(function(rows,pi){rows.forEach(function(r){var k=String(r[0]);var e=M.get(k);if(!e){e={k:r[0],v:{}};M.set(k,e);order.push(e)}chunks[pi].forEach(function(key,j){e.v[key]=r[j+1]})})});
      var sb=tr.sort&&tr.sort.by,dir=tr.sort&&tr.sort.dir==='asc'?1:-1;
      if(sb)order.sort(function(a,b){var x=sb===dim?a.k:a.v[sb],y=sb===dim?b.k:b.v[sb];if(x==null)return 1;if(y==null)return-1;return(x<y?-1:x>y?1:0)*dir});
      var lab=(tr.rowLabels&&tr.rowLabels[dim])||(dim==='hu'?'HU':String(dim).replace(/_/g,' ').toUpperCase());
      var name=(v.title||rep.name||'data').replace(/\s*[-(].*$/,'').replace(/[^\w-]+/g,'_')||'data';
      window.__pulseXlsx(name,{columns:[{label:lab}].concat(cols.map(function(c){return{label:c.label||c.key}})),rows:order.map(function(e){return[e.k].concat(keys.map(function(k){var x=e.v[k];return x===undefined?null:x}))})});
      if(order.length>=60000)alert('Downloaded the first 60,000 rows. Use the filters to narrow the data.');
    }).catch(function(e){alert('Excel download failed: '+(e&&e.message||e))}).then(function(){btn.disabled=false;btn.title="Download all rows of this table (with the filters on screen) as Excel";btn.style.opacity=''})}
  var ICON='<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12"/><path d="M7 10l5 5 5-5"/><path d="M5 21h14"/></svg>';
  function scan(){var id=repId();if(!id||!window.__pulseXlsx)return;getRep(id).then(function(rep){if(!rep||!rep.definition)return;
    (rep.definition.pages||[]).forEach(function(p){(p.visuals||[]).forEach(function(v){if(v.type!=='table'||!v.tree||v.pivot)return;
      document.querySelectorAll('section.card').forEach(function(sec){if(sec.getAttribute('aria-label')!==v.title)return;var h=sec.querySelector('header');if(!h||h.querySelector('.px-tree-xl'))return;
        var b=document.createElement('button');b.type='button';b.className='btn btn-sm btn-ghost btn-icon px-tree-xl';b.setAttribute('aria-label','Download Excel');b.title='Download all rows of this table (with the filters on screen) as Excel';b.innerHTML=ICON;
        b.addEventListener('click',function(ev){ev.preventDefault();ev.stopPropagation();run(b,rep,v)});h.appendChild(b)})})})})}
  var pend=0;new MutationObserver(function(){if(pend)return;pend=1;setTimeout(function(){pend=0;scan()},300)}).observe(document.documentElement,{childList:true,subtree:true});
})();

/* 25-Nov-2026: light-red whole-column highlight (header, every row, Total) for chosen dashboard table columns.
   HUB PRD Dashboard 3dbf57be, table "Hub x aging bucket (HU)": the 3+ days columns (HU and value). Add rules to R to reuse. */
(function(){
  var R=[{rep:'3dbf57be-b64a-412e-a462-1b14c1a96ad1',title:'Hub x aging bucket (HU)',col:/^3\+\s*days/i}];
  var st=document.createElement('style');st.textContent='th.px-red,td.px-red{background-color:#FDE2E2 !important}html[data-theme="dark"] th.px-red,html[data-theme="dark"] td.px-red{background-color:#4A2326 !important}';
  (document.head||document.documentElement).appendChild(st);
  function paint(){var p=location.pathname;R.forEach(function(r){if(p.indexOf(r.rep)<0)return;
    document.querySelectorAll('section.card').forEach(function(sec){if(sec.getAttribute('aria-label')!==r.title)return;var t=sec.querySelector('table');if(!t)return;
      var hr=t.querySelector('thead tr:last-child');if(!hr)return;var idx=[];[].forEach.call(hr.children,function(th,i){var on=r.col.test(th.textContent.trim());if(on)idx.push(i);if(th.classList.contains('px-red')!==on)th.classList.toggle('px-red',on)});
      t.querySelectorAll('tbody tr,tfoot tr').forEach(function(tr){[].forEach.call(tr.children,function(td,i){var on=idx.indexOf(i)>=0;if(td.classList.contains('px-red')!==on)td.classList.toggle('px-red',on)})})})})}
  var pend=0;new MutationObserver(function(){if(pend)return;pend=1;setTimeout(function(){pend=0;paint()},120)}).observe(document.documentElement,{childList:true,subtree:true,characterData:true});
})();

/* 01-Dec-2026: dashboard table column filter (▽) popup was hidden under the frozen first column(s) (pulse-freeze: frozen th z-index 4,
   other header cells z-index 1 -> the popup inside them is clipped). Raise the header cell that holds an open filter popup.
   15-Dec-2026 (user: "fix ui" - the Rows by > Add level list was covered by the PRESENTATION heading): only a filter button
   (aria-haspopup) counts; the block headings' fold buttons are aria-expanded="true" whenever the block is open, which lifted
   every open block heading to 60, above the Add level list (z-30). */
(function(){var s=document.createElement('style');s.id='px-colfilter-z';
  s.textContent='th:has(> [aria-haspopup][aria-expanded="true"]),th:has(.card){z-index:60 !important}';
  (document.head||document.documentElement).appendChild(s)})();

/* 03-Dec-2026 (user: "in this report pls give the download excel ... bulk export, all data to be download at once, 72k line items" -
   NEGATIVE-STOCK STATUS - ALL PARTICULAR): the server's master Excel export (/masters/{code}/export, xlsx) of 72k x 48 takes > 2 min
   and IIS answers 502. Master "Download Excel" now fetches the same rows as CSV (format=csv, ~10 s, same search / filters / visible
   columns / sort, up to 2,00,000 rows) and builds the .xlsx in the browser: streamed, deflate-compressed (CompressionStream),
   bold blue header, frozen row, autofilter, real Excel dates. Falls back to the server download on any error. Site-wide for masters. */
(function(){
  var W=typeof window!=='undefined'?window:globalThis;
  if(!W.CompressionStream||!W.TextEncoder)return;
  var enc=new TextEncoder(),T=null;
  function crc(x,b){if(!T){T=new Uint32Array(256);for(var n=0;n<256;n++){var c=n;for(var k=0;k<8;k++)c=c&1?0xEDB88320^(c>>>1):c>>>1;T[n]=c>>>0}}
    for(var i=0;i<b.length;i++)x=T[(x^b[i])&255]^(x>>>8);return x}
  function esc(s){return String(s).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g,'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')}
  function col(i){var s='';i++;while(i>0){var m=(i-1)%26;s=String.fromCharCode(65+m)+s;i=Math.floor((i-1)/26)}return s}
  function parse(t){t=t.replace(/^﻿/,'');var R=[],r=[],f='',q=false,s=0,n=t.length;
    for(var i=0;i<n;i++){var c=t.charCodeAt(i);
      if(q){if(c===34){if(t.charCodeAt(i+1)===34){f+='"';i++}else q=false}else f+=t[i]}
      else if(c===34)q=true;else if(c===44){r.push(f);f=''}else if(c===10||c===13){if(c===13&&t.charCodeAt(i+1)===10)i++;r.push(f);R.push(r);r=[];f=''}else f+=t[i]}
    if(f!==''||r.length){r.push(f);R.push(r)}return R}
  var NUM=/^-?(0|[1-9]\d{0,14})(\.\d+)?$/,DT=/^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?)?$/;
  function cell(ref,v){if(v==null||v==='')return'';
    if(NUM.test(v))return'<c r="'+ref+'"'+(/^-?\d{12,}$/.test(v)?' s="4"':'')+'><v>'+v.replace(/^(-?)(\d+\.\d*?)0+$/,'$1$2').replace(/\.$/,'')+'</v></c>';
    var m=DT.exec(v);if(m&&+m[1]>=1900){var d=Date.UTC(+m[1],+m[2]-1,+m[3],+(m[4]||0),+(m[5]||0),+(m[6]||0))/86400000+25569;
      return'<c r="'+ref+'" s="'+(m[4]?3:2)+'"><v>'+d+'</v></c>'}
    return'<c r="'+ref+'" t="inlineStr"><is><t xml:space="preserve">'+esc(v)+'</t></is></c>'}
  async function deflate(gen){ // gen: async iterator of strings -> {blob,crc,usize,csize}
    var cs=new W.CompressionStream('deflate-raw'),wr=cs.writable.getWriter(),out=new W.Response(cs.readable).blob(),c=0xFFFFFFFF,u=0;
    for await(var s of gen){var b=enc.encode(s);c=crc(c,b);u+=b.length;await wr.write(b)}
    await wr.close();var blob=await out;return{blob:blob,crc:(c^0xFFFFFFFF)>>>0,usize:u,csize:blob.size}}
  function hdr(sig,len){return new DataView(new ArrayBuffer(len))}
  async function zip(files){var parts=[],cd=[],off=0;
    for(var f of files){var nm=enc.encode(f[0]),z=await deflate(f[1]),h=new DataView(new ArrayBuffer(30));
      h.setUint32(0,0x04034b50,true);h.setUint16(4,20,true);h.setUint16(6,0x0800,true);h.setUint16(8,8,true);h.setUint32(14,z.crc,true);h.setUint32(18,z.csize,true);h.setUint32(22,z.usize,true);h.setUint16(26,nm.length,true);
      parts.push(new Uint8Array(h.buffer),nm,z.blob);
      var e=new DataView(new ArrayBuffer(46));e.setUint32(0,0x02014b50,true);e.setUint16(4,20,true);e.setUint16(6,20,true);e.setUint16(8,0x0800,true);e.setUint16(10,8,true);e.setUint32(16,z.crc,true);e.setUint32(20,z.csize,true);e.setUint32(24,z.usize,true);e.setUint16(28,nm.length,true);e.setUint32(42,off,true);
      cd.push(new Uint8Array(e.buffer),nm);off+=30+nm.length+z.csize}
    var cs=cd.reduce(function(a,p){return a+p.length},0),z=new DataView(new ArrayBuffer(22));z.setUint32(0,0x06054b50,true);z.setUint16(8,files.length,true);z.setUint16(10,files.length,true);z.setUint32(12,cs,true);z.setUint32(16,off,true);
    return new Blob(parts.concat(cd,[new Uint8Array(z.buffer)]),{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'})}
  async function* one(s){yield s}
  // name, csv text -> xlsx Blob (pre = {h,R} already parsed: header + rows)
  W.__pulseXlsxFromCsv=async function(name,text,progress,pre){
    var R,h;if(pre){h=pre.h;R=pre.R}else{R=parse(text);h=R.shift()||[];while(R.length&&R[R.length-1].length===1&&R[R.length-1][0]==='')R.pop()}
    var nc=h.length,last=col(Math.max(nc-1,0))+(R.length+1);
    var w=h.map(function(l,j){var m=String(l).length;for(var i=0;i<Math.min(R.length,300);i++){var v=R[i][j];if(v!=null)m=Math.max(m,DT.test(v)?12:String(v).length)}return'<col min="'+(j+1)+'" max="'+(j+1)+'" width="'+Math.min(Math.max(m+2,8),60)+'" customWidth="1"/>'}).join('');
    var C=h.map(function(_,j){return col(j)});
    async function* sheet(){
      yield '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'+(w?'<cols>'+w+'</cols>':'')+'<sheetData>'
        +'<row r="1">'+h.map(function(l,j){return'<c r="'+C[j]+'1" s="1" t="inlineStr"><is><t xml:space="preserve">'+esc(l)+'</t></is></c>'}).join('')+'</row>';
      var buf=[];for(var i=0;i<R.length;i++){var r=R[i],rn=i+2,x='<row r="'+rn+'">';for(var j=0;j<nc;j++)x+=cell(C[j]+rn,r[j]);buf.push(x+'</row>');
        if(buf.length>=2000){yield buf.join('');buf=[];if(progress)progress(i+1,R.length)}}
      if(buf.length)yield buf.join('');
      yield '</sheetData>'+(nc?'<autoFilter ref="A1:'+last+'"/>':'')+'</worksheet>'}
    var sn=esc(String(name||'Data').replace(/\.(csv|xlsx)$/i,'').replace(/[\\\/?*\[\]:]/g,' ').slice(0,31)||'Data');
    return zip([
      ['[Content_Types].xml',one('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>')],
      ['_rels/.rels',one('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')],
      ['xl/workbook.xml',one('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="'+sn+'" sheetId="1" r:id="rId1"/></sheets>'+(nc?'<definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">\''+sn.replace(/'/g,"''")+'\'!$A$1:$'+last.replace(/(\d+)$/,'$$$1')+'</definedName></definedNames>':'')+'</workbook>')],
      ['xl/_rels/workbook.xml.rels',one('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')],
      ['xl/styles.xml',one('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="2"><numFmt numFmtId="164" formatCode="dd\\-mmm\\-yyyy"/><numFmt numFmtId="165" formatCode="dd\\-mmm\\-yyyy hh:mm"/></numFmts><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFDBEEF4"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="5"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/><xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="1" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')],
      ['xl/worksheets/sheet1.xml',sheet()]])};
  /* 04-Dec-2026 (SCM dashboards "Bulk Excel"): several sheets in one workbook. sheets=[{name,h:[labels],R:[[..]]}] -> xlsx Blob */
  W.__pulseXlsxBook=async function(sheets,progress){
    var used={},S=sheets.map(function(s,i){var b=String(s.name||('Sheet'+(i+1))).replace(/[\\\/?*\[\]:]/g,' ').replace(/\s+/g,' ').trim().slice(0,28)||('Sheet'+(i+1)),n=b,k=2;
      while(used[n.toLowerCase()])n=b.slice(0,25)+' '+(k++);used[n.toLowerCase()]=1;return{name:n,h:s.h||[],R:s.R||[]}});
    var tot=S.reduce(function(a,s){return a+s.R.length},0)||1,done=0;
    function sv(v){return v==null?'':String(v)}
    function gen(s){var h=s.h,R=s.R,nc=h.length,C=h.map(function(_,j){return col(j)}),last=col(Math.max(nc-1,0))+(R.length+1);
      var w=h.map(function(l,j){var m=String(l).length;for(var i=0;i<Math.min(R.length,300);i++){var v=sv(R[i][j]);m=Math.max(m,DT.test(v)?12:v.length)}return'<col min="'+(j+1)+'" max="'+(j+1)+'" width="'+Math.min(Math.max(m+2,8),60)+'" customWidth="1"/>'}).join('');
      return (async function*(){
        yield '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'+(w?'<cols>'+w+'</cols>':'')+'<sheetData>'
          +'<row r="1">'+h.map(function(l,j){return'<c r="'+C[j]+'1" s="1" t="inlineStr"><is><t xml:space="preserve">'+esc(l)+'</t></is></c>'}).join('')+'</row>';
        var buf=[];for(var i=0;i<R.length;i++){var r=R[i],rn=i+2,x='<row r="'+rn+'">';for(var j=0;j<nc;j++)x+=cell(C[j]+rn,sv(r[j]));buf.push(x+'</row>');
          if(buf.length>=2000){yield buf.join('');buf=[];done+=2000;if(progress)progress(done,tot)}}
        if(buf.length)yield buf.join('');
        yield '</sheetData>'+(nc?'<autoFilter ref="A1:'+last+'"/>':'')+'</worksheet>'})()}
    var files=[],ov='',rel='',sh='',dn='';
    S.forEach(function(s,i){var n=i+1;ov+='<Override PartName="/xl/worksheets/sheet'+n+'.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>';
      rel+='<Relationship Id="rId'+n+'" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet'+n+'.xml"/>';
      sh+='<sheet name="'+esc(s.name)+'" sheetId="'+n+'" r:id="rId'+n+'"/>';
      if(s.h.length){var last=col(s.h.length-1)+(s.R.length+1);dn+='<definedName name="_xlnm._FilterDatabase" localSheetId="'+i+'" hidden="1">\''+esc(s.name).replace(/'/g,"''")+'\'!$A$1:$'+last.replace(/(\d+)$/,'$$$1')+'</definedName>'}});
    files.push(['[Content_Types].xml',one('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'+ov+'<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>')]);
    files.push(['_rels/.rels',one('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')]);
    files.push(['xl/workbook.xml',one('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'+sh+'</sheets>'+(dn?'<definedNames>'+dn+'</definedNames>':'')+'</workbook>')]);
    files.push(['xl/_rels/workbook.xml.rels',one('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+rel+'<Relationship Id="rId'+(S.length+1)+'" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')]);
    files.push(['xl/styles.xml',one('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="2"><numFmt numFmtId="164" formatCode="dd\\-mmm\\-yyyy"/><numFmt numFmtId="165" formatCode="dd\\-mmm\\-yyyy hh:mm"/></numFmts><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFDBEEF4"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="5"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/><xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="1" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')]);
    S.forEach(function(s,i){files.push(['xl/worksheets/sheet'+(i+1)+'.xml',gen(s)])});
    return zip(files)};
  if(typeof document==='undefined')return;
  /* 04-Dec-2026 (user: "the bulk download of the table into excel need all the data to be downloaded" / "if it has more line items we
     need to download multiple excel files with all the data"): the server CSV export stops at 2,00,000 rows (offset / page are ignored).
     When the CSV comes back full, the same request (search / filters / columns / sort) is counted (/rows meta.total) and split by date
     (else number) ranges into parts of <= 2,00,000 rows (extra filters; blank values are a part of their own), every part is fetched
     and the rows are saved as Excel files of up to 5,00,000 rows each: name_part1of2.xlsx ... Row counts are checked against the total. */
  var CAP=200000,PER_FILE=500000;
  async function get(u,asText){var er;for(var t=0;t<4;t++){try{var r=await fetch(u,{credentials:'same-origin',headers:asText?{}:{Accept:'application/json'}});
        if(r.ok)return asText?r:r.json();er=new Error('HTTP '+r.status);if(r.status<500)break}catch(x){er=x}
      await new Promise(function(z){setTimeout(z,1500*(t+1))})}throw er}
  function mk(code,kind,base,extra,over){var u=new URL('/api/v1/masters/'+encodeURIComponent(code)+'/'+kind,location.href),f=(base.filters||[]).concat(extra||[]);
    var p={q:base.q,sort:base.sort,dir:base.dir,columns:kind==='export'?base.columns:null,format:kind==='export'?'csv':null,filters:f.length?JSON.stringify(f):null};
    for(var k in over||{})p[k]=over[k];for(var k2 in p)if(p[k2]!=null&&p[k2]!=='')u.searchParams.set(k2,p[k2]);return u.toString()}
  async function count(ctx,extra){var j=await get(mk(ctx.code,'rows',ctx.base,extra));return +((j.meta||j).total)}
  async function edge(ctx,extra,c,dir){var j=await get(mk(ctx.code,'rows',ctx.base,extra.concat([{col:c,op:'notempty',value:null}]),{sort:c,dir:dir}));var d=j.data||[];return d.length?d[0][c]:null}
  function addD(s,n){var d=new Date(String(s).slice(0,10)+'T00:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10)}
  function dDiff(a,b){return Math.round((Date.parse(String(b).slice(0,10))-Date.parse(String(a).slice(0,10)))/864e5)}
  // split extra (n rows) into parts <= CAP, in the export's sort order
  async function part(ctx,extra,ci,n){
    if(n<=0)return;if(n<=CAP){ctx.parts.push({f:extra,n:n});ctx.say('Splitting... '+ctx.parts.reduce(function(a,p){return a+p.n},0).toLocaleString('en-IN')+' / '+ctx.total.toLocaleString('en-IN'));return}
    if(ci>=ctx.cols.length)throw new Error('cannot split below '+CAP+' rows');
    var c=ctx.cols[ci],nm=c.name,isD=c.type!=='number',desc=ctx.base.sort===nm&&ctx.base.dir==='desc';
    var nn=await count(ctx,extra.concat([{col:nm,op:'notempty',value:null}]));
    var blanks=[[{col:nm,op:'empty',value:null}],n-nn];
    if(!desc&&blanks[1]>0)await part(ctx,extra.concat(blanks[0]),ci+1,blanks[1]);
    if(nn>0){var lo=await edge(ctx,extra,nm,'asc'),hi=await edge(ctx,extra,nm,'desc');
      if(lo==null||hi==null||(isD?String(lo).slice(0,10)===String(hi).slice(0,10):+lo===+hi))await part(ctx,extra.concat([{col:nm,op:'notempty',value:null}]),ci+1,nn);
      else{var A,B;
        if(isD){var m=addD(lo,Math.floor(dDiff(lo,hi)/2));A=[{col:nm,op:'gte',value:String(lo).slice(0,10)},{col:nm,op:'lt',value:addD(m,1)}];B=[{col:nm,op:'gte',value:addD(m,1)},{col:nm,op:'lt',value:addD(hi,1)}]}
        else{var md=(+lo + +hi)/2;A=[{col:nm,op:'gte',value:+lo},{col:nm,op:'lte',value:md}];B=[{col:nm,op:'gt',value:md},{col:nm,op:'lte',value:+hi}]}
        var nA=await count(ctx,extra.concat(A)),nB=nn-nA,X=[[A,nA],[B,nB]];if(desc)X.reverse();
        for(var i=0;i<2;i++)await part(ctx,extra.concat(X[i][0]),ci,X[i][1])}}
    if(desc&&blanks[1]>0)await part(ctx,extra.concat(blanks[0]),ci+1,blanks[1])}
  function save(b,fn){var x=URL.createObjectURL(b),d=document.createElement('a');d.href=x;d.download=fn;document.body.appendChild(d);
    HTMLAnchorElement.prototype.click.call(d);d.remove();setTimeout(function(){URL.revokeObjectURL(x)},120000)}
  function rowsOf(t){var R=parse(t),h=R.shift()||[];while(R.length&&R[R.length-1].length===1&&R[R.length-1][0]==='')R.pop();return{h:h,R:R}}
  // the server sometimes ends a big CSV early with 200 OK: fetch again until the counted rows arrive (3 tries)
  async function csvPart(u,want){var x;for(var t=0;t<3;t++){var r=await get(u,true);x=rowsOf(await r.text());if(x.R.length>=want)return x}return x}
  async function bulk(href,fn,say){
    var u=new URL(href,location.href),m=/\/masters\/([^\/]+)\/export/.exec(u.pathname),code=decodeURIComponent(m[1]),sp=u.searchParams;
    var base={q:sp.get('q'),sort:sp.get('sort'),dir:sp.get('dir'),columns:sp.get('columns'),filters:sp.get('filters')?JSON.parse(sp.get('filters')):[]};
    var meta=await get('/api/v1/masters/'+encodeURIComponent(code));meta=meta.data||meta;
    var cs=(meta.columns||[]).filter(function(c){return c.filterable!==false});
    var cols=cs.filter(function(c){return/^date/.test(c.type)}).concat(cs.filter(function(c){return c.type==='number'&&c.key}),cs.filter(function(c){return c.type==='number'&&!c.key}));
    var ctx={code:code,base:base,cols:cols,parts:[],say:say};say('Counting rows...');ctx.total=await count(ctx,[]);
    await part(ctx,[],0,ctx.total);
    var files=[],cur=null;ctx.parts.forEach(function(p){if(!cur||cur.n+p.n>PER_FILE){cur={parts:[],n:0};files.push(cur)}cur.parts.push(p);cur.n+=p.n});
    var stem=fn.replace(/\.xlsx$/i,''),got=0,done=0;
    for(var i=0;i<files.length;i++){var F=files[i],h=null,R=[],nm=files.length>1?stem+'_part'+(i+1)+'of'+files.length+'.xlsx':fn;
      for(var j=0;j<F.parts.length;j++){say('File '+(i+1)+'/'+files.length+': fetching rows '+(done+1).toLocaleString('en-IN')+'-'+(done+F.parts[j].n).toLocaleString('en-IN')+' of '+ctx.total.toLocaleString('en-IN'));
        var x=await csvPart(mk(code,'export',base,F.parts[j].f),F.parts[j].n);h=h||x.h;
        for(var k=0;k<x.R.length;k++)R.push(x.R[k]);done+=F.parts[j].n;got+=x.R.length}
      say('File '+(i+1)+'/'+files.length+': building Excel...');
      var b=await W.__pulseXlsxFromCsv(nm,null,function(a,nn){say('File '+(i+1)+'/'+files.length+': building Excel '+Math.round(a*100/nn)+'%')},{h:h||[],R:R});
      R=null;save(b,nm);await new Promise(function(z){setTimeout(z,800)})}
    if(got!==ctx.total)alert('Excel download: '+got.toLocaleString('en-IN')+' rows saved, the report shows '+ctx.total.toLocaleString('en-IN')+' (data may have refreshed while downloading). Please download again if needed.');
    return files.length}
  // whole download for a master export URL; set(text) shows progress. Resolves when saved. Also used by dashboard table download icons.
  W.__pulseMasterBulk=function(href,set,fname){
    var u=new URL(href,location.href);u.searchParams.set('format','csv');
    var fn='export.xlsx',m0=/\/masters\/([^\/]+)\/export/.exec(u.pathname),sp=u.searchParams;
    var base={q:sp.get('q'),sort:sp.get('sort'),dir:sp.get('dir'),filters:sp.get('filters')?JSON.parse(sp.get('filters')):[]};
    set('Fetching rows...');
    return get(u.toString(),true).then(function(r){
      var cd=r.headers.get('content-disposition')||'',m=/filename="?([^";]+)"?/i.exec(cd);fn=fname||(m?m[1]:'export.csv').replace(/\.csv$/i,'.xlsx');
      return r.text()}).then(function(t){var x=rowsOf(t);t=null;
        if(x.R.length>=CAP){x=null;return bulk(href,fn,set).catch(function(er){try{console.warn('pulse bulk excel split failed',er)}catch(y){}
          alert('Could not download all rows ('+(er&&er.message||er)+'). Please add a filter (e.g. a date range) and download again.');})}
        // under the cap: make sure the response was not cut short (count the same request, fetch again if rows are missing)
        return count({code:decodeURIComponent(m0[1]),base:base},[]).then(function(n){if(x.R.length>=n)return x;set('Fetching rows again...');return csvPart(u.toString(),n)},function(){return x})
          .then(function(x){set('Building Excel...');
            return W.__pulseXlsxFromCsv(fn,null,function(i,nn){set('Building Excel '+Math.round(i*100/nn)+'%')},x).then(function(b){save(b,fn)})})})};
  // master page "Download Excel" (a[href*=/masters/][href*=/export]) -> CSV fetch + browser xlsx; > 2,00,000 rows -> split, several files
  document.addEventListener('click',function(e){
    var a=e.target&&e.target.closest?e.target.closest('a[href*="/masters/"][href*="/export"]'):null;
    if(!a||e.ctrlKey||e.metaKey||e.shiftKey||e.button!==0||a.__pxBusy)return;
    e.preventDefault();e.stopPropagation();
    var href=a.href;
    var lbl=null;for(var n=a.lastChild;n;n=n.previousSibling)if(n.nodeType===3&&n.nodeValue.trim()){lbl=n;break}
    var old=lbl?lbl.nodeValue:null,set=function(t){if(lbl)lbl.nodeValue=' '+t};
    a.__pxBusy=1;a.style.opacity='0.75';a.style.pointerEvents='none';
    var done=function(){a.__pxBusy=0;a.style.opacity='';a.style.pointerEvents='';if(lbl)lbl.nodeValue=old};
    W.__pulseMasterBulk(href,set).then(done,function(er){done();try{console.warn('pulse bulk excel failed, using server export',er)}catch(x){}location.href=href});
  },true);
})();

/* 04-Dec-2026 (user: "add the bulk download excel option in this dashboard and report"): dashboard header button
   "Bulk Excel" for dashboards that have a row-level master (report) on the same data. Exports ALL detail rows for the
   filters on screen (time hierarchy -> date filter, or the dashboard's latest-day snapshot; product/store picks) through
   the master export (CSV fetch + browser xlsx in the master bulk-Excel handler above; all rows, split into several files when large).
   Add dashboards to MAP: report id -> {master, cols: dataset dim key -> master column}. */
(function(){
  if(typeof document==='undefined')return;
  var MAP={
    'b013b434-4b4b-4b44-a5ff-82e625341c08':{master:'mkt-mrst-gift-sale-vs-stock-frommis',ds:'mkt_mrst_gift_sale_vs_stock_daily_frommis',
      cols:{dt:'DT',store_code:'STORE_CODE',gen_art_desc:'GEN_ART_DESC',maj_cat:'MAJ_CAT',article_number:'ARTICLE_NUMBER'},
      table:{title:'Store x article: Sale vs Stock detail',columns:'DT,STORE_CODE,RDC_CD,STATE,ST_OP_DT,ARTICLE_NUMBER,GEN_ART_DESC,MAJ_CAT,SALE_Q,SALE_V,GM_V,DISCOUNT_V,STOCK_Q,STOCK_V,STORE_STOCK_Q,STORE_STOCK_V,TRANSIT_STOCK_Q,TRANSIT_STOCK_V,STO_PEN_Q,DO_Q,DO_PEN_Q,STORE_TD_SALE_V,STORE_MTD_SALE_V,STORE_LYMTD_SALE_V,STORE_SALE_PSF,STORE_GROWTH_PCT,V04_Q'}},
    'a3c1d9d1-021b-4114-b91a-4321b49100d8':{master:'mkt-mrst-gift-stock-frommis',ds:'mkt_mrst_gift_stock_daily_frommis',
      cols:{dt:'DT',store_code:'STORE_CODE',gen_art_desc:'GEN_ART_DESC',maj_cat:'MAJ_CAT',article_number:'ARTICLE_NUMBER',kpi:'KPI',src:'SRC',stock_type:'STOCK_TYPE'},
      table:{title:'Store x article detail (day-wise)'}}
  };
  var LAST={},of=window.fetch;
  // remember, per dataset, the filters of the page's last summary query (no dims = KPI tiles) and the snapshot day it answered for
  window.fetch=function(u,o){var p=of.apply(this,arguments);
    try{var s=String(u&&u.url||u);if(/\/api\/v1\/bi\/query(\?|$)/.test(s)&&o&&typeof o.body==='string'){var b=JSON.parse(o.body),ds=b.dataset;
      var hit=false;for(var k in MAP)if(MAP[k].ds===ds)hit=true;
      if(hit&&(!b.dims||!b.dims.length)){var rec={filters:b.filters||[],t:Date.now()};LAST[ds]=rec;
        p.then(function(r){return r.clone().json()}).then(function(j){var d=j&&(j.data||j);if(d&&d.snapshot)rec.snapshot=d.snapshot}).catch(function(){})}}}catch(e){}
    return p};
  function rid(){var m=location.pathname.match(/\/reports\/dynamic\/([0-9a-f-]{36})/);return m&&m[1]}
  function toMaster(cfg){var rec=LAST[cfg.ds]||{filters:[]},out=[],hasDt=false,skip=[];
    (rec.filters||[]).forEach(function(f){var c=cfg.cols[f.dim],v=f.values!=null?f.values:(f.value!=null?[f.value]:[]);if(!c){skip.push(f.dim);return}
      if(f.dim==='dt')hasDt=true;
      if(f.op==='in'||f.op==='eq'){if(v.length===1)out.push({col:c,op:'eq',value:v[0]});else if(v.length)out.push({col:c,op:'in',value:v})}
      else if(f.op==='between'&&v.length===2){out.push({col:c,op:'gte',value:v[0]});out.push({col:c,op:'lte',value:v[1]})}
      else if(f.op==='gte'||f.op==='lte'){out.push({col:c,op:f.op,value:v[0]})}
      else skip.push(f.dim+' '+f.op)});
    if(!hasDt&&rec.snapshot)out.push({col:'DT',op:'eq',value:rec.snapshot});
    return {filters:out,skip:skip}}
  var ICON='<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12"/><path d="M7 10l5 5 5-5"/><path d="M5 21h14"/></svg>';
  function place(){var id=rid(),cfg=id&&MAP[id];var old=document.querySelector('a.px-dash-bulk');
    if(!cfg){if(old)old.remove();return}
    if(old&&old.dataset.rep===id)return;if(old)old.remove();
    var anchor=null;document.querySelectorAll('button,a').forEach(function(b){if(!anchor&&/^\s*Copy link\s*$/.test(b.textContent))anchor=b});
    if(!anchor)return;
    var a=document.createElement('a');a.className='btn btn-sm btn-primary px-dash-bulk';a.dataset.rep=id;a.style.whiteSpace='nowrap';
    a.href='/api/v1/masters/'+cfg.master+'/export?sort=DT&dir=desc';
    a.title='Download every detail row (store x article x day) for the date and filters on screen as Excel (all rows; above 5,00,000 rows it saves several Excel files)';
    a.innerHTML=ICON+' Bulk Excel';anchor.parentNode.insertBefore(a,anchor);}
  // runs before the master bulk-Excel handler (document capture): put the on-screen filters into the export link
  window.addEventListener('click',function(e){var a=e.target&&e.target.closest?e.target.closest('a.px-dash-bulk'):null;if(!a)return;
    var cfg=MAP[a.dataset.rep];if(!cfg)return;var m=toMaster(cfg);
    var u=new URL('/api/v1/masters/'+cfg.master+'/export',location.href);u.searchParams.set('sort','DT');u.searchParams.set('dir','desc');
    if(m.filters.length)u.searchParams.set('filters',JSON.stringify(m.filters));a.href=u.toString();
    if(m.skip.length)try{console.warn('Bulk Excel: filters not applied',m.skip)}catch(x){}},true);
  /* 04-Dec-2026 (user, screenshot of "Store x article: Sale vs Stock detail (day-wise)" + its download icon: "this table download ...
     need all the data", "more line items -> multiple excel files"): the table loads at most 5,000 rows, so its icon ("Download this
     visual's data (CSV)") gave 5,000. On MAP dashboards the icon of the detail table now downloads ALL detail rows for the filters on screen
     from the master (same as Bulk Excel) as Excel; above 5,00,000 rows several files (_part1ofN). Other visuals keep the normal CSV. */
  function toast(){var t=document.getElementById('px-bulk-toast');if(!t){t=document.createElement('div');t.id='px-bulk-toast';
      t.style.cssText='position:fixed;left:20px;bottom:20px;z-index:99999;background:#1f2d3d;color:#fff;padding:10px 14px;border-radius:8px;font-size:13px;box-shadow:0 4px 14px rgba(0,0,0,.25);max-width:480px';document.body.appendChild(t)}return t}
  window.addEventListener('click',function(e){var b=e.target&&e.target.closest?e.target.closest('button[aria-label="Download CSV"],button[aria-label="Download Excel"]'):null;if(!b)return;
    var id=rid(),cfg=id&&MAP[id];if(!cfg||!cfg.table||!window.__pulseMasterBulk)return;
    var card=b,ok=false;for(var k=0;k<8&&card;k++){card=card.parentElement;if(card&&card.textContent.indexOf(cfg.table.title)>=0){ok=true;break}}
    if(!ok||card.querySelectorAll('button[aria-label="Download CSV"],button[aria-label="Download Excel"]').length!==1)return;
    e.preventDefault();e.stopPropagation();if(b.__pxBusy)return;b.__pxBusy=1;b.style.opacity='0.5';
    var m=toMaster(cfg),u=new URL('/api/v1/masters/'+cfg.master+'/export',location.href);u.searchParams.set('sort','DT');u.searchParams.set('dir','desc');
    if(cfg.table.columns)u.searchParams.set('columns',cfg.table.columns);if(m.filters.length)u.searchParams.set('filters',JSON.stringify(m.filters));
    if(m.skip.length)try{console.warn('Table download: filters not applied',m.skip)}catch(x){}
    var t=toast(),say=function(s){t.textContent='Download all rows: '+s};
    var fn=cfg.table.title.replace(/[^\w-]+/g,'_').replace(/_+$/,'')+'_'+new Date().toISOString().slice(0,10)+'.xlsx';
    window.__pulseMasterBulk(u.toString(),say,fn).then(function(){say('done');setTimeout(function(){t.remove()},4000)},
      function(er){t.remove();alert('Download failed ('+(er&&er.message||er)+'). Please try again or add a filter.')})
      .then(function(){b.__pxBusy=0;b.style.opacity=''})},true);
  var pend=0;new MutationObserver(function(){if(pend)return;pend=1;setTimeout(function(){pend=0;place()},300)}).observe(document.documentElement,{childList:true,subtree:true});
})();

/* 04-Dec-2026 (user: "in all the SCM reports and dashboards data tables we need an option to bulk download the data"): a dashboard
   table loads at most its limit (<= 5,000 rows, server max per query, no paging), so its download icon gave only those rows.
   Now, site-wide, when the table's last query came back truncated, the icon re-runs that same query (same page filters /
   slicers / sort) split into pieces of < 5,000 rows by 'in' / 'not_in' filters on the table's own fields (never on a field
   that is not in the table, never adding a date filter the page did not have - so totals per row stay exactly as on screen),
   joins them and saves Excel (several files above 5,00,000 rows). Tables that are complete keep the normal download.
   Server limits: 5,000 rows a query, 900 BI queries an hour per person -> a download stops at 500 queries. */
(function(){
  if(typeof document==='undefined'||!window.fetch)return;
  var LIM=5000,PER_FILE=500000,MAXQ=500,Q={},REP={},DS={},of=window.fetch;
  function key(b){return b.dataset+'|'+(b.dims||[]).join(',')+'|'+(b.measures||[]).join(',')}
  window.fetch=function(u,o){var p=of.apply(this,arguments);
    try{var s=String(u&&u.url||u);if(/\/api\/v1\/bi\/query(\?|$)/.test(s)&&o&&typeof o.body==='string'){var b=JSON.parse(o.body);
      if(b&&b.dims&&b.dims.length){var rec={body:b};Q[key(b)]=rec;
        p.then(function(r){return r.clone().json()}).then(function(j){var d=j&&(j.data||j);if(d){rec.truncated=!!d.truncated;rec.n=(d.rows||[]).length}}).catch(function(){})}}}catch(e){}
    return p};
  function csrf(){var m=/(?:^|;\s*)pulse_csrf=([^;]+)/.exec(document.cookie);return m?decodeURIComponent(m[1]):''}
  async function getJ(u){var r=await of(u,{credentials:'same-origin',headers:{Accept:'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var j=await r.json();return j.data||j}
  function rid(){var m=location.pathname.match(/\/reports\/dynamic\/([0-9a-f-]{36})/);return m&&m[1]}
  async function run(ctx,body){if(++ctx.q>MAXQ)throw new Error('too many rows for one download ('+MAXQ+' queries); please add a filter and download again');
    var er;for(var t=0;t<4;t++){try{var r=await of('/api/v1/bi/query',{method:'POST',credentials:'same-origin',
          headers:{'Content-Type':'application/json',Accept:'application/json','X-CSRF-Token':csrf()},body:JSON.stringify(body)});
        if(r.ok){var j=await r.json();return j.data||j}
        if(r.status===429)throw new Error('the server query limit for this hour is used up; please try again later');
        er=new Error('HTTP '+r.status);if(r.status<500)throw er}catch(x){er=x;if(/limit|HTTP 4/.test(String(x&&x.message)))throw x}
      await new Promise(function(z){setTimeout(z,1500*(t+1))})}throw er}
  function q(ctx,extra,over){var b=JSON.parse(JSON.stringify(ctx.body));b.filters=(b.filters||[]).concat(extra);b.limit=LIM;for(var k in over||{})b[k]=over[k];return b}
  function add(ctx,res){if(!ctx.cols)ctx.cols=res.columns;var R=res.rows||[];for(var i=0;i<R.length;i++)ctx.rows.push(R[i]);ctx.say(ctx.rows.length.toLocaleString('en-IN')+' rows fetched...')}
  // fetch everything under extra (known truncated when res given) by splitting on the table's fields from index di
  async function split(ctx,extra,di){
    for(;di<ctx.split.length;di++){var d=ctx.split[di];
      var dv=await run(ctx,q(ctx,extra,{dims:[d],measures:[],sort:{by:d,dir:'asc'}}));
      var vals=[],nul=false;(dv.rows||[]).forEach(function(r){if(r[0]==null||r[0]==='')nul=true;else vals.push(String(r[0]))});
      if(vals.length<2&&!dv.truncated)continue;           // one value only: this field cannot split it
      if(nul&&di<ctx.split.length-1)continue;             // blanks cannot be filtered: prefer another field
      if(nul)ctx.warn.push(ctx.label[d]);
      var i=0,g=Math.min(500,Math.max(1,Math.floor(vals.length/4))),zero=0,tries=0;   // server: at most 500 values per filter
      while(i<vals.length){var grp=vals.slice(i,i+g),f=extra.concat([{dim:d,op:'in',values:grp}]),r=await run(ctx,q(ctx,f));tries++;
        if(r.truncated){if(grp.length>1){g=Math.max(1,Math.floor(grp.length/2));continue}await split(ctx,f,di+1);i+=1;continue}
        add(ctx,r);i+=grp.length;if(!(r.rows||[]).length)zero++;
        g=Math.max(1,Math.min(500,g*4,Math.floor(grp.length*(LIM*0.7)/Math.max((r.rows||[]).length,1))))}
      // values not in the list (more than 5,000 values, or listed in another format): the rest
      var ni=[];for(var c5=0;c5<vals.length;c5+=500)ni.push({dim:d,op:'not_in',values:vals.slice(c5,c5+500)});
      if((ctx.body.filters||[]).length+extra.length+ni.length>30){if(dv.truncated)throw new Error('too many different values to split this table; please add a filter and download again');if(nul)ctx.warn.push(ctx.label[d]);return}
      var rest=extra.concat(ni),rr=await run(ctx,q(ctx,rest));
      if(rr.truncated)await split(ctx,rest,di+1);else add(ctx,rr);
      return}
    throw new Error('the table could not be split below '+LIM+' rows; please add a filter and download again')}
  function save(b,fn){var x=URL.createObjectURL(b),a=document.createElement('a');a.href=x;a.download=fn;document.body.appendChild(a);
    HTMLAnchorElement.prototype.click.call(a);a.remove();setTimeout(function(){URL.revokeObjectURL(x)},120000)}
  function str(v){return v==null?'':typeof v==='number'?String(v):String(v)}
  async function full(rec,title,say){
    var b=rec.body,meta=DS[b.dataset]||(DS[b.dataset]=await getJ('/api/v1/bi/datasets/'+encodeURIComponent(b.dataset)));
    var dims={};(meta.dimensions||[]).forEach(function(x){dims[x.key]=x});
    function isT(k){var x=dims[k];return !!x&&(!!x.grain||k===meta.snapshot_dim)}
    var tf=(b.filters||[]).some(function(f){return isT(f.dim)});
    var sp=(b.dims||[]).filter(function(k){return dims[k]&&(!isT(k)||tf)});
    sp.sort(function(a,c){return (isT(c)?1:0)-(isT(a)?1:0)});   // date fields first (only when the page already filters dates)
    var label={};(meta.dimensions||[]).forEach(function(x){label[x.key]=x.label||x.key});
    var ctx={body:b,split:sp,label:label,rows:[],q:0,warn:[],say:say,cols:null};
    say('Fetching rows...');var r0=await run(ctx,q(ctx,[]));
    if(!r0.truncated)add(ctx,r0);else await split(ctx,[],0);
    var cols=ctx.cols||r0.columns||[],R=ctx.rows;
    var s=b.sort&&b.sort.by,si=cols.findIndex(function(c){return c.key===s});
    if(si>=0&&R.length<3000000){var dir=b.sort.dir==='desc'?-1:1;R.sort(function(x,y){var a=x[si],c=y[si];if(a==c)return 0;if(a==null)return 1;if(c==null)return -1;return (a<c?-1:1)*dir})}
    var h=cols.map(function(c){return c.label||c.key}),stem=String(title||'table').replace(/[^\w-]+/g,'_').replace(/^_+|_+$/g,'').slice(0,60)+'_'+new Date().toISOString().slice(0,10);
    var nf=Math.max(1,Math.ceil(R.length/PER_FILE));
    for(var f=0;f<nf;f++){var part=R.slice(f*PER_FILE,(f+1)*PER_FILE).map(function(r){return r.map(str)}),fn=stem+(nf>1?'_part'+(f+1)+'of'+nf:'')+'.xlsx';
      say('Building Excel'+(nf>1?' '+(f+1)+'/'+nf:'')+'...');
      var blob=await window.__pulseXlsxFromCsv(fn,null,function(i,n){say('Building Excel'+(nf>1?' '+(f+1)+'/'+nf:'')+' '+Math.round(i*100/n)+'%')},{h:h,R:part});
      save(blob,fn);await new Promise(function(z){setTimeout(z,800)})}
    return {rows:R.length,files:nf,warn:ctx.warn}}
  function toast(){var t=document.getElementById('px-full-toast');if(!t){t=document.createElement('div');t.id='px-full-toast';
      t.style.cssText='position:fixed;left:20px;bottom:20px;z-index:99999;background:#1f2d3d;color:#fff;padding:10px 14px;border-radius:8px;font-size:13px;box-shadow:0 4px 14px rgba(0,0,0,.25);max-width:520px';document.body.appendChild(t)}return t}
  window.addEventListener('click',function(e){
    if(e.defaultPrevented)return;   // handled already (MRST gift detail tables go through their row-level report)
    var Sel='button[aria-label="Download CSV"],button[aria-label="Download Excel"]',btn=e.target&&e.target.closest?e.target.closest(Sel):null;if(!btn)return;
    var id=rid(),rep=id&&REP[id];if(!rep||!window.__pulseXlsxFromCsv)return;
    // the visual's card = the largest ancestor that holds only this one download icon
    var card=null,c=btn.parentElement;for(var k=0;k<12&&c&&c!==document.body;k++){if(c.querySelectorAll(Sel).length>1)break;card=c;c=c.parentElement}
    if(!card)return;var txt=card.textContent||'',vis=null;
    rep.vis.forEach(function(v){if(v.title&&txt.indexOf(v.title)>=0&&(!vis||v.title.length>vis.title.length))vis=v});
    if(!vis)return;var rec=Q[key({dataset:vis.dataset||rep.dataset,dims:vis.dims||[],measures:vis.measures||[]})];
    if(!rec||!rec.truncated)return;  // complete on screen: normal download
    e.preventDefault();e.stopPropagation();if(btn.__pxBusy)return;btn.__pxBusy=1;btn.style.opacity='0.5';
    var t=toast(),say=function(s){t.textContent='Download all rows - '+vis.title+': '+s};
    full(rec,vis.title,say).then(function(r){say('done, '+r.rows.toLocaleString('en-IN')+' rows'+(r.files>1?' in '+r.files+' files':''));
        if(r.warn.length)alert('Rows with a blank '+r.warn.join(' / ')+' could not be split out and may be missing from the download.');
        setTimeout(function(){t.remove()},5000)},
      function(er){t.remove();alert('Download all rows failed: '+(er&&er.message||er))})
      .then(function(){btn.__pxBusy=0;btn.style.opacity=''})},true);
  // load the dashboard definition (visual titles -> dims / measures) when a dashboard opens
  var last=null;function watch(){var id=rid();if(!id||id===last)return;last=id;
    getJ('/api/v1/bi/reports/'+id).then(function(d){var vis=[];var def=d.definition||d;
      (def.pages||[{visuals:def.visuals||d.visuals||[]}]).forEach(function(p){(p.visuals||[]).forEach(function(v){if(v.dims&&v.dims.length)vis.push(v)})});
      REP[id]={dataset:d.dataset,vis:vis}}).catch(function(){last=null})}
  setInterval(watch,1000);
  window.__pulseDashFull=function(body,title,say){return full({body:body},title,say||function(){})};   // console / test use
})();

/* 04-Dec-2026 later: user asked for every report, not only SCM - scmCheck() no longer used, applies site-wide.
   04-Dec-2026 (user: "in all SCM reports, if I scroll the report the heading should freeze like Excel"): the tables already keep their
   heading while you scroll INSIDE them, but when the whole page scrolls the table (and its heading) moves off screen. On SCM pages
   (dashboards of category SCM / SCM reports / Warehouse / Warehouse reports / Logistics, masters of owner WAREHOUSE, /do-vs-scanning,
   /mis/scm-summary) a copy of the heading row(s) is shown fixed under the top bar while the table is on screen and its own heading is
   not. Column widths, sideways scroll and frozen (sticky-left) columns follow the real table. Clicking the copy scrolls the page back
   to the real heading (sort / filter there). Nothing in the app's own markup is changed. */
(function(){
  if(typeof document==='undefined')return;
  var CATS=/^(SCM|SCM reports|Warehouse|Warehouse reports|Logistics)$/i, cache={}, of=window.fetch;
  function getJ(u){return of(u,{credentials:'same-origin',headers:{Accept:'application/json'}}).then(function(r){return r.ok?r.json():null}).then(function(j){return j&&(j.data||j)}).catch(function(){return null})}
  function scmCheck(){var p=location.pathname;if(cache[p]!==undefined)return cache[p];
    var m;
    if(/^\/(do-vs-scanning|mis\/scm-summary)/.test(p))cache[p]=Promise.resolve(true);
    else if((m=p.match(/\/reports\/dynamic\/([0-9a-f-]{36})/)))cache[p]=getJ('/api/v1/bi/reports/'+m[1]).then(function(r){return !!r&&CATS.test(r.category||'')});
    else if((m=p.match(/\/masters\/view\/([^/?#]+)/)))cache[p]=getJ('/api/v1/masters/'+m[1]).then(function(r){return !!r&&/^WAREHOUSE$/i.test(r.owner_dept||'')});
    else cache[p]=Promise.resolve(false);
    return cache[p]}
  var st=document.createElement('style');
  st.textContent='.px-fixhead{position:fixed;z-index:45;overflow:hidden;pointer-events:auto;cursor:pointer;box-shadow:0 2px 4px rgba(0,0,0,.12);display:none}'+
    '.px-fixhead table{table-layout:fixed;border-collapse:separate;border-spacing:0;margin:0}.px-fixhead th{position:static !important;top:auto !important}'+
    '.px-fixhead th *{pointer-events:none}';
  (document.head||document.documentElement).appendChild(st);
  var on=false, boxes=[], raf=0;
  function topLimit(){var y=0;var x=Math.round(window.innerWidth/2);
    for(var t=4;t<120;t+=8){var e=document.elementFromPoint(x,t),fixed=false;if(e&&e.closest&&e.closest('table,.px-fixhead,.card'))break;while(e&&e!==document.body){var ps=getComputedStyle(e).position;if(ps==='fixed'||ps==='sticky'){fixed=true;break}e=e.parentElement}
      if(fixed&&e){var r=e.getBoundingClientRect();if(r.top<=t&&r.bottom>y&&r.height<160)y=r.bottom}else break}
    return Math.max(0,Math.round(y))}
  function scrollBox(t){var e=t.parentElement;while(e&&e!==document.body){var o=getComputedStyle(e).overflowX;if(o==='auto'||o==='scroll'||o==='hidden')return e;e=e.parentElement}return null}
  function build(t){var box=document.createElement('div');box.className='px-fixhead';var tb=document.createElement('table');tb.className=t.className;
    var th=t.tHead.cloneNode(true);tb.appendChild(th);box.appendChild(tb);document.body.appendChild(box);
    box.addEventListener('click',function(){var y=t.tHead.getBoundingClientRect().top-topLimit()-4;var e=t.parentElement,done=false;
      while(e&&e!==document.body){var o=getComputedStyle(e).overflowY;if((o==='auto'||o==='scroll')&&e.scrollHeight>e.clientHeight+5){var r=e.getBoundingClientRect();if(r.height>window.innerHeight*0.6){e.scrollBy({top:y,behavior:'smooth'});done=true;break}}e=e.parentElement}
      if(!done)window.scrollBy({top:y,behavior:'smooth'})});
    return {t:t,box:box,tb:tb,sig:''}}
  // 04-Dec-2026: where the heading CELLS are. A table that scrolls inside its own box keeps its th cells pinned (sticky) while the
  // thead box itself scrolls away; measuring the thead showed the copy on top of a heading that was still on screen.
  function vis(row){if(!row)return null;for(var i=0;i<row.cells.length;i++){var r=row.cells[i].getBoundingClientRect();if(r.height>0)return r}return null}
  function headRect(t){var rs=t.tHead.rows,r1=vis(rs[0])||t.tHead.getBoundingClientRect(),r2=vis(rs[rs.length-1])||r1;return {top:r1.top,height:Math.max(r2.bottom,r1.bottom)-r1.top}}
  function sig(t){var a=[];t.tHead.querySelectorAll('th').forEach(function(h){a.push(Math.round(h.getBoundingClientRect().width)+':'+h.textContent.length)});return a.join(',')}
  function update(){raf=0;if(!on){boxes.forEach(function(b){b.box.style.display='none'});return}
    var lim=topLimit(),tables=[].filter.call(document.querySelectorAll('table'),function(t){return t.tHead&&t.tHead.rows.length&&t.offsetParent&&!t.closest('.px-fixhead')&&t.tBodies.length&&t.tBodies[0].rows.length>3});
    boxes=boxes.filter(function(b){if(tables.indexOf(b.t)<0||!document.contains(b.t)){b.box.remove();return false}return true});
    tables.forEach(function(t){var b=null;for(var i=0;i<boxes.length;i++)if(boxes[i].t===t)b=boxes[i];
      var hr=headRect(t),tr=t.getBoundingClientRect(),sb=scrollBox(t),cr=sb?sb.getBoundingClientRect():tr;
      var show=hr.top<lim-1&&tr.bottom>lim+hr.height+20&&cr.bottom>lim+hr.height+20;
      if(!show){if(b)b.box.style.display='none';return}
      if(!b){b=build(t);boxes.push(b)}
      var s=sig(t);if(s!==b.sig){b.tb.replaceChild(t.tHead.cloneNode(true),b.tb.tHead);b.sig=s;var src=t.tHead.querySelectorAll('th'),dst=b.tb.tHead.querySelectorAll('th');
        for(var i=0;i<src.length&&i<dst.length;i++){var w=src[i].getBoundingClientRect().width;dst[i].style.width=w+'px';dst[i].style.minWidth=w+'px';dst[i].style.maxWidth=w+'px';dst[i].style.height=src[i].getBoundingClientRect().height+'px';
          var cs=getComputedStyle(src[i]);dst[i].style.background=cs.backgroundColor==='rgba(0, 0, 0, 0)'?'var(--surface, #fff)':cs.backgroundColor}
        b.tb.style.width=tr.width+'px'}
      var L=Math.max(cr.left,0),W=Math.min(cr.right,window.innerWidth)-L;
      b.box.style.display='block';b.box.style.top=lim+'px';b.box.style.left=L+'px';b.box.style.width=W+'px';b.box.style.height=hr.height+'px';
      b.tb.style.transform='translateX('+(tr.left-L)+'px)';
      // frozen (sticky-left) columns stay put when the real table is scrolled sideways
      var src2=t.tHead.querySelectorAll('th'),dst2=b.tb.tHead.querySelectorAll('th');
      for(var j=0;j<src2.length&&j<dst2.length;j++){if(getComputedStyle(src2[j]).position==='sticky'){var off=src2[j].getBoundingClientRect().left-(dst2[j].getBoundingClientRect().left-0);
        var cur=parseFloat(dst2[j].dataset.pxx||'0');var nx=cur+off;dst2[j].style.transform='translateX('+nx+'px)';dst2[j].dataset.pxx=nx;dst2[j].style.position='relative';dst2[j].style.zIndex='2'}}
    })}
  function kick(){if(!raf)raf=requestAnimationFrame(update)}
  var lastP='';
  function route(){if(location.pathname===lastP)return;lastP=location.pathname;on=false;boxes.forEach(function(b){b.box.remove()});boxes=[];
    var p=lastP;Promise.resolve(true).then(function(v){if(location.pathname===p){on=!!v;kick()}})}
  document.addEventListener('scroll',kick,true);window.addEventListener('resize',function(){boxes.forEach(function(b){b.sig=''});kick()});
  var pend=0;new MutationObserver(function(){route();if(pend)return;pend=1;setTimeout(function(){pend=0;kick()},250)}).observe(document.documentElement,{childList:true,subtree:true});
  route();
})();

/* 04-Dec-2026 (user: "make the calendar date wise same for SCM reports and dashboards"): SCM dashboards got V2Pulse's own month + date
   calendar ("Time hierarchy"); Masters pages have no such slicer. On every Masters page of owner WAREHOUSE this adds the same picker next
   to the search box. It filters the report's main date column (default sort column if it is a date, else the first date column)
   through the page's own URL filter (?f=[{col,op,value}]), so the chips, Export / Download Excel and Copy link all follow it.
   07-Dec-2026 (user: "if user want to select month and year data will be shown month year wise, if date wise so date wise, date range to
   date range, whole year then year wise"): the pop-up has 4 modes - Date (tick days), Month (whole month), Year (whole year), Range (from
   day .. to day). Month / Year / Range filter the date column with gte + lte; text dd-mm-yyyy columns get the list of days instead. */
(function(){
  if(typeof document==='undefined')return;
  var MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'],meta={},vals={},of=window.fetch;
  function getJ(u){return of(u,{credentials:'same-origin',headers:{Accept:'application/json'}}).then(function(r){return r.ok?r.json():null}).then(function(j){return j&&(j.data!==undefined?j.data:j)}).catch(function(){return null})}
  function code(){var m=location.pathname.match(/^\/masters\/view\/([^/?#]+)/);return m&&decodeURIComponent(m[1])}
  function fmt(d){return d.slice(8,10)+'-'+MON[+d.slice(5,7)-1]+'-'+d.slice(0,4)}
  function mlab(m){return MON[+m.slice(5,7)-1]+' '+m.slice(0,4)}
  function lastDay(m){var y=+m.slice(0,4),mo=+m.slice(5,7),d=new Date(Date.UTC(y,mo,0));return m+'-'+String(d.getUTCDate()).padStart(2,'0')}
  function info(c){if(!meta[c])meta[c]=getJ('/api/v1/masters/'+encodeURIComponent(c)).then(function(m){if(!m||!/^(WAREHOUSE|MARKETING|CRM)$/i.test(m.owner_dept||''))return null;   /* 08-Dec-2026: + Marketing / CRM report pages */
      var vis=(m.columns||[]).filter(function(x){return !x.hidden});var ds=vis.filter(function(x){return x.type==='date'});
      if(ds.length){var col=ds.filter(function(x){return x.name===m.default_sort})[0]||ds[0];return {col:col.name,label:col.label||col.name,dmy:false}}
      // 04-Dec-2026: many SCM masters keep the date as TEXT ("2026-11-23" or "03-12-2026"): use the first such column
      var ts=vis.filter(function(x){return x.type==='text'&&/DATE|_DT$/i.test(x.name)});ts.sort(function(a,b){return (b.name===m.default_sort)-(a.name===m.default_sort)});
      var i=0;function next(){if(i>=ts.length||i>=4)return null;var t=ts[i++];
        return getJ('/api/v1/masters/'+encodeURIComponent(c)+'/values?column='+encodeURIComponent(t.name)).then(function(a){var v=(a||[]).map(function(x){return String(x&&x.value!==undefined?x.value:x)}).filter(Boolean);
          if(v.length&&v.every(function(x){return /^\d{4}-\d\d-\d\d$/.test(x)}))return {col:t.name,label:t.label||t.name,dmy:false};
          if(v.length&&v.every(function(x){return /^\d\d-\d\d-\d{4}$/.test(x)}))return {col:t.name,label:t.label||t.name,dmy:true};
          return next()})}
      return next()});return meta[c]}
  var DMY=false;function toIso(v){return DMY&&/^\d\d-\d\d-\d{4}$/.test(v)?v.slice(6,10)+'-'+v.slice(3,5)+'-'+v.slice(0,2):v}
  function toRaw(d){return DMY?d.slice(8,10)+'-'+d.slice(5,7)+'-'+d.slice(0,4):d}
  function dates(c,col,q){if(DMY)q='';var k=c+'|'+col+'|'+(q||'');if(!vals[k])vals[k]=getJ('/api/v1/masters/'+encodeURIComponent(c)+'/values?column='+encodeURIComponent(col)+(q&&!DMY?'&q='+encodeURIComponent(q):''))
      .then(function(a){return (a||[]).map(function(x){return toIso(String(x&&x.value!==undefined?x.value:x).slice(0,10))}).filter(function(d){return /^\d{4}-\d\d-\d\d$/.test(d)})});return vals[k]}
  function curF(){try{var f=JSON.parse(new URLSearchParams(location.search).get('f')||'[]');return Array.isArray(f)?f:[]}catch(e){return[]}}
  // what is picked on the date column: {days:[iso..]} (Date mode / a dd-mm list) or {from,to} (gte + lte)
  function picked(col){var out={days:[],from:null,to:null};curF().forEach(function(f){if(f.col!==col)return;var v=String(f.value==null?'':f.value).slice(0,10);
      if(f.op==='eq')out.days.push(toIso(v));else if(f.op==='in'&&Array.isArray(f.value))f.value.forEach(function(x){out.days.push(toIso(String(x).slice(0,10)))});
      else if(f.op==='gte'||f.op==='gt')out.from=toIso(v);else if(f.op==='lte'||f.op==='lt')out.to=toIso(v)});
    if(!out.from&&!out.to&&out.days.length>1&&state.rng){var s=out.days.slice().sort();if(s[0]===state.rng[0]&&s[s.length-1]===state.rng[1]){out.from=state.rng[0];out.to=state.rng[1];out.days=[]}}
    return out}
  function apply(f2){var p=new URLSearchParams(location.search);if(f2.length)p.set('f',JSON.stringify(f2));else p.delete('f');p.delete('page');
    var u=location.pathname+(p.toString()?'?'+p.toString():'')+location.hash;history.replaceState(history.state,'',u);window.dispatchEvent(new PopStateEvent('popstate',{state:history.state}))}
  function setDays(col,days){var f=curF().filter(function(x){return x.col!==col});state.rng=null;
    if(days.length===1)f.push({col:col,op:'eq',value:toRaw(days[0])});else if(days.length>1)f.push({col:col,op:'in',value:days.slice().sort().map(toRaw)});apply(f)}
  function setRange(col,a,b){if(a>b){var t=a;a=b;b=t}var f=curF().filter(function(x){return x.col!==col});
    if(!DMY){state.rng=null;f.push({col:col,op:'gte',value:a});f.push({col:col,op:'lte',value:b});apply(f);return}
    // dd-mm-yyyy text cannot be compared as a range: list the days of the range that have data
    var list=state.all.filter(function(d){return d>=a&&d<=b});state.rng=[a,b];
    if(!list.length)list=[a];f.push(list.length===1?{col:col,op:'eq',value:toRaw(list[0])}:{col:col,op:'in',value:list.map(toRaw)});apply(f)}
  function kind(p){if(!p.from||!p.to)return null;var a=p.from,b=p.to;
    if(a.slice(5)==='01-01'&&b.slice(5)==='12-31'&&a.slice(0,4)===b.slice(0,4))return 'year';
    if(a.slice(8)==='01'&&a.slice(0,7)===b.slice(0,7)&&b===lastDay(a.slice(0,7)))return 'month';return 'range'}
  var st=document.createElement('style');st.textContent='.px-mcal{position:relative;display:inline-block}.px-mcal-pop{position:absolute;left:0;top:calc(100% + 4px);z-index:60;width:400px;max-width:calc(100vw - 32px);padding:8px;box-shadow:var(--shadow-lg,0 8px 24px rgba(0,0,0,.18))}'+
    '.px-mcal-mon{max-height:260px;overflow:auto;display:flex;flex-direction:column;gap:2px;padding-right:4px}.px-mcal-mon button{justify-content:flex-start;border-color:transparent}'+
    '.px-mcal-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:4px;align-content:start}.px-mcal-modes{display:flex;gap:4px;margin-bottom:6px}.px-mcal-modes button{flex:1}';
  (document.head||document.documentElement).appendChild(st);
  var wrap=null,state={code:null,col:null,label:'',all:[],month:null,open:false,mode:null,from:null,rng:null};
  function label(){var p=picked(state.col),k=kind(p);
    if(k==='year')return 'Year '+p.from.slice(0,4);if(k==='month')return mlab(p.from);if(k==='range')return fmt(p.from)+' to '+fmt(p.to);
    if(p.from&&!p.to)return 'from '+fmt(p.from);if(p.to&&!p.from)return 'to '+fmt(p.to);
    var d=p.days;return d.length===0?'All':d.length===1?fmt(d[0]):d.length+' days'}
  function sel(b,on,strong){if(on){b.style.background=strong?'var(--brand)':'var(--brand-soft)';b.style.borderColor='var(--brand)';if(strong)b.style.color='#fff'}}
  function render(){if(!wrap)return;var btn=wrap.querySelector('button.px-mcal-btn'),p=picked(state.col),any=p.days.length||p.from||p.to;
    btn.innerHTML='<span class="muted">Time hierarchy:</span> <span class="font-semibold">'+label()+'</span> <span aria-hidden="true">&#9662;</span>';
    btn.style.background=any?'var(--brand-soft)':'';btn.style.borderColor=any?'var(--brand)':'';btn.title=state.label+' (calendar)';
    var pop=wrap.querySelector('.px-mcal-pop');pop.style.display=state.open?'block':'none';if(!state.open)return;
    if(!state.mode){var k=kind(p);state.mode=k||'date'}
    var md=pop.querySelector('.px-mcal-modes');md.innerHTML='';[['date','Date'],['month','Month'],['year','Year'],['range','Range']].forEach(function(o){var b=document.createElement('button');b.type='button';b.className='btn btn-sm';b.textContent=o[1];
      sel(b,state.mode===o[0]);b.onclick=function(){state.mode=o[0];state.from=null;render()};md.appendChild(b)});
    var months=[],seen={};state.all.forEach(function(x){var m=x.slice(0,7);if(!seen[m]){seen[m]=1;months.push(m)}});
    // fill month gaps between newest and oldest so every month can be opened
    if(months.length){var a=months[months.length-1],b=months[0],y=+b.slice(0,4),m=+b.slice(5,7);while(true){var kk=y+'-'+(m<10?'0':'')+m;if(!seen[kk]){seen[kk]=1;months.push(kk)}if(kk<=a)break;m--;if(!m){m=12;y--}}months.sort().reverse()}
    var years=[];months.forEach(function(x){var yy=x.slice(0,4);if(years.indexOf(yy)<0)years.push(yy)});
    if(!state.month)state.month=(p.from||p.days[0]||months[0]||'').slice(0,7);
    var ml=pop.querySelector('.px-mcal-mon'),hd=pop.querySelector('.px-mcal-lh'),g=pop.querySelector('.px-mcal-grid'),right=pop.querySelector('.px-mcal-right');ml.innerHTML='';
    var latest=state.all[0];pop.querySelector('.px-mcal-latest').textContent=latest?'* latest '+fmt(latest):'';pop.querySelector('.px-mcal-clear').disabled=!any;
    var pk=kind(p),gr=pop.querySelector('.px-mcal-modes').nextElementSibling;gr.style.gridTemplateColumns=(state.mode==='year'||state.mode==='month')?'1fr':'130px 1fr';
    if(state.mode==='year'){hd.textContent='Year';right.style.display='none';
      years.forEach(function(yy){var b=document.createElement('button');b.type='button';b.className='btn btn-sm';b.textContent=yy;sel(b,pk==='year'&&p.from.slice(0,4)===yy,true);
        b.onclick=function(){setRange(state.col,yy+'-01-01',yy+'-12-31');state.open=false;setTimeout(render,0)};ml.appendChild(b)});return}
    if(state.mode==='month'){hd.textContent='Month';right.style.display='none';
      months.forEach(function(mm){var b=document.createElement('button');b.type='button';b.className='btn btn-sm';b.textContent=mlab(mm);sel(b,pk==='month'&&p.from.slice(0,7)===mm,true);
        b.onclick=function(){setRange(state.col,mm+'-01',lastDay(mm));state.open=false;setTimeout(render,0)};ml.appendChild(b)});return}
    hd.textContent='Month';right.style.display='';
    months.forEach(function(mm){var b=document.createElement('button');b.type='button';b.className='btn btn-sm';b.textContent=mlab(mm);sel(b,mm===state.month);b.onclick=function(){state.month=mm;render()};ml.appendChild(b)});
    pop.querySelector('.px-mcal-h').textContent=state.mode==='range'?(state.from?'To day (from '+fmt(state.from)+')':'From day'):state.label;
    g.innerHTML='<span class="muted text-xs">Loading...</span>';var mon=state.month;
    dates(state.code,state.col,mon).then(function(list){if(state.month!==mon||!state.open)return;var days=list.filter(function(x){return x.slice(0,7)===mon});
      state.all.forEach(function(x){if(x.slice(0,7)===mon&&days.indexOf(x)<0)days.push(x)});days.sort().reverse();g.innerHTML='';
      if(!days.length){g.innerHTML='<span class="muted text-xs">No dates.</span>';return}
      days.forEach(function(x){var b=document.createElement('button');b.type='button';b.className='btn btn-sm';b.style.padding='0 4px';
        var on=state.mode==='range'?(state.from?x===state.from:(pk&&x>=p.from&&x<=p.to)):(!p.from&&!p.to&&p.days.indexOf(x)>=0);
        sel(b,on,true);b.textContent=x.slice(8,10)+(x===latest?'*':'');b.title=fmt(x);
        b.onclick=function(){if(state.mode==='range'){if(!state.from){state.from=x;render();return}var a=state.from;state.from=null;setRange(state.col,a,x);state.open=false;setTimeout(render,0);return}
          var cur=picked(state.col);var dd=(cur.from||cur.to)?[]:cur.days,i=dd.indexOf(x);if(i>=0)dd.splice(i,1);else dd.push(x);setDays(state.col,dd);setTimeout(render,0)};g.appendChild(b)})})}
  function build(anchor){wrap=document.createElement('div');wrap.className='px-mcal';
    wrap.innerHTML='<button type="button" class="btn btn-sm px-mcal-btn" aria-haspopup="dialog"></button>'+
      '<div class="card px-mcal-pop" role="dialog" style="display:none"><div class="px-mcal-modes"></div><div style="display:grid;grid-template-columns:130px 1fr;gap:8px">'+
      '<div><div class="muted text-xs mb-1 px-mcal-lh">Month</div><div class="px-mcal-mon"></div></div>'+
      '<div><div class="px-mcal-right"><div class="muted text-xs mb-1 px-mcal-h"></div><div class="px-mcal-grid"></div></div>'+
      '<div class="flex justify-between items-center mt-2"><button type="button" class="btn btn-sm btn-ghost px-mcal-clear">Clear</button><span class="muted px-mcal-latest" style="font-size:11px"></span></div></div></div></div>';
    wrap.querySelector('.px-mcal-btn').onclick=function(e){e.stopPropagation();state.open=!state.open;if(state.open){state.month=null;state.mode=null;state.from=null}render()};
    wrap.querySelector('.px-mcal-clear').onclick=function(){setDays(state.col,[]);state.from=null;setTimeout(render,0)};
    wrap.addEventListener('mousedown',function(e){e.stopPropagation()});
    anchor.parentNode.insertBefore(wrap,anchor.nextSibling);render()}
  document.addEventListener('mousedown',function(e){if(state.open&&wrap&&!wrap.contains(e.target)){state.open=false;render()}});
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&state.open){state.open=false;render()}});
  function place(){var c=code();if(!c){if(wrap){wrap.remove();wrap=null}return}
    info(c).then(function(I){if(code()!==c)return;if(!I){if(wrap){wrap.remove();wrap=null}return}
      if(state.code!==c||state.col!==I.col){state={code:c,col:I.col,label:I.label,all:[],month:null,open:false,mode:null,from:null,rng:null};DMY=!!I.dmy;if(wrap){wrap.remove();wrap=null}
        dates(c,I.col).then(function(a){if(state.code===c){state.all=a.slice().sort().reverse();render()}})}
      if(wrap&&document.contains(wrap)){var t=wrap.querySelector('.px-mcal-btn span.font-semibold');if(t&&t.textContent!==label())render();return}
      var inp=document.querySelector('main input[type="search"],main input[placeholder*="Search" i]');var box=inp&&inp.closest('.toolbar')?inp.closest('.relative')||inp:null;
      if(box)build(box)})}
  var pend=0;new MutationObserver(function(){if(pend)return;pend=1;setTimeout(function(){pend=0;place()},250)}).observe(document.documentElement,{childList:true,subtree:true});
  window.addEventListener('popstate',function(){setTimeout(place,50)});
  place();
})();

/* 04-Dec-2026 (user: "all the reports and dashboards have to download all the data in bulk download excel ... in all reports and
   dashboards tables in SCM"): SCM dashboards (category SCM / SCM reports / Warehouse / Warehouse reports / Logistics) get a
   "Bulk Excel" button in the header (next to Copy link). It downloads EVERY table on the open page with ALL its rows (the table's own
   download path: complete tables as shown, truncated tables re-fetched in full, tree tables paged) for the filters on screen, into ONE
   workbook with one sheet per table. SCM master reports (owner WAREHOUSE): the export button reads "Bulk Excel (all rows)" (it
   already downloads every matching row, split into files above 5,00,000). Gift dashboards keep their own button.
   23-Dec-2026 (user: Excel download in all HR reports): also dashboards of category HR and masters of owner HR. */
(function(){
  if(typeof document==='undefined')return;
  var CATS=/^(SCM|SCM reports|Warehouse|Warehouse reports|Logistics|HR)$/i,REP={},MST={},of=window.fetch;
  function getJ(u){return of(u,{credentials:'same-origin',headers:{Accept:'application/json'}}).then(function(r){return r.ok?r.json():null}).then(function(j){return j&&(j.data!==undefined?j.data:j)}).catch(function(){return null})}
  function rid(){var m=location.pathname.match(/\/reports\/dynamic\/([0-9a-f-]{36})/);return m&&m[1]}
  function mcode(){var m=location.pathname.match(/^\/masters\/view\/([^/?#]+)/);return m&&decodeURIComponent(m[1])}
  function rep(id){if(!REP[id])REP[id]=getJ('/api/v1/bi/reports/'+id);return REP[id]}
  var SEL='button[aria-label="Download CSV"],button[aria-label="Download Excel"],button.px-tree-xl';
  var ICON='<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12"/><path d="M7 10l5 5 5-5"/><path d="M5 21h14"/></svg>';
  function sleep(ms){return new Promise(function(z){setTimeout(z,ms)})}
  function toast(){var t=document.getElementById('px-scmbulk-toast');if(!t){t=document.createElement('div');t.id='px-scmbulk-toast';
      t.style.cssText='position:fixed;right:20px;bottom:20px;z-index:99999;background:#1f2d3d;color:#fff;padding:10px 14px;border-radius:8px;font-size:13px;box-shadow:0 4px 14px rgba(0,0,0,.25);max-width:520px';document.body.appendChild(t)}return t}
  // the visual cards on screen that have a download icon, in page order
  function cards(){var out=[];document.querySelectorAll('main '+SEL).forEach(function(b){if(!b.offsetParent)return;
      var sec=b.closest('section.card'),c=sec;if(!c){c=b.parentElement;for(var k=0;k<12&&c&&c!==document.body;k++){if(c.parentElement&&c.parentElement.querySelectorAll(SEL).length>1)break;c=c.parentElement}}
      if(!c||out.some(function(x){return x.card===c}))return;
      var t=(sec&&sec.getAttribute('aria-label'))||((c.querySelector('header,h2,h3,h4')||{}).textContent||'').trim()||'Table';
      // KPI-style one-row boxes ("Last refreshed") are left out
      if(/^last refresh/i.test(t))return;
      out.push({card:c,btn:b,title:t})});return out}
  var CAP=null;
  function capture(on){var W=window;
    if(on){CAP={list:[],title:''};var ox=W.__pulseXlsx,oc=W.__pulseXlsxFromCsv,ok=HTMLAnchorElement.prototype.click;CAP.restore=function(){W.__pulseXlsx=ox;W.__pulseXlsxFromCsv=oc;HTMLAnchorElement.prototype.click=ok};
      W.__pulseXlsx=function(name,data){if(!CAP)return ox.apply(this,arguments);
        CAP.list.push({name:CAP.title,h:(data.columns||[]).map(function(c){return c&&typeof c==='object'?(c.label||c.key||''):c}),R:data.rows||[]})};
      W.__pulseXlsxFromCsv=function(name,text,progress,pre){if(!CAP||!pre)return oc.apply(this,arguments);
        CAP.list.push({name:CAP.title,h:pre.h,R:pre.R});return Promise.resolve(new Blob([]))};
      HTMLAnchorElement.prototype.click=function(){if(CAP&&this.download&&/^blob:/.test(this.href||'')&&/\.xlsx$/i.test(this.download))return;   // collected, not saved one by one
        return ok.apply(this,arguments)}}
    else if(CAP){CAP.restore();CAP=null}}
  async function one(v){var n0=CAP.list.length,t0=Date.now();CAP.title=v.title;v.btn.click();
    while(Date.now()-t0<20*60000){await sleep(400);var busy=v.btn.__pxBusy||v.btn.disabled;
      if(!busy&&CAP.list.length>n0){await sleep(600);if(!(v.btn.__pxBusy||v.btn.disabled))return CAP.list.length-n0}
      if(!busy&&CAP.list.length===n0&&Date.now()-t0>15000)return 0}
    return CAP.list.length-n0}
  var running=false;
  async function bulk(a){if(running)return;running=true;a.style.opacity='0.5';var t=toast(),say=function(s){t.textContent='Bulk Excel: '+s};
    var origAlert=window.alert,warns=[];
    try{var R=await rep(a.dataset.rep)||{},list=cards();if(!list.length)throw new Error('no tables on this page');
      capture(true);window.alert=function(m){warns.push(String(m))};
      var missed=[];
      for(var i=0;i<list.length;i++){say('table '+(i+1)+' of '+list.length+' - '+list[i].title+'...');var got=await one(list[i]);if(!got)missed.push(list[i].title)}
      var sheets=CAP.list.slice();capture(false);window.alert=origAlert;
      if(!sheets.length)throw new Error('nothing was downloaded');
      // several parts of one table (above 5,00,000 rows) -> "title (2)" etc.; sheet names made unique by the writer
      var rows=sheets.reduce(function(s,x){return s+x.R.length},0);
      var page=((document.querySelector('main [role=tab][aria-selected=true]')||{}).textContent||'').trim();
      var stem=String((R.name||'dashboard')+(page?' - '+page:'')).replace(/[^\w-]+/g,'_').replace(/^_+|_+$/g,'').slice(0,80)+'_'+new Date().toISOString().slice(0,10);
      // keep each workbook under ~10 lakh rows
      var books=[],cur=[],n=0;sheets.forEach(function(s){if(cur.length&&n+s.R.length>1000000){books.push(cur);cur=[];n=0}cur.push(s);n+=s.R.length});if(cur.length)books.push(cur);
      for(var b=0;b<books.length;b++){var fn=stem+(books.length>1?'_part'+(b+1)+'of'+books.length:'')+'.xlsx';
        var blob=await window.__pulseXlsxBook(books[b],function(d,tot){say('building Excel'+(books.length>1?' '+(b+1)+'/'+books.length:'')+' '+Math.min(99,Math.round(d*100/tot))+'%')});
        var x=URL.createObjectURL(blob),l=document.createElement('a');l.href=x;l.download=fn;document.body.appendChild(l);HTMLAnchorElement.prototype.click.call(l);l.remove();
        setTimeout(function(u){return function(){URL.revokeObjectURL(u)}}(x),120000);await sleep(800)}
      say('done - '+sheets.length+' sheet'+(sheets.length>1?'s':'')+', '+rows.toLocaleString('en-IN')+' rows'+(books.length>1?' in '+books.length+' files':''));
      if(missed.length||warns.length)origAlert('Bulk Excel finished.'+(missed.length?'\n\nNot included (no data or could not download): '+missed.join(', '):'')+(warns.length?'\n\n'+warns.join('\n'):''));
      setTimeout(function(){t.remove()},6000)}
    catch(e){capture(false);window.alert=origAlert;t.remove();origAlert('Bulk Excel failed: '+(e&&e.message||e)+(warns.length?'\n\n'+warns.join('\n'):''))}
    finally{running=false;a.style.opacity=''}}
  function placeDash(){var id=rid(),old=document.querySelector('a.px-scm-bulk');
    if(!id||document.querySelector('a.px-dash-bulk')){if(old)old.remove();return}
    if(old&&old.dataset.rep===id)return;
    rep(id).then(function(R){if(rid()!==id)return;var o=document.querySelector('a.px-scm-bulk');
      if(!R||!CATS.test(R.category||'')){if(o)o.remove();return}if(o&&o.dataset.rep===id)return;if(o)o.remove();
      var anchor=null;document.querySelectorAll('main button,main a').forEach(function(b){if(!anchor&&/^\s*Copy link\s*$/.test(b.textContent))anchor=b});if(!anchor)return;
      var a=document.createElement('a');a.href='#';a.className='btn btn-sm btn-primary px-scm-bulk';a.dataset.rep=id;a.style.whiteSpace='nowrap';
      a.title='Download every table on this page with ALL rows (filters on screen) as one Excel workbook, one sheet per table';
      a.innerHTML=ICON+' Bulk Excel';a.addEventListener('click',function(e){e.preventDefault();e.stopPropagation();bulk(a)});anchor.parentNode.insertBefore(a,anchor)})}
  function placeMaster(){var c=mcode();if(!c)return;if(!MST[c])MST[c]=getJ('/api/v1/masters/'+encodeURIComponent(c)).then(function(m){return !!m&&/^(WAREHOUSE|HR)$/i.test(m.owner_dept||'')});
    MST[c].then(function(scm){if(!scm||mcode()!==c)return;
      document.querySelectorAll('a[href*="/masters/"][href*="/export"]').forEach(function(a){if(a.closest('.px-dash-bulk'))return;
        var nm=/^scm-lorry-running-km/.test(c)?'Export Excel':'Bulk Excel (all rows)',re=/Download Excel|Export CSV|Bulk Excel \(all rows\)|Export Excel/;   // 30-Dec-2026 (V64150): "Export Excel" on LORRY RUNNING KM
        for(var n=a.lastChild;n;n=n.previousSibling)if(n.nodeType===3&&re.test(n.nodeValue)){if(n.nodeValue.indexOf(nm)<0)n.nodeValue=n.nodeValue.replace(re,nm);break}
        a.title='Download ALL rows that match your search and filters as Excel (several files above 5,00,000 rows)'})})}
  var pend=0;new MutationObserver(function(){if(pend)return;pend=1;setTimeout(function(){pend=0;placeDash();placeMaster()},300)}).observe(document.documentElement,{childList:true,subtree:true});
})();

/* 07-Dec-2026 v2 (user: "if whole year then year wise ... month wise rows also" / "check in all scm dashboards"): when a dashboard's Time pick is
   a WHOLE YEAR (between YYYY-01-01..YYYY-12-31 on dim D) the day-wise SUMMARY tables of the SCM dashboards (list SIG = dataset|dims, built by
   scmcal/ygclass.js) ask for <k>__m (grain month) instead of the day dim k (k = D, or a same-day copy of it listed in MIR); the answer's column
   is renamed back to k (grain month) so the table keeps its column. Detail lists (HU / crate / DO / PO / vehicle rows) keep the real date.
   Month / range / date picks unchanged. Month dims added by scmcal/add_grain.js + add_mirror.js. */
(function(){
  if(typeof document==='undefined'||!window.fetch)return;
  var of=window.fetch,META={},SIG=["wm_hub_grc|hub_code,hub,scan_date","wm_do_pend|do_date,ageing","wm_grc_vs_putaway|grc_date,rdc","wm_rdc_prd|hu_date,rdc","wm_hub_prd|grc_date,hub_name","wm_hub_dispatch|exit_date","wm_hub_dispatch|exit_date,hub,store","scm_alc_do_summary|alloc_date","scm_alc_do_summary|alloc_date,rdc,rdc_nm","scm_alc_do_summary|alloc_date,store,store_nm,rdc,rdc_nm,st_type,hub,hub_nm","wm_store_prd_0005|event_date,day_flag","wm_store_prd_0005|event_date","wm_ge_grc_pending|ge_date,rdc_code","wm_ge_grc_pending|ge_date,rdc_code,grc_status","wm_ge_grc_pending|pending_bucket,ge_date,rdc_code","scm_logi_holding|hold_date","wm_grt_putway|scan_date,plnt","scm_store_geofence_in_out|in_date","scm_hourly_scanning|date","scm_hourly_scanning|date,dc","scm_logi_running_km|run_date","wm_rdc_grc|grc_date,rdc_code","wm_rdc_grc|grc_date,rdc_code,grc_type","wm_rdc_grc|grc_date,rdc_code,segment,division","scm_fleet_hired_vehicle|dispatch_date","wm_rdc_gate_exit|rdc_code,exit_date","scm_lorry_running_km|run_date","wm_asn_intransit_ge_pend|handover_date,transporter,vendor_city,rdc_code","wm_asn_intransit_ge_pend|handover_date,transporter,vendor_city,aging","wm_asn_intransit_ge_pend|handover_date,rdc_code,transporter,vendor_city","wm_hu_swap|swap_date,rdc","msa_do_pick|date","msa_do_pick|date,floor","msa_do_pick|division,date","wm_do_pend|do_date","scm_fleet_vehicle_hold|report_date","wm_asn_handover_pend|asn_date,rdc_code,aging,vendor_name,vendor_city","wm_asn_handover_pend|asn_date,rdc_code","wm_asn_handover_pend|asn_date,aging","wm_store_hu_hub_listing|hu_date,day_tag","wm_store_hu_hub_listing|hu_date,store_code,store_name,hub_code,hub_name","wm_rdc_veh_loading|load_date,source","wm_rdc_veh_loading|load_date,source,source_name"],MIR={"wm_hub_grc":["scan_date"],"wm_hub_intransit":["pgi_date"],"wm_hub_dispatch":["exit_date"],"wm_store_prd_0005":["event_date"],"wm_ge_grc_pending":["ge_date"],"wm_rdc_grc":["grc_date"],"wm_rdc_gate_exit":["exit_date"],"wm_asn_intransit_ge_pend":["handover_date"],"wm_asn_handover_pend":["asn_date"],"wm_store_hu_hub_listing":["hu_date"]},SS={};SIG.forEach(function(s){SS[s]=1});
  function meta(code){if(!META[code])META[code]=of('/api/v1/bi/datasets/'+encodeURIComponent(code),{credentials:'same-origin',headers:{Accept:'application/json'}})
      .then(function(r){return r.ok?r.json():null}).then(function(j){var d=j&&(j.data||j),s={};((d&&d.dimensions)||[]).forEach(function(x){s[x.key]=x});return s}).catch(function(){return {}});return META[code]}
  function yearDim(b){var fs=b.filters||[];for(var i=0;i<fs.length;i++){var f=fs[i],v=f.values||[];
      if(f.op==='between'&&v.length===2){var a=String(v[0]).slice(0,10),c=String(v[1]).slice(0,10);if(a.slice(5)==='01-01'&&c.slice(5)==='12-31'&&a.slice(0,4)===c.slice(0,4))return f.dim}}return null}
  window.fetch=function(u,o){
    try{var s=String(u&&u.url||u);
      if(/\/api\/v1\/bi\/query(\?|$)/.test(s)&&o&&typeof o.body==='string'&&(!o.method||/post/i.test(o.method))){
        var b=JSON.parse(o.body),D=b&&b.dims&&yearDim(b);
        if(D&&SS[b.dataset+'|'+b.dims.join(',')]){var C=[D].concat(MIR[b.dataset]||[]).filter(function(k){return b.dims.indexOf(k)>=0});
          if(C.length){var self=this,args=arguments;
          return meta(b.dataset).then(function(m){var sw={},n=0;C.forEach(function(k){if(m[k+'__m']){sw[k]=k+'__m';n++}});if(!n)return of.apply(self,args);
            var back={};for(var k in sw)back[sw[k]]=k;
            var nb=JSON.parse(o.body);nb.dims=nb.dims.map(function(k){return sw[k]||k});if(nb.sort&&sw[nb.sort.by])nb.sort.by=sw[nb.sort.by];
            var no={};for(var x in o)no[x]=o[x];no.body=JSON.stringify(nb);
            return of.call(self,u,no).then(function(r){if(!r.ok)return r;return r.clone().json().then(function(j){var d=j&&(j.data||j);
                ((d&&d.columns)||[]).forEach(function(c){if(back[c.key]){c.key=back[c.key];c.grain='month';c.label='MONTH'}});
                var h=new Headers(r.headers);h.delete('content-length');return new Response(JSON.stringify(j),{status:r.status,statusText:r.statusText,headers:h})}).catch(function(){return r})})})}}}}catch(e){}
    return of.apply(this,arguments)};
})();
