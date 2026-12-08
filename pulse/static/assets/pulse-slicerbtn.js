// pulse-slicerbtn.js sb3 (04-Dec-2026, Pinku: "fix button ui" - picture of the Parameter hierarchy slicer on report d6911d0e)
// The hierarchy slicer drop-down of every dynamic report ends with a button row: "Clear <level>" | "Clear all", "Next: <level>",
// "Done". The two Clear buttons are btn-ghost (no border, no background) and looked like loose text next to an outlined
// "Next" and a filled "Done". Here (CSS only, the report bundle is not rebuilt):
//   - the row sits under a thin divider with a little more room;
//   - every button has the same height (30 px), radius and font;
//   - Clear <level> / Clear all are outlined neutral buttons, Next is outlined in the brand colour, Done stays filled;
//   - disabled buttons are clearly faded.
// The row is found by its shape: the flex row whose right-hand group holds the primary (Done) button.
// Desktop only (phones keep the app's 44 px touch buttons).
// PREVIEW (02-Dec-2026 rule): only viewers whose name matches SB_PREVIEW see it until SB_ALL = true.
(function () {
  "use strict";
  var SB_ALL = false, SB_PREVIEW = /pinku/i, MEKEY = "pulse.me.name";
  function lsGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function lsSet(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private window */ } }
  function on(name) { return SB_ALL || SB_PREVIEW.test(name || ""); }
  function apply() {
    var root = document.documentElement;
    if (root.classList.contains("sb-btn")) return;
    root.classList.add("sb-btn");
    var R = "html.sb-btn .flex.justify-between.mt-2:has(>span>.btn-primary)";
    var css = document.createElement("style");
    css.id = "pulse-slicerbtn-css";
    css.textContent = "@media (min-width:768px){" +
      // sb2 (seen in the local preview): a long level name ("Next: DEL OVERDUE BUCKET") ran past the drop-down's edge (it does
      // today too). Now two rows: row 1 = Clear <level> + Clear all (left), row 2 = Next + Done (right). The inner group is
      // display:contents so its buttons line up with Clear <level>; ::after (full width) is the line break between the rows.
      R + "{display:flex!important;align-items:center;flex-wrap:wrap;justify-content:flex-start!important;row-gap:8px!important;" +
      "column-gap:8px!important;margin-top:10px!important;padding-top:10px;border-top:1px solid var(--border)}" +
      R + ">span{display:contents!important}" +
      R + ">.btn{order:1}" +
      R + ">span>.btn-ghost{order:2}" +
      R + "::after{content:'';order:3;flex-basis:100%;height:0}" +
      R + ">span>.btn:not(.btn-ghost){order:4}" +
      R + ">span>.btn-ghost+.btn:not(.btn-ghost){margin-left:auto}" +   // the first of Next / Done goes to the right
      R + ">span>.btn:not(.btn-ghost)+.btn-primary{margin-left:0}" +
      R + " .btn{max-width:100%;overflow:hidden;text-overflow:ellipsis}" +
      R + " .btn{min-height:30px!important;height:30px;padding:0 12px!important;border-radius:6px!important;font-size:12.5px!important;" +
      "font-weight:600!important;line-height:1;box-shadow:none}" +
      R + " .btn-ghost{background:var(--surface)!important;border:1px solid var(--border)!important;color:var(--text)!important}" +
      R + " .btn-ghost:hover:not(:disabled){background:var(--surface-2)!important;border-color:var(--border-strong)!important}" +
      R + ">span>.btn:not(.btn-ghost):not(.btn-primary){background:var(--surface)!important;border:1px solid var(--brand)!important;color:var(--brand)!important}" +
      R + ">span>.btn:not(.btn-ghost):not(.btn-primary):hover{background:var(--surface-2)!important}" +
      R + " .btn-primary{min-width:68px}" +
      R + " .btn:disabled{opacity:.45!important;cursor:not-allowed}" +
      "}";
    (document.head || root).appendChild(css);
    watchFit();
  }
  // sb3 (04-Dec-2026, Pinku on localhost: "button move to outer" - picture): the drop-down hangs under the filter bar with a
  // 256 px value list (+ search, + buttons); on a laptop screen its bottom - the buttons - fell below the window. While a
  // drop-down is open, its value list (max-h-64) and level list (max-h-80) are shortened just enough for the whole card to
  // end 8 px above the window bottom; never below ~4 rows (110 px). Window resize / page scroll re-fit it.
  var MIN_LIST = 110, GAP = 8;
  function footers() {
    return [].filter.call(document.querySelectorAll(".flex.justify-between.mt-2"), function (d) {
      return d.querySelector(":scope>span>.btn-primary"); });
  }
  function fit() {
    footers().forEach(function (f) {
      var card = f.closest(".card"); if (!card) return;
      var vals = card.querySelector(".max-h-64.overflow-y-auto"), lv = card.querySelector(".max-h-80.overflow-y-auto");
      [vals, lv].forEach(function (e) { if (e && e.style.maxHeight) e.style.maxHeight = ""; });   // measure at full size
      var r = card.getBoundingClientRect(), avail = window.innerHeight - GAP - r.top, over = r.height - avail;
      if (over <= 0 || r.top < 0) return;
      if (vals) vals.style.maxHeight = Math.max(MIN_LIST, Math.floor(vals.getBoundingClientRect().height - over)) + "px";
      if (lv) lv.style.maxHeight = Math.max(MIN_LIST, Math.floor(Math.min(lv.getBoundingClientRect().height, avail - 16))) + "px";
    });
  }
  function watchFit() {
    var q = null, later = function () { if (q) return; q = requestAnimationFrame(function () { q = null; fit(); }); };
    new MutationObserver(function (ms) {
      for (var i = 0; i < ms.length; i++) if (ms[i].addedNodes.length) { later(); return; }   // a drop-down opened / redrew
    }).observe(document.body || document.documentElement, { childList: true, subtree: true });
    window.addEventListener("resize", later);
    window.addEventListener("scroll", later, { passive: true });   // page scroll only (not the list's own scrolling)
  }
  var saved = lsGet(MEKEY);
  if (on(saved)) { apply(); return; }
  if (SB_ALL || saved !== null) return;
  fetch("/api/v1/me", { credentials: "include" }).then(function (r) { return r.json(); }).then(function (j) {
    var n = String((j && j.user && j.user.display_name) || "");
    lsSet(MEKEY, n);
    if (on(n)) apply();
  }, function () { /* try again on the next load */ });
})();
