// Fast Copy (26-Dec-2026, Nikhil: "control the DuckDB fast copy from the MIS workspace, not from .env"): which added Snowflake
// tables have a DuckDB copy on the server, how each copy is doing, the limits and who changed what. MIS admins only.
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

  // [text, colour class, second line]
  function status(t, master) {
    if (t.type !== "Table") return ["Not available for views", "off", "Snowflake does not tell when a view's data changes."];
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

  var WORD = { on: "Switched on", off: "Switched off", refresh: "Asked for a new copy", "delete": "Deleted the copy", settings: "Changed settings" };
  var FIELD = { enabled: "main switch", memory_gb: "memory (GB)", threads: "threads", every_min: "check every (min)" };
  function val(v) { return v === true ? "on" : v === false ? "off" : v == null ? "–" : v; }
  function what(h) {
    var a = String(h.action).split(".").pop(), c = h.details && h.details.changed;
    return c ? Object.keys(c).map(function (k) { return (FIELD[k] || k) + ": " + val(c[k][0]) + " → " + val(c[k][1]); }).join(", ") : WORD[a] || a;
  }

  M.page("fast-copy", { render: function (ctx) {
    css();
    if (!M.me.can.admin) { ctx.main.appendChild(el("div", { "class": "notice bad", text: "Only MIS admins can open Fast Copy." })); return; }
    var box = el("div", { "class": "stack" }), timer = null, editing = false;
    ctx.main.appendChild(box);
    ctx.onLeave(function () { clearTimeout(timer); });
    var reload = el("button", { type: "button", "class": "btn", text: "Refresh" });
    reload.addEventListener("click", function () { M.action(reload, "Refreshing…", load).catch(function () {}); });
    M.setHeader({ title: "Fast Copy", sub: "Copies of big Snowflake tables on this server", actions: [reload] });

    function load() {
      clearTimeout(timer);
      return M.get(API, { quiet: true }).then(function (d) {
        if (!ctx.alive()) return;
        if (!editing) draw(d);
        var busy = d.tables.some(function (t) { return t.deleting || t.refresh_requested || (t.enabled && (t.state === "copying" || t.state === "new")); });
        timer = setTimeout(again, busy ? 4000 : 30000);
      });
    }
    function again() { load().catch(function () { if (ctx.alive()) timer = setTimeout(again, 30000); }); }   // a missed round is not an error message
    function send(method, path, body, msg) {
      return M.api(method, API + path, body).then(function () { M.toast(msg, "ok"); editing = false; return load(); }, function (e) { M.toast(e.message, "bad"); throw e; });
    }

    function draw(d) {
      var s = d.settings, on = d.tables.filter(function (t) { return t.enabled; });
      var used = d.tables.reduce(function (a, t) { return a + ((t.info && t.info.mb) || 0); }, 0);
      M.clear(box);
      if (!d.worker.job_on || d.worker.late) box.appendChild(el("div", { "class": "notice bad", text: !d.worker.job_on
        ? "The background job is switched off, so no new copies are made. Reports read from Snowflake when a copy is out of date."
        : "The background worker has not checked the copies " + (d.worker.seen_at ? "since " + M.fmtDate(d.worker.seen_at) : "yet") + ". If this stays, check that the V2PulseWorker service is running." }));

      function put(change, msg) {
        return send("PUT", "/settings", Object.assign({ enabled: s.enabled, memory_gb: s.memory_gb, threads: s.threads, every_min: s.every_min || 10 }, change), msg);
      }
      var master = sw(s.enabled, "Main switch for all tables", function (v) {
        return (v ? Promise.resolve(true) : M.confirm("Switch off all fast copies?", "Every report reads from Snowflake until you switch this on again. The copies stay on the server.", "Switch off", true))
          .then(function (ok) { return ok ? put({ enabled: v }, v ? "Fast copy is on." : "Fast copy is off. Reports read from Snowflake.") : null; });
      });
      function fact(k, v) { return el("div", {}, [el("div", { "class": "k", text: k }), el("b", { text: v })]); }
      box.appendChild(el("div", { "class": "card" }, el("div", { "class": "card-b fc-top" }, [
        el("div", { "class": "row" }, [master, el("b", { text: s.enabled ? "Fast copy is on" : "Fast copy is off" })]),
        fact("Tables on", String(on.length)), fact("Space used", size(used) || "0 MB"), fact("Free space", s.free_gb == null ? "–" : M.fmt(s.free_gb, "int") + " GB"),
        fact("Last check", d.worker.seen_at ? M.ago(d.worker.seen_at) : "–"), fact("Folder", s.folder || "–")])));

      var body = el("tbody");
      d.tables.forEach(function (t) {
        var st = status(t, s.enabled), i = t.info || {}, acts = el("div", { "class": "fc-acts" });
        if (t.enabled && s.enabled && t.state !== "copying" && !t.refresh_requested) {
          var r = el("button", { type: "button", "class": "btn sm", text: "Refresh now", title: "Download the table again" });
          r.addEventListener("click", function () { M.action(r, "Asking…", function () { return M.post(API + "/tables/" + t.name + "/refresh", {}).then(load); }, "A new copy will be made.").catch(function () {}); });
          acts.appendChild(r);
        }
        if (!t.enabled && t.info && !t.deleting) {
          var x = el("button", { type: "button", "class": "btn sm", text: "Delete copy" });
          x.addEventListener("click", function () {
            M.confirm("Delete this copy?", "Deletes the copy of " + t.name + " (" + size(i.mb) + ") from the server. The table in Snowflake is not touched.", "Delete copy", true)
              .then(function (ok) { if (ok) send("POST", "/tables/" + t.name + "/delete-copy", {}, "The copy will be deleted.").catch(function () {}); });
          });
          acts.appendChild(x);
        }
        body.appendChild(el("tr", {}, [
          el("td", {}, [t.added ? el("a", { href: t.page, text: t.name }) : el("span", { text: t.name }), t.added ? null : el("div", { "class": "fc-s", text: "No longer in the MIS workspace" })]),
          el("td", {}, sw(t.enabled, "Fast copy of " + t.name, function (v) {
            return send("PUT", "/tables/" + t.name, { enabled: v }, v ? "Switched on. The copy is being prepared." : "Switched off. Reports read from Snowflake.");
          }, !t.enabled && (t.type !== "Table" || !t.added))),
          el("td", {}, [el("div", { "class": "fc-st " + st[1], text: st[0] }), st[2] ? el("div", { "class": "fc-s", text: st[2] }) : null,
            t.enabled && t.state === "copying" && t.pct != null ? el("div", { "class": "fc-bar" }, el("i", { style: "width:" + t.pct + "%" })) : null,
            t.enabled && t.error ? el("div", { "class": "fc-s bad", text: M.fmtDate(t.error_at) + ": " + t.error }) : null]),
          el("td", { text: t.source || "Checking…" }), el("td", { text: t.data_of || "" }),
          el("td", { "class": "n", text: i.rows == null ? "" : M.compact(i.rows) }), el("td", { "class": "n", text: size(i.mb) }),
          el("td", { "class": "n", text: i.download_s == null ? "" : Math.max(1, Math.round((i.download_s + (i.build_s || 0)) / 60)) + " min" }), el("td", {}, acts)]));
      });
      if (!d.tables.length) body.appendChild(el("tr", {}, el("td", { colspan: "9", "class": "muted", text: "No Snowflake table has been added to the MIS workspace yet. Add one in CENTRAL-REPORTS." })));
      function th(t, c) { return el("th", { text: t, "class": c || "" }); }
      box.appendChild(el("div", { "class": "card" }, [el("div", { "class": "card-h" }, el("h2", { text: "Tables" })), el("div", { "class": "fc-tw" }, el("table", { "class": "fc-t" }, [
        el("thead", {}, el("tr", {}, [th("Table"), th("Fast copy"), th("Status"), th("Reports read from"), th("Data of"), th("Rows", "n"), th("Size", "n"), th("Time to copy", "n"), th("")])), body]))]));

      function num(v) { return el("input", { type: "number", min: "1", max: "16", step: "1", value: String(v), style: "width:90px" }); }
      var mem = num(s.memory_gb), thr = num(s.threads), every = el("select", {}, d.minutes.map(function (m) { return el("option", { value: String(m), text: m + " minutes" }); }));
      every.value = String(s.every_min || 10);
      var save = el("button", { type: "button", "class": "btn primary", text: "Save" });
      [mem, thr, every].forEach(function (f) { f.addEventListener("input", function () { editing = true; }); });
      save.addEventListener("click", function () { save.disabled = true; put({ memory_gb: +mem.value, threads: +thr.value, every_min: +every.value }, "Settings saved.").catch(function () { save.disabled = false; }); });
      function f(label, c) { return el("label", { "class": "f" }, [el("span", { text: label }), c]); }
      box.appendChild(el("div", { "class": "card" }, [el("div", { "class": "card-h" }, el("h2", { text: "Settings" })), el("div", { "class": "card-b stack" }, [
        el("div", { "class": "fc-set" }, [f("Memory (GB)", mem), f("Threads", thr), f("Check for new data every", every), save]),
        el("div", { "class": "fc-s", text: "Memory and threads are for each web process of the server. The folder can only be changed on the server." })])]));

      var hist = el("tbody");
      d.history.forEach(function (h) { hist.appendChild(el("tr", {}, [el("td", { text: M.fmtDate(h.at) }), el("td", { text: h.by || "" }), el("td", { text: h.table === "settings" ? "All tables" : h.table }), el("td", { text: what(h) })])); });
      if (!d.history.length) hist.appendChild(el("tr", {}, el("td", { colspan: "4", "class": "muted", text: "Nothing has been changed yet." })));
      box.appendChild(el("div", { "class": "card" }, [el("div", { "class": "card-h" }, el("h2", { text: "History" })), el("div", { "class": "fc-tw" }, el("table", { "class": "fc-t" }, [
        el("thead", {}, el("tr", {}, [th("When"), th("Who"), th("Table"), th("Change")])), hist]))]));
    }
    return load();
  } });
})();
