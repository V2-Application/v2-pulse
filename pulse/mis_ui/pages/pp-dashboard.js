// PP SAMPLE DASHBOARD (16-Dec-2026, Pinku: "kindly create 2 report and 1 dashboard pp samples on v2pulse ... same like asn") -
// PO COMT > PP. The SRM portal's PP Sample Approval at a glance: KPI cards per portal tab (POs + articles), status by DIV, received
// ageing, not sent vs GRC, 30-day trend, top vendors pending, rejection reasons. Filters DIV / SUB DIV / PO TYPE / CITY ZONE; a click
// on a DIV bar filters the page. Server pulse/modules/mis_pp_dashboard.py (GET /api/v1/mis/pp-dashboard). Shown inside its
// V2Pulse report page (?embed=1). Same look as asn-dashboard.js (own class prefix ppd-).
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/pp-dashboard";
  var C = { N: "#64748B", R: "#0EA5E9", A: "#059669", J: "#DC2626", H: "#F59E0B", D: "#6366F1" };
  var NAME = { N: "Not sent", R: "Received by V2", A: "Approved", J: "Rejected", H: "On hold", D: "Drafts" };
  var FL = [["div", "DIV"], ["sub_div", "SUB DIV"], ["po_type", "PO TYPE"], ["zone", "CITY ZONE"]];

  function css() {
    if (document.getElementById("ppd-css")) return;
    var s = document.createElement("style"); s.id = "ppd-css";
    s.textContent = [
      ".ppd{display:flex;flex-direction:column;gap:12px;font-family:Calibri,'Segoe UI',sans-serif}",
      ".ppd-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--surface,#fff);border:1px solid var(--border,#dde3ea);border-radius:10px;padding:8px 10px}",
      ".ppd-bar label{display:flex;gap:6px;align-items:center;font-size:12px;font-weight:700;color:#1F3864}",
      ".ppd-bar select{min-width:110px;padding:4px 6px;border:1px solid #9aa4b2;border-radius:4px;background:#fff;font:inherit;font-weight:400}",
      ".ppd-bar .sp{flex:1}.ppd-bar .asof{font-size:12px;color:var(--text-2,#5c6778)}",
      ".ppd-kpis{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px}",
      ".ppd-kpi{background:#fff;border:1px solid #dde3ea;border-left:6px solid var(--c);border-radius:10px;padding:10px 12px;display:flex;flex-direction:column;gap:2px;min-width:0}",
      ".ppd-kpi .k{font-size:12px;font-weight:700;letter-spacing:.04em;color:#1F3864;text-transform:uppercase}",
      ".ppd-kpi .v{font-size:28px;font-weight:700;line-height:1.15;color:var(--c);font-variant-numeric:tabular-nums}",
      ".ppd-kpi .v small{font-size:13px;font-weight:600;color:#5c6778;margin-left:6px}",
      ".ppd-kpi .s{font-size:12px;color:#5c6778;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}",
      ".ppd-kpi .s b{color:#111}.ppd-kpi .s .bad{color:#DC2626;font-weight:700}",
      ".ppd-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}",
      ".ppd-card{background:#fff;border:1px solid #dde3ea;border-radius:10px;padding:10px 12px;min-width:0}",
      ".ppd-card h3{margin:0 0 8px;font-size:13px;font-weight:700;color:#000;background:#DDEBF7;border:1px solid #000;padding:4px 8px;text-transform:uppercase;letter-spacing:.03em}",
      ".ppd-leg{display:flex;flex-wrap:wrap;gap:12px;font-size:12px;margin:0 0 6px}.ppd-leg i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px;vertical-align:-1px}",
      ".ppd-rows{display:flex;flex-direction:column;gap:5px}",
      ".ppd-row{display:grid;grid-template-columns:130px minmax(0,1fr) 64px;gap:8px;align-items:center;font-size:12px;border-radius:4px;padding:1px 2px}",
      ".ppd-hint{margin-top:8px;font-size:11px;color:#5b6472}.ppd-row.click{cursor:pointer}.ppd-row.click:hover{background:#f1f4f8}.ppd-row.on{background:#FFF2CC}",
      ".ppd-row .l{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:600}",
      ".ppd-row .t{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}",
      ".ppd-stk{display:flex;height:16px;background:#f1f4f8;border-radius:3px;overflow:hidden}",
      ".ppd-stk span{display:block;height:100%}",
      ".ppd-tbl{width:100%;border-collapse:collapse;font-size:12px}",
      ".ppd-tbl th{background:#DDEBF7;border:1px solid #000;padding:3px 6px;text-align:center}",
      ".ppd-tbl td{border:1px solid #000;padding:3px 6px;font-variant-numeric:tabular-nums}",
      ".ppd-tbl td.n{text-align:right}.ppd-tbl tbody tr.click{cursor:pointer}.ppd-tbl tbody tr:hover td{background:#f1f4f8}",
      ".ppd-tbl tr.tot td{background:#FCE4D6;font-weight:700;color:#1F3864}.ppd-tbl td.bad{color:#DC2626;font-weight:700}",
      ".ppd-note{font-size:12px;color:#5c6778}",
      "@media (max-width:1200px){.ppd-kpis{grid-template-columns:repeat(3,minmax(0,1fr))}.ppd-grid{grid-template-columns:minmax(0,1fr)}}",
      "@media (max-width:640px){.ppd-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}"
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

  M.page("pp-dashboard", {
    render: function (ctx) {
      css();
      var f = {}, data = null;
      FL.forEach(function (x) { var v = M.qs && M.qs(x[0]); if (v) f[x[0]] = v; });
      M.setHeader({ title: "PP SAMPLE DASHBOARD", sub: "SRM portal PP Sample Approval - not sent, received by V2, approved, rejected, on hold and drafts at a glance (POs, as the portal's PO wise cards). Click a DIV to filter.",
        actions: [], tiles: [], crumbs: [{ label: "PO COMT › PP", href: "/" }, { label: "PP SAMPLE DASHBOARD", href: "/mis/pp-dashboard" }] });
      var sel = {}, bar = el("div", { "class": "ppd-bar" });
      FL.forEach(function (x) {
        var s = el("select", { "aria-label": x[1] }); sel[x[0]] = s;
        s.addEventListener("change", function () { if (s.value) f[x[0]] = s.value; else delete f[x[0]]; load(); });
        bar.appendChild(el("label", {}, [x[1], s]));
      });
      var reset = el("button", { type: "button", "class": "btn sm", text: "✕ Reset filters" });
      var refresh = el("button", { type: "button", "class": "btn sm", text: "↻ Refresh" });
      var open = el("button", { type: "button", "class": "btn sm primary", text: "▦ Open detailed report" });
      var asof = el("span", { "class": "asof" });
      reset.addEventListener("click", function () { f = {}; load(); });
      refresh.addEventListener("click", function () { load(true); });
      open.addEventListener("click", function () { (window.top || window).location.href = "/reports/view/pp-sample-detailed-report"; });
      [el("span", { "class": "sp" }), asof, reset, refresh, open].forEach(function (x) { bar.appendChild(x); });
      var kpis = el("div", { "class": "ppd-kpis" }), grid = el("div", { "class": "ppd-grid" });
      var note = el("div", { "class": "ppd-note" });
      ctx.main.appendChild(el("div", { "class": "ppd" }, [bar, kpis, grid, note]));

      function toggle(k, v) { if (f[k] === v) delete f[k]; else f[k] = v; load(); }
      function card(title, kids) { return el("div", { "class": "ppd-card" }, [el("h3", { text: title })].concat(kids)); }
      function legend(keys, names) { return el("div", { "class": "ppd-leg" }, keys.map(function (k) { var i = el("i"); i.style.background = C[k]; return el("span", {}, [i, (names || NAME)[k]]); })); }
      function stacked(rows, keys, fkey) {   // rows [{k, N, R, ...}] -> one stacked bar per row; click filters on fkey
        var max = Math.max.apply(null, rows.map(function (r) { return keys.reduce(function (a, k) { return a + (r[k] || 0); }, 0); }).concat([1]));
        return el("div", { "class": "ppd-rows" }, rows.map(function (r) {
          var tot = keys.reduce(function (a, k) { return a + (r[k] || 0); }, 0), stk = el("div", { "class": "ppd-stk" });
          keys.forEach(function (k) { if (!r[k]) return; var s = el("span", { title: NAME[k] + ": " + n(r[k]) }); s.style.width = (100 * r[k] / max) + "%"; s.style.background = C[k]; stk.appendChild(s); });
          var row = el("div", { "class": "ppd-row" + (fkey ? " click" : "") + (fkey && f[fkey] === r.k ? " on" : ""), title: r.k + " - " + keys.map(function (k) { return NAME[k] + " " + n(r[k]); }).join(" · ") },
            [el("span", { "class": "l", text: r.name ? r.name : r.k }), stk, el("span", { "class": "t", text: n(tot) })]);
          if (fkey) row.addEventListener("click", function () { toggle(fkey, r.k); });
          return row;
        }));
      }
      function kpi(color, k, p, a, s) {
        var v = el("div", { "class": "v" }); v.appendChild(document.createTextNode(n(p))); v.appendChild(el("small", { text: n(a) + " art" }));
        var c = el("div", { "class": "ppd-kpi" }, [el("div", { "class": "k", text: k }), v, el("div", { "class": "s", html: s })]); c.style.setProperty("--c", color); return c;
      }
      function single(rows, color, valueName, onClick) {   // [{k, n}] -> one bar per row; onClick(row) makes the rows clickable
        var max = Math.max.apply(null, rows.map(function (r) { return r.n; }).concat([1]));
        return el("div", { "class": "ppd-rows" }, rows.map(function (r) {
          var stk = el("div", { "class": "ppd-stk" }), s = el("span", { title: valueName + ": " + n(r.n) });
          s.style.width = (100 * r.n / max) + "%"; s.style.background = r.c || color; stk.appendChild(s);
          var row = el("div", { "class": "ppd-row" + (onClick && r.n ? " click" : ""), title: onClick && r.n ? "Open these " + n(r.n) + " " + valueName + " in the detailed report" : "" },
            [el("span", { "class": "l", text: r.k }), stk, el("span", { "class": "t", text: n(r.n) })]);
          if (onClick && r.n) row.addEventListener("click", function () { onClick(r); });
          return row;
        }));
      }
      // 18-Dec-2026 (user: "when user click po's than open all po's report"): a bar opens the PP SAMPLE DETAILED REPORT tab
      // REJECTED - NOT APPROVED (was RESOLVED, renamed 22-Dec-2026) on that day bucket, with the dashboard's own filters (read by the report's ?ppj=)
      // (same for "approved but not dispatched to vendor" -> tab APPROVED - NOT DISPATCHED, pp-not-disp)
      function openRpt(code) {
        return function (r) {
          var j = { AGE_BKT: r.k };
          [["div", "DIV"], ["sub_div", "SUB_DIV"], ["po_type", "PO_TYPE"], ["zone", "ZONE"]].forEach(function (x) { if (f[x[0]]) j[x[1]] = f[x[0]]; });
          (window.top || window).location.href = "/reports/view/pp-sample-detailed-report?rpt=" + code + "&ppj=" + encodeURIComponent(JSON.stringify(j));
        };
      }

      function draw() {
        var d = data, K = d.kpi;
        FL.forEach(function (x) {
          var s = sel[x[0]]; M.clear(s); s.appendChild(el("option", { value: "", text: "All" }));
          (d.options[x[0]] || []).forEach(function (o) { s.appendChild(el("option", { value: o, text: o })); }); s.value = f[x[0]] || "";
        });
        asof.textContent = "Data as of " + d.loaded + " IST (SRM push, 4 a day)";
        M.clear(kpis);
        kpis.appendChild(kpi(C.N, "Not sent", K.not_sent.p, K.not_sent.a, "<span class=\"bad\">" + n(K.not_sent.past_p) + " POs past GRC</span> · qty " + n(K.not_sent.q)));
        kpis.appendChild(kpi(C.R, "Received by V2", K.received.p, K.received.a, "avg <b>" + d1(K.received.age) + "</b> days · <span class=\"bad\">" + n(K.received.gt7) + " over 7 days</span>"));
        kpis.appendChild(kpi(C.A, "Approved", K.approved.p, K.approved.a, "<b>" + n(K.approved.mtd_p) + "</b> POs this month · TAT <b>" + d1(K.approved.tat) + "</b> d"));
        kpis.appendChild(kpi(C.J, "Rejected", K.rejected.p, K.rejected.a, "<b>" + n(K.rejected.mtd_p) + "</b> POs this month"));
        kpis.appendChild(kpi(C.H, "On hold", K.hold.p, K.hold.a, "avg <b>" + d1(K.hold.age) + "</b> days on hold"));
        kpis.appendChild(kpi(C.D, "Drafts", K.drafts.p, K.drafts.a, "received, inspection saved as draft"));
        M.clear(grid);
        grid.appendChild(card("PP status by DIV (POs)", [legend(["N", "R", "A", "J", "H"]), stacked(d.by_div, ["N", "R", "A", "J", "H"], "div")]));
        var gt = el("table", { "class": "ppd-tbl" }), gb = el("tbody"), ga = { n: 0, a: 0 };
        gt.appendChild(el("thead", {}, el("tr", {}, [el("th", { text: "DAYS TO GRC" }), el("th", { text: "POS" }), el("th", { text: "ARTICLES" })])));
        d.grc.forEach(function (b) { ga.n += b.n; ga.a += b.a; });
        gb.appendChild(el("tr", { "class": "tot" }, [el("td", { text: "TOTAL" }), el("td", { "class": "n", text: n(ga.n) }), el("td", { "class": "n", text: n(ga.a) })]));
        d.grc.forEach(function (b) { gb.appendChild(el("tr", {}, [el("td", { text: b.k }), el("td", { "class": "n" + (b.k === "PAST GRC" ? " bad" : ""), text: n(b.n) }), el("td", { "class": "n", text: n(b.a) })])); });
        gt.appendChild(gb);
        grid.appendChild(card("Not sent - days left to GRC date", [single(d.grc.map(function (b) { return { k: b.k, n: b.n, c: b.k === "PAST GRC" ? C.J : C.N }; }), C.N, "POs"), el("div", { style: { height: "8px" } }), gt]));
        grid.appendChild(card("Received by V2 - days since received (POs)", [single(d.recv_age, C.R, "POs")]));
        if (d.res_age) grid.appendChild(card("PP rejected but not approved - days since received (POs)",
          [single(d.res_age, C.R, "POs", openRpt("pp-resolved")), el("div", { "class": "ppd-hint", text: "Received by V2 or on hold, not approved yet. Click a bar to open its POs." })]));
        if (d.nd_age) grid.appendChild(card("PP approved but not dispatched to vendor - days since approved (POs)",
          [single(d.nd_age, C.A, "POs", openRpt("pp-not-disp")), el("div", { "class": "ppd-hint", text: "Approved, but the PO's T&A stage has not reached \"PP sent by V2 to vendor\" yet. Click a bar to open its POs." })]));
        grid.appendChild(card("Last 30 days - PP received / approved / rejected (POs)",
          [legend(["R", "A", "J"], { R: "Received", A: "Approved", J: "Rejected" }),
           M.charts.lines([{ name: "Received", values: d.trend.received, color: C.R }, { name: "Approved", values: d.trend.approved, color: C.A },
             { name: "Rejected", values: d.trend.rejected, color: C.J }], { labels: d.trend.labels, format: n, height: 230 })]));
        var vt = el("table", { "class": "ppd-tbl" });
        vt.appendChild(el("thead", {}, el("tr", {}, ["VENDOR", "NOT SENT", "PAST GRC", "RECEIVED", "ON HOLD", "QTY"].map(function (h) { return el("th", { text: h }); }))));
        var vb = el("tbody");
        d.vendors.forEach(function (v) {
          var tr = el("tr", { title: "Vendor " + v.k }, [el("td", { text: v.name + " (" + v.k + ")" }), el("td", { "class": "n", text: n(v.N) }),
            el("td", { "class": "n bad", text: v.past ? n(v.past) : "-" }), el("td", { "class": "n", text: n(v.R) }), el("td", { "class": "n", text: n(v.H) }), el("td", { "class": "n", text: n(v.q) })]);
          vb.appendChild(tr);
        });
        if (!d.vendors.length) vb.appendChild(el("tr", {}, el("td", { colspan: 6, text: "No open PP samples." })));
        vt.appendChild(vb);
        grid.appendChild(card("Top 10 vendors - open PP samples (POs not sent / received / on hold)", [vt]));
        grid.appendChild(card("Rejected - reasons (articles)", [d.reasons.length ? M.charts.bars(d.reasons.map(function (r) { return { label: r.k, value: r.n, color: C.J }; }),
          { horizontal: true, format: n, valueName: "Articles" }) : el("div", { "class": "ppd-note", text: "No rejected PP samples." })]));
        var act = FL.filter(function (x) { return f[x[0]]; }).map(function (x) { return x[1] + " = " + f[x[0]]; });
        note.textContent = (act.length ? "Filtered: " + act.join(" · ") + ". " : "") + "Data: SRM portal PP Sample Approval (BRONZE.SRM_PP_ARTICLE_STATUS), pushed from SRM at 07:30 / 10:30 / 13:30 / 16:30 IST with the portal's own status rules; big numbers are POs, small = articles. " +
          "Not sent includes PPs sent and awaiting receipt; drafts are received articles with a saved draft inspection. MTD = this month (IST). Counts can differ a little from the live portal between loads.";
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
