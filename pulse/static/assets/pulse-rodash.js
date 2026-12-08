/* 04-Dec-2026: Retail Operations opens on its dashboard (user: "if open retail operations then open this dashboard").
   In the Report library, the Retail Operations tab's top level (/reports?tree=dept:RETAIL_OPS, no folder picked) shows the
   Retail Ops Dashboard (/retail-ops-dashboard?embed=1: a card per Retail Ops report, click a card for its main rows and a
   button to the full report) below the library's own header and chips, in place of the folder list. The page's
   "Report folders" link (&folders=1) and any folder link show the folders as before. Loaded from index.html with ?v=. */
(function () {
  "use strict";
  var TREE = "dept:RETAIL_OPS", SRC = "/retail-ops-dashboard?embed=1";
  function qp() { return new URLSearchParams(location.search); }
  function on(row) {
    if (location.pathname !== "/reports") return false;
    var p = qp();
    if (p.get("folder") || p.get("view") || p.get("folders") || p.get("q") || p.get("open")) return false;
    var t = p.get("tree");
    if (t) return t === TREE;
    // no tree in the URL: the library opened on its first tab - is it Retail Operations?
    var b = row && row.querySelector('button.chip[aria-pressed="true"]');
    return !!(b && /retail\s*op/i.test(b.textContent || ""));
  }
  function css() {
    if (document.getElementById("rod-css")) return;
    var s = document.createElement("style"); s.id = "rod-css";
    s.textContent = ".rod-hide{display:none!important}.rod-host{margin-top:10px;min-width:0}" +
      ".rod-host iframe{display:block;width:100%;border:0;border-radius:12px;background:transparent}";
    document.head.appendChild(s);
  }
  function row() {
    var main = document.querySelector("main");
    var any = main && main.querySelector("button.chip:not(.v2c-chip)");
    return any ? any.parentElement : null;
  }
  function unhide() {
    Array.prototype.forEach.call(document.querySelectorAll(".rod-hide"), function (e) { e.classList.remove("rod-hide"); });
  }
  function size(f) {
    var top = f.getBoundingClientRect().top, h = Math.max(560, Math.round(window.innerHeight - Math.max(top, 0) - 12)) + "px";
    if (f.style.height !== h) f.style.height = h;
  }
  function run() {
    busy = false;
    var main = document.querySelector("main"), r = row(), host = document.querySelector(".rod-host");
    if (!main || !r || !on(r)) {
      if (host) host.remove();
      unhide();
      return;
    }
    css();
    if (!host) {
      host = document.createElement("div"); host.className = "rod-host";
      host.innerHTML = '<iframe title="Retail Ops Dashboard" src="' + SRC + '"></iframe>';
    }
    if (host.previousElementSibling !== r) r.parentNode.insertBefore(host, r.nextSibling);
    // everything after the chip row (the folder tree and cards) gives way to the dashboard
    for (var n = r; n && n !== main && n !== document.body; n = n.parentElement) {
      for (var s = n.nextElementSibling; s; s = s.nextElementSibling) {
        if (s !== host && !s.classList.contains("rod-hide")) s.classList.add("rod-hide");
      }
    }
    size(host.firstChild);
  }
  var busy = false;
  function sched() { if (!busy) { busy = true; requestAnimationFrame(run); } }
  ["pushState", "replaceState"].forEach(function (k) {
    var o = history[k];
    history[k] = function () { var x = o.apply(this, arguments); sched(); return x; };
  });
  window.addEventListener("popstate", sched);
  window.addEventListener("resize", sched);
  new MutationObserver(sched).observe(document.documentElement, { childList: true, subtree: true });
  sched();
})();
