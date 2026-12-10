/* pulse-mgapsum.js - 10-Dec-2026 (user, Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > MANAGEMENT / NON MANAGEMENT GAP
   REPORT: "ZONE, TERRITORY and STORE - 3 buttons for 3 summary views ... the same table as the STORE section - just group it").
   A button row  SUMMARY VIEW: ZONE | TERRITORY | STORE  above the grid of each page in a SET; each button opens that page:
     STORE      the store master (hr-mngmt-gap-report / hr-non-mngmt-gap-report)
     ZONE       hr-...-gap-zone       - the same store view grouped by zone (masters.py GROUPED), the normal masters grid
     TERRITORY  hr-...-gap-territory  - grouped by territory
   So every view has the same grid: column filters, sorting, columns, paging, Excel. No data change.
   Loaded from index.html: <script defer src="/assets/pulse-mgapsum.js?v=..."></script>. Undo: remove the tag. */
(function () {
  "use strict";
  if (window.__pulseMgapSum) return;
  window.__pulseMgapSum = true;
  var SETS = [
    { ZONE: "hr-mngmt-gap-zone", TERRITORY: "hr-mngmt-gap-territory", STORE: "hr-mngmt-gap-report" },
    { ZONE: "hr-non-mngmt-gap-zone", TERRITORY: "hr-non-mngmt-gap-territory", STORE: "hr-non-mngmt-gap-report" }];
  var ORDER = ["ZONE", "TERRITORY", "STORE"], BAR = "pulse-mgs-bar";

  function code() { var m = /^\/masters\/view\/([^\/?#]+)/.exec(location.pathname); return m ? decodeURIComponent(m[1]) : null; }
  function mk(tag, css, txt) { var e = document.createElement(tag); if (css) e.style.cssText = css; if (txt != null) e.textContent = txt; return e; }
  function find(c) {
    for (var i = 0; i < SETS.length; i++) for (var k in SETS[i]) if (SETS[i][k] === c) return { set: SETS[i], on: k };
    return null;
  }
  function go(url) { location.assign(url); }

  function paint() {
    var c = code(), f = c && find(c), t = document.querySelector("main table.data"), card = t && t.closest(".card");
    var b = document.getElementById(BAR);
    if (!f || !card) { if (b && !f) b.remove(); return; }
    if (!b || b.nextElementSibling !== card) {
      if (b) b.remove();
      b = mk("div", "display:flex;gap:6px;align-items:center;margin:0 0 8px;flex-wrap:wrap"); b.id = BAR;
      card.parentNode.insertBefore(b, card);
    }
    if (b.getAttribute("data-s") === c) return;
    b.setAttribute("data-s", c); b.innerHTML = "";
    b.appendChild(mk("span", "font-size:12px;font-weight:600;color:#475569;margin-right:4px", "SUMMARY VIEW:"));
    ORDER.forEach(function (k) {
      var on = k === f.on, x = mk("button", "border:1px solid " + (on ? "#1d4ed8" : "#cbd5e1") + ";background:" + (on ? "#1d4ed8" : "#fff") +
        ";color:" + (on ? "#fff" : "#1e293b") + ";border-radius:6px;padding:4px 16px;font-size:13px;font-weight:600;cursor:pointer", k);
      x.type = "button"; x.title = k === "STORE" ? "Store-wise rows" : "One row per " + k.toLowerCase() + " - every number summed";
      x.addEventListener("click", function () { if (!on) go("/masters/view/" + encodeURIComponent(f.set[k])); });
      b.appendChild(x);
    });
  }

  var timer = null;
  function sched() { if (timer) return; timer = setTimeout(function () { timer = null; try { paint(); } catch (e) { /* never break the page */ } }, 200); }
  new MutationObserver(function (ms) {
    for (var i = 0; i < ms.length; i++) { var n = ms[i].target; if (n && n.closest && n.closest("#" + BAR)) continue; sched(); return; }
  }).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", sched);
  sched();
})();
