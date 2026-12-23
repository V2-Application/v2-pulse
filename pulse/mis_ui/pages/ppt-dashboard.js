// PRESENTATION DASHBOARD (22-Dec-2026, Pinku: "create dashboard and summary report also") - PO COMT > PRESENTATION. The buying
// portal's PPT -> PO Routing at a glance: KPI cards (total / pending / done / on hold / rejected), status by DIV, pending lot and
// process ageing, pending by routing step, 30-day received / PO created / rejected trend, PPT -> PO days by DIV, top vendors pending.
// Filters SEGMENT / DIV / PPT SOURCE / SUBMISSION TYPE; a click on a DIV filters the page. Server pulse/modules/mis_ppt_dashboard.py
// (GET /api/v1/mis/ppt-dashboard). Shown inside its report page (?embed=1). Same look as pp-dashboard.js (own class prefix ptd-).
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/ppt-dashboard";
  var C = { P: "#F59E0B", D: "#059669", H: "#0EA5E9", J: "#DC2626", T: "#1F3864" };
  var NAME = { P: "Pending", D: "Done (PO created)", H: "On hold", J: "Rejected" };
  var FL = [["seg", "SEGMENT"], ["div", "DIV"], ["source", "PPT SOURCE"], ["sub_type", "SUBMISSION TYPE"]];
  var RPT = "/reports/view/ppt-detailed-report";

  function css() {
    if (document.getElementById("ptd-css")) return;
    var s = document.createElement("style"); s.id = "ptd-css";
    s.textContent = [
      ".ptd{display:flex;flex-direction:column;gap:12px;font-family:Calibri,'Segoe UI',sans-serif}",
      ".ptd-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--surface,#fff);border:1px solid var(--border,#dde3ea);border-radius:10px;padding:8px 10px}",
      ".ptd-bar label{display:flex;gap:6px;align-items:center;font-size:12px;font-weight:700;color:#1F3864}",
      ".ptd-bar select{min-width:110px;padding:4px 6px;border:1px solid #9aa4b2;border-radius:4px;background:#fff;font:inherit;font-weight:400}",
      ".ptd-bar .sp{flex:1}.ptd-bar .asof{font-size:12px;color:var(--text-2,#5c6778)}",
      ".ptd-kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}",
      ".ptd-kpi{background:#fff;border:1px solid #dde3ea;border-left:6px solid var(--c);border-radius:10px;padding:10px 12px;display:flex;flex-direction:column;gap:2px;min-width:0}",
      ".ptd-kpi.click{cursor:pointer}.ptd-kpi.click:hover{background:#f7f9fc}",
      ".ptd-kpi .k{font-size:12px;font-weight:700;letter-spacing:.04em;color:#1F3864;text-transform:uppercase}",
      ".ptd-kpi .v{font-size:28px;font-weight:700;line-height:1.15;color:var(--c);font-variant-numeric:tabular-nums}",
      ".ptd-kpi .s{font-size:12px;color:#5c6778;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}",
      ".ptd-kpi .s b{color:#111}.ptd-kpi .s .bad{color:#DC2626;font-weight:700}",
      ".ptd-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}",
      ".ptd-card{background:#fff;border:1px solid #dde3ea;border-radius:10px;padding:10px 12px;min-width:0}",
      ".ptd-card h3{margin:0 0 8px;font-size:13px;font-weight:700;color:#000;background:#DDEBF7;border:1px solid #000;padding:4px 8px;text-transform:uppercase;letter-spacing:.03em}",
      ".ptd-leg{display:flex;flex-wrap:wrap;gap:12px;font-size:12px;margin:0 0 6px}.ptd-leg i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px;vertical-align:-1px}",
      ".ptd-rows{display:flex;flex-direction:column;gap:5px}",
      ".ptd-row{display:grid;grid-template-columns:170px minmax(0,1fr) 64px;gap:8px;align-items:center;font-size:12px;border-radius:4px;padding:1px 2px}",
      ".ptd-row.click{cursor:pointer}.ptd-row.click:hover{background:#f1f4f8}.ptd-row.on{background:#FFF2CC}",
      ".ptd-row .l{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:600}",
      ".ptd-row .t{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}",
      ".ptd-stk{display:flex;height:16px;background:#f1f4f8;border-radius:3px;overflow:hidden}.ptd-stk span{display:block;height:100%}",
      ".ptd-hint{margin-top:8px;font-size:11px;color:#5b6472}",
      ".ptd-tbl{width:100%;border-collapse:collapse;font-size:12px}",
      ".ptd-tbl th{background:#DDEBF7;border:1px solid #000;padding:3px 6px;text-align:center}",
      ".ptd-tbl td{border:1px solid #000;padding:3px 6px;font-variant-numeric:tabular-nums}",
      ".ptd-tbl td.n{text-align:right}.ptd-tbl td.bad{color:#DC2626;font-weight:700}.ptd-tbl tbody tr:hover td{background:#f1f4f8}",
      ".ptd-note{font-size:12px;color:#5c6778}",
      "@media (max-width:1200px){.ptd-kpis{grid-template-columns:repeat(3,minmax(0,1fr))}.ptd-grid{grid-template-columns:minmax(0,1fr)}}",
      "@media (max-width:640px){.ptd-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}"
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
  function openTab(code) { (window.top || window).location.href = RPT + "?rpt=" + code; }

  M.page("ppt-dashboard", {
    render: function (ctx) {
      css();
      var f = {}, data = null;
      FL.forEach(function (x) { var v = M.qs && M.qs(x[0]); if (v) f[x[0]] = v; });
      M.setHeader({ title: "PRESENTATION DASHBOARD", sub: "Buying portal PPT -> PO Routing at a glance - pending, done, on hold and rejected presentations, ageing and routing steps. Click a DIV to filter, a card to open its tab.",
        actions: [], tiles: [], crumbs: [{ label: "PO COMT › PRESENTATION", href: "/" }, { label: "PRESENTATION DASHBOARD", href: "/mis/ppt-dashboard" }] });
      var sel = {}, bar = el("div", { "class": "ptd-bar" });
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
      sum.addEventListener("click", function () { (window.top || window).location.href = "/reports/view/ppt-summary-report"; });
      open.addEventListener("click", function () { (window.top || window).location.href = RPT; });
      [el("span", { "class": "sp" }), asof, reset, refresh, sum, open].forEach(function (x) { bar.appendChild(x); });
      var kpis = el("div", { "class": "ptd-kpis" }), grid = el("div", { "class": "ptd-grid" }), note = el("div", { "class": "ptd-note" });
      ctx.main.appendChild(el("div", { "class": "ptd" }, [bar, kpis, grid, note]));

      function toggle(k, v) { if (f[k] === v) delete f[k]; else f[k] = v; load(); }
      function card(title, kids) { return el("div", { "class": "ptd-card" }, [el("h3", { text: title })].concat(kids)); }
      function legend(keys, names) { return el("div", { "class": "ptd-leg" }, keys.map(function (k) { var i = el("i"); i.style.background = C[k]; return el("span", {}, [i, (names || NAME)[k]]); })); }
      function kpi(color, k, v, s, code) {
        var c = el("div", { "class": "ptd-kpi" + (code ? " click" : ""), title: code ? "Open this tab of the detailed report" : "" },
          [el("div", { "class": "k", text: k }), el("div", { "class": "v", text: n(v) }), el("div", { "class": "s", html: s })]);
        c.style.setProperty("--c", color);
        if (code) c.addEventListener("click", function () { openTab(code); });
        return c;
      }
      function stacked(rows, keys, fkey) {
        var max = Math.max.apply(null, rows.map(function (r) { return keys.reduce(function (a, k) { return a + (r[k] || 0); }, 0); }).concat([1]));
        return el("div", { "class": "ptd-rows" }, rows.map(function (r) {
          var tot = keys.reduce(function (a, k) { return a + (r[k] || 0); }, 0), stk = el("div", { "class": "ptd-stk" });
          keys.forEach(function (k) { if (!r[k]) return; var s = el("span", { title: NAME[k] + ": " + n(r[k]) }); s.style.width = (100 * r[k] / max) + "%"; s.style.background = C[k]; stk.appendChild(s); });
          var row = el("div", { "class": "ptd-row click" + (f[fkey] === r.k ? " on" : ""), title: r.k + " - " + keys.map(function (k) { return NAME[k] + " " + n(r[k]); }).join(" · ") },
            [el("span", { "class": "l", text: r.k }), stk, el("span", { "class": "t", text: n(tot) })]);
          row.addEventListener("click", function () { toggle(fkey, r.k); });
          return row;
        }));
      }
      function single(rows, color, valueName, fmt, onClick) {
        var max = Math.max.apply(null, rows.map(function (r) { return r.n; }).concat([1]));
        return el("div", { "class": "ptd-rows" }, rows.map(function (r) {
          var stk = el("div", { "class": "ptd-stk" }), s = el("span", { title: valueName + ": " + (fmt || n)(r.n) });
          s.style.width = (100 * r.n / max) + "%"; s.style.background = r.c || color; stk.appendChild(s);
          var row = el("div", { "class": "ptd-row" + (onClick && r.n ? " click" : ""), title: r.k + (r.c2 ? " - " + r.c2 : "") },
            [el("span", { "class": "l", text: r.k }), stk, el("span", { "class": "t", text: (fmt || n)(r.n) })]);
          if (onClick && r.n) row.addEventListener("click", function () { onClick(r); });
          return row;
        }));
      }

      function draw() {
        var d = data, K = d.kpi;
        FL.forEach(function (x) {
          var s = sel[x[0]]; M.clear(s); s.appendChild(el("option", { value: "", text: "All" }));
          (d.options[x[0]] || []).forEach(function (o) { s.appendChild(el("option", { value: o, text: o })); }); s.value = f[x[0]] || "";
        });
        asof.textContent = "Data as of " + d.loaded + " IST (daily SRM snapshot)";
        M.clear(kpis);
        kpis.appendChild(kpi(C.T, "Total PPT", K.total, "vendor + app presentations"));
        kpis.appendChild(kpi(C.P, "Pending PPT", K.pending.n, "lot <b>" + d1(K.pending.lot) + "</b> d · process <b>" + d1(K.pending.proc) + "</b> d · <span class=\"bad\">" + n(K.pending.gt7) + " over 7 days</span>", "ppt-pending"));
        kpis.appendChild(kpi(C.D, "Done PPT", K.done.n, "<b>" + n(K.done.mtd) + "</b> POs this month · PPT to PO <b>" + d1(K.done.tat) + "</b> d", "ppt-done"));
        kpis.appendChild(kpi(C.H, "On hold PPT", K.hold.n, "avg <b>" + d1(K.hold.age) + "</b> days since received", "ppt-hold"));
        kpis.appendChild(kpi(C.J, "Rejected PPT", K.rejected.n, "<b>" + n(K.rejected.mtd) + "</b> this month (last update)", "ppt-rejected"));
        M.clear(grid);
        grid.appendChild(card("PPT status by DIV", [legend(["P", "D", "H", "J"]), stacked(d.by_div, ["P", "D", "H", "J"], "div")]));
        grid.appendChild(card("Pending PPT by current routing step", [d.by_step.length ? single(d.by_step, C.P, "PPTs", null, function () { openTab("ppt-pending"); })
          : el("div", { "class": "ptd-note", text: "No pending presentations." })]));
        grid.appendChild(card("Pending - lot ageing (days since received)", [single(d.lot.map(function (b, i) { return { k: b.k, n: b.n, c: i > 1 ? C.J : C.P }; }), C.P, "PPTs", null, function () { openTab("ppt-pending"); }),
          el("div", { "class": "ptd-hint", text: "Click a bar to open the pending tab." })]));
        grid.appendChild(card("Pending - process ageing (days since last step)", [single(d.proc.map(function (b, i) { return { k: b.k, n: b.n, c: i > 1 ? C.J : C.P }; }), C.P, "PPTs", null, function () { openTab("ppt-pending"); })]));
        grid.appendChild(card("Last 30 days - PPT received / PO created / rejected",
          [legend(["H", "D", "J"], { H: "Received", D: "PO created", J: "Rejected" }),
           M.charts.lines([{ name: "Received", values: d.trend.received, color: C.H }, { name: "PO created", values: d.trend.po, color: C.D },
             { name: "Rejected", values: d.trend.rejected, color: C.J }], { labels: d.trend.labels, format: n, height: 230 })]));
        grid.appendChild(card("Done - average PPT to PO days by DIV", [d.tat_div.length ? single(d.tat_div.map(function (x) { return { k: x.k, n: x.n, c2: n(x.c) + " PPTs" }; }), C.D, "Avg days", d1)
          : el("div", { "class": "ptd-note", text: "No presentations with a PO." })]));
        var vt = el("table", { "class": "ptd-tbl" });
        vt.appendChild(el("thead", {}, el("tr", {}, ["VENDOR", "PENDING", "OVER 7 DAYS", "AVG LOT AGEING", "ON HOLD"].map(function (h) { return el("th", { text: h }); }))));
        var vb = el("tbody");
        d.vendors.forEach(function (v) {
          vb.appendChild(el("tr", { title: "Vendor " + v.k }, [el("td", { text: v.name + " (" + v.k + ")" }), el("td", { "class": "n", text: n(v.P) }),
            el("td", { "class": "n bad", text: v.gt7 ? n(v.gt7) : "-" }), el("td", { "class": "n", text: d1(v.lot) }), el("td", { "class": "n", text: v.H ? n(v.H) : "-" })]));
        });
        if (!d.vendors.length) vb.appendChild(el("tr", {}, el("td", { colspan: 5, text: "No pending presentations." })));
        vt.appendChild(vb);
        grid.appendChild(card("Top 10 vendors - pending / on hold PPTs", [vt]));
        var act = FL.filter(function (x) { return f[x[0]]; }).map(function (x) { return x[1] + " = " + f[x[0]]; });
        note.textContent = (act.length ? "Filtered: " + act.join(" · ") + ". " : "") + "Data: buying portal PPT -> PO Routing (buying.v2retail.net/ppt-routing), vendor (PRES-) and app (APP-) presentations, " +
          "daily SRM snapshot at 07:00 IST (PULSE.V_MST_VENDOR_PPT) - counts can differ a little from the live portal. APPS = KIDS / LADIES / MENS, GM = the other divisions. " +
          "Rejected includes presentations closed without a PO, as the portal. Rejected per day uses the presentation's last update date.";
      }
      function load(fresh) {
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
