/* pulse-drill.js - 03-Dec-2026: CLICK A TABLE ROW -> POP-UP DETAIL TABLE, set per dashboard (request: Anupam, Inventory Summary).
   Any dynamic report can turn it on for one of its TABLE visuals by adding a "drill" block to that visual in the report
   definition (Designer JSON / PUT /api/v1/bi/reports/<id>). No server change; the Designer keeps the block on save.

     "drill": {
       "title": "HU detail - {line_label}",                 // {key} = a field of the clicked row or of the detail rows
       "when": {"measure": "prd_hu", "gt": 0},              // optional: only these rows open a pop-up (see below)
       "dims": ["hu_no", "hu_label", "hier"],               // detail columns (fields of the SAME dataset)
       "measures": ["hu_qty", "hu_val", "prd_age"],
       "passFilters": true,                                 // default true: page filters + slicers + report filters
       "rowDims": ["row_no"],                               // optional: which clicked-row fields filter the detail
       "filters": [{"dim": "x", "op": "in", "values": ["A"]}],   // optional: extra fixed filters
       "sort": {"by": "hu_val", "dir": "desc"},             // optional; the user can also click a heading
       "limit": 5000                                        // optional, 1..5000; reports in NO_LIMIT below load every line (dr8)
     }

   - Click: the filters are the ones the table itself last used (page filters, slicers, report filters, cross-filter)
     plus "<field> in [value]" for every grouping field of the clicked row, hidden columns too (e.g. row_no).
     rowDims narrows that to the fields listed. Blank row values are skipped (the server ignores them anyway).
   - "when": {dim|measure: key, notNull | in:[..] | notIn:[..] | gt | ge | lt | le | eq | ne: value}; a list = all must hold.
     If the key is a column of the table, rows that fail are not clickable (no pointer). If it is not (e.g. a dim like
     hu_line that the table does not group by), every row is clickable and detail rows that fail it are dropped.
   - {key} in the title is filled from the clicked row; a dataset field that is not in the row is fetched with the
     detail (it must have one value per clicked row, e.g. line_label) and not shown as a column.
   - Pop-up: sortable headings, Find box, Total row (sum measures only), "Download Excel" (.xlsx of the loaded rows),
     Esc / x / click outside to close. Clicks on the table's own buttons, inputs and links are left alone, as is
     a row click while text is being selected. The table's own row click (cross-filter) is replaced on drill tables.
   Plain tables only (the Total row and "Rows by" tree tables are skipped). Designer (/edit) is left alone.
   dr4 (24-Dec-2026): "Download Excel" on the card details panels of LORRY RUNNING KM and FLEET - Vehicle Online Paper Master
   (PANEL_DL, at the end).
   Loaded from index.html: <script defer src="/assets/pulse-drill.js?v=20261203dr1"></script>. Undo: remove the tag.

   dr2 (16-Dec-2026): CLICK A NUMBER IN A "ROWS BY" TREE TABLE -> POP-UP OF THE LINES BEHIND IT (request: Sourcing >
   B&M > Y&N, KARMA REVIEW GAP - B&M: click TTL NOT FILLED / ON LEAVE to see who). Per column, on the tree visual:

     "cellDrill": {
       "not_filled": {"title": "NOT FILLED - {__row}", "when": {"measure": "not_filled", "gt": 0},
                      "dims": ["employee", "desg", "rpt_manager"], "sort": {"by": "employee", "dir": "asc"}}
     }

   Same keys as "drill" above. The filters are the tree's own (page filters, slicers, row-heading filters, the leaf
   level's column filters) plus "<level> in [value]" for the clicked row's path; the Total row has no path. A cell
   showing 0 or — is not clickable. CELL_DRILL below holds built-in blocks per report id + visual id, used when the
   report definition has none (so the B&M report needs no definition change). */
