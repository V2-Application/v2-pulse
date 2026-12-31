(function () {
  // 18-Dec-2026: a Retail Support one-liner (?view=oneliner, rs_oneliners.py) has its own layout (/rsmp/oneliner.js) over this page's API
  if (/(^|[?&])view=oneliner(&|$)/.test(location.search.slice(1)) && document.body.getAttribute("data-api")) {
    var ol = document.createElement("script");
    ol.src = "/rsmp/oneliner.js";
    document.head.appendChild(ol);
    return;
  }
  // SOP Checklist page (/sop-checklist). Tabs per sheet, grouped headers, search, paging, and Excel-style column filters:
  // every column name has a ▾ button that opens the column's values (with row counts, given the other filters and the
  // search) to tick, like Excel's AutoFilter. Filters are kept per sheet; the TOTAL / TTL row is never filtered out.
  var API = document.body.getAttribute("data-api") || "/api/v1/sop-checklist", cur = null, offset = 0, timer = null, last = null, data = null;
  var filters = {};   // sheet -> {column index: [values]}
  var sorts = {}, hides = {}, freezes = {};   // sheet -> [column, "a"|"d"] / {column: 1} / last frozen column (-1 = none)
  var exportable = {};   // sheets with an Export button (spec "export": true)
  var tabOf = {};   // sheet -> the tab it belongs to (spec "tabof": a sheet without a tab button of its own)
  var subOf = {};   // sheet -> its label in the second row of tabs (spec "sub")
  var groupOf = {};   // sheet -> its group (SM / ASM / FM / LOBM; ALL or "" = the combined sheets)
  var clickOf = {};   // sheet -> spec "click": {row: {sheet, map: {target col: source col}, set: {col: value}, when: {col: value}}, cols: {col: same}}
  var qhdrOf = {}, ckList = {};   // sheet -> spec "qhdr": {qs: col of the entry's questions (chr 30 separated, hidden), ck: checklist col, q0: first answer col}
  var fSheet = new URLSearchParams(location.search).get("sheet") || "";   // the sheet the URL's f (column filter) belongs to
  // open a tab of this page with column filters, keeping the other URL settings (report date, view): a real navigation, so Back returns
  function goSheet(q) {
    var p = new URLSearchParams(location.search);
    new URLSearchParams(q).forEach(function (v, k) { p.set(k, v); });
    if (!new URLSearchParams(q).has("f")) p.delete("f");
    location.href = location.pathname + "?" + p.toString();
  }
  (function () {
    var st = document.createElement("style");
    st.textContent = "tr.clk td{cursor:pointer} tr.clk:hover td{background:rgba(36,83,211,.07)} a.inl{font-weight:600} tr.qh td{background:#1f3f6e;color:#fff;font-weight:600;font-size:11px;white-space:normal;vertical-align:bottom;min-width:120px;max-width:260px} a.ev{text-decoration:none;margin-left:3px}" +
      "thead th.eqw{width:74px;min-width:74px;max-width:74px} thead th.gwr{white-space:normal;vertical-align:middle;line-height:1.25}" +
      "thead th.qw{white-space:normal;min-width:150px;max-width:230px;vertical-align:bottom;line-height:1.25}" +
      "#ckbar{display:flex;gap:8px;align-items:center;margin:0 0 8px;font-size:13px}#ckbar select{font:inherit;padding:5px 8px;border:1px solid var(--line);" +
      "border-radius:8px;background:var(--surface);color:var(--fg);max-width:560px}#ckbar b{font-weight:600}#ckbar[hidden]{display:none}";
    document.head.appendChild(st);
  })();
  var params = new URLSearchParams(location.search);
  var rdate = params.get("date") || "";   // the picked report date (YYYY-MM-DD); "" = the latest build
  var back = (document.body.getAttribute("data-back") || "RETAIL_OPS|Retail Operations").split("|");   // the department page to go back to
  // optional module switch (page attribute data-modules="0001|0002|CASHIER", e.g. the Productivity Report): a module shows only the
  // column blocks whose top header starts with it, and the rows of a MODULE column that start with it; table and dashboard alike
  var MODS = (document.body.getAttribute("data-modules") || "").split("|").filter(Boolean);
  var mod = MODS.indexOf((params.get("mod") || "").toUpperCase()) >= 0 ? params.get("mod").toUpperCase() : "";
  document.body.setAttribute("data-mod", mod);
  function modOf(g) { g = String(g || "").toUpperCase(); for (var i = 0; i < MODS.length; i++) if (g.indexOf(MODS[i]) === 0) return MODS[i]; return ""; }
  function modOk(c) { var m = c.groups && c.groups.length ? modOf(c.groups[0]) : ""; return !mod || !m || m === mod; }   // blocks of no module always shown
  // View STORE / CLUSTER / REGION / ZONE WISE on store-wise one liners without a zone-wise sheet (sheet meta "levels"): rolled up by the server
  var LVLS = ["", "TERRITORY", "ZONE", "CLUSTER"], lvl = LVLS.indexOf((params.get("lvl") || "").toUpperCase()) > 0 ? params.get("lvl").toUpperCase() : "";
  var levelable = {};
  function lparam() { return lvl && levelable[cur] ? "&lvl=" + lvl : ""; }
  function modCol(cols) { for (var i = 0; i < cols.length; i++) if ((!cols[i].groups || !cols[i].groups.length) && String(cols[i].name).toUpperCase() === "MODULE") return i; return -1; }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
  function get(path) {
    return fetch(API + path, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
      if (!r.ok) return r.json().catch(function () { return {}; }).then(function (j) { throw new Error(j.detail || ("Could not load (" + r.status + ").")); });
      return r.json();
    });
  }
  function fmt(v, f, name, c) {
    if (v === null || v === undefined || v === "") return ["", ""];
    if (c && c.dp !== undefined && c.dp !== null && (f === "num" || f === "pct") && String(v).trim() !== "" && !isNaN(Number(v))) {
      // the Excel's own number format (spec "dp" = decimals, e.g. DAY-WISE RXL): 0.00 / 0 / 0%, no good / bad colouring
      var xd = Number(v) * (f === "pct" ? 100 : 1);
      return [xd.toLocaleString("en-IN", { minimumFractionDigits: c.dp, maximumFractionDigits: c.dp }) + (f === "pct" ? "%" : ""), "n"];
    }
    if (name && /DATE/i.test(name) && /^\d{5}(\.\d+)?$/.test(String(v)) && +v > 20000 && +v < 80000) {
      var d = new Date(Date.UTC(1899, 11, 30) + Math.floor(+v) * 86400000);
      return [("0" + d.getUTCDate()).slice(-2) + "-" + ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][d.getUTCMonth()] + "-" + d.getUTCFullYear(), "t"];
    }
    if (f === "date" && /^\d{4}-\d{2}-\d{2}/.test(String(v))) {   // ISO date from Snowflake, shown as in the Excel
      var p = String(v).split("-");
      return [p[2].slice(0, 2) + "-" + ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][+p[1] - 1] + "-" + p[0], "t"];
    }
    if (v === "DELAYED") return [v, "p bad"];
    if (v === "ON TIME") return [v, "p good"];
    var x = Number(v);
    if (f === "pct" && !isNaN(x)) return [(x * 100).toFixed(1) + "%", x >= 0.95 ? "p good" : x < 0.9 ? "p bad" : "p"];
    if (f === "num" && !isNaN(x)) return [x % 1 ? x.toLocaleString("en-IN", { maximumFractionDigits: 2 }) : x.toLocaleString("en-IN"), "n"];
    return [String(v), "t"];
  }
  // Excel colours from the spec (optional): "bg" = header fill of the column, "rules" = conditional fill of its cells
  // 08-Dec-2026 security: spec colours / rule classes go inside style="..." / class="..." - escape them (hbg, gbg, rule)
  function hbg(c) { return c && c.bg ? ";background:" + esc(c.bg) + ";color:" + esc(c.fg || "#000") : ""; }   // "fg" = header text colour (e.g. white on dark red)
  // "gbg" = fill of each group row above the column (Excel colours its header rows differently, e.g. ST FLR FIX); "" = no fill
  function gbg(c, i) { return c && c.gbg && i < c.gbg.length ? (c.gbg[i] ? ";background:" + esc(c.gbg[i]) + ";color:#000" : "") : hbg(c); }
  // column layout from the spec (17-Dec-2026, SCM NAVIGATION REPORT tabs): "cw" = width in px (text wraps inside it), "al" = c / l / r.
  // The width is the column's width, never narrower than its longest word: words are not split mid-way ("PLANNIN|G"), a heading
  // keeps its menu button inside the cell; long text wraps on spaces (a long e-mail / path breaks only where it must).
  // 24-Dec-2026 (KARMA REVIEW Y/N): "sep" = the Excel's thin yellow column before a block, drawn as a left border (true = #FFFF00);
  // "scale" = an Excel colour scale, [[value, "#rrggbb"], ...] ascending: the cell's fill interpolated between the points
  function sep(c) { return c && c.sep ? ";border-left:4px solid " + (/^#[0-9a-f]{6}$/i.test(String(c.sep)) ? c.sep : "#FFFF00") : ""; }
  function scl(c, v) {
    var p = c && c.scale, x = Number(v);
    if (!p || !p.length || v === null || v === undefined || v === "" || isNaN(x)) return "";
    var hx = function (h) { h = String(h).replace("#", ""); return [0, 2, 4].map(function (j) { return parseInt(h.substr(j, 2), 16) || 0; }); };
    var a = p[0], b = p[p.length - 1];
    for (var k = 0; k < p.length - 1; k++) if (x >= p[k][0] && x <= p[k + 1][0]) { a = p[k]; b = p[k + 1]; break; }
    if (x < p[0][0]) b = a; if (x > p[p.length - 1][0]) a = b;
    var t = b[0] === a[0] ? 0 : (x - a[0]) / (b[0] - a[0]), ca = hx(a[1]), cb = hx(b[1]);
    return "background:rgb(" + ca.map(function (q, j) { return Math.round(q + (cb[j] - q) * t); }).join(",") + ");color:#000;";
  }
  function lay(c, v) {
    var s = sep(c).slice(1) + (sep(c) ? ";" : "") + (arguments.length > 1 ? scl(c, v) : "");
    if (c && +c.cw > 0) s += "width:" + (+c.cw) + "px;min-width:" + (+c.cw) + "px;max-width:none;white-space:normal;overflow-wrap:break-word;word-break:normal;";
    if (c && c.al) s += "text-align:" + ({ c: "center", l: "left", r: "right" }[c.al] || "left") + ";";
    return s;
  }
  function lays(c, v) { var s = arguments.length > 1 ? lay(c, v) : lay(c); return s ? ' style="' + s + '"' : ""; }
  function rule(c, v) {
    if (!c || !c.rules || v === null || v === undefined || v === "") return "";
    var x = Number(v), s = String(v).trim().toUpperCase();
    for (var k = 0; k < c.rules.length; k++) {
      var r = c.rules[k], hm = /^(\d{1,3}):(\d{2})$/.exec(s), ok = r[0] === "hlt" ? !!hm && (+hm[1] * 60 + +hm[2]) < r[1] : r[0] === "eq" ? s === String(r[1]).toUpperCase() : r[0] === "has" ? s.indexOf(String(r[1]).toUpperCase()) >= 0
        : isNaN(x) ? false : r[0] === "gt" ? x > r[1] : r[0] === "lt" ? x < r[1] : r[0] === "ge" ? x >= r[1] : r[0] === "le" ? x <= r[1] : false;
      if (ok) return " x" + esc(r[2]);
    }
    return "";
  }
  // a page may add its own view of the sheet (the OPS Dashboard cards): it hears which sheet and report date are shown
  function tell() { document.dispatchEvent(new CustomEvent("pulse:sheet", { detail: { api: API, sheet: cur, date: rdate, h: hparam() } })); }
  function flt() { return filters[cur] || (filters[cur] = {}); }
  function fparam() { var f = flt(); return Object.keys(f).length ? "&f=" + encodeURIComponent(JSON.stringify(f)) : ""; }
  function sparam() { var o = sorts[cur]; return o ? "&sort=" + o[0] + ":" + o[1] : ""; }
  function hid() {   // columns the user hid; first time on a sheet: those the Excel hides (spec "xhide"), shown again by "Show hidden columns"
    if (!hides[cur]) { hides[cur] = {}; if (data && data.key === cur) (data.columns || []).forEach(function (c, i) { if (c.xhide) hides[cur][i] = 1; }); }
    return hides[cur];
  }
  function frz() {   // 24-Dec-2026: first time on a sheet, the column the spec freezes up to ("xfz", the Excel's freeze panes)
    if (!(cur in freezes) && data && data.key === cur) { var z = -1; (data.columns || []).forEach(function (c, i) { if (c.xfz) z = i; }); if (z >= 0) freezes[cur] = z; }
    return cur in freezes ? freezes[cur] : -1;
  }
  // Excel column groups (pages whose body has data-xl, e.g. ST FLR FIX): the Excel's own Data > Group runs (spec "ol" = group number,
  // "olc" = folded at first) drawn as Excel draws them: an outline bar above the header over each open group with its − over the column
  // right of it, a folded group's + over that column, and the 1 / 2 level buttons in the corner (1 = fold all, 2 = open all).
  // Column widths: drag a header's right edge (double-click = automatic). Both kept per sheet in this browser and sent with Export.
  var XL = document.body.hasAttribute("data-xl"), xls = {}, expBook = false;
  function xlKey(key) { return "pulse.xl2." + API + "." + key; }
  function xl(key) {
    key = key || cur;
    if (!xls[key]) {
      var v = null;
      try { v = JSON.parse(localStorage.getItem(xlKey(key)) || "null"); } catch (e) { v = null; }
      xls[key] = { g: (v && v.g) || {}, w: (v && v.w) || {}, ug: (v && v.ug) || [], rm: (v && v.rm) || {} };
    }
    return xls[key];
  }
  function xlSave() { try { localStorage.setItem(xlKey(cur), JSON.stringify(xl())); } catch (e) { /* private window: kept for this visit only */ } }
  // group -> {cols: [column indexes], folded, user}: the Excel's groups ("ol") less the ones ungrouped here (rm), plus the user's own
  // (ug = [[key "u<n>", first column, last column]], made with "Group columns" as Excel's Data > Group)
  function xlOl(cols) {
    var out = {}, st = xl();
    cols.forEach(function (c, i) { if (c.ol && !st.rm[c.ol]) (out[c.ol] = out[c.ol] || { cols: [], folded: false, olc: !!c.olc }).cols.push(i); });
    st.ug.forEach(function (u) {
      var a = [];
      for (var i = u[1]; i <= u[2] && i < cols.length; i++) a.push(i);
      if (a.length) out[u[0]] = { cols: a, folded: false, olc: false, user: 1 };
    });
    Object.keys(out).forEach(function (k) { out[k].folded = k in st.g ? !!st.g[k] : out[k].olc; });
    return out;
  }
  function colLetter(i) { var s = ""; i++; while (i > 0) { var m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = Math.floor((i - 1) / 26); } return s; }
  function colLabel(c, i) {   // "M · TTL FIX (FINAL-ST-FLR- BGT…)": the Excel column letter, the name and its block, as two TTL FIX columns exist
    var top = c.groups && c.groups[0] ? String(c.groups[0]) : "";
    return colLetter(i) + " · " + String(c.name).replace(/\s+/g, " ").trim() + (top ? " (" + (top.length > 22 ? top.slice(0, 22) + "…" : top) + ")" : "");
  }
  function xlFolded(cols) {   // column -> 1 for the columns of folded groups
    var out = {}, gs = xlOl(cols);
    Object.keys(gs).forEach(function (k) { if (gs[k].folded) gs[k].cols.forEach(function (i) { out[i] = 1; }); });
    return out;
  }
  function olRow(all, vis) {   // the outline bar row above the header
    var gs = xlOl(all), ks = Object.keys(gs), btn = {}, bar = {};
    if (!ks.length) return "";
    ks.forEach(function (k) {
      var g = gs[k], lastI = g.cols[g.cols.length - 1], p = -1, c;
      for (c = 0; c < vis.length; c++) if (vis[c] > lastI) { p = c; break; }
      if (!g.folded) {
        var shown = g.cols.map(function (i) { return vis.indexOf(i); }).filter(function (x) { return x >= 0; });
        shown.forEach(function (x, n) { bar[x] = n === shown.length - 1 ? "obar end" : "obar"; });
      }
      if (p < 0) p = vis.indexOf(lastI);
      if (p < 0) return;
      var names = g.cols.map(function (i) { return String(all[i].name).replace(/\s+/g, " ").trim(); }).join(", ");
      (btn[p] = btn[p] || []).push('<button type="button" class="olb" data-ol="' + esc(k) + '" title="' + (g.folded ? "Show " : "Hide ") + esc(names) +
        '" aria-label="' + (g.folded ? "Show " : "Hide ") + esc(names) + '">' + (g.folded ? "+" : "−") + "</button>");
    });
    var h = '<tr class="olr">';
    for (var c = 0; c < vis.length; c++) {
      h += '<th class="olc" data-c="' + c + '" data-e="' + c + '" style="top:0">' +
        (c === 0 ? '<span class="oll"><button type="button" class="olv" data-l="1" title="Hide all grouped columns (Excel level 1)">1</button>' +
          '<button type="button" class="olv" data-l="2" title="Show all grouped columns (Excel level 2)">2</button></span>' : "") +
        (bar[c] ? '<i class="' + bar[c] + '"></i>' : "") + (btn[c] ? '<span class="obs">' + btn[c].join("") + "</span>" : "") + "</th>";
    }
    return h + "</tr>";
  }
  function xlW(k) { return XL && data && data.key === cur ? xl().w[k] : 0; }
  function dparam() { return (rdate ? "&d=" + encodeURIComponent(rdate) : "") + hparam() + (window.PULSE_XPARAM ? window.PULSE_XPARAM() : ""); }   // PULSE_XPARAM: a page's own filter (BD SD REPORT: &x=)
  // 17-Dec-2026 (user): the Territory / Zone / Cluster / Store filter of the Retail Ops Dashboard on every Retail Operations report
  // (/theme/hier-filter.js, one component): every read, value list and export carries the pick (h=), the server cuts the rows and
  // recomputes the TOTAL; sheet tabs and View levels at or above the pick are hidden when a finer sheet exists (as the dashboard's tabs)
  var HIER = null, placeOf = {}, PL = ["TERRITORY", "ZONE", "REGION", "CLUSTER", "STORE"];
  function hparam() { var h = HIER && window.HierFilter ? HierFilter.scope() : ""; return h ? "&h=" + encodeURIComponent(h) : ""; }
  function hierHide() {   // tabs / View buttons a pick makes pointless, when the same row of tabs has a finer place sheet
    if (!HIER || !window.HierFilter) return;
    var hid = HierFilter.hidden(), tabs = document.querySelectorAll(".tabgrp");
    Array.prototype.forEach.call(tabs, function (g) {
      var bs = Array.prototype.slice.call(g.querySelectorAll(".tab[data-k]"));
      var keep = bs.some(function (b) { var p = placeOf[b.getAttribute("data-k")]; return p && hid.indexOf(p) < 0; });
      bs.forEach(function (b) { var p = placeOf[b.getAttribute("data-k")]; b.hidden = !!(keep && p && hid.indexOf(p) >= 0); });
      Array.prototype.forEach.call(g.querySelectorAll(".tab[data-l]"), function (b) { var l = b.getAttribute("data-l"); b.hidden = !!(l && hid.indexOf(l) >= 0); });
    });
    if (lvl && hid.indexOf(lvl) >= 0) { lvl = ""; Array.prototype.forEach.call(document.querySelectorAll(".tab[data-l]"), function (b) { b.setAttribute("aria-pressed", String(!b.getAttribute("data-l"))); }); }
    var curb = document.querySelector('.tab[data-k="' + (window.CSS && CSS.escape ? CSS.escape(cur || "") : cur) + '"]');
    if (curb && curb.hidden) {   // the open sheet is now hidden: the first shown sheet of its row
      var nb = Array.prototype.filter.call(curb.parentNode.querySelectorAll(".tab[data-k]"), function (b) { return !b.hidden; })[0];
      if (nb) return nb.getAttribute("data-k");
    }
    return null;
  }
  function hierInit(meta) {   // the filter bar above the tabs (Retail Ops packs only)
    if (!meta.hier) return Promise.resolve();
    meta.sheets.forEach(function (s) { placeOf[s.key] = s.place || ""; });
    var box = document.createElement("div"); box.id = "hfbar";
    var t = document.getElementById("tabs"); t.parentNode.insertBefore(box, t);
    return new Promise(function (ok) {
      function go() {
        HIER = true;
        HierFilter.mount(box, { onChange: function () {
          closePop(); offset = 0;
          var nk = hierHide();
          if (nk) pick(nk); else { load(); tell(); }
        } }).then(function () { ok(); });
      }
      if (window.HierFilter) return go();
      var sc = document.createElement("script"); sc.src = "/theme/hier-filter.js"; sc.onload = go; sc.onerror = function () { ok(); };
      document.head.appendChild(sc);
    });
  }
  function qparam() { var q = document.getElementById("q").value.trim(); return q ? "&q=" + encodeURIComponent(q) : ""; }

  // Grouped header: row i holds each column's i-th group, merged across neighbours with the same groups so far; a column's
  // own name sits on the row after its last group and spans down to the bottom (as merged in the Excel).
  // vis = the shown column indexes (hidden ones left out); each cell carries data-c / data-e (first / last shown column) for freezing
  // a heading's text with a line-break chance after "/", "." and "_" (24-Dec-2026, V64150, ROUTE MASTER "PER DAY/VEH.RENT": a heading
  // without spaces could not wrap and ran into the next column); a decimal point ("2.5") is left alone
  function hdName(n) {
    return esc(n).replace(/([\/_]|\.(?!\d))(?=\S)/g, "$1<wbr>").replace(/\n/g, "<br>");
  }
  function header(all, depth, vis) {
    var html = XL ? olRow(all, vis) : "", f = flt(), o = sorts[cur], cols = vis.map(function (k) { return all[k]; }), off = html ? 22 : 0;
    for (var i = 0; i < depth; i++) {
      html += "<tr>";
      for (var c = 0; c < cols.length; c++) {
        var g = cols[c].groups, top = (off + i * 26) + "px", k = vis[c];
        if (i === g.length) {
          var on = f[k] ? " on" : "", ar = o && o[0] === k ? (o[1] === "a" ? " ↑" : " ↓") : "", wd = xlW(k);
          html += '<th rowspan="' + (depth - i) + '" data-c="' + c + '" data-e="' + c + '"' + (eqw(cols[c]) ? ' class="eqw"' : cols[c].qw ? ' class="qw"' : "") +
            ' style="top:' + top + hbg(cols[c]) + sep(cols[c]) + (+cols[c].cw > 0 ? ";width:" + (+cols[c].cw) + "px;min-width:" + (+cols[c].cw) + "px;max-width:none;white-space:normal" : "") + '"><span class="hd"' +
            (wd ? ' style="width:' + wd + 'px;overflow:hidden;white-space:normal;overflow-wrap:anywhere"' : "") + ">" +
            hdName(cols[c].name) + ar +
            '<button type="button" class="fb' + (on || ar ? " on" : "") + '" data-col="' + k + '" title="Sort, filter, freeze or hide ' + esc(cols[c].name) +
            '" aria-label="Column menu ' + esc(cols[c].name) + '">' + (on ? "▼" : "▾") + "</button></span>" +
            (XL ? '<span class="rz" data-col="' + k + '" title="Drag to set the width · double-click for auto"></span>' : "") + "</th>";
        } else if (i < g.length) {
          var span = 1, key = g.slice(0, i + 1).join("\u0001");
          while (c + span < cols.length && cols[c + span].groups.length > i && cols[c + span].groups.slice(0, i + 1).join("\u0001") === key) span++;
          var wr = i > 0 && i === g.length - 1 && cols.slice(c, c + span).every(eqw);   // a checklist name over its TD / MTD: wraps
          html += '<th colspan="' + span + '" data-c="' + c + '" data-e="' + (c + span - 1) + '" class="' + (g[i] ? "grp" : "empty") + (wr ? " gwr" : "") +
            '" style="top:' + top + gbg(cols[c], i) + sep(cols[c]) + '"' + (XL ? ' title="' + esc(g[i]) + '"' : "") + ">" +
            (XL ? '<div class="gw">' + esc(g[i]) + "</div>" : esc(g[i])) + "</th>";
          c += span - 1;
        }
      }
      html += "</tr>";
    }
    return html;
  }
  function eqw(c) { return c.groups && c.groups.length > 1 && /^(TD|MTD)$/.test(String(c.name).trim()); }
  // sticky header rows: each row's top = the real height of the rows above it (a wrapped group name makes a row taller)
  function stickHead() {
    var th = document.querySelector("#wrap table thead");
    if (!th) return;
    var top = 0;
    Array.prototype.forEach.call(th.rows, function (tr) {
      Array.prototype.forEach.call(tr.children, function (c) { c.style.top = top + "px"; });
      top += tr.getBoundingClientRect().height;
    });
  }
  // ANSWERS: one checklist at a time, its questions across as the column headers (like the designation sheets)
  function ckBar(qh, cks, sel) {
    var bar = document.getElementById("ckbar"), w = document.getElementById("wrap");
    if (!bar) { bar = document.createElement("div"); bar.id = "ckbar"; w.parentNode.insertBefore(bar, w); }
    if (!qh) { bar.hidden = true; return; }
    bar.hidden = false;
    bar.innerHTML = '<b>Checklist</b><select id="cksel" aria-label="Checklist">' + cks.map(function (v) {
      return '<option value="' + esc(v[0]) + '"' + (v[0] === sel ? " selected" : "") + ">" + esc(v[0] || "(Blank)") + " (" + v[1].toLocaleString("en-IN") + ")</option>";
    }).join("") + "</select>";
    document.getElementById("cksel").addEventListener("change", function () { flt()[qh.ck] = [this.value]; offset = 0; load(); });
  }
  // the TOTAL / SUB TOTAL label: column 0, or column 1 when column 0 is blank (TERRITORY moved before ZONE)
  function totLabel(r) { var v = String(r[0] || "").trim(); if (!v && r.length > 1) v = String(r[1] || "").trim(); return v; }
  function render(d) {
    data = d;
    if (HIER && window.HierFilter) {   // the filter's word on this sheet (17-Dec-2026)
      HierFilter.note(!d.h ? "" : d.hnote === "noplace" ? "This sheet is not split by store: shown for all stores." :
        d.hnote === "nomatch" ? "This sheet names its zones / clusters its own way, so it cannot follow the filter: shown for all stores." : "");
      if (d.hnote === "none" && d.h) {
        document.getElementById("wrap").innerHTML = '<div class="note" style="padding:18px">This report has no ' + esc(HierFilter.level(d.h)) +
          " view on this sheet. Open a " + esc(HierFilter.level(d.h)) + " / store wise sheet, or clear the filter.</div>";
        document.getElementById("stat").textContent = "";
        return;
      }
    }
    var h = hid(), lh = {};
    (d.hide || []).forEach(function (i) { lh[i] = 1; });
    var fo = XL ? xlFolded(d.columns) : {};
    var vis = d.columns.map(function (c, i) { return i; }).filter(function (i) { return !h[i] && !lh[i] && !fo[i] && modOk(d.columns[i]); });
    var qh = !lvl && qhdrOf[cur], QS = "", hcols = d.columns, qprev = null;
    function qfit(a, b) {   // question lists agree: every question both have is the same (one may just stop earlier)
      for (var n = 0; n < Math.min(a.length, b.length); n++) if (a[n] && b[n] && a[n] !== b[n]) return false;
      return true;
    }
    function qlong(rs, k) {   // the longest question list of the same checklist that agrees with row k's, from row k on
      var ck = String(rs[k][qh.ck] || ""), best = String(rs[k][qh.qs] || "").split(QS);
      for (var n = k + 1; n < rs.length; n++) {
        if (String(rs[n][qh.ck] || "") !== ck) continue;
        var l = String(rs[n][qh.qs] || "").split(QS);
        if (l.length > best.length && qfit(l, best)) best = l;
      }
      return best;
    }
    if (qh) {   // ANSWERS: exactly one checklist shown (picked above the grid; the busiest one first), its questions as the headers
      var fc = flt()[qh.ck];
      if (!fc || fc.length !== 1) {
        if (d.__ck !== cur + dparam() + qparam()) {
          var others = {}, f0 = flt();
          Object.keys(f0).forEach(function (k) { if (Number(k) !== qh.ck) others[k] = f0[k]; });
          get("/" + encodeURIComponent(cur) + "/values?col=" + qh.ck + qparam() + dparam() +
              (Object.keys(others).length ? "&f=" + encodeURIComponent(JSON.stringify(others)) : "")).then(function (res) {
            var vs = (res.values || []).filter(function (v) { return v[0] !== ""; }).sort(function (a, b) { return b[1] - a[1]; });
            if (!vs.length) { d.__ck = cur + dparam() + qparam(); render(d); return; }
            ckList[cur] = vs; flt()[qh.ck] = [vs[0][0]]; offset = 0; load();
          }).catch(function () { d.__ck = cur + dparam() + qparam(); render(d); });
          document.getElementById("stat").textContent = "Loading…";
          return;
        }
      } else if (!ckList[cur] || ckList[cur].__k !== cur + dparam() + qparam()) {
        var oth = {}, f1 = flt();
        Object.keys(f1).forEach(function (k) { if (Number(k) !== qh.ck) oth[k] = f1[k]; });
        get("/" + encodeURIComponent(cur) + "/values?col=" + qh.ck + qparam() + dparam() +
            (Object.keys(oth).length ? "&f=" + encodeURIComponent(JSON.stringify(oth)) : "")).then(function (res) {
          var vs = (res.values || []).filter(function (v) { return v[0] !== ""; }).sort(function (a, b) { return b[1] - a[1]; });
          vs.__k = cur + dparam() + qparam(); ckList[cur] = vs;
          if (data === d) ckBar(qh, vs, fc[0]);
        });
      }
      var one = fc && fc.length === 1 ? fc[0] : null;
      ckBar(qh, ckList[cur] && one ? ckList[cur] : one ? [[one, d.total || 0]] : [], one);
      var qmx = 0;
      d.rows.forEach(function (r) { var v = String(r[qh.qs] || ""); if (v) qmx = Math.max(qmx, v.split(QS).length); });
      vis = vis.filter(function (i) { return i !== qh.qs && (one === null || i !== qh.ck) && (i < qh.q0 || i < qh.q0 + qmx); });
      if (one !== null && d.rows.length) {   // the question texts become the column names, the checklist the group over them
        if (d.__qal !== one) {   // 2026-12-21 user: one header per checklist - each answer under its own question (an entry skips some)
          var U = [], seen = {};
          d.rows.forEach(function (r) {
            String(r[qh.qs] || "").split(QS).forEach(function (q) { if (q && !seen[q]) { seen[q] = 1; U.push(q); } });
          });
          var qn = function (q) { var m = /^([\d.]+)/.exec(q); return m ? m[1].split(".").filter(Boolean).map(Number) : null; };
          U.sort(function (a, b) {
            var x = qn(a), y = qn(b);
            if (!x || !y) return (x ? -1 : y ? 1 : 0) || U.indexOf(a) - U.indexOf(b);
            for (var n = 0; n < Math.max(x.length, y.length); n++) { var dv = (x[n] || 0) - (y[n] || 0); if (dv) return dv; }
            return 0;
          });
          U = U.slice(0, d.columns.length - qh.q0);
          var at = {}, uj = U.join(QS);
          U.forEach(function (q, n) { at[q] = n; });
          d.rows = d.rows.map(function (r) {
            var ql = String(r[qh.qs] || "").split(QS), o = r.slice(0, qh.q0);
            for (var n = qh.q0; n < r.length; n++) o[n] = "";
            ql.forEach(function (q, n) { if (q && at[q] !== undefined) o[qh.q0 + at[q]] = r[qh.q0 + n]; });
            o[qh.qs] = uj;
            return o;
          });
          d.__qal = one;
          qmx = U.length;
          vis = d.columns.map(function (c, i) { return i; }).filter(function (i) { return !h[i] && !lh[i] && !fo[i] && modOk(d.columns[i]); })
            .filter(function (i) { return i !== qh.qs && i !== qh.ck && (i < qh.q0 || i < qh.q0 + qmx); });
        }
        var ql0 = qlong(d.rows, 0);
        hcols = d.columns.map(function (c, i) {
          if (i < qh.q0) return c;
          var n = i - qh.q0;
          return Object.assign({}, c, { name: ql0[n] || "Q" + (n + 1), groups: [one], qw: 1 });
        });
        qprev = { ck: String(d.rows[0][qh.ck] || ""), ql: ql0 };
      }
    } else ckBar(null);
    var html = "<table><thead>" + header(hcols, d.depth, vis) + "</thead><tbody>";
    var rows = d.rows.slice(), mc = mod ? modCol(d.columns) : -1;
    if (mc >= 0) rows = rows.filter(function (r) { return /^(TOTAL|TTL|SUB TOTAL)$/i.test(totLabel(r)) || String(r[mc] || "").toUpperCase().indexOf(mod) === 0; });
    if (d.subtotal && d.offset === 0) {   // SUB TOTAL (the filtered rows) right after the TOTAL row
      var k = 0;
      while (k < rows.length && /^(TOTAL|TTL)$/i.test(totLabel(rows[k]))) k++;
      rows.splice(k, 0, d.subtotal);
    }
    var clk = clickOf[cur] && !lvl;   // a sheet with drill-down clicks (spec "click"): rows open another sheet filtered on them
    d.__rows = rows; d.__vis = vis;
    rows.forEach(function (r, ri) {
      if (qh) {   // a header row of question texts whenever the checklist (or its question list) changes
        var rck = String(r[qh.ck] || ""), rql = String(r[qh.qs] || "").split(QS);
        if (!qprev || rck !== qprev.ck || !qfit(rql, qprev.ql)) {   // 2026-12-21 user: no repeat for an entry that stops early (LEAVE / WEEK OFF)
          var ql = qlong(rows, ri);
          html += '<tr class="qh">' + vis.map(function (i) {
            return "<td>" + (i >= qh.q0 ? esc(ql[i - qh.q0] || "") : i === qh.ck ? esc(r[i] || "") : i === qh.ck - 1 ? "QUESTIONS →" : "") + "</td>";
          }).join("") + "</tr>";
          qprev = { ck: rck, ql: ql };
        }
      }
      var tot = /^(TOTAL|TTL|SUB TOTAL)$/i.test(totLabel(r));
      html += "<tr" + (tot ? ' class="tot"' : clk ? ' class="clk" data-ri="' + ri + '"' : "") + ">";
      vis.forEach(function (i) {
        var v = r[i];
        if (d.columns[i].remark) {   // GAP REMARKS (2026-12-11): why the row is in the gap, written by the system; wrapped
          html += '<td class="t rmkc">' + esc(v == null ? "" : v) + "</td>";
          return;
        }
        var x = fmt(v, d.columns[i].fmt, d.columns[i].name, d.columns[i]), wd = XL ? xl().w[i] : 0;
        var lk = /^([^|]{1,60})\|(\?sheet=.*|\/[a-z].*)$/.exec(x[0]);   // "LABEL|?sheet=..&f=..": a link to a tab of this page, filtered (e.g. HL)
        if (lk && lk[2].charAt(0) === "/") { html += '<td class="t"><a href="' + esc(lk[2]) + '" target="_blank" rel="noopener">' + esc(lk[1]) + "</a></td>"; return; }   // "LABEL|/path": a V2Pulse page in a new tab (STAFF DRESS photo gallery, 23-Dec-2026)
        if (lk) { html += '<td class="t"><a href="#" class="inl" data-q="' + esc(lk[2].slice(1)) + '">' + esc(lk[1]) + "</a></td>"; return; }
        if (qh && i >= qh.q0 && /https?:\/\//.test(x[0])) {   // an answer with evidence photos: the answer + one camera link per photo
          var at = x[0].search(/https?:\/\//), us = x[0].slice(at).match(/https?:\/\/[^\s|]+/g) || [];
          html += '<td class="t">' + esc(x[0].slice(0, at).trim()) + us.map(function (u, j) {
            return '<a class="ev" href="' + esc(u) + '" target="_blank" rel="noopener" title="Evidence ' + (j + 1) + '">📷</a>'; }).join("") + "</td>";
          return;
        }
        if (wd) {   // a set width: only the header wraps; the data stays on one line, cut at the width (full text on hover)
          html += '<td class="' + x[1] + rule(d.columns[i], v) + '"' + (d.columns[i].sep ? ' style="' + sep(d.columns[i]) + '"' : "") + '><div class="cw" style="width:' + wd + 'px" title="' + esc(x[0]) + '">' +
            (/^https?:\/\//i.test(x[0]) ? '<a href="' + esc(x[0]) + '" target="_blank" rel="noopener">Open</a>'
              : /^\\\\/.test(x[0]) ? '<a href="#" class="unc" data-path="' + esc(x[0]) + '">Copy path</a>' : esc(x[0])) + "</div></td>";
          return;
        }
        var ly = lays(d.columns[i], v);
        html += /^https?:\/\//i.test(x[0])   // a web link (e.g. the gondola photo): opens in a new tab
          ? '<td class="t"' + ly + '><a href="' + esc(x[0]) + '" target="_blank" rel="noopener">' + esc(d.columns[i].linklabel || "Open") + "</a></td>"   // linklabel: e.g. "View" (STAFF DRESS PROOF, 22-Dec-2026)
          : /^\\\\/.test(x[0])   // a \\share folder or file: a web page cannot open it, so the click copies the path for File Explorer
          ? '<td class="t"' + ly + '><a href="#" class="unc" data-path="' + esc(x[0]) + '" title="' + esc(x[0]) + '">Copy path</a></td>'
          : /^(\?sheet=|\/[a-z])/.test(x[0])   // another tab of this page, or another V2Pulse page
          ? '<td class="t"' + ly + '><a href="' + esc(x[0]) + '"' + (x[0].charAt(0) === "/" ? ' target="_blank" rel="noopener"' : "") + ">Open</a></td>"
          : '<td class="' + x[1] + rule(d.columns[i], v) + (d.columns[i].wrapall ? " rs-full" : "") + '"' + ly + '>' + esc(x[0]) + "</td>";   // wrapall: the whole text, on as many lines as it needs (FBCJ REASON, 30-Dec-2026)
      });
      html += "</tr>";
    });
    if (!d.rows.length) html += '<tr><td class="na" colspan="' + vis.length + '">No rows.</td></tr>';
    document.getElementById("wrap").innerHTML = html + "</tbody></table>";
    stickHead();
    freeze(vis);
    if (XL) stickTot();
    var nh = Object.keys(h).length, sa = document.getElementById("showall");
    sa.hidden = !nh;
    sa.textContent = "Show " + nh + " hidden column" + (nh > 1 ? "s" : "");
    if (window.__pulseColPick) window.__pulseColPick(d, h);
    document.getElementById("unfreeze").hidden = frz() < 0;
    var to = Math.min(d.offset + d.rows.length, d.total), n = Object.keys(flt()).length;
    document.getElementById("stat").textContent = d.sheet + (d.level ? " · " + d.level + " WISE" : "") + " · " + (d.total ? (d.offset + 1) + "–" + to + " of " + d.total.toLocaleString("en-IN") : "0") +
      " rows" + (n ? " · " + n + " column filter" + (n > 1 ? "s" : "") : "");
    document.getElementById("clear").hidden = !n;
    document.getElementById("prev").disabled = d.offset <= 0;
    document.getElementById("next").disabled = to >= d.total;
    d._url = last;   // the request drawn (sheet, search, column filters): the SCM master KPI cards ask for the same (rsmp/scm-master-kpi.js)
    document.dispatchEvent(new CustomEvent("pulse:rendered", { detail: d }));   // the drawn data: page add-ons (KPI cards) count the filtered rows
  }
  // TOTAL / SUB TOTAL rows at the top of the grid stay under the header while the rows scroll, like the header itself
  function stickTot() {
    var tb = document.querySelector("#wrap table"), th = tb && tb.querySelector("thead");
    if (!th) return;
    var top = th.getBoundingClientRect().height;
    Array.prototype.some.call(tb.querySelectorAll("tbody tr"), function (tr) {
      if (!tr.classList.contains("tot")) return true;
      tr.classList.add("stk");
      Array.prototype.forEach.call(tr.children, function (td) { td.style.top = top + "px"; });
      top += tr.getBoundingClientRect().height;
      return false;
    });
  }
  // Freeze panes: the shown columns up to the frozen one stick to the left while the table scrolls sideways
  function freeze(vis) {
    var fz = frz(), last = -1;
    vis.forEach(function (k, c) { if (k <= fz) last = c; });
    var tb = document.querySelector("#wrap table"), first = tb && tb.querySelector("tbody tr");
    if (!tb || last < 0 || !first || first.children.length < vis.length) return;
    var left = [], x = 0;
    for (var c = 0; c <= last; c++) { left.push(x); x += first.children[c].getBoundingClientRect().width; }
    Array.prototype.forEach.call(tb.querySelectorAll("tbody tr"), function (tr) {
      for (var c = 0; c <= last && c < tr.children.length; c++) {
        var td = tr.children[c];
        td.classList.add("frz"); td.style.left = left[c] + "px";
        if (c === last) td.classList.add("frzl");
      }
    });
    Array.prototype.forEach.call(tb.querySelectorAll("thead th"), function (th) {
      var c0 = +th.getAttribute("data-c"), c1 = +th.getAttribute("data-e");
      if (c1 <= last) { th.classList.add("frz"); th.style.left = left[c0] + "px"; if (c1 === last) th.classList.add("frzl"); }
    });
  }
  function load() {
    var url = "/" + encodeURIComponent(cur) + "?offset=" + offset + qparam() + fparam() + sparam() + dparam() + lparam();
    last = url;
    document.getElementById("stat").textContent = "Loading…";
    get(url).then(function (d) { if (url === last) render(d); }).catch(function (e) {
      document.getElementById("wrap").innerHTML = '<div class="err">' + esc(e.message) + "</div>";
    });
  }
  // a tab with sheets under it (spec "tabof" on them, "sub" = the label of each in this row; ROUTE MASTER: MXL / SXL, each with
  // SUMMARY | ALL ROUTES, 24-Dec-2026): a second row of tabs under the first, for the tab that is open
  function subRow(key) {
    var row = document.querySelector(".tabgrp.sub");
    var top = tabOf[key] || key, kids = Object.keys(tabOf).filter(function (k) { return tabOf[k] === top; });
    if (!row) return;
    if (!kids.length) { row.hidden = true; row.innerHTML = ""; return; }
    row.hidden = false;
    row.innerHTML = [top].concat(kids).map(function (k) {
      return '<button type="button" class="tab" data-k="' + esc(k) + '" aria-pressed="' + (k === key) + '">' + esc(subOf[k] || k) + "</button>";
    }).join("");
  }
  function pick(key) {
    closePop();
    cur = key; offset = 0;
    document.getElementById("export").hidden = !exportable[key];
    var p = new URLSearchParams(location.search); p.set("sheet", key);
    if (key !== fSheet) p.delete("f");   // the URL's filter belongs to the sheet it opened
    history.replaceState(null, "", location.pathname + "?" + p.toString());
    var bs = document.querySelectorAll(".tab[data-k]");
    for (var i = 0; i < bs.length; i++) bs[i].setAttribute("aria-pressed", String(bs[i].getAttribute("data-k") === (tabOf[key] || key)));
    subRow(key);
    var lr = document.querySelector(".tabgrp.lvl"); if (lr) lr.hidden = !levelable[key];
    var g = groupOf[key] || "", rowsEl = document.querySelectorAll(".tabgrp.det");
    for (var j = 0; j < rowsEl.length; j++) {
      var rg = rowsEl[j].getAttribute("data-g") || "";
      // a role's sheet: only that role's Detailed row; the combined ALL one liners (zone / reg / cluster / ST WISE) have no detail
      // sheets of their own, so none; a pack without groups (SOP): all of them
      rowsEl[j].hidden = g === "ALL" || (g !== "" && rg !== g);
    }
    tell();
    load();
  }

  // ---- Excel-style column filter popup
  var pop = null;
  function closePop() { if (pop) { pop.remove(); pop = null; } }
  function openPop(btn) {
    closePop();
    var col = Number(btn.getAttribute("data-col")), c = data.columns[col], sel = flt()[col];
    pop = document.createElement("div");
    pop.className = "fpop";
    pop.setAttribute("role", "dialog");
    pop.setAttribute("aria-label", "Filter " + c.name);
    var o = sorts[cur], fz = frz();
    pop.innerHTML = '<div class="fh">' + esc(c.name) + '</div>' +
      '<button type="button" class="fm" data-a="a"' + (o && o[0] === col && o[1] === "a" ? ' aria-pressed="true"' : "") + '>↑ Sort A to Z</button>' +
      '<button type="button" class="fm" data-a="d"' + (o && o[0] === col && o[1] === "d" ? ' aria-pressed="true"' : "") + '>↓ Sort Z to A</button>' +
      (o ? '<button type="button" class="fm" data-a="ns">Clear sort</button>' : "") +
      '<button type="button" class="fm" data-a="fz">' + (fz === col ? "Unfreeze columns" : "Freeze up to this column") + "</button>" +
      '<button type="button" class="fm fmsep" data-a="hide">Hide this column</button><input type="search" class="fs" placeholder="Search" aria-label="Search values">' +
      '<label class="fa"><input type="checkbox" class="fall"> (Select all)</label><div class="fl"><div class="na">Loading…</div></div>' +
      '<div class="fbt"><button type="button" class="fclr">Clear filter</button><span class="sp"></span>' +
      '<button type="button" class="fcan">Cancel</button><button type="button" class="fok">OK</button></div>';
    document.body.appendChild(pop);
    var r = btn.getBoundingClientRect(), w = 280;
    pop.style.left = Math.max(8, Math.min(r.left, window.innerWidth - w - 8)) + "px";
    pop.style.top = Math.max(8, Math.min(r.bottom + 4, window.innerHeight - 520)) + "px";
    var others = {}, f = flt();
    Object.keys(f).forEach(function (k) { if (Number(k) !== col) others[k] = f[k]; });
    var url = "/" + encodeURIComponent(cur) + "/values?col=" + col + qparam() + dparam() +
      (Object.keys(others).length ? "&f=" + encodeURIComponent(JSON.stringify(others)) : "");
    var me = pop, capped = false, seq = 0, timer = null;
    // the list; when the column has more than the server lists (2000), the search box asks the server again with &vs=
    // so every value can be found, not only the first 2000 (2026-12-11 user: EMP-CD search)
    function fill(vs) {
      var n = ++seq;
      get(url + (vs ? "&vs=" + encodeURIComponent(vs) : "")).then(function (res) {
        if (pop !== me || n !== seq) return;
        var chosen = sel ? new Set(sel) : null;
        if (!vs) capped = !!res.more;
        var html = res.values.map(function (v) {
          var label = v[0] === "" ? "(Blanks)" : fmt(v[0], c.fmt, c.name, c)[0];
          return '<label class="fv"><input type="checkbox" value="' + esc(v[0]) + '"' + (!chosen || chosen.has(v[0]) ? " checked" : "") + "> <span>" +
            esc(label) + '</span><em>' + v[1].toLocaleString("en-IN") + "</em></label>";
        }).join("");
        if (res.more) html += '<div class="na">Only the first ' + res.values.length + " values are listed; search to narrow.</div>";
        pop.querySelector(".fl").innerHTML = html || '<div class="na">No values.</div>';
        filterShown();
        if (!vs) pop.querySelector(".fs").focus();
      }).catch(function (e) { if (pop === me && n === seq) pop.querySelector(".fl").innerHTML = '<div class="err">' + esc(e.message) + "</div>"; });
    }
    fill("");

    function boxes(visibleOnly) {
      return Array.prototype.filter.call(pop.querySelectorAll(".fv"), function (l) { return !visibleOnly || !l.hidden; })
        .map(function (l) { return l.querySelector("input"); });
    }
    function syncAll() {
      var b = boxes(true), all = pop.querySelector(".fall");
      all.checked = b.length > 0 && b.every(function (x) { return x.checked; });
      all.indeterminate = !all.checked && b.some(function (x) { return x.checked; });
    }
    function filterShown() {
      var t = pop.querySelector(".fs").value.trim().toLowerCase();
      Array.prototype.forEach.call(pop.querySelectorAll(".fv"), function (l) { l.hidden = t && l.querySelector("span").textContent.toLowerCase().indexOf(t) < 0; });
      syncAll();
    }
    pop.querySelector(".fs").addEventListener("input", function () {
      filterShown();
      if (!capped) return;
      var t = this.value.trim();
      clearTimeout(timer);
      timer = setTimeout(function () { if (pop === me) fill(t); }, 300);
    });
    pop.querySelector(".fall").addEventListener("change", function () { var on = this.checked; boxes(true).forEach(function (x) { x.checked = on; }); });
    pop.querySelector(".fl").addEventListener("change", syncAll);
    pop.querySelector(".fcan").addEventListener("click", closePop);
    pop.querySelector(".fclr").addEventListener("click", function () { delete flt()[col]; closePop(); offset = 0; load(); });
    pop.querySelector(".fok").addEventListener("click", function () {
      var all = boxes(false), searching = pop.querySelector(".fs").value.trim();
      // with a search typed, as in Excel: only the ticked values that are shown
      var vals = all.filter(function (x) { return x.checked && (!searching || !x.parentNode.hidden); }).map(function (x) { return x.value; });
      if (!searching && vals.length === all.length) delete flt()[col]; else flt()[col] = vals;
      closePop(); offset = 0; load();
    });
    Array.prototype.forEach.call(pop.querySelectorAll(".fm"), function (b) {
      b.addEventListener("click", function () {
        var a = b.getAttribute("data-a");
        if (a === "a" || a === "d") { sorts[cur] = [col, a]; offset = 0; }
        else if (a === "ns") { delete sorts[cur]; offset = 0; }
        else if (a === "fz") freezes[cur] = frz() === col ? -1 : col;
        else if (a === "hide") hid()[col] = 1;
        closePop();
        if (a === "fz" || a === "hide") render(data); else load();
      });
    });
    pop.addEventListener("keydown", function (e) { if (e.key === "Escape") closePop(); if (e.key === "Enter" && e.target.classList.contains("fs")) pop.querySelector(".fok").click(); });
  }
  // a \\share path cell: copy the path (paste it in File Explorer's address bar)
  function copied(a, ok) {
    var t = a.textContent;
    a.textContent = ok ? "Copied ✓" : "Select & copy";
    setTimeout(function () { a.textContent = t; }, 1600);
  }
  document.addEventListener("click", function (e) {
    var u = e.target.closest && e.target.closest("a.unc");
    if (!u) return;
    e.preventDefault();
    var p = u.getAttribute("data-path");
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(p).then(function () { copied(u, true); }, function () { prompt("Copy this path and paste it in File Explorer:", p); });
    else prompt("Copy this path and paste it in File Explorer:", p);
  });
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest(".fb");
    if (b) { e.stopPropagation(); if (pop && pop._col === b.getAttribute("data-col")) { closePop(); return; } openPop(b); if (pop) pop._col = b.getAttribute("data-col"); return; }
    if (pop && !pop.contains(e.target)) closePop();
  });
  document.getElementById("wrap").addEventListener("scroll", closePop);
  window.addEventListener("resize", closePop);

  // the sort / freeze / hide buttons and styles are added here so the SOP, Yes-No and GND pages stay identical
  (function () {
    document.getElementById("clear").insertAdjacentHTML("afterend",
      '<button type="button" id="unfreeze" hidden>Unfreeze columns</button><button type="button" id="showall" hidden></button>' +
      '<button type="button" id="export" hidden title="Download this sheet as CSV (Excel), with the search, filters and sort applied">⬇ Export</button>');
    var st = document.createElement("style");
    st.textContent = "td.frz,th.frz{position:sticky;z-index:1;background:var(--surface)}thead th.frz{z-index:3;background:var(--head)}" +
      "td.xgood{background:#C6EFCE!important;color:#006100!important}td.xwarn{background:#FFEB9C!important;color:#9C6500!important}" +
      "td.xbad{background:#FFC7CE!important;color:#9C0006!important}" +
      "tr.stk td{position:sticky;z-index:2}tr.stk td.frz{z-index:3}tr.tot td.frz{background:var(--tot)}tbody tr:hover td.frz{background:var(--surface-2)}.frzl{box-shadow:2px 0 0 var(--muted)}" +
      ".fpop .fm{display:block;width:100%;text-align:left;border:0;background:none;color:var(--fg);font:inherit;padding:5px 6px;border-radius:4px;cursor:pointer}" +
      ".fpop .fm:hover{background:var(--surface-2)}.fpop .fm[aria-pressed=true]{color:var(--brand);font-weight:700}" +
      ".fpop .fmsep{border-bottom:1px solid var(--line);border-radius:0;margin-bottom:6px}" +
      "td.rmkc{min-width:460px!important;max-width:680px;white-space:normal!important;line-height:1.35}";
    document.head.appendChild(st);
    document.getElementById("unfreeze").addEventListener("click", function () { freezes[cur] = -1; render(data); });
    document.getElementById("showall").addEventListener("click", function () { hides[cur] = {}; render(data); });
    // "Columns" picker (2026-11-26, pages whose body has data-colpick: T-code master, Maker-Checker): a tick per column to show / hide it,
    // Show all / Hide all; the same hidden set as each column's ▾ "Hide this column"
    if (document.body.hasAttribute("data-colpick")) {
      document.getElementById("export").insertAdjacentHTML("afterend",
        '<button type="button" id="colpick" aria-expanded="false" title="Show or hide columns">Columns ▾</button>');
      var cp = document.createElement("div");
      cp.className = "fpop"; cp.id = "colpop"; cp.hidden = true; cp.setAttribute("role", "dialog"); cp.setAttribute("aria-label", "Show or hide columns");
      cp.innerHTML = '<div class="fh">Columns</div><div class="fbt" style="border:0;padding:0 0 6px"><button type="button" data-a="all">Show all</button>' +
        '<button type="button" data-a="none">Hide all but first</button><button type="button" data-a="def" hidden>Default view</button></div><div class="fl"></div>';
      document.body.appendChild(cp);
      var cb = document.getElementById("colpick");
      var fill = function () {
        if (!data) return;
        var h = hid();
        // a sheet with a default view (spec "xhide", e.g. the SCM masters' DEFAULT_VIEW): a button back to it
        cp.querySelector('[data-a="def"]').hidden = !data.columns.some(function (c) { return c.xhide; });
        cp.querySelector(".fl").innerHTML = data.columns.map(function (c, i) {
          return '<label class="fv"><input type="checkbox" data-i="' + i + '"' + (h[i] ? "" : " checked") + "><span>" + esc(String(c.name).replace(/\n/g, " ")) + "</span></label>";
        }).join("");
      };
      window.__pulseColPick = function (d, h) {
        var n = Object.keys(h).length;
        cb.textContent = "Columns" + (n ? " (" + n + " hidden)" : "") + " ▾";
        if (!cp.hidden) fill();
      };
      cb.addEventListener("click", function (e) {
        e.stopPropagation();
        cp.hidden = !cp.hidden; cb.setAttribute("aria-expanded", String(!cp.hidden));
        if (cp.hidden) return;
        fill();
        var r = cb.getBoundingClientRect();
        cp.style.top = (r.bottom + 4) + "px"; cp.style.left = Math.max(8, Math.min(r.left, window.innerWidth - 290)) + "px";
      });
      cp.addEventListener("click", function (e) {
        e.stopPropagation();
        var a = e.target.getAttribute && e.target.getAttribute("data-a");
        if (!a || !data) return;
        hides[cur] = {};
        if (a === "none") data.columns.forEach(function (c, i) { if (i) hides[cur][i] = 1; });
        if (a === "def") data.columns.forEach(function (c, i) { if (c.xhide) hides[cur][i] = 1; });
        render(data);
      });
      cp.addEventListener("change", function (e) {
        var i = e.target.getAttribute && e.target.getAttribute("data-i");
        if (i == null || !data) return;
        if (e.target.checked) delete hid()[i]; else hid()[i] = 1;
        render(data);
      });
      document.addEventListener("click", function () { if (!cp.hidden) { cp.hidden = true; cb.setAttribute("aria-expanded", "false"); } });
    }
    // Export (sheets whose spec allows it): the server builds the CSV with the same search / filters / sort / report date
    document.getElementById("export").addEventListener("click", function () {
      if (XL && expBook) {   // the whole report as one .xlsx (every sheet, each as left on the page: filters, sort, hidden / folded columns, widths)
        var st = {};
        Object.keys(exportable).forEach(function (k) {
          var o = sorts[k], f = filters[k] || {}, x = xl(k);
          st[k] = { f: Object.keys(f).length ? f : null, sort: o ? o[0] + ":" + o[1] : "", h: Object.keys(hides[k] || {}).map(Number), w: x.w, g: x.g, ug: x.ug, rm: Object.keys(x.rm),
                    fz: k in freezes ? freezes[k] : -1 };
        });
        location.href = API + "/export-book?x=1" + qparam() + dparam() + (lvl ? "&lvl=" + lvl : "") + "&st=" + encodeURIComponent(JSON.stringify(st));
        return;
      }
      location.href = API + "/" + encodeURIComponent(cur) + "/export?x=1" + qparam() + fparam() + sparam() + dparam() + lparam();
    });
    if (XL) {
      var xst = document.createElement("style");
      xst.textContent = "thead th .rz{position:absolute;top:0;right:-3px;bottom:0;width:7px;cursor:col-resize;z-index:4}" +
        "thead th .rz:hover,body.rzing thead th .rz{background:rgba(64,128,255,.35)}body.rzing{cursor:col-resize;user-select:none}" +
        "thead th .gw{width:0;min-width:100%;overflow:hidden;text-overflow:ellipsis}td .cw{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}td .cw a{white-space:nowrap}" +
        "thead tr.olr th.olc{height:22px;padding:0 2px;background:var(--surface);border-right:0;border-bottom:1px solid var(--line);text-align:left;vertical-align:middle}" +
        "thead th.olc .obar{position:absolute;left:0;right:0;top:10px;border-top:2px solid #7f7f7f;pointer-events:none}" +
        "thead th.olc .obar.end{right:6px;height:7px;border-right:2px solid #7f7f7f}" +
        "thead th.olc .obs,thead th.olc .oll{position:relative;z-index:1;display:inline-flex;gap:3px;vertical-align:middle}" +
        ".olb,.olv{width:16px;height:16px;padding:0;border:1px solid #7f7f7f;border-radius:2px;background:#fff;color:#000;font:700 12px/13px Calibri,Arial,sans-serif;cursor:pointer}" +
        ".olv{background:#f0f0f0;font-weight:400}.olb:hover,.olv:hover{background:#dce6f4;border-color:#2b579a}" +
        ".xgl{display:block;margin:4px 2px;font-size:12.5px}.xgl select{display:block;width:100%;margin-top:2px;font:inherit;padding:4px;border:1px solid var(--line);border-radius:5px;background:var(--surface);color:var(--fg)}" +
        ".xgs{max-height:240px;overflow:auto}.xg{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:3px 2px;font-size:12.5px;border-bottom:1px solid var(--line)}" +
        ".xg span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.xg em{color:var(--muted);font-style:normal}.xg button{flex:none}" +
        ".xgmsg{margin:0 2px 8px;font-size:12.5px;color:var(--brand)}";
      document.head.appendChild(xst);
      document.getElementById("export").insertAdjacentHTML("beforebegin",
        '<button type="button" id="xlfold" hidden title="Show or hide every grouped column (as the Excel 1 / 2 buttons)">Show grouped columns</button>' +
        '<button type="button" id="xlreset" hidden title="Back to the automatic column widths">Reset widths</button>' +
        '<button type="button" id="xlgrp" aria-expanded="false" title="Group or ungroup columns (as Excel Data > Group / Ungroup)">Group columns ▾</button>');
      var gp = document.createElement("div");
      gp.className = "fpop"; gp.id = "xlgpop"; gp.hidden = true; gp.setAttribute("role", "dialog"); gp.setAttribute("aria-label", "Group or ungroup columns");
      gp.style.width = "360px";
      document.body.appendChild(gp);
      var gb = document.getElementById("xlgrp");
      var gfill = function (msg) {
        if (!data) return;
        var cols = data.columns, gs = xlOl(cols), opts = cols.map(function (c, i) { return '<option value="' + i + '">' + esc(colLabel(c, i)) + "</option>"; }).join("");
        var list = Object.keys(gs).sort(function (a, b) { return gs[a].cols[0] - gs[b].cols[0]; }).map(function (k) {
          var g = gs[k], a = g.cols[0], z = g.cols[g.cols.length - 1];
          return '<div class="xg"><span title="' + esc(g.cols.map(function (i) { return colLabel(cols[i], i); }).join("\n")) + '">' + esc(colLetter(a) + (z !== a ? ":" + colLetter(z) : "")) + " · " +
            esc(String(cols[a].name).replace(/\s+/g, " ").trim()) + (z !== a ? " … " + esc(String(cols[z].name).replace(/\s+/g, " ").trim()) : "") +
            (g.user ? "" : ' <em>(Excel)</em>') + '</span><button type="button" data-ug="' + esc(k) + '">Ungroup</button></div>';
        }).join("") || '<div class="xg"><em>No column groups.</em></div>';
        gp.innerHTML = '<div class="fh">Group columns (as Excel Data &gt; Group)</div>' +
          '<label class="xgl">From <select id="xgfrom">' + opts + '</select></label><label class="xgl">To <select id="xgto">' + opts + "</select></label>" +
          '<div class="fbt" style="border:0;padding:4px 0 8px"><button type="button" id="xgdo">Group</button>' +
          '<button type="button" id="xgreset" title="Remove your own groups and bring back the Excel\'s">Reset to Excel groups</button></div>' +
          (msg ? '<div class="xgmsg">' + esc(msg) + "</div>" : "") + '<div class="fh">Groups on this sheet</div><div class="xgs">' + list + "</div>";
      };
      gb.addEventListener("click", function (e) {
        e.stopPropagation();
        gp.hidden = !gp.hidden; gb.setAttribute("aria-expanded", String(!gp.hidden));
        if (gp.hidden) return;
        gfill("");
        var r = gb.getBoundingClientRect();
        gp.style.top = (r.bottom + 4) + "px"; gp.style.left = Math.max(8, Math.min(r.left, window.innerWidth - 370)) + "px";
      });
      gp.addEventListener("click", function (e) {
        e.stopPropagation();
        var t = e.target, st = xl();
        if (!data || !t.closest) return;
        if (t.id === "xgdo") {
          var a = +document.getElementById("xgfrom").value, z = +document.getElementById("xgto").value, gs = xlOl(data.columns);
          if (z < a) { var x = a; a = z; z = x; }
          var hit = Object.keys(gs).filter(function (k) { return gs[k].cols.some(function (i) { return i >= a && i <= z; }); });
          if (hit.length) { gfill("These columns are already in a group. Ungroup it first, then group again."); return; }
          if (a === 0) { gfill("The first column cannot be grouped: the + / − sits on the column after a group."); return; }
          var n = 1;
          st.ug.forEach(function (u) { n = Math.max(n, +String(u[0]).slice(1) + 1); });
          st.ug.push(["u" + n, a, z]);
          xlSave(); render(data); gfill("Grouped " + colLetter(a) + (z !== a ? ":" + colLetter(z) : "") + ". Use its − above the header to hide it.");
          return;
        }
        if (t.id === "xgreset") { st.ug = []; st.rm = {}; st.g = {}; xlSave(); render(data); gfill("Back to the Excel's groups."); return; }
        var k = t.getAttribute && t.getAttribute("data-ug");
        if (k) {
          if (k.charAt(0) === "u") st.ug = st.ug.filter(function (u) { return u[0] !== k; }); else st.rm[k] = 1;
          delete st.g[k];
          xlSave(); render(data); gfill("Ungrouped.");
        }
      });
      gp.addEventListener("change", function (e) { e.stopPropagation(); });
      document.addEventListener("click", function () { if (!gp.hidden) { gp.hidden = true; gb.setAttribute("aria-expanded", "false"); } });
      var xbar = function () {
        if (!data || data.key !== cur) return;
        var gs = xlOl(data.columns), ks = Object.keys(gs), anyF = ks.some(function (k) { return gs[k].folded; });
        var fb = document.getElementById("xlfold");
        fb.hidden = !ks.length;
        fb.textContent = anyF ? "+ Show grouped columns" : "− Hide grouped columns";
        document.getElementById("xlreset").hidden = !Object.keys(xl().w).length;
        document.getElementById("export").title = expBook ? "Download the whole report (every sheet) as Excel, in this layout and colours, with each sheet's filters and sort"
          : "Download this sheet as CSV (Excel), with the search, filters and sort applied";
      };
      var foldAll = function (on) {
        if (!data) return;
        var st = xl(), gs = xlOl(data.columns);
        st.g = {};
        Object.keys(gs).forEach(function (k) { st.g[k] = on ? 1 : 0; });
        xlSave(); render(data);
      };
      document.addEventListener("pulse:rendered", xbar);
      document.getElementById("xlfold").addEventListener("click", function () {
        if (!data) return;
        var gs = xlOl(data.columns);
        foldAll(!Object.keys(gs).some(function (k) { return gs[k].folded; }));
      });
      document.getElementById("xlreset").addEventListener("click", function () { xl().w = {}; xlSave(); if (data) render(data); });
      document.addEventListener("click", function (e) {
        var b = e.target.closest && e.target.closest(".olb, .olv");
        if (!b || !data) return;
        e.stopPropagation();
        if (b.classList.contains("olv")) { foldAll(b.getAttribute("data-l") === "1"); return; }
        var k = b.getAttribute("data-ol"), gs = xlOl(data.columns);
        if (!gs[k]) return;
        xl().g[k] = gs[k].folded ? 0 : 1;
        xlSave(); render(data);
      }, true);
      // drag a header's right edge: the width follows the mouse (redrawn once per frame), kept when the button is let go
      var drag = null, raf = 0;
      document.addEventListener("mousedown", function (e) {
        var r = e.target.closest && e.target.closest(".rz");
        if (!r || !data) return;
        e.preventDefault(); e.stopPropagation();
        var k = +r.getAttribute("data-col"), hd = r.parentNode.querySelector(".hd");
        drag = { k: k, x: e.clientX, w: xl().w[k] || Math.round((hd || r.parentNode).getBoundingClientRect().width) };
        document.body.classList.add("rzing");
      });
      document.addEventListener("mousemove", function (e) {
        if (!drag) return;
        xl().w[drag.k] = Math.max(24, Math.round(drag.w + e.clientX - drag.x));
        if (!raf) raf = requestAnimationFrame(function () { raf = 0; if (data) render(data); });
      });
      document.addEventListener("mouseup", function () {
        if (!drag) return;
        drag = null; document.body.classList.remove("rzing"); xlSave();
      });
      document.addEventListener("dblclick", function (e) {
        var r = e.target.closest && e.target.closest(".rz");
        if (!r || !data) return;
        delete xl().w[+r.getAttribute("data-col")]; xlSave(); render(data);
      });
    }
  })();
  function showMeta(meta) {
    var rp = meta.report || {};
    document.getElementById("src").innerHTML = (rp.title ? esc(rp.title) + " · " : "") + esc(meta.source) + " · loaded " + esc(meta.loaded_at) +
      ' · <a href="/reports?tree=' + esc(back[0] === "central" || back[0].indexOf(":") >= 0 ? back[0] : "dept:" + back[0]) + '">Back to ' + esc(back[1]) + "</a>";
    if (rp.td) {   // the Excel's title row: what TD and MTD mean in the one liner sheets
      var asof = document.getElementById("asof");
      asof.innerHTML = "<b>Report date</b> TD = " + esc(rp.td) + (rp.day ? " (" + esc(rp.day) + ")" : "") +
        (rp.mtd_from ? " · MTD = " + esc(rp.mtd_from) + " to " + esc(rp.td) + " (" + esc(rp.mtd_days) + " days)" : "");
      asof.hidden = false;
    }
  }
  // the report date picker, after the search box: packs built in Snowflake keep a dated copy of every day's report
  function datePicker(meta) {
    if (!meta.dates || !meta.dates.length) return;
    var st = document.createElement("style");
    st.textContent = ".rdate{display:inline-flex;align-items:center;gap:6px;margin-left:8px;font-size:13px;color:var(--muted)}" +
      ".rdate input{font:inherit;padding:5px 8px;border:1px solid var(--line);border-radius:6px;background:var(--surface);color:var(--fg);color-scheme:light dark}" +
      ".rdate button{font:inherit;padding:5px 8px;border:1px solid var(--line);border-radius:6px;background:var(--surface);color:var(--fg);cursor:pointer}";
    document.head.appendChild(st);
    var latest = meta.dates[0], oldest = meta.dates[meta.dates.length - 1];
    document.getElementById("q").insertAdjacentHTML("afterend", '<label class="rdate">Report date <input type="date" id="rdate" min="' + esc(oldest) +
      '" max="' + esc(latest) + '" value="' + esc(rdate || latest) + '"></label><button type="button" id="rlatest" class="rdate"' +
      (rdate ? "" : " hidden") + ">Latest</button>");
    var inp = document.getElementById("rdate"), btn = document.getElementById("rlatest");
    function go(v) {
      if (v && meta.dates.indexOf(v) < 0) {
        document.getElementById("wrap").innerHTML = '<div class="err">No report for ' + esc(v) + ". Reports are kept from " + esc(oldest) + " to " + esc(latest) + ".</div>";
        return;
      }
      rdate = v === latest ? "" : v;
      inp.value = v || latest;
      btn.hidden = !rdate;
      var p = new URLSearchParams(location.search);
      if (rdate) p.set("date", rdate); else p.delete("date");
      history.replaceState(null, "", location.pathname + "?" + p.toString());
      if (f0prev) {   // a pack that opens filtered to its report date (DAY-WISE RXL): the date filter follows the picked date
        get("?d=" + encodeURIComponent(rdate)).then(function (m) { showMeta(m); applyF0(m); }).catch(function () {})
          .then(function () { closePop(); offset = 0; tell(); load(); });
        return;
      }
      get("?d=" + encodeURIComponent(rdate)).then(showMeta).catch(function () {});
      closePop(); offset = 0; tell(); load();
    }
    inp.addEventListener("change", function () { if (inp.value) go(inp.value); });
    btn.addEventListener("click", function () { go(""); });
  }
  // "f0" in the sheet list = filters a sheet opens with (DAY-WISE RXL: DATE = the report date, as the workbook is saved); kept
  // while the user has not changed them, replaced when another report date is picked
  var f0prev = null;
  function applyF0(m) {
    if (!m.f0) return;
    Object.keys(m.f0).forEach(function (k) {
      if (!filters[k] || !Object.keys(filters[k]).length || (f0prev && JSON.stringify(filters[k]) === JSON.stringify(f0prev[k] || {})))
        filters[k] = JSON.parse(JSON.stringify(m.f0[k]));
    });
    f0prev = m.f0;
  }
  // "upload" in the sheet list (DAY-WISE RXL, mis.admin): Upload workbook = POST <api>/upload?check=1 (what would load), confirm, POST
  function uploader(meta) {
    if (!meta.upload) return;
    var bar = document.getElementById("clear");
    bar.insertAdjacentHTML("afterend", '<button type="button" id="upl">Upload workbook</button><input type="file" id="uplf" hidden accept="' +
      esc(meta.accept || ".xlsb,.xlsx") + '">');
    var btn = document.getElementById("upl"), inp = document.getElementById("uplf"), st = document.getElementById("stat");
    function csrf() { var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/); return m ? decodeURIComponent(m[1]) : ""; }
    function post(f, check) {
      var fd = new FormData(); fd.append("file", f);
      return fetch(API + "/upload?check=" + (check ? 1 : 0), { method: "POST", body: fd, credentials: "same-origin",
        headers: { Accept: "application/json", "X-CSRF-Token": csrf() } }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok) throw new Error(j.detail || "Upload failed (" + r.status + ")."); return j; });
      });
    }
    btn.addEventListener("click", function () { inp.value = ""; inp.click(); });
    inp.addEventListener("change", function () {
      var f = inp.files && inp.files[0];
      if (!f) return;
      btn.disabled = true; st.textContent = "Reading " + f.name + "…";
      post(f, true).then(function (c) {
        var lines = Object.keys(c.rows).map(function (k) { return "  " + k + ": " + c.rows[k].toLocaleString("en-IN") + " rows"; }).join("\n");
        var msg = "Load " + c.file + " as the report of " + c.as_of + "?\n\n" + lines + "\n\n" +
          (c.exists ? "A report of " + c.as_of + " is already loaded: it will be REPLACED by this file." : "This adds a new report date.") +
          (c.latest && c.as_of < c.latest ? "\nThe latest report stays " + c.latest + "." : "");
        if (!window.confirm(msg)) { st.textContent = "Upload cancelled."; btn.disabled = false; return; }
        st.textContent = "Loading " + f.name + "…";
        return post(f, false).then(function (r) {
          st.textContent = r.message + " Reloading…";
          setTimeout(function () { location.reload(); }, 800);
        });
      }).catch(function (e) { st.textContent = e.message; btn.disabled = false; });
    });
  }
  get((rdate ? "?d=" + encodeURIComponent(rdate) : "?") + (window.PULSE_XPARAM ? window.PULSE_XPARAM() : "")).then(function (meta) {   // the page's own filter too (EBIDTA: the period in the title)
    showMeta(meta);
    datePicker(meta);
    uploader(meta);
    var html = "";
    // one row of tabs for the one liners, then one row of detail tabs per group (SM / ASM / FM / LOBM in the Yes-No pack)
    var rows = meta.sheets.some(function (s) { return s.kind === "one"; }) ? [["one", "", "One liner"]] : [];
    meta.sheets.forEach(function (s) {
      if (s.kind === "detail" && !rows.some(function (r) { return r[0] === "detail" && r[1] === (s.group || ""); }))
        rows.push(["detail", s.group || "", "Detailed" + (s.group && s.group !== "ALL" ? " · " + s.group : "")]);
    });
    rows.forEach(function (k) {
      html += '<div class="tabgrp ' + (k[0] === "one" ? "one" : "det") + '" data-g="' + esc(k[0] === "one" ? "" : k[1]) + '"><b>' + esc(k[2]) + "</b>";
      // a sheet with "tabof" has no tab of its own: its parent tab's links open it, that tab stays pressed (route master ALL ROUTES)
      meta.sheets.filter(function (s) { return s.kind === k[0] && !s.tabof && (k[0] === "one" || (s.group || "") === k[1]); }).forEach(function (s) {
        html += '<button type="button" class="tab" data-k="' + esc(s.key) + '" aria-pressed="false">' + esc(s.sheet) + "</button>";
      });
      html += "</div>";
    });
    expBook = !!meta.xlsx;
    if (meta.sheets.some(function (s) { return s.tabof; })) html += '<div class="tabgrp sub" hidden></div>';   // subRow() fills it
    meta.sheets.forEach(function (s) { groupOf[s.key] = s.group || ""; if (s.tabof) tabOf[s.key] = s.tabof; if (s.sub) subOf[s.key] = s.sub; if (s.export) exportable[s.key] = 1; if (s.levels) levelable[s.key] = 1; if (s.click) clickOf[s.key] = s.click; if (s.qhdr) qhdrOf[s.key] = s.qhdr; });
    if (Object.keys(levelable).length) html += '<div class="tabgrp lvl" hidden><b>View</b>' + LVLS.map(function (v) {
      return '<button type="button" class="tab" data-l="' + v + '" aria-pressed="' + (v === lvl) + '">' + (v ? v + " WISE" : "STORE WISE") + "</button>";
    }).join("") + "</div>";
    var tabs = document.getElementById("tabs");
    if (MODS.length) html += '<div class="tabgrp mods"><b>Manpower</b>' + [""].concat(MODS).map(function (m) {
      return '<button type="button" class="tab" data-m="' + esc(m) + '" aria-pressed="' + (m === mod) + '">' + esc(m || "ALL") + "</button>";
    }).join("") + "</div>";
    tabs.innerHTML = html;
    var olTab = document.body.getAttribute("data-ol-tab");   // 30-Dec-2026: the page's one-liner dashboard, in a Dashboard | Table switch above (CO / FA STK REPORT)
    if (olTab) document.querySelector("main").insertAdjacentHTML("afterbegin", '<div><nav class="dt-sw" aria-label="View"><a href="' + esc(olTab) +
      '">Dashboard</a><a href="' + esc(location.pathname + location.search) + '" aria-current="page">Table</a></nav></div>');
    tabs.addEventListener("click", function (e) {
      var m = e.target.closest(".tab[data-m]");
      if (m) {
        mod = m.getAttribute("data-m"); document.body.setAttribute("data-mod", mod);
        Array.prototype.forEach.call(tabs.querySelectorAll(".tab[data-m]"), function (b) { b.setAttribute("aria-pressed", String(b === m)); });
        var p = new URLSearchParams(location.search); if (mod) p.set("mod", mod); else p.delete("mod");
        history.replaceState(null, "", location.pathname + "?" + p.toString());
        closePop(); if (data) render(data);
        document.dispatchEvent(new CustomEvent("pulse:mod", { detail: { mod: mod } }));
        return;
      }
      var l = e.target.closest(".tab[data-l]");
      if (l) {
        lvl = l.getAttribute("data-l");
        Array.prototype.forEach.call(tabs.querySelectorAll(".tab[data-l]"), function (b) { b.setAttribute("aria-pressed", String(b === l)); });
        var q = new URLSearchParams(location.search); if (lvl) q.set("lvl", lvl); else q.delete("lvl");
        history.replaceState(null, "", location.pathname + "?" + q.toString());
        closePop(); offset = 0; load();
        return;
      }
      var b = e.target.closest(".tab[data-k]"); if (b) pick(b.getAttribute("data-k"));
    });
    var want = params.get("sheet");
    try {   // ?f={"<column index>": [values]} = start that sheet filtered (HL links, row clicks)
      var pf = params.get("f") ? JSON.parse(params.get("f")) : null;
      if (pf && want) {
        var fo = {};
        Object.keys(pf).forEach(function (k) { if (Array.isArray(pf[k])) fo[k] = pf[k].map(function (v) { return v == null ? "" : String(v); }); });
        filters[want] = fo;
      }
    } catch (x) {}
    if (!(params.get("f") && want)) applyF0(meta);
    var first = meta.sheets.some(function (s) { return s.key === want; }) ? want : meta.start || meta.sheets[0].key;
    return hierInit(meta).then(function () { cur = first; var nk = hierHide(); pick(nk || first); });
  }).catch(function (e) { document.getElementById("wrap").innerHTML = '<div class="err">' + esc(e.message) + "</div>"; });
  document.getElementById("q").addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(function () { offset = 0; load(); }, 350); });
  document.getElementById("wrap").addEventListener("click", function (e) {
    var a = e.target.closest("a.inl");
    if (a) { e.preventDefault(); goSheet(a.getAttribute("data-q")); return; }
    if (e.target.closest("a,button,input,th")) return;
    var tr = e.target.closest("tr.clk"), td = e.target.closest("td");
    if (!tr || !td || !data || !data.__rows) return;
    var row = data.__rows[+tr.getAttribute("data-ri")], col = data.__vis[Array.prototype.indexOf.call(tr.children, td)];
    var cf = clickOf[cur] || {}, c = (cf.cols && cf.cols[col]) || cf.row;
    if (!row || !c) return;
    var ok = Object.keys(c.when || {}).every(function (k) { return String(row[+k] == null ? "" : row[+k]) === c.when[k]; });
    if (!ok) return;
    // map: target col <- a source col, or a list of source cols / "text {col}" templates (any of them); set: fixed value(s)
    var cell = function (j) { return row[j] == null ? "" : String(row[j]); };
    var val = function (m) { return typeof m === "number" ? cell(m) : String(m).replace(/\{(\d+)\}/g, function (_, j) { return cell(+j); }); };
    var f = {};
    Object.keys(c.map || {}).forEach(function (k) { f[k] = (Array.isArray(c.map[k]) ? c.map[k] : [c.map[k]]).map(val); });
    Object.keys(c.set || {}).forEach(function (k) { f[k] = Array.isArray(c.set[k]) ? c.set[k].map(String) : [String(c.set[k])]; });
    goSheet("sheet=" + encodeURIComponent(c.sheet) + "&f=" + encodeURIComponent(JSON.stringify(f)));
  });
  document.getElementById("clear").addEventListener("click", function () { filters[cur] = {}; offset = 0; load(); });
  // 30-Dec-2026: a KPI card's value list (rsmp/scm-master-kpi.js) sets a column's filter, as its ▾ list does; no values = filter off
  document.addEventListener("pulse:filter", function (e) {
    var x = e.detail || {};
    if (x.all && data && data.key === cur) {   // 31-Dec-2026: the Filter panel (rsmp/rs-filter.js) sets every column at once
      filters[cur] = {}; Object.keys(x.all).forEach(function (k) { if (data.columns[k] && x.all[k].length) filters[cur][k] = x.all[k].map(String); });
      closePop(); offset = 0; load(); return;
    }
    if (!data || data.key !== cur || !data.columns[x.col]) return;
    if (x.values && x.values.length) flt()[x.col] = x.values.map(String); else delete flt()[x.col];
    closePop(); offset = 0; load();
  });
  document.getElementById("prev").addEventListener("click", function () { offset = Math.max(0, offset - 200); load(); });
  document.getElementById("next").addEventListener("click", function () { offset += 200; load(); });
})();

