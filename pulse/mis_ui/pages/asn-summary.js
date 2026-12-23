// ASN DAILY SUMMARY REPORT (16-Dec-2026, Pinku: "create summary report also" + a screenshot of the SRM portal's ASN Daily Report)
// - PO COMT > ASN. The portal's report in the V2Pulse Excel look: views Division / Sub-Division / User, ASN DONE and the WITHOUT
// BC / QC / STD CARTON / GREY KIMBLE / HU columns for the day (or FROM..TO) and MTD, filters PO TYPE (BULK first) / RDC / DIV,
// Excel download. Server pulse/modules/mis_asn_summary.py (GET /api/v1/mis/asn-summary, /xlsx). Shown inside its report page.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/asn-summary";
  var VIEWS = [["division", "Division"], ["subdivision", "Sub-Division"], ["user", "User"]];
  var FL = [["po_type", "PO TYPE"], ["rdc", "RDC"], ["div", "DIV"]];
  var DEF = { view: "division", po_type: "BULK", rdc: "", div: "", frm: "", to: "" };

  function css() {
    if (document.getElementById("asns-css")) return;
    var s = document.createElement("style"); s.id = "asns-css";
    s.textContent = [
      ".asns{display:flex;flex-direction:column;gap:10px;font-family:Calibri,'Segoe UI',sans-serif}",
      ".asns-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--surface,#fff);border:1px solid var(--border,#dde3ea);border-radius:10px;padding:8px 10px}",
      ".asns-bar label{display:flex;gap:6px;align-items:center;font-size:12px;font-weight:700;color:#1F3864}",
      ".asns-bar select,.asns-bar input{padding:4px 6px;border:1px solid #9aa4b2;border-radius:4px;background:#fff;font:inherit;font-weight:400}",
      ".asns-bar select{min-width:110px}.asns-bar .sp{flex:1}.asns-bar .asof{font-size:12px;color:var(--text-2,#5c6778)}",
      ".asns-seg{display:inline-flex;border:1px solid #9aa4b2;border-radius:6px;overflow:hidden}",
      ".asns-seg button{border:0;background:#fff;padding:4px 12px;font:inherit;font-size:12px;cursor:pointer;color:#1F3864}",
      ".asns-seg button+button{border-left:1px solid #9aa4b2}.asns-seg button.on{background:#1F3864;color:#fff;font-weight:700}",
      ".asns-cap{font-size:12px;color:#1F3864;font-weight:700}.asns-cap span{font-weight:400;color:#5c6778;margin-left:12px}",
      ".asns-wrap{overflow:auto;max-height:calc(100vh - 210px);border:1px solid #000;background:#fff}",
      ".asns-tbl{border-collapse:separate;border-spacing:0;font-size:11px;white-space:nowrap}",
      ".asns-tbl th,.asns-tbl td{border-right:1px solid #000;border-bottom:1px solid #000;padding:2px 6px}",
      ".asns-tbl thead th{background:#DDEBF7;color:#000;font-weight:700;text-align:center;position:sticky;z-index:2}",
      ".asns-tbl thead tr:nth-child(1) th{top:0}.asns-tbl thead tr:nth-child(2) th{top:19px}.asns-tbl thead tr:nth-child(3) th{top:38px}",
      ".asns-tbl thead th.y{background:#FFFF00}",
      ".asns-tbl td{text-align:right;font-variant-numeric:tabular-nums;background:#fff}",
      ".asns-tbl td.asl{text-align:left;position:sticky;z-index:1}.asns-tbl th.asl{position:sticky;z-index:3;left:0}",
      ".asns-tbl tr.asr-total td{background:#FCE4D6;font-weight:700}.asns-tbl tr.asr-seg td{background:#E2EFDA;font-weight:700}",
      ".asns-tbl tr.asr-div td{background:#F2F2F2;font-weight:700}.asns-tbl tr.asr-sub td.asl2{padding-left:14px;color:#1F3864}",
      ".asns-tbl tbody tr:hover td{background:#FFF2CC}",
      ".asns-tbl td.asz{color:#9aa4b2}",
      ".asns-note{font-size:12px;color:#5c6778;line-height:1.5}.asns-note b{color:#1F3864}"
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
  function lakh(v) { return "₹" + (Number(v || 0) / 1e5).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + "L"; }
  function pct(v) { return v === null || v === undefined ? "-" : Number(v).toFixed(1) + "%"; }
  function dm(iso) { var d = new Date(iso + "T00:00:00"); return d.getDate() + "-" + d.toLocaleString("en-GB", { month: "short" }); }

  M.page("asn-summary", {
    render: function (ctx) {
      css();
      var st = Object.assign({}, DEF), saved = M.store && M.store.get("asnsum1.state");
      if (saved && typeof saved === "object") ["view", "po_type", "rdc", "div"].forEach(function (k) { if (typeof saved[k] === "string") st[k] = saved[k]; });
      ["view", "po_type", "rdc", "div", "frm", "to"].forEach(function (k) { var v = M.qs && M.qs(k); if (v) st[k] = v; });
      M.setHeader({ title: "ASN DAILY SUMMARY REPORT", sub: "SRM buying portal ASNs approved per day and month to date - by division, sub division or user - with the QC checklist failures (without BC / QC / standard carton / grey kimble) and the ASNs without an SAP packing list (HU).",
        actions: [], tiles: [], crumbs: [{ label: "PO COMT › ASN", href: "/" }, { label: "ASN DAILY SUMMARY REPORT", href: "/mis/asn-summary" }] });
      var data = null, bar = el("div", { "class": "asns-bar" });
      var seg = el("div", { "class": "asns-seg", role: "group", "aria-label": "View" });
      VIEWS.forEach(function (v) {
        var b = el("button", { type: "button", text: v[1], "data-v": v[0] });
        b.addEventListener("click", function () { st.view = v[0]; load(); });
        seg.appendChild(b);
      });
      bar.appendChild(seg);
      var sel = {};
      FL.forEach(function (x) {
        var s = el("select", { "aria-label": x[1] }); sel[x[0]] = s;
        s.addEventListener("change", function () { st[x[0]] = s.value; load(); });
        bar.appendChild(el("label", {}, [x[1], s]));
      });
      var frm = el("input", { type: "date", "aria-label": "From" }), to = el("input", { type: "date", "aria-label": "To" });
      frm.addEventListener("change", function () { st.frm = frm.value; if (st.to && st.frm > st.to) st.to = st.frm; load(); });
      to.addEventListener("change", function () { st.to = to.value; if (st.frm && st.frm > st.to) st.frm = st.to; load(); });
      bar.appendChild(el("label", {}, ["FROM", frm])); bar.appendChild(el("label", {}, ["TO", to]));
      var reset = el("button", { type: "button", "class": "btn sm", text: "✕ Reset" });
      var refresh = el("button", { type: "button", "class": "btn sm", text: "↻ Refresh" });
      var xl = el("button", { type: "button", "class": "btn sm primary", text: "⤓ Excel" });
      var asof = el("span", { "class": "asof" });
      reset.addEventListener("click", function () { st = Object.assign({}, DEF, { view: st.view }); load(); });
      refresh.addEventListener("click", function () { load(true); });
      xl.addEventListener("click", function () { window.location.href = API + "/xlsx?" + qs(); });
      [el("span", { "class": "sp" }), asof, reset, refresh, xl].forEach(function (x) { bar.appendChild(x); });
      var cap = el("div", { "class": "asns-cap" }), wrap = el("div", { "class": "asns-wrap" }), note = el("div", { "class": "asns-note" });
      ctx.main.appendChild(el("div", { "class": "asns" }, [bar, cap, wrap, note]));

      function qs() {
        return ["view", "po_type", "rdc", "div", "frm", "to"].map(function (k) { return k + "=" + encodeURIComponent(st[k] || ""); }).join("&");
      }
      function th(text, attrs) { return el("th", Object.assign({ text: text }, attrs || {})); }
      function td(text, cls) { return el("td", { text: text, "class": cls || "" }); }
      function cells(c, ms) {   // one band's cells for a window; "-" for an empty WITHOUT column, as the portal shows
        return ms.map(function (m) {
          if (m === "n") return td(c.n ? n(c.n) : (c.zero ? "0" : "-"), c.n ? "" : "asz");
          if (m === "q") return td(c.n ? n(c.q) : (c.zero ? "0" : "-"), c.n ? "" : "asz");
          if (m === "v") return td(c.n ? lakh(c.v) : (c.zero ? "₹0" : "-"), c.n ? "" : "asz");
          if (m === "pn") return td(c.n ? pct(c.pn) : (c.pn === null || c.pn === undefined ? "-" : "0.0%"), c.n ? "" : "asz");
          return td(c.n ? pct(c.pq) : (c.pq === null || c.pq === undefined ? "-" : "0.0%"), c.n ? "" : "asz");
        });
      }
      function draw() {
        var d = data, isUser = d.view === "user", isSub = d.view === "subdivision";
        Array.prototype.forEach.call(seg.children, function (b) { b.classList.toggle("on", b.getAttribute("data-v") === d.view); });
        FL.forEach(function (x) {
          var s = sel[x[0]]; M.clear(s); s.appendChild(el("option", { value: "", text: "All" }));
          (d.options[x[0]] || []).forEach(function (o) { s.appendChild(el("option", { value: o, text: o })); }); s.value = st[x[0]] || "";
        });
        frm.value = d.from; to.value = d.to; if (d.last) { frm.max = d.last; to.max = d.last; }
        asof.textContent = "Data as of " + d.loaded + " IST (nightly load)";
        var per = d.from === d.to ? "Daily (" + dm(d.to) + ")" : "Period (" + dm(d.from) + " to " + dm(d.to) + ")";
        var mtd = "MTD (" + dm(d.mtd_from) + " to " + dm(d.to) + ")";
        var act = FL.filter(function (x) { return st[x[0]]; }).map(function (x) { return x[1] + ": " + st[x[0]]; });
        M.clear(cap);
        cap.appendChild(document.createTextNode("ASN Daily Summary Report"));
        [["View", VIEWS.filter(function (v) { return v[0] === d.view; })[0][1]], ["Date", d.from === d.to ? dm(d.to) : dm(d.from) + " to " + dm(d.to)],
         ["Filters", act.length ? act.join(" · ") : "none"]].forEach(function (x) { cap.appendChild(el("span", { html: "<b>" + x[0] + ":</b> " + M.esc(x[1]) })); });
        var t = el("table", { "class": "asns-tbl" }), h1 = el("tr"), h2 = el("tr"), h3 = el("tr"), body = el("tbody");
        var lead = isUser ? ["USER"] : ["SEGMENT", "DIVISION"].concat(isSub ? ["SUB DIVISION"] : []);
        lead.forEach(function (x) { h1.appendChild(th(x, { rowspan: 3, "class": "asl" })); });
        var bands = isUser ? d.actions.map(function (a) { return { t: a.t, k: a.k, ms: ["n", "q"], h: ["ASN", "QTY"] }; })
          : [{ t: "ASN DONE", k: "done", ms: ["n", "q", "v"], h: ["ASN", "QTY", "VAL"], y: true }].concat(d.checks.map(function (c) {
            return { t: c.t, k: c.k, ms: ["n", "q", "v"], h: ["ASN", "QTY", "VAL"] }; }), [{ t: "WITHOUT HU", k: "hu", ms: ["n", "pn", "q", "pq"], h: ["ASN", "ASN %", "QTY", "QTY %"] }]);
        bands.forEach(function (b) {
          h1.appendChild(th(b.t, { colspan: 2 * b.ms.length, "class": b.y ? "y" : "" }));
          [per, mtd].forEach(function (w) {
            h2.appendChild(th(w, { colspan: b.ms.length }));
            b.h.forEach(function (x) { h3.appendChild(th(x)); });
          });
        });
        t.appendChild(el("thead", {}, [h1, h2, h3]));
        var lines = isUser ? d.users : d.rows;
        lines.forEach(function (r, i) {
          var cls = isUser ? (i === 0 ? "asr-total" : "") : r.lvl === "total" ? "asr-total" : r.lvl === "seg" ? "asr-seg" : r.lvl === "div" && isSub ? "asr-div" : r.lvl === "sub" ? "asr-sub" : "";
          var tr = el("tr", { "class": cls });
          if (isUser) tr.appendChild(td(r.k, "asl"));
          else {
            tr.appendChild(td(r.lvl === "seg" ? r.seg : r.lvl === "total" ? "-" : r.seg, "asl"));
            tr.appendChild(td(r.lvl === "seg" ? "" : r.div, "asl"));
            if (isSub) tr.appendChild(td(r.lvl === "sub" ? r.sub : "", "asl asl2"));
          }
          bands.forEach(function (b) {
            ["P", "M"].forEach(function (w) {
              var c = Object.assign({}, r[w][b.k]); c.zero = !isUser && b.k === "done";
              cells(c, b.ms).forEach(function (x) { tr.appendChild(x); });
            });
          });
          body.appendChild(tr);
        });
        if (!lines.length) body.appendChild(el("tr", {}, el("td", { colspan: 99, "class": "asl", text: "No ASN actions in this window." })));
        t.appendChild(body);
        M.clear(wrap); wrap.appendChild(t);
        // sticky lead columns: left offsets from the rendered widths
        var left = 0;
        Array.prototype.forEach.call(h1.querySelectorAll("th.asl"), function (x, j) {
          x.style.left = left + "px";
          Array.prototype.forEach.call(body.rows, function (row) { var c = row.cells[j]; if (c && c.classList.contains("asl")) c.style.left = left + "px"; });
          left += x.getBoundingClientRect().width;
        });
        note.innerHTML = isUser
          ? "<b>User view</b> shows who actioned ASNs - approved, rejected, put on hold or resolved a hold. It counts the action, not the ASN's current status (an ASN approved and later rejected counts once for each person). Staff actions only; vendor submissions and automated status changes are left out. QTY = the ASN's dispatch qty.<br>"
          : "<b>ASN DONE</b> = ASNs approved in the window (approval date, IST); QTY = dispatch qty, VAL = bill value in Rs lakh. <b>WITHOUT</b> columns = the ASNs in ASN DONE whose QC checklist has that item marked failed: BC = Barcode, QC = PP / Sealer Sample, STD CARTON = Standard Carton, GREY KIMBLE = Kimble Colour. <b>WITHOUT HU</b> = ASNs whose packing list was not made through SAP (vendor uploaded it, or none), with their share of ASN DONE.<br>";
        note.innerHTML += "The period is FROM..TO (Daily when one day); MTD runs from the 1st of TO's month to TO. Opens on PO TYPE = BULK, as the SRM portal. " +
          "Data: SRM buying portal (BRONZE.SRM_ASN_HEADER / SRM_ASN_CHECKLIST / SRM_ASN_ACTION), loaded nightly - the latest day is " + (d.last ? dm(d.last) : "yesterday") + ", archived ASNs left out; today's actions show in the SRM portal first.";
      }
      function load(fresh) {
        if (M.store) M.store.set("asnsum1.state", { view: st.view, po_type: st.po_type, rdc: st.rdc, div: st.div });
        return M.get(API + "?" + qs() + (fresh ? "&refresh=1" : "")).then(function (d) { if (!ctx.alive()) return; data = d; draw(); })
          .catch(function (e) { note.textContent = "Could not load the report: " + (e && e.message || e); });
      }
      note.textContent = "Loading…";
      return load();
    }
  });
})();
