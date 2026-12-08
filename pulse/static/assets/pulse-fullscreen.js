/* pulse-fullscreen.js - "Full screen" button on every graph and table card (02-Dec-2026, Pinku).
   Scope: ONLY the 6 AUDIT > SCRAP-SALE gap reports (ids below). Nothing else changes.
     Gatta Rate Gap, Weekly Scrap Sale Gap, Cashier V13652 Gap, Monthly Scrap Sale Gap,
     Checklist Filled - No Bill, Bill Done - No Checklist
   Each card with a heading (charts + tables; KPI tiles are skipped) gets an expand icon next to its Download icon.
   Click = the card fills the whole screen (browser full screen too, where allowed). Esc / the icon again = back.
   Charts are told to resize. No server change, no data change. Loaded from index.html with ?v=.
   Undo: remove the script tag (rollback_pulse_fullscreen.ps1). Source: Desktop\reports\pulse-fullscreen.js */
(function () {
  "use strict";
  if (window.__pulseFS) return;
  window.__pulseFS = true;

  var IDS = {
    "acfeca9c-887c-48e3-a01c-b7d747d47b73": 1, // Gatta Rate Gap
    "7b3acecc-871a-4b9d-aa33-6de696619342": 1, // Weekly Scrap Sale Gap
    "a863a9f8-fa1e-4cc9-87f0-adfca647617f": 1, // Cashier V13652 Gap
    "8f65be1d-a073-48f4-b33e-a7498b7a18af": 1, // Monthly Scrap Sale Gap
    "f7a54fa8-2011-4453-a9f1-1a99429b6a41": 1, // Checklist Filled - No Bill
    "d9ae6056-b87e-4299-9791-6f1a19397204": 1  // Bill Done - No Checklist
  };
  function rid() { var m = /^\/reports\/dynamic\/([0-9a-f-]{36})/i.exec(location.pathname); return m ? m[1].toLowerCase() : null; }
  function ours() { var id = rid(); return !!(id && IDS[id]); }

  var ICON_OPEN = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>';
  var ICON_CLOSE = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5"/></svg>';

  var css = document.createElement("style");
  css.id = "pulse-fs-css";
  css.textContent = [
    "section.card.pfs-on{position:fixed!important;inset:0!important;z-index:1000!important;margin:0!important;",
    " width:100vw!important;height:100vh!important;max-width:none!important;max-height:none!important;",
    " border-radius:0!important;padding:14px 20px!important;background:var(--surface,#fff)!important;",
    " box-shadow:none!important;overflow:hidden!important;display:flex!important;flex-direction:column!important}",
    "section.card.pfs-on>header{flex:0 0 auto}",
    "section.card.pfs-on>header h3{font-size:16px!important}",
    "section.card.pfs-on>:last-child{flex:1 1 auto!important;min-height:0!important;height:auto!important}",
    "section.card.pfs-on .overflow-auto{max-height:calc(100vh - 80px)!important}",
    "body.pfs-lock{overflow:hidden!important}",
    "button.pfs-btn.pfs-active{color:var(--brand,#2563eb)}"
  ].join("\n");

  var open = null; // the card shown full screen

  function resize() {
    try { window.dispatchEvent(new Event("resize")); } catch (e) { /* ignore */ }
  }
  function setBtn(card, on) {
    var b = card && card.querySelector(":scope>header button.pfs-btn");
    if (!b) return;
    b.innerHTML = on ? ICON_CLOSE : ICON_OPEN;
    b.title = on ? "Exit full screen (Esc)" : "Full screen";
    b.setAttribute("aria-label", b.title);
    b.classList.toggle("pfs-active", !!on);
  }
  function close() {
    if (!open) return;
    var c = open; open = null;
    c.classList.remove("pfs-on");
    document.body.classList.remove("pfs-lock");
    setBtn(c, false);
    if (document.fullscreenElement && document.exitFullscreen) { document.exitFullscreen().catch(function () {}); }
    setTimeout(resize, 30); setTimeout(resize, 300);
    try { c.scrollIntoView({ block: "nearest" }); } catch (e) { /* ignore */ }
  }
  function show(card) {
    if (open) close();
    open = card;
    card.classList.add("pfs-on");
    document.body.classList.add("pfs-lock");
    setBtn(card, true);
    var de = document.documentElement;
    if (!document.fullscreenElement && de.requestFullscreen) { de.requestFullscreen().catch(function () {}); }
    setTimeout(resize, 30); setTimeout(resize, 300);
  }

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && open && !document.fullscreenElement) close();
  });
  document.addEventListener("fullscreenchange", function () {
    if (!document.fullscreenElement && open) close();   // Esc in browser full screen also leaves the card view
  });

  function addButtons() {
    if (!ours()) { if (open) close(); return; }
    if (!document.getElementById("pulse-fs-css")) document.head.appendChild(css);
    var cards = document.querySelectorAll("main section.card");
    for (var i = 0; i < cards.length; i++) {
      var card = cards[i];
      var hdr = card.querySelector(":scope>header");
      if (!hdr || !hdr.querySelector("h3")) continue;          // KPI tiles have no heading bar
      if (hdr.querySelector("button.pfs-btn")) continue;
      var b = document.createElement("button");
      b.type = "button";
      b.className = "btn btn-sm btn-ghost btn-icon pfs-btn";
      hdr.appendChild(b);
      setBtn(card, card === open);
      b.addEventListener("click", function (ev) {
        ev.preventDefault(); ev.stopPropagation();
        var c = ev.currentTarget.closest("section.card");
        if (c === open) close(); else show(c);
      });
    }
    if (open && !document.body.contains(open)) { open = null; document.body.classList.remove("pfs-lock"); }
  }

  var t = null;
  function tick() { if (t) return; t = setTimeout(function () { t = null; addButtons(); }, 150); }
  new MutationObserver(tick).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", tick);
  tick();
})();
