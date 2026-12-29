// Fast Copy (26-Dec-2026, Nikhil: "control the DuckDB fast copy from the MIS workspace, not from .env"): which added Snowflake
// tables have a DuckDB copy on the server, how each copy is doing, the limits and who changed what. MIS admins only.
// 28-Dec-2026 (Nikhil: "remove button is also required, see what's missing, user will manage"): Remove, search / filter, actions on the
// ticked tables, the presets of each table with the reason when Snowflake answers, and how old the PR/PO columns may be.
// API: /api/v1/mis/fast-copy (pulse/modules/mis_fast_copy_admin.py). Route /mis/fast-copy.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/fast-copy";

  function css() {
    if (document.getElementById("fc-css")) return;
    document.head.appendChild(el("style", { id: "fc-css", text: [
      ".fc-top{display:flex;flex-wrap:wrap;gap:10px 26px;align-items:center}",
      ".fc-top .k{font-size:12px;color:var(--muted)} .fc-top b{font-variant-numeric:tabular-nums}",
      ".fc-tw{overflow:auto}",
      ".fc-t{width:100%;border-collapse:collapse;font-size:13px}",
      ".fc-t th{text-align:left;font-size:11.5px;color:var(--muted);font-weight:600;padding:8px 12px;background:var(--head);border-bottom:1px solid var(--line);white-space:nowrap}",
      ".fc-t td{padding:9px 12px;border-bottom:1px solid var(--line-2);vertical-align:top}",
      ".fc-t .n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}",
      ".fc-s{font-size:12px;color:var(--muted);margin-top:2px;max-width:52ch;overflow-wrap:anywhere} .fc-s.bad{color:var(--bad)}",
      ".fc-st{font-weight:600} .fc-st.ok{color:var(--ok)} .fc-st.warn{color:var(--warn)} .fc-st.bad{color:var(--bad)} .fc-st.off{color:var(--muted)}",
      ".fc-bar{height:4px;border-radius:2px;background:var(--surface-3);margin-top:5px;max-width:200px;overflow:hidden} .fc-bar i{display:block;height:100%;background:var(--brand-2)}",
      ".fc-sw{position:relative;width:40px;height:22px;border-radius:11px;border:0;background:var(--muted);cursor:pointer;padding:0;flex:none}",
      ".fc-sw::after{content:'';position:absolute;top:3px;left:3px;width:16px;height:16px;border-radius:50%;background:#fff;transition:left .15s}",
      ".fc-sw[aria-checked=true]{background:var(--ok)} .fc-sw[aria-checked=true]::after{left:21px} .fc-sw:disabled{opacity:.4;cursor:default}",
      ".fc-sw:focus-visible{outline:2px solid var(--brand-2);outline-offset:2px}",
      ".fc-acts{display:flex;gap:6px;flex-wrap:wrap}",
      ".fc-bulk{display:flex;gap:8px;flex-wrap:wrap;align-items:center;padding:10px 16px;border-bottom:1px solid var(--line)}",
      ".fc-miss{display:flex;gap:12px;flex-wrap:wrap;align-items:center;justify-content:space-between;padding:10px 16px;border-bottom:1px solid var(--line-2)} .fc-miss:last-child{border-bottom:0}",
      ".fc-pl{display:grid;grid-template-columns:minmax(180px,auto) auto 1fr;gap:4px 18px;font-size:12.5px;padding:2px 0 6px 30px}",
      ".fc-link{border:0;background:none;padding:0;color:var(--brand-2);cursor:pointer;font:inherit;text-decoration:underline}",
      ".fc-set{display:flex;flex-wrap:wrap;gap:14px;align-items:flex-end}"
    ].join("\n") }));
  }

  function size(mb) { return mb == null ? "" : mb >= 1000 ? (mb / 1000).toFixed(1) + " GB" : Math.round(mb) + " MB"; }
  function sw(on, label, fn, disabled) {
    var b = el("button", { type: "button", "class": "fc-sw", role: "switch", "aria-checked": on ? "true" : "false", "aria-label": label, title: label });
    b.disabled = !!disabled;
    b.addEventListener("click", function () { b.disabled = true; fn(!on).then(function () { b.disabled = false; }, function () { b.disabled = false; }); });
    return b;
  }

  function copies(t) { return t.type === "Table" || t.type === "Report"; }   // Report = of several tables (ST-GRID-REPORT)
  // [text, colour class, second line]
  function status(t, master) {
    if (!copies(t)) return ["Not available for views", "off", "Snowflake does not tell when a view's data changes."];
    if (t.deleting) return ["Deleting the copy…", "warn", ""];
    if (!t.enabled) return ["Off", "off", t.info ? "The old copy is still on the server." : ""];
    if (!master) return ["Paused", "off", "The main switch is off."];
    if (t.state === "copying") return ["Copying" + (t.pct != null ? " " + t.pct + "%" : "…"), "warn", t.note || ""];
    if (t.refresh_requested) return ["Waiting to start", "warn", ""];
    if (t.state === "failed") return ["Copy failed", "bad", ""];
    if (t.state === "waiting") return ["Waiting", "warn", t.note || ""];
    if (t.state === "ready") return t.source === "Snowflake" ? ["Behind the table", "warn", "The table has changed. A new copy is made at the next check."] : ["Ready", "ok", ""];
    return ["Waiting to start", "warn", ""];
  }

  var WORD = { on: "Switched on", off: "Switched off", refresh: "Asked for a new copy", "delete": "Deleted the copy", remove: "Removed", settings: "Changed settings" };
  var FIELD = { enabled: "main switch", memory_gb: "memory (GB)", threads: "threads", every_min: "check every (min)", plan_age_min: "PR/PO and plan columns up to (min)" };
  function val(v) { return v === true ? "on" : v === false ? "off" : v == null ? "–" : v; }
  function what(h) {
    var a = String(h.action).split(".").pop(), c = h.details && h.details.changed;
    return c ? Object.keys(c).map(function (k) { return (FIELD[k] || k) + ": " + val(c[k][0]) + " → " + val(c[k][1]); }).join(", ") : WORD[a] || a;
  }

  M.page("fast-copy", { render: function (ctx) {
    css();
    if (!M.me.can.admin) { ctx.main.appendChild(el("div", { "class": "notice bad", text: "Only MIS admins can open Fast Copy." })); return; }
    var box = el("div", { "class": "stack" }), timer = null, editing = false, last = null, REP = null, repAt = 0, repBusy = false, repErr = "";
    var q = "", show = "all", picked = {}, open = {};   // the search, the filter, the ticked tables, the tables whose presets are shown
    ctx.main.appendChild(box);
    ctx.onLeave(function () { clearTimeout(timer); });
    var reload = el("button", { type: "button", "class": "btn", text: "Refresh" });
    reload.addEventListener("click", function () { M.action(reload, "Refreshing…", function () { reports(true); return load(); }).catch(function () {}); });
    M.setHeader({ title: "Fast Copy", sub: "Copies of big Snowflake tables on this server", actions: [reload] });

    function load() {
      clearTimeout(timer);
      return M.get(API, { quiet: true }).then(function (d) {
        if (!ctx.alive()) return;
        last = d;
        if (!editing) draw(d);
        reports(false);
        var busy = d.tables.some(function (t) { return t.deleting || t.refresh_requested || (t.enabled && (t.state === "copying" || t.state === "new")); });
        timer = setTimeout(again, busy ? 4000 : 30000);
      });
    }
    // which presets the copies answer: slower than the rest of the page, so it comes after it
    function reports(force) {
      if (repBusy || (!force && Date.now() - repAt < 20000)) return;
      repBusy = true;
      M.get(API + "/reports" + (force ? "?refresh=1" : ""), { quiet: true }).then(function (r) { REP = r; repErr = ""; }, function (e) { repErr = e.message; }).then(function () {
        repBusy = false; repAt = Date.now();
        if (ctx.alive() && last && !editing) draw(last);
      });
    }
    function again() { load().catch(function () { if (ctx.alive()) timer = setTimeout(again, 30000); }); }   // a missed round is not an error message
    function send(method, path, body, msg) {
      return M.api(method, API + path, body).then(function (r) { M.toast(typeof msg === "function" ? msg(r) : msg, "ok"); editing = false; repAt = 0; return load(); }, function (e) { M.toast(e.message, "bad"); throw e; });
    }

    function draw(d) {
      var s = d.settings, on = d.tables.filter(function (t) { return t.enabled; });
      var used = d.tables.reduce(function (a, t) { return a + ((t.info && t.info.mb) || 0); }, 0);
      var had = document.activeElement, caret = had && had.id === "fc-find" ? had.selectionStart : null;   // the page is drawn again while someone types
      M.clear(box);
      if (!d.worker.job_on || d.worker.late) box.appendChild(el("div", { "class": "notice bad", text: !d.worker.job_on
        ? "The background job is switched off, so no new copies are made. Reports read from Snowflake when a copy is out of date."
        : "The background worker has not checked the copies " + (d.worker.seen_at ? "since " + M.fmtDate(d.worker.seen_at) : "yet") + ". If this stays, check that the V2PulseWorker service is running." }));

      function put(change, msg) {
        return send("PUT", "/settings", Object.assign({ enabled: s.enabled, memory_gb: s.memory_gb, threads: s.threads, every_min: s.every_min || 10, plan_age_min: s.plan_age_min || null }, change), msg);
      }
      var master = sw(s.enabled, "Main switch for all tables", function (v) {
        return (v ? Promise.resolve(true) : M.confirm("Switch off all fast copies?", "Every report reads from Snowflake until you switch this on again. The copies stay on the server.", "Switch off", true))
          .then(function (ok) { return ok ? put({ enabled: v }, v ? "Fast copy is on." : "Fast copy is off. Reports read from Snowflake.") : null; });
      });
      var all = [], by = {};   // every preset; the ones Snowflake answers, by reason
      d.tables.forEach(function (t) { ((REP && REP.tables[t.name]) || []).forEach(function (p) {
        var why = t.enabled || !p.reason ? p.reason : "off";
        all.push(p); if (why) (by[why] = by[why] || []).push({ t: t.name, p: p.name });
      }); });
      function tablesOf(k) { return (by[k] || []).map(function (x) { return x.t; }).filter(function (n, i, a) { return a.indexOf(n) === i; }); }
      function bulk(names, action, title, text, ok) {
        return M.confirm(title, text, ok, action === "remove" || action === "off").then(function (yes) {
          return yes ? send("POST", "/bulk", { names: names, action: action }, function (r) {
            var n = r.done.length; picked = {};
            return n ? n + (n === 1 ? " table: " : " tables: ") + { on: "switched on", off: "switched off", refresh: "a new copy will be made", remove: "the copy will be deleted" }[action] + "." : "Nothing to change.";
          }) : null;
        });
      }
      function plural(n, w) { return n + " " + w + (n === 1 ? "" : "s"); }
      function fact(k, v) { return el("div", {}, [el("div", { "class": "k", text: k }), el("b", { text: v })]); }
      box.appendChild(el("div", { "class": "card" }, el("div", { "class": "card-b fc-top" }, [
        el("div", { "class": "row" }, [master, el("b", { text: s.enabled ? "Fast copy is on" : "Fast copy is off" })]),
        fact("Tables on", on.length + " of " + d.tables.length), fact("Presets from DuckDB", REP ? all.filter(function (p) { return !p.reason; }).length + " of " + all.length : repErr ? "–" : "Checking…"), fact("Space used", size(used) || "0 MB"), fact("Free space", s.free_gb == null ? "–" : M.fmt(s.free_gb, "int") + " GB"),
        fact("Last check", d.worker.seen_at ? M.ago(d.worker.seen_at) : "–"), fact("Folder", s.folder || "–")])));

      // what is missing: each reason, how many presets it holds back, and the button that settles it
      if (REP || repErr) {
        var rows = [];
        var line = function (n, text, sub, btn) { rows.push(el("div", { "class": "fc-miss" }, [el("div", {}, [el("b", { text: plural(n, "preset") + " " }), text, el("div", { "class": "fc-s", text: sub })]), btn])); };
        var names = function (k) { return tablesOf(k).map(function (n) { return n.split(".").pop(); }).join(", "); };
        if (by.off) {
          var bOn = el("button", { type: "button", "class": "btn sm primary", text: "Switch on" }), offT = tablesOf("off").filter(function (n) { return d.tables.some(function (t) { return t.name === n && !t.enabled && copies(t) && t.added; }); });
          bOn.disabled = !offT.length;
          bOn.addEventListener("click", function () { bulk(offT, "on", "Switch on " + plural(offT.length, "table") + "?", "The server downloads " + offT.join(", ") + ". Large tables take longer, and copies are made one after the other.", "Switch on").catch(function () {}); });
          line(by.off.length, "of tables that are off", names("off"), bOn);
        }
        if (by.plan_off) {
          var bPl = el("button", { type: "button", "class": "btn sm primary", text: "Allow up to 60 min old" });
          bPl.addEventListener("click", function () {
            M.confirm("Read PR/PO and plan columns from the copy?", "INT-PR, A-PR, A-OTB, pending PO and GRC can then be up to 60 minutes old in these presets. Sale, stock and budget stay as they are now. You can change this under Settings.", "Allow")
              .then(function (ok) { if (ok) put({ plan_age_min: 60 }, "PR/PO and plan columns are read from the copy.").catch(function () {}); });
          });
          line(by.plan_off.length, "show PR/PO and plan columns, which are read from Snowflake", names("plan_off"), bPl);
        }
        [["none", "wait for the first copy"], ["layout", "wait for a new copy that holds their columns"], ["old", "wait for a new copy: the table has changed"], ["plan_old", "wait for newer PR/PO and plan columns"],
          ["query", "use something the copy cannot answer"], ["unknown", "are still being checked"]].forEach(function (x) { if (by[x[0]]) line(by[x[0]].length, x[1], names(x[0]), null); });
        if (repErr) rows.push(el("div", { "class": "fc-miss" }, [el("div", { "class": "fc-s bad", text: "The presets could not be checked: " + repErr })]));
        box.appendChild(el("div", { "class": "card" }, [el("div", { "class": "card-h" }, el("h2", { text: rows.length ? "Presets still read from Snowflake" : "Every preset is read from DuckDB" })), rows.length ? el("div", {}, rows) : null]));
      }

      var body = el("tbody"), trs = [];
      function matches(t) {
        var st = status(t, s.enabled)[1], ps = (REP && REP.tables[t.name]) || [];
        return t.name.indexOf(q.trim().toUpperCase()) >= 0 && (show === "all" || (show === "on" && t.enabled) || (show === "off" && !t.enabled) || (show === "bad" && (st === "bad" || !!t.error))
          || (show === "sf" && ps.some(function (p) { return p.reason; })));
      }
      function removeOne(t, i) {
        var ps = ((REP && REP.tables[t.name]) || []).length;
        M.confirm("Remove " + t.name + "?", "Fast copy is switched off for this table and its copy" + (i.mb != null ? " (" + size(i.mb) + ")" : "") + " is deleted from the server. " + (ps ? "Its " + plural(ps, "preset") + " will read" : "Its reports will read")
          + " from Snowflake, which is slower. The table in Snowflake and the presets are not touched.", "Remove", true)
          .then(function (ok) { if (ok) send("POST", "/tables/" + t.name + "/remove", {}, "Removed. The copy is being deleted.").catch(function () {}); });
      }
      d.tables.forEach(function (t) {
        var st = status(t, s.enabled), i = t.info || {}, acts = el("div", { "class": "fc-acts" });
        if (t.enabled && s.enabled && t.state !== "copying" && !t.refresh_requested) {
          var r = el("button", { type: "button", "class": "btn sm", text: "Refresh now", title: "Download the table again" });
          r.addEventListener("click", function () { M.action(r, "Asking…", function () { return M.post(API + "/tables/" + t.name + "/refresh", {}).then(load); }, "A new copy will be made.").catch(function () {}); });
          acts.appendChild(r);
        }
        if ((t.enabled || t.info) && !t.deleting) {
          var x = el("button", { type: "button", "class": "btn sm", text: "Remove", title: "Switch off and delete the copy" });
          x.addEventListener("click", function () { removeOne(t, i); });
          acts.appendChild(x);
        }
        var ps = REP && REP.tables[t.name], good = (ps || []).filter(function (p) { return !p.reason && t.enabled; }).length, tick = el("input", { type: "checkbox", "aria-label": "Select " + t.name }), pb = null;
        tick.checked = !!picked[t.name];
        tick.addEventListener("change", function () { if (tick.checked) picked[t.name] = 1; else delete picked[t.name]; bar(); });
        if (ps && ps.length) {
          pb = el("button", { type: "button", "class": "fc-link", text: good + " of " + ps.length, "aria-expanded": open[t.name] ? "true" : "false", title: "Presets read from DuckDB - show them" });
          pb.addEventListener("click", function () { if (open[t.name]) delete open[t.name]; else open[t.name] = 1; draw(last); });
        }
        var tr = el("tr", {}, [
          el("td", {}, tick),
          el("td", {}, [t.added ? el("a", { href: t.page, text: t.name }) : el("span", { text: t.name }), t.report ? el("div", { "class": "fc-s", text: t.report }) : null, t.added ? null : el("div", { "class": "fc-s", text: "No longer in the MIS workspace" })]),
          el("td", {}, sw(t.enabled, "Fast copy of " + t.name, function (v) {
            return send("PUT", "/tables/" + t.name, { enabled: v }, v ? "Switched on. The copy is being prepared." : "Switched off. Reports read from Snowflake.");
          }, !t.enabled && (!copies(t) || !t.added))),
          el("td", {}, [el("div", { "class": "fc-st " + st[1], text: st[0] }), st[2] ? el("div", { "class": "fc-s", text: st[2] }) : null,
            t.enabled && t.state === "copying" && t.pct != null ? el("div", { "class": "fc-bar" }, el("i", { style: "width:" + t.pct + "%" })) : null,
            t.enabled && t.error ? el("div", { "class": "fc-s bad", text: M.fmtDate(t.error_at) + ": " + t.error }) : null]),
          el("td", { text: t.source || "Checking…" }), el("td", {}, pb || (copies(t) && !REP && !repErr ? "…" : "")),
          el("td", {}, [t.data_of || "", t.enabled && i.plan && i.plan_at && s.plan_age_min ? el("div", { "class": "fc-s", text: "PR/PO " + M.ago(new Date(i.plan_at * 1000).toISOString()) }) : null]),
          el("td", { "class": "n", text: i.rows == null ? "" : M.compact(i.rows) }), el("td", { "class": "n", text: size(i.mb) }),
          el("td", { "class": "n", text: i.download_s == null ? "" : Math.max(1, Math.round((i.download_s + (i.build_s || 0)) / 60)) + " min" }), el("td", {}, acts)]);
        body.appendChild(tr);
        var more = null;
        if (open[t.name] && ps) {
          var grid = el("div", { "class": "fc-pl" });
          ps.forEach(function (p) {
            var why = t.enabled ? p.reason : p.reason || "off";
            grid.appendChild(el("span", { text: p.name + (p.owner ? " · " + p.owner : "") }));
            grid.appendChild(el("span", { "class": "fc-st " + (why ? "warn" : "ok"), text: why === "unknown" ? "Checking…" : why ? "Snowflake" : "DuckDB" }));
            grid.appendChild(el("span", { "class": "fc-s", text: why && why !== "unknown" ? REP.why[why] || "" : "" }));
          });
          more = el("tr", {}, el("td", { colspan: "11" }, grid));
          body.appendChild(more);
        }
        trs.push([t, tr, more]);
      });
      var none = el("tr", {}, el("td", { colspan: "11", "class": "muted", text: "No table matches." }));
      if (d.tables.length) body.appendChild(none);
      if (!d.tables.length) body.appendChild(el("tr", {}, el("td", { colspan: "11", "class": "muted", text: "No Snowflake table has been added to the MIS workspace yet. Add one in CENTRAL-REPORTS." })));
      function th(t, c) { return el("th", { text: t, "class": c || "" }); }
      var find = el("input", { type: "search", id: "fc-find", placeholder: "Find a table…", value: q, "aria-label": "Find a table", style: "width:220px" });
      var pick = el("select", { "aria-label": "Show" }, [["all", "All tables"], ["on", "On"], ["off", "Off"], ["sf", "With presets read from Snowflake"], ["bad", "With a problem"]].map(function (o) { return el("option", { value: o[0], text: o[1] }); }));
      pick.value = show;
      var allBox = el("input", { type: "checkbox", "aria-label": "Select every table shown" }), sel = el("div", { "class": "fc-acts", style: "align-items:center" });
      function shown() { return trs.filter(function (x) { return x[1].style.display !== "none"; }).map(function (x) { return x[0]; }); }
      function filter() {
        trs.forEach(function (x) { var m = matches(x[0]); x[1].style.display = m ? "" : "none"; if (x[2]) x[2].style.display = m ? "" : "none"; });
        none.style.display = shown().length ? "none" : ""; bar();
      }
      function bar() {   // actions only on ticked tables that are shown
        var ns = shown().filter(function (t) { return picked[t.name]; }).map(function (t) { return t.name; });
        M.clear(sel);
        allBox.checked = !!ns.length && ns.length === shown().length;
        if (!ns.length) return;
        sel.appendChild(el("span", { "class": "muted", text: ns.length + " selected" }));
        [["on", "Switch on", "The server downloads these tables one after the other."], ["off", "Switch off", "Their reports read from Snowflake. The copies stay on the server."],
          ["refresh", "Refresh now", "The tables that are on are downloaded again, one after the other."], ["remove", "Remove", "They are switched off and their copies deleted from the server. Their reports read from Snowflake. The tables in Snowflake and the presets are not touched."]].forEach(function (a) {
          var b = el("button", { type: "button", "class": "btn sm", text: a[1] });
          b.addEventListener("click", function () { bulk(ns, a[0], a[1] + ": " + plural(ns.length, "table") + "?", a[2], a[1]).catch(function () {}); });
          sel.appendChild(b);
        });
      }
      find.addEventListener("input", function () { q = find.value; filter(); });
      pick.addEventListener("change", function () { show = pick.value; filter(); });
      allBox.addEventListener("change", function () { shown().forEach(function (t) { if (allBox.checked) picked[t.name] = 1; else delete picked[t.name]; }); trs.forEach(function (x) { x[1].querySelector("input").checked = !!picked[x[0].name]; }); bar(); });
      box.appendChild(el("div", { "class": "card" }, [el("div", { "class": "card-h" }, el("h2", { text: "Tables" })), el("div", { "class": "fc-bulk" }, [find, pick, sel]), el("div", { "class": "fc-tw" }, el("table", { "class": "fc-t" }, [
        el("thead", {}, el("tr", {}, [el("th", {}, allBox), th("Table"), th("Fast copy"), th("Status"), th("Table read from"), th("Presets on DuckDB"), th("Data of"), th("Rows", "n"), th("Size", "n"), th("Time to copy", "n"), th("")])), body]))]));

      function num(v) { return el("input", { type: "number", min: "1", max: "16", step: "1", value: String(v), style: "width:90px" }); }
      var mem = num(s.memory_gb), thr = num(s.threads), every = el("select", {}, d.minutes.map(function (m) { return el("option", { value: String(m), text: m + " minutes" }); }));
      every.value = String(s.every_min || 10);
      var plan = el("select", {}, [el("option", { value: "", text: "Always read from Snowflake" })].concat((d.plan_minutes || []).map(function (m) { return el("option", { value: String(m), text: "Up to " + (m < 60 ? m + " minutes" : m / 60 + (m === 60 ? " hour" : " hours")) + " old" }); })));
      plan.value = s.plan_age_min ? String(s.plan_age_min) : "";
      var save = el("button", { type: "button", "class": "btn primary", text: "Save" });
      [mem, thr, every, plan].forEach(function (f) { f.addEventListener("input", function () { editing = true; }); });
      save.addEventListener("click", function () { save.disabled = true; put({ memory_gb: +mem.value, threads: +thr.value, every_min: +every.value, plan_age_min: plan.value ? +plan.value : null }, "Settings saved.").catch(function () { save.disabled = false; }); });
      function f(label, c) { return el("label", { "class": "f" }, [el("span", { text: label }), c]); }
      box.appendChild(el("div", { "class": "card" }, [el("div", { "class": "card-h" }, el("h2", { text: "Settings" })), el("div", { "class": "card-b stack" }, [
        el("div", { "class": "fc-set" }, [f("Memory (GB)", mem), f("Threads", thr), f("Check for new data every", every), f("PR/PO and plan columns of the DC layouts", plan), save]),
        el("div", { "class": "fc-s", text: "PR/PO, GRC and the purchase plan change through the day. A report that shows them reads the copy only while they are not older than this. Memory and threads are for each web process of the server. The folder can only be changed on the server." })])]));

      var hist = el("tbody");
      d.history.forEach(function (h) { hist.appendChild(el("tr", {}, [el("td", { text: M.fmtDate(h.at) }), el("td", { text: h.by || "" }), el("td", { text: h.table === "settings" ? "All tables" : h.table }), el("td", { text: what(h) })])); });
      if (!d.history.length) hist.appendChild(el("tr", {}, el("td", { colspan: "4", "class": "muted", text: "Nothing has been changed yet." })));
      box.appendChild(el("div", { "class": "card" }, [el("div", { "class": "card-h" }, el("h2", { text: "History" })), el("div", { "class": "fc-tw" }, el("table", { "class": "fc-t" }, [
        el("thead", {}, el("tr", {}, [th("When"), th("Who"), th("Table"), th("Change")])), hist]))]));
      filter();
      if (caret !== null) { find.focus({ preventScroll: true }); try { find.setSelectionRange(caret, caret); } catch (e) { /* some browsers: not on a search box */ } }
    }
    return load();
  } });
})();
