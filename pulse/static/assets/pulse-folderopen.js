/* 30-Dec-2026 (B&M > DASHBOARDS: "it should open div if div folder is open or sub div if sub div is opened by default"):
   opening one of the folders in OPEN goes straight to its dashboard, on that folder's page (tab) - DIV opens the B&M dashboard on its DIV page,
   SUB-DIV on its SUB-DIV page. The folder's own entry (same link) stays for search and the navigation report. The folder is replaced
   in the history, so Back returns to DASHBOARDS, not into a loop. To see / manage the folder's entries add &stay=1 to its address.
   The user still needs access to the dashboard: the viewer checks it. Loaded from index.html with ?v=. */
(function () {
  "use strict";
  var BM = "/reports/dynamic/6297b3ba-db95-41b6-b237-12af98ed21f3";   // B&M DASHBOARD (pages: 0 DIV, 1 SUB-DIV)
  var OPEN = {
    "bd859052-5708-4ba8-9142-77e2da12f97e": BM + "?page=0",   // B&M > DASHBOARDS > DIV
    "b7136b2d-5c7c-415f-ba9f-2585c14675dc": BM + "?page=1"    // B&M > DASHBOARDS > SUB-DIV
  };

  function target() {
    if (!/^\/reports\/?$/.test(location.pathname)) return null;
    var q = new URLSearchParams(location.search);
    if (q.get("stay") === "1") return null;
    return OPEN[(q.get("folder") || "").toLowerCase()] || null;
  }
  function check() {
    var url = target(); if (!url) return;
    history.replaceState(history.state, "", url);
    try { window.dispatchEvent(new PopStateEvent("popstate", { state: history.state })); } catch (e) { location.replace(url); }
  }
  ["pushState", "replaceState"].forEach(function (k) {
    var f = history[k]; history[k] = function () { var r = f.apply(this, arguments); setTimeout(check, 0); return r; };
  });
  window.addEventListener("popstate", function () { setTimeout(check, 0); });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", check); else check();
})();
