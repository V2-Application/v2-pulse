/* SCM > LOG-OPS > MASTER reports (/scm-master/<code>) KPI cards (16-Dec-2026, V64150: every master folder's report "same format
   structure" as the ALL VEHICLE MASTER REPORT - cards on top that change with the column filters). After /sop-checklist/app.js draws a
   sheet it sends "pulse:rendered" with the data it drew and the request it made (detail._url: the sheet, its search box and every column
   filter). The cards are asked for with that same search and those filters: GET <api>/<sheet>/kpi - counted on the server over ALL the
   rows they leave (the page shows 200 rows at a time). Which cards a sheet has: snowflake/scm-masters/load_scm_masters.py.
   30-Dec-2026: a card with "pick" (scm_masters.KPI_PICK, CLA HIERARCHY's DESIGNATIONS) opens on click into its values, each with its
   row count; a click on one filters the table on it ("pulse:filter", app.js), a click on it again (or on ALL) takes the filter off. */
(function () {
  var API = document.body.getAttribute("data-api") || "", seq = 0;
  var open = {};      // card label -> its value list is open (kept while the filters / tabs change)
  var css = false;

  function style() {
    if (css) return;
    css = true;
    var s = document.createElement("style");
    s.textContent =
      "#scmm-tiles button{font:inherit;color:inherit;text-align:left;cursor:pointer}" +
      "#scmm-tiles .rs-tile.pk{position:relative;padding-right:30px;border-radius:0}" +
      "#scmm-tiles .rs-tile.pk:hover,#scmm-tiles .rs-tile.pk[aria-expanded=true]{box-shadow:inset 0 0 0 1px var(--brand)}" +
      "#scmm-tiles .rs-tile.pk .l,#scmm-tiles .rs-tile.pk .v{display:block}" +
      "#scmm-tiles .rs-tile.pk .v small{font-size:12px;color:var(--muted)}" +
      "#scmm-tiles .rs-tile.pk .ar{position:absolute;right:10px;top:50%;transform:translateY(-50%);color:var(--brand);font-size:14px}" +
      "#scmm-tiles .pklist{grid-column:1/-1;order:9;background:var(--surface);border:1px solid var(--brand);padding:8px 10px}" +
      "#scmm-tiles .pklist .h{font-size:11.5px;color:var(--muted);margin-bottom:6px}" +
      "#scmm-tiles .pkgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:6px;max-height:230px;overflow:auto}" +
      "#scmm-tiles .pkv{display:flex;align-items:center;gap:8px;padding:5px 8px;border:1px solid var(--line);background:var(--surface);" +
      "font-size:12.5px;line-height:1.3;min-width:0}" +
      "#scmm-tiles .pkv span{flex:1;min-width:0;overflow-wrap:anywhere}" +
      "#scmm-tiles .pkv b{font-variant-numeric:tabular-nums}" +
      "#scmm-tiles .pkv:hover{border-color:var(--brand);background:var(--surface-2)}" +
      "#scmm-tiles .pkv[aria-pressed=true]{background:var(--brand);border-color:var(--brand);color:var(--bg)}" +
      "#scmm-tiles button:focus-visible{outline:2px solid var(--brand);outline-offset:-2px}";
    document.head.appendChild(s);
  }

  function add(parent, tag, cls, text) {
    var x = document.createElement(tag);
    if (cls) x.className = cls;
    if (text !== undefined) x.textContent = text;
    parent.appendChild(x);
    return x;
  }

  function filterOn(col, values) {
    if (document.body.classList.contains("dash")) {   // the Dashboard view hides the table the click filters: show the table
      var b = document.querySelector('[data-view="table"]');
      if (b) b.click();
    }
    document.dispatchEvent(new CustomEvent("pulse:filter", { detail: { col: col, values: values } }));
  }

  // the card's total, and under the cards its values: ALL, then each value with its rows
  function pickCard(box, t, f) {
    style();
    var p = t.pick, sel = f[p.col], n = p.vals.filter(function (v) { return v[0] !== "(BLANK)"; }).length;
    var on = function (v) { return !!sel && v[2].some(function (r) { return sel.indexOf(r) >= 0; }); };
    var el = add(box, "button", "rs-tile pk" + (t.c || ""));
    el.type = "button"; el.setAttribute("data-pk", t.l);
    el.title = "Click to see each value with its count";
    add(el, "span", "l", t.l);
    var v = add(el, "span", "v", sel ? t.v + " " : t.v);
    if (sel) add(v, "small", "", "of " + n);
    var ar = add(el, "span", "ar"); ar.setAttribute("aria-hidden", "true");

    var list = add(box, "div", "pklist");
    list.setAttribute("role", "group"); list.setAttribute("aria-label", t.l);
    add(list, "div", "h", t.l + " · click one to filter the table, click it again to show all");
    var grid = add(list, "div", "pkgrid");
    var total = p.vals.reduce(function (a, x) { return a + x[1]; }, 0);
    [["ALL", total, null]].concat(p.vals).forEach(function (x) {
      var b = add(grid, "button", "pkv"), pressed = x[2] ? on(x) : !sel;
      b.type = "button"; b.setAttribute("data-pk", t.l + "|" + x[0]);
      b.setAttribute("aria-pressed", String(pressed));
      add(b, "span", "", x[0]);
      add(b, "b", "", Number(x[1]).toLocaleString("en-IN"));
      b.addEventListener("click", function () {
        var only = pressed && p.vals.filter(on).length === 1;   // the one picked, clicked again: off
        filterOn(p.col, x[2] && !only ? x[2] : null);
      });
    });
    function show() {
      list.hidden = !open[t.l];
      el.setAttribute("aria-expanded", String(!!open[t.l]));
      ar.textContent = open[t.l] ? "▴" : "▾";
    }
    el.addEventListener("click", function () { open[t.l] = !open[t.l]; show(); });
    show();
  }

  function draw(tiles, f) {
    var old = document.getElementById("scmm-tiles");   // its own id: rs-grid.js clears #rs-tiles off its SUMMARY tabs
    var at = old && old.contains(document.activeElement) ? document.activeElement.getAttribute("data-pk") : null;
    var og = old && old.querySelector(".pkgrid"), top = og ? og.scrollTop : 0;
    if (old) old.remove();
    if (!tiles || !tiles.length) return;
    var box = document.createElement("div");
    box.id = "scmm-tiles"; box.className = "rs-tiles";
    tiles.forEach(function (t) {
      if (t.pick) { pickCard(box, t, f || {}); return; }
      var el = document.createElement("div"); el.className = "rs-tile" + (t.c || "");
      if (t.t) el.title = t.t;
      var l = document.createElement("div"); l.className = "l"; l.textContent = t.l;
      var v = document.createElement("div"); v.className = "v"; v.textContent = t.v;
      el.appendChild(l); el.appendChild(v); box.appendChild(el);
    });
    var wrap = document.getElementById("wrap");
    if (wrap && wrap.parentNode) wrap.parentNode.insertBefore(box, wrap);
    var ng = box.querySelector(".pkgrid"); if (ng) ng.scrollTop = top;
    if (at) {   // redrawn after a click: the keyboard stays where it was
      var same = Array.prototype.filter.call(box.querySelectorAll("[data-pk]"), function (x) { return x.getAttribute("data-pk") === at; })[0];
      if (same) same.focus({ preventScroll: true });
    }
  }

  document.addEventListener("pulse:rendered", function (e) {
    var d = e && e.detail, u = d && d._url;
    if (!u || !API) return;
    var m = /^\/([^?]+)\?(.*)$/.exec(u);   // "/<sheet>?offset=..&q=..&f=..&sort=.."
    if (!m) return;
    var p = new URLSearchParams(m[2]), q = new URLSearchParams(), f = {};
    if (p.get("q")) q.set("q", p.get("q"));
    if (p.get("f")) { q.set("f", p.get("f")); try { f = JSON.parse(p.get("f")) || {}; } catch (x) { f = {}; } }
    var mine = ++seq;
    fetch(API + "/" + m[1] + "/kpi?" + q.toString(), { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { if (mine === seq) draw(j && j.tiles, f); })
      .catch(function () { if (mine === seq) draw(null); });
  });
})();
