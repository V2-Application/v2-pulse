(function () {
  // LORRY RUNNING KM - ONE LINER (30-Dec-2026). Every lorry-day of a route comes once from /api/v1/lorry-running-km/days; the dates and the filter
  // bar decide the rows, and the cards, charts and tables are all counted from those same rows, with the report's own rules:
  //   no dates = the newest day; productivity = Act km / BGT km, hold days with their full BGT km, GPS-problem days left out (BGT 0);
  //   total hold vehicle = Act km under 50; a band starts at its lower limit (exactly 25 % is in 25 - 50 %).
  // A filter on a column of the vehicle table picks the lorries, and the cards, charts and the date-wise table follow them; a filter on the
  // date-wise table picks its days only (30-Dec-2026).
  // A card or a band clicked narrows the vehicle list only. The address keeps route, dates and filters, so Copy link and the Report tab follow them.
  var $ = function (id) { return document.getElementById(id); };
  var ROUTES = [["dc-hub", "DC TO HUB"], ["hub-store", "HUB TO STORE"]];
  var BANDS = [["b1", "0 - 25%", 0, 0.25, "#d64545"], ["b2", "25 - 50%", 0.25, 0.5, "#e88a8a"], ["b3", "50 - 75%", 0.5, 0.75, "#f3c4c4"], ["b4", "75% and above", 0.75, Infinity, "#3fae5a"], ["x", "Not counted (GPS problem)", 0, 0, "#9aa4b2"]];
  var MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var route = "dc-hub", data = {}, F = {}, pick = null, shown = 100, sort = { k: "P", d: 1 }, seq = 0, CF = { v: {}, d: {} }, pop = null;
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function n(v) { return v == null ? "—" : Number(v).toLocaleString("en-IN", { maximumFractionDigits: 1 }); }
  function pct(v) { return v == null ? "—" : Math.round(v * 100) + "%"; }
  function dt(s) { return s ? s.slice(8, 10) + "-" + MON[+s.slice(5, 7) - 1] + "-" + s.slice(0, 4) : ""; }
  function short(s) { return dt(s).slice(0, 6); }
  function sum(a, k) { return a.reduce(function (t, r) { return t + (r[k] || 0); }, 0); }
  function group(a, k) { var g = {}; a.forEach(function (r) { (g[r[k]] = g[r[k]] || []).push(r); }); return g; }
  function rate(a) { var b = sum(a, "BGT_KM"); return b ? sum(a, "ACT_KM") / b : null; }
  function kind(s) { return s === "RUNNING" ? "R" : s === "HOLD" || s === "NO GPS" ? "H" : "X"; }

  // ---- address <-> page
  function read() {
    var u = new URLSearchParams(location.search); route = u.get("route") === "hub-store" ? "hub-store" : "dc-hub"; F = {};
    ["from", "to", "USE_TYPE", "VEHICLE_SIZE", "TPT", "q"].forEach(function (k) { if (u.get(k)) F[k] = u.get(k); });
    ["from", "to"].forEach(function (k) { if (F[k] && !/^\d{4}-\d{2}-\d{2}$/.test(F[k])) delete F[k]; });
  }
  function write() {
    var u = new URLSearchParams(); if (route !== "dc-hub") u.set("route", route); Object.keys(F).forEach(function (k) { if (F[k]) u.set(k, F[k]); });
    history.replaceState(null, "", location.pathname + (u.toString() ? "?" + u : "")); $("toRep").href = report();
  }
  function report(lorry) {   // the Report tab: the same route, dates and filters
    var f = [], u = new URLSearchParams();
    if (F.from && F.from === F.to) f.push({ col: "RUN_DATE", op: "eq", value: F.from });
    else { if (F.from) f.push({ col: "RUN_DATE", op: "gte", value: F.from }); if (F.to) f.push({ col: "RUN_DATE", op: "lte", value: F.to }); }
    ["USE_TYPE", "VEHICLE_SIZE", "TPT"].forEach(function (k) { if (F[k]) f.push({ col: k, op: "in", value: [F[k]] }); });
    if (lorry) f.push({ col: "LORRY_NO", op: "eq", value: lorry }); else if (F.q) f.push({ col: "LORRY_NO", op: "contains", value: F.q });
    if (f.length) u.set("f", JSON.stringify(f));
    return "/masters/view/scm-lorry-running-km-" + route + (f.length ? "?" + u : "");
  }

  // ---- rows of the selection
  function side(r) { return (!F.USE_TYPE || r.USE_TYPE === F.USE_TYPE) && (!F.VEHICLE_SIZE || r.VEHICLE_SIZE === F.VEHICLE_SIZE) && (!F.TPT || r.TPT === F.TPT) && (!F.q || r.LORRY_NO.toUpperCase().indexOf(F.q.toUpperCase()) >= 0); }
  function select() {
    var D = data[route], all = D.rows.filter(side), last = all.length ? all[0].RUN_DATE : D.last, a = F.from || F.to ? F.from || "0" : last, z = F.from || F.to ? F.to || "9" : last;
    var A = all.filter(function (r) { return r.RUN_DATE >= a && r.RUN_DATE <= z; }), ds = Object.keys(group(A, "RUN_DATE")).sort();
    var one = ds.length === 1 || !(F.from || F.to), end = ds[ds.length - 1] || last;
    // the day chart and table: the selected days; for a single day its month up to that day
    var T = one ? all.filter(function (r) { return r.RUN_DATE >= end.slice(0, 8) + "01" && r.RUN_DATE <= end; }) : A;
    return { A: A, T: T, one: one, from: ds[0] || end, to: end, txt: one || ds.length < 2 ? short(end) : short(ds[0]) + " to " + short(end) };
  }
  function places(r) { return String(r.HALTING_LOCATION || "").split(" | ").map(function (x) { var m = /^(.*) ([\d.]+) h(?: \(.*\))?$/.exec(x); return m ? [m[1], +m[2]] : null; }).filter(Boolean); }
  function vehicles(A) {
    var g = group(A, "LORRY_NO");
    return Object.keys(g).map(function (k) {
      var a = g[k], t = a[0], h = a.filter(function (r) { return r.HALTING_HRS != null; }), by = {}, top = "", c = { R: 0, H: 0, X: 0 };
      a.forEach(function (r) { c[kind(r.DAY_STATUS)]++; places(r).forEach(function (p) { by[p[0]] = (by[p[0]] || 0) + p[1]; }); });
      Object.keys(by).forEach(function (p) { if (!top || by[p] > by[top]) top = p; });
      var p = Math.round((rate(a) || 0) * 1e4) / 1e4, bad = !c.R && !c.H;
      return { LORRY_NO: k, VEHICLE_SIZE: t.VEHICLE_SIZE, USE_TYPE: t.USE_TYPE, TPT: t.TPT, S: t.DAY_STATUS, R: sum(a, "RUNNING_CNT"), H: sum(a, "HOLD_CNT"), LT50: a.some(function (r) { return (r.ACT_KM || 0) < 50; }),
        BGT_KM: sum(a, "BGT_KM"), ACT_KM: Math.round(sum(a, "ACT_KM") * 10) / 10, P: bad ? null : p, HALT: h.length ? Math.round(sum(h, "HALTING_HRS") * 10) / 10 : null, RUN: h.length ? Math.round(sum(h, "RUNNING_HRS") * 10) / 10 : null,
        LOC: top ? top + " (" + n(by[top]) + " h)" : "", PLACE: top, WHY: t.HOLD_REASON, B: bad ? "x" : BANDS.filter(function (b) { return p >= b[2] && p < b[3]; })[0][0] };
    });
  }
  var T = { run: function (v) { return v.R > 0; }, hold: function (v) { return v.LT50; }, zero: function (v) { return !v.ACT_KM; } };
  BANDS.forEach(function (b) { T[b[0]] = function (v) { return v.B === b[0]; }; });

  // ---- tabs, filters
  function tabs() {
    $("tabs").innerHTML = ROUTES.map(function (x) { return '<button type="button" data-v="' + x[0] + '" aria-pressed="' + (route === x[0]) + '">' + x[1] + "</button>"; }).join("");
    $("tabs").querySelectorAll("[data-v]").forEach(function (b) { b.onclick = function () { route = b.getAttribute("data-v"); delete F.USE_TYPE; delete F.VEHICLE_SIZE; delete F.TPT; CF = { v: {}, d: {} }; shut(); pick = null; shown = 100; load(); }; });
  }
  function bar(s) {
    var D = data[route], h = '<span class="fi" aria-hidden="true">▽</span>', lim = ' min="' + D.first + '" max="' + D.last + '"';
    h += '<label class="ol-chip' + (F.from ? " on" : "") + '">From: <input type="date" data-k="from"' + lim + ' value="' + esc(F.from || "") + '"></label><label class="ol-chip' + (F.to ? " on" : "") + '">To: <input type="date" data-k="to"' + lim + ' value="' + esc(F.to || "") + '"></label>';
    [["USE_TYPE", "DC"], ["VEHICLE_SIZE", "Vehicle size"], ["TPT", "Transporter"]].forEach(function (f) {
      var o = Object.keys(group(D.rows, f[0])).filter(function (v) { return v !== "null" && v; }).sort(); if (o.length < 2 && !F[f[0]]) return;
      h += '<label class="ol-chip' + (F[f[0]] ? " on" : "") + '">' + f[1] + ': <select data-k="' + f[0] + '"><option value="">All</option>' + o.map(function (v) { return '<option value="' + esc(v) + '"' + (v === F[f[0]] ? " selected" : "") + ">" + esc(v) + "</option>"; }).join("") + "</select></label>";
    });
    h += '<label class="ol-chip' + (F.q ? " on" : "") + '">Lorry no: <input type="search" data-k="q" placeholder="e.g. HR55" value="' + esc(F.q || "") + '"></label><button type="button" class="ol-clear" id="clr"' + (Object.keys(F).some(function (k) { return F[k]; }) || pick || on("v") || on("d") ? "" : " disabled") + ">Clear filters</button>" +
      '<span class="ol-show">Showing <b>' + (s.one ? dt(s.to) + (F.from || F.to ? "" : " (latest day)") : dt(s.from) + " to " + dt(s.to)) + "</b></span>";
    $("bar").innerHTML = h;
    $("bar").querySelectorAll("[data-k]").forEach(function (e) { e.onchange = function () { F[e.getAttribute("data-k")] = e.value.trim(); if (F.from && F.to && F.from > F.to) F[e.getAttribute("data-k") === "from" ? "to" : "from"] = e.value; shown = 100; draw(); }; });
    $("clr").onclick = function () { F = {}; CF = { v: {}, d: {} }; shut(); pick = null; shown = 100; draw(); };
  }

  // ---- column filters: {in: [values]} on a text column, {min, max} on a number column (percent columns in %)
  var FUN = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round" aria-hidden="true"><path d="M3 5h18l-7 8.5V20l-4-2v-4.5z"/></svg>';
  function on(t) { return Object.keys(CF[t]).length; }
  function raw(r, c) { var v = c[0] === "LOC" ? r.PLACE : r[c[0]]; return c[0] === "D" ? dt(v) : c[2] === "p" && v != null ? Math.round(v * 1000) / 10 : c[2] && v != null ? Math.round(v * 10) / 10 : v == null || v === "" ? c[2] ? null : "(blank)" : v; }
  function ok(r, C, f, skip) {
    return C.every(function (c) {
      var x = f[c[0]]; if (!x || c[0] === skip) return true; var v = raw(r, c);
      return x.in ? x.in.indexOf(v) >= 0 : v != null && (x.min == null || v >= x.min) && (x.max == null || v <= x.max);
    });
  }
  function prune(t, C) { Object.keys(CF[t]).forEach(function (k) { if (!C.some(function (c) { return c[0] === k; })) delete CF[t][k]; }); }   // a column this view does not have
  function fun(t, c) { return '<button type="button" class="fn' + (CF[t][c[0]] ? " on" : "") + '" data-f="' + t + ":" + c[0] + '" aria-haspopup="dialog" title="Filter ' + esc(c[1]) + '" aria-label="Filter ' + esc(c[1]) + '">' + FUN + "</button>"; }
  function chips(t, C) {
    return C.filter(function (c) { return CF[t][c[0]]; }).map(function (c) {
      var x = CF[t][c[0]], v = x.in ? x.in.length > 2 ? x.in.length + " picked" : x.in.join(", ") : x.min != null && x.max != null ? n(x.min) + " to " + n(x.max) : x.min != null ? "from " + n(x.min) : "up to " + n(x.max);
      return '<button type="button" class="fc" data-x="' + t + ":" + c[0] + '" title="Remove this filter"><b>' + c[1] + "</b> " + esc(v) + " ✕</button>"; }).join("");
  }
  function shut() { if (pop) { pop.remove(); pop = null; } }
  function funs(box, t, C, all) {
    box.querySelectorAll("[data-x]").forEach(function (b) { b.onclick = function () { delete CF[t][b.getAttribute("data-x").split(":")[1]]; shut(); redo(); }; });
    box.querySelectorAll("[data-f]").forEach(function (b) { b.onclick = function (e) { e.stopPropagation(); var k = b.getAttribute("data-f"), same = pop && pop.k === k; shut(); if (!same) open(b, k, t, C.filter(function (c) { return t + ":" + c[0] === k; })[0], C, all); }; });
  }
  function redo() { var a = {}; ["list", "days"].forEach(function (i) { var w = $(i).querySelector(".ol-tw"); a[i] = w ? w.scrollLeft : 0; }); shown = 100; draw(); ["list", "days"].forEach(function (i) { var w = $(i).querySelector(".ol-tw"); if (w) w.scrollLeft = a[i]; }); }
  function open(b, key, t, c, C, all) {
    var k = c[0], x = CF[t][k] || {}, q = b.getBoundingClientRect(), h = '<div class="ph"><b>' + esc(c[1]) + '</b><button type="button" class="ol-link" data-a="clear">Clear</button><button type="button" class="ol-link" data-a="close" aria-label="Close">✕</button></div>';
    pop = document.createElement("div"); pop.k = key; pop.className = "fp"; pop.setAttribute("role", "dialog"); pop.setAttribute("aria-label", "Filter " + c[1]);
    if (c[2]) h += '<div class="pn"><label>From <input type="number" step="any" data-m="min" value="' + (x.min == null ? "" : x.min) + '"></label><label>To <input type="number" step="any" data-m="max" value="' + (x.max == null ? "" : x.max) + '"></label></div>';
    else {
      var cn = {}, order = []; all.forEach(function (r) { var v = raw(r, c); if (!(v in cn)) { cn[v] = 0; order.push(v); } if (ok(r, C, CF[t], k)) cn[v]++; }); if (k !== "D") order.sort();
      order = order.filter(function (v) { return cn[v] || x.in && x.in.indexOf(v) >= 0; });
      h += (order.length > 8 ? '<input type="search" class="ps" placeholder="Search" aria-label="Search the list">' : "") + '<div class="pl">' + order.map(function (v) { return '<label><input type="checkbox" value="' + esc(v) + '"' + (x.in && x.in.indexOf(v) >= 0 ? " checked" : "") + "><span>" + esc(v) + "</span><i>" + cn[v] + "</i></label>"; }).join("") + "</div>";
    }
    pop.innerHTML = h; document.body.appendChild(pop);
    pop.style.left = Math.max(8, Math.min(q.left - 8, innerWidth - pop.offsetWidth - 12)) + "px"; pop.style.top = Math.max(8, Math.min(q.bottom + 6, innerHeight - pop.offsetHeight - 8)) + "px";
    pop.querySelectorAll("[data-m]").forEach(function (e) { e.onchange = function () {
      var o = {}; pop.querySelectorAll("[data-m]").forEach(function (i) { if (i.value !== "" && !isNaN(+i.value)) o[i.getAttribute("data-m")] = +i.value; });
      if (Object.keys(o).length) CF[t][k] = o; else delete CF[t][k]; redo(); }; });
    pop.querySelectorAll("[type=checkbox]").forEach(function (e) { e.onchange = function () {
      var L = [].filter.call(pop.querySelectorAll("[type=checkbox]"), function (i) { return i.checked; }).map(function (i) { return i.value; });
      if (L.length) CF[t][k] = { in: L }; else delete CF[t][k]; redo(); }; });
    var f = pop.querySelector(".ps"); if (f) f.oninput = function () { var w = f.value.trim().toUpperCase(); pop.querySelectorAll(".pl label").forEach(function (l) { l.hidden = l.querySelector("span").textContent.toUpperCase().indexOf(w) < 0; }); };
    pop.querySelector('[data-a="clear"]').onclick = function () { delete CF[t][k]; shut(); redo(); }; pop.querySelector('[data-a="close"]').onclick = shut;
    var i1 = pop.querySelector("input"); if (i1) i1.focus();
  }
  document.addEventListener("mousedown", function (e) { if (pop && !pop.contains(e.target) && !(e.target.closest && e.target.closest("[data-f]"))) shut(); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") shut(); });
  document.addEventListener("scroll", function (e) { if (pop && !pop.contains(e.target) && Date.now() - (pop.t || (pop.t = Date.now())) > 400) shut(); }, true);

  // ---- cards
  function cards(s, V) {
    var A = s.A, N = V.length, lt = V.filter(T.hold).length, z = V.filter(T.zero).length, p = rate(A), act = sum(A, "ACT_KM"), H = A.filter(function (r) { return r.HALTING_HRS != null; }), t = " (" + s.txt + ")";
    var L = [["all", "Total vehicle" + t, n(N), s.one ? "Running: " + n(N - lt) + " · Hold: " + n(lt) : "Running days: " + n(sum(A, "RUNNING_CNT")) + " · Hold days: " + n(sum(A, "HOLD_CNT"))],
      ["run", (s.one ? "Running lorries" : "Running days") + t, n(sum(A, "RUNNING_CNT")), "Hold: " + n(sum(A, "HOLD_CNT")) + " · GPS km < 30 = hold"],
      ["hold", "Total hold vehicle" + t, n(lt), "Act km under 50 on " + (s.one ? "the day" : "at least one day"), lt ? "bad" : "good"],
      ["zero", "Zero Act km vehicles" + t, n(z), s.one ? "Act km 0 on the day" : "Act km 0 on every selected day", z ? "bad" : "good"],
      [null, "Act running km" + t, n(act), "BGT km: " + n(sum(A, "BGT_KM"))],
      [null, "Avg km per vehicle" + t, N ? n(act / N) : "—", "Act running km / total vehicles"],
      [null, "Productivity %" + t, pct(p), "Act km / BGT km · hold days included" + (s.one ? " · MTD " + pct(rate(s.T)) : ""), p != null && p >= 0.75 ? "good" : "bad"],
      [null, "Avg halting hours a day" + t, H.length ? n(sum(H, "HALTING_HRS") / H.length) : "—", "Running: " + (H.length ? n(sum(H, "RUNNING_HRS") / H.length) : "—") + " h · known for " + n(H.length) + " of " + n(A.length) + " lorry-days"]];
    $("cards").innerHTML = L.map(function (x) {
      var i = '<div class="l" title="' + esc(x[1]) + '">' + esc(x[1]) + '</div><div class="v">' + x[2] + '</div><div class="s" title="' + esc(x[3]) + '">' + esc(x[3]) + "</div>", k = "ol-card" + (x[4] ? " " + x[4] : "");
      return x[0] ? '<button type="button" class="' + k + '" data-c="' + x[0] + '" data-n="' + esc(x[1]) + '" aria-pressed="' + !!(pick && pick.c === x[0]) + '">' + i + "</button>" : '<div class="' + k + '">' + i + "</div>";
    }).join("");
    clicks($("cards"));
  }
  function clicks(box) { box.querySelectorAll("[data-c]").forEach(function (b) { b.onclick = function () { var c = b.getAttribute("data-c"); pick = c === "all" || pick && pick.c === c ? null : { c: c, n: b.getAttribute("data-n") }; shown = 100; draw(); $("list").scrollIntoView({ block: "nearest" }); }; }); }

  // ---- charts
  function charts(s, V) {
    if (!s.A.length) { $("ol-charts").innerHTML = ""; return; }
    var g = group(s.T, "RUN_DATE"), ks = Object.keys(g).sort(), days = [];
    for (var d = Date.parse(ks[0]); d <= Date.parse(ks[ks.length - 1]); d += 864e5) days.push(new Date(d).toISOString().slice(0, 10));
    var mx = Math.max.apply(null, days.map(function (k) { return g[k] ? rate(g[k]) || 0 : 0; })) || 1, step = Math.ceil(days.length / 15);
    var h = '<div class="ic ic-wide"><h2>Productivity by day</h2><div class="ic-s">Act km / BGT km of all lorries, hold days included · highest day ' + pct(mx) + " · click a day to open it</div>" + '<div class="ic-cols">' + days.map(function (k) {
      var a = g[k]; if (!a) return '<div class="day" style="cursor:default"></div>'; var p = rate(a);
      return '<button type="button" class="day' + (s.one && k === s.to ? " on" : "") + '" data-d="' + k + '" aria-label="' + dt(k) + ", " + pct(p) + '" data-tip="' + esc("<b>" + dt(k) + "</b><br>Productivity: <b>" + (p == null ? "not counted" : pct(p)) + "</b><br>Act km: <b>" + n(sum(a, "ACT_KM")) + "</b><br>BGT km: <b>" + n(sum(a, "BGT_KM")) + "</b><br>Running: <b>" + n(sum(a, "RUNNING_CNT")) + "</b> · Hold: <b>" + n(sum(a, "HOLD_CNT")) + "</b>") + '"><span style="height:' + (p || 0) / mx * 155 + 'px"></span></button>';
    }).join("") + '</div><div class="ic-ax">' + days.map(function (k, i) { return "<span>" + (i % step ? "" : short(k).replace("-", " ")) + "</span>"; }).join("") + "</div></div>";
    var c = {}; V.forEach(function (v) { c[v.B] = (c[v.B] || 0) + 1; }); var cm = Math.max.apply(null, BANDS.map(function (b) { return c[b[0]] || 0; })) || 1;
    h += '<div class="ic"><h2>Vehicles by productivity</h2><div class="ic-s">' + n(V.length) + " vehicles, " + esc(s.txt) + " · click a band to list it</div>" + BANDS.filter(function (b) { return b[0] !== "x" || c.x; }).map(function (b) {
      var v = c[b[0]] || 0; return '<button type="button" class="ic-r band" data-c="' + b[0] + '" data-n="' + esc(b[1]) + '" aria-pressed="' + !!(pick && pick.c === b[0]) + '"' + (v ? "" : " disabled") + '><span class="n" title="' + esc(b[1]) + '">' + esc(b[1]) + '</span><div class="ic-bar">' + (v ? '<span style="background:' + b[4] + ";width:" + v / cm * 100 + '%"></span>' : "") + '</div><span class="v">' + n(v) + "</span></button>"; }).join("") + "</div>";
    var L = {}; s.A.forEach(function (r) { places(r).forEach(function (p) { var o = L[p[0]] = L[p[0]] || { h: 0, v: {} }; o.h += p[1]; o.v[r.LORRY_NO] = 1; }); });
    var lk = Object.keys(L).sort(function (x, y) { return L[y].h - L[x].h; }).slice(0, 8);
    h += '<div class="ic"><h2>Halting location</h2><div class="ic-s">Halting hours of all lorries, top 8 places · ' + esc(s.txt) + "</div>" + (lk.length ? lk.map(function (k) {
      return '<div class="ic-r" data-tip="' + esc("<b>" + esc(k) + "</b><br>Halting hours: <b>" + n(L[k].h) + "</b><br>Lorries: <b>" + Object.keys(L[k].v).length + "</b>") + '"><span class="n">' + esc(k) + '</span><div class="ic-bar"><span style="background:#257de0;width:' + L[k].h / L[lk[0]].h * 100 + '%"></span></div><span class="v">' + n(Math.round(L[k].h)) + " h</span></div>"; }).join("") : '<div class="ic-na">GPS sent no halt for this selection.</div>') + "</div>";
    $("ol-charts").innerHTML = h; clicks($("ol-charts")); dayClicks($("ol-charts"));
  }
  function dayClicks(box) { box.querySelectorAll("[data-d]").forEach(function (b) { b.onclick = function () { F.from = F.to = b.getAttribute("data-d"); pick = null; shown = 100; draw(); scrollTo(0, 0); }; }); }

  // ---- tables
  function cell(c, v) { return v == null || v === "" ? "—" : c[2] === "p" ? pct(v) : c[2] ? n(v) : esc(v); }
  function vcols(s) {
    return [["LORRY_NO", "LORRY NO"], ["VEHICLE_SIZE", "VEHICLE SIZE"], ["USE_TYPE", "DC"], ["TPT", "TPT"]].concat(s.one ? [["S", "STATUS"]] : [["R", "RUNNING DAYS", 1], ["H", "HOLD DAYS", 1]], [["BGT_KM", "BGT KM", 1], ["ACT_KM", "ACT KM", 1], ["P", "PRODUCTIVITY %", "p"], ["HALT", "HALTING HOURS", 1], ["RUN", "RUNNING HOURS", 1], ["LOC", "MAIN HALTING LOCATION"]], s.one ? [["WHY", "HOLD REASON"]] : []);
  }
  function list(s, V, V0) {
    var C = vcols(s);
    if (!C.some(function (c) { return c[0] === sort.k; })) sort = { k: "P", d: 1 };
    var b = (pick ? V.filter(T[pick.c]) : V).slice().sort(function (x, y) { var p = x[sort.k], q = y[sort.k], e = x.LORRY_NO < y.LORRY_NO ? -1 : 1; if (p == null || p === "") return q == null || q === "" ? e : 1; if (q == null || q === "") return -1; return p < q ? -sort.d : p > q ? sort.d : e; });
    $("list").hidden = false;
    $("list").innerHTML = '<div class="ol-bh"><h2>Vehicles · ' + esc(s.txt) + (pick ? " · " + esc(pick.n) : "") + '</h2><span class="ol-n">' + n(b.length) + " vehicles · click a lorry to open it in the report</span>" + chips("v", C) + (pick ? '<button type="button" class="ol-link" id="unp">Show all vehicles</button>' : "") + '<span class="sp"></span>' + xb("x2") + "</div>" +
      ('<div class="ol-tw"><table class="ol-t"><thead><tr>' + C.map(function (c) { return "<th" + (c[2] ? ' class="n"' : "") + ' aria-sort="' + (sort.k === c[0] ? sort.d > 0 ? "ascending" : "descending" : "none") + '"><button type="button" data-s="' + c[0] + '">' + c[1] + (sort.k === c[0] ? '<span class="ar">' + (sort.d > 0 ? "▲" : "▼") + "</span>" : "") + "</button>" + fun("v", c) + "</th>"; }).join("") + "</tr></thead><tbody>" +
        b.slice(0, shown).map(function (v) { return "<tr>" + C.map(function (c) { var t = cell(c, v[c[0]]); return c[0] === "LORRY_NO" ? '<td><a href="' + esc(report(v.LORRY_NO)) + '"><b>' + t + "</b></a></td>" : '<td class="' + (c[2] ? "n" : "") + (c[2] === "p" && v.P != null && v.P < 0.5 ? " neg" : "") + '" title="' + t + '">' + t + "</td>"; }).join("") + "</tr>"; }).join("") + "</tbody></table></div>" +
        (b.length > shown ? '<div class="ol-more"><button type="button" class="ol-btn" id="more">Show 200 more</button>Showing ' + shown + " of " + n(b.length) + "</div>" : "") + (b.length ? "" : '<div class="ol-na">No vehicles match this selection.</div>'));
    if ($("unp")) $("unp").onclick = function () { pick = null; draw(); };
    if ($("more")) $("more").onclick = function () { shown += 200; list(s, V, V0); };
    $("list").querySelectorAll("[data-s]").forEach(function (e) { e.onclick = function () { var k = e.getAttribute("data-s"); sort = { k: k, d: sort.k === k ? -sort.d : 1 }; list(s, V, V0); }; });
    funs($("list"), "v", C, V0);
    wire("x2", "Vehicles " + s.txt + (pick ? " - " + pick.n : ""), C, function () { return b.map(function (v) { return C.map(function (c) { var x = v[c[0]]; return c[2] === "p" && x != null ? Math.round(x * 1000) / 10 : x; }); }); });
  }
  function dayTable(s) {
    var g = group(s.T, "RUN_DATE"), ks = Object.keys(g).sort().reverse(), C = [["D", "DATE"], ["N", "TOTAL VEHICLE", 1], ["R", "RUNNING", 1], ["H", "HOLD", 1], ["L", "ACT KM UNDER 50", 1], ["B", "BGT KM", 1], ["A", "ACT KM", 1], ["V", "AVG KM", 1], ["P", "PRODUCTIVITY %", "p"], ["HH", "AVG HALTING HOURS", 1], ["RH", "AVG RUNNING HOURS", 1]];
    var row = function (a, k) { var h = a.filter(function (r) { return r.HALTING_HRS != null; }), N = a.length, act = Math.round(sum(a, "ACT_KM") * 10) / 10; return { D: k, N: N, R: sum(a, "RUNNING_CNT"), H: sum(a, "HOLD_CNT"), L: a.filter(function (r) { return (r.ACT_KM || 0) < 50; }).length, B: sum(a, "BGT_KM"), A: act, V: act / N, P: rate(a), HH: h.length ? sum(h, "HALTING_HRS") / h.length : null, RH: h.length ? sum(h, "RUNNING_HRS") / h.length : null }; };
    var R0 = ks.map(function (k) { return row(g[k], k); }), R = R0.filter(function (r) { return ok(r, C, CF.d); }); $("days").hidden = !R0.length; if (!R0.length) return;
    $("days").innerHTML = '<div class="ol-bh"><h2>Date-wise</h2><span class="ol-n">' + (R.length < R0.length ? R.length + " of " : "") + ks.length + " days" + (s.one ? ", month up to " + short(s.to) : "") + ' · newest first · click a day to open it</span>' + chips("d", C) + '<span class="sp"></span>' + xb("x1") + '</div><div class="ol-tw"><table class="ol-t"><thead><tr>' + C.map(function (c) { return "<th" + (c[2] ? ' class="n"' : "") + ">" + c[1] + fun("d", c) + "</th>"; }).join("") + "</tr></thead><tbody>" +
      R.map(function (r) { return "<tr" + (s.one && r.D === s.to ? ' class="cur"' : "") + ">" + C.map(function (c) { return c[0] === "D" ? '<td><button type="button" data-d="' + r.D + '">' + dt(r.D) + "</button></td>" : '<td class="n">' + cell(c, r[c[0]]) + "</td>"; }).join("") + "</tr>"; }).join("") + "</tbody></table></div>" + (R.length ? "" : '<div class="ol-na">No days match these filters.</div>');
    dayClicks($("days")); funs($("days"), "d", C, R0);
    wire("x1", "Date-wise", C, function () { return R.map(function (r) { return C.map(function (c) { var x = r[c[0]]; return x == null ? null : c[2] === "p" ? Math.round(x * 1000) / 10 : c[2] ? Math.round(x * 10) / 10 : x; }); }); });
  }

  // ---- Excel (the app's own builder, loaded on the first click)
  function xb(id) { return data[route].canX ? '<button type="button" class="ol-btn" id="' + id + '" title="Download this table as Excel" aria-label="Download this table as Excel"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12M7 10l5 5 5-5M4 20h16"/></svg></button>' : ""; }
  function lib() { return window.__pulseXlsxBook ? Promise.resolve() : new Promise(function (ok, no) { var s = document.createElement("script"); s.src = "/assets/pulse-misxl.js?v=20261230ee1"; s.onload = ok; s.onerror = function () { no(new Error("Excel builder not loaded.")); }; document.head.appendChild(s); }); }
  function wire(id, nm, C, get) {
    if (!$(id)) return;
    $(id).onclick = function () {
      lib().then(function () { return window.__pulseXlsxBook([{ name: nm.replace(/[^\w %-]/g, "").slice(0, 31), h: C.map(function (c) { return c[1]; }), R: get() }]); }).then(function (blob) {
        var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "LORRY RUNNING KM " + ROUTES.filter(function (r) { return r[0] === route; })[0][1] + " - " + nm.replace(/[^\w %-]/g, "") + ".xlsx";
        document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 6e4);
      }).catch(function (e) { alert("Download failed: " + (e && e.message || e)); });
    };
  }

  function draw() {
    write(); tabs(); var D = data[route]; if (!D) return;
    $("h1").textContent = "LORRY RUNNING KM " + ROUTES.filter(function (r) { return r[0] === route; })[0][1] + " - One liner";
    $("sub").innerHTML = "<span>Source <b>GPS daily km, 14-Nov-2026 onwards</b></span><span>Halting / running hours are <b>an estimate</b> (running = 24 - halting)</span><span>Data as of <b>" + esc(D.asof || "-") + "</b></span>";
    var s = select(), V0 = vehicles(s.A), C = vcols(s), V = V0; prune("v", C);
    if (on("v")) {   // the lorries picked in the vehicle table: everything on the page counts only them
      var L = {}; V = V0.filter(function (v) { return ok(v, C, CF.v); }); V.forEach(function (v) { L[v.LORRY_NO] = 1; });
      s.A = s.A.filter(function (r) { return L[r.LORRY_NO]; }); s.T = s.T.filter(function (r) { return L[r.LORRY_NO]; });
    }
    bar(s); cards(s, V); charts(s, V); list(s, V, V0); dayTable(s);
  }
  function load() {
    write(); tabs(); if (data[route]) return draw();
    var me = ++seq, r = route; $("bar").innerHTML = $("ol-charts").innerHTML = ""; $("list").hidden = $("days").hidden = true; $("sub").textContent = "Loading…"; $("cards").innerHTML = new Array(9).join('<div class="ol-skel"></div>');
    fetch("/api/v1/lorry-running-km/days?route=" + r, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (x) {
      if (x.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
      if (!x.ok) return x.json().catch(function () { return {}; }).then(function (j) { throw new Error(j.detail || "Could not load (" + x.status + ")."); });
      return x.json();
    }).then(function (j) {
      var R = j.rows.map(function (a) { var o = {}; j.columns.forEach(function (c, i) { o[c] = a[i]; }); o.RUN_DATE = String(o.RUN_DATE).slice(0, 10); return o; });   // newest first
      if (!R.length) throw new Error("No rows in this report.");
      data[r] = { rows: R, canX: j.can_export, asof: R[0].LAST_REFRESHED, last: R[0].RUN_DATE, first: R[R.length - 1].RUN_DATE }; if (me === seq) draw();
    }).catch(function (e) { if (me !== seq) return; $("cards").innerHTML = ""; $("sub").textContent = ""; $("list").hidden = false; $("list").innerHTML = '<div class="ol-err">' + esc(e.message || e) + "</div>"; });
  }

  var tip = $("tip");
  document.addEventListener("mousemove", function (e) {
    var t = e.target.closest && e.target.closest("[data-tip]"); if (!t) { tip.hidden = true; return; }
    tip.innerHTML = t.getAttribute("data-tip"); tip.hidden = false;
    var x = e.clientX + 14, y = e.clientY + 14; if (x + tip.offsetWidth > innerWidth - 8) x = e.clientX - tip.offsetWidth - 14; if (y + tip.offsetHeight > innerHeight - 8) y = e.clientY - tip.offsetHeight - 14;
    tip.style.left = Math.max(4, x) + "px"; tip.style.top = Math.max(4, y) + "px";
  });
  $("toDash").onclick = function (e) { e.preventDefault(); };
  $("copy").onclick = function () { var b = this; (navigator.clipboard ? navigator.clipboard.writeText(location.href) : Promise.reject()).then(function () { b.textContent = "Copied"; }, function () { b.textContent = "Copy failed"; }); setTimeout(function () { b.textContent = "Copy link"; }, 1600); };
  read(); load();
})();
