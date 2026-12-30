/* EBIDTA period picker: month / quarter (Q1 Apr-Jun .. Q4 Jan-Mar) / YTD, kept in the address (?p=) and sent with every read and
   export (app.js reads PULSE_XPARAM). The list and the default come with the sheet list. */
(function () {
  "use strict";
  var API = document.body.getAttribute("data-api"), sel = document.getElementById("per");
  var p = new URLSearchParams(location.search).get("p") || "";
  window.PULSE_XPARAM = function () { return p ? "&p=" + encodeURIComponent(p) : ""; };
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  fetch(API + "?_=1" + window.PULSE_XPARAM(), { credentials: "same-origin" }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
    if (!j || !j.periods) return;
    sel.innerHTML = j.periods.map(function (o) { return '<option value="' + esc(o[0]) + '"' + (o[0] === j.period ? " selected" : "") + ">" + esc(o[1]) + "</option>"; }).join("");
  }).catch(function () {});
  sel.addEventListener("change", function () {
    p = sel.value;
    var q = new URLSearchParams(location.search); q.set("p", p);
    location.search = q.toString();   // a fresh load: the title, report date, column groups and sheet all follow the new period
  });
})();
