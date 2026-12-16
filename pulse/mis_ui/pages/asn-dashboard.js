// ASN DASHBOARD (16-Dec-2026, Pinku: "i want to a dashboard not a report") - PO COMT > ASN, One liner. The SRM buying portal's
// ASNs at a glance: KPI cards per status, status by DIV, ageing of pending / on hold, 30-day trend, top vendors, hold reasons,
// ship-to DC. Filters DIV / PO TYPE / SHIP TO DC / CITY ZONE; a click on a DIV, DC or vendor filters the whole page.
// Server pulse/modules/mis_asn_dashboard.py (GET /api/v1/mis/asn-dashboard). Shown inside its V2Pulse report page (?embed=1).
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/asn-dashboard";
  var C = { P: "#F59E0B", H: "#DC2626", R: "#7C3AED", C: "#059669" };
  var NAME = { P: "Pending approval", H: "On hold", R: "Rejected (MTD)", C: "Approved (MTD)" };
  var FL = [["div", "DIV"], ["po_type", "PO TYPE"], ["dc", "SHIP TO DC"], ["zone", "CITY ZONE"]];

  function css() {
    if (document.getElementById("asnd-css")) return;
    var s = document.createElement("style"); s.id = "asnd-css";
    s.textContent = [
      ".asnd{display:flex;flex-direction:column;gap:12px;font-family:Calibri,'Segoe UI',sans-serif}",
      ".asnd-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--surface,#fff);border:1px solid var(--border,#dde3ea);border-radius:10px;padding:8px 10px}",
      ".asnd-bar label{display:flex;gap:6px;align-items:center;font-size:12px;font-weight:700;color:#1F3864}",
      ".asnd-bar select{min-width:120px;padding:4px 6px;border:1px solid #9aa4b2;border-radius:4px;background:#fff;font:inherit;font-weight:400}",
      ".asnd-bar .sp{flex:1}.asnd-bar .asof{font-size:12px;color:var(--text-2,#5c6778)}",
      ".asnd-kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}",
      ".asnd-kpi{background:#fff;border:1px solid #dde3ea;border-left:6px solid var(--c);border-radius:10px;padding:10px 12px;display:flex;flex-direction:column;gap:2px;min-width:0}",
      ".asnd-kpi .k{font-size:12px;font-weight:700;letter-spacing:.04em;color:#1F3864;text-transform:uppercase}",
      ".asnd-kpi .v{font-size:28px;font-weight:700;line-height:1.15;color:var(--c);font-variant-numeric:tabular-nums}",
      ".asnd-kpi .s{font-size:12px;color:#5c6778;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}",
      ".asnd-kpi .s b{color:#111}.asnd-kpi .s .bad{color:#DC2626;font-weight:700}",
      ".asnd-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}",
      ".asnd-card{background:#fff;border:1px solid #dde3ea;border-radius:10px;padding:10px 12px;min-width:0}",
      ".asnd-card h3{margin:0 0 8px;font-size:13px;font-weight:700;color:#000;background:#DDEBF7;border:1px solid #000;padding:4px 8px;text-transform:uppercase;letter-spacing:.03em}",
      ".asnd-leg{display:flex;flex-wrap:wrap;gap:12px;font-size:12px;margin:0 0 6px}.asnd-leg i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px;vertical-align:-1px}",
      ".asnd-rows{display:flex;flex-direction:column;gap:5px}",
      ".asnd-row{display:grid;grid-template-columns:130px minmax(0,1fr) 64px;gap:8px;align-items:center;font-size:12px;cursor:pointer;border-radius:4px;padding:1px 2px}",
      ".asnd-row:hover{background:#f1f4f8}.asnd-row.on{background:#FFF2CC}",
      ".asnd-row .l{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:600}",
      ".asnd-row .t{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}",
      ".asnd-stk{display:flex;height:16px;background:#f1f4f8;border-radius:3px;overflow:hidden}",
      ".asnd-stk span{display:block;height:100%}",
      ".asnd-tbl{width:100%;border-collapse:collapse;font-size:12px}",
      ".asnd-tbl th{background:#DDEBF7;border:1px solid #000;padding:3px 6px;text-align:center}",
      ".asnd-tbl td{border:1px solid #000;padding:3px 6px;font-variant-numeric:tabular-nums}",
      ".asnd-tbl td.n{text-align:right}.asnd-tbl tr{cursor:pointer}.asnd-tbl tbody tr:hover td{background:#f1f4f8}",
      ".asnd-tbl tr.tot td{background:#FCE4D6;font-weight:700;color:#1F3864}",
      ".asnd-note{font-size:12px;color:#5c6778}",
      ".asnd .chart{width:100%;height:auto}",
      "@media (max-width:1100px){.asnd-kpis{grid-template-columns:repeat(3,minmax(0,1fr))}.asnd-grid{grid-template-columns:minmax(0,1fr)}}",
      "@media (max-width:640px){.asnd-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}"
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
  function lakh(v) { return (Number(v || 0) / 1e5).toLocaleString("en-IN", { maximumFractionDigits: 1 }) + " L"; }

  M.page("asn-dashboard", {
    render: function (ctx) {
      css();
      var f = {}, data = null;
      FL.forEach(function (x) { var v = M.qs && M.qs(x[0]); if (v) f[x[0]] = v; });
      // SRM's default (16-Dec-2026, user: "applied same formula on v2pulse same like a srm"): the portal opens on PO Type = Bulk
      var DEF = { po_type: "BULK" };
      Object.keys(DEF).forEach(function (k) { if (!(M.qs && M.qs(k))) f[k] = DEF[k]; });
      M.setHeader({ title: "ASN DASHBOARD", sub: "SRM buying portal ASNs - pending approval, on hold, rejected and completed at a glance. Click a DIV, DC or vendor to filter.",
        actions: [], tiles: [], crumbs: [{ label: "PO COMT › ASN", href: "/" }, { label: "ASN DASHBOARD", href: "/mis/asn-dashboard" }] });
      var sel = {}, bar = el("div", { "class": "asnd-bar" });
      FL.forEach(function (x) {
        var s = el("select", { "aria-label": x[1] }); sel[x[0]] = s;
        s.addEventListener("change", function () { if (s.value) f[x[0]] = s.value; else delete f[x[0]]; load(); });
        bar.appendChild(el("label", {}, [x[1], s]));
      });
      var reset = el("button", { type: "button", "class": "btn sm", text: "✕ Reset filters" });
      var refresh = el("button", { type: "button", "class": "btn sm", text: "↻ Refresh" });
      var open = el("button", { type: "button", "class": "btn sm primary", text: "▦ Open detailed report" });
      var asof = el("span", { "class": "asof" });
      reset.addEventListener("click", function () { f = Object.assign({}, DEF); load(); });
      refresh.addEventListener("click", function () { load(true); });
      open.addEventListener("click", function () { (window.top || window).location.href = "/reports/view/asn-detailed-report"; });
      [el("span", { "class": "sp" }), asof, reset, refresh, open].forEach(function (x) { bar.appendChild(x); });
      var kpis = el("div", { "class": "asnd-kpis" }), grid = el("div", { "class": "asnd-grid" });
      var note = el("div", { "class": "asnd-note" });
      ctx.main.appendChild(el("div", { "class": "asnd" }, [bar, kpis, grid, note]));

      function toggle(k, v) { if (f[k] === v) delete f[k]; else f[k] = v; load(); }
      function card(title, kids) { return el("div", { "class": "asnd-card" }, [el("h3", { text: title })].concat(kids)); }
      function legend(keys) { return el("div", { "class": "asnd-leg" }, keys.map(function (k) { var i = el("i"); i.style.background = C[k]; return el("span", {}, [i, NAME[k]]); })); }
      function stacked(rows, keys, fkey) {   // rows [{k, P, H, ...}] -> one stacked bar per row; click filters on fkey
        var max = Math.max.apply(null, rows.map(function (r) { return keys.reduce(function (a, k) { return a + (r[k] || 0); }, 0); }).concat([1]));
        return el("div", { "class": "asnd-rows" }, rows.map(function (r) {
          var tot = keys.reduce(function (a, k) { return a + (r[k] || 0); }, 0), stk = el("div", { "class": "asnd-stk" });
          keys.forEach(function (k) { if (!r[k]) return; var s = el("span", { title: NAME[k] + ": " + n(r[k]) }); s.style.width = (100 * r[k] / max) + "%"; s.style.background = C[k]; stk.appendChild(s); });
          var row = el("div", { "class": "asnd-row" + (fkey && f[fkey] === r.k ? " on" : ""), title: r.k + " - " + keys.map(function (k) { return NAME[k] + " " + n(r[k]); }).join(" · ") },
            [el("span", { "class": "l", text: r.name ? r.name : r.k }), stk, el("span", { "class": "t", text: n(tot) })]);
          if (fkey) row.addEventListener("click", function () { toggle(fkey, r.k); });
          return row;
        }));
      }
      function kpi(color, k, v, s) { var c = el("div", { "class": "asnd-kpi" }, [el("div", { "class": "k", text: k }), el("div", { "class": "v", text: v }), el("div", { "class": "s", html: s })]); c.style.setProperty("--c", color); return c; }

      function draw() {
        var d = data, K = d.kpi;
        FL.forEach(function (x) {
          var s = sel[x[0]]; M.clear(s); s.appendChild(el("option", { value: "", text: "All" }));
          (d.options[x[0]] || []).forEach(function (o) { s.appendChild(el("option", { value: o, text: o })); }); s.value = f[x[0]] || "";
        });
        asof.textContent = "Data as of " + d.loaded + " IST (nightly load)";
        M.clear(kpis);
        kpis.appendChild(kpi("#1F3864", "Open ASN", n(K.open.n), "pending + on hold · qty <b>" + n(K.open.q) + "</b> · <b>" + lakh(K.open.v) + "</b>"));
        kpis.appendChild(kpi(C.P, "Pending approval", n(K.pending.n), "avg <b>" + d1(K.pending.age) + "</b> days · <span class=\"bad\">" + n(K.pending.gt7) + " over 7 days</span>"));
        kpis.appendChild(kpi(C.H, "On hold", n(K.hold.n), "avg <b>" + d1(K.hold.age) + "</b> days · <span class=\"bad\">" + n(K.hold.gt30) + " over 30 days</span>"));
        kpis.appendChild(kpi(C.R, "Rejected", n(K.rejected.n), "<b>" + n(K.rejected.mtd) + "</b> this month · qty " + n(K.rejected.q)));
        kpis.appendChild(kpi(C.C, "Approved MTD", n(K.completed.mtd), "TAT <b>" + d1(K.completed.tat) + "</b> days · total done " + n(K.completed.n)));
        M.clear(grid);
        grid.appendChild(card("ASN status by DIV", [legend(["P", "H", "R", "C"]), stacked(d.by_div, ["P", "H", "R", "C"], "div")]));
        var ag = el("table", { "class": "asnd-tbl" }), at = { P: 0, H: 0 };
        ag.appendChild(el("thead", {}, el("tr", {}, [el("th", { text: "AGEING" }), el("th", { text: "PENDING APPROVAL" }), el("th", { text: "ON HOLD" })])));
        var tb = el("tbody");
        d.ageing.forEach(function (b) { at.P += b.P; at.H += b.H; });
        tb.appendChild(el("tr", { "class": "tot" }, [el("td", { text: "TOTAL" }), el("td", { "class": "n", text: n(at.P) }), el("td", { "class": "n", text: n(at.H) })]));
        d.ageing.forEach(function (b) { tb.appendChild(el("tr", {}, [el("td", { text: b.k }), el("td", { "class": "n", text: n(b.P) }), el("td", { "class": "n", text: n(b.H) })])); });
        ag.appendChild(tb);
        grid.appendChild(card("Ageing - pending (since submitted) / on hold (since held)",
          [legend(["P", "H"]), stacked(d.ageing.map(function (b) { return { k: b.k, P: b.P, H: b.H }; }), ["P", "H"], null), el("div", { style: { height: "8px" } }), ag]));
        grid.appendChild(card("Last 30 days - submitted / approved / rejected",
          [el("div", { "class": "asnd-leg" }, [["Submitted", "#1F3864"], ["Approved", C.C], ["Rejected", C.R]].map(function (x) { var i = el("i"); i.style.background = x[1]; return el("span", {}, [i, x[0]]); })),
           M.charts.lines([{ name: "Submitted", values: d.trend.submitted, color: "#1F3864" }, { name: "Approved", values: d.trend.approved, color: C.C },
             { name: "Rejected", values: d.trend.rejected, color: C.R }], { labels: d.trend.labels, format: n, height: 230 })]));
        var vt = el("table", { "class": "asnd-tbl" });
        vt.appendChild(el("thead", {}, el("tr", {}, ["VENDOR", "PENDING", "ON HOLD", "DISPATCH QTY", "AVG DAYS"].map(function (h) { return el("th", { text: h }); }))));
        var vb = el("tbody");
        d.vendors.forEach(function (v) {
          var tr = el("tr", { title: "Vendor " + v.k }, [el("td", { text: v.name + " (" + v.k + ")" }), el("td", { "class": "n", text: n(v.P) }),
            el("td", { "class": "n", text: n(v.H) }), el("td", { "class": "n", text: n(v.q) }), el("td", { "class": "n", text: d1(v.age) })]);
          vb.appendChild(tr);
        });
        if (!d.vendors.length) vb.appendChild(el("tr", {}, el("td", { colspan: 5, text: "No open ASNs." })));
        vt.appendChild(vb);
        grid.appendChild(card("Top 10 vendors - open ASNs (pending + on hold)", [vt]));
        grid.appendChild(card("On hold - reasons", [d.reasons.length ? M.charts.bars(d.reasons.map(function (r) { return { label: r.k, value: r.n, color: C.H }; }),
          { horizontal: true, format: n, valueName: "ASNs" }) : el("div", { "class": "asnd-note", text: "No ASNs on hold." })]));
        grid.appendChild(card("Open ASN by ship-to DC", [legend(["P", "H"]), stacked(d.by_dc, ["P", "H"], "dc")]));
        var act = FL.filter(function (x) { return f[x[0]]; }).map(function (x) { return x[1] + " = " + f[x[0]]; });
        note.textContent = (act.length ? "Filtered: " + act.join(" · ") + ". " : "") + "Data: SRM buying portal ASNs (BRONZE.SRM_ASN_HEADER), loaded nightly; archived ASNs left out; pending / on hold only on POs still open in the portal's T&A, as SRM counts them. " +
          "MTD = this month (IST). Ageing in days. Counts are as of the nightly load and can differ from the live portal.";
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
