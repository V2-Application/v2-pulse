// Fast Copy (26-Dec-2026, Nikhil: "control the DuckDB fast copy from the MIS workspace, not from .env"): which added Snowflake
// tables have a DuckDB copy on the server, how each copy is doing, the limits and who changed what. MIS admins only.
// 28-Dec-2026 (Nikhil: "remove button is also required, see what's missing, user will manage"): Remove, search / filter, actions on the
// ticked tables, the presets of each table with the reason when Snowflake answers, and how old the PR/PO columns may be.
// 29-Dec-2026 (Nikhil: "redesign this page", "mobile, tablet, desktop friendly"): summary on top, then Tables / Settings / History as tabs.
// The layout follows the width of the page itself (container queries, .fc), so it also fits when the menu is hidden: under 820 px each table is a card.
// API: /api/v1/mis/fast-copy (pulse/modules/mis_fast_copy_admin.py). Route /mis/fast-copy.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/fast-copy";

  function css() {
    if (document.getElementById("fc-css")) return;
    document.head.appendChild(el("style", { id: "fc-css", text: [
      ".fc{container-type:inline-size;display:flex;flex-direction:column;gap:14px;min-width:0}",
      ".fc button,.fc input,.fc select{font-family:inherit}",
      // summary
      ".fc-top{display:grid;grid-template-columns:minmax(230px,1.2fr) 3.6fr;overflow:hidden}",
      ".fc-main{display:flex;align-items:center;gap:14px;padding:18px 20px;background:var(--ok-soft)} .fc-main.off{background:var(--surface-3)}",
      ".fc-main b{display:block;font-size:16px;line-height:1.3}",
      ".fc-facts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr))}",
      ".fc-fact{padding:14px 18px;border-left:1px solid var(--line-2);min-width:0}",
      ".fc-fact .k{font-size:12.5px;color:var(--muted)} .fc-fact b{display:block;font-size:20px;line-height:1.35;font-variant-numeric:tabular-nums;white-space:nowrap} .fc-fact b small{font-size:13px;font-weight:400;color:var(--muted)}",
      ".fc-bar{height:5px;border-radius:3px;background:var(--surface-3);margin-top:6px;overflow:hidden} .fc-bar i{display:block;height:100%;border-radius:3px;background:var(--brand-2)} .fc-bar.ok i{background:var(--ok)}",
      // tabs
      ".fc-tabs{display:flex;gap:4px;border-bottom:1px solid var(--line)}",
      ".fc-tabs button{border:0;background:none;color:var(--fg-2);font-size:14px;font-weight:600;padding:10px 16px;cursor:pointer;border-bottom:3px solid transparent;margin-bottom:-1px}",
      ".fc-tabs button:hover{color:var(--fg)} .fc-tabs button[aria-selected=true]{color:var(--brand);border-bottom-color:var(--brand-2)}",
      // search, filter, ticked tables
      ".fc-tools{display:flex;gap:10px 14px;align-items:center;padding:14px 18px 10px}",
      ".fc-tools input{width:260px;flex:none;padding:8px 12px}",
      ".fc-chips{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;padding:3px;min-width:0} .fc-chips::-webkit-scrollbar{display:none}",
      ".fc-chips button{flex:none;border:1px solid var(--line);background:var(--surface);color:var(--fg-2);border-radius:999px;padding:6px 12px;font-size:13px;cursor:pointer;white-space:nowrap}",
      ".fc-chips button:hover{background:var(--surface-2)} .fc-chips button[aria-pressed=true]{background:var(--brand-soft);border-color:var(--brand-2);color:var(--brand);font-weight:600}",
      ".fc-chips span{margin-left:6px;font-variant-numeric:tabular-nums;opacity:.8}",
      ".fc-pick{display:flex;flex-wrap:wrap;gap:8px;align-items:center;min-height:44px;padding:6px 18px;border-top:1px solid var(--line-2);border-bottom:1px solid var(--line);background:var(--head)}",
      ".fc-pick.some{position:sticky;top:0;z-index:5;background:var(--sel)}",
      ".fc-pick label{display:flex;gap:10px;align-items:center;font-size:13px;color:var(--fg-2);cursor:pointer;margin-right:auto}",
      ".fc-acts{display:flex;gap:6px;flex-wrap:wrap;align-items:center}",
      // tables
      ".fc-t{width:100%;border-collapse:collapse;font-size:13.5px}",
      ".fc-t th{text-align:left;font-size:12px;color:var(--muted);font-weight:600;padding:9px 10px;border-bottom:1px solid var(--line);white-space:nowrap}",
      ".fc-t td{padding:11px 10px;border-bottom:1px solid var(--line-2);vertical-align:middle}",
      ".fc-t th:first-child,.fc-t td:first-child{padding-left:18px} .fc-t th:last-child,.fc-t td:last-child{padding-right:18px}",
      ".fc-t tbody tr:last-child>td{border-bottom:0} .fc-t tr.fc-r:hover{background:var(--hover)} .fc-t tr.sel{background:var(--sel)}",
      ".fc-t .n{text-align:right} .fc-t .nw{white-space:nowrap;font-variant-numeric:tabular-nums}",
      ".fc-nm{font-weight:600;overflow-wrap:anywhere;text-decoration:none} a.fc-nm:hover{text-decoration:underline}",
      ".fc-s{font-size:12.5px;color:var(--muted);margin-top:2px;max-width:46ch;overflow-wrap:break-word} .fc-t .n .fc-s{max-width:none} .fc-s.bad{color:var(--bad);overflow-wrap:anywhere} .fc-s.warn{color:var(--warn)}",
      ".fc-st{min-width:128px} .fc-st .chip{font-weight:600;white-space:nowrap} .fc-st .chip::before{content:'';width:7px;height:7px;border-radius:50%;background:currentColor;flex:none}",
      ".fc-sw{position:relative;width:42px;height:24px;border-radius:12px;border:0;background:var(--muted);cursor:pointer;padding:0;flex:none;vertical-align:middle}",
      ".fc-sw::after{content:'';position:absolute;top:3px;left:3px;width:18px;height:18px;border-radius:50%;background:#fff;transition:left .15s}",
      ".fc-sw[aria-checked=true]{background:#0b7a3e} .fc-sw[aria-checked=true]::after{left:21px} .fc-sw:disabled{opacity:.4;cursor:default}",
      "@media (prefers-reduced-motion:reduce){.fc-sw::after{transition:none}}",
      ".fc-ic{display:flex;gap:4px;justify-content:flex-end} .fc-ic .btn{padding:7px} .fc-ic .btn span{display:none} .fc-ic .btn:has(.spin) .spin{display:inline-block}",
      ".fc-more{border:1px solid var(--line);background:var(--surface);color:var(--fg);border-radius:8px;padding:5px 10px;font-size:13px;cursor:pointer;display:inline-flex;gap:6px;align-items:center;white-space:nowrap;font-variant-numeric:tabular-nums}",
      ".fc-more:hover{background:var(--surface-2)} .fc-more svg{width:13px;height:13px;transition:transform .15s} .fc-more[aria-expanded=true] svg{transform:rotate(90deg)} .fc-more.warn{color:var(--warn);border-color:currentColor}",
      ".fc-lb{display:none}",
      ".fc-pl{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,270px),1fr));gap:8px}",
      ".fc-pl>div{display:flex;gap:10px;justify-content:space-between;align-items:flex-start;border:1px solid var(--line-2);border-radius:8px;padding:8px 11px;background:var(--surface);min-width:0} .fc-pl .chip{flex:none}",
      ".fc-t tr.fc-x>td{background:var(--surface-2);padding:12px 18px}",
      ".fc-miss{display:flex;gap:12px;align-items:center;justify-content:space-between;padding:11px 18px;border-bottom:1px solid var(--line-2)} .fc-miss:last-child{border-bottom:0} .fc-miss .btn{flex:none} .fc-miss .fc-s{max-width:none}",
      // settings, history
      ".fc-set{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:22px 32px;padding:20px 18px} .fc-set label{display:block;min-width:0} .fc-set label b{display:block;margin-bottom:6px}",
      ".fc-set input,.fc-set select{width:100%;max-width:320px;padding:9px 11px}",
      ".fc-foot{display:flex;flex-wrap:wrap;gap:12px;align-items:center;padding:14px 18px;border-top:1px solid var(--line-2)} .fc-foot .fc-s{margin:0 auto 0 0;max-width:none;overflow-wrap:anywhere}",
      // tablet, and a desktop window with little room: two rows in the summary
      "@container (max-width:900px){.fc-top{grid-template-columns:1fr} .fc-main{padding:14px 18px} .fc-fact:first-child{border-left:0}",
      " .fc-tools{flex-direction:column;align-items:stretch} .fc-tools input{width:100%}}",
      // under 820 px: each table is a card, two beside each other while there is room
      "@container (max-width:820px){.fc-t.tb thead{display:none} .fc-t.tb,.fc-t.tb tbody{display:block}",
      " .fc-t.tb tbody{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));grid-auto-flow:dense;gap:12px;padding:12px;background:var(--surface-2);border-radius:0 0 var(--radius) var(--radius)}",
      " .fc-t.tb tr.fc-r{display:grid;grid-template-columns:auto minmax(0,1fr) minmax(0,1fr) auto;gap:12px 10px;align-content:start;padding:14px;border:1px solid var(--line);border-radius:12px;background:var(--surface)}",
      " .fc-t.tb tr.fc-r.sel{border-color:var(--brand-2);background:var(--sel)}",
      " .fc-t.tb tr.fc-r>td{display:block;padding:0;border:0;text-align:left;min-width:0} .fc-t.tb .c-tick{grid-area:1/1;padding-top:2px} .fc-t.tb .c-name{grid-area:1/2/2/4} .fc-t.tb .c-sw{grid-area:1/4}",
      " .fc-t.tb .c-st{grid-area:2/1/3/5} .fc-t.tb .c-of{grid-area:3/1/4/3} .fc-t.tb .c-sz{grid-area:3/3/4/5} .fc-t.tb .c-ps{grid-area:4/1/5/3;align-self:center} .fc-t.tb .c-act{grid-area:4/3/5/5;align-self:center}",
      " .fc-t.tb .fc-lb{display:block;font-size:12px;color:var(--muted)} .fc-t.tb .nw{white-space:normal} .fc-t.tb .fc-more .fc-lb{font-size:inherit;color:inherit} .fc-x .fc-lb{margin-bottom:6px}",
      " .fc-t.tb tr.fc-x{display:block;grid-column:1/-1} .fc-t.tb tr.fc-x>td,.fc-t.tb tr.fc-0>td{display:block;padding:0;border:0} .fc-t.tb tr.fc-0{grid-column:1/-1;padding:12px;text-align:center}",
      " .fc-ic .btn,.fc-more{min-width:40px;min-height:40px;justify-content:center} .fc-pick .btn{min-height:36px} .fc-chips button{min-height:38px}}",
      // phone
      "@container (max-width:600px){.fc-facts{grid-template-columns:1fr 1fr} .fc-fact{padding:11px 14px} .fc-fact:nth-child(odd){border-left:0} .fc-fact:nth-child(n+3){border-top:1px solid var(--line-2)} .fc-fact b{font-size:18px}",
      " .fc-tabs button{flex:1;padding:11px 6px} .fc-tools{padding:12px 12px 8px} .fc-pick{padding:6px 12px} .fc-t.tb tbody{grid-template-columns:minmax(0,1fr);padding:10px;gap:10px}",
      " .fc-set{grid-template-columns:minmax(0,1fr);padding:16px 14px;gap:18px} .fc-set input,.fc-set select{max-width:none;min-height:42px} .fc-foot{padding:12px 14px} .fc-foot .btn{flex:1;justify-content:center;min-height:42px} .fc-foot .fc-s{flex:1 1 100%}",
      " .fc-miss{flex-direction:column;align-items:stretch;padding:11px 14px} .fc-miss .btn{justify-content:center;min-height:40px}",
      " .fc-t.hi thead{display:none} .fc-t.hi,.fc-t.hi tbody{display:block} .fc-t.hi tr{display:block;padding:11px 14px;border-bottom:1px solid var(--line-2)} .fc-t.hi td{display:block;padding:0!important;border:0} .fc-t.hi td.h-w,.fc-t.hi td.h-a{display:inline;font-size:12.5px;color:var(--muted)} .fc-t.hi td.h-a::before{content:' · '} .fc-t.hi td{overflow-wrap:anywhere}}",
      // the compact 8 pt text of the explorers is too small for a page of switches
      "html:is(.mis-phone,.mis-tablet) .fc{font-size:14px} html:is(.mis-phone,.mis-tablet) .fc :is(input,select){font-size:14px} html:is(.mis-phone,.mis-tablet) .fc .btn,html:is(.mis-phone,.mis-tablet) .fc .chip{font-size:13px} html:is(.mis-phone,.mis-tablet) .fc input[type=checkbox]{width:19px;height:19px} html:is(.mis-phone,.mis-tablet) .fc h2{font-size:15px}"
    ].join("\n") }));
  }

  function size(mb) { return mb == null ? "" : mb >= 1000 ? (mb / 1000).toFixed(1) + " GB" : Math.round(mb) + " MB"; }
  function sw(on, label, fn, disabled) {
    var b = el("button", { type: "button", "class": "fc-sw", role: "switch", "aria-checked": on ? "true" : "false", "aria-label": label, title: label });
    b.disabled = !!disabled;
    b.addEventListener("click", function () { b.disabled = true; fn(!on).then(function () { b.disabled = false; }, function () { b.disabled = false; }); });
    return b;
  }

  // a long name wraps after an underscore, not inside a word
  function words(n) { var out = []; n.split("_").forEach(function (w, i, a) { out.push(i < a.length - 1 ? w + "_" : w); if (i < a.length - 1) out.push(el("wbr")); }); return out; }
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
    var box = el("div", { "class": "fc" }), timer = null, last = null, REP = null, repAt = 0, repBusy = false, repErr = "";
    var q = "", show = "all", picked = {}, open = {};   // the search, the filter, the ticked tables, the tables whose presets are shown
    var tab = "tables", draft = {};   // the tab shown; settings typed but not saved
    ctx.main.appendChild(box);
    ctx.onLeave(function () { clearTimeout(timer); });
    var reload = el("button", { type: "button", "class": "btn", text: "Refresh" });
    reload.addEventListener("click", function () { M.action(reload, "Refreshing…", function () { reports(true); return load(); }).catch(function () {}); });
    M.setHeader({ title: "Fast Copy", sub: "Copies of big Snowflake tables on this server", actions: [reload] });

    function load() {
      clearTimeout(timer);
      return M.get(API, { quiet: true }).then(function (d) {
        if (!ctx.alive()) return;
        // 29-Dec-2026 (Nikhil: hide views): a view never has a copy, so it is not listed - unless one is left from before
        d.tables = d.tables.filter(function (t) { return copies(t) || t.enabled || t.info || t.deleting; });
        last = d;
        redraw();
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
        if (ctx.alive() && last) redraw();
      });
    }
    function again() { load().catch(function () { if (ctx.alive()) timer = setTimeout(again, 30000); }); }   // a missed round is not an error message
    function send(method, path, body, msg) {
      return M.api(method, API + path, body).then(function (r) { M.toast(typeof msg === "function" ? msg(r) : msg, "ok"); repAt = 0; return load(); }, function (e) { M.toast(e.message, "bad"); throw e; });
    }

    // by itself the page is not drawn again while a setting is being typed or picked
    function redraw() { var a = document.activeElement; if (!(a && a.closest && a.closest(".fc-set"))) draw(last); }

    function draw(d) {
      var s = d.settings, on = d.tables.filter(function (t) { return t.enabled; });
      var used = d.tables.reduce(function (a, t) { return a + ((t.info && t.info.mb) || 0); }, 0);
      var had = document.activeElement, key = had && box.contains(had) ? had.getAttribute("data-k") : null, caret = key === "find" ? had.selectionStart : null;   // the page is drawn again while someone uses it
      var strip = box.querySelector(".fc-chips"), stripX = strip ? strip.scrollLeft : 0;
      M.clear(box);
      if (!d.worker.job_on || d.worker.late) box.appendChild(el("div", { "class": "notice bad", text: !d.worker.job_on
        ? "The background job is switched off, so no new copies are made. Reports read from Snowflake when a copy is out of date."
        : "The background worker has not checked the copies " + (d.worker.seen_at ? "since " + M.fmtDate(d.worker.seen_at) : "yet") + ". If this stays, check that the V2PulseWorker service is running." }));

      function put(change, msg) {
        return send("PUT", "/settings", Object.assign({ enabled: s.enabled, memory_gb: s.memory_gb, threads: s.threads, every_min: s.every_min || 10, plan_age_min: s.plan_age_min || null }, change), msg);
      }
      function k(b, name) { b.setAttribute("data-k", name); return b; }   // keeps the keyboard focus over a redraw
      var master = sw(s.enabled, "Main switch for all tables", function (v) {
        return (v ? Promise.resolve(true) : M.confirm("Switch off all fast copies?", "Every report reads from Snowflake until you switch this on again. The copies stay on the server.", "Switch off", true))
          .then(function (ok) { return ok ? put({ enabled: v }, v ? "Fast copy is on." : "Fast copy is off. Reports read from Snowflake.") : null; });
      });
      var all = [], by = {};   // every preset; the ones Snowflake answers, by reason
      d.tables.forEach(function (t) { ((REP && REP.tables[t.name]) || []).forEach(function (p) {
        var why = t.enabled || !p.reason ? p.reason : "off";
        all.push(p); if (why) (by[why] = by[why] || []).push({ t: t.name, p: p.name, free: !p.reason });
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
      function share(a, b) { return el("div", { "class": "fc-bar" + (a === b ? " ok" : "") }, el("i", { style: "width:" + (b ? Math.round(100 * a / b) : 0) + "%" })); }
      function fact(label, v, sub, more) { return el("div", { "class": "fc-fact" }, [el("div", { "class": "k", text: label }), el("b", {}, [v, sub ? el("small", { text: " " + sub }) : null]), more || null]); }
      var good = all.filter(function (p) { return !p.reason; }).length - (by.off || []).filter(function (x) { return x.free; }).length;
      box.appendChild(el("div", { "class": "card fc-top" }, [
        el("div", { "class": "fc-main" + (s.enabled ? "" : " off") }, [k(master, "master"), el("div", {}, [el("b", { text: s.enabled ? "Fast copy is on" : "Fast copy is off" }),
          el("div", { "class": "fc-s", text: d.worker.seen_at ? "Last check " + M.ago(d.worker.seen_at) : "Not checked yet" })])]),
        el("div", { "class": "fc-facts" }, [
          fact("Tables on", String(on.length), "of " + d.tables.length, share(on.length, d.tables.length)),
          REP ? fact("Presets from DuckDB", String(good), "of " + all.length, share(good, all.length)) : fact("Presets from DuckDB", repErr ? "–" : "Checking…"),
          fact("Space used", size(used) || "0 MB"), fact("Free space", s.free_gb == null ? "–" : M.fmt(s.free_gb, "int") + " GB")])]));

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
        if (rows.length) box.appendChild(el("div", { "class": "card" }, [el("div", { "class": "card-h" }, el("h2", { text: "Presets still read from Snowflake" })), el("div", {}, rows)]));
      }

      var tabs = el("div", { "class": "fc-tabs", role: "tablist" }), TABS = [["tables", "Tables"], ["settings", "Settings"], ["history", "History"]];
      TABS.forEach(function (x, n) {
        var b = k(el("button", { type: "button", role: "tab", id: "fc-tab-" + x[0], "aria-selected": tab === x[0] ? "true" : "false", "aria-controls": "fc-panel", tabindex: tab === x[0] ? "0" : "-1", text: x[1] }), "tab-" + x[0]);
        b.addEventListener("click", function () { tab = x[0]; draw(last); });
        b.addEventListener("keydown", function (e) {
          var step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? 2 : 0;
          if (step) { e.preventDefault(); tab = TABS[(n + step) % 3][0]; draw(last); var to = document.getElementById("fc-tab-" + tab); if (to) to.focus(); }
        });
        tabs.appendChild(b);
      });
      var panel = el("div", { "class": "card", id: "fc-panel", role: "tabpanel", "aria-labelledby": "fc-tab-" + tab }), find = null;
      box.appendChild(tabs); box.appendChild(panel);
      if (tab === "tables") drawTables(); else if (tab === "settings") drawSettings(); else drawHistory();
      if (key) {
        var back = Array.prototype.filter.call(box.querySelectorAll("[data-k]"), function (n) { return n.getAttribute("data-k") === key; })[0];
        if (back && document.activeElement !== back) back.focus({ preventScroll: true });
        if (back && caret !== null) { try { back.setSelectionRange(caret, caret); } catch (e) { /* some browsers: not on a search box */ } }
      }

      function drawTables() {
      var body = el("tbody"), trs = [];
      function matches(t, by) {
        var st = status(t, s.enabled)[1], ps = (REP && REP.tables[t.name]) || [];
        return by === "all" || (by === "on" && t.enabled) || (by === "off" && !t.enabled) || (by === "bad" && (st === "bad" || !!t.error))
          || (by === "sf" && ps.some(function (p) { return p.reason || !t.enabled; }));
      }
      function removeOne(t, i) {
        var ps = ((REP && REP.tables[t.name]) || []).length;
        M.confirm("Remove " + t.name + "?", "Fast copy is switched off for this table and its copy" + (i.mb != null ? " (" + size(i.mb) + ")" : "") + " is deleted from the server. " + (ps ? "Its " + plural(ps, "preset") + " will read" : "Its reports will read")
          + " from Snowflake, which is slower. The table in Snowflake and the presets are not touched.", "Remove", true)
          .then(function (ok) { if (ok) send("POST", "/tables/" + t.name + "/remove", {}, "Removed. The copy is being deleted.").catch(function () {}); });
      }
      d.tables.forEach(function (t) {
        var st = status(t, s.enabled), i = t.info || {}, acts = el("div", { "class": "fc-ic" });
        function act(icon, label, title, fn) {
          var b = k(el("button", { type: "button", "class": "btn", title: title, "aria-label": label + " " + t.name }, [M.icon(icon, 16), el("span", { text: label })]), label + t.name);
          b.addEventListener("click", function () { fn(b); });
          acts.appendChild(b);
        }
        if (t.enabled && s.enabled && t.state !== "copying" && !t.refresh_requested) act("refresh", "Refresh now", "Refresh now: download the table again", function (b) {
          M.action(b, " ", function () { return M.post(API + "/tables/" + t.name + "/refresh", {}).then(load); }, "A new copy will be made.").catch(function () {});
        });
        if ((t.enabled || t.info) && !t.deleting) act("trash", "Remove", "Remove: switch off and delete the copy", function () { removeOne(t, i); });
        var ps = REP && REP.tables[t.name], ok = (ps || []).filter(function (p) { return !p.reason && t.enabled; }).length, tick = k(el("input", { type: "checkbox", "aria-label": "Select " + t.name }), "tick" + t.name), pb = null;
        tick.checked = !!picked[t.name];
        tick.addEventListener("change", function () { if (tick.checked) picked[t.name] = 1; else delete picked[t.name]; bar(); });
        if (ps && ps.length) {
          pb = k(el("button", { type: "button", "class": "fc-more" + (t.enabled && ok < ps.length ? " warn" : ""), "aria-expanded": open[t.name] ? "true" : "false", title: "Presets read from DuckDB - show them" }, [M.icon("chev", 13), ok + " of " + ps.length, el("span", { "class": "fc-lb", text: "presets" })]), "ps" + t.name);
          pb.addEventListener("click", function () { if (open[t.name]) delete open[t.name]; else open[t.name] = 1; draw(last); });
        }
        var dot = t.name.indexOf("."), schema = t.name.slice(0, dot), short = t.name.slice(dot + 1);
        function lb(x) { return el("span", { "class": "fc-lb", text: x }); }   // the column's heading, on a card
        function td(c, kids) { return el("td", { "class": c }, kids); }
        var facts = [i.rows == null ? "" : M.compact(i.rows) + " rows", i.download_s == null ? "" : Math.max(1, Math.round((i.download_s + (i.build_s || 0)) / 60)) + " min"].filter(Boolean).join(" · ");
        var tr = el("tr", { "class": "fc-r" }, [
          td("c-tick", tick),
          td("c-name", [t.added ? el("a", { "class": "fc-nm", href: t.page }, words(short)) : el("span", { "class": "fc-nm" }, words(short)),
            el("div", { "class": "fc-s", text: schema + (t.report ? " · " + t.report : "") }), t.added ? null : el("div", { "class": "fc-s warn", text: "No longer in the MIS workspace" })]),
          td("c-st fc-st", [el("span", { "class": "chip " + (st[1] === "off" ? "grey" : st[1]), text: st[0] }), st[2] ? el("div", { "class": "fc-s", text: st[2] }) : null,
            t.enabled && t.state === "copying" && t.pct != null ? el("div", { "class": "fc-bar" }, el("i", { style: "width:" + t.pct + "%" })) : null,
            copies(t) ? el("div", { "class": "fc-s", text: t.source ? "Reads from " + t.source : "Checking the source…" }) : null,
            t.enabled && t.error ? el("div", { "class": "fc-s bad", text: M.fmtDate(t.error_at) + ": " + t.error }) : null]),
          td("c-ps", pb || (copies(t) && !REP && !repErr ? "…" : "")),
          td("c-of nw", t.data_of ? [lb("Data of"), t.data_of, t.enabled && i.plan && i.plan_at && s.plan_age_min ? el("div", { "class": "fc-s", text: "PR/PO " + M.ago(new Date(i.plan_at * 1000).toISOString()) }) : null] : null),
          td("c-sz n nw", facts || i.mb != null ? [lb("Size"), size(i.mb) || "–", el("div", { "class": "fc-s", title: "Rows, and the time the last copy took", text: facts })] : null),
          td("c-sw", k(sw(t.enabled, "Fast copy of " + t.name, function (v) {
            return send("PUT", "/tables/" + t.name, { enabled: v }, v ? "Switched on. The copy is being prepared." : "Switched off. Reports read from Snowflake.");
          }, !t.enabled && (!copies(t) || !t.added)), "sw" + t.name)),
          td("c-act", acts)]);
        body.appendChild(tr);
        var more = null;
        if (open[t.name] && ps) {
          var grid = el("div", { "class": "fc-pl" });
          ps.forEach(function (p) {
            var why = t.enabled ? p.reason : p.reason || "off";
            grid.appendChild(el("div", {}, [el("div", { style: "min-width:0" }, [el("div", { text: p.name }), p.owner ? el("div", { "class": "fc-s", text: p.owner }) : null,
              why && why !== "unknown" && REP.why[why] ? el("div", { "class": "fc-s warn", text: REP.why[why] }) : null]),
              el("span", { "class": "chip " + (why === "unknown" ? "grey" : why ? "warn" : "ok"), text: why === "unknown" ? "Checking…" : why ? "Snowflake" : "DuckDB" })]));
          });
          more = el("tr", { "class": "fc-x" }, el("td", { colspan: "8" }, [el("div", { "class": "fc-lb", text: "Presets of " + short }), grid]));
          body.appendChild(more);
        }
        trs.push([t, tr, more]);
      });
      var none = el("tr", { "class": "fc-0" }, el("td", { colspan: "8", "class": "muted", text: "No table matches." }));
      if (d.tables.length) body.appendChild(none);
      if (!d.tables.length) body.appendChild(el("tr", { "class": "fc-0" }, el("td", { colspan: "8", "class": "muted", text: "No Snowflake table has been added to the MIS workspace yet. Add one in CENTRAL-REPORTS." })));
      find = k(el("input", { type: "search", placeholder: "Find a table…", value: q, "aria-label": "Find a table" }), "find");
      var chips = el("div", { "class": "fc-chips", role: "group", "aria-label": "Show" });
      [["all", "All"], ["on", "On"], ["off", "Off"], ["sf", "Read from Snowflake"], ["bad", "With a problem"]].forEach(function (o) {
        var b = k(el("button", { type: "button", "aria-pressed": show === o[0] ? "true" : "false" }, [o[1], el("span", { text: String(d.tables.filter(function (t) { return matches(t, o[0]); }).length) })]), "show" + o[0]);
        b.addEventListener("click", function () { show = o[0]; Array.prototype.forEach.call(chips.children, function (c) { c.setAttribute("aria-pressed", c === b ? "true" : "false"); }); filter(); });
        chips.appendChild(b);
      });
      var allBox = k(el("input", { type: "checkbox" }), "all"), count = el("span"), sel = el("div", { "class": "fc-acts" }), pickBar = el("div", { "class": "fc-pick" }, [el("label", {}, [allBox, count]), sel]);
      function shown() { return trs.filter(function (x) { return x[1].style.display !== "none"; }).map(function (x) { return x[0]; }); }
      function filter() {
        trs.forEach(function (x) { var m = matches(x[0], show) && x[0].name.indexOf(q.trim().toUpperCase()) >= 0; x[1].style.display = m ? "" : "none"; if (x[2]) x[2].style.display = m ? "" : "none"; });
        none.style.display = shown().length ? "none" : ""; bar();
      }
      function bar() {   // actions only on ticked tables that are shown
        var ts = shown().filter(function (t) { return picked[t.name]; }), ns = ts.map(function (t) { return t.name; }), any = false;
        M.clear(sel);
        allBox.checked = !!ns.length && ns.length === shown().length; allBox.indeterminate = !!ns.length && !allBox.checked;
        count.textContent = ns.length ? ns.length + " selected" : "Select all " + plural(shown().length, "table");
        pickBar.classList.toggle("some", !!ns.length);
        trs.forEach(function (x) { x[1].classList.toggle("sel", !!picked[x[0].name]); });
        if (!ns.length) return;
        [["on", "Switch on", "The server downloads these tables one after the other."], ["off", "Switch off", "Their reports read from Snowflake. The copies stay on the server."],
          ["refresh", "Refresh now", "The tables that are on are downloaded again, one after the other."], ["remove", "Remove", "They are switched off and their copies deleted from the server. Their reports read from Snowflake. The tables in Snowflake and the presets are not touched."]].forEach(function (a) {
          var b = el("button", { type: "button", "class": "btn sm", text: a[1] });
          // only the ticked tables the action can be done on: a view has no copy to make, refresh or remove
          var can = ts.filter(function (t) { return a[0] === "on" ? !t.enabled && copies(t) && t.added : a[0] === "remove" ? (t.enabled || t.info) && !t.deleting : t.enabled; }).map(function (t) { return t.name; });
          if (!can.length) return;
          any = true;
          if (a[0] === "remove") b.className += " danger";
          b.addEventListener("click", function () { bulk(can, a[0], a[1] + ": " + plural(can.length, "table") + "?", a[2], a[1]).catch(function () {}); });
          sel.appendChild(b);
        });
        if (!any) sel.appendChild(el("span", { "class": "fc-s", text: "No copy to switch on or remove" }));
      }
      find.addEventListener("input", function () { q = find.value; filter(); });
      allBox.addEventListener("change", function () { shown().forEach(function (t) { if (allBox.checked) picked[t.name] = 1; else delete picked[t.name]; }); trs.forEach(function (x) { x[1].querySelector("input").checked = !!picked[x[0].name]; }); bar(); });
      panel.appendChild(el("div", { "class": "fc-tools" }, [find, chips]));
      panel.appendChild(pickBar);
      panel.appendChild(el("table", { "class": "fc-t tb" }, [
        el("thead", {}, el("tr", {}, [th(""), th("Table"), th("Status"), th("Presets on DuckDB"), th("Data of"), th("Size", "n"), th("Fast copy"), th("")])), body]));
      filter(); chips.scrollLeft = stripX;
      }

      function th(t, c) { return el("th", { text: t, "class": c || "" }); }

      function drawSettings() {
        var cur = { memory_gb: s.memory_gb, threads: s.threads, every_min: s.every_min || 10, plan_age_min: s.plan_age_min || "" };
        var save = el("button", { type: "button", "class": "btn primary", text: "Save" }), undo = el("button", { type: "button", "class": "btn", text: "Discard changes" });
        function state() { save.disabled = undo.disabled = !Object.keys(draft).length; }
        function f(name, label, help, c) {
          c.value = String(name in draft ? draft[name] : cur[name]);
          c.addEventListener("input", function () { if (c.value === String(cur[name])) delete draft[name]; else draft[name] = c.value; state(); });
          return el("label", {}, [el("b", { text: label }), c, el("div", { "class": "fc-s", text: help })]);
        }
        function num() { return el("input", { type: "number", min: "1", max: "16", step: "1", inputmode: "numeric" }); }
        function opt(v, t) { return el("option", { value: String(v), text: t }); }
        panel.appendChild(el("div", { "class": "fc-set" }, [
          f("every_min", "Check for new data every", "How often the server looks for tables that have changed.", el("select", {}, d.minutes.map(function (m) { return opt(m, m + " minutes"); }))),
          f("plan_age_min", "PR/PO and plan columns of the DC layouts", "PR/PO, GRC and the purchase plan change through the day. A report that shows them reads the copy only while they are not older than this.",
            el("select", {}, [opt("", "Always read from Snowflake")].concat((d.plan_minutes || []).map(function (m) { return opt(m, "Up to " + (m < 60 ? m + " minutes" : m / 60 + (m === 60 ? " hour" : " hours")) + " old"); })))),
          f("memory_gb", "Memory (GB)", "For each web process of the server, 1 to 16.", num()),
          f("threads", "Threads", "For each web process of the server, 1 to 16.", num())]));
        save.addEventListener("click", function () {
          var v = Object.assign({}, cur, draft); save.disabled = true;
          put({ memory_gb: +v.memory_gb, threads: +v.threads, every_min: +v.every_min, plan_age_min: v.plan_age_min ? +v.plan_age_min : null }, function () { draft = {}; return "Settings saved."; }).catch(function () { save.disabled = false; });
        });
        undo.addEventListener("click", function () { draft = {}; draw(last); });
        panel.appendChild(el("div", { "class": "fc-foot" }, [el("div", { "class": "fc-s", text: "Folder: " + (s.folder || "–") + " (can only be changed on the server)" }), undo, save]));
        state();
      }

      function drawHistory() {
        var hist = el("tbody");
        d.history.forEach(function (h) { hist.appendChild(el("tr", {}, [el("td", { "class": "h-c", text: what(h) }), el("td", { text: h.table === "settings" ? "All tables" : h.table }), el("td", { "class": "h-w", text: h.by || "" }), el("td", { "class": "h-a", text: M.fmtDate(h.at) })])); });
        if (!d.history.length) hist.appendChild(el("tr", {}, el("td", { colspan: "4", "class": "muted", text: "Nothing has been changed yet." })));
        panel.appendChild(el("table", { "class": "fc-t hi" }, [el("thead", {}, el("tr", {}, [th("Change"), th("Table"), th("Who"), th("When")])), hist]));
      }
    }
    return load();
  } });
})();
