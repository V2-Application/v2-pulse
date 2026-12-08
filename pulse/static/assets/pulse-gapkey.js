/* pulse-gapkey.js - 01-Dec-2026 Pinku ("T&A GAP REPORT - KEY PARAMETERS: use theme same as LIVE GRC TRACKER").
   Only on the dynamic report b165771b (B&M > T&A, parameters 3, 4, 19, 20, 21). CSS only, no data change:
   every table on every tab gets the LIVE GRC TRACKER look - navy headings with white text (block row darker), pale-yellow
   Total row, light alternate rows, light blue-grey borders, no hover colour. Filter boxes inside headings keep dark text.
   Loaded from static/index.html: <script defer src="/assets/pulse-gapkey.js?v=..."></script>. Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulseGapKey) return;
  window.__pulseGapKey = true;
  var RID = "b165771b-7eac-4610-bda0-a65a38d1fef9";
  var T = "html.gapkey table.data";
  var CSS =
    T + "{border-collapse:separate;border-spacing:0}" +
    T + " th," + T + " td{border-right:1px solid #C9D3E6!important;border-bottom:1px solid #C9D3E6!important}" +
    // headings: navy, white bold text; the block (band) row above them darker
    T + " thead th{background:#1E3A8A!important;color:#fff!important;font-weight:700;border-color:#3B5BC4!important}" +
    T + " thead tr:not(:last-child) th{background:#14286B!important;letter-spacing:.3px}" +
    T + " thead th button," + T + " thead th span," + T + " thead th svg{color:inherit!important}" +
    // a filter box / popup opened inside a heading keeps its normal dark text on white
    T + " thead th input," + T + " thead th select," + T + " thead th textarea," + T + " thead th label," +
    T + " thead th [role=dialog]," + T + " thead th [role=dialog] *," + T + " thead th .card," + T + " thead th .card *{color:#1B2433!important}" +
    T + " thead th:has(input){z-index:60!important;overflow:visible!important}" +
    // Total row (first body row of a tree, or the table footer) pale yellow
    "html.gapkey table.data.tree tbody tr:first-child td," + T + " tfoot td{background:#FFF4C2!important;color:#1E1E1E!important;font-weight:700}" +
    // light alternate rows; no hover colour (V2Pulse greys a hovered row)
    T + " tbody tr:nth-child(even) td{background:#F7F9FD}" +
    T + " tbody tr:hover td:not(:first-child){background:transparent}" +
    T + " tbody tr:nth-child(even):hover td:not(:first-child){background:#F7F9FD}" +
    "html.gapkey table.data.tree tbody tr:first-child:hover td{background:#FFF4C2!important}";

  function on() { return location.pathname.indexOf("/reports/dynamic/" + RID) === 0; }

  // gk2 (01-Dec-2026, Pinku: "i want an Excel view"): the Gap report tab (?page=1) shows the T&A gap Excel grid
  // (/mis/tna-gap-explorer - Presets, Tree / Detail, Filters, Columns, freeze, TOTAL / SUB TOTAL, download) instead of the
  // report's table, LOCKED to parameters 3, 4, 19, 20, 21 and following the report's Product / Parameter hierarchy slicers.
  // The frame has its own saved view (&sk=gapkey), apart from the main gap report's grid.
  var KEY = ["3", "4", "19", "20", "21"], DS = "tna_gap_key", EXTF = [];
  var XL_URL = "/mis/tna-gap-explorer?embed=1&sk=gapkey";
  var EXT_DIMS = { seg: 1, division: 1, sub_div: 1, maj_cat: 1, vendor: 1, ta_name: 1, zone_head: 1, po_type: 1, crnt_stat: 1, xl_subject: 1 };
  function sendExtF() {
    if (!on()) return;
    var f = document.querySelector("iframe.gapkey-x");
    var all = [{ dim: "s_no", op: "in", values: KEY }].concat(EXTF);
    if (f && f.contentWindow) try { f.contentWindow.postMessage({ type: "sx-extf", filters: all }, location.origin); } catch (e) { /* frame gone */ }
  }
  window.addEventListener("message", function (ev) {
    if (ev.origin === location.origin && ev.data && ev.data.type === "sx-extf-ready" && /tna-gap-explorer/.test(String(ev.data.api || ""))) sendExtF();
  });
  var _f0 = window.fetch;
  window.fetch = function (input, init) {
    try {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      if (on() && /\/bi\/query(\?|$)/.test(url) && init && typeof init.body === "string" && init.body.indexOf(DS) >= 0) {
        var req = JSON.parse(init.body);
        if (req.dataset === DS && (req.measures || []).length) {
          var ef = (req.filters || []).filter(function (x) { return EXT_DIMS[x.dim]; });
          if (JSON.stringify(ef) !== JSON.stringify(EXTF)) { EXTF = ef; setTimeout(sendExtF, 0); }
        }
      }
    } catch (e) { /* ignore */ }
    return _f0.apply(this, arguments);
  };
  function syncAll() {   // a cleared slicer may come from the report's cache (no query): watch the slicer buttons
    if (!EXTF.length) return;
    var bs = [].filter.call(document.querySelectorAll("button"), function (x) { return /^(Product hierarchy|Parameter hierarchy)\s*:/.test(x.textContent.trim()); });
    if (bs.length && bs.every(function (b) { return /:\s*All\s*$/.test(b.textContent.trim()); })) { EXTF = []; sendExtF(); }
  }
  var xlOk = null;   // the grid page must allow the frame and the viewer must be able to read it
  function card() {
    if ((new URLSearchParams(location.search).get("page") || "0") !== "1") return null;   // tab 1 = "Gap report"
    var hs = document.querySelectorAll("section.card h3");
    for (var i = 0; i < hs.length; i++) if (/^GAP REPORTS - FUNCTION WISE/i.test(hs[i].textContent.trim())) return hs[i].closest("section.card");
    return document.querySelector("section.card[data-gapkey]");
  }
  function fit(c, f) {   // the card spans enough grid rows to fill the screen below its top; the frame fills the card
    var top = f.getBoundingClientRect().top - c.getBoundingClientRect().top;
    var h = Math.max(420, window.innerHeight - 56 - 40 - (c.firstElementChild ? c.firstElementChild.offsetHeight : 30));
    var padB = parseFloat(getComputedStyle(c).paddingBottom) || 0;
    var n = Math.max(4, Math.ceil((top + h + padB + 12) / 68)), want = "span " + n;
    var start = getComputedStyle(c).gridRowStart, val = (/^\d+$/.test(String(start).trim()) ? start + " / " : "") + want;
    if (c.style.gridRow !== val) c.style.gridRow = val;
    var fill = n * 68 - 12 - top - padB; if (f.style.height !== fill + "px") f.style.height = fill + "px";
  }
  function embed() {
    var c = card(); if (!c) return;
    if (xlOk === null) {
      xlOk = "?";
      Promise.all([
        fetch("/mis/tna-gap-explorer", { credentials: "same-origin" }).then(function (r) { return /sameorigin/i.test(r.headers.get("x-frame-options") || ""); }),
        fetch("/api/v1/mis/tna-gap-explorer/meta", { credentials: "same-origin" }).then(function (r) { return r.ok; })
      ]).then(function (a) { xlOk = a[0] && a[1] ? "y" : "n"; later(); }, function () { xlOk = "n"; });
      return;
    }
    if (xlOk !== "y") return;
    c.setAttribute("data-gapkey", "1");
    var f = c.querySelector("iframe.gapkey-x");
    if (!f) {
      f = document.createElement("iframe"); f.className = "gapkey-x"; f.src = XL_URL; f.title = "T&A GAP - KEY PARAMETERS - Excel grid";
      f.style.cssText = "display:block;width:100%;border:1px solid var(--border,#dde3ea);border-radius:8px;background:#fff";
      c.appendChild(f);
      f.addEventListener("load", function () { later(); });
    }
    var kids = c.children;   // keep the card title, hide the report's own table bits
    for (var i = 1; i < kids.length; i++) { var k = kids[i], want = k === f ? "block" : "none"; if (k.style.display !== want) k.style.display = want; }
    var dl = c.firstElementChild && c.firstElementChild.querySelector("button"); if (dl && dl.style.display !== "none") dl.style.display = "none";
    fit(c, f);
    var fd = null; try { fd = f.contentDocument; } catch (e) { fd = null; }
    // gk3: LIVE GRC TRACKER theme inside the frame (navy headings, pale-yellow TOTAL / SUB TOTAL, light alternate rows)
    // instead of the gap grid's own Excel colours (light-blue headings, peach totals)
    if (fd && fd.documentElement) {
      if (fd.documentElement.hasAttribute("data-tnagapx")) fd.documentElement.removeAttribute("data-tnagapx");
      if (!fd.documentElement.hasAttribute("data-srmgrc")) fd.documentElement.setAttribute("data-srmgrc", "1");
    }
    if (fd && fd.head && !fd.getElementById("gapkey-in")) {   // inside the frame: no MIS header strip, no Full screen
      var sx = fd.createElement("style"); sx.id = "gapkey-in";
      sx.textContent = "header.mast{display:none!important}.content{padding:4px 6px 4px!important}" +
        ".sx-tb{gap:4px!important;flex-wrap:nowrap!important}.sx-tb .lbl{display:none!important}.sx-tb input[type=search],.sx-tb input[type=text]{width:120px!important;min-width:0!important}" +
        ".sx-tb .btn.sm{padding-left:7px!important;padding-right:7px!important}button[title^='Full screen']{display:none!important}";
      fd.head.appendChild(sx);
    }
  }
  var CSS2 = "html.gapkey div.card.z-30[style*='width: 520px']{width:568px!important;max-width:calc(100vw - 32px)!important}" +
    "html.gapkey div.card.z-30 .flex.justify-between.mt-2{flex-wrap:wrap;row-gap:6px}html.gapkey div.card.z-30 .flex.justify-between.mt-2>.flex.gap-1{margin-left:auto}";

  function run() {
    var r = document.documentElement, yes = on();
    if (r.classList.contains("gapkey") !== yes) r.classList.toggle("gapkey", yes);
    if (yes && !document.getElementById("gapkey-css")) {
      var s = document.createElement("style"); s.id = "gapkey-css"; s.textContent = CSS + CSS2; document.head.appendChild(s);
    }
    if (!yes) return;
    syncAll(); embed();
  }
  var tmr = null;
  function later() { clearTimeout(tmr); tmr = setTimeout(run, 120); }
  new MutationObserver(later).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("resize", later);
  window.addEventListener("popstate", later);
  later();
})();
