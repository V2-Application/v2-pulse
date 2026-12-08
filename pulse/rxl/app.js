/* RXL report page (/rxl). Data: /api/v1/rxl/meta, /stores (one row per store for the dates and LYSP basis), /trend.
   Every level (zone / region / cluster / state / store) is a sum of store rows; ratios are computed after summing. */
(function () {
  "use strict";
  try { var th = localStorage.getItem("pulse.theme"); if (th === "light" || th === "dark") document.documentElement.setAttribute("data-theme", th); } catch (e) {}
  var $ = function (s) { return document.querySelector(s); };
  var META = {}, STORES = [], RES = {}, TREND = null;
  var TAB = "ov", U = "cr", LEVEL = "zone";
  var D = { preset: "mtd", from: "", to: "" };            // dates
  var L = { mode: "same", from: "", to: "", scale: true };  // LYSP basis
  var F = { zone: "all", region: "all", cluster: "all", state: "all", store: "all", stype: "all", bstatus: "all" };
  var touchedDates = false, seq = 0;
  var SORT = {};                                          // per table: {by, dir}
  var Q = {};                                             // per table search text
  var TABS = [["ov", "Overview", "mtd"], ["pf", "Performance", "mtd"], ["rows", "Rows by", "mtd"], ["sw", "Store-wise", "mtd"], ["sg", "Store growth", "fytd"], ["tr", "Trend", "last_month"]];
  var PRESETS = [["td", "Yesterday (TD)"], ["l3", "Last 3 days"], ["l7", "Last 7 days"], ["l15", "Last 15 days"], ["mtd", "This month (MTD)"], ["last_month", "Last month"], ["fytd", "FY to date"], ["custom", "Custom"]];
  var LYMODES = [["same", "Same day"], ["festival", "Festival dates"], ["custom", "Custom"]];
  var LEVELS = [["zone", "Zone", "ZONE"], ["region", "Region", "REGION"], ["cluster", "Cluster", "CLUSTER"], ["state", "State", "STATE"], ["store", "Store", "STORE_CODE"]];
  var SUMK = ["MONTH_BUDGET", "BUDGET", "ACTUAL", "ACTUAL_BGT", "BUDGET_ACH", "LYSP", "GM", "LY_GM", "SSCY", "SSLY", "AREA_DAY", "AREA_BDAY", "QTY"];

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function num(v) { var n = Number(v); return Number.isFinite(n) ? n : 0; }
  function iso(d) { return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); }
  function pd(s) { var p = String(s).slice(0, 10).split("-"); return new Date(+p[0], +p[1] - 1, +p[2]); }
  function fmtD(s) { if (!s) return "—"; var d = pd(s); return d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" }); }
  function shiftYear(s, n) { var d = pd(s); d.setFullYear(d.getFullYear() + n); return iso(d); }

  /* ---------- dates ---------- */
  function presetRange(p) {
    var today = new Date(), last = META.last_sale_date ? pd(META.last_sale_date) : new Date(today.getTime() - 864e5);
    if (p === "td") return { from: iso(last), to: iso(last) };
    if (/^l[0-9]+$/.test(p)) { var f0 = new Date(last.getTime()); f0.setDate(f0.getDate() - (Number(p.slice(1)) - 1)); return { from: iso(f0), to: iso(last) }; }   // last N days up to the latest sales day
    if (p === "mtd") return { from: iso(new Date(today.getFullYear(), today.getMonth(), 1)), to: iso(today) };
    if (p === "last_month") return { from: iso(new Date(today.getFullYear(), today.getMonth() - 1, 1)), to: iso(new Date(today.getFullYear(), today.getMonth(), 0)) };
    if (p === "fytd") { var y = today.getMonth() >= 3 ? today.getFullYear() : today.getFullYear() - 1; return { from: y + "-04-01", to: iso(today) }; }
    return { from: D.from, to: D.to };
  }
  function setPreset(p) { D.preset = p; if (p !== "custom") { var r = presetRange(p); D.from = r.from; D.to = r.to; } }

  /* ---------- formatting ---------- */
  function amt(v, unit) {
    if (!Number.isFinite(v)) return "—";
    var u = unit || U;
    if (u === "cr") return (v / 1e7).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    if (u === "lakh") return (v / 1e5).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return Math.round(v).toLocaleString("en-IN");
  }
  function kamt(v) { if (!Number.isFinite(v)) return "—"; return U === "rs" ? "₹ " + amt(v, "rs") : (U === "lakh" ? amt(v, "lakh") + " L" : Math.round(v / 1e7).toLocaleString("en-IN") + " Cr"); }
  function pct(v) { return Number.isFinite(v) ? (v * 100).toFixed(1) + "%" : "—"; }
  function gpct(v) { return Number.isFinite(v) ? (v >= 0 ? "▲ " : "▼ ") + (v * 100).toFixed(1) + "%" : "—"; }
  // Tiles: exact figures to 2 decimals (Cr / lakh / %), never rounded to whole numbers.
  function tamt(v) { if (!Number.isFinite(v)) return "—"; return U === "rs" ? "₹ " + v.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : amt(v, U) + (U === "lakh" ? " L" : " Cr"); }
  function tpct(v) { return Number.isFinite(v) ? (v * 100).toFixed(2) + "%" : "—"; }
  function dec(v) { return Number.isFinite(v) ? v.toLocaleString("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: 2 }) : "—"; }

  /* ---------- measures ---------- */
  function agg(rows) { var a = { n: rows.length }; SUMK.forEach(function (k) { a[k] = 0; }); rows.forEach(function (r) { SUMK.forEach(function (k) { a[k] += num(r[k]); }); }); return a; }
  function div(a, b) { return b ? a / b : NaN; }
  var M = {
    month_budget: { l: "Month budget", t: "amt", f: function (a) { return a.MONTH_BUDGET; } },
    budget: { l: "Budget (dates)", t: "amt", f: function (a) { return a.BUDGET; } },
    actual: { l: "Actual", t: "amt", f: function (a) { return a.ACTUAL; } },
    ach: { l: "Ach%", t: "ach", f: function (a) { return div(a.ACTUAL_BGT, a.BUDGET_ACH); } },
    lysp: { l: "LYSP", t: "amt", f: function (a) { return a.LYSP; } },
    s_gr: { l: "S.Gr%", t: "gr", f: function (a) { return div(a.ACTUAL, a.LYSP) - 1; } },
    gm: { l: "GM", t: "amt", f: function (a) { return a.GM; } },
    ly_gm: { l: "LY GM", t: "amt", f: function (a) { return a.LY_GM; } },
    gp_gr: { l: "GP Gr%", t: "gr", f: function (a) { return div(a.GM, a.LY_GM) - 1; } },
    gm_pct: { l: "GM%", t: "pct", f: function (a) { return div(a.GM, a.ACTUAL); } },
    sscy: { l: "Same-store actual", t: "amt", f: function (a) { return a.SSCY; } },
    ssly: { l: "Same-store LY", t: "amt", f: function (a) { return a.SSLY; } },
    sssg: { l: "SSSG%", t: "gr", f: function (a) { return div(a.SSCY, a.SSLY) - 1; } },
    psf_day: { l: "PSF / day", t: "dec", f: function (a) { return div(a.ACTUAL, a.AREA_DAY); } },
    gp_psf_day: { l: "GP PSF / day", t: "dec", f: function (a) { return div(a.GM, a.AREA_DAY); } },
    b_psf_day: { l: "B.PSF / day", t: "dec", f: function (a) { return div(a.BUDGET, a.AREA_BDAY); } },
    qty: { l: "Qty", t: "int", f: function (a) { return a.QTY; } },
    gap: { l: "Sale gap", t: "gap", f: function (a) { return a.ACTUAL_BGT - a.BUDGET_ACH; } },   // actual - budget, budgeted stores, days with sales (same basis as Ach%)
    stores: { l: "Stores", t: "int", f: function (a) { return a.n; } }
  };
  function cell(k, a) {
    var m = M[k], v = m.f(a), cls = "n", txt;
    if (m.t === "amt") txt = amt(v);
    else if (m.t === "gap") { txt = amt(v); if (Number.isFinite(v)) cls += v >= 0 ? " up" : " dn"; }
    else if (m.t === "ach") { txt = pct(v); if (Number.isFinite(v)) cls += v >= 1 ? " g" : v >= 0.9 ? " a" : " r"; if (Number.isFinite(v)) txt = (v >= 1 ? "▲ " : v < 0.9 ? "▼ " : "") + txt; }
    else if (m.t === "gr") { txt = gpct(v); if (Number.isFinite(v)) cls += v >= 0 ? " up" : " dn"; }
    else if (m.t === "pct") txt = pct(v);
    else if (m.t === "dec") txt = dec(v);
    else txt = Number.isFinite(v) ? Math.round(v).toLocaleString("en-IN") : "—";
    return { v: v, html: '<td class="' + cls + '">' + esc(txt) + "</td>" };
  }

  /* ---------- filters ---------- */
  function matchF(s, skip) {
    return (skip === "zone" || F.zone === "all" || s.ZONE === F.zone) && (skip === "region" || F.region === "all" || s.REGION === F.region) &&
      (skip === "cluster" || F.cluster === "all" || s.CLUSTER === F.cluster) && (skip === "state" || F.state === "all" || s.STATE === F.state) &&
      (skip === "store" || F.store === "all" || s.STORE_CODE === F.store) && (skip === "stype" || F.stype === "all" || s.STYPE === F.stype) && (skip === "bstatus" || F.bstatus === "all" || s.BUDGET_STATUS === F.bstatus);
  }
  function rows() { return STORES.filter(function (s) { return matchF(s); }); }
  function uniq(a) { return Array.from(new Set(a.filter(function (x) { return x != null && x !== ""; }))).sort(function (x, y) { return String(x).localeCompare(String(y), "en", { numeric: true }); }); }
  function seg(act, opts, cur) {
    return '<div class="seg" role="group">' + opts.map(function (o) {
      return '<button type="button" data-act="' + act + '" data-v="' + esc(o[0]) + '" aria-pressed="' + (String(o[0]) === String(cur)) + '">' + esc(o[1]) + "</button>";
    }).join("") + "</div>";
  }
  function dinput(id, label, val) { return '<label>' + label + '<input type="date" id="' + id + '" value="' + esc(val || "") + '" min="' + esc(META.first_day || "2025-04-01") + '"></label>'; }
  function buildBars() {
    $("#unit").innerHTML = seg("unit", [["cr", "Crore"], ["lakh", "Lakh"], ["rs", "₹"]], U);
    $("#tabs").innerHTML = TABS.map(function (t) { return '<button type="button" class="tab" role="tab" data-act="tab" data-v="' + t[0] + '" aria-selected="' + (t[0] === TAB) + '">' + t[1] + "</button>"; }).join("");
    var dh = '<div class="grp">Period' + seg("preset", PRESETS, D.preset) + "</div>";
    if (D.preset === "custom") dh += dinput("df", "From", D.from) + dinput("dt", "To", D.to) + '<button type="button" class="apply" data-act="applyDates">Apply</button>';
    dh += '<span class="msg" id="dmsg">' + esc(fmtD(D.from) + " – " + fmtD(D.to)) + "</span>";
    $("#dates").innerHTML = dh;
    var defs = [["zone", "Zone", "ZONE"], ["region", "Region", "REGION"], ["cluster", "Cluster", "CLUSTER"], ["state", "State", "STATE"], ["store", "Store", "STORE_CODE"], ["stype", "Store type (Old / New)", "STYPE"], ["bstatus", "Budget status", "BUDGET_STATUS"]];
    $("#filters").innerHTML = defs.map(function (d) {
      var vals = uniq(STORES.filter(function (s) { return matchF(s, d[0]); }).map(function (s) { return s[d[2]]; }));
      if (F[d[0]] !== "all" && vals.indexOf(F[d[0]]) < 0) vals.unshift(F[d[0]]);
      return '<label>' + d[1] + '<select data-f="' + d[0] + '"><option value="all">All</option>' + vals.map(function (v) {
        var lbl = d[0] === "store" ? v + " · " + ((STORES.find(function (s) { return s.STORE_CODE === v; }) || {}).STORE_NAME || "") : v;
        return '<option value="' + esc(v) + '"' + (v === F[d[0]] ? " selected" : "") + ">" + esc(lbl) + "</option>";
      }).join("") + "</select></label>";
    }).join("");
    var lh = '<span class="lbl">LYSP</span>' + seg("ly", LYMODES, L.mode);
    if (L.mode === "custom") lh += dinput("lf", "LY from", L.from) + dinput("lt", "LY to", L.to) + seg("scale", [["1", "Scale to same days"], ["0", "Totals"]], L.scale ? "1" : "0") +
      '<button type="button" class="apply" data-act="applyLy">Apply</button>';
    lh += '<span class="msg" id="lmsg"></span>';
    $("#lybar").innerHTML = lh;
  }

  /* ---------- data ---------- */
  function getJSON(url) {
    return fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (r.status === 401) { location.href = "/"; throw new Error("Please sign in."); }
      if (r.status === 403 || r.status === 404) return r.json().catch(function () { return {}; }).then(function (j) { throw new Error(r.status === 404 && /Dataset/.test(j.detail || "") ? "You do not have access to the RXL report." : (j.detail || "Not found")); });
      if (!r.ok) return r.text().then(function (t) { var m = t; try { var j = JSON.parse(t); m = j.detail || j.title || t; } catch (e) {} throw new Error(m || "HTTP " + r.status); });
      return r.json();
    });
  }
  function loadStores() {
    var my = ++seq;
    var url = "/api/v1/rxl/stores?from=" + D.from + "&to=" + D.to + "&ly=" + L.mode;
    if (L.mode === "custom") url += "&ly_from=" + L.from + "&ly_to=" + L.to + "&scale=" + (L.scale ? 1 : 0);
    $("#lmsg").textContent = "Loading…"; $("#lmsg").className = "msg";
    return getJSON(url).then(function (j) {
      if (my !== seq) return;
      RES = j.data || {}; STORES = RES.stores || []; TREND = null; tagStores();
      buildBars(); setLyMsg(); render();
    }).catch(function (e) { if (my === seq) { $("#lmsg").textContent = e.message; $("#lmsg").className = "msg err"; } });
  }
  function setLyMsg() {
    var t = L.mode === "same" ? "vs same date last year" : L.mode === "festival" ? "vs festival-aligned LYSP (planning calendar, MIS old-store rule)" :
      "vs " + fmtD(L.from) + " – " + fmtD(L.to) + " (" + RES.ly_days + " LY days vs " + RES.cy_days + " days with sales" + (num(RES.scale) !== 1 ? ", LY scaled" : "") + ")";
    $("#lmsg").textContent = t; $("#lmsg").className = "msg";
  }
  function loadTrend() {
    var p = ["from=" + D.from, "to=" + D.to];
    [["zone", "zone"], ["region", "region"], ["cluster", "cluster"], ["state", "state"], ["store", "store"], ["bstatus", "budget_status"]].forEach(function (x) {
      if (F[x[0]] !== "all") p.push(x[1] + "=" + encodeURIComponent(F[x[0]]));
    });
    if (F.stype !== "all") rows().slice(0, 500).forEach(function (s) { p.push("store=" + encodeURIComponent(s.STORE_CODE)); });   // old / new is decided on the page
    $("#main").innerHTML = '<div class="loading">Loading trend…</div>';
    getJSON("/api/v1/rxl/trend?" + p.join("&")).then(function (j) { TREND = j.data; if (TAB === "tr") render(); })
      .catch(function (e) { $("#main").innerHTML = '<div class="card note">' + esc(e.message) + "</div>"; });
  }

  /* ---------- tables ---------- */
  function groupBy(rs, col) {
    var m = new Map();
    rs.forEach(function (r) { var k = r[col] == null ? "(blank)" : r[col]; if (!m.has(k)) m.set(k, []); m.get(k).push(r); });
    return Array.from(m, function (e) { return { key: e[0], rows: e[1], a: agg(e[1]) }; });
  }
  function table(id, title, keyCols, groups, measures, defSort) {
    var st = SORT[id] || (SORT[id] = { by: defSort || "actual", dir: "desc" });
    var q = (Q[id] || "").toLowerCase();
    var list = groups.filter(function (g) { return !q || keyCols.some(function (k) { return String(g.keys[k.k] || "").toLowerCase().indexOf(q) >= 0; }); });
    list.sort(function (x, y) {
      var kc = keyCols.find(function (k) { return k.k === st.by; });
      var a = kc ? String(x.keys[st.by] || "") : M[st.by].f(x.a), b = kc ? String(y.keys[st.by] || "") : M[st.by].f(y.a);
      if (kc) return st.dir === "asc" ? a.localeCompare(b, "en", { numeric: true }) : b.localeCompare(a, "en", { numeric: true });
      a = Number.isFinite(a) ? a : -Infinity; b = Number.isFinite(b) ? b : -Infinity;
      return st.dir === "asc" ? a - b : b - a;
    });
    var tot = agg([].concat.apply([], list.map(function (g) { return g.rows; })));
    var arrow = function (k) { return st.by === k ? ' <span class="ar">' + (st.dir === "asc" ? "▲" : "▼") + "</span>" : ""; };
    var head = keyCols.map(function (k) { return '<th data-act="sort" data-t="' + id + '" data-v="' + k.k + '">' + esc(k.l) + arrow(k.k) + "</th>"; }).join("") +
      measures.map(function (m) { return '<th class="n" data-act="sort" data-t="' + id + '" data-v="' + m + '">' + esc(M[m].l) + arrow(m) + "</th>"; }).join("");
    var totRow = '<tr class="tot"><td colspan="' + keyCols.length + '">Total (' + list.length + ")</td>" + measures.map(function (m) { return cell(m, tot).html; }).join("") + "</tr>";
    var body = list.map(function (g) {
      return "<tr>" + keyCols.map(function (k) { return "<td>" + esc(g.keys[k.k]) + "</td>"; }).join("") + measures.map(function (m) { return cell(m, g.a).html; }).join("") + "</tr>";
    }).join("");
    TBL[id] = { keyCols: keyCols, measures: measures, list: list, tot: tot, title: title };
    return '<section class="card"><div class="chead"><h2>' + esc(title) + '</h2><div class="tools"><input type="search" placeholder="Search" data-q="' + id + '" value="' + esc(Q[id] || "") + '">' +
      '<button type="button" class="btn" data-act="csv" data-v="' + id + '">Download CSV</button></div></div>' +
      '<div class="tw"><table><thead><tr>' + head + "</tr></thead><tbody>" + totRow + body + "</tbody></table></div></section>";
  }
  var TBL = {};
  function storeGroups(rs) { return rs.map(function (r) { return { keys: { code: r.STORE_CODE, name: r.STORE_NAME, state: r.STATE }, rows: [r], a: agg([r]) }; }); }
  function levelGroups(rs, lvl) { var col = LEVELS.find(function (l) { return l[0] === lvl; })[2]; return groupBy(rs, col).map(function (g) { return { keys: { k: g.key }, rows: g.rows, a: g.a }; }); }
  var SCOLS = [{ k: "code", l: "Store code" }, { k: "name", l: "Store" }, { k: "state", l: "State" }];

  /* ---------- views ---------- */
  function kpis(a) {
    var list = [["month_budget", "Month budget"], ["budget", "Budget (dates)"], ["actual", "Actual"], ["ach", "Ach%"], ["s_gr", "S.Gr%"], ["sssg", "SSSG%"]];
    return '<div class="kpis">' + list.map(function (x) {
      var m = M[x[0]], v = m.f(a), txt, cls = "";
      if (m.t === "amt") txt = tamt(v);
      else if (m.t === "ach") { txt = (v >= 1 ? "▲ " : "▼ ") + tpct(v); cls = Number.isFinite(v) ? (v >= 1 ? "pos" : "neg") : ""; }
      else { txt = Number.isFinite(v) ? (v >= 0 ? "▲ " : "▼ ") + tpct(v) : "—"; cls = Number.isFinite(v) ? (v >= 0 ? "pos" : "neg") : ""; }
      return '<div class="kpi ' + cls + '"><div class="l">' + x[1] + '</div><div class="v ' + cls + '">' + esc(txt) + "</div></div>";
    }).join("") + "</div>";
  }
  // Performance tiles: sale gap, PSF, old / new stores, growth / de-growth stores (old stores, same-store basis).
  function ptile(l, v, s, cls) { return '<div class="kpi ' + (cls || "") + '"><div class="l">' + esc(l) + '</div><div class="v ' + (cls || "") + '">' + esc(v) + '</div>' + (s ? '<div class="s">' + esc(s) + "</div>" : "") + "</div>"; }
  function perfKpis(rs, a) {
    var gap = M.gap.f(a), psf = M.psf_day.f(a), bpsf = M.b_psf_day.f(a);
    var old = rs.filter(function (s) { return s.STYPE === "Old"; }), nw = rs.filter(function (s) { return s.STYPE === "New"; });
    var ao = agg(old), an = agg(nw), gr = old.filter(function (s) { return s.GSTAT === "Growth"; }).length, dg = old.length - gr;
    var sg = M.sssg.f(ao), share = div(an.ACTUAL, a.ACTUAL);
    return '<div class="kpis">' +
      ptile("Sale gap vs budget", Number.isFinite(gap) ? (gap >= 0 ? "▲ " : "▼ ") + tamt(Math.abs(gap)) : "—", Number.isFinite(gap) ? (gap >= 0 ? "Ahead of budget" : "Short of budget") + " · Ach " + tpct(M.ach.f(a)) : "", Number.isFinite(gap) ? (gap >= 0 ? "pos" : "neg") : "") +
      ptile("Sale per sq ft / day", Number.isFinite(psf) ? "₹ " + dec(psf) : "—", "Budget ₹ " + dec(bpsf), Number.isFinite(psf) && Number.isFinite(bpsf) ? (psf >= bpsf ? "pos" : "neg") : "") +
      ptile("Old stores", String(old.length), "Sale " + tamt(ao.ACTUAL) + " · SSSG " + (Number.isFinite(sg) ? (sg >= 0 ? "▲ " : "▼ ") + tpct(sg) : "—")) +
      ptile("New stores", String(nw.length), "Sale " + tamt(an.ACTUAL) + " · " + (Number.isFinite(share) ? tpct(share) : "—") + " of sale") +
      ptile("Growth stores", String(gr), "old stores above LY", gr ? "pos" : "") +
      ptile("De-growth stores", String(dg), "old stores at or below LY", dg ? "neg" : "") + "</div>";
  }
  function typeGroups(rs, col, order) {
    var g = groupBy(rs, col).map(function (x) { return { keys: { k: x.key }, rows: x.rows, a: x.a }; });
    return order.map(function (o) { return g.find(function (x) { return x.keys.k === o; }); }).filter(Boolean);
  }
  // Performance blocks (Retail Head Dashboard style): Top / Bottom N by level, bar per row.
  var PB = {};   // per block: {lvl, mode, n}
  var PBLOCKS = [
    { t: "Sale Gap vs Budget", m: "gap", f: "amt", neg: function (v) { return v < 0; } },
    { t: "Achievement %", m: "ach", f: "pct", neg: function (v) { return v < 1; } },
    { t: "Sales Growth / De-growth %", m: "s_gr", f: "gr", neg: function (v) { return v < 0; } },
    { t: "Same Store Growth %", m: "sssg", f: "gr", neg: function (v) { return v < 0; }, only: "Old" },
    { t: "Sale per sq ft / day", m: "psf_day", f: "psf", neg: function () { return false; } },
    { t: "New Stores Achievement %", m: "ach", f: "pct", neg: function (v) { return v < 1; }, only: "New" }
  ];
  function pbVal(b, v) {
    if (!Number.isFinite(v)) return "—";
    if (b.f === "amt") return (v >= 0 ? "▲ " : "▼ ") + tamt(Math.abs(v));
    if (b.f === "pct") return tpct(v);
    if (b.f === "gr") return (v >= 0 ? "▲ " : "▼ ") + tpct(v);
    return "₹ " + dec(v);
  }
  function pbSeg(i, k, opts, cur) {
    return '<div class="seg" role="group">' + opts.map(function (o) {
      return '<button type="button" data-act="pb" data-b="' + i + '" data-k="' + k + '" data-v="' + esc(o[0]) + '" aria-pressed="' + (String(o[0]) === String(cur)) + '">' + esc(o[1]) + "</button>";
    }).join("") + "</div>";
  }
  function pblock(b, i, rs) {
    var st = PB[i] || (PB[i] = { lvl: "store", mode: "top", n: 5 });
    var src = b.only ? rs.filter(function (s) { return s.STYPE === b.only; }) : rs;
    var col = LEVELS.find(function (l) { return l[0] === st.lvl; })[2];
    var items = groupBy(src, col).map(function (g) {
      var nm = st.lvl === "store" ? g.key + " · " + ((g.rows[0] || {}).STORE_NAME || "") : g.key;
      return { name: nm, v: M[b.m].f(g.a) };
    }).filter(function (x) { return Number.isFinite(x.v); });
    items.sort(function (x, y) { return st.mode === "top" ? y.v - x.v : x.v - y.v; });
    var shown = items.slice(0, st.n);
    var max = Math.max.apply(null, [1e-9].concat(shown.map(function (x) { return Math.abs(x.v); })));
    var tot = M[b.m].f(agg(src));
    var body = shown.length ? shown.map(function (x) {
      var neg = b.neg(x.v);
      return '<div class="prow' + (neg ? " neg" : b.f !== "psf" ? " up" : "") + '"><span class="name" title="' + esc(x.name) + '">' + esc(x.name) + "</span>" +
        '<span class="pbar"><i data-w="' + (Math.abs(x.v) / max * 100).toFixed(1) + '"></i></span><span class="val">' + esc(pbVal(b, x.v)) + "</span></div>";
    }).join("") : '<div class="note">No data</div>';
    return '<section class="card pcard"><h2>' + esc(b.t) + "</h2>" +
      '<div class="ctrl">' + pbSeg(i, "lvl", LEVELS.map(function (l) { return [l[0], l[1]]; }), st.lvl) + pbSeg(i, "mode", [["top", "Top"], ["bottom", "Bottom"]], st.mode) +
      pbSeg(i, "n", [[5, "5"], [10, "10"], [20, "20"]], st.n) + "</div>" +
      '<div class="ptotal">' + esc((b.only ? b.only + " stores" : "Selected area") + " · " + src.length + " stores · " + pbVal(b, tot)) + "</div>" + body + "</section>";
  }
  function tagStores() {   // Old = same store (MIS old-store rule, has same-store LY sale); New = the rest
    STORES.forEach(function (s) {
      s.STYPE = num(s.SSLY) > 0 ? "Old" : "New";
      s.GSTAT = s.STYPE === "New" ? "New stores" : num(s.SSCY) > num(s.SSLY) ? "Growth" : "De-growth";
    });
  }
  function zoneBars(rs) {
    var g = groupBy(rs, "ZONE").map(function (x) { return { k: x.key, v: M.ach.f(x.a) }; }).filter(function (x) { return Number.isFinite(x.v); }).sort(function (a, b) { return b.v - a.v; });
    var max = Math.max.apply(null, [1e-9].concat(g.map(function (x) { return x.v; })));
    return '<section class="card"><div class="chead"><h2>Ach% by zone</h2></div><div class="blist">' + (g.length ? g.map(function (x) {
      return '<div class="row"><span>' + esc(x.k) + '</span><span class="b"><i data-w="' + (x.v / max * 100).toFixed(1) + '"></i></span><span class="v" style="color:var(--' + (x.v >= 1 ? "ok" : x.v >= 0.9 ? "warn" : "bad") + ')">' + pct(x.v) + "</span></div>";
    }).join("") : '<div class="note">No data</div>') + "</div></section>";
  }
  function trendView() {
    if (!TREND) { loadTrend(); return '<div class="loading">Loading trend…</div>'; }
    var d = TREND.daily || [];
    var W = 1000, H = 280, P = 40;
    var max = Math.max.apply(null, [1].concat(d.map(function (r) { return Math.max(num(r.ACTUAL), num(r.BUDGET)); })));
    var x = function (i) { return P + (d.length > 1 ? i * (W - 2 * P) / (d.length - 1) : (W - 2 * P) / 2); };
    var y = function (v) { return H - 24 - (num(v) / max) * (H - 50); };
    var line = function (k) { return d.map(function (r, i) { return x(i).toFixed(1) + "," + y(r[k]).toFixed(1); }).join(" "); };
    var ticks = [0, 0.25, 0.5, 0.75, 1].map(function (t) { var v = max * t, yy = y(v); return '<line x1="' + P + '" x2="' + (W - 10) + '" y1="' + yy + '" y2="' + yy + '" stroke="var(--surface-3)"/><text x="' + (P - 6) + '" y="' + (yy + 4) + '" text-anchor="end" font-size="11" fill="var(--text-3)">' + esc(kamt(v)) + "</text>"; }).join("");
    var step = Math.max(1, Math.ceil(d.length / 12));
    var xl = d.map(function (r, i) { return i % step ? "" : '<text x="' + x(i) + '" y="' + (H - 6) + '" text-anchor="middle" font-size="11" fill="var(--text-3)">' + esc(fmtD(r.D).slice(0, 6)) + "</text>"; }).join("");
    var svg = '<svg class="chart" viewBox="0 0 ' + W + " " + H + '" preserveAspectRatio="none">' + ticks + xl +
      '<polyline fill="none" stroke="var(--text-3)" stroke-width="2" stroke-dasharray="5 4" points="' + line("BUDGET") + '"/>' +
      '<polyline fill="none" stroke="var(--brand)" stroke-width="2.5" points="' + line("ACTUAL") + '"/></svg>';
    var mx = TREND.matrix || [], months = uniq(mx.map(function (r) { return r.M; })), states = uniq(mx.map(function (r) { return r.STATE; }));
    var cellM = function (s, m) { var r = mx.find(function (z) { return z.STATE === s && z.M === m; }); var v = r ? div(num(r.ACTUAL_BGT), num(r.BUDGET_ACH)) : NaN;
      return '<td class="n' + (Number.isFinite(v) ? (v >= 1 ? " g" : v >= 0.9 ? " a" : " r") : "") + '">' + pct(v) + "</td>"; };
    var mtab = '<div class="tw"><table><thead><tr><th>State</th>' + months.map(function (m) { return '<th class="n">' + esc(pd(m).toLocaleDateString("en-GB", { month: "short", year: "numeric" })) + "</th>"; }).join("") + "</tr></thead><tbody>" +
      states.map(function (s) { return "<tr><td>" + esc(s) + "</td>" + months.map(function (m) { return cellM(s, m); }).join("") + "</tr>"; }).join("") + "</tbody></table></div>";
    return '<section class="card"><div class="chead"><h2>Daily actual vs budget</h2></div>' + (d.length ? svg : '<div class="note">No data</div>') +
      '<div class="legend"><span><i style="background:var(--brand)"></i>Actual</span><span><i style="background:var(--text-3)"></i>Budget</span></div></section>' +
      '<section class="card"><div class="chead"><h2>Ach% by state and month</h2></div>' + (mx.length ? mtab : '<div class="note">No data</div>') + "</section>";
  }
  function render() {
    var rs = rows(), a = agg(rs), html;
    $("#badge").textContent = (META.user && META.user.scope) || "Your stores";
    $("#sub").textContent = "Store sale vs budget · " + fmtD(D.from) + " – " + fmtD(D.to) + " · data up to " + fmtD(META.last_sale_date) + " · " + rs.length + " stores";
    if (TAB === "ov") {
      html = kpis(a) + perfKpis(rs, a) + table("ovs", "By store", SCOLS, storeGroups(rs), ["month_budget", "budget", "actual", "gap", "ach", "lysp", "s_gr", "sssg", "gm_pct", "psf_day", "b_psf_day"]) +
        '<div class="two">' + table("ovt", "By state", [{ k: "k", l: "State" }], levelGroups(rs, "state"), ["month_budget", "budget", "actual", "ach", "lysp", "s_gr", "gp_gr", "sssg", "gm_pct", "psf_day"]) + zoneBars(rs) + "</div>";
    } else if (TAB === "pf") {
      html = perfKpis(rs, a) + '<div class="pgrid">' + PBLOCKS.map(function (b, i) { return pblock(b, i, rs); }).join("") + "</div>";
    } else if (TAB === "rows") {
      var lv = LEVELS.find(function (l) { return l[0] === LEVEL; });
      html = '<div class="bar" style="margin:0 0 10px"><span class="lbl">Rows by</span>' + seg("level", LEVELS.map(function (l) { return [l[0], l[1]]; }), LEVEL) + "</div>" +
        table("rows", "Rows by " + lv[1].toLowerCase(), LEVEL === "store" ? SCOLS : [{ k: "k", l: lv[1] }], LEVEL === "store" ? storeGroups(rs) : levelGroups(rs, LEVEL),
          ["month_budget", "budget", "actual", "gap", "ach", "lysp", "s_gr", "sssg", "gm_pct", "psf_day", "b_psf_day"]);
    } else if (TAB === "sw") {
      html = table("sw", "Store-wise", SCOLS, storeGroups(rs), ["month_budget", "budget", "actual", "gap", "ach", "b_psf_day", "psf_day", "gp_psf_day", "lysp", "s_gr", "gp_gr"]);
    } else if (TAB === "sg") {
      html = kpis(a) + table("sg", "Store growth", SCOLS, storeGroups(rs), ["actual", "lysp", "s_gr", "gm", "ly_gm", "gp_gr", "sscy", "ssly", "sssg", "psf_day"], "s_gr");
    } else html = trendView();
    $("#main").innerHTML = html;
    document.querySelectorAll(".blist i[data-w], .pbar i[data-w]").forEach(function (el) { el.style.width = el.dataset.w + "%"; });
  }
  function csv(id) {
    var t = TBL[id]; if (!t) return;
    var rowsOut = [t.keyCols.map(function (k) { return k.l; }).concat(t.measures.map(function (m) { return M[m].l; }))];
    var val = function (m, a) { var v = M[m].f(a); return Number.isFinite(v) ? (M[m].t === "amt" || M[m].t === "gap" || M[m].t === "int" ? Math.round(v) : +v.toFixed(4)) : ""; };
    rowsOut.push(["Total"].concat(t.keyCols.slice(1).map(function () { return ""; })).concat(t.measures.map(function (m) { return val(m, t.tot); })));
    t.list.forEach(function (g) { rowsOut.push(t.keyCols.map(function (k) { return g.keys[k.k]; }).concat(t.measures.map(function (m) { return val(m, g.a); }))); });
    // 08-Dec-2026 security: CSV formula injection - text cells starting = + - @ TAB CR get a leading ' (numbers untouched)
    var s = rowsOut.map(function (r) { return r.map(function (c) { c = String(c == null ? "" : c); if (/^[=+\-@\t\r]/.test(c) && !/^[-+]?\d+(\.\d+)?$/.test(c)) c = "'" + c; return /[",\n]/.test(c) ? '"' + c.replace(/"/g, '""') + '"' : c; }).join(","); }).join("\r\n");
    var a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["﻿" + s], { type: "text/csv" }));
    a.download = "RXL " + t.title + " " + D.from + " to " + D.to + ".csv"; document.body.appendChild(a); a.click(); a.remove();
  }

  /* ---------- events ---------- */
  function readRange(fid, tid) {
    var f = ($("#" + fid) || {}).value, t = ($("#" + tid) || {}).value;
    if (!f || !t) throw new Error("Pick both dates.");
    if (f > t) throw new Error("The start date must be on or before the end date.");
    if (f < (META.first_day || "2025-04-01")) throw new Error("Sales history starts on " + fmtD(META.first_day) + ".");
    return { from: f, to: t };
  }
  document.addEventListener("click", function (e) {
    var t = e.target.closest("[data-act]"); if (!t) return;
    var a = t.dataset.act, v = t.dataset.v;
    if (a === "tab") {
      TAB = v; var def = TABS.find(function (x) { return x[0] === v; })[2];
      if (!touchedDates && D.preset !== def) { setPreset(def); buildBars(); loadStores(); return; }
      buildBars(); render(); return;
    }
    if (a === "unit") { U = v; buildBars(); render(); return; }
    if (a === "preset") { touchedDates = true; setPreset(v); if (v === "custom" && !D.from) { var r = presetRange("mtd"); D.from = r.from; D.to = r.to; } buildBars(); if (v !== "custom") loadStores(); return; }
    if (a === "applyDates") { try { var r2 = readRange("df", "dt"); D.from = r2.from; D.to = r2.to; touchedDates = true; buildBars(); loadStores(); } catch (err) { $("#dmsg").textContent = err.message; $("#dmsg").className = "msg err"; } return; }
    if (a === "ly") { L.mode = v; if (v === "custom" && !L.from) { L.from = shiftYear(D.from, -1); L.to = shiftYear(D.to, -1); } buildBars(); if (v !== "custom") loadStores(); else $("#lmsg").textContent = "Pick last year's dates and click Apply."; return; }
    if (a === "scale") { L.scale = v === "1"; buildBars(); loadStores(); return; }
    if (a === "applyLy") { try { var r3 = readRange("lf", "lt"); L.from = r3.from; L.to = r3.to; buildBars(); loadStores(); } catch (err) { $("#lmsg").textContent = err.message; $("#lmsg").className = "msg err"; } return; }
    if (a === "level") { LEVEL = v; buildBars(); render(); return; }
    if (a === "pb") { var pst = PB[t.dataset.b]; pst[t.dataset.k] = t.dataset.k === "n" ? Number(v) : v; render(); return; }
    if (a === "sort") { var st = SORT[t.dataset.t] || {}; SORT[t.dataset.t] = { by: v, dir: st.by === v && st.dir === "desc" ? "asc" : "desc" }; render(); return; }
    if (a === "csv") { csv(v); return; }
  });
  document.addEventListener("change", function (e) {
    var s = e.target.closest("select[data-f]"); if (!s) return;
    F[s.dataset.f] = s.value; TREND = null; buildBars(); render();
  });
  var qTimer = null;
  document.addEventListener("input", function (e) {
    var s = e.target.closest("input[data-q]"); if (!s) return;
    Q[s.dataset.q] = s.value; clearTimeout(qTimer);
    qTimer = setTimeout(function () { var pos = s.selectionStart, id = s.dataset.q; render(); var n = document.querySelector('input[data-q="' + id + '"]'); if (n) { n.focus(); try { n.setSelectionRange(pos, pos); } catch (er) {} } }, 250);
  });

  /* ---------- hide / show the summary tiles on every tab (remembered in this browser) ---------- */
  function tilesShow(hide) {
    document.body.classList.toggle("notiles", hide);
    var b = $("#tiles"); b.setAttribute("aria-pressed", String(hide)); b.textContent = hide ? "Show tiles" : "Hide tiles";
    b.title = hide ? "Show the summary tiles again" : "Hide the summary tiles on every tab";
  }
  var hideTiles = false;
  try { hideTiles = localStorage.getItem("rxl.hideTiles") === "1"; } catch (e) {}
  tilesShow(hideTiles);
  $("#tiles").addEventListener("click", function () {
    hideTiles = !hideTiles; tilesShow(hideTiles);
    try { localStorage.setItem("rxl.hideTiles", hideTiles ? "1" : "0"); } catch (e) {}
  });

  /* ---------- favourite (catalogue report RXL_REPORT_PAGE) ---------- */
  var FAV = { kind: "report", ref: "RXL_REPORT_PAGE" };
  function csrf() { var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/); return m ? decodeURIComponent(m[1]) : ""; }
  function favShow(on) { var b = $("#fav"); b.hidden = false; b.setAttribute("aria-pressed", String(on)); b.querySelector(".star").textContent = on ? "★" : "☆"; b.title = on ? "Remove from My workspace on Home" : "Add to My workspace on Home"; }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("#fav"); if (!b || b.disabled) return;
    var on = b.getAttribute("aria-pressed") === "true"; b.disabled = true;
    // 08-Dec-2026 security: encode the path segment (constant today; matches rhd)
    (on ? fetch("/api/v1/me/favorites/" + FAV.kind + "/" + encodeURIComponent(FAV.ref), { method: "DELETE", credentials: "same-origin", headers: { "X-CSRF-Token": csrf() } })
        : fetch("/api/v1/me/favorites", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() }, body: JSON.stringify(FAV) }))
      .then(function (r) { if (r.ok) favShow(!on); }).finally(function () { b.disabled = false; });
  });

  $("#foot").innerHTML = "<p><b>Actual</b>: net sale (SAP billing, net of returns; GOLD.MIS_STORE_DAY, same as the MIS RXL summary). <b>Budget (dates)</b>: each day's budget (store's LY daily pattern within the month); <b>Month budget</b>: full month budget of the months in the range. <b>Ach%</b> = actual of budgeted stores ÷ budget of the days that have sales (green ≥ 100%, amber 90–100%, red below 90%).</p>" +
    "<p><b>LYSP</b>: <b>Same day</b> = same date last year (default). <b>Festival dates</b> = each store's festival-aligned last-year date from the planning calendar, like the MIS summary; same store = opened on or before the LYSP date of the 1st of the month. <b>Custom</b> = last year's sale on the dates you pick (Scale to same days compares per day when the ranges differ in length); same store = opened on or before the LY start date. Last-year values count only days that already have sales.</p>" +
    "<p><b>Time hierarchy</b>: Yesterday (TD) and Last 3 / 7 / 15 days end on the latest day with sales. <b>Plant hierarchy</b>: Zone › Region › Cluster › State › Store, store type and budget status; each list shows only values within the other picks.</p>" +
    "<p><b>Sale gap</b> = actual − budget of budgeted stores on the days that have sales (the same basis as Ach%; ▼ = short of budget). <b>Old stores</b> = same stores (MIS old-store rule for the LYSP basis picked, with last-year sale); <b>New stores</b> = the rest. <b>Growth / De-growth stores</b> = old stores whose sale is above / at or below their last-year sale.</p>" +
    "<p><b>PSF / day</b> = actual ÷ (area × days); <b>B.PSF / day</b> = budget ÷ (area × budget days). Rows are limited to your stores; data refreshes daily ~05:30 IST.</p>";

  getJSON("/api/v1/rxl/meta").then(function (j) {
    META = j.data || {}; setPreset("mtd"); buildBars();
    getJSON("/api/v1/me/favorites").then(function (f) { favShow((f.data || []).some(function (x) { return x.kind === FAV.kind && x.ref === FAV.ref; })); }).catch(function () {});
    return loadStores();
  }).catch(function (e) {
    $("#badge").textContent = "Data error"; $("#badge").classList.add("err");
    $("#main").innerHTML = '<div class="card note">' + esc(e.message) + "</div>";
  });
})();
