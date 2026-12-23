// VENDOR MEETING reports (23-Dec-2026, Pinku) - PO COMT > VENDOR MEETING > MEETING. Two pages, one module (core.js MODULE map):
//   vmeet-oneliner  VENDOR MEETING SUMMARY - TIME HIERARCHY (the folder's one liner): DIV > SUB DIV x TD / MTD - TTL MEETING DONE,
//                   PLANNED, ADHOC, MEETING TAT > 1 HR, MEETING DONE AND PPT NOT DONE. Excel-style DIV / SUB DIV header filters
//                   (server div / sub filters, so totals and the Excel follow them); a click on a count lists those meetings in an
//                   Excel-style grid below.
//   vmeet-report    VENDOR MEETING DETAILED REPORT: the SRM portal's Appointments > Approved summary (approved appointments by
//                   visit date + their meeting report) in MIS.Grid - Excel-style filter (values + conditions), sort, hide, freeze
//                   on every column; Excel = exactly the filtered rows.
// User 23-Dec-2026: "this report going to one liner and this report going to detailed in meeting folder and user filter same like a
// excel grid". Server pulse/modules/mis_vmeet_detail.py (GET /api/v1/mis/vmeet-report, GET + POST /xlsx). Own class prefix vmr-.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/vmeet-report";
  var PARAMS = ["asof", "dfrom", "dto", "div", "sub", "am", "status"];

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
      ".vmr-sec .vmr-g{padding:0 10px 10px}",
      ".vmr-wrap{overflow:auto;margin:0 14px 12px;border:1px solid #000;max-height:72vh}",
      ".vmr-tbl{border-collapse:collapse;width:100%;font-size:12px;white-space:nowrap}",
      ".vmr-tbl th,.vmr-tbl td{border:1px solid #000;padding:3px 7px}",
      ".vmr-tbl thead th{background:#DDEBF7;color:#000;font-weight:700;text-align:center;position:sticky;top:0;z-index:1;white-space:normal;vertical-align:bottom}",
      ".vmr-tbl.sm thead th{min-width:84px}.vmr-tbl.sm thead tr:nth-child(2) th{top:24px}",
      ".vmr-tbl thead th.l{text-align:left}.vmr-tbl thead th.band{background:#FCE4D6;color:#1F3864;font-size:13px}",
      ".vmr-tbl thead th.bandm{background:#E2EFDA;color:#047857;font-size:13px}",
      ".vmr-tbl thead th .vmr-h{display:flex;align-items:flex-end;gap:6px;justify-content:space-between}",
      ".vmr-fb{border:1px solid #9aa4b2;background:#fff;border-radius:3px;padding:0 4px;font-size:10px;line-height:16px;cursor:pointer;color:#1F3864}",
      ".vmr-fb:hover{background:#DBEAFE}.vmr-fb.on{background:#2563EB;border-color:#2563EB;color:#fff}",
      ".vmr-tbl td{text-align:center;font-variant-numeric:tabular-nums}.vmr-tbl td.l{text-align:left}",
      ".vmr-tbl td.hit{cursor:pointer;text-decoration:underline dotted;color:#1d4ed8}.vmr-tbl td.hit:hover{background:#DBEAFE}",
      ".vmr-tbl td.sel{background:#BFDBFE!important}.vmr-tbl td.warn{color:#C00000;font-weight:700}",
      ".vmr-tbl tr.tot td{background:#FFF2CC;font-weight:700}.vmr-tbl tr.dv td{background:#EDF2F9;font-weight:700;border-top:2px solid #000}",
      ".vmr-tbl tr.dv td.l:first-child{cursor:pointer}.vmr-tbl td.z{color:#b6bdc7}",
      ".vmr-tbl tbody tr:hover td{background:#F1F4F8}",
      ".vmr-chips{display:flex;flex-wrap:wrap;gap:6px;padding:0 14px 8px;font-size:12px}",
      ".vmr-chip{display:inline-flex;gap:6px;align-items:center;background:#DBEAFE;color:#1d4ed8;border-radius:12px;padding:2px 4px 2px 10px}",
      ".vmr-chip button{border:0;background:transparent;color:#1d4ed8;cursor:pointer;font-size:14px;line-height:1}",
      ".vmr-tag{display:inline-block;padding:1px 7px;border-radius:9px;font-size:11px;font-weight:700}",
      ".vmr-tag.PLANNED{background:#E2EFDA;color:#047857}.vmr-tag.ADHOC{background:#FFF2CC;color:#B45309}",
      ".vmr-tag.CONFIRMED{background:#DBEAFE;color:#1d4ed8}.vmr-tag.PENDING{background:#FFF2CC;color:#B45309}",
      ".vmr-tag.CANCELLED,.vmr-tag.REJECTED{background:#FDE2E2;color:#C00000}",
      ".dg td.vmr-warn{color:#C00000;font-weight:700}",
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
  function blank(v) { return v === null || v === undefined || v === ""; }

  // The detailed columns. key = text column (left, value list); fmt int = number; date = ISO date shown dd-mm-yyyy; tag = pill.
  var COLS = [
    { k: "no", h: "APPT NO", key: 1 }, { k: "vd", h: "VISIT DATE", key: 1, date: 1 }, { k: "slot", h: "SLOT", key: 1 },
    { k: "st", h: "STATUS", key: 1, tag: 1 }, { k: "stn", h: "STATION NO", fmt: "int" }, { k: "am", h: "ACCOUNT MANAGER", key: 1 },
    { k: "vc", h: "VND CD", key: 1 }, { k: "vn", h: "VENDOR", key: 1 }, { k: "city", h: "CITY", key: 1 }, { k: "div", h: "DIV", key: 1 },
    { k: "sub", h: "SUB DIV", key: 1 }, { k: "cat", h: "CATEGORY", key: 1 }, { k: "met", h: "PERSON MET", key: 1 },
    { k: "ptm", h: "PERSON TO MEET (SRM)", key: 1 }, { k: "mtype", h: "MEETING TYPE", key: 1 }, { k: "book", h: "BOOKING", key: 1, tag: 1 },
    { k: "bdays", h: "BOOKED DAYS AHEAD", fmt: "int" }, { k: "ppt", h: "PPT NO", key: 1 }, { k: "ta", h: "ARTICLES TOTAL", fmt: "int" },
    { k: "aa", h: "ARTICLES APPROVED", fmt: "int" }, { k: "ar", h: "ARTICLES REJECTED", fmt: "int" }, { k: "smp", h: "SAMPLES LEFT IN HO", fmt: "int" },
    { k: "vin", h: "VENDOR IN", key: 1 }, { k: "vout", h: "VENDOR OUT", key: 1 }, { k: "bin", h: "BUYER IN", key: 1 }, { k: "bout", h: "BUYER OUT", key: 1 },
    { k: "tat", h: "VENDOR TAT (MIN)", fmt: "int", warn: 60 }, { k: "wait", h: "WAIT VENDOR IN → BUYER IN (MIN)", fmt: "int" },
    { k: "mmin", h: "MEETING (MIN)", fmt: "int" }, { k: "purpose", h: "PURPOSE OF VISIT", key: 1 }, { k: "rem", h: "REMARKS", key: 1 }];
  var DEF = {}; COLS.forEach(function (c) { DEF[c.k] = c; });

  // MIS.Grid over rows already in the browser (same rules as inv-dashboard's localGrid): header value lists + conditions, sort,
  // paging done here. g.rows() = every filtered row in the grid's sort order (for the Excel).
  function passCond(v, c) {
    var x = Number(v), a = Number(c.v1), b = Number(c.v2), sv = String(v == null ? "" : v).toLowerCase(), t = String(c.v1 == null ? "" : c.v1).toLowerCase();
    var numeric = !blank(v) && isFinite(x) && c.v1 !== "" && isFinite(a);
    switch (c.op) {
      case "blank": return blank(v); case "nonblank": return !blank(v);
      case "eq": return numeric ? x === a : sv === t; case "ne": return numeric ? x !== a : sv !== t;
      case "gt": return numeric && x > a; case "gte": return numeric && x >= a; case "lt": return numeric && x < a; case "lte": return numeric && x <= a;
      case "between": return !blank(v) && isFinite(x) && x >= Math.min(a, b) && x <= Math.max(a, b);
      case "contains": return sv.indexOf(t) >= 0; case "not_contains": return sv.indexOf(t) < 0;
      case "starts": return sv.indexOf(t) === 0; case "ends": return t === "" || sv.slice(-t.length) === t;
      default: return true;
    }
  }
  function localGrid(box, o) {
    if (!M.store.get("grid." + o.id)) M.store.set("grid." + o.id, { pin: 2 });   // APPT NO + VISIT DATE frozen, the rest scrolls
    function shown(gs) {
      var rows = o.rows();
      Object.keys(gs.filters || {}).forEach(function (c) {
        var vals = (gs.filters[c] || []).map(String); if (!vals.length) return;
        rows = rows.filter(function (r) { return vals.indexOf(blank(r[c]) ? "(blank)" : String(r[c])) >= 0; });
      });
      (gs.conds || []).forEach(function (c) { rows = rows.filter(function (r) { return passCond(r[c.col], c); }); });
      if (gs.sort_col) {
        var k = gs.sort_col, dir = gs.sort_dir === "desc" ? -1 : 1;
        rows = rows.slice().sort(function (a, b) {
          var x = a[k], y = b[k]; if (blank(x)) return 1; if (blank(y)) return -1;
          return (typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y))) * dir;
        });
      }
      return rows;
    }
    var g = M.Grid(box, {
      id: o.id, title: o.title, tools: o.tools, limit: 100, pageSizes: [50, 100, 200, 500, 1000], sort_col: o.sort_col, sort_dir: o.sort_dir || "desc",
      isKey: function (c) { return !!(DEF[c] && DEF[c].key); },
      format: function (c) { return DEF[c] ? (DEF[c].key ? "text" : DEF[c].fmt) : undefined; },
      label: function (c) { return DEF[c] ? DEF[c].h : M.label(c); },
      fetch: function (gs) {
        var rows = shown(gs), from = (gs.page - 1) * gs.limit;
        return Promise.resolve({ columns: COLS.map(function (c) { return c.k; }), rows: rows.slice(from, from + gs.limit), total: rows.length });
      },
      values: function (c) {
        var cnt = {}; o.rows().forEach(function (r) { var v = blank(r[c]) ? "(blank)" : String(r[c]); cnt[v] = (cnt[v] || 0) + 1; });
        var d = DEF[c] || {};
        return Promise.resolve(Object.keys(cnt).sort(function (a, b) {
          return d.fmt === "int" && a !== "(blank)" && b !== "(blank)" ? Number(a) - Number(b) : a.localeCompare(b);
        }).map(function (v) { return { value: v, label: d.date && v !== "(blank)" ? dt(v) : v, count: cnt[v] }; }));
      },
      cell: function (td, c, v) {
        var d = DEF[c]; if (!d) return;
        if (d.date) td.textContent = dt(v);
        else if (d.tag && v) M.clear(td).appendChild(el("span", { "class": "vmr-tag " + v, text: v }));
        if (d.warn && Number(v) > d.warn) td.className += " vmr-warn";
      },
      exports: [{ label: "Excel - the filtered rows, in this order", fn: function () { o.excel(shown(g.state())); } }]
    });
    g.rows = function () { return shown(g.state()); };
    g.reload(true);
    return g;
  }

  function note(box, what) {
    box.innerHTML = "<b>Data</b>: SRM portal → Appointments (approved appointments) and the meeting report filled at HO, copied to Snowflake at 07:30, 10:30, 13:30 and 16:30 IST. " +
      (what === "sum"
        ? "Counts meetings done (meeting report with a vendor in time) by the meeting date; <b>TD</b> = the as-of day, <b>MTD</b> = the month up to it. " +
          "<b>PLANNED</b> = booked 1 or more days before the visit; <b>ADHOC</b> = booked the same day or a walk-in. <b>MEETING TAT</b> = vendor in to vendor out. " +
          "<b>PPT NOT DONE</b> = no PPT no. on the meeting report. <b>▾</b> on DIV / SUB DIV = Excel-style filter; a click on a count lists those meetings."
        : "The portal's Approved summary: approved appointments by visit date (default this month) with their meeting report. " +
          "Every heading has an Excel-style filter (value list + conditions) and sorts on a click; <b>Columns</b> hides, orders and freezes; " +
          "<b>Excel</b> downloads exactly the filtered rows.");
  }
  function excelRows(st, rows) {
    M.toast("Generating Excel…");
    var body = {}; PARAMS.forEach(function (k) { body[k] = st[k] || ""; });
    body.nos = rows.map(function (r) { return r.no; });
    return M.download("POST", API + "/xlsx", body, "VENDOR_MEETING_DETAILED.xlsx")
      .then(function (f) { M.toast("Downloaded " + f, "ok"); }, function (e) { M.toast("Excel failed: " + e.message, "bad"); });
  }

  // ── shared top bar: the chosen date inputs and selects, Reset / Refresh / Excel ─────────────────────────────────────────────────
  function topBar(dates, selects, h) {
    var bar = el("div", { "class": "vmr-bar" }), din = {}, sel = {};
    dates.forEach(function (x) {
      var i = el("input", { type: "date", "aria-label": x[1] }); din[x[0]] = i;
      i.addEventListener("change", function () { h.set(x[0], i.value); });
      bar.appendChild(el("label", {}, [x[1], i]));
    });
    selects.forEach(function (x) {
      var s = el("select", { "aria-label": x[1] }); sel[x[0]] = s;
      s.addEventListener("change", function () { h.set(x[0], s.value); });
      bar.appendChild(el("label", {}, [x[1], s]));
    });
    var asof = el("span", { "class": "asof" });
    var reset = el("button", { type: "button", "class": "btn sm", text: "✕ Reset" }), refresh = el("button", { type: "button", "class": "btn sm", text: "↻ Refresh" });
    var xl = el("button", { type: "button", "class": "btn sm primary", text: "⤓ Excel" });
    reset.addEventListener("click", h.reset); refresh.addEventListener("click", function () { h.load(true); }); xl.addEventListener("click", h.excel);
    [el("span", { "class": "sp" }), asof, reset, refresh, xl].forEach(function (x) { bar.appendChild(x); });
    return {
      el: bar,
      fill: function (data, st) {
        Object.keys(sel).forEach(function (k) {
          var s = sel[k]; M.clear(s);
          if (k === "status") s.appendChild(el("option", { value: "CONFIRMED", text: "Approved (confirmed)" }));
          s.appendChild(el("option", { value: k === "status" ? "ALL" : "", text: "All" }));
          (data.options[k] || []).forEach(function (o) { if (!(k === "status" && o === "CONFIRMED")) s.appendChild(el("option", { value: o, text: o })); });
          s.value = st[k] || "";
        });
        if (din.asof) din.asof.value = data.as_of;
        if (din.dfrom) din.dfrom.value = data.from;
        if (din.dto) din.dto.value = data.to;
        asof.textContent = "SRM copied " + (data.loaded || "-") + " IST";
      }
    };
  }
  function section(title) {
    var sec = el("details", { "class": "vmr-sec", open: "open" });
    sec.head = function (count, extra) {
      M.clear(sec);
      sec.appendChild(el("summary", {}, [el("span", { text: title }), el("span", { "class": "c", text: count })].concat(extra || []).concat([el("span", { "class": "ch", text: "⌃" })])));
    };
    return sec;
  }
  function qsOf(st) { return PARAMS.map(function (k) { return k + "=" + encodeURIComponent(st[k] || ""); }).join("&"); }

  // ── ONE LINER: VENDOR MEETING SUMMARY - TIME HIERARCHY ──────────────────────────────────────────────────────────────────────
  M.page("vmeet-oneliner", {
    render: function (ctx) {
      css();
      var KEY = "vmeetsum1.state", st = { asof: "", am: "", div: "", sub: "" }, saved = M.store.get(KEY);
      if (saved && typeof saved === "object") ["am", "div", "sub"].forEach(function (k) { if (typeof saved[k] === "string") st[k] = saved[k]; });
      ["asof", "am", "div", "sub"].forEach(function (k) { var v = M.qs && M.qs(k); if (v) st[k] = v; });
      M.setHeader({ title: "VENDOR MEETING SUMMARY - TIME HIERARCHY", sub: "SRM portal vendor meetings at HO: DIV > SUB DIV for TD and MTD - meetings done, planned / adhoc, TAT > 1 hr, PPT not done.",
        actions: [], tiles: [], crumbs: [{ label: "PO COMT › VENDOR MEETING › MEETING", href: "/" }, { label: "VENDOR MEETING SUMMARY", href: "/mis/vmeet-oneliner" }] });
      var data = null, pick = null, folded = {}, drill = null;
      var bar = topBar([["asof", "AS OF"]], [["am", "ACCOUNT MANAGER"]], {
        set: function (k, v) { st[k] = v; pick = null; load(); },
        reset: function () { st = { asof: "", am: "", div: "", sub: "" }; pick = null; load(); },
        load: function (f) { load(f); },
        excel: function () { window.location.href = API + "/xlsx?view=summary&" + qsOf(st); }
      });
      var sumSec = section("Summary · Time Hierarchy"), drSec = section("Meetings"), nt = el("div", { "class": "vmr-note" });
      drSec.style.display = "none";
      ctx.main.appendChild(el("div", { "class": "vmr" }, [bar.el, sumSec, drSec, nt]));

      // Excel-style header filter on DIV / SUB DIV: a searchable checklist; the choice goes to the server (div / sub = a|b|c)
      function headFilter(btn, k, label) {
        var vals = (data.sum_options || {})[k] || [], cur = st[k] ? st[k].split("|") : [];
        var cl = M.checklist([{ items: vals }], cur, { height: "260px", prettify: false, placeholder: "Search " + label });
        var ok = el("button", { type: "button", "class": "btn primary sm", text: "Apply" }), clr = el("button", { type: "button", "class": "btn sm", text: "Clear" });
        M.popover(btn, [el("div", { "class": "pop-h" }, [el("b", { text: label })]), el("div", { "class": "pop-b" }, [cl.el]), el("div", { "class": "pop-f" }, [clr, ok])]);
        ok.addEventListener("click", function () {
          var v = cl.get(); st[k] = v.length && v.length < vals.length ? v.join("|") : "";
          if (k === "div") st.sub = ""; M.closePop(); pick = null; load();
        });
        clr.addEventListener("click", function () { st[k] = ""; if (k === "div") st.sub = ""; M.closePop(); pick = null; load(); });
      }
      function th(text, k) {
        var on = !!st[k], b = el("button", { type: "button", "class": "vmr-fb" + (on ? " on" : ""), text: "▾", title: "Filter " + text, "aria-label": "Filter " + text });
        b.addEventListener("click", function (e) { e.stopPropagation(); headFilter(b, k, text); });
        return el("th", { rowspan: 2, "class": "l" }, el("div", { "class": "vmr-h" }, [el("span", { text: text }), b]));
      }
      function chips() {
        var box = el("div", { "class": "vmr-chips" });
        [["div", "DIV"], ["sub", "SUB DIV"]].forEach(function (x) {
          if (!st[x[0]]) return;
          var rm = el("button", { type: "button", "aria-label": "Remove filter", text: "×" });
          rm.addEventListener("click", function () { st[x[0]] = ""; if (x[0] === "div") st.sub = ""; pick = null; load(); });
          box.appendChild(el("span", { "class": "vmr-chip" }, [x[1] + ": " + st[x[0]].split("|").join(", "), rm]));
        });
        return box.childNodes.length ? box : null;
      }
      function isPick(g, p, k) { return pick && pick.div === g.div && pick.sub === g.sub && pick.p === p && pick.k === k; }
      function drawSum() {
        var t = data.grid[0];
        sumSec.head("TD " + dt(data.as_of) + ": " + n(t.td.done) + " meetings · MTD " + dt(data.mstart) + " to " + dt(data.as_of) + ": " + n(t.mtd.done));
        var c = chips(); if (c) sumSec.appendChild(c);
        var tb = el("table", { "class": "vmr-tbl sm" }), h1 = el("tr"), h2 = el("tr"), b = el("tbody");
        h1.appendChild(th("DIV", "div")); h1.appendChild(th("SUB DIV", "sub"));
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
                drawSum(); drawDrill();
                if (pick) drSec.scrollIntoView({ behavior: "smooth", block: "start" });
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
      function drillRows() {
        if (!pick) return [];
        var a = pick.p === "td" ? data.as_of : data.mstart;
        return data.summ.filter(function (m) {
          return m.md >= a && m.md <= data.as_of && m.k.indexOf(pick.k) >= 0 && (pick.div === "Total" || m.div === pick.div) && (!pick.sub || m.sub === pick.sub);
        });
      }
      function drawDrill() {
        if (!pick) { drSec.style.display = "none"; return; }
        drSec.style.display = ""; drSec.open = true;
        var rows = drillRows(), clr = el("button", { type: "button", "class": "btn sm clr", text: "✕ Close" });
        clr.addEventListener("click", function (e) { e.preventDefault(); pick = null; drawSum(); drawDrill(); });
        drSec.head(n(rows.length) + " · " + [pick.div === "Total" ? "all DIV" : pick.div, pick.sub, pick.p.toUpperCase(), pick.t].filter(Boolean).join(" · ") + " (by meeting date)", [clr]);
        var box = el("div", { "class": "vmr-g" }); drSec.appendChild(box);
        drill = localGrid(box, { id: "vmeet-drill", title: "", rows: function () { return rows; }, sort_col: "vin", sort_dir: "desc",
          excel: function (r) { excelRows(st, r); } });
      }
      function load(fresh) {
        M.store.set(KEY, { am: st.am, div: st.div, sub: st.sub });
        return M.get(API + "?" + qsOf(st) + (fresh ? "&refresh=1" : "")).then(function (d) {
          if (!ctx.alive()) return; data = d; bar.fill(d, st); drawSum(); drawDrill(); note(nt, "sum");
        }).catch(function (e) { nt.textContent = "Could not load the report: " + (e && e.message || e); });
      }
      nt.textContent = "Loading…";
      return load();
    }
  });

  // ── DETAILED: VENDOR MEETING DETAILED REPORT (Excel-style grid) ─────────────────────────────────────────────────────────────
  M.page("vmeet-report", {
    render: function (ctx) {
      css();
      var KEY = "vmeetdet1.state", st = { status: "CONFIRMED", dfrom: "", dto: "" }, saved = M.store.get(KEY);
      if (saved && typeof saved.status === "string") st.status = saved.status;
      ["dfrom", "dto", "status"].forEach(function (k) { var v = M.qs && M.qs(k); if (v) st[k] = v; });
      M.setHeader({ title: "VENDOR MEETING DETAILED REPORT", sub: "SRM portal Appointments > Approved summary: approved appointments with their meeting report, in an Excel-style grid.",
        actions: [], tiles: [], crumbs: [{ label: "PO COMT › VENDOR MEETING › MEETING", href: "/" }, { label: "VENDOR MEETING DETAILED REPORT", href: "/mis/vmeet-report" }] });
      var data = null, grid = null;
      var bar = topBar([["dfrom", "VISIT FROM"], ["dto", "TO"]], [["status", "STATUS"]], {
        set: function (k, v) { st[k] = v; load(); },
        reset: function () { st = { status: "CONFIRMED", dfrom: "", dto: "" }; load(); },
        load: function (f) { load(f); },
        excel: function () { if (grid) excelRows(st, grid.rows()); }
      });
      var sec = section("Detailed · Approved Appointments & Meeting Reports"), box = el("div", { "class": "vmr-g" }), nt = el("div", { "class": "vmr-note" });
      ctx.main.appendChild(el("div", { "class": "vmr" }, [bar.el, sec, nt]));
      function load(fresh) {
        M.store.set(KEY, { status: st.status });
        return M.get(API + "?" + qsOf(st) + (fresh ? "&refresh=1" : "")).then(function (d) {
          if (!ctx.alive()) return; data = d; bar.fill(d, st);
          sec.head(n(d.list.length) + " · visit date " + dt(d.from) + " to " + dt(d.to) + (st.status && st.status !== "ALL" ? " · " + st.status.toLowerCase() : ""));
          M.clear(box); sec.appendChild(box);
          grid = localGrid(box, { id: "vmeet-detail", title: "", rows: function () { return data.list; }, sort_col: "vd", sort_dir: "desc",
            excel: function (r) { excelRows(st, r); } });
          note(nt, "det");
        }).catch(function (e) { nt.textContent = "Could not load the report: " + (e && e.message || e); });
      }
      nt.textContent = "Loading…";
      return load();
    }
  });
})();
