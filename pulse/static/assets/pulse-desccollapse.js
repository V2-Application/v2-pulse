/* pulse-desccollapse.js - 10-Dec-2026 Pinku ("hide this content by default, when the user clicks a dropdown show it"):
   the grey description line under a report's title starts HIDDEN on every report page. In its place a small
   "Description ▾" button; a click shows the full text and the button becomes "Hide ▴".
   CSS only, on top of the page's own control: the page draws the description as <span class="truncate"> plus a
   "more" / "less" button (header > div.muted), and its click swaps span.truncate <-> full span. Here the truncated
   (collapsed) span is hidden and the button relabelled, so React keeps the state and nothing is saved anywhere.
   A short description that fits on one line has no "more" button and stays as it was.
   Loaded from static/index.html: <script defer src="/assets/pulse-desccollapse.js?v=..."></script>. Undo: remove the tag. */
(function () {
  "use strict";
  if (window.__pulseDescCollapse) return;
  window.__pulseDescCollapse = true;
  var D = "main#main header > div.flex.items-start.muted:has(> button)";
  var css =
    D + " > span.truncate{display:none !important}" +
    D + "{align-items:center}" +
    D + " > button{font-size:0 !important;padding:1px 8px !important;min-height:0;height:auto}" +
    D + " > button::after{font-size:11.5px;font-weight:500;color:var(--brand,#2563eb);content:\"Description \\25BE\"}" +
    D + " > span:not(.truncate) + button::after{content:\"Hide \\25B4\"}";
  function add() {
    if (document.getElementById("pulse-desccollapse-css")) return;
    var s = document.createElement("style");
    s.id = "pulse-desccollapse-css";
    s.textContent = css;
    (document.head || document.documentElement).appendChild(s);
  }
  if (document.head) add(); else document.addEventListener("DOMContentLoaded", add);
})();
