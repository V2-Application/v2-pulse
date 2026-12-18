(function () {
  // Retail Support one-liner layout (18-Dec-2026, V64150: "change the format one liners of the retail support ... like the given scs" -
  // the AUDIT SCRAP SALE REPORT - One liner dashboard's look; decided: same look, the report's own data and page). Opened by app.js
  // when the address has view=oneliner (rs_oneliners.py files those links). ?sheet = the summary tab (TOTAL + territory / zone or
  // owner rows), ?detail = the tab under it (STORE WISE / DETAIL / the candidate list). Reads the page's own API (data-api).
  // Tabs: One liner (filter bar, KPI cards, the detail rows highest gap first) and the summary table. Filters: the summary's first
  // text columns (TERRITORY, ZONE / OWNER NAME); they filter the cards, the summary rows and the detail rows (same column names).
  var P = new URLSearchParams(location.search);
  var API = document.body.getAttribute("data-api") || "";
  var back = ["custom:retailsupport", "Retail Support"];   // only Retail Support's one-liners open this (the HR dashboard page's own back link is Retail Ops)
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
  document.body.className = "ol";
  document.body.innerHTML =
    '<main class="ol-main">' +
    '<div class="ol-crumb"><a href="/reports">Reports</a><span>›</span><a href="/reports?tree=' + encodeURIComponent(back[0]) + '">' + esc(back[1] || "Retail Support") +
    '</a><span>›</span><b>' + esc(NAME) + '</b></div>' +
    '<div class="ol-head"><div><h1>' + esc(NAME) + ' - One liner <span class="ol-i" id="ol-i" title="">i</span></h1>' +
    '<div class="ol-sub" id="ol-sub"></div></div>' +
    '<div class="ol-acts"><button type="button" class="ol-btn" id="ol-copy">Copy link</button><a class="ol-btn pri" id="ol-det" href="#">Detailed view</a></div></div>' +
    '<nav class="ol-tabs" id="ol-tabs" aria-label="Views"></nav>' +
    '<div class="ol-bar" id="ol-bar"></div>' +
    '<section id="ol-v1"><div class="ol-cards" id="ol-cards">' + new Array(5).join('<div class="ol-skel"></div>') + '</div>' +
    '<div class="ol-box" id="ol-dbox"><div class="ol-na">Loading…</div></div></section>' +
    '<section id="ol-v2" hidden><div class="ol-box" id="ol-sbox"><div class="ol-na">Loading…</div></div></section>' +
    '</main>';
  var $ = function (id) { return document.getElementById(id); };

  var meta = null, sum = null, det = null, dims = [], cards = [], flt = {}, view = "one", sortIx = -1, sortDesc = true;
  var detRows = [], detTotal = 0, detSub = null, allCols = false, seq = 0;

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
    $("ol-det").href = location.pathname + "?sheet=" + encodeURIComponent(DETK);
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
    return get("/" + encodeURIComponent(SUMK) + "?offset=0");
  }).then(function (d) {
    sum = d;
    var cols = d.columns || [];
    // the filter columns: the leading text columns (no serial number), at most two
    for (var i = 0; i < cols.length && dims.length < 2; i++) {
      if (isNum(cols[i])) break;
      if (/^(S\.? ?NO\.?|SL\.? ?NO\.?|SR\.? ?NO\.?|#)$/i.test(up(cols[i].name))) continue;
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
    drawBar(); drawSummary(); drawCards();
    return loadDetail(true);
  }).catch(function (e) {
    $("ol-cards").innerHTML = "";
    $("ol-dbox").innerHTML = '<div class="ol-err">' + esc(e.message || e) + '</div>';
    $("ol-sbox").innerHTML = "";
  });

  // ---- filter bar
  function sumBody() { return (sum.rows || []).filter(function (r) { return !totalRow(r) && !subRow(r); }); }
  function options(k) {   // the values of filter k, given the filters before it
    var seen = {}, out = [];
    sumBody().forEach(function (r) {
      for (var j = 0; j < dims.indexOf(k); j++) { var o = dims[j]; if (flt[o] && up(r[o]) !== up(flt[o])) return; }
      var v = r[k]; if (v === null || v === "" || seen[v]) return; seen[v] = 1; out.push(String(v));
    });
    return out.sort(function (a, b) { return a.localeCompare(b, "en", { numeric: true }); });
  }
  function drawBar() {
    var cols = sum.columns || [], h = '<span class="fi" aria-hidden="true">▽</span>';
    dims.forEach(function (k) {
      var on = !!flt[k];
      h += '<label class="ol-chip' + (on ? " on" : "") + '">' + esc(titleCase(cols[k].name)) + ': <select data-k="' + k + '"><option value="">All</option>' +
        options(k).map(function (v) { return '<option' + (up(v) === up(flt[k]) ? " selected" : "") + ">" + esc(v) + "</option>"; }).join("") + "</select></label>";
    });
    var any = Object.keys(flt).some(function (k) { return flt[k]; });
    h += '<button type="button" class="ol-clear" id="ol-clr"' + (any ? "" : " disabled") + '>Clear filters</button>';
    h += '<span class="ol-show">Showing: <b>' + esc(scope()) + " · as of " + esc((meta && meta.loaded_at) || "-") + "</b></span>";
    $("ol-bar").innerHTML = h;
    Array.prototype.forEach.call($("ol-bar").querySelectorAll("select"), function (s) {
      s.onchange = function () {
        var k = +s.getAttribute("data-k");
        flt[k] = s.value;
        dims.slice(dims.indexOf(k) + 1).forEach(function (o) { flt[o] = ""; });   // a territory picked: its zone starts at All
        refresh();
      };
    });
    $("ol-clr").onclick = function () { flt = {}; refresh(); };
  }
  function titleCase(s) { s = String(s || ""); return s.length > 3 ? s.charAt(0) + s.slice(1).toLowerCase() : s; }
  function scope() {
    var p = dims.filter(function (k) { return flt[k]; }).map(function (k) { return flt[k]; });
    return p.length ? p.join(" · ") : "Company · all data";
  }
  function refresh() { drawBar(); drawSummary(); drawCards(); loadDetail(true); }

  // ---- KPI cards: the TOTAL row; filtered, the store tab's own subtotal (ratios right), else the summary rows added up
  function cardVal(i) {
    var cols = sum.columns, c = cols[i], any = dims.some(function (k) { return flt[k]; });
    if (!any) {
      var tot = (sum.rows || []).filter(totalRow)[0];
      if (tot) return tot[i];
    }
    if (any && detSub && det) {
      var j = matchCol(det.columns, c);
      if (j >= 0 && detSub[j] !== null && detSub[j] !== undefined && detSub[j] !== "") return detSub[j];
    }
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
      var v = cardVal(i), c = cols[i], neg = Number(v) < 0;
      return '<div class="ol-card' + (i === sortIx ? " hl" : "") + '"><div class="l" title="' + esc(lab(c)) + '">' + esc(lab(c)) + '</div>' +
        '<div class="v' + (neg && i !== sortIx ? " neg" : "") + '" title="' + esc(full(v, c)) + '">' + esc(short(v, c)) + '</div><div class="s" title="' + esc(sub) + '">' + esc(sub) + "</div></div>";
    }).join("");
  }

  // ---- summary tab: the summary rows (TOTAL first), filtered
  function keep(r) { return dims.every(function (k) { return !flt[k] || up(r[k]) === up(flt[k]); }); }
  function drawSummary() {
    var cols = sum.columns || [], hide = {};
    (sum.hide || []).forEach(function (i) { hide[i] = 1; });
    var show = cols.map(function (c, i) { return i; }).filter(function (i) { return !hide[i] && !cols[i].omit; });
    var rows = (sum.rows || []).filter(function (r) { return totalRow(r) ? !dims.some(function (k) { return flt[k]; }) : keep(r); });
    $("ol-sbox").innerHTML = '<div class="ol-bh"><h2>' + esc(sum.sheet || "Summary") + '</h2><span class="ol-n">' + rows.length + ' rows</span></div>' +
      table(cols, show, rows, -1);
  }

  // ---- the detail rows (One liner tab): the summary's filters on the same-named columns, sorted on the gap column
  function matchCol(cols, c) {
    var n = up(c.name), g = up((c.groups || []).join(">")), best = -1;
    for (var j = 0; j < (cols || []).length; j++) {
      if (up(cols[j].name) !== n) continue;
      if (up((cols[j].groups || []).join(">")) === g) return j;
      if (best < 0) best = j;
    }
    return best;
  }
  function detFilter() {
    if (!det) return "";
    var f = {};
    dims.forEach(function (k) {
      if (!flt[k]) return;
      var j = matchCol(det.columns, sum.columns[k]);
      if (j >= 0) f[j] = [String(flt[k])];
    });
    return Object.keys(f).length ? "&f=" + encodeURIComponent(JSON.stringify(f)) : "";
  }
  var EMP = /^DETAIL$/i.test(DETK);   // one row per employee (punch location): every column, the tab's own order until a heading is clicked
  function detSort() {
    if (!det || (EMP && det._sortCol === undefined)) return "";
    if (sortIx < 0 && det._sortCol === undefined) return "";
    var j = det._sortCol !== undefined ? det._sortCol : matchCol(det.columns, sum.columns[sortIx]);
    return j >= 0 ? "&sort=" + j + ":" + (det._sortDesc === false ? "a" : "d") : "";
  }
  function loadDetail(reset) {
    var my = ++seq;
    if (reset) { detRows = []; }
    var first = !det;
    var q = "?offset=" + detRows.length;
    var go = function () {
      return get("/" + encodeURIComponent(DETK) + q + detFilter() + detSort()).then(function (d) {
        if (my !== seq) return;
        if (!det) { det = d; return go2(); }
        det.columns = d.columns; det.hide = d.hide; det.sheet = d.sheet;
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
    var compact = all.filter(function (i) { return (KEYCOLS.test(up(cols[i].name)) && !isNum(cols[i])) || named[i]; });
    // the short set (hierarchy / store + the cards' measures) only where the tab has those measures (store tabs); candidate lists: all
    var useC = !EMP && compact.length >= 3 && compact.some(function (i) { return isNum(cols[i]); });
    var show = allCols || !useC ? all : compact;
    var sc = det._sortCol !== undefined ? det._sortCol : (sortIx >= 0 && !EMP ? matchCol(cols, sum.columns[sortIx]) : -1);
    var what = sc >= 0 ? " - highest " + cols[sc].name.toLowerCase() + " first" : "";
    var isStore = /^STORE$/i.test(DETK);
    var title = (isStore ? "Store one liner" : (det.sheet || DETK)) + what;
    var exp = API + "/" + encodeURIComponent(DETK) + "/export?x=1" + detFilter() + detSort();
    $("ol-dbox").innerHTML = '<div class="ol-bh"><h2>' + esc(title) + '</h2><span class="ol-n">' + detRows.length.toLocaleString("en-IN") + " of " +
      detTotal.toLocaleString("en-IN") + ' rows</span><span class="sp"></span>' +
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
        var c = cols[i], v = r[i], cls = isNum(c) ? "n" : "";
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
