// VENDOR MEETING DETAILED REPORT (23-Dec-2026, Pinku: "create detailed report taking data https://srm.v2retail.com/appointments?
// from=operations&tab=summary in vendor meeting" + the TIME HIERARCHY template) - PO COMT > VENDOR MEETING.
//   summary  DIV > SUB DIV x TD / MTD: TTL MEETING DONE, PLANNED, ADHOC, MEETING TAT > 1 HR, MEETING DONE AND PPT NOT DONE;
//            a click on a count lists those meetings in the detail table
//   detail   the portal's APPROVED SUMMARY - approved appointments by visit date with their meeting report
// Server pulse/modules/mis_vmeet_detail.py (GET /api/v1/mis/vmeet-report, /xlsx). Shown inside its report page (?embed=1).
// Own class prefix vmr-.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/vmeet-report";
  var FL = [["div", "DIV"], ["sub", "SUB DIV"], ["am", "ACCOUNT MANAGER"], ["status", "STATUS"]];
  var DT = [["asof", "AS OF"], ["dfrom", "VISIT FROM"], ["dto", "TO"]];

  function css() {
    if (document.getElementById("vmr-css")) return;
    var s = document.createElement("style"); s.id = "vmr-css";
    s.textContent = [
      ".vmr{display:flex;flex-direction:column;gap:10px;font-family:Calibri,'Segoe UI',sans-serif}",
      ".vmr-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--surface,#fff);border:1px solid var(--border,#dde3ea);border-radius:10px;padding:8px 10px}",
      ".vmr-bar label{display:flex;gap:6px;align-items:center;font-size:12px;font-weight:700;color:#1F3864}",
      ".vmr-bar select,.vmr-bar input{min-width:100px;max-width:200px;padding:4px 6px;border:1px solid #9aa4b2;border-radius:4px;background:#fff;font:inherit;font-weight:400}",
      ".vmr-bar .sp{flex:1}.vmr-bar .asof{font-size:12px;color:var(--text-2,#5c6778)}",
      ".vmr-sec{background:#fff;border:1px solid #dde3ea;border-radius:10px;overflow:hidden}",
      ".vmr-sec>summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:10px;padding:10px 14px;font-size:15px;font-weight:700;color:#1F3864}",
      ".vmr-sec>summary::-webkit-details-marker{display:none}.vmr-sec>summary .c{font-size:12px;font-weight:400;color:#2563EB}",
      ".vmr-sec>summary .ch{margin-left:auto;transition:transform .15s}.vmr-sec[open]>summary .ch{transform:rotate(180deg)}",
      ".vmr-sec>summary .clr{font-size:12px;font-weight:400}",
      ".vmr-wrap{overflow:auto;margin:0 14px 12px;border:1px solid #000;max-height:72vh}",
      ".vmr-tbl{border-collapse:collapse;width:100%;font-size:12px;white-space:nowrap}",
      ".vmr-tbl th,.vmr-tbl td{border:1px solid #000;padding:3px 7px}",
      ".vmr-tbl thead th{background:#DDEBF7;color:#000;font-weight:700;text-align:center;position:sticky;top:0;z-index:1;white-space:normal;vertical-align:bottom}",
      ".vmr-tbl.sm thead th{min-width:84px}.vmr-tbl.sm thead tr:nth-child(2) th{top:24px}",
      ".vmr-tbl thead th.l{text-align:left}.vmr-tbl thead th.band{background:#FCE4D6;color:#1F3864;font-size:13px}",
      ".vmr-tbl thead th.bandm{background:#E2EFDA;color:#047857;font-size:13px}",
      ".vmr-tbl td{text-align:center;font-variant-numeric:tabular-nums}.vmr-tbl td.l{text-align:left}",
      ".vmr-tbl td.hit{cursor:pointer;text-decoration:underline dotted;color:#1d4ed8}.vmr-tbl td.hit:hover{background:#DBEAFE}",
      ".vmr-tbl td.sel{background:#BFDBFE!important}.vmr-tbl td.warn{color:#C00000;font-weight:700}",
      ".vmr-tbl tr.tot td{background:#FFF2CC;font-weight:700}.vmr-tbl tr.dv td{background:#EDF2F9;font-weight:700;border-top:2px solid #000}",
      ".vmr-tbl tr.dv td.l:first-child{cursor:pointer}.vmr-tbl td.z{color:#b6bdc7}",
      ".vmr-tbl tbody tr:hover td{background:#F1F4F8}",
      ".vmr-tbl td.wrap{max-width:320px;overflow:hidden;text-overflow:ellipsis;text-align:left}",   // one line, full text on hover
      ".vmr-tag{display:inline-block;padding:1px 7px;border-radius:9px;font-size:11px;font-weight:700}",
      ".vmr-tag.PLANNED{background:#E2EFDA;color:#047857}.vmr-tag.ADHOC{background:#FFF2CC;color:#B45309}",
      ".vmr-tag.CONFIRMED{background:#DBEAFE;color:#1d4ed8}.vmr-tag.PENDING{background:#FFF2CC;color:#B45309}",
      ".vmr-tag.CANCELLED,.vmr-tag.REJECTED{background:#FDE2E2;color:#C00000}",
      ".vmr-note{font-size:12px;color:#5c6778;line-height:1.5}.vmr-note b{color:#1F3864}"
    ].join("");
    document.head.appendChild(s);
    if (/[?&]embed=1(&|$)/.test(location.search)) {
      document.documentElement.classList.add("mis-embed");
      var e = document.createElement("style");
      e.textContent = "html.mis-embed .side,html.mis-embed .mast-top,html.mis-embed #pa-root{display:none!important}" +
        "html.mis-embed .app{grid-template-columns:minmax(0,1fr)!important}html.mis-embed .content{padding:8px 10px 16px!important}";
      document.head.appendChild(e);
    }
  }
  function n(v) { return v ? Number(v).toLocaleString("en-IN") : "—"; }
  function dt(v) { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(v || ""); return m ? m[3] + "-" + m[2] + "-" + m[1] : (v || ""); }

  M.page("vmeet-report", {
    render: function (ctx) {
      css();
      var st = { div: "", sub: "", am: "", status: "CONFIRMED", asof: "", dfrom: "", dto: "" }, saved = M.store && M.store.get("vmeetrep1.state");
      if (saved && typeof saved === "object") ["div", "sub", "am", "status"].forEach(function (k) { if (typeof saved[k] === "string") st[k] = saved[k]; });
      FL.concat(DT).forEach(function (x) { var v = M.qs && M.qs(x[0]); if (v) st[x[0]] = v; });
      M.setHeader({ title: "VENDOR MEETING DETAILED REPORT", sub: "SRM portal Appointments > Approved summary: vendor meetings at HO - summary by DIV for TD / MTD and the detailed meeting reports.",
        actions: [], tiles: [], crumbs: [{ label: "PO COMT › VENDOR MEETING", href: "/" }, { label: "VENDOR MEETING DETAILED REPORT", href: "/mis/vmeet-report" }] });
      var data = null, pick = null, folded = {}, bar = el("div", { "class": "vmr-bar" }), sel = {}, din = {};
      DT.forEach(function (x) {
        var i = el("input", { type: "date", "aria-label": x[1] }); din[x[0]] = i;
        i.addEventListener("change", function () { st[x[0]] = i.value; if (x[0] === "asof") { st.dfrom = ""; st.dto = ""; } pick = null; load(); });
        bar.appendChild(el("label", {}, [x[1], i]));
      });
      FL.forEach(function (x) {
        var s = el("select", { "aria-label": x[1] }); sel[x[0]] = s;
        s.addEventListener("change", function () { st[x[0]] = s.value; pick = null; load(); });
        bar.appendChild(el("label", {}, [x[1], s]));
      });
      var reset = el("button", { type: "button", "class": "btn sm", text: "✕ Reset" });
      var refresh = el("button", { type: "button", "class": "btn sm", text: "↻ Refresh" });
      var xl = el("button", { type: "button", "class": "btn sm primary", text: "⤓ Excel" });
      var asof = el("span", { "class": "asof" });
      reset.addEventListener("click", function () { st = { div: "", sub: "", am: "", status: "CONFIRMED", asof: "", dfrom: "", dto: "" }; pick = null; load(); });
      refresh.addEventListener("click", function () { load(true); });
      xl.addEventListener("click", function () { window.location.href = API + "/xlsx?" + qs(); });
      [el("span", { "class": "sp" }), asof, reset, refresh, xl].forEach(function (x) { bar.appendChild(x); });
      var sumSec = el("details", { "class": "vmr-sec", open: "open" }), detSec = el("details", { "class": "vmr-sec", open: "open" }),
        note = el("div", { "class": "vmr-note" });
      ctx.main.appendChild(el("div", { "class": "vmr" }, [bar, sumSec, detSec, note]));

      function qs() { return FL.concat(DT).map(function (x) { return x[0] + "=" + encodeURIComponent(st[x[0]] || ""); }).join("&"); }
      function save() { if (M.store) M.store.set("vmeetrep1.state", { div: st.div, sub: st.sub, am: st.am, status: st.status }); }
      function head(sec, title, count, extra) {
        M.clear(sec);
        sec.appendChild(el("summary", {}, [el("span", { text: title }), el("span", { "class": "c", text: count })].concat(extra || []).concat([el("span", { "class": "ch", text: "⌃" })])));
      }
      function isPick(g, p, k) { return pick && pick.div === g.div && pick.sub === g.sub && pick.p === p && pick.k === k; }
      function drawSum() {
        var t = data.grid[0];
        head(sumSec, "Summary · Time Hierarchy", "TD " + dt(data.as_of) + ": " + n(t.td.done) + " meetings · MTD " + dt(data.mstart) + " to " + dt(data.as_of) + ": " + n(t.mtd.done));
        var tb = el("table", { "class": "vmr-tbl sm" }), h1 = el("tr"), h2 = el("tr"), b = el("tbody");
        h1.appendChild(el("th", { text: "DIV", rowspan: 2, "class": "l" }));
        h1.appendChild(el("th", { text: "SUB DIV", rowspan: 2, "class": "l" }));
        [["td", "TD · " + dt(data.as_of), "band"], ["mtd", "MTD · " + dt(data.mstart) + " to " + dt(data.as_of), "bandm"]].forEach(function (p) {
          h1.appendChild(el("th", { text: p[1], colspan: data.measures.length, "class": p[2] }));
          data.measures.forEach(function (m) { h2.appendChild(el("th", { text: m.t + " (CNT)" })); });
        });
        tb.appendChild(el("thead", {}, [h1, h2]));
        data.grid.forEach(function (g) {
          if (g.lvl === "sub" && folded[g.div]) return;
          var tr = el("tr", { "class": g.lvl === "total" ? "tot" : g.lvl === "div" ? "dv" : "" });
          var c1 = el("td", { "class": "l", text: g.lvl === "sub" ? "" : (g.lvl === "div" ? (folded[g.div] ? "▸ " : "▾ ") : "") + g.div });
          if (g.lvl === "div") c1.addEventListener("click", function () { folded[g.div] = !folded[g.div]; drawSum(); });
          tr.appendChild(c1);
          tr.appendChild(el("td", { "class": "l", text: g.sub }));
          var gg = { div: g.div, sub: g.lvl === "sub" ? g.sub : "" };
          ["td", "mtd"].forEach(function (p) {
            data.measures.forEach(function (m) {
              var v = g[p][m.k];
              var td = el("td", { text: n(v), "class": (v ? "hit" + (m.k === "tat" || m.k === "noppt" ? " warn" : "") : "z") + (isPick(gg, p, m.k) ? " sel" : "") });
              if (v) td.addEventListener("click", function () {
                pick = isPick(gg, p, m.k) ? null : { div: gg.div, sub: gg.sub, p: p, k: m.k, t: m.t };
                drawSum(); drawDet(); detSec.open = true; detSec.scrollIntoView({ behavior: "smooth", block: "start" });
              });
              tr.appendChild(td);
            });
          });
          b.appendChild(tr);
        });
        if (data.grid.length === 1) b.appendChild(el("tr", {}, el("td", { colspan: 2 + 2 * data.measures.length, "class": "l z", text: "No meetings done this month for these filters." })));
        tb.appendChild(b);
        sumSec.appendChild(el("div", { "class": "vmr-wrap" }, [tb]));
      }
      var COLS = [["APPT NO", "no"], ["VISIT DATE", function (m) { return dt(m.vd); }], ["SLOT", "slot"], ["STATUS", "st", "tag"], ["STATION NO", "stn"],
        ["ACCOUNT MANAGER", "am"], ["VND CD", "vc"], ["VENDOR", "vn"], ["CITY", "city"], ["DIV", "div"], ["SUB DIV", "sub"], ["CATEGORY", "cat"],
        ["PERSON MET", "met"], ["PERSON TO MEET (SRM)", "ptm"], ["MEETING TYPE", "mtype"], ["BOOKING", "book", "tag"], ["BOOKED DAYS AHEAD", "bdays"],
        ["PPT NO", "ppt"], ["ARTICLES T / A / R", function (m) { return m.ta == null && m.aa == null && m.ar == null ? "" : [m.ta, m.aa, m.ar].map(function (x) { return x == null ? "—" : x; }).join(" / "); }],
        ["SAMPLES LEFT", "smp"], ["VENDOR IN", "vin"], ["VENDOR OUT", "vout"], ["BUYER IN", "bin"], ["BUYER OUT", "bout"],
        ["VENDOR TAT (MIN)", "tat"], ["WAIT VENDOR IN → BUYER IN (MIN)", "wait"], ["MEETING (MIN)", "mmin"],
        ["PURPOSE OF VISIT", "purpose", "wrap"], ["REMARKS", "rem", "wrap"]];
      function drawDet() {
        var ms, what;
        if (pick) {
          var a = pick.p === "td" ? data.as_of : data.mstart;
          ms = data.summ.filter(function (m) {
            return m.md >= a && m.md <= data.as_of && m.k.indexOf(pick.k) >= 0 && (pick.div === "Total" || m.div === pick.div) && (!pick.sub || m.sub === pick.sub);
          });
          what = [pick.div === "Total" ? "all DIV" : pick.div, pick.sub, pick.p.toUpperCase(), pick.t].filter(Boolean).join(" · ") + " (by meeting date)";
        } else {
          ms = data.list;
          what = "visit date " + dt(data.from) + " to " + dt(data.to) + (st.status && st.status !== "ALL" ? " · " + st.status.toLowerCase() : "");
        }
        var clr = pick ? el("button", { type: "button", "class": "btn sm clr", text: "✕ Show all" }) : null;
        if (clr) clr.addEventListener("click", function (e) { e.preventDefault(); pick = null; drawSum(); drawDet(); });
        head(detSec, "Detailed · Approved Appointments & Meeting Reports", n(ms.length) + " · " + what, clr ? [clr] : []);
        var tb = el("table", { "class": "vmr-tbl" }), hr = el("tr"), b = el("tbody");
        COLS.forEach(function (c) { hr.appendChild(el("th", { text: c[0], "class": "l" })); });
        tb.appendChild(el("thead", {}, [hr]));
        ms.forEach(function (m) {
          var tr = el("tr");
          COLS.forEach(function (c) {
            var v = typeof c[1] === "function" ? c[1](m) : m[c[1]];
            if (c[2] === "tag") { tr.appendChild(el("td", { "class": "l" }, v ? el("span", { "class": "vmr-tag " + v, text: v }) : "")); return; }
            var cls = "l " + (c[2] || "") + ((c[1] === "tat" && v > 60) ? " warn" : "");
            var td = el("td", { "class": cls, text: v == null ? "" : String(v) });
            if (c[2] === "wrap" && v) td.title = String(v);
            tr.appendChild(td);
          });
          b.appendChild(tr);
        });
        if (!ms.length) b.appendChild(el("tr", {}, el("td", { colspan: COLS.length, "class": "l z", text: "No appointments." })));
        tb.appendChild(b);
        detSec.appendChild(el("div", { "class": "vmr-wrap" }, [tb]));
      }
      function draw() {
        FL.forEach(function (x) {
          var s = sel[x[0]]; M.clear(s);
          if (x[0] === "status") s.appendChild(el("option", { value: "CONFIRMED", text: "Approved (confirmed)" }));
          s.appendChild(el("option", { value: x[0] === "status" ? "ALL" : "", text: "All" }));
          (data.options[x[0]] || []).forEach(function (o) { if (!(x[0] === "status" && o === "CONFIRMED")) s.appendChild(el("option", { value: o, text: o })); });
          s.value = st[x[0]] || "";
        });
        din.asof.value = data.as_of; din.dfrom.value = data.from; din.dto.value = data.to;
        asof.textContent = "SRM copied " + (data.loaded || "-") + " IST";
        drawSum(); drawDet();
        note.innerHTML = "<b>Data</b>: SRM portal → Appointments (approved appointments) and the meeting report filled at HO, copied to Snowflake at 07:30, 10:30, 13:30 and 16:30 IST. " +
          "<b>Summary</b> counts meetings done (meeting report with a vendor in time) by the meeting date; <b>TD</b> = the as-of day, <b>MTD</b> = the month up to it. " +
          "<b>PLANNED</b> = booked 1 or more days before the visit; <b>ADHOC</b> = booked the same day or a walk-in. <b>MEETING TAT</b> = vendor in to vendor out. " +
          "<b>PPT NOT DONE</b> = no PPT no. on the meeting report. <b>Detailed</b> = the portal's Approved summary: approved appointments by visit date (default this month).";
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
