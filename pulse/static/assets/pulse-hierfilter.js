/* 17-Dec-2026 pulse-hierfilter.js: the Territory / Zone / Cluster / Store filter of the Retail Ops Dashboard (/theme/hier-filter.js, the
   same component) on the Retail Operations reports the React app shows: table reports (/reports/view/<code>) and dynamic dashboards
   (/reports/dynamic/<id>) filed in the Retail Operations tree (dept:RETAIL_OPS).
   - The bar sits above the report. A pick is kept for the browser tab (and in the address, ?h=), so the next report opens on it.
   - Every data read of the page carries it: GET /api/v1/reports/<code>/data?h=... and POST /api/v1/bi/query?h=...; the server cuts
     the rows on the report's store / cluster / zone / territory column (pulse/modules/hierfilter.py).
   - A report with nothing at the picked level says so ("no cluster view"); one with no place column at all is shown for all stores.
   - A new pick reloads the page (the app caches its reads by their own keys).
   Loaded as a plain script before the app, so the app's own fetch goes through it. Undo: remove its script tag. */
(function () {
  "use strict";
  if (window.__pulseHierFilter) return;
  window.__pulseHierFilter = 1;
  var orig = window.fetch, TREE = "dept:RETAIL_OPS", KEY = "pulse-ro-hier";
  var RX_DATA = /\/api\/v1\/reports\/[^/?#]+\/data(?:\?|$)/, RX_BI = /\/api\/v1\/bi\/query(?:\?|$)/;
  var RX_PAGE = /^\/reports\/(view\/([^/?#]+)|dynamic\/([^/?#]+))\/?$/;
  var ro = null, page = "", notes = {};   // ro: Promise<is this page a Retail Ops report>

  function pick() {   // the pick for this tab: the address first, then the tab's memory
    var q = new URLSearchParams(location.search).get("h");
    if (q !== null) return q;
    try { return sessionStorage.getItem(KEY) || ""; } catch (e) { return ""; }
  }
  function withH(url) {
    var h = pick();
    if (!h) return url;
    return url + (url.indexOf("?") >= 0 ? "&" : "?") + "h=" + encodeURIComponent(h);
  }
  if (orig) window.fetch = function (input, init) {
    var url = typeof input === "string" ? input : input && input.url, self = this, args = arguments;
    if (!url || !(RX_DATA.test(url) || RX_BI.test(url)) || !RX_PAGE.test(location.pathname)) return orig.apply(this, arguments);
    if (!ro) check();
    return ro.then(function (yes) {   // a data read waits for "is this a Retail Ops report" (one small call per page)
      var u = yes ? withH(url) : url;
      if (u === url) return orig.apply(self, args);
      var p = orig.call(self, typeof input === "string" ? u : new Request(u, input), init);
      p.then(function (r) { return r.clone().json(); }).then(function (j) {   // the server's word on the pick
        var n = j && ((j.meta && j.meta.hnote) || (j.data && j.data.hnote));
        if (n) { notes[n] = 1; note(); }
      }).catch(function () {});
      return p;
    });
  };

  function note() {
    if (!window.HierFilter) return;
    var lv = HierFilter.level();
    HierFilter.note(!HierFilter.scope() ? "" : notes.none ? "This report has no " + lv + " view." :
      notes.noplace ? "This report is not split by store: shown for all stores." :
      notes.nomatch ? "This report names its zones / clusters its own way, so it cannot follow the filter: shown for all stores." : "");
  }
  function retailOps() {   // is the open report filed in Retail Operations?
    var m = RX_PAGE.exec(location.pathname);
    if (!m) return Promise.resolve(false);
    var url = m[2] ? "/api/v1/reports/" + encodeURIComponent(m[2]) : "/api/v1/reports/placements?url=" + encodeURIComponent(location.pathname);
    return orig(url, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) { return r.ok ? r.json() : {}; })
      .then(function (j) {
        var d = j && j.data !== undefined ? j.data : j, ps = (d && (d.placements || d.places)) || (Array.isArray(d) ? d : []);
        return ps.some(function (p) { return p && p.tree === TREE; });
      }).catch(function () { return false; });
  }
  function host() {   // where the bar goes: above the report's own header
    var main = document.querySelector("main") || document.getElementById("root");
    if (!main) return null;
    var h = main.querySelector("h1");
    var anchor = h ? (h.closest("header") || h.parentNode) : main.firstElementChild;
    return anchor && anchor.parentNode ? anchor : null;
  }
  function mount() {
    if (document.getElementById("pulse-hfbar")) return;
    var a = host();
    if (!a) { setTimeout(mount, 300); return; }
    var box = document.createElement("div");
    box.id = "pulse-hfbar";
    a.parentNode.insertBefore(box, a.nextSibling);
    function go() {
      var first = true;
      HierFilter.mount(box, { onChange: function () { if (!first) location.reload(); } }).then(function () { first = false; note(); });
    }
    if (window.HierFilter) return go();
    var s = document.createElement("script"); s.src = "/theme/hier-filter.js?v=20261217hf1"; s.onload = go;
    document.head.appendChild(s);
  }
  function check() {   // on every page change of the app
    if (location.pathname === page) return;
    page = location.pathname; notes = {};
    var old = document.getElementById("pulse-hfbar"); if (old) old.remove();
    if (!RX_PAGE.test(page)) { ro = Promise.resolve(false); return; }
    var here = page;
    ro = retailOps();
    ro.then(function (yes) { if (yes && location.pathname === here) mount(); });
  }
  ["pushState", "replaceState"].forEach(function (k) {
    var f = history[k];
    history[k] = function () { var r = f.apply(this, arguments); setTimeout(check, 0); return r; };
  });
  window.addEventListener("popstate", check);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", check); else check();
})();
