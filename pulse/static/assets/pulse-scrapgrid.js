/* pulse-scrapgrid.js - 02-Dec-2026 Pinku ("AUDIT SCRAP SALE REPORT in Excel format", chose "Excel grid like T&A GRC").
   Only on the dynamic report a60d93aa (AUDIT SCRAP SALE REPORT - Detailed), tab "Bill detail (Excel)": the card
   "SALES CONSILDATE: one row per bill x article ..." shows the MIS Excel grid /mis/audit-scrap-sale (Excel column names,
   Excel filter row under TOTAL / SUB TOTAL, sort, frozen DATE / ST_CD, Columns, Excel download) in a frame.
   Only when the server allows the frame (web.py) AND the viewer can read the grid (mis.view); otherwise the report's own
   table stays. Loaded from static/index.html: <script defer src="/assets/pulse-scrapgrid.js?v=..."></script>.
   Undo: rollback_pulse_scrapgrid.ps1. Source: Desktop\reports\pulse-scrapgrid.js */
(function () {
  "use strict";
  if (window.__pulseScrapGrid) return;
  window.__pulseScrapGrid = true;
  var RID = "a60d93aa-f656-414e-a553-21c2b32d8780", URL_ = "/mis/audit-scrap-sale?embed=1", ok = null;
  function on() { return location.pathname.indexOf("/reports/dynamic/" + RID) === 0; }
  function card() {
    var hs = document.querySelectorAll("section.card h3");
    for (var i = 0; i < hs.length; i++) if (/^SALES CONSILDATE/i.test(hs[i].textContent.trim())) return hs[i].closest("section.card");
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
  function run() {
    if (!on()) return;
    var c = card(); if (!c) return;
    if (ok === null) {
      ok = "?";
      Promise.all([
        fetch("/mis/audit-scrap-sale", { method: "HEAD", credentials: "same-origin" }).then(function (r) { return /sameorigin/i.test(r.headers.get("x-frame-options") || ""); }),
        fetch("/api/v1/mis/audit-scrap-sale/meta", { credentials: "same-origin" }).then(function (r) { return r.ok; })
      ]).then(function (a) { ok = a[0] && a[1] ? "y" : "n"; later(); }, function () { ok = "n"; });
      return;
    }
    if (ok !== "y") return;
    c.setAttribute("data-scrapgrid", "1");
    var f = c.querySelector("iframe.scrapgrid-x");
    if (!f) {
      f = document.createElement("iframe"); f.className = "scrapgrid-x"; f.src = URL_; f.title = "SALES CONSILDATE - Excel grid";
      f.style.cssText = "display:block;width:100%;border:1px solid var(--border,#dde3ea);border-radius:8px;background:#fff";
      c.appendChild(f);
      f.addEventListener("load", function () { later(); });
    }
    var kids = c.children;   // header stays; the report's own table is hidden behind the grid
    for (var i = 1; i < kids.length; i++) { var k = kids[i], want = k === f ? "block" : "none"; if (k.style.display !== want) k.style.display = want; }
    var hb = c.firstElementChild ? c.firstElementChild.querySelectorAll("button") : [];
    for (var j = 0; j < hb.length; j++) {   // the old table's Columns / CSV buttons do not apply to the grid (it has its own)
      if (/Columns|Download this visual/i.test(hb[j].title || hb[j].textContent) && hb[j].style.display !== "none") hb[j].style.display = "none";
    }
    fit(c, f);
    var fd = null; try { fd = f.contentDocument; } catch (e) { fd = null; }
    if (fd && fd.head && !fd.getElementById("scrapgrid-in")) {   // inside the frame: no MIS header strip, one-line toolbar
      var sx = fd.createElement("style"); sx.id = "scrapgrid-in";
      sx.textContent = "header.mast{display:none!important}.content{padding:4px 6px 4px!important}" +
        ".sx-tb{gap:4px!important;flex-wrap:nowrap!important}.sx-tb .lbl{display:none!important}.sx-tb input[type=search],.sx-tb input[type=text]{width:120px!important;min-width:0!important}" +
        ".sx-tb .btn.sm{padding-left:7px!important;padding-right:7px!important}";
      fd.head.appendChild(sx);
    }
  }
  var tmr = null;
  function later() { clearTimeout(tmr); tmr = setTimeout(run, 150); }
  new MutationObserver(later).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", later);
  window.addEventListener("resize", later);
  later();
})();
