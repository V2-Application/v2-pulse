// SAMPLING PRODUCTIVITY - ONE LINER (24-Dec-2026, user: "SAMPLING PRODUCTIVITY REPORT IN PULSE.xlsx ... make the pulse report for this
// and also one liner report") - B&M > PRODUCT DEVELOPMENT (moved from PO COMT > PP, 24-Dec-2026). The workbook's ONE LINER sheet: PROCESS, MP NAME,
// BGT MONTHLY TGT, ACT DONE QTY, EFF % (+ DAYS, STYLES DONE) and a TOTAL row; filters MONTH (default the current month, IST) and
// PROCESS; Excel. Server pulse/modules/mis_sampling.py (GET /api/v1/mis/sampling-oneliner, /xlsx); the detail is the explorer
// /mis/sampling-report (stmj-explorer.js). Shown inside its report page (?embed=1).
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/sampling-oneliner";

  function css() {
    if (document.getElementById("spo-css")) return;
    var s = document.createElement("style"); s.id = "spo-css";
    s.textContent = [
      ".spo{display:flex;flex-direction:column;gap:10px;font-family:Calibri,'Segoe UI',sans-serif}",
      ".spo-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--surface,#fff);border:1px solid var(--border,#dde3ea);border-radius:10px;padding:8px 10px}",
      ".spo-bar label{display:flex;gap:6px;align-items:center;font-size:12px;font-weight:700;color:#1F3864}",
      ".spo-bar select{padding:4px 6px;border:1px solid #9aa4b2;border-radius:4px;background:#fff;font:inherit;font-weight:400;min-width:120px}",
      ".spo-bar .sp{flex:1}.spo-bar .asof{font-size:12px;color:var(--text-2,#5c6778)}",
      ".spo-cap{font-size:12px;color:#1F3864;font-weight:700}.spo-cap span{font-weight:400;color:#5c6778;margin-left:12px}",
      ".spo-wrap{overflow:auto;max-height:calc(100vh - 210px);border:1px solid #000;background:#fff;align-self:flex-start;max-width:100%}",
      ".spo-tbl{border-collapse:separate;border-spacing:0;font-size:11px;white-space:nowrap}",
      ".spo-tbl th,.spo-tbl td{border-right:1px solid #000;border-bottom:1px solid #000;padding:2px 8px}",
      ".spo-tbl thead th{background:#DDEBF7;color:#000;font-weight:700;text-align:center;position:sticky;top:0;z-index:2}",
      ".spo-tbl thead th.spy{background:#FFFF00}",
      ".spo-tbl td{text-align:right;font-variant-numeric:tabular-nums;background:#fff}.spo-tbl td.spl{text-align:left;max-width:280px;overflow:hidden;text-overflow:ellipsis}",
      ".spo-tbl tr.spr-total td{background:#FCE4D6;font-weight:700}",
      ".spo-tbl tbody tr:hover td{background:#FFF2CC}",
      ".spo-tbl td.spz{color:#9aa4b2}.spo-tbl td.spgood{color:#007A33;font-weight:700}.spo-tbl td.spbad{color:#C00000;font-weight:700}",
      ".spo-tbl td.spempty{text-align:center;color:#5c6778;padding:14px 18px;white-space:normal}",
      ".spo-note{font-size:12px;color:#5c6778;line-height:1.5}.spo-note b{color:#1F3864}"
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

  M.page("sampling-oneliner", {
    render: function (ctx) {
      css();
      var st = { month: "", process: "" }, saved = M.store && M.store.get("sampol1.state");
      if (saved && typeof saved.process === "string") st.process = saved.process;
      ["month", "process"].forEach(function (k) { var v = M.qs && M.qs(k); if (v) st[k] = v; });
      var emb = /[?&]embed=1(&|$)/.test(location.search) ? "&embed=1" : "";
      M.setHeader({ title: "SAMPLING PRODUCTIVITY - ONE LINER", sub: "Sampling productivity for the month, one row per process and MP name: BGT monthly target vs ACT done qty and EFF %, with the days entered and styles done. Data: SRM portal Sampling Productivity.",
        actions: [], tiles: [], crumbs: [{ label: "B&M › PRODUCT DEVELOPMENT", href: "/" }, { label: "SAMPLING PRODUCTIVITY - ONE LINER", href: "/mis/sampling-oneliner" }] });
      var data = null, bar = el("div", { "class": "spo-bar" });
      var selM = el("select", { "aria-label": "Month" }), selP = el("select", { "aria-label": "Process" });
      selM.addEventListener("change", function () { st.month = selM.value; load(); });
      selP.addEventListener("change", function () { st.process = selP.value; load(); });
      bar.appendChild(el("label", {}, ["MONTH", selM])); bar.appendChild(el("label", {}, ["PROCESS", selP]));
      var reset = el("button", { type: "button", "class": "btn sm", text: "✕ Reset" });
      var refresh = el("button", { type: "button", "class": "btn sm", text: "↻ Refresh" });
      var detail = el("a", { "class": "btn sm", text: "Detail report", href: "/mis/sampling-report?rpt=samp-month" + emb });
      var xl = el("button", { type: "button", "class": "btn sm primary", text: "⤓ Excel" });
      var asof = el("span", { "class": "asof" });
      reset.addEventListener("click", function () { st = { month: "", process: "" }; load(); });
      refresh.addEventListener("click", function () { load(true); });
      xl.addEventListener("click", function () { window.location.href = API + "/xlsx?" + qs(); });
      [el("span", { "class": "sp" }), asof, reset, refresh, detail, xl].forEach(function (x) { bar.appendChild(x); });
      var cap = el("div", { "class": "spo-cap" }), wrap = el("div", { "class": "spo-wrap" }), note = el("div", { "class": "spo-note" });
      ctx.main.appendChild(el("div", { "class": "spo" }, [bar, cap, wrap, note]));

      function qs() { return "month=" + encodeURIComponent(st.month || "") + "&process=" + encodeURIComponent(st.process || ""); }
      function num(v, cls) { return el("td", { text: v ? n(v) : "-", "class": (v ? "" : "spz ") + (cls || "") }); }
      function eff(v) {
        if (v === null || v === undefined) return el("td", { text: "-", "class": "spz", title: "No BGT" });
        return el("td", { text: Number(v).toFixed(2) + "%", "class": v >= 100 ? "spgood" : v < 80 ? "spbad" : "" });
      }
      function draw() {
        var d = data;
        st.month = d.month;
        M.clear(selM); d.options.month.forEach(function (o) { selM.appendChild(el("option", { value: o.v, text: o.t + (o.v === d.current ? " (current)" : "") })); });
        selM.value = d.month;
        M.clear(selP); selP.appendChild(el("option", { value: "", text: "All" }));
        d.options.process.forEach(function (o) { selP.appendChild(el("option", { value: o, text: o })); });
        if (st.process && d.options.process.indexOf(st.process) < 0) selP.appendChild(el("option", { value: st.process, text: st.process }));
        selP.value = st.process || "";
        detail.href = "/mis/sampling-report?rpt=" + (d.month === d.current ? "samp-month" : "samp-all") + emb;
        asof.textContent = d.loaded ? "SRM copied " + d.loaded + " IST" : "Nothing copied from SRM yet";
        M.clear(cap);
        cap.appendChild(document.createTextNode("Sampling Productivity - One Liner"));
        [["Month", d.month_label], ["Process", st.process || "all"]].forEach(function (x) { cap.appendChild(el("span", { html: "<b>" + x[0] + ":</b> " + M.esc(x[1]) })); });
        var t = el("table", { "class": "spo-tbl" }), h = el("tr"), body = el("tbody");
        [["PROCESS", 1], ["MP NAME", 1], ["BGT MONTHLY TGT", 1], ["ACT DONE QTY", 1], ["EFF %", 1], ["DAYS", 0], ["STYLES DONE", 0]].forEach(function (x) {
          h.appendChild(el("th", { text: x[0], "class": x[1] ? "spy" : "" }));
        });
        t.appendChild(el("thead", {}, [h]));
        var lines = d.grid.filter(function (g) { return g.lvl !== "total"; });
        if (!lines.length) {
          body.appendChild(el("tr", {}, [el("td", { colspan: 7, "class": "spempty", text: "No sampling productivity entries for " + d.month_label + (st.process ? " (" + st.process + ")" : "") + " yet. Entries made in the SRM portal (Presentations › Sampling Productivity) appear here after the next copy (07:30 / 10:30 / 13:30 / 16:30 IST)." })]));
        } else {
          d.grid.forEach(function (g) {
            var tr = el("tr", { "class": g.lvl === "total" ? "spr-total" : "" });
            tr.appendChild(el("td", { text: g.process, "class": "spl", title: g.process }));
            tr.appendChild(el("td", { text: g.mp, "class": "spl", title: g.mp }));
            tr.appendChild(num(g.bgt)); tr.appendChild(num(g.act)); tr.appendChild(eff(g.eff));
            tr.appendChild(num(g.days)); tr.appendChild(num(g.styles));
            body.appendChild(tr);
          });
        }
        t.appendChild(body);
        M.clear(wrap); wrap.appendChild(t);
        note.innerHTML = "<b>BGT MONTHLY TGT</b> = the sum of the daily BGT entered for the month; <b>ACT DONE QTY</b> = the sum of the daily actual; " +
          "<b>EFF %</b> = ACT DONE QTY / BGT MONTHLY TGT x 100 (green 100% and above, red below 80%; the TOTAL row is the ratio of the totals). " +
          "<b>DAYS</b> = days entered, <b>STYLES DONE</b> = styles entered. Day-wise rows, remarks and style photos: <b>Detail report</b>. " +
          "Data: SRM portal Sampling Productivity (BRONZE.SRM_SAMPLING_PRODUCTIVITY), copied to Snowflake at 07:30 / 10:30 / 13:30 / 16:30 IST.";
      }
      function load(fresh) {
        if (M.store) M.store.set("sampol1.state", { process: st.process });
        return M.get(API + "?" + qs() + (fresh ? "&refresh=1" : "")).then(function (d) { if (!ctx.alive()) return; data = d; draw(); })
          .catch(function (e) { note.textContent = "Could not load the report: " + (e && e.message || e); });
      }
      note.textContent = "Loading…";
      return load();
    }
  });
})();
