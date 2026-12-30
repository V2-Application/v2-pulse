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
    // 21-Dec-2026 (V65022: "delete all this report"): the old T&A GAP reports were deleted from V2Pulse; their entries removed here (+ 5 more the same day: PO DEL OVERAGING, PO DELIVERY DATE EXT., PO RAISED WITH DEL AGEING, VEND PO CONF PENDING, PO DELIVERY DT REVISED).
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
    "47296f9c-2eaa-450e-a87e-cbee62c9824f": { url: "/mis/tna-grc-explorer?embed=1&rpt=intdel", card: /^INITIAL DELIVERY VS ACTUAL DELIVERY - PO LINES/i },
    // tr27 (08-Dec-2026, Pinku: "same theme, same functionality on these reports"): the T&A GAP (P1) reports - first tab's
    // table card -> the grid view with that report's own rule (server P1_GAPS, mis_tna_grc_explorer.py). need = the grid
    // level that rule needs: until the V2Pulse restart brings it, the report keeps its own table (no wrong lines)
    // tr29 (18-Dec-2026, B&M > T&A > PP): PP RECEIVE AT V2 > 02 DAYS (server P1_GAPS "PR"; tr31: renamed from ... ABOVE 02 DAYS)
    "b6afeb88-290c-4b2d-8d9a-810b59c47519": { url: "/mis/tna-grc-explorer?embed=1&rpt=pprcv2d", card: /^PP RECEIVE AT V2 > 02 DAYS$/i, page: 0, need: "PR_STD" },
    // tr30 (18-Dec-2026, B&M > T&A > PP): PP APPROVAL DONE > 1 DAY (server P1_GAPS "AP")
    "a0b99176-aebe-4838-a822-77a380fe5901": { url: "/mis/tna-grc-explorer?embed=1&rpt=ppappr1d", card: /^PP APPROVAL DONE > 1 DAY$/i, page: 0, need: "AP_STD" },
    // tr32 (18-Dec-2026, B&M > T&A > PP): PP REJECTED > 1 DAYS (server P1_GAPS "RJ")
    "41e11f23-d944-43c1-a04b-a60ed7e0c75c": { url: "/mis/tna-grc-explorer?embed=1&rpt=pprej1d", card: /^PP REJECTED > 1 DAYS$/i, page: 0, need: "RJ_STD" },
    // tr33 (18-Dec-2026, B&M > T&A > PP): PP DISPATCH BY V2 > 03 DAYS (server P1_GAPS "DS")
    "e69273c5-22ef-4eea-976a-c80ed1362f36": { url: "/mis/tna-grc-explorer?embed=1&rpt=ppdisp3d", card: /^PP DISPATCH BY V2 > 03 DAYS$/i, page: 0, need: "DS_STD" },
    // tr34 (21-Dec-2026, B&M > T&A > ASN): ASN APPLY > 1 DAYS BUT ASN NOT APPROVED (server P1_GAPS "AA")
    "f85138e1-49fe-49d6-839a-76d61894cfb0": { url: "/mis/tna-grc-explorer?embed=1&rpt=asnapply1d", card: /^ASN APPLY > 1 DAYS BUT ASN NOT APPROVED$/i, page: 0, need: "AA_STD" },
    // tr35 (21-Dec-2026, B&M > T&A > ASN): ASN APPROVED > 2 DAYS BUT GOODS NOT IN TRANSIT (server P1_GAPS "AV")
    "4ba49b92-a27a-401b-bf38-716f043ff5eb": { url: "/mis/tna-grc-explorer?embed=1&rpt=asnappr2d", card: /^ASN APPROVED > 2 DAYS BUT GOODS NOT IN TRANSIT$/i, page: 0, need: "AV_STD" },
    // tr36 (21-Dec-2026, B&M > T&A > ASN): ASN ON HOLD > 2 DAYS (server P1_GAPS "AH")
    "926dfa83-3753-48b6-a6fa-0e5f7d901f1c": { url: "/mis/tna-grc-explorer?embed=1&rpt=asnhold2d", card: /^ASN ON HOLD > 2 DAYS$/i, page: 0, need: "AH_STD" },
    // tr37 (21-Dec-2026, B&M > T&A > ASN): ASN REJECTED > 2 DAYS (server P1_GAPS "AX")
    "4c2ea5bb-810a-406b-91d0-73e16b448cb6": { url: "/mis/tna-grc-explorer?embed=1&rpt=asnrej2d", card: /^ASN REJECTED > 2 DAYS$/i, page: 0, need: "AX_STD" },
    // tr38 (21-Dec-2026, B&M > T&A > QC): RFQC > 2 DAYS BUT GOODS NOT QC (server P1_GAPS "RQ")
    "ce9c0f16-6477-4ed1-8e6e-3f39b6be519b": { url: "/mis/tna-grc-explorer?embed=1&rpt=rfqc2d", card: /^RFQC > 2 DAYS BUT GOODS NOT QC$/i, page: 0, need: "RQ_STD" },
    // tr39 (21-Dec-2026, B&M > T&A > QC): QC DONE > 1 DAYS BUT ASN NOT APPLY (server P1_GAPS "QD")
    "94855a42-2657-4e24-be39-b7425c60fa5c": { url: "/mis/tna-grc-explorer?embed=1&rpt=qcdone1d", card: /^QC DONE > 1 DAYS BUT ASN NOT APPLY$/i, page: 0, need: "QD_STD" },
    // tr40 (21-Dec-2026, B&M > T&A > SCM): GOODS IN TRANSIT > 4 DAYS BUT GOODS NOT RECEIVED (server P1_GAPS "IT")
    "380fe69e-cffa-4253-94e7-28c6b16e4f9c": { url: "/mis/tna-grc-explorer?embed=1&rpt=transit4d", card: /^GOODS IN TRANSIT > 4 DAYS BUT GOODS NOT RECEIVED$/i, page: 0, need: "IT_STD" },
    // tr41 (21-Dec-2026, B&M > T&A > SCM): GATE ENTRY > 2 DAYS BUT GOODS NOT GRC (server P1_GAPS "GG")
    "41a3352e-c24b-4f16-82be-a8b4520464ab": { url: "/mis/tna-grc-explorer?embed=1&rpt=gategrc2d", card: /^GATE ENTRY > 2 DAYS BUT GOODS NOT GRC$/i, page: 0, need: "GG_STD" },
    // tr44 (21-Dec-2026, B&M > T&A): PO CREATED > 1 DAYS (server P1_GAPS "PC")
    "281d2df0-d9bd-41e1-8da6-c1934f27c4d7": { url: "/mis/tna-grc-explorer?embed=1&rpt=pocr1d", card: /^PO CREATED > 1 DAYS$/i, page: 0, need: "PC_STD" },
    // tr45 (21-Dec-2026, B&M > T&A): FABRIC ORDER > 45 DAYS (server P1_GAPS "FO")
    "5c264847-9faf-4520-92b5-c870b7ce3ffc": { url: "/mis/tna-grc-explorer?embed=1&rpt=faborder45d", card: /^FABRIC ORDER > 45 DAYS$/i, page: 0, need: "FO_STD" },
    // tr46 (21-Dec-2026, B&M > T&A): FABRIC RECEIVED > 3 DAYS (server P1_GAPS "FR")
    "7cb4aa3a-c68a-4714-a4c0-6f211003029b": { url: "/mis/tna-grc-explorer?embed=1&rpt=fabrcv3d", card: /^FABRIC RECEIVED > 3 DAYS$/i, page: 0, need: "FR_STD" },
    // tr47 (22-Dec-2026, B&M > T&A): CUTTING > 4 DAYS (server P1_GAPS "CT")
    "9138fd7d-2a94-4977-92d1-707cd2ffb80f": { url: "/mis/tna-grc-explorer?embed=1&rpt=cut4d", card: /^CUTTING > 4 DAYS$/i, page: 0, need: "CT_STD" },
    // tr48 (22-Dec-2026, B&M > T&A): STITCHING > 20 DAYS (server P1_GAPS "SD")
    "cfdd57ae-322c-4ff4-bde6-588482364e79": { url: "/mis/tna-grc-explorer?embed=1&rpt=stitch20d", card: /^STITCHING > 20 DAYS$/i, page: 0, need: "SD_STD" },
    // 22-Dec-2026: PRINTING > 4 DAYS (B&M > T&A)
    "c8d4d4cd-4bc8-4869-a15b-9951a60dcad5": { url: "/mis/tna-grc-explorer?embed=1&rpt=print4d", card: /^PRINTING > 4 DAYS$/i, page: 0, need: "PT_STD" },
    // 22-Dec-2026: EMBROIDERY > 4 DAYS (B&M > T&A)
    "e95e8f6c-df77-44be-990c-5c0cab7d3f3c": { url: "/mis/tna-grc-explorer?embed=1&rpt=emb4d", card: /^EMBROIDERY > 4 DAYS$/i, page: 0, need: "EM_STD" },
    // 22-Dec-2026: VALUE ADDITION > 4 DAYS (B&M > T&A)
    "3fb598e1-acd3-441b-90a7-4a237c49d646": { url: "/mis/tna-grc-explorer?embed=1&rpt=valadd4d", card: /^VALUE ADDITION > 4 DAYS$/i, page: 0, need: "VL_STD" },
    // 23-Dec-2026: FINISHING > 5 DAYS (B&M > T&A)
    "33130bcc-a134-4acd-8bd5-5ecfa8a3737e": { url: "/mis/tna-grc-explorer?embed=1&rpt=fin5d", card: /^FINISHING > 5 DAYS$/i, page: 0, need: "FG_STD" },
    // 23-Dec-2026: BARCODING > 1 DAYS (B&M > T&A)
    "ed2a302c-2e29-4eb9-b03b-89352f59312f": { url: "/mis/tna-grc-explorer?embed=1&rpt=bar1d", card: /^BARCODING > 1 DAYS$/i, page: 0, need: "BC_STD" },
    // 23-Dec-2026: PO DEL EXT MORE THAN 3 TIMES (B&M > T&A)
    "36f4a206-99a8-4475-8e6d-fa44f203ce31": { url: "/mis/tna-grc-explorer?embed=1&rpt=delext3t", card: /^PO DEL EXT MORE THAN 3 TIMES$/i, page: 0, need: "DE_STD" },
    // 23-Dec-2026: PO DELIVERY OVER AGING > 1 DAYS (B&M > T&A)
    "764025ce-0a4d-48d0-95d6-f706ca06e036": { url: "/mis/tna-grc-explorer?embed=1&rpt=delovr1d", card: /^PO DELIVERY OVER AGING > 1 DAYS$/i, page: 0, need: "DV_STD" }
  };
  // tr8 (02-Dec-2026, Pinku: "on reload the report shows the OLD UI first"): the report draws its own fallback table
  // (~0.3 s) before the two server checks below finish (~0.8 s, longer when V2Pulse is busy). Now:
  //  - html.tgr-wait is set at once on these reports: the fallback table is hidden (CSS) and "Loading Excel grid…" shows
  //  - the check result is remembered in this browser (localStorage, 12 h): later reloads start the grid frame at once
  //    and re-check in the background; if the grid is not allowed / not readable, the class goes and the table shows.
  var OKKEY = "pulse.tnagaprpt.ok", OKTTL = 12 * 3600 * 1000;
  // tr18 (08-Dec-2026): REPORTS entries with pv show the grid only to preview viewers (name from /api/v1/me, cached in
  // localStorage like pulse-tnagap.js), entries with page only on that report tab (?page=N; no ?page = tab 0)
  var PV_ALL = true, PV_RE = /pinku/i, MEKEY = "pulse.me.name";   // 08-Dec-2026 Pinku: "make it visible every user" -> everyone
  function meName() { try { return localStorage.getItem(MEKEY); } catch (e) { return null; } }
  if (meName() === null) fetch("/api/v1/me", { credentials: "include" }).then(function (r) { return r.json(); })
    .then(function (j) { try { localStorage.setItem(MEKEY, String((j && j.user && j.user.display_name) || "")); } catch (e) { /* private window */ } later(); }, function () { /* next load */ });
  function pageNo() { var v = new URLSearchParams(location.search).get("page"); return v && /^\d+$/.test(v) ? +v : 0; }
  function okSaved() { try { var v = JSON.parse(localStorage.getItem(OKKEY) || "null"); return v && Date.now() - v.at < OKTTL ? v.ok : null; } catch (e) { return null; } }
  function okSave(v) { try { localStorage.setItem(OKKEY, JSON.stringify({ ok: v, at: Date.now() })); } catch (e) { /* private window */ } }
  var ok = okSaved() === "y" ? "y" : null, checked = false;
  // tr27: the grid's filter levels (from /meta), so an entry with need waits for its level (null = not read yet)
  var LVS = null;
  if (!document.getElementById("tnagaprpt-css")) {
    var cs = document.createElement("style"); cs.id = "tnagaprpt-css";
    cs.textContent =
      "html.tgr-wait main section.card:has(table):not([data-tnagaprpt])>:not(:first-child){visibility:hidden!important}" +
      "html.tgr-wait main section.card:has(table):not([data-tnagaprpt]){position:relative}" +
      "html.tgr-wait main section.card:has(table):not([data-tnagaprpt])::after{content:'Loading Excel grid...';position:absolute;left:50%;top:120px;" +
      "transform:translateX(-50%);color:var(--text-3,#6b7280);font-size:13px}" +
      "section.card[data-tnagaprpt]>:not(:first-child):not(iframe.tnagaprpt-x){display:none!important}" +
      // tr23 (08-Dec-2026, preview): one thin box around the grid - card padding 6 px, no frame border
      "html.tgr-pv section.card[data-tnagaprpt]{padding:6px 6px 4px!important}html.tgr-pv section.card[data-tnagaprpt]>header{margin-bottom:4px!important}" +
      "html.tgr-pv iframe.tnagaprpt-x{border:0!important;border-radius:0!important}" +
      // tr25: the card hugs the grid (the report's 56 px row grid rounded it up: ~48 px of empty white under the grid)
      "html.tgr-pv section.card[data-tnagaprpt]{align-self:start!important;height:auto!important}";
    (document.head || document.documentElement).appendChild(cs);
  }
  function wait(on) { document.documentElement.classList.toggle("tgr-wait", !!on); }
  function check() {
    if (checked) return; checked = true;
    Promise.all([
      fetch("/mis/tna-grc-explorer", { credentials: "same-origin" }).then(function (r) { return /sameorigin/i.test(r.headers.get("x-frame-options") || ""); }),
      fetch("/api/v1/mis/tna-grc-explorer/meta", { credentials: "same-origin" }).then(function (r) {
        if (!r.ok) { LVS = {}; return false; }
        return r.json().then(function (j) { var o = {}; ((j && j.levels) || []).forEach(function (l) { if (l && l.key) o[l.key] = 1; }); LVS = o; return true; },
          function () { LVS = {}; return true; });
      })
    ]).then(function (a) { var v = a[0] && a[1] ? "y" : "n"; okSave(v); ok = v; later(); }, function () { ok = ok === "y" ? "y" : "n"; later(); });
  }
  function cur() {
    var m = /^\/reports\/dynamic\/([0-9a-f-]{36})/.exec(location.pathname), c = m && REPORTS[m[1]];
    if (!c) return null;
    if (c.pv && !PV_ALL && !PV_RE.test(meName() || "")) return null;   // tr18: preview viewers only
    if (c.page != null && pageNo() !== c.page) return null;             // tr18: that report tab only
    if (c.need) { if (!LVS) { check(); return null; } if (!LVS[c.need]) return null; }   // tr27: the grid has this view's rule
    return c;
  }
  function undo() {   // tr18: other tab / not a preview viewer - a grid card gets its own table back
    var oc = document.querySelector("section.card[data-tnagaprpt]"); if (!oc) return;
    oc.removeAttribute("data-tnagaprpt"); oc.style.gridRow = ""; oc.__tnagapTop = false; oc.__tnagapAt = 0;
    var of = oc.querySelector("iframe.tnagaprpt-x"); if (of) of.remove();
    for (var i = 1; i < oc.children.length; i++) oc.children[i].style.display = "";
    var dl = oc.firstElementChild && oc.firstElementChild.querySelector("button"); if (dl) dl.style.display = "";
  }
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
    // tr19 (08-Dec-2026): on a reload the browser put back the old page scroll AFTER this one-time alignment, so the toolbar
    // sat above the screen - for preview viewers the page does not restore its scroll and the alignment repeats for 3 s
    var pv19 = PV_ALL || PV_RE.test(meName() || "");
    if (pv19 && "scrollRestoration" in history && history.scrollRestoration !== "manual") history.scrollRestoration = "manual";
    // tr28 (09-Dec-2026, Pinku: "why does it directly show the report section - show the starting point"): the one-time
    // scroll that put the grid under the top bar (tr4 / tr19) is gone - a T&A gap report opens at the TOP (filters, tiles,
    // chart); the grid keeps its screen-fitting height below them. (scrollRestoration manual above = a reload starts at the top.)
    var padB = parseFloat(getComputedStyle(c).paddingBottom) || 0;
    // tr25: preview - round the row count DOWN (the card hugs the grid with align-self:start, so no empty band under it)
    var pv25 = PV_ALL || PV_RE.test(meName() || "");
    var n = Math.max(4, (pv25 ? Math.floor : Math.ceil)((top + h + padB + 12) / 68)), want = "span " + n;
    var start = getComputedStyle(c).gridRowStart, val = (/^\d+$/.test(String(start).trim()) ? start + " / " : "") + want;
    if (c.style.gridRow !== val) c.style.gridRow = val;
    var fill = h; if (f.style.height !== fill + "px") f.style.height = fill + "px";   // tr4: exactly the screen-fitting height
  }
  function run() {
    var cfg = cur();
    document.documentElement.classList.toggle("tgr-pv", !!cfg && (PV_ALL || PV_RE.test(meName() || "")));
    if (!cfg) { wait(false); undo(); return; }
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
    hbPos();
  }
  // tr22 (08-Dec-2026, Pinku: "why not show horizontal scrolling" - page scrolled so the frame bottom was below the window):
  // the pinned bar sits at the frame bottom OR the window bottom, whichever is higher (--tgr-hb = frame part below the window)
  function hbPos() {
    var f = document.querySelector("iframe.tnagaprpt-x"); if (!f) return;
    var fd = null; try { fd = f.contentDocument; } catch (e) { fd = null; } if (!fd || !fd.documentElement) return;
    var r = f.getBoundingClientRect(), below = Math.max(0, Math.min(r.bottom - window.innerHeight, r.height - 60));
    var v = Math.round(below) + "px"; if (fd.documentElement.style.getPropertyValue("--tgr-hb") !== v) fd.documentElement.style.setProperty("--tgr-hb", v);
    fd.documentElement.classList.toggle("tgr-hbfix", below > 2);   // tr23: in the grid normally, on the window bottom when cut off
  }
  window.addEventListener("scroll", hbPos, { passive: true }); window.addEventListener("resize", hbPos);
  function frameCss(fd) {
    if (fd && fd.head && !fd.getElementById("tnagaprpt-in")) {   // inside the frame: no MIS menu / header strip, one-line toolbar, no Full screen
      var sx = fd.createElement("style"); sx.id = "tnagaprpt-in";
      sx.textContent = ".side,.mast-top,#pa-root{display:none!important}.app{grid-template-columns:minmax(0,1fr)!important}" +
        "header.mast{display:none!important}.content{padding:4px 6px 4px!important}" +
        ".sx-tb{gap:4px!important;flex-wrap:nowrap!important}.sx-tb .lbl{display:none!important}.sx-tb input[type=search],.sx-tb input[type=text]{width:120px!important;min-width:0!important}" +
        ".sx-tb .btn.sm{padding-left:7px!important;padding-right:7px!important}button[title^='Full screen']{display:none!important}" +
        // tr11 (02-Dec-2026, Pinku: "why the popup at the bottom"): the grid's messages (saved / reset / removed...) sat at the
        // frame's bottom-right, which is usually below the screen in the report - now top centre, under the toolbar
        // tr24 (09-Dec-2026, Pinku picture: "this msg show bottom right" - top centre covered the Drill path bar): bottom-right
        // of the part of the grid on screen; --tgr-hb (hbPos) = frame part below the window, +24 px clears the pinned scroll bar,
        // right 44 px clears V2Pulse's round assistant button
        ".toasts{top:auto!important;bottom:calc(var(--tgr-hb,0px) + 24px)!important;right:44px!important;left:auto!important;transform:none!important;align-items:flex-end}";
      fd.head.appendChild(sx);
    }
    // tr19 (08-Dec-2026, Pinku: "top filters and horizontal / vertical scroll bars always show"): at the first / last row the
    // mouse wheel went on to scroll the REPORT page, so the toolbar + Filters left the top (or the horizontal bar went below
    // the screen) - most on ASN ON HOLD, where tiles + chart sit above the grid. The wheel now stays inside the grid.
    // PREVIEW (same gate as pv entries)
    if (fd && fd.head && !fd.getElementById("tnagaprpt-osb") && (PV_ALL || PV_RE.test(meName() || ""))) {
      var so = fd.createElement("style"); so.id = "tnagaprpt-osb";
      so.textContent = "html,body,.sx-wrap{overscroll-behavior:contain!important}" +
        // tr20 / tr22 / tr23 (08-Dec-2026, Pinku: "horizontal scrolling at the bottom", "better UI to show the report, on the
        // window with horizontal"): the pinned horizontal bar sits right under the rows (part of the grid); only when the frame's
        // bottom is below the window it is fixed to the window bottom (html.tgr-hbfix + --tgr-hb, see hbPos). One thin box:
        // no page padding / extra borders inside the frame, compact page-number line
        ".sx-hbar{height:14px!important;z-index:40!important;border-top:1px solid #cbd5e1}" +
        "html.tgr-hbfix .sx-hbar{position:fixed!important;left:2px!important;right:2px!important;bottom:var(--tgr-hb,0px)!important;box-shadow:0 -2px 6px rgba(15,23,42,.10)}" +
        // tr25 (08-Dec-2026, Pinku picture "does not show this space"): beats html.mis-embed .content (8px 10px 16px)
        "html[class] body main.content.content{padding:2px 2px 0!important;gap:4px!important}" +
        ".sx-foot{padding:2px 8px!important;min-height:0!important;font-size:11px!important;line-height:1.2!important}" +
        ".sx-foot .sx-pg .btn,.sx-foot .sx-pg input{height:22px!important;min-height:0!important;padding-top:0!important;padding-bottom:0!important;font-size:11px!important}";
      fd.head.appendChild(so);
    }
    // tr20 (08-Dec-2026, Pinku: "cursor on the top filters, moving top / bottom is not working"): the wheel over the toolbar,
    // Filters, drill path or headings strip scrolls the grid rows (sideways with Shift / touchpad); a list or box that can
    // scroll itself (filter dropdowns, menus) keeps the wheel. PREVIEW like tr19
    if (fd && !fd.__tgrWheel && (PV_ALL || PV_RE.test(meName() || ""))) {
      fd.__tgrWheel = true;
      // tr21 (08-Dec-2026, Pinku: "when the scrolling is finished, why does it not move top and bottom"): the grid rows scroll
      // first; at the first / last row the wheel goes on to the REPORT page (tiles and chart above), anywhere in the frame
      fd.addEventListener("wheel", function (e) {
        var w = fd.querySelector(".sx-wrap"); if (!w || e.ctrlKey) return;
        // tr24 (08-Dec-2026, Pinku picture: red line round title / toolbar / drill path / column headings - "pointer there:
        // the PAGE moves, not the report"): over the toolbar, Filters, drill path and the heading rows the wheel scrolls the
        // page; only over the data rows it scrolls the report first (then the page at the first / last row)
        var t = e.target, inW = !!(t && t.closest && t.closest(".sx-wrap,.sx-hbar")) && !(t.closest && t.closest("thead"));
        var dx = e.shiftKey && !e.deltaX ? e.deltaY : e.deltaX, dy = e.shiftKey && !e.deltaX ? 0 : e.deltaY;
        if (!inW) for (var n = t; n && n !== fd.body && n.nodeType === 1 && n !== w; n = n.parentElement) {   // own scroller first (not the grid box: headings)
          var cs = fd.defaultView.getComputedStyle(n);
          if ((dy && /(auto|scroll)/.test(cs.overflowY) && n.scrollHeight > n.clientHeight + 1) ||
              (dx && /(auto|scroll)/.test(cs.overflowX) && n.scrollWidth > n.clientWidth + 1)) return;
        }
        var k = e.deltaMode === 1 ? 32 : e.deltaMode === 2 ? w.clientHeight : 1;
        var canY = dy > 0 ? w.scrollTop + w.clientHeight < w.scrollHeight - 1 : dy < 0 ? w.scrollTop > 0 : false;
        if (inW && (canY || !dy)) return;   // rows (or sideways) scroll by themselves
        if (dy) { if (inW && canY) w.scrollTop += dy * k; else window.scrollBy(0, dy * k); }   // tr24: outside the rows -> page
        if (!inW && dx) w.scrollLeft += dx * k;
        e.preventDefault();
      }, { passive: false });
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
  window.addEventListener("scroll", later, { passive: true });   // tr19: a late scroll restore re-aligns (first 3 s only, see fit)
  later();
})();
