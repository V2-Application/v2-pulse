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

  function table(d, v, res) {
    var lab = {}; (d.columns || []).forEach(function (x) { lab[x.name] = x.label || x.name; });
    var nums = (res.meta && res.meta.numbers) || [], rows = res.data || [];
    var heads = v.by.map(function (k) { return { k: k, l: lab[k] || k, t: 1 }; }).concat([{ k: "__ROWS", l: "STORES" }],
      nums.map(function (k) { return { k: k, l: lab[k] || k }; }));
    var tot = {}; heads.forEach(function (h) { if (!h.t) tot[h.k] = rows.reduce(function (s, r) { return s + (Number(r[h.k]) || 0); }, 0); });
    tot[v.by[0]] = "TOTAL";
    var wrap = mk("div", "overflow:auto;max-height:calc(100vh - 260px);border:1px solid #e2e8f0;border-radius:8px;background:#fff");
    var t = mk("table", "border-collapse:separate;border-spacing:0;font-size:12px;white-space:nowrap;min-width:100%");
    var th = t.createTHead().insertRow();
    heads.forEach(function (h, i) {
      var c = mk("th", "position:sticky;top:0;z-index:" + (i < v.by.length ? 3 : 2) + ";background:#e8eef8;color:#1e293b;padding:6px 10px;border-bottom:1px solid #cbd5e1;border-right:1px solid #e2e8f0;text-align:" + (h.t ? "left" : "right") + (i === 0 ? ";left:0" : ""), h.l);
      th.appendChild(c);
    });
    var tb = t.createTBody();
    [tot].concat(rows).forEach(function (r, ri) {
      var tr = tb.insertRow(); if (ri === 0) tr.style.cssText = "font-weight:700;background:#fef3c7";
      heads.forEach(function (h, i) {
        var val = r[h.k], n = Number(val), c = tr.insertCell();
        c.style.cssText = "padding:4px 10px;border-bottom:1px solid #eef2f7;border-right:1px solid #f1f5f9;text-align:" + (h.t ? "left" : "right") +
          (i === 0 ? ";position:sticky;left:0;background:" + (ri === 0 ? "#fef3c7" : "#fff") + ";z-index:1" : "") +
          (!h.t && isFinite(n) && n < 0 ? ";color:#dc2626" : "");
        c.textContent = h.t ? (val == null || val === "" ? "-" : String(val)) : fmt(val);
      });
    });
    wrap.appendChild(t);
    return { el: wrap, heads: heads, rows: [tot].concat(rows) };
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
        var tb = table(d, v, res), head = mk("div", "display:flex;align-items:center;gap:10px;margin:0 0 6px;font-size:12px;color:#475569");
        var lr = lastRows(c), filt = (lr.q || (lr.f && lr.f !== "[]")) ? " · follows the page's search / filters" : " · whole data";
        head.appendChild(mk("span", "", v.t + " SUMMARY - " + (res.data || []).length + " " + (res.data && res.data.length === 1 ? v.one : v.many) + filt));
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
