/* pulse-bmdsbd.js - 14-Dec-2026 Pinku ("enhance the B&M DASHBOARD same like the GRC PO pend wise report grid format, with filter
   and everything"). Only on the dynamic report 6297b3ba (B&M DASHBOARD, Reports > B&M > SALES): the table card of each tab
   ("B&M DASHBOARD - DIV" / "B&M DASHBOARD - SUB-DIV") shows the MIS grid /mis/bm-dsbd (T&A - GRC PEND PO WISE look: Presets,
   Tree / Detail, Filters, Columns, freeze, TOTAL / SUB TOTAL with the Excel filter row, Excel download) in a frame; tab SUB-DIV
   opens it at SEG > DIV > SUB-DIV (?lv=sub). The report's KPI tiles and slicers stay; its SEG / DIVISION slicers are sent to the
   grid (P.extFilters). Same pattern as pulse-podel.js. Only when the server allows the frame (web.py) AND the viewer can read
   the grid (mis.view); otherwise the report's own table stays. Loaded from static/index.html. Undo: remove it. */
(function () {
  "use strict";
  if (window.__pulseBmDsbd) return;
  window.__pulseBmDsbd = true;
  var RID = "6297b3ba-db95-41b6-b237-12af98ed21f3", API = "/api/v1/mis/bm-dsbd", ok = null;
  var DS = "bm_dashboard", EXTF = null, EXT_DIMS = { seg: 1, division: 1, sub_div: 1 };
  function on() { return location.pathname.indexOf("/reports/dynamic/" + RID) === 0; }
  function card() {
    var hs = document.querySelectorAll("section.card h3");
    for (var i = 0; i < hs.length; i++) {
      var m = /^B&M DASHBOARD - (DIV|SUB-DIV)$/.exec(hs[i].textContent.trim());
      if (m) return { c: hs[i].closest("section.card"), sub: m[1] === "SUB-DIV" };
    }
    return null;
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
  // the report's slicers (SEG / DIVISION) -> the grid's own slicers, read from the report's data queries
  function sendExtF() {
    if (!on()) return;
    var f = document.querySelector("iframe.bmdsbd-x");
    if (f && f.contentWindow) try { f.contentWindow.postMessage({ type: "sx-extf", filters: EXTF || [] }, location.origin); } catch (e) { /* frame gone */ }
  }
  window.addEventListener("message", function (ev) {
    if (ev.origin === location.origin && ev.data && ev.data.type === "sx-extf-ready" && String(ev.data.api || "").indexOf(API) >= 0) sendExtF();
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
  function run() {
    document.documentElement.classList.toggle("bmdsbd", on());
    if (!on()) return;
    var k = card(); if (!k) return;
    var c = k.c, src = "/mis/bm-dsbd?embed=1" + (k.sub ? "&lv=sub" : "");
    if (ok === null) {
      var no = false; try { no = sessionStorage.getItem("bmdsbd.ok") === "n"; } catch (e) { /* ignore */ }
      if (no) { ok = "n"; return; }
      ok = "?";
      Promise.all([
        fetch("/mis/bm-dsbd", { method: "HEAD", credentials: "same-origin" }).then(function (r) { return /sameorigin/i.test(r.headers.get("x-frame-options") || ""); }),
        fetch(API + "/meta", { credentials: "same-origin" }).then(function (r) { return r.ok; })
      ]).then(function (a) { ok = a[0] && a[1] ? "y" : "n"; done(); }, function () { ok = "n"; done(); });
    }
    if (ok === "n") return;
    if (!c.hasAttribute("data-bmdsbd-row")) c.setAttribute("data-bmdsbd-row", c.style.gridRow || "");
    c.setAttribute("data-bmdsbd", "1");
    var f = c.querySelector("iframe.bmdsbd-x");
    if (f && f.getAttribute("data-src") !== src) { f.remove(); f = null; }   // tab changed inside the same card
    if (!f) {
      f = document.createElement("iframe"); f.className = "bmdsbd-x"; f.src = src; f.setAttribute("data-src", src);
      f.title = "B&M DASHBOARD - Excel grid";
      f.style.cssText = "display:block;width:100%;border:1px solid var(--border,#dde3ea);border-radius:8px;background:#fff;visibility:hidden";
      c.appendChild(f);
      f.addEventListener("load", function () { run(); f.style.visibility = ""; });
    }
    var kids = c.children;
    for (var i = 1; i < kids.length; i++) { var x = kids[i], want = x === f ? "block" : "none"; if (x.style.display !== want) x.style.display = want; }
    fit(c, f);
    var fd = null; try { fd = f.contentDocument; } catch (e) { fd = null; }
    if (fd && fd.head && !fd.getElementById("bmdsbd-in")) {   // inside the frame: no MIS header strip, one-line toolbar
      var sx = fd.createElement("style"); sx.id = "bmdsbd-in";
      sx.textContent = "header.mast{display:none!important}.content{padding:4px 6px 4px!important}" +
        ".side,#pa-root{display:none!important}.app{grid-template-columns:minmax(0,1fr)!important}" +
        ".sx-tb{gap:4px!important;flex-wrap:nowrap!important}.sx-tb .lbl{display:none!important}.sx-tb input[type=search],.sx-tb input[type=text]{width:120px!important;min-width:0!important}" +
        ".sx-tb .btn.sm{padding-left:7px!important;padding-right:7px!important}" +
        "button[title^='Full screen']{display:none!important}";
      fd.head.appendChild(sx);
    }
  }
  function done() {   // check finished: keep the grid, or remove it and show the report's own table again
    if (ok !== "n") { later(); return; }
    try { sessionStorage.setItem("bmdsbd.ok", "n"); } catch (e) { /* ignore */ }
    var cs = document.querySelectorAll("section.card[data-bmdsbd]");
    for (var j = 0; j < cs.length; j++) {
      var c = cs[j], f = c.querySelector("iframe.bmdsbd-x"); if (f) f.remove();
      for (var i = 1; i < c.children.length; i++) c.children[i].style.display = "";
      c.style.gridRow = c.getAttribute("data-bmdsbd-row") || "";
      c.removeAttribute("data-bmdsbd"); c.removeAttribute("data-bmdsbd-row");
    }
  }
  var tmr = null;
  function later() { if (!tmr) tmr = setTimeout(function () { tmr = null; run(); }, 150); }
  new MutationObserver(later).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", later);
  window.addEventListener("resize", later);
  later();
})();
