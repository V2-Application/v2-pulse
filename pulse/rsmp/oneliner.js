(function () {
  // Retail Support one-liner layout (18-Dec-2026, V64150: "change the format one liners of the retail support ... like the given scs" -
  // the AUDIT SCRAP SALE REPORT - One liner dashboard's look; decided: same look, the report's own data and page). Opened by app.js
  // when the address has view=oneliner (rs_oneliners.py files those links). ?sheet = the summary tab (TOTAL + territory / zone or
  // owner rows), ?detail = the tab under it (STORE WISE / DETAIL / the candidate list). Reads the page's own API (data-api).
  // 31-Dec-2026 (V64150: "should have the filter button" and "on click on only charts field it should show the details of that"), Retail
  // Support pages only: a Filter button (every column of the list, rsmp/rs-filter.js) - the cards, charts, summary and list are recounted
  // from the rows left (xrows) - and a click on any bar, segment, month, table figure or card opens the rows it counts. Both read BK: the
  // summary's own list ("drill" of the sheet), else the tab under it, whose hidden "ol" columns are the summary's (rs_live.with_ol).
  // Tabs: One liner (filter bar, KPI cards, the detail rows highest gap first) and the summary table. Filters: the summary's first
  // text columns (TERRITORY, ZONE / OWNER NAME); they filter the cards, the summary rows and the detail rows (same column names).
  var P = new URLSearchParams(location.search);
  var API = document.body.getAttribute("data-api") || "";
  var back = (document.body.getAttribute("data-ol-back") || "custom:retailsupport|Retail Support").split("|");   // data-ol-back: a one-liner outside Retail Support (Planning > FA)
    // only Retail Support's one-liners open this (the HR dashboard page's own back link is Retail Ops)
  var h1 = document.querySelector("header h1");
  var NAME = (h1 ? h1.textContent : document.title.split("·")[0]).trim().replace(/\s*-?\s*one\s*liner$/i, "");
  var SUMK = P.get("sheet") || "", DETK = P.get("detail") || "";
  var TOT = /^(TOTAL|TTL|GRAND TOTAL)$/i, SUBT = /^(SUB ?TOTAL|TERRITORY TOTAL)$/i;
  var GAPRX = /SHORT|GAP|VACANT|PENDING|EXCESS|DIFF|DELAY|ABSCOND|NOT\b|MISS|BACKOUT|REJECT/i;
  var KEYCOLS = /^(TERRITORY|ZONE|CLUSTER|ST[ _-]?CD|ST[ _-]?CODE|STORE ?CODE|ST[ _-]?NM|ST[ _-]?NAME|STORE ?NAME|STORE|NAME|CANDIDATE ?NAME|EMP[ _-]?NAME|E[ _-]?CODE|EMP[ _-]?CODE|EMP[ _-]?CD|OWNER ?NAME|DESIG.*|LOCATION|LOC)$/i;

  var css = document.createElement("link");
  css.rel = "stylesheet"; css.href = "/rsmp/oneliner.css";
  document.head.appendChild(css);
  document.title = NAME + " - One liner · V2Pulse";

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function get(path) {
    return fetch(API + path, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
      if (!r.ok) return r.json().catch(function () { return {}; }).then(function (j) { throw new Error(j.detail || ("Could not load (" + r.status + ").")); });
      return r.json();
    });
  }
  function up(s) { return String(s == null ? "" : s).replace(/\s+/g, " ").trim().toUpperCase(); }
  function isNum(c) { return c && (c.fmt === "num" || c.fmt === "pct"); }
  function lab(c) {   // a card's name: the server's tile label, else the column under its band (HR dashboard: SEAT · BGT, EMP · BGT)
    if (typeof c.tile === "string") return c.tile;
    var g = (c.groups || []).filter(function (x) { return x && !/^(TOTAL|GRAND TOTAL)$/i.test(String(x).trim()); });
    return g.length ? g[g.length - 1] + " · " + c.name : c.name;
  }
  function full(v, c) {
    if (v === null || v === undefined || v === "" || !isFinite(Number(v))) return v == null ? "" : String(v);
    var x = Number(v);
    if (c && c.fmt === "pct") return (x * 100).toFixed(1) + "%";
    var dp = c && c.dp != null ? c.dp : (x % 1 ? 2 : 0);
    return x.toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: dp });
  }
  function short(v, c) {   // "Values in Auto", as the dashboard: 89.9 K, 1.57 L, 2.3 Cr
    if (v === null || v === undefined || v === "" || !isFinite(Number(v))) return "—";
    var x = Number(v), a = Math.abs(x);
    if (c && c.fmt === "pct") return (x * 100).toFixed(1) + "%";
    if (a >= 1e7) return (x / 1e7).toFixed(2) + " Cr";
    if (a >= 1e5) return (x / 1e5).toFixed(2) + " L";
    if (a >= 1e4) return (x / 1e3).toFixed(1) + " K";
    return x.toLocaleString("en-IN", { maximumFractionDigits: a % 1 ? 1 : 0 });
  }
  function totalRow(r) { return TOT.test(up(r[0])) || TOT.test(up(r[1])); }
  function subRow(r) { return SUBT.test(up(r[0])) || SUBT.test(up(r[1])); }

  // ---- page skeleton
  // 23-Dec-2026 (RETAIL INTERVIEW TRACKER: "its dashboard, it must contain charts"; then "apply these dashboard format for all retail
  // support one-liner reports"): #ol-charts, between the KPI cards and the list. A page may name its own charts script (body
  // data-ol-charts, one of the files app.py serves under /rsmp/); every other one-liner gets the charts below (drawCharts).
  var CHARTS = document.body.getAttribute("data-ol-charts") || "";
  document.body.className = "ol";
  document.body.innerHTML =
    '<main class="ol-main">' +
    '<div class="ol-crumb"><a href="/reports">Reports</a><span>›</span><a href="/reports?tree=' + encodeURIComponent(back[0]) + '">' + esc(back[1] || "Retail Support") +
    '</a><span>›</span><b>' + esc(NAME) + '</b></div>' +
    '<div class="ol-head"><div><h1>' + esc(NAME) + ' - One liner <span class="ol-i" id="ol-i" title="">i</span></h1>' +
    '<div class="ol-sub" id="ol-sub"></div></div>' +
    '<div class="ol-acts"><button type="button" class="ol-btn" id="ol-copy">Copy link</button><a class="ol-btn pri" id="ol-det" href="#">Detailed view</a></div></div>' +
    (document.body.getAttribute("data-ol-tab") ? '<nav class="dt-sw" aria-label="View"><a href="' + esc(location.pathname + location.search) +
      '" aria-current="page">Dashboard</a><a id="ol-table" href="' + esc(location.pathname + "?sheet=" + encodeURIComponent(DETK)) + '">Table</a></nav>' : "") +   // 30-Dec-2026: as in app.js
    '<nav class="ol-tabs" id="ol-tabs" aria-label="Views"></nav>' +
    '<div class="ol-bar" id="ol-bar"></div>' +
    '<section id="ol-v1"><div class="ol-cards" id="ol-cards">' + new Array(5).join('<div class="ol-skel"></div>') + '</div>' +
    '<div id="ol-charts"></div>' +
    '<div class="ol-box" id="ol-dbox"><div class="ol-na">Loading…</div></div></section>' +
    '<section id="ol-v2" hidden><div class="ol-box" id="ol-sbox"><div class="ol-na">Loading…</div></div></section>' +
    '</main>';
  var $ = function (id) { return document.getElementById(id); };
  if (/^\/rsmp\/[\w.-]+\.js$/.test(CHARTS)) {
    var chs = document.createElement("script");
    chs.src = CHARTS;
    chs.onerror = function () { CHARTS = ""; drawCharts(); };   // its script not there: the shared charts
    document.head.appendChild(chs);
  }

  var meta = null, sum = null, det = null, dims = [], cards = [], flt = {}, view = "one", sortIx = -1, sortDesc = true;
  var detRows = [], detTotal = 0, detSub = null, allCols = false, seq = 0;
  var RS = back[0] === "custom:retailsupport", BK = "", base = null, xf = {}, xrows = null, xmap = [], xwait = false, xseq = 0, xerr = "", stz = null, OL = window.OL = {};
  if (RS) { var fjs = document.createElement("script"); fjs.src = "/rsmp/rs-filter.js"; document.head.appendChild(fjs); }

  $("ol-copy").onclick = function () {
    var b = this;
    (navigator.clipboard ? navigator.clipboard.writeText(location.href) : Promise.reject()).then(function () { b.textContent = "Copied"; }, function () { b.textContent = "Copy failed"; });
    setTimeout(function () { b.textContent = "Copy link"; }, 1600);
  };

  get("").then(function (m) {
    meta = m;
    var keys = (m.sheets || []).map(function (s) { return s.key; });
    if (keys.indexOf(SUMK) < 0) SUMK = keys.indexOf("SUMMARY") >= 0 ? "SUMMARY" : keys[0];
    if (keys.indexOf(DETK) < 0) {
      DETK = ["STORE", "DETAIL"].filter(function (k) { return keys.indexOf(k) >= 0; })[0] ||
        ((m.sheets || []).filter(function (s) { return s.kind === "detail"; }).map(function (s) { return s.key; }).pop()) || keys[keys.length - 1];
    }
    var ds = (m.sheets || []).filter(function (s) { return s.key === DETK; })[0] || {};
    var ss = (m.sheets || []).filter(function (s) { return s.key === SUMK; })[0] || {};
    BK = ss.drill || DETK;
    $("ol-det").href = location.pathname + "?sheet=" + encodeURIComponent(DETK);
    if ($("ol-table")) $("ol-table").href = $("ol-det").href;
    $("ol-det").textContent = "Detailed view · " + (ds.sheet || DETK);
    $("ol-i").title = (m.source || "") + (m.loaded_at ? " · loaded " + m.loaded_at : "");
    var src = String(m.source || "-"), cut = src.length > 90 ? src.slice(0, 88).replace(/[\s,;.(-]+\S*$/, "") + "…" : src;
    $("ol-sub").innerHTML = '<span title="' + esc(src) + '">Source <b>' + esc(cut) + '</b></span><span>Data as of <b>' + esc(m.loaded_at || "-") + '</b></span>';
    $("ol-tabs").innerHTML = '<button type="button" data-v="one" aria-pressed="true">One liner</button>' +
      '<button type="button" data-v="sum" aria-pressed="false">' + esc(/^summary$/i.test(ss.sheet || "") ? "Summary" : (ss.sheet || "Summary")) + '</button>';
    $("ol-tabs").onclick = function (e) {
      var b = e.target.closest("button[data-v]"); if (!b) return;
      view = b.getAttribute("data-v");
      Array.prototype.forEach.call(this.children, function (x) { x.setAttribute("aria-pressed", String(x === b)); });
      $("ol-v1").hidden = view !== "one"; $("ol-v2").hidden = view !== "sum";
    };
    // every page of the summary (the API gives 200 rows a page; 23-Dec-2026, CURRENT COMPANY GAP: ~500 companies), up to 3000 rows
    function page(acc, off) {
      return get("/" + encodeURIComponent(SUMK) + "?offset=" + off).then(function (p) {
        if (!acc) acc = p; else acc.rows = acc.rows.concat(p.rows || []);
        var k = (p.rows || []).length;
        return k && off + k < (p.total || 0) && off + k < 3000 ? page(acc, off + k) : acc;
      });
    }
    return page(null, 0);
  }).then(function (d) {
    sum = d;
    var cols = d.columns || [];
    // the filter columns: the leading text columns (no serial number), at most two
    for (var i = 0; i < cols.length && dims.length < 2; i++) {
      if (isNum(cols[i])) break;
      if (/^(S\.? ?N(O|\.O)?\.?|SL\.? ?NO\.?|SR\.? ?NO\.?|#)$/i.test(up(cols[i].name))) continue;
      dims.push(i);
    }
    var t = []; cols.forEach(function (c, i) { if (c.tile) t.push(i); });
    if (!t.length) {   // no columns marked: a GRAND TOTAL / TOTAL band's columns (manpower plan), after the first count; else the first numbers
      var grand = [];
      cols.forEach(function (c, i) { if (isNum(c) && !c.omit && /^(GRAND )?TOTAL$/i.test(String((c.groups || [])[0] || "").trim())) grand.push(i); });
      if (grand.length) {
        var n0 = cols.map(function (c, i) { return i; }).filter(function (i) { return isNum(cols[i]) && grand.indexOf(i) < 0; })[0];
        t = (n0 === undefined ? [] : [n0]).concat(grand);
      } else cols.forEach(function (c, i) { if (isNum(c) && !c.omit && t.length < 8) t.push(i); });
    }
    if (t.length < 4) cols.forEach(function (c, i) { if (isNum(c) && !c.omit && t.indexOf(i) < 0 && t.length < 4) t.push(i); });   // a page with 1-3 marked: up to 4
    cards = t.slice(0, 8);
    var g = cards.filter(function (i) { return GAPRX.test(cols[i].name); })[0];
    sortIx = g === undefined ? (cards[0] === undefined ? -1 : cards[0]) : g;
    drawBar(); drawSummary(); drawCards(); drawCharts();
    return loadDetail(true).then(loadBase);
  }).catch(function (e) {
    $("ol-cards").innerHTML = "";
    $("ol-dbox").innerHTML = '<div class="ol-err">' + esc(e.message || e) + '</div>';
    $("ol-sbox").innerHTML = "";
  });

  // ---- filter bar
  function has(k) { return !!(flt[k] && flt[k].length); }   // flt[k] = the values kept of summary column k (one from its list, several from the Filter panel)
  function inF(k, v) { return !has(k) || flt[k].some(function (x) { return up(x) === up(v); }); }
  function xOn() { return Object.keys(xf).length > 0; }
  function anyF() { return xOn() || dims.some(has); }
  function rawBody() { return (sum.rows || []).filter(function (r) { return !totalRow(r) && !subRow(r); }); }
  function sumBody() { return xrows || rawBody(); }
  function options(k) {   // the values of filter k, given the filters before it
    var seen = {}, out = [];
    rawBody().forEach(function (r) {
      for (var j = 0; j < dims.indexOf(k); j++) { if (!inF(dims[j], r[dims[j]])) return; }
      var v = r[k]; if (v === null || v === "" || seen[v]) return; seen[v] = 1; out.push(String(v));
    });
    return out.sort(function (a, b) { return a.localeCompare(b, "en", { numeric: true }); });
  }
  function drawBar() {
    var cols = sum.columns || [], nf = dims.filter(has).length + Object.keys(xf).length;
    var h = RS ? '<button type="button" class="ol-btn pri" id="ol-flt"' + (base ? "" : " disabled title=\"Loading the columns…\"") + '><span aria-hidden="true">▽</span> Filter' + (nf ? " (" + nf + ")" : "") + "</button>" : '<span class="fi" aria-hidden="true">▽</span>';
    dims.forEach(function (k) {
      var on = has(k), many = on && flt[k].length > 1;
      h += '<label class="ol-chip' + (on ? " on" : "") + '">' + esc(titleCase(cols[k].name)) + ': <select data-k="' + k + '"><option value="">All</option>' + (many ? '<option value="*" selected>' + flt[k].length + " selected</option>" : "") +
        options(k).map(function (v) { return '<option value="=' + esc(v) + '"' + (on && !many && up(v) === up(flt[k][0]) ? " selected" : "") + ">" + esc(v) + "</option>"; }).join("") + "</select></label>";
    });
    Object.keys(xf).forEach(function (i) {
      h += '<span class="ol-chip on">' + esc(titleCase(base.columns[i].name)) + ": <b>" + esc(xtext(i)) + '</b><button type="button" class="ol-xc" data-x="' + i + '" aria-label="Remove this filter">✕</button></span>';
    });
    var any = anyF();
    h += '<button type="button" class="ol-clear" id="ol-clr"' + (any ? "" : " disabled") + '>Clear filters</button>';
    h += '<span class="ol-show">Showing: <b>' + esc(scope()) + " · as of " + esc((meta && meta.loaded_at) || "-") + "</b></span>";
    $("ol-bar").innerHTML = h;
    Array.prototype.forEach.call($("ol-bar").querySelectorAll("select"), function (s) {
      s.onchange = function () {
        var k = +s.getAttribute("data-k");
        if (s.value === "*") return;
        if (s.value) flt[k] = [s.value.slice(1)]; else delete flt[k];
        dims.slice(dims.indexOf(k) + 1).forEach(function (o) { delete flt[o]; });   // a territory picked: its zone starts at All
        refresh();
      };
    });
    $("ol-clr").onclick = function () { flt = {}; xf = {}; refresh(); };
    if ($("ol-flt")) $("ol-flt").onclick = openPanel;
    Array.prototype.forEach.call($("ol-bar").querySelectorAll("[data-x]"), function (b) { b.onclick = function () { delete xf[b.getAttribute("data-x")]; refresh(); }; });
  }
  function titleCase(s) { s = String(s || ""); return s.length > 3 ? s.charAt(0) + s.slice(1).toLowerCase() : s; }
  function scope() {
    var some = function (v) { return v.length > 2 ? v.slice(0, 2).join(", ") + " +" + (v.length - 2) : v.join(", "); };
    var p = dims.filter(has).map(function (k) { return some(flt[k]); }).concat(Object.keys(xf).map(function (i) { return titleCase(base.columns[i].name) + " " + xtext(i); }));
    return p.length ? p.join(" · ") : "Company · all data";
  }
  function xtext(i) { var c = base.columns[i], v = xf[i].map(function (x) { return x === "" ? "(Blanks)" : isNum(c) ? full(x, c) : x; }); return v.length > 2 ? v.slice(0, 2).join(", ") + " +" + (v.length - 2) : v.join(", "); }
  function redraw() { drawBar(); drawSummary(); drawCards(); drawCharts(); }
  function refresh() {
    var my = ++xseq, need = RS && base && (xOn() || (CHARTS && anyF()));   // a page's own charts have no summary rows to cut: always from the list
    xrows = null; xerr = ""; xwait = !!need; redraw(); loadDetail(true);
    if (!need) { tell(); return Promise.resolve(); }
    return readAll(fOf(base.columns, true)).then(function (rows) {
      if (my !== xseq) return;
      xmap = sum.columns.map(function (c) { return matchCol(base.columns, c); });
      var zk = zoneDims();
      xrows = rows.map(function (r) {
        var o = xmap.map(function (j, i) { var k = cntCol(i) >= 0 ? cntCol(i) : j; return k < 0 ? null : r[k]; });
        zk.forEach(function (z) { o[z.k] = z.of(r); });
        return o;
      });
      xwait = false; redraw(); tell(rows);
    }).catch(function (e) { if (my === xseq) { xwait = false; xerr = e.message || String(e); xrows = []; redraw(); } });
  }
  function tell(rows) {   // the page's own charts (data-ol-charts)
    OL.last = { on: !!rows, rows: rows || [], columns: base ? base.columns : [], mapped: xrows || [], summary: sum.columns };
    document.dispatchEvent(new CustomEvent("ol:filter", { detail: OL.last }));
  }

  // ---- the list behind the summary (BK)
  function loadBase() {
    if (!RS) return;
    return (BK === DETK && det ? Promise.resolve(det) : get("/" + encodeURIComponent(BK) + "?offset=0")).then(function (d) {
      base = { columns: d.columns, hide: d.hide || [], sheet: d.sheet };
      var zone = dims.some(function (k) { return ZN.test(up(sum.columns[k].name)) && matchCol(base.columns, sum.columns[k]) < 0; });
      if (!zone || storeCol(base.columns) < 0) return;   // HR DASHBOARD: its store list has no zone - the app's own store hierarchy has
      return fetch("/api/v1/hier-filter", { credentials: "same-origin" }).then(function (r) { return r.json(); }).then(function (h) {
        if ((h.stores || []).length) stz = {}; (h.stores || []).forEach(function (s) { stz[up(s.code)] = { ZONE: s.zone, TERRITORY: s.territory }; });
      });
    }).then(function () { drawBar(); }).catch(function (e) { base = null; $("ol-flt").title = "The filter could not be loaded: " + (e.message || e); });
  }
  var ZN = /^(ZONE|TERRITORY)$/;
  function storeCol(cols) { for (var j = 0; j < cols.length; j++) if (/^(ST|STORE|LOC)[ _-]?(CD|CODE)$/.test(up(cols[j].name))) return j; return -1; }
  function zoneDims() {   // the summary labels the list has no column for, by its store code: ZONE / TERRITORY, and a head's name by its zone
    var s = base ? storeCol(base.columns) : -1;
    if (!stz || s < 0) return [];
    var miss = dims.filter(function (k) { return matchCol(base.columns, sum.columns[k]) < 0; }), zk = miss.filter(function (k) { return ZN.test(up(sum.columns[k].name)); });
    return miss.map(function (k) {
      var nm = up(sum.columns[k].name), by = {};
      if (!ZN.test(nm) && zk.length) rawBody().forEach(function (r) { by[up(r[zk[0]])] = r[k]; });
      return { k: k, of: function (r) {
        var z = stz[up(r[s])]; if (!z) return null;
        if (ZN.test(nm)) return z[nm];
        return zk.length ? by[up(z[up(sum.columns[zk[0]].name)])] : null;
      } };
    });
  }
  function fOf(cols, isBase, extra, F, X) {   // the page's filters (+ extra: {summary column: values}) as the API's f for a tab's columns; .miss = the ones it has no column for
    var f = {}, miss = [], ex = extra || {};
    F = F || flt; X = X || xf;
    function add(j, v) {
      v = v.map(function (x) { return x == null ? "" : String(x); });
      f[j] = f[j] ? f[j].filter(function (x) { return v.indexOf(x) >= 0; }) : v.slice();
      if (!f[j].length) f[j] = ["\u0000"];   // nothing in common: no rows
    }
    function dim(k, v) {
      var j = matchCol(cols, sum.columns[k]), z = j < 0 && zoneDims().filter(function (x) { return x.k === +k; })[0], s = storeCol(cols);
      if (j >= 0) return add(j, v);
      if (!z || s < 0) return miss.push(sum.columns[k].name);
      var bs = storeCol(base.columns), fake = [], u = v.map(up);
      add(s, Object.keys(stz).filter(function (c) { fake[bs] = c; return u.indexOf(up(z.of(fake))) >= 0; }));
    }
    Object.keys(F).forEach(function (k) { if (F[k] && F[k].length) dim(k, F[k]); });
    Object.keys(ex).forEach(function (k) { dim(k, ex[k]); });
    Object.keys(X).forEach(function (i) {
      var j = isBase ? +i : matchCol(cols, base.columns[i], true);
      if (j >= 0) add(j, X[i]); else miss.push(base.columns[i].name);
    });
    Object.defineProperty(f, "miss", { value: miss, enumerable: false });
    return f;
  }
  function qf(f) { return Object.keys(f).length ? "&f=" + encodeURIComponent(JSON.stringify(f)) : ""; }
  function readAll(f) {   // every row of BK under f
    var out = [];
    function page(off) {
      return get("/" + encodeURIComponent(BK) + "?n=2500&offset=" + off + qf(f)).then(function (p) {
        var k = (p.rows || []).length;
        out = out.concat(p.rows || []);
        return k && off + k < (p.total || 0) && off + k < 60000 ? page(off + k) : out.filter(function (r) { return !totalRow(r) && !subRow(r); });
      });
    }
    return page(0);
  }
  function cntCol(i) {   // a STORES card over a list with several rows a store (store x DIV, employees): the list column whose different values it counts
    var c = sum.columns[i];
    return RS && base && /^(NO\.? ?OF )?(ST|STORES?)$/.test(up(c.name)) ? storeCol(base.columns) : -1;
  }
  function adds(i) {   // summary column i can be recounted from the filtered rows
    if (!xrows) return true;
    if (cntCol(i) >= 0) return true;
    var c = xmap[i] >= 0 ? base.columns[xmap[i]] : null;
    return !!c && (c.agg === "avg" || (c.fmt === "num" && !c.calc && !c.ratio && !c.nosum));
  }
  function agg(rows, i) {
    var c = xrows && xmap[i] >= 0 ? base.columns[xmap[i]] : null, s = 0, n = 0;
    if (xrows && cntCol(i) >= 0) { var seen = {}; rows.forEach(function (r) { if (r[i] !== null && !seen[up(r[i])]) { seen[up(r[i])] = 1; n++; } }); return n; }
    rows.forEach(function (r) { var x = numv(r[i]); if (x !== null) { s += x; n++; } });
    return !n ? null : c && c.agg === "avg" ? s / n : s;
  }

  // ---- the Filter panel: the summary's label columns first (they cut the summary itself), then every column of the list
  function openPanel() {
    if (!base || !window.RSF) return;
    var cs = base.columns, taken = {};
    var list = dims.map(function (k) { taken[nm(sum.columns[k].name)] = 1; return { id: "s" + k, name: sum.columns[k].name, group: "", c: sum.columns[k] }; });
    cs.forEach(function (c, i) {
      if (base.hide.indexOf(i) >= 0 || c.omit || taken[nm(c.name)] || /^(S\.? ?N(O|\.O)?\.?|SL\.? ?NO\.?|SR\.? ?NO\.?|#)$/i.test(up(c.name))) return;
      list.push({ id: "b" + i, name: c.name, group: (c.groups || []).filter(Boolean).join(" › "), c: c });
    });
    var sel = {}; dims.forEach(function (k) { if (has(k)) sel["s" + k] = flt[k]; }); Object.keys(xf).forEach(function (i) { sel["b" + i] = xf[i]; });
    function split(s) { var o = { F: {}, X: {} }; Object.keys(s).forEach(function (id) { o[id.charAt(0) === "s" ? "F" : "X"][id.slice(1)] = s[id]; }); return o; }
    RSF.panel({ cols: list, sel: sel,
      values: function (id, rest, text) {
        var i = +id.slice(1), o = split(rest);
        if (id.charAt(0) === "s") {
          var seen = {}, out = [];
          rawBody().forEach(function (r) {
            var v = r[i];
            if (v === null || v === "" || seen[v] || !dims.every(function (k) { return k === i || !o.F[k] || o.F[k].some(function (x) { return up(x) === up(r[k]); }); })) return;
            seen[v] = 1; out.push([String(v), null]);
          });
          return Promise.resolve({ values: out.sort(function (a, b) { return a[0].localeCompare(b[0], "en", { numeric: true }); }) });
        }
        return get("/" + encodeURIComponent(BK) + "/values?col=" + i + qf(fOf(cs, true, null, o.F, o.X)) + (text ? "&vs=" + encodeURIComponent(text) : ""));
      },
      apply: function (s) { var o = split(s); flt = o.F; xf = o.X; refresh(); } });
  }

  // ---- the details behind a chart value: pick = {gd, names} the row clicked (its summary column and values), i = the figure's column
  function details(gd, g, i) {
    if (!base || !window.RSF) return;
    var c = i === undefined ? null : sum.columns[i], cs = base.columns, ex = {}, title = [];
    if (g) {
      var raw = []; g.rows.forEach(function (r) { var v = r[gd] == null ? "" : String(r[gd]); if (raw.indexOf(v) < 0) raw.push(v); });
      ex[gd] = raw; title.push(up(sum.columns[gd].name) + " " + g.name);
    }
    if (c) title.push(lab(c));
    var f = fOf(cs, true, ex), v = c ? (g ? gval(g, i) : cardVal(i)) : null, j = c ? matchCol(cs, c) : -1, bc = j >= 0 ? cs[j] : null;
    var stats = cards.concat(c && cards.indexOf(i) < 0 ? [i] : []).map(function (k) { var x = g ? gval(g, k) : numv(cardVal(k)); return [lab(sum.columns[k]), x === null ? "—" : full(x, sum.columns[k]), k === i]; });
    var opt = { title: title.join(" · "), sub: NAME + " · " + scope(), stats: stats };
    if (g) opt.filter = function () { flt[gd] = ex[gd]; dims.slice(dims.indexOf(gd) + 1).forEach(function (o) { delete flt[o]; }); refresh(); window.scrollTo(0, 0); };
    if (g && f.miss.indexOf(sum.columns[gd].name) >= 0) {   // the list cannot be cut to this value: the summary's own rows
      opt.get = function () { return Promise.resolve({ columns: sum.columns, hide: sum.hide, rows: g.rows, total: g.rows.length }); };
      opt.hl = i; opt.note = "from the " + (sum.sheet || "summary") + " tab";
      return RSF.details(opt);
    }
    var ready = Promise.resolve();
    // the rows that make up the figure: the ones where it is not 0 or blank
    var nz = bc && isNum(bc) ? "&nz=" + j : "";
    if (c && cntCol(i) >= 0) { nz = ""; opt.note = "the figure counts each store once; a store can have several rows here"; }
    else if (nz) opt.note = "rows with no " + lab(c) + " are left out";
    else if (c) opt.note = (base.sheet || "the list") + " does not carry " + lab(c) + ", so every row it has here is shown";
    var srt = bc && isNum(bc) ? "&sort=" + j + ":" + (v !== null && v < 0 ? "a" : "d") : "";
    opt.hl = bc && !bc.omit ? j : -1;
    opt.get = function (off) {
      return ready.then(function () { return get("/" + encodeURIComponent(BK) + "?offset=" + off + qf(f) + srt + nz); }).then(function (d) {
        var b = (d.rows || []).filter(function (r) { return !totalRow(r) && !subRow(r); });
        if (!off) opt.total = d.total - (d.rows.length - b.length);
        d.total = opt.total; d.rows = b; return d;
      });
    };
    opt.cols = function (cols, all) {
      var nmd = {}; cards.concat(c ? [i] : []).forEach(function (k) { var x = matchCol(cols, sum.columns[k]); if (x >= 0) nmd[x] = 1; });
      var s = all.filter(function (k) { return (KEYCOLS.test(up(cols[k].name)) && !isNum(cols[k])) || nmd[k] || cols[k].wrapall; });
      return s.some(function (k) { return isNum(cols[k]); }) && s.length >= 3 ? s : null;
    };
    ready = ready.then(function () {
      opt.download = API + "/" + encodeURIComponent(BK) + "/export?x=1" + qf(f) + srt + nz;
      var df = BK === DETK ? f : fOf(det ? det.columns : [], false, ex);
      opt.report = { href: location.pathname + "?sheet=" + encodeURIComponent(DETK) + (BK === DETK || det ? qf(df) : ""), text: "Open detailed report" };
    });
    return RSF.details(opt);
  }
  OL.details = function (o) {   // for a page's own charts: o = {title, stats, f: {column name of the list: [values] or {not: [values]}}}
    if (!base || !window.RSF) return;
    var f = fOf(base.columns, true), at = function (n) { for (var j = 0; j < base.columns.length; j++) if (up(base.columns[j].name) === n && !base.columns[j].ol) return j; return matchCol(base.columns, { name: n }); }, ready = Promise.resolve();
    Object.keys(o.f).forEach(function (n) {
      var j = at(n), v = o.f[n];
      if (j < 0) return;
      if (Array.isArray(v)) f[j] = f[j] ? f[j].filter(function (x) { return v.indexOf(x) >= 0; }) : v.slice();
      else ready = ready.then(function () { return get("/" + encodeURIComponent(BK) + "/values?col=" + j + qf(f)); }).then(function (r) { f[j] = r.values.map(function (x) { return x[0]; }).filter(function (x) { return v.not.indexOf(x) < 0; }); });
    });
    var opt = { title: o.title, sub: NAME + " · " + scope(), stats: o.stats, get: function (off) { return ready.then(function () { return get("/" + encodeURIComponent(BK) + "?offset=" + off + qf(f)); }); } };
    ready = ready.then(function () {
      Object.keys(f).forEach(function (j) { if (!f[j].length) f[j] = ["\u0000"]; });
      opt.download = API + "/" + encodeURIComponent(BK) + "/export?x=1" + qf(f);
      opt.report = { href: location.pathname + "?sheet=" + encodeURIComponent(DETK), text: "Open detailed report" };
    });
    return RSF.details(opt);
  };
  function clicked(e) {
    var t = e.target.closest("[data-i],[data-g]"); if (!t || !sum) return;
    var row = t.closest("[data-g]"), i = t.getAttribute("data-i"), gd = row ? +row.getAttribute("data-gd") : null;
    if (i === null && row) i = row.getAttribute("data-i");
    var g = row ? groups(gd).filter(function (x) { return x.name === row.getAttribute("data-g"); })[0] : null;
    if (row && !g) return;
    if (tipEl) tipEl.hidden = true;
    details(gd, g, i === null ? undefined : +i);
  }
  if (RS) ["ol-charts", "ol-cards"].forEach(function (id) {
    $(id).addEventListener("click", clicked);
    $(id).addEventListener("keydown", function (e) { if ((e.key === "Enter" || e.key === " ") && e.target.getAttribute("role") === "button") { e.preventDefault(); clicked(e); } });
  });

  // ---- KPI cards: the TOTAL row; filtered, the store tab's own subtotal (ratios right), else the summary rows added up
  function cardVal(i) {
    var cols = sum.columns, c = cols[i], any = anyF();
    if (!any) {
      var tot = (sum.rows || []).filter(totalRow)[0];
      if (tot) return tot[i];
    }
    if (any && cntCol(i) < 0 && detSub && det && !(det.miss || []).length) {   // miss: the list is not cut by every filter, so its subtotal is not theirs
      var j = matchCol(det.columns, c);
      if (j >= 0 && detSub[j] !== null && detSub[j] !== undefined && detSub[j] !== "") return detSub[j];
    }
    if (xrows) return adds(i) ? agg(xrows, i) : null;
    var rs = sumBody().filter(keep), s = 0, n = 0;
    if (rs.length === 1) return rs[0][i];   // one summary row picked (a zone, a DIV): its own values, % included
    if (c.fmt === "pct") return null;
    rs.forEach(function (r) { var x = Number(r[i]); if (r[i] !== null && r[i] !== "" && isFinite(x)) { s += x; n++; } });
    return n ? s : null;
  }
  function drawCards() {
    var cols = sum.columns, sub = scope() + " · as of " + ((meta && meta.loaded_at) || "-");
    if (!cards.length) { $("ol-cards").innerHTML = ""; return; }
    $("ol-cards").innerHTML = cards.map(function (i) {
      var v = xwait ? null : cardVal(i), c = cols[i], neg = Number(v) < 0;
      return '<div class="ol-card' + (i === sortIx ? " hl" : "") + '"' + act(null, null, i) + '><div class="l" title="' + esc(lab(c)) + '">' + esc(lab(c)) + '</div>' +
        '<div class="v' + (neg && i !== sortIx ? " neg" : "") + '" title="' + esc(full(v, c)) + '">' + (xwait ? "…" : esc(short(v, c))) + '</div><div class="s" title="' + esc(sub) + '">' + esc(sub) + "</div></div>";
    }).join("");
  }

  // ---- dashboard charts (23-Dec-2026, V64150: "apply these dashboard format for all retail support one-liner reports"), for every
  // one-liner without its own charts script. All from the summary tab and its filters (a territory picked: its zones):
  //   1. the key measure (the gap card: SH/EX, VACANT, PENDING, GAP ...) by territory - or zone / state / owner / DIV - largest first
  //   2. the outcome mix (approved / pending / hold / rejected ...) by the same rows, else BGT vs ACT, else the month-wise trend
  //   3. the top 10 zones on the key measure (two-level summaries)
  //   4. a territory-wise table of the cards' columns (two-level summaries)
  // Outcomes wear the status colours with a legend; one measure is one series (blue); every mark has a hover tooltip.
  var GC = { good: "#0aac23", warn: "#fbb315", serious: "#f18a59", crit: "#dc3c3d", s1: "#257de0", s1l: "#c5daf5" };
  var STATUS = [[/^(APPROVED|DONE|JOINED|SELECTED|ACCEPTED|ON TIME|COMPLETED?)$/, "good"],
    [/^(PENDING|TO BE JOINED|ACCEPTANCE PENDING|OFFER LETTER PENDING|IN PROGRESS)$/, "warn"],
    [/^(HOLD|ON HOLD|LATE( \(AGING\))?)$/, "serious"], [/^(REJECTED|BACKOUT|BACK OUT|NOT JOINED)$/, "crit"]];
  var SORDER = ["good", "warn", "serious", "crit"];
  var KEYRX = /SH\/?EX|SHT\/EXC|SHORT|GAP|VACANT|PENDING|EXCESS|DIFF|DELAY|ABSCOND|NOT\b|MISS|BACKOUT|REJECT|LATE/i;
  var MONRX = /^(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)[A-Z]*[- ']?\d{2,4}$/i;
  var tipEl = null;
  function band(c) { return (c.groups || []).filter(Boolean).join(" › "); }
  function numv(v) { var x = Number(v); return v === null || v === undefined || v === "" || !isFinite(x) ? null : x; }
  function groups(gd) {   // one entry per value of column gd: the summary rows under it, filters applied
    var low = dims[dims.length - 1], rows = sumBody().filter(keep);
    if (dims.length > 1 && !xrows) {   // a row without the lower level is its territory's subtotal: left out where the zone rows are there
      var has = {};
      rows.forEach(function (r) { if (r[low] !== null && r[low] !== "") has[up(r[dims[0]])] = 1; });
      rows = rows.filter(function (r) { return (r[low] !== null && r[low] !== "") || !has[up(r[dims[0]])] || (RS && !up(r[dims[0]])); });   // no territory and no zone: a row of its own
    }
    var by = {}, out = [];
    rows.forEach(function (r) {
      var k = r[gd] == null || r[gd] === "" ? "(BLANK)" : String(r[gd]), g = by[up(k)];
      if (!g) { g = by[up(k)] = { name: k, rows: [] }; out.push(g); }
      g.rows.push(r);
    });
    return out;
  }
  function gval(g, i) {   // a group's value: its one row's own, else its rows added up (a % only from one row)
    if (xrows && !adds(i)) return null;
    if (xrows) return agg(g.rows, i);
    if (g.rows.length === 1) return numv(g.rows[0][i]);
    if (sum.columns[i].fmt === "pct") return null;
    var s = 0, n = 0;
    g.rows.forEach(function (r) { var x = numv(r[i]); if (x !== null) { s += x; n++; } });
    return n ? s : null;
  }
  var KEYT = [/\bGAP\b|SH\/?EX|SHT\/EXC|SHORT|VACANT/i, /PENDING|EXCESS|DIFF|DELAY|LATE|ABSCOND|NOT\b|MISS/i, /BACKOUT|REJECT/i];
  function keyCol() {   // the gap: a card's by the tiers above, else a GAP / SH-EX column of the summary, the latest month, a %, the first card
    var cols = sum.columns, k, cards = okCards();
    for (var t = 0; t < KEYT.length && k === undefined; t++) k = cards.filter(function (i) { return KEYT[t].test(cols[i].name); })[0];
    if (k === undefined) k = cols.map(function (c, i) { return i; }).filter(function (i) { return isNum(cols[i]) && !cols[i].omit && adds(i) && KEYT[0].test(cols[i].name); })[0];
    var mon = cards.filter(function (i) { return MONRX.test(String(cols[i].name).trim()); });
    if (k === undefined && mon.length) k = mon[mon.length - 1];   // month-wise (attrition %): the latest month
    if (k === undefined) k = cards.filter(function (i) { return cols[i].fmt === "pct"; })[0];   // no gap: a ratio (FEMALE %) over a count
    return k === undefined ? (sortIx >= 0 && adds(sortIx) ? sortIx : cards[0]) : k;
  }
  function okCards() { return cards.filter(adds); }
  function statusSet() {   // the band with two or more outcome columns, the biggest by its TOTAL
    var cols = sum.columns, bands = {}, tot = (sum.rows || []).filter(totalRow)[0];
    cols.forEach(function (c, i) {
      if (!isNum(c) || c.omit || c.fmt === "pct" || !adds(i)) return;
      var nm = up(c.name), cls = null;
      STATUS.forEach(function (s) { if (!cls && s[0].test(nm)) cls = s[1]; });
      if (!cls) return;
      var b = bands[band(c)] || (bands[band(c)] = { band: band(c), cols: [], seen: {} });
      if (b.seen[cls]) return;
      b.seen[cls] = 1; b.cols.push([i, cls]);
    });
    var best = null, bv = -1;
    Object.keys(bands).forEach(function (k) {
      var b = bands[k];
      if (b.cols.length < 2) return;
      var v = tot ? b.cols.reduce(function (s, x) { return s + (numv(tot[x[0]]) || 0); }, 0) : b.cols.length;
      if (v > bv) { bv = v; best = b; }
    });
    if (best) best.cols.sort(function (a, b) { return SORDER.indexOf(a[1]) - SORDER.indexOf(b[1]); });
    return best;
  }
  function bgtAct() {   // a band with a BGT and an ACT column; one with a card first
    var cols = sum.columns, bands = {}, list = [];
    cols.forEach(function (c, i) {
      if (!isNum(c) || c.omit || c.fmt === "pct" || !adds(i)) return;
      var nm = up(c.name), b = band(c), o = bands[b] || (bands[b] = { band: b, bgt: -1, act: -1 });
      if (o.bgt < 0 && /^(NEW )?BGT\b/.test(nm)) o.bgt = i;
      else if (o.act < 0 && /^ACT\b|\bACT\.?$|^V2 PAYROLL$/.test(nm)) o.act = i;
      if (o.bgt >= 0 && o.act >= 0 && list.indexOf(o) < 0) list.push(o);
    });
    return list.filter(function (o) { return cards.indexOf(o.bgt) >= 0 || cards.indexOf(o.act) >= 0; })[0] || list[0] || null;
  }
  function pctPair() {   // two % cards under one band (SPACE CONT% / MTD SALE CONT%): the first as the track, the second inside it
    var cols = sum.columns, by = {}, hit = null;
    okCards().forEach(function (i) {
      if (hit || cols[i].fmt !== "pct" || MONRX.test(String(cols[i].name).trim()) || KEYRX.test(cols[i].name)) return;
      var b = band(cols[i]); (by[b] = by[b] || []).push(i);
      if (by[b].length === 2) hit = { band: b, bgt: by[b][0], act: by[b][1] };
    });
    return hit;
  }
  function monthCols() {
    var m = okCards().filter(function (i) { return MONRX.test(String(sum.columns[i].name).trim()); });
    return m.length >= 3 ? m : null;
  }
  function tipH(title, parts) {
    return "<b>" + esc(title) + "</b>" + parts.map(function (p) {
      return "<br>" + (p[2] ? '<i style="background:' + p[2] + '"></i>' : "") + esc(p[0]) + ": <b>" + esc(p[1]) + "</b>";
    }).join("");
  }
  function cardTip(g) {   // a row's tooltip: every card's value for it
    return tipH(g.name, cards.map(function (i) { var v = gval(g, i); return [lab(sum.columns[i]), v === null ? "—" : full(v, sum.columns[i])]; }));
  }
  function legend(items) {
    return '<div class="ic-lg">' + items.map(function (o) { return '<span><i style="background:' + o[1] + '"></i>' + esc(o[0]) + "</span>"; }).join("") + "</div>";
  }
  function act(gd, name, i) {   // a mark a click opens (Retail Support): the row's summary column and value, and the figure's column
    if (!RS) return "";
    return (gd === null ? "" : ' data-gd="' + gd + '" data-g="' + esc(name) + '"') + (i === undefined ? "" : ' data-i="' + i + '"') + ' role="button" tabindex="0" title="Click for the details"';
  }
  function rowHead(name, tip, a) { return '<div class="ic-r"' + (a || "") + ' data-tip="' + esc(tip) + '"><span class="n" title="' + esc(name) + '">' + esc(name) + "</span>"; }
  function sbars(list, c, gd, i) {   // one measure, signed: right of the zero line for +, left for -
    var vs = list.map(function (x) { return x.v || 0; }), mx = Math.max.apply(null, vs.concat([0])), mn = Math.min.apply(null, vs.concat([0]));
    var rg = (mx - mn) || 1, z = -mn / rg * 100;
    return list.map(function (x) {
      var v = x.v || 0, w = Math.abs(v) / rg * 100, l = v < 0 ? z - w : z;
      return rowHead(x.name, x.tip, act(gd, x.name, i)) + '<div class="ic-sb">' + (mn < 0 ? '<i class="z" style="left:' + z.toFixed(2) + '%"></i>' : "") +
        (x.v === null ? "" : '<b' + (v < 0 ? ' class="m"' : "") + ' style="left:' + l.toFixed(2) + "%;width:" + w.toFixed(2) + '%"></b>') +
        '</div><span class="v" title="' + esc(full(x.v, c)) + '">' + esc(short(x.v, c)) + "</span></div>";
    }).join("");
  }
  function panel(id, title, sub, html, wide) {
    return '<section class="ic' + (wide ? " ic-wide" : "") + '" id="' + id + '"><h2>' + esc(title) + '</h2><div class="ic-s">' + esc(sub) + "</div>" + html + "</section>";
  }
  function drawCharts() {
    var box = $("ol-charts");
    if (!box || CHARTS || !sum) return;
    var cols = sum.columns || [];
    if (!dims.length || !cards.length) { box.innerHTML = ""; return; }
    if (xwait) { box.innerHTML = panel("ic-a", "Charts", scope(), '<div class="ic-na">Counting the filtered rows…</div>', true); return; }
    if (xerr) { box.innerHTML = panel("ic-a", "Charts", scope(), '<div class="ic-err">' + esc(xerr) + "</div>", true); return; }
    if (xrows && xrows.length && !okCards().length) { box.innerHTML = panel("ic-a", "Charts", scope(), '<div class="ic-na">These figures are not in the list, so they cannot be counted for this filter.</div>', true); return; }
    if (!tipEl) {
      tipEl = document.createElement("div");
      tipEl.className = "ic-tip"; tipEl.hidden = true; tipEl.setAttribute("role", "status");
      document.body.appendChild(tipEl);
      box.addEventListener("mousemove", function (e) {
        var t = e.target.closest && e.target.closest("[data-tip]");
        if (!t) { tipEl.hidden = true; return; }
        tipEl.innerHTML = t.getAttribute("data-tip"); tipEl.hidden = false;
        var x = e.clientX + 14, y = e.clientY + 14, w = tipEl.offsetWidth, h = tipEl.offsetHeight;
        if (x + w > innerWidth - 8) x = e.clientX - w - 14;
        if (y + h > innerHeight - 8) y = e.clientY - h - 14;
        tipEl.style.left = x + "px"; tipEl.style.top = y + "px";
      });
      box.addEventListener("mouseleave", function () { tipEl.hidden = true; });
    }
    var K = keyCol(), kc = cols[K], kl = (MONRX.test(String(kc.name).trim()) && band(kc) ? band(kc) + " · " : "") + lab(kc), pct = kc.fmt === "pct", top = dims[0], low = dims.length > 1 ? dims[dims.length - 1] : undefined;
    var gd = low !== undefined && (flt[top] || pct) ? low : top;
    var G = groups(gd), dn = String(cols[gd].name).toLowerCase(), MAXR = 12, where = scope();
    var abs = function (v) { return Math.abs(v || 0); };
    var charts = [], tables = [];
    if (!G.length) { box.innerHTML = panel("ic-a", kl, where, '<div class="ic-na">No rows for this selection.</div>', true); return; }

    // 1. key measure by territory / zone / ...
    var A = G.map(function (g) { return { name: g.name, v: gval(g, K), tip: cardTip(g) }; })
      .sort(function (a, b) { return abs(b.v) - abs(a.v) || a.name.localeCompare(b.name); });
    charts.push(["ic-a", kl + " by " + dn, (A.length > MAXR ? "Largest " + MAXR + " of " + A.length + " · " : "Largest first · ") + where,
      sbars(A.slice(0, MAXR), kc, gd, K)]);

    // 2. outcome mix, else BGT vs ACT, else the month-wise trend
    var S = statusSet(), B = !S && bgtAct(), M = !S && !B && monthCols(), PP = !S && !B && !M && pctPair();
    if (S) {
      var ser = S.cols.map(function (x) { return [titleCase(cols[x[0]].name), GC[x[1]]]; });
      var L = G.map(function (g) { var p = S.cols.map(function (x) { return gval(g, x[0]) || 0; }); return { name: g.name, p: p, t: p.reduce(function (a, b) { return a + b; }, 0) }; })
        .sort(function (a, b) { return b.t - a.t || a.name.localeCompare(b.name); }).slice(0, MAXR);
      var mx = Math.max.apply(null, L.map(function (x) { return x.t; }).concat([1]));
      charts.push(["ic-b", (S.band ? S.band + " · status" : "Status") + " by " + dn, (G.length > MAXR ? "Largest " + MAXR + " of " + G.length + " · " : "") + where,
        legend(ser) + L.map(function (x) {
          var tp = tipH(x.name, ser.map(function (s, k) { return [s[0], full(x.p[k]) + (x.t ? " · " + Math.round(x.p[k] / x.t * 100) + "%" : ""), s[1]]; }).concat([["Total", full(x.t)]]));
          return rowHead(x.name, tp, act(gd, x.name)) + '<div class="ic-bar">' + x.p.map(function (v, k) {
            return v > 0 ? '<span data-i="' + S.cols[k][0] + '" style="width:' + (v / mx * 100).toFixed(2) + "%;background:" + ser[k][1] + '"></span>' : "";
          }).join("") + '</div><span class="v">' + esc(short(x.t)) + "</span></div>";
        }).join("")]);
    } else if (B) {
      var BL = G.map(function (g) { return { name: g.name, b: gval(g, B.bgt) || 0, a: gval(g, B.act) || 0 }; })
        .sort(function (a, b) { return b.b - a.b || a.name.localeCompare(b.name); }).slice(0, MAXR);
      var bm = Math.max.apply(null, BL.map(function (x) { return Math.max(x.b, x.a); }).concat([1]));
      charts.push(["ic-b", (B.band ? B.band + " · " : "") + "BGT vs ACT by " + dn, "Bar = ACT inside its BGT · value = ACT ÷ BGT · " + where,
        legend([["BGT", GC.s1l], ["ACT", GC.s1]]) + BL.map(function (x) {
          var ach = x.b ? Math.round(x.a / x.b * 100) + "%" : "—";
          var tp = tipH(x.name, [["BGT", full(x.b), GC.s1l], ["ACT", full(x.a), GC.s1], ["ACT - BGT", full(x.a - x.b)], ["ACT ÷ BGT", ach]]);
          return rowHead(x.name, tp, act(gd, x.name, B.act)) + '<div class="ic-bl"><s data-i="' + B.bgt + '" style="width:' + (x.b / bm * 100).toFixed(2) + '%"></s><b style="width:' + (x.a / bm * 100).toFixed(2) +
            '%"></b></div><span class="v">' + esc(ach) + "</span></div>";
        }).join("")]);
    } else if (PP) {
      var pa = cols[PP.bgt], pb = cols[PP.act];
      var PL = G.map(function (g) { return { name: g.name, b: gval(g, PP.bgt), a: gval(g, PP.act) }; })
        .filter(function (x) { return x.b !== null || x.a !== null; })
        .sort(function (a, b) { return (b.b || 0) - (a.b || 0) || a.name.localeCompare(b.name); }).slice(0, MAXR);
      var pm = Math.max.apply(null, PL.map(function (x) { return Math.max(x.b || 0, x.a || 0); }).concat([1e-9]));
      if (PL.length) charts.push(["ic-b", pa.name + " vs " + pb.name + " by " + dn,
        "Light = " + pa.name + " · blue = " + pb.name + " · " + where,
        legend([[pa.name, GC.s1l], [pb.name, GC.s1]]) + PL.map(function (x) {
          var tp = tipH(x.name, [[pa.name, full(x.b, pa), GC.s1l], [pb.name, full(x.a, pb), GC.s1]]);
          return rowHead(x.name, tp, act(gd, x.name, PP.act)) + '<div class="ic-bl"><s data-i="' + PP.bgt + '" style="width:' + (Math.max(x.b || 0, 0) / pm * 100).toFixed(2) + '%"></s><b style="width:' +
            (Math.max(x.a || 0, 0) / pm * 100).toFixed(2) + '%"></b></div><span class="v">' + esc(short(x.a, pb)) + "</span></div>";
        }).join("")]);
    } else if (M) {
      var mv = M.map(function (i) { return cardVal(i); }), mm = Math.max.apply(null, mv.map(function (v) { return Math.abs(v || 0); }).concat([1e-9]));
      var band0 = band(cols[M[0]]);
      charts.push(["ic-b", (band0 || "Month-wise") + " · trend", where, '<div class="ic-cols"><span class="ic-max">' + esc(short(mm, cols[M[0]])) + "</span>" +
        M.map(function (i, k) {
          return '<div class="c"' + act(null, null, i) + ' data-tip="' + esc(tipH(cols[i].name, [[band0 || cols[i].name, mv[k] === null ? "—" : full(mv[k], cols[i]), GC.s1]])) +
            '"><b style="height:' + (Math.abs(mv[k] || 0) / mm * 100).toFixed(2) + '%"></b></div>';
        }).join("") + '</div><div class="ic-ax">' + M.map(function (i) { return "<span>" + esc(cols[i].name) + "</span>"; }).join("") + "</div>"]);
    }

    // 3. top zones, and 4. the territory-wise table (two-level summaries, by territory)
    if (gd === top && low !== undefined) {
      var Z = groups(low);
      if (Z.length > G.length) {
        var ZA = Z.map(function (g) { return { name: g.name, v: gval(g, K), tip: cardTip(g) }; })
          .sort(function (a, b) { return abs(b.v) - abs(a.v) || a.name.localeCompare(b.name); });
        charts.push(["ic-c", "Top " + Math.min(10, ZA.length) + " " + String(cols[low].name).toLowerCase() + "s · " + kl, "Largest first · " + where, sbars(ZA.slice(0, 10), kc, low, K)]);
        var th = '<th>' + esc(cols[top].name) + "</th>" + cards.map(function (i) { return '<th class="n" title="' + esc(lab(cols[i])) + '">' + esc(lab(cols[i])) + "</th>"; }).join("");
        var td = function (i, v) { var c = cols[i]; return '<td class="n' + (v !== null && v < 0 ? " neg" : "") + '"' + act(null, null, i) + '>' + (v === null ? "—" : esc(full(v, c))) + "</td>"; };
        tables.push(["ic-d", String(cols[top].name).charAt(0) + String(cols[top].name).slice(1).toLowerCase() + "-wise summary",
          "The cards by " + dn + " · a % shows on one row only (— when rows are added up) · " + where,
          '<div class="ic-tw"><table class="ic-t"><thead><tr>' + th + "</tr></thead><tbody>" +
          '<tr class="tot"><td>TOTAL</td>' + cards.map(function (i) { return td(i, numv(cardVal(i))); }).join("") + "</tr>" +
          G.map(function (g) { return "<tr" + (RS ? ' data-gd="' + top + '" data-g="' + esc(g.name) + '"' : "") + "><td>" + esc(g.name) + "</td>" + cards.map(function (i) { return td(i, gval(g, i)); }).join("") + "</tr>"; }).join("") +
          "</tbody></table></div>"]);
      }
    }
    box.innerHTML = charts.map(function (p, k) { return panel(p[0], p[1], p[2], p[3], charts.length % 2 === 1 && k === charts.length - 1); }).join("") +
      tables.map(function (p) { return panel(p[0], p[1], p[2], p[3], true); }).join("");
  }

  // ---- summary tab: the summary rows (TOTAL first), filtered
  function keep(r) { return xrows ? true : dims.every(function (k) { return inF(k, r[k]); }); }   // xrows: read with the filters on
  function xsum() {   // the summary recounted from the filtered rows: TOTAL, then one row per territory and zone
    var by = {}, out = [];
    xrows.forEach(function (r) { var k = dims.map(function (d) { return up(r[d]); }).join("|"); if (!by[k]) out.push(by[k] = []); by[k].push(r); });
    var row = function (rs, tot) { return sum.columns.map(function (c, i) { return dims.indexOf(i) >= 0 ? (tot ? null : rs[0][i]) : isNum(c) && adds(i) ? agg(rs, i) : null; }); };
    out = out.map(function (rs) { return row(rs); }).sort(function (a, b) { for (var x = 0; x < dims.length; x++) { var c = String(a[dims[x]] || "~").localeCompare(String(b[dims[x]] || "~"), "en", { numeric: true }); if (c) return c; } return 0; });
    if (out.length) { var t = row(xrows, true); t[0] = "TOTAL"; out.unshift(t); }
    return out;
  }
  function drawSummary() {
    var cols = sum.columns || [], hide = {};
    (sum.hide || []).forEach(function (i) { hide[i] = 1; });
    var show = cols.map(function (c, i) { return i; }).filter(function (i) { return !hide[i] && !cols[i].omit; });
    var rows = (sum.rows || []).filter(function (r) { return totalRow(r) ? !anyF() : keep(r); });
    if (xrows) rows = xsum();
    $("ol-sbox").innerHTML = '<div class="ol-bh"><h2>' + esc(sum.sheet || "Summary") + '</h2><span class="ol-n">' + rows.length + ' rows</span></div>' +
      table(cols, show, rows, -1);
  }

  // ---- the detail rows (One liner tab): the summary's filters on the same-named columns, sorted on the gap column
  function nm(s) {   // the Excels' spellings: TERITORY, TERRIOTORY; the Karma tracker's store tab says IN_PROGRESS for WIP, MYD for MTD
    s = up(s).replace(/^TERR?I+O?TORY$/, "TERRITORY");
    return RS ? s.replace(/^ST_(?=OVERAGED)/, "").replace(/^IN_PROGRESS$/, "WIP").replace(/^MYD (?=RAISED|CLOSED|PENDING)/, "MTD ") : s;
  }
  function matchCol(cols, c, seen) {   // seen: a column on the page only
    var n = nm(c.name), g = up((c.groups || []).join(">")), best = -1, ol = !seen && (cols || []).some(function (x) { return x.ol; });
    for (var j = 0; ol && j < cols.length; j++) if (cols[j].ol && nm(cols[j].name) === n && up((cols[j].groups || []).join(">")) === g) return j;
    if (ol && isNum(c)) return -1;   // the list carries the summary's columns, this one not: a same-named column of its own counts something else
    for (j = 0; j < (cols || []).length; j++) {
      if (nm(cols[j].name) !== n || (seen && (cols[j].omit || cols[j].ol))) continue;
      if (up((cols[j].groups || []).join(">")) === g) return j;
      if (best < 0) best = j;
    }
    return best;
  }
  function detFilter() {
    return det ? qf(fOf(det.columns, BK === DETK)) : "";
  }
  var EMP = /^DETAIL$/i.test(DETK);   // one row per employee (punch location): every column, the tab's own order until a heading is clicked
  function detSort() {
    if (!det || (EMP && det._sortCol === undefined)) return "";
    if (sortIx < 0 && det._sortCol === undefined) return "";
    var j = det._sortCol !== undefined ? det._sortCol : matchCol(det.columns, sum.columns[sortIx], true);
    return j >= 0 ? "&sort=" + j + ":" + (det._sortDesc === false ? "a" : "d") : "";
  }
  function loadDetail(reset) {
    var my = ++seq;
    if (reset) { detRows = []; detSub = null; }   // the old filter's subtotal never shows under the new one
    var first = !det;
    var q = "?offset=" + detRows.length;
    var go = function () {
      return get("/" + encodeURIComponent(DETK) + q + detFilter() + detSort()).then(function (d) {
        if (my !== seq) return;
        if (!det) { det = d; return go2(); }
        det.columns = d.columns; det.hide = d.hide; det.sheet = d.sheet;
        det.miss = BK === DETK ? [] : fOf(det.columns, false).miss;
        var body = (d.rows || []).filter(function (r) { return !totalRow(r) && !subRow(r); });
        if (!detRows.length) detTotal = (d.total || 0) - ((d.rows || []).length - body.length);   // TOTAL rows not counted
        detSub = d.subtotal || null;
        detRows = detRows.concat(body);
        drawDetail(); drawCards();
      });
    };
    // first call: learn the columns (filters / sort are by column index), then read with them
    var go2 = function () { q = "?offset=0"; return go(); };
    if (first) $("ol-dbox").innerHTML = '<div class="ol-na">Loading…</div>';
    return go().catch(function (e) { if (my === seq) $("ol-dbox").innerHTML = '<div class="ol-err">' + esc(e.message || e) + "</div>"; });
  }
  function drawDetail() {
    var cols = det.columns || [], hide = {};
    (det.hide || []).forEach(function (i) { hide[i] = 1; });
    var named = {};   // the cards' columns here: same band and name (matchCol), so one role's ACT is not every role's ACT
    cards.forEach(function (i) { var j = matchCol(cols, sum.columns[i]); if (j >= 0) named[j] = 1; });
    var all = cols.map(function (c, i) { return i; }).filter(function (i) { return !hide[i] && !cols[i].omit && !cols[i].xhide; });
    var compact = all.filter(function (i) { return (KEYCOLS.test(up(cols[i].name)) && !isNum(cols[i])) || named[i] || cols[i].wrapall; });
    // the short set (hierarchy / store + the cards' measures) only where the tab has those measures (store tabs); candidate lists: all
    var useC = !EMP && compact.length >= 3 && compact.some(function (i) { return isNum(cols[i]); });
    var show = allCols || !useC ? all : compact;
    var sc = det._sortCol !== undefined ? det._sortCol : (sortIx >= 0 && !EMP ? matchCol(cols, sum.columns[sortIx], true) : -1);
    var what = sc >= 0 ? " - highest " + cols[sc].name.toLowerCase() + " first" : "";
    var isStore = /^STORE$/i.test(DETK);
    var title = (isStore ? "Store one liner" : (det.sheet || DETK)) + what;
    var exp = API + "/" + encodeURIComponent(DETK) + "/export?x=1" + detFilter() + detSort();
    $("ol-dbox").innerHTML = '<div class="ol-bh"><h2>' + esc(title) + '</h2><span class="ol-n">' + detRows.length.toLocaleString("en-IN") + " of " +
      detTotal.toLocaleString("en-IN") + ' rows</span>' + ((det.miss || []).length ? '<span class="ol-n">This list has no ' + esc(det.miss.join(", ")) + " column, so that filter does not cut it</span>" : "") + '<span class="sp"></span>' +
      (useC ? '<button type="button" class="ol-link" id="ol-cols">' + (allCols ? "Fewer columns" : "All columns") + "</button>" : "") +
      '<a class="ol-link" href="' + esc(exp) + '" title="Download these rows (CSV for Excel)" aria-label="Download">⤓</a></div>' +
      table(cols, show, detRows, sc, true) +
      (detRows.length < detTotal ? '<div class="ol-more"><button type="button" class="ol-btn" id="ol-more">Show more</button></div>' : "");
    var b = $("ol-cols"); if (b) b.onclick = function () { allCols = !allCols; drawDetail(); };
    var m = $("ol-more"); if (m) m.onclick = function () { m.disabled = true; loadDetail(false); };
    Array.prototype.forEach.call($("ol-dbox").querySelectorAll("th button[data-c]"), function (bt) {
      bt.onclick = function () {
        var j = +bt.getAttribute("data-c");
        det._sortDesc = det._sortCol === j ? !(det._sortDesc !== false) : true;
        det._sortCol = j;
        loadDetail(true);
      };
    });
  }

  function table(cols, show, rows, sc, sortable) {
    if (!rows.length) return '<div class="ol-na">No rows for this selection.</div>';
    var h = '<div class="ol-tw"><table class="ol-t"><thead><tr>';
    show.forEach(function (i) {
      var c = cols[i], t = esc((c.groups || []).filter(Boolean).concat([c.name]).join(" › "));
      var arrow = i === sc ? '<span class="ar">' + (det && det._sortDesc === false ? "▲" : "▼") + "</span>" : "";
      h += '<th class="' + (isNum(c) ? "n" : "") + '" title="' + t + '">' + (sortable ? '<button type="button" data-c="' + i + '">' + esc(c.name) + arrow + "</button>" : esc(c.name)) + "</th>";
    });
    h += "</tr></thead><tbody>";
    rows.forEach(function (r) {
      h += "<tr" + (totalRow(r) ? ' class="tot"' : "") + ">";
      show.forEach(function (i) {
        var c = cols[i], v = r[i], cls = isNum(c) ? "n" : c.wrapall ? "wr" : "";
        if (isNum(c) && c.rules && v !== null && v !== "" && isFinite(Number(v))) cls += Number(v) < 0 ? " neg" : Number(v) > 0 ? " pos" : "";
        var s = isNum(c) ? full(v, c) : (v == null ? "" : String(v));
        if (!isNum(c) && /^https?:\/\//i.test(s)) h += '<td><a href="' + esc(s) + '" target="_blank" rel="noopener">Open</a></td>';
        else h += '<td class="' + cls + '" title="' + esc(s) + '">' + esc(s) + "</td>";
      });
      h += "</tr>";
    });
    return h + "</tbody></table></div>";
  }
})();
