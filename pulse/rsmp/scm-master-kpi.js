/* SCM > LOG-OPS > MASTER reports (/scm-master/<code>) KPI cards (16-Dec-2026, V64150: every master folder's report "same format
   structure" as the ALL VEHICLE MASTER REPORT - cards on top that change with the column filters). After /sop-checklist/app.js draws a
   sheet it sends "pulse:rendered" with the data it drew and the request it made (detail._url: the sheet, its search box and every column
   filter). The cards are asked for with that same search and those filters: GET <api>/<sheet>/kpi - counted on the server over ALL the
   rows they leave (the page shows 200 rows at a time). Which cards a sheet has: snowflake/scm-masters/load_scm_masters.py. */
(function () {
  var API = document.body.getAttribute("data-api") || "", seq = 0;

  function draw(tiles) {
    var old = document.getElementById("scmm-tiles");   // its own id: rs-grid.js clears #rs-tiles off its SUMMARY tabs
    if (old) old.remove();
    if (!tiles || !tiles.length) return;
    var box = document.createElement("div");
    box.id = "scmm-tiles"; box.className = "rs-tiles";
    tiles.forEach(function (t) {
      var el = document.createElement("div"); el.className = "rs-tile" + (t.c || "");
      if (t.t) el.title = t.t;
      var l = document.createElement("div"); l.className = "l"; l.textContent = t.l;
      var v = document.createElement("div"); v.className = "v"; v.textContent = t.v;
      el.appendChild(l); el.appendChild(v); box.appendChild(el);
    });
    var wrap = document.getElementById("wrap");
    if (wrap && wrap.parentNode) wrap.parentNode.insertBefore(box, wrap);
  }

  document.addEventListener("pulse:rendered", function (e) {
    var d = e && e.detail, u = d && d._url;
    if (!u || !API) return;
    var m = /^\/([^?]+)\?(.*)$/.exec(u);   // "/<sheet>?offset=..&q=..&f=..&sort=.."
    if (!m) return;
    var p = new URLSearchParams(m[2]), q = new URLSearchParams();
    if (p.get("q")) q.set("q", p.get("q"));
    if (p.get("f")) q.set("f", p.get("f"));
    var mine = ++seq;
    fetch(API + "/" + m[1] + "/kpi?" + q.toString(), { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { if (mine === seq) draw(j && j.tiles); })
      .catch(function () { if (mine === seq) draw(null); });
  });
})();
