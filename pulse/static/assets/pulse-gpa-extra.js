/* V2Pulse add-on: AUTO SALE & PLAN VS AVG - ROLLING MONTHS (masters page pln-grid-plan-avg-all) only.   05-Dec-2026
 * 1. MULTI-SELECT dropdowns (user 05-Dec: "multi select option for all drop downs"): clicking a dropdown of the
 *    filter row (pulse-salesgap.js #sg-sl) opens a tick-box list (search, Select all, Clear, Apply) -> one page filter
 *    "<col> in [..]". The dropdown then shows "(N selected)".
 * 2. SELECTED MONTHS columns (user 05-Dec: "selected months BGT sale total and avg columns, display and stock also"):
 *    when months are picked in MONTH, six Q columns after "12 MTH AVG STK_Q" and six V columns after "12 MTH AVG STK_V":
 *    SEL MTH BGT / AVG BGT / DISP / AVG DISP / STK / AVG STK = total and average (months above 0) of the picked months
 *    for that store x MAJ-CAT (MRDC = company), Q in thousands, V in lakhs. Read from the page's own rows API with the
 *    page filters, for the rows on screen. No MONTH picked = columns not shown.
 *    gx13 (07-Dec): Views dropdown (no data-col) left as a normal dropdown - it could not be opened.
 *    gx11: GRAND TOTAL only on AUTO VS ACTUAL SALE GAP (removed from ROLLING MONTH PLAN).
 *    gx10: SUB TOTAL removed; GRAND TOTAL moved to the bottom (tfoot, sticky), follows every filter change.
 *    gx8: hiding by a <style> (new rows hidden too); GRAND TOTAL row (all filtered rows, from the coarsest matching level).
 *    gx7: also on dgap-grid-plan-auto-act-gap (AUTO VS ACTUAL SALE GAP): GROUP BY default + hiding only.
 *    gx5: GROUP BY (GRP_LEVEL): default MAJ CAT, columns below the level hidden, SEL MTH rows matched on the whole hierarchy.
 *    gx4: SEL MONTHS column removed (user).
 *    gx3: rows asked in batches of 50 stores / MAJ-CATs (the server refuses a longer list).
 *    gx2: + SEL MONTHS column first (the picked months, e.g. DEC-26, JAN-27).
 * The GAP page (dgap-grid-plan-avg-gap) is not touched. */
