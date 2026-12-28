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
    // 28-Dec-2026: Admin > AC > REPORT FORMATS > 1.1 AC GAP REPORT > 1.01-AC NOT WORKING GAP REPORT (deploy/add_adm_ac_nw_gap_report.sql)
    "bda906ff-0f2b-5fd6-8561-11a99f8d3d52": ["acnw", { "PENDING & WIP": "pending", "DONE": "done" }]
  };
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
    var meta = ck ? "/" + ck.split(":")[1] + "-summary/meta" : (k === "bd-gap" ? "/b01-done/meta" : "/site/meta");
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
  new MutationObserver(function () { if (on()) later(); }).observe(document.body, { childList: true, subtree: true });
  window.addEventListener("resize", later);
  later();
})();
