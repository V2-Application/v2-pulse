/* pulse-bmppt.js (bp7 25-Nov: FLOOR PENDING blocks named "FLOOR PENDING - x" -> heading FLOOR PENDING over TOTAL | > 3 DAYS | > 7 DAYS; bp5: + FLOOR PENDING two-level heading; bp4: opens on totals; From / To dates filter only when picked) - B&M DASHBOARD: PPT date filter in the table bar (next to "Rows by ... Reset").   23-Nov-2026
   Only on the B&M DASHBOARD report (id 6297b3ba-...), only on tables that have the PRESENTATION columns.
   Picking dates changes ONLY the PRESENTATION columns of that table; every other column stays as V2Pulse shows it:
     TTL PPT                          -> PPTs received From .. To            (SRM portal, not rejected)
     PPT REC MTD                      -> PPTs received 1st of To's month .. To
     TTL PPT PEND FOR PASS > 2 DAY'S  -> PPTs received From .. To that are still pending in SRM routing today, > 2 days old
   Data: POST /api/v1/bi/query on dataset bm_ppt_daily (V2RETAIL.PULSE.V_BM_PPT_DAILY), grouped by SEG and DIV.
   Opens with empty dates = V2Pulse's own totals. Pick both dates to filter; empty a date to go back. Not remembered.
   Loaded from index.html: <script defer src="/assets/pulse-bmppt.js?v=..."></script>. Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulseBmPpt) return;
  window.__pulseBmPpt = true;
  var RID = "6297b3ba";
  var DS = "bm_ppt_daily";
  var KEY = "pulse.bmppt.range";
  var COLS = { ttl: "TTLPPT", mtd: "PPTRECMTD", pend: "TTLPPTPENDFORPASS2DAYS" };
  var state = { from: "", to: "", data: null, busy: false, err: "" };
  // opens with NO dates = V2Pulse's own totals; the filter applies only after both dates are picked (not remembered)
  try { sessionStorage.removeItem(KEY); } catch (e) { /* */ }

  var norm = function (t) { return String(t || "").toUpperCase().replace(/[^A-Z0-9]/g, ""); };
  var onPage = function () { return location.pathname.indexOf(RID) >= 0; };
  var pad = function (n) { return (n < 10 ? "0" : "") + n; };
  var iso = function (d) { return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); };
  var show = function (s) { return s ? s.slice(8, 10) + "-" + s.slice(5, 7) + "-" + s.slice(0, 4) : ""; };
  var fmt = function (n) { return n == null ? "—" : Number(n).toLocaleString("en-IN", { maximumFractionDigits: 0 }); };

  function csrf() { var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/); return m ? decodeURIComponent(m[1]) : ""; }
  function q(dims, measures, filters) {
    return fetch("/api/v1/bi/query", { method: "POST", credentials: "include",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
      body: JSON.stringify({ dataset: DS, dims: dims, measures: measures, filters: filters, limit: 500 }) })
      .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error((j && (j.detail || j.error)) || ("HTTP " + r.status)); return j; }); })
      .then(function (j) {
        // /bi/query: {data: {columns: [{key, kind}...], rows: [[dim..., measure...], ...]}} -> objects keyed by field key
        var d = j && j.data !== undefined ? j.data : j, cols = (d && d.columns) || [];
        return ((d && d.rows) || []).map(function (r) { var o = {}; cols.forEach(function (c, i) { o[c.key] = r[i]; }); return o; });
      });
  }
  function val(row, k) { return row[k]; }

  function load() {
    if (!state.from || !state.to) { state.data = null; state.err = ""; paint(); bar(); return; }
    state.busy = true; state.err = ""; bar();
    var to = new Date(state.to + "T00:00:00"), mStart = iso(new Date(to.getFullYear(), to.getMonth(), 1));
    var rng = [{ dim: "ppt_date", op: "between", values: [state.from, state.to] }];
    var mtd = [{ dim: "ppt_date", op: "between", values: [mStart, state.to] }];
    var lv = [["seg", "division"], ["seg"], []];
    var jobs = [];
    lv.forEach(function (dims) { jobs.push(q(dims, ["ppt_rec", "pend_gt2"], rng)); jobs.push(q(dims, ["ppt_rec"], mtd)); });
    Promise.all(jobs).then(function (res) {
      var map = {};
      var put = function (lab, k, v) { lab = norm(lab); if (!map[lab]) map[lab] = { ttl: 0, mtd: 0, pend: 0 }; map[lab][k] += Number(v || 0); };
      lv.forEach(function (dims, i) {
        var a = res[2 * i], b = res[2 * i + 1];
        var lab = function (r) { return dims.length ? val(r, dims[dims.length - 1]) : "TOTAL"; };
        a.forEach(function (r) { put(lab(r), "ttl", val(r, "ppt_rec")); put(lab(r), "pend", val(r, "pend_gt2")); });
        b.forEach(function (r) { put(lab(r), "mtd", val(r, "ppt_rec")); });
      });
      state.data = map; state.busy = false; bar(); paint();
    }).catch(function (e) { state.busy = false; state.err = String(e.message || e); state.data = null; bar(); paint(); });
  }

  function tables() {
    var out = [];
    document.querySelectorAll("table").forEach(function (t) {
      var txt = norm(t.tHead ? t.tHead.textContent : "");
      if (txt.indexOf("PRESENTATION") >= 0 && txt.indexOf(COLS.ttl) >= 0) out.push(t);
    });
    return out;
  }
  // td index of each PRESENTATION column, from the last header row
  function colIndex(t) {
    var rows = t.tHead ? t.tHead.rows : [];
    if (!rows.length) return null;
    var last = rows[rows.length - 1], ths = Array.prototype.slice.call(last.cells);
    var body = t.tBodies[0] && t.tBodies[0].rows[0];
    var nTd = body ? body.cells.length : ths.length + 1;
    var off = nTd - ths.length;          // 1 when the row-label heading spans the header rows
    var idx = {};
    ths.forEach(function (th, i) {
      var n = norm(th.getAttribute("data-gxo") || th.textContent);
      Object.keys(COLS).forEach(function (k) { if (n.indexOf(COLS[k]) === 0 && idx[k] == null && (k !== "ttl" || n === COLS.ttl || n.length <= COLS.ttl.length + 2)) idx[k] = i + off; });
    });
    return idx;
  }
  function rowLabel(tr) {
    var c = tr.cells[0]; if (!c) return "";
    var t = (c.textContent || "").replace(/[›‹>▸▾▶▼+\-−]/g, " ").trim();
    return norm(/^(TOTAL|SUBTOTAL)/i.test(t) ? "TOTAL" : t);
  }
  var painting = false;
  function paint() {
    if (painting) return; painting = true;
    try {
      tables().forEach(function (t) {
        var idx = colIndex(t); if (!idx) return;
        var all = [].concat(Array.prototype.slice.call(t.tBodies[0] ? t.tBodies[0].rows : []), Array.prototype.slice.call(t.tFoot ? t.tFoot.rows : []));
        all.forEach(function (tr) {
          var lab = rowLabel(tr), d = state.data && (state.data[lab] || { ttl: 0, mtd: 0, pend: 0 });
          Object.keys(idx).forEach(function (k) {
            var td = tr.cells[idx[k]]; if (!td) return;
            if (state.data) {
              if (!td.hasAttribute("data-bmppt-orig")) td.setAttribute("data-bmppt-orig", td.textContent);
              var v = fmt(d[k]); if (td.textContent !== v) td.textContent = v;
              td.title = "PPT dates " + show(state.from) + " to " + show(state.to);
              td.style.fontStyle = "italic";
            } else if (td.hasAttribute("data-bmppt-orig")) {
              var o = td.getAttribute("data-bmppt-orig"); td.removeAttribute("data-bmppt-orig");
              if (td.textContent !== o) td.textContent = o; td.title = ""; td.style.fontStyle = "";
            }
          });
        });
      });
    } finally { painting = false; }
  }

  // the filter, in the table's "Rows by ... Reset" bar
  function presetRange(k) {
    var n = new Date(), d0 = new Date(n.getFullYear(), n.getMonth(), n.getDate()), day = function (x) { return new Date(d0.getFullYear(), d0.getMonth(), d0.getDate() + x); };
    switch (k) {
      case "today": return [iso(d0), iso(d0)];
      case "yday": return [iso(day(-1)), iso(day(-1))];
      case "7d": return [iso(day(-7)), iso(day(-1))];
      case "mtd": return [iso(new Date(n.getFullYear(), n.getMonth(), 1)), iso(d0)];
      case "lm": return [iso(new Date(n.getFullYear(), n.getMonth() - 1, 1)), iso(new Date(n.getFullYear(), n.getMonth(), 0))];
    }
    return ["", ""];
  }
  function setRange(a, b) {
    if (a && b && a > b) { var x = a; a = b; b = x; }
    state.from = a || ""; state.to = b || "";
    load();
  }
  function findBar(t) {
    // the bar holding the "Reset" button that sits above this table (TreeTable root's first child)
    var el = t;
    for (var i = 0; i < 8 && el; i++) {
      el = el.parentElement; if (!el) break;
      var btns = el.querySelectorAll("button");
      for (var j = 0; j < btns.length; j++) if (/^\s*Reset\s*$/i.test(btns[j].textContent) && !t.contains(btns[j])) return btns[j].parentElement;
    }
    return null;
  }
  function bar() {
    tables().forEach(function (t) {
      var host = findBar(t); if (!host) return;
      var box = host.querySelector(".bmppt-bar");
      if (!box) {
        box = document.createElement("span");
        box.className = "bmppt-bar";
        // a pill like the "1. SEG" / "2. DIV" chips: copy that chip's own border, radius, background and height
        var chip = null;
        host.querySelectorAll("button, span, div").forEach(function (el) {
          if (!chip && el !== host && /^\s*1\.\s*\S/.test(el.textContent || "") && el.textContent.length < 40 && el.getBoundingClientRect().height > 0) chip = el;
        });
        var cs = chip ? getComputedStyle(chip) : null;
        var bc = cs && cs.borderTopWidth !== "0px" ? cs.borderTopColor : "var(--border,#cfd6e4)";
        var bg = cs && cs.backgroundColor && cs.backgroundColor !== "rgba(0, 0, 0, 0)" ? cs.backgroundColor : "transparent";
        var rad = cs && parseFloat(cs.borderTopLeftRadius) > 0 ? cs.borderTopLeftRadius : "999px";
        var h = chip ? Math.max(26, Math.round(chip.getBoundingClientRect().height)) : 28;
        box.style.cssText = "display:inline-flex;align-items:center;gap:6px;margin-left:12px;padding:0 6px 0 12px;white-space:nowrap;" +
          "border:1px solid " + bc + ";border-radius:" + rad + ";background:" + bg + ";height:" + h + "px;font-size:12px;line-height:1";
        var inp = "height:" + (h - 6) + "px;padding:0 6px;font-size:12px;border:1px solid var(--border,#d9dee8);border-radius:" + rad + ";background:var(--surface,#fff);color:inherit;min-height:0";
        box.innerHTML = '<span style="font-weight:600;white-space:nowrap">PPT DATE</span>' +
          '<input type="date" class="bmppt-from" style="' + inp + '" aria-label="PPT date from">' +
          '<span class="muted" style="white-space:nowrap">to</span>' +
          '<input type="date" class="bmppt-to" style="' + inp + '" aria-label="PPT date to">' +
          '<span class="bmppt-msg muted" style="white-space:nowrap"></span>';
        host.appendChild(box);
        var f = box.querySelector(".bmppt-from"), to = box.querySelector(".bmppt-to");
        // both dates set -> filter; either date emptied -> back to V2Pulse's own numbers
        var go = function () { if (f.value && to.value) setRange(f.value, to.value); else if (!f.value || !to.value) { if (state.from || state.to) setRange("", ""); } };
        f.addEventListener("change", go); to.addEventListener("change", go);
      }
      var fi = box.querySelector(".bmppt-from"), ti = box.querySelector(".bmppt-to");
      if (document.activeElement !== fi && fi.value !== state.from) fi.value = state.from;
      if (document.activeElement !== ti && ti.value !== state.to) ti.value = state.to;
      var msg = box.querySelector(".bmppt-msg");
      var m = state.busy ? "loading..." : state.err ? ("PPT filter: " + state.err) : "";
      if (msg.textContent !== m) msg.textContent = m;
    });
  }

  /* bp5 (24-Nov-2026): two-level heading like the Excel - one "FLOOR PENDING" cell drawn ABOVE the three blocks
     TOTAL | > 3 DAYS | > 7 DAYS (each PO CNT / QTY / VAL). V2Pulse draws one row of block headings only, so this adds a
     row on top of the table head, spanning exactly those three blocks (re-drawn when a block is folded or hidden), and
     shifts the two sticky heading rows down by its height. Nothing else in the table is touched. */
  var GROUPS = [{ label: "FLOOR PENDING", bands: ["TOTAL", "> 3 DAYS", "> 7 DAYS"] }];
  /* bp7 (25-Nov-2026, user: "old UI FLOOR PENDING - TOTAL / - > 3 DAYS / - > 7 DAYS -> new UI FLOOR PENDING over TOTAL | > 3 DAYS |
     > 7 DAYS"): the blocks are now named "FLOOR PENDING - <x>" - match them too, and show only "<x>" in the block heading
     (centred) under the one FLOOR PENDING cell. */
  var PFX = /^FLOOR PENDING\s*-\s*/;
  var bandName = function (th) { return String(th.textContent || "").replace(/^\s*[▾▸]\s*/, "").replace(/\s*\(\d+\)\s*$/, "").trim().toUpperCase().replace(PFX, ""); };
  function shortLabel(th) {
    var w = document.createTreeWalker(th, NodeFilter.SHOW_TEXT, null), n;
    while ((n = w.nextNode())) { if (/FLOOR PENDING\s*-\s*/i.test(n.nodeValue)) n.nodeValue = n.nodeValue.replace(/FLOOR PENDING\s*-\s*/i, ""); }
    th.classList.add("bm-sub-grp");
  }
  function css() {
    if (document.getElementById("bm-super-css")) return;
    var s = document.createElement("style"); s.id = "bm-super-css";
    s.textContent =
      "table.bm-has-super thead tr.bm-super th{position:sticky;top:0;z-index:3;white-space:nowrap;padding:3px 6px;background:var(--surface,#fff)}" +
      "table.bm-has-super thead tr.bm-super th.bm-super-first{left:0;z-index:4}" +
      "table.bm-has-super thead tr.bm-super th.bm-super-grp{text-align:center;font-weight:700;letter-spacing:.02em;border-left:2px solid var(--border);border-right:2px solid var(--border);border-bottom:1px solid var(--border)}" +
      "table.bm-has-super thead tr:nth-child(2) th{top:var(--bms,0px)!important}" +
      "table.bm-has-super thead tr:nth-child(3) th{top:calc(var(--bms,0px) + var(--bmb,0px))!important}" +
      "table.bm-has-super thead th.bm-sub-grp{text-align:center}";
    document.head.appendChild(s);
  }
  var drawing = false;
  function supers() {
    if (drawing) return; drawing = true;
    try {
      document.querySelectorAll("table.tree").forEach(function (t) {
        var head = t.tHead; if (!head) return;
        var old = head.querySelector("tr.bm-super");
        var real = Array.prototype.filter.call(head.rows, function (r) { return !r.classList.contains("bm-super"); });
        var br = real.length >= 2 ? real[0] : null;
        var cells = br ? Array.prototype.slice.call(br.cells) : [];
        var names = cells.map(bandName);
        var hit = -1, g = GROUPS[0];
        for (var i = 1; i + g.bands.length <= cells.length; i++) {
          var okSeq = true;
          for (var j = 0; j < g.bands.length; j++) if (names[i + j] !== g.bands[j]) { okSeq = false; break; }
          if (okSeq) { hit = i; break; }
        }
        if (hit < 0) { if (old) old.remove(); t.classList.remove("bm-has-super"); return; }
        var span = function (a, b) { var n = 0; for (var k = a; k < b; k++) n += cells[k].colSpan || 1; return n; };
        var end = hit + g.bands.length;
        for (var q = hit; q < end; q++) if (PFX.test(String(cells[q].textContent || "").replace(/^\s*[▾▸]\s*/, "").trim().toUpperCase()) || !cells[q].classList.contains("bm-sub-grp")) shortLabel(cells[q]);
        var sig = [span(0, 1), span(1, hit), span(hit, end), span(end, cells.length)].join(",");
        if (!old || old.getAttribute("data-sig") !== sig || head.firstElementChild !== old) {
          if (old) old.remove();
          css();
          var tr = document.createElement("tr"); tr.className = "bm-super"; tr.setAttribute("data-sig", sig);
          var mk = function (n, txt, cls) { if (n <= 0) return null; var th = document.createElement("th"); th.colSpan = n; if (cls) th.className = cls; th.textContent = txt || ""; tr.appendChild(th); return th; };
          mk(span(0, 1), "", "bm-super-first");
          mk(span(1, hit), "", "");
          var grp = mk(span(hit, end), g.label, "bm-super-grp");
          if (grp) { var bg = getComputedStyle(cells[hit]).backgroundColor; if (bg && bg !== "rgba(0, 0, 0, 0)") grp.style.background = bg; }
          mk(span(end, cells.length), "", "");
          head.insertBefore(tr, head.firstChild);
          t.classList.add("bm-has-super");
        }
        var sh = head.firstElementChild.offsetHeight, bh = br.offsetHeight;
        if (t.style.getPropertyValue("--bms") !== sh + "px") t.style.setProperty("--bms", sh + "px");
        if (t.style.getPropertyValue("--bmb") !== bh + "px") t.style.setProperty("--bmb", bh + "px");
      });
    } finally { drawing = false; }
  }

  var timer = null;
  function tick() {
    timer = null;
    if (!onPage()) return;
    bar(); if (state.data) paint();
    supers();
  }
  new MutationObserver(function () { if (painting || drawing || timer) return; timer = setTimeout(tick, 120); })
    .observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  var lastPath = "";
  setInterval(function () { if (location.pathname !== lastPath) { var was = lastPath; lastPath = location.pathname; if (was && state.from) { state.from = ""; state.to = ""; state.data = null; state.err = ""; } tick(); } }, 700);
})();
