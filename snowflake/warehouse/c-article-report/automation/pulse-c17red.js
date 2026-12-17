/* pulse-c17red.js - C-ARTICLE REPORT ONLY (report ae2c1e86-08cf-4a22-b2cd-0036b83c9489): 0017 stock tiles always in RED
   (user 23-11-2026: "stock should not be in 0017"; "only for this C-article"). Styling only, nothing saved, no data change.
   The style is switched on only while the URL is this report (SPA navigation checked every 500 ms), off everywhere else.
   Tiles (by title): TTL-0017-STK-Q, 0017-AVG-AGE (days), 0017 STK 0-2 / 3-5 / 5+ DAYS.
   LIVE: \\192.168.151.27\Python\v2pulse\pulse\static\assets\pulse-c17red.js + index.html tag
         <script defer src="/assets/pulse-c17red.js?v=20261123r1"></script>     Undo: remove that tag. */
(function () {
  "use strict";
  var RID = "ae2c1e86-08cf-4a22-b2cd-0036b83c9489";
  var SEL = ['section.card[aria-label="TTL-0017-STK-Q"]', 'section.card[aria-label^="0017-AVG-AGE"]', 'section.card[aria-label^="0017 STK "]'];
  var css = SEL.join(",") + "{border:2px solid #dc2626 !important;background:#fef2f2 !important}" +
            SEL.map(function (s) { return s + " *"; }).join(",") + "{color:#b91c1c !important}";
  function sync() {
    var on = location.pathname.indexOf(RID) >= 0;
    var st = document.getElementById("pulse-c17red");
    if (on && !st) {
      st = document.createElement("style");
      st.id = "pulse-c17red";
      st.textContent = css;
      (document.head || document.documentElement).appendChild(st);
    } else if (!on && st) {
      st.parentNode.removeChild(st);
    }
  }
  sync();
  setInterval(sync, 500);
})();
