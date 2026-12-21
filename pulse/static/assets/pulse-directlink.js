/* 21-Dec-2026 (V65022: "when I click on the report it should open the SRM link directly", no V2Pulse page in between):
   reports listed in DIRECT open their own link straight away. A click on the report in the library opens the link in a new
   tab. Landing on its report page another way (search, a typed address) replaces that page with the link. The link
   comes from POST /api/v1/reports/<code>/open, which checks the user may see the report and logs the open, so no link or
   token is written in this file. Loaded from index.html with ?v=. */
(function () {
  "use strict";
  var DIRECT = { "bm-tna-qc-workload-srm": 1 };   // B&M > T&A > QC > QC INSPECTOR WORKLOAD SUMMARY (SRM read-only share link)
  var RE = /^\/reports\/view\/([^\/?#]+)\/?$/;

  function code(path) { var m = RE.exec(path || ""); if (!m) return null; var c = decodeURIComponent(m[1]); return DIRECT[c] ? c : null; }
  function csrf() { var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]*)/); return m ? decodeURIComponent(m[1]) : ""; }
  function link(c) {
    return fetch("/api/v1/reports/" + encodeURIComponent(c) + "/open", { method: "POST", credentials: "same-origin",
      headers: { Accept: "application/json", "X-CSRF-Token": csrf() } })
      .then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { return j && j.url; }, function () { return null; });
  }

  // library click: new tab (opened at once so the popup blocker allows it, pointed at the link when it arrives)
  document.addEventListener("click", function (ev) {
    if (ev.defaultPrevented || ev.button !== 0) return;
    var a = ev.target && ev.target.closest ? ev.target.closest("a[href]") : null; if (!a) return;
    var u; try { u = new URL(a.getAttribute("href"), location.href); } catch (e) { return; }
    if (u.origin !== location.origin) return;
    var c = code(u.pathname); if (!c) return;
    ev.preventDefault(); ev.stopPropagation();
    var w = window.open("about:blank", "_blank");
    link(c).then(function (url) {
      if (!url) { if (w) w.close(); location.href = u.pathname; return; }   // not allowed / no link: the normal report page shows why
      if (w) { try { w.opener = null; } catch (e) {} w.location.href = url; } else location.href = url;
    });
  }, true);

  // on the report page itself: go to the link in this tab
  var done = null;
  function check() {
    var c = code(location.pathname); if (!c) { done = null; return; } if (done === location.pathname) return;
    done = location.pathname;
    link(c).then(function (url) { if (url && code(location.pathname) === c) location.replace(url); });
  }
  ["pushState", "replaceState"].forEach(function (k) {
    var f = history[k]; history[k] = function () { var r = f.apply(this, arguments); setTimeout(check, 0); return r; };
  });
  window.addEventListener("popstate", function () { setTimeout(check, 0); });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", check); else check();
})();
