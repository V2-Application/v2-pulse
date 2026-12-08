// Report builder (/report-builder): Dynamic reports > Report grid / Analysis grid.
// 1. Department: a chip per department; its data sets are the BI datasets (/api/v1/bi/datasets) whose code matches the
//    department's pattern (DEPTS). Only data sets the user may open are listed, so a department with none is hidden.
// 2. Filters: the data set's fields are sorted into four hierarchies - time, product, plant and parameter - by name
//    (hierOf). Each hierarchy sets the row level ("—" = leave it out) and filters its values. Measures named
//    <period>_<kpi> (td_sale_v, mtd_sale_v ...) fold into one KPI with a Period picker in the time hierarchy.
// 3. Report type: Report or Gap x One liner (rows at the chosen level only) or Detailed (the chosen level and every
//    level above it in its hierarchy, plus name columns). Gap types flag rows by a gap rule and can hide the rest.
// 4. KPI groups: like Power BI's field groups - Sales, Stock (inventory), Margin, Plan, Gap, Allocation, Counts -
//    sorted by name (groupOf). A group chip adds or removes all its columns; "Choose columns" picks single ones.
//    Columns can be dragged to reorder or removed with x. Saved views keep all of it (/api/v1/rbuilder/views).
// Numbers come from /api/v1/bi/query, so store scope, the cache and Pulse Mart apply as on every dynamic report.
// The engine takes 20 measures per query: more columns are fetched in chunks that each carry the lead KPI (the sort),
// and merged on the row key. Grand totals come from the same query without row fields, so ratios total correctly.
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var MAXM = 19;            // measures per query besides the lead KPI (the engine allows 20)
  var SHOW = 500;           // rows drawn at once
  var PIVOT_MAX = 24;

  var DEPTS = [
    { key: "retail", name: "Retail", re: /^(mis_nav_st_var_art|dfs_sale|mrst_one_liner|rxl_|hero_|analytics$|mis_bill_wise|mis_st_mop_wise|mis_cashier|mis_head_cashier|gapstatus_|karma|ai_suggestions|mst_lysp)/,
      first: ["mis_nav_st_var_art", "dfs_sale", "mrst_one_liner_excel"] },
    { key: "inventory", name: "Inventory", re: /^(inv_|mis_nav_st_var_art|auditstk|bm_art_colour_stock)/, first: ["mis_nav_st_var_art", "inv_vertical"] },
    { key: "planning", name: "Planning", re: /^(bm_|mrst_|annplan|mst_lysp|fixgap|alc_mrst)/ },
    { key: "allocation", name: "Allocation", re: /^alc_/ },
    { key: "scm", name: "SCM", re: /^(wm_|co_|msa_|auditprd|inv_fa)/ },
    { key: "bm", name: "B&M", re: /^(srm_|src_|po_|vnd_|vendor|prgrc)/ },
    { key: "mdm", name: "MDM", re: /^(mdm_|mst_article)/ },
    { key: "finance", name: "Finance", re: /^(fin_|mis_ax|mis_mop|mis_article|expsale|elec_|mancost|powerfuel|rentplan|travelplan|bank)/ },
    { key: "hr", name: "HR", re: /^(hr_|mst_esic|mst_uan|karma_emp)/ },
    { key: "bd", name: "BD", re: /^bd_/ },
    { key: "marketing", name: "Marketing", re: /^mkt_/ },
    { key: "other", name: "Other", re: null }
  ];
  var HIERS = [["time", "Time hierarchy"], ["product", "Product hierarchy"], ["plant", "Plant hierarchy"], ["param", "Parameter hierarchy"]];
  // Hierarchy chains, top to bottom. A field in its chain is a level (Detailed adds the levels above it); any other
  // field of the hierarchy is an attribute (no levels above).
  var CHAIN = {
    time: ["fy", "year", "fq", "quarter", "month_end", "month", "week", "report_date", "as_of", "date", "day"],
    product: ["segment", "seg", "division", "div", "sub_division", "sub_div", "major_category", "mj", "mc_code", "gen_article", "gen_art", "article", "art", "var_art", "colour", "clr", "size", "sz"],
    plant: ["zone", "region", "cluster_head", "cluster", "state", "rdc", "hub", "store", "st_cd", "site", "plant"]
  };
  var PERIODS = [["td", "TD"], ["l7d", "L7D"], ["mtd", "MTD"], ["l4w", "L4W"], ["qtr", "QTR"], ["l3m", "L3M"], ["l6m", "L6M"], ["ytd", "YTD"],
                 ["l12m", "L12M"], ["lysp_month", "LYSP month"], ["lysp_ssn", "LYSP season"], ["lymtd", "LY MTD"], ["lytd", "LYTD"]];
  var PLABEL = {}; PERIODS.forEach(function (p) { PLABEL[p[0]] = p[1]; });
  var PBYLEN = PERIODS.map(function (p) { return p[0]; }).sort(function (a, b) { return b.length - a.length; });
  var GROUPS = ["Sales", "Stock", "Margin", "Plan", "Gap", "Allocation", "Counts", "Other"];
  var GROUP_TOKENS = [
    ["Gap", ["gap", "short", "shortage", "excess", "exc", "fill", "fr", "neg", "negative", "diff", "difference", "mismatch", "variance"]],
    ["Allocation", ["alc", "alloc", "allocated", "allocation", "hold"]],
    ["Plan", ["pl", "plan", "planned", "bgt", "budget", "tgt", "target", "mbq", "display", "disp", "otb"]],
    ["Margin", ["gm", "gp", "margin", "disc", "discount", "markdown"]],
    ["Sales", ["sale", "sales", "sold", "nsv", "bills", "bill", "upt", "atv", "psf", "footfall", "revenue"]],
    ["Stock", ["stk", "stock", "soh", "k", "inv", "inventory", "cl", "op", "wm", "hub", "bcg", "ptl", "prd", "msa", "intransit", "git", "closing", "opening"]],
    ["Counts", ["stores", "articles", "count", "rows", "cnt", "skus", "vars", "mjs", "categories"]]
  ];
  var GAP_DEFAULT = { gt: ">", ge: "≥", lt: "<", le: "≤", eq: "=", ne: "≠" };

  var S = {
    all: [], dept: null, ds: null, m: null, grid: "report", type: "report_one",
    lvl: { time: "", product: "", plant: "" }, extra: [], f: {}, range: { from: "", to: "" }, periods: [],
    items: [], hide: {}, order: [], pivot: "", gap: { rule: "", key: "", op: "gt", val: 0 }, gapOnly: true,
    lakh: false, limit: 2000, res: null, sort: null, q: "", shown: SHOW, cf: {},
    views: [], view: null, canSave: false, canShare: false, local: false, seq: 0
  };

  // ---------------------------------------------------------------- helpers
  function esc(v) {
    // 08-Dec-2026 security: the single quote is encoded too (defence in depth for attribute values)
    return String(v == null ? "" : v).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function toks(s) { return String(s || "").toLowerCase().split(/[^a-z0-9]+/).filter(Boolean); }
  function has(t, list) { for (var i = 0; i < list.length; i++) if (t.indexOf(list[i]) >= 0) return true; return false; }
  function csrf() { var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/); return m ? decodeURIComponent(m[1]) : ""; }
  function api(method, path, body) {
    var o = { method: method, credentials: "same-origin", headers: { Accept: "application/json" } };
    if (body !== undefined) { o.body = JSON.stringify(body); o.headers["Content-Type"] = "application/json"; }
    if (method !== "GET") o.headers["X-CSRF-Token"] = csrf();
    return fetch(path, o).then(function (r) {
      if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
      return r.json().catch(function () { return {}; }).then(function (b) {
        if (!r.ok) { var e = new Error(b.detail || b.title || ("The server answered " + r.status + ".")); e.status = r.status; throw e; }
        return b;
      });
    });
  }
  function toast(msg, bad) {
    var t = $("toast"); t.textContent = msg; t.className = "toast" + (bad ? " bad" : ""); t.hidden = false;
    clearTimeout(toast.t); toast.t = setTimeout(function () { t.hidden = true; }, 3500);
  }
  var inr0 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
  var inr2 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
  var one = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  function isPct(c) { return c.format === "pct" || c.format === "percent"; }
  function isNumFmt(c) { return c.kind === "measure" && c.format !== "text" && c.format !== "date" && c.format !== "link"; }
  function scaleOf(c) {
    if (!S.lakh || isPct(c) || c.agg === "ratio" || c.agg === "growth") return 1;
    var k = c.key || "", l = (c.label || "").toLowerCase();
    if (c.format === "inr" || /_v(_|$)|_val(ue)?(_|$)/.test(k) || /value|amount|₹/.test(l)) return 1e5;
    if (/_q(_|$)|_qty(_|$)/.test(k) || /\bqty\b|quantity/.test(l)) return 1e3;
    return 1;
  }
  function fmtVal(v, c) {
    if (v === null || v === undefined || v === "") return "—";
    if (c.kind === "dim" || !isNumFmt(c)) return esc(c.type === "date" ? String(v).slice(0, 10) : v);
    var n = Number(v);
    if (!isFinite(n)) return esc(v);
    if (isPct(c)) return one.format(Math.abs(n) > 1.5 && c.format === "percent" ? n : n * 100) + "%";
    var s = scaleOf(c);
    if (s !== 1) return one.format(n / s) + (s === 1e5 ? " L" : " K");
    var t = Math.abs(n) >= 100 || c.format === "count" ? inr0.format(n) : inr2.format(n);
    return c.format === "inr" ? "₹" + t : t;
  }

  // ---------------------------------------------------------------- data set model
  function hierOf(dim) {
    var k = dim.key, t = toks(k);
    if (/^m_/.test(k)) return "param";
    if (has(t, ["vendor", "vdr", "supplier"])) return "param";
    if (/^(st|store)_/.test(k)) return "plant";
    if (dim.grain || has(t, ["date", "dt", "week", "month", "quarter", "year", "fy", "fq", "day", "period", "session", "asof"]) ||
        k === "as_of" || k === "ars_run") return "time";
    if (has(t, ["segment", "seg", "division", "div", "sub", "major", "category", "mj", "mc", "gen", "article", "art", "size", "sz",
                "colour", "color", "clr", "mrp", "season", "ssn", "matnr", "range", "brand"])) return "product";
    if (has(t, ["zone", "region", "cluster", "state", "store", "st", "plant", "rdc", "site", "hub", "city", "dc", "sloc", "location",
                "werks", "branch"])) return "plant";
    return "param";
  }
  function groupOf(mz) {
    if (mz.format === "text" || mz.format === "date" || mz.format === "link") return "Other";
    var t = toks(mz.key + " " + mz.label);
    for (var i = 0; i < GROUP_TOKENS.length; i++) if (has(t, GROUP_TOKENS[i][1])) return GROUP_TOKENS[i][0];
    return "Other";
  }
  function periodOf(key) {
    for (var i = 0; i < PBYLEN.length; i++) if (key.indexOf(PBYLEN[i] + "_") === 0) return PBYLEN[i];
    return null;
  }
  function cap(s) { s = String(s || "").trim(); return s.charAt(0).toUpperCase() + s.slice(1); }

  function model(d) {
    var dims = d.dimensions.map(function (x, i) { return Object.assign({ h: hierOf(x), i: i }, x); });
    var byKey = {}; dims.forEach(function (x) { byKey[x.key] = x; });
    var comp = {}, isComp = {};
    dims.forEach(function (x) {
      var b = x.key.replace(/_(code|cd)$/, "");
      [x.key + "_name", x.key + "_desc", b + "_name", b + "_desc", b + "_full_name"].some(function (c) {
        if (c !== x.key && byKey[c]) { comp[x.key] = c; isComp[c] = true; return true; }
        return false;
      });
    });
    var levels = { time: [], product: [], plant: [], param: [] };
    dims.forEach(function (x) { if (!isComp[x.key]) levels[x.h].push(x); });
    Object.keys(CHAIN).forEach(function (h) {
      var ch = CHAIN[h];
      levels[h].sort(function (a, b) {
        var ra = ch.indexOf(a.key), rb = ch.indexOf(b.key);
        ra = ra < 0 ? 100 + a.i : ra; rb = rb < 0 ? 100 + b.i : rb;
        return ra - rb;
      });
    });
    // KPI items: <period>_<base> measures with 2+ periods fold into one item
    var fams = {}, plain = [];
    d.measures.forEach(function (x) {
      var p = periodOf(x.key);
      if (p) { var b = x.key.slice(p.length + 1); (fams[b] = fams[b] || []).push({ p: p, m: x }); } else plain.push(x);
    });
    var items = [], periods = {};
    Object.keys(fams).forEach(function (b) {
      var f = fams[b];
      if (f.length < 2) { f.forEach(function (y) { plain.push(y.m); }); return; }
      var mem = {}; f.forEach(function (y) { mem[y.p] = y.m.key; periods[y.p] = true; });
      var lab = f[0].m.label.replace(/^\s*(TD|MTD|QTR|L7D|L4W|L3M|L6M|L12M|YTD|LYTD|LY\s*MTD|LYMTD|LYSP(\s*(season|ssn|month))?)\b(\s*\([^)]*\))?[\s:-]*/i, "");
      items.push({ id: "f:" + b, label: cap(lab || b), group: groupOf({ key: b, label: lab, format: f[0].m.format }), fam: mem, m: f[0].m });
    });
    plain.forEach(function (x) { items.push({ id: "m:" + x.key, label: x.label, group: groupOf(x), key: x.key, m: x }); });
    var mByKey = {}; d.measures.forEach(function (x) { mByKey[x.key] = x; });
    var pl = PERIODS.map(function (p) { return p[0]; }).filter(function (p) { return periods[p]; });
    var dateDim = null;
    if (d.snapshot_dim && byKey[d.snapshot_dim]) dateDim = byKey[d.snapshot_dim];
    else dims.some(function (x) { if (x.h === "time" && x.type === "date" && !x.grain) { dateDim = x; return true; } return false; });
    return { d: d, dims: dims, byKey: byKey, comp: comp, levels: levels, items: items, mByKey: mByKey, periods: pl, dateDim: dateDim };
  }
  function itemById(id) { return S.m.items.filter(function (x) { return x.id === id; })[0]; }

  // Measure columns of the chosen KPI items, one per selected period for folded KPIs.
  function measureCols(allPeriods) {
    var out = [], pers = allPeriods ? S.m.periods : S.periods;
    S.items.forEach(function (id) {
      var it = itemById(id); if (!it) return;
      if (it.fam) {
        pers.forEach(function (p) {
          if (!it.fam[p]) return;
          var m = S.m.mByKey[it.fam[p]];
          out.push(colOf(m, it.id + "@" + p, PLABEL[p] + " " + it.label, it, p));
        });
      } else out.push(colOf(it.m, it.id, it.label, it, null));
    });
    return out;
  }
  function colOf(m, id, label, it, p) {
    return { id: id, kind: "measure", key: m.key, label: label, short: it.label, period: p, format: m.format, agg: m.agg, group: it.group };
  }

  // Row fields: per hierarchy the chosen level (Detailed: with the chain levels above it), plus name columns and the
  // parameter fields picked as rows.
  function rowDims() {
    var out = [], seen = {};
    function add(k) { if (k && !seen[k] && S.m.byKey[k]) { seen[k] = 1; out.push(k); } }
    var detailed = S.type === "report_detail" || S.type === "gap_detail";
    ["time", "plant", "product"].forEach(function (h) {
      var k = S.lvl[h]; if (!k) return;
      if (detailed) {
        var ch = CHAIN[h], at = ch.indexOf(k);
        if (at >= 0) S.m.levels[h].forEach(function (x) { var r = ch.indexOf(x.key); if (r >= 0 && r < at) { add(x.key); if (S.m.comp[x.key]) add(S.m.comp[x.key]); } });
      }
      add(k); add(S.m.comp[k]);
    });
    S.extra.forEach(function (k) { add(k); add(S.m.comp[k]); });
    return out;
  }

  // ---------------------------------------------------------------- gap rules
  function gapPresets() {
    var out = [], p0 = S.periods[0];
    function pick(group, pref) {
      var its = S.m.items.filter(function (x) { return x.group === group; });
      var hit = its.filter(function (x) { return pref.test(x.id + " " + x.label); })[0] || its[0];
      if (!hit) return null;
      if (hit.fam) { var p = hit.fam[p0] ? p0 : Object.keys(hit.fam)[0]; return { key: hit.fam[p], label: PLABEL[p] + " " + hit.label }; }
      return { key: hit.key, label: hit.label };
    }
    var sale = pick("Sales", /sale_v|sale value/i), stock = pick("Stock", /total|cl_q|closing/i), gm = pick("Margin", /gm_v|gm value/i);
    if (sale && stock) {
      out.push({ id: "sale_nostock", label: "Sale but no stock (" + sale.label + " > 0, " + stock.label + " ≤ 0)", c: [[sale.key, "gt", 0], [stock.key, "le", 0]] });
      out.push({ id: "stock_nosale", label: "Stock but no sale (" + stock.label + " > 0, " + sale.label + " ≤ 0)", c: [[stock.key, "gt", 0], [sale.key, "le", 0]] });
    }
    if (stock) out.push({ id: "neg_stock", label: "Negative stock (" + stock.label + " < 0)", c: [[stock.key, "lt", 0]] });
    if (gm) out.push({ id: "neg_gm", label: "Negative margin (" + gm.label + " < 0)", c: [[gm.key, "lt", 0]] });
    // every Gap-group measure: shortfalls and excess > 0, fill rates below 90%
    var seen = {};
    S.m.items.filter(function (x) { return x.group === "Gap"; }).forEach(function (it) {
      var key = it.fam ? (it.fam[p0] || it.fam[Object.keys(it.fam)[0]]) : it.key;
      if (seen[key]) return; seen[key] = 1;
      var m = S.m.mByKey[key], lab = (it.fam ? PLABEL[periodOf(key)] + " " : "") + it.label;
      if (/fill|fr_|fr$|%/i.test(it.id + " " + it.label) || isPct(m)) {
        var v = isPct(m) ? 0.9 : 90;
        out.push({ id: "m:" + key, label: lab + " below 90%", c: [[key, "lt", v]] });
      } else out.push({ id: "m:" + key, label: lab + " > 0", c: [[key, "gt", 0]] });
    });
    return out;
  }
  function gapConds() {
    if (S.type.indexOf("gap") !== 0) return null;
    if (S.gap.rule === "custom") return S.gap.key ? [[S.gap.key, S.gap.op, Number(S.gap.val) || 0]] : null;
    var p = gapPresets().filter(function (x) { return x.id === S.gap.rule; })[0] || gapPresets()[0];
    return p ? p.c : null;
  }
  function test(v, op, x) {
    if (v === null || v === undefined || v === "") v = 0;
    v = Number(v);
    switch (op) { case "gt": return v > x; case "ge": return v >= x; case "lt": return v < x; case "le": return v <= x; case "eq": return v === x; default: return v !== x; }
  }

  // ---------------------------------------------------------------- departments and data sets
  function deptSets(dep) {
    var taken = {};
    DEPTS.forEach(function (x) { if (x.re) S.all.forEach(function (d) { if (x.re.test(d.code)) taken[d.code] = 1; }); });
    var list = S.all.filter(function (d) { return dep.re ? dep.re.test(d.code) : !taken[d.code]; });
    var first = dep.first || [];
    return list.sort(function (a, b) {
      var ra = first.indexOf(a.code), rb = first.indexOf(b.code);
      ra = ra < 0 ? 99 : ra; rb = rb < 0 ? 99 : rb;
      return ra - rb || a.name.localeCompare(b.name);
    });
  }
  function renderDepts() {
    $("depts").innerHTML = DEPTS.map(function (dp) {
      var n = deptSets(dp).length;
      if (!n) return "";
      return '<button class="chip" type="button" data-dept="' + dp.key + '" aria-pressed="' + (S.dept === dp.key) + '">' + esc(dp.name) + "<small>" + n + "</small></button>";
    }).join("");
  }
  function pickDept(key, keepSrc) {
    S.dept = key; renderDepts();
    var dp = DEPTS.filter(function (x) { return x.key === key; })[0];
    var sets = deptSets(dp);
    $("src").innerHTML = sets.map(function (d) { return '<option value="' + esc(d.code) + '">' + esc(d.name) + "</option>"; }).join("");
    $("srcStep").hidden = false; $("empty").hidden = true;
    var code = keepSrc && sets.some(function (d) { return d.code === keepSrc; }) ? keepSrc : sets[0] && sets[0].code;
    $("src").value = code; pickSource(code);
  }
  function pickSource(code, def) {
    S.ds = code; S.m = model(S.all.filter(function (d) { return d.code === code; })[0]);
    var d = S.m.d;
    $("srcNote").textContent = (d.snapshot_dim ? "Snapshot data set: without a date range it shows the latest day. " : "") + (d.refresh_note || "");
    // raw start: no levels, no columns
    S.lvl = { time: "", product: "", plant: "" }; S.extra = []; S.f = {}; S.range = { from: "", to: "" };
    S.periods = S.m.periods.indexOf("mtd") >= 0 ? ["mtd"] : S.m.periods.slice(0, 1);
    S.items = []; S.hide = {}; S.order = []; S.pivot = ""; S.gap = { rule: "", key: "", op: "gt", val: 0 }; S.res = null; S.sort = null; S.cf = {};
    if (def) applyDef(def);
    $("builder").hidden = false;
    renderAll();
    $("result").innerHTML = '<div class="state"><b>' + (S.items.length ? "Ready" : "Raw grid") + "</b>" +
      (S.items.length ? "Press Run." : "Pick row levels in the hierarchies and a KPI group, then press Run.") + "</div>";
    $("csv").disabled = true;
    syncUrl();
  }

  // ---------------------------------------------------------------- hierarchies
  function renderHiers() {
    $("hiers").innerHTML = HIERS.map(function (h) {
      var key = h[0], lv = S.m.levels[key], nf = 0;
      Object.keys(S.f).forEach(function (k) { if (S.m.byKey[k] && S.m.byKey[k].h === key) nf++; });
      var html = '<div class="card hier" data-h="' + key + '"><h3>' + h[1] + ' <span class="cnt">' + lv.length + " fields</span></h3>";
      if (key !== "param") {
        html += '<label class="l">Row level<select data-lvl="' + key + '"' + (lv.length ? "" : " disabled") + '><option value="">—</option>' +
          lv.map(function (x) {
            var ch = CHAIN[key].indexOf(x.key) >= 0;
            return '<option value="' + esc(x.key) + '"' + (S.lvl[key] === x.key ? " selected" : "") + ">" + esc(x.label) + (ch ? "" : " (attribute)") + "</option>";
          }).join("") + "</select></label>";
      } else {
        html += '<div class="l" style="font-size:12px;color:var(--fg-2)">Row fields</div><div class="pmulti">' +
          S.extra.map(function (k) { return '<span class="fchip"><span>' + esc(S.m.byKey[k].label) + '</span><button type="button" data-unextra="' + esc(k) + '" aria-label="Remove">×</button></span>'; }).join("") +
          '<button class="addf" type="button" data-addextra="1">+ Row field</button></div>';
      }
      if (key === "time" && S.m.periods.length) {
        html += '<div class="l" style="font-size:12px;color:var(--fg-2)">Period</div><div class="periods">' + S.m.periods.map(function (p) {
          return '<button class="chip" type="button" data-period="' + p + '" aria-pressed="' + (S.periods.indexOf(p) >= 0) + '">' + PLABEL[p] + "</button>";
        }).join("") + "</div>";
      }
      if (key === "time" && S.m.dateDim) {
        html += '<div class="l" style="font-size:12px;color:var(--fg-2)">' + esc(S.m.dateDim.label) + ' range</div><div class="daterow">' +
          '<input class="txt" type="date" data-range="from" value="' + esc(S.range.from) + '" aria-label="From"> to ' +
          '<input class="txt" type="date" data-range="to" value="' + esc(S.range.to) + '" aria-label="To"></div>';
      }
      html += '<div class="fchips">' + Object.keys(S.f).filter(function (k) { return S.m.byKey[k] && S.m.byKey[k].h === key; }).map(function (k) {
        var v = S.f[k], t = S.m.byKey[k].label + ": " + (v.length > 2 ? v.slice(0, 2).join(", ") + " +" + (v.length - 2) : v.join(", "));
        return '<span class="fchip" title="' + esc(S.m.byKey[k].label + ": " + v.join(", ")) + '"><span>' + esc(t) + '</span><button type="button" data-unf="' + esc(k) + '" aria-label="Remove filter">×</button></span>';
      }).join("") + "</div>";
      var fdims = S.m.dims.filter(function (x) { return x.h === key; });
      if (fdims.length) html += '<button class="addf" type="button" data-addf="' + key + '">+ Filter' + (nf ? " (" + nf + ")" : "") + "</button>";
      return html + "</div>";
    }).join("");
  }

  // value picker popover
  var pop = null;
  function closePop() { if (pop) { pop.remove(); pop = null; } }
  function openPop(anchor, html, wire) {
    closePop();
    pop = document.createElement("div"); pop.className = "pop"; pop.innerHTML = html;
    document.body.appendChild(pop);
    var r = anchor.getBoundingClientRect();
    // below the anchor, or above it when there is no room; never under the "Ask me a question" button (bottom 80px)
    var room = window.innerHeight - 80, h = pop.offsetHeight;
    var top = r.bottom + 6 + h > room && r.top - 6 - h > 8 ? r.top - 6 - h : Math.max(8, Math.min(r.bottom + 6, room - h));
    pop.style.top = (window.scrollY + top) + "px";
    pop.style.left = Math.max(8, Math.min(window.scrollX + r.left, window.scrollX + document.documentElement.clientWidth - pop.offsetWidth - 8)) + "px";
    wire(pop);
  }
  function filterPop(anchor, h) {
    var dims = S.m.dims.filter(function (x) { return x.h === h; });
    var first = dims.filter(function (x) { return S.lvl[h] === x.key; })[0] || dims[0];
    openPop(anchor, '<h5>Filter · ' + esc(HIERS.filter(function (x) { return x[0] === h; })[0][1]) + '</h5>' +
      '<select id="pDim">' + dims.map(function (x) { return '<option value="' + esc(x.key) + '"' + (x === first ? " selected" : "") + ">" + esc(x.label) + "</option>"; }).join("") + "</select>" +
      '<input class="txt" id="pQ" type="search" placeholder="Search values…">' +
      '<div class="plist" id="pList"><div class="note" style="padding:6px 8px">Loading…</div></div>' +
      '<div class="pacts"><span class="note" id="pN"></span><span><button class="btn" type="button" id="pClear">Clear</button> <button class="btn primary" type="button" id="pOk">Apply</button></span></div>',
      function (el) {
        var picked = {}, t = null;
        function load() {
          var k = el.querySelector("#pDim").value, q = el.querySelector("#pQ").value.trim();
          (S.f[k] || []).forEach(function (v) { picked[k + "\u0001" + v] = 1; });
          el.querySelector("#pList").innerHTML = '<div class="note" style="padding:6px 8px">Loading…</div>';
          api("GET", "/api/v1/bi/datasets/" + encodeURIComponent(S.ds) + "/values?dim=" + encodeURIComponent(k) + "&q=" + encodeURIComponent(q))
            .then(function (b) {
              var vals = (b.data || []).map(function (v) { return v && typeof v === "object" ? (v.value != null ? v.value : v.v) : v; });
              (S.f[k] || []).forEach(function (v) { if (vals.indexOf(v) < 0) vals.unshift(v); });
              el.querySelector("#pList").innerHTML = vals.length ? vals.map(function (v) {
                var on = picked[k + "\u0001" + v];
                return '<label><input type="checkbox" value="' + esc(v) + '"' + (on ? " checked" : "") + "><span>" + esc(v === null ? "(blank)" : v) + "</span></label>";
              }).join("") : '<div class="note" style="padding:6px 8px">No values.</div>';
              count();
            }).catch(function (e) { el.querySelector("#pList").innerHTML = '<div class="note" style="padding:6px 8px">' + esc(e.message) + "</div>"; });
        }
        function count() {
          var k = el.querySelector("#pDim").value, n = Object.keys(picked).filter(function (x) { return x.indexOf(k + "\u0001") === 0; }).length;
          el.querySelector("#pN").textContent = n ? n + " picked" : "All values";
        }
        el.querySelector("#pDim").addEventListener("change", function () { el.querySelector("#pQ").value = ""; load(); });
        el.querySelector("#pQ").addEventListener("input", function () { clearTimeout(t); t = setTimeout(load, 250); });
        el.querySelector("#pList").addEventListener("change", function (e) {
          var k = el.querySelector("#pDim").value, id = k + "\u0001" + e.target.value;
          if (e.target.checked) picked[id] = 1; else delete picked[id];
          count();
        });
        el.querySelector("#pClear").addEventListener("click", function () {
          var k = el.querySelector("#pDim").value;
          Object.keys(picked).forEach(function (x) { if (x.indexOf(k + "\u0001") === 0) delete picked[x]; });
          el.querySelectorAll("#pList input").forEach(function (i) { i.checked = false; }); count();
        });
        el.querySelector("#pOk").addEventListener("click", function () {
          var k = el.querySelector("#pDim").value;
          var vals = Object.keys(picked).filter(function (x) { return x.indexOf(k + "\u0001") === 0; }).map(function (x) { return x.slice(k.length + 1); });
          if (vals.length) S.f[k] = vals.slice(0, 500); else delete S.f[k];
          closePop(); renderHiers(); stale();
        });
        load();
      });
  }
  function extraPop(anchor) {
    var used = rowDims();
    var dims = S.m.dims.filter(function (x) { return used.indexOf(x.key) < 0; });
    openPop(anchor, '<h5>Add a row field</h5><input class="txt" id="eQ" type="search" placeholder="Find a field…">' +
      '<div class="plist" id="eList">' + ["param", "product", "plant", "time"].map(function (h) {
        return dims.filter(function (x) { return x.h === h; }).map(function (x) {
          return '<label data-t="' + esc((x.label + " " + x.key).toLowerCase()) + '"><input type="radio" name="ex" value="' + esc(x.key) + '"><span>' + esc(x.label) + '</span> <small class="note">' + h + "</small></label>";
        }).join("");
      }).join("") + '</div><div class="pacts"><span></span><button class="btn primary" type="button" id="eOk">Add</button></div>',
      function (el) {
        el.querySelector("#eQ").addEventListener("input", function (e) {
          var q = e.target.value.toLowerCase();
          el.querySelectorAll("#eList label").forEach(function (l) { l.hidden = q && l.getAttribute("data-t").indexOf(q) < 0; });
        });
        el.querySelector("#eOk").addEventListener("click", function () {
          var c = el.querySelector("#eList input:checked");
          if (c) { S.extra.push(c.value); }
          closePop(); renderHiers(); stale();
        });
        el.querySelector("#eQ").focus();
      });
  }

  // ---------------------------------------------------------------- report type, gap rule, pivot
  function renderType() {
    document.querySelectorAll("[data-type]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-type") === S.type)); });
    var gap = S.type.indexOf("gap") === 0;
    $("gapbox").hidden = !gap;
    $("typeNote").textContent = (S.type.indexOf("detail") > 0 ? "Detailed: the chosen level with every level above it, and name columns." :
      "One liner: one row per chosen level.") + (gap ? " Gap: rows that break the rule are flagged." : "");
    if (gap) {
      var ps = gapPresets();
      if (!S.gap.rule) S.gap.rule = ps[0] ? ps[0].id : "custom";
      $("gapRule").innerHTML = ps.map(function (p) { return '<option value="' + esc(p.id) + '">' + esc(p.label) + "</option>"; }).join("") + '<option value="custom">Custom rule…</option>';
      $("gapRule").value = S.gap.rule;
      if ($("gapRule").value !== S.gap.rule) { S.gap.rule = $("gapRule").value; }
      $("gapCustom").hidden = S.gap.rule !== "custom";
      $("gapMeasure").innerHTML = S.m.d.measures.filter(function (x) { return isNumFmt({ kind: "measure", format: x.format }); }).map(function (x) {
        return '<option value="' + esc(x.key) + '"' + (S.gap.key === x.key ? " selected" : "") + ">" + esc(x.label) + "</option>";
      }).join("");
      if (!S.gap.key) S.gap.key = $("gapMeasure").value;
      $("gapOp").value = S.gap.op; $("gapVal").value = S.gap.val; $("gapOnly").checked = S.gapOnly;
    }
    $("pivbox").hidden = S.grid !== "analysis";
    if (S.grid === "analysis") {
      var rd = rowDims();
      var opts = (S.m.periods.length > 1 ? '<option value="@period">Period (TD / MTD / …)</option>' : "") +
        S.m.dims.filter(function (x) { return rd.indexOf(x.key) < 0; }).map(function (x) {
          return '<option value="' + esc(x.key) + '">' + esc(x.label) + " · " + x.h + "</option>";
        }).join("");
      $("pivot").innerHTML = '<option value="">— none (same as report grid)</option>' + opts;
      $("pivot").value = S.pivot; if ($("pivot").value !== S.pivot) S.pivot = "";
    }
  }

  // ---------------------------------------------------------------- KPI groups and columns
  function renderKpis() {
    var counts = {};
    S.m.items.forEach(function (x) { var c = counts[x.group] = counts[x.group] || [0, 0]; c[0]++; if (S.items.indexOf(x.id) >= 0) c[1]++; });
    $("kgroups").innerHTML = '<span class="stepk" style="min-width:0">Groups</span>' + GROUPS.filter(function (g) { return counts[g]; }).map(function (g) {
      var c = counts[g], st = c[1] === 0 ? "false" : c[1] === c[0] ? "true" : "mixed";
      return '<button class="chip kpi" type="button" data-group="' + g + '" aria-pressed="' + st + '">' + (g === "Stock" ? "Stock (inventory)" : g) + "<small>" + (c[1] ? c[1] + "/" : "") + c[0] + "</small></button>";
    }).join("") + (S.items.length ? '<button class="addf" type="button" id="kClear">Clear columns</button>' : "");
    var n = measureCols(false).filter(function (c) { return !S.hide[c.id]; }).length;
    $("kpiNote").textContent = S.items.length ? n + " KPI columns" + (S.m.periods.length ? " (" + S.periods.map(function (p) { return PLABEL[p]; }).join(", ") + ")" : "") +
      ". Drag a column header to move it; × removes it." : "Click a group to fill its columns, or Choose columns for single KPIs.";
    if (!$("kpigrid").hidden) renderKpiGrid();
  }
  function renderKpiGrid() {
    var q = $("colq").value.trim().toLowerCase();
    $("kpigrid").innerHTML = GROUPS.map(function (g) {
      var its = S.m.items.filter(function (x) { return x.group === g && (!q || (x.label + " " + x.id).toLowerCase().indexOf(q) >= 0); });
      if (!its.length) return "";
      return '<div class="kg"><h4>' + (g === "Stock" ? "Stock (inventory)" : g) + ' <button type="button" data-gall="' + g + '">all</button></h4>' + its.map(function (x) {
        var on = S.items.indexOf(x.id) >= 0;
        return '<label><input type="checkbox" data-item="' + esc(x.id) + '"' + (on ? " checked" : "") + "><span>" + esc(x.label) +
          (x.fam ? ' <span class="note">· ' + Object.keys(x.fam).length + " periods</span>" : "") + "</span></label>";
      }).join("") + "</div>";
    }).join("") || '<div class="note">No column matches.</div>';
  }
  // A group chip adds the group's key columns: all of a small group, else its totals / closing figures (or the first
  // six). "all" in the column list adds every column of the group.
  function coreItems(g) {
    var its = S.m.items.filter(function (x) { return x.group === g; });
    if (its.length <= 8) return its;
    var core = its.filter(function (x) { return /total|ttl|closing|cl_[qv]\b|_cl_|soh/i.test(x.id + " " + x.label); });
    return (core.length ? core : its).slice(0, 8);
  }
  function toggleGroup(g, force) {
    var its = S.m.items.filter(function (x) { return x.group === g; }).map(function (x) { return x.id; });
    var add = (force ? S.m.items.filter(function (x) { return x.group === g; }) : coreItems(g)).map(function (x) { return x.id; });
    var on = force !== undefined ? force : !its.some(function (id) { return S.items.indexOf(id) >= 0; });
    if (on) add.forEach(function (id) { if (S.items.indexOf(id) < 0) S.items.push(id); unhide(id); });
    else S.items = S.items.filter(function (id) { return its.indexOf(id) < 0; });
    renderKpis(); renderType(); stale();
  }
  function unhide(id) { Object.keys(S.hide).forEach(function (h) { if (h === id || h.indexOf(id + "@") === 0) delete S.hide[h]; }); }

  function renderAll() {
    document.querySelectorAll("[data-grid]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-grid") === S.grid)); });
    $("crumbGrid").textContent = S.grid === "analysis" ? "Analysis grid" : "Report grid";
    if (!S.m) return;
    renderHiers(); renderType(); renderKpis();
    $("lakh").checked = S.lakh; $("limit").value = String(S.limit);
    $("del").hidden = !(S.view && S.view.mine);
  }
  function stale() {
    if (S.res) { var w = $("result").querySelector(".stalenote"); if (!w) $("result").insertAdjacentHTML("afterbegin", '<div class="warnline stalenote">Picks changed — press Run to refresh.</div>'); }
  }

  // ---------------------------------------------------------------- query
  function filters() {
    var out = Object.keys(S.f).filter(function (k) { return S.m.byKey[k] && S.f[k].length; }).map(function (k) { return { dim: k, op: "in", values: S.f[k] }; });
    if (S.m.dateDim && (S.range.from || S.range.to)) {
      var k = S.m.dateDim.key;
      if (S.range.from && S.range.to) out.push({ dim: k, op: "between", values: [S.range.from, S.range.to] });
      else out.push({ dim: k, op: S.range.from ? "gte" : "lte", values: [S.range.from || S.range.to] });
    }
    return out;
  }
  // having: the gap rule as measure conditions, applied by the engine after grouping, so the rows that come back are
  // the gap rows of the whole data set, not of the top N. (A server without it ignores the field; the page still
  // flags rows itself.)
  function chunked(dims, keys, lead, limit, having) {
    var rest = keys.filter(function (k) { return k !== lead; }), parts = [];
    for (var i = 0; i < Math.max(rest.length, 1); i += MAXM) parts.push([lead].concat(rest.slice(i, i + MAXM)).filter(Boolean));
    var f = filters();
    return Promise.all(parts.map(function (ms) {
      var body = { dataset: S.ds, dims: dims, measures: ms, filters: f, limit: limit };
      if (having && having.length) body.having = having;
      if (dims.length && lead) body.sort = { by: lead, dir: S.leadDir || "desc" };
      return api("POST", "/api/v1/bi/query", body).then(function (b) { return b.data; });
    })).then(function (rs) {
      var rows = {}, order = [], snap = null, asOf = null, trunc = false, hit = true;
      rs.forEach(function (r) {
        trunc = trunc || r.truncated; hit = hit && r.cache_hit;
        if (r.snapshot && (!snap || r.snapshot > snap)) snap = r.snapshot;
        asOf = r.as_of || asOf;
        var idx = {}; r.columns.forEach(function (c, i) { idx[c.key] = i; });
        r.rows.forEach(function (row) {
          var key = dims.map(function (d) { return String(row[idx[d]]); }).join("\u0001");
          var o = rows[key];
          if (!o) { o = rows[key] = { d: {}, m: {} }; dims.forEach(function (d) { o.d[d] = row[idx[d]]; }); order.push(key); }
          r.columns.forEach(function (c, i) { if (c.kind === "measure") o.m[c.key] = row[i]; });
        });
      });
      return { rows: order.map(function (k) { return rows[k]; }), snapshot: snap, asOf: asOf, truncated: trunc, cacheHit: hit };
    });
  }
  function run() {
    if (!S.m) return;
    var dims = rowDims(), cols = measureCols(false).filter(function (c) { return !S.hide[c.id]; });
    var gc = gapConds(), keys = [];
    cols.forEach(function (c) { if (keys.indexOf(c.key) < 0) keys.push(c.key); });
    (gc || []).forEach(function (c) { if (keys.indexOf(c[0]) < 0) keys.push(c[0]); });
    var pivot = S.grid === "analysis" ? S.pivot : "";
    if (pivot === "@period") measureCols(true).forEach(function (c) { if (pivotPeriods().indexOf(c.period) >= 0 && keys.indexOf(c.key) < 0) keys.push(c.key); });
    if (!keys.length && !dims.length) { toast("Pick a row level or a KPI first.", true); return; }
    // Gap types rank by the rule's own measure: the largest "> x" figure first (idle stock), else the most negative.
    var lead = keys[0] || null, dir = "desc", seq = ++S.seq;
    if (gc && gc.length) {
      var up = gc.filter(function (c) { return c[1] === "gt" || c[1] === "ge"; })[0];
      lead = up ? up[0] : gc[0][0]; dir = up ? "desc" : "asc";
      keys = [lead].concat(keys.filter(function (k) { return k !== lead; }));
    }
    S.leadDir = dir;
    $("out").classList.add("busy"); $("run").disabled = true;
    var jobs = [], having = gc && S.gapOnly && dims.length ? gc.map(function (c) { return { measure: c[0], op: c[1], value: c[2] }; }) : null;
    if (pivot && pivot !== "@period") {
      jobs.push(chunked(dims.concat([pivot]), keys, lead, 5000, having));
      jobs.push(chunked([pivot], keys, lead, 5000));
    }
    jobs.unshift(chunked(dims, keys, lead, S.limit, having));
    if (dims.length) jobs.push(chunked([], keys, lead, 1));
    Promise.all(jobs).then(function (rs) {
      if (seq !== S.seq) return;
      var main = rs[0], tot = dims.length ? rs[rs.length - 1].rows[0] : null;
      // the server applied the gap rule only if every row it sent breaks it (an older engine ignores `having`)
      var applied = !!having && main.rows.every(function (r) { return isGap(r, gc); });
      S.res = { dims: dims, cols: cols, keys: keys, main: main, total: tot, gc: gc, pivot: pivot, having: applied,
                pv: pivot && pivot !== "@period" ? rs[1] : null, pvTot: pivot && pivot !== "@period" ? rs[2] : null };
      S.sort = null; S.shown = SHOW;
      Object.keys(S.cf).forEach(function (id) {   // a column filter whose column is no longer in the grid goes
        var i = id.indexOf(":"), k = id.slice(i + 1);
        if (!(id.slice(0, i) === "dim" ? dims.indexOf(k) >= 0 : keys.indexOf(k) >= 0)) delete S.cf[id];
      });
      draw();
    }).catch(function (e) {
      if (seq !== S.seq) return;
      $("result").innerHTML = '<div class="state"><b>Could not run the report</b>' + esc(e.message) + "</div>";
    }).then(function () { if (seq === S.seq) { $("out").classList.remove("busy"); $("run").disabled = false; } });
  }
  // Period across: the picked periods, or every period when only one is picked.
  function pivotPeriods() { return S.periods.length > 1 ? S.periods.slice() : S.m.periods.slice(); }

  // ---------------------------------------------------------------- grid
  function dimCol(k) { var x = S.m.byKey[k]; return { id: "d:" + k, kind: "dim", key: k, label: x.label, type: x.type }; }
  function ordered(cols) {
    var pos = {}; S.order.forEach(function (id, i) { pos[id] = i; });
    return cols.map(function (c, i) { return { c: c, i: i }; }).sort(function (a, b) {
      var pa = pos[a.c.id], pb = pos[b.c.id];
      if (pa !== undefined && pb !== undefined) return pa - pb;
      if (pa !== undefined || pb !== undefined) {   // keep dims first unless dragged
        if (a.c.kind !== b.c.kind) return a.c.kind === "dim" ? -1 : 1;
      }
      return a.i - b.i;
    }).map(function (x) { return x.c; });
  }
  function isGap(r, gc) {
    if (!gc) return false;
    return gc.every(function (c) { return test(r.m[c[0]], c[1], c[2]); });
  }
  // ---------------------------------------------------------------- column filters (the header ▾)
  // S.cf: {"dim:<key>": {vals: [...]}, "measure:<key>": {op, a, b}}. Numbers are typed as shown on screen (in lakhs /
  // thousands when that is on, percent for % columns) and compared the same way. They filter the rows already fetched.
  function cfCol(id) {
    var i = id.indexOf(":"), kind = id.slice(0, i), key = id.slice(i + 1);
    if (kind === "dim") return dimCol(key);
    var m = S.m.mByKey[key];
    return m ? { id: id, kind: "measure", key: key, label: m.label, format: m.format, agg: m.agg } : null;
  }
  function cfLabel(id) {
    var c = cfCol(id), f = S.cf[id];
    if (!c || !f) return "";
    var res = S.res && S.res.cols.filter(function (x) { return x.kind === "measure" && x.key === c.key; })[0];
    var lab = res ? res.label : c.label;
    if (c.kind === "dim") return lab + ": " + (f.vals.length > 2 ? f.vals.slice(0, 2).join(", ") + " +" + (f.vals.length - 2) : f.vals.join(", "));
    if (f.op === "blank") return lab + " is blank";
    if (f.op === "nonblank") return lab + " is not blank";
    if (f.op === "between") return lab + " between " + f.a + " and " + f.b;
    return lab + " " + GAP_DEFAULT[f.op] + " " + f.a;
  }
  function shownNum(v, c) {
    var n = Number(v);
    if (isPct(c)) return Math.abs(n) > 1.5 && c.format === "percent" ? n : n * 100;
    return n / scaleOf(c);
  }
  function cfPass(r, id) {
    var f = S.cf[id], c = cfCol(id);
    if (!f || !c) return true;
    var v = c.kind === "dim" ? r.d[c.key] : r.m[c.key];
    if (c.kind === "dim") return f.vals.indexOf(v == null ? "(blank)" : String(v)) >= 0;
    var blank = v === null || v === undefined || v === "";
    if (f.op === "blank") return blank;
    if (f.op === "nonblank") return !blank;
    if (blank) return false;
    var n = shownNum(v, c);
    if (f.op === "between") return n >= Math.min(f.a, f.b) && n <= Math.max(f.a, f.b);
    return test(n, f.op, f.a);
  }
  function baseRows(except) {
    var R = S.res, rows = R.main.rows, q = S.q.toLowerCase();
    rows.forEach(function (r) { r.gap = isGap(r, R.gc); });
    if (R.gc && S.gapOnly) rows = rows.filter(function (r) { return r.gap; });
    if (q) rows = rows.filter(function (r) { return R.dims.some(function (d) { return String(r.d[d] == null ? "" : r.d[d]).toLowerCase().indexOf(q) >= 0; }); });
    var ids = Object.keys(S.cf).filter(function (id) { return id !== except; });
    if (ids.length) rows = rows.filter(function (r) { return ids.every(function (id) { return cfPass(r, id); }); });
    return rows;
  }
  function cfChips() {
    var ids = Object.keys(S.cf).filter(function (id) { return cfCol(id); });
    if (!ids.length) return "";
    return '<div class="cfchips"><span class="note">Column filters</span>' + ids.map(function (id) {
      return '<span class="fchip"><span>' + esc(cfLabel(id)) + '</span><button type="button" data-uncf="' + esc(id) + '" aria-label="Remove filter">×</button></span>';
    }).join("") + '<button class="addf" type="button" id="cfClear">Clear all</button>' +
      (S.res && S.res.total ? '<span class="note">The Total row is for all rows, before these filters.</span>' : "") + "</div>";
  }
  function cfButton(id, label) {
    return '<button class="cfb" type="button" data-cf="' + esc(id) + '" aria-pressed="' + (!!S.cf[id]) + '" aria-label="Filter and sort ' + esc(label) + '">▾</button>';
  }
  function cfPop(anchor, id) {
    var c = cfCol(id); if (!c) return;
    var f = S.cf[id] || {}, isDim = c.kind === "dim";
    var res = S.res.cols.filter(function (x) { return x.kind === "measure" && x.key === c.key; })[0], lab = res ? res.label : c.label;
    var html = "<h5>" + esc(lab) + "</h5>" +
      '<div class="pacts" style="justify-content:flex-start"><button class="btn" type="button" data-cfsort="asc">' + (isDim ? "Sort A → Z" : "Smallest first") +
      '</button><button class="btn" type="button" data-cfsort="desc">' + (isDim ? "Sort Z → A" : "Largest first") + "</button></div>";
    if (isDim) {
      var counts = {}, order = [];
      baseRows(id).forEach(function (r) { var v = r.d[c.key]; v = v == null ? "(blank)" : String(v); if (!counts[v]) { counts[v] = 0; order.push(v); } counts[v]++; });
      order.sort(function (a, b) { return a.localeCompare(b, undefined, { numeric: true }); });
      var on = {}; (f.vals || order).forEach(function (v) { on[v] = 1; });
      html += '<input class="txt" id="cfQ" type="search" placeholder="Search values…">' +
        '<label class="check" style="font-size:12.5px"><input type="checkbox" id="cfAll"' + (f.vals ? "" : " checked") + "> Select all (" + inr0.format(order.length) + ")</label>" +
        '<div class="plist" id="cfList">' + order.slice(0, 2000).map(function (v) {
          return '<label data-t="' + esc(v.toLowerCase()) + '"><input type="checkbox" value="' + esc(v) + '"' + (on[v] ? " checked" : "") + "><span>" + esc(v) + '</span><small class="note" style="margin-left:auto">' + inr0.format(counts[v]) + "</small></label>";
        }).join("") + "</div>" + (order.length > 2000 ? '<div class="note">First 2,000 values listed; search to find others.</div>' : "");
    } else {
      html += '<label class="note" for="cfOp">Show rows where the value</label><select id="cfOp">' +
        [["gt", "is greater than"], ["ge", "is at least"], ["lt", "is less than"], ["le", "is at most"], ["eq", "equals"], ["ne", "is not"],
         ["between", "is between"], ["nonblank", "is not blank"], ["blank", "is blank"]].map(function (o) {
          return '<option value="' + o[0] + '"' + (f.op === o[0] ? " selected" : "") + ">" + o[1] + "</option>";
        }).join("") + "</select>" +
        // 08-Dec-2026 security: S.cf can come from a shared saved view's definition - escape the values in the attribute
        '<div class="daterow"><input class="txt" id="cfA" type="number" step="any" value="' + esc(f.a != null ? f.a : 0) + '" aria-label="Value">' +
        '<span id="cfAnd">and</span><input class="txt" id="cfB" type="number" step="any" value="' + esc(f.b != null ? f.b : "") + '" aria-label="Second value"></div>' +
        '<div class="note">' + (isPct(c) ? "Type percent, e.g. 25 for 25%." : scaleOf(c) !== 1 ? "Type the value as shown (in " + (scaleOf(c) === 1e5 ? "lakhs" : "thousands") + ")." : "Type the value as shown.") + "</div>";
    }
    html += '<div class="pacts"><button class="btn" type="button" id="cfClr">Clear filter</button><button class="btn primary" type="button" id="cfOk">Apply</button></div>';
    openPop(anchor, html, function (el) {
      el.querySelectorAll("[data-cfsort]").forEach(function (b) {
        b.addEventListener("click", function () { S.sort = { key: c.key, kind: c.kind, dir: b.getAttribute("data-cfsort") }; closePop(); draw(); });
      });
      if (isDim) {
        var boxes = function () { return el.querySelectorAll("#cfList input"); };
        el.querySelector("#cfQ").addEventListener("input", function (e) {
          var q = e.target.value.toLowerCase();
          el.querySelectorAll("#cfList label").forEach(function (l) { l.hidden = q && l.getAttribute("data-t").indexOf(q) < 0; });
        });
        el.querySelector("#cfAll").addEventListener("change", function (e) {
          el.querySelectorAll("#cfList label").forEach(function (l) { if (!l.hidden) l.querySelector("input").checked = e.target.checked; });
        });
        el.querySelector("#cfOk").addEventListener("click", function () {
          var all = boxes(), vals = [];
          all.forEach(function (i) { if (i.checked) vals.push(i.value); });
          if (vals.length === all.length) delete S.cf[id]; else S.cf[id] = { vals: vals };
          closePop(); S.shown = SHOW; draw();
        });
        el.querySelector("#cfQ").focus();
      } else {
        var sync = function () {
          var op = el.querySelector("#cfOp").value;
          el.querySelector("#cfA").hidden = op === "blank" || op === "nonblank";
          el.querySelector("#cfB").hidden = el.querySelector("#cfAnd").hidden = op !== "between";
        };
        el.querySelector("#cfOp").addEventListener("change", sync); sync();
        el.querySelector("#cfOk").addEventListener("click", function () {
          var op = el.querySelector("#cfOp").value, a = Number(el.querySelector("#cfA").value), b = Number(el.querySelector("#cfB").value);
          if (op !== "blank" && op !== "nonblank" && !isFinite(a)) { el.querySelector("#cfA").focus(); return; }
          if (op === "between" && !isFinite(b)) { el.querySelector("#cfB").focus(); return; }
          S.cf[id] = { op: op, a: a, b: op === "between" ? b : null };
          closePop(); S.shown = SHOW; draw();
        });
      }
      el.querySelector("#cfClr").addEventListener("click", function () { delete S.cf[id]; closePop(); draw(); });
    });
  }

  function visibleRows() {
    var rows = baseRows(null);
    if (S.sort) {
      var s = S.sort, k = s.key, dir = s.dir === "asc" ? 1 : -1;
      rows = rows.slice().sort(function (a, b) {
        var x = s.kind === "dim" ? a.d[k] : a.m[k], y = s.kind === "dim" ? b.d[k] : b.m[k];
        if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1;
        var nx = Number(x), ny = Number(y);
        if (s.kind === "measure" || (isFinite(nx) && isFinite(ny))) return (nx - ny) * dir;
        return String(x).localeCompare(String(y)) * dir;
      });
    }
    return rows;
  }
  function headCell(c, extra) {
    var sorted = S.sort && S.sort.key === c.key && S.sort.kind === c.kind ? (S.sort.dir === "asc" ? "ascending" : "descending") : "none";
    return '<th draggable="true" data-col="' + esc(c.id) + '" class="' + (c.kind === "measure" ? "n" : "") + (extra || "") + '" aria-sort="' + sorted + '" title="' + esc(c.label) + '">' +
      '<span class="lb">' + esc(c.label) + "</span>" + cfButton(c.kind + ":" + c.key, c.label) +
      '<button class="x" type="button" data-x="' + esc(c.id) + '" aria-label="Remove column ' + esc(c.label) + '">×</button></th>';
  }
  function draw() {
    var R = S.res;
    if (R.pivot) return drawPivot();
    var cols = ordered(R.dims.map(dimCol).concat(R.cols));
    var gcKeys = (R.gc || []).map(function (c) { return c[0]; });
    // gap measures not chosen as columns still show, after the KPIs
    gcKeys.forEach(function (k) {
      if (!cols.some(function (c) { return c.key === k && c.kind === "measure"; })) {
        var m = S.m.mByKey[k]; cols.push({ id: "g:" + k, kind: "measure", key: k, label: m.label, format: m.format, agg: m.agg });
      }
    });
    var rows = visibleRows(), all = R.main.rows.length, gaps = R.gc ? R.main.rows.filter(function (r) { return r.gap; }).length : 0;
    var html = summary(all, gaps, rows.length) + cfChips();
    html += '<div class="tw"><table><thead><tr>' + (R.gc ? '<th class="flagc">Gap</th>' : "") + cols.map(function (c) { return headCell(c); }).join("") + "</tr></thead><tbody>";
    html += rows.slice(0, S.shown).map(function (r) {
      return '<tr class="' + (r.gap ? "gap" : "") + '">' + (R.gc ? "<td>" + (r.gap ? '<span class="flag">GAP</span>' : '<span class="flag ok">OK</span>') + "</td>" : "") +
        cols.map(function (c) {
          var v = c.kind === "dim" ? r.d[c.key] : r.m[c.key];
          var cls = c.kind === "measure" ? "n" + (Number(v) < 0 ? " neg" : "") + (r.gap && gcKeys.indexOf(c.key) >= 0 ? " gapv" : "") : "d";
          return '<td class="' + cls + '">' + fmtVal(v, c) + "</td>";
        }).join("") + "</tr>";
    }).join("");
    if (R.total && R.dims.length) {
      html += '<tr class="tot">' + (R.gc ? "<td></td>" : "") + cols.map(function (c, i) {
        if (c.kind === "dim") return "<td>" + (i === 0 ? (R.gc ? "Total, all rows" : "Total") : "") + "</td>";
        return '<td class="n">' + fmtVal(R.total.m[c.key], c) + "</td>";
      }).join("") + "</tr>";
    }
    html += "</tbody></table></div>" + foot(rows.length);
    $("result").innerHTML = html;
    $("csv").disabled = false;
    S.lastCols = cols; S.lastRows = rows;
  }
  function summary(all, gaps, shown) {
    var R = S.res, bits = [];
    if (R.having) bits.push('<span class="gapn"><b>' + inr0.format(gaps) + (R.main.truncated ? "+" : "") + "</b> gap rows in the whole data set</span>");
    else {
      bits.push("<span><b>" + inr0.format(all) + "</b> rows</span>");
      if (R.gc) bits.push('<span class="gapn"><b>' + inr0.format(gaps) + "</b> gap rows (" + (all ? one.format(gaps * 100 / all) : "0") + "%)</span>");
    }
    if (shown !== all) bits.push("<span><b>" + inr0.format(shown) + "</b> shown</span>");
    if (R.main.snapshot) bits.push("<span>Snapshot <b>" + esc(String(R.main.snapshot).slice(0, 10)) + "</b></span>");
    if (S.m.periods.length && S.periods.length) bits.push("<span>Period <b>" + S.periods.map(function (p) { return PLABEL[p]; }).join(", ") + "</b></span>");
    var lk = R.keys[0] && S.m.mByKey[R.keys[0]];
    var w = R.main.truncated ? '<div class="warnline">Only the top ' + inr0.format(all) + " rows" + (lk ? " by " + esc(lk.label) : "") +
      " are shown. Narrow the filters or raise Rows for the rest; the Total row still covers everything.</div>" : "";
    return w + '<div class="sumline">' + bits.join("") + "</div>";
  }
  function foot(n) {
    var R = S.res, more = n > S.shown ? '<button class="btn" type="button" id="more">Show ' + inr0.format(Math.min(SHOW, n - S.shown)) + " more</button>" : "";
    return '<div class="foot"><span>' + (R.main.asOf ? "Data as of " + esc(String(R.main.asOf).replace("T", " ").slice(0, 16)) + (R.main.cacheHit ? " (cached)" : "") : "") +
      "</span>" + more + "</div>";
  }

  // Analysis grid: column blocks. Period across = one block per period with the period KPIs, then one block for KPIs
  // that have no periods. A field across = one block per top value (by the lead KPI) and a Total block. Every block
  // column is {label, c (format), get(row)}; the same list drives the table and the CSV.
  function drawPivot() {
    var R = S.res, rd = R.dims, blocks = [], warn = "";
    function mcol(key) { var m = S.m.mByKey[key]; return { kind: "measure", key: key, label: m.label, format: m.format, agg: m.agg }; }
    if (R.pivot === "@period") {
      var its = [];
      R.cols.forEach(function (c) { var id = c.id.split("@")[0]; if (its.indexOf(id) < 0) its.push(id); });
      its = its.map(itemById).filter(Boolean);
      var fam = its.filter(function (x) { return x.fam; }), flat = its.filter(function (x) { return !x.fam; });
      pivotPeriods().forEach(function (p) {
        var cs = fam.filter(function (it) { return it.fam[p]; }).map(function (it) {
          var k = it.fam[p]; return { label: it.label, c: mcol(k), get: function (r) { return r.m[k]; } };
        });
        if (cs.length) blocks.push({ title: PLABEL[p], cols: cs });
      });
      if (flat.length) blocks.push({ title: "Other KPIs", cols: flat.map(function (it) {
        return { label: it.label, c: mcol(it.key), get: function (r) { return r.m[it.key]; } };
      }) });
    } else {
      var pk = R.pivot, lead = R.keys[0];
      var totals = R.pvTot.rows.slice().sort(function (a, b) { return (Number(b.m[lead]) || 0) - (Number(a.m[lead]) || 0); });
      var pvals = totals.slice(0, PIVOT_MAX).map(function (r) { return r.d[pk]; });
      var map = {}, tmap = {};
      R.pv.rows.forEach(function (r) {
        var key = rd.map(function (d) { return String(r.d[d]); }).join("\u0001");
        (map[key] = map[key] || {})[String(r.d[pk])] = r.m;
      });
      totals.forEach(function (r) { tmap[String(r.d[pk])] = r.m; });
      pvals.forEach(function (v) {
        blocks.push({ title: fmtVal(v, dimCol(pk)), raw: v == null ? "" : String(v), cols: R.cols.map(function (c) {
          return { label: c.label, c: c, get: function (r) {
            if (r === R.total) return (tmap[String(v)] || {})[c.key];
            var key = rd.map(function (d) { return String(r.d[d]); }).join("\u0001");
            return ((map[key] || {})[String(v)] || {})[c.key];
          } };
        }) });
      });
      blocks.push({ title: "Total", total: true, cols: R.cols.map(function (c) { return { label: c.label, c: c, get: function (r) { return r.m[c.key]; } }; }) });
      if (totals.length > PIVOT_MAX) warn += '<div class="warnline">' + esc(S.m.byKey[pk].label) + " has " + inr0.format(totals.length) + " values; the top " + PIVOT_MAX +
        (lead ? " by " + esc(S.m.mByKey[lead].label) : "") + " are shown. The Total columns cover all of them.</div>";
      if (R.pv.truncated) warn += '<div class="warnline">The cross-tab reached 5,000 cells, so some cells may be blank. Narrow the filters for a complete grid.</div>';
    }
    var gcKeys = (R.gc || []).map(function (c) { return c[0]; });
    var rows = visibleRows();
    var h1 = rd.map(function (k) {
      var srt = S.sort && S.sort.kind === "dim" && S.sort.key === k ? (S.sort.dir === "asc" ? "ascending" : "descending") : "none";
      return '<th rowspan="2" aria-sort="' + srt + '"><span class="lb">' + esc(S.m.byKey[k].label) + "</span>" + cfButton("dim:" + k, S.m.byKey[k].label) + "</th>";
    }).join("") +
      blocks.map(function (b) { return '<th class="grp" colspan="' + b.cols.length + '">' + b.title + "</th>"; }).join("");
    var h2 = blocks.map(function (b) { return b.cols.map(function (x, i) { return '<th class="n' + (i === 0 ? " dl" : "") + '" title="' + esc(x.c.label) + '">' + esc(x.label) + "</th>"; }).join(""); }).join("");
    function cells(r, tot) {
      return blocks.map(function (b) { return b.cols.map(function (x, i) {
        var v = x.get(r), g = !tot && r.gap && gcKeys.indexOf(x.c.key) >= 0;
        return '<td class="n' + (i === 0 ? " dl" : "") + (Number(v) < 0 ? " neg" : "") + (g ? " gapv" : "") + '">' + (b.total && !tot ? "<b>" + fmtVal(v, x.c) + "</b>" : fmtVal(v, x.c)) + "</td>";
      }).join(""); }).join("");
    }
    var body = rows.slice(0, S.shown).map(function (r) {
      return '<tr class="' + (r.gap ? "gap" : "") + '">' + rd.map(function (k) { return '<td class="d">' + fmtVal(r.d[k], dimCol(k)) + "</td>"; }).join("") + cells(r) + "</tr>";
    }).join("");
    if (R.total && rd.length) body += '<tr class="tot">' + rd.map(function (k, i) { return "<td>" + (i ? "" : R.gc ? "Total, all rows" : "Total") + "</td>"; }).join("") + cells(R.total, true) + "</tr>";
    var gaps = R.gc ? R.main.rows.filter(function (r) { return r.gap; }).length : 0;
    $("result").innerHTML = warn + summary(R.main.rows.length, gaps, rows.length) + cfChips() + '<div class="tw"><table><thead><tr>' + h1 + '</tr><tr class="r2">' + h2 +
      "</tr></thead><tbody>" + body + "</tbody></table></div>" + foot(rows.length);
    $("csv").disabled = false;
    S.lastCols = null;
    S.lastFlat = { rd: rd, rows: rows, cols: [].concat.apply([], blocks.map(function (b) {
      var t = b.raw !== undefined ? b.raw : b.title;
      return b.cols.map(function (x) { return { label: t + " · " + x.label, get: x.get }; });
    })) };
  }

  // ---------------------------------------------------------------- CSV
  // 08-Dec-2026 security: CSV formula injection - text cells starting = + - @ TAB CR get a leading ' (numbers untouched)
  function csvCell(v) { v = v == null ? "" : String(v); if (/^[=+\-@\t\r]/.test(v) && !/^[-+]?\d+(\.\d+)?([eE][-+]?\d+)?$/.test(v)) v = "'" + v; return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }
  function downloadCsv() {
    var lines = [], gc = S.res.gc;
    if (S.lastCols) {
      var cols = S.lastCols;
      lines.push((gc ? ["Gap"] : []).concat(cols.map(function (c) { return c.label; })).map(csvCell).join(","));
      S.lastRows.forEach(function (r) {
        lines.push((gc ? [r.gap ? "GAP" : "OK"] : []).concat(cols.map(function (c) { return c.kind === "dim" ? r.d[c.key] : r.m[c.key]; })).map(csvCell).join(","));
      });
    } else if (S.lastFlat) {
      var F = S.lastFlat;
      lines.push((gc ? ["Gap"] : []).concat(F.rd.map(function (k) { return S.m.byKey[k].label; }), F.cols.map(function (x) { return x.label; })).map(csvCell).join(","));
      F.rows.forEach(function (r) {
        lines.push((gc ? [r.gap ? "GAP" : "OK"] : []).concat(F.rd.map(function (k) { return r.d[k]; }), F.cols.map(function (x) { return x.get(r); })).map(csvCell).join(","));
      });
    }
    var blob = new Blob(["﻿" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
    var a = document.createElement("a"), name = (S.view ? S.view.name : S.m.d.name) + " " + new Date().toISOString().slice(0, 10);
    a.href = URL.createObjectURL(blob); a.download = name.replace(/[^\w .-]+/g, "_") + ".csv";
    document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  }

  // ---------------------------------------------------------------- saved views
  var LS = "pulse.rbuilder.views";
  function defOf() {
    return { lvl: S.lvl, extra: S.extra, f: S.f, range: S.range, periods: S.periods, items: S.items, hide: S.hide, order: S.order,
             pivot: S.pivot, gap: S.gap, gapOnly: S.gapOnly, type: S.type, lakh: S.lakh, limit: S.limit, cf: S.cf };
  }
  function applyDef(d) {
    d = d || {};
    ["lvl", "extra", "f", "range", "periods", "items", "hide", "order", "pivot", "gap", "gapOnly", "type", "lakh", "limit", "cf"].forEach(function (k) {
      if (d[k] !== undefined && d[k] !== null) S[k] = JSON.parse(JSON.stringify(d[k]));
    });
    S.items = S.items.filter(function (id) { return itemById(id); });
    Object.keys(S.f).forEach(function (k) { if (!S.m.byKey[k]) delete S.f[k]; });
  }
  function loadViews() {
    return api("GET", "/api/v1/rbuilder/views").then(function (b) {
      S.views = b.data || []; S.canSave = !!b.can_save; S.canShare = !!b.can_share; S.local = false;
    }).catch(function (e) {
      if (e.status !== 404) throw e;
      S.local = true; S.canSave = true; S.canShare = false;   // server not updated yet: keep views in this browser
      try { S.views = JSON.parse(localStorage.getItem(LS) || "[]"); } catch (x) { S.views = []; }
    }).then(renderViews).catch(function () { renderViews(); });
  }
  function renderViews() {
    var mine = S.views.filter(function (v) { return v.mine; }), shared = S.views.filter(function (v) { return !v.mine; });
    // 08-Dec-2026 security: escape the server/localStorage view id in the attribute
    function opts(list) { return list.map(function (v) { return '<option value="' + esc(v.id) + '">' + esc(v.name) + (v.isShared && v.mine ? " (shared)" : "") + "</option>"; }).join(""); }
    $("views").innerHTML = '<option value="">' + (S.views.length ? "Open a saved view…" : "No saved views yet") + "</option>" +
      (mine.length ? '<optgroup label="My views">' + opts(mine) + "</optgroup>" : "") + (shared.length ? '<optgroup label="Shared">' + opts(shared) + "</optgroup>" : "");
    $("views").value = S.view ? String(S.view.id) : "";
    $("save").hidden = !S.canSave;
  }
  function openView(id) {
    var v = S.views.filter(function (x) { return String(x.id) === String(id); })[0];
    if (!v) return;
    if (!S.all.some(function (d) { return d.code === v.dataset; })) { toast("You cannot open this view's data set.", true); return; }
    S.view = v; S.grid = v.grid || "report";
    var dept = v.dept && DEPTS.some(function (x) { return x.key === v.dept; }) ? v.dept : DEPTS.filter(function (x) { return deptSets(x).some(function (d) { return d.code === v.dataset; }); })[0].key;
    S.dept = dept; renderDepts();
    var dp = DEPTS.filter(function (x) { return x.key === dept; })[0];
    $("src").innerHTML = deptSets(dp).map(function (d) { return '<option value="' + esc(d.code) + '">' + esc(d.name) + "</option>"; }).join("");
    $("src").value = v.dataset; $("srcStep").hidden = false; $("empty").hidden = true;
    pickSource(v.dataset, v.definition);
    renderViews(); run();
  }
  function savePop(anchor) {
    var cur = S.view && S.view.mine ? S.view : null;
    openPop(anchor, "<h5>Save view</h5>" + '<input class="txt" id="vName" maxlength="120" placeholder="View name" value="' + esc(cur ? cur.name : "") + '">' +
      (S.canShare ? '<label class="check"><input type="checkbox" id="vShare"' + (cur && cur.isShared ? " checked" : "") + "> Share with everyone who may open this data set</label>" : "") +
      (S.local ? '<div class="note">Saved in this browser only until the server update is installed.</div>' : "") +
      '<div class="pacts"><span></span><span>' + (cur ? '<button class="btn" type="button" id="vUpd">Update “' + esc(cur.name) + '”</button> ' : "") +
      '<button class="btn primary" type="button" id="vNew">Save as new</button></span></div>',
      function (el) {
        function go(update) {
          var name = el.querySelector("#vName").value.trim();
          if (!name) { el.querySelector("#vName").focus(); return; }
          var body = { name: name, dept: S.dept || "", dataset: S.ds, grid: S.grid, definition: defOf(), is_shared: !!(el.querySelector("#vShare") || {}).checked };
          var p;
          if (S.local) {
            var v = { id: update ? cur.id : Date.now(), name: name, dept: body.dept, dataset: body.dataset, grid: body.grid, definition: body.definition, mine: true, isShared: false };
            S.views = S.views.filter(function (x) { return x.id !== v.id; }).concat([v]);
            try { localStorage.setItem(LS, JSON.stringify(S.views)); } catch (x) { /* storage blocked */ }
            p = Promise.resolve({ data: v });
          } else p = api(update ? "PUT" : "POST", "/api/v1/rbuilder/views" + (update ? "/" + cur.id : ""), body);
          p.then(function (b) {
            closePop(); S.view = b.data;
            return loadViews().then(function () { S.view = S.views.filter(function (x) { return x.id === b.data.id; })[0] || b.data; renderViews(); renderAll(); syncUrl(); toast("Saved “" + name + "”."); });
          }).catch(function (e) { toast(e.message, true); });
        }
        if (el.querySelector("#vUpd")) el.querySelector("#vUpd").addEventListener("click", function () { go(true); });
        el.querySelector("#vNew").addEventListener("click", function () { go(false); });
        el.querySelector("#vName").focus();
      });
  }
  function deleteView() {
    var v = S.view; if (!v || !v.mine) return;
    var btn = $("del");
    if (btn.getAttribute("data-armed") !== "1") { btn.setAttribute("data-armed", "1"); btn.textContent = "Click again to delete"; setTimeout(function () { btn.removeAttribute("data-armed"); btn.textContent = "Delete view"; }, 4000); return; }
    btn.removeAttribute("data-armed"); btn.textContent = "Delete view";
    var p = S.local ? (S.views = S.views.filter(function (x) { return x.id !== v.id; }), (function () { try { localStorage.setItem(LS, JSON.stringify(S.views)); } catch (x) { /* blocked */ } })(), Promise.resolve())
                    : api("DELETE", "/api/v1/rbuilder/views/" + v.id);
    p.then(function () { S.view = null; return loadViews(); }).then(function () { renderAll(); syncUrl(); toast("Deleted “" + v.name + "”."); }).catch(function (e) { toast(e.message, true); });
  }

  // ---------------------------------------------------------------- address
  function syncUrl() {
    var p = new URLSearchParams();
    if (S.grid !== "report") p.set("grid", S.grid);
    if (S.view) p.set("view", S.view.id);
    else { if (S.dept) p.set("dept", S.dept); if (S.ds) p.set("ds", S.ds); }
    history.replaceState(null, "", location.pathname + (p.toString() ? "?" + p : ""));
  }

  // ---------------------------------------------------------------- events
  document.addEventListener("click", function (e) {
    var t = e.target.closest ? e.target : e.target.parentElement;
    if (pop && !pop.contains(t) && !t.closest("[data-addf],[data-addextra],#save,[data-cf]")) closePop();
    var b;
    if ((b = t.closest("[data-cf]")) && S.res) { e.stopPropagation(); cfPop(b, b.getAttribute("data-cf")); return; }
    if ((b = t.closest("[data-uncf]"))) { delete S.cf[b.getAttribute("data-uncf")]; draw(); return; }
    if (t.id === "cfClear") { S.cf = {}; draw(); return; }
    if ((b = t.closest("[data-grid]"))) { S.grid = b.getAttribute("data-grid"); renderAll(); syncUrl(); if (S.res) run(); return; }
    if ((b = t.closest("[data-dept]"))) { S.view = null; pickDept(b.getAttribute("data-dept")); renderViews(); return; }
    if ((b = t.closest("[data-type]"))) { S.type = b.getAttribute("data-type"); renderType(); renderKpis(); stale(); return; }
    if ((b = t.closest("[data-period]"))) {
      var p = b.getAttribute("data-period"), i = S.periods.indexOf(p);
      if (i >= 0) { if (S.periods.length > 1) S.periods.splice(i, 1); } else S.periods.push(p);
      S.periods = S.m.periods.filter(function (x) { return S.periods.indexOf(x) >= 0; });
      renderHiers(); renderKpis(); renderType(); stale(); return;
    }
    if ((b = t.closest("[data-addf]"))) { filterPop(b, b.getAttribute("data-addf")); return; }
    if ((b = t.closest("[data-unf]"))) { delete S.f[b.getAttribute("data-unf")]; renderHiers(); stale(); return; }
    if ((b = t.closest("[data-addextra]"))) { extraPop(b); return; }
    if ((b = t.closest("[data-unextra]"))) { var k = b.getAttribute("data-unextra"); S.extra = S.extra.filter(function (x) { return x !== k; }); renderHiers(); renderType(); stale(); return; }
    if ((b = t.closest("[data-group]"))) { toggleGroup(b.getAttribute("data-group")); return; }
    if ((b = t.closest("[data-gall]"))) { toggleGroup(b.getAttribute("data-gall"), true); return; }
    if (t.id === "kClear") { S.items = []; S.hide = {}; renderKpis(); renderType(); stale(); return; }
    if (t.id === "kpiToggle") { var g = $("kpigrid"); g.hidden = !g.hidden; t.setAttribute("aria-expanded", String(!g.hidden)); t.textContent = g.hidden ? "Choose columns" : "Hide column list"; if (!g.hidden) renderKpiGrid(); return; }
    if ((b = t.closest("[data-x]"))) {
      var id = b.getAttribute("data-x");
      e.stopPropagation();
      if (id.indexOf("d:") === 0) {
        var dk = id.slice(2);
        ["time", "product", "plant"].forEach(function (h) { if (S.lvl[h] === dk) S.lvl[h] = ""; });
        S.extra = S.extra.filter(function (x) { return x !== dk; });
        if (!rowDims().some(function (x) { return x === dk; })) { renderHiers(); renderType(); run(); return; }
        toast("That column belongs to a level above the chosen one — change the level instead.", true); return;
      }
      if (id.indexOf("g:") === 0) { toast("This is the gap rule's measure — change the rule to drop it.", true); return; }
      S.hide[id] = true;
      var base = id.split("@")[0];
      if (!measureCols(false).some(function (c) { return c.id.split("@")[0] === base && !S.hide[c.id]; })) { S.items = S.items.filter(function (x) { return x !== base; }); unhide(base); }
      renderKpis(); if (S.res) { S.res.cols = S.res.cols.filter(function (c) { return c.id !== id; }); draw(); }
      return;
    }
    if ((b = t.closest("th[data-col]")) && S.res) {
      var cid = b.getAttribute("data-col"), c = (S.lastCols || []).filter(function (x) { return x.id === cid; })[0];
      if (!c) return;
      S.sort = S.sort && S.sort.key === c.key && S.sort.kind === c.kind ? { key: c.key, kind: c.kind, dir: S.sort.dir === "desc" ? "asc" : "desc" } : { key: c.key, kind: c.kind, dir: c.kind === "measure" ? "desc" : "asc" };
      draw(); return;
    }
    if (t.id === "more") { S.shown += SHOW; draw(); return; }
    if (t.id === "run") { run(); return; }
    if (t.id === "csv") { downloadCsv(); return; }
    if (t.id === "save") { savePop(t); return; }
    if (t.id === "del") { deleteView(); return; }
  });
  document.addEventListener("change", function (e) {
    var t = e.target;
    if (t.getAttribute("data-lvl")) { S.lvl[t.getAttribute("data-lvl")] = t.value; renderType(); stale(); return; }
    if (t.getAttribute("data-range")) { S.range[t.getAttribute("data-range")] = t.value; stale(); return; }
    if (t.getAttribute("data-item")) {
      var id = t.getAttribute("data-item");
      if (t.checked) { if (S.items.indexOf(id) < 0) S.items.push(id); unhide(id); } else S.items = S.items.filter(function (x) { return x !== id; });
      renderKpis(); renderType(); stale(); return;
    }
    if (t.id === "src") { S.view = null; pickSource(t.value); renderViews(); return; }
    if (t.id === "views") { if (t.value) openView(t.value); return; }
    if (t.id === "gapRule") { S.gap.rule = t.value; renderType(); stale(); return; }
    if (t.id === "gapMeasure") { S.gap.key = t.value; stale(); return; }
    if (t.id === "gapOp") { S.gap.op = t.value; stale(); return; }
    if (t.id === "gapVal") { S.gap.val = Number(t.value) || 0; stale(); return; }
    if (t.id === "gapOnly") { S.gapOnly = t.checked; if (S.res) draw(); return; }
    if (t.id === "pivot") { S.pivot = t.value; stale(); return; }
    if (t.id === "lakh") { S.lakh = t.checked; if (S.res) draw(); return; }
    if (t.id === "limit") { S.limit = Number(t.value); stale(); return; }
  });
  $("colq").addEventListener("input", function () { if ($("kpigrid").hidden) { $("kpigrid").hidden = false; $("kpiToggle").textContent = "Hide column list"; } renderKpiGrid(); });
  var qt = null;
  $("q").addEventListener("input", function (e) { clearTimeout(qt); qt = setTimeout(function () { S.q = e.target.value.trim(); S.shown = SHOW; if (S.res) draw(); }, 200); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") closePop(); });

  // drag a column header onto another to move it there
  var dragId = null;
  $("result").addEventListener("dragstart", function (e) { var th = e.target.closest && e.target.closest("th[data-col]"); if (!th) return; dragId = th.getAttribute("data-col"); e.dataTransfer.effectAllowed = "move"; });
  $("result").addEventListener("dragover", function (e) { var th = e.target.closest && e.target.closest("th[data-col]"); if (!th || !dragId) return; e.preventDefault(); th.classList.add("dragover"); });
  $("result").addEventListener("dragleave", function (e) { var th = e.target.closest && e.target.closest("th[data-col]"); if (th) th.classList.remove("dragover"); });
  $("result").addEventListener("drop", function (e) {
    var th = e.target.closest && e.target.closest("th[data-col]"); if (!th || !dragId) return;
    e.preventDefault();
    var to = th.getAttribute("data-col"), ids = (S.lastCols || []).map(function (c) { return c.id; });
    var from = ids.indexOf(dragId); if (from < 0 || dragId === to) { dragId = null; return; }
    ids.splice(from, 1); ids.splice(ids.indexOf(to), 0, dragId);
    S.order = ids; dragId = null; draw();
  });

  // ---------------------------------------------------------------- start
  var qs = new URLSearchParams(location.search);
  if (qs.get("grid") === "analysis") S.grid = "analysis";
  renderAll();
  api("GET", "/api/v1/bi/datasets").then(function (b) {
    S.all = (b.data || []).filter(function (d) { return d.status === "live" || !d.status; });
    renderDepts();
    if (!$("depts").innerHTML) { $("empty").innerHTML = "<b>No data sets</b>You have no dynamic-report data sets yet. Ask your V2Pulse administrator."; }
    return loadViews();
  }).then(function () {
    var v = qs.get("view"), dp = qs.get("dept");
    if (v && S.views.some(function (x) { return String(x.id) === v; })) openView(v);
    else if (dp && DEPTS.some(function (x) { return x.key === dp; })) pickDept(dp, qs.get("ds"));
  }).catch(function (e) { $("empty").innerHTML = "<b>Could not load the data sets</b>" + esc(e.message); });
})();