(function () {
  "use strict";
  if (window.__pulseDrill) return;
  window.__pulseDrill = true;

  var MAX = 5000;
  // dr8 (29-Dec-2026, request: Anupam): reports whose pop-ups load every line, whatever "limit" the drill block has saved.
  // FULL_MAX = TABLE_MAX_ROWS of /bi/query (modules/bi.py). Largest list on 29-Dec: DK04 INTRANSIT, 63,585 lines.
  var FULL_MAX = 100000;
  var NO_LIMIT = { "05fa15fe-8cd7-4ee0-a1b8-50304c088719": 1 };      // Inventory Summary
  var CHUNK = 3000;                       // table rows drawn at a time; the rest are added while scrolling
  var cache = {};                         // request body -> {t, data}
  var CACHE_MS = 60000;

  // dr2: built-in tree cell drills, report id -> visual id -> measure key -> drill block (see the header)
  var EMP_COLS = ["employee", "ho_scope", "dept", "sub_dept_1", "loc", "desg", "rpt_manager", "attendance", "yn_hrs_text"];
  var CELL_DRILL = {
    // Sourcing > B&M > Y&N: KARMA REVIEW GAP - B&M, HO-DEPT-SUMMARY tab (dataset karma_review_gap_bm, one row per employee a day)
    "3565e589-0694-4307-ad6e-3ab061491382": {
      "ho_grid": {
        "not_filled": { title: "NOT FILLED - {__row}", when: { measure: "not_filled", gt: 0 }, dims: EMP_COLS,
                        measures: ["yn_hrs_l7d"], sort: { by: "employee", dir: "asc" } },
        "on_leave":   { title: "ON LEAVE - {__row}", when: { measure: "on_leave", gt: 0 }, dims: EMP_COLS,
                        measures: ["yn_hrs_l7d"], sort: { by: "employee", dir: "asc" } }
      }
    }
  };

  // dr3 (23-Dec-2026, Pinku, LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT): built-in ROW drills, report id -> visual id ->
  // drill block, used when the visual has no "drill" of its own. Two more keys:
  //   "rowDetail": {key, dims, measures, title, labels} - a row of the pop-up opens a detail card of that record (all the
  //                listed fields, fetched with "<key> in [value]"), with "Back to the list".
  //   "detailOnly": true (+ key / dims / measures / title / labels on the block itself) - the table row opens the detail
  //                card straight away (a table that already has one row per record).
  var SEP_ALL = ["emp", "emp_nm", "desgn", "dept", "sub_dept", "loc", "loc_nm", "loc_type", "old_new", "sep_date", "lpunch", "bucket"];
  var SEP_DETAIL = { key: "emp", title: "{emp_nm} ({emp})", dims: SEP_ALL, measures: ["max_age"], labels: { max_age: "AGEING (DAYS)" } };
  var ROW_DRILL = {
    // HR > ATTENDANCE: LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT - Dashboard (dataset hr_sep_ageing_gap)
    "1694b645-bed4-49d7-bb24-f3f30f388ac7": {
      // Summary > DEPT. / SUB.-DEPT. wise: a row -> its employees -> an employee -> the detail card
      "v10": { title: "Employees separated late - {dept} › {sub_dept}", dims: ["emp", "emp_nm", "desgn", "loc", "loc_nm", "sep_date", "lpunch", "bucket"],
               measures: ["max_age"], sort: { by: "max_age", dir: "desc" }, rowDetail: SEP_DETAIL },
      // Employee wise: a row is one employee -> the detail card
      "v11": Object.assign({ detailOnly: true }, SEP_DETAIL)
    }
  };
  function drillOf(v) {
    if (v && v.drill) return v.drill;
    var r = ROW_DRILL[reportId()];
    return (r && v && r[v.id]) || null;
  }

  function onReport() { return /^\/reports\/dynamic\/[^\/]+\/?$/.test(location.pathname); }
  function reportId() { var m = /^\/reports\/dynamic\/([^\/]+)\/?$/.exec(location.pathname); return m ? m[1] : ""; }

  /* ---------- the clicked row: read it from the table's React props ---------- */
  function fiberOf(el) {
    for (var k in el) if (k.indexOf("__reactFiber") === 0) return el[k];
    return null;
  }
  function ctxOf(tr) {
    var f = fiberOf(tr);
    if (!f) return null;
    var key = f.key, res = null, tbl = null, vis = null;
    for (var i = 0; f && i < 30; i++, f = f.return) {
      var p = f.memoizedProps;
      if (!p || typeof p !== "object") continue;
      if (!res && p.res && p.res.columns && p.res.rows) { res = p.res; tbl = p.tbl || null; }
      if (p.v && p.ds && Array.isArray(p.filters)) { vis = p; break; }
    }
    if (!res || !vis || !vis.v || vis.v.type !== "table") return null;
    var dr = drillOf(vis.v);
    if (!dr) return null;
    var v = dr === vis.v.drill ? vis.v : Object.assign({}, vis.v, { drill: dr });
    return { key: key, res: res, tbl: tbl, v: v, ds: vis.ds, filters: vis.filters };
  }
  function txt(el) { return (el.textContent || "").replace(/\s+/g, " ").trim(); }
  function same(v, cell) {
    if (v === null || v === undefined || v === "") return cell === "" || cell === "—" || cell === "-";
    var s = String(v).replace(/\s+/g, " ").trim();              // dr3: the cell text has its spaces collapsed ("DEEPAK  KUMAR")
    return s === cell || /^\d{4}-\d{2}-\d{2}/.test(s);          // dates are shown formatted
  }
  function rowFits(c, row, cells) {
    var cols = c.res.columns, at = {};
    cols.forEach(function (x, i) { at[x.key] = i; });
    var vis = c.tbl && Array.isArray(c.tbl.visible) ? c.tbl.visible : null;
    if (vis && vis.length === cells.length) {                       // cells line up with the visible columns
      for (var j = 0; j < vis.length; j++) {
        var i = at[vis[j]];
        if (i !== undefined && cols[i].kind === "dim" && !same(row[i], cells[j])) return false;
      }
      return true;
    }
    var hidden = c.v.hiddenCols || [];
    for (var k = 0; k < cols.length; k++) {
      if (cols[k].kind !== "dim" || hidden.indexOf(cols[k].key) >= 0) continue;
      var v = row[k];
      if (v === null || v === undefined || v === "" || /^\d{4}-\d{2}-\d{2}/.test(String(v))) continue;
      if (cells.indexOf(String(v).replace(/\s+/g, " ").trim()) < 0) return false;
    }
    return true;
  }
  function rowOf(c, tr) {
    var rows = c.res.rows;
    var cells = [].map.call(tr.children, txt);
    if (/^total$/i.test(cells[0] || "") || /^total$/i.test(cells[1] || "")) return null;
    if (!c.res.columns.some(function (x) { return x.kind === "dim"; })) return null;
    var i = Number(c.key);
    if (c.key != null && isFinite(i) && rows[i] && rowFits(c, rows[i], cells)) return rows[i];
    var hit = null;
    for (var j = 0; j < rows.length; j++) {
      if (rowFits(c, rows[j], cells)) { if (hit) return null; hit = rows[j]; }   // ambiguous -> no pop-up
    }
    return hit;
  }
  function asObj(cols, row) {
    var o = {};
    cols.forEach(function (c, i) { o[c.key] = row[i]; });
    return o;
  }

  /* ---------- "when" ---------- */
  function conds(w) { return !w ? [] : Array.isArray(w) ? w : [w]; }
  function test(cd, v) {
    var blank = v === null || v === undefined || v === "";
    if (cd.notNull && blank) return false;
    if (cd.isNull && !blank) return false;
    if (cd.in && cd.in.map(String).indexOf(String(v)) < 0) return false;
    if (cd.notIn && cd.notIn.map(String).indexOf(String(v)) >= 0) return false;
    var n = Number(v || 0);
    if ("gt" in cd && !(n > cd.gt)) return false;
    if ("ge" in cd && !(n >= cd.ge)) return false;
    if ("lt" in cd && !(n < cd.lt)) return false;
    if ("le" in cd && !(n <= cd.le)) return false;
    if ("eq" in cd && String(v) !== String(cd.eq) && !(n === Number(cd.eq))) return false;
    if ("ne" in cd && (String(v) === String(cd.ne) || n === Number(cd.ne))) return false;
    return true;
  }
  function condKey(cd) { return cd.dim || cd.measure; }
  function rowAllowed(dr, obj) {                     // conditions on columns the table has
    return conds(dr.when).every(function (cd) { return !(condKey(cd) in obj) || test(cd, obj[condKey(cd)]); });
  }

  /* ---------- query ---------- */
  function csrf() { var m = /(?:^|;\s*)pulse_csrf=([^;]+)/.exec(document.cookie); return m ? decodeURIComponent(m[1]) : ""; }
  function query(body) {
    var k = JSON.stringify(body), hit = cache[k];
    if (hit && Date.now() - hit.t < CACHE_MS) return Promise.resolve(hit.data);
    return fetch("/api/v1/bi/query", {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() }, body: k
    }).then(function (r) {
      return r.text().then(function (t) {
        var j = null; try { j = t ? JSON.parse(t) : null; } catch (e) { /* not JSON */ }
        if (!r.ok) {
          var d = j && (j.detail || j.title || (j.error && j.error.message));
          throw new Error(typeof d === "string" ? d : "V2Pulse answered " + r.status);
        }
        var data = j && j.data ? j.data : j;
        cache[k] = { t: Date.now(), data: data };
        return data;
      });
    });
  }

  /* ---------- formatting ---------- */
  var nf0 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
  var nf1 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 1 });
  var nf2 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
  function fmt(v, f, kind) {
    if (v === null || v === undefined || v === "") return "—";
    if (kind === "dim") {
      var s = String(v), d = /^(\d{4})-(\d{2})-(\d{2})(?:$|[ T])/.exec(s);
      return d && s.length <= 19 ? d[3] + "-" + d[2] + "-" + d[1] : s;
    }
    var n = Number(v);
    if (!isFinite(n)) return String(v);
    if (f === "pct") return nf1.format(n * 100) + "%";
    if (f === "count" || f === "int" || f === "inr" || f === "money") return nf0.format(n);
    return Number.isInteger(n) ? nf0.format(n) : Math.abs(n) < 10 ? nf2.format(n) : nf1.format(n);
  }
  function esc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

  /* ---------- pop-up ---------- */
  var css = document.createElement("style");
  css.textContent =
    ".pdr-bk{position:fixed;inset:0;background:rgba(15,23,42,.45);z-index:9000;display:flex;align-items:center;justify-content:center;padding:24px}" +
    ".pdr-md{background:var(--surface,#fff);color:inherit;border-radius:10px;box-shadow:0 20px 50px rgba(0,0,0,.3);width:min(1200px,96vw);max-height:90vh;display:flex;flex-direction:column;border-top:3px solid var(--brand,#1d4ed8)}" +
    ".pdr-hd{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:10px 14px;border-bottom:1px solid var(--border,#e5e7eb)}" +
    ".pdr-hd strong{font-size:14px}.pdr-hd .pdr-sp{flex:1}.pdr-hd .muted{font-size:12px}" +
    ".pdr-hd input{font-size:12px;padding:3px 8px;border:1px solid var(--border,#d1d5db);border-radius:6px;width:180px;background:transparent;color:inherit}" +
    ".pdr-hd button{font-size:12px;padding:3px 10px;border:1px solid var(--border,#d1d5db);border-radius:6px;background:transparent;color:inherit;cursor:pointer}" +
    ".pdr-hd button:disabled{opacity:.5;cursor:default}.pdr-x{font-size:16px!important;line-height:1;padding:2px 8px!important}" +
    ".pdr-bd{overflow:auto;flex:1;min-height:80px}.pdr-bd table{width:100%;font-size:12.5px}" +
    ".pdr-bd th{position:sticky;top:0;z-index:1;cursor:pointer;white-space:nowrap;background:var(--surface-2,#f3f4f6)}" +
    ".pdr-bd td.num,.pdr-bd th.num{text-align:right}.pdr-bd tr.pdr-tot td{font-weight:600;position:sticky;bottom:0;background:var(--surface-2,#f3f4f6)}" +
    ".pdr-msg{padding:18px;font-size:13px}.pdr-err{color:var(--bad,#b91c1c)}" +
    ".pdr-card{display:grid;grid-template-columns:max-content 1fr;gap:7px 22px;padding:14px 18px;margin:0;font-size:13px;border-bottom:1px solid var(--border,#e5e7eb)}" +
    ".pdr-card dt{font-weight:600;color:var(--muted,#6b7280);white-space:nowrap}.pdr-card dd{margin:0}" +
    ".pdr-back{padding:10px 14px 0;margin:0}.pdr-back button{font-size:12px;padding:3px 10px;border:1px solid var(--border,#d1d5db);border-radius:6px;background:transparent;color:inherit;cursor:pointer}" +
    "tr[data-pdr]{cursor:pointer}tr[data-pdr]:hover td{background:rgba(29,78,216,.07)}" +
    "td[data-pdr]{cursor:pointer;color:var(--brand,#1d4ed8);text-decoration:underline dotted}td[data-pdr]:hover{background:rgba(29,78,216,.1)}";
  document.head.appendChild(css);

  var open = null;   // the open pop-up {bk, alive}

  function close() { if (open) { open.alive = false; open.bk.remove(); open = null; document.removeEventListener("keydown", onKey, true); } }
  function onKey(e) { if (e.key === "Escape") { e.stopPropagation(); close(); } }

  function show(c, rowObj, label) {
    close();
    var dr = c.v.drill, ds = c.ds;
    var dimsDef = {}, measDef = {};
    (ds.dimensions || []).forEach(function (d) { dimsDef[d.key] = d; });
    (ds.measures || []).forEach(function (m) { measDef[m.key] = m; });
    var dims = (dr.dims || []).filter(function (k) { return dimsDef[k]; });
    var meas = (dr.measures || []).filter(function (k) { return measDef[k]; });
    var extra = [];                                           // fetched but not shown
    var title = String(dr.title || ((c.v.title || "Detail").split(/[.(]/)[0].trim() + " - {__row}"));
    title.replace(/\{(\w+)\}/g, function (_, k) {
      if (!(k in rowObj) && dimsDef[k] && dims.indexOf(k) < 0 && extra.indexOf(k) < 0) extra.push(k);
    });
    conds(dr.when).forEach(function (cd) {
      var k = condKey(cd);
      if (!(k in rowObj) && dimsDef[k] && dims.indexOf(k) < 0 && extra.indexOf(k) < 0) extra.push(k);
      if (!(k in rowObj) && measDef[k] && meas.indexOf(k) < 0 && extra.indexOf(k) < 0) extra.push(k);
    });
    var qDims = dims.concat(extra.filter(function (k) { return dimsDef[k]; }));
    var qMeas = meas.concat(extra.filter(function (k) { return measDef[k]; }));

    var filters = dr.passFilters === false ? [] : (c.filters || []).slice();
    var rowDims = Array.isArray(dr.rowDims) ? dr.rowDims : c.res.columns.filter(function (x) { return x.kind === "dim"; }).map(function (x) { return x.key; });
    rowDims.forEach(function (k) {
      var v = rowObj[k];
      if (v === null || v === undefined || v === "" || !dimsDef[k]) return;
      filters = filters.filter(function (f) { return f.dim !== k; });
      filters.push({ dim: k, op: "in", values: [v] });
    });
    (dr.filters || []).forEach(function (f) { if (f && dimsDef[f.dim]) filters.push(f); });
    var limit = NO_LIMIT[reportId()] ? FULL_MAX : Math.max(1, Math.min(MAX, Number(dr.limit) || MAX));
    var body = { dataset: ds.code, dims: qDims, measures: qMeas, filters: filters, limit: limit };
    if (dr.sort && dr.sort.by) body.sort = { by: dr.sort.by, dir: dr.sort.dir === "asc" ? "asc" : "desc" };

    function fill(t, obj) {
      return t.replace(/\{(\w+)\}/g, function (_, k) {
        if (k === "__row") return label;
        var v = obj && k in obj ? obj[k] : rowObj[k];
        return v === null || v === undefined || v === "" ? (k in rowObj || (obj && k in obj) ? "—" : label) : fmt(v, (measDef[k] || {}).format, dimsDef[k] ? "dim" : "m");
      });
    }

    var bk = document.createElement("div");
    bk.className = "pdr-bk";
    bk.innerHTML = '<div class="pdr-md" role="dialog" aria-modal="true"><div class="pdr-hd"><strong></strong><span class="muted pdr-ct"></span>' +
      '<span class="pdr-sp"></span><input type="search" placeholder="Find…" aria-label="Find in the detail"/>' +
      '<button type="button" class="pdr-xl" disabled title="Download these lines as an Excel file (.xlsx)">Download Excel</button>' +
      '<button type="button" class="pdr-x" title="Close (Esc)" aria-label="Close">×</button></div>' +
      '<div class="pdr-bd"><p class="pdr-msg muted">Loading the detail…</p></div></div>';
    document.body.appendChild(bk);
    var st = { bk: bk, alive: true };
    open = st;
    var hd = bk.querySelector("strong"), ct = bk.querySelector(".pdr-ct"), bd = bk.querySelector(".pdr-bd");
    var find = bk.querySelector("input"), xl = bk.querySelector(".pdr-xl");
    hd.textContent = fill(title, null);
    bk.addEventListener("mousedown", function (e) { if (e.target === bk) close(); });
    bk.querySelector(".pdr-x").addEventListener("click", close);
    document.addEventListener("keydown", onKey, true);

    // dr3: the detail card of one record (rowDetail of a pop-up row, or the clicked table row itself with detailOnly)
    function detail(val, back) {
      var rd = dr.detailOnly ? dr : dr.rowDetail, lab = rd.labels || {};
      var dd = (rd.dims || []).filter(function (k) { return dimsDef[k]; }), mm = (rd.measures || []).filter(function (k) { return measDef[k]; });
      find.style.display = "none"; xl.style.display = "none"; ct.textContent = "";
      bd.innerHTML = '<p class="pdr-msg muted">Loading the details…</p>';
      query({ dataset: ds.code, dims: dd, measures: mm, filters: [{ dim: rd.key, op: "in", values: [String(val)] }], limit: 20 }).then(function (data) {
        if (!st.alive) return;
        var cols = data.columns || [], recs = (data.rows || []).map(function (r) { return asObj(cols, r); });
        var h = back ? ['<p class="pdr-back"><button type="button" class="pdr-back-btn">← Back to the list</button></p>'] : [];
        if (!recs.length) h.push('<p class="pdr-msg muted">No details found for ' + esc(val) + ".</p>");
        recs.forEach(function (o) {
          h.push('<dl class="pdr-card">');
          cols.forEach(function (x) {
            var d = x.kind === "dim" ? dimsDef[x.key] : measDef[x.key];
            h.push("<dt>" + esc(lab[x.key] || (d && d.label) || x.key) + "</dt><dd>" + esc(fmt(o[x.key], d && d.format, x.kind === "dim" ? "dim" : "m")) + "</dd>");
          });
          h.push("</dl>");
        });
        if (recs.length) hd.textContent = String(rd.title || "Details").replace(/\{(\w+)\}/g, function (_, k) { var v = recs[0][k]; return v == null || v === "" ? "—" : String(v); });
        if (recs.length > 1) ct.textContent = recs.length + " records";
        bd.innerHTML = h.join("");
        var b = bd.querySelector(".pdr-back-btn");
        if (b) b.addEventListener("click", back);
      }).catch(function (e) {
        if (st.alive) bd.innerHTML = '<p class="pdr-msg pdr-err">Could not load the details: ' + esc(e.message || e) + "</p>";
      });
    }
    if (dr.detailOnly) {
      if (rowObj[dr.key] == null || rowObj[dr.key] === "") { close(); return; }
      detail(rowObj[dr.key], null);
      return;
    }

    var t0 = Date.now();
    query(body).then(function (data) {
      if (!st.alive) return;
      var secs = ((Date.now() - t0) / 1000).toFixed(1);
      var cols = data.columns || [], idx = {};
      cols.forEach(function (x, i) { idx[x.key] = i; });
      var rows = (data.rows || []).filter(function (r) {
        return conds(dr.when).every(function (cd) { var k = condKey(cd); return k in rowObj || !(k in idx) || test(cd, r[idx[k]]); });
      });
      var first = rows.length ? asObj(cols, rows[0]) : null;
      hd.textContent = fill(title, first);
      var show = cols.filter(function (x) { return extra.indexOf(x.key) < 0; });
      var meta = show.map(function (x) {
        var d = x.kind === "dim" ? dimsDef[x.key] : measDef[x.key];
        return { key: x.key, i: idx[x.key], dim: x.kind === "dim", label: (dr.labels || {})[x.key] || (d && d.label) || x.key, format: d && d.format,
          sum: x.kind !== "dim" && d && /^(sum|count)$/i.test(d.agg || "sum") };
      });
      if (Array.isArray(dr.order)) {                     // dr5: the columns in this order (dims and measures mixed)
        var pos = function (m) { var p = dr.order.indexOf(m.key); return p < 0 ? 999 : p; };
        meta.sort(function (a, b) { return pos(a) - pos(b); });
      }
      var sort = body.sort ? { by: body.sort.by, dir: body.sort.dir } : null, q = "";
      function view() {
        var out = rows;
        if (q) {
          var s = q.toLowerCase();
          out = out.filter(function (r) { return meta.some(function (m) { return String(fmt(r[m.i], m.format, m.dim ? "dim" : "m")).toLowerCase().indexOf(s) >= 0; }); });
        }
        if (sort && sort.by in idx) {
          var k = idx[sort.by], dir = sort.dir === "asc" ? 1 : -1;
          out = out.slice().sort(function (a, b) {
            var x = a[k], y = b[k];
            if (x == null || x === "") return 1;
            if (y == null || y === "") return -1;
            var nx = Number(x), ny = Number(y);
            return (!isNaN(nx) && !isNaN(ny) ? nx - ny : String(x).localeCompare(String(y))) * dir;
          });
        }
        return out;
      }
      function draw() {
        var out = view();
        ct.textContent = nf0.format(out.length) + (out.length !== rows.length ? " of " + nf0.format(rows.length) : "") + " lines" +
          (data.truncated ? " · first " + nf0.format(limit) + " only" : "") + (data.snapshot ? " · " + fmt(data.snapshot, null, "dim") : "") +
          " · " + secs + " s";
        if (!rows.length) { bd.innerHTML = '<p class="pdr-msg muted">No detail lines for this row.</p>'; return; }
        var h = ['<table class="data zebra compact"><thead><tr><th class="num">#</th>'];
        meta.forEach(function (m) {
          var arrow = sort && sort.by === m.key ? (sort.dir === "asc" ? " ▲" : " ▼") : "";
          h.push('<th scope="col" data-k="' + esc(m.key) + '"' + (m.dim ? "" : ' class="num"') + ">" + esc(m.label) + arrow + "</th>");
        });
        h.push("</tr></thead><tbody>");
        var tot = meta.map(function () { return 0; });
        out.forEach(function (r) { meta.forEach(function (m, j) { if (m.sum) tot[j] += Number(r[m.i]) || 0; }); });
        shown = out; drawn = Math.min(CHUNK, out.length);
        h.push(rowsHtml(0, drawn));
        if (meta.some(function (m) { return m.sum; })) {
          h.push('<tr class="pdr-tot"><td></td>');
          meta.forEach(function (m, j) { h.push("<td" + (m.dim ? "" : ' class="num"') + ">" + (j === 0 && m.dim ? "Total" : m.sum ? esc(fmt(tot[j], m.format, "m")) : "") + "</td>"); });
          h.push("</tr>");
        }
        h.push("</tbody></table>");
        if (drawn < out.length) h.push('<p class="pdr-msg muted pdr-more"></p>');
        bd.innerHTML = h.join("");
        moreNote();
      }
      var shown = [], drawn = 0, listTitle = null;
      function rowsHtml(from, to) {
        var h = [], rdKey = dr.rowDetail && dr.rowDetail.key in idx ? idx[dr.rowDetail.key] : -1;
        for (var n = from; n < to; n++) {
          var r = shown[n], can = rdKey >= 0 && r[rdKey] != null && r[rdKey] !== "";
          h.push("<tr" + (can ? ' data-pdr="1" data-ri="' + n + '" title="Click for this employee\'s details"' : "") + '><td class="num muted">' + (n + 1) + "</td>");
          meta.forEach(function (m) { h.push("<td" + (m.dim ? "" : ' class="num"') + ">" + esc(fmt(r[m.i], m.format, m.dim ? "dim" : "m")) + "</td>"); });
          h.push("</tr>");
        }
        return h.join("");
      }
      function moreNote() {
        var p = bd.querySelector(".pdr-more");
        if (!p) return;
        if (drawn >= shown.length) p.remove();
        else p.textContent = "Showing " + nf0.format(drawn) + " of " + nf0.format(shown.length) + " lines; scroll down for more. Total and Download Excel have all of them.";
      }
      bd.addEventListener("scroll", function () {                  // dr8: add the next lines near the end of the list
        if (!bd.querySelector(".pdr-more") || bd.scrollTop + bd.clientHeight < bd.scrollHeight - 600) return;
        var to = Math.min(drawn + CHUNK, shown.length), tb = bd.querySelector("tbody"), tr = tb.querySelector("tr.pdr-tot"), html = rowsHtml(drawn, to);
        if (tr) tr.insertAdjacentHTML("beforebegin", html); else tb.insertAdjacentHTML("beforeend", html);
        drawn = to;
        moreNote();
      });
      function backToList() {
        hd.textContent = listTitle; find.style.display = ""; xl.style.display = "";
        draw();
      }
      bd.addEventListener("click", function (e) {
        var rr = e.target.closest("tr[data-ri]");
        if (rr && dr.rowDetail) {                                   // dr3: a pop-up row -> its detail card
          var sel = window.getSelection && String(window.getSelection() || "");
          if (sel && sel.trim().length > 1) return;
          var r = shown[Number(rr.getAttribute("data-ri"))];
          if (!r) return;
          listTitle = hd.textContent;
          detail(r[idx[dr.rowDetail.key]], backToList);
          return;
        }
        var th = e.target.closest("th[data-k]");
        if (!th) return;
        var k = th.getAttribute("data-k");
        sort = sort && sort.by === k ? { by: k, dir: sort.dir === "asc" ? "desc" : "asc" } : { by: k, dir: measDef[k] ? "desc" : "asc" };
        draw();
      });
      var ft = null;
      find.addEventListener("input", function () { clearTimeout(ft); ft = setTimeout(function () { q = find.value.trim(); draw(); }, 200); });
      xl.disabled = !rows.length;
      xl.addEventListener("click", function () {
        var a = document.createElement("a");
        a.href = URL.createObjectURL(xlsx(hd.textContent, meta, view()));
        a.download = hd.textContent.replace(/[\\\/:*?"<>|]+/g, " ").replace(/\s+/g, " ").trim().slice(0, 100) + ".xlsx";
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000);
      });
      draw();
      find.focus();
    }).catch(function (e) {
      if (!st.alive) return;
      bd.innerHTML = '<p class="pdr-msg pdr-err">Could not load the detail: ' + esc(e.message || e) + "</p>";
    });
  }

  /* ---------- Excel (.xlsx built in the browser) ---------- */
  var CRC = (function () { var t = new Uint32Array(256); for (var n = 0; n < 256; n++) { var c = n; for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  function crc32(b) { var c = 0xFFFFFFFF; for (var i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }
  function zip(files) {
    var enc = new TextEncoder(), parts = [], central = [], off = 0;
    function u16(v) { return [v & 255, (v >>> 8) & 255]; }
    function u32(v) { return [v & 255, (v >>> 8) & 255, (v >>> 16) & 255, (v >>> 24) & 255]; }
    files.forEach(function (f) {
      var nm = enc.encode(f.name), data = enc.encode(f.text), crc = crc32(data), sz = data.length;
      var head = [].concat(u32(0x04034b50), u16(20), u16(0x0800), u16(0), u16(0), u16(0x21), u32(crc), u32(sz), u32(sz), u16(nm.length), u16(0));
      parts.push(new Uint8Array(head), nm, data);
      central.push(new Uint8Array([].concat(u32(0x02014b50), u16(20), u16(20), u16(0x0800), u16(0), u16(0), u16(0x21), u32(crc), u32(sz), u32(sz),
        u16(nm.length), u16(0), u16(0), u16(0), u16(0), u32(0), u32(off))), nm);
      off += head.length + nm.length + sz;
    });
    var cd = 0; central.forEach(function (p) { cd += p.length; });
    var end = new Uint8Array([].concat(u32(0x06054b50), u16(0), u16(0), u16(files.length), u16(files.length), u32(cd), u32(off), u16(0)));
    return new Blob(parts.concat(central, [end]), { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  }
  function xe(s) { return String(s).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function col(i) { var s = ""; i++; while (i > 0) { var m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = Math.floor((i - 1) / 26); } return s; }
  function cell(ref, v, num, style) {
    if (v === null || v === undefined || v === "") return "";
    if (num) { var n = Number(v); if (isFinite(n)) return '<c r="' + ref + '" s="' + (style || 2) + '"><v>' + n + "</v></c>"; }
    return '<c r="' + ref + '" t="inlineStr"' + (style ? ' s="' + style + '"' : "") + '><is><t xml:space="preserve">' + xe(v) + "</t></is></c>";
  }
  function xlsx(title, meta, rows) {
    var x = [], n = rows.length, last = col(meta.length - 1);
    x.push('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
      '<sheetViews><sheetView workbookViewId="0"><pane ySplit="2" topLeftCell="A3" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>');
    meta.forEach(function (m, i) { x.push('<col min="' + (i + 1) + '" max="' + (i + 1) + '" width="' + (m.dim ? 30 : 14) + '" customWidth="1"/>'); });
    x.push('</cols><sheetData><row r="1">' + cell("A1", title, false, 3) + "</row>");
    x.push('<row r="2">' + meta.map(function (m, i) { return cell(col(i) + "2", m.label, false, 1); }).join("") + "</row>");
    rows.forEach(function (r, j) {
      var rn = j + 3;
      x.push('<row r="' + rn + '">' + meta.map(function (m, i) {
        var v = r[m.i];
        if (m.dim && v != null) v = fmt(v, null, "dim");
        return cell(col(i) + rn, v, !m.dim, m.format === "pct" ? 4 : 2);
      }).join("") + "</row>");
    });
    x.push('</sheetData><autoFilter ref="A2:' + last + (n + 2) + '"/></worksheet>');
    var H = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
    return zip([
      { name: "[Content_Types].xml", text: H + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>' },
      { name: "_rels/.rels", text: H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>' },
      { name: "xl/workbook.xml", text: H + '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="DETAIL" sheetId="1" r:id="rId1"/></sheets><definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">DETAIL!$A$2:$' + last + "$" + (n + 2) + "</definedName></definedNames></workbook>" },
      { name: "xl/_rels/workbook.xml.rels", text: H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>' },
      { name: "xl/styles.xml", text: H + '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="2"><numFmt numFmtId="165" formatCode="#,##0.##;[Red]-#,##0.##"/><numFmt numFmtId="166" formatCode="0.0%"/></numFmts>' +
        '<fonts count="3"><font><sz val="10"/><name val="Calibri"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font><font><b/><sz val="12"/><name val="Calibri"/></font></fonts>' +
        '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF1E3A8A"/><bgColor indexed="64"/></patternFill></fill></fills>' +
        '<borders count="2"><border/><border><left style="thin"><color rgb="FFBFBFBF"/></left><right style="thin"><color rgb="FFBFBFBF"/></right><top style="thin"><color rgb="FFBFBFBF"/></top><bottom style="thin"><color rgb="FFBFBFBF"/></bottom></border></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>' +
        '<cellXfs count="5"><xf borderId="1" applyBorder="1"/><xf fontId="1" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>' +
        '<xf numFmtId="165" borderId="1" applyNumberFormat="1" applyBorder="1"/><xf fontId="2" applyFont="1"/><xf numFmtId="166" borderId="1" applyNumberFormat="1" applyBorder="1"/></cellXfs>' +
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>' },
      { name: "xl/worksheets/sheet1.xml", text: x.join("") }
    ]);
  }

  /* ---------- dr2: tree ("Rows by") tables - a number cell opens the lines behind it ---------- */
  // React tree, per data row: ns {ctx, path} > tn (key = JSON of the row's path) > tr > ss (key = measure) > td.
  // The Total row: Gs {v, ds, filters} > tr > ss > td, with no ns above it.
  function treeCtxOf(tr) {                       // the ns ctx of a data row of a tree table, or null
    var f = fiberOf(tr), path = null;
    for (var i = 0; f && i < 12; i++, f = f.return) {
      if (path === null && typeof f.key === "string" && f.key.charAt(0) === "[") {
        try { var p = JSON.parse(f.key); if (Array.isArray(p)) path = p; } catch (e) { /* not a path key */ }
      }
      var pr = f.memoizedProps;
      if (pr && pr.ctx && pr.ctx.ds && pr.ctx.v && Array.isArray(pr.ctx.rows) && Array.isArray(pr.path)) {
        return path ? { ctx: pr.ctx, path: path } : null;
      }
    }
    return null;
  }
  function cellBlocks(v) {
    var own = v && v.cellDrill;
    if (own && typeof own === "object") return own;
    var r = CELL_DRILL[reportId()];
    return (r && v && r[v.id]) || null;
  }
  function treeTarget(e) {
    if (!onReport() || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return null;
    var t = e.target;
    if (!t || !t.closest || t.closest(".pdr-bk")) return null;
    if (t.closest("button,a,input,select,textarea,label,[role=button],[role=checkbox],summary")) return null;
    var td = t.closest("table.data.tree > tbody > tr > td");
    if (!td) return null;
    var cf = fiberOf(td), measure = cf && cf.return && typeof cf.return.key === "string" ? cf.return.key : null;
    if (!measure) return null;
    var tr = td.parentNode, tc = treeCtxOf(tr), ctx, path, filters;
    if (tc) {
      ctx = tc.ctx; path = tc.path;
    } else {                                     // the Total row: borrow the ctx of any data row of the same table
      if (!/^total$/i.test(txt(tr.children[0] || tr))) return null;
      var rows = tr.parentNode.children;
      for (var j = 0; j < rows.length && !tc; j++) if (rows[j] !== tr) tc = treeCtxOf(rows[j]);
      if (!tc) return null;
      ctx = tc.ctx; path = [];
    }
    var blocks = cellBlocks(ctx.v), dr = blocks && blocks[measure];
    if (!dr || ctx.measures.indexOf(measure) < 0) return null;
    var shown = txt(td);
    if (!shown || shown === "—" || shown === "-" || Number(shown.replace(/[,%\s]/g, "")) === 0) return null;
    filters = (ctx.filters || []).slice();
    var rowObj = {};
    path.forEach(function (val, n) {
      var dim = ctx.rows[n];
      if (!dim) return;
      rowObj[dim] = val;
      filters = filters.filter(function (x) { return x.dim !== dim; });
      filters.push({ dim: dim, op: "in", values: [val] });
    });
    if (path.length && path.length === ctx.rows.length && Array.isArray(ctx.serverF)) filters = filters.concat(ctx.serverF);
    var label = path.length ? path.map(function (x) { return x === "" ? "(blank)" : String(x); }).join(" › ") : "All";
    var v = { title: ctx.v.title, drill: Object.assign({ rowDims: [] }, dr) };
    return { c: { v: v, ds: ctx.ds, filters: filters, res: { columns: [], rows: [] } }, td: td, obj: rowObj, label: label };
  }

  /* ---------- wiring ---------- */
  function target(e) {
    if (!onReport() || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return null;
    var t = e.target;
    if (!t || !t.closest || t.closest(".pdr-bk")) return null;
    if (t.closest("button,a,input,select,textarea,label,[role=button],[role=checkbox],summary")) return null;
    var tr = t.closest("table.data > tbody > tr");
    if (!tr) return null;
    var c = ctxOf(tr);
    if (!c) return null;
    var row = rowOf(c, tr);
    if (!row) return null;
    var obj = asObj(c.res.columns, row);
    if (!rowAllowed(c.v.drill, obj)) return null;
    return { c: c, tr: tr, obj: obj };
  }
  function labelOf(c, tr, obj) {
    var dims = c.res.columns.filter(function (x) { return x.kind === "dim" && (c.v.hiddenCols || []).indexOf(x.key) < 0; });
    for (var i = dims.length - 1; i >= 0; i--) { var v = obj[dims[i].key]; if (v != null && v !== "") return String(v); }
    return txt(tr.children[0] || tr);
  }
  document.addEventListener("click", function (e) {
    var tt = treeTarget(e);
    var h = tt ? null : target(e);
    if (!h && !tt) return;
    var sel = window.getSelection && String(window.getSelection() || "");
    if (sel && sel.trim().length > 1) return;              // selecting text, not opening
    e.stopPropagation();
    e.preventDefault();
    if (tt) show(tt.c, tt.obj, tt.label);
    else show(h.c, h.obj, labelOf(h.c, h.tr, h.obj));
  }, true);
  var lastTd = null;
  document.addEventListener("mouseover", function (e) {   // dr2: tree cells that open a pop-up
    var td = e.target && e.target.closest && e.target.closest("table.data.tree > tbody > tr > td");
    if (!td || td === lastTd) return;
    lastTd = td;
    if (treeTarget({ target: td, button: 0 })) { td.setAttribute("data-pdr", "1"); td.title = "Click to see the names"; }
    else if (td.hasAttribute("data-pdr")) { td.removeAttribute("data-pdr"); td.removeAttribute("title"); }
  }, true);
  var lastTr = null;
  document.addEventListener("mouseover", function (e) {
    var tr = e.target && e.target.closest && e.target.closest("table.data > tbody > tr");
    if (!tr || tr === lastTr) return;
    lastTr = tr;
    var h = target({ target: tr.children[0] || tr, button: 0 });
    if (h) { tr.setAttribute("data-pdr", "1"); tr.title = "Click for detail"; }
    else if (tr.hasAttribute("data-pdr")) { tr.removeAttribute("data-pdr"); tr.removeAttribute("title"); }
  }, true);

  /* ---------- dr4 (24-Dec-2026, V64150): "Download Excel" on a card's details panel ----------
     "LORRY RUNNING KM: if the user clicks on any card, give an option to save that table data" and "FLEET - Vehicle Online Paper
     Master ... same download for all cards". A card click already opens a details panel under the cards (Masters page: the lorry
     cards; dynamic report: the vehicle cards); this puts a "Download Excel" button next to its close button - the panel's table as
     shown (the card's rows after the page's search / filters, the panel's tab), one .xlsx sheet with the panel's title on top.
     Pages in PANEL_DL only. */
  var PANEL_DL = [/^\/masters\/view\/scm-lorry-running-km/,                                   // LORRY RUNNING KM DC TO HUB / HUB TO STORE
                  /^\/reports\/dynamic\/a1497f6c-b646-403d-8c69-6162f645d478\/?$/];          // FLEET - Vehicle Online Paper Master
  function panelPage() { return PANEL_DL.some(function (r) { return r.test(location.pathname); }); }
  var NUM = /^-?(?:₹\s*)?\d{1,3}(?:,\d{2,3})*(?:\.\d+)?%?$|^-?(?:₹\s*)?\d+(?:\.\d+)?%?$/;
  function cellVal(s) { return s === "—" || s === "-" ? "" : s; }
  function panelXlsx(sec) {
    var tbl = sec.querySelector("table.data");
    if (!tbl) return null;
    var heads = [].map.call(tbl.querySelectorAll("thead th"), txt);
    var body = [].map.call(tbl.querySelectorAll("tbody tr"), function (tr) { return [].map.call(tr.children, function (td) { return cellVal(txt(td)); }); });
    var keep = heads.map(function (h, i) { return i; }).filter(function (i) { return heads[i] !== "#"; });   // the row numbers stay out
    var meta = keep.map(function (i, j) {
      var vals = body.map(function (r) { return r[i]; }).filter(function (v) { return v !== "" && v != null; });
      var num = vals.length > 0 && vals.every(function (v) { return NUM.test(v) && !/^0\d/.test(v); });
      var pct = num && vals.every(function (v) { return /%$/.test(v); });
      return { i: j, dim: !num, label: heads[i], format: pct ? "pct" : null };
    });
    var rows = body.map(function (r) {
      return keep.map(function (i, j) {
        var v = r[i];
        if (meta[j].dim || v === "") return v;
        var n = Number(v.replace(/[₹,%\s]/g, ""));
        return meta[j].format === "pct" ? n / 100 : n;
      });
    });
    var title = txt(sec.querySelector("strong") || sec);
    var note = sec.querySelector("strong + span.muted");
    return { blob: xlsx(title + (note && txt(note) ? " (" + txt(note) + ")" : ""), meta, rows), title: title, n: rows.length };
  }
  function addPanelButtons() {
    if (!panelPage()) return;
    [].forEach.call(document.querySelectorAll('main section.card button[aria-label="Close details"]'), function (x) {
      var sec = x.closest("section.card");
      if (!sec || sec.querySelector(".pdr-pxl")) return;
      var b = document.createElement("button");
      b.type = "button";
      b.className = "btn btn-sm pdr-pxl";
      b.textContent = "⬇ Download Excel";
      b.title = "Save this card's table as an Excel file (.xlsx), as shown here";
      if (x.classList.contains("ml-auto")) { b.style.marginLeft = "auto"; x.style.marginLeft = "6px"; }   // the report's panel: the close button sat on the right
      x.parentNode.insertBefore(b, x);
      b.addEventListener("click", function (e) {
        e.preventDefault(); e.stopPropagation();
        var out = panelXlsx(sec);
        if (!out || !out.n) { b.textContent = "No rows to save"; setTimeout(function () { b.textContent = "⬇ Download Excel"; }, 1500); return; }
        var a = document.createElement("a");
        a.href = URL.createObjectURL(out.blob);
        a.download = out.title.replace(/[\\\/:*?"<>|]+/g, " ").replace(/\s+/g, " ").trim().slice(0, 100) + ".xlsx";
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000);
      });
    });
    [].forEach.call(document.querySelectorAll("main section.card .pdr-pxl"), function (b) {   // no table yet (loading) -> wait
      var t = b.closest("section.card").querySelector("table.data tbody tr");
      b.disabled = !t;
    });
  }
  /* ---------- dr5 (24-Dec-2026, V64150): KPI card -> pop-up of exactly the rows it counts ----------
     FLEET - Vehicle Online Paper Master, COMPLIANCE tab: "on click INSURANCE it should show those 5 vehicles' insurance details ...
     simple VEHICLE NO, INSURANCE DATE, INSURANCE, VEHICLE STATION, SIZE". The page's own card details listed every vehicle with
     the vehicle columns (they are made for the vehicle tabs); these cards open the pop-up above instead: the card's filters (tab,
     slicers), only the rows the card counts ("when"), the columns given in "order", Download Excel. Report id -> visual id -> block
     (the keys of "drill" in the header, plus "labels" {key: heading} and "order" [keys]). */
  function paperCard(meas, paper) {
    return { title: paper + " - vehicles", dims: ["vehicle_no", "expiry_date", "station", "size"], measures: [meas],
             when: { measure: meas, gt: 0 }, order: ["vehicle_no", "expiry_date", meas, "station", "size"],
             labels: { expiry_date: paper + " DATE", station: "VEHICLE STATION" }, sort: { by: "expiry_date", dir: "asc" }, rowDims: [] };
  }
  var KPI_DRILL = {
    "a1497f6c-b646-403d-8c69-6162f645d478": {
      p_comp_k0: { title: "ALL ALERTS", dims: ["paper", "alert_status", "vehicle_no", "driver_name", "expiry_date", "station", "size"],
                   measures: ["a_all"], when: { measure: "a_all", gt: 0 }, labels: { station: "VEHICLE STATION" },
                   order: ["paper", "alert_status", "vehicle_no", "driver_name", "expiry_date", "a_all", "station", "size"],
                   sort: { by: "expiry_date", dir: "asc" }, rowDims: [] },
      p_comp_k1: insStatus(paperCard("a_ins", "INSURANCE"), "alert_status"),
      p_comp_k2: paperCard("a_tax", "ROAD TAX"),
      p_comp_k3: paperCard("a_fit", "FITNESS TEST"),
      p_comp_k4: paperCard("a_puc", "POLLUTION CERT."),
      p_comp_k7: insStatus(paperCard("a_per", "PERMIT"), "alert_status"),                 // 29-Dec-2026: the two cards of 28-Dec
      p_comp_k8: insStatus(paperCard("a_np", "NATIONAL PERMIT"), "alert_status"),
      p_comp_k5: { title: "DRIVER LICENSE - drivers", dims: ["driver_name", "doc_no", "vehicle_no", "expiry_date", "station"],
                   measures: ["a_dl"], when: { measure: "a_dl", gt: 0 }, order: ["driver_name", "doc_no", "vehicle_no", "expiry_date", "a_dl", "station"],
                   labels: { expiry_date: "LICENSE EXPIRY DATE", doc_no: "LICENSE NO", station: "VEHICLE STATION" },
                   sort: { by: "expiry_date", dir: "asc" }, rowDims: [] }
    }
  };
  /* dr7 (24-Dec-2026): one insurance card - expired and due in 30 days together, with a STATUS column. The vehicle tabs' card
     (p_<tab>_k9, f_ins_exp_due30) opens this pop-up in place of the page's own card details. */
  function insStatus(dr, statusDim) {
    dr.dims = dr.dims.concat([statusDim]);
    dr.order = dr.order.slice(0, 2).concat([statusDim]).concat(dr.order.slice(2));
    dr.labels[statusDim] = "STATUS";
    return dr;
  }
  ["p_main", "p_due", "p_exp", "p_alert", "p_station"].forEach(function (pg) {
    var dr = insStatus(paperCard("f_ins_exp_due30", "INSURANCE"), "ins_status");
    dr.title = "INSURANCE EXPIRED / DUE IN 30 DAYS - vehicles";
    dr.dims[1] = "ins_date"; dr.order[1] = "ins_date"; dr.sort = { by: "ins_date", dir: "asc" };
    dr.labels = { ins_date: "INSURANCE DATE", ins_status: "STATUS", f_ins_exp_due30: "INSURANCE", station: "VEHICLE STATION" };
    KPI_DRILL["a1497f6c-b646-403d-8c69-6162f645d478"][pg + "_k9"] = dr;
  });
  function kpiCtx(sec) { var p = visCtx(sec); return p && p.v.type === "kpi" ? p : null; }
  function visCtx(sec) {                                   // the card's {v, ds, filters} from its React props
    var f = fiberOf(sec);
    for (var i = 0; f && i < 8; i++, f = f.return) {
      var p = f.memoizedProps;
      if (p && p.v && p.ds && Array.isArray(p.filters)) return p;
    }
    return null;
  }
  /* ---------- dr10 (30-Dec-2026, V64150): EXPIRY TRACKER cards as the Vehicle Log app's Compliance screen ----------
     "transport.v2retail.net/?view=compliance: as the card, I need in my report also": each paper's card has its total and three
     boxes, EXPIRED / URGENT (0-15 days) / SOON (16-29 days); the header blue, the rest the report's plain card. One query (paper x status) with the cards' own filters feeds
     them all. A box opens the card's list with only that status; the rest of the card opens the whole list, as before. Until the
     counts are in, or if they cannot be read, the page's own card stays. */
  var APP_REPORT = "a1497f6c-b646-403d-8c69-6162f645d478";
  var APP_CARDS = {   // visual id -> [paper in the data (null = all), heading]
    p_comp_k0: [null, "TOTAL ALERTS"], p_comp_k1: ["INSURANCE", "INSURANCE"], p_comp_k2: ["ROAD TAX", "ROAD TAX"],
    p_comp_k3: ["FITNESS TEST", "FITNESS TEST"], p_comp_k4: ["POLLUTION CERT.", "POLLUTION CERT."], p_comp_k7: ["PERMIT", "PERMIT"],
    p_comp_k8: ["NATIONAL PERMIT", "NATIONAL PERMIT"], p_comp_k5: ["DRIVER LICENSE", "DRIVER LICENSE"]
  };
  var APP_ST = [["EXPIRED", "Expired", "past the expiry date"], ["URGENT", "Urgent", "0-15 days left"], ["WARNING", "Soon", "16-29 days left"]];
  css.textContent +=
    "main div:has(>section[data-pcapp]){grid-auto-rows:auto!important}" +
    "section[data-pcapp]{padding:0!important;overflow:hidden;border:1px solid var(--border,#d9dee7)!important;background:var(--surface,#fff)!important}" +
    "section[data-pcapp]>:not(.pca){display:none!important}" +
    ".pca-h{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 12px;font-size:12.5px;font-weight:600;background:#2453d3;color:#fff}" +
    ".pca-h b{font-size:18px;line-height:1.2;color:#fff;font-variant-numeric:tabular-nums}" +
    ".pca-b{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;padding:10px 12px}" +
    ".pca-b button{font:inherit;color:inherit;background:transparent;text-align:left;padding:4px 8px;border:1px solid var(--border,#d9dee7);border-radius:8px;cursor:pointer;min-width:0}" +
    ".pca-b button:disabled{cursor:default}.pca-b button:not(:disabled):hover{border-color:var(--brand,#1d4ed8)}" +
    ".pca-b button:focus-visible{outline:2px solid var(--brand,#1d4ed8);outline-offset:1px}" +
    ".pca-b b{display:block;font-size:16px;line-height:1.3;font-variant-numeric:tabular-nums}" +
    ".pca-b span{display:block;font-size:10.5px;color:var(--muted,#5c6778);text-transform:uppercase}";

  function appCounts(rows, iP, iS, iN, paper) {   // {EXPIRED: {n, vals: [status values as in the data]}, ...}
    var out = {};
    APP_ST.forEach(function (s) { out[s[0]] = { n: 0, vals: [] }; });
    rows.forEach(function (r) {
      if (paper && String(r[iP]).trim().toUpperCase() !== paper) return;
      var st = String(r[iS] || "").trim().toUpperCase();
      APP_ST.forEach(function (s) {
        if (st.indexOf(s[0]) !== 0) return;
        out[s[0]].n += Number(r[iN]) || 0;
        if (out[s[0]].vals.indexOf(r[iS]) < 0) out[s[0]].vals.push(r[iS]);
      });
    });
    return out;
  }
  function appCard(sec, def, cnt, key) {
    var old = sec.querySelector(":scope > .pca"), total = 0;
    if (old) old.remove();
    APP_ST.forEach(function (s) { total += cnt[s[0]].n; });
    var box = document.createElement("div");
    box.className = "pca"; box.setAttribute("data-key", key);
    box.innerHTML = '<div class="pca-h"><span>' + esc(def[1]) + "</span><b>" + esc(fmt(total, "count", "m")) + "</b></div>" +
      '<div class="pca-b">' + APP_ST.map(function (s) {
        var c = cnt[s[0]];
        return '<button type="button" class="' + s[0] + '" data-vals="' + esc(JSON.stringify(c.vals)) + '" data-st="' + s[1] + '"' + (c.n ? "" : " disabled") +
          ' title="' + esc(def[1] + " - " + s[1] + ": " + s[2] + (c.n ? ". Click for the list" : "")) + '"><b>' + esc(fmt(c.n, "count", "m")) + "</b><span>" + s[1] + "</span></button>";
      }).join("") + "</div>";
    sec.appendChild(box);
    sec.setAttribute("data-pcapp", "1");
  }
  function appCards() {
    if (reportId() !== APP_REPORT) return;
    [].forEach.call(document.querySelectorAll("main section.card"), function (sec) {
      var ui = sec.querySelector(":scope > .pca"), p = kpiCtx(sec), def = p && APP_CARDS[p.v.id];
      if (!def) {                                          // the page used this box for another card (another tab)
        if (ui) { ui.remove(); sec.removeAttribute("data-pcapp"); }
        return;
      }
      var body = { dataset: p.ds.code, dims: ["paper", "alert_status"], measures: ["a_all"], filters: p.filters, limit: 500 };
      var key = p.v.id + JSON.stringify(p.filters);
      if ((ui && ui.getAttribute("data-key") === key) || sec.__pcaKey === key) return;
      sec.__pcaKey = key;                                  // asked for; a later answer for older filters is dropped
      appQuery(body).then(function (data) {
        if (sec.__pcaKey !== key || !sec.isConnected) return;
        var at = {}; (data.columns || []).forEach(function (x, i) { at[x.key] = i; });
        if (!("paper" in at && "alert_status" in at && "a_all" in at)) throw new Error("fields");
        appCard(sec, def, appCounts(data.rows || [], at.paper, at.alert_status, at.a_all, def[0]), key);
      }).catch(function () {
        if (sec.__pcaKey !== key) return;
        var x = sec.querySelector(":scope > .pca"); if (x) x.remove();
        sec.removeAttribute("data-pcapp");
      });
    });
  }
  var appWait = {};                                        // the cards ask together: one request
  function appQuery(body) {
    var k = JSON.stringify(body);
    if (!appWait[k]) {
      appWait[k] = query(body);
      var done = function () { delete appWait[k]; };
      appWait[k].then(done, done);
    }
    return appWait[k];
  }

  /* dr13 (30-Dec-2026, V64150: "PAPER x STATUS ... on click opens data on any cell"): a number of that grid opens the vehicles behind it,
     with the columns of the paper's card; the paper's name or its Total: every status. Empty cells have nothing to open. */
  function gridTarget(e) {
    if (reportId() !== APP_REPORT || !e.target || !e.target.closest) return null;
    var td = e.target.closest("main section.card tbody td"), sec = td && td.closest("section.card"), p = sec && visCtx(sec);
    if (!p || p.v.id !== "p_comp_m1" || !txt(td)) return null;
    var paper = txt(td.parentNode.children[0]), head = sec.querySelectorAll("thead tr:last-child th")[td.cellIndex];
    var st = td.cellIndex === 0 || !head || /^total$/i.test(txt(head)) ? "" : txt(head);
    if (!paper || /^total$/i.test(paper)) return null;
    var id = Object.keys(APP_CARDS).filter(function (k) { return APP_CARDS[k][0] === paper.toUpperCase(); })[0];
    var dr = KPI_DRILL[APP_REPORT][id || "p_comp_k0"], fl = [{ dim: "paper", op: "in", values: [paper] }];
    if (st) fl.push({ dim: "alert_status", op: "in", values: [st] });
    return { td: td, p: p, dr: Object.assign({}, dr, { title: (id ? dr.title : paper) + (st ? " - " + st : ""), filters: (dr.filters || []).concat(fl) }) };
  }
  document.addEventListener("click", function (e) {
    var g = e.button === 0 ? gridTarget(e) : null;
    if (!g) return;
    var sel = window.getSelection && String(window.getSelection() || "");
    if (sel && sel.trim().length > 1) return;              // selecting text, not opening
    e.stopPropagation(); e.preventDefault();
    show({ v: { title: g.p.v.title, drill: g.dr }, ds: g.p.ds, filters: g.p.filters, res: { columns: [], rows: [] } }, {}, "");
  }, true);
  document.addEventListener("mouseover", function (e) {
    var g = gridTarget(e);
    if (g && !g.td.hasAttribute("data-pdr")) { g.td.setAttribute("data-pdr", "1"); g.td.title = "Click for the list"; }
  }, true);

  document.addEventListener("click", function (e) {
    var blocks = KPI_DRILL[reportId()];
    if (!blocks || e.button !== 0 || !e.target || !e.target.closest) return;
    var sec = e.target.closest("main section.card");
    if (!sec || sec.querySelector("header h3")) return;
    var p = kpiCtx(sec), dr = p && blocks[p.v.id];
    if (!dr) return;
    e.stopPropagation(); e.preventDefault();
    var b = e.target.closest(".pca-b button");               // dr10: one status of the card
    if (b && b.disabled) return;
    if (b) dr = Object.assign({}, dr, { title: (dr.title || p.v.title) + " - " + b.getAttribute("data-st").toUpperCase(),
      filters: (dr.filters || []).concat([{ dim: "alert_status", op: "in", values: JSON.parse(b.getAttribute("data-vals")) }]) });
    show({ v: { title: p.v.title, drill: dr }, ds: p.ds, filters: p.filters, res: { columns: [], rows: [] } }, {}, p.v.title || "");
  }, true);

  var pdT = 0;
  new MutationObserver(function () {
    if (pdT || !panelPage()) return;
    pdT = setTimeout(function () { pdT = 0; try { addPanelButtons(); } catch (e) { /* never break the page */ } try { appCards(); } catch (e) { /* same */ } }, 150);
  }).observe(document.documentElement, { childList: true, subtree: true });
})();
