/* pulse-podel.js - 30-Nov-2026 Pinku ("T&A PO DELETION: same Excel grid as LIVE GRC TRACKER"). Only on the dynamic report
   2f09b76a (T&A PO DELETION - DETAILED, B&M > T&A), tab "Excel view": the table card shows the MIS explorer
   /mis/tna-po-deletion (one row per deleted PO line; Presets, Tree / Detail, Filters, Columns, freeze / unfreeze, TOTAL and
   SUB TOTAL with the Excel filter row, Excel download) in a frame, with a green "Download Excel" button on the card.
   Only when the server allows the frame (web.py) AND the viewer can read the grid (mis.view); otherwise the report's own
   table stays. Loaded from static/index.html: <script defer src="/assets/pulse-podel.js?v=..."></script>. Undo: remove it. */
(function () {
  "use strict";
  if (window.__pulsePoDel) return;
  window.__pulsePoDel = true;
  var RID = "2f09b76a-c35c-4546-8063-d5b1f5a271b1", URL_ = "/mis/tna-po-deletion?embed=1", ok = null;
  function on() { return location.pathname.indexOf("/reports/dynamic/" + RID) === 0; }
  function card() {
    // 01-Dec-2026: report now has only the "Excel view" tab (Command centre / Vendor & PO / Line list removed) - card found by title
    var hs = document.querySelectorAll("section.card h3");
    for (var i = 0; i < hs.length; i++) if (/^PO DELETION - SEG/.test(hs[i].textContent.trim())) return hs[i].closest("section.card");
    return document.querySelector("section.card[data-podel]");
  }
  function fit(c, f) {
    var top = f.getBoundingClientRect().top - c.getBoundingClientRect().top;
    var h = Math.max(420, window.innerHeight - 56 - 40 - (c.firstElementChild ? c.firstElementChild.offsetHeight : 30));
    var padB = parseFloat(getComputedStyle(c).paddingBottom) || 0;
    var n = Math.max(4, Math.ceil((top + h + padB + 12) / 68)), want = "span " + n;
    var start = getComputedStyle(c).gridRowStart, val = (/^\d+$/.test(String(start).trim()) ? start + " / " : "") + want;
    if (c.style.gridRow !== val) c.style.gridRow = val;
    var fill = n * 68 - 12 - top - padB; if (f.style.height !== fill + "px") f.style.height = fill + "px";
  }
  // pd3 (01-Dec-2026, Pinku: "same functionality as LIVE GRC TRACKER"):
  //  - the report's slicers (SEG / DIV / SUB-DIV / MAJ-CAT, vendor, PO type, age band, re-raise, deleted / PO month,
  //    deleted by) are sent to the grid, which applies them as its own slicers (the grid's Clear all filters keeps them)
  //  - the Product / Parameter hierarchy box is wide enough for its Done button
  var DS = "tna_po_deletion", EXTF = null;
  var EXT_DIMS = { seg: 1, division: 1, sub_div: 1, maj_cat: 1, vendor: 1, po_type: 1, age_band: 1, reraise_status: 1, deleted_month: 1, po_month: 1, deleted_by: 1 };
  function sendExtF() {
    if (!on()) return;
    var f = document.querySelector("iframe.podel-x");
    if (f && f.contentWindow) try { f.contentWindow.postMessage({ type: "sx-extf", filters: EXTF || [] }, location.origin); } catch (e) { /* frame gone */ }
  }
  window.addEventListener("message", function (ev) {
    if (ev.origin === location.origin && ev.data && ev.data.type === "sx-extf-ready" && /tna-po-deletion/.test(String(ev.data.api || ""))) sendExtF();
  });
  var _f0 = window.fetch;
  window.fetch = function (input, init) {
    try {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      if (on() && /\/bi\/query(\?|$)/.test(url) && init && typeof init.body === "string" && init.body.indexOf(DS) >= 0) {
        var req = JSON.parse(init.body);
        if (req.dataset === DS && (req.measures || []).length) {   // data queries only (slicer value lists have no measures)
          var ef = (req.filters || []).filter(function (x) { return EXT_DIMS[x.dim]; });
          if (JSON.stringify(ef) !== JSON.stringify(EXTF)) { EXTF = ef; setTimeout(sendExtF, 0); }
        }
      }
    } catch (e) { /* ignore */ }
    return _f0.apply(this, arguments);
  };
  function syncAll() {   // a cleared slicer may be answered from the report's cache (no query): watch the slicer buttons
    if (!EXTF || !EXTF.length) return;
    var bs = [].filter.call(document.querySelectorAll("button"), function (x) { return /^(Deleted month|Product hierarchy|Parameter hierarchy)\s*:/.test(x.textContent.trim()); });
    if (bs.length && bs.every(function (b) { return /:\s*All\s*$/.test(b.textContent.trim()); })) { EXTF = []; sendExtF(); }
  }
  if (!document.getElementById("podel-css")) {
    var cs = document.createElement("style"); cs.id = "podel-css";
    cs.textContent = "html.podel div.card.z-30[style*='width: 520px']{width:568px!important;max-width:calc(100vw - 32px)!important}" +
      "html.podel div.card.z-30 .flex.justify-between.mt-2{flex-wrap:wrap;row-gap:6px}html.podel div.card.z-30 .flex.justify-between.mt-2>.flex.gap-1{margin-left:auto}";
    document.head.appendChild(cs);
  }
  function run() {
    document.documentElement.classList.toggle("podel", on());
    if (!on()) return;
    syncAll();
    var c = card(); if (!c) return;
    // pd4 10-Dec-2026 (Pinku: "reload shows the old report view ~5 seconds, then the new view"): the grid frame is put in
    // at once and the frame / mis.view check runs alongside it; only a failed check (remembered for this tab) brings
    // the report's own table back. Before, the old table stayed up until the check (HEAD + the Snowflake-backed /meta) ended.
    if (ok === null) {
      var no = false; try { no = sessionStorage.getItem("podel.ok") === "n"; } catch (e) { /* ignore */ }
      if (no) { ok = "n"; return; }
      ok = "?";
      Promise.all([
        fetch("/mis/tna-po-deletion", { method: "HEAD", credentials: "same-origin" }).then(function (r) { return /sameorigin/i.test(r.headers.get("x-frame-options") || ""); }),
        fetch("/api/v1/mis/tna-po-deletion/meta", { credentials: "same-origin" }).then(function (r) { return r.ok; })
      ]).then(function (a) { ok = a[0] && a[1] ? "y" : "n"; done(); }, function () { ok = "n"; done(); });
    }
    if (ok === "n") return;
    if (!c.hasAttribute("data-podel-row")) c.setAttribute("data-podel-row", c.style.gridRow || "");
    c.setAttribute("data-podel", "1");
    var f = c.querySelector("iframe.podel-x");
    if (!f) {
      f = document.createElement("iframe"); f.className = "podel-x"; f.src = URL_; f.title = "PO DELETION - Excel grid";
      // pd4: hidden until loaded and styled - no flash of the MIS side menu / header inside the frame
      f.style.cssText = "display:block;width:100%;border:1px solid var(--border,#dde3ea);border-radius:8px;background:#fff;visibility:hidden";
      c.appendChild(f);
      f.addEventListener("load", function () { run(); f.style.visibility = ""; });
      var hd = c.firstElementChild, btn = document.createElement("button");
      btn.type = "button"; btn.className = "podel-xl"; btn.textContent = "Download Excel";
      btn.style.cssText = "display:none";   // pd3 01-Dec-2026 (Pinku): Download Excel button removed - grid toolbar download icon exports
      btn.addEventListener("click", function () {
        var d = null; try { d = f.contentDocument; } catch (e) { d = null; }
        var xb = d && [].filter.call(d.querySelectorAll("button.sx-xlb"), function (b) { return b.offsetParent !== null; })[0];
        if (xb) xb.click(); else { btn.textContent = "Table still loading…"; setTimeout(function () { btn.textContent = "Download Excel"; }, 2500); }
      });
      if (hd) { if (getComputedStyle(hd).display !== "flex") { hd.style.display = "flex"; hd.style.alignItems = "center"; } hd.insertBefore(btn, hd.lastElementChild && hd.lastElementChild !== hd.firstElementChild ? hd.lastElementChild : null); }
    }
    var kids = c.children;
    for (var i = 1; i < kids.length; i++) { var k = kids[i], want = k === f ? "block" : "none"; if (k.style.display !== want) k.style.display = want; }
    var oldDl = c.querySelector("button.podel-xl"); oldDl = oldDl && oldDl.nextElementSibling; if (oldDl && oldDl.style.display !== "none") oldDl.style.display = "none";
    fit(c, f);
    var fd = null; try { fd = f.contentDocument; } catch (e) { fd = null; }
    if (fd && fd.head && !fd.getElementById("podel-in")) {   // inside the frame: no MIS header strip, one-line toolbar
      var sx = fd.createElement("style"); sx.id = "podel-in";
      sx.textContent = "header.mast{display:none!important}.content{padding:4px 6px 4px!important}" +
        ".side,#pa-root{display:none!important}.app{grid-template-columns:minmax(0,1fr)!important}" +   // pd4: no side menu while the page draws

        ".sx-tb{gap:4px!important;flex-wrap:nowrap!important}.sx-tb .lbl{display:none!important}.sx-tb input[type=search],.sx-tb input[type=text]{width:120px!important;min-width:0!important}" +
        ".sx-tb .btn.sm{padding-left:7px!important;padding-right:7px!important}" +
        "button[title^='Full screen']{display:none!important}";   // pd3: no Full screen in the report
      fd.head.appendChild(sx);
    }
  }
  function done() {   // check finished: keep the grid, or remove it and show the report's own table again
    if (ok !== "n") { later(); return; }
    try { sessionStorage.setItem("podel.ok", "n"); } catch (e) { /* ignore */ }
    var c = document.querySelector("section.card[data-podel]"); if (!c) return;
    var f = c.querySelector("iframe.podel-x"); if (f) f.remove();
    var b = c.querySelector("button.podel-xl"); if (b) b.remove();
    for (var i = 1; i < c.children.length; i++) c.children[i].style.display = "";
    c.style.gridRow = c.getAttribute("data-podel-row") || "";
    c.removeAttribute("data-podel"); c.removeAttribute("data-podel-row");
  }
  var tmr = null;
  // pd4: at most 150 ms after a change (was: 150 ms after the page went quiet - the report page keeps changing while it
  // loads, so the grid frame used to start ~2.4 s late)
  function later() { if (!tmr) tmr = setTimeout(function () { tmr = null; run(); }, 150); }
  new MutationObserver(later).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", later);
  window.addEventListener("resize", later);
  later();
})();
