/* BD SD REPORT and SD AREA MISMATCH GAP: the UPC / OPENED / CANCELLED filter over every tab. The pick is kept in the address (?type=) and sent with every read and
   export (app.js reads PULSE_XPARAM). Several can be on together; none on = ALL. Loaded before app.js. */
(function () {
  "use strict";
  var T = [["UPC", "UPC"], ["OPENED", "OPENED"], ["CANCELLED", "CANCELLED"]], box = document.getElementById("types");
  var only = box.getAttribute("data-only");   // the types this report has (the gap has no cancelled sites)
  if (only) T = T.filter(function (t) { return only.split(",").indexOf(t[0]) >= 0; });
  var on = (new URLSearchParams(location.search).get("type") || "").toUpperCase().split(",").filter(function (k) { return T.some(function (t) { return t[0] === k; }); });
  window.PULSE_XPARAM = function () { return on.length ? "&type=" + on.join(",") : ""; };
  function show() {
    Array.prototype.forEach.call(box.querySelectorAll("[data-t]"), function (b) {
      var k = b.getAttribute("data-t"); b.setAttribute("aria-pressed", String(k ? on.indexOf(k) >= 0 : !on.length));
    });
  }
  box.insertAdjacentHTML("beforeend", [["", "ALL"]].concat(T).map(function (t) { return '<button type="button" class="tab" data-t="' + t[0] + '">' + t[1] + "</button>"; }).join(""));
  box.addEventListener("click", function (e) {
    var b = e.target.closest("[data-t]"); if (!b) return;
    var k = b.getAttribute("data-t"), i = on.indexOf(k);
    if (!k) on = []; else if (i >= 0) on.splice(i, 1); else on.push(k);
    if (on.length === T.length) on = [];
    show();
    var p = new URLSearchParams(location.search);
    if (on.length) p.set("type", on.join(",")); else p.delete("type");
    history.replaceState(null, "", location.pathname + (p.toString() ? "?" + p.toString() : ""));
    document.getElementById("q").dispatchEvent(new Event("input"));   // app.js reads the open sheet again, from its first page
  });
  show();
})();
