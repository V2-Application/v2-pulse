// NEXT 7 DAYS VENDOR MEETING - DIVISION WISE (23-Dec-2026, Pinku: "create a report on v2pulse taking reference srm portal for next
// 7 days meeting division wise") - PO COMT > VENDOR MEETING. SRM portal appointments (https://srm.v2retail.com/appointments):
//   grid  DIV > SUB DIV x the next 7 visit dates, CONF / PEND per day and a total (click a DIV row to fold its sub divisions)
//   list  the meetings behind a clicked count or card only (a drill), sorted by visit date and slot
// 23-Dec-2026 (Pinku: "same like create this in one liner and this is detailed"): this page is the folder's ONE LINER (cards + division
// grid); the full meeting list is NEXT 7 DAYS VENDOR MEETING - DETAILED (/mis/vmeet-7d-report, explorer grid, stmj-explorer.js).
// Filters DIV / SUB DIV / PERSON TO MEET / TYPE / STATUS as Excel-style searchable checklists (23-Dec-2026, user: "use filter"):
// a button per filter in the bar, a filter row under the grid's Total row (DIV / SUB DIV), chips to remove; Excel (grid + list). Server pulse/modules/mis_vmeet.py (GET /api/v1/mis/vmeet-summary,
// /xlsx). Shown inside its report page (?embed=1). Own class prefix vms-.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/vmeet-summary";
  var FL = [["div", "DIV"], ["sub", "SUB DIV"], ["ptm", "PERSON TO MEET"], ["ptype", "TYPE"], ["status", "STATUS"]];
  var DEF_ST = "CONFIRMED|PENDING";

  function css() {
    if (document.getElementById("vms-css")) return;
    var s = document.createElement("style"); s.id = "vms-css";
    s.textContent = [
      ".vms{display:flex;flex-direction:column;gap:10px;font-family:Calibri,'Segoe UI',sans-serif}",
      ".vms-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--surface,#fff);border:1px solid var(--border,#dde3ea);border-radius:10px;padding:8px 10px}",
      ".vms-bar label{display:flex;gap:6px;align-items:center;font-size:12px;font-weight:700;color:#1F3864}",
      ".vms-fbtn{display:inline-flex;gap:6px;align-items:center;max-width:260px;padding:4px 8px;border:1px solid #9aa4b2;border-radius:4px;background:#fff;font:inherit;font-size:12px;cursor:pointer}",
      ".vms-fbtn b{color:#1F3864}.vms-fbtn span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#374151}.vms-fbtn.on{border-color:#2563EB;background:#EFF6FF}.vms-fbtn.on span{color:#1d4ed8;font-weight:700}",
      ".vms-h{display:flex;align-items:center;gap:6px;justify-content:space-between}",
      ".vms-tbl tr.frow td{background:#fff;padding:2px 3px}.vms-tbl tr.frow td.fz{background:#F8FAFC}",
      ".vms-fcell{display:flex;align-items:center;justify-content:space-between;gap:6px;width:100%;min-width:90px;box-sizing:border-box;border:1px solid #9aa4b2;border-radius:3px;background:#fff;padding:1px 4px;cursor:pointer;font:inherit;font-size:11px;color:#6b7280}",
      ".vms-fcell span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:160px;text-align:left}",
      ".vms-fcell.on{border-color:#2563EB;background:#EFF6FF;color:#1d4ed8;font-weight:700}",
      ".vms-chips{display:flex;flex-wrap:wrap;gap:6px;padding:0 14px 8px;font-size:12px}",
      ".vms-chip{display:inline-flex;gap:6px;align-items:center;background:#DBEAFE;color:#1d4ed8;border-radius:12px;padding:2px 4px 2px 10px}",
      ".vms-chip button{border:0;background:transparent;color:#1d4ed8;cursor:pointer;font-size:14px;line-height:1}",
      ".vms-bar .sp{flex:1}.vms-bar .asof{font-size:12px;color:var(--text-2,#5c6778)}",
      ".vms-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px}",
      ".vms-kpi{background:#fff;border:1px solid #dde3ea;border-left:4px solid #1F3864;border-radius:8px;padding:8px 12px;cursor:pointer}",
      ".vms-kpi .k{font-size:11px;font-weight:700;color:#5c6778;letter-spacing:.3px}.vms-kpi .v{font-size:22px;font-weight:700;color:#1F3864}",
      ".vms-kpi.c{border-left-color:#047857}.vms-kpi.c .v{color:#047857}.vms-kpi.p{border-left-color:#D97706}.vms-kpi.p .v{color:#B45309}",
      ".vms-kpi.on{outline:2px solid #2563EB}",
      ".vms-sec{background:#fff;border:1px solid #dde3ea;border-radius:10px;overflow:hidden}",
      ".vms-sec>summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:10px;padding:10px 14px;font-size:15px;font-weight:700;color:#1F3864}",
      ".vms-sec>summary::-webkit-details-marker{display:none}.vms-sec>summary .c{font-size:12px;font-weight:400;color:#2563EB}",
      ".vms-sec>summary .ch{margin-left:auto;transition:transform .15s}.vms-sec[open]>summary .ch{transform:rotate(180deg)}",
      ".vms-sec>summary .clr{font-size:12px;font-weight:400}",
      ".vms-wrap{overflow:auto;margin:0 14px 12px;border:1px solid #000;max-height:70vh}",
      ".vms-tbl{border-collapse:collapse;width:100%;font-size:12px;white-space:nowrap}",
      ".vms-tbl th,.vms-tbl td{border:1px solid #000;padding:3px 7px}",
      ".vms-tbl thead th{background:#DDEBF7;color:#000;font-weight:700;text-align:center;position:sticky;top:0;z-index:1}",
      ".vms-tbl thead tr:nth-child(2) th{top:22px}",
      ".vms-tbl thead th.l{text-align:left}.vms-tbl thead th.day{background:#FCE4D6;color:#1F3864}.vms-tbl thead th.today{background:#F8CBAD;color:#C00000}",
      ".vms-tbl thead th.tt{background:#FFF2CC}.vms-tbl thead th.cf{background:#E2EFDA;color:#047857}.vms-tbl thead th.pd{background:#FFF2CC;color:#B45309}",
      ".vms-tbl td{text-align:center;font-variant-numeric:tabular-nums}.vms-tbl td.l{text-align:left}",
      ".vms-tbl td.hit{cursor:pointer;text-decoration:underline dotted}.vms-tbl td.hit:hover{background:#DBEAFE}",
      ".vms-tbl td.cf{color:#047857;font-weight:700}.vms-tbl td.pd{color:#B45309;font-weight:700}.vms-tbl td.tt{font-weight:700}",
      ".vms-tbl td.sel{background:#BFDBFE!important}",
      ".vms-tbl tr.tot td{background:#FFF2CC;font-weight:700}.vms-tbl tr.dv td{background:#EDF2F9;font-weight:700;border-top:2px solid #000}",
      ".vms-tbl tr.dv td.l:first-child{cursor:pointer}.vms-tbl td.z{color:#b6bdc7}",
      ".vms-tbl tbody tr:hover td{background:#F1F4F8}",
      ".vms-tbl td.wrap{white-space:normal;min-width:240px;max-width:420px;text-align:left}",
      ".vms-st{display:inline-block;padding:1px 8px;border-radius:10px;font-size:11px;font-weight:700}",
      ".vms-st.CONFIRMED{background:#E2EFDA;color:#047857}.vms-st.PENDING{background:#FFF2CC;color:#B45309}",
      ".vms-st.CANCELLED,.vms-st.REJECTED{background:#FDE2E2;color:#C00000}.vms-st.SENT{background:#E5E7EB;color:#374151}",
      ".vms-note{font-size:12px;color:#5c6778;line-height:1.5}.vms-note b{color:#1F3864}"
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
  function dt(v) { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(v || ""); return m ? m[3] + "-" + m[2] + "-" + m[1] : (v || ""); }
  var WD = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"], MO = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];
  function dayLab(iso) { var p = iso.split("-"), d = new Date(+p[0], +p[1] - 1, +p[2]); return WD[d.getDay()] + " " + p[2] + "-" + MO[d.getMonth()]; }

  M.page("vmeet-summary", {
    render: function (ctx) {
      css();
      var st = { div: "", sub: "", ptm: "", ptype: "", status: DEF_ST }, saved = M.store && M.store.get("vmeet1.state");
      if (saved && typeof saved === "object") Object.keys(st).forEach(function (k) { if (typeof saved[k] === typeof st[k]) st[k] = saved[k]; });
      FL.forEach(function (x) { var v = M.qs && M.qs(x[0]); if (v) st[x[0]] = v; });
      M.setHeader({ title: "NEXT 7 DAYS VENDOR MEETING - DIVISION WISE", sub: "Vendor meetings booked in the SRM portal (Appointments) for today and the next 6 days: confirmed and pending meetings by DIV > SUB DIV and visit date.",
        actions: [], tiles: [], crumbs: [{ label: "PO COMT › VENDOR MEETING", href: "/" }, { label: "NEXT 7 DAYS VENDOR MEETING", href: "/mis/vmeet-summary" }] });
      var data = null, pick = null, folded = {}, bar = el("div", { "class": "vms-bar" }), fbtn = {};
      FL.forEach(function (x) {
        var b = el("button", { type: "button", "class": "vms-fbtn", title: "Filter " + x[1] }); fbtn[x[0]] = b;
        b.addEventListener("click", function (e) { e.stopPropagation(); if (data) pickFilter(b, x[0], x[1]); });
        bar.appendChild(b);
      });
      var reset = el("button", { type: "button", "class": "btn sm", text: "✕ Reset" });
      var refresh = el("button", { type: "button", "class": "btn sm", text: "↻ Refresh" });
      var xl = el("button", { type: "button", "class": "btn sm primary", text: "⤓ Excel" });
      var det = el("button", { type: "button", "class": "btn sm", text: "▤ Detailed report", title: "NEXT 7 DAYS VENDOR MEETING - DETAILED: every meeting in an Excel-style grid" });
      det.addEventListener("click", function () {
        var w = window.top || window, inLib = /[?&]embed=1(&|$)/.test(location.search);
        w.location.href = inLib ? "/reports/view/vendor-meeting-7days-detailed" : "/mis/vmeet-7d-report";
      });
      var asof = el("span", { "class": "asof" });
      reset.addEventListener("click", function () { st = { div: "", sub: "", ptm: "", ptype: "", status: DEF_ST }; pick = null; load(); });
      refresh.addEventListener("click", function () { load(true); });
      xl.addEventListener("click", function () { window.location.href = API + "/xlsx?" + qs(); });
      [el("span", { "class": "sp" }), asof, reset, refresh, det, xl].forEach(function (x) { bar.appendChild(x); });
      var kpis = el("div", { "class": "vms-kpis" }), gridSec = el("details", { "class": "vms-sec", open: "open" }),
        listSec = el("details", { "class": "vms-sec", open: "open" }), note = el("div", { "class": "vms-note" });
      ctx.main.appendChild(el("div", { "class": "vms" }, [bar, kpis, gridSec, listSec, note]));

      // Excel-style filter: a searchable checklist of the values; nothing ticked or all ticked = no filter (STATUS: all = "ALL")
      function selected(k) {
        if (k === "status") return st.status === "ALL" ? (data.options.status || []).slice() : String(st.status || DEF_ST).split("|");
        return st[k] ? st[k].split("|") : [];
      }
      function setF(k, v) {
        var all = data.options[k] || [];
        if (k === "status") st.status = !v.length || v.length >= all.length ? "ALL" : v.join("|");
        else st[k] = v.length && v.length < all.length ? v.join("|") : "";
        if (k === "div") st.sub = "";
        pick = null; load();
      }
      function isOn(k) { return k === "status" ? st.status !== DEF_ST : !!st[k]; }
      function pickFilter(btn, k, label) {
        var vals = data.options[k] || [];
        if (k === "sub" && st.div) {   // SUB DIV values of the chosen DIVs only
          var dv = st.div.split("|"), s = {};
          data.subs.forEach(function (x) { if (dv.indexOf(x[0]) >= 0) s[x[1]] = 1; });
          vals = vals.filter(function (v) { return s[v]; });
        }
        var cl = M.checklist([{ items: vals }], selected(k).filter(function (v) { return vals.indexOf(v) >= 0; }), { height: "260px", prettify: false, placeholder: "Search " + label });
        var ok = el("button", { type: "button", "class": "btn primary sm", text: "Apply" }), clr = el("button", { type: "button", "class": "btn sm", text: k === "status" ? "Default" : "Clear" });
        M.popover(btn, [el("div", { "class": "pop-h" }, [el("b", { text: label })]), el("div", { "class": "pop-b" }, [cl.el]), el("div", { "class": "pop-f" }, [clr, ok])]);
        ok.addEventListener("click", function () { var v = cl.get(); M.closePop(); if (k === "sub" && v.length >= vals.length) v = []; setF(k, v); });
        clr.addEventListener("click", function () { M.closePop(); if (k === "status") { st.status = DEF_ST; pick = null; load(); } else setF(k, []); });
      }
      function fLabel(k) {
        if (k === "status") return st.status === "ALL" ? "All" : st.status === DEF_ST ? "Confirmed + Pending" : st.status.split("|").join(", ");
        return st[k] ? st[k].split("|").join(", ") : "All";
      }
      // filter row under the Total row (23-Dec-2026, user: "use filter below total new row"), like the explorer grids' filter row
      function fcell(text, k) {
        var b = el("button", { type: "button", "class": "vms-fcell" + (st[k] ? " on" : ""), title: "Filter " + text + ": " + fLabel(k), "aria-label": "Filter " + text },
          [el("span", { text: st[k] ? fLabel(k) : "" }), el("b", { text: "▾" })]);
        b.addEventListener("click", function (e) { e.stopPropagation(); pickFilter(b, k, text); });
        return el("td", { "class": "l" }, b);
      }
      function filterRow() {
        var tr = el("tr", { "class": "frow" });
        tr.appendChild(fcell("DIV", "div")); tr.appendChild(fcell("SUB DIV", "sub"));
        tr.appendChild(el("td", { colspan: 3 * (data.days.length + 1), "class": "fz" }));
        return tr;
      }
      function chips() {
        var box = el("div", { "class": "vms-chips" });
        FL.forEach(function (x) {
          if (!isOn(x[0])) return;
          var rm = el("button", { type: "button", "aria-label": "Remove filter " + x[1], text: "×" });
          rm.addEventListener("click", function () { if (x[0] === "status") { st.status = DEF_ST; pick = null; load(); } else setF(x[0], []); });
          box.appendChild(el("span", { "class": "vms-chip" }, [x[1] + ": " + fLabel(x[0]), rm]));
        });
        return box.childNodes.length ? box : null;
      }
      function qs() { return FL.map(function (x) { return x[0] + "=" + encodeURIComponent(st[x[0]] || ""); }).join("&"); }
      function save() { if (M.store) M.store.set("vmeet1.state", st); }
      function head(sec, title, count, extra) {
        M.clear(sec);
        sec.appendChild(el("summary", {}, [el("span", { text: title }), el("span", { "class": "c", text: count })].concat(extra || []).concat([el("span", { "class": "ch", text: "⌃" })])));
      }
      // pick = {div, sub, day (index or "t"), st ("c" | "p" | "n")} -> the list shows those meetings
      function match(m) {
        if (!pick) return true;
        if (pick.div && pick.div !== "Total" && m.div !== pick.div) return false;
        if (pick.sub && m.sub !== pick.sub) return false;
        if (pick.day !== "t" && m.vd !== data.days[pick.day]) return false;
        if (pick.st === "c" && m.st !== "CONFIRMED") return false;
        if (pick.st === "p" && m.st !== "PENDING") return false;
        return true;
      }
      function isPick(g, day, s) { return pick && pick.div === g.div && (pick.sub || "") === (g.sub || "") && pick.day === day && pick.st === s; }
      function cnt(v, g, day, s, cls) {
        var td = el("td", { text: n(v), "class": (v ? "hit " + (cls || "") : "z") + (isPick(g, day, s) ? " sel" : "") });
        if (v) td.addEventListener("click", function () {
          pick = isPick(g, day, s) ? null : { div: g.div, sub: g.sub, day: day, st: s };
          drawGrid(); drawList(); listSec.open = true; listSec.scrollIntoView({ behavior: "smooth", block: "start" });
        });
        return td;
      }
      function drawKpis() {
        M.clear(kpis);
        var t = data.grid[0].t, today = data.grid[0].d[0];
        [["MEETINGS · NEXT 7 DAYS", t.c + t.p + t.o, "", { div: "Total", sub: "", day: "t", st: "n" }],
         ["CONFIRMED", t.c, "c", { div: "Total", sub: "", day: "t", st: "c" }],
         ["PENDING APPROVAL", t.p, "p", { div: "Total", sub: "", day: "t", st: "p" }],
         ["TODAY · " + dayLab(data.days[0]), today.n, "", { div: "Total", sub: "", day: 0, st: "n" }],
         ["VENDORS", (function () { var s = {}; data.list.forEach(function (m) { s[m.vc + "|" + m.vn] = 1; }); return Object.keys(s).length; })(), "", null]
        ].forEach(function (k) {
          var on = k[3] && pick && pick.div === k[3].div && !pick.sub && pick.day === k[3].day && pick.st === k[3].st;
          var b = el("div", { "class": "vms-kpi " + k[2] + (on ? " on" : "") }, [el("div", { "class": "k", text: k[0] }), el("div", { "class": "v", text: n(k[1]) || "0" })]);
          b.addEventListener("click", function () { pick = k[3] && !on ? k[3] : null; drawKpis(); drawGrid(); drawList(); });
          kpis.appendChild(b);
        });
      }
      function drawGrid() {
        var t0 = data.grid[0].t;
        head(gridSec, "Division Wise · Next 7 Days", n(t0.c) + " confirmed · " + n(t0.p) + " pending · " + dayLab(data.days[0]) + " to " + dayLab(data.days[data.days.length - 1]));
        var t = el("table", { "class": "vms-tbl" }), h1 = el("tr"), h2 = el("tr"), b = el("tbody");
        var ch = chips(); if (ch) gridSec.appendChild(ch);
        h1.appendChild(el("th", { text: "DIV", rowspan: 2, "class": "l" }));
        h1.appendChild(el("th", { text: "SUB DIV", rowspan: 2, "class": "l" }));
        data.days.forEach(function (d, i) {
          h1.appendChild(el("th", { text: (i === 0 ? "TODAY · " : "") + dayLab(d), colspan: 3, "class": i === 0 ? "today" : "day" }));
          [["CONF", "cf"], ["PEND", "pd"], ["TTL", ""]].forEach(function (x) { h2.appendChild(el("th", { text: x[0], "class": x[1] })); });
        });
        h1.appendChild(el("th", { text: "TOTAL · 7 DAYS", colspan: 3, "class": "tt" }));
        [["CONF", "cf"], ["PEND", "pd"], ["TTL", "tt"]].forEach(function (x) { h2.appendChild(el("th", { text: x[0], "class": x[1] })); });
        t.appendChild(el("thead", {}, [h1, h2]));
        data.grid.forEach(function (g) {
          if (g.lvl === "sub" && folded[g.div]) return;
          var tr = el("tr", { "class": g.lvl === "total" ? "tot" : g.lvl === "div" ? "dv" : "" });
          var c1 = el("td", { "class": "l", text: g.lvl === "sub" ? "" : (g.lvl === "div" ? (folded[g.div] ? "▸ " : "▾ ") : "") + g.div });
          if (g.lvl === "div") c1.addEventListener("click", function () { folded[g.div] = !folded[g.div]; drawGrid(); });
          tr.appendChild(c1);
          tr.appendChild(el("td", { "class": "l", text: g.sub }));
          var sub = g.lvl === "sub" ? g.sub : "";
          var gg = { div: g.div, sub: sub };
          g.d.forEach(function (x, i) { tr.appendChild(cnt(x.c, gg, i, "c", "cf")); tr.appendChild(cnt(x.p, gg, i, "p", "pd")); tr.appendChild(cnt(x.n, gg, i, "n", "tt")); });
          tr.appendChild(cnt(g.t.c, gg, "t", "c", "cf")); tr.appendChild(cnt(g.t.p, gg, "t", "p", "pd")); tr.appendChild(cnt(g.t.n, gg, "t", "n", "tt"));
          b.appendChild(tr);
          if (g.lvl === "total") b.appendChild(filterRow());
        });
        if (data.grid.length === 1) b.appendChild(el("tr", {}, el("td", { colspan: 2 + 3 * (data.days.length + 1), "class": "l z", text: "No meetings in the next 7 days for these filters." })));
        t.appendChild(b);
        gridSec.appendChild(el("div", { "class": "vms-wrap" }, [t]));
      }
      function drawList() {
        listSec.style.display = pick ? "" : "none";   // one liner: the list is only the drill behind a clicked count / card
        if (!pick) { M.clear(listSec); return; }
        var ms = data.list.filter(match), what = "all meetings";
        if (pick) what = [pick.div === "Total" ? "all DIV" : pick.div, pick.sub, pick.day === "t" ? "next 7 days" : dayLab(data.days[pick.day]),
          pick.st === "c" ? "confirmed" : pick.st === "p" ? "pending" : ""].filter(Boolean).join(" · ");
        var clr = pick ? el("button", { type: "button", "class": "btn sm clr", text: "✕ Close" }) : null;
        if (clr) clr.addEventListener("click", function (e) { e.preventDefault(); pick = null; drawKpis(); drawGrid(); drawList(); });
        head(listSec, "Meeting List", n(ms.length) + " meetings · " + what, clr ? [clr] : []);
        var cols = [["VISIT DATE", function (m) { return dt(m.vd); }], ["SLOT", "slot"], ["STATUS", null], ["APPOINTMENT NO", "no"], ["DIV", "div"],
          ["SUB DIV", "sub"], ["VND CD", "vc"], ["VENDOR", "vn"], ["CITY", "city"], ["PERSON TO MEET", "ptm"], ["TYPE", "type"], ["SEASON", "ssn"],
          ["MAJ CAT", "mc", "wrap"], ["PURPOSE OF VISIT", "purpose", "wrap"], ["SAMPLES", "scnt"], ["APPOINTMENT DATE", function (m) { return dt(m.ad); }],
          ["CONFIRMED BY", "cby"]];
        var t = el("table", { "class": "vms-tbl" }), hr = el("tr"), b = el("tbody");
        cols.forEach(function (c) { hr.appendChild(el("th", { text: c[0], "class": "l" })); });
        t.appendChild(el("thead", {}, [hr]));
        ms.forEach(function (m) {
          var tr = el("tr");
          cols.forEach(function (c) {
            if (c[0] === "STATUS") { tr.appendChild(el("td", { "class": "l" }, el("span", { "class": "vms-st " + String(m.st).split(" ")[0], text: m.st }))); return; }
            var v = typeof c[1] === "function" ? c[1](m) : m[c[1]];
            tr.appendChild(el("td", { "class": "l " + (c[2] || ""), text: v == null ? "" : String(v) }));
          });
          b.appendChild(tr);
        });
        if (!ms.length) b.appendChild(el("tr", {}, el("td", { colspan: cols.length, "class": "l z", text: "No meetings." })));
        t.appendChild(b);
        listSec.appendChild(el("div", { "class": "vms-wrap" }, [t]));
      }
      function draw() {
        FL.forEach(function (x) {
          var b = fbtn[x[0]]; M.clear(b);
          b.className = "vms-fbtn" + (isOn(x[0]) ? " on" : "");
          b.appendChild(el("b", { text: x[1] })); b.appendChild(el("span", { text: fLabel(x[0]) })); b.appendChild(document.createTextNode("▾"));
          b.title = x[1] + ": " + fLabel(x[0]);
        });
        asof.textContent = "SRM copied " + (data.loaded || "-") + " IST";
        drawKpis(); drawGrid(); drawList();
        note.innerHTML = "<b>Data</b>: SRM portal → Appointments (vendor meeting requests), copied to Snowflake at 07:30, 10:30, 13:30 and 16:30 IST - " +
          "a booking or approval made in the portal shows here after the next copy. <b>Visit date</b> = the date the vendor comes (the portal's VISIT DATE); " +
          "<b>CONF</b> = confirmed by the person to meet, <b>PEND</b> = waiting for approval. Click a count or a card to list those meetings; click a DIV to fold its sub divisions. " +
          "Every meeting with all its columns: <b>▤ Detailed report</b> (NEXT 7 DAYS VENDOR MEETING - DETAILED).";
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
