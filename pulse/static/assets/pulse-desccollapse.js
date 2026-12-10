/* pulse-desccollapse.js - 10-Dec-2026 Pinku ("hide this content by default, when the user clicks a dropdown show it";
   dc2: "only show an icon, on the same line as the report title, not below"):
   the grey description line under a report's title starts HIDDEN on every report page. Only a small (i) icon shows,
   right after the title text on the title's own line; a click opens the full description below the title, with
   "Hide ▴" to close it again.
   Built on the page's own control: the page draws the description as <span class="truncate"> plus a "more" / "less"
   button (header > div.muted), and its click swaps span.truncate <-> full span. Here the collapsed span is hidden, the
   button becomes the icon and is placed (position:absolute, --pdc-x / --pdc-y) just after the title's text. The page
   keeps its open / closed state; no report data or saved setting changes. A short description that fits on one line
   has no "more" button and stays as it was.
   Loaded from static/index.html: <script defer src="/assets/pulse-desccollapse.js?v=..."></script>. Undo: remove the tag. */
(function () {
  "use strict";
  if (window.__pulseDescCollapse) return;
  window.__pulseDescCollapse = true;
  var SEL = "main#main header > div.flex.items-start.muted";
  var D = SEL + ":has(> button)", C = SEL + ":has(> span.truncate):has(> button)";
  var css =
    "main#main header:has(> div.flex.items-start.muted > button){position:relative}" +
    D + " > span.truncate{display:none !important}" +
    // collapsed: only the icon, after the title text (placed by place() below)
    C + "{position:absolute;left:var(--pdc-x,0);top:var(--pdc-y,0);margin:0 !important;z-index:2;align-items:center}" +
    C + ":not(.pdc-ok){visibility:hidden}" +
    D + " > button{font-size:0 !important;padding:0 4px !important;min-height:0;height:auto;line-height:1}" +
    D + " > button::after{font-size:15px;line-height:1;color:var(--brand,#2563eb);content:\"\\24D8\"}" +
    // open: the full text below the title, as before, with "Hide ▴"
    D + " > span:not(.truncate) + button{padding:1px 8px !important}" +
    D + " > span:not(.truncate) + button::after{font-size:11.5px;font-weight:500;content:\"Hide \\25B4\"}";
  function addCss() {
    if (document.getElementById("pulse-desccollapse-css")) return;
    var s = document.createElement("style");
    s.id = "pulse-desccollapse-css";
    s.textContent = css;
    (document.head || document.documentElement).appendChild(s);
  }
  // put the collapsed icon just after the end of the title's text (the h1 is a full-width line; measure its text)
  function place() {
    var d = document.querySelector(SEL);
    if (!d) return;
    var b = d.querySelector(":scope > button"), sp = d.querySelector(":scope > span");
    if (!b) return;
    var open = sp && !sp.classList.contains("truncate");
    b.title = open ? "Hide the description" : "Show the description";
    b.setAttribute("aria-label", b.title);
    if (open) return;
    var hd = d.parentElement, h1 = hd && hd.querySelector("h1");
    if (!h1) return;
    var r = document.createRange();
    r.selectNodeContents(h1);
    var tr = r.getBoundingClientRect(), hr = h1.getBoundingClientRect(), hh = hd.getBoundingClientRect();
    var right = Math.min(tr.right, hr.right);
    var bh = b.getBoundingClientRect().height || 18;
    var x = Math.round(right - hh.left + 4) + "px", y = Math.round(hr.top - hh.top + (hr.height - bh) / 2) + "px";
    if (d.style.getPropertyValue("--pdc-x") !== x) d.style.setProperty("--pdc-x", x);
    if (d.style.getPropertyValue("--pdc-y") !== y) d.style.setProperty("--pdc-y", y);
    if (!d.classList.contains("pdc-ok")) d.classList.add("pdc-ok");
  }
  var queued = false;
  function soon() { if (queued) return; queued = true; requestAnimationFrame(function () { queued = false; place(); }); }
  function start() {
    addCss();
    new MutationObserver(soon).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ["class"] });
    window.addEventListener("resize", soon);
    soon();
  }
  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
})();
