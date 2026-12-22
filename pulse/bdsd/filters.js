/* BD SD REPORT and SD AREA MISMATCH GAP: the dropdowns over every tab (store type, RM, state, ...), one or several values each.
   Values and counts come with the sheet list ("filters"). The picks are kept in the address (?x=) and sent with every read and
   export (app.js reads PULSE_XPARAM). Loaded before app.js. */
(function () {
  "use strict";
  var API = document.body.getAttribute("data-api"), box = document.getElementById("picks"), on = {}, list = [], open = "", asked = 0;
  try { on = JSON.parse(new URLSearchParams(location.search).get("x") || "{}") || {}; } catch (e) { on = {}; }
  function val() { var o = {}; Object.keys(on).forEach(function (k) { if (Array.isArray(on[k]) && on[k].length) o[k] = on[k]; }); return Object.keys(o).length ? JSON.stringify(o) : ""; }
  window.PULSE_XPARAM = function () { var v = val(); return v ? "&x=" + encodeURIComponent(v) : ""; };
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function draw() {
    box.innerHTML = list.map(function (f) {
      var p = on[f.key] || [], t = !p.length ? f.all : p.length === 1 ? p[0] : p.length + " " + f.many;
      return '<div class="dd' + (p.length ? " on" : "") + '"><button type="button" data-dd="' + f.key + '" aria-expanded="' + (open === f.key) + '">' + esc(t) + '<i aria-hidden="true"></i></button>' +
        (open !== f.key ? "" : '<div class="ddl" role="group" aria-label="' + esc(f.all) + '"><label><input type="checkbox" data-v="" ' + (p.length ? "" : "checked") + "><span>" + esc(f.all) + "</span></label>" +
          f.values.map(function (v) { return '<label><input type="checkbox" data-v="' + esc(v[0]) + '" ' + (p.indexOf(v[0]) >= 0 ? "checked" : "") + "><span>" + esc(v[0]) + "</span><em>" + v[1] + "</em></label>"; }).join("") + "</div>") + "</div>";
    }).join("");
  }
  /* the cards and charts (SD report only): "summary" of the sheet list */
  function inr(n) { var a = Math.abs(n || 0); return "\u20b9" + (a >= 1e7 ? (n / 1e7).toFixed(2) + " Cr" : a >= 1e5 ? (n / 1e5).toFixed(2) + " L" : Math.round(n || 0).toLocaleString("en-IN")); }
  function sites(n) { return n + (n === 1 ? " store" : " stores"); }
  function cards(s) {
    var el = document.getElementById("sum"); if (!el || !s) return;
    var none = s.sites - s.revised[1], top = Math.max.apply(null, s.rm.map(function (r) { return r[1]; }).concat([1]));
    function card(c, t, v, n) { return '<div class="kpi ' + c + '"><span>' + t + "</span><b>" + v + "</b><small>" + n + "</small></div>"; }
    function rows(l, f) { return l.map(function (r) { return '<div class="ln' + (/^Over/.test(r[0]) && r[1] ? " late" : "") + '">' + (f ? '<button type="button" data-set="' + f + '" data-val="' + esc(r[0]) + '">' + esc(r[0]) + "</button>" : "<span>" + esc(r[0]) + "</span>") + "<em>" + r[1] + "</em></div>"; }).join(""); }
    el.innerHTML = '<div class="kpis">' +
      card("", "Revised SD (as per final area)", s.revised[1] ? inr(s.revised[0]) : "\u2013", sites(s.revised[1]) + (none ? " \u00b7 " + none + " not worked out" : "")) +
      card("", "SD paid till date", inr(s.paid), sites(s.sites) + (s.pct === null ? "" : none ? " \u00b7 " + s.pct + "% of revised on " + s.revised[1] : " \u00b7 " + s.pct + "% of revised")) +
      card("due", "Balance to pay", inr(s.balance[0]), sites(s.balance[1])) +
      card("over", "Excess paid (to recover)", inr(s.excess[0]), sites(s.excess[1]) + (s.refund[1] ? " \u00b7 plus " + inr(s.refund[0]) + " from " + s.refund[1] + " cancelled" : "")) + "</div>" +
      '<div class="pans"><section><h2>Balance by RM</h2>' + (s.rm.map(function (r) {
        return '<div class="ln"><button type="button" data-set="rm" data-val="' + esc(r[0]) + '">' + esc(r[0]) + '</button><i><u style="width:' + Math.max(2, 100 * r[1] / top) + '%"></u></i><em>' + inr(r[1]) + "</em></div>"; }).join("") || '<p class="na0">No balance to pay</p>') + "</section>" +
      "<section><h2>SD payment status (stores)</h2>" + rows(s.status, "status") + "</section>" +
      "<section><h2>Balance ageing (stores, since last payment)</h2>" + (s.ageing ? rows(s.ageing) : '<p class="na0">Payment dates are not available yet</p>') + "</section></div>";
  }
  var sum = document.getElementById("sum");
  if (sum) sum.addEventListener("click", function (e) {   // a name in a chart: that value on its dropdown (again: off)
    var b = e.target.closest("[data-set]"); if (!b) return;
    var k = b.getAttribute("data-set"), v = b.getAttribute("data-val"), p = on[k] || [];
    on[k] = p.length === 1 && p[0] === v ? [] : [v]; draw(); changed();
  });
  function load() {
    var n = ++asked;
    fetch(API + "?_=1" + window.PULSE_XPARAM(), { credentials: "same-origin" }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (!j || n !== asked) return;
      var l = box.querySelector(".ddl"), top = l ? l.scrollTop : 0;
      list = j.filters || []; draw(); cards(j.summary);
      l = box.querySelector(".ddl"); if (l) l.scrollTop = top;
    }).catch(function () {});
  }
  function changed() {
    var p = new URLSearchParams(location.search), v = val();
    if (v) p.set("x", v); else p.delete("x");
    history.replaceState(null, "", location.pathname + (p.toString() ? "?" + p.toString() : ""));
    document.getElementById("q").dispatchEvent(new Event("input"));   // app.js reads the open sheet again, from its first page
    load();
  }
  box.addEventListener("click", function (e) {
    var b = e.target.closest("[data-dd]"); if (!b) return;
    var k = b.getAttribute("data-dd"); open = open === k ? "" : k; draw();
    var again = box.querySelector('[data-dd="' + k + '"]'); if (again) again.focus();
  });
  box.addEventListener("change", function (e) {
    var v = e.target.getAttribute("data-v"), p = on[open] || [], i = p.indexOf(v);
    if (!v) p = []; else if (i >= 0) p.splice(i, 1); else p.push(v);
    on[open] = p; draw(); changed();
  });
  document.addEventListener("click", function (e) { if (open && document.contains(e.target) && !e.target.closest(".dd")) { open = ""; draw(); } });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && open) { open = ""; draw(); } });
  /* One liner / Detailed: app.js draws the tabs and opens the sheets; the open tab decides which button is on, a button opens the tab
     last used under it (at first: its first tab) */
  var nav = document.getElementById("tabs"), mode = document.getElementById("mode"), last = {};
  function follow() {
    var t = nav.querySelector('.tab[data-k][aria-pressed="true"]'); if (!t) return;
    var m = t.closest(".tabgrp").classList.contains("one") ? "one" : "det";
    last[m] = t.getAttribute("data-k"); mode.hidden = false;
    nav.setAttribute("data-mode", m);
    Array.prototype.forEach.call(mode.children, function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-mode") === m)); });
  }
  mode.addEventListener("click", function (e) {
    var b = e.target.closest("[data-mode]"); if (!b || b.getAttribute("aria-pressed") === "true") return;
    var m = b.getAttribute("data-mode"), ts = Array.prototype.filter.call(nav.querySelectorAll(".tabgrp." + m + " .tab[data-k]"), function (t) { return !t.hidden; });
    var t = ts.filter(function (x) { return x.getAttribute("data-k") === last[m]; })[0] || ts[0]; if (t) t.click();
  });
  new MutationObserver(follow).observe(nav, { childList: true, subtree: true, attributes: true, attributeFilter: ["aria-pressed"] });
  load();
})();
