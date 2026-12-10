// Variant Explorer (V2Pulse addition, not a DFS port): Variant Article Data as a Power BI style drill-down matrix.
// Reads a once-a-day summary of the Variant Article Data query (V2RETAIL.PULSE.VAR_EXP_*, built by the worker job
// var_explorer_build - see pulse/modules/mis_var_explorer.py), so every click is one small GROUP BY and the numbers
// are the Variant Article Data numbers for that day. API: /api/v1/mis/var-explorer/{meta, nodes, values, search,
// rebuild, export}.
//
// The drill path is the user's: levels are chips that can be dragged into any order (presets Store-first and
// Product-first). A node expands one level at a time; double-click (or Drill into) makes it the root, the breadcrumb
// drills back up. Slicers filter everything; search jumps to a store, category, vendor or article by adding a slicer.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/var-explorer";

  // measure columns: key in the API row, label, group, format. Derived ones are computed here per row.
  var GROUPS = [["sale", "Sale"], ["stock", "Stock"], ["derived", "KPIs"], ["grc", "GRC"], ["po", "PO"], ["counts", "Counts"]];
  var MEAS = [
    { k: "SALE_V", l: "Sale V", g: "sale", f: "v" }, { k: "SALE_Q", l: "Sale Q", g: "sale", f: "q" },
    { k: "GM_V", l: "GM V", g: "sale", f: "v" }, { k: "DISC_V", l: "Disc V", g: "sale", f: "v" },
    { k: "STK_V", l: "Store stock V", g: "stock", f: "v", t: "TOTAL_STORE_STOCK at the end of the day: in the store, in transit to it and packed for it upstream" },
    { k: "STK_Q", l: "Store stock Q", g: "stock", f: "q" },
    { k: "ET01_V", l: "0001 stock V", g: "stock", f: "v", t: "Main storage location 0001 at every plant - for a DC or hub this is what it holds" },
    { k: "ET01_Q", l: "0001 stock Q", g: "stock", f: "q" },
    { k: "TRN_V", l: "In transit V", g: "stock", f: "v", t: "Storage location 0099" }, { k: "TRN_Q", l: "In transit Q", g: "stock", f: "q" },
    { k: "GM_PCT", l: "GM %", g: "derived", f: "p", t: "GM V / Sale V" },
    { k: "DISC_PCT", l: "Disc %", g: "derived", f: "p", t: "Disc V / (Sale V + Disc V)" },
    { k: "ST_PCT", l: "Sell-thru %", g: "derived", f: "p", t: "Sale Q / (Sale Q + Store stock Q) for the window" },
    { k: "COVER", l: "Cover days", g: "derived", f: "d", t: "Store stock Q / average daily sale Q of the last 4 weeks" },
    { k: "GRC_Q", l: "GRC Q", g: "grc", f: "q" }, { k: "GRC_V", l: "GRC V", g: "grc", f: "v" },
    { k: "PO_PEND_Q", l: "PO pend Q", g: "po", f: "q" }, { k: "PO_PEND_V", l: "PO pend V", g: "po", f: "v" },
    { k: "PO_OVD_Q", l: "PO overdue Q", g: "po", f: "q" }, { k: "PO_OVD_V", l: "PO overdue V", g: "po", f: "v" },
    { k: "N_VAR", l: "Variants", g: "counts", f: "q", t: "Store x variant rows: sold on the day or holding stock at its end" },
    { k: "N_SALE_STK", l: "Sale + stock", g: "counts", f: "q" },
    { k: "N_STK_NOSALE", l: "Stock, no sale", g: "counts", f: "q", t: "Holding stock, nothing sold on the day" },
    { k: "N_SALE_NOSTK", l: "Sale, no stock", g: "counts", f: "q", t: "Sold on the day, nothing left at its end" }];

  var DERIVED = { GM_PCT: 1, DISC_PCT: 1, ST_PCT: 1, COVER: 1 };
  function derive(v) {
    if (!v) return v;
    var o = Object.assign({}, v), n = function (x) { return Number(x) || 0; };
    o.GM_PCT = n(v.SALE_V) ? n(v.GM_V) / n(v.SALE_V) : null;
    o.DISC_PCT = n(v.SALE_V) + n(v.DISC_V) ? n(v.DISC_V) / (n(v.SALE_V) + n(v.DISC_V)) : null;
    o.ST_PCT = n(v.SALE_Q) + n(v.STK_Q) > 0 ? n(v.SALE_Q) / (n(v.SALE_Q) + n(v.STK_Q)) : null;
    var l4 = v.L4W_SALE_Q !== undefined ? n(v.L4W_SALE_Q) : n(v.SALE_Q);
    o.COVER = l4 > 0 ? n(v.STK_Q) / (l4 / 28) : null;
    return o;
  }

  function css() {
    if (document.getElementById("vx-css")) return;
    document.head.appendChild(el("style", { id: "vx-css", text: [
      ".vx-bar{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:flex-end;padding:12px 16px;border-bottom:1px solid var(--line-2)}",
      ".vx-path{display:flex;flex-wrap:wrap;gap:6px;align-items:center;min-height:32px}",
      ".vx-chip{display:inline-flex;align-items:center;gap:4px;border:1px solid var(--line);background:var(--surface-2);border-radius:999px;padding:3px 6px 3px 10px;font-size:12.5px;cursor:grab;user-select:none}",
      ".vx-chip.drag{opacity:.4}.vx-chip.over{border-color:var(--brand-2);box-shadow:0 0 0 2px var(--brand-soft)}",
      ".vx-chip b{font-weight:600}.vx-chip .n{color:var(--muted);font-size:11px;margin-right:2px}",
      ".vx-chip button{border:0;background:none;color:var(--muted);cursor:pointer;padding:0 2px;line-height:1}",
      ".vx-arrow{color:var(--muted);font-size:12px}",
      ".vx-sl{display:flex;flex-wrap:wrap;gap:6px;align-items:center}",
      ".vx-crumb{display:flex;flex-wrap:wrap;gap:4px;align-items:center;padding:10px 16px;border-bottom:1px solid var(--line-2);font-size:13px}",
      ".vx-crumb a{cursor:pointer}.vx-crumb .sep{color:var(--muted)}",
      ".vx-wrap{overflow:auto;max-height:calc(100vh - 330px);min-height:320px}",
      "table.vx{border-collapse:separate;border-spacing:0;width:100%;font-size:12.5px}",
      "table.vx th{position:sticky;top:0;z-index:2;background:var(--surface-3);color:var(--fg-2);font-weight:600;text-align:right;padding:7px 10px;border-bottom:1px solid var(--line);white-space:nowrap;cursor:pointer}",
      "table.vx th.g{top:0;text-align:center;cursor:default;font-size:11px;letter-spacing:.04em;text-transform:uppercase;color:var(--muted);border-bottom:1px solid var(--line-2)}",
      "table.vx thead tr:nth-child(2) th{top:27px}",
      "table.vx th:first-child,table.vx td:first-child{position:sticky;left:0;z-index:1;text-align:left;background:var(--surface);min-width:320px;max-width:460px;border-right:1px solid var(--line)}",
      "table.vx th:first-child{z-index:3;background:var(--surface-3)}",
      "table.vx td{padding:5px 10px;border-bottom:1px solid var(--line-2);text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}",
      "table.vx tr.tot td{font-weight:700;background:var(--surface-2)}table.vx tr.tot td:first-child{background:var(--surface-2)}",
      "table.vx tr.sel td{background:var(--brand-soft)}table.vx tr.sel td:first-child{background:var(--brand-soft)}",
      "table.vx tr:hover td{background:var(--surface-2)}",
      "table.vx td.neg{color:var(--bad)}",
      ".vx-name{display:flex;align-items:center;gap:6px;overflow:hidden}",
      ".vx-name .t{overflow:hidden;text-overflow:ellipsis}.vx-name .s{color:var(--muted);font-size:11.5px;overflow:hidden;text-overflow:ellipsis}",
      ".vx-car{width:20px;height:20px;flex:none;border:0;background:none;color:var(--fg-2);cursor:pointer;border-radius:4px;display:inline-flex;align-items:center;justify-content:center;transition:transform .12s}",
      ".vx-car:hover{background:var(--surface-3)}.vx-car.open{transform:rotate(90deg)}.vx-car.leaf{visibility:hidden}",
      ".vx-lv{font-size:10.5px;color:var(--muted);border:1px solid var(--line);border-radius:4px;padding:0 4px;flex:none}",
      ".vx-more td{color:var(--brand);cursor:pointer;text-align:left !important}",
      ".vx-res{max-height:340px;overflow:auto;min-width:340px}.vx-res button{display:flex;gap:8px;width:100%;text-align:left;border:0;background:none;padding:6px 8px;border-radius:6px;cursor:pointer;color:var(--fg)}",
      ".vx-res button:hover{background:var(--surface-2)}.vx-res .lv{color:var(--muted);font-size:11px;min-width:76px}",
      ".vx-foot{display:flex;gap:12px;align-items:center;padding:8px 16px;color:var(--muted);font-size:12px;border-top:1px solid var(--line-2)}"
    ].join("\n") }));
  }

  M.page("var-explorer", {
    render: function (ctx) {
      css();
      var me = ctx.me || { can: {} };
      M.setHeader({ title: "Variant Explorer", crumbs: [{ label: "Variant Explorer" }],
        sub: "Variant Article Data as a drill-down tree. Drag the levels into the order you think in, expand any row, double-click to drill into it. Numbers are the Variant Article Data numbers for the summary's day, refreshed every morning after the day-wise load.",
        tiles: ["As of", "Sale", "GM %", "Store stock", "Stock, no sale", "PO pending"].map(function (k) { return { k: k, skel: true }; }) });
      return M.get(API + "/meta").then(function (meta) { if (ctx.alive()) return start(ctx, me, meta); }, function (e) {
        if (!ctx.alive()) return;
        M.setHeader({ tiles: [] });
        ctx.main.appendChild(el("div", { "class": "notice bad" }, [M.icon("info", 16), el("span", { text: "The Variant Explorer could not be opened: " + e.message })]));
      });
    }
  });

  function start(ctx, me, meta) {
    var LV = {}; meta.levels.forEach(function (l) { LV[l.key] = l; });
    var saved = M.store.get("vx.state", {}) || {};
    var st = {
      levels: (saved.levels || meta.presets.store).filter(function (k) { return LV[k]; }),
      window: saved.window || "MTD", groups: saved.groups || { sale: 1, stock: 1, derived: 1, grc: 0, po: 0, counts: 1 },
      unit: saved.unit || "L", heat: saved.heat !== false, filters: saved.filters || {},
      sort: saved.sort || "SALE_V", desc: saved.desc !== false, focus: [], sel: null
    };
    function persist() { M.store.set("vx.state", { levels: st.levels, window: st.window, groups: st.groups, unit: st.unit, heat: st.heat, filters: st.filters, sort: st.sort, desc: st.desc }); }
    var ready = meta.ready, latest = meta.latest;

    // ── masthead ──
    var refBtn = el("button", { type: "button", "class": "btn", title: "Read the latest summary again" }, [M.icon("refresh", 15), "Refresh"]);
    var rebuildBtn = meta.can.rebuild ? el("button", { type: "button", "class": "btn", title: "Rebuild the summary from the day-wise facts now (MIS admin)" }, [M.icon("gear", 15), "Rebuild"]) : null;
    var exportBtn = meta.can.export ? el("button", { type: "button", "class": "btn" }, [M.icon("down", 15), "Excel"]) : null;
    M.setHeader({ actions: [refBtn, rebuildBtn, exportBtn] });
    refBtn.addEventListener("click", function () {
      M.action(refBtn, "Reading…", function () { return M.get(API + "/meta?refresh=1").then(function () { M.go(location.pathname, true); }); }).catch(function () { /* toasted */ });
    });
    // while a build is running, look again every minute and reload once it is done
    if (latest && (latest.status === "BUILDING" || latest.status === "REQUESTED")) {
      var poll = setInterval(function () {
        M.get(API + "/meta?refresh=1", { quiet: true }).then(function (m2) {
          if (!ctx.alive()) return;
          if (!m2.latest || (m2.latest.status !== "BUILDING" && m2.latest.status !== "REQUESTED")) {
            clearInterval(poll);
            M.toast(m2.latest && m2.latest.status === "OK" ? "The summary for " + m2.latest.as_of + " is ready." : "The rebuild finished: " + (m2.latest ? m2.latest.status : "?"), m2.latest && m2.latest.status === "OK" ? "ok" : "bad");
            M.go(location.pathname, true);
          }
        }, function () { /* keep polling */ });
      }, 60000);
      ctx.onLeave(function () { clearInterval(poll); });
    }
    if (rebuildBtn) rebuildBtn.addEventListener("click", function () {
      M.confirm("Rebuild the Variant Explorer summary?", "It re-runs the Variant Article Data query for the newest fully loaded day, all stores - a few minutes of Snowflake warehouse time. The current summary stays in use until the new one is ready.", "Rebuild", false).then(function (ok) {
        if (!ok) return;
        M.action(rebuildBtn, "Asking…", function () { return M.post(API + "/rebuild", {}); }, function (r) { return r.queued ? "Rebuild requested - the worker starts it within a minute." : "A rebuild is already " + String(r.status).toLowerCase() + "."; }).catch(function () { /* toasted */ });
      });
    });

    var statusBox = el("div", { "class": "stack" });
    ctx.main.appendChild(statusBox);
    function drawStatus() {
      M.clear(statusBox);
      if (latest && (latest.status === "BUILDING" || latest.status === "REQUESTED"))
        statusBox.appendChild(el("div", { "class": "notice" }, [el("span", { "class": "spin" }), el("span", { text: (latest.status === "BUILDING" ? "Building the summary for " + latest.as_of + " (started " + String(latest.started_at || "").replace("T", " ").slice(0, 16) + " IST)" : "A rebuild was requested by " + (latest.requested_by || "an admin")) + ". The tree keeps showing " + (ready ? ready.as_of : "nothing") + " until it is done." })]));
      if (latest && latest.status === "FAILED")
        statusBox.appendChild(el("div", { "class": "notice warn" }, [M.icon("info", 16), el("span", { text: "The last rebuild (" + (latest.as_of || "") + ") failed: " + String(latest.error || "").slice(0, 300) + (ready ? " - still showing " + ready.as_of + "." : "") })]));
    }
    drawStatus();
    if (!ready) {
      M.setHeader({ tiles: [{ k: "As of", v: "–", s: "not built yet" }] });
      ctx.main.appendChild(el("div", { "class": "card" }, el("div", { "class": "card-b stack", style: { alignItems: "center", textAlign: "center", padding: "40px" } }, [
        M.icon("variant", 30), el("h2", { style: { margin: 0, fontSize: "16px" }, text: "The summary has not been built yet" }),
        el("p", { "class": "muted", style: { margin: 0 }, text: "It is built automatically every morning once the day-wise sale and stock load has finished." + (meta.can.rebuild ? " Use Rebuild above to build it now." : " Ask a MIS admin to build it now.") })])));
      return;
    }

    // ── toolbar: drill path, window, columns, units ──
    var pathBox = el("div", { "class": "vx-path", role: "list", "aria-label": "Drill path" });
    var dragFrom = null;
    function drawPath() {
      M.clear(pathBox);
      st.levels.forEach(function (k, i) {
        var x = el("button", { type: "button", title: "Remove " + LV[k].label, "aria-label": "Remove " + LV[k].label, text: "×" });
        var c = el("span", { "class": "vx-chip", draggable: "true", role: "listitem", title: "Drag to reorder" }, [el("span", { "class": "n", text: i + 1 }), el("b", { text: LV[k].label }), x]);
        x.addEventListener("click", function (e) { e.stopPropagation(); if (st.levels.length < 2) { M.toast("Keep at least one level.", "bad"); return; } st.levels.splice(i, 1); changedLevels(); });
        c.addEventListener("dragstart", function (e) { dragFrom = i; c.classList.add("drag"); try { e.dataTransfer.setData("text/plain", k); e.dataTransfer.effectAllowed = "move"; } catch (er) { /* old browsers */ } });
        c.addEventListener("dragend", function () { c.classList.remove("drag"); dragFrom = null; });
        c.addEventListener("dragover", function (e) { e.preventDefault(); c.classList.add("over"); });
        c.addEventListener("dragleave", function () { c.classList.remove("over"); });
        c.addEventListener("drop", function (e) { e.preventDefault(); c.classList.remove("over"); if (dragFrom === null || dragFrom === i) return; var mv = st.levels.splice(dragFrom, 1)[0]; st.levels.splice(i, 0, mv); changedLevels(); });
        pathBox.appendChild(c);
        if (i < st.levels.length - 1) pathBox.appendChild(el("span", { "class": "vx-arrow", "aria-hidden": "true", text: "›" }));
      });
      var add = el("button", { type: "button", "class": "btn sm ghost" }, [M.icon("plus", 13), "Level"]);
      add.addEventListener("click", function () {
        var left = meta.levels.filter(function (l) { return st.levels.indexOf(l.key) < 0; });
        if (!left.length) { M.toast("Every level is already in the path."); return; }
        M.menu(add, left.map(function (l) { return { label: l.label, fn: function () { st.levels.push(l.key); changedLevels(); } }; }));
      });
      var pre = el("button", { type: "button", "class": "btn sm ghost" }, [M.icon("cols", 13), "Presets"]);
      pre.addEventListener("click", function () {
        M.menu(pre, [{ label: "Store-first: Zone › Region › Store › Division › … › Variant", fn: function () { st.levels = meta.presets.store.slice(); changedLevels(); } },
          { label: "Product-first: Division › … › Variant › Store", fn: function () { st.levels = meta.presets.product.slice(); changedLevels(); } }]);
      });
      pathBox.appendChild(add); pathBox.appendChild(pre);
    }
    function changedLevels() { st.focus = st.focus.filter(function (p, i) { return st.levels[i] === p.level; }); persist(); drawPath(); reloadTree(); }

    var winSeg = el("div", { "class": "seg", role: "group", "aria-label": "Sale window" });
    meta.windows.forEach(function (w) {
      var b = el("button", { type: "button", "aria-pressed": String(st.window === w.key), text: w.key === "LYM" ? "LYSP M" : w.key, title: w.label });
      b.addEventListener("click", function () { st.window = w.key; [].forEach.call(winSeg.children, function (x) { x.setAttribute("aria-pressed", String(x === b)); }); persist(); reloadTree(); });
      winSeg.appendChild(b);
    });
    var unitSeg = el("div", { "class": "seg", role: "group", "aria-label": "Value units" });
    [["1", "₹"], ["L", "Lakh"], ["C", "Cr"]].forEach(function (u) {
      var b = el("button", { type: "button", "aria-pressed": String(st.unit === u[0]), text: u[1] });
      b.addEventListener("click", function () { st.unit = u[0]; [].forEach.call(unitSeg.children, function (x) { x.setAttribute("aria-pressed", String(x === b)); }); persist(); drawTable(); });
      unitSeg.appendChild(b);
    });
    var colsBtn = el("button", { type: "button", "class": "btn sm" }, [M.icon("cols", 14), "Columns"]);
    colsBtn.addEventListener("click", function () {
      M.menu(colsBtn, GROUPS.map(function (g) { return { label: (st.groups[g[0]] ? "✓ " : "   ") + g[1], on: !!st.groups[g[0]], fn: function () { st.groups[g[0]] = st.groups[g[0]] ? 0 : 1; persist(); drawTable(); } }; })
        .concat(["-", { label: (st.heat ? "✓ " : "   ") + "Heat colours", fn: function () { st.heat = !st.heat; persist(); drawTable(); } }]));
    });

    // ── slicers + jump-to search ──
    var slBox = el("div", { "class": "vx-sl" });
    function drawSlicers() {
      M.clear(slBox);
      Object.keys(st.filters).forEach(function (k) {
        if (!LV[k] || !(st.filters[k] || []).length) { delete st.filters[k]; return; }
        var ms = M.multiSelect(LV[k].label, function () { return valuesOf(k); }, st.filters[k], function (v) { if (v.length) st.filters[k] = v; else delete st.filters[k]; persist(); drawSlicers(); reloadTree(); });
        slBox.appendChild(ms.el);
      });
      var add = el("button", { type: "button", "class": "btn sm" }, [M.icon("filter", 13), "Slicer"]);
      add.addEventListener("click", function () {
        M.menu(add, meta.levels.filter(function (l) { return !st.filters[l.key]; }).map(function (l) { return { label: l.label, fn: function () {
          var tmp = M.multiSelect(l.label, function () { return valuesOf(l.key); }, [], function (v) { if (v.length) { st.filters[l.key] = v; persist(); drawSlicers(); reloadTree(); } });
          slBox.insertBefore(tmp.el, add); tmp.el.querySelector("button").click(); } }; }));
      });
      slBox.appendChild(add);
      if (Object.keys(st.filters).length) {
        var clr = el("button", { type: "button", "class": "btn sm ghost", text: "Clear slicers" });
        clr.addEventListener("click", function () { st.filters = {}; persist(); drawSlicers(); reloadTree(); });
        slBox.appendChild(clr);
      }
    }
    function valuesOf(k) {
      return M.post(API + "/values", { level: k, filters: st.filters }).then(function (r) {
        return (r.values || []).map(function (x) { return { value: x.value, label: x.label ? x.value + " · " + x.label : x.value }; });
      });
    }
    var search = el("input", { type: "search", placeholder: "Jump to store, maj-cat, vendor, article…", style: { minWidth: "300px" }, "aria-label": "Jump to" });
    var doSearch = M.debounce(function () {
      var q = search.value.trim();
      if (q.length < 2) { M.closePop(); return; }
      M.post(API + "/search", { q: q }).then(function (r) {
        if (search.value.trim() !== q) return;
        var box = el("div", { "class": "vx-res" });
        if (!(r.results || []).length) box.appendChild(el("div", { "class": "muted small", style: { padding: "8px" }, text: "Nothing matches “" + q + "”." }));
        (r.results || []).forEach(function (x) {
          var b = el("button", { type: "button" }, [el("span", { "class": "lv", text: x.levelLabel }), el("span", { text: x.value + (x.label ? " · " + x.label : "") })]);
          b.addEventListener("click", function () {
            M.closePop(); search.value = "";
            st.filters[x.level] = [x.value]; persist(); drawSlicers(); reloadTree();
            M.toast(x.levelLabel + " " + x.value + " added as a slicer.");
          });
          box.appendChild(b);
        });
        M.popover(search, [el("div", { "class": "pop-b" }, [box])]);
      }, function (e) { M.toast(e.message, "bad"); });
    }, 300);
    search.addEventListener("input", doSearch);

    var card = el("div", { "class": "card" });
    card.appendChild(el("div", { "class": "vx-bar" }, [el("div", { "class": "f", style: { flex: "1 1 520px" } }, [el("span", { "class": "muted tiny", text: "DRILL PATH  (drag to reorder)" }), pathBox]),
      el("div", { "class": "f" }, [el("span", { "class": "muted tiny", text: "SALE WINDOW" }), winSeg]),
      el("div", { "class": "f" }, [el("span", { "class": "muted tiny", text: "VALUES IN" }), unitSeg]), colsBtn]));
    card.appendChild(el("div", { "class": "vx-bar" }, [el("label", { "class": "f" }, ["Jump to", search]), el("div", { "class": "f", style: { flex: "1" } }, [el("span", { "class": "muted tiny", text: "SLICERS" }), slBox])]));
    var crumb = el("div", { "class": "vx-crumb" });
    card.appendChild(crumb);
    var wrap = el("div", { "class": "vx-wrap" }), foot = el("div", { "class": "vx-foot" });
    card.appendChild(wrap); card.appendChild(foot);
    ctx.main.appendChild(card);

    // ── the tree ──
    var root = null, rows = [], seq = 0, cache = {};
    function nodeKey(path) { return path.map(function (p) { return p.level + "=" + p.value; }).join("|"); }
    function fetchKids(node, offset) {
      var level = st.levels[node.depth];
      var body = { path: node.path, level: level, filters: st.filters, window: st.window, sort: st.sort, desc: st.desc, limit: 200, offset: offset || 0 };
      var key = JSON.stringify(body);
      if (cache[key]) return Promise.resolve(cache[key]);
      return M.post(API + "/nodes", body).then(function (r) { cache[key] = r; return r; });
    }
    function mkNode(parent, r) {
      var level = st.levels[parent.depth];
      return { path: parent.path.concat([{ level: level, value: r.value }]), depth: parent.depth + 1, level: level, value: r.value, label: r.label,
               v: derive(r.values), open: false, kids: null, more: false, loading: false, parent: parent };
    }
    function expand(node, offset) {
      if (node.depth >= st.levels.length) return Promise.resolve();
      node.loading = true; drawTable();
      var my = seq;
      return fetchKids(node, offset).then(function (r) {
        if (my !== seq || !ctx.alive()) return;
        if (!offset) { node.kids = []; if (r.total && node === root) node.v = derive(r.total); }
        r.rows.forEach(function (x) { node.kids.push(mkNode(node, x)); });
        // the KPI columns are worked out here, so the server cannot order by them - sort what was fetched
        if (DERIVED[st.sort]) node.kids.sort(function (a, b) {
          var x = a.v ? a.v[st.sort] : null, y = b.v ? b.v[st.sort] : null;
          if (x === null || x === undefined) return 1; if (y === null || y === undefined) return -1;
          return st.desc ? y - x : x - y;
        });
        node.more = r.more; node.open = true; node.loading = false; node.ms = r.ms; node.table = r.table;
        drawTable();
      }, function (e) { node.loading = false; drawTable(); M.toast(e.message, "bad"); });
    }
    function reloadTree() {
      seq++; cache = {};
      var openKeys = {};
      (function walk(n) { if (n && n.open && n.kids) { openKeys[nodeKey(n.path)] = 1; n.kids.forEach(walk); } })(root);
      root = { path: st.focus.slice(), depth: st.focus.length, level: null, label: "Total", v: null, open: false, kids: null, parent: null };
      drawCrumb();
      var my = seq;
      return expand(root).then(function () {
        // re-open what was open (same path keys), at most 40 nodes, so a column change keeps the reader's place
        var queue = (root.kids || []).slice(), n = 0;
        function next() {
          if (my !== seq || !queue.length || n >= 40) return;
          var k = queue.shift();
          if (openKeys[nodeKey(k.path)]) { n++; return expand(k).then(function () { queue = (k.kids || []).concat(queue); return next(); }); }
          return next();
        }
        return next();
      });
    }
    function drawCrumb() {
      M.clear(crumb);
      var all = el("a", { text: "All" });
      all.addEventListener("click", function () { st.focus = []; reloadTree(); });
      crumb.appendChild(M.icon("home", 14)); crumb.appendChild(all);
      st.focus.forEach(function (p, i) {
        crumb.appendChild(el("span", { "class": "sep", text: "›" }));
        var a = el("a", { text: LV[p.level].label + ": " + p.value });
        a.addEventListener("click", function () { st.focus = st.focus.slice(0, i + 1); reloadTree(); });
        crumb.appendChild(i === st.focus.length - 1 ? el("b", { text: LV[p.level].label + ": " + p.value }) : a);
      });
      if (st.focus.length) {
        var up = el("button", { type: "button", "class": "btn sm ghost", style: { marginLeft: "auto" } }, [M.icon("chev", 13), "Drill up"]);
        up.addEventListener("click", function () { st.focus.pop(); reloadTree(); });
        crumb.appendChild(up);
      } else crumb.appendChild(el("span", { "class": "muted tiny", style: { marginLeft: "auto" }, text: "Double-click a row to drill into it · click a column to sort" }));
    }
    function drillInto(n) { if (n.depth >= st.levels.length) return; st.focus = n.path.slice(); reloadTree(); }

    function visible() {
      var out = [];
      if (!root) return out;
      out.push({ node: root, total: true });
      (function walk(n) {
        (n.kids || []).forEach(function (k) { out.push({ node: k }); if (k.open) walk(k); });
        if (n.open && n.more) out.push({ more: n });
      })(root);
      return out;
    }
    function cols() { return MEAS.filter(function (m) { return st.groups[m.g]; }); }
    function fmtv(m, v) {
      if (v === null || v === undefined || v === "") return "";
      if (m.f === "p") return (v * 100).toFixed(1) + "%";
      if (m.f === "d") return M.fmt(v, "int");
      if (m.f === "v") { var d = st.unit === "C" ? 1e7 : st.unit === "L" ? 1e5 : 1; return d === 1 ? M.fmt(v, "int") : (v / d).toFixed(2); }
      return M.fmt(v, "int");
    }
    function drawTable() {
      var cs = cols(), vis = visible();
      rows = vis;
      // heat scale per column and depth: the largest absolute value among the rows shown at that depth
      var maxBy = {};
      if (st.heat) vis.forEach(function (x) { if (!x.node || x.total) return; cs.forEach(function (m) {
        if (m.f === "p" || m.f === "d") return; var v = Math.abs(Number(x.node.v && x.node.v[m.k]) || 0), k = m.k + "@" + x.node.depth; if (v > (maxBy[k] || 0)) maxBy[k] = v; }); });
      var t = el("table", { "class": "vx" }), th = el("thead"), tb = el("tbody");
      var g1 = el("tr"), g2 = el("tr");
      g1.appendChild(el("th", { "class": "g", rowspan: "2", style: { textAlign: "left", verticalAlign: "bottom", cursor: "pointer" }, title: "Sort by name", onclick: function () { setSort("label"); } },
        [st.levels.map(function (k) { return LV[k].label; }).join(" › ") + (st.sort === "label" ? (st.desc ? " ▼" : " ▲") : "")]));
      var lastG = null, span = null;
      cs.forEach(function (m) {
        var gl = (GROUPS.filter(function (g) { return g[0] === m.g; })[0] || [0, ""])[1] + (m.g === "sale" || m.g === "grc" ? " · " + (st.window === "LYM" ? "LYSP month" : st.window) : "");
        if (gl !== lastG) { span = el("th", { "class": "g", colspan: "1", text: gl }); g1.appendChild(span); lastG = gl; } else span.colSpan += 1;
        var unit = m.f === "v" && st.unit !== "1" ? (st.unit === "C" ? " (Cr)" : " (L)") : "";
        g2.appendChild(el("th", { title: (m.t || m.l) + " · click to sort", onclick: function () { setSort(m.k); } }, [m.l + unit + (st.sort === m.k ? (st.desc ? " ▼" : " ▲") : "")]));
      });
      th.appendChild(g1); th.appendChild(g2); t.appendChild(th);
      vis.forEach(function (x) {
        if (x.more) {
          var tr0 = el("tr", { "class": "vx-more" }, [el("td", { colspan: String(cs.length + 1) }, [el("span", { style: { paddingLeft: (x.more.depth - st.focus.length) * 18 + 26 + "px" }, text: "Show more " + LV[st.levels[x.more.depth]].label.toLowerCase() + "…" })])]);
          tr0.addEventListener("click", function () { expand(x.more, x.more.kids.length); });
          tb.appendChild(tr0); return;
        }
        var n = x.node, leaf = n.depth >= st.levels.length, ind = (n.depth - st.focus.length) * 18;
        var car = el("button", { type: "button", "class": "vx-car" + (n.open ? " open" : "") + (leaf ? " leaf" : ""), "aria-label": (n.open ? "Collapse " : "Expand ") + (n.value || "total"), "aria-expanded": String(!!n.open) },
          [n.loading ? el("span", { "class": "spin", style: { width: "12px", height: "12px" } }) : M.icon("chev", 13)]);
        car.addEventListener("click", function (e) { e.stopPropagation(); if (leaf) return; if (n.open) { n.open = false; drawTable(); } else if (n.kids) { n.open = true; drawTable(); } else expand(n); });
        var name = x.total ? el("div", { "class": "vx-name", style: { paddingLeft: ind + "px" } }, [car, el("span", { "class": "t", text: st.focus.length ? "Total · " + st.focus.map(function (p) { return p.value; }).join(" › ") : "Grand total" })])
          : el("div", { "class": "vx-name", style: { paddingLeft: ind + "px" }, title: (n.value || "") + (n.label ? " · " + n.label : "") }, [car, el("span", { "class": "vx-lv", text: LV[n.level].label }),
            el("span", { "class": "t", text: n.value }), n.label ? el("span", { "class": "s", text: n.label }) : null]);
        var tr = el("tr", { "class": (x.total ? "tot" : "") + (st.sel === n ? " sel" : "") }, [el("td", {}, [name])]);
        cs.forEach(function (m) {
          var v = n.v ? n.v[m.k] : null, td = el("td", { text: fmtv(m, v) });
          if (Number(v) < 0) td.classList.add("neg");
          if (st.heat && !x.total && m.f !== "p" && m.f !== "d" && v) {
            var mx = maxBy[m.k + "@" + n.depth];
            if (mx) td.style.background = "color-mix(in srgb, var(--brand-2) " + Math.round(4 + 26 * Math.abs(Number(v)) / mx) + "%, transparent)";
          }
          tr.appendChild(td);
        });
        tr.addEventListener("click", function () { st.sel = n; tilesFor(n); drawTable(); });
        if (!x.total) tr.addEventListener("dblclick", function () { drillInto(n); });
        tr.addEventListener("contextmenu", function (e) {
          if (x.total) return; e.preventDefault();
          M.menu(tr.firstChild, [{ label: "Drill into " + n.value, icon: "chev", fn: function () { drillInto(n); } },
            { label: "Slice everything by " + LV[n.level].label + " = " + n.value, icon: "filter", fn: function () { st.filters[n.level] = [n.value]; persist(); drawSlicers(); reloadTree(); } },
            { label: "Expand all under it (one level)", icon: "plus", fn: function () { expandLevel(n); } }]);
        });
        tb.appendChild(tr);
      });
      t.appendChild(tb);
      var keepScroll = wrap.scrollTop;
      M.clear(wrap).appendChild(t); wrap.scrollTop = keepScroll;
      var shown = vis.filter(function (x) { return x.node && !x.total; }).length;
      M.clear(foot).appendChild(el("span", { text: M.fmt(shown, "int") + " rows shown" }));
      foot.appendChild(el("span", { text: "· summary of " + ready.as_of + " (built " + String(ready.finished_at || "").replace("T", " ").slice(0, 16) + " IST" + (ready.sale_source ? ", sale " + ready.sale_source : "") + ")" }));
      if (root && root.ms !== undefined) foot.appendChild(el("span", { text: "· last query " + root.ms + " ms on " + String(root.table || "").replace("VAR_EXP_", "").toLowerCase() }));
      if (!st.sel && root && root.v) tilesFor(root);
    }
    function expandLevel(n) {
      var targets = (n.kids || []).filter(function (k) { return !k.open && k.depth < st.levels.length; }).slice(0, 60);
      var p = n.open ? Promise.resolve() : expand(n);
      p.then(function () { targets = (n.kids || []).filter(function (k) { return !k.open && k.depth < st.levels.length; }).slice(0, 60);
        return targets.reduce(function (acc, k) { return acc.then(function () { return expand(k); }); }, Promise.resolve()); });
    }
    function setSort(k) { if (st.sort === k) st.desc = !st.desc; else { st.sort = k; st.desc = k !== "label"; } persist(); reloadTree(); }
    function tilesFor(n) {
      var v = n.v || {}, name = n === root ? (st.focus.length ? st.focus.map(function (p) { return p.value; }).join(" › ") : "all stores, all articles") : LV[n.level].label + " " + n.value;
      var w = st.window === "LYM" ? "LYSP month" : st.window;
      M.setHeader({ tiles: [
        { k: "As of", v: M.fmtDate(ready.as_of), s: "summary of the day-wise facts" },
        { k: "Sale " + w, v: M.compact(v.SALE_V), s: M.fmt(v.SALE_Q, "int") + " pcs · " + name },
        { k: "GM % " + w, v: v.GM_PCT === null || v.GM_PCT === undefined ? "–" : (v.GM_PCT * 100).toFixed(1) + "%", s: "GM " + M.compact(v.GM_V) },
        { k: "Store stock", v: M.compact(v.STK_V), s: M.fmt(v.STK_Q, "int") + " pcs" + (v.COVER ? " · " + M.fmt(v.COVER, "int") + " days cover" : "") },
        { k: "Stock, no sale", v: M.fmt(v.N_STK_NOSALE, "int"), s: v.N_VAR ? Math.round(100 * v.N_STK_NOSALE / v.N_VAR) + "% of " + M.fmt(v.N_VAR, "int") + " store-variants" : "", cls: "down" },
        { k: "PO pending", v: M.compact(v.PO_PEND_V), s: M.fmt(v.PO_PEND_Q, "int") + " pcs open" }] });
    }

    if (exportBtn) exportBtn.addEventListener("click", function () {
      var cs = cols();
      var out = rows.filter(function (x) { return x.node; }).map(function (x) {
        var n = x.node, vals = {};
        cs.forEach(function (m) { var v = n.v ? n.v[m.k] : null; vals[m.k] = v === null || v === undefined ? null : Number(v); });
        return { depth: x.total ? 0 : n.depth - st.focus.length, label: x.total ? "Total" : LV[n.level].label + ": " + n.value + (n.label ? " · " + n.label : ""), values: vals };
      });
      var columns = [{ key: "name", label: st.levels.map(function (k) { return LV[k].label; }).join(" > ") }].concat(cs.map(function (m) {
        return { key: m.k, label: m.l + (m.g === "sale" || m.g === "grc" ? " " + st.window : ""), fmt: m.f === "p" ? "pct" : m.f === "d" ? "int" : m.f === "v" ? "dec" : "int" }; }));
      var sub = "As of " + ready.as_of + " · window " + st.window + (st.focus.length ? " · " + st.focus.map(function (p) { return LV[p.level].label + " " + p.value; }).join(" › ") : "") +
        (Object.keys(st.filters).length ? " · slicers: " + Object.keys(st.filters).map(function (k) { return LV[k].label + " = " + st.filters[k].join(", "); }).join("; ") : "");
      M.action(exportBtn, "Building…", function () { return M.download("POST", API + "/export", { title: "Variant Explorer", subtitle: sub, columns: columns, rows: out }, "VARIANT_EXPLORER.xlsx"); },
        function (f) { return "Downloaded " + f; }).catch(function () { /* toasted */ });
    });

    drawPath(); drawSlicers();
    return reloadTree();
  }
})();
