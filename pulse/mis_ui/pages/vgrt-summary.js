// VENDOR GRT SUMMARY REPORT (22-Dec-2026, Pinku: "create dashboard, summary report, detailed report inside vender grt under po comt")
// - PO COMT > VENDOR GRT. The Kolkata DC and Shed-C DC vendor GRT registers (CLA team Excel; filter DC) in three tables:
//   DIV WISE SUMMARY            DIV > SUB DIV: dispatch pending / dispatch done GRT lines, box, qty, value, total
//   PENDING AGEING WISE SUMMARY DIV > SUB DIV: pending lines by days since handover to CLA, pending value, max days
//   VENDOR WISE PENDING SUMMARY vendor: city, oldest handover, lines, GRT box / qty / value, ageing buckets, max days
// Filters DIV / CITY / REASON GROUP; Excel (one sheet per table). Server pulse/modules/mis_vgrt_dashboard.py
// (GET /api/v1/mis/vgrt-summary, /xlsx). Shown inside its report page (?embed=1). Own class prefix vgs-.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/vgrt-summary";
  var FL = [["dc", "DC"], ["div", "DIV"], ["city", "CITY"], ["reason", "REASON GROUP"]];
  var BK = { a07: "vgs-g", a15: "vgs-y", a30: "vgs-o", agt30: "vgs-r" };

  function css() {
    if (document.getElementById("vgs-css")) return;
    var s = document.createElement("style"); s.id = "vgs-css";
    s.textContent = [
      ".vgs{display:flex;flex-direction:column;gap:10px;font-family:Calibri,'Segoe UI',sans-serif}",
      ".vgs-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--surface,#fff);border:1px solid var(--border,#dde3ea);border-radius:10px;padding:8px 10px}",
      ".vgs-bar label{display:flex;gap:6px;align-items:center;font-size:12px;font-weight:700;color:#1F3864}",
      ".vgs-bar select{min-width:110px;padding:4px 6px;border:1px solid #9aa4b2;border-radius:4px;background:#fff;font:inherit;font-weight:400}",
      ".vgs-bar .sp{flex:1}.vgs-bar .asof{font-size:12px;color:var(--text-2,#5c6778)}",
      ".vgs-sec{background:#fff;border:1px solid #dde3ea;border-radius:10px;overflow:hidden}",
      ".vgs-sec>summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:10px;padding:10px 14px;font-size:15px;font-weight:700;color:#1F3864}",
      ".vgs-sec>summary::-webkit-details-marker{display:none}.vgs-sec>summary .c{font-size:12px;font-weight:400;color:#2563EB}",
      ".vgs-sec>summary .ch{margin-left:auto;transition:transform .15s}.vgs-sec[open]>summary .ch{transform:rotate(180deg)}",
      ".vgs-wrap{overflow:auto;margin:0 14px 12px;border:1px solid #000}",
      ".vgs-tbl{border-collapse:collapse;width:100%;font-size:12px;white-space:nowrap}",
      ".vgs-tbl th,.vgs-tbl td{border:1px solid #000;padding:3px 8px}",
      ".vgs-tbl thead th{background:#DDEBF7;color:#000;font-weight:700;text-align:center}",
      ".vgs-tbl thead th.l{text-align:left}.vgs-tbl thead th.band{background:#FCE4D6;color:#C00000}.vgs-tbl thead th.bandg{background:#E2EFDA;color:#047857}",
      ".vgs-tbl thead th.vgs-g{background:#E2EFDA;color:#047857}.vgs-tbl thead th.vgs-y{background:#FFF2CC;color:#B45309}",
      ".vgs-tbl thead th.vgs-o{background:#FCE4D6;color:#C2410C}.vgs-tbl thead th.vgs-r{background:#F8CBAD;color:#C00000}",
      ".vgs-tbl td{text-align:center;font-variant-numeric:tabular-nums}.vgs-tbl td.l{text-align:left}",
      ".vgs-tbl td.vgs-g{color:#047857}.vgs-tbl td.vgs-y{color:#B45309}.vgs-tbl td.vgs-o{color:#C2410C;font-weight:700}.vgs-tbl td.vgs-r{color:#C00000;font-weight:700}",
      ".vgs-tbl tr.tot td{background:#FFF2CC;font-weight:700}.vgs-tbl td.z{color:#b6bdc7}",
      ".vgs-tbl tr.dv td{border-top:2px solid #000}.vgs-tbl tbody tr:hover td{background:#F1F4F8}",
      ".vgs-note{font-size:12px;color:#5c6778;line-height:1.5}.vgs-note b{color:#1F3864}"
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
  function n(v) { return v ? Number(v).toLocaleString("en-IN", { maximumFractionDigits: 0 }) : "—"; }
  function dt(v) { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(v || ""); return m ? m[3] + "-" + m[2] + "-" + m[1] : (v || ""); }

  M.page("vgrt-summary", {
    render: function (ctx) {
      css();
      var st = { div: "", city: "", reason: "" }, saved = M.store && M.store.get("vgrtsum1.state");
      if (saved && typeof saved === "object") Object.keys(st).forEach(function (k) { if (typeof saved[k] === typeof st[k]) st[k] = saved[k]; });
      FL.forEach(function (x) { var v = M.qs && M.qs(x[0]); if (v) st[x[0]] = v; });
      M.setHeader({ title: "VENDOR GRT SUMMARY REPORT", sub: "Kolkata DC and Shed-C DC vendor GRT registers: dispatch pending vs dispatch done by DIV, pending ageing (days since handover to CLA) and vendor wise pending GRT.",
        actions: [], tiles: [], crumbs: [{ label: "PO COMT › VENDOR GRT", href: "/" }, { label: "VENDOR GRT SUMMARY REPORT", href: "/mis/vgrt-summary" }] });
      var data = null, bar = el("div", { "class": "vgs-bar" }), sel = {};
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
      var divSec = el("details", { "class": "vgs-sec", open: "open" }), ageSec = el("details", { "class": "vgs-sec", open: "open" }),
        venSec = el("details", { "class": "vgs-sec", open: "open" }), note = el("div", { "class": "vgs-note" });
      ctx.main.appendChild(el("div", { "class": "vgs" }, [bar, divSec, ageSec, venSec, note]));

      function qs() { return FL.map(function (x) { return x[0] + "=" + encodeURIComponent(st[x[0]] || ""); }).join("&"); }
      function save() { if (M.store) M.store.set("vgrtsum1.state", st); }
      function head(sec, title, count) {
        M.clear(sec);
        sec.appendChild(el("summary", {}, [el("span", { text: title }), el("span", { "class": "c", text: count }), el("span", { "class": "ch", text: "⌃" })]));
      }
      function cell(v, cls) { return el("td", { text: n(v), "class": (v ? "" : "z ") + (cls || "") }); }
      function table(heads, rows, empty, cols) {
        var t = el("table", { "class": "vgs-tbl" }), h1 = el("tr"), h2 = el("tr"), b = el("tbody");
        heads.forEach(function (h) {
          if (!h.sub) { h1.appendChild(el("th", { text: h.t, rowspan: 2, "class": h.cls || "" })); return; }
          h1.appendChild(el("th", { text: h.t, colspan: h.sub.length, "class": h.cls || "band" }));
          h.sub.forEach(function (s) { h2.appendChild(el("th", { text: s.t, "class": s.cls || "" })); });
        });
        t.appendChild(el("thead", {}, [h1, h2]));
        rows.forEach(function (r) { b.appendChild(r); });
        if (!rows.length || (rows.length === 1 && empty)) b.appendChild(el("tr", {}, el("td", { colspan: cols, "class": "l z", text: empty || "No GRT lines." })));
        t.appendChild(b);
        return el("div", { "class": "vgs-wrap" }, [t]);
      }
      var Q = [{ t: "LINES" }, { t: "GRT BOX" }, { t: "GRT QTY" }, { t: "GRT VALUE" }];

      function drawDiv() {
        head(divSec, "Div Wise Summary", n(data.pending) + " pending · " + n(data.done) + " dispatched");
        var rows = data.div.map(function (r) {
          var tr = el("tr", { "class": r.lvl === "total" ? "tot" : (r.first ? "dv" : "") });
          tr.appendChild(el("td", { "class": "l", text: r.lvl === "total" ? "Total" : (r.first ? r.div : "") }));
          tr.appendChild(el("td", { "class": "l", text: r.sub }));
          [r.p, r.d].forEach(function (x, i) { [x.n, x.box, x.qty, x.val].forEach(function (v) { tr.appendChild(cell(v, i === 0 && v ? "vgs-o" : "")); }); });
          tr.appendChild(cell(r.t.n)); tr.appendChild(cell(r.t.val));
          return tr;
        });
        divSec.appendChild(table([{ t: "DIV", cls: "l" }, { t: "SUB DIV", cls: "l" }, { t: "DISPATCH PENDING", sub: Q }, { t: "DISPATCH DONE", sub: Q, cls: "bandg" },
          { t: "TOTAL", sub: [{ t: "LINES" }, { t: "GRT VALUE" }], cls: "" }], rows, "No GRT lines.", 12));
      }
      function drawAge() {
        head(ageSec, "Pending Ageing Wise Summary", n(data.pending) + " pending · days since handover to CLA");
        var rows = data.age.map(function (r) {
          var tr = el("tr", { "class": r.lvl === "total" ? "tot" : (r.first ? "dv" : "") });
          tr.appendChild(el("td", { "class": "l", text: r.lvl === "total" ? "Total" : (r.first ? r.div : "") }));
          tr.appendChild(el("td", { "class": "l", text: r.sub }));
          tr.appendChild(cell(r.n));
          data.age_b.forEach(function (b) { tr.appendChild(cell(r[b.k], BK[b.k])); });
          tr.appendChild(cell(r.val)); tr.appendChild(cell(r.max));
          return tr;
        });
        ageSec.appendChild(table([{ t: "DIV", cls: "l" }, { t: "SUB DIV", cls: "l" }, { t: "PENDING LINES" },
          { t: "DAYS SINCE HANDOVER TO CLA", sub: data.age_b.map(function (b) { return { t: b.t, cls: BK[b.k] }; }) },
          { t: "PENDING GRT VALUE" }, { t: "MAX DAYS PENDING" }], rows, "No pending GRT.", 9));
      }
      function drawVen() {
        head(venSec, "Vendor Wise Pending Summary", n(data.vendor.length - 1) + " vendors with pending GRT");
        var rows = data.vendor.map(function (r) {
          var tr = el("tr", { "class": r.lvl === "total" ? "tot" : "" });
          tr.appendChild(el("td", { "class": "l", text: r.vc }));
          tr.appendChild(el("td", { "class": "l", text: r.vn }));
          tr.appendChild(el("td", { "class": "l", text: r.city }));
          tr.appendChild(el("td", { text: dt(r.oldest) }));
          [r.n, r.box, r.qty, r.val].forEach(function (v) { tr.appendChild(cell(v)); });
          data.age_b.forEach(function (b) { tr.appendChild(cell(r[b.k], BK[b.k])); });
          tr.appendChild(cell(r.max, r.max > 30 ? "vgs-r" : r.max > 15 ? "vgs-o" : ""));
          return tr;
        });
        venSec.appendChild(table([{ t: "VND CD", cls: "l" }, { t: "VND NAME", cls: "l" }, { t: "CITY", cls: "l" }, { t: "OLDEST HANDOVER" },
          { t: "PENDING GRT", sub: Q }, { t: "DAYS SINCE HANDOVER TO CLA", sub: data.age_b.map(function (b) { return { t: b.t, cls: BK[b.k] }; }) },
          { t: "MAX DAYS PENDING" }], rows, "No pending GRT.", 13));
      }
      function draw() {
        FL.forEach(function (x) {
          var s = sel[x[0]]; M.clear(s); s.appendChild(el("option", { value: "", text: "All" }));
          (data.options[x[0]] || []).forEach(function (o) { s.appendChild(el("option", { value: o, text: o })); }); s.value = st[x[0]] || "";
        });
        asof.textContent = "File saved " + (data.saved || "-") + " IST · copied " + (data.loaded || "-") + " IST";
        drawDiv(); drawAge(); drawVen();
        note.innerHTML = "<b>Data</b>: the vendor GRT registers kept by the DC CLA teams (Kolkata DC: KOLKATA DC VENDOR GRT REPORT Excel; Shed-C DC: VENDOR GRT DISP PENDING-&lt;month&gt; Excel; sheets dispatch pending / dispatch done), " +
          "copied to Snowflake at 10:00 and 18:30 IST - changes saved in the Excel show here after the next copy. One line = one GRT line of the sheet. " +
          "<b>DAYS SINCE HANDOVER TO CLA</b> = today minus HANDOVER DT. <b>REASON GROUP</b> = the GRT REASON text grouped by its first keyword (wrong / different article, colour, damage, ...).";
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
