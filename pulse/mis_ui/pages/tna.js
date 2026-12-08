// TNA Report (DFS /sf-mis-tna, SfTnaReport.jsx): V2RETAIL.BRONZE.SRM_TNA_REPORT, the SRM portal's Time-and-Action
// extract - one row per PENDING PO line and one block of columns per production STAGE, in the order the goods move
// through them. Group by / measures / stages / stage columns are picked; value filters (ANDed across dimensions,
// ORed within one, run BEFORE the grouping) and number conditions (a HAVING over the group, run AFTER it) are
// separate on purpose. API: /api/v1/mis/tna/{params, result, values, export?fmt=xlsx|csv}.
// V2Pulse addition (DFS has no saved TNA reports): /mis/tna is a gallery of SAVED TNA reports (Postgres
// ops.mis_saved_report via /api/v1/mis/saved/tna, pulse/modules/mis_saved_reports.py). The explorer below is reused:
// ?explore=1 as before (nothing saved), ?new=1 / ?edit=<slug> / ?copy=<slug> as the builder with Save, and
// /mis/tna/r/<slug> to open a saved report (changes there last for that visit only).
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/tna";
  // The stage columns that hold a NUMBER. BUD / ACT / STATUS are text (a date or a word).
  var NUM_STAGE_COLS = { DELAY: 1, DONE: 1, PEND: 1 };
  var OPS = [">", ">=", "<", "<=", "=", "!="];
  // grid header condition ops -> the engine's operators
  var GRID_OPS = { gt: ">", gte: ">=", lt: "<", lte: "<=", eq: "=", ne: "!=" };

  function note(text) { return el("p", { "class": "muted tiny", style: { margin: "6px 0 0" }, text: text }); }
  var SAVED = "/api/v1/mis/saved/tna";
  var SUB = "The SRM portal's Time-and-Action extract: one row per pending PO line and one block of columns per stage, in the order the goods move through them. At the default grain (PO × article × store) every column is the line's own value; group by a vendor or a category and the same columns become the aggregate their header names.";
  // Saved date rules - resolved every time a report opens or is dumped (pulse/modules/mis_saved_reports.resolve_range)
  var RULES = [["all", "Whole extract (no dates)"], ["next_days", "Next N days"], ["last_days", "Last N days"],
               ["this_month", "This month"], ["next_month", "Next month"], ["last_month", "Last month"]];
  function ruleRange(rule) {
    var r = rule || {}, t = M.today(), n = Math.max(1, Math.min(parseInt(r.days, 10) || 30, 366));
    if (r.kind === "last_days") return [M.addDays(t, 1 - n), t];
    if (r.kind === "next_days") return [t, M.addDays(t, n - 1)];
    var off = { this_month: 0, last_month: -1, next_month: 1 }[r.kind];
    if (off === undefined) return ["", ""];
    var y = +t.slice(0, 4), m = +t.slice(5, 7) - 1 + off;
    y += Math.floor(m / 12); m = ((m % 12) + 12) % 12;
    return [new Date(Date.UTC(y, m, 1)).toISOString().slice(0, 10), new Date(Date.UTC(y, m + 1, 0)).toISOString().slice(0, 10)];
  }
  function ruleText(rule, basis) {
    var r = rule || {}, n = parseInt(r.days, 10) || 30;
    var t = { next_days: "next " + n + " days", last_days: "last " + n + " days", this_month: "this month", next_month: "next month", last_month: "last month" }[r.kind];
    return t ? (basis || "DELIVERY_DATE") + " in the " + t : "whole extract";
  }
  function isMine(r, me) { return !!r && !!me && String(r.createdBy || "").toUpperCase() === String(me.emp_code || "").toUpperCase(); }
  function canChange(r, me) { return !!r && !!me && ((isMine(r, me) && me.can.manage) || !!me.can.admin); }
  function plural(n, w) { return M.fmt(n, "int") + " " + w + (n === 1 ? "" : "s"); }

  M.page("tna", {
    render: function (ctx) {
      var me = ctx.me || { can: {} };
      if (ctx.route.slug) {
        return M.get(SAVED + "/" + encodeURIComponent(ctx.route.slug)).then(function (rep) {
          if (ctx.alive()) return explorer(ctx, "view", rep);
        }, function (e) {
          if (!ctx.alive()) return;
          M.setHeader({ title: "TNA Report", crumbs: [{ label: "TNA Report", href: "/mis/tna" }] });
          ctx.main.appendChild(el("div", { "class": "notice bad" }, [M.icon("info", 16), el("span", { text: e.message })]));
        });
      }
      var edit = M.qs("edit"), copy = M.qs("copy");
      if (M.qs("explore")) return explorer(ctx, "explore", null);
      if (M.qs("new") || edit || copy) {
        if (!me.can.manage) { M.toast("Building or changing a TNA report needs the MIS manage permission.", "bad"); return explorer(ctx, "explore", null); }
        if (M.qs("new")) return explorer(ctx, "new", null);
        return M.get(SAVED + "/" + encodeURIComponent(edit || copy)).then(function (rep) {
          if (!ctx.alive()) return;
          if (edit && !canChange(rep, me)) { M.toast("“" + rep.name + "” was created by " + rep.createdBy + "; only they can change it. This is a copy you can save as your own.", "bad"); return explorer(ctx, "copy", rep); }
          return explorer(ctx, edit ? "edit" : "copy", rep);
        }, function (e) { if (ctx.alive()) { M.toast(e.message, "bad"); return gallery(ctx); } });
      }
      return gallery(ctx);
    }
  });

  // ── the gallery of saved TNA reports ─────────────────────────────────────────────────────────────
  function gallery(ctx) {
    var me = ctx.me || { can: {} }, reports = [], q = "", who = M.store.get("tna.who", "all");
    var newBtn = me.can.manage ? el("button", { type: "button", "class": "btn primary", onclick: function () { M.go("/mis/tna?new=1"); } }, [M.icon("plus", 15), "New report"]) : null;
    var exploreBtn = el("button", { type: "button", "class": "btn", title: "Pick and look at the extract without saving anything", onclick: function () { M.go("/mis/tna?explore=1"); } }, [M.icon("play", 15), "Explore the extract"]);
    var refBtn = el("button", { type: "button", "class": "btn", onclick: function () { reload(); } }, [M.icon("refresh", 15), "Refresh"]);
    M.setHeader({ title: "TNA Report",
      sub: "Saved TNA reports: each keeps its group by, measures, stages, filters, conditions and a date rule, and re-reads the latest SRM extract every time it is opened or dumped. Explore the extract to look around without saving.",
      crumbs: [{ label: "TNA Report", href: "/mis/tna" }], actions: [newBtn, exploreBtn, refBtn],
      tiles: ["Reports", "Mine", "Shared", "In the sidebar"].map(function (k) { return { k: k, skel: true }; }) });
    function tiles() {
      M.setHeader({ tiles: [{ k: "Reports", v: M.fmt(reports.length, "int"), s: "you can open" },
        { k: "Mine", v: M.fmt(reports.filter(function (r) { return isMine(r, me); }).length, "int"), s: "created by you" },
        { k: "Shared", v: M.fmt(reports.filter(function (r) { return r.isShared; }).length, "int"), s: "with everyone" },
        { k: "In the sidebar", v: M.fmt(reports.filter(function (r) { return r.showInSidebar !== false; }).length, "int"), s: "listed under TNA Report" }] });
    }
    var search = el("input", { type: "search", placeholder: "Name, URL, description or owner", style: { minWidth: "280px" }, "aria-label": "Search reports" });
    search.addEventListener("input", M.debounce(function () { q = search.value.trim().toLowerCase(); draw(); }, 200));
    var seg = el("div", { "class": "seg", role: "group", "aria-label": "Whose reports" });
    [["all", "All"], ["mine", "Mine"], ["shared", "Shared with me"], ["private", "Private"]].forEach(function (w) {
      var b = el("button", { type: "button", "aria-pressed": String(who === w[0]), text: w[1] });
      b.addEventListener("click", function () { who = w[0]; M.store.set("tna.who", who); [].forEach.call(seg.children, function (x) { x.setAttribute("aria-pressed", String(x === b)); }); draw(); });
      seg.appendChild(b);
    });
    var countEl = el("span", { "class": "muted small" });
    ctx.main.appendChild(el("div", { "class": "card" }, el("div", { "class": "fbar" }, [el("label", { "class": "f" }, ["Search", search]),
      el("div", { "class": "f" }, ["Show", seg]), el("span", { "class": "spacer" }), countEl])));
    var gal = el("div", { "class": "rgrid" });
    ctx.main.appendChild(gal);
    function summary(d) {
      d = d || {};
      var nf = Object.keys(d.filters || {}).filter(function (k) { return (d.filters[k] || []).length; }).length;
      return [(d.group_by || []).join(" × ") || "per PO line", plural((d.measures || []).length, "measure"), plural((d.stages || []).length, "stage"),
        ruleText(d.date_rule, d.date_basis), nf ? plural(nf, "filter") : null,
        (d.conditions || []).length ? plural(d.conditions.length, "condition") : null].filter(Boolean).join(" · ");
    }
    function remove(r) {
      M.confirm("Delete “" + r.name + "”?", "It disappears for everyone it is shared with. Dump schedules that use it will fail until they are changed.", "Delete report", true).then(function (ok) {
        if (!ok) return;
        M.api("DELETE", SAVED + "/" + r.id).then(function () { M.toast("Deleted.", "ok"); M.refreshSidebarReports(); reload(); }, function (e) { M.toast(e.message, "bad"); });
      });
    }
    function draw() {
      M.clear(gal);
      var list = reports.filter(function (r) {
        var mine = isMine(r, me);
        if (who === "mine" && !mine) return false;
        if (who === "shared" && (mine || !r.isShared)) return false;
        if (who === "private" && r.isShared) return false;
        return !q || [r.name, r.slug, r.description, r.createdBy].join(" ").toLowerCase().indexOf(q) >= 0;
      });
      countEl.textContent = plural(list.length, "report");
      if (!reports.length) {
        gal.appendChild(el("div", { "class": "card", style: { gridColumn: "1 / -1" } }, el("div", { "class": "card-b stack", style: { alignItems: "center", textAlign: "center", padding: "40px" } }, [
          M.icon("report", 30), el("h2", { style: { margin: 0, fontSize: "16px" }, text: "No TNA reports yet" }),
          el("p", { "class": "muted", style: { margin: 0 }, text: me.can.manage ? "New report opens the TNA page: pick the grain, measures, stages and filters, check the rows, then save it under a name."
            : "TNA reports others share will appear here. Explore the extract meanwhile." }),
          el("div", { "class": "row" }, [me.can.manage ? el("button", { type: "button", "class": "btn primary", onclick: function () { M.go("/mis/tna?new=1"); } }, [M.icon("plus", 15), "New report"]) : null,
            el("button", { type: "button", "class": "btn", onclick: function () { M.go("/mis/tna?explore=1"); } }, [M.icon("play", 15), "Explore the extract"])])])));
        return;
      }
      if (!list.length) { gal.appendChild(el("div", { "class": "notice", style: { gridColumn: "1 / -1" }, text: "No report matches the search and the filter above." })); return; }
      list.forEach(function (r) {
        var href = "/mis/tna/r/" + encodeURIComponent(r.slug), mine = isMine(r, me);
        gal.appendChild(el("div", { "class": "rcard" }, [
          el("div", { "class": "top" }, [el("h3", {}, el("a", { href: href, text: r.name, title: r.name })),
            el("span", { "class": "chip " + (r.isShared ? "ok" : "grey"), title: r.isShared ? "Shared with everyone" : "Only you can see this", text: r.isShared ? "Shared" : "Private" })]),
          r.description ? el("p", { text: r.description }) : null,
          el("div", { "class": "sum", text: summary(r.definition) }),
          el("div", { "class": "foot" }, [el("span", { text: "by " + (r.createdBy || "–") + (mine ? " (you)" : "") }),
            r.updatedAt ? el("span", { title: M.fmtDate(r.updatedAt), text: "· updated " + M.ago(r.updatedAt) }) : null,
            r.showInSidebar === false ? el("span", { text: "· not in the sidebar" }) : null]),
          el("div", { "class": "acts" }, [el("a", { "class": "btn sm", href: href }, [M.icon("play", 13), "Open"]),
            me.can.manage ? el("button", { type: "button", "class": "btn sm ghost", title: "Start a new report from this one", onclick: function () { M.go("/mis/tna?copy=" + encodeURIComponent(r.slug)); } }, [M.icon("copy", 13), "Copy"]) : null,
            canChange(r, me) ? el("button", { type: "button", "class": "btn sm ghost", onclick: function () { M.go("/mis/tna?edit=" + encodeURIComponent(r.slug)); } }, [M.icon("edit", 13), "Edit"]) : null,
            el("span", { "class": "spacer" }),
            canChange(r, me) ? el("button", { type: "button", "class": "btn sm ghost", style: { color: "var(--bad)" }, onclick: function () { remove(r); } }, [M.icon("trash", 13), "Delete"]) : null])]));
      });
    }
    function reload() {
      return M.get(SAVED).then(function (r) { if (!ctx.alive()) return; reports = r.reports || []; tiles(); draw(); }, function (e) {
        if (!ctx.alive()) return;
        M.setHeader({ tiles: [] });
        M.clear(gal).appendChild(el("div", { "class": "notice bad", style: { gridColumn: "1 / -1" } }, [M.icon("info", 16), el("span", { text: "The saved TNA reports could not be read: " + e.message })]));
      });
    }
    return reload();
  }

  // ── the TNA page itself. mode: explore | new | edit | copy | view; rep = the saved report being opened, if any ──
  function explorer(ctx, mode, rep) {
      var me = ctx.me || { can: {} }, building = mode === "new" || mode === "edit" || mode === "copy";
      var def = (rep && rep.definition) || {};
      var st = { dims: [], meas: [], stages: [], stageCols: [], basis: "", from: "", to: "", search: "", filterDims: [], conds: [] };
      var E = { name: mode === "copy" ? rep.name + " (copy)" : rep ? rep.name : "", slug: mode === "edit" ? rep.slug : "",
                description: rep ? rep.description || "" : "", isShared: mode === "edit" ? !!rep.isShared : false,
                showInSidebar: rep ? rep.showInSidebar !== false : true, rule: JSON.parse(JSON.stringify(def.date_rule || { kind: "all", days: 30 })) };
      var dirty = false;
      var meta = null, lastRes = null;
      var dumpBtn = me.can.dumps && mode !== "new" && mode !== "copy" ? el("button", { type: "button", "class": "btn", onclick: function () {
        M.go("/mis/dumps?new=tna" + (rep && mode !== "explore" ? "&target=" + encodeURIComponent(rep.slug) : "")); } }, [M.icon("clock", 15), "Schedule a dump…"]) : null;
      var refreshBtn = el("button", { type: "button", "class": "btn", title: "Re-read the extract's counts and load stamp" }, [M.icon("refresh", 15), "Refresh stats"]);
      var saveBtn = el("button", { type: "button", "class": "btn primary" }, [M.icon("save", 15), "Save"]);
      var cancelBtn = el("button", { type: "button", "class": "btn" }, [M.icon("x", 15), "Cancel"]);
      cancelBtn.addEventListener("click", function () {
        var back = mode === "edit" ? "/mis/tna/r/" + encodeURIComponent(rep.slug) : "/mis/tna";
        if (!dirty) { M.go(back); return; }
        M.confirm("Leave without saving?", "The changes to this report have not been saved.", "Discard changes", true).then(function (ok) { if (ok) M.go(back); });
      });
      var title = { explore: "TNA Report", "new": "New TNA report", edit: "Edit TNA report", copy: "Copy of a TNA report", view: rep ? rep.name : "TNA Report" }[mode];
      var actions = building ? [cancelBtn, saveBtn]
        : mode === "view" ? [canChange(rep, me) ? el("a", { "class": "btn", href: "/mis/tna?edit=" + encodeURIComponent(rep.slug) }, [M.icon("edit", 15), "Edit report"]) : null,
            me.can.manage ? el("a", { "class": "btn", href: "/mis/tna?copy=" + encodeURIComponent(rep.slug), title: "Start a new report from this one" }, [M.icon("copy", 15), "Copy"]) : null,
            dumpBtn, el("a", { "class": "btn", href: "/mis/tna" }, [M.icon("report", 15), "All TNA reports"])]
        : [refreshBtn, dumpBtn];
      M.setHeader({ title: title,
        sub: mode === "view" ? (rep.description ? rep.description + " · " : "") + "Saved TNA report by " + (rep.createdBy || "–") + " · " + ruleText(def.date_rule, def.date_basis) + ". Changes made here last for this visit only."
          : mode === "edit" ? "Changing “" + rep.name + "” - saved for everyone who opens or schedules it."
          : mode === "copy" ? "A new report, starting from “" + rep.name + "”. Saving it does not change the original."
          : mode === "new" ? "Pick the grain, measures, stages, filters and date range, check the rows below, then save it under a name." : SUB,
        crumbs: [{ label: "TNA Report", href: "/mis/tna" }, { label: mode === "explore" ? "Explore" : title }],
        actions: actions,
        tiles: ["Lines", "Articles", "Pending qty", "Pending value", "Overdue lines", "Stale lines", "Extract loaded"].map(function (k) { return { k: k, skel: true }; }) });

      function tiles() {
        var s = (meta && meta.stats) || {};
        var pct = s.rows ? Math.round(100 * (s.overdueLines || 0) / s.rows) + "% of lines" : "";
        M.setHeader({ tiles: [
          { k: "Lines", v: M.fmt(s.rows, "int"), s: M.fmt(s.pos, "int") + " POs · " + M.fmt(s.stores, "int") + " plants" },
          { k: "Articles", v: M.fmt(s.articles, "int"), s: M.fmt(s.vendors, "int") + " vendors" },
          { k: "Pending qty", v: M.compact(s.pendQty), s: M.fmt(s.pendQty, "int") + " pcs" },
          { k: "Pending value", v: M.compact(s.pendValue), s: "Rs " + M.fmt(s.pendValue, "int") },
          { k: "Overdue lines", v: M.fmt(s.overdueLines, "int"), s: pct, cls: s.overdueLines ? "down" : "" },
          { k: "Stale lines", v: M.fmt(s.staleLines, "int"), s: "not updated in SRM recently" },
          { k: "Extract loaded", v: s.loadedAt ? String(s.loadedAt).replace("T", " ").slice(0, 16) : "–", s: s.loadedAt ? M.ago(s.loadedAt) + " · a snapshot, as at this stamp" : "" }] });
      }

      return M.get(API + "/params").then(function (p) {
        if (!ctx.alive()) return;
        meta = p;
        st.dims = (p.defaultDims || []).slice(); st.meas = (p.defaultMeasures || []).slice();
        st.stages = (p.defaultStages || []).slice(); st.stageCols = (p.defaultStageCols || []).slice();
        st.basis = p.defaultDateBasis || "DELIVERY_DATE";
        if (rep) {
          [["group_by", "dims"], ["measures", "meas"], ["stages", "stages"], ["stage_cols", "stageCols"], ["filter_dims", "filterDims"]].forEach(function (x) {
            if (Array.isArray(def[x[0]])) st[x[1]] = def[x[0]].slice();
          });
          st.conds = (def.conditions || []).map(function (c) { return { field: c.field, op: c.op, value: c.value }; });
          if (def.date_basis) st.basis = def.date_basis;
          st.search = def.search || "";
          Object.keys(def.filters || {}).forEach(function (k) { if (st.filterDims.indexOf(k) < 0) st.filterDims.push(k); });
        }
        if (rep || building) { var rr0 = ruleRange(E.rule); st.from = rr0[0]; st.to = rr0[1]; }
        tiles();
        refreshBtn.addEventListener("click", function () {
          M.action(refreshBtn, "Reading…", function () {
            return M.get(API + "/params?refresh=1").then(function (q) { if (!ctx.alive()) return; meta = q; tiles(); drawRangeNote(); drawWarnings(); drawFilterNone(); });
          }, "Extract stats refreshed.");
        });

        var reloadSoon = M.debounce(function () { grid.reload(true); }, 500);

        // ── scope bar: date basis + range + search ──────────────────────────────────────────────
        var basis = el("select", { "aria-label": "Date basis", title: "Which of the PO's dates the range applies to. Nothing else changes." },
          (p.dateBases || []).map(function (b) { return el("option", { value: b, selected: b === st.basis, text: b }); }));
        var from = el("input", { type: "date", "aria-label": "From", value: st.from }), to = el("input", { type: "date", "aria-label": "To", value: st.to });
        var allDates = el("button", { type: "button", "class": "btn sm" + (st.from || st.to ? "" : " hidden"), text: "All dates" });
        var search = el("input", { type: "search", placeholder: "PO, article, description, vendor…", style: { minWidth: "260px" }, "aria-label": "Search", value: st.search });
        function scopeChanged() {
          st.basis = basis.value; st.from = from.value; st.to = to.value; dirty = true;
          allDates.classList.toggle("hidden", !(st.from || st.to));
          resetPanels(); drawWarnings(); grid.reload(true);
        }
        basis.addEventListener("change", scopeChanged); from.addEventListener("change", scopeChanged); to.addEventListener("change", scopeChanged);
        allDates.addEventListener("click", function () { from.value = ""; to.value = ""; scopeChanged(); });
        search.addEventListener("input", M.debounce(function () { st.search = search.value; dirty = true; grid.reload(true); }, 400));
        var rangeNote = el("span", { "class": "muted tiny" });
        function drawRangeNote() {
          var s = meta.stats || {};
          rangeNote.textContent = (s.docFrom ? "PO dates " + s.docFrom + " → " + s.docTo : "") + (s.deliveryFrom ? " · delivery " + s.deliveryFrom + " → " + s.deliveryTo : "") + " · leave both dates empty for the whole extract";
        }
        drawRangeNote();

        // ── the four pickers (DFS PickList panels) ───────────────────────────────────────────────
        function picker(title, groups, value, onChange, noteText) {
          var cl = M.checklist(groups, value, { height: "220px", prettify: false, onChange: onChange });
          return { api: cl, el: el("div", { "class": "c3 card", style: { boxShadow: "none" } }, [el("div", { "class": "card-b" }, [el("div", { "class": "section-title", text: title }), el("div", { style: { height: "6px" } }), cl.el, note(noteText)])]) };
        }
        var dimGroups = (p.dims || []).map(function (g) { return { label: g.label, items: g.cols }; });
        var pDims = picker("Group by", dimGroups, st.dims, function (v) { st.dims = v; dirty = true; drawWarnings(); reloadSoon(); },
          "The grain of a row. PO × article × store is the line itself - every column is then its own value. SM_* and PM_* are the store and product masters, joined on STORE_CODE and ARTICLE_NUMBER; the unprefixed hierarchy is SRM's own stamp on the PO, and the two do disagree.");
        var pMeas = picker("Measures", [{ items: (p.measures || []).map(function (m) { return { value: m, label: (p.measureLabels || {})[m] || m }; }) }], st.meas,
          function (v) { st.meas = v; dirty = true; drawCondFields(); reloadSoon(); }, "Sums are sums; anything averaged or maxed says so in its column name.");
        function stageLabelOf(s) { var n = (meta.stageUse || {})[s], nm = (meta.stageLabels || {})[s] || s; return n === 0 ? nm + " · unused" : nm; }
        var pStages = picker("Stages", [{ items: (p.stages || []).map(function (s) { return { value: s, label: stageLabelOf(s), count: (p.stageUse || {})[s] }; }) }], st.stages,
          function (v) { st.stages = v; dirty = true; drawCondFields(); reloadSoon(); }, "One block of columns each, in the order the goods move through them. The count is how many lines have ever stamped the stage.");
        var pCols = picker("Stage columns", [{ items: (p.stageCols || []).map(function (c) { return { value: c, label: c + " - " + ((p.stageColNotes || {})[c] || "") }; }) }], st.stageCols,
          function (v) { st.stageCols = v; dirty = true; drawCondFields(); reloadSoon(); }, "What every stage block holds. The five stages with no budgeted date carry no BUD and no DELAY.");

        // ── warnings (DFS amber notes) ──────────────────────────────────────────────────────────
        var warnBox = el("div", { "class": "stack" });
        function drawWarnings() {
          M.clear(warnBox); var s = meta.stats || {};
          if ((st.from || st.to) && (st.basis === "DELIVERY_DATE" || st.basis === "CRNT_SAP_DEL_DT") && s.noDeliveryDate) {
            warnBox.appendChild(el("div", { "class": "notice warn" }, [M.icon("info", 16), el("span", { text: M.fmt(s.noDeliveryDate, "int") + " lines have no " + st.basis +
              " in the extract. A range on it leaves every one of them out - range on DOC_DT or BUDGETED_DATE, or clear the dates, to keep them." })]));
          }
          var sm = meta.storeDims || [], filt = (grid ? grid.state().filters : {}) || {};
          var uses = st.dims.some(function (d) { return sm.indexOf(d) >= 0; }) || Object.keys(filt).some(function (d) { return sm.indexOf(d) >= 0 && filt[d].length; });
          var mix = (meta.plantMix || []).filter(function (x) { return x.type !== "STORE"; });
          var dc = mix.reduce(function (n, x) { return n + x.lines; }, 0);
          if (uses && dc) {
            warnBox.appendChild(el("div", { "class": "notice warn" }, [M.icon("info", 16), el("span", { text: "A PO's STORE_CODE is the plant that will RECEIVE it, not a shop - " +
              mix.map(function (x) { return M.fmt(x.lines, "int") + " " + x.type; }).join(", ") + " of " + M.fmt(s.rows, "int") +
              " lines. Grouping by SM_ZONE or SM_STATE puts those in one NA bucket, correctly. Add SM_ST_TYP to see which is which." })]));
          }
        }

        // ── value filters: one panel per dimension, narrowed by the other filters ────────────────
        var panels = {}, panelBox = el("div", { "class": "row", style: { alignItems: "flex-end" } }), filterNone = el("span", { "class": "muted tiny" });
        function drawFilterNone() { filterNone.textContent = st.filterDims.length ? "" : "none - the whole extract is " + M.fmt((meta.stats || {}).rows, "int") + " lines, so this page opens on all of it"; }
        function setFilter(dim, vals) {
          var f = grid.state().filters; if (vals && vals.length) f[dim] = vals; else delete f[dim];
          grid.setState({ filters: f }); dirty = true; resetPanels(dim); drawWarnings(); grid.reload(true);
        }
        function resetPanels(except) { Object.keys(panels).forEach(function (d) { if (d !== except) panels[d].ms.reset(); }); }
        function loadValues(dim) {
          var f = grid.state().filters, others = {};
          Object.keys(f).forEach(function (k) { if (k !== dim && f[k].length) others[k] = f[k]; });
          return M.post(API + "/values", { dim: dim, date_basis: st.basis, from_date: st.from || null, to_date: st.to || null, filters: others }).then(function (d) {
            var v = d.values || [];
            if (d.truncated) M.toast(dim + ": the list is capped at " + M.fmt(d.cap, "int") + " values - filter something else first to reach the rest.");
            return v;
          });
        }
        function drawPanels() {
          var f = grid ? grid.state().filters : {};
          Object.keys(panels).forEach(function (d) { if (st.filterDims.indexOf(d) < 0) { panels[d].wrap.remove(); delete panels[d]; } });
          st.filterDims.forEach(function (d) {
            if (panels[d]) return;
            var ms = M.multiSelect(d, function () { return loadValues(d); }, f[d] || [], function (v) { setFilter(d, v); });
            var x = el("button", { type: "button", "class": "btn ghost sm", "aria-label": "Remove the " + d + " filter", title: "Remove the " + d + " filter" }, [M.icon("x", 14)]);
            var wrap = el("div", { "class": "row", style: { gap: "2px", alignItems: "flex-end" } }, [ms.el, x]);
            x.addEventListener("click", function () { st.filterDims = st.filterDims.filter(function (y) { return y !== d; }); wrap.remove(); delete panels[d]; drawFilterNone(); setFilter(d, []); });
            panels[d] = { ms: ms, wrap: wrap }; panelBox.appendChild(wrap);
          });
          drawFilterNone();
        }
        var addFilter = el("button", { type: "button", "class": "btn sm" }, [M.icon("plus", 14), "Add a filter"]);
        addFilter.addEventListener("click", function () {
          var cl = M.checklist(dimGroups, st.filterDims, { height: "300px", prettify: false });
          var ok = el("button", { type: "button", "class": "btn primary sm", text: "Apply" });
          M.popover(addFilter, [el("div", { "class": "pop-h" }, [el("b", { text: "Filter on" })]), el("div", { "class": "pop-b" }, [cl.el, note("Pick the dimensions to filter on; each gets its own value list.")]), el("div", { "class": "pop-f" }, [ok])]);
          ok.addEventListener("click", function () {
            var next = cl.get(), dropped = st.filterDims.filter(function (d) { return next.indexOf(d) < 0; });
            st.filterDims = next; M.closePop(); drawPanels();
            if (dropped.length) { var f = grid.state().filters; dropped.forEach(function (d) { delete f[d]; }); grid.setState({ filters: f }); grid.reload(true); }
          });
        });

        // ── number conditions (HAVING, after the grouping) ──────────────────────────────────────
        var condBox = el("div", { "class": "row" });
        function condFields() {
          var out = (meta.measures || []).map(function (m) { return { v: m, label: (meta.measureLabels || {})[m] || m }; });
          st.stages.forEach(function (s) { st.stageCols.forEach(function (c) { if (NUM_STAGE_COLS[c]) out.push({ v: s + " " + c, label: ((meta.stageLabels || {})[s] || s) + " · " + c }); }); });
          return out;
        }
        var condReload = M.debounce(function () { dirty = true; grid.reload(true); }, 600);
        function drawCondFields() {
          M.clear(condBox); var fields = condFields();
          st.conds.forEach(function (c, i) {
            var f = el("select", { "aria-label": "Condition field" }, [el("option", { value: "", text: "field…" })].concat(fields.map(function (x) { return el("option", { value: x.v, selected: x.v === c.field, text: x.label }); })));
            var op = el("select", { "aria-label": "Operator" }, OPS.map(function (o) { return el("option", { value: o, selected: o === c.op, text: o }); }));
            var v = el("input", { type: "number", value: c.value, placeholder: "0", style: { width: "90px" }, "aria-label": "Value" });
            f.addEventListener("change", function () { c.field = f.value; condReload(); });
            op.addEventListener("change", function () { c.op = op.value; condReload(); });
            v.addEventListener("input", function () { c.value = v.value; condReload(); });
            condBox.appendChild(el("span", { "class": "row", style: { gap: "4px", border: "1px solid var(--line)", borderRadius: "8px", padding: "3px 5px" } }, [f, op, v,
              el("button", { type: "button", "class": "btn ghost sm", "aria-label": "Remove condition", onclick: function () { st.conds.splice(i, 1); drawCondFields(); grid.reload(true); } }, [M.icon("x", 13)])]));
          });
          condBox.appendChild(el("button", { type: "button", "class": "btn sm", onclick: function () { st.conds.push({ field: "", op: ">", value: "" }); drawCondFields(); } }, [M.icon("plus", 14), "Add a condition"]));
          if (!st.conds.length) condBox.appendChild(el("span", { "class": "muted tiny", text: "none - a condition tests a measure or a stage's DELAY / DONE / PEND, after the grouping (e.g. vendors whose average cutting delay is over 7 days)" }));
        }

        // ── report details + the saved date rule (builder only) ──────────────────────────────────
        if (building) {
          var nameIn = el("input", { type: "text", value: E.name, maxlength: "120", placeholder: "e.g. Vendor × stage delays, next 30 days" });
          var slugIn = el("input", { type: "text", value: E.slug, maxlength: "61", placeholder: "from the name if blank", style: { fontFamily: "Consolas, monospace" } });
          var descIn = el("input", { type: "text", value: E.description, maxlength: "1000", placeholder: "What this report answers" });
          nameIn.addEventListener("input", function () { E.name = nameIn.value; dirty = true; });
          slugIn.addEventListener("input", function () { E.slug = slugIn.value.trim().toLowerCase(); dirty = true; });
          descIn.addEventListener("input", function () { E.description = descIn.value; dirty = true; });
          var ruleSel = el("select", { "aria-label": "Saved date range" }, RULES.map(function (r) { return el("option", { value: r[0], selected: r[0] === (E.rule.kind || "all"), text: r[1] }); }));
          var daysIn = el("input", { type: "number", min: "1", max: "366", value: E.rule.days || 30, style: { width: "80px" }, "aria-label": "Number of days" });
          var ruleNote = el("span", { "class": "muted tiny" });
          var applyRule = function () {
            E.rule = { kind: ruleSel.value, days: Math.max(1, Math.min(parseInt(daysIn.value, 10) || 30, 366)) };
            daysIn.classList.toggle("hidden", !/_days$/.test(E.rule.kind));
            var rr = ruleRange(E.rule);
            from.value = rr[0]; to.value = rr[1];
            ruleNote.textContent = "On " + basis.value + ": " + (rr[0] ? rr[0] + " → " + rr[1] + " today - it moves with the calendar" : "no date limit") + ". From / To below follow this rule.";
          };
          ruleSel.addEventListener("change", function () { applyRule(); scopeChanged(); });
          daysIn.addEventListener("change", function () { applyRule(); scopeChanged(); });
          basis.addEventListener("change", function () { applyRule(); });
          applyRule();
          // dates typed into From / To are for checking only - the rule is what is saved
          var typedNote = function () { ruleNote.textContent = "Checking other dates here does not change the saved rule (" + ruleText(E.rule, basis.value) + ")."; };
          from.addEventListener("change", typedNote); to.addEventListener("change", typedNote);
          var chk = function (label, val, set) {
            var cb = el("input", { type: "checkbox", checked: !!val });
            cb.addEventListener("change", function () { set(cb.checked); dirty = true; });
            return el("label", { "class": "row small", style: { gap: "6px", cursor: "pointer" } }, [cb, label]);
          };
          ctx.main.appendChild(el("div", { "class": "card" }, [
            el("div", { "class": "card-h" }, [el("h2", { text: "Report details" }), el("span", { "class": "note", text: "the picks, filters and conditions below are saved with it" })]),
            el("div", { "class": "fbar" }, [el("label", { "class": "f" }, ["Report name", nameIn]), el("label", { "class": "f" }, ["URL", slugIn]),
              el("label", { "class": "f", style: { flex: "1" } }, ["Description", descIn])]),
            el("div", { "class": "fbar" }, [el("label", { "class": "f" }, ["Date range when opened", ruleSel]), daysIn, ruleNote, el("span", { "class": "spacer" }),
              chk("Share with everyone", E.isShared, function (v) { E.isShared = v; }), chk("Show in sidebar", E.showInSidebar, function (v) { E.showInSidebar = v; })])]));
          saveBtn.addEventListener("click", function () {
            if (!E.name.trim()) { M.toast("Give the report a name.", "bad"); nameIn.focus(); return; }
            if (!st.dims.length) { M.toast("Pick at least one Group by dimension.", "bad"); return; }
            var f = grid.state().filters, filters = {};
            Object.keys(f).forEach(function (k) { if (f[k] && f[k].length) filters[k] = f[k]; });
            var body = { name: E.name.trim(), slug: E.slug || null, description: E.description.trim(), is_shared: E.isShared, show_in_sidebar: E.showInSidebar,
              definition: { group_by: st.dims, measures: st.meas, stages: st.stages, stage_cols: st.stageCols, date_basis: st.basis, date_rule: E.rule,
                filters: filters, filter_dims: st.filterDims, search: st.search || null,
                conditions: st.conds.filter(function (c) { return c.field && c.value !== "" && c.value != null; }) } };
            M.action(saveBtn, "Saving…", function () {
              return (mode === "edit" ? M.api("PUT", SAVED + "/" + rep.id, body) : M.post(SAVED, body)).then(function (r) {
                dirty = false; M.refreshSidebarReports(); M.go("/mis/tna/r/" + encodeURIComponent(r.slug)); return r;
              });
            }, "Saved.").catch(function () { /* toasted */ });
          });
        }

        // ── layout ───────────────────────────────────────────────────────────────────────────────
        var setup = el("div", { "class": "card" }, [
          el("div", { "class": "fbar" }, [el("label", { "class": "f" }, ["Date basis", basis]), el("label", { "class": "f" }, ["From", from]), el("label", { "class": "f" }, ["To", to]), allDates,
            el("label", { "class": "f" }, ["Search", search]), el("span", { "class": "spacer" }), rangeNote]),
          el("div", { "class": "card-b stack" }, [
            el("div", { "class": "grid12" }, [pDims.el, pMeas.el, pStages.el, pCols.el]),
            warnBox,
            el("div", { "class": "row" }, [el("span", { "class": "section-title", style: { minWidth: "90px" }, text: "Filters" }), addFilter, panelBox, filterNone]),
            el("div", { "class": "row" }, [el("span", { "class": "section-title", style: { minWidth: "90px" }, text: "Conditions" }), condBox])])]);
        ctx.main.appendChild(setup);
        var card = el("div", { "class": "card" }); ctx.main.appendChild(card);

        // ── grid ─────────────────────────────────────────────────────────────────────────────────
        function isDim(c) { return ((lastRes && lastRes.dims) || st.dims).indexOf(c) >= 0; }
        function isMeasure(c) { return !!(lastRes && (lastRes.measures || []).indexOf(c) >= 0); }
        function stageOf(c) {
          var stg = (lastRes && lastRes.stages) || [];
          for (var i = 0; i < stg.length; i++) if (String(c).indexOf(stg[i] + " ") === 0) return stg[i];
          return null;
        }
        function isNumCol(c) { return isMeasure(c) || (!!stageOf(c) && !!NUM_STAGE_COLS[String(c).split(" ").pop()]); }
        function gridConds(gs) {
          var out = [];
          (gs.conds || []).forEach(function (c) {
            if (!isNumCol(c.col)) throw new Error("A condition here tests a number - a measure, or a stage's DELAY / DONE / PEND. Filter " + c.col + " with its value list instead.");
            var field = c.col;
            if (isMeasure(c.col)) field = lastRes.measureKeys[lastRes.measures.indexOf(c.col)];
            if (c.op === "between") { out.push({ field: field, op: ">=", value: c.v1 }); out.push({ field: field, op: "<=", value: c.v2 }); return; }
            if (!GRID_OPS[c.op]) throw new Error("The " + c.col + " condition: use >, ≥, <, ≤, = or ≠ (a HAVING over the group).");
            out.push({ field: field, op: GRID_OPS[c.op], value: c.v1 });
          });
          return out;
        }
        function body(gs) {
          var f = {}; Object.keys(gs.filters || {}).forEach(function (k) { if (gs.filters[k] && gs.filters[k].length) f[k] = gs.filters[k]; });
          var conds = st.conds.filter(function (c) { return c.field && c.value !== "" && c.value != null; }).map(function (c) { return { field: c.field, op: c.op, value: c.value }; }).concat(gridConds(gs));
          return { group_by: st.dims, measures: st.meas, stages: st.stages, stage_cols: st.stageCols,
                   filters: Object.keys(f).length ? f : null, conditions: conds.length ? conds : null,
                   date_basis: st.basis, from_date: st.from || null, to_date: st.to || null, search: st.search || null,
                   sort_col: gs.sort_col || null, sort_dir: gs.sort_dir };
        }
        function doExport(fmt, gs) {
          var b; try { b = body(gs); } catch (e) { M.toast(e.message, "bad"); return; }
          M.toast(fmt === "csv" ? "Building the CSV…" : "Building the Excel workbook…");
          M.download("POST", API + "/export?fmt=" + fmt, b, "TNA_REPORT." + fmt).then(function (n) { M.toast("Downloaded " + n, "ok"); }, function (e) { M.toast(e.message, "bad"); });
        }
        var grid = M.Grid(card, {
          id: "tna", title: "PO lines", limit: 200, pageSizes: [100, 200, 500, 1000],
          isKey: isDim,
          format: function (c) { return isNumCol(c) ? "dec" : "text"; },
          groups: function (cols) {
            var out = [];
            cols.forEach(function (c) {
              var s = stageOf(c), lab = s ? ((lastRes.stageLabels || {})[s] || s) + ((meta.stageUse || {})[s] === 0 ? " · never stamped" : "") : (isDim(c) ? "Grain" : "Measures");
              if (out.length && out[out.length - 1].label === lab) out[out.length - 1].span++; else out.push({ label: lab, span: 1 });
            });
            return out;
          },
          cell: function (td, c, v) {
            var blank = v === null || v === undefined || v === "";
            if (blank) { td.textContent = isDim(c) ? "—" : "·"; td.style.color = "var(--muted)"; if (isNumCol(c)) td.classList.add("num"); }
            else if (v === "MIXED") { td.style.color = "var(--warn)"; td.style.fontWeight = "600"; td.title = "The group disagrees - not a status the source ever holds"; }
            if (isDim(c)) td.style.borderRight = "1px solid var(--line)";
          },
          fetch: function (gs, signal) {
            syncPanels(gs);
            if (!st.dims.length) return Promise.reject(new Error("Pick at least one Group by dimension."));
            var b; try { b = body(gs); } catch (e) { return Promise.reject(e); }
            b.page = gs.page; b.limit = gs.limit;
            return M.post(API + "/result", b, { signal: signal }).then(function (r) {
              lastRes = r; grid.setTitle(r.lineGrain ? "PO lines · one row per PO line" : "Groups · aggregated above the PO line");
              return r;
            });
          },
          values: function (c, gs) {
            if (!isDim(c)) return Promise.reject(new Error("value lists are for the grain columns - test numbers with a condition"));
            var others = {}; Object.keys(gs.filters).forEach(function (k) { if (k !== c && gs.filters[k].length) others[k] = gs.filters[k]; });
            return M.post(API + "/values", { dim: c, date_basis: st.basis, from_date: st.from || null, to_date: st.to || null, filters: others }).then(function (d) { return d.values || []; });
          },
          onData: function () { decorate(); },
          getExtra: function () { return { dims: st.dims, meas: st.meas, stages: st.stages, stageCols: st.stageCols, basis: st.basis, from: st.from, to: st.to, filterDims: st.filterDims, conds: st.conds }; },
          setExtra: function (x) {
            ["dims", "meas", "stages", "stageCols", "filterDims", "conds"].forEach(function (k) { if (Array.isArray(x[k])) st[k] = JSON.parse(JSON.stringify(x[k])); });
            if (x.basis) st.basis = x.basis; st.from = x.from || ""; st.to = x.to || "";
            basis.value = st.basis; from.value = st.from; to.value = st.to; allDates.classList.toggle("hidden", !(st.from || st.to));
            pDims.api.set(st.dims); pMeas.api.set(st.meas); pStages.api.set(st.stages); pCols.api.set(st.stageCols);
            drawPanels(); drawCondFields(); drawWarnings();
          },
          exports: ctx.me.can.export ? [
            { label: "Excel - the whole selection, each stage merged above its block", fn: function (gs) { doExport("xlsx", gs); } },
            { label: "CSV - the whole selection (two header rows)", fn: function (gs) { doExport("csv", gs); } }] : []
        });
        // keep the filter panels in step with the grid's own filter state (header filters, chips, saved views)
        function syncPanels(gs) {
          var changed = false;
          Object.keys(gs.filters || {}).forEach(function (k) { if (gs.filters[k].length && st.filterDims.indexOf(k) < 0) { st.filterDims.push(k); changed = true; } });
          if (changed) drawPanels();
          Object.keys(panels).forEach(function (d) { panels[d].ms.set((gs.filters || {})[d] || []); });
        }
        // full stage + note on each header (the grid's own title is the column name)
        function decorate() {
          var ths = card.querySelectorAll("thead tr.cols th"), cols = grid.columns();
          for (var i = 0; i < ths.length && i < cols.length; i++) {
            var c = cols[i], s = stageOf(c);
            if (s) { var tail = String(c).split(" ").pop(); ths[i].title = ((lastRes.stageLabels || {})[s] || s) + " · " + ((meta.stageColNotes || {})[tail] || tail); }
          }
        }
        var wrap = card.querySelector(".dg-wrap");
        if (wrap && window.MutationObserver) new MutationObserver(function () { if (lastRes) decorate(); }).observe(wrap, { childList: true });

        if (rep) grid.setState({ filters: JSON.parse(JSON.stringify(def.filters || {})) });
        drawPanels(); drawCondFields(); drawWarnings();
        // a saved report opens as saved; the grid's own default view is for the free explorer
        if (rep) return grid.reload(true);
        return grid.applyDefaultView().then(function () { if (ctx.alive()) return grid.reload(true); });
      }, function (e) {
        if (!ctx.alive()) return;
        M.setHeader({ tiles: [] });
        ctx.main.appendChild(el("div", { "class": "notice bad" }, [M.icon("info", 16), el("span", { text: "The TNA catalogue could not be read: " + e.message })]));
      });
  }
})();
