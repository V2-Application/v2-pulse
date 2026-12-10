/* pulse-desccollapse.js - 10-Dec-2026 Pinku ("hide this content by default, when the user clicks a dropdown show it";
   dc2: "only show an icon, on the same line as the report title, not below"):
   the grey description line under a report's title starts HIDDEN on every report page. Only a small (i) icon shows,
   right after the title text on the title's own line; a click opens the full description below the title, and the
   same icon (highlighted while open) closes it again.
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
  // dc3 (Pinku: "same also use hide button"): the icon is both the show AND the hide control - it stays after the title
  // text in both states (open = highlighted); the description text opens below the title
  // dc5 (Pinku: "do attractive ui of icons"): a round chip with a drawn "i" (SVG mask, crisp at any zoom) instead of the
  // thin text glyph - soft blue at rest (no hover effect), solid blue with a white "i" while open; the text fades in
  var I = "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Ccircle cx='12' cy='6.6' r='1.9'/%3E" +
    "%3Cpath d='M12 11v7.2' stroke='%23000' stroke-width='3' stroke-linecap='round'/%3E%3C/svg%3E\")";
  var B = D + " > button";
  var css =
    "main#main header:has(> div.flex.items-start.muted > button){position:relative}" +
    D + " > span.truncate{display:none !important}" +
    C + "{margin:0 !important;height:0;overflow:visible}" +
    // the icon, after the title text (placed by place() below), open or closed
    B + "{position:absolute;left:var(--pdc-x,0);top:var(--pdc-y,0);z-index:2;font-size:0 !important;padding:0 !important;" +
      "width:22px;height:22px;min-height:0;display:inline-grid;place-items:center;border-radius:50%;cursor:pointer;" +
      "color:var(--brand,#2563eb);background:linear-gradient(180deg,#f4f8ff,#e6efff) !important;border:1px solid #c7d8fb !important;" +
      "box-shadow:0 1px 2px rgba(16,24,40,.08);transition:background .18s,color .18s,border-color .18s,box-shadow .18s,transform .18s}" +
    "main#main header:not(.pdc-ok) > div.flex.items-start.muted > button{visibility:hidden}" +
    B + "::after{content:\"\";width:13px;height:13px;background:currentColor;-webkit-mask:" + I + " center/contain no-repeat;mask:" + I + " center/contain no-repeat}" +
    // dc6 (Pinku: "remove hover"): no hover effect - the page's own ghost-button hover is cancelled too
    B + ":hover{background:linear-gradient(180deg,#f4f8ff,#e6efff) !important;border-color:#c7d8fb !important}" +
    D + " > span:not(.truncate) + button:hover{background:linear-gradient(180deg,#3b82f6,#2563eb) !important;border-color:#1d4ed8 !important}" +
    B + ":focus-visible{outline:2px solid var(--brand,#2563eb);outline-offset:2px}" +
    // open: the same icon, solid blue with a white "i"
    D + " > span:not(.truncate) + button{color:#fff;background:linear-gradient(180deg,#3b82f6,#2563eb) !important;" +
      "border-color:#1d4ed8 !important;box-shadow:0 2px 8px rgba(37,99,235,.38)}" +
    D + " > span:not(.truncate){animation:pdc-in .2s ease-out}" +
    "@keyframes pdc-in{from{opacity:0;transform:translateY(-4px)}to{opacity:1;transform:none}}" +
    "@media (prefers-reduced-motion:reduce){" + B + "," + D + " > span{transition:none;animation:none}}";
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
    b.setAttribute("aria-expanded", String(!!open));
    var hd = d.parentElement, h1 = hd && hd.querySelector("h1");
    if (!h1) return;
    var r = document.createRange();
    r.selectNodeContents(h1);
    var tr = r.getBoundingClientRect(), hr = h1.getBoundingClientRect(), hh = hd.getBoundingClientRect();
    var right = Math.min(tr.right, hr.right);
    var bh = b.getBoundingClientRect().height || 18;
    var x = Math.round(right - hh.left + 10) + "px", y = Math.round(hr.top - hh.top + (hr.height - bh) / 2) + "px";
    // on the header (the button's positioned ancestor in both states)
    if (hd.style.getPropertyValue("--pdc-x") !== x) hd.style.setProperty("--pdc-x", x);
    if (hd.style.getPropertyValue("--pdc-y") !== y) hd.style.setProperty("--pdc-y", y);
    if (!hd.classList.contains("pdc-ok")) hd.classList.add("pdc-ok");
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