// ---- OPS Dashboard: the Dashboard view (cards), here because the pages may only run scripts from files
(function () {
  if (!document.getElementById("dash")) return;   // only the OPS Dashboard page has the Dashboard view
  // Dashboard view: every row of the shown sheet (all pages of the API), one row per store. A block of the sheet (its top header,
  // e.g. DC INSTALLATION STATUS) is a section; its number columns are KPI tiles (the TOTAL row) and cards ranking the stores,
  // clusters, regions or zones (sums; % columns as the average of the stores); a status column (DONE / PENDING ...) counts its values.
  var $ = function (s) { return document.querySelector(s); };
  var state = { api: "", sheet: "", date: "", cols: [], rows: [], tot: null, secs: [], sec: {}, F: {}, H: [], grain: "STORE", unit: "Stores", stores: null, lbl: {} };
  // the org hierarchy top-down (2026-12-02: Territory > Zone > Region (only when the sheet has values) > Cluster > Store > Employee)
  var HIER = [["TERRITORY", "Territory"], ["ZONE", "Zone"], ["REGION", "Region"], ["CLUSTER", "Cluster"], ["STORE", "Store"], ["EMP", "Employee"]];
  var UNIT = { TERRITORY: "Territories", ZONE: "Zones", REGION: "Regions", CLUSTER: "Clusters", STORE: "Stores", EMP: "Employees" };
  var PROC = !!document.body.getAttribute("data-modules");   // module pages: a Process filter (after Store) instead of the block chips
  function curMod() { return document.body.getAttribute("data-mod") || ""; }
  function msecs() {   // the blocks of the chosen module; sheets whose blocks are not per module (ACTIVITY WISE) keep them all
    var m = curMod(), MS = (document.body.getAttribute("data-modules") || "").split("|").filter(Boolean);
    return state.secs.filter(function (s) { var own = MS.filter(function (x) { return s.name.indexOf(x) === 0; })[0]; return !m || !own || own === m; });
  }
  var B = {};   // per card: level, top / bottom, how many
  var seq = 0;
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
  function norm(s) { return String(s || "").replace(/\s+/g, " ").trim().toUpperCase(); }
  var fmtN = function (v) { return (Math.abs(v) % 1 && Math.abs(v) < 100 ? +v.toFixed(2) : Math.round(v)).toLocaleString("en-IN"); };
  function fmtV(f, v) {
    if (v === null || !isFinite(v)) return "—";
    return f === "pct" ? (v * 100).toFixed(1) + "%" : fmtN(v);
  }
  function fetchAll(api, sheet, date) {
    var out = [], cols = null;
    function page(off) {
      return fetch(api + "/" + encodeURIComponent(sheet) + "?offset=" + off + (date ? "&d=" + encodeURIComponent(date) : "") + (state.h || ""),
                   { credentials: "same-origin", headers: { Accept: "application/json" } })
        .then(function (r) { if (!r.ok) return r.json().catch(function () { return {}; }).then(function (j) { throw new Error(j.detail || "Could not load (" + r.status + ")."); }); return r.json(); })
        .then(function (d) {
          cols = cols || d.columns; out = out.concat(d.rows);
          return d.rows.length && off + d.rows.length < d.total && off < 5000 ? page(off + d.rows.length) : { columns: cols, rows: out };
        });
    }
    return page(0);
  }
  // the label columns of a sheet: zone / region / cluster / store code / store name, by their Excel names
  function labels(cols) {
    var L = {};
    cols.forEach(function (c, i) {
      if (c.omit) return;   // a column the page does not show (RM NAME, the ZONE of a TERRITORY WISE sheet)
      var n = norm(c.name), top = c.groups && c.groups.length ? norm(c.groups[0]) : "";
      if (top && !/^(HIERARCHY|EMPLOYEE|STORE)$/.test(top)) return;   // a measure block's own columns
      if (n === "TERRITORY" && L.TERRITORY === undefined) L.TERRITORY = i;
      else if (n === "ZONE" && L.ZONE === undefined) L.ZONE = i;
      else if ((n === "REGION" || n === "REG") && L.REGION === undefined) L.REGION = i;
      else if (n === "CLUSTER" && L.CLUSTER === undefined) L.CLUSTER = i;
      else if (/^(ST CD|STORE CODE|ST_CD|ST-CD)$/.test(n) && L.CODE === undefined) L.CODE = i;
      else if (/^(ST NM|STORE NAME|ST_NM|ST NAME|ST-NAME)$/.test(n) && L.NAME === undefined) L.NAME = i;
      else if (/^(EMP-CD|EMP CD)$/.test(n) && L.EMP === undefined) L.EMP = i;
      else if (/^(EMP NAME|EMP-NAME)$/.test(n) && L.EMPNM === undefined) L.EMPNM = i;
      else if (n === "MODULE" && L.MOD === undefined) L.MOD = i;
      else if (/^(STORES|TOTAL STORES|NO OF STORES)$/.test(n) && c.fmt === "num" && L.NST === undefined) L.NST = i;
    });
    return L;
  }
  function load(d) {
    var my = ++seq;
    state.api = d.api; state.sheet = d.sheet; state.date = d.date; state.h = d.h || "";   // h: the Territory / Zone / Cluster / Store pick
    $("#blocks").innerHTML = '<div class="note">Loading…</div>'; $("#kpis").innerHTML = ""; $("#secs").innerHTML = "";
    fetchAll(d.api, d.sheet, d.date).then(function (res) {
      if (my !== seq) return;
      var cols = res.columns || [], L = labels(cols), tot = null, rows = [];
      // a flat sheet: no column under an Excel heading band (e.g. ALLOCATION PLANNING SUMMARY): its columns make one section
      var flat = !cols.some(function (c) { return c.groups && c.groups.length; });
      var lab = function (r, i) { var v = i === undefined ? "" : norm(r[i]); return v && v !== "(BLANK)" ? v : "—"; };
      res.rows.forEach(function (r) {
        if (flat && !r.some(function (v) { return norm(v); })) return;   // the Excel's blank spacer rows
        var first = norm(r[0]) || norm(r[1]);   // TOTAL may sit in column 1 when column 0 (TERRITORY) is blank
        if (first === "TOTAL" || first === "TTL") { tot = tot || r; return; }
        if (first === "SUB TOTAL") return;
        if (L.CODE !== undefined && !norm(r[L.CODE])) return;
        rows.push({ r: r, MOD: L.MOD !== undefined ? norm(r[L.MOD]) : "", TERRITORY: lab(r, L.TERRITORY), ZONE: lab(r, L.ZONE), REGION: lab(r, L.REGION),
                    CLUSTER: lab(r, L.CLUSTER),
                    STORE: L.CODE !== undefined ? (norm(r[L.CODE]) + (L.NAME !== undefined && r[L.NAME] ? " · " + r[L.NAME] : "")) : "—",
                    EMP: L.EMP !== undefined ? (norm(r[L.EMP]) + (L.EMPNM !== undefined && r[L.EMPNM] ? " · " + r[L.EMPNM] : "")) : "—" });
      });
      // the levels this sheet has (a level with no values, e.g. Region while the app has it switched off, is left out) and its grain
      var has = { TERRITORY: L.TERRITORY, ZONE: L.ZONE, REGION: L.REGION, CLUSTER: L.CLUSTER, STORE: L.CODE, EMP: L.EMP };
      state.H = HIER.filter(function (h) { return has[h[0]] !== undefined && rows.some(function (x) { return x[h[0]] !== "—"; }); });
      state.grain = state.H.length ? state.H[state.H.length - 1][0] : "";
      state.unit = UNIT[state.grain] || "Rows";
      state.stores = L.NST;   // a STORES column (zone / cluster sheets): the store count is its sum
      Object.keys(state.F).forEach(function (k) { if (!state.H.some(function (h) { return h[0] === k; })) delete state.F[k]; });
      state.H.forEach(function (h) { if (!state.F[h[0]]) state.F[h[0]] = "all"; });
      var lbl = {};
      Object.keys(has).forEach(function (k) { if (has[k] !== undefined) lbl[has[k]] = 1; });
      if (L.NAME !== undefined) lbl[L.NAME] = 1;
      if (L.EMPNM !== undefined) lbl[L.EMPNM] = 1;
      // a flat sheet with no store / zone hierarchy: its short text columns (HUB-NM, DATE, OWN-MKT ...) are what the cards rank by.
      // Codes and numbers (ACT-HUB-CD, VEHICLE-NO, SR-NO) and near-unique columns are left out; at most 4, in the sheet's order.
      state.T = [];
      if (flat && !state.H.length) {
        cols.forEach(function (c, i) {
          if (state.T.length >= 4 || c.omit || (c.fmt !== "text" && c.fmt !== "date")) return;
          var n = norm(c.name);
          if (/(^|[\s\-_.])(CD|CODE|NO|NUMBER|SR|ID)$/.test(n) || /^(REMARKS?|COMMENTS?)$/.test(n)) return;
          var vals = {}, k = 0, long = false;
          rows.forEach(function (x) { var v = lab(x.r, i); if (v !== "—" && !vals[v]) { vals[v] = 1; k++; if (v.length > 40) long = true; } });
          if (k < 2 || k > 60 || long || k >= rows.length) return;
          var key = "X" + i;
          rows.forEach(function (x) { x[key] = lab(x.r, i); });
          state.T.push([key, String(c.name).replace(/\n/g, " "), c.fmt === "date"]);
          lbl[i] = 1;
        });
        var firstText = state.T.filter(function (t) { return !t[2]; })[0] || state.T[0];   // HUB-NM before DATE by default
        if (firstText) state.grain = firstText[0];
      }
      state.flat = flat;
      state.lbl = lbl;
      // sections: the top header of each measured column; a column is a number, a % or a short status
      var secs = [], by = {};
      cols.forEach(function (c, i) {
        if ((!flat && (!c.groups || !c.groups.length)) || c.omit || state.lbl[i]) return;   // hierarchy / name columns are filters, not cards
        if (flat && /^(SR|S|SL)[\s.\-_]*NO\.?$/.test(norm(c.name))) return;   // a row number is not a measure
        var kind = c.fmt === "pct" ? "pct" : c.fmt === "num" ? "num" : null;
        if (c.fmt === "link") return;
        if (!kind) {
          var vals = {}, n = 0;
          rows.forEach(function (x) { var v = norm(x.r[i]); if (v) { vals[v] = 1; n++; } });
          var k = Object.keys(vals);
          if (!n || k.length > 6 || k.some(function (v) { return v.length > 24 || /^(HTTP|\\|\?SHEET=|\/[A-Z])/.test(v); })) return;   // links are not statuses
          kind = "txt";
        }
        // a page may name a wrapper header over all its blocks (body data-sec-skip, e.g. the VV report's NEW BGT): the sections are the headers below it
        var g = flat ? [d.sheet] : c.groups, skip = norm(document.body.getAttribute("data-sec-skip") || "");
        if (skip && g.length > 1 && norm(g[0]).indexOf(skip) === 0) g = g.slice(1);
        var top = norm(g[0]) || "OTHERS";
        if (!by[top]) { by[top] = { name: top, cols: [] }; secs.push(by[top]); }
        var rt = null;   // a % with "ratio": [act col, plan col] -> sum ACT / sum PLAN of the selected stores
        if (kind === "pct" && c.ratio && c.ratio.length === 2) {
          var ids = cols.map(function (x) { return x.col; }), a = ids.indexOf(c.ratio[0]), b = ids.indexOf(c.ratio[1]);
          if (a >= 0 && b >= 0) rt = [a, b];
        }
        by[top].cols.push({ i: i, kind: kind, rt: rt, title: g.slice(1).filter(Boolean).concat([c.name]).map(function (s) { return String(s).replace(/\n/g, " "); }).join(" · ") });
      });
      state.cols = cols; state.rows = rows; state.tot = tot; state.secs = secs;
      if (!state.sec[d.sheet] || !by[state.sec[d.sheet]]) state.sec[d.sheet] = secs.length ? secs[0].name : "";
      filters(); render();
    }).catch(function (e) { if (my === seq) $("#blocks").innerHTML = '<div class="err">' + esc(e.message) + "</div>"; });
  }
  function filters() {
    var F = state.F, html = "";
    state.H.forEach(function (d, k) {   // each list narrowed by the levels above it (Territory > Zone > Cluster > Store)
      var above = state.H.slice(0, k);
      var list = state.rows.filter(function (x) {
        return above.every(function (a) { return F[a[0]] === "all" || x[a[0]] === F[a[0]]; });
      }).map(function (x) { return x[d[0]]; }).filter(function (v, i, a) { return v !== "—" && a.indexOf(v) === i; }).sort();
      if (F[d[0]] !== "all" && list.indexOf(F[d[0]]) < 0) F[d[0]] = "all";
      html += "<label>" + d[1] + '<select data-f="' + d[0] + '"><option value="all">All</option>' +
        list.map(function (v) { return '<option value="' + esc(v) + '"' + (v === F[d[0]] ? " selected" : "") + ">" + esc(v) + "</option>"; }).join("") + "</select></label>";
    });
    if (PROC) {   // Process = the blocks of the sheet (the activities), only those of the chosen module
      var ss = msecs(), cs = state.sec[state.sheet];
      if (ss.length && !ss.some(function (s) { return s.name === cs; })) cs = state.sec[state.sheet] = ss[0].name;
      html += '<label class="proc">' + (ss.length > 2 ? "Process" : "Block") + '<select data-f="PROCESS">' + ss.map(function (s) {
        return '<option value="' + esc(s.name) + '"' + (s.name === cs ? " selected" : "") + ">" + esc(s.name) + "</option>"; }).join("") + "</select></label>";
    }
    $("#filters").innerHTML = html;
  }
  function picked() {
    var F = state.F, m = curMod();
    return state.rows.filter(function (x) {
      return (!m || !x.MOD || x.MOD.indexOf(m) === 0) && state.H.every(function (h) { return !F[h[0]] || F[h[0]] === "all" || x[h[0]] === F[h[0]]; });
    });
  }
  function num(v) { if (v === null || v === undefined || v === "") return null; var x = Number(v); return isNaN(x) ? null : x; }
  function aggr(rows, c) {   // number: sum; % with a ratio: sum ACT / sum PLAN; other %: average of the stores that have one
    if (c.rt) {
      var sa = 0, sb = 0;
      rows.forEach(function (x) { var a = num(x.r[c.rt[0]]), b = num(x.r[c.rt[1]]); if (a !== null && b !== null) { sa += a; sb += b; } });
      return sb > 0 ? sa / sb : null;
    }
    var s = 0, n = 0;
    rows.forEach(function (x) { var v = num(x.r[c.i]); if (v !== null) { s += v; n++; } });
    return c.kind === "pct" ? (n ? s / n : null) : s;
  }
  function seg(key, act, opts, cur) {
    return '<div class="seg" role="group">' + opts.map(function (o) {
      return '<button type="button" aria-pressed="' + (String(o[0]) === String(cur)) + '" data-act="' + act + '" data-k="' + esc(key) + '" data-v="' + esc(o[0]) + '">' + esc(o[1]) + "</button>";
    }).join("") + "</div>";
  }
  // fine -> coarse: Store, Cluster, Zone, Territory (what the sheet has); a flat sheet without them: its text columns (HUB-NM, DATE ...)
  function levels() { return state.H.length ? state.H.slice().reverse() : (state.T || []).map(function (t) { return [t[0], t[1]]; }); }
  function card(c, rows) {
    var LEVELS = levels(), key = state.sheet + ":" + c.i, st = B[key] || (B[key] = { lvl: state.grain, mode: "top", n: 5 });
    if (!LEVELS.some(function (l) { return l[0] === st.lvl; })) st.lvl = state.grain;
    if (c.kind === "txt") {   // status column: how many stores have each value
      var cnt = {}, all = 0;
      rows.forEach(function (x) { var v = norm(x.r[c.i]); if (v) { cnt[v] = (cnt[v] || 0) + 1; all++; } });
      var ks = Object.keys(cnt).sort(function (a, b) { return cnt[b] - cnt[a]; }), mx = Math.max(1, all);
      return '<section class="card"><h2>' + esc(c.title) + '</h2><div class="total">' + (state.flat ? "Rows" : "Stores") + ' with an answer · ' + fmtN(all) + "</div>" +
        (ks.length ? ks.map(function (k) {
          var cls = /^(DONE|YES|FILLED|OK|COMPLETED)$/.test(k) ? "good" : /^(PENDING|NO|NOT FILLED|HL|NOT DONE)/.test(k) ? "bad" : "";
          return '<div class="row ' + cls + '"><span class="name">' + esc(k) + '</span><span class="meter"><i style="width:' + (cnt[k] / mx * 100).toFixed(1) +
            '%"></i></span><span class="val">' + fmtN(cnt[k]) + " · " + (cnt[k] / mx * 100).toFixed(0) + "%</span></div>";
        }).join("") : '<div class="note">No data</div>') + "</section>";
    }
    var grp = {};
    rows.forEach(function (x) { var k = st.lvl ? x[st.lvl] : "—"; (grp[k] = grp[k] || []).push(x); });
    var items = Object.keys(grp).map(function (k) { return { name: k, v: aggr(grp[k], c) }; }).filter(function (x) { return x.v !== null && isFinite(x.v); });
    items.sort(function (a, b) { return st.mode === "top" ? b.v - a.v : a.v - b.v; });
    var list = items.slice(0, st.n), mx = Math.max(1e-9, Math.max.apply(null, list.map(function (x) { return Math.abs(x.v); }).concat([0])));
    var total = aggr(rows, c);
    var body = list.length ? list.map(function (x) {
      var cls = c.kind === "pct" ? (x.v >= 0.9 ? "good" : x.v >= 0.75 ? "warn" : "bad") : (x.v < 0 ? "neg" : "");
      return '<div class="row ' + cls + '"><span class="name" title="' + esc(x.name) + '">' + esc(x.name) + '</span><span class="meter"><i style="width:' +
        (Math.abs(x.v) / mx * 100).toFixed(1) + '%"></i></span><span class="val">' + fmtV(c.kind, x.v) + "</span></div>";
    }).join("") : '<div class="note">No data</div>';
    return '<section class="card"><h2>' + esc(c.title) + '</h2><div class="ctrl">' + (LEVELS.length > 1 ? seg(key, "lvl", LEVELS, st.lvl) : "") +
      seg(key, "mode", [["top", "Top"], ["bottom", "Bottom"]], st.mode) + seg(key, "n", [[5, "5"], [10, "10"], [20, "20"]], st.n) + "</div>" +
      '<div class="total">Selected area · ' + (c.kind === "pct" && !c.rt ? "average " : "") + fmtV(c.kind, total) + "</div>" + body + "</section>";
  }
  function render() {
    var ms = msecs();
    if (ms.length && !ms.some(function (s) { return s.name === state.sec[state.sheet]; })) state.sec[state.sheet] = ms[0].name;
    var rows = picked(), cur = state.sec[state.sheet], sec = ms.filter(function (s) { return s.name === cur; })[0];
    $("#secs").innerHTML = PROC ? "" : ms.map(function (s) {
      return '<button type="button" class="tab" data-act="sec" data-v="' + esc(s.name) + '" aria-pressed="' + (s.name === cur) + '">' + esc(s.name) + "</button>";
    }).join("");
    if (!sec) { $("#kpis").innerHTML = ""; $("#blocks").innerHTML = '<div class="note">This sheet has no number columns to chart; open Table.</div>'; return; }
    var all = state.H.every(function (h) { return !state.F[h[0]] || state.F[h[0]] === "all"; });
    var kp = [{ l: state.unit, v: fmtN(rows.length) }];   // what the rows are: stores, employees, zones, territories ...
    if (state.stores !== undefined && state.stores !== null && state.grain !== "STORE" && state.grain !== "EMP") {
      var ns = all && state.tot && num(state.tot[state.stores]) !== null ? num(state.tot[state.stores])
        : rows.reduce(function (a, x) { return a + (num(x.r[state.stores]) || 0); }, 0);
      kp.push({ l: "Stores", v: fmtN(ns) });
    }
    sec.cols.filter(function (c) { return c.kind !== "txt"; }).slice(0, 7).forEach(function (c) {
      var v = all && state.tot && num(state.tot[c.i]) !== null ? num(state.tot[c.i]) : aggr(rows, c);   // pan India: the sheet's own TOTAL row
      kp.push({ l: c.title, v: fmtV(c.kind, v) });
    });
    // a page with its own KPI cards over a flat sheet (the SCM masters' #scmm-tiles, which follow the column filters): no second row of tiles
    if (state.flat && document.querySelector('script[src*="scm-master-kpi"]')) kp = [];
    $("#kpis").innerHTML = kp.map(function (k) { return '<div class="kpi"><div class="l" title="' + esc(k.l) + '">' + esc(k.l) + '</div><div class="v">' + esc(k.v) + "</div></div>"; }).join("");
    $("#blocks").innerHTML = sec.cols.map(function (c) { return card(c, rows); }).join("");
  }
  document.addEventListener("pulse:sheet", function (e) { load(e.detail); });
  document.addEventListener("pulse:mod", function () { if (state.sheet) { filters(); render(); } });
  document.addEventListener("change", function (e) {
    var s = e.target.closest && e.target.closest("select[data-f]");
    if (!s) return;
    if (s.getAttribute("data-f") === "PROCESS") { state.sec[state.sheet] = s.value; render(); return; }
    state.F[s.getAttribute("data-f")] = s.value;
    filters(); render();
  });
  document.addEventListener("click", function (e) {
    var t = e.target.closest && e.target.closest("[data-act],[data-view]");
    if (!t) return;
    if (t.hasAttribute("data-view")) {
      var dash = t.getAttribute("data-view") === "dash";
      document.body.classList.toggle("dash", dash);
      Array.prototype.forEach.call(document.querySelectorAll("[data-view]"), function (b) { b.setAttribute("aria-pressed", String(b === t)); });
      try { localStorage.setItem("opsdash-view", dash ? "dash" : "table"); } catch (x) {}
      return;
    }
    var a = t.getAttribute("data-act");
    if (a === "sec") { state.sec[state.sheet] = t.getAttribute("data-v"); render(); return; }
    var st = B[t.getAttribute("data-k")];
    if (!st) return;
    st[a] = a === "n" ? Number(t.getAttribute("data-v")) : t.getAttribute("data-v");
    render();
  });
  try { if (localStorage.getItem("opsdash-view") === "table") document.querySelector('[data-view="table"]').click(); } catch (x) {}
})();
