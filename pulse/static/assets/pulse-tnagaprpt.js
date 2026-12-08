/* pulse-tnagaprpt.js - 01-Dec-2026 Pinku ("separate T&A gap reports on the T&A - GRC PEND PO WISE data, one per gap
   parameter, with the routing rule as the filter"). For each report listed in REPORTS, the table card whose title matches
   shows the T&A GRC PEND Excel grid (/mis/tna-grc-explorer - same columns, Presets, Tree / Detail, Filters, Columns,
   freeze, TOTAL / SUB TOTAL, Excel download) opened on a view with the parameter's rule LOCKED (?rpt=..., see
   stmj-explorer.js tna-grc RPT + P.baseCf). Only when the grid page allows the frame and the viewer can read it (mis.view);
   otherwise the report's own fallback table stays. The frame fills the screen below the card title; no Full screen.
   Loaded from static/index.html: <script defer src="/assets/pulse-tnagaprpt.js?v=..."></script>. Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulseTnaGapRpt) return;
  window.__pulseTnaGapRpt = true;
  // tr13 (02-Dec-2026, Pinku: PARAMETER WISE summary rows link here; a range row opens the report on that range): ?rng=<range>
  // in the report address goes on to the grid frame (&rng=), which opens with DEGREE RANGE = that range
  function rngQ() { var q = new URLSearchParams(location.search), v = q.get("rng"), sd = q.get("std");
    // tr15 (04-Dec-2026): + &std=lt5 / gt10 (INITIAL DELIVERY VS ACTUAL DELIVERY, PARAMETER WISE rows 28 / 29)
    return (v && v.length < 20 ? "&rng=" + encodeURIComponent(v) : "") + (sd && /^(lt5|gt10)$/i.test(sd) ? "&std=" + sd.toLowerCase() : ""); }
  var REPORTS = {
    // #3 DELIVERY DATE OVERDUE - CRNT.DEL-AGING > 1
    "30170ba2-08dd-4748-9816-e6b6871f13d9": { url: "/mis/tna-grc-explorer?embed=1&rpt=overdue", card: /^DELIVERY DATE OVERDUE - PO LINES/i },
    // #4 PO DELIVERY DT REVISED - COUNT - Delivery Count > 1
    "9a9a29c4-3d12-4e1b-84cd-bf4aa538bf98": { url: "/mis/tna-grc-explorer?embed=1&rpt=revised", card: /^PO DELIVERY DT REVISED - PO LINES/i },
    // #19 ASN NOT REQUESTED - QC done, no ASN, > 2 days (STD DEGREE > 2)
    "5bf7edc1-5341-4d44-bb7e-d795f8f2ab00": { url: "/mis/tna-grc-explorer?embed=1&rpt=asnnr", card: /^ASN NOT REQUESTED - PO LINES/i },
    // #20 ASN RECEIVED BUT NOT APPROVED - ASN applied, not approved, > 2 days (STD DEGREE > 1)
    "608f607e-ecb2-43bf-b2f6-9b94d01fe86b": { url: "/mis/tna-grc-explorer?embed=1&rpt=asnra", card: /^ASN RECEIVED BUT NOT APPROVED - PO LINES/i },
    // #21 ASN REJECTED - current status ASN Rejected (STD DEGREE COUNT)
    "6b156773-2cab-4bcd-8dac-e642d7aa65f7": { url: "/mis/tna-grc-explorer?embed=1&rpt=asnrj", card: /^ASN REJECTED - PO LINES/i },
    // #1 PO ACCEPTENCE DELAY - PO DT vs vendor acceptance > 3 days (STD DEGREE > 3) - 02-Dec-2026, DRAFT (Pinku preview, no folder link)
    "5f1258bd-4413-46aa-a6d9-92d3a264c292": { url: "/mis/tna-grc-explorer?embed=1&rpt=poacc", card: /^PO ACCEPTENCE DELAY - PO LINES/i },
    // tr14 (03-Dec-2026): #5-15 process delays - CRNT STAT stage + RTNG AGING > STD (stmj-explorer.js tna-grc STG)
    "ac20a5fb-64c3-4566-a8a4-502ada7cddb9": { url: "/mis/tna-grc-explorer?embed=1&rpt=fabbook", card: /^FABRIC BOOKING - PO LINES/i },
    "bc4bd1f4-1f12-468c-a179-9fbab8daf379": { url: "/mis/tna-grc-explorer?embed=1&rpt=fabin", card: /^FABRIC IN-HOUSE - PO LINES/i },
    "8f9ddd41-17bf-49c2-98b1-6e97d0e49a16": { url: "/mis/tna-grc-explorer?embed=1&rpt=ppappr", card: /^PP SAMPLE APPROVAL - PO LINES/i },
    "89caf6a5-3287-43d2-bce7-a6b976e1bc6b": { url: "/mis/tna-grc-explorer?embed=1&rpt=cutting", card: /^CUTTING START - PO LINES/i },
    "f32e847f-73b1-4991-b9e3-ef6030bce5d2": { url: "/mis/tna-grc-explorer?embed=1&rpt=stitch", card: /^STITCHING START - PO LINES/i },
    "8eb6bb59-05b4-493c-b92d-4fa5fa6c6817": { url: "/mis/tna-grc-explorer?embed=1&rpt=vadd", card: /^WASHING \/ VALUE ADDITION - PO LINES/i },
    "d369ceba-b99d-42ac-93c8-eb4d2ecbba11": { url: "/mis/tna-grc-explorer?embed=1&rpt=finish", card: /^FINISHING - PO LINES/i },
    "355ffa06-e86d-4ca0-97c0-0e72f55a89e7": { url: "/mis/tna-grc-explorer?embed=1&rpt=qcinsp", card: /^QC INSPECTION - PO LINES/i },
    "e46f1719-d6c1-415d-9519-d5a605797f52": { url: "/mis/tna-grc-explorer?embed=1&rpt=packing", card: /^PACKING \/ LABEL & BARCODE APPROVAL - PO LINES/i },
    "076850bf-f2c5-4c14-ba8d-30ab62bb8d8e": { url: "/mis/tna-grc-explorer?embed=1&rpt=dispatch", card: /^DISPATCH - PO LINES/i },
    "3c16fbf4-6455-4a56-8f3f-647553605838": { url: "/mis/tna-grc-explorer?embed=1&rpt=dcdel", card: /^DC DELIVERY - PO LINES/i },
    // tr15 (04-Dec-2026): #28 / #29 INITIAL DELIVERY VS ACTUAL DELIVERY (INT DEL DT - EX FACTORY DEL DT < 5 or > 10 days)
    "47296f9c-2eaa-450e-a87e-cbee62c9824f": { url: "/mis/tna-grc-explorer?embed=1&rpt=intdel", card: /^INITIAL DELIVERY VS ACTUAL DELIVERY - PO LINES/i }
  };
  // tr8 (02-Dec-2026, Pinku: "on reload the report shows the OLD UI first"): the report draws its own fallback table
  // (~0.3 s) before the two server checks below finish (~0.8 s, longer when V2Pulse is busy). Now:
  //  - html.tgr-wait is set at once on these reports: the fallback table is hidden (CSS) and "Loading Excel grid…" shows
  //  - the check result is remembered in this browser (localStorage, 12 h): later reloads start the grid frame at once
  //    and re-check in the background; if the grid is not allowed / not readable, the class goes and the table shows.
  var OKKEY = "pulse.tnagaprpt.ok", OKTTL = 12 * 3600 * 1000;
  function okSaved() { try { var v = JSON.parse(localStorage.getItem(OKKEY) || "null"); return v && Date.now() - v.at < OKTTL ? v.ok : null; } catch (e) { return null; } }
  function okSave(v) { try { localStorage.setItem(OKKEY, JSON.stringify({ ok: v, at: Date.now() })); } catch (e) { /* private window */ } }
  var ok = okSaved() === "y" ? "y" : null, checked = false;
  if (!document.getElementById("tnagaprpt-css")) {
    var cs = document.createElement("style"); cs.id = "tnagaprpt-css";
    cs.textContent =
      "html.tgr-wait main section.card:has(table):not([data-tnagaprpt])>:not(:first-child){visibility:hidden!important}" +
      "html.tgr-wait main section.card:has(table):not([data-tnagaprpt]){position:relative}" +
      "html.tgr-wait main section.card:has(table):not([data-tnagaprpt])::after{content:'Loading Excel grid...';position:absolute;left:50%;top:120px;" +
      "transform:translateX(-50%);color:var(--text-3,#6b7280);font-size:13px}" +
      "section.card[data-tnagaprpt]>:not(:first-child):not(iframe.tnagaprpt-x){display:none!important}";
    (document.head || document.documentElement).appendChild(cs);
  }
  function wait(on) { document.documentElement.classList.toggle("tgr-wait", !!on); }
  function check() {
    if (checked) return; checked = true;
    Promise.all([
      fetch("/mis/tna-grc-explorer", { credentials: "same-origin" }).then(function (r) { return /sameorigin/i.test(r.headers.get("x-frame-options") || ""); }),
      fetch("/api/v1/mis/tna-grc-explorer/meta", { credentials: "same-origin" }).then(function (r) { return r.ok; })
    ]).then(function (a) { var v = a[0] && a[1] ? "y" : "n"; okSave(v); ok = v; later(); }, function () { ok = ok === "y" ? "y" : "n"; later(); });
  }
  function cur() { var m = /^\/reports\/dynamic\/([0-9a-f-]{36})/.exec(location.pathname); return m && REPORTS[m[1]] ? REPORTS[m[1]] : null; }
  function card(cfg) {
    var hs = document.querySelectorAll("section.card h3");
    for (var i = 0; i < hs.length; i++) if (cfg.card.test(hs[i].textContent.trim())) return hs[i].closest("section.card");
    return document.querySelector("section.card[data-tnagaprpt]");
  }
  function fit(c, f) {
    var top = f.getBoundingClientRect().top - c.getBoundingClientRect().top;
    // tr4 (01-Dec-2026, Pinku: "keep the filters on scroll, vertical and horizontal"): the grid box fills the WHOLE screen
    // under V2Pulse's top bar (tr3 made it 1.25 x the screen - then the page scroll pushed the toolbar / Filters off the
    // top). On opening, the page scrolls once so the box sits right under the top bar; after that only the rows scroll
    // (inside the grid: headings, TOTAL / SUB TOTAL / filter row and frozen columns stay), the Filters always show.
    var h = Math.max(420, window.innerHeight - 64);
    if (!c.__tnagapTop && f.getBoundingClientRect().height > 50) {
      c.__tnagapTop = true;
      var y = f.getBoundingClientRect().top + window.scrollY - 60;
      if (y > 0) window.scrollTo({ top: y, behavior: "auto" });
    }
    var padB = parseFloat(getComputedStyle(c).paddingBottom) || 0;
    var n = Math.max(4, Math.ceil((top + h + padB + 12) / 68)), want = "span " + n;
    var start = getComputedStyle(c).gridRowStart, val = (/^\d+$/.test(String(start).trim()) ? start + " / " : "") + want;
    if (c.style.gridRow !== val) c.style.gridRow = val;
    var fill = h; if (f.style.height !== fill + "px") f.style.height = fill + "px";   // tr4: exactly the screen-fitting height
  }
  function run() {
    var cfg = cur();
    if (!cfg) { wait(false); return; }
    check();
    if (ok === "n") {   // grid not available for this viewer: give the report's own table back
      wait(false);
      var oc = document.querySelector("section.card[data-tnagaprpt]");
      if (oc) { oc.removeAttribute("data-tnagaprpt"); var of = oc.querySelector("iframe.tnagaprpt-x"); if (of) of.remove(); }
      return;
    }
    wait(true);
    var c = card(cfg); if (!c) return;
    if (ok !== "y") return;
    c.setAttribute("data-tnagaprpt", "1");
    var f = c.querySelector("iframe.tnagaprpt-x");
    if (!f) {
      f = document.createElement("iframe"); f.className = "tnagaprpt-x"; f.src = cfg.url + rngQ(); f.title = "T&A gap report - Excel grid";
      f.style.cssText = "display:block;width:100%;border:1px solid var(--border,#dde3ea);border-radius:8px;background:#fff";
      c.appendChild(f);
      f.addEventListener("load", function () { later(); });
      // tr9 (02-Dec-2026): the grid page's own left menu / top strip showed while it loaded (its scripts hide them only
      // once they run) - put the frame rules in as soon as the grid page's <head> exists, polling for up to 15 s
      var t0 = Date.now(), iv = setInterval(function () {
        var d = null; try { d = f.contentDocument; } catch (e) { d = null; }
        if (d && /\/mis\//.test(d.URL || "") && d.head) { frameCss(d); clearInterval(iv); }
        else if (Date.now() - t0 > 15000) clearInterval(iv);
      }, 25);
    }
    var kids = c.children;   // keep the card title, hide the fallback table
    for (var i = 1; i < kids.length; i++) { var k = kids[i], want = k === f ? "block" : "none"; if (k.style.display !== want) k.style.display = want; }
    var dl = c.firstElementChild && c.firstElementChild.querySelector("button"); if (dl && dl.style.display !== "none") dl.style.display = "none";
    fit(c, f);
    var fd = null; try { fd = f.contentDocument; } catch (e) { fd = null; }
    if (fd) frameCss(fd);
  }
  function frameCss(fd) {
    if (fd && fd.head && !fd.getElementById("tnagaprpt-in")) {   // inside the frame: no MIS menu / header strip, one-line toolbar, no Full screen
      var sx = fd.createElement("style"); sx.id = "tnagaprpt-in";
      sx.textContent = ".side,.mast-top,#pa-root{display:none!important}.app{grid-template-columns:minmax(0,1fr)!important}" +
        "header.mast{display:none!important}.content{padding:4px 6px 4px!important}" +
        ".sx-tb{gap:4px!important;flex-wrap:nowrap!important}.sx-tb .lbl{display:none!important}.sx-tb input[type=search],.sx-tb input[type=text]{width:120px!important;min-width:0!important}" +
        ".sx-tb .btn.sm{padding-left:7px!important;padding-right:7px!important}button[title^='Full screen']{display:none!important}" +
        // tr11 (02-Dec-2026, Pinku: "why the popup at the bottom"): the grid's messages (saved / reset / removed...) sat at the
        // frame's bottom-right, which is usually below the screen in the report - now top centre, under the toolbar
        ".toasts{top:44px!important;bottom:auto!important;right:auto!important;left:50%!important;transform:translateX(-50%)!important;align-items:center}";
      fd.head.appendChild(sx);
    }
  }
  // tr10 (02-Dec-2026): run at most every 150 ms but never starve - the old debounce kept restarting while the report was
  // still drawing, so the fallback table stayed on screen until the drawing stopped. The fallback is hidden at once.
  var tmr = null;
  function later() { if (tmr) return; tmr = setTimeout(function () { tmr = null; run(); }, 150); }
  if (cur() && ok !== "n") wait(true);
  new MutationObserver(later).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", later);
  window.addEventListener("resize", later);
  later();
})();
