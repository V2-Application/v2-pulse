// Gap Reports page (/gap). Tabs come from /api/v1/gap/catalog (one per gap data set). Division, sub-division and
// major category are mandatory; their values come from the active tab's own data (/hierarchy). The address keeps
// ?tab=&div=&sub=&mc= so a report can be bookmarked or shared.
// Actions: each row carries an action status (Open / To be reviewed / In progress / Resolved / Ignore) and a remark.
// The "Show" filter (st) picks which statuses are listed (default: everything not Resolved or Ignored); holders of
// gap.action tick rows and mark them, or click a row's status to mark it and see its history.
(function () {
  "use strict";
  var API = "/api/v1/gap";
  var ALL = "*";   // "All sub-divisions" / "All major categories" (the API takes * for these two)
  var $ = function (id) { return document.getElementById(id); };
  var S = { tabs: [], tab: null, tree: {}, asOf: null, sel: { div: "", sub: "", mc: "" }, store: "", stores: [], f: {}, data: null,
            sort: null, q: "", seq: 0, keep: {}, cf: {}, st: "active", statuses: [], canAct: false, reopenDays: 7, pick: {},
            k: null, fopts: {} };
  var HIDDEN = { resolved: 1, ignored: 1 };   // statuses the default view leaves out

  // 08-Dec-2026 security: also escape the single quote (defence in depth for attribute values)
  function esc(v) {
    return String(v == null ? "" : v).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  var inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
  var one = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  function fmt(v, type) {
    if (v === null || v === undefined || v === "") return "—";
    var n = typeof v === "number" ? v : Number(v);
    switch (type) {
      case "i": return isFinite(n) ? inr.format(n) : esc(v);
      case "n": return isFinite(n) ? one.format(n) : esc(v);
      case "p": return isFinite(n) ? one.format(n * 100) + "%" : esc(v);
      case "pc": return isFinite(n) ? one.format(n) + "%" : esc(v);
      case "d": return esc(String(v).slice(0, 10));
      // 24-Dec-2026: fraud degree pill (High / Medium / Low / Data issue)
      case "g": return '<span class="deg deg-' + esc(String(v).toLowerCase().replace(/[^a-z]+/g, "")) + '">' + esc(v) + "</span>";
      default: return esc(v);
    }
  }
  function numeric(type) { return type === "i" || type === "n" || type === "p" || type === "pc"; }

  // 24-Dec-2026: the same page serves the Fraud Detection library at /fraud (catalog ?lib=fraud, own masthead).
  var FRAUD = /^\/fraud(\/|$)/.test(location.pathname), PAGE = FRAUD ? "/fraud" : "/gap";
  if (FRAUD) {
    document.title = "Fraud Detection · V2Pulse";
    var mh = document.querySelector(".mast h1"), mc = document.querySelector(".mast .crumb"), mp = document.querySelector(".mast p");
    if (mh) mh.textContent = "Fraud Detection";
    if (mc) mc.innerHTML = '<a href="/reports">Library</a> › Fraud Detection';
    if (mp) mp.textContent = "Rule-based leakage checks: every row is money or goods that left, or a control that was bypassed. Pick a report, then the filters.";
    var tb = document.getElementById("tabs"); if (tb) tb.setAttribute("aria-label", "Fraud reports");
  }

  // Pulse restarts for deploys take ~10 s; IIS answers 502 meanwhile. Retry reads for up to ~20 s before failing.
  var RETRY_STATUS = { 502: 1, 503: 1, 504: 1 }, RETRY_MAX = 7, RETRY_MS = 3000;
  function get(path, tries) {
    tries = tries || 0;
    var again = function () {
      return new Promise(function (ok) { setTimeout(ok, RETRY_MS); }).then(function () { return get(path, tries + 1); });
    };
    return fetch(API + path, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (RETRY_STATUS[r.status] && tries < RETRY_MAX) return again();
      if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
      return r.json().catch(function () { return {}; }).then(function (b) {
        if (!r.ok) throw new Error(b.detail || b.title || ("The server answered " + r.status + "."));
        return b;
      });
    }, function (e) {
      if (tries < RETRY_MAX) return again();
      throw new Error("Could not reach V2Pulse (" + e.message + "). Check the connection and try again.");
    });
  }
  function csrf() {
    var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : "";
  }
  function post(path, body) {
    return fetch(API + path, { method: "POST", credentials: "same-origin", body: JSON.stringify(body),
                               headers: { Accept: "application/json", "Content-Type": "application/json", "X-CSRF-Token": csrf() } })
      .then(function (r) {
        if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
        return r.json().catch(function () { return {}; }).then(function (b) {
          if (!r.ok) throw new Error(b.detail || b.title || ("The server answered " + r.status + "."));
          return b;
        });
      });
  }
  function fail(e) {
    $("out").classList.remove("busy");
    $("out").innerHTML = '<div class="card"><div class="state"><b>Could not load the report</b>' + esc(e.message) + "</div></div>";
  }

  // ---------------------------------------------------------------- tabs
  function tabDef() { return S.tabs.filter(function (t) { return t.key === S.tab; })[0]; }

  // Optional filters start on the tab's default choice (e.g. Negative OTB opens on the current month), else All.
  function defaults() {
    var f = {};
    tabDef().filters.forEach(function (x) { if (x["default"]) f[x.id] = x["default"]; });
    return f;
  }

  // Report picker: a toggle that collapses the list; open, it shows only the current report's area (e.g. Loyalty)
  // and an "Other areas" button reveals the rest. The collapsed choice is remembered per browser.
  function pickCollapsed(v) {
    try {
      if (v === undefined) return localStorage.getItem("pulse.gap.pickCollapsed") === "1";
      localStorage.setItem("pulse.gap.pickCollapsed", v ? "1" : "0");
    } catch (e) { /* storage blocked: default open */ }
    return !!v;
  }
  function renderTabs() {
    var groups = {}, cur = tabDef();
    S.tabs.forEach(function (t) { (groups[t.group] = groups[t.group] || []).push(t); });
    var names = Object.keys(groups), area = cur ? cur.group : names[0];
    var closed = S.pickClosed === undefined ? (S.pickClosed = pickCollapsed()) : S.pickClosed;
    var shown = S.allAreas ? names : [area];
    var others = names.length - 1;
    var head = '<div class="tpick"><button type="button" class="tpbtn" id="tpToggle" aria-expanded="' + !closed + '" aria-controls="tpList">' +
      '<span class="tpcar" aria-hidden="true">' + (closed ? "▸" : "▾") + '</span><span class="tparea">' + esc(area) + "</span>" +
      (cur ? '<span class="tpsep" aria-hidden="true">›</span><b>' + esc(cur.name) + "</b>" : "") + "</button>" +
      (!closed && others > 0 ? '<button type="button" class="tpall" id="tpAll" aria-pressed="' + !!S.allAreas + '">' +
        (S.allAreas ? "Only " + esc(area) : "Other areas (" + others + ")") + "</button>" : "") + "</div>";
    var list = closed ? "" : '<div class="tplist" id="tpList" role="tablist">' + shown.map(function (g) {
      return '<div class="tgroup"><span>' + esc(g) + "</span>" + groups[g].map(function (t) {
        return '<button class="tab" role="tab" type="button" data-k="' + esc(t.key) + '" aria-selected="' + (t.key === S.tab) +
          '" title="' + esc(t.description) + '">' + esc(t.name) + "</button>";
      }).join("") + "</div>";
    }).join("") + "</div>";
    $("tabs").innerHTML = head + list;
    $("tpToggle").addEventListener("click", function () { S.pickClosed = pickCollapsed(!S.pickClosed); renderTabs(); });
    if ($("tpAll")) $("tpAll").addEventListener("click", function () { S.allAreas = !S.allAreas; renderTabs(); });
    Array.prototype.forEach.call($("tabs").querySelectorAll(".tab"), function (b) {
      b.addEventListener("click", function () {
        if (b.dataset.k === S.tab) return;
        S.allAreas = false;   // after picking, show only that report's area again
        selectTab(b.dataset.k);
      });
    });
  }

  function selectTab(key) {
    // Tabs on another hierarchy (fabric) keep their own choice, so switching back restores the merchandise one.
    var was = S.tab ? levels().join("|") : null;
    S.tab = key; S.data = null; S.sort = null; S.q = ""; S.cf = {}; S.st = "active"; S.pick = {}; S.k = null; S.fopts = {};
    var now = levels().join("|");
    if (was && was !== now) { S.keep[was] = S.sel; S.sel = S.keep[now] || { div: "", sub: "", mc: "" }; }
    var t = tabDef();
    S.f = defaults();
    S.asOf = null; S.asOfNote = null; $("asof").textContent = "…"; $("asofAge").innerHTML = ""; $("asofSub").textContent = t.name;
    var lv = t.levels || ["Division", "Sub-division", "Major category"];
    $("lDiv").textContent = lv[0]; $("lSub").textContent = lv[1]; $("lMc").textContent = lv[2];
    renderTabs();
    $("desc").innerHTML = "<span>" + esc(t.description) + '</span><span class="src">Grain: ' + esc(t.grain) +
      ' · Source: <span class="mono">' + esc(t.source) + "</span>" + (t.store_level ? " · limited to your stores" : "") + "</span>";
    $("gapsWrap").hidden = !t.has_gap_filter;
    $("fSt").hidden = !t.actions;
    $("selSt").value = S.st;
    drawExtra();
    loadTree();
  }

  // The tab's optional filters in the bar, after Store: a list of the column's values (or the tab's fixed choices),
  // a type-to-search box for long lists (vendors), or a from / to date range (f_<id>=from,to).
  function drawExtra() {
    var t = tabDef();
    $("fxs").innerHTML = t.filters.map(function (f, i) {
      var opt = f.required ? "" : ' <span class="opt">(optional)</span>';
      if (f.kind === "date") {
        var ab = (S.f[f.id] || ",").split(",");
        return '<div class="field dt"><span class="lbl">' + esc(f.label) + opt + '</span><div class="dr">' +
          '<input type="date" id="fx' + i + '" value="' + esc(ab[0]) + '" aria-label="' + esc(f.label) + ' from" title="From">' +
          '<span aria-hidden="true">–</span><input type="date" id="fx' + i + 'b" value="' + esc(ab[1] || "") + '" aria-label="' +
          esc(f.label) + ' to" title="To"></div></div>';
      }
      var lb = '<label class="lbl" for="fx' + i + '">' + esc(f.label) + opt + "</label>";
      if (f.search) {
        return '<div class="field">' + lb + '<input class="txt" type="search" id="fx' + i + '" list="fxd' + i +
          '" placeholder="All · type to search" autocomplete="off" disabled><datalist id="fxd' + i + '"></datalist></div>';
      }
      return '<div class="field">' + lb + '<select id="fx' + i + '"></select></div>';
    }).join("");
    t.filters.forEach(function (f, i) {
      if (f.kind === "date") {
        var set = function () {
          var a = $("fx" + i).value, b = $("fx" + i + "b").value;
          S.f[f.id] = a || b ? a + "," + b : ""; run();
        };
        $("fx" + i).addEventListener("change", set); $("fx" + i + "b").addEventListener("change", set);
        return;
      }
      fillFilter(i, f, f.choices ? null : undefined);
      $("fx" + i).addEventListener("change", function (e) {
        var v = e.target.value.trim();
        if (f.search) {
          var m = (S.fopts[f.id] || []).filter(function (o) { return optText(o) === v || o.value === v; })[0];
          if (v && !m) { toast("Pick a " + f.label.toLowerCase() + " from the list.", true); return; }
          v = m ? m.value : "";
        }
        S.f[f.id] = v; run();
      });
    });
  }

  function optText(o) { return o.label ? o.label + " · " + o.value : o.value; }

  function fillFilter(i, f, values) {
    var el = $("fx" + i), cur = S.f[f.id] || "";
    if (!el || f.kind === "date") return;
    var opts = f.choices ? f.choices.map(function (c) { return { value: c }; }) : (values || []);
    if (f.search) {
      S.fopts[f.id] = opts;
      $("fxd" + i).innerHTML = opts.map(function (o) {
        return '<option value="' + esc(optText(o)) + '">' + (o.n != null ? inr.format(o.n) + " rows" : "") + "</option>";
      }).join("");
      var m = opts.filter(function (o) { return o.value === cur; })[0];
      if (document.activeElement !== el) el.value = m ? optText(m) : cur;
      el.disabled = !values;
      return;
    }
    if (cur && !opts.some(function (o) { return o.value === cur; })) opts = [{ value: cur }].concat(opts);
    el.innerHTML = (f.required ? "" : '<option value="">All</option>') + opts.map(function (o) {
      return '<option value="' + esc(o.value) + '"' + (o.value === cur ? " selected" : "") + ">" + esc(optText(o)) +
        (o.n != null ? " (" + inr.format(o.n) + ")" : "") + "</option>";
    }).join("");
    el.disabled = !f.choices && !values;
  }

  // ---------------------------------------------------------------- hierarchy
  function loadTree() {
    var my = ++S.seq;
    setOptions($("selDiv"), [], "", "Loading…");
    get("/" + S.tab + "/hierarchy?gaps=" + ($("gaps").checked ? 1 : 0)).then(function (b) {
      if (my !== S.seq) return;
      S.tree = {}; S.asOf = b.as_of; S.asOfNote = b.as_of_note; S.stores = b.stores || [];
      showAsOf();
      b.data.forEach(function (r) {
        var d = S.tree[r.div] = S.tree[r.div] || { n: 0, subs: {} };
        var s = d.subs[r.sub] = d.subs[r.sub] || { n: 0, mcs: {} };
        s.mcs[r.mc] = r.n; s.n += r.n; d.n += r.n;
      });
      // Keep the current choice where this data set has it ("All" always fits); otherwise clear from the first
      // level it lacks.
      var d = S.tree[S.sel.div];
      if (!d) { S.sel = { div: "", sub: "", mc: "" }; }
      else if (S.sel.sub === ALL) { if (S.sel.mc !== ALL && !(S.sel.mc in divMcs(d))) S.sel.mc = ALL; }
      else if (!d.subs[S.sel.sub]) { S.sel.sub = ""; S.sel.mc = ""; }
      else if (S.sel.mc !== ALL && !(S.sel.mc in d.subs[S.sel.sub].mcs)) { S.sel.mc = ""; }
      fillStores();
      fillTree();
      if (S.sel.mc) run(); else showPick();
    }).catch(fail);
  }

  // Every major category of a division (across its sub-divisions), for "All sub-divisions".
  function divMcs(d) {
    var m = {};
    Object.keys(d.subs).forEach(function (s) {
      Object.keys(d.subs[s].mcs).forEach(function (k) { m[k] = (m[k] || 0) + d.subs[s].mcs[k]; });
    });
    return m;
  }

  // Store filter: store-level tabs list the stores in their data (within your scope); other tabs are company level.
  function fillStores() {
    var el = $("selStore"), t = tabDef();
    if (!t.store_level) {
      S.store = "";
      el.innerHTML = "<option>Company level</option>"; el.disabled = true;
      $("fStore").title = "This report is not by store.";
      return;
    }
    $("fStore").title = "";
    if (S.store && !S.stores.some(function (x) { return x.code === S.store; })) S.store = "";
    el.innerHTML = '<option value="">All stores (' + inr.format(S.stores.length) + ")</option>" + S.stores.map(function (x) {
      return '<option value="' + esc(x.code) + '"' + (x.code === S.store ? " selected" : "") + ">" + esc(x.code) +
        (x.name ? " · " + esc(x.name) : "") + " (" + inr.format(x.n) + ")</option>";
    }).join("");
    el.disabled = !S.stores.length;
  }

  // items: [value, count]; all: [label, count] for an "All" choice (value ALL) at the top, or null.
  function setOptions(el, items, cur, placeholder, all) {
    var opt = function (v, label, n) {
      return '<option value="' + esc(v) + '"' + (v === cur ? " selected" : "") + ">" + esc(label) + " (" + inr.format(n) + ")</option>";
    };
    el.innerHTML = '<option value="">' + esc(placeholder) + "</option>" + (all ? opt(ALL, all[0], all[1]) : "") +
      items.map(function (i) { return opt(i[0], i[0], i[1]); }).join("");
    el.disabled = !items.length && !all;
  }

  function fillTree() {
    var divs = Object.keys(S.tree).sort().map(function (k) { return [k, S.tree[k].n]; });
    var L = levels();
    setOptions($("selDiv"), divs, S.sel.div, divs.length ? "Select " + L[0] : "No data in this report", null);
    var d = S.tree[S.sel.div];
    var subs = d ? Object.keys(d.subs).sort().map(function (k) { return [k, d.subs[k].n]; }) : [];
    setOptions($("selSub"), subs, S.sel.sub, S.sel.div ? "Select " + L[1] : "Pick a " + L[0] + " first",
               d ? ["All " + plural(L[1]), d.n] : null);
    var mcs = [], all = null;
    if (d && S.sel.sub === ALL) {
      var dm = divMcs(d);
      mcs = Object.keys(dm).sort().map(function (k) { return [k, dm[k]]; });
      all = ["All " + plural(L[2]), d.n];
    }
    else if (d && d.subs[S.sel.sub]) {
      var s = d.subs[S.sel.sub];
      mcs = Object.keys(s.mcs).sort().map(function (k) { return [k, s.mcs[k]]; });
      all = ["All " + plural(L[2]), s.n];
    }
    setOptions($("selMc"), mcs, S.sel.mc, S.sel.sub ? "Select " + L[2] : "Pick a " + L[1] + " first", all);
    validate();
  }

  function label(v) { return v === ALL ? "All" : v; }

  // Names of the three mandatory levels, lower case: the merchandise hierarchy, or the tab's own (e.g. fabric).
  function levels() {
    var t = tabDef();
    return ((t && t.levels) || ["Division", "Sub-division", "Major category"]).map(function (x) { return x.toLowerCase(); });
  }
  function plural(s) { return /y$/.test(s) ? s.slice(0, -1) + "ies" : s + "s"; }

  function validate() {
    var L = levels();
    var miss = [["fDiv", L[0], S.sel.div], ["fSub", L[1], S.sel.sub], ["fMc", L[2], S.sel.mc]]
      .filter(function (m) { return !m[2]; });
    ["fDiv", "fSub", "fMc"].forEach(function (id) {
      $(id).classList.toggle("missing", miss.some(function (m) { return m[0] === id; }));
    });
    $("run").disabled = miss.length > 0;
    $("fnote").innerHTML = miss.length
      // 08-Dec-2026 security: level names come from the server catalog - escape them
      ? '<span class="bad">Choose a ' + miss.map(function (m) { return esc(m[1]); }).join(" and ") + " to run.</span> All three are required on every report."
      : "The division, sub-division and category stay chosen when you switch reports.";
    syncUrl();
  }

  // "Data as of" in the masthead: the source's last refresh for the open tab, in IST (a date where the source keeps
  // only a date), the tab name, the source's own data date where it differs, and a warning when it is over a day old.
  var MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  function when(v) {
    var m = /^(\d{4})-(\d{2})(?:-(\d{2}))?(?:[T ](\d{2}):(\d{2}))?/.exec(String(v || ""));
    if (!m) return { text: v ? String(v) : "—", date: null };
    var d = new Date(+m[1], +m[2] - 1, +(m[3] || 1));
    var text = (m[3] ? +m[3] + " " : "") + MON[+m[2] - 1] + " " + m[1] + (m[4] ? ", " + m[4] + ":" + m[5] + " IST" : "");
    return { text: text, date: m[3] ? d : null };
  }
  function showAsOf() {
    var w = when(S.asOf), t = tabDef();
    $("asof").textContent = w.text;
    var age = w.date ? Math.floor((new Date().setHours(0, 0, 0, 0) - w.date.getTime()) / 864e5) : 0;
    $("asofAge").innerHTML = age > 1 ? '<span class="agepill">' + age + " days old</span>" : "";
    var note = S.asOfNote ? " · " + S.asOfNote.label + " " + when(S.asOfNote.value).text : "";
    $("asofSub").textContent = (t ? t.name : "") + note;
  }

  function syncUrl() {
    var p = new URLSearchParams();
    p.set("tab", S.tab);
    ["div", "sub", "mc"].forEach(function (k) { if (S.sel[k]) p.set(k, S.sel[k]); });
    if (S.store) p.set("store", S.store);
    try { history.replaceState(null, "", PAGE + "?" + p.toString()); } catch (e) { /* ignore */ }
  }

  function showPick() {
    $("out").innerHTML = '<div class="card"><div class="state"><b>Pick a division, sub-division and major category</b>' +
      "Division is required. For sub-division and major category, pick one or choose All.</div></div>";
  }

  // ---------------------------------------------------------------- run
  // except: leave out that column's own filter (its value list must show every value the other filters allow).
  function query(except) {
    var p = new URLSearchParams({ div: S.sel.div, sub: S.sel.sub, mc: S.sel.mc, gaps: $("gaps").checked ? "1" : "0", st: S.st });
    if (S.store) p.set("store", S.store);
    Object.keys(S.f).forEach(function (k) { if (S.f[k]) p.set("f_" + k, S.f[k]); });
    Object.keys(S.cf).forEach(function (k) { if (k !== except) p.set("c_" + k, S.cf[k]); });
    if (S.k != null) p.set("k", S.k);
    return p.toString();
  }

  function run() {
    if (!S.sel.mc) return;
    var my = ++S.seq;
    $("out").classList.add("busy");
    if (!S.data) $("out").innerHTML = '<div class="state">Running the report…</div>';
    get("/" + S.tab + "/run?" + query()).then(function (b) {
      if (my !== S.seq) return;
      S.data = b.data; S.sort = null; S.q = ""; S.pick = {};
      // Rows travel with their row key (actions) so search, sort and marking keep them together.
      S.data.items = b.data.rows.map(function (r, i) { return { v: r, k: b.data.keys ? b.data.keys[i] : null }; });
      var t = tabDef();
      t.filters.forEach(function (f, i) {
        if (!f.choices && f.kind !== "date") fillFilter(i, f, b.data.filter_values[f.id] || []);
      });
      validate();
      render();
    }).catch(function (e) { if (my === S.seq) fail(e); });
  }

  function render() {
    var d = S.data, t = tabDef();
    $("out").classList.remove("busy");
    // A tile with a link filters the rows below (and the Excel file) to what it counts; click it again for all rows.
    var kpis = d.kpis.map(function (k, i) {
      var cls = "kpi" + (i === 0 ? " lead" : "") + (k.link ? " link" : "");
      var inner = '<span class="k">' + esc(k.label) + '</span><span class="v">' + fmt(k.value, k.type) + "</span>";
      return k.link ? '<button type="button" class="' + cls + '" data-k="' + i + '" aria-pressed="' + (S.k === i) +
        '" title="' + (S.k === i ? "Show all rows again" : "Show only these rows") + '">' + inner + "</button>"
        : '<div class="' + cls + '">' + inner + "</div>";
    }).join("");
    var bars = "";
    if (d.breakdown) {
      var max = Math.max.apply(null, [1].concat(d.breakdown.rows.map(function (r) { return r.n; })));
      bars = d.breakdown.rows.map(function (r) {
        return '<div class="bar"><span class="nm" title="' + esc(r.key) + '">' + esc(r.key) + '</span><span class="val">' +
          inr.format(r.n) + '</span><div class="track"><div class="fill" style="width:' + (r.n / max * 100).toFixed(1) + '%"></div></div></div>';
      }).join("") || '<div class="state">No rows.</div>';
    }
    var exportHref = API + "/" + S.tab + "/export?" + query();
    $("out").innerHTML =
      '<div style="display:grid;gap:14px">' +
      '<div class="kpis">' + kpis + "</div>" +
      (d.truncated ? '<div class="warnline">' + inr.format(d.total) + " rows match. The table shows the first " +
        inr.format(d.rows.length) + "; the figures above and the Excel file cover all of them.</div>" : "") +
      '<div class="split' + (d.breakdown ? "" : " one") + '">' + (d.breakdown ?
      '<div class="card"><div class="card-h"><h2>By ' + esc(d.breakdown.label.toLowerCase()) + '</h2></div><div class="bars">' + bars + "</div></div>" : "") +
      '<div class="card"><div class="card-h"><div><h2>' + esc(t.name) + '</h2><span class="sub">' + esc(S.sel.div) + " › " +
      esc(label(S.sel.sub)) + " › " + esc(label(S.sel.mc)) + (S.store ? " · Store " + esc(S.store) : "") + "</span></div>" +
      '<div class="tools"><input class="search" id="q" type="search" placeholder="Search these rows" aria-label="Search these rows">' +
      '<a class="btn" id="xl" href="' + esc(exportHref) + '"' + (d.total ? "" : ' aria-disabled="true"') + ">Export to Excel</a></div></div>" +
      chips() + (acts() ? '<div class="stline" id="stline"></div><div class="bulk" id="bulk" hidden></div>' : "") +
      '<div class="tw"><table><thead><tr>' +
      (acts() && S.canAct ? '<th class="ck"><input type="checkbox" id="ckall" aria-label="Select all rows shown"></th>' : "") +
      (acts() ? '<th data-i="-1">Status</th>' : "") +
      d.columns.map(function (c, i) {
        var on = S.cf[c.key] != null;
        return '<th data-i="' + i + '"' + (numeric(c.type) ? ' class="r"' : "") + '><span class="thw"><span>' + esc(c.label) +
          '</span><button type="button" class="cfb" data-c="' + esc(c.key) + '" aria-pressed="' + on + '" aria-label="Filter ' +
          esc(c.label) + '" title="Filter ' + esc(c.label) + '">' + (on ? "▼" : "▾") + "</button></span></th>";
      }).join("") + '</tr></thead><tbody id="tb"></tbody></table></div>' +
      '<div class="foot"><span id="cnt"></span><span>' + (acts()
        ? (S.canAct ? "Tick rows to mark them, or click a status to mark one row and see its history. "
                    : "Statuses are set by the gap owners (permission gap.action). ") +
          "Resolved rows still in the data after " + S.reopenDays + " days reopen."
        : "Read-only. Fix the gap in SAP or the plan; it clears here after the next refresh.") + "</span></div>" +
      "</div></div></div>";
    $("q").addEventListener("input", function (e) { S.q = e.target.value.trim().toLowerCase(); drawRows(); });
    if (acts()) {
      drawStatus();
      $("tb").addEventListener("click", function (e) {
        var b = e.target.closest("button.stb");
        if (b) { e.stopPropagation(); openAction(b); }
      });
      if (S.canAct) {
        $("tb").addEventListener("change", function (e) {
          var x = e.target;
          if (!x.matches("input.rk")) return;
          if (x.checked) S.pick[x.dataset.k] = 1; else delete S.pick[x.dataset.k];
          x.closest("tr").classList.toggle("picked", x.checked);
          drawBulk();
        });
        $("ckall").addEventListener("change", function (e) {
          Array.prototype.forEach.call(document.querySelectorAll("#tb input.rk"), function (x) {
            x.checked = e.target.checked;
            if (x.checked) S.pick[x.dataset.k] = 1; else delete S.pick[x.dataset.k];
            x.closest("tr").classList.toggle("picked", x.checked);
          });
          drawBulk();
        });
      }
    }
    Array.prototype.forEach.call(document.querySelectorAll("button.cfb"), function (b) {
      b.addEventListener("click", function (e) { e.stopPropagation(); openFilter(b); });
    });
    Array.prototype.forEach.call(document.querySelectorAll("button.kpi[data-k], button[data-kx]"), function (b) {
      b.addEventListener("click", function () {
        var i = b.dataset.kx ? null : +b.dataset.k;
        S.k = S.k === i ? null : i; run();
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("button[data-cfx]"), function (b) {
      b.addEventListener("click", function () {
        if (b.dataset.cfx === "*") S.cf = {}; else delete S.cf[b.dataset.cfx];
        run();
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("th[data-i]"), function (th) {
      th.addEventListener("click", function () {
        var i = +th.dataset.i;   // -1 = the Status column
        S.sort = S.sort && S.sort.i === i ? { i: i, dir: -S.sort.dir } : { i: i, dir: i >= 0 && numeric(d.columns[i].type) ? -1 : 1 };
        drawRows();
      });
    });
    drawRows();
  }

  function drawRows() {
    var d = S.data, items = d.items, act = acts();
    if (S.q) items = items.filter(function (it) {
      return (it.v.join("\u0001") + "\u0001" + (act ? actOf(it.k).label + "\u0001" + actOf(it.k).remark : ""))
        .toLowerCase().indexOf(S.q) >= 0;
    });
    if (S.sort) {
      var i = S.sort.i, dir = S.sort.dir, num = i >= 0 && numeric(d.columns[i].type);
      var val = i < 0 ? function (it) { return ORDER[actOf(it.k).status]; } : function (it) { return it.v[i]; };
      items = items.slice().sort(function (a, b) {
        var x = val(a), y = val(b);
        if (x == null) return 1; if (y == null) return -1;
        return (i < 0 || num ? Number(x) - Number(y) : String(x).localeCompare(String(y))) * dir;
      });
    }
    Array.prototype.forEach.call(document.querySelectorAll("th[data-i]"), function (th) {
      var on = S.sort && S.sort.i === +th.dataset.i;
      if (on) th.setAttribute("aria-sort", S.sort.dir > 0 ? "ascending" : "descending"); else th.removeAttribute("aria-sort");
    });
    var ncol = d.columns.length + (act ? 1 : 0) + (act && S.canAct ? 1 : 0);
    $("tb").innerHTML = items.map(function (it) {
      var pre = "";
      if (act) {
        var a = actOf(it.k), on = !!S.pick[it.k];
        pre = (S.canAct ? '<td class="ck"><input type="checkbox" class="rk" data-k="' + esc(it.k) + '"' + (on ? " checked" : "") +
                          ' aria-label="Select row"></td>' : "") +
          // 08-Dec-2026 security: the marker's name / time were outside esc() inside title="..." (attribute injection)
          '<td class="stc"><button type="button" class="stb st-' + esc(a.status) + '" data-k="' + esc(it.k) + '" title="' +
          esc((a.remark ? a.label + ": " + a.remark : a.label) + (a.by ? " · " + (a.by_name || a.by) + ", " + when(a.at).text : "")) + '">' +
          esc(a.label) + (a.reopened ? ' <span class="reo">reopened</span>' : "") + "</button>" +
          (a.remark ? '<div class="rmk" title="' + esc(a.remark) + '">' + esc(a.remark) + "</div>" : "") + "</td>";
      }
      return "<tr" + (act && S.pick[it.k] ? ' class="picked"' : "") + ">" + pre + it.v.map(function (v, j) {
        var c = d.columns[j], num = numeric(c.type), n = Number(v);
        var cls = num ? "r" + (/gap|vs |short/i.test(c.label) && isFinite(n) && v !== null ? (n < 0 ? " neg" : n > 0 ? " pos" : "") : "")
          : (String(v || "").length > 40 ? "wrap" : "");
        return "<td" + (cls ? ' class="' + cls + '"' : "") + ">" + fmt(v, c.type) + "</td>";
      }).join("") + "</tr>";
    }).join("") || '<tr><td colspan="' + ncol + '"><div class="state">No rows match.</div></td></tr>';
    if ($("ckall")) $("ckall").checked = items.length > 0 && items.every(function (it) { return S.pick[it.k]; });
    $("cnt").textContent = (S.q ? inr.format(items.length) + " of " : "") + inr.format(d.items.length) + " rows shown" +
      (Object.keys(S.cf).length ? " after column filters" : "") +
      (d.truncated ? " (" + inr.format(d.total) + " in total)" : "");
  }

  // ---------------------------------------------------------------- actions
  var ORDER = { open: 0, review: 1, progress: 2, resolved: 3, ignored: 4 };
  function acts() { var t = tabDef(); return !!(t && t.actions && S.data && S.data.keys); }
  function stLabel(k) { var s = S.statuses.filter(function (x) { return x.key === k; })[0]; return s ? s.label : k; }
  function actOf(k) {
    return S.data.actions[k] || { status: "open", label: stLabel("open"), remark: "", reopened: false, by: null };
  }
  // Does the "Show" choice list a row with this status?
  function shown(st) { return S.st === "all" || (S.st === "active" ? !HIDDEN[st] : S.st === st); }

  // Counts per status under the run's filters; a click shows that status (or back to the default view).
  function drawStatus() {
    var el = $("stline");
    if (!el || !S.data.status) return;
    el.innerHTML = '<span class="stk">Action status</span>' + S.data.status.map(function (s) {
      var cur = S.st === s.key;
      // 08-Dec-2026 security: escape the server status key in attributes
      return '<button type="button" class="stchip st-' + esc(s.key) + '" data-st="' + esc(s.key) + '" aria-pressed="' + cur + '">' +
        esc(s.label) + " <b>" + (s.n == null ? "—" : inr.format(s.n)) + "</b>" +
        (s.hidden && S.st === "active" ? ' <small>hidden</small>' : "") + "</button>";
    }).join("") + (S.st !== "active" ? '<button type="button" class="linkbtn" data-st="active">Back to open work</button>' : "") +
      (S.data.status_note ? '<span class="stnote">' + esc(S.data.status_note) + "</span>" : "");
    Array.prototype.forEach.call(el.querySelectorAll("[data-st]"), function (b) {
      b.addEventListener("click", function () { setSt(S.st === b.dataset.st ? "active" : b.dataset.st); });
    });
  }
  function setSt(st) { S.st = st; $("selSt").value = st; S.pick = {}; run(); }

  function statusOptions(cur) {
    return S.statuses.map(function (s) {
      return '<option value="' + esc(s.key) + '"' + (s.key === cur ? " selected" : "") + ">" + esc(s.label) + "</option>";   // 08-Dec-2026 security: esc key
    }).join("");
  }

  function drawBulk() {
    var el = $("bulk"), n = Object.keys(S.pick).length;
    if (!el) return;
    el.hidden = !n;
    if (!n) { el.innerHTML = ""; return; }
    if (!$("bkSt")) {
      el.innerHTML = '<span class="bkn" id="bkn"></span><label class="bkl">Mark as <select id="bkSt">' + statusOptions("review") +
        '</select></label><input class="search bkr" id="bkRm" maxlength="500" placeholder="Remark (optional)" aria-label="Remark">' +
        '<button type="button" class="btn primary" id="bkGo">Apply</button><button type="button" class="linkbtn" id="bkClr">Clear selection</button>';
      $("bkGo").addEventListener("click", function () { mark(Object.keys(S.pick), $("bkSt").value, $("bkRm").value, $("bkGo")); });
      $("bkClr").addEventListener("click", function () { S.pick = {}; drawRows(); drawBulk(); });
    }
    $("bkn").textContent = inr.format(n) + (n === 1 ? " row" : " rows") + " selected";
  }

  // Save a status for rows, then update the page in place (no re-run): badges, the counts, and rows the "Show" choice
  // no longer lists drop out. The headline figures catch up on the next run.
  function mark(keys, status, remark, btn) {
    if (!keys.length) return Promise.resolve();
    if (keys.length > 500) { toast("Mark at most 500 rows at a time.", true); return Promise.resolve(); }
    if (btn) btn.disabled = true;
    return post("/" + S.tab + "/actions", { keys: keys, status: status, remark: remark || "" }).then(function (b) {
      var moved = 0;
      keys.forEach(function (k) {
        var was = actOf(k).status, now = b.data[k];
        if (!now) return;
        S.data.actions[k] = now;
        if (S.data.status) S.data.status.forEach(function (s) {
          if (s.n == null) return;
          if (s.key === was) s.n -= 1;
          if (s.key === now.status) s.n += 1;
        });
        if (!shown(now.status)) moved++;
        delete S.pick[k];
      });
      if (moved) S.data.items = S.data.items.filter(function (it) { return shown(actOf(it.k).status); });
      if (moved || S.data.status) S.data.status_note = "Figures above update on the next run.";
      drawStatus(); drawRows(); drawBulk();
      toast("Marked " + inr.format(keys.length) + (keys.length === 1 ? " row " : " rows ") + stLabel(status) +
            (moved ? "; " + inr.format(moved) + " moved out of this view" : "") + ".");
    }).catch(function (e) { toast(e.message, true); }).then(function () { if (btn) btn.disabled = false; });
  }

  function toast(msg, bad) {
    var el = $("toast");
    el.textContent = msg; el.className = "toast" + (bad ? " bad" : ""); el.hidden = false;
    clearTimeout(toast.t); toast.t = setTimeout(function () { el.hidden = true; }, bad ? 7000 : 4000);
  }

  // One row: its status, remark and history; holders of gap.action can change it here.
  function openAction(btn) {
    var k = btn.dataset.k, a = actOf(k), was = $("cfpop") && $("cfpop").dataset.c === "act:" + k;
    closeFilter();
    if (was) return;
    var pop = document.createElement("div");
    pop.id = "cfpop"; pop.className = "cfpop actpop"; pop.dataset.c = "act:" + k;
    pop.setAttribute("role", "dialog"); pop.setAttribute("aria-label", "Action status");
    document.body.appendChild(pop);
    var r = btn.getBoundingClientRect();
    pop.style.top = (window.scrollY + r.bottom + 4) + "px";
    pop.style.left = Math.max(8, Math.min(window.scrollX + r.left, window.scrollX + document.documentElement.clientWidth - 340)) + "px";
    document.addEventListener("mousedown", outside, true);
    document.addEventListener("keydown", escKey, true);
    pop.innerHTML = '<div class="cfh">Action status</div>' +
      (S.canAct
        ? '<div class="strad">' + S.statuses.map(function (s) {
            // 08-Dec-2026 security: escape the server status key in attributes
            return '<label class="cfrow"><input type="radio" name="ast" value="' + esc(s.key) + '"' + (s.key === a.status ? " checked" : "") +
              '> <span class="stb st-' + esc(s.key) + '">' + esc(s.label) + "</span></label>";
          }).join("") + "</div>" +
          '<textarea id="aRm" class="search arm" maxlength="500" rows="2" placeholder="Remark (optional)" aria-label="Remark">' +
          esc(a.remark || "") + "</textarea>" +
          '<div class="cfacts"><button type="button" class="btn" id="aCx">Cancel</button><button type="button" class="btn primary" id="aOk">Save</button></div>'
        : '<div><span class="stb st-' + esc(a.status) + '">' + esc(a.label) + "</span>" + (a.remark ? " " + esc(a.remark) : "") + "</div>") +
      '<div class="cfh hh">History</div><div class="hist" id="aHist"><div class="cfnote">Loading…</div></div>';
    if (S.canAct) {
      $("aCx").addEventListener("click", closeFilter);
      $("aOk").addEventListener("click", function () {
        var st = pop.querySelector("input[name=ast]:checked").value;
        mark([k], st, $("aRm").value, $("aOk")).then(closeFilter);
      });
    }
    get("/" + S.tab + "/actions/" + k).then(function (b) {
      if (!$("aHist")) return;
      $("aHist").innerHTML = b.data.log.length ? b.data.log.map(function (h) {
        return '<div class="hrow"><b>' + esc(h.status) + "</b>" + (h.prev ? ' <span class="cfnote">from ' + esc(h.prev) + "</span>" : "") +
          '<div class="cfnote">' + esc(h.by_name || h.by) + " · " + esc(when(h.at).text) + "</div>" +
          (h.remark ? "<div>" + esc(h.remark) + "</div>" : "") + "</div>";
      }).join("") : '<div class="cfnote">Not marked yet: Open.</div>';
    }).catch(function (e) { if ($("aHist")) $("aHist").innerHTML = '<div class="cfnote">' + esc(e.message) + "</div>"; });
  }

  // ---------------------------------------------------------------- column filters
  // Each column header has a filter: a value checklist for text, a condition for numbers, a range for dates. They are
  // applied in Snowflake (query parameter c_<COLUMN>), so the figures, the breakdown and the Excel file follow them.
  var OPS = [["eq", "equals"], ["gt", "greater than"], ["ge", "at least"], ["lt", "less than"], ["le", "at most"], ["bt", "between"]];
  var SIGN = { eq: "=", gt: ">", ge: "≥", lt: "<", le: "≤" };

  function colOf(key) { return S.data.columns.filter(function (c) { return c.key === key; })[0]; }

  function describe(key) {
    var c = colOf(key) || { label: key, type: "t" }, raw = S.cf[key], op = raw.split(":")[0], v = raw.slice(op.length + 1);
    var unit = c.type === "p" || c.type === "pc" ? "%" : "";
    if (op === "in") {
      var vals = JSON.parse(v);
      return c.label + ": " + vals.slice(0, 2).join(", ") + (vals.length > 2 ? " +" + (vals.length - 2) : "");
    }
    if (op === "bt") { var ab = v.split(","); return c.label + " " + ab[0] + unit + " – " + ab[1] + unit; }
    return c.label + " " + SIGN[op] + " " + v + unit;
  }

  function chips() {
    var keys = Object.keys(S.cf), tile = S.k != null && S.data && S.data.kpis[S.k];
    if (!keys.length && !tile) return "";
    return '<div class="cfchips" aria-label="Column filters">' + (tile ? '<span class="cfchip">Tile: ' + esc(tile.label) +
      '<button type="button" data-kx="1" aria-label="Show all rows">×</button></span>' : "") + keys.map(function (k) {
      return '<span class="cfchip">' + esc(describe(k)) + '<button type="button" data-cfx="' + esc(k) +
        '" aria-label="Remove filter">×</button></span>';
    }).join("") + (keys.length > 1 ? '<button type="button" class="linkbtn" data-cfx="*">Clear all</button>' : "") + "</div>";
  }

  function closeFilter() {
    var pop = $("cfpop");
    if (pop) pop.parentNode.removeChild(pop);
    document.removeEventListener("mousedown", outside, true);
    document.removeEventListener("keydown", escKey, true);
  }
  function outside(e) { var pop = $("cfpop"); if (pop && !pop.contains(e.target) && !e.target.closest("button.cfb, #tb button.stb")) closeFilter(); }
  function escKey(e) { if (e.key === "Escape") closeFilter(); }

  function openFilter(btn) {
    var key = btn.dataset.c, c = colOf(key), was = $("cfpop") && $("cfpop").dataset.c === key;
    closeFilter();
    if (was) return;   // a second click on the same button closes it
    var pop = document.createElement("div");
    pop.id = "cfpop"; pop.className = "cfpop"; pop.dataset.c = key;
    pop.setAttribute("role", "dialog"); pop.setAttribute("aria-label", "Filter " + c.label);
    document.body.appendChild(pop);
    var r = btn.getBoundingClientRect();
    pop.style.top = (window.scrollY + r.bottom + 4) + "px";
    pop.style.left = Math.max(8, Math.min(window.scrollX + r.left - 120,
                                          window.scrollX + document.documentElement.clientWidth - 300)) + "px";
    document.addEventListener("mousedown", outside, true);
    document.addEventListener("keydown", escKey, true);
    if (c.type === "t" || c.type === "g") textFilter(pop, c); else rangeFilter(pop, c);
  }

  function apply(key, raw) { if (raw) S.cf[key] = raw; else delete S.cf[key]; closeFilter(); run(); }

  function textFilter(pop, c) {
    pop.innerHTML = '<div class="cfh">' + esc(c.label) + '</div><div class="state">Loading values…</div>';
    get("/" + S.tab + "/values?col=" + encodeURIComponent(c.key) + "&" + query(c.key)).then(function (b) {
      if (!$("cfpop") || $("cfpop").dataset.c !== c.key) return;
      var cur = S.cf[c.key] && S.cf[c.key].indexOf("in:") === 0 ? JSON.parse(S.cf[c.key].slice(3)) : null;
      pop.innerHTML = '<div class="cfh">' + esc(c.label) + "</div>" +
        '<input type="search" class="search cfs" id="cfq" placeholder="Search values" aria-label="Search values">' +
        '<label class="cfrow cfall"><input type="checkbox" id="cfall"> <b>Select all</b></label>' +
        '<div class="cflist" id="cflist">' + b.data.map(function (o, i) {
          var on = !cur || cur.indexOf(o.value) >= 0;
          return '<label class="cfrow" data-v="' + esc(String(o.value).toLowerCase()) + '"><input type="checkbox" data-i="' + i + '"' +
            (on ? " checked" : "") + "> <span>" + esc(o.value) + "</span><small>" + inr.format(o.n) + "</small></label>";
        }).join("") + "</div>" +
        (b.more ? '<div class="cfnote">Showing the 300 most common values; search narrows this list only.</div>' : "") +
        '<div class="cfacts"><button type="button" class="btn" id="cfclr">Clear</button>' +
        '<button type="button" class="btn primary" id="cfok">Apply</button></div>';
      var boxes = function () { return Array.prototype.slice.call(pop.querySelectorAll("#cflist input")); };
      var sync = function () { $("cfall").checked = boxes().every(function (x) { return x.checked; }); };
      sync();
      $("cfq").focus();
      $("cfq").addEventListener("input", function (e) {
        var q = e.target.value.trim().toLowerCase();
        Array.prototype.forEach.call(pop.querySelectorAll("#cflist .cfrow"), function (row) {
          row.hidden = !!q && row.dataset.v.indexOf(q) < 0;
        });
      });
      $("cfall").addEventListener("change", function (e) {
        boxes().forEach(function (x) { if (!x.closest(".cfrow").hidden) x.checked = e.target.checked; });
      });
      $("cflist").addEventListener("change", sync);
      $("cfclr").addEventListener("click", function () { apply(c.key, null); });
      $("cfok").addEventListener("click", function () {
        var picked = boxes().filter(function (x) { return x.checked; }).map(function (x) { return b.data[+x.dataset.i].value; });
        if (!picked.length) { $("cfq").setCustomValidity("Tick at least one value."); $("cfq").reportValidity(); return; }
        apply(c.key, picked.length === b.data.length && !b.more ? null : "in:" + JSON.stringify(picked));
      });
    }).catch(function (e) {
      pop.innerHTML = '<div class="cfh">' + esc(c.label) + '</div><div class="state">' + esc(e.message) + "</div>";
    });
  }

  function rangeFilter(pop, c) {
    var isDate = c.type === "d", unit = c.type === "p" || c.type === "pc" ? " (%)" : "";
    var raw = S.cf[c.key] || "", op = raw ? raw.split(":")[0] : (isDate ? "bt" : "gt");
    var v = raw ? raw.slice(op.length + 1).split(",") : ["", ""];
    var input = function (id, val, lbl) {
      return '<label class="cfrow cfin"><span>' + lbl + '</span><input id="' + id + '" class="search" type="' +
        (isDate ? "date" : "number") + '" step="any" value="' + esc(val || "") + '"></label>';
    };
    if (isDate) {
      var from = op === "le" ? "" : v[0], to = op === "bt" ? v[1] : op === "le" ? v[0] : "";
      pop.innerHTML = '<div class="cfh">' + esc(c.label) + "</div>" + input("cfa", from, "From") + input("cfb", to, "To");
    } else {
      pop.innerHTML = '<div class="cfh">' + esc(c.label) + unit + '</div><select id="cfop" aria-label="Condition">' +
        OPS.map(function (o) { return '<option value="' + o[0] + '"' + (o[0] === op ? " selected" : "") + ">" + o[1] + "</option>"; }).join("") +
        "</select>" + input("cfa", v[0], "Value") + '<div id="cfbw"' + (op === "bt" ? "" : " hidden") + ">" + input("cfb", v[1], "and") + "</div>";
      $("cfop").addEventListener("change", function (e) { $("cfbw").hidden = e.target.value !== "bt"; });
    }
    pop.insertAdjacentHTML("beforeend", '<div class="cfacts"><button type="button" class="btn" id="cfclr">Clear</button>' +
      '<button type="button" class="btn primary" id="cfok">Apply</button></div>');
    $("cfa").focus();
    $("cfclr").addEventListener("click", function () { apply(c.key, null); });
    $("cfok").addEventListener("click", function () {
      var a = $("cfa").value.trim(), b = $("cfb") ? $("cfb").value.trim() : "";
      if (isDate) { apply(c.key, a && b ? "bt:" + a + "," + b : a ? "ge:" + a : b ? "le:" + b : null); return; }
      var o = $("cfop").value;
      if (a === "" || (o === "bt" && b === "")) { apply(c.key, null); return; }
      apply(c.key, o + ":" + (o === "bt" ? a + "," + b : a));
    });
  }

  // ---------------------------------------------------------------- events
  $("selDiv").addEventListener("change", function (e) { S.sel = { div: e.target.value, sub: "", mc: "" }; S.data = null; S.cf = {}; S.k = null; fillTree(); showPick(); });
  $("selSub").addEventListener("change", function (e) {
    S.sel.sub = e.target.value; S.data = null; S.f = defaults(); S.cf = {}; S.k = null;
    S.sel.mc = S.sel.sub === ALL ? ALL : "";   // all sub-divisions means all their major categories
    fillTree();
    if (S.sel.mc) { resetColFilters(); run(); } else showPick();
  });
  $("selMc").addEventListener("change", function (e) { S.sel.mc = e.target.value; S.f = defaults(); S.cf = {}; S.k = null; validate(); resetColFilters(); if (S.sel.mc) run(); else showPick(); });
  $("selStore").addEventListener("change", function (e) { S.store = e.target.value; S.cf = {}; S.pick = {}; validate(); if (S.sel.mc) run(); });
  $("gaps").addEventListener("change", function () { loadTree(); });
  $("selSt").addEventListener("change", function (e) { S.st = e.target.value; S.pick = {}; if (S.sel.mc) run(); });
  $("run").addEventListener("click", run);

  function resetColFilters() { drawExtra(); }

  var p = new URLSearchParams(location.search);
  S.sel = { div: p.get("div") || "", sub: p.get("sub") || "", mc: p.get("mc") || "" };
  S.store = p.get("store") || "";
  get("/catalog" + (FRAUD ? "?lib=fraud" : "")).then(function (b) {
    S.tabs = b.data;
    if (!S.tabs.length) {
      $("out").innerHTML = '<div class="card"><div class="state"><b>No reports here for you</b><br>' +
        (FRAUD ? "Fraud Detection is open only to named users. Ask the report owner for access." : "No gap reports are open to your role.") + "</div></div>";
      return;
    }
    S.statuses = b.statuses || []; S.reopenDays = b.reopen_days || 7;
    S.canAct = !!(b.user && b.user.can_act);
    $("selSt").innerHTML = '<option value="active">Open work (hide Resolved, Ignore)</option><option value="all">Everything</option>' +
      S.statuses.map(function (s) { return '<option value="' + esc(s.key) + '">' + esc(s.label) + " only</option>"; }).join("");   // 08-Dec-2026 security: esc key
    if (b.user) $("who").innerHTML = esc(b.user.name) + (b.user.scope ? " · " + esc(b.user.scope) : "");
    var want = p.get("tab");
    selectTab(S.tabs.some(function (t) { return t.key === want; }) ? want : S.tabs[0].key);
  }).catch(fail);
})();
