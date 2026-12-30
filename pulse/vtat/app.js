(function () {
  // VEHICLE TAT - ONE LINER (28-Dec-2026). Every trip comes once from /api/v1/vehicle-tat/trips; the filter bar decides the trips, and the
  // cards, charts, date-wise table and trip list are all counted from those same trips. A card or a day clicked narrows the trip list only.
  // Two views (28-Dec-2026, user: "show the daily data", "all vehicles status"): Daily status (opens first) = every vehicle once, on its last trip
  // up to the picked day, with where it stood that day; Trips = the trip dashboard over a period.
  var $ = function (id) { return document.getElementById(id); };
  var F = {}, rows = [], pick = null, shown = 100, sort = { k: "EXIT_DT", d: -1 }, canX = false, asof = "", view = "day", day = "", today = "";
  var OUT = [   // outcome of a trip: one of four, always in this order
    ["ontime", "Delivered on time", "#0aac23"], ["late", "Delivered late", "#dc3c3d"], ["transit", "In transit", "#257de0"], ["other", "Arrival or EXP DEL missing", "#9aa4b2"]];
  var MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function n(v) { return Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 1 }); }
  function dt(s) { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s || ""); return m ? m[3] + "-" + MON[+m[2] - 1] + "-" + m[1] : ""; }
  function mon(s) { return MON[+s.slice(5, 7) - 1] + "-" + s.slice(0, 4); }
  function cnt(a, f) { var c = 0; a.forEach(function (r) { if (f(r)) c++; }); return c; }
  function outcome(r) { return r.OPEN_CNT ? "transit" : r.ON_TIME_CNT ? "ontime" : r.DELIVERED_WITH_TAT_CNT ? "late" : "other"; }
  function pct(a, b) { return b ? Math.round(a / b * 1000) / 10 + "%" : "—"; }

  var T = {   // the tests behind the cards; also what a clicked card lists
    all: function () { return true; }, transit: function (r) { return r.OPEN_CNT; }, delayed: function (r) { return r.OPEN_LATE_CNT; },
    due: function (r) { return r.TAT_STATUS === "IN TRANSIT - DUE TODAY"; }, hub: function (r) { return r.LOC_STATUS === "AT HUB / STORE"; },
    dc: function (r) { return r.LOC_STATUS === "AT DC"; }, done: function (r) { return r.DELIVERED_CNT; },
    ontime: function (r) { return r.ON_TIME_CNT; }, late: function (r) { return r.O === "late"; },
    miss: function (r) { return !r.DELIVERED_CNT && !r.OPEN_CNT; }, own: function (r) { return r.FLEET === "OWN"; }, hired: function (r) { return r.FLEET === "HIRED"; } };

  // ---- filters
  var SEL = [["MONTH", "Month"], ["SHIP_POINT", "DC"], ["FLEET", "Vehicle"], ["TPT", "Transporter"]];
  function pass(r, skip) {
    if (SEL.some(function (s) { return s[0] !== skip && F[s[0]] && r[s[0]] !== F[s[0]]; })) return false;
    if (F.from && r.EXIT_DT < F.from || F.to && r.EXIT_DT > F.to) return false;
    return !F.q || (r.VEHICLE_NO + " " + r.TRIP + " " + r.DEST_CODES + " " + r.DRIVER_NAME + " " + r.CURR_LOCATION).toUpperCase().indexOf(F.q.toUpperCase()) >= 0;
  }
  function name(k, v) { return k === "FLEET" ? (v === "OWN" ? "V2 vehicle" : "Hired") : v; }
  function wireBar() {
    $("bar").querySelectorAll("[data-k]").forEach(function (e) { e.onchange = function () { F[e.getAttribute("data-k")] = e.value.trim(); draw(); }; });
  }
  function tabs() {
    $("tabs").innerHTML = [["day", "Daily status"], ["trips", "Trips (period)"]].map(function (x) { return '<button type="button" data-v="' + x[0] + '" aria-pressed="' + (view === x[0]) + '">' + x[1] + "</button>"; }).join("");
    $("tabs").querySelectorAll("[data-v]").forEach(function (b) { b.onclick = function () { view = b.getAttribute("data-v"); pick = null; shown = 100; sort = view === "day" ? { k: "S", d: -1 } : { k: "EXIT_DT", d: -1 }; draw(); }; });
  }

  // ---- daily status: one row per vehicle as it stood at the end of day D (today = now)
  var HUB = "AT HUB / STORE", DCS = "AT DC", TRN = "IN TRANSIT", MIS = "ARRIVAL MISSING";
  var SCOL = {}; SCOL[TRN] = "#257de0"; SCOL[HUB] = "#e0a100"; SCOL[DCS] = "#0aac23"; SCOL[MIS] = "#9aa4b2";
  function add(d, k) { return new Date(Date.parse(d) + k * 864e5).toISOString().slice(0, 10); }
  function onDay(r, D) {
    var o = Object.assign({}, r), arr = String(r.HUB_STORE_ARRIVAL_AT || "").slice(0, 10), back = String(r.DC_LOADING_ARRIVAL_DATE || "").slice(0, 10), exp = String(r.EXP_DEL_DT || "").slice(0, 10);
    if (D >= today) { o.S = r.LOC_STATUS; o.LATE = !!r.OPEN_LATE_CNT; o.DUE = T.due(r); return o; }
    o.S = back && back <= D ? DCS : r.DELIVERED_CNT ? (arr <= D ? HUB : TRN) : r.OPEN_CNT ? TRN : MIS;
    o.LATE = o.S === TRN && !!exp && exp < D; o.DUE = o.S === TRN && exp === D;
    if (arr > D) o.HUB_STORE_ARRIVAL_AT = null;   // nothing that happened after the picked day
    if (back > D) { o.DC_LOADING_ARRIVAL_DATE = null; }
    if (o.S === TRN) o.DELAY_TRANSIT_DAYS = exp ? Math.round((Date.parse(D) - Date.parse(exp)) / 864e5) : null;
    return o;
  }
  function side(r) { var g = F; F = { SHIP_POINT: g.SHIP_POINT, FLEET: g.FLEET, TPT: g.TPT, q: g.q }; var p = pass(r); F = g; return p; }   // period filters do not apply to a day
  function fleetOn(D) { var seen = {}, a = []; rows.forEach(function (r) { if (r.EXIT_DT > D || seen[r.VEHICLE_NO]) return; seen[r.VEHICLE_NO] = 1; if (side(r)) a.push(onDay(r, D)); }); return a; }   // rows come newest first
  function moves(D) { return rows.filter(side).reduce(function (m, r) {
    if (r.EXIT_DT === D) m.out++;
    if (r.DELIVERED_CNT && String(r.HUB_STORE_ARRIVAL_AT || "").slice(0, 10) === D) { m.del++; if (r.O === "late") m.late++; }
    if (String(r.DC_LOADING_ARRIVAL_DATE || "").slice(0, 10) === D) m.back++;
    return m; }, { out: 0, del: 0, late: 0, back: 0 }); }
  var DT = { all: function () { return true; }, transit: function (r) { return r.S === TRN; }, delayed: function (r) { return r.LATE; }, due: function (r) { return r.DUE; },
    hub: function (r) { return r.S === HUB; }, dc: function (r) { return r.S === DCS; }, miss: function (r) { return r.S === MIS; },
    own: function (r) { return r.FLEET === "OWN"; }, hired: function (r) { return r.FLEET === "HIRED"; } };
  function dayBar() {
    var h = '<span class="fi" aria-hidden="true">▽</span><button type="button" class="step" id="prv" aria-label="Previous day"' + (day <= first() ? " disabled" : "") + '>‹</button><label class="ol-chip on">Day: <input type="date" id="dd" min="' + first() + '" max="' + today + '" value="' + day + '"></label>' +
      '<button type="button" class="step" id="nxt" aria-label="Next day"' + (day >= today ? " disabled" : "") + '>›</button>';
    SEL.slice(1).forEach(function (s) {
      var seen = {}; rows.forEach(function (r) { if (r[s[0]]) seen[r[s[0]]] = 1; });
      h += '<label class="ol-chip' + (F[s[0]] ? " on" : "") + '">' + s[1] + ': <select data-k="' + s[0] + '"><option value="">All</option>' + Object.keys(seen).sort().map(function (v) {
        return '<option value="' + esc(v) + '"' + (v === F[s[0]] ? " selected" : "") + ">" + esc(name(s[0], v)) + "</option>"; }).join("") + "</select></label>";
    });
    h += '<label class="ol-chip' + (F.q ? " on" : "") + '">Search: <input type="search" data-k="q" placeholder="vehicle, trip, driver" value="' + esc(F.q || "") + '"></label><button type="button" class="ol-clear" id="clr"' +
      (F.SHIP_POINT || F.FLEET || F.TPT || F.q || pick || day !== today ? "" : " disabled") + ">Clear filters</button>";
    $("bar").innerHTML = h; wireBar();
    $("prv").onclick = function () { goDay(add(day, -1)); }; $("nxt").onclick = function () { goDay(add(day, 1)); };
    $("dd").onchange = function () { goDay(this.value || today); };
    $("clr").onclick = function () { F = {}; goDay(today); };
  }
  function first() { return rows.length ? rows[rows.length - 1].EXIT_DT : today; }
  function goDay(d) { day = d > today ? today : d < first() ? first() : d; pick = null; shown = 100; draw(); }
  function dayCards(a) {
    var c = {}, m = moves(day); Object.keys(DT).forEach(function (k) { c[k] = cnt(a, DT[k]); });
    var mix = function (f) { var b = a.filter(f); return n(cnt(b, DT.own)) + " V2 · " + n(cnt(b, DT.hired)) + " hired"; };
    paint([["all", "TOTAL VEHICLES", n(c.all), mix(DT.all)], ["transit", "IN-TRANSIT", n(c.transit), mix(DT.transit)], ["delayed", "DELAYED", n(c.delayed), "in transit past EXP DEL date", "bad"],
      ["due", "DUE THIS DAY", n(c.due), "in transit, EXP DEL is this day"], ["hub", "HUB / STORE", n(c.hub), mix(DT.hub)], ["dc", "DC", n(c.dc), mix(DT.dc)],
      ["miss", "ARRIVAL MISSING", n(c.miss), "a drop has no gate entry"], [null, "DISPATCHED THIS DAY", n(m.out), "trips that left a DC"],
      [null, "DELIVERED THIS DAY", n(m.del), "trips, last drop reached", "good"], [null, "DELIVERED LATE", n(m.late), "of this day's deliveries", "bad"],
      [null, "BACK AT DC THIS DAY", n(m.back), "trips, by GPS"], [null, "ON-TIME %", pct(m.del - m.late, m.del), "of this day's deliveries", "good"]]);
  }
  var WC = [["DATE"], ["VEHICLES"], ["IN-TRANSIT"], ["DELAYED"], ["HUB / STORE"], ["DC"], ["ARRIVAL MISSING"], ["DISPATCHED"], ["DELIVERED"], ["DELIVERED LATE"], ["BACK AT DC"]].map(function (x) { return x[0]; });
  function dayWise() {
    var R = []; for (var d = today; d >= first(); d = add(d, -1)) { var a = fleetOn(d), m = moves(d); R.push([d, a.length, cnt(a, DT.transit), cnt(a, DT.delayed), cnt(a, DT.hub), cnt(a, DT.dc), cnt(a, DT.miss), m.out, m.del, m.late, m.back]); }
    $("days").innerHTML = '<div class="ol-bh"><h2>Day-wise</h2><span class="ol-n">' + R.length + " days · newest first · click a day to open it</span><span class=\"sp\"></span>" + xb("x1") + '</div><div class="ol-tw"><table class="ol-t"><thead><tr>' +
      WC.map(function (c, i) { return "<th" + (i ? ' class="n"' : "") + ">" + c + "</th>"; }).join("") + "</tr></thead><tbody>" + R.map(function (r) {
        return "<tr" + (r[0] === day ? ' class="cur"' : "") + ">" + r.map(function (v, i) { return i ? '<td class="n' + ((i === 3 || i === 9) && v ? " neg" : "") + '">' + n(v) + "</td>" : '<td><button type="button" data-d="' + v + '">' + dt(v) + "</button></td>"; }).join("") + "</tr>"; }).join("") + "</tbody></table></div>";
    $("days").querySelectorAll("[data-d]").forEach(function (b) { b.onclick = function () { goDay(b.getAttribute("data-d")); scrollTo(0, 0); }; });
    wire("x1", "Day-wise", WC, function () { return R; });
  }
  var VC = [["VEHICLE_NO", "VEHICLE NO."], ["FLEET", "V2 / HIRED"], ["S", "STATUS"], ["CURR_LOCATION", "LOCATION"], ["SHIP_POINT", "DC"], ["TRIP", "TRIP"], ["EXIT_DT", "EXIT DT"], ["EXP_DEL_DT", "EXP DEL DT"], ["DELAY_TRANSIT_DAYS", "DELAY DAYS", 1],
    ["HUB_STORE_ARRIVAL_AT", "HUB / STORE ARRIVAL"], ["DC_LOADING_ARRIVAL_DATE", "DC ARRIVAL"], ["DROPS_REACHED", "DROPS REACHED", 1], ["DROPS", "DROPS", 1], ["TPT", "TPT-NM"], ["LORRY_SIZE", "LORRY SIZE"], ["DRIVER_NAME", "DRIVER"], ["MOB_NO", "MOB NO."]];

  function bar() {
    if (view === "day") return dayBar();
    var h = '<span class="fi" aria-hidden="true">▽</span>';
    SEL.forEach(function (s) {
      var seen = {}; rows.forEach(function (r) { if (r[s[0]] && pass(r, s[0])) seen[r[s[0]]] = 1; }); if (F[s[0]]) seen[F[s[0]]] = 1;
      var o = Object.keys(seen); if (s[0] === "MONTH") o = rows.map(function (r) { return r.MONTH; }).filter(function (v, i, a) { return seen[v] && a.indexOf(v) === i; }); else o.sort();
      h += '<label class="ol-chip' + (F[s[0]] ? " on" : "") + '">' + s[1] + ': <select data-k="' + s[0] + '"><option value="">All</option>' +
        o.map(function (v) { return '<option value="' + esc(v) + '"' + (v === F[s[0]] ? " selected" : "") + ">" + esc(name(s[0], v)) + "</option>"; }).join("") + "</select></label>";
    });
    h += '<label class="ol-chip' + (F.from ? " on" : "") + '">From: <input type="date" data-k="from" value="' + esc(F.from || "") + '"></label>' +
      '<label class="ol-chip' + (F.to ? " on" : "") + '">To: <input type="date" data-k="to" value="' + esc(F.to || "") + '"></label>' +
      '<label class="ol-chip' + (F.q ? " on" : "") + '">Search: <input type="search" data-k="q" placeholder="vehicle, trip, driver" value="' + esc(F.q || "") + '"></label>' +
      '<button type="button" class="ol-clear" id="clr"' + (Object.keys(F).some(function (k) { return F[k]; }) || pick ? "" : " disabled") + ">Clear filters</button>";
    $("bar").innerHTML = h;
    wireBar();
    $("clr").onclick = function () { F = {}; pick = null; draw(); };
  }

  // ---- cards
  function cards(a) {
    var c = {}; Object.keys(T).forEach(function (k) { c[k] = cnt(a, T[k]); });
    var veh = {}; a.forEach(function (r) { veh[r.VEHICLE_NO] = 1; });
    var h = 0, hn = 0; a.forEach(function (r) { if (r.TRANSIT_HRS != null) { h += +r.TRANSIT_HRS; hn++; } });
    var wt = cnt(a, function (r) { return r.DELIVERED_WITH_TAT_CNT; });
    var L = [["all", "TOTAL TRIP", n(c.all), n(Object.keys(veh).length) + " vehicles"],
      ["transit", "IN-TRANSIT", n(c.transit), pct(c.transit, c.all) + " of trips"],
      ["delayed", "DELAYED", n(c.delayed), "in transit past EXP DEL date", "bad"],
      ["due", "DUE TODAY", n(c.due), "in transit, EXP DEL is today"],
      ["hub", "HUB / STORE", n(c.hub), "all unloaded, not back at a DC"],
      ["dc", "DC", n(c.dc), "back at a DC or on the next trip"],
      ["done", "DELIVERED", n(c.done), "every hub / store reached", "good"],
      ["ontime", "ON-TIME %", pct(c.ontime, wt), n(c.ontime) + " of " + n(wt) + " delivered", "good"],
      ["late", "DELIVERED LATE", n(c.late), "last drop after EXP DEL date", "bad"],
      ["miss", "ARRIVAL MISSING", n(c.miss), "a drop has no gate entry"],
      ["own", "V2 VEHICLE TRIPS", n(c.own), n(c.hired) + " hired trips"],
      [null, "AVG TRANSIT HRS", hn ? n(h / hn) : "—", "SAP exit to last drop"]];
    paint(L);
  }
  function paint(L) {
    $("cards").innerHTML = L.map(function (x) {
      var i = '<div class="l">' + x[1] + '</div><div class="v">' + x[2] + '</div><div class="s" title="' + esc(x[3]) + '">' + esc(x[3]) + "</div>", k = "ol-card" + (x[4] ? " " + x[4] : "");
      return x[0] ? '<button type="button" class="' + k + '" data-c="' + x[0] + '" data-n="' + x[1] + '" aria-pressed="' + !!(pick && pick.c === x[0]) + '">' + i + "</button>" : '<div class="' + k + '">' + i + "</div>";
    }).join("");
    $("cards").querySelectorAll("[data-c]").forEach(function (b) {
      b.onclick = function () { var c = b.getAttribute("data-c"); pick = pick && pick.c === c || c === "all" ? null : { c: c, n: b.getAttribute("data-n") }; shown = 100; draw(); $("list").scrollIntoView({ block: "nearest" }); };
    });
  }

  // ---- charts
  function split(a) { var o = { ontime: 0, late: 0, transit: 0, other: 0 }; a.forEach(function (r) { o[r.O]++; }); return o; }
  function tipOf(t, a) {
    var o = split(a);
    return esc("<b>" + esc(t) + "</b><br>Trips: <b>" + n(a.length) + "</b>" + OUT.map(function (x) { return '<br><i style="background:' + x[2] + '"></i>' + x[1] + ": <b>" + n(o[x[0]]) + "</b>"; }).join(""));
  }
  function group(a, k) { var g = {}; a.forEach(function (r) { (g[r[k]] = g[r[k]] || []).push(r); }); return g; }
  function hbars(g, keys, mx) {
    return keys.map(function (k) {
      var o = split(g[k]);
      return '<div class="ic-r" data-tip="' + tipOf(k, g[k]) + '"><span class="n">' + esc(k) + '</span><div class="ic-bar">' + OUT.map(function (x) {
        return o[x[0]] ? '<span style="background:' + x[2] + ";width:" + o[x[0]] / mx * 100 + '%"></span>' : ""; }).join("") + '</div><span class="v">' + n(g[k].length) + "</span></div>";
    }).join("");
  }
  function charts(a) {
    if (!a.length) { $("ol-charts").innerHTML = ""; return; }
    var lg = '<div class="ic-lg">' + OUT.map(function (x) { return '<span><i style="background:' + x[2] + '"></i>' + x[1] + "</span>"; }).join("") + "</div>";
    var d = group(a, "EXIT_DT"), days = [], e = a.reduce(function (m, r) { return r.EXIT_DT < m ? r.EXIT_DT : m; }, "9"), z = a.reduce(function (m, r) { return r.EXIT_DT > m ? r.EXIT_DT : m; }, "");
    for (var t = Date.parse(e); t <= Date.parse(z); t += 864e5) days.push(new Date(t).toISOString().slice(0, 10));   // a day without a trip stays as a gap
    var mx = Math.max.apply(null, days.map(function (k) { return (d[k] || []).length; })), step = Math.ceil(days.length / 15);
    var h = '<div class="ic ic-wide"><h2>Trips by dispatch date</h2><div class="ic-s">Trips leaving the DCs each day, by outcome · highest day ' + mx + " · click a day to list it</div>" + lg +
      '<div class="ic-cols">' + days.map(function (k) {
        var g = d[k] || [], o = split(g);
        return g.length ? '<button type="button" class="day" data-d="' + k + '" data-tip="' + tipOf(dt(k), g) + '" aria-label="' + dt(k) + ", " + g.length + ' trips">' + OUT.slice().reverse().map(function (x) {
          return o[x[0]] ? '<span style="background:' + x[2] + ";height:" + o[x[0]] / mx * 150 + 'px"></span>' : ""; }).join("") + "</button>" : '<div class="day" style="cursor:default"></div>';
      }).join("") + '</div><div class="ic-ax">' + days.map(function (k, i) { return "<span>" + (i % step ? "" : k.slice(8) + " " + MON[+k.slice(5, 7) - 1]) + "</span>"; }).join("") + "</div></div>";
    var s = group(a, "SHIP_POINT"), sk = Object.keys(s).sort(function (x, y) { return s[y].length - s[x].length; });
    var p = group(a, "TPT"), pk = Object.keys(p).sort(function (x, y) { return p[y].length - p[x].length; }), hp = pk.filter(function (k) { return k !== "V2R"; }).slice(0, 8);
    h += '<div class="ic"><h2>By dispatching DC</h2><div class="ic-s">Trips and their outcome</div>' + lg + hbars(s, sk, s[sk[0]].length) + "</div>";
    h += '<div class="ic"><h2>Hired transporters</h2><div class="ic-s">Trips and their outcome, top 8 by trips</div>' + lg + (hp.length ? hbars(p, hp, p[hp[0]].length) : '<div class="ic-na">No hired trips in this selection.</div>') + "</div>";
    $("ol-charts").innerHTML = h;
    $("ol-charts").querySelectorAll("[data-d]").forEach(function (b) { b.onclick = function () { byDay(b.getAttribute("data-d")); }; });
  }
  function byDay(k) { pick = { d: k, n: dt(k) }; shown = 100; draw(); $("list").scrollIntoView({ block: "start" }); }

  // ---- date-wise table
  var DC = [["DATE", null], ["TOTAL TRIP", "all"], ["IN-TRANSIT", "transit"], ["DELAYED", "delayed"], ["HUB / STORE", "hub"], ["DC", "dc"], ["DELIVERED", "done"], ["ON TIME", "ontime"], ["LATE", "late"], ["ON-TIME %", "%"], ["ARRIVAL MISSING", "miss"]];
  function dayRow(a) { return DC.slice(1).map(function (c) { return c[1] === "%" ? pct(cnt(a, T.ontime), cnt(a, function (r) { return r.DELIVERED_WITH_TAT_CNT; })) : cnt(a, T[c[1]]); }); }
  function dayTable(a) {
    var g = group(a, "EXIT_DT"), ks = Object.keys(g).sort().reverse();
    var cell = function (v, i) { return '<td class="n' + ((i === 2 || i === 7) && v ? " neg" : "") + '">' + (typeof v === "number" ? n(v) : v) + "</td>"; };
    $("days").innerHTML = '<div class="ol-bh"><h2>Date-wise</h2><span class="ol-n">' + ks.length + " dispatch dates · newest first</span><span class=\"sp\"></span>" + xb("x1") + '</div><div class="ol-tw"><table class="ol-t"><thead><tr>' +
      DC.map(function (c, i) { return "<th" + (i ? ' class="n"' : "") + ">" + c[0] + "</th>"; }).join("") + '</tr></thead><tbody><tr class="tot"><td>TOTAL</td>' + dayRow(a).map(cell).join("") + "</tr>" +
      ks.map(function (k) { return '<tr><td><button type="button" data-d="' + k + '">' + dt(k) + "</button></td>" + dayRow(g[k]).map(cell).join("") + "</tr>"; }).join("") + "</tbody></table></div>";
    $("days").querySelectorAll("[data-d]").forEach(function (b) { b.onclick = function () { byDay(b.getAttribute("data-d")); }; });
    wire("x1", "Date-wise", DC.map(function (c) { return c[0]; }), function () { return [["TOTAL"].concat(dayRow(a))].concat(ks.map(function (k) { return [k].concat(dayRow(g[k])); })); });
  }

  // ---- trips
  var TC = [["EXIT_DT", "EXIT DT"], ["VEHICLE_NO", "VEHICLE NO."], ["SHIP_POINT", "DC"], ["TPT", "TPT-NM"], ["TRIP", "TRIP"], ["LOC_STATUS", "STATUS"], ["CURR_LOCATION", "LOCATION"], ["EXP_DEL_DT", "EXP DEL DT"],
    ["DELAY_TRANSIT_DAYS", "DELAY DAYS", 1], ["HUB_STORE_ARRIVAL_AT", "HUB / STORE ARRIVAL"], ["DC_LOADING_ARRIVAL_DATE", "DC ARRIVAL"], ["DROPS_REACHED", "DROPS REACHED", 1], ["DROPS", "DROPS", 1], ["TAT_STATUS", "TAT STATUS"], ["DRIVER_NAME", "DRIVER"], ["MOB_NO", "MOB NO."]];
  function list(a) {
    var vw = view === "day", TX = !vw ? TC : day >= today ? VC : VC.filter(function (c) { return c[0] !== "CURR_LOCATION" && c[0] !== "DROPS_REACHED"; });   // known for now only
    var what = vw ? "vehicles" : "trips", ttl = vw ? "All vehicles status · " + dt(day) : "Trips";
    var b = !pick ? a : pick.d ? a.filter(function (r) { return r.EXIT_DT === pick.d; }) : a.filter((vw ? DT : T)[pick.c]);
    b = b.slice().sort(function (x, y) { var p = x[sort.k], q = y[sort.k]; if (p == null || p === "") return q == null || q === "" ? 0 : 1; if (q == null || q === "") return -1; return (p < q ? -1 : p > q ? 1 : 0) * sort.d; });
    var col = {}; OUT.forEach(function (o) { col[o[0]] = o[2]; });
    $("list").innerHTML = '<div class="ol-bh"><h2>' + ttl + (pick ? " · " + esc(pick.n) : "") + '</h2><span class="ol-n">' + n(b.length) + " " + what + "</span>" + (pick ? '<button type="button" class="ol-link" id="unp">Show all ' + what + '</button>' : "") +
      '<span class="sp"></span>' + xb("x2") + "</div>" + (b.length ? '<div class="ol-tw"><table class="ol-t"><thead><tr>' + TX.map(function (c) {
        return "<th" + (c[2] ? ' class="n"' : "") + ' aria-sort="' + (sort.k === c[0] ? sort.d > 0 ? "ascending" : "descending" : "none") + '"><button type="button" data-s="' + c[0] + '">' + c[1] + (sort.k === c[0] ? '<span class="ar">' + (sort.d > 0 ? "▲" : "▼") + "</span>" : "") + "</button></th>"; }).join("") +
      "</tr></thead><tbody>" + b.slice(0, shown).map(function (r) {
        return "<tr>" + TX.map(function (c) {
          var v = r[c[0]], t = /_DT$|_DATE$/.test(c[0]) ? dt(v) : v == null ? "" : v;
          if (c[0] === "TAT_STATUS") return '<td><span class="st" style="background:' + col[r.O] + '"></span>' + esc(t) + "</td>";
          if (c[0] === "S") return '<td><span class="st" style="background:' + (r.LATE ? "#dc3c3d" : SCOL[v] || "#9aa4b2") + '"></span>' + esc(t) + (r.LATE ? " - DELAYED" : "") + "</td>";
          if (c[0] === "FLEET") t = v === "OWN" ? "V2" : "HIRED";
          return '<td class="' + (c[2] ? "n" : "") + (c[0] === "DELAY_TRANSIT_DAYS" && v > 0 ? " neg" : "") + (c[0] === "TRIP" || c[0] === "CURR_LOCATION" ? " wide" : "") + '" title="' + esc(t) + '">' + (t === "" ? "—" : esc(t)) + "</td>"; }).join("") + "</tr>"; }).join("") +
      "</tbody></table></div>" + (b.length > shown ? '<div class="ol-more"><button type="button" class="ol-btn" id="more">Show 200 more</button>Showing ' + shown + " of " + n(b.length) + "</div>" : "") : '<div class="ol-na">No ' + what + ' match these filters.</div>');
    if ($("unp")) $("unp").onclick = function () { pick = null; draw(); };
    if ($("more")) $("more").onclick = function () { shown += 200; list(a); };
    $("list").querySelectorAll("[data-s]").forEach(function (e) { e.onclick = function () { var k = e.getAttribute("data-s"); sort = { k: k, d: sort.k === k ? -sort.d : /_DT$|_AT$|_DATE$|DAYS/.test(k) ? -1 : 1 }; list(a); }; });
    wire("x2", (vw ? "Vehicles " + day : "Trips") + (pick ? " - " + pick.n : ""), TX.map(function (c) { return c[1]; }), function () { return b.map(function (r) { return TX.map(function (c) { return c[0] === "FLEET" ? (r.FLEET === "OWN" ? "V2" : "HIRED") : c[0] === "S" && r.LATE ? r.S + " - DELAYED" : r[c[0]]; }); }); });
  }

  // ---- Excel (the app's own builder, loaded on the first click)
  function xb(id) { return canX ? '<button type="button" class="ol-btn" id="' + id + '" title="Download this table as Excel" aria-label="Download this table as Excel"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12M7 10l5 5 5-5M4 20h16"/></svg></button>' : ""; }
  function lib() {
    return window.__pulseXlsxBook ? Promise.resolve() : new Promise(function (ok, no) { var s = document.createElement("script"); s.src = "/assets/pulse-misxl.js?v=20261224samp1-plngnm1"; s.onload = ok; s.onerror = function () { no(new Error("Excel builder not loaded.")); }; document.head.appendChild(s); });
  }
  function wire(id, nm, head, get) {
    if (!$(id)) return;
    $(id).onclick = function () {
      lib().then(function () { return window.__pulseXlsxBook([{ name: nm.replace(/[\/\\]/g, "-"), h: head, R: get() }]); }).then(function (blob) {
        var a = document.createElement("a"), d = new Date(); a.href = URL.createObjectURL(blob);
        a.download = "VEHICLE TAT - " + nm.replace(/[\/\\]/g, "-") + " " + d.getFullYear() + ("0" + (d.getMonth() + 1)).slice(-2) + ("0" + d.getDate()).slice(-2) + ".xlsx";
        document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 6e4);
      }).catch(function (e) { alert("Download failed: " + (e && e.message || e)); });
    };
  }

  function oneName() {   // SAP writes one transporter two ways ("LIMITED,DELHI" / "LIMITEDDELHI", cut at 35 letters): counted under the name with the comma
    var key = function (s) { return String(s || "").toUpperCase().replace(/[^A-Z0-9]/g, ""); }, all = {};
    rows.forEach(function (r) { if (r.TPT) all[r.TPT] = key(r.TPT); });
    var names = Object.keys(all).sort(function (a, b) { return (b.indexOf(",") > 0) - (a.indexOf(",") > 0) || (a < b ? -1 : 1); }), to = {};
    names.forEach(function (a) {
      var same = names.filter(function (b) { return to[b] === b && (all[a] === all[b] || Math.min(all[a].length, all[b].length) >= 30 && (all[a].indexOf(all[b]) === 0 || all[b].indexOf(all[a]) === 0)); })[0];
      to[a] = same || a; });
    rows.forEach(function (r) { if (r.TPT) r.TPT = to[r.TPT]; });
  }

  function draw() {
    tabs(); $("ol-charts").parentNode.insertBefore($(view === "day" ? "list" : "days"), $(view === "day" ? "days" : "list"));   // day view: vehicles first, then the days
    if (view === "day") { var v = fleetOn(day); dayBar(); dayCards(v); $("ol-charts").innerHTML = ""; list(v); dayWise(); return; }
    var a = rows.filter(function (r) { return pass(r); }); bar(); cards(a); charts(a); dayTable(a); list(a);
  }

  var tip = $("tip");
  document.addEventListener("mousemove", function (e) {
    var t = e.target.closest && e.target.closest("[data-tip]"); if (!t) { tip.hidden = true; return; }
    tip.innerHTML = t.getAttribute("data-tip"); tip.hidden = false;
    var x = e.clientX + 14, y = e.clientY + 14; if (x + tip.offsetWidth > innerWidth - 8) x = e.clientX - tip.offsetWidth - 14; if (y + tip.offsetHeight > innerHeight - 8) y = e.clientY - tip.offsetHeight - 14;
    tip.style.left = Math.max(4, x) + "px"; tip.style.top = Math.max(4, y) + "px";
  });
  $("copy").onclick = function () { var b = this; (navigator.clipboard ? navigator.clipboard.writeText(location.href) : Promise.reject()).then(function () { b.textContent = "Copied"; }, function () { b.textContent = "Copy failed"; }); setTimeout(function () { b.textContent = "Copy link"; }, 1600); };

  fetch("/api/v1/vehicle-tat/trips", { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
    if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
    if (!r.ok) return r.json().catch(function () { return {}; }).then(function (j) { throw new Error(j.detail || "Could not load (" + r.status + ")."); });
    return r.json();
  }).then(function (j) {
    rows = j.rows.map(function (r) { var o = {}; j.columns.forEach(function (c, i) { o[c] = r[i]; }); o.EXIT_DT = String(o.EXIT_DT).slice(0, 10); o.MONTH = mon(o.EXIT_DT); o.O = outcome(o); return o; });
    oneName(); canX = j.can_export; asof = rows.length ? rows[0].LAST_REFRESHED : "";
    var m = /^(\d{2})-([A-Z][a-z]{2})-(\d{4})/.exec(asof || ""); today = day = m ? m[3] + "-" + ("0" + (MON.indexOf(m[2]) + 1)).slice(-2) + "-" + m[1] : rows.length ? rows[0].EXIT_DT : new Date().toISOString().slice(0, 10);   // the day the data is of
    sort = { k: "S", d: -1 };
    $("sub").innerHTML = "<span>Dispatched from <b>DCs only</b>, to a hub / store</span><span>Source <b>SAP gate exit / entry (YWM_GENR) + GPS geofence</b></span><span>Data as of <b>" + esc(asof || "-") + "</b></span>";
    draw();
  }).catch(function (e) { $("cards").innerHTML = ""; $("sub").textContent = ""; $("list").innerHTML = '<div class="ol-err">' + esc(e.message || e) + "</div>"; });
})();
