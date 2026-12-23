// VENDOR GRT DASHBOARD (22-Dec-2026, Pinku: "create dashboard, summary report, detailed report inside vender grt under po comt")
// - PO COMT > VENDOR GRT. The Kolkata DC and Shed-C DC vendor GRT registers (CLA team Excel; filter DC) at a glance: KPI cards (total / dispatch pending /
// dispatch done / pending value / vendors pending), status by DIV, pending ageing, dispatch TAT, 12-month handover vs dispatch,
// GRT reason groups, pending value by city, top vendors pending. Filters DC / DIV / CITY / REASON GROUP; a click on a DIV or reason
// filters the page, a card opens its tab of the detailed report. Server pulse/modules/mis_vgrt_dashboard.py
// (GET /api/v1/mis/vgrt-dashboard). Shown inside its report page (?embed=1). Same look as ppt-dashboard.js (own class prefix vgd-).
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/vgrt-dashboard";
  var C = { P: "#F59E0B", D: "#059669", V: "#DC2626", T: "#1F3864", B: "#0EA5E9" };
  var NAME = { P: "Dispatch pending", D: "Dispatch done" };
  var FL = [["dc", "DC"], ["div", "DIV"], ["city", "CITY"], ["reason", "REASON GROUP"]];
  var RPT = "/reports/view/vgrt-detailed-report", RPT_S = "/reports/view/grt-detailed-report", DCNOW = "";   // Kolkata / Shed-C

  function css() {
    if (document.getElementById("vgd-css")) return;
    var s = document.createElement("style"); s.id = "vgd-css";
    s.textContent = [
      ".vgd{display:flex;flex-direction:column;gap:12px;font-family:Calibri,'Segoe UI',sans-serif}",
      ".vgd-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--surface,#fff);border:1px solid var(--border,#dde3ea);border-radius:10px;padding:8px 10px}",
      ".vgd-bar label{display:flex;gap:6px;align-items:center;font-size:12px;font-weight:700;color:#1F3864}",
      ".vgd-bar select{min-width:110px;padding:4px 6px;border:1px solid #9aa4b2;border-radius:4px;background:#fff;font:inherit;font-weight:400}",
      ".vgd-bar .sp{flex:1}.vgd-bar .asof{font-size:12px;color:var(--text-2,#5c6778)}",
      ".vgd-kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}",
      ".vgd-kpi{background:#fff;border:1px solid #dde3ea;border-left:6px solid var(--c);border-radius:10px;padding:10px 12px;display:flex;flex-direction:column;gap:2px;min-width:0}",
      ".vgd-kpi.click{cursor:pointer}.vgd-kpi.click:hover{background:#f7f9fc}",
      ".vgd-kpi .k{font-size:12px;font-weight:700;letter-spacing:.04em;color:#1F3864;text-transform:uppercase}",
      ".vgd-kpi .v{font-size:28px;font-weight:700;line-height:1.15;color:var(--c);font-variant-numeric:tabular-nums}",
      ".vgd-kpi .s{font-size:12px;color:#5c6778;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}",
      ".vgd-kpi .s b{color:#111}.vgd-kpi .s .bad{color:#DC2626;font-weight:700}",
      ".vgd-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}",
      ".vgd-card{background:#fff;border:1px solid #dde3ea;border-radius:10px;padding:10px 12px;min-width:0}",
      ".vgd-card h3{margin:0 0 8px;font-size:13px;font-weight:700;color:#000;background:#DDEBF7;border:1px solid #000;padding:4px 8px;text-transform:uppercase;letter-spacing:.03em}",
      ".vgd-leg{display:flex;flex-wrap:wrap;gap:12px;font-size:12px;margin:0 0 6px}.vgd-leg i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px;vertical-align:-1px}",
      ".vgd-rows{display:flex;flex-direction:column;gap:5px}",
      ".vgd-row{display:grid;grid-template-columns:170px minmax(0,1fr) 84px;gap:8px;align-items:center;font-size:12px;border-radius:4px;padding:1px 2px}",
      ".vgd-row.click{cursor:pointer}.vgd-row.click:hover{background:#f1f4f8}.vgd-row.on{background:#FFF2CC}",
      ".vgd-row .l{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:600}",
      ".vgd-row .t{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}",
      ".vgd-stk{display:flex;height:16px;background:#f1f4f8;border-radius:3px;overflow:hidden}.vgd-stk span{display:block;height:100%}",
      ".vgd-hint{margin-top:8px;font-size:11px;color:#5b6472}",
      ".vgd-tbl{width:100%;border-collapse:collapse;font-size:12px}",
      ".vgd-tbl th{background:#DDEBF7;border:1px solid #000;padding:3px 6px;text-align:center}",
      ".vgd-tbl td{border:1px solid #000;padding:3px 6px;font-variant-numeric:tabular-nums}",
      ".vgd-tbl td.n{text-align:right}.vgd-tbl td.bad{color:#DC2626;font-weight:700}.vgd-tbl tbody tr:hover td{background:#f1f4f8}",
      ".vgd-note{font-size:12px;color:#5c6778}",
      "@media (max-width:1200px){.vgd-kpis{grid-template-columns:repeat(3,minmax(0,1fr))}.vgd-grid{grid-template-columns:minmax(0,1fr)}}",
      "@media (max-width:640px){.vgd-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}"
    ].join("");
    document.head.appendChild(s);
    if (/[?&]embed=1(&|$)/.test(location.search)) {   // inside the V2Pulse report page: no MIS menu
      document.documentElement.classList.add("mis-embed");
      var e = document.createElement("style");
      e.textContent = "html.mis-embed .side,html.mis-embed .mast-top,html.mis-embed #pa-root{display:none!important}" +
        "html.mis-embed .app{grid-template-columns:minmax(0,1fr)!important}html.mis-embed .content{padding:8px 10px 16px!important}";
      document.head.appendChild(e);
    }
  }
  function n(v) { return Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 }); }
  function d1(v) { return v === null || v === undefined ? "–" : Number(v).toLocaleString("en-IN", { maximumFractionDigits: 1 }); }
  // rupees: lakh above 1 lakh (₹ 17.2 L), else whole rupees
  function rs(v) { v = Number(v || 0); return v >= 100000 ? "₹ " + (v / 100000).toLocaleString("en-IN", { maximumFractionDigits: 1 }) + " L" : "₹ " + n(v); }
  function openTab(code) {
    var s = DCNOW === "SHED-C";
    (window.top || window).location.href = (s ? RPT_S : RPT) + "?rpt=" + (s ? code.replace(/^vgrt-/, "grt-") : code);
  }

  M.page("vgrt-dashboard", {
    render: function (ctx) {
      css();
      var f = {}, data = null;
      FL.forEach(function (x) { var v = M.qs && M.qs(x[0]); if (v) f[x[0]] = v; });
      M.setHeader({ title: "VENDOR GRT DASHBOARD", sub: "Kolkata DC and Shed-C DC vendor GRT registers at a glance - dispatch pending and dispatch done GRT, ageing, dispatch TAT, reasons and vendors. Click a DIV or reason to filter, a card to open its tab.",
        actions: [], tiles: [], crumbs: [{ label: "PO COMT › VENDOR GRT", href: "/" }, { label: "VENDOR GRT DASHBOARD", href: "/mis/vgrt-dashboard" }] });
      var sel = {}, bar = el("div", { "class": "vgd-bar" });
      FL.forEach(function (x) {
        var s = el("select", { "aria-label": x[1] }); sel[x[0]] = s;
        s.addEventListener("change", function () { if (s.value) f[x[0]] = s.value; else delete f[x[0]]; load(); });
        bar.appendChild(el("label", {}, [x[1], s]));
      });
      var reset = el("button", { type: "button", "class": "btn sm", text: "✕ Reset filters" });
      var refresh = el("button", { type: "button", "class": "btn sm", text: "↻ Refresh" });
      var sum = el("button", { type: "button", "class": "btn sm", text: "▤ Summary report" });
      var open = el("button", { type: "button", "class": "btn sm primary", text: "▦ Open detailed report" });
      var asof = el("span", { "class": "asof" });
      reset.addEventListener("click", function () { f = {}; load(); });
      refresh.addEventListener("click", function () { load(true); });
      sum.addEventListener("click", function () { (window.top || window).location.href = "/reports/view/vgrt-summary-report"; });
      open.addEventListener("click", function () { (window.top || window).location.href = DCNOW === "SHED-C" ? RPT_S : RPT; });
      [el("span", { "class": "sp" }), asof, reset, refresh, sum, open].forEach(function (x) { bar.appendChild(x); });
      var kpis = el("div", { "class": "vgd-kpis" }), grid = el("div", { "class": "vgd-grid" }), note = el("div", { "class": "vgd-note" });
      ctx.main.appendChild(el("div", { "class": "vgd" }, [bar, kpis, grid, note]));

      function toggle(k, v) { if (f[k] === v) delete f[k]; else f[k] = v; load(); }
      function card(title, kids) { return el("div", { "class": "vgd-card" }, [el("h3", { text: title })].concat(kids)); }
      function legend(keys, names) { return el("div", { "class": "vgd-leg" }, keys.map(function (k) { var i = el("i"); i.style.background = C[k]; return el("span", {}, [i, (names || NAME)[k]]); })); }
      function kpi(color, k, v, s, code) {
        var c = el("div", { "class": "vgd-kpi" + (code ? " click" : ""), title: code ? "Open this tab of the detailed report" : "" },
          [el("div", { "class": "k", text: k }), el("div", { "class": "v", text: v }), el("div", { "class": "s", html: s })]);
        c.style.setProperty("--c", color);
        if (code) c.addEventListener("click", function () { openTab(code); });
        return c;
      }
      function stacked(rows, keys, fkey, extra) {
        var max = Math.max.apply(null, rows.map(function (r) { return keys.reduce(function (a, k) { return a + (r[k] || 0); }, 0); }).concat([1]));
        return el("div", { "class": "vgd-rows" }, rows.map(function (r) {
          var tot = keys.reduce(function (a, k) { return a + (r[k] || 0); }, 0), stk = el("div", { "class": "vgd-stk" });
          keys.forEach(function (k) { if (!r[k]) return; var s = el("span", { title: NAME[k] + ": " + n(r[k]) }); s.style.width = (100 * r[k] / max) + "%"; s.style.background = C[k]; stk.appendChild(s); });
          var row = el("div", { "class": "vgd-row click" + (f[fkey] === r.k ? " on" : ""), title: r.k + " - " + keys.map(function (k) { return NAME[k] + " " + n(r[k]); }).join(" · ") + (extra ? extra(r) : "") },
            [el("span", { "class": "l", text: r.k }), stk, el("span", { "class": "t", text: n(tot) })]);
          row.addEventListener("click", function () { toggle(fkey, r.k); });
          return row;
        }));
      }
      function single(rows, color, valueName, fmt, onClick) {
        var max = Math.max.apply(null, rows.map(function (r) { return r.n; }).concat([1]));
        return el("div", { "class": "vgd-rows" }, rows.map(function (r) {
          var stk = el("div", { "class": "vgd-stk" }), s = el("span", { title: valueName + ": " + (fmt || n)(r.n) });
          s.style.width = (100 * r.n / max) + "%"; s.style.background = r.c || color; stk.appendChild(s);
          var row = el("div", { "class": "vgd-row" + (onClick && r.n ? " click" : ""), title: r.k + (r.c2 ? " - " + r.c2 : "") },
            [el("span", { "class": "l", text: r.k }), stk, el("span", { "class": "t", text: (fmt || n)(r.n) })]);
          if (onClick && r.n) row.addEventListener("click", function () { onClick(r); });
          return row;
        }));
      }
      function empty(t) { return el("div", { "class": "vgd-note", text: t }); }

      function draw() {
        var d = data, K = d.kpi;
        FL.forEach(function (x) {
          var s = sel[x[0]]; M.clear(s); s.appendChild(el("option", { value: "", text: "All" }));
          (d.options[x[0]] || []).forEach(function (o) { s.appendChild(el("option", { value: o, text: o })); }); s.value = f[x[0]] || "";
        });
        asof.textContent = "File saved " + (d.saved || "-") + " IST · copied " + (d.loaded || "-") + " IST";
        M.clear(kpis);
        kpis.appendChild(kpi(C.T, "Total GRT lines", n(K.total.n), "qty <b>" + n(K.total.qty) + "</b> · value <b>" + rs(K.total.val) + "</b> · <b>" + n(K.total.vendors) + "</b> vendors"));
        kpis.appendChild(kpi(C.P, "Dispatch pending", n(K.pending.n), "qty <b>" + n(K.pending.qty) + "</b> · avg <b>" + d1(K.pending.avg) + "</b> d · <span class=\"bad\">" + n(K.pending.gt15) + " over 15 days</span>", "vgrt-pending"));
        kpis.appendChild(kpi(C.D, "Dispatch done", n(K.done.n), "<b>" + n(K.done.mtd) + "</b> this month · TAT <b>" + d1(K.done.tat) + "</b> d", "vgrt-done"));
        kpis.appendChild(kpi(C.V, "Pending GRT value", rs(K.pending.val), "<b>" + n(K.pending.box) + "</b> boxes · oldest <b>" + d1(K.pending.max) + "</b> days", "vgrt-pending"));
        kpis.appendChild(kpi(C.B, "Vendors pending", n(K.vendors.n), "across <b>" + n(K.vendors.cities) + "</b> cities"));
        M.clear(grid);
        grid.appendChild(card("GRT lines by DIV - pending / done", [legend(["P", "D"]),
          d.by_div.length ? stacked(d.by_div, ["P", "D"], "div", function (r) { return " · pending value " + rs(r.pv); }) : empty("No GRT lines.")]));
        grid.appendChild(card("Dispatch pending - days since handover to CLA", [single(d.pend_age.map(function (b, i) { return { k: b.k, n: b.n, c: i > 2 ? C.V : C.P, c2: rs(b.v) }; }), C.P, "GRT lines", null, function () { openTab("vgrt-pending"); }),
          el("div", { "class": "vgd-hint", text: "Click a bar to open the dispatch pending tab." })]));
        grid.appendChild(card("Last 12 months - handed over to CLA / dispatched to vendor",
          [legend(["B", "D"], { B: "Handed over to CLA", D: "Dispatched" }),
           M.charts.lines([{ name: "Handed over to CLA", values: d.trend.handover, color: C.B }, { name: "Dispatched", values: d.trend.dispatched, color: C.D }],
             { labels: d.trend.labels, format: n, height: 230 })]));
        grid.appendChild(card("Dispatch done - TAT (handover to dispatch)", [single(d.tat.map(function (b, i) { return { k: b.k, n: b.n, c: i > 2 ? C.V : C.D }; }), C.D, "GRT lines", null, function () { openTab("vgrt-done"); })]));
        grid.appendChild(card("GRT reasons (grouped) - pending / done", [legend(["P", "D"]),
          d.reasons.length ? stacked(d.reasons, ["P", "D"], "reason", function (r) { return " · value " + rs(r.v); }) : empty("No GRT lines.")]));
        grid.appendChild(card("Dispatch pending - GRT value by city", [d.by_city.length ? single(d.by_city, C.V, "Value", rs) : empty("No pending GRT.")]));
        var vt = el("table", { "class": "vgd-tbl" });
        vt.appendChild(el("thead", {}, el("tr", {}, ["VENDOR", "CITY", "LINES", "GRT QTY", "GRT VALUE", "DAYS PENDING (MAX)"].map(function (h) { return el("th", { text: h }); }))));
        var vb = el("tbody");
        d.vendors.forEach(function (v) {
          vb.appendChild(el("tr", { title: "Vendor " + v.k }, [el("td", { text: v.name + (v.k !== v.name ? " (" + v.k + ")" : "") }), el("td", { text: v.city }),
            el("td", { "class": "n", text: n(v.n) }), el("td", { "class": "n", text: n(v.qty) }), el("td", { "class": "n", text: rs(v.val) }),
            el("td", { "class": "n" + (v.max > 15 ? " bad" : ""), text: v.max === null ? "–" : n(v.max) })]));
        });
        if (!d.vendors.length) vb.appendChild(el("tr", {}, el("td", { colspan: 6, text: "No pending GRT." })));
        vt.appendChild(vb);
        grid.appendChild(card("Top 10 vendors - dispatch pending (oldest first)", [vt]));
        var act = FL.filter(function (x) { return f[x[0]]; }).map(function (x) { return x[1] + " = " + f[x[0]]; });
        note.textContent = (act.length ? "Filtered: " + act.join(" · ") + ". " : "") + "Data: the vendor GRT registers kept by the DC CLA teams (Kolkata DC: KOLKATA DC VENDOR GRT REPORT Excel; Shed-C DC: VENDOR GRT DISP PENDING-<month> Excel), " +
          "sheets dispatch pending / dispatch done), copied to Snowflake at 10:00 and 18:30 IST (PULSE.V_DC_VENDOR_GRT). One line = one GRT line of the sheet. " +
          "Days pending = today minus HANDOVER DT; TAT = DISPATCH DATE minus HANDOVER DT. Reason groups come from the GRT REASON text.";
      }
      function load(fresh) {
        DCNOW = f.dc || "";
        var q = FL.filter(function (x) { return f[x[0]]; }).map(function (x) { return x[0] + "=" + encodeURIComponent(f[x[0]]); });
        if (fresh) q.push("refresh=1");
        return M.get(API + (q.length ? "?" + q.join("&") : "")).then(function (d) { if (!ctx.alive()) return; data = d; draw(); })
          .catch(function (e) { note.textContent = "Could not load the dashboard: " + (e && e.message || e); });
      }
      note.textContent = "Loading…";
      return load();
    }
  });
})();
