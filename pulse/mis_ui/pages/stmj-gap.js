// ST-MJ Gap Dashboard (19-Nov-2026): DFS /sf-stmj-gap in V2Pulse, laid out as MRST-LINE-ITEM-WISE-DASHBOARD-REPORT.xlsx
// (PART-A blocks: TTL-MJ | bucket counts | bucket %). Of each row's budgeted store x maj-cats (CM_BGT_DISP_Q > 0), how
// many sit in each problem bucket. The numbers are DFS's own query, built once per as-at day into PULSE.STMJ_GAP_ROWS.
// API: /api/v1/mis/stmj-gap/{params, build, summary, rows, export}.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/stmj-gap";
  var VIEWS = [["store", "Store"], ["category", "Category"], ["division", "Division"], ["region", "Region"], ["zone", "Zone"]];
  var FILTERS = [["zone", "All zones"], ["reg", "All regions"], ["seg", "All segs"], ["div", "All divs"]];
  // bucket tone: problem / short stock / upside / no label (DFS legend)
  var TONE = { STR7: { lo: "short", hi: "bad" }, STR30: { lo: "short", hi: "bad" }, PSF7: { hi: "up", lo: "bad" }, PSF30: { hi: "up", lo: "bad" },
    ACHQ: { hi: "up", lo: "bad" }, ACHV: { hi: "up", lo: "bad" }, HV7: { H: "up", HH: "up", V: "bad", VV: "bad", NA: "na" }, HV30: { H: "up", HH: "up", V: "bad", VV: "bad", NA: "na" } };
  var RGB = { bad: "214,69,65", short: "232,160,32", up: "38,160,110", na: "140,150,165" };
  var LS = "mis.stmj-gap";

  function css() {
    if (document.getElementById("sg-css")) return;
    var s = document.createElement("style"); s.id = "sg-css";
    s.textContent = [
      ".sg-wrap{overflow:auto;max-height:calc(100vh - 230px);background:#fff}",
      "table.sg{border-collapse:separate;border-spacing:0;font-family:Calibri,Carlito,Segoe UI,Arial,sans-serif;font-size:12px;color:#000;background:#fff;font-variant-numeric:tabular-nums}",
      "table.sg th,table.sg td{border-right:1px solid #000;border-bottom:1px solid #000;padding:2px 6px;white-space:nowrap;line-height:1.25}",
      "table.sg tr>*:first-child{border-left:1px solid #000} table.sg thead tr:first-child>*{border-top:1px solid #000}",
      "table.sg thead th{position:sticky;background:#DDEBF7;color:#000;font-weight:400;text-align:center;z-index:2;vertical-align:middle}",
      "table.sg thead th.k{font-weight:700;white-space:normal;min-width:44px}",
      "table.sg thead th.pa{font-weight:700}",
      "table.sg th.dg,table.sg td.dg{background:#FFFF00!important;padding:0;min-width:5px;width:5px}",
      "table.sg td{text-align:center;background:#fff}",
      "table.sg td.k{text-align:left}",
      "table.sg tr.ttl td{position:sticky;z-index:1;background:#E2EFDA;text-align:center}",
      "table.sg tr.ttl td.k{text-align:left}",
      "table.sg td.c{cursor:pointer} table.sg td.c:hover{outline:2px solid #1f6feb;outline-offset:-2px}",
      ".sg-chip{font:inherit;font-size:12.5px;border:1px solid var(--line);background:var(--surface);color:var(--muted);border-radius:999px;padding:4px 12px;cursor:pointer}",
      ".sg-chip[aria-pressed=true]{background:var(--ok-soft);color:var(--ok);border-color:color-mix(in srgb,var(--ok) 45%,var(--line))}",
      ".sg-bar{display:flex;flex-wrap:wrap;gap:10px 12px;align-items:center;padding:12px 16px}",
      ".sg-bar select,.sg-bar input{font:inherit;font-size:13px;padding:6px 9px;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--fg)}",
      ".sg-pmenu{position:fixed;z-index:60;background:var(--surface);border:1px solid var(--line);border-radius:10px;box-shadow:var(--shadow);min-width:300px;max-height:380px;overflow:auto;padding:6px}",
      ".sg-pmenu .it{display:flex;align-items:center;gap:6px;padding:6px 8px;border-radius:7px;cursor:pointer;font-size:13px}",
      ".sg-pmenu .it:hover{background:var(--surface-2)} .sg-pmenu .it .nm{flex:1} .sg-pmenu .it.on{background:var(--sel)}",
      ".sg-pname{font-size:12.5px;color:var(--muted)} .sg-pname b{color:var(--fg)}",
      "html.mis-phone .sg-wrap{max-height:none} html.mis-phone table.sg{font-size:10.7px}"
    ].join("\n");
    document.head.appendChild(s);
  }
  function load() { try { return JSON.parse(localStorage.getItem(LS) || "{}"); } catch (e) { return {}; } }
  function save(o) { try { localStorage.setItem(LS, JSON.stringify(o)); } catch (e) { /* private window */ } }
  function n(v) { return v == null ? "" : Number(v).toLocaleString("en-IN"); }
  function pc(a, b) { return b ? Math.round(100 * a / b) + "%" : "0%"; }
  function seg(items, cur, on) {
    var box = el("div", { "class": "seg" });
    items.forEach(function (it) {
      var b = el("button", { type: "button", "aria-pressed": String(it[0] === cur), text: it[1] });
      b.addEventListener("click", function () { Array.prototype.forEach.call(box.children, function (x) { x.setAttribute("aria-pressed", String(x === b)); }); on(it[0]); });
      box.appendChild(b);
    });
    return box;
  }

  M.page("stmj-gap", {
    render: function (ctx) {
      css();
      var st = load(), P = null, data = null, poll = null;
      var s = { as_of: M.qs("as_of") || "", view: st.view || "store", mode: st.mode || "both", blocks: st.blocks || null, q: "",
                f: { zone: "", reg: "", seg: "", div: "" } };
      var xl = el("button", { type: "button", "class": "btn primary" }, [M.icon("down", 15), "Excel"]);
      var rb = el("button", { type: "button", "class": "btn hidden", title: "Build this day again from the ST-MJ engine (about 2 minutes)" }, [M.icon("refresh", 15), "Rebuild"]);
      M.setHeader({ title: "ST-MJ Gap Dashboard", actions: [rb, xl],
        sub: "Of each row's budgeted store × categories (CM_BGT_DISP_Q of the month > 0), how many sit in each problem bucket - the DFS ST-MJ Gap, same query and values, in the MRST-LINE-ITEM-WISE-DASHBOARD layout. Click any number to see the rows behind it." });
      ctx.onLeave && ctx.onLeave(function () { if (poll) clearTimeout(poll); });

      var dt = el("input", { type: "date", "aria-label": "As at" });
      var fsel = {};
      FILTERS.forEach(function (f) {
        fsel[f[0]] = el("select", { "aria-label": f[1] }, [el("option", { value: "", text: f[1] })]);
        fsel[f[0]].addEventListener("change", function () { s.f[f[0]] = fsel[f[0]].value; summary(); });
      });
      var find = el("input", { type: "search", placeholder: "Find store / category", style: { minWidth: "200px" } });
      find.addEventListener("input", M.debounce(function () { s.q = find.value.trim().toLowerCase(); draw(); }, 200));
      var viewSeg = seg(VIEWS, s.view, function (v) { s.view = v; save({ view: s.view, mode: s.mode, blocks: s.blocks }); summary(); });
      var modeSeg = seg([["pct", "%"], ["count", "Count"], ["both", "Both"]], s.mode, function (v) { s.mode = v; save({ view: s.view, mode: s.mode, blocks: s.blocks }); draw(); });
      var chips = el("div", { "class": "row", style: { gap: "8px", flexWrap: "wrap", margin: "12px 0 6px" } });
      // ── PRESETS (19-Nov-2026, user: "where is presets save or update - I want every those"): per user, in V2Pulse's
      // saved views (ops.mis_view, page "stmj-gap"). A preset = view, %/Count/Both, blocks, the four filters and Find.
      // Open, Save as new, Update the open one, set / clear the default (opened on arrival), Delete.
      var presets = [], curP = null;
      function stateNow() { return { view: s.view, mode: s.mode, blocks: s.blocks.slice(), f: { zone: s.f.zone, reg: s.f.reg, seg: s.f.seg, div: s.f.div }, q: s.q }; }
      function setSeg(box, items, v) { Array.prototype.forEach.call(box.children, function (x, i) { x.setAttribute("aria-pressed", String(items[i][0] === v)); }); }
      function applyState(st, name, quiet) {
        st = st || {};
        s.view = VIEWS.some(function (v) { return v[0] === st.view; }) ? st.view : "store";
        s.mode = ["pct", "count", "both"].indexOf(st.mode) >= 0 ? st.mode : "both";
        s.blocks = (st.blocks || []).filter(function (k) { return P.blocks.some(function (b) { return b.key === k; }); });
        if (!s.blocks.length) s.blocks = P.defaultBlocks.slice();
        s.f = { zone: "", reg: "", seg: "", div: "" }; Object.keys(s.f).forEach(function (k) { s.f[k] = (st.f && st.f[k]) || ""; });
        s.q = st.q || ""; find.value = s.q;
        setSeg(viewSeg, VIEWS, s.view); setSeg(modeSeg, [["pct"], ["count"], ["both"]], s.mode);
        curP = name || null; drawPname(); drawChips();
        if (!quiet) summary();
      }
      var pBtn = el("button", { type: "button", "class": "btn" }, [M.icon("folder", 15), "Presets"]);
      var saveBtn = el("button", { type: "button", "class": "btn" }, [M.icon("plus", 15), "Save preset"]);
      var updBtn = el("button", { type: "button", "class": "btn hidden" }, [M.icon("refresh", 15), "Update"]);
      var pname = el("span", { "class": "sg-pname" });
      function drawPname() {
        M.clear(pname);
        if (curP) { pname.appendChild(document.createTextNode("Preset: ")); pname.appendChild(el("b", { text: curP })); }
        updBtn.classList.toggle("hidden", !curP);
        updBtn.title = curP ? "Save the screen as it is now into preset “" + curP + "”" : "";
      }
      function loadPresets() { return M.views.list("stmj-gap").then(function (l) { presets = l || []; return presets; }, function () { presets = []; return presets; }); }
      function savePreset(name, isDefault) {
        return M.views.save("stmj-gap", name, stateNow(), isDefault).then(function () { curP = name; drawPname(); return loadPresets(); });
      }
      saveBtn.addEventListener("click", function () {
        var nm = el("input", { type: "text", placeholder: "Preset name", value: "", style: { width: "100%", padding: "7px 9px", font: "inherit" } });
        var df = el("input", { type: "checkbox" });
        var ok = el("button", { type: "button", "class": "btn primary", text: "Save" });
        var m = M.modal("Save preset", [el("div", { "class": "stack", style: { gap: "10px" } }, [nm,
          el("label", { "class": "row small", style: { gap: "6px" } }, [df, "Open this preset by default"]),
          el("div", { "class": "muted tiny", text: "Saves the view (Store / Category / …), %/Count/Both, the blocks shown, the zone / region / seg / div filters and Find. A preset with the same name is replaced." })])], [ok]);
        setTimeout(function () { nm.focus(); }, 30);
        function go() {
          var name = nm.value.trim(); if (!name) { nm.focus(); return; }
          M.action(ok, "Saving…", function () { return savePreset(name, df.checked); }, "Preset “" + name + "” saved").then(function () { m.close(); });
        }
        ok.addEventListener("click", go); nm.addEventListener("keydown", function (e) { if (e.key === "Enter") go(); });
      });
      updBtn.addEventListener("click", function () {
        if (!curP) return;
        var p = presets.filter(function (x) { return x.name === curP; })[0];
        M.action(updBtn, "Updating…", function () { return savePreset(curP, !!(p && p.is_default)); }, "Preset “" + curP + "” updated");
      });
      var menu = null;
      function closeMenu() { if (menu) { menu.remove(); menu = null; document.removeEventListener("mousedown", outside, true); } }
      function outside(e) { if (menu && !menu.contains(e.target) && !pBtn.contains(e.target)) closeMenu(); }
      pBtn.addEventListener("click", function () {
        if (menu) { closeMenu(); return; }
        loadPresets().then(function () {
          var r = pBtn.getBoundingClientRect();
          menu = el("div", { "class": "sg-pmenu", style: { top: (r.bottom + 6) + "px", left: Math.max(8, Math.min(r.left, window.innerWidth - 320)) + "px" } });
          if (!presets.length) menu.appendChild(el("div", { "class": "muted small", style: { padding: "10px" }, text: "No presets yet - set the screen up and press Save preset." }));
          presets.forEach(function (p) {
            var star = el("button", { type: "button", "class": "btn ghost sm", title: p.is_default ? "Default - opens on arrival (click to clear)" : "Open this preset by default", text: p.is_default ? "★" : "☆" });
            var del = el("button", { type: "button", "class": "btn ghost sm", title: "Delete this preset" }, [M.icon("x", 14)]);
            var it = el("div", { "class": "it" + (p.name === curP ? " on" : "") }, [el("span", { "class": "nm", text: p.name }), star, del]);
            it.addEventListener("click", function (e) {
              if (star.contains(e.target) || del.contains(e.target)) return;
              closeMenu(); data = null; applyState(p.state, p.name);
            });
            star.addEventListener("click", function () {
              M.views.save("stmj-gap", p.name, p.state, !p.is_default).then(function () { closeMenu(); M.toast(p.is_default ? "Default cleared" : "“" + p.name + "” opens by default", "ok"); loadPresets(); },
                function (e) { M.toast(e.message, "bad"); });
            });
            del.addEventListener("click", function () {
              closeMenu();
              M.confirm("Delete preset?", "“" + p.name + "” will be deleted.", "Delete", true).then(function (yes) {
                if (!yes) return;
                M.views.remove("stmj-gap", p.id).then(function () { if (curP === p.name) { curP = null; drawPname(); } M.toast("Deleted", "ok"); loadPresets(); },
                  function (e) { M.toast(e.message, "bad"); });
              });
            });
            menu.appendChild(it);
          });
          document.body.appendChild(menu);
          setTimeout(function () { document.addEventListener("mousedown", outside, true); }, 0);
        });
      });
      ctx.onLeave && ctx.onLeave(closeMenu);

      var bar = el("div", { "class": "card" }, el("div", { "class": "sg-bar" }, [el("label", { "class": "row small", style: { gap: "6px" } }, ["As at", dt]),
        viewSeg, fsel.zone, fsel.reg, fsel.seg, fsel.div, modeSeg, find, el("span", { "class": "spacer", style: { flex: 1 } }), pname, pBtn, saveBtn, updBtn]));
      var body = el("div", { "class": "card" });
      var foot = el("div", { "class": "notice", style: { marginTop: "12px" } }, [M.icon("info", 16), el("span", { "class": "small",
        text: "Thresholds as the Excel's filters, strict: STR < 15 / > 90 days; GP-PSF ACH > 130% / < 70% (ST-MJ GP PSF vs its floor's); Sale ACH > 150% / < 70% (MTD run-rate vs Plan Store Live budget). A blank value is in no bucket but counts in TTL-MJ. H/V: HH / H heroes, V / VV villains, NA when no label applies or the store holds no 0001 stock. The Excel has store, category, division, region and zone sheets in the template layout (TTL / SUBTTL in thousands, % as formulas) plus every counted row." })]);
      ctx.main.appendChild(bar); ctx.main.appendChild(chips); ctx.main.appendChild(body); ctx.main.appendChild(foot);

      function drawChips() {
        M.clear(chips);
        P.blocks.forEach(function (b) {
          var on = s.blocks.indexOf(b.key) >= 0;
          var c = el("button", { type: "button", "class": "sg-chip", "aria-pressed": String(on), text: b.label });
          c.addEventListener("click", function () {
            var i = s.blocks.indexOf(b.key); if (i >= 0) { if (s.blocks.length > 1) s.blocks.splice(i, 1); } else s.blocks.push(b.key);
            s.blocks = P.blocks.map(function (x) { return x.key; }).filter(function (k) { return s.blocks.indexOf(k) >= 0; });
            save({ view: s.view, mode: s.mode, blocks: s.blocks }); drawChips(); draw();
          });
          chips.appendChild(c);
        });
      }
      function qs(extra) {
        var u = new URLSearchParams({ as_of: s.as_of, view: s.view });
        Object.keys(s.f).forEach(function (k) { if (s.f[k]) u.set(k, s.f[k]); });
        Object.keys(extra || {}).forEach(function (k) { u.set(k, extra[k]); });
        return u.toString();
      }
      function waitBox(msg, sub) {
        M.clear(body).appendChild(el("div", { style: { padding: "34px 24px", display: "flex", gap: "16px", alignItems: "center" } }, [el("span", { "class": "spin" }),
          el("div", {}, [el("div", { style: { fontSize: "15px" }, html: msg }), sub ? el("div", { "class": "muted small", text: sub }) : null])]));
      }
      function dayOf(d) { return (P.days || []).filter(function (x) { return x.as_of === d; })[0]; }

      // the day's status: built -> summary; building -> wait; not built -> start it (as DFS: the first open builds)
      function open(force) {
        if (poll) { clearTimeout(poll); poll = null; }
        var d = dayOf(s.as_of);
        if (!force && d && d.status === "OK") { rb.classList.toggle("hidden", !P.canRebuild); return summary(); }
        if (!force && d && d.status === "FAILED" && d.error) {
          M.clear(body).appendChild(el("div", { style: { padding: "18px" } }, el("div", { "class": "notice bad" }, [M.icon("info", 16), el("span", { text: "The last build of " + s.as_of + " failed: " + d.error })])));
          var again = el("button", { type: "button", "class": "btn", style: { margin: "0 18px 18px" }, text: "Try again" });
          again.addEventListener("click", function () { d.error = null; d.status = ""; open(false); }); body.appendChild(again);
          return;
        }
        return M.post(API + "/build", { as_of: s.as_of, force: !!force }).then(function (r) {
          if (!ctx.alive()) return;
          if (r.built) return refresh();
          waitBox("Building the gap data for <b>" + M.esc(r.building) + "</b> from the ST-MJ engine…", "Once per stock day, about 2 minutes (the same query DFS runs); after that every view and click is instant." + (r.building !== s.as_of ? " Another day is building first; " + s.as_of + " follows." : ""));
          var t0 = Date.now();
          (function tick() {
            poll = setTimeout(function () {
              M.get(API + "/params").then(function (p) {
                if (!ctx.alive()) return; P.days = p.days;
                var b = (p.days || []).filter(function (x) { return x.status === "BUILDING"; })[0];
                if (b) { var sp = body.querySelector(".muted.small"); if (sp) sp.textContent = "Running " + b.running_s + "s so far - about 2 minutes in all; after that every view and click is instant."; tick(); return; }
                open(false);
              }, function () { tick(); });
            }, Date.now() - t0 < 30000 ? 4000 : 8000);
          })();
        }, function (e) { M.clear(body).appendChild(el("div", { "class": "notice bad", style: { margin: "18px" }, text: e.message })); });
      }
      function refresh() { return M.get(API + "/params").then(function (p) { P.days = p.days; open(false); }); }

      function summary() {
        var d = dayOf(s.as_of); if (!d || d.status !== "OK") return open(false);
        var key = qs(); body.style.opacity = data ? ".55" : "";
        if (!data) waitBox("Reading " + M.esc(s.as_of) + "…");
        return M.get(API + "/summary?" + key).then(function (r) {
          if (!ctx.alive() || key !== qs()) return;
          body.style.opacity = ""; data = r;
          FILTERS.forEach(function (f) {
            var sel = fsel[f[0]], cur = s.f[f[0]]; M.clear(sel); sel.appendChild(el("option", { value: "", text: f[1] }));
            (r.options[f[0]] || []).forEach(function (v) { if (v !== "") sel.appendChild(el("option", { value: v, selected: v === cur, text: v })); });
          });
          draw();
        }, function (e) { body.style.opacity = ""; M.toast(e.message, "bad"); });
      }

      function th3(v) { return (Math.round(v * 100) / 100).toFixed(2); }
      function draw() {
        if (!data) return;
        var cols = data.columns, ci = {}; cols.forEach(function (c, i) { ci[c] = i; });
        var keys = P.views[data.view] || [], blocks = P.blocks.filter(function (b) { return s.blocks.indexOf(b.key) >= 0; });
        var all = data.rows, rows = all;
        if (s.q) rows = rows.filter(function (r) { return keys.some(function (k) { return String(r[ci[k.k]] == null ? "" : r[ci[k.k]]).toLowerCase().indexOf(s.q) >= 0; }); });
        function sums(rs) { return cols.map(function (c, i) { return keys.some(function (k) { return k.k === c; }) ? null : rs.reduce(function (a, r) { return a + (Number(r[i]) || 0); }, 0); }); }
        var tot = sums(all), sub = sums(rows);
        var day = dayOf(s.as_of) || {};
        var nv = ["ACHQ", "ACHV", "STR7", "STR30"].map(function (k) { var b = P.blocks.filter(function (x) { return x.key === k; })[0]; return b.label + " " + n(sub[ci["N_" + k]]); });
        var showC = s.mode !== "pct", showP = s.mode !== "count";
        var nk = Math.max(keys.length, 1);
        // the template's header rows: PART-A | family | block title | ST-MJ-CNT / ST-MJ-CNT% | TTL-MJ + buckets
        var FAM = [["ST-MJ-0001-STR(GAP)", ["STR7", "STR30"]], ["ST-MJ-SALES-PSF-ACH%(GAP)", ["PSF7", "PSF30"]],
                   ["ST-MJ-SALE-ACH%(GAP)", ["ACHQ", "ACHV"]], ["H/V-GAP", ["HV7", "HV30"]]];
        function spanOf(b) { var nb = b.buckets.length, np = b.kind === "pair" ? nb : nb - 1; return 1 + (showC ? nb : 0) + (showP ? np : 0); }
        var allSpan = blocks.reduce(function (a, b) { return a + spanOf(b); }, 0);
        var r1 = el("tr"), r2 = el("tr"), r3 = el("tr"), r4 = el("tr"), r5 = el("tr");
        r1.appendChild(el("th", { "class": "pa", colspan: String(nk), rowspan: "2", text: "PART-A" }));
        r1.appendChild(el("th", { "class": "dg" }));
        r2.appendChild(el("th", { "class": "dg" }));
        if (allSpan) r1.appendChild(el("th", { colspan: String(allSpan), html: "&nbsp;" }));
        FAM.forEach(function (f) {
          var bs = blocks.filter(function (b) { return f[1].indexOf(b.key) >= 0; });
          if (bs.length) r2.appendChild(el("th", { colspan: String(bs.reduce(function (a, b) { return a + spanOf(b); }, 0)), text: f[0] }));
        });
        keys.forEach(function (k) { r3.appendChild(el("th", { "class": "k", rowspan: "3", text: k.label })); });
        r3.appendChild(el("th", { "class": "dg" })); r4.appendChild(el("th", { "class": "dg" })); r5.appendChild(el("th", { "class": "dg" }));
        blocks.forEach(function (b) {
          var nb = b.buckets.length, np = b.kind === "pair" ? nb : nb - 1;
          r3.appendChild(el("th", { colspan: String(spanOf(b)), text: b.title }));
          r4.appendChild(el("th", { colspan: String(1 + (showC ? nb : 0)), text: "ST-MJ-CNT" }));
          if (showP) r4.appendChild(el("th", { colspan: String(np), text: "ST-MJ-CNT%" }));
          r5.appendChild(el("th", { text: "TTL-MJ" }));
          if (showC) b.buckets.forEach(function (x) { r5.appendChild(el("th", { text: x.label })); });
          if (showP) b.buckets.slice(0, np).forEach(function (x) { r5.appendChild(el("th", { text: x.label })); });
        });
        function cells(tr, r, isTot, keyVals) {
          blocks.forEach(function (b) {
            var nb = b.buckets.length, np = b.kind === "pair" ? nb : nb - 1, t = r[ci.TTL];
            var td0 = el("td", { "class": "c", text: isTot ? th3(t / 1000) : n(t), title: n(t) + " budgeted store × MJ" });
            td0.addEventListener("click", function () { drill(keyVals, b, "", "TTL-MJ"); }); tr.appendChild(td0);
            function one(x, isPct) {
              var v = r[ci["B_" + b.key + "_" + x.id]];
              var td = el("td", { "class": "c", text: isPct ? pc(v, t) : (isTot ? th3(v / 1000) : n(v)),
                                  title: b.label + " " + x.label + ": " + n(v) + " of " + n(t) + " (" + pc(v, t) + ")" });
              td.addEventListener("click", function () { drill(keyVals, b, x.id, x.label); });
              tr.appendChild(td);
            }
            if (showC) b.buckets.forEach(function (x) { one(x, false); });
            if (showP) b.buckets.slice(0, np).forEach(function (x) { one(x, true); });
          });
        }
        var tb = el("tbody");
        [["TTL", tot], ["SUBTTL", sub]].forEach(function (x) {
          var tr = el("tr", { "class": "ttl" });
          for (var i = 0; i < nk; i++) tr.appendChild(el("td", { "class": "k", text: x[0] }));
          tr.appendChild(el("td", { "class": "dg" }));
          cells(tr, x[1], true, null); tb.appendChild(tr);
        });
        var lim = Math.min(rows.length, 3000);
        for (var i = 0; i < lim; i++) {
          var r = rows[i], tr = el("tr"), kv = keys.map(function (k) { return r[ci[k.k]]; });
          keys.forEach(function (k) { tr.appendChild(el("td", { "class": "k", text: r[ci[k.k]] == null ? "" : r[ci[k.k]] })); });
          tr.appendChild(el("td", { "class": "dg" }));
          cells(tr, r, false, kv); tb.appendChild(tr);
        }
        var info = el("div", { "class": "row small", style: { padding: "11px 16px", gap: "6px 22px", flexWrap: "wrap" } }, [
          el("b", { text: "STORE-LINE-ITEM-SALES-STOCK-REPLENISHMENT-DASHBOARD-" + data.as_of }),
          el("span", { "class": "muted", text: n(tot[ci.TTL]) + " budgeted store × MJ · " + n(rows.length) + " rows · " + n(data.stores) + " stores · TTL / SUBTTL in thousands (/10^3), as the Excel" }),
          el("span", { "class": "muted", text: "No value: " + nv.join(" · ") }),
          el("span", { "class": "spacer", style: { flex: 1 } }),
          el("span", { "class": "muted tiny", text: day.finished ? "built " + day.finished + (day.seconds ? " · " + day.seconds + "s" : "") : "" })]);
        var table = el("table", { "class": "sg" }, [el("thead", {}, [r1, r2, r3, r4, r5]), tb]);
        M.clear(body); body.appendChild(info);
        body.appendChild(el("div", { "class": "sg-wrap" }, table));
        // sticky header rows, then TTL / SUBTTL under them, at their real heights
        var top = 0;
        [r1, r2, r3, r4, r5].forEach(function (tr) {
          var h = tr.getBoundingClientRect().height;
          Array.prototype.forEach.call(tr.children, function (c) { c.style.top = top + "px"; });
          top += h;
        });
        Array.prototype.forEach.call(tb.querySelectorAll("tr.ttl"), function (tr) {
          Array.prototype.forEach.call(tr.children, function (td) { td.style.top = top + "px"; });
          top += tr.getBoundingClientRect().height;
        });
        if (rows.length > lim) body.appendChild(el("div", { "class": "muted small", style: { padding: "8px 16px" }, text: "Showing the first " + n(lim) + " of " + n(rows.length) + " rows - narrow with the filters or Find; the Excel has all of them." }));
      }

      function drill(keyVals, b, bucket, label) {
        var keys = P.views[data.view] || [];
        var what = keyVals ? keys.map(function (k, i) { return keyVals[i]; }).filter(function (v) { return v != null && v !== ""; }).join(" · ") : "TTL";
        var box = el("div", {}, el("div", { "class": "muted", style: { padding: "20px" } }, [el("span", { "class": "spin" }), " Reading the rows…"]));
        M.modal(what + " - " + b.label + " " + label, box, null, { wide: true });
        var ex = { block: b.key }; if (bucket) ex.bucket = bucket; if (keyVals) ex.key = JSON.stringify(keyVals);
        M.get(API + "/rows?" + qs(ex)).then(function (r) {
          M.clear(box);
          box.appendChild(el("div", { "class": "small muted", style: { marginBottom: "8px" }, text: n(r.total) + " store × category rows" + (r.total > r.rows.length ? " - showing the first " + n(r.rows.length) : "") }));
          var t = el("table", { "class": "sg" }, [el("thead", {}, el("tr", {}, r.columns.map(function (c) { return el("th", { text: c }); }))),
            el("tbody", {}, r.rows.map(function (row) { return el("tr", {}, row.map(function (v, i) {
              var num = typeof v === "number" || (v !== null && v !== "" && !isNaN(v) && i >= 8 && i <= 14);
              return el("td", { "class": num ? "n" : "k", text: v == null ? "" : (num ? (Math.round(Number(v) * 100) / 100).toLocaleString("en-IN") : v) }); })); }))]);
          box.appendChild(el("div", { "class": "sg-wrap", style: { maxHeight: "65vh" } }, t));
        }, function (e) { M.clear(box).appendChild(el("div", { "class": "notice bad", text: e.message })); });
      }

      xl.addEventListener("click", function () {
        if (!data) return;
        M.action(xl, "Building…", function () {
          return M.download("GET", API + "/export?" + qs({ blocks: s.blocks.join(",") }), undefined, "MRST-LINE-ITEM-WISE-DASHBOARD-REPORT-" + s.as_of + ".xlsx");
        }, function (nm) { return "Downloaded " + nm; });
      });
      rb.addEventListener("click", function () {
        M.confirm ? M.confirm("Rebuild " + s.as_of + "?", "Runs the ST-MJ gap query again for this day (about 2 minutes).", "Rebuild").then(function (ok) { if (ok) { data = null; open(true); } })
                  : (data = null, open(true));
      });
      dt.addEventListener("change", function () {
        if (!dt.value) return; s.as_of = dt.value; data = null;
        history.replaceState({}, "", "/mis/stmj-gap?as_of=" + s.as_of); open(false);
      });

      waitBox("Opening…");
      return M.get(API + "/params").then(function (p) {
        if (!ctx.alive()) return;
        P = p;
        if (!s.blocks || !s.blocks.length) s.blocks = p.defaultBlocks.slice();
        s.blocks = s.blocks.filter(function (k) { return p.blocks.some(function (b) { return b.key === k; }); });
        if (!s.as_of || (p.latest && s.as_of > p.latest)) s.as_of = p.latest || "";
        dt.value = s.as_of; if (p.latest) dt.max = p.latest;
        xl.classList.toggle("hidden", !p.canExport);
        drawChips();
        return loadPresets().then(function () {
          if (!ctx.alive()) return;
          var want = M.qs("preset"), p = presets.filter(function (x) { return want ? x.name === want : x.is_default; })[0];
          if (p) applyState(p.state, p.name, true);
          if (!s.as_of) { M.clear(body).appendChild(el("div", { "class": "notice warn", style: { margin: "18px" }, text: "No stock day is loaded in the last 60 days." })); return; }
          return open(false);
        });
      });
    }
  });
})();
