// PP SAMPLE SUMMARY REPORT (16-Dec-2026, Pinku: "kindly create 2 report and 1 dashboard pp samples on v2pulse ... same like asn")
// - PO COMT > PP. The ASN DAILY SUMMARY REPORT's look for the SRM portal's PP Sample Approval: views Division / Sub-Division /
// Vendor; PO / ART / QTY in each portal tab now (NOT SENT, RECEIVED BY V2, APPROVED, REJECTED, ON HOLD, DRAFTS, NOT SENT PAST GRC)
// and the POs received / approved / rejected for the day (or FROM..TO) and MTD; filters PO TYPE / DIV / CITY ZONE; Excel.
// Server pulse/modules/mis_pp_summary.py (GET /api/v1/mis/pp-summary, /xlsx). Shown inside its report page (?embed=1).
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/pp-summary";
  var VIEWS = [["division", "Division"], ["subdivision", "Sub-Division"], ["vendor", "Vendor"]];
  var FL = [["po_type", "PO TYPE"], ["div", "DIV"], ["zone", "CITY ZONE"]];
  var DEF = { view: "division", po_type: "", div: "", zone: "", frm: "", to: "" };
  var YEL = { N: 1, R: 1, P: 1 };

  function css() {
    if (document.getElementById("pps-css")) return;
    var s = document.createElement("style"); s.id = "pps-css";
    s.textContent = [
      ".pps{display:flex;flex-direction:column;gap:10px;font-family:Calibri,'Segoe UI',sans-serif}",
      ".pps-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--surface,#fff);border:1px solid var(--border,#dde3ea);border-radius:10px;padding:8px 10px}",
      ".pps-bar label{display:flex;gap:6px;align-items:center;font-size:12px;font-weight:700;color:#1F3864}",
      ".pps-bar select,.pps-bar input{padding:4px 6px;border:1px solid #9aa4b2;border-radius:4px;background:#fff;font:inherit;font-weight:400}",
      ".pps-bar select{min-width:110px}.pps-bar .sp{flex:1}.pps-bar .asof{font-size:12px;color:var(--text-2,#5c6778)}",
      ".pps-seg{display:inline-flex;border:1px solid #9aa4b2;border-radius:6px;overflow:hidden}",
      ".pps-seg button{border:0;background:#fff;padding:4px 12px;font:inherit;font-size:12px;cursor:pointer;color:#1F3864}",
      ".pps-seg button+button{border-left:1px solid #9aa4b2}.pps-seg button.on{background:#1F3864;color:#fff;font-weight:700}",
      ".pps-cap{font-size:12px;color:#1F3864;font-weight:700}.pps-cap span{font-weight:400;color:#5c6778;margin-left:12px}",
      ".pps-wrap{overflow:auto;max-height:calc(100vh - 210px);border:1px solid #000;background:#fff}",
      ".pps-tbl{border-collapse:separate;border-spacing:0;font-size:11px;white-space:nowrap}",
      ".pps-tbl th,.pps-tbl td{border-right:1px solid #000;border-bottom:1px solid #000;padding:2px 6px}",
      ".pps-tbl thead th{background:#DDEBF7;color:#000;font-weight:700;text-align:center;position:sticky;z-index:2}",
      ".pps-tbl thead tr:nth-child(1) th{top:0}.pps-tbl thead tr:nth-child(2) th{top:19px}",
      ".pps-tbl thead th.ppy{background:#FFFF00}",
      ".pps-tbl td{text-align:right;font-variant-numeric:tabular-nums;background:#fff}",
      ".pps-tbl td.ppl{text-align:left;position:sticky;z-index:1;max-width:260px;overflow:hidden;text-overflow:ellipsis}.pps-tbl th.ppl{position:sticky;z-index:3}",
      ".pps-tbl tr.ppr-total td{background:#FCE4D6;font-weight:700}.pps-tbl tr.ppr-seg td{background:#E2EFDA;font-weight:700}",
      ".pps-tbl tr.ppr-div td{background:#F2F2F2;font-weight:700}.pps-tbl tr.ppr-sub td.ppl2{padding-left:14px;color:#1F3864}",
      ".pps-tbl tbody tr:hover td{background:#FFF2CC}",
      ".pps-tbl td.ppz{color:#9aa4b2}.pps-tbl td.ppbad{color:#C00000;font-weight:700}",
      ".pps-note{font-size:12px;color:#5c6778;line-height:1.5}.pps-note b{color:#1F3864}"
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
  function dm(iso) { var d = new Date(iso + "T00:00:00"); return d.getDate() + "-" + d.toLocaleString("en-GB", { month: "short" }); }

  M.page("pp-summary", {
    render: function (ctx) {
      css();
      var st = Object.assign({}, DEF), saved = M.store && M.store.get("ppsum1.state");
      if (saved && typeof saved === "object") ["view", "po_type", "div", "zone"].forEach(function (k) { if (typeof saved[k] === "string") st[k] = saved[k]; });
      ["view", "po_type", "div", "zone", "frm", "to"].forEach(function (k) { var v = M.qs && M.qs(k); if (v) st[k] = v; });
      M.setHeader({ title: "PP SAMPLE SUMMARY REPORT", sub: "SRM portal PP Sample Approval by division, sub division or vendor: POs / articles / qty in each portal tab now, not-sent POs past their GRC date, and PP received / approved / rejected for the day and month to date.",
        actions: [], tiles: [], crumbs: [{ label: "PO COMT › PP", href: "/" }, { label: "PP SAMPLE SUMMARY REPORT", href: "/mis/pp-summary" }] });
      var data = null, bar = el("div", { "class": "pps-bar" });
      var seg = el("div", { "class": "pps-seg", role: "group", "aria-label": "View" });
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
      var cap = el("div", { "class": "pps-cap" }), wrap = el("div", { "class": "pps-wrap" }), note = el("div", { "class": "pps-note" });
      ctx.main.appendChild(el("div", { "class": "pps" }, [bar, cap, wrap, note]));

      function qs() {
        return ["view", "po_type", "div", "zone", "frm", "to"].map(function (k) { return k + "=" + encodeURIComponent(st[k] || ""); }).join("&");
      }
      function th(text, attrs) { return el("th", Object.assign({ text: text }, attrs || {})); }
      function td(v, cls) { return el("td", { text: v ? n(v) : "-", "class": (v ? "" : "ppz ") + (cls || "") }); }
      function draw() {
        var d = data, isSub = d.view === "subdivision", isV = d.view === "vendor";
        Array.prototype.forEach.call(seg.children, function (b) { b.classList.toggle("on", b.getAttribute("data-v") === d.view); });
        FL.forEach(function (x) {
          var s = sel[x[0]]; M.clear(s); s.appendChild(el("option", { value: "", text: "All" }));
          (d.options[x[0]] || []).forEach(function (o) { s.appendChild(el("option", { value: o, text: o })); }); s.value = st[x[0]] || "";
        });
        frm.value = d.from; to.value = d.to; frm.max = d.td; to.max = d.td;
        asof.textContent = "Status as of " + d.loaded + " IST (SRM push, 4 a day)";
        var per = d.from === d.to ? "Daily (" + dm(d.to) + ")" : "Period (" + dm(d.from) + " to " + dm(d.to) + ")";
        var mtd = "MTD (" + dm(d.mtd_from) + " to " + dm(d.to) + ")";
        var act = FL.filter(function (x) { return st[x[0]]; }).map(function (x) { return x[1] + ": " + st[x[0]]; });
        M.clear(cap);
        cap.appendChild(document.createTextNode("PP Sample Summary Report"));
        [["View", VIEWS.filter(function (v) { return v[0] === d.view; })[0][1]], ["Status", d.dated ? per.replace(/^\w+ /, "") + " (tab date)" : "all, as of now"], ["Activity", per + " · " + mtd],
         ["Filters", act.length ? act.join(" · ") : "none"]].forEach(function (x) { cap.appendChild(el("span", { html: "<b>" + x[0] + ":</b> " + M.esc(x[1]) })); });
        var t = el("table", { "class": "pps-tbl" }), h1 = el("tr"), h2 = el("tr"), body = el("tbody");
        var lead = isV ? ["VND CD", "VENDOR"] : ["SEGMENT", "DIVISION"].concat(isSub ? ["SUB DIVISION"] : []);
        lead.forEach(function (x) { h1.appendChild(th(x, { rowspan: 2, "class": "ppl" })); });
        d.tabs.forEach(function (b) {
          h1.appendChild(th(b.t, { colspan: 3, "class": YEL[b.k] ? "ppy" : "" }));
          ["PO", "ART", "QTY"].forEach(function (x) { h2.appendChild(th(x)); });
        });
        d.acts.forEach(function (a) {
          h1.appendChild(th(a.t + " (POs)", { colspan: 2 }));
          h2.appendChild(th(per)); h2.appendChild(th(mtd));
        });
        t.appendChild(el("thead", {}, [h1, h2]));
        d.rows.forEach(function (r) {
          var cls = r.lvl === "total" ? "ppr-total" : r.lvl === "seg" ? "ppr-seg" : r.lvl === "div" && isSub ? "ppr-div" : r.lvl === "sub" ? "ppr-sub" : "";
          var tr = el("tr", { "class": cls });
          if (isV) {
            tr.appendChild(el("td", { text: r.lvl === "total" ? "" : r.seg, "class": "ppl" }));
            tr.appendChild(el("td", { text: r.div, "class": "ppl", title: r.div }));
          } else {
            tr.appendChild(el("td", { text: r.lvl === "seg" ? r.seg : r.lvl === "total" ? "-" : r.seg, "class": "ppl" }));
            tr.appendChild(el("td", { text: r.lvl === "seg" ? "" : r.div, "class": "ppl" }));
            if (isSub) tr.appendChild(el("td", { text: r.lvl === "sub" ? r.sub : "", "class": "ppl ppl2" }));
          }
          d.tabs.forEach(function (b) {
            var c = r.tabs[b.k], bad = b.k === "P" ? "ppbad" : "";
            tr.appendChild(td(c.p, bad)); tr.appendChild(td(c.a, bad)); tr.appendChild(td(c.q, bad));
          });
          d.acts.forEach(function (a) { tr.appendChild(td(r.act[a.k].P)); tr.appendChild(td(r.act[a.k].M)); });
          body.appendChild(tr);
        });
        t.appendChild(body);
        M.clear(wrap); wrap.appendChild(t);
        var left = 0;   // sticky lead columns: left offsets from the rendered widths
        Array.prototype.forEach.call(h1.querySelectorAll("th.ppl"), function (x, j) {
          x.style.left = left + "px";
          Array.prototype.forEach.call(body.rows, function (row) { var c = row.cells[j]; if (c && c.classList.contains("ppl")) c.style.left = left + "px"; });
          left += x.getBoundingClientRect().width;
        });
        note.innerHTML = "<b>Status columns</b> = POs / articles / PO qty in each SRM PP tab right now (the TOTAL row equals the portal's cards; a PO with articles in two tabs counts in both). " +
          "Once FROM / TO is picked they count only articles whose tab date is in the period: RECEIVED BY V2 / DRAFTS by received date, APPROVED by approval date, REJECTED / ON HOLD by inspection date, NOT SENT / PAST GRC by GRC date (Reset shows all again). " +
          "<b>NOT SENT</b> includes PPs sent and awaiting receipt; <b>DRAFTS</b> = received articles with a saved draft inspection; <b>NOT SENT PAST GRC</b> = not-sent POs whose GRC date has passed. " +
          "<b>Activity</b> = POs whose PP was received (received date, else sent date), approved (approval date) or rejected (inspection date) in the period and MTD, counted by their current tab. " +
          "Data: SRM portal (BRONZE.SRM_PP_ARTICLE_STATUS), pushed at 07:30 / 10:30 / 13:30 / 16:30 IST with the portal's own status rules; all PO types unless PO TYPE is picked, as the portal's PP tab.";
      }
      function load(fresh) {
        if (M.store) M.store.set("ppsum1.state", { view: st.view, po_type: st.po_type, div: st.div, zone: st.zone });
        return M.get(API + "?" + qs() + (fresh ? "&refresh=1" : "")).then(function (d) { if (!ctx.alive()) return; data = d; draw(); })
          .catch(function (e) { note.textContent = "Could not load the report: " + (e && e.message || e); });
      }
      note.textContent = "Loading…";
      return load();
    }
  });
})();
