/* pulse-bdrouting.js - BD ROUTING SUMMARY REPORT - DETAILED (24-Dec-2026: "exactly like this pattern", the GRC PEND PO WISE
   grid). On that report every sheet tab shows the MIS Excel grid /mis/bd-routing?rpt=<sheet> in its table card, with "Hide summary" and
   "Download Excel" on the card, as pulse-grcclr.js does for GRC PEND CLR. The DASHBOARD tab is untouched. A viewer who may not read
   the grid (no MIS access) keeps the report's own table. Undo: remove the script tag in index.html. */
(function () {
  "use strict";
  var ID = "7c0f2f0e-3b0d-4d53-9a5e-2f6f1f6c4b59", BASE = "/mis/bd-routing", API = "/api/v1/mis/bd-routing/", SUM = "pulse.bdrouting.sum";
  var SHEETS = [["SITE WISE - SUMMARY REPORT", "site"], ["ALL ROUTING - DETAIL REPORT", "all"], ["ROUTING WISE - SUMMARY RPT (TOTAL)", "rout"],
    ["L DONE & C WIP SUMMARY", "lc"], ["PENDING ROUTING - DETAIL REPORT", "pend"], ["HANDOVER DONE TO PROJECT - RPT", "done"], ["WIP SUMMARY (NOT HANDED OVER)", "wip"]];
  var ok = null, raf = 0;
  function on() { return location.pathname.indexOf("/reports/dynamic/" + ID) === 0; }
  function later() { if (!raf) raf = requestAnimationFrame(run); }
  function set(el, k, v) { if (el.style[k] !== v) el.style[k] = v; }
  function sumOn() { try { return localStorage.getItem(SUM) !== "0"; } catch (e) { return true; } }
  function check() {   // the server must let the page be framed, and this viewer must be allowed to read the grid
    ok = "?";
    Promise.all([
      fetch(BASE, { credentials: "same-origin", cache: "no-store" }).then(function (r) { return r.ok && /sameorigin/i.test(r.headers.get("x-frame-options") || ""); }),
      fetch(API + "site/meta", { credentials: "same-origin" }).then(function (r) { return r.ok; })
    ]).then(function (a) { ok = a[0] && a[1] ? "y" : "n"; later(); }, function () { ok = "n"; });
  }
  function find() {   // the sheet's table card, by its title
    var cs = document.querySelectorAll("section.card");
    for (var i = 0; i < cs.length; i++) {
      var h = cs[i].firstElementChild, t = String((cs[i].getAttribute("aria-label") || (h && h.textContent)) || "").replace(/\s+/g, " ").trim().toUpperCase();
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
    if (ok === null) check();
    if (ok !== "y") return;
    var card = hit.card, f = card.querySelector("iframe.bdr-frame");
    buttons(card);
    if (f && f.getAttribute("data-rpt") !== hit.rpt) { f.remove(); f = null; }   // the page reused the card for another tab
    if (!f) {
      f = document.createElement("iframe"); f.className = "bdr-frame"; f.title = hit.card.getAttribute("aria-label") || "BD routing - Excel view";
      f.setAttribute("data-rpt", hit.rpt); f.src = BASE + "?rpt=" + hit.rpt + "&embed=1";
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
