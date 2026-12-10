/* pulse-mgapsum.js - 10-Dec-2026 (user, Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > MANAGEMENT GAP REPORT: "add
   ZONE, TERRITORY and STORE - 3 buttons for 3 summary views of the whole data"). Masters page /masters/view/<code> of the
   masters in VIEWS: a button row ZONE | TERRITORY | STORE above the grid.
     STORE      the page's own grid, as before (the default)
     ZONE       one row per zone (zone, zone manager), every number column summed, + STORES (row count)
     TERRITORY  one row per territory (territory, territory head), the same
   A summary has a TOTAL row on top, follows the page's search and filters (the same as the page's last /rows request),
   and has its own Excel (CSV) download. Numbers from /api/v1/masters/<code>/summary (masters.py). No data change.
   Loaded from index.html: <script defer src="/assets/pulse-mgapsum.js?v=..."></script>. Undo: remove the tag. */
(function () {
  "use strict";
  if (window.__pulseMgapSum) return;
  window.__pulseMgapSum = true;
  var HR_GAP = [
    { k: "ZONE", t: "ZONE", one: "zone", many: "zones", by: ["ZONE", "ZM_NM"] },   // 10-Dec-2026 user: no TERRITORY column in the zone summary
    { k: "TERRITORY", t: "TERRITORY", one: "territory", many: "territories", by: ["TERRITORY", "TERRITORY_NM"] },
    { k: "STORE", t: "STORE", by: null }];
  // 10-Dec-2026: + NON MANAGEMENT GAP REPORT (user: "add same buttons in non management gap report")
  var VIEWS = { "hr-mngmt-gap-report": HR_GAP, "hr-non-mngmt-gap-report": HR_GAP };
  var BAR = "pulse-mgs-bar", PANEL = "pulse-mgs-panel";

  function code() { var m = /^\/masters\/view\/([^\/?#]+)/.exec(location.pathname); return m ? decodeURIComponent(m[1]) : null; }
  function mk(tag, css, txt) { var e = document.createElement(tag); if (css) e.style.cssText = css; if (txt != null) e.textContent = txt; return e; }

  var defs = {};
  function def(c) {
    if (!defs[c]) defs[c] = fetch("/api/v1/masters/" + encodeURIComponent(c), { credentials: "same-origin" })
      .then(function (r) { return r.json(); }).then(function (j) { return j.data || j; }).catch(function () { defs[c] = null; return null; });
    return defs[c];
  }
  function lastRows(c) {
    var es = performance.getEntriesByType("resource"), re = new RegExp("/api/v1/masters/" + c.replace(/[-]/g, "\\-") + "/rows\\?");
    for (var i = es.length - 1; i >= 0; i--) if (re.test(es[i].name)) { var u = new URL(es[i].name, location.origin); return { q: u.searchParams.get("q") || "", f: u.searchParams.get("filters") || "" }; }
    return { q: "", f: "" };
  }

  var st = { code: null, view: "STORE", key: null, data: null, busy: null, err: null };
  try { st.view = sessionStorage.getItem("pulse-mgs-view") || "STORE"; } catch (e) { /* private mode */ }

  function fmt(v) {
    if (v === null || v === undefined || v === "") return "";
    var n = Number(v); return isFinite(n) ? n.toLocaleString("en-IN", { maximumFractionDigits: 2 }) : String(v);
  }

  function setView(k) {
    st.view = k; try { sessionStorage.setItem("pulse-mgs-view", k); } catch (e) { /* ignore */ }
    paint();
  }

  function bar(c, views, anchor) {
    var b = document.getElementById(BAR);
    if (!b) {
      b = mk("div", "display:flex;gap:6px;align-items:center;margin:0 0 8px;flex-wrap:wrap"); b.id = BAR;
      anchor.parentNode.insertBefore(b, anchor);
    }
    var sig = st.view + "|" + c;
    if (b.getAttribute("data-s") === sig) return b;
    b.setAttribute("data-s", sig); b.innerHTML = "";
    b.appendChild(mk("span", "font-size:12px;font-weight:600;color:#475569;margin-right:4px", "SUMMARY VIEW:"));
    views.forEach(function (v) {
      var on = v.k === st.view, x = mk("button", "border:1px solid " + (on ? "#1d4ed8" : "#cbd5e1") + ";background:" + (on ? "#1d4ed8" : "#fff") +
        ";color:" + (on ? "#fff" : "#1e293b") + ";border-radius:6px;padding:4px 16px;font-size:13px;font-weight:600;cursor:pointer", v.t);
      x.type = "button"; x.title = v.by ? "One row per " + v.t.toLowerCase() + " - every number summed" : "Store-wise rows (the full grid)";
      x.addEventListener("click", function () { if (!on) setView(v.k); });
      b.appendChild(x);
    });
    return b;
  }

  function load(c, v, cb) {
    var lr = lastRows(c), u = new URL("/api/v1/masters/" + encodeURIComponent(c) + "/summary", location.origin);
    u.searchParams.set("by", v.by.join(",")); if (lr.q) u.searchParams.set("q", lr.q); if (lr.f) u.searchParams.set("filters", lr.f);
    var key = u.toString();
    if (st.key === key && st.data) return cb(st.data);
    if (st.busy === key) return;
    st.busy = key; st.err = null;
    fetch(key, { credentials: "same-origin" }).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (x) {
        st.busy = null;
        if (!x.ok) { st.err = (x.j && (x.j.detail || x.j.title)) || "Could not load the summary."; st.key = key; st.data = null; return paint(); }
        st.key = key; st.data = x.j; cb(x.j);
      }).catch(function () { st.busy = null; st.err = "Could not load the summary."; paint(); });
  }

  // 10-Dec-2026 (user: "give filter and sorting option in the zone and territory summary"): click a heading to sort (A-Z /
  // high first, again to reverse, a third time back to the original order); the row under the headings filters - text
  // columns "contains", number columns a value or a condition (<0, >10, >=5, <=2, =0, <>0, 5-10). TOTAL is the filtered rows'
  // total; the CSV downloads what is on screen. Kept per view (ZONE / TERRITORY) until the page is reloaded.
  var SF = {};
  function sfOf(k) { return SF[k] || (SF[k] = { sort: null, dir: 1, f: {} }); }
  function numTest(expr) {
    var e = String(expr).replace(/[,\s]/g, ""), m;
    if (!e) return null;
    if ((m = /^(-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)$/.exec(e))) { var lo = +m[1], hi = +m[2]; return function (n) { return n >= lo && n <= hi; }; }
    if ((m = /^(>=|<=|<>|!=|>|<|=)?(-?\d+(?:\.\d+)?)$/.exec(e))) {
      var x = +m[2];
      switch (m[1] || "=") {
        case ">": return function (n) { return n > x; }; case "<": return function (n) { return n < x; };
        case ">=": return function (n) { return n >= x; }; case "<=": return function (n) { return n <= x; };
        case "<>": case "!=": return function (n) { return n !== x; }; default: return function (n) { return n === x; };
      }
    }
    return false;   // not understood -> the box turns red, nothing is filtered by it
  }
  function view(heads, all, v) {
    var sf = sfOf(v.k), rows = all.slice(), bad = {};
    heads.forEach(function (h) {
      var val = sf.f[h.k]; if (val == null || String(val).trim() === "") return;
      if (h.t) { var q = String(val).trim().toLowerCase(); rows = rows.filter(function (r) { return String(r[h.k] == null ? "-" : r[h.k]).toLowerCase().indexOf(q) >= 0; }); }
      else { var fn = numTest(val); if (fn === false) { bad[h.k] = 1; return; } if (fn) rows = rows.filter(function (r) { return fn(Number(r[h.k]) || 0); }); }
    });
    if (sf.sort) {
      var hd = heads.filter(function (h) { return h.k === sf.sort; })[0];
      if (hd) rows.sort(function (a, b) {
        var x = a[hd.k], y = b[hd.k];
        if (hd.t) { x = x == null ? "" : String(x); y = y == null ? "" : String(y); return sf.dir * x.localeCompare(y, "en", { numeric: true }); }
        return sf.dir * ((Number(x) || 0) - (Number(y) || 0));
      });
    }
    var tot = {}; heads.forEach(function (h) { if (!h.t) tot[h.k] = rows.reduce(function (s, r) { return s + (Number(r[h.k]) || 0); }, 0); });
    tot[v.by[0]] = "TOTAL";
    return { rows: rows, tot: tot, bad: bad };
  }

  function table(d, v, res, onChange) {
    var lab = {}; (d.columns || []).forEach(function (x) { lab[x.name] = x.label || x.name; });
    var nums = (res.meta && res.meta.numbers) || [], all = res.data || [], sf = sfOf(v.k);
    var heads = v.by.map(function (k) { return { k: k, l: lab[k] || k, t: 1 }; }).concat([{ k: "__ROWS", l: "STORES" }],
      nums.map(function (k) { return { k: k, l: lab[k] || k }; }));
    var wrap = mk("div", "overflow:auto;max-height:calc(100vh - 260px);border:1px solid #e2e8f0;border-radius:8px;background:#fff");
    var t = mk("table", "border-collapse:separate;border-spacing:0;font-size:12px;white-space:nowrap;min-width:100%");
    var thead = t.createTHead(); thead.style.cssText = "position:sticky;top:0;z-index:3";
    var th = thead.insertRow(), fr = thead.insertRow(), inputs = {};
    var out = { el: wrap, heads: heads, rows: [] };
    function cellBg(i, bg) { return i === 0 ? ";position:sticky;left:0;z-index:2;background:" + bg : ";background:" + bg; }
    heads.forEach(function (h, i) {
      var on = sf.sort === h.k, c = mk("th", "color:#1e293b;padding:6px 10px;border-right:1px solid #e2e8f0;cursor:pointer;user-select:none;text-align:" +
        (h.t ? "left" : "right") + cellBg(i, on ? "#dbe5f6" : "#e8eef8"));
      c.textContent = h.l + (on ? (sf.dir > 0 ? " \u25B2" : " \u25BC") : "");
      c.title = "Sort by " + h.l + " (click again to reverse, a third time to clear)";
      c.addEventListener("click", function () {
        if (sf.sort !== h.k) { sf.sort = h.k; sf.dir = h.t ? 1 : -1; }
        else if (sf.dir === (h.t ? 1 : -1)) sf.dir = -sf.dir;
        else sf.sort = null;
        onChange(true);
      });
      th.appendChild(c);
      var fc = mk("th", "padding:3px 4px;border-bottom:1px solid #cbd5e1;border-right:1px solid #e2e8f0" + cellBg(i, "#f8fafc"));
      var inp = mk("input", "width:100%;min-width:" + (h.t ? "80" : "56") + "px;box-sizing:border-box;border:1px solid #cbd5e1;border-radius:4px;padding:2px 4px;font-size:11px;font-weight:400;text-align:" + (h.t ? "left" : "right"));
      inp.type = "text"; inp.placeholder = h.t ? "contains\u2026" : "e.g. <0"; inp.value = sf.f[h.k] || "";
      inp.title = h.t ? "Show rows whose " + h.l + " contains this text" : "Filter " + h.l + ": a value or <0, >10, >=5, <=2, =0, <>0, 5-10";
      inp.addEventListener("input", function () { sf.f[h.k] = inp.value; body(); onChange(false); });
      inputs[h.k] = inp; fc.appendChild(inp); fr.appendChild(fc);
    });
    var tb = t.createTBody();
    function body() {
      var vw = view(heads, all, v); tb.innerHTML = "";
      Object.keys(inputs).forEach(function (k) { inputs[k].style.borderColor = vw.bad[k] ? "#dc2626" : "#cbd5e1"; });
      [vw.tot].concat(vw.rows).forEach(function (r, ri) {
        var tr = tb.insertRow(); if (ri === 0) tr.style.cssText = "font-weight:700";
        heads.forEach(function (h, i) {
          var val = r[h.k], n = Number(val), c = tr.insertCell();
          c.style.cssText = "padding:4px 10px;border-bottom:1px solid #eef2f7;border-right:1px solid #f1f5f9;text-align:" + (h.t ? "left" : "right") +
            (ri === 0 || i === 0 ? cellBg(i, ri === 0 ? "#fef3c7" : "#fff") : "") + (!h.t && isFinite(n) && n < 0 ? ";color:#dc2626" : "");
          c.textContent = h.t ? (val == null || val === "" ? "-" : String(val)) : fmt(val);
        });
      });
      if (!vw.rows.length) { var e = tb.insertRow().insertCell(); e.colSpan = heads.length; e.style.cssText = "padding:10px;color:#64748b"; e.textContent = "No rows match the filters."; }
      out.rows = [vw.tot].concat(vw.rows); out.shown = vw.rows.length;
    }
    body();
    wrap.appendChild(t);
    return out;
  }

  function csv(name, view, heads, rows) {
    var q = function (s) { s = s == null ? "" : String(s); return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
    var lines = [heads.map(function (h) { return q(h.l); }).join(",")].concat(rows.map(function (r) {
      return heads.map(function (h) { return q(r[h.k]); }).join(",");
    }));
    var blob = new Blob(["﻿" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" }), a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = (name || "SUMMARY").replace(/[^A-Z0-9]+/gi, "_") + "_" + view + "_SUMMARY.csv";
    document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }

  function paint() {
    var c = code(), views = c && VIEWS[c], t = document.querySelector("main table.data"), card = t && t.closest(".card");
    if (!views || !card) {
      [BAR, PANEL].forEach(function (id) { var e = document.getElementById(id); if (e) e.remove(); });
      document.querySelectorAll("[data-mgs-hid]").forEach(function (e) { e.style.display = ""; e.removeAttribute("data-mgs-hid"); });
      return;
    }
    if (st.code !== c) { st.code = c; st.key = null; st.data = null; }
    var v = views.filter(function (x) { return x.k === st.view; })[0] || views[views.length - 1];
    if (v.k !== st.view) st.view = v.k;
    var b = bar(c, views, card);
    var p = document.getElementById(PANEL);
    if (!v.by) {
      if (p) p.remove();
      if (card.getAttribute("data-mgs-hid")) { card.style.display = ""; card.removeAttribute("data-mgs-hid"); }
      return;
    }
    if (!card.getAttribute("data-mgs-hid")) { card.style.display = "none"; card.setAttribute("data-mgs-hid", "1"); }
    if (!p) { p = mk("div", "margin:0 0 12px"); p.id = PANEL; b.parentNode.insertBefore(p, b.nextSibling); }
    def(c).then(function (d) {
      if (!d) return;
      load(c, v, function (res) {
        var sig = st.key + "|" + v.k;
        if (p.getAttribute("data-s") === sig) return;
        p.setAttribute("data-s", sig); p.innerHTML = "";
        var lr = lastRows(c), filt = (lr.q || (lr.f && lr.f !== "[]")) ? " · follows the page's search / filters" : " · whole data";
        var n = (res.data || []).length, head = mk("div", "display:flex;align-items:center;gap:10px;margin:0 0 6px;font-size:12px;color:#475569");
        var lbl = mk("span", ""), clr = mk("button", "border:1px solid #cbd5e1;background:#fff;border-radius:6px;padding:2px 10px;cursor:pointer;font-size:12px", "Clear filters & sort");
        clr.type = "button";
        clr.addEventListener("click", function () { SF[v.k] = null; p.removeAttribute("data-s"); paint(); });
        var tb = table(d, v, res, function (full) { if (full) { p.removeAttribute("data-s"); paint(); } else info(); });
        function info() {
          var sf = sfOf(v.k), any = sf.sort || Object.keys(sf.f).some(function (k) { return String(sf.f[k] || "").trim(); });
          lbl.textContent = v.t + " SUMMARY - " + (tb.shown === n ? "" : tb.shown + " of ") + n + " " + (n === 1 ? v.one : v.many) + filt;
          clr.style.display = any ? "" : "none";
        }
        info();
        head.appendChild(lbl); head.appendChild(clr);
        var x = mk("button", "margin-left:auto;border:1px solid #16a34a;background:#16a34a;color:#fff;border-radius:6px;padding:3px 12px;cursor:pointer;font-size:12px;font-weight:600", "Download Excel (CSV)");
        x.type = "button"; x.addEventListener("click", function () { csv(d.name, v.k, tb.heads, tb.rows); });
        head.appendChild(x);
        p.appendChild(head); p.appendChild(tb.el);
      });
    });
    if (st.err && !st.data) { p.setAttribute("data-s", "err"); p.innerHTML = ""; p.appendChild(mk("div", "color:#b91c1c;font-size:13px;padding:8px", st.err)); }
  }

  var timer = null;
  function sched() { if (timer) return; timer = setTimeout(function () { timer = null; try { paint(); } catch (e) { /* never break the page */ } }, 300); }
  new MutationObserver(function (ms) {
    for (var i = 0; i < ms.length; i++) { var n = ms[i].target; if (n && n.closest && (n.closest("#" + BAR) || n.closest("#" + PANEL))) continue; sched(); return; }
  }).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", sched);
  sched();
})();
