/* pulse-samelink.js - 09-Dec-2026 Pinku ("when I am opening any T&A report, directly show the report"). The report library
   (/reports, /masters: folder items and search results) opened every LINK item with window.open(url, "_blank"), so a
   link to a V2Pulse page (B&M > T&A > T&A GAP ... = /reports/dynamic/<id>) opened in a new tab, away from the folder.
   Here a V2Pulse path ("/..." on this host) opens in the SAME tab through the app's router (Back returns to the folder);
   external sites and portals keep their new tab. Same rule in web/src/pages/reports/Browser.tsx for the next build.
   Loaded from static/index.html: <script defer src="/assets/pulse-samelink.js?v=..."></script>. Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulseSameLink) return;
  window.__pulseSameLink = true;
  var open = window.open;
  function libraryPage() { return /^\/(reports|masters)\/?$/.test(location.pathname); }
  function ownPath(u) {
    if (typeof u !== "string") return null;
    u = u.trim();
    if (u.charAt(0) !== "/" || u.charAt(1) === "/" || u.charAt(1) === "\\") return null;   // not "//host" or "/\host"
    if (/^\/(api|assets)\//i.test(u)) return null;                                          // downloads / files keep a tab
    return u;
  }
  window.open = function (url, target) {
    var p = libraryPage() && (target === undefined || target === "_blank") ? ownPath(url) : null;
    if (!p) return open.apply(window, arguments);
    // sl3 (09-Dec-2026): only the app's own pages (/reports/..., /masters/...) go through its router. Pages the server
    // serves itself (/retail-ops-dashboard, /rxl, /gnd-tracker, /mis/..., /productivity-report ...) are unknown to the
    // router, which then fell back to Home; they now load normally, still in the same tab.
    if (!/^\/(reports|masters)\//i.test(p)) { location.assign(p); return null; }
    // same history entry shape React Router writes ({usr, key, idx}), so Back / Forward keep working
    var st = { usr: null, key: Math.random().toString(36).slice(2, 10), idx: ((history.state && history.state.idx) || 0) + 1 };
    history.pushState(st, "", p);
    window.dispatchEvent(new PopStateEvent("popstate", { state: st }));   // the router follows the new address
    window.scrollTo(0, 0);   // sl2: the report opens at its top (filters / tiles), not at the folder page's scroll position
    return null;
  };
})();
