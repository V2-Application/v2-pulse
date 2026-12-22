// PRESENTATION SUMMARY REPORT (22-Dec-2026, Pinku: "create dashboard and summary report also there are 2 summary report Lot Ageing
// Wise Summary and Process Ageing Wise Summary") - PO COMT > PRESENTATION. The buying portal's two summaries on
// buying.v2retail.net/ppt-routing for pending PPTs, one table per segment (APPS = KIDS / LADIES / MENS, GM = the rest):
//   LOT AGEING WISE SUMMARY     DIV > SUB DIV: TD DONE, LOT AGEING 00-03 / 04-07 / > 07 days, TOTAL NO OF CNTS
//   PROCESS AGEING WISE SUMMARY DIV x the 14 routing steps: TOTAL NO PO CNT'S, PROCESS OVER AGEING LOT 04-10 / 11-15 / 16+
// Filters SEGMENT / DIV / PPT SOURCE / SUBMISSION TYPE; Excel (one sheet per summary). Server pulse/modules/mis_ppt_dashboard.py
// (GET /api/v1/mis/ppt-summary, /xlsx). Shown inside its report page (?embed=1). Own class prefix pts-.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/ppt-summary";
  var FL = [["seg", "SEGMENT"], ["div", "DIV"], ["source", "PPT SOURCE"], ["sub_type", "SUBMISSION TYPE"]];
  var BK = { l03: "pts-g", l47: "pts-y", lgt7: "pts-r", p10: "pts-g", p15: "pts-y", p16: "pts-r" };

  function css() {
    if (document.getElementById("pts-css")) return;
    var s = document.createElement("style"); s.id = "pts-css";
    s.textContent = [
      ".pts{display:flex;flex-direction:column;gap:10px;font-family:Calibri,'Segoe UI',sans-serif}",
      ".pts-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--surface,#fff);border:1px solid var(--border,#dde3ea);border-radius:10px;padding:8px 10px}",
      ".pts-bar label{display:flex;gap:6px;align-items:center;font-size:12px;font-weight:700;color:#1F3864}",
      ".pts-bar select{min-width:110px;padding:4px 6px;border:1px solid #9aa4b2;border-radius:4px;background:#fff;font:inherit;font-weight:400}",
      ".pts-bar .sp{flex:1}.pts-bar .asof{font-size:12px;color:var(--text-2,#5c6778)}",
      ".pts-sec{background:#fff;border:1px solid #dde3ea;border-radius:10px;overflow:hidden}",
      ".pts-sec>summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:10px;padding:10px 14px;font-size:15px;font-weight:700;color:#1F3864}",
      ".pts-sec>summary::-webkit-details-marker{display:none}.pts-sec>summary .c{font-size:12px;font-weight:400;color:#2563EB}",
      ".pts-sec>summary .ch{margin-left:auto;transition:transform .15s}.pts-sec[open]>summary .ch{transform:rotate(180deg)}",
      ".pts-sec>summary label{font-size:12px;font-weight:400;color:#5c6778;display:flex;gap:4px;align-items:center}",
      ".pts-seg{border-top:1px solid #dde3ea;padding:0 0 10px}",
      ".pts-segh{padding:6px 14px;font-size:12px;font-weight:700;color:#1F3864;background:#F5F8FC;letter-spacing:.03em}.pts-segh span{font-weight:400;color:#5c6778}",
      ".pts-wrap{overflow:auto;margin:0 14px;border:1px solid #000}",
      ".pts-tbl{border-collapse:collapse;width:100%;font-size:12px;white-space:nowrap}",
      ".pts-tbl th,.pts-tbl td{border:1px solid #000;padding:3px 8px}",
      ".pts-tbl thead th{background:#DDEBF7;color:#000;font-weight:700;text-align:center}",
      ".pts-tbl thead th.l{text-align:left}.pts-tbl thead th.band{background:#FCE4D6;color:#C00000}",
      ".pts-tbl thead th.pts-g{background:#E2EFDA;color:#047857}.pts-tbl thead th.pts-y{background:#FFF2CC;color:#B45309}.pts-tbl thead th.pts-r{background:#FCE4D6;color:#C00000}",
      ".pts-tbl td{text-align:center;font-variant-numeric:tabular-nums}.pts-tbl td.l{text-align:left}",
      ".pts-tbl td.pts-g{color:#047857}.pts-tbl td.pts-y{color:#B45309}.pts-tbl td.pts-r{color:#C00000;font-weight:700}",
      ".pts-tbl tr.tot td{background:#FFF2CC;font-weight:700}.pts-tbl td.z{color:#b6bdc7}",
      ".pts-tbl tr.dv td{border-top:2px solid #000}.pts-tbl tbody tr:hover td{background:#F1F4F8}",
      ".pts-note{font-size:12px;color:#5c6778;line-height:1.5}.pts-note b{color:#1F3864}"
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
  function n(v) { return v ? Number(v).toLocaleString("en-IN") : "—"; }

  M.page("ppt-summary", {
    render: function (ctx) {
      css();
      var st = { seg: "", div: "", source: "", sub_type: "", hide: false }, saved = M.store && M.store.get("pptsum1.state");
      if (saved && typeof saved === "object") Object.keys(st).forEach(function (k) { if (typeof saved[k] === typeof st[k]) st[k] = saved[k]; });
      FL.forEach(function (x) { var v = M.qs && M.qs(x[0]); if (v) st[x[0]] = v; });
      M.setHeader({ title: "PRESENTATION SUMMARY REPORT", sub: "Buying portal PPT -> PO Routing, pending presentations: Lot Ageing Wise Summary (by DIV / SUB DIV) and Process Ageing Wise Summary (by DIV and routing step), APPS and GM.",
        actions: [], tiles: [], crumbs: [{ label: "PO COMT › PRESENTATION", href: "/" }, { label: "PRESENTATION SUMMARY REPORT", href: "/mis/ppt-summary" }] });
      var data = null, bar = el("div", { "class": "pts-bar" }), sel = {};
      FL.forEach(function (x) {
        var s = el("select", { "aria-label": x[1] }); sel[x[0]] = s;
        s.addEventListener("change", function () { st[x[0]] = s.value; load(); });
        bar.appendChild(el("label", {}, [x[1], s]));
      });
      var reset = el("button", { type: "button", "class": "btn sm", text: "✕ Reset" });
      var refresh = el("button", { type: "button", "class": "btn sm", text: "↻ Refresh" });
      var xl = el("button", { type: "button", "class": "btn sm primary", text: "⤓ Excel" });
      var asof = el("span", { "class": "asof" });
      reset.addEventListener("click", function () { FL.forEach(function (x) { st[x[0]] = ""; }); load(); });
      refresh.addEventListener("click", function () { load(true); });
      xl.addEventListener("click", function () { window.location.href = API + "/xlsx?" + qs(); });
      [el("span", { "class": "sp" }), asof, reset, refresh, xl].forEach(function (x) { bar.appendChild(x); });
      var lotSec = el("details", { "class": "pts-sec", open: "open" }), procSec = el("details", { "class": "pts-sec", open: "open" });
      var note = el("div", { "class": "pts-note" });
      ctx.main.appendChild(el("div", { "class": "pts" }, [bar, lotSec, procSec, note]));

      function qs() { return FL.map(function (x) { return x[0] + "=" + encodeURIComponent(st[x[0]] || ""); }).join("&"); }
      function save() { if (M.store) M.store.set("pptsum1.state", st); }
      function head(sec, title, extra) {
        M.clear(sec);
        var sm = el("summary", {}, [el("span", { text: title }), el("span", { "class": "c", text: n(data.pending) + " pending PPTs" })].concat(extra || []).concat([el("span", { "class": "ch", text: "⌃" })]));
        sec.appendChild(sm);
      }
      function cell(v, cls) { return el("td", { text: n(v), "class": (v ? "" : "z ") + (cls || "") }); }

      function drawLot() {
        head(lotSec, "Lot Ageing Wise Summary");
        data.lot.forEach(function (sg) {
          var box = el("div", { "class": "pts-seg" }, [el("div", { "class": "pts-segh", html: M.esc(sg.t) + " <span>· " + n(sg.n) + " PENDING</span>" })]);
          var t = el("table", { "class": "pts-tbl" }), h1 = el("tr"), h2 = el("tr"), b = el("tbody");
          h1.appendChild(el("th", { text: "DIV", rowspan: 2, "class": "l" })); h1.appendChild(el("th", { text: "SUB DIV", rowspan: 2, "class": "l" }));
          h1.appendChild(el("th", { text: "TD DONE", rowspan: 2, "class": "pts-y" }));
          h1.appendChild(el("th", { text: "LOT AGEING", colspan: data.lot_b.length, "class": "band" }));
          data.lot_b.forEach(function (x) { h2.appendChild(el("th", { text: x.t, "class": BK[x.k] })); });
          h1.appendChild(el("th", { text: "TOTAL NO OF CNTS", rowspan: 2 }));
          t.appendChild(el("thead", {}, [h1, h2]));
          sg.rows.forEach(function (r) {
            var tr = el("tr", { "class": r.lvl === "total" ? "tot" : (r.first ? "dv" : "") });
            tr.appendChild(el("td", { "class": "l", text: r.lvl === "total" ? "Total" : (r.first ? r.div : "") }));
            tr.appendChild(el("td", { "class": "l", text: r.sub }));
            tr.appendChild(cell(r.td));
            data.lot_b.forEach(function (x) { tr.appendChild(cell(r[x.k], BK[x.k])); });
            tr.appendChild(cell(r.n));
            b.appendChild(tr);
          });
          if (sg.rows.length < 2) b.appendChild(el("tr", {}, el("td", { colspan: 7, "class": "l z", text: "No pending presentations." })));
          t.appendChild(b); box.appendChild(el("div", { "class": "pts-wrap" }, [t])); lotSec.appendChild(box);
        });
      }
      function drawProc() {
        var hide = el("input", { type: "checkbox" }); hide.checked = !!st.hide;
        hide.addEventListener("click", function (ev) { ev.stopPropagation(); });
        hide.addEventListener("change", function () { st.hide = hide.checked; save(); drawProc(); });
        var hl = el("label", { title: "Leave out the routing steps with no pending PPT" }, [hide, "Hide empty steps"]);
        hl.addEventListener("click", function (ev) { ev.stopPropagation(); });
        head(procSec, "Process Ageing Wise Summary", [hl]);
        data.proc.forEach(function (sg) {
          var box = el("div", { "class": "pts-seg" }, [el("div", { "class": "pts-segh", html: M.esc(sg.t) + " <span>· " + n(sg.n) + " PENDING</span>" })]);
          var t = el("table", { "class": "pts-tbl" }), h1 = el("tr"), h2 = el("tr"), b = el("tbody");
          h1.appendChild(el("th", { text: "DIV", rowspan: 2, "class": "l" })); h1.appendChild(el("th", { text: "CRNT_WIP", rowspan: 2, "class": "l" }));
          h1.appendChild(el("th", { text: "TOTAL NO PO CNT'S", rowspan: 2 }));
          h1.appendChild(el("th", { text: "PROCESS OVER AGEING LOT", colspan: data.proc_b.length, "class": "band" }));
          data.proc_b.forEach(function (x) { h2.appendChild(el("th", { text: x.t, "class": BK[x.k] })); });
          t.appendChild(el("thead", {}, [h1, h2]));
          var shown = {};
          sg.rows.forEach(function (r) {
            if (st.hide && r.lvl !== "total" && !r.n) return;
            var firstOfDiv = r.lvl !== "total" && !shown[r.div]; if (r.lvl !== "total") shown[r.div] = 1;
            var tr = el("tr", { "class": r.lvl === "total" ? "tot" : (firstOfDiv ? "dv" : "") });
            tr.appendChild(el("td", { "class": "l", text: r.lvl === "total" ? "Total" : (firstOfDiv ? r.div : "") }));
            tr.appendChild(el("td", { "class": "l", text: r.step }));
            tr.appendChild(cell(r.n));
            data.proc_b.forEach(function (x) { tr.appendChild(cell(r[x.k], BK[x.k])); });
            b.appendChild(tr);
          });
          if (sg.rows.length < 2) b.appendChild(el("tr", {}, el("td", { colspan: 6, "class": "l z", text: "No pending presentations." })));
          t.appendChild(b); box.appendChild(el("div", { "class": "pts-wrap" }, [t])); procSec.appendChild(box);
        });
      }
      function draw() {
        FL.forEach(function (x) {
          var s = sel[x[0]]; M.clear(s); s.appendChild(el("option", { value: "", text: "All" }));
          (data.options[x[0]] || []).forEach(function (o) { s.appendChild(el("option", { value: o, text: o })); }); s.value = st[x[0]] || "";
        });
        asof.textContent = "Data as of " + data.loaded + " IST (daily SRM snapshot)";
        drawLot(); drawProc();
        note.innerHTML = "<b>Pending PPTs</b> = vendor (PRES-) and app (APP-) presentations still on the 14-step routing, from the buying portal's PPT -> PO Routing (buying.v2retail.net/ppt-routing). " +
          "<b>APPS</b> = KIDS / LADIES / MENS, <b>GM</b> = every other division, as the portal splits them. " +
          "<b>LOT AGEING</b> = days since the PPT was received; <b>PROCESS AGEING</b> = days since its last routing step was done - the portal's first bucket \"Days 04 TO 10\" counts everything up to 10 days, and so does this report. " +
          "<b>TD DONE</b> = pending PPTs whose last step was done on the load day or the day before (the copy is taken at 07:00 IST, before the day's work). " +
          "Data: daily SRM snapshot (PULSE.V_MST_VENDOR_PPT), so counts can differ a little from the live portal.";
      }
      function load(fresh) {
        save();
        return M.get(API + "?" + qs() + (fresh ? "&refresh=1" : "")).then(function (d) { if (!ctx.alive()) return; data = d; draw(); })
          .catch(function (e) { note.textContent = "Could not load the report: " + (e && e.message || e); });
      }
      note.textContent = "Loading…";
      return load();
    }
  });
})();