(function () {
  "use strict";
  var CODE = "pln-grid-plan-avg-all";
  var PAGES = [CODE, "dgap-grid-plan-auto-act-gap"];   // gx7: + AUTO VS ACTUAL SALE GAP (GROUP BY default + column hiding; no SEL MTH columns there)
  function onPage() { var p = location.pathname.replace(/\/+$/, ""); return PAGES.some(function (c) { return p === "/masters/view/" + c; }); }
  function isMain() { return location.pathname.replace(/\/+$/, "") === "/masters/view/" + CODE; }
  function getF() { try { var f = new URL(location.href).searchParams.get("f"); var a = f ? JSON.parse(f) : []; return Array.isArray(a) ? a : []; } catch (e) { return []; } }
  function setF(arr) {
    var u = new URL(location.href);
    if (arr.length) u.searchParams.set("f", JSON.stringify(arr)); else u.searchParams.delete("f");
    u.searchParams.delete("page");
    history.pushState(history.state, "", u.toString());
    try { window.dispatchEvent(new PopStateEvent("popstate", { state: history.state })); } catch (e) { location.href = u.toString(); }
  }
  var CSS =
    ".gx-pop{position:absolute;z-index:10000;background:var(--surface,#fff);color:var(--text,#222);border:1px solid var(--border,#ccc);border-radius:8px;" +
    "box-shadow:0 8px 24px rgba(0,0,0,.25);padding:8px;width:260px;font:12.5px system-ui,sans-serif}" +
    ".gx-pop input.gx-q{width:100%;box-sizing:border-box;height:28px;padding:2px 6px;margin-bottom:6px;border:1px solid var(--border,#ccc);border-radius:6px;background:transparent;color:inherit}" +
    ".gx-pop .gx-list{max-height:280px;overflow:auto;border-top:1px solid var(--border,#ddd);border-bottom:1px solid var(--border,#ddd);padding:4px 0}" +
    ".gx-pop label{display:flex;gap:6px;align-items:center;padding:3px 2px;cursor:pointer;font-weight:400;font-size:12.5px;color:inherit}" +
    ".gx-pop label.sg-zero{opacity:.5}" +
    ".gx-pop .gx-btns{display:flex;gap:6px;justify-content:flex-end;margin-top:6px}" +
    ".gx-pop .gx-btns button{height:26px;padding:0 10px;border-radius:6px;border:1px solid var(--border,#ccc);background:transparent;color:inherit;cursor:pointer}" +
    ".gx-pop .gx-btns button.gx-ok{background:var(--brand,#2563eb);border-color:var(--brand,#2563eb);color:#fff}" +
    "table.data th.gx-sm,table.data td.gx-sm{text-align:right;white-space:nowrap}" +
    "table.data tr.gx-tot th{position:sticky;bottom:0;z-index:2;font-weight:700;background:var(--surface-2,#eef3ff);border-top:2px solid var(--brand,#2563eb);white-space:nowrap}" +
    "table.data th.gx-sm{background:var(--surface-2,rgba(37,99,235,.12))}";

  /* ---------- 1. multi-select ---------- */
  var pop = null;
  function closePop() { if (pop) { pop.remove(); pop = null; } }
  function openPop(sel) {
    closePop();
    var col = sel.getAttribute("data-col"); if (!col || col.indexOf("__") === 0) return;
    var cur = getF().filter(function (x) { return x.col === col && x.op === "in" && Array.isArray(x.value); })[0];
    var on = {}; (cur ? cur.value : []).forEach(function (v) { on[String(v)] = 1; });
    pop = document.createElement("div"); pop.className = "gx-pop";
    pop.innerHTML = '<input class="gx-q" placeholder="Search..."><div class="gx-list"></div>' +
      '<div class="gx-btns"><button type="button" class="gx-all">Select all</button><button type="button" class="gx-none">Clear</button><button type="button" class="gx-ok">Apply</button></div>';
    var list = pop.querySelector(".gx-list");
    for (var i = 0; i < sel.options.length; i++) {
      var o = sel.options[i]; if (o.value === "" || o.value === "__multi") continue;
      var lab = document.createElement("label"); if (o.className) lab.className = o.className;
      var cb = document.createElement("input"); cb.type = "checkbox"; cb.value = o.value; cb.checked = !!on[o.value];
      lab.appendChild(cb); lab.appendChild(document.createTextNode(o.textContent)); list.appendChild(lab);
    }
    var q = pop.querySelector(".gx-q");
    q.addEventListener("input", function () {
      var t = q.value.trim().toLowerCase();
      list.querySelectorAll("label").forEach(function (l) { l.style.display = !t || l.textContent.toLowerCase().indexOf(t) >= 0 ? "" : "none"; });
    });
    pop.querySelector(".gx-all").onclick = function () { list.querySelectorAll("label").forEach(function (l) { if (l.style.display !== "none") l.firstChild.checked = true; }); };
    pop.querySelector(".gx-none").onclick = function () { list.querySelectorAll("input").forEach(function (x) { x.checked = false; }); };
    pop.querySelector(".gx-ok").onclick = function () {
      var v = []; list.querySelectorAll("input").forEach(function (x) { if (x.checked) v.push(x.value); });
      var arr = getF().filter(function (x) { return x.col !== col; });
      if (v.length) arr.push({ col: col, op: "in", value: v });
      closePop(); setF(arr);
    };
    var r = sel.getBoundingClientRect();
    pop.style.left = Math.max(4, Math.min(r.left + window.scrollX, window.scrollX + document.documentElement.clientWidth - 270)) + "px";
    pop.style.top = (r.bottom + window.scrollY + 2) + "px";
    document.body.appendChild(pop);
    q.focus();
  }
  document.addEventListener("mousedown", function (ev) {
    if (!onPage()) return;
    var sel = ev.target && ev.target.closest && ev.target.closest("#sg-sl select[data-col]");   // gx13: not the Views list
    if (sel) { ev.preventDefault(); ev.stopPropagation(); if (pop && pop.getAttribute("data-col") === sel.getAttribute("data-col")) { closePop(); return; } openPop(sel); if (pop) pop.setAttribute("data-col", sel.getAttribute("data-col")); return; }
    if (pop && !pop.contains(ev.target)) closePop();
  }, true);
  document.addEventListener("keydown", function (ev) {
    if (!onPage()) return;
    if (ev.key === "Escape") closePop();
    if (ev.target && ev.target.matches && ev.target.matches("#sg-sl select[data-col]") && (ev.key === "Enter" || ev.key === " " || ev.key === "ArrowDown")) { ev.preventDefault(); openPop(ev.target); if (pop) pop.setAttribute("data-col", ev.target.getAttribute("data-col")); }
  }, true);

  /* ---------- 2. selected-months columns ---------- */
  var GRP = [
    ["Q", "12 MTH AVG STK_Q", 1000, [["SALE_Q_K", "BGT"], ["DISP_Q_K", "DISP"], ["STK_Q_K", "STK"]], "_Q"],
    ["V", "12 MTH AVG STK_V", 1, [["SALE_V", "BGT"], ["DISP_V", "DISP"], ["STK_V", "STK"]], "_V"]
  ];
  var dataCache = {}, busy = {};
  function lab(th) { return (th.textContent || "").replace(/​/g, "").trim(); }
  function fmt(n) { return n == null || !isFinite(n) ? "—" : n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function clearCols(t) { t.querySelectorAll(".gx-sm").forEach(function (x) { x.remove(); }); t.removeAttribute("data-gx"); }
  function fetchAll(filters, cb) {
    var out = [], n = 0;
    (function next(cursor) {
      var u = "/api/v1/masters/" + CODE + "/rows?size=500&filters=" + encodeURIComponent(JSON.stringify(filters)) + (cursor ? "&cursor=" + encodeURIComponent(cursor) : "");
      fetch(u, { credentials: "include", headers: { Accept: "application/json" } }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
        if (!j) { cb(null); return; }
        out = out.concat(j.data || []); n++;
        if (j.next_cursor && n < 20) next(j.next_cursor); else cb(out);
      }).catch(function () { cb(null); });
    })(null);
  }
  function selMonths(t) {
    var f = getF(), mf = f.filter(function (x) { return x.col === "MONTH" && x.op === "in" && Array.isArray(x.value) && x.value.length; })[0];
    if (!mf || !t.tHead || !t.tBodies.length) { if (t.getAttribute("data-gx")) clearCols(t); return; }
    var hr = t.tHead.rows[0], hs = [].filter.call(hr.cells, function (x) { return !x.classList.contains("gx-sm"); }), names = hs.map(lab);
    var KC = ["ST_CD", "STATE", "RDC", "DIV", "SUB_DIV", "MAJ_CAT"], ki = KC.map(function (k) { return names.indexOf(k); });   // gx5: rows matched on the whole hierarchy (GROUP BY levels leave some blank)
    var iSt = ki[0], iMj = ki[5];
    if (ki.some(function (x) { return x < 0; })) { if (t.getAttribute("data-gx")) clearCols(t); return; }   // a hierarchy column removed in Columns: rows cannot be matched
    var cv = function (cs, i) { var v = (cs[i].textContent || "").trim(); return v === "—" || v === "-" ? "" : v; };
    var rk = function (cs) { return ki.map(function (i) { return cv(cs, i); }).join("|"); };
    var rows = [].slice.call(t.tBodies[0].rows), keys = {}, sts = {}, mjs = {};
    rows.forEach(function (r) {
      var cs = [].filter.call(r.cells, function (x) { return !x.classList.contains("gx-sm"); });
      if (cs.length !== hs.length) return;
      var st = cv(cs, iSt), mj = cv(cs, iMj);
      keys[rk(cs)] = 1; if (st) sts[st] = 1; if (mj) mjs[mj] = 1;
    });
    var stl = Object.keys(sts), mjl = Object.keys(mjs);
    if (!Object.keys(keys).length) { if (t.getAttribute("data-gx")) clearCols(t); return; }
    var base = f.filter(function (x) { return x.col !== "ST_CD" && x.col !== "MAJ_CAT"; });
    if (stl.length) base.push({ col: "ST_CD", op: "in", value: stl });
    if (mjl.length) base.push({ col: "MAJ_CAT", op: "in", value: mjl });
    var dk = JSON.stringify(base);
    var sig = dk + "#" + names.join(",") + "#" + rows.length + "#" + Object.keys(keys).join(",");
    if (t.getAttribute("data-gx") === sig && t.querySelector(".gx-sm")) return;
    var agg = dataCache[dk];
    if (agg === undefined) {
      if (!busy[dk]) {
        busy[dk] = 1;
        var ck = function (l) { if (!l.length) return [null]; var o = []; for (var i = 0; i < l.length; i += 50) o.push(l.slice(i, i + 50)); return o; };   // gx3: server takes at most 50 values per filter
        var head = f.filter(function (x) { return x.col !== "ST_CD" && x.col !== "MAJ_CAT"; }), sets = [];
        ck(stl).forEach(function (a1) { ck(mjl).forEach(function (b1) { var q1 = head.slice(); if (a1) q1.push({ col: "ST_CD", op: "in", value: a1 }); if (b1) q1.push({ col: "MAJ_CAT", op: "in", value: b1 }); sets.push(q1); }); });
        var all = [], bad = false;
        (function step(i) {
          if (i >= sets.length) { done(bad ? null : all); return; }
          fetchAll(sets[i], function (d) { if (!d) bad = true; else all = all.concat(d); step(i + 1); });
        })(0);
        function done(data) {
          delete busy[dk];
          var a = {};
          (data || []).forEach(function (d) {
            var k = KC.map(function (c) { return d[c] == null ? "" : String(d[c]).trim(); }).join("|"), x = a[k] || (a[k] = {});
            GRP.forEach(function (g) { g[3].forEach(function (m) {
              var v = Number(d[m[0]]); if (!isFinite(v) || v <= 0) return;
              x[m[0]] = (x[m[0]] || 0) + v; x[m[0] + "#n"] = (x[m[0] + "#n"] || 0) + 1;
            }); });
          });
          dataCache[dk] = data ? a : null; sched();
        }
      }
      if (t.querySelector(".gx-sm")) clearCols(t);   // gx6: old figures off while the new level / months load
      return;
    }
    clearCols(t);
    if (!agg) return;
    t.setAttribute("data-gx", sig);
    var monTxt = mf.value.map(function (v) { return String(v).replace(/^([A-Z]{3})-\d{2}(\d{2})$/, "$1-$2"); }).join(", ");
    GRP.slice().reverse().forEach(function (g) {
      var at = names.indexOf(g[1]); if (at < 0) return;
      var cols = [];
      // gx4: SEL MONTHS column removed (user 05-Dec: not needed)
      g[3].forEach(function (m) { cols.push([m[0], "SEL MTH " + m[1] + g[4], 0], [m[0], "SEL MTH AVG " + m[1] + g[4], 1]); });
      var ref = hs[at];
      cols.slice().reverse().forEach(function (cc) {
        var th = document.createElement("th"); th.className = "gx-sm"; th.textContent = cc[1];
        th.title = (cc[2] === 2 ? "Months picked in MONTH" : cc[2] ? "Average" : "Total") + " of the selected months (" + (getF().filter(function (x) { return x.col === "MONTH"; })[0].value.join(", ")) + "), months above 0";
        ref.insertAdjacentElement("afterend", th);
      });
      for (var h = 1; h < t.tHead.rows.length; h++) {
        var hc = [].filter.call(t.tHead.rows[h].cells, function (x) { return !x.classList.contains("gx-sm"); });
        if (hc.length === hs.length) for (var z = 0; z < cols.length; z++) { var e = document.createElement("th"); e.className = "gx-sm"; hc[at].insertAdjacentElement("afterend", e); }
      }
      rows.forEach(function (r) {
        var cs = [].filter.call(r.cells, function (x) { return !x.classList.contains("gx-sm"); });
        if (cs.length !== hs.length) return;
        var x = agg[rk(cs)] || {};
        cols.slice().reverse().forEach(function (cc) {
          var s = x[cc[0]], n = x[cc[0] + "#n"], td = document.createElement("td"); td.className = "gx-sm";
          if (cc[2] === 2) { td.textContent = monTxt; td.style.textAlign = "left"; td.style.whiteSpace = "normal"; cs[at].insertAdjacentElement("afterend", td); return; }
          td.textContent = s == null ? "—" : fmt(cc[2] ? s / n : s);
          cs[at].insertAdjacentElement("afterend", td);
        });
      });
    });
  }

  // gx5: GROUP BY level -> hide the columns BELOW it (user 05-Dec: MAJ CAT = ground level shows all; SUB DIV hides MAJ_CAT ...)
  var PROD = { "MAJ CAT": [], "SUB DIV": ["MAJ_CAT"], "DIV": ["SUB_DIV", "MAJ_CAT"], "TOTAL": ["DIV", "SUB_DIV", "MAJ_CAT"] };
  function hideSet(g) {
    var m = /^(STATE|RDC)(?: x (.+))?$/.exec(g), h = [];
    if (m) { h = ["ST_CD", "ST_NM", m[1] === "STATE" ? "RDC" : "STATE"]; return h.concat(PROD[m[2] || "TOTAL"] || []); }
    return PROD[g] || [];
  }
  function hideLevel(t) {   // gx8: one <style> with nth-child rules - new rows drawn by V2Pulse are hidden too
    var gf = getF().filter(function (x) { return x.col === "GRP_LEVEL" && x.op === "in" && Array.isArray(x.value); })[0];
    var hs = gf && gf.value.length === 1 ? hideSet(String(gf.value[0])) : [];
    var css = "";
    if (hs.length && t.tHead) [].forEach.call(t.tHead.rows[0].cells, function (c, i) {
      var l = lab(c); if (hs.indexOf(l) >= 0 || hs.indexOf(l.replace(/ /g, "_")) >= 0) css += "main#main table.data tr>:nth-child(" + (i + 1) + "){display:none !important}";
    });
    var st = document.getElementById("gx-hide-css");
    if (!st) { st = document.createElement("style"); st.id = "gx-hide-css"; document.head.appendChild(st); }
    if (st.textContent !== css) st.textContent = css;
  }
  // gx8: GRAND TOTAL row (user 05-Dec) - totals of ALL rows under the page filters (not only this page of rows). Read from the
  //   coarsest GROUP BY level that still holds every filtered column (e.g. no store / MAJ-CAT filter -> STATE rows), so it
  //   stays fast. Qty / value / gap columns are summed, AUTO/BGT % and ACT/AUTO % are worked out from the sums; averages,
  //   VS AVG %, ratios and (with more than one month) 12 MTH / SSN totals are left blank - a sum of them means nothing.
  var defCache = {}, totCache = {}, totBusy = {};
  function pageCode() { var m = /\/masters\/view\/([^\/?#]+)/.exec(location.pathname); return m ? decodeURIComponent(m[1]) : ""; }
  var SUMC = /^(SALE_Q_K|DISP_Q_K|STK_Q_K|SALE_V|DISP_V|STK_V|AUTO_SALE_Q_K|AUTO_SALE_V|ACT_SALE_Q_K|ACT_SALE_V|AUTO_TD_Q_K|AUTO_TD_V|AUTO_VS_BGT_SALE_Q_GAP_K|AUTO_VS_BGT_SALE_V_GAP|ACT_AUTO_GAP_Q_K|ACT_AUTO_GAP_V)$/;
  var MSUM = /^(TOT12_|CAL_SSN_TOT_)/;
  var PCT = { AUTO_VS_BGT_SALE_Q_PCT: ["AUTO_SALE_Q_K", "SALE_Q_K"], AUTO_VS_BGT_SALE_V_PCT: ["AUTO_SALE_V", "SALE_V"], ACT_AUTO_PCT_Q: ["ACT_SALE_Q_K", "AUTO_TD_Q_K"], ACT_AUTO_PCT_V: ["ACT_SALE_V", "AUTO_TD_V"] };
  function coarse(f) {
    var lv = f.filter(function (x) { return x.col === "LEVEL"; })[0], has = function (c) { return f.some(function (x) { return x.col === c; }); };
    var ok = ["LEVEL", "GRP_LEVEL", "MONTH", "CAL_SSN", "ST_CD", "ST_NM", "STATE", "RDC", "ZONE", "REG", "DIV", "SUB_DIV", "MAJ_CAT"];
    if (!lv || lv.value.length !== 1 || f.some(function (x) { return ok.indexOf(x.col) < 0; })) return null;   // other column filters: exact rows only
    var pr = has("MAJ_CAT") ? "MAJ CAT" : has("SUB_DIV") ? "SUB DIV" : has("DIV") ? "DIV" : "";
    if (String(lv.value[0]) === "MRDC") return pr || "TOTAL";
    var store = has("ST_CD") || has("ST_NM") || has("ZONE") || has("REG") || (has("STATE") && has("RDC"));
    if (store) return pr || "TOTAL";
    var loc = has("RDC") ? "RDC" : "STATE";
    return pr ? loc + " x " + pr : loc;
  }
  function grandTotal(t) {
    var code = pageCode(), def = defCache[code];
    if (def === undefined) {
      defCache[code] = null;
      fetch("/api/v1/masters/" + encodeURIComponent(code), { credentials: "include", headers: { Accept: "application/json" } }).then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) { var m = d && (d.data || d), map = {}; ((m && m.columns) || []).forEach(function (c) { map[c.label] = c.name; }); defCache[code] = map; sched(); });
      return;
    }
    if (!def || !t.tHead) return;
    var f = getF(), cg = coarse(f), q = f.slice();
    if (cg) q = f.filter(function (x) { return x.col !== "GRP_LEVEL"; }).concat([{ col: "GRP_LEVEL", op: "in", value: [cg] }]);   // every filtered column exists at cg
    var key = code + "#" + JSON.stringify(q), tot = totCache[key];
    if (tot === undefined && !totBusy[key]) {
      totBusy[key] = 1;
      var acc = {}, n = 0;
      (function next(cursor, pg) {
        var u = "/api/v1/masters/" + encodeURIComponent(code) + "/rows?size=500&filters=" + encodeURIComponent(JSON.stringify(q)) + (cursor ? "&cursor=" + encodeURIComponent(cursor) : "");
        fetch(u, { credentials: "include", headers: { Accept: "application/json" } }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
          if (!j) { totCache[key] = null; delete totBusy[key]; sched(); return; }
          (j.data || []).forEach(function (d) { n++; acc.__m = acc.__m || {}; acc.__m[d.MONTH_DT || d.MONTH] = 1; for (var k in d) { var v = Number(d[k]); if (d[k] !== null && d[k] !== "" && isFinite(v) && (SUMC.test(k) || MSUM.test(k))) acc[k] = (acc[k] || 0) + v; } });
          if (j.next_cursor && pg < 40) next(j.next_cursor, pg + 1); else { acc.__n = n; acc.__more = !!j.next_cursor; totCache[key] = acc; delete totBusy[key]; sched(); }
        }).catch(function () { totCache[key] = null; delete totBusy[key]; sched(); });
      })(null, 1);
    }
    var ft = t.tFoot || t.createTFoot(), row = ft.querySelector("tr.gx-tot");   // gx10: grand total at the bottom
    var hc = t.tHead.rows[0].cells, sig = key + "#" + hc.length + "#" + (tot ? tot.__n : tot === null ? "x" : "-");
    if (row && row.getAttribute("data-sig") === sig) return;
    if (row) row.remove();
    row = document.createElement("tr"); row.className = "gx-tot"; row.setAttribute("data-sig", sig);
    var oneM = tot && tot.__m && Object.keys(tot.__m).length === 1;
    for (var i = 0; i < hc.length; i++) {
      var td = document.createElement("th"), l = lab(hc[i]), nm = def[l] || "";
      if (i === 0) td.textContent = tot === undefined ? "GRAND TOTAL …" : tot === null || tot.__more ? "GRAND TOTAL (n/a)" : "GRAND TOTAL";
      else if (tot && !tot.__more) {
        var v = null;
        if (SUMC.test(nm)) v = tot[nm];
        else if (MSUM.test(nm) && oneM) v = tot[nm];
        else if (PCT[nm] && tot[PCT[nm][1]]) v = Math.round((tot[PCT[nm][0]] / tot[PCT[nm][1]] - 1) * 100);
        if (v != null && isFinite(v)) td.textContent = PCT[nm] ? String(v) : fmt(v);
      }
      td.style.textAlign = i === 0 ? "left" : "right";
      row.appendChild(td);
    }
    ft.appendChild(row);
  }
  var timer = null, obs = null;
  function run() {
    timer = null;
    if (!onPage()) { closePop(); return; }
    if (!document.getElementById("gx-css")) { var s = document.createElement("style"); s.id = "gx-css"; s.textContent = CSS; document.head.appendChild(s); }
    var f0 = getF();
    if (!f0.some(function (x) { return x.col === "GRP_LEVEL"; })) {   // gx5: always one GROUP BY level (default MAJ CAT = store x MAJ-CAT rows); levels must never mix
      f0.push({ col: "GRP_LEVEL", op: "in", value: ["MAJ CAT"] });
      var u0 = new URL(location.href); u0.searchParams.set("f", JSON.stringify(f0)); u0.searchParams.delete("page");
      history.replaceState(history.state, "", u0.toString());
      try { window.dispatchEvent(new PopStateEvent("popstate", { state: history.state })); } catch (e) { /* ignore */ }
      return;
    }
    var t = document.querySelector("main#main table.data"); if (!t) return;
    if (obs) obs.disconnect();
    try { if (isMain()) selMonths(t); hideLevel(t); } /* gx12: grand total removed from both pages (user 05-Dec); grandTotal() kept unused */ finally { if (obs) obs.observe(document.body, { childList: true, subtree: true, characterData: true }); }
  }
  function sched() { if (!timer) timer = setTimeout(run, 250); }
  obs = new MutationObserver(sched);
  obs.observe(document.body, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", sched);
  sched();
})();
