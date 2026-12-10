/* pulse-srmgrc.js - 27-Nov-2026 Pinku ("T&A ONE LINER - LIVE GRC TRACKER: creative and attractive UI, same like Excel, with
   colour"). Only on the dynamic report f7cb2540 (B&M > T&A). Static add-on, no server change.
   - Block headings each in their own colour (PLAN navy, GRC green, PIPELINE orange, OTB purple, TTL blocks blue shades), the
     column headings under them in a lighter shade of the same colour, white / dark text as fits.
   - TOTAL row in Excel yellow, segment / division rows shaded by level, zebra rows, Excel-style borders, Calibri.
   - % columns (MTD GRC %, PER %) coloured by value: green >= 90, amber 70-90, red < 70 (bold, with a small bar).
   - KPI tiles with the same colours.
   Loaded from static/index.html: <script defer src="/assets/pulse-srmgrc.js?v=..."></script>. Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulseSrmGrc) return;
  window.__pulseSrmGrc = true;
  var RID = "f7cb2540";
  var BANDS = [
    [/^SSN/i, "#14286B", "#1E3A8A", "#fff"],   // sg15: season column (MAJ-CAT rows)
    [/^PRODUCT/i, "#14286B", "#1E3A8A", "#fff"],   // sg16: flat sheet SEG / DIV / SUB-DIV / MAJ-CAT / SSN
    [/^PLAN/i, "#14286B", "#1E3A8A", "#fff"],
    [/^GRC/i, "#14286B", "#1E3A8A", "#fff"],
    [/^PIPELINE/i, "#14286B", "#1E3A8A", "#fff"],
    [/^OTB/i, "#14286B", "#1E3A8A", "#fff"],
    [/^TTL GRC/i, "#14286B", "#1E3A8A", "#fff"],
    [/^TTL WITHOUT/i, "#14286B", "#1E3A8A", "#fff"],
    [/^TTL WITH /i, "#14286B", "#1E3A8A", "#fff"]
  ];
  var CSS =
    "html.srmgrc table.data.tree{font-family:Calibri,'Segoe UI',Arial,sans-serif;border-collapse:separate;border-spacing:0}" +
    "html.srmgrc table.data.tree th,html.srmgrc table.data.tree td{border-right:1px solid #C9D3E6!important;border-bottom:1px solid #C9D3E6!important}" +
    "html.srmgrc table.data.tree thead tr:first-child th{font-weight:700;letter-spacing:.4px;text-transform:uppercase;font-size:11.5px;color:#fff;border-color:rgba(255,255,255,.35)!important}" +
    "html.srmgrc table.data.tree thead tr:last-child th{font-weight:700;font-size:11px;color:#fff!important;vertical-align:middle}" +
    "html.srmgrc table.data.tree thead tr:first-child th:first-child,html.srmgrc table.data.tree thead tr:last-child th:first-child{background:#1E3A8A!important;color:#fff!important}" +
    "html.srmgrc table.data.tree thead th *{color:inherit}" +
    "html.srmgrc table.data.tree tbody tr:first-child td{background:#FFF4C2!important;font-weight:800;color:#1E1E1E;border-bottom:1px solid #C9D3E6!important}" +
    "html.srmgrc table.data.tree tbody tr.srm-l0 td{font-weight:700;color:#1E1E1E}" +
    "html.srmgrc table.data.tree tbody tr.srm-l1 td{font-weight:600}" +
    "html.srmgrc table.data.tree tbody tr.srm-z td{background:#F7F9FD}" +
    // 01-Dec-2026 sg27 (Pinku): no row hover colour
    // sg28: V2Pulse's own "table.data tbody tr:hover td{background:var(--surface-2)}" greyed the row - each row keeps its colour
    "html.srmgrc table.data.tree tbody tr:hover td:not(:first-child){background:transparent}" +
    "html.srmgrc table.data.tree tbody tr.srm-z:hover td:not(:first-child){background:#F7F9FD}" +
    "html.srmgrc table.data.tree tbody td.srm-p{font-weight:700;position:relative}" +
    "html.srmgrc table.data.tree tbody td.srm-p.lo{color:#B42318;background:#FDECEA!important}" +
    "html.srmgrc table.data.tree tbody td.srm-p.mid{color:#9A6700;background:#FFF6DB!important}" +
    "html.srmgrc table.data.tree tbody td.srm-p.hi{color:#067647;background:#E7F6EC!important}" +
    "html.srmgrc table.data.tree tbody td.srm-b0{border-left:1px solid #C9D3E6!important}" +
    "html.srmgrc section.card:has(table.data.tree){border:1px solid #1F3A93;box-shadow:0 6px 18px rgba(15,30,74,.12)}" +
    // sg32 (01-Dec-2026, Pinku picture "fix ui button"): the Product hierarchy box is 520 px wide but its bottom row
    // (Clear sub-div · Clear all · Next: MAJ-CAT · Done) needs ~545 px -> Done stuck out past the box. Box 568 px wide
    // (never wider than the screen); the buttons may also wrap to a 2nd line on a narrow screen
    "html.srmgrc div.card.z-30[style*='width: 520px']{width:568px!important;max-width:calc(100vw - 32px)!important}" +
    "html.srmgrc div.card.z-30 .flex.justify-between.mt-2{flex-wrap:wrap;row-gap:6px}html.srmgrc div.card.z-30 .flex.justify-between.mt-2>.flex.gap-1{margin-left:auto}" +
    "html.srmgrc section.card:has(table.data.tree) h2,html.srmgrc section.card:has(table.data.tree) h3{color:#0F1E4A}";

  function on() { return location.pathname.indexOf("/reports/dynamic/" + RID) === 0; }
  function band(name) { for (var i = 0; i < BANDS.length; i++) if (BANDS[i][0].test(String(name).replace(/^[▾▸\s]+/, ""))) return BANDS[i]; return null; }
  function paint() {
    var root = document.documentElement;
    if (!on()) { root.classList.remove("srmgrc"); return; }
    root.classList.add("srmgrc");
    if (!document.getElementById("srmgrc-css")) { var s = document.createElement("style"); s.id = "srmgrc-css"; s.textContent = CSS; document.head.appendChild(s); }
    var ts = document.querySelectorAll("table.data.tree");
    for (var ti = 0; ti < ts.length; ti++) {
      var t = ts[ti], hd = t.tHead; if (!hd || hd.rows.length < 2 || !t.tBodies[0]) continue;
      var top = hd.rows[0], last = hd.rows[hd.rows.length - 1];
      // column -> band (by the top row's colspans)
      var map = [], col = 0;
      for (var i = 0; i < top.cells.length; i++) {
        var c = top.cells[i], span = c.colSpan || 1, b = band(c.textContent.trim());
        if (b) { c.style.setProperty("background", b[1], "important"); c.style.setProperty("color", b[3], "important"); }
        for (var k = 0; k < span; k++) map[col + k] = { b: b, first: k === 0 };
        col += span;
      }
      var pct = [];
      for (var j = 0; j < last.cells.length; j++) {
        var h = last.cells[j], m = map[j] || {};
        if (j > 0 && m.b) { h.style.setProperty("background", m.b[2], "important"); h.style.setProperty("border-top", "3px solid " + m.b[1], "important"); }
        pct[j] = /%/.test(h.textContent);
      }
      var rows = t.tBodies[0].rows, z = 0;
      for (var r = 1; r < rows.length; r++) {
        var tr = rows[r], lab = tr.cells[0]; if (!lab || tr.cells.length < 2) continue;
        // the tree indents each level by 18 px on the label cell (SEG 8 px, DIV 26, SUB-DIV 44, MAJ-CAT 62)
        var pad = parseFloat(getComputedStyle(lab).paddingLeft) || 0;
        var depth = Math.max(0, Math.round((pad - 8) / 18));
        if (kindT(t) === "flat") depth = 2;   // sg16: flat Excel sheet - every row is a major category, zebra only
        tr.classList.toggle("srm-l0", depth === 0); tr.classList.toggle("srm-l1", depth === 1);
        tr.classList.toggle("srm-z", (z++ % 2 === 1));   // 01-Dec: zebra every row, as the Excel view
        for (var q = 1; q < tr.cells.length; q++) {
          var td = tr.cells[q];
          if ((map[q] || {}).first) td.classList.add("srm-b0");
          if ((map[q] || {}).b && /SSN/.test(String((map[q] || {}).b[0]))) { td.style.textAlign = "center"; }
          if (!pct[q]) continue;
          var v = parseFloat(String(td.getAttribute("data-sv") || td.textContent).replace(/[^0-9.\-]/g, ""));   // sg12: subtotal value if shown
          td.classList.add("srm-p"); td.classList.remove("lo", "mid", "hi");
          if (isFinite(v)) { td.classList.add(v < 70 ? "lo" : v < 90 ? "mid" : "hi"); td.style.setProperty("--w", Math.max(0, Math.min(100, v)) + "%"); }
        }
      }
      heat(t, pct, map, false);   // sg27 (Pinku: "remove color"): blue value shading off - clears it
      var tot = rows[0];
      if (tot) for (var p = 1; p < tot.cells.length; p++) if ((map[p] || {}).first) tot.cells[p].classList.add("srm-b0");
      fitCard(t);
    }
  }
  // 01-Dec-2026 (Pinku: "use same color to drill down report"): the Excel view shades each quantity cell blue by its size
  // (4-30 % of the brand colour vs the column's largest value). Here the same, against rows of the same level (SEG with
  // SEG, MAJ-CAT with MAJ-CAT), so totals don't wash out the smaller rows. % and text columns are not shaded.
  function heat(t, pct, map, onOff) {
    var rows = t.tBodies[0].rows, mx = {}, cells = [];
    for (var r = 1; r < rows.length; r++) {
      var tr = rows[r], lab = tr.cells[0]; if (!lab || tr.cells.length < 2) continue;
      var lv = tr.classList.contains("srm-l0") ? 0 : tr.classList.contains("srm-l1") ? 1 : Math.max(0, Math.round(((parseFloat(getComputedStyle(lab).paddingLeft) || 0) - 8) / 18));
      for (var q = 1; q < tr.cells.length; q++) {
        var td = tr.cells[q]; if (pct[q] || ((map[q] || {}).b && /SSN|PRODUCT/.test(String((map[q] || {}).b[0])))) continue;
        var tx = String(td.getAttribute("data-sv") || td.textContent).trim(); if (!/^-?[\d,]+(\.\d+)?$/.test(tx)) continue;
        var v = Math.abs(parseFloat(tx.replace(/,/g, ""))), key = q + ":" + lv;
        if (v > (mx[key] || 0)) mx[key] = v; cells.push([td, v, key]);
      }
    }
    cells.forEach(function (c) {
      var want = onOff && c[1] && mx[c[2]] ? "color-mix(in srgb, var(--brand-2, #3B6FD8) " + Math.round(4 + 26 * c[1] / mx[c[2]]) + "%, transparent)" : "";
      if (c[0].getAttribute("data-hv") !== want) { c[0].setAttribute("data-hv", want); c[0].style.backgroundColor = want; }
    });
  }
  // 27-Nov-2026 (Pinku: "why this blank space at the bottom"): the report grid gives the table a fixed 16 rows of 56 px
  // (~1,000 px) - with only SEG open most of it was empty. The card now spans just enough grid rows for the table as it is
  // (grows as levels open), at most 80 % of the screen; beyond that the table scrolls inside.
  function fitCard(t) {
    var card = t.closest("section.card"), grid = card && card.parentElement, area = t.parentElement;
    if (!card || !grid || !area) return;
    var gs = getComputedStyle(grid), rowH = parseFloat(gs.gridAutoRows) || 56, gap = parseFloat(gs.rowGap) || 12;
    var chrome = card.getBoundingClientRect().height - area.getBoundingClientRect().height;   // title, Rows by, find row, scrollbar
    var want = Math.min(t.getBoundingClientRect().height + 30, Math.max(300, window.innerHeight * 0.8 - chrome)) + chrome;
    var span = Math.max(4, Math.ceil((want + gap) / (rowH + gap)));
    var start = getComputedStyle(card).gridRowStart;   // "span 16" (placed by order) or a line number
    var val = (/^\d+$/.test(String(start).trim()) ? start + " / " : "") + "span " + span;
    if (card.style.gridRow !== val) card.style.gridRow = val;
  }
  // ---------------------------------------------------------------------------------------------------------------
  // 30-Nov-2026 (Pinku, review points 1-4):
  //  1+2. "Add level" collapsed every open row, and the SEG column already drills down -> the Rows by / Add level bar
  //       is hidden; the grid always uses SEG > DIV > SUB-DIV > MAJ-CAT (a viewer's old saved Rows by is cleared).
  //  3.   "Pipeline to GRC by segment": bars fill the card, horizontal scale (000 pcs) with grid lines, clear vertical
  //       gap between APP and GM, value at each bar end.
  //  4.   "MTD GRC % vs TTL WITH FINISHING %": vertical % scale with grid lines; EVERY division label is shown at any
  //       zoom (straight, slanted or upright as space allows - never skipped).
  //  The two charts are drawn by this add-on from the chart's own query answer (so the page filters still apply);
  //  V2Pulse's built-in chart stays underneath, hidden. Undo: older add-on version (backup) or remove the tag.
  var DS = "srm_grc_tracker_1l";
  var GRID_ROWS = ["seg", "division", "sub_div", "maj_cat"];
  var CH = { col: null, bar: null }, asked = {};
  var COL_T = /MTD GRC %.*TTL WITH FINISHING/i, BAR_T = /Pipeline to GRC by segment/i;
  var origFetch = window.fetch;
  window.fetch = function (input, init) {
    var p = origFetch.apply(this, arguments);
    try {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      if (/\/bi\/query(\?|$)/.test(url) && init && typeof init.body === "string" && init.body.indexOf(DS) >= 0) {
        var req = JSON.parse(init.body), k = kindOf(req);
        if (k) p.then(function (r) { return r.clone().json(); }).then(function (j) { keep(k, j); }).catch(function () {});
      }
    } catch (e) { /* ignore */ }
    return p;
  };
  function kindOf(req) {
    var d = req.dims || [], m = req.measures || [];
    if (req.dataset !== DS || d.length !== 1) return null;
    // sg10: exact measure sets - the grid also queries by seg / division (with all 18 measures) when sorted or opened
    if (d[0] === "division" && m.length === 2 && m.indexOf("grc_pct") >= 0 && m.indexOf("ttl_w_pct") >= 0) return "col";
    if (d[0] === "seg" && m.length === 6 && m.indexOf("dc_floor_pend") >= 0 && m.indexOf("finishing") >= 0) return "bar";
    return null;
  }
  function keep(k, j) {
    var d = (j && (j.data || j)) || {};
    if (!d.rows || !d.columns) return;
    CH[k] = { cols: d.columns, rows: d.rows, t: Date.now() }; later();
  }
  function csrf() { var m = document.cookie.match(/csrf[^=]*=([^;]+)/i); return m ? decodeURIComponent(m[1]) : ""; }
  function ownQuery(k) {   // only if the page's own query was missed (add-on loaded late)
    if (asked[k]) return; asked[k] = true;
    var body = k === "col"
      ? { dataset: DS, dims: ["division"], measures: ["grc_pct", "ttl_w_pct"], filters: [], sort: { by: "grc_pct", dir: "desc" }, limit: 200 }
      : { dataset: DS, dims: ["seg"], measures: ["dc_floor_pend", "in_transit", "asn_qty", "qc_done", "rfqc", "finishing"], filters: [], sort: { by: "dc_floor_pend", dir: "desc" }, limit: 50 };
    origFetch("/api/v1/bi/query", { method: "POST", credentials: "include", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() }, body: JSON.stringify(body) })
      .then(function (r) { return r.json(); }).then(function (j) { if (!CH[k]) keep(k, j); }).catch(function () {});
  }

  var CCSS =
    "html.srmgrc .srm-ch{position:relative;width:100%;height:100%;font-family:Calibri,'Segoe UI',Arial,sans-serif}" +
    "html.srmgrc .srm-ch .srm-lg{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12px;color:var(--text-2);margin:0 0 4px}" +
    "html.srmgrc .srm-ch .srm-lg i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;vertical-align:-1px}" +
    "html.srmgrc .srm-ch svg{display:block;overflow:visible}" +
    "html.srmgrc .srm-ch .srm-hit:hover{fill:rgba(31,58,147,.06)}" +
    "html.srmgrc .srm-ch-hide{display:none!important}" +
    "html.srmgrc .srm-nobar{display:none!important}" +
    // sg10 (Pinku: filter box OK button hidden): the heading cell holding an open filter box (it has inputs) goes above
    // the other sticky heading cells, which otherwise paint over the box's lower part (OK button)
    "html.srmgrc table.data.tree thead th:has(input),html.srmgrc table.data.tree thead th:has([role=dialog]){z-index:60!important;overflow:visible!important}" +
    "html.srmgrc table.data.tree thead tr:has(th input){position:relative;z-index:60}";
  var NS = "http://www.w3.org/2000/svg";
  function el(tag, at, txt) {
    var e = document.createElementNS(NS, tag);
    for (var k in at) e.setAttribute(k, at[k]);
    if (txt !== undefined) e.textContent = txt;
    return e;
  }
  function tip(g, s) { g.appendChild(el("title", {}, s)); }
  function nice(max, n) {   // round axis max and step
    if (!(max > 0)) return { max: 1, step: 0.25 };
    var raw = max / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p;
    var st = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * p;
    return { max: Math.ceil(max / st - 1e-9) * st, step: st };
  }
  function num(v) { return (Math.abs(v) >= 100 ? Math.round(v) : Math.round(v * 100) / 100).toLocaleString("en-IN"); }
  function tw(s, fs) { return String(s).length * fs * 0.56 + 2; }   // text width estimate (Calibri)
  function legend(host, names, colors) {
    var d = document.createElement("div"); d.className = "srm-lg";
    names.forEach(function (n, i) { var s = document.createElement("span"); s.innerHTML = "<i></i>"; s.firstChild.style.background = colors[i]; s.appendChild(document.createTextNode(n)); d.appendChild(s); });
    host.appendChild(d); return d.getBoundingClientRect().height + 4;
  }

  // 4. columns: % by division, vertical scale, all labels
  function drawCol(host, data, W, H) {
    var cols = data.cols, ci = cols.map(function (c) { return c.key; });
    var a = ci.indexOf("grc_pct"), b = ci.indexOf("ttl_w_pct");
    var names = [cols[a].label || "MTD GRC %", cols[b].label || "TTL WITH FINISHING %"], colors = ["var(--series-1)", "var(--series-2)"];
    var rows = data.rows.filter(function (r) { return r[0] !== null && r[0] !== ""; });
    var lh = legend(host, names, colors); H = Math.max(120, H - lh);
    var n = Math.max(1, rows.length), mx = 0;
    rows.forEach(function (r) { mx = Math.max(mx, (r[a] || 0) * 100, (r[b] || 0) * 100); });
    var sc = nice(Math.max(mx, 10), 5);
    var L = 44, R = 8, T = 16, plotW = Math.max(60, W - L - R), slot = plotW / n;
    var gw = Math.min(slot * 0.74, 64), bw = Math.max(1, gw / 2 - 1);
    var upright = bw < 26, vfs = upright ? Math.max(8, Math.min(10.5, bw + 1)) : 10;   // value label size / direction
    T = upright ? Math.ceil(vfs * 3.2) + 8 : 20;   // room above the tallest bar for its % label
    var fs = 11, lw = 0; rows.forEach(function (r) { lw = Math.max(lw, tw(r[0], fs)); });
    var ang = lw <= slot - 4 ? 0 : slot >= 13 ? -45 : -90;
    if (ang === -90 && slot < 11) fs = Math.max(8, Math.floor(slot - 2)), lw = 0, rows.forEach(function (r) { lw = Math.max(lw, tw(r[0], fs)); });
    var B = ang === 0 ? 22 : ang === -45 ? lw * 0.72 + 14 : lw + 10;
    B = Math.min(B, H * 0.45);
    var plotH = Math.max(40, H - T - B), y = function (v) { return T + plotH - (v / sc.max) * plotH; };
    var s = el("svg", { width: W, height: H, role: "img", "aria-label": names.join(" vs ") + " by division" });
    for (var v = 0; v <= sc.max + 1e-9; v += sc.step) {
      s.appendChild(el("line", { x1: L, x2: L + plotW, y1: y(v), y2: y(v), stroke: v === 0 ? "var(--border-strong)" : "var(--grid)" }));
      s.appendChild(el("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end", "font-size": 11, fill: "var(--text-3)" }, Math.round(v) + "%"));
    }
    s.appendChild(el("line", { x1: L, x2: L, y1: T, y2: T + plotH, stroke: "var(--border-strong)" }));
    rows.forEach(function (r, i) {
      var g = el("g", {}), x0 = L + slot * i, cx = x0 + slot / 2, va = (r[a] || 0) * 100, vb = (r[b] || 0) * 100;
      g.appendChild(el("rect", { class: "srm-hit", x: x0, y: T, width: slot, height: plotH, fill: "transparent" }));
      [va, vb].forEach(function (val, k) {
        var bx = cx - gw / 2 + k * (bw + 2), top = y(Math.max(0, val));
        g.appendChild(el("rect", { x: bx, y: top, width: bw, height: Math.max(0, y(0) - top), rx: Math.min(3, bw / 3), fill: colors[k] }));
        // 30-Nov sg5 (Pinku: "show percentage on every bar"): value label always - straight when the bar is wide enough,
        // upright above the bar when narrow
        var lab = (Math.round(val * 10) / 10).toFixed(val >= 99.95 || val === 0 ? 0 : 1) + "%";
        if (vfs > 0 && !upright) g.appendChild(el("text", { x: bx + bw / 2, y: top - 4, "text-anchor": "middle", "font-size": vfs, "font-weight": 700, fill: colors[k] === "var(--series-1)" ? "#1F4E9A" : "#B4501F" }, lab));
        else { var tx = bx + bw / 2 + vfs * 0.35, ty = top - 4; var tt = el("text", { x: tx, y: ty, "text-anchor": "start", "font-size": vfs, "font-weight": 700, fill: colors[k] === "var(--series-1)" ? "#1F4E9A" : "#B4501F", transform: "rotate(-90 " + tx + " " + ty + ")" }, lab); g.appendChild(tt); }
      });
      var ly = T + plotH + (ang === 0 ? 15 : 8);
      var t = el("text", { x: cx, y: ly, "font-size": fs, fill: "var(--text-2)", "text-anchor": ang === 0 ? "middle" : "end", "dominant-baseline": ang === 0 ? "auto" : "middle" }, r[0]);
      if (ang) t.setAttribute("transform", "rotate(" + ang + " " + cx + " " + ly + ")");
      g.appendChild(t);
      tip(g, r[0] + "\n" + names[0] + ": " + va.toFixed(1) + "%\n" + names[1] + ": " + vb.toFixed(1) + "%");
      s.appendChild(g);
    });
    host.appendChild(s);
  }

  // 3. horizontal bars: pipeline by segment, horizontal scale, gap between segments
  function drawBar(host, data, W, H) {
    var cols = data.cols, ms = [];
    cols.forEach(function (c, i) { if (i > 0) ms.push(i); });
    var names = ms.map(function (i) { return cols[i].label || cols[i].key; });
    var colors = ms.map(function (_, k) { return "var(--series-" + (k % 8 + 1) + ")"; });
    var rows = data.rows.filter(function (r) { return r[0] !== null && r[0] !== ""; });
    var lh = legend(host, names, colors); H = Math.max(120, H - lh);
    // sg9: the dataset itself is in pieces now (view V_BI_SRM_GRC_TRACKER_1L_PCS) - no x1000 here any more (sg7/sg8 did it)
    var n = Math.max(1, rows.length), mx = 0, lw = 0;
    rows.forEach(function (r) { lw = Math.max(lw, tw(r[0], 12)); ms.forEach(function (i) { mx = Math.max(mx, r[i] || 0); }); });
    var sc = nice(mx, 5);
    var L = Math.max(40, lw + 12), R = 56, T = 4, B = 38, plotW = Math.max(60, W - L - R), plotH = Math.max(40, H - T - B);
    var band = plotH / n, gap = Math.max(14, band * 0.22);                      // vertical gap between segments
    var bh = Math.max(4, Math.min(26, (band - gap) / ms.length - 2));
    var x = function (v) { return L + (v / sc.max) * plotW; };
    var s = el("svg", { width: W, height: H, role: "img", "aria-label": "Pipeline to GRC by segment" });
    rows.forEach(function (r, i) { if (i % 2 === 0) s.appendChild(el("rect", { x: L, y: T + band * i + gap / 4, width: plotW, height: band - gap / 2, fill: "var(--surface-2)", opacity: 0.6 })); });
    for (var v = 0; v <= sc.max + 1e-9; v += sc.step) {
      s.appendChild(el("line", { x1: x(v), x2: x(v), y1: T, y2: T + plotH, stroke: v === 0 ? "var(--border-strong)" : "var(--grid)" }));
      s.appendChild(el("text", { x: x(v), y: T + plotH + 15, "text-anchor": "middle", "font-size": 11, fill: "var(--text-3)" }, num(v)));
    }
    s.appendChild(el("line", { x1: L, x2: L + plotW, y1: T + plotH, y2: T + plotH, stroke: "var(--border-strong)" }));
    s.appendChild(el("text", { x: L + plotW / 2, y: T + plotH + 32, "text-anchor": "middle", "font-size": 11, "font-weight": 600, fill: "var(--text-2)" }, "Quantity (pcs)"));  // sg7: real pieces (sg6 said thousand pieces, before that 000 pcs)
    rows.forEach(function (r, i) {
      var g = el("g", {}), gh = ms.length * (bh + 2) - 2, y0 = T + band * i + (band - gh) / 2;
      ms.forEach(function (ix, k) {
        var val = r[ix] || 0, by = y0 + k * (bh + 2), w = Math.max(0, x(val) - L);
        var bar = el("rect", { x: L, y: by, width: Math.max(val > 0 ? 1.5 : 0, w), height: bh, rx: Math.min(3, bh / 3), fill: colors[k] });
        tip(bar, r[0] + " - " + names[k] + ": " + num(val) + " pcs"); g.appendChild(bar);
        if (val > 0 && bh >= 9) g.appendChild(el("text", { x: L + w + 4, y: by + bh / 2 + 4, "font-size": Math.min(11, bh), fill: "var(--text-2)" }, num(val)));
      });
      g.appendChild(el("text", { x: L - 8, y: T + band * i + band / 2 + 4, "text-anchor": "end", "font-size": 12, "font-weight": 700, fill: "var(--text)" }, r[0]));
      s.appendChild(g);
    });
    host.appendChild(s);
  }

  function chartCard(re) {
    var hs = document.querySelectorAll("section.card h2, section.card h3, section.card header *");
    for (var i = 0; i < hs.length; i++) if (re.test(hs[i].textContent) && hs[i].children.length === 0) return hs[i].closest("section.card");
    return null;
  }
  function chart(k, re, draw) {
    var card = chartCard(re); if (!card) return;
    var mine = card.querySelector(".srm-ch");
    var svg = card.querySelector("svg[role=img]:not(.srm-own)"), nat = null;
    if (svg) { nat = svg.parentElement; while (nat && nat.parentElement !== card && !(nat.style && nat.style.height === "100%")) nat = nat.parentElement; }
    if (!nat) nat = card.querySelector(".srm-ch-hide");   // native chart already hidden (it draws no svg while hidden)
    if (!nat && !mine) return;
    if (!CH[k]) { ownQuery(k); return; }
    if (nat && !nat.classList.contains("srm-ch") && !nat.classList.contains("srm-ch-hide")) nat.classList.add("srm-ch-hide");
    var holder = (nat || mine).parentElement;
    if (!mine) { mine = document.createElement("div"); mine.className = "srm-ch"; holder.insertBefore(mine, (nat && nat.nextSibling) || null); }
    var W = Math.floor(holder.clientWidth - (parseFloat(getComputedStyle(holder).paddingLeft) || 0) - (parseFloat(getComputedStyle(holder).paddingRight) || 0));
    var H = Math.floor(mine.clientHeight || holder.clientHeight);
    var sig = W + "x" + H + "@" + CH[k].t;
    if (W < 50 || H < 50 || mine.getAttribute("data-sig") === sig) return;
    mine.setAttribute("data-sig", sig); mine.innerHTML = "";
    draw(mine, CH[k], W, H);
    var own = mine.querySelector("svg"); if (own) own.classList.add("srm-own");
  }
  function noLevelBar() {
    var bs = document.querySelectorAll("section.card button");
    for (var i = 0; i < bs.length; i++) {
      if (!/^\s*\+?\s*Add level\s*$/.test(bs[i].textContent)) continue;
      var bar = bs[i].parentElement;
      while (bar && !/Rows by/.test(bar.textContent)) bar = bar.parentElement;
      if (bar && !bar.querySelector("table") && !bar.classList.contains("srm-nobar")) bar.classList.add("srm-nobar");
    }
  }
  (function resetRows() {   // a viewer's own "Rows by" choice would now be stuck (bar hidden) - go back to the report's
    try {
      var key = "pulse.tree.f7cb2540-0b54-4563-bb47-1a391e293e50.gt_grid", v = localStorage.getItem(key);
      if (v && location.pathname.indexOf("/reports/dynamic/" + RID) === 0) {
        var arr = JSON.parse(v); if (!Array.isArray(arr)) arr = arr && arr.rows;
        if (!Array.isArray(arr) || arr.join() !== GRID_ROWS.join()) localStorage.removeItem(key);
      }
    } catch (e) { /* ignore */ }
  })();
  // sg11 (Pinku: "check filter is working"): number filters work, but % columns hold fractions (72% = 0.72), so
  // "At most 70" matched everything. In a % column's filter box a value above 1 is now read as a percent (70 -> 0.70),
  // converted just before OK / Enter is handled; the box says so.
  function pctBox(el) {
    var th = el && el.closest && el.closest("table.data.tree thead th");
    if (!th || !on() || !th.querySelector("input")) return null;
    var sb = th.querySelector("button[title^='Sort by']"), lab = sb ? sb.title : th.textContent;
    return /%/.test(lab) ? th : null;
  }
  var setVal = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
  function toFraction(th) {
    var ins = th.querySelectorAll("input");
    for (var i = 0; i < ins.length; i++) {
      var s = String(ins[i].value).replace(/[%\s,]/g, ""), v = parseFloat(s);
      if (s !== "" && isFinite(v) && Math.abs(v) > 1) {
        setVal.call(ins[i], String(Math.round(v * 100) / 10000));
        ins[i].dispatchEvent(new Event("input", { bubbles: true }));
      }
    }
  }
  window.addEventListener("click", function (e) {
    var b = e.target && e.target.closest && e.target.closest("button"), th = pctBox(b);
    if (th && /^\s*OK\s*$/i.test(b.textContent)) toFraction(th);
  }, true);
  window.addEventListener("keydown", function (e) {
    if (e.key === "Enter") { var th = pctBox(e.target); if (th) toFraction(th); }
  }, true);
  function pctHint() {
    var ths = document.querySelectorAll("table.data.tree thead th");
    for (var i = 0; i < ths.length; i++) {
      var th = pctBox(ths[i].querySelector("input")); if (!th || th.querySelector(".srm-pcthint")) continue;
      var ok = [].filter.call(th.querySelectorAll("button"), function (b) { return /^\s*OK\s*$/i.test(b.textContent); })[0];
      var row = ok && ok.parentElement; if (!row) continue;
      var p = document.createElement("div"); p.className = "srm-pcthint";
      p.textContent = "Type the % as a number: 70 = 70%.";
      p.style.cssText = "font-size:11px;color:#0E7C5A;font-weight:600;margin:2px 0 6px";
      row.parentElement.insertBefore(p, row);
    }
  }
  // sg12 (Pinku: "applied filter but nothing changes"): a column filter only hides MAJ-CAT rows, so with the tree
  // closed nothing seemed to happen (Total / SEG / DIV / SUB-DIV keep the full numbers). While a column filter is on,
  // those rows now show the SUBTOTAL of the major categories that pass, and the Total row says "SUBTOTAL - n of N".
  // Filters are read from the box when OK is pressed (same rule as V2Pulse: inclusive range, blanks drop out).
  var GRID_COLS = null, FILT = {}, GRID_FILTERS = [], SUBDATA = null, subBusy = "";
  var PCT = { grc_pct: ["mini_grc", "rv_pr"], ttl_grc_pct: ["ttl_grc", "rv_pr"], ttl_wo_pct: ["ttl_wo_fin", "rv_pr"], ttl_w_pct: ["ttl_w_fin", "rv_pr"] };
  var ALLM = ["rv_pr", "mtd_del_pend", "mtd_grc", "mini_grc", "grc_pct", "dc_floor_pend", "in_transit", "asn_qty", "qc_done", "rfqc", "finishing", "pos_otb", "ttl_grc", "ttl_grc_pct", "ttl_wo_fin", "ttl_wo_pct", "ttl_w_fin", "ttl_w_pct"];
  function normL(s) { return String(s || "").toUpperCase().replace(/[^A-Z0-9%]/g, ""); }
  // sg16: two grids now - tab 1 flat Excel sheet (gt_flat, first column S.NO) and tab 2 tree (gt_grid). Each keeps its own
  // column list and its own filters. Text columns filter by tick list (Excel style); numbers by range.
  var COLS_BY = {}, FILTS = { flat: {}, tree: {} };
  var TXT = { x_seg: "seg", x_division: "division", x_sub_div: "sub_div", x_maj_cat: "maj_cat", x_ssn: "ssn" };
  function kindT(t) { var h = t.tHead && t.tHead.rows[t.tHead.rows.length - 1]; return h && /S\.?\s*NO/i.test(h.cells[0].textContent) ? "flat" : "tree"; }
  function loadCols() {
    if (GRID_COLS) return;
    GRID_COLS = [];
    origFetch("/api/v1/bi/reports/f7cb2540-0b54-4563-bb47-1a391e293e50", { credentials: "include" }).then(function (r) { return r.json(); }).then(function (j) {
      var d = j.data || j, pg = (d.definition && d.definition.pages) || [];
      pg.forEach(function (p) { (p.visuals || []).forEach(function (v) {
        if (v.id === "gt_grid" && v.tree) { COLS_BY.tree = v.tree.columns || []; GRID_COLS = COLS_BY.tree; }
        if (v.id === "gt_flat" && v.tree) COLS_BY.flat = v.tree.columns || [];
      }); });
      later();
    }).catch(function () { GRID_COLS = null; });
  }
  function headKeys(t) {   // visible heading j -> measure key (tree.columns order, hidden ones skipped)
    var COLS = COLS_BY[kindT(t)] || [];
    var last = t.tHead.rows[t.tHead.rows.length - 1], keys = [null], p = 0;
    for (var j = 1; j < last.cells.length; j++) {
      var sb = last.cells[j].querySelector("button[title^='Sort by']"), lab = normL(sb ? sb.title.replace(/^Sort by\s*/, "") : last.cells[j].textContent.replace(/[▽▼▲]/g, ""));
      var k = null;
      for (var q = p; q < COLS.length; q++) if (normL(COLS[q].label) === lab) { k = COLS[q].key; p = q + 1; break; }
      keys.push(k);
    }
    return keys;
  }
  var EXT_DIMS = { seg: 1, division: 1, sub_div: 1, maj_cat: 1, ssn: 1 }, EXTF = null;
  function sendExtF() {
    if (!on()) return;
    var f = document.querySelector("iframe.srm-sx");
    if (f && f.contentWindow) try { f.contentWindow.postMessage({ type: "sx-extf", filters: EXTF || [] }, location.origin); } catch (e) { /* frame gone */ }
  }
  window.addEventListener("message", function (ev) {   // the grid opened (or re-opened): give it the report's filters
    if (ev.origin === location.origin && ev.data && ev.data.type === "sx-extf-ready" && /srm-grc-tracker/.test(String(ev.data.api || ""))) sendExtF();
  });
  // grid query filters (page slicers) - the grid's own queries carry them
  var _f2 = window.fetch;
  window.fetch = function (input, init) {
    try {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      if (/\/bi\/query(\?|$)/.test(url) && init && typeof init.body === "string" && init.body.indexOf(DS) >= 0) {
        var req = JSON.parse(init.body);
        if (req.dataset === DS && (req.measures || []).length >= 10 && ["seg", "s_no"].indexOf((req.dims || [])[0]) >= 0) {
          var f = JSON.stringify(req.filters || []);
          if (f !== JSON.stringify(GRID_FILTERS)) { GRID_FILTERS = req.filters || []; SUBDATA = null; }
        }
        // sg29 (01-Dec-2026, Pinku: "sync the report filter with the Excel grid"): the report's Product hierarchy slicers
        // (SEG / DIV / SUB-DIV / MAJ-CAT / SSN) are sent to the embedded grid, which applies them as its own slicers.
        // Only data queries (with measures) count - the slicer's value lists carry no measures / partial filters.
        if (req.dataset === DS && (req.measures || []).length) {
          var ef = (req.filters || []).filter(function (x) { return EXT_DIMS[x.dim]; });
          if (JSON.stringify(ef) !== JSON.stringify(EXTF)) { EXTF = ef; setTimeout(sendExtF, 0); }
        }
      }
    } catch (e) { /* ignore */ }
    return _f2.apply(this, arguments);
  };
  window.addEventListener("click", function (e) {   // runs after the % conversion (registered later, same phase)
    var b = e.target && e.target.closest && e.target.closest("button"); if (!b || !on()) return;
    var txt = b.textContent.trim();
    if (/^Clear column filters/i.test(txt)) {
      var ct = b.closest("section.card"), tt = ct && ct.querySelector("table.data.tree");
      FILTS[tt ? kindT(tt) : "flat"] = {}; later(); return;
    }
    var th = b.closest("table.data.tree thead th"); if (!th || !th.querySelector("input")) return;
    var t = th.closest("table"), last = t.tHead.rows[t.tHead.rows.length - 1], F = FILTS[kindT(t)];
    if (!COLS_BY[kindT(t)]) return;
    var j = [].indexOf.call(last.cells, th); if (j < 1) return;
    var key = headKeys(t)[j]; if (!key) return;
    if (/^Clear$/i.test(txt)) { delete F[key]; later(); return; }
    if (!/^OK$/i.test(txt)) return;
    var cbs = th.querySelectorAll("input[type=checkbox]");
    if (cbs.length) {   // Excel-style tick list: keep the ticked values (Select all ticked = no filter)
      var all = true, set = {};
      for (var c = 0; c < cbs.length; c++) {
        var lb = ((cbs[c].closest("label") || cbs[c].parentElement).textContent || "").trim();
        if (/^\(Select all\)$/i.test(lb)) continue;
        if (cbs[c].checked) set[lb] = 1; else all = false;
      }
      var srch = th.querySelector("input:not([type=checkbox])");
      if (srch && srch.value.trim()) all = false;   // a search narrows the list like Excel
      if (all) delete F[key]; else F[key] = { set: set };
      later(); return;
    }
    var ins = th.querySelectorAll("input"), lo = parseFloat(String(ins[0] && ins[0].value).replace(/[,\s%]/g, "")), hi = parseFloat(String(ins[1] && ins[1].value).replace(/[,\s%]/g, ""));
    if (!isFinite(lo) && !isFinite(hi)) delete F[key]; else F[key] = [isFinite(lo) ? lo : null, isFinite(hi) ? hi : null];
    later();
  }, true);
  function fmtV(k, v) {
    if (v === null || v === undefined || !isFinite(v)) return "—";
    return PCT[k] ? (v * 100).toFixed(1) + "%" : Math.round(v).toLocaleString("en-IN");
  }
  function subtotals(t) {
    var card = t.closest("section.card"), hasClear = card && [].some.call(card.querySelectorAll("button"), function (b) { return /^Clear column filters/i.test(b.textContent.trim()); });
    var kind = kindT(t), FILT = FILTS[kind];
    if (!hasClear && Object.keys(FILT).length) FILT = FILTS[kind] = {};   // V2Pulse dropped its filters (reload, page change)
    var active = Object.keys(FILT).length > 0;
    var marked = t.querySelectorAll("td.srm-sub");
    if (!active) { for (var m = 0; m < marked.length; m++) { marked[m].classList.remove("srm-sub"); marked[m].removeAttribute("data-sv"); } t.classList.remove("srm-filtered"); return; }
    loadCols(); if (!COLS_BY[kind]) return;
    var sig = JSON.stringify(GRID_FILTERS);
    if (!SUBDATA || SUBDATA.sig !== sig) {
      if (subBusy === sig) return; subBusy = sig;
      origFetch("/api/v1/bi/query", { method: "POST", credentials: "include", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
        body: JSON.stringify({ dataset: DS, dims: GRID_ROWS.concat(["ssn"]), measures: ALLM, filters: GRID_FILTERS, limit: 5000 }) })   // API max 5000
        .then(function (r) { return r.json(); }).then(function (j) {
          var d = j.data || j, cols = (d.columns || []).map(function (c) { return c.key; });
          if (!d.rows || !d.rows.length) { subBusy = ""; return; }   // no data / error: leave V2Pulse's own numbers
          SUBDATA = { sig: sig, rows: (d.rows || []).map(function (r) { var o = {}; cols.forEach(function (c, i) { o[c] = r[i]; }); return o; }) };
          subBusy = ""; later();
        }).catch(function () { subBusy = ""; });
      return;
    }
    var keep = SUBDATA.rows.filter(function (o) {
      for (var k in FILT) {
        var r = FILT[k];
        if (r && r.set) { var tv = o[TXT[k] || k]; if (tv === null || tv === undefined || !r.set[String(tv)]) return false; continue; }
        var v = o[k]; if (v === null || v === undefined || v === "") return false; v = Number(v); if (r[0] !== null && v < r[0] - 1e-9) return false; if (r[1] !== null && v > r[1] + 1e-9) return false;
      }
      return true;
    });
    function agg(list) {
      var s = {}; ALLM.forEach(function (k) { if (!PCT[k]) s[k] = 0; });
      list.forEach(function (o) { for (var k in s) s[k] += Number(o[k]) || 0; });
      for (var p in PCT) s[p] = s[PCT[p][1]] ? s[PCT[p][0]] / s[PCT[p][1]] : null;
      return s;
    }
    var keys = headKeys(t), rows = t.tBodies[0].rows, path = [];
    t.classList.add("srm-filtered");
    for (var i = 0; i < rows.length; i++) {
      var tr = rows[i]; if (tr.cells.length < 3) continue;
      var lab0 = tr.cells[0], list, isTot = i === 0;
      if (isTot) list = keep;
      else if (kind === "flat") break;               // flat sheet: each row is one major category - only the Total changes
      else {
        var pad = parseFloat(getComputedStyle(lab0).paddingLeft) || 0, dep = Math.max(0, Math.round((pad - 8) / 18));
        if (dep >= 3) continue;                       // major categories: V2Pulse shows / hides them itself
        path.length = dep; path[dep] = lab0.textContent.replace(/^[›▸⌄\s]+/, "").trim();
        list = keep.filter(function (o) { for (var q = 0; q <= dep; q++) if (String(o[GRID_ROWS[q]]) !== path[q]) return false; return true; });
      }
      var s = agg(list);
      for (var c = 1; c < tr.cells.length; c++) {
        var k = keys[c]; if (!k) continue;
        var td = tr.cells[c], txt2 = fmtV(k, s[k]);
        if (td.getAttribute("data-sv") !== txt2) td.setAttribute("data-sv", txt2);
        if (!td.classList.contains("srm-sub")) td.classList.add("srm-sub");
      }
      if (isTot) {
        var tl = "SUBTOTAL · " + keep.length.toLocaleString("en-IN") + " of " + SUBDATA.rows.length.toLocaleString("en-IN");
        if (lab0.getAttribute("data-sv") !== tl) lab0.setAttribute("data-sv", tl);
        lab0.classList.add("srm-sub");
      }
    }
  }
  CCSS +=
    "html.srmgrc table.data.tree td.srm-sub{position:relative;color:transparent!important}" +
    "html.srmgrc table.data.tree td.srm-sub *{visibility:hidden}" +
    "html.srmgrc table.data.tree td.srm-sub::after{content:attr(data-sv);position:absolute;inset:0;display:flex;align-items:center;justify-content:flex-end;padding:0 8px;color:#1B2433;font-weight:inherit;white-space:nowrap}" +
    "html.srmgrc table.data.tree tbody tr td:first-child.srm-sub::after{justify-content:flex-start;color:#0E5A2E;font-weight:800}" +
    "html.srmgrc table.data.tree.srm-filtered tbody tr:first-child td{background:#E2F5E9!important;border-bottom-color:#0E7C5A!important}" +
    "html.srmgrc table.data.tree td.srm-p.srm-sub.lo::after{color:#B42318}html.srmgrc table.data.tree td.srm-p.srm-sub.mid::after{color:#8A5A00}html.srmgrc table.data.tree td.srm-p.srm-sub.hi::after{color:#067647}";
  // sg17 (Pinku picture: "add this type of filters and sortings" = the MIS explorer toolbar - Presets, Tree/Detail, Filters,
  // Columns, freeze, outline, Excel filter row): tab 1's grid card shows the MIS explorer /mis/srm-grc-tracker (same data in
  // pieces, REV PR / DC FLR PENDING) in a frame, like the T&A GRC pending report. Only when the server allows the frame
  // (web.py, after a V2Pulse restart) AND this viewer can read the grid (mis.view); otherwise the report's own sheet stays.
  var SX_URL = "/mis/srm-grc-tracker?embed=1", sxOk = null;
  function sxCard() {
    if ((new URLSearchParams(location.search).get("page") || "0") !== "0") return null;
    var hs = document.querySelectorAll("section.card h3");
    // sg25: card renamed to just "LIVE GRC TRACKER" (30-Nov, Pinku); old title still accepted
    for (var i = 0; i < hs.length; i++) if (/^LIVE GRC TRACKER(\s*-\s*ONE LINER.*)?$/.test(hs[i].textContent.trim())) return hs[i].closest("section.card");
    return null;
  }
  function sxFit(card, f) {
    var top = f.getBoundingClientRect().top - card.getBoundingClientRect().top;
    var h = Math.max(420, window.innerHeight - 56 - 40 - (card.firstElementChild ? card.firstElementChild.offsetHeight : 30));
    var padB = parseFloat(getComputedStyle(card).paddingBottom) || 0;
    var n = Math.max(4, Math.ceil((top + h + padB + 12) / 68)), want = "span " + n;
    var start = getComputedStyle(card).gridRowStart, val = (/^\d+$/.test(String(start).trim()) ? start + " / " : "") + want;
    if (card.style.gridRow !== val) card.style.gridRow = val;
    var fill = n * 68 - 12 - top - padB; if (f.style.height !== fill + "px") f.style.height = fill + "px";
  }
  function sxUndo() {   // sg33: the check said no frame - the report's own sheet back
    var card = document.querySelector("iframe.srm-sx"); card = card && card.closest("section.card"); if (!card) return;
    [].forEach.call(card.querySelectorAll("iframe.srm-sx,button.srm-sx-xl"), function (x) { x.remove(); });
    for (var i = 1; i < card.children.length; i++) card.children[i].style.display = "";
    card.style.gridRow = card.getAttribute("data-sx-row") || "";
  }
  function sxEmbed() {
    var card = sxCard(); if (!card) return;
    if (sxOk === null) {
      // sg33 10-Dec-2026 (Pinku: "reload shows the old report view ~5 seconds, then the new view"): the grid frame goes in
      // at once ("y") and the frame / mis.view check runs alongside; any other answer takes the frame out again (sxUndo)
      // and the older paths below run. Before, the report's own sheet stayed up until the check ended.
      sxOk = "y";
      Promise.all([
        fetch("/mis/srm-grc-tracker", { method: "HEAD", credentials: "same-origin" }).then(function (r) { return /sameorigin/i.test(r.headers.get("x-frame-options") || ""); }),
        fetch("/api/v1/mis/srm-grc-tracker/meta", { credentials: "same-origin" }).then(function (r) { return r.ok; })
      ]).then(function (a) { var v = a[1] ? (a[0] ? "y" : "m") : "n"; if (v !== "y") sxUndo(); sxOk = v; later(); },
        function () { sxUndo(); sxOk = "n"; later(); });
    }
    // sg19 (Pinku: "show the filters here in the same report, not another page"): until the restart lets the grid page itself
    // be framed, the frame starts on an MIS address the server already lets V2Pulse frame (/mis/dc-mj-boot - no such page, so
    // the light MIS home) and the MIS app is then switched to the grid in the browser (its own history + popstate render).
    if (sxOk === "m") sxOk = "b";
    if (sxOk === "b" || sxOk === "y") {
      var old = card.querySelector("a.srm-sx-open"); if (old) old.remove();
    }
    if (sxOk === "m") {   // sg18: grid page is readable but the server does not allow the frame yet -> button that opens it
      if (!card.querySelector("a.srm-sx-open") && card.firstElementChild) {
        var hd0 = card.firstElementChild, a = document.createElement("a");
        a.className = "srm-sx-open"; a.href = "/mis/srm-grc-tracker"; a.textContent = "▦ Open Excel grid (freeze, filters, subtotal)";
        a.title = "The full Excel-style grid: Presets, Tree/Detail, Filters, Columns, freeze / unfreeze, TOTAL and SUB TOTAL, Excel download";
        a.style.cssText = "margin-left:auto;margin-right:8px;font-size:12px;font-weight:700;padding:4px 12px;border:1px solid #1F3A93;border-radius:6px;background:#1F3A93;color:#fff;text-decoration:none;white-space:nowrap";
        if (getComputedStyle(hd0).display !== "flex") { hd0.style.display = "flex"; hd0.style.alignItems = "center"; }
        hd0.insertBefore(a, hd0.lastElementChild && hd0.lastElementChild !== hd0.firstElementChild ? hd0.lastElementChild : null);
      }
      return;
    }
    if (sxOk !== "y" && sxOk !== "b") return;
    var f = card.querySelector("iframe.srm-sx");
    if (!f) {
      if (!card.hasAttribute("data-sx-row")) card.setAttribute("data-sx-row", card.style.gridRow || "");
      f = document.createElement("iframe"); f.className = "srm-sx"; f.src = sxOk === "y" ? SX_URL : "/mis/dc-mj-boot?embed=1"; f.title = "LIVE GRC TRACKER - Excel grid";
      // sg33: hidden until loaded and styled (no flash of the MIS side menu inside the frame)
      f.style.cssText = "display:block;width:100%;border:1px solid var(--border,#dde3ea);border-radius:8px;background:#fff;visibility:hidden";
      card.appendChild(f);
      f.addEventListener("load", function () {
        paint2(); f.style.visibility = "";
        if (sxOk === "b" && !f.getAttribute("data-sw")) {
          f.setAttribute("data-sw", "1");
          try {
            var w = f.contentWindow; w.history.replaceState({}, "", SX_URL);
            w.dispatchEvent(new w.PopStateEvent("popstate", { state: {} }));
          } catch (e) { /* not same origin: leave it */ }
        }
        later();
      });
      // Download Excel = the grid's own Excel download (rows, columns, filters and colours on screen)
      var hd = card.firstElementChild, btn = document.createElement("button");
      btn.type = "button"; btn.className = "srm-sx-xl"; btn.textContent = "Download Excel";
      // sg31 (01-Dec-2026, Pinku: "remove Download Excel button"): kept only as an invisible marker (the card's own old
      // download icon next to it stays hidden too); the grid's toolbar download icon is the way to export
      btn.style.cssText = "display:none";
      btn.addEventListener("click", function () {
        var d = null; try { d = f.contentDocument; } catch (e) { d = null; }
        var xb = d && [].filter.call(d.querySelectorAll("button.sx-xlb"), function (b) { return b.offsetParent !== null; })[0];
        if (xb) xb.click(); else { btn.textContent = "Table still loading…"; setTimeout(function () { btn.textContent = "Download Excel"; }, 2500); }
      });
      if (hd) { if (getComputedStyle(hd).display !== "flex") { hd.style.display = "flex"; hd.style.alignItems = "center"; } hd.insertBefore(btn, hd.lastElementChild && hd.lastElementChild !== hd.firstElementChild ? hd.lastElementChild : null); }
    }
    var kids = card.children;
    for (var i = 1; i < kids.length; i++) { var k = kids[i], want = k === f ? "block" : "none"; if (k.style.display !== want) k.style.display = want; }
    var oldDl = card.querySelector("button.srm-sx-xl"); oldDl = oldDl && oldDl.nextElementSibling; if (oldDl && oldDl.style.display !== "none") oldDl.style.display = "none";
    sxFit(card, f);
    var fd = null; try { fd = f.contentDocument; } catch (e) { fd = null; }
    if (fd && fd.head && !fd.getElementById("srm-sx-in")) {   // inside the frame: no MIS header strip, one-line toolbar
      var sx = fd.createElement("style"); sx.id = "srm-sx-in";
      sx.textContent = "header.mast{display:none!important}.content{padding:4px 6px 4px!important}" +
        ".side,#pa-root{display:none!important}.app{grid-template-columns:minmax(0,1fr)!important}" +   // sg33: no side menu while the page draws
        ".sx-tb{gap:4px!important;flex-wrap:nowrap!important}.sx-tb .lbl{display:none!important}.sx-tb input[type=search],.sx-tb input[type=text]{width:120px!important;min-width:0!important}" +
        ".sx-tb .btn.sm{padding-left:7px!important;padding-right:7px!important}" +
        // sg20 (Pinku picture "fix this"): the heading hover buttons (freeze, move, +, x, rename) took the navy heading's white
        // text colour on their white background = empty boxes. Navy icons on white, blue on hover.
        // (more specific than the grid's own html[data-srmgrc] table.sx thead th .ic button {color:#fff!important})
        "html[data-srmgrc] body table.sx thead tr th div.ic button{color:#1F3A93!important;background:#fff!important;border:1px solid #9FB0D6!important;opacity:1!important}" +
        "html[data-srmgrc] body table.sx thead tr th div.ic button svg{stroke:currentColor!important}" +
        "html[data-srmgrc] body table.sx thead tr th div.ic button:hover{color:#fff!important;background:#1F3A93!important;border-color:#1F3A93!important}" +
        "html[data-srmgrc] body table.sx thead tr th div.ic button.rm:hover{background:#B42318!important;border-color:#B42318!important}" +
        // sg22: the % cells' colour class "sx-pg" is also the pager's class (.sx-pg{display:inline-flex}) - that made each %
        // cell a 40 px box: see-through TOTAL / SUB TOTAL % (rows showed behind) and the filter-row arrow out of line
        "html[data-srmgrc] body table.sx td.sx-pg{display:table-cell!important;margin-left:0!important;gap:0!important}" +
        // 01-Dec-2026 (Pinku: "remove full screen option"): the grid's Full screen button is not shown in the report
        "html[data-srmgrc] body button[title^='Full screen'],button[title^='Full screen']{display:none!important}";   // sg33: also without the navy theme
      fd.head.appendChild(sx);
    }
  }
  function paint2() {
    if (on()) sxEmbed();
    if (on() && document.querySelector("table.data.tree")) loadCols();   // column list needed when a filter's OK is pressed
    pctHint();
    var tg = document.querySelectorAll("table.data.tree");
    for (var ti = 0; ti < tg.length; ti++) if (tg[ti].tHead && tg[ti].tBodies[0]) subtotals(tg[ti]);
    if (!on()) return;
    if (!document.getElementById("srmgrc-css2")) { var s = document.createElement("style"); s.id = "srmgrc-css2"; s.textContent = CCSS; document.head.appendChild(s); }
    noLevelBar();
    chart("col", COL_T, drawCol);
    chart("bar", BAR_T, drawBar);
  }

  window.addEventListener("resize", function () { later(); });
  var tmr = null;
  // sg30: the report may answer a cleared slicer from its cache (no new query) - so also watch the Product hierarchy
  // button: when it reads "All", the grid's SEG / DIV / SUB-DIV / MAJ-CAT / SSN slicers are cleared too
  function syncAll() {
    if (!on() || !EXTF || !EXTF.length) return;
    var b = [].filter.call(document.querySelectorAll("button"), function (x) { return /^Product hierarchy\s*:/.test(x.textContent.trim()); })[0];
    if (b && /:\s*All\s*$/.test(b.textContent.trim())) { EXTF = []; sendExtF(); }
  }
  // sg33: at most 120 ms after a change (was 120 ms after the page went quiet - started the grid frame seconds late)
  function later() { if (!tmr) tmr = setTimeout(function () { tmr = null; paint(); paint2(); syncAll(); }, 120); }
  new MutationObserver(later).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", later);
  later();
})();
