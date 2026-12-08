/* pulse-onescroll.js - ONE SCROLL BAR PER TABLE on the Audit report pages (23-Nov-2026).
   Two causes of double scroll bars in a report card (Canvas bundle):
     a) "Rows by" (tree) and matrix tables put a second scroll box INSIDE the card's own scroll box
        (card > div.flex-1.min-h-0 {overflow:auto} > ... > div.overflow-auto);
     b) tables with stickyHScroll get the app's extra sticky sideways bar under the card box, while the box's own sideways
        bar is hidden only by a Chrome-only CSS rule (.hide-hscroll::-webkit-scrollbar:horizontal) that does not always apply.
   Fix (these reports only, nothing saved, app code untouched): in every table card exactly ONE box scrolls, with the
   browser's normal bars, ending at the bottom of the card:
     - inner box present: the card box stops scrolling, the inner box is sized to end at the card bottom;
     - no inner box: the card box itself is the one box (its sideways bar is shown again);
     - the app's extra sticky sideways bar is hidden in both cases.
   Pages: dynamic reports whose name starts with a NAME_PREFIXES entry (name read once from /api/v1/bi/reports/<id>,
   shared with pulse-gridkeys.js), plus IDS.
   LIVE: \\192.168.151.27\Python\v2pulse\pulse\static\assets\pulse-onescroll.js + in index.html
     <script defer src="/assets/pulse-onescroll.js?v=20261123os2"></script>        Undo: remove that tag.
     os1: tree / matrix cards of AUDIT CUSTOMER RETURN REPORT.  os2: every table card + AUDIT VEHICLE / SCRAP SALE reports.
   Arrow keys on the same pages: pulse-gridkeys.js. */
(function () {
  "use strict";
  var NAME_PREFIXES = ["AUDIT CUSTOMER RETURN REPORT", "AUDIT VEHICLE REPORT", "AUDIT SCRAP SALE REPORT"];
  var IDS = [];                                   // optional: extra report ids
  if (window.__pulseOneScroll && window.__pulseOneScroll.stop) window.__pulseOneScroll.stop();   // re-paste = restart

  // report id -> report name (upper case) / "?" while loading; shared with pulse-gridkeys.js (one lookup per report)
  var names = window.__pulseRptNames || (window.__pulseRptNames = {});
  function rid() { var m = /^\/reports\/dynamic\/([^\/?#]+)/.exec(location.pathname); return m ? decodeURIComponent(m[1]) : null; }
  function lookup(id) {
    if (names[id] !== undefined) return;
    names[id] = "?";
    fetch("/api/v1/bi/reports/" + encodeURIComponent(id), { credentials: "include", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { var d = j && (j.data || j); names[id] = String((d && d.name) || "").toUpperCase(); soon(); })
      .catch(function () { names[id] = ""; });
  }
  function on() {
    var id = rid();
    if (!id) return false;
    if (IDS.indexOf(id) >= 0) return true;
    lookup(id);
    var n = names[id];
    return !!n && n !== "?" && NAME_PREFIXES.some(function (p) { return n.indexOf(p.toUpperCase()) === 0; });
  }

  var style = document.getElementById("os-style");
  if (!style) { style = document.createElement("style"); style.id = "os-style"; document.head.appendChild(style); }
  // the one box keeps normal, always-usable bars (also undoes the Chrome-only "hide sideways bar" rule on it)
  style.textContent = [
    ".os-one{overflow:auto!important}",
    ".os-one::-webkit-scrollbar{width:12px!important;height:12px!important}",
    ".os-one::-webkit-scrollbar:horizontal{height:12px!important}",
    ".os-one::-webkit-scrollbar-thumb{background:var(--border-strong,#94a3b8);border-radius:6px;border:2px solid var(--surface,#fff)}",
    ".os-one::-webkit-scrollbar-track{background:var(--surface-2,#f1f5f9)}",
    ".os-one::-webkit-scrollbar-corner{background:var(--surface-2,#f1f5f9)}",
    ".os-off{overflow:hidden!important}",
    ".os-hide{display:none!important}"
  ].join("\n");

  function scrolls(el) {
    var cs = getComputedStyle(el);
    return /(auto|scroll)/.test(cs.overflowX) || /(auto|scroll)/.test(cs.overflowY);
  }
  var touched = [];                               // elements we changed (undo on stop / leaving the page)
  function cls(el, c) { if (!el.classList.contains(c)) { el.classList.add(c); touched.push(el); } }
  function maxH(el, px) {
    var v = px + "px";
    if (el.style.maxHeight === v) return;
    if (el.__osMax === undefined) { el.__osMax = el.style.maxHeight; touched.push(el); }
    el.style.maxHeight = v;
  }
  function undoAll() {
    touched.forEach(function (el) {
      el.classList.remove("os-one", "os-off", "os-hide");
      if (el.__osMax !== undefined) { el.style.maxHeight = el.__osMax; el.__osMax = undefined; }
    });
    touched = [];
  }

  function fix() {
    if (!on()) { if (touched.length) undoAll(); return; }
    var cards = document.querySelectorAll("section.card");
    for (var i = 0; i < cards.length; i++) {
      var card = cards[i], box = null, k;
      for (k = 0; k < card.children.length; k++) {
        var c = card.children[k];
        if (c.tagName === "DIV" && c.classList.contains("flex-1") && c.classList.contains("min-h-0")) { box = c; break; }
      }
      if (!box) continue;
      var t = box.querySelector("table.data");
      if (!t) continue;
      // the app's extra sticky sideways bar (direct child of the card, aria-hidden, position sticky)
      for (k = 0; k < card.children.length; k++) {
        var s = card.children[k];
        if (s !== box && s.getAttribute("aria-hidden") === "true" && s.style.position === "sticky") cls(s, "os-hide");
      }
      // innermost scroll box between the table and the card box
      var inner = null;
      for (var p = t.parentElement; p && p !== box; p = p.parentElement) { if (scrolls(p)) { inner = p; break; } }
      if (inner) {
        cls(box, "os-off");
        if (box.scrollTop) box.scrollTop = 0;
        if (box.scrollLeft) box.scrollLeft = 0;
        cls(inner, "os-one");
        var avail = Math.floor(box.getBoundingClientRect().bottom - inner.getBoundingClientRect().top - 2);
        if (avail > 80) maxH(inner, avail);
      } else {
        cls(box, "os-one");                         // the card box is the one box: show its own sideways bar
      }
    }
  }

  var pending = false;
  function soon() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(function () { pending = false; try { fix(); } catch (e) { console.log("[onescroll] " + (e && e.message)); } });
  }
  var mo = new MutationObserver(soon);
  mo.observe(document.body, { childList: true, subtree: true });
  window.addEventListener("resize", soon);
  window.addEventListener("popstate", soon);
  var iv = setInterval(soon, 1500);               // page changes inside the app without popstate
  soon();
  window.__pulseOneScroll = { stop: function () { mo.disconnect(); clearInterval(iv); window.removeEventListener("resize", soon); window.removeEventListener("popstate", soon); undoAll(); } };
  console.log("[onescroll] one scroll bar per table on Audit report pages (customer return, vehicle, scrap sale)");
})();
