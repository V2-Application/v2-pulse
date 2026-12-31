(function () {
  // RETAIL INTERVIEW TRACKER - One liner dashboard charts (23-Dec-2026, V64150: "its dashboard, it must contain charts and tables,
  // cards"). Loaded by rsmp/oneliner.js (body data-ol-charts) into #ol-charts, between the KPI cards and the PENDING list.
  // Reads the page's own API (data-api), the one liner tabs:
  //   SUMMARY  stage x PENDING / DONE / HOLD / REJECTED              -> Candidates by stage (stacked bars)
  //   DASH     state x INT-1..3 x SELECTED / REJECTED / HOLD TD / MTD -> Interviews this month by state (stacked bars, top 10)
  //   COMP     the same by current company                            -> Interviews this month by current company (23-Dec-2026)
  //   ISUM     handover date x round x interviewer: CV / PENDING / SELECTED / REJECTED / HOLD
  //            -> CVs handed over per day (last 30 days, columns) and Interviewer-wise this month (table)
  // The CURRENT COMPANY GAP one liner (?sheet=GAP_COMP) draws its own two charts instead (gapCharts).
  // 31-Dec-2026: a click on a bar, segment, day or table figure lists the candidates it counts (OL.details of oneliner.js), and the
  // page's filters recount every chart from the filtered list (event ol:filter): SUMMARY from its STAGES rows, GAP_COMP from GAP_INT.
  // Outcomes are states, so they wear the status colours (done / selected good, pending warning, hold serious, rejected critical),
  // always with a legend and the numbers in the tooltips and the table; counts over time are one series (blue).
  var API = document.body.getAttribute("data-api") || "";
  var box = document.getElementById("ol-charts");
  if (!box || !API) return;
  var C = { good: "#0aac23", warn: "#fbb315", serious: "#f18a59", crit: "#dc3c3d", s1: "#257de0" };
  var OUT = [["DONE", "Done / selected", C.good], ["PENDING", "Pending", C.warn], ["HOLD", "Hold", C.serious], ["REJECTED", "Rejected", C.crit]];
  var MON = { JAN: 0, FEB: 1, MAR: 2, APR: 3, MAY: 4, JUN: 5, JUL: 6, AUG: 7, SEP: 8, OCT: 9, NOV: 10, DEC: 11 };

  // its look: the shared .ic-* chart styles in oneliner.css

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function up(s) { return String(s == null ? "" : s).replace(/\s+/g, " ").trim().toUpperCase(); }
  function n(v) { var x = Number(v); return v === null || v === "" || !isFinite(x) ? 0 : x; }
  function fmt(v) { return Math.round(v).toLocaleString("en-IN"); }
  function get(path) {
    return fetch(API + path, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (!r.ok) throw new Error("Could not load the charts (" + r.status + ").");
      return r.json();
    });
  }
  function all(key) {   // every row of a tab (the API pages 200 at a time)
    var rows = [], cols = null;
    function page(off) {
      return get("/" + key + "?offset=" + off).then(function (d) {
        cols = cols || d.columns; rows = rows.concat(d.rows || []);
        var k = (d.rows || []).length;
        return k && off + k < (d.total || 0) && off < 6000 ? page(off + k) : { columns: cols || [], rows: rows };
      });
    }
    return page(0);
  }
  function body(rows) { return rows.filter(function (r) { var a = up(r[0]); return a !== "TOTAL" && a !== "SUB TOTAL" && a !== "TTL"; }); }
  function col(cols, name, group) {   // a column by its name (and, if given, a heading above it)
    for (var i = 0; i < cols.length; i++) {
      var g = (cols[i].groups || []).map(up);
      if (up(cols[i].name) === name && (!group || g.indexOf(group) >= 0)) return i;
    }
    return -1;
  }
  function legend(items) {
    return '<div class="ic-lg">' + items.map(function (o) { return '<span><i style="background:' + o[2] + '"></i>' + esc(o[1]) + "</span>"; }).join("") + "</div>";
  }
  function tipHtml(title, parts) {
    return "<b>" + esc(title) + "</b>" + parts.map(function (p) {
      return "<br>" + (p[2] ? '<i style="background:' + p[2] + '"></i>' : "") + esc(p[0]) + ": <b>" + esc(p[1]) + "</b>";
    }).join("");
  }

  // ---- hover tooltip (one for the page)
  var tip = document.createElement("div");
  tip.className = "ic-tip"; tip.hidden = true; tip.setAttribute("role", "status");
  document.body.appendChild(tip);
  box.addEventListener("mousemove", function (e) {
    var t = e.target.closest && e.target.closest("[data-tip]");
    if (!t) { tip.hidden = true; return; }
    tip.innerHTML = t.getAttribute("data-tip"); tip.hidden = false;
    var x = e.clientX + 14, y = e.clientY + 14, w = tip.offsetWidth, h = tip.offsetHeight;
    if (x + w > innerWidth - 8) x = e.clientX - w - 14;
    if (y + h > innerHeight - 8) y = e.clientY - h - 14;
    tip.style.left = x + "px"; tip.style.top = y + "px";
  });
  box.addEventListener("mouseleave", function () { tip.hidden = true; });

  // ---- a mark a click opens: d = {title, stats, f: {column of the list: [values] or {not: [values]}}}
  function act(d) { return ' role="button" tabindex="0" title="Click for the details" data-d="' + esc(JSON.stringify(d)) + '"'; }
  function pressed(e) {
    var t = e.target.closest && e.target.closest("[data-d]");
    if (!t || !window.OL || !OL.details) return;
    if (e.type === "keydown") { if ((e.key !== "Enter" && e.key !== " ") || e.target !== t) return; e.preventDefault(); }
    tip.hidden = true; OL.details(JSON.parse(t.getAttribute("data-d")));
  }
  box.addEventListener("click", pressed); box.addEventListener("keydown", pressed);
  function onFilter(fn) { document.addEventListener("ol:filter", function (e) { fn(e.detail); }); if (window.OL && OL.last) fn(OL.last); }

  // ---- CURRENT COMPANY GAP one liner (?sheet=GAP_COMP, 23-Dec-2026): its own charts, from GAP_COMP's rows (the hidden counts
  // behind the %), following the page's CURRENT COMPANY filter
  if (new URLSearchParams(location.search).get("sheet") === "GAP_COMP") { gapCharts(); return; }
  function gapCharts() {
    var RND = ["INT-1", "INT-2", "INT-3"], GS = [["SELECTED", "Selected", C.good], ["HOLD", "Hold", C.serious], ["REJECTED", "Rejected", C.crit],
      ["OTHER", "Other result (pending, shortlisted …)", "#c3c2b7"]];
    box.innerHTML =
      '<section class="ic" id="ig-rnd"><h2>Interview results by round · MTD</h2><div class="ic-s" id="ig-rnd-s">All companies in the gap</div><div class="ic-na">Loading…</div></section>' +
      '<section class="ic" id="ig-co"><h2>Rejected + hold by current company · MTD</h2><div class="ic-s">Rounds 1-3 added up · top 15 companies</div><div class="ic-na">Loading…</div></section>';
    var data = null, orig = null;
    var fR = function (rd, co) {   // the interviews behind a round / company bar, whole or one result
      return function (k) {
        var f = co === undefined ? { ROUND: [rd] } : { "CURRENT COMPANY": [co] };
        if (k === 3) f.RESULT = { not: ["SELECTED", "HOLD", "REJECTED"] }; else if (k !== null) f.RESULT = [GS[k][0]]; else if (co !== undefined) f.RESULT = ["SELECTED", "HOLD", "REJECTED"];
        return f;
      };
    };
    function g(cs, round, name, per) {   // a column under INT-n and its result (INTERVIEWS = the total)
      for (var i = 0; i < cs.length; i++) {
        var gr = (cs[i].groups || []).map(up);
        if (up(cs[i].name) === per && gr.indexOf(round) >= 0 && gr.indexOf(name) >= 0) return i;
      }
      return -1;
    }
    function draw(pick) {
      var cs = data.columns, iC = col(cs, "CURRENT COMPANY"), rows = body(data.rows);
      var tot = data.rows.filter(function (r) { return up(r[0]) === "TOTAL"; })[0];
      var src = pick ? rows.filter(function (r) { return up(r[iC]) === up(pick); }) : (tot ? [tot] : rows);
      document.getElementById("ig-rnd-s").textContent = pick ? pick : "All companies in the gap";
      var byR = RND.map(function (rd) {
        var t = 0, v = [0, 0, 0];
        src.forEach(function (r) {
          t += n(r[g(cs, rd, "INTERVIEWS", "MTD")]);
          GS.slice(0, 3).forEach(function (s, k) { v[k] += n(r[g(cs, rd, s[0], "MTD")]); });
        });
        return { name: rd, parts: v.concat([Math.max(t - v[0] - v[1] - v[2], 0)]), f: fR(rd) };
      });
      put("ig-rnd", byR.some(function (r) { return r.parts.some(function (x) { return x > 0; }); }) ? hbars(byR, GS, "interviews") : '<div class="ic-na">No interviews this month</div>');
      var co = rows.filter(function (r) { return !pick || up(r[iC]) === up(pick); }).map(function (r) {
        var p = [0, 0, 0];
        RND.forEach(function (rd) { GS.slice(0, 3).forEach(function (s, k) { p[k] += n(r[g(cs, rd, s[0], "MTD")]); }); });
        return { name: r[iC], parts: p, f: fR(null, String(r[iC])) };
      }).sort(function (a, b) { return (b.parts[1] + b.parts[2]) - (a.parts[1] + a.parts[2]); }).slice(0, 15);
      put("ig-co", co.length ? hbars(co, GS.slice(0, 3), "interviews") : '<div class="ic-na">No company in the gap</div>');
    }
    function put(id, html) {   // the panel's body (the last child) replaced, redrawn on a filter change
      document.getElementById(id).lastChild.outerHTML = "<div>" + html + "</div>";
    }
    all("GAP_COMP").then(function (d) {
      orig = d;
      onFilter(function (x) {   // the page's filters: the filtered interviews added up by company, in GAP_COMP's columns
        if (!x.on) { data = orig; draw(""); return; }
        var by = {}, rows = [], iC = col(x.summary, "CURRENT COMPANY");
        x.mapped.forEach(function (r) {
          var a = by[r[iC]];
          if (!a) { a = by[r[iC]] = r.map(function (v, i) { return i === iC ? v : 0; }); rows.push(a); }
          x.summary.forEach(function (c, i) { if (c.fmt === "num") a[i] += n(r[i]); });
        });
        data = { columns: x.summary, rows: rows }; draw("");
        document.getElementById("ig-rnd-s").textContent = "The interviews of the filters chosen";
      });
      if (!data) { data = d; draw(""); }
    }).catch(function (e) { ["ig-rnd", "ig-co"].forEach(function (id) { document.getElementById(id).lastChild.outerHTML = '<div class="ic-err">' + esc(e.message || e) + "</div>"; }); });
  }

  box.innerHTML =
    '<section class="ic" id="ic-stage"><h2>Candidates by stage</h2><div class="ic-s">All candidates, the result at each stage</div><div class="ic-na">Loading…</div></section>' +
    '<section class="ic" id="ic-state"><h2>Interviews this month by state</h2><div class="ic-s">Interview rounds 1-3, month to date · top 10 states</div><div class="ic-na">Loading…</div></section>' +
    '<section class="ic ic-wide" id="ic-comp"><h2>Interviews this month by current company</h2><div class="ic-s">Interview rounds 1-3, month to date · top 10 companies</div><div class="ic-na">Loading…</div></section>' +
    '<section class="ic ic-wide" id="ic-day"><h2>CVs handed over per day</h2><div class="ic-s">Interview rounds 1-3, by handover date · last 30 days</div><div class="ic-na">Loading…</div></section>' +
    '<section class="ic ic-wide" id="ic-who"><h2>Interviewer-wise · this month</h2><div class="ic-s">CVs handed over to each interviewer this month and their result</div><div class="ic-na">Loading…</div></section>';
  function fail(id, e) { var s = document.getElementById(id); s.lastChild.outerHTML = '<div class="ic-err">' + esc(e.message || e) + "</div>"; }
  var ORIG = {}, FX = null;   // the unfiltered charts, kept; FX: the filtered list, or null
  function set(id, html) { document.getElementById(id).lastChild.outerHTML = "<div>" + html + "</div>"; }
  function put(id, html, cut) { if (!cut) ORIG[id] = html; if (cut || !FX) set(id, html); }

  // stacked horizontal bars: rows [{name, parts: [value per series]}], series [[key, label, colour]]
  function hbars(rows, series, unit) {
    var mx = Math.max.apply(null, rows.map(function (r) { return r.parts.reduce(function (a, b) { return a + b; }, 0); }).concat([1]));
    return legend(series) + rows.map(function (r) {
      var tot = r.parts.reduce(function (a, b) { return a + b; }, 0);
      var tipT = tipHtml(r.name, series.map(function (s, k) { return [s[1], fmt(r.parts[k]) + (tot ? " · " + Math.round(r.parts[k] / tot * 100) + "%" : ""), s[2]]; })
        .concat([["Total " + unit, fmt(tot)]]));
      var st = function (on) { return series.map(function (s, k) { return [s[1], fmt(r.parts[k]), k === on]; }).concat([["Total " + unit, fmt(tot), on === null]]); };   // the dialog's figures
      var segs = r.parts.map(function (v, k) {
        var d = r.f ? ' data-d="' + esc(JSON.stringify({ title: r.name + " · " + series[k][1], stats: st(k), f: r.f(k) })) + '"' : "";
        return v > 0 ? "<span" + d + ' style="width:' + (v / mx * 100).toFixed(2) + "%;background:" + series[k][2] + '" data-tip="' + esc(tipT) + '"></span>' : "";
      }).join("");
      return '<div class="ic-r"' + (r.f ? act({ title: r.name + " · all " + unit, stats: st(null), f: r.f(null) }) : "") + '><span class="n" title="' + esc(r.name) + '">' + esc(r.name) + '</span><div class="ic-bar">' + segs + '</div><span class="v">' + fmt(tot) + "</span></div>";
    }).join("");
  }

  var RINT = ["INT-1", "INT-2", "INT-3"];
  function fStage(nm) { return function (k) { return { STAGE: [nm], GROUP: k === null ? OUT.map(function (o) { return o[0]; }) : [OUT[k][0]] }; }; }
  function fMtd(name, v) { return function (k) { var f = { INT_MTD: ["Y"], RESULT: k === null ? RES.map(function (o) { return o[0]; }) : [RES[k][0]] }; f[name] = [v]; return f; }; }

  // ---- Candidates by stage (SUMMARY)
  all("SUMMARY").then(function (d) {
    var cs = d.columns, iS = col(cs, "STAGE");
    var ix = OUT.map(function (o) { return col(cs, o[0]); });
    var rows = body(d.rows).map(function (r) { return { name: r[iS], parts: ix.map(function (i) { return i < 0 ? 0 : n(r[i]); }), f: fStage(r[iS]) }; });
    put("ic-stage", rows.length ? hbars(rows, OUT, "candidates") : '<div class="ic-na">No data</div>');
  }).catch(function (e) { fail("ic-stage", e); });

  // ---- Interviews this month by state (DASH) / by current company (COMP): MTD of the three rounds added up
  var RES = [["SELECTED", "Selected", C.good], ["HOLD", "Hold", C.serious], ["REJECTED", "Rejected", C.crit]];
  function byMtd(key, name, id) { all(key).then(function (d) {
    var cs = d.columns, iS = col(cs, name);
    var idx = RES.map(function (o) {   // every MTD column under this result, one per round
      var out = [];
      cs.forEach(function (c, i) { var g = (c.groups || []).map(up); if (up(c.name) === "MTD" && g.indexOf(o[0]) >= 0) out.push(i); });
      return out;
    });
    var rows = body(d.rows).map(function (r) {
      return { name: r[iS], parts: idx.map(function (is) { return is.reduce(function (a, i) { return a + n(r[i]); }, 0); }), f: fMtd(name, String(r[iS])) };
    });
    drawMtd(id, rows);
  }).catch(function (e) { fail(id, e); }); }
  function drawMtd(id, rows, cut) {
    var t = function (r) { return r.parts.reduce(function (x, y) { return x + y; }, 0); };
    rows = rows.filter(t).sort(function (a, b) { return t(b) - t(a); });
    put(id, rows.length ? hbars(rows.slice(0, 10), RES, "interviews") : '<div class="ic-na">No interviews this month' + (cut ? " for these filters" : " yet") + "</div>", cut);
  }
  byMtd("DASH", "STATE", "ic-state");
  byMtd("COMP", "CURRENT COMPANY", "ic-comp");   // 23-Dec-2026: the CURRENT COMPANY tab

  // ---- ISUM: per day (columns) and per interviewer this month (table)
  function day(s) {   // "23-Dec-2026" -> Date
    var m = /^(\d{1,2})-([A-Za-z]{3})-(\d{4})$/.exec(String(s || "").trim());
    return m ? new Date(+m[3], MON[m[2].toUpperCase()], +m[1]) : null;
  }
  all("ISUM").then(function (d) {
    var cs = d.columns, iD = col(cs, "HANDOVER DATE"), iW = col(cs, "HANDOVER TO"), iR = col(cs, "ROUND");
    var fi = F.map(function (f) { return col(cs, f[0]); });
    var rows = body(d.rows).map(function (r) { return { d: day(r[iD]), w: r[iW] || "NOT ASSIGNED YET", rnd: r[iR], v: fi.map(function (i) { return i < 0 ? 0 : n(r[i]); }) }; })
      .filter(function (x) { return x.d; });
    drawDays(rows);
  }).catch(function (e) { fail("ic-day", e); fail("ic-who", e); });
  var F = [["NO. OF CV", "CVs"], ["INTERVIEW PENDING", "Pending"], ["SELECTED", "Selected"], ["REJECTED", "Rejected"], ["HOLD", "Hold"]], FRES = [null, "PENDING", "SELECTED", "REJECTED", "HOLD"];
  var MN = Object.keys(MON).map(function (m) { return m.charAt(0) + m.slice(1).toLowerCase(); });
  function dtx(t) { return ("0" + t.getDate()).slice(-2) + "-" + MN[t.getMonth()] + "-" + t.getFullYear(); }   // as the list writes a date
  function vst(v, on) { return F.map(function (f, k) { return [f[1], fmt(v[k]), k === on]; }); }
  function drawDays(rows, cut) {   // rows = [{d: date, w: interviewer, rnd, v: [CVs, pending, selected, rejected, hold]}]
    // per day, the last 30 days (today back), every day shown, 0 when none
    var today = new Date(); today.setHours(0, 0, 0, 0);
    var days = [], by = {};
    for (var k = 29; k >= 0; k--) { var t = new Date(today); t.setDate(t.getDate() - k); days.push(t); by[t.getTime()] = [0, 0, 0, 0, 0]; }
    rows.forEach(function (x) { var a = by[x.d.getTime()]; if (a) x.v.forEach(function (v, j) { a[j] += v; }); });
    var mx = Math.max.apply(null, days.map(function (t) { return by[t.getTime()][0]; }).concat([1]));
    var lab = function (t) { return t.getDate() + " " + t.toLocaleString("en-IN", { month: "short" }); };
    var cols = days.map(function (t) {
      var a = by[t.getTime()];
      var tp = tipHtml(lab(t) + " " + t.getFullYear(), [["CVs handed over", fmt(a[0])], ["Pending", fmt(a[1]), C.warn], ["Selected", fmt(a[2]), C.good],
        ["Rejected", fmt(a[3]), C.crit], ["Hold", fmt(a[4]), C.serious]]);
      return '<div class="c"' + act({ title: "CVs handed over on " + dtx(t), stats: vst(a, 0), f: { "HANDOVER DATE": [dtx(t)], ROUND: RINT } }) + ' data-tip="' + esc(tp) + '"><b style="height:' + (a[0] / mx * 100).toFixed(2) + '%"></b></div>';
    }).join("");
    var ax = days.map(function (t, j) { return "<span>" + (j % 5 === 0 || j === days.length - 1 ? esc(lab(t)) : "") + "</span>"; }).join("");
    var sum30 = days.reduce(function (s, t) { return s + by[t.getTime()][0]; }, 0);
    put("ic-day", '<div class="ic-lg"><span><i style="background:' + C.s1 + '"></i>CVs handed over · ' + fmt(sum30) + " in 30 days</span></div>" +
      '<div class="ic-cols"><span class="ic-max">' + fmt(mx) + "</span>" + cols + '</div><div class="ic-ax">' + ax + "</div>", cut);

    // interviewer-wise, this month
    var m0 = new Date(today.getFullYear(), today.getMonth(), 1), W = {};
    rows.forEach(function (x) {
      if (x.d < m0 || x.d > today) return;
      var a = W[x.w] || (W[x.w] = { r: {}, v: [0, 0, 0, 0, 0] });
      a.r[x.rnd] = 1; x.v.forEach(function (v, j) { a.v[j] += v; });
    });
    var list = Object.keys(W).map(function (k) { return { w: k, r: Object.keys(W[k].r).sort().join(", "), v: W[k].v }; })
      .sort(function (a, b) { return b.v[0] - a.v[0] || a.w.localeCompare(b.w); });
    if (!list.length) { put("ic-who", '<div class="ic-na">No CVs handed over this month' + (cut ? " for these filters" : " yet") + "</div>", cut); return; }
    var mdays = []; for (var q = new Date(m0); q <= today; q.setDate(q.getDate() + 1)) mdays.push(dtx(q));
    var T = [0, 0, 0, 0, 0]; list.forEach(function (x) { x.v.forEach(function (v, j) { T[j] += v; }); });
    var pct = function (v) { var done = v[2] + v[3] + v[4]; return done ? Math.round(v[2] / done * 100) + "%" : "—"; };
    var tr = function (name, rnd, v, cls) {
      return "<tr" + (cls ? ' class="' + cls + '"' : "") + "><td>" + esc(name) + "</td><td>" + esc(rnd) + "</td>" +
        v.map(function (x, k) {
          var f = { "HANDOVER DATE": mdays, ROUND: RINT }; if (cls !== "tot") f["HANDOVER TO"] = [name]; if (FRES[k]) f.RESULT = [FRES[k]];
          return '<td class="n"' + (x ? act({ title: (cls === "tot" ? "All interviewers" : name) + " · " + F[k][1] + " this month", stats: vst(v, k), f: f }) : "") + ">" + fmt(x) + "</td>";
        }).join("") + '<td class="n">' + pct(v) + "</td></tr>";
    };
    put("ic-who", '<div class="ic-tw"><table class="ic-t"><thead><tr><th>HANDOVER TO</th><th>ROUND</th>' +
      F.map(function (f) { return '<th class="n">' + esc(f[1].toUpperCase()) + "</th>"; }).join("") + '<th class="n" title="Selected out of selected + rejected + hold">SELECTION %</th></tr></thead><tbody>' +
      tr("TOTAL", "", T, "tot") + list.map(function (x) { return tr(x.w, x.r, x.v); }).join("") + "</tbody></table></div>", cut);
  }

  // ---- the page's filters: every chart recounted from the STAGES rows left
  onFilter(function (x) {
    if (!x.on) { if (FX) { FX = null; Object.keys(ORIG).forEach(function (id) { set(id, ORIG[id]); }); } return; }
    FX = x;
    var ix = {}; ["STAGE", "RESULT", "GROUP", "STATE", "CURRENT COMPANY", "ROUND", "INT_MTD", "HANDOVER DATE", "HANDOVER TO"].forEach(function (k) { ix[k] = col(x.columns, k); });
    var v = function (r, k) { return r[ix[k]] == null ? "" : String(r[ix[k]]); };
    function by(key, keep, part, f, size) {
      var m = {}, out = [];
      x.rows.forEach(function (r) {
        var k = v(r, key), p = part(r); if (!keep(r) || p < 0) return;
        if (!m[k]) out.push(m[k] = { name: k, parts: new Array(size + 1).join("0").split("").map(Number), f: f(k) });
        m[k].parts[p]++;
      });
      return out;
    }
    var at = function (L, s) { return L.map(function (o) { return o[0]; }).indexOf(s); };
    var stg = by("STAGE", function () { return true; }, function (r) { return at(OUT, v(r, "GROUP")); }, fStage, OUT.length), ord = ["SCREENING", "INTW-1", "INTW-2", "INTW-3", "DOC"];
    stg.sort(function (a, b) { return ord.indexOf(a.name) - ord.indexOf(b.name); });
    put("ic-stage", stg.length ? hbars(stg, OUT, "candidates") : '<div class="ic-na">No candidates for these filters</div>', true);
    [["STATE", "ic-state"], ["CURRENT COMPANY", "ic-comp"]].forEach(function (c) {
      drawMtd(c[1], by(c[0], function (r) { return v(r, "INT_MTD") === "Y"; }, function (r) { return at(RES, v(r, "RESULT")); }, function (k) { return fMtd(c[0], k); }, RES.length), true);
    });
    drawDays(x.rows.filter(function (r) { return v(r, "ROUND") && v(r, "HANDOVER DATE"); }).map(function (r) {
      return { d: day(v(r, "HANDOVER DATE")), w: v(r, "HANDOVER TO"), rnd: v(r, "ROUND"), v: FRES.map(function (s) { return !s || v(r, "RESULT") === s ? 1 : 0; }) };
    }), true);
  });
})();
