/* pulse-bdrouting.js - BD ROUTING SUMMARY REPORT - DETAILED (24-Dec-2026: "exactly like this pattern", the GRC PEND PO WISE
   grid). On that report every sheet tab shows the MIS Excel grid /mis/bd-routing?rpt=<sheet> in its table card, with "Hide summary" and
   "Download Excel" on the card, as pulse-grcclr.js does for GRC PEND CLR. The DASHBOARD tab is untouched. A viewer who may not read
   the grid (no MIS access) keeps the report's own table. Undo: remove the script tag in index.html. */
(function () {
  "use strict";
  var ID = "7c0f2f0e-3b0d-4d53-9a5e-2f6f1f6c4b59", SUM = "pulse.bdrouting.sum";
  // the 14 BD gap reports (same folder, GAP): report id -> report code; the sheet is the end of the card title ("... - PENDING")
  var GAPS = {
    "ae82434f-1e9d-56d6-8408-834f5e10e661": "b01",
    "e0a67475-b5e7-56bc-bb9e-39f2cffb1336": "b02",
    "0fd38d52-38d1-5a4d-af44-b4b199f0d6d5": "b03",
    "c5cd9d3c-ba18-51b3-ada0-0468c9e67303": "b04",
    "3458e83a-d52b-5719-bb6a-01bc84b2fb0f": "b05",
    "2761cf62-4ca5-5022-8d6d-02d05a6350fc": "b06",
    "cfe3aa28-a3c2-54d3-ba5c-67f68975eae2": "b07",
    "2c4012b1-81c3-56b5-b524-21f40abe3f9c": "b08",
    "dba20b35-ad2c-58ad-98a2-30545f81ef7f": "b09",
    "3eb2a6f9-dba7-5ef6-8bc8-902b06439dfb": "b10",
    "19c45261-b0da-5548-a239-4f7b99a61d26": "b11",
    "9ec58cf4-b3f2-563d-86c4-7b00ce66b802": "b12",
    "d6280c1e-e334-5ad2-9231-1bb744b36f3b": "b13",
    "d38917a0-4000-5175-b1fa-bc02b0b35249": "b14"
  };
  // 28-Dec-2026: the 6 BD masters (BD > SUB DEPT > MASTER, deploy/add_bd_master_reports.sql): report id -> [code, tab label -> sheet]
  var MASTERS = {
    "55dd495b-90fc-5f5f-9ac7-092d2dec8885": ["b16", { "UPC STR": "pending", "OPENED STR": "done" }],
    "c39891ae-72ad-5317-83df-1085a828501a": ["b17", { "VENDOR CODE PENDING": "pending", "VENDOR CODE MASTER": "done" }],
    "25a23472-3fb5-52e0-b04e-ba17a5ad73fd": ["b18", { "REFUND PENDING": "pending", "AMOUNT RECEIVED": "done" }],
    "cb501648-fc60-5785-b64f-9e33f0868435": ["b19", { "UPC STR": "pending", "OPENED STR": "done" }],
    "8c940269-00d5-5534-a7d6-0f8abbccf301": ["b20", { "PENDING": "pending", "DONE": "done" }],
    "c7ea830b-3fdf-554c-927b-031ab8edb038": ["b21", { "PENDING": "pending", "SITE CODE MASTER": "done" }],
    // 29-Dec-2026: 5 more BD masters (same deploy/add_bd_master_reports.sql)
    "2cf7ceea-f3e7-577a-9ad1-a6683ced5c9f": ["b22", { "MOU DONE": "pending", "OPENED STORE": "done" }],                         // AGREEMENT MASTER
    "997be60b-4095-517c-b307-7e5c677cc8b6": ["b23", { "PENDING": "pending", "DONE": "done" }],                                  // LDD MASTER
    "e449d85f-ce0f-50e4-acfd-4798040a37a7": ["b24", { "PENDING": "pending", "DONE": "done" }],                                  // NEW SITES VISIT MASTER
    "eccaa305-b16b-5d0f-92e0-ca36c291a6ce": ["b25", { "NEGOTIATION PENDING": "pending", "NEGOTIATION DONE": "done" }],         // NEGOTIATION MASTER
    "1f145160-de65-536e-a7be-ecf59834503c": ["b26", { "ADVANCE RENT": "pending", "DONE": "done" }],                            // ADVANCE RENT MASTER
    // 28-Dec-2026: Admin > AC > REPORT FORMATS > 1.1 AC GAP REPORT > 1.01-AC NOT WORKING GAP REPORT (deploy/add_adm_ac_nw_gap_report.sql)
    "bda906ff-0f2b-5fd6-8561-11a99f8d3d52": ["acnw", { "PENDING & WIP": "pending", "DONE": "done" }],
    // 28-Dec-2026: Admin > EQUIPMENT > MASTER, the EQUIPMENT ISSUE gap reports (deploy/add_adm_equip_gap_reports.sql)
    "1098c407-5980-5c5b-89a1-336200d18df2": ["eq01", { "WIP & PENDING": "pending", "DONE": "done" }],   // AC
    "b9563474-1caa-5d97-9373-0da2e59f1d04": ["eq02", { "WIP & PENDING": "pending", "DONE": "done" }],   // AIR- CURTAIN
    "7526d377-c7ae-5f72-b2a6-df88b93c2051": ["eq03", { "WIP & PENDING": "pending", "DONE": "done" }],   // BARCODE PRINTER
    "39c05f90-9ff3-56f6-b636-d706098feb0e": ["eq04", { "WIP & PENDING": "pending", "DONE": "done" }],   // CCTV
    "48c3223b-9c6f-5129-9659-4c65cd501113": ["eq05", { "WIP & PENDING": "pending", "DONE": "done" }],   // COMPUTER
    "380e8db1-1775-5c94-af1e-627850159ff0": ["eq06", { "WIP & PENDING": "pending", "DONE": "done" }],   // DESKTOP SCANNER
    "8c170d9d-2552-5cea-be78-86c5f1f17b5c": ["eq07", { "WIP & PENDING": "pending", "DONE": "done" }],   // DOOR MAT
    "b00c651a-199e-5128-85b2-0e2ff7693d5d": ["eq08", { "WIP & PENDING": "pending", "DONE": "done" }],   // ELECTRIC PANEL
    "b35be24d-2bf3-5557-b5c7-c0829a3c17be": ["eq09", { "WIP & PENDING": "pending", "DONE": "done" }],   // FALL CEILLING
    "d060608b-3620-5554-a4ca-0aec06a5f9b1": ["eq10", { "WIP & PENDING": "pending", "DONE": "done" }],   // FIRE EXTINGUISER
    "871c50b8-9ff0-55c1-a1e7-db24601c74f3": ["eq11", { "WIP & PENDING": "pending", "DONE": "done" }],   // GENSET
    "1db949b9-d8b7-57b6-b606-1c70b257372c": ["eq12", { "WIP & PENDING": "pending", "DONE": "done" }],   // HALOGEN LIGHT
    "d0b9e148-b75a-5376-9dd9-e00974c2bfed": ["eq13", { "WIP & PENDING": "pending", "DONE": "done" }],   // HP PRINTER
    "50c7f66a-1cce-51eb-8e84-dbdcdf9f1635": ["eq14", { "WIP & PENDING": "pending", "DONE": "done" }],   // INSIDE LIGHT
    "2aceb549-e533-574d-8572-f2a49f72ada6": ["eq15", { "WIP & PENDING": "pending", "DONE": "done" }],   // INVERTER
    "0b250a27-b89c-564e-ae5b-320efd486152": ["eq16", { "WIP & PENDING": "pending", "DONE": "done" }],   // MUSIC SYSTEM
    "9de87d88-218b-59e8-abe8-ff7873b7dc16": ["eq17", { "WIP & PENDING": "pending", "DONE": "done" }],   // NON-TRADING REQ
    "8cea5863-d175-5878-8159-050e1939e99b": ["eq18", { "WIP & PENDING": "pending", "DONE": "done" }],   // RO
    "e5411439-3d7e-5099-bc11-c2d4f9a87c43": ["eq19", { "WIP & PENDING": "pending", "DONE": "done" }],   // SENSOMATIC
    "29b80924-f03c-51a3-8e41-d8ea4bb70f30": ["eq20", { "WIP & PENDING": "pending", "DONE": "done" }],   // SERVO
    "293c3523-2a47-5601-84b5-6a9020cde9cc": ["eq21", { "WIP & PENDING": "pending", "DONE": "done" }],   // WALL FAN
    "e381d540-b0b6-5771-ac38-144f040c7509": ["eq22", { "WIP & PENDING": "pending", "DONE": "done" }],   // WATER COOLER
    // 30-Dec-2026: Admin > DG > MASTER > 1.5 DG MASTER, GENSET SERVICE TRACKER (deploy/add_adm_genset_tracker_report.sql); one sheet, no summary
    "846603a6-b505-594f-bae0-18d3c350cd8f": ["dgsv", { "SERVICE DASHBOARD": "tracker" }],
    // 30-Dec-2026: BD > SUB DEPT > MASTER, the 5 BD checklist masters of the portal's Checklist Master (deploy/add_bd_ck_master_reports.sql); no summary
    "32962d47-4cd0-5d7a-bfc9-91359cd4f721": ["ckadv", { "ADVANCE RENT": "pending", "DONE": "done" }],   // ADVANCE RENT MASTER
    "29489358-033f-5ba1-bc75-b60dfa97cf78": ["ckrfp", { "RENT FREE MASTER": "master" }],   // RENT FREE PERIOD MASTER
    "fb6f0386-95cf-51c1-a2c0-9a1cf533319f": ["ckcls", { "DETAIL": "master" }],   // STORE CLOSER MASTER
    "d22fa0a3-9fff-55a8-993f-d7eab315c9fd": ["ckdsl", { "DIESEL REPORT": "master" }],   // DIESEL COST MASTER
    "76c9adc8-23f3-5094-b720-85cfe86c02aa": ["ckhub", { "HUB MASTER": "master" }]    // HUB MASTER
  };
  // masters without a SUMMARY sheet: the grid asked for to see whether this viewer may read it
  var FIRST = { dgsv: "tracker", ckadv: "pending", ckrfp: "master", ckcls: "master", ckdsl: "master", ckhub: "master" };
  for (var mk in MASTERS) GAPS[mk] = MASTERS[mk][0];
  var SHEETS = [["SITE WISE - SUMMARY REPORT", "site"], ["ALL ROUTING - DETAIL REPORT", "all"], ["ROUTING WISE - SUMMARY RPT (TOTAL)", "rout"],
    ["L DONE & C WIP SUMMARY", "lc"], ["PENDING ROUTING - DETAIL REPORT", "pend"], ["HANDOVER DONE TO PROJECT - RPT", "done"], ["WIP SUMMARY (NOT HANDED OVER)", "wip"]];
  var OK = {}, raf = 0;
  function rid() { var m = /^\/reports\/dynamic\/([0-9a-f-]{36})/.exec(location.pathname); return m && (m[1] === ID || GAPS[m[1]]) ? m[1] : null; }
  function on() { return !!rid(); }
  function kind() { return GAPS[rid()] ? "bd-gap" : "bd-routing"; }
  function later() { if (!raf) raf = requestAnimationFrame(run); }
  function set(el, k, v) { if (el.style[k] !== v) el.style[k] = v; }
  function sumOn() { try { return localStorage.getItem(SUM) !== "0"; } catch (e) { return true; } }
  function check(k, ck) {   // the server must let the page be framed, and this viewer must be allowed to read the grid
    // a master (ck = "bd-gap:b16" ...) asks for its own grid, so a server without it keeps the report's own table
    var meta = ck ? "/" + ck.split(":")[1] + "-" + (FIRST[ck.split(":")[1]] || "summary") + "/meta" : (k === "bd-gap" ? "/b01-done/meta" : "/site/meta");
    var key = ck || k;
    OK[key] = "?";
    Promise.all([
      fetch("/mis/" + k, { credentials: "same-origin", cache: "no-store" }).then(function (r) { return r.ok && /sameorigin/i.test(r.headers.get("x-frame-options") || ""); }),
      fetch("/api/v1/mis/" + k + meta, { credentials: "same-origin" }).then(function (r) { return r.ok; })
    ]).then(function (a) { OK[key] = a[0] && a[1] ? "y" : "n"; later(); }, function () { OK[key] = "n"; });
  }
  function find() {   // the sheet's table card, by its title
    var cs = document.querySelectorAll("section.card"), gap = GAPS[rid()], m;
    for (var i = 0; i < cs.length; i++) {
      var h = cs[i].firstElementChild, t = String((cs[i].getAttribute("aria-label") || (h && h.textContent)) || "").replace(/\s+/g, " ").trim().toUpperCase();
      if (gap && MASTERS[rid()]) {   // a master: the card title ends " - <portal tab label>"
        var lb = MASTERS[rid()][1];
        if (/ - SUMMARY$/.test(t)) return { card: cs[i], rpt: gap + "-summary" };
        for (var l in lb) if (t.slice(-(l.length + 3)) === " - " + l) return { card: cs[i], rpt: gap + "-" + lb[l] };
        continue;
      }
      if (gap) {
        if ((m =/ - (SUMMARY|PENDING|DONE|CANCEL|REJECTED SITES)\b/.exec(t))) return { card: cs[i], rpt: gap + "-" + (m[1] === "REJECTED SITES" ? "cancel" : m[1].toLowerCase()) };
        continue;
      }
      for (var j = 0; j < SHEETS.length; j++) if (t.indexOf(SHEETS[j][0]) === 0) return { card: cs[i], rpt: SHEETS[j][1] };
    }
    return null;
  }
  function button(cls, text, css, fn) {
    var b = document.createElement("button"); b.type = "button"; b.className = cls; b.textContent = text;
    b.style.cssText = "margin-right:8px;font-size:12px;font-weight:600;padding:3px 12px;border-radius:6px;cursor:pointer;" + css;
    b.addEventListener("click", fn); return b;
  }
  function frameDoc(f) { try { return f.contentDocument; } catch (e) { return null; } }
  function buttons(card) {
    if (card.querySelector("button.bdr-xl")) return;
    var hd = card.firstElementChild; if (!hd) return;
    if (getComputedStyle(hd).display !== "flex") { hd.style.display = "flex"; hd.style.alignItems = "center"; }
    var xl = button("bdr-xl", "Download Excel", "border:1px solid #1D6F42;background:#1D6F42;color:#fff", function () {
      var f = card.querySelector("iframe.bdr-frame"), d = f && frameDoc(f);
      var x = d && Array.prototype.filter.call(d.querySelectorAll("button.sx-xlb"), function (b) { return b.offsetParent !== null; })[0];
      if (x) x.click(); else { xl.textContent = "Table still loading…"; setTimeout(function () { xl.textContent = "Download Excel"; }, 2500); }
    });
    xl.title = "Download this sheet to Excel - the rows, columns, filters and colours on screen";
    var sm = button("bdr-sum", "", "margin-left:auto;border:1px solid var(--border);background:var(--surface);color:var(--text)", function () {
      try { localStorage.setItem(SUM, sumOn() ? "0" : "1"); } catch (e) { /* private window */ } later();
    });
    // the old table's own download icon (CSV) goes: "Download Excel" replaces it
    var old = hd.lastElementChild !== hd.firstElementChild ? hd.lastElementChild : null; if (old) old.style.display = "none";
    hd.insertBefore(sm, old); hd.insertBefore(xl, old);
  }
  function fit(card, f) {   // the frame = the window under the top bar; the card's grid rows are 56 px + 12 px gap
    var top = f.getBoundingClientRect().top - card.getBoundingClientRect().top, h = Math.max(420, window.innerHeight - 64 - top);
    var pad = parseFloat(getComputedStyle(card).paddingBottom) || 0;
    set(f, "height", h + "px"); set(card, "gridRow", "span " + Math.max(4, Math.ceil((top + h + pad + 12) / 68))); set(card, "alignSelf", "start");
  }
  function inside(f) {   // no MIS header strip in the frame, a tighter toolbar
    var d = frameDoc(f); if (!d || !d.head || d.getElementById("bdr-in")) return;
    var s = d.createElement("style"); s.id = "bdr-in";
    s.textContent = "header.mast{display:none!important}.content{padding:4px 6px 4px!important}.sx-tb{gap:4px!important}.sx-tb .lbl{display:none!important}" +
      ".sx-tb input[type=search],.sx-tb input[type=text]{width:120px!important;min-width:0!important}";
    d.head.appendChild(s);
  }
  function run() {
    raf = 0; if (!on()) return;
    var hit = find(); if (!hit) return;
    var k = kind(), ck = MASTERS[rid()] ? k + ":" + MASTERS[rid()][0] : null;
    if (!OK[ck || k]) check(k, ck);
    if (OK[ck || k] !== "y") return;
    var card = hit.card, f = card.querySelector("iframe.bdr-frame");
    buttons(card);
    if (f && f.getAttribute("data-rpt") !== hit.rpt) { f.remove(); f = null; }   // the page reused the card for another tab
    if (!f) {
      f = document.createElement("iframe"); f.className = "bdr-frame"; f.title = hit.card.getAttribute("aria-label") || "BD routing - Excel view";
      f.setAttribute("data-rpt", hit.rpt); f.src = "/mis/" + k + "?rpt=" + hit.rpt + "&embed=1";
      f.style.cssText = "display:block;width:100%;border:1px solid var(--border,#dde3ea);border-radius:8px;background:#fff";
      f.addEventListener("load", later); card.appendChild(f);
    }
    for (var i = 1; i < card.children.length; i++) set(card.children[i], "display", card.children[i] === f ? "block" : "none");
    var show = sumOn(), sm = card.querySelector("button.bdr-sum"), txt = show ? "▲ Hide summary" : "▼ Show summary";
    if (sm && sm.textContent !== txt) sm.textContent = txt;
    // the KPI tiles beside the card fold with the summary; ROUTING-WISE's second table is part of the grid (the RM blocks)
    Array.prototype.forEach.call(card.parentElement.children, function (c) {
      if (c === card) return;
      var second = hit.rpt === "rout" && /^\s*ROUTING WISE - RM WISE/i.test(c.textContent || "");
      set(c, "display", second || !show ? "none" : "");
    });
    fit(card, f); inside(f);
  }
  // 30-Dec-2026: GENSET SERVICE TRACKER-PAN INDIA - the report's tiles (DG DASHBOARD tiles; a click ticks a slicer, pulse-kpiclick.js) and
  // slicers filter the Excel grid: the report's own filters on its dataset are sent into the frame (the grid's P.extFilters)
  var DGSV = "846603a6-b505-594f-bae0-18d3c350cd8f", DGSV_DS = "adm_genset_tracker2", DGSV_F = [],
    DGSV_DIMS = { svc_status: 1, next_due: 1, two_dg: 1, rm: 1, territory: 1, alert: 1, site: 1 };
  function dgsvSend() {
    if (rid() !== DGSV) return;
    var f = document.querySelector("iframe.bdr-frame");
    if (f && f.contentWindow) try { f.contentWindow.postMessage({ type: "sx-extf", filters: DGSV_F }, location.origin); } catch (e) { /* frame gone */ }
  }
  window.addEventListener("message", function (ev) {
    if (ev.origin === location.origin && ev.data && ev.data.type === "sx-extf-ready" && /dgsv-tracker/.test(String(ev.data.api || ""))) dgsvSend();
  });
  var _fetch = window.fetch;
  window.fetch = function (input, init) {
    try {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      if (rid() === DGSV && /\/bi\/query(\?|$)/.test(url) && init && typeof init.body === "string" && init.body.indexOf(DGSV_DS) >= 0) {
        var req = JSON.parse(init.body);
        if (req.dataset === DGSV_DS) {
          var ef = (req.filters || []).filter(function (x) { return DGSV_DIMS[x.dim] && x.op === "in"; });
          if (JSON.stringify(ef) !== JSON.stringify(DGSV_F)) { DGSV_F = ef; setTimeout(dgsvSend, 0); }
        }
      }
    } catch (e) { /* not a report query */ }
    return _fetch.apply(this, arguments);
  };
  new MutationObserver(function () { if (on()) later(); }).observe(document.body, { childList: true, subtree: true });
  window.addEventListener("resize", later);
  later();
})();
