// REPORT ACCESS (30-Dec-2026, Nikhil: "central report under mis workspace require RBAC panel - cover all rights: micro, macro, actions,
// layout, design, folder, presets - role level or ecode wise; show the tab in my ecode only"): who may do what in CENTRAL-REPORTS.
// Set rights: pick a role or an employee, pick the place (all, a folder, a preset), then a level for the whole place (macro) or each
// right on its own (micro). Check a person: what one person ends up with and why. All rules: every rule in one list.
// The rules and who wins: pulse/modules/mis_lib_access.py (/api/v1/mis/lib-access), which also enforces them. Route /mis/lib-access.
(function () {
  "use strict";
  var M = window.MIS, el = M.el, API = "/api/v1/mis/lib-access";

  function css() {
    if (document.getElementById("la-css")) return;
    document.head.appendChild(el("style", { id: "la-css", text: [
      ".la{container-type:inline-size;display:flex;flex-direction:column;gap:12px;min-width:0}.la button,.la input{font-family:inherit}",
      ".la-tabs{display:flex;gap:4px;border-bottom:1px solid var(--line)}",
      ".la-tabs button{border:0;background:none;color:var(--fg-2);font-size:14px;font-weight:600;padding:9px 14px;cursor:pointer;border-bottom:3px solid transparent;margin-bottom:-1px}",
      ".la-tabs button[aria-selected=true]{color:var(--brand);border-bottom-color:var(--brand-2)}",
      ".la-cols{display:grid;grid-template-columns:minmax(200px,1fr) minmax(230px,1.25fr) minmax(370px,2fr);gap:12px;align-items:start}",
      ".la-col{display:flex;flex-direction:column;min-width:0;overflow:hidden}.la-col>h3{margin:0;padding:11px 14px 8px;font-size:13.5px}",
      ".la-pad{padding:0 14px 10px}.la-pad input{width:100%}.la-list{overflow:auto;border-top:1px solid var(--line-2);max-height:calc(100vh - 400px);min-height:240px}",
      ".la-it{display:flex;align-items:center;gap:8px;width:100%;border:0;border-bottom:1px solid var(--line-2);background:none;color:inherit;text-align:left;padding:7px 14px;font-size:13px;cursor:pointer}",
      ".la-it:hover{background:var(--hover)}.la-it.on{background:var(--sel);font-weight:600}.la-it .t{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.la-it .s{color:var(--muted);font-size:12px;font-weight:400}",
      ".la-it .chip{font-size:11px;padding:1px 7px;font-weight:600;white-space:nowrap;flex:none}.la-it .tw{width:14px;flex:none;color:var(--fg-2);font-size:14px;line-height:1;text-align:center}.la-it svg{flex:none}",
      ".la-h{padding:8px 14px;font-size:11.5px;font-weight:600;color:var(--muted);background:var(--surface-2);border-bottom:1px solid var(--line-2)}",
      ".la-lv{display:flex;flex-wrap:wrap;gap:6px;padding:0 14px 10px}.la-lv .btn.on{background:var(--brand-soft);border-color:var(--brand-2);color:var(--brand)}",
      ".la-g{display:flex;align-items:center;gap:8px;padding:7px 14px;background:var(--surface-2);border-bottom:1px solid var(--line-2);font-size:12.5px;font-weight:600}.la-g span{flex:1}",
      ".la-r{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 12px;align-items:center;padding:7px 14px;border-bottom:1px solid var(--line-2);font-size:13px}",
      ".la-r .d{font-size:12px;color:var(--muted)}.la-r .e{font-size:12px}.la-r .e.y{color:var(--ok)}.la-r .e.n{color:var(--bad)}.la-r .e.q{color:var(--muted)}",
      ".la .seg button{padding:4px 9px;font-size:12px}.la .seg button[data-v=y][aria-pressed=true]{background:var(--ok-soft);color:var(--ok)}.la .seg button[data-v=n][aria-pressed=true]{background:var(--bad-soft);color:var(--bad)}",
      ".la-save{position:sticky;bottom:0;z-index:4;display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:10px 14px;border-top:1px solid var(--line);background:var(--surface)}.la-save b{margin-right:auto;font-size:13px}",
      ".la-t{width:100%;border-collapse:collapse;font-size:13px}.la-t th{text-align:left;font-size:12px;color:var(--muted);padding:8px 10px;border-bottom:1px solid var(--line);white-space:nowrap;position:sticky;top:0;background:var(--surface);z-index:1}",
      ".la-t td{padding:6px 10px;border-bottom:1px solid var(--line-2);vertical-align:top}.la-t .c{text-align:center;white-space:nowrap}.la-t tr.p{cursor:pointer}.la-t tr.p:hover{background:var(--hover)}.la-wrap{overflow:auto;max-height:calc(100vh - 290px)}",
      ".la-y{color:var(--ok);font-weight:600}.la-n{color:var(--bad);font-weight:600}.la-m{color:var(--warn);font-weight:600}.la-chips{display:flex;flex-wrap:wrap;gap:4px}.la-chips .chip{font-size:11.5px;padding:2px 8px}",
      ".la-empty{padding:22px 14px;color:var(--muted);font-size:13px;text-align:center}",
      "@container (max-width:850px){.la-cols{grid-template-columns:1fr 1fr}.la-cols>:last-child{grid-column:1/-1}.la-list{max-height:320px}}",
      "@container (max-width:620px){.la-cols{grid-template-columns:minmax(0,1fr)}.la-r{grid-template-columns:minmax(0,1fr)}.la .seg button{min-height:38px;padding:4px 14px}}"
    ].join("\n") }));
  }

  M.page("lib-access", { render: function (ctx) {
    css();
    M.setHeader({ title: "REPORT ACCESS", crumbs: [{ label: "REPORT ACCESS" }], sub: "Who may see and do what in CENTRAL-REPORTS - by role or by employee code." });
    if (!(M.me && M.me.can && M.me.can.lib_access)) { ctx.main.appendChild(el("div", { "class": "notice bad", text: "This page is not open to you." })); return; }

    var D = null, R = {}, KEYS = [], F = {}, KID = {}, ITS = {}, IT = {};
    var saved = {}, draft = {}, open = {}, who = null, place = "ALL|", tab = "set", kind = "ROLE", chk = null, chkAt = "ALL|";
    var RW = null, rsaved = {}, rdraft = {}, rcol = null, LV = {}, VAL = {};   // rows: the masters, the rules, the column on screen, reports' columns and values
    var box = el("div", { "class": "la" }); ctx.main.appendChild(box);
    function dup(o) { return JSON.parse(JSON.stringify(o || {})); }
    function same(a, b) { var s = function (o) { return JSON.stringify(Object.keys(o || {}).sort().map(function (k) { return [k, o[k]]; })); }; return s(a) === s(b); }
    function sKey(t, s) { return t + "|" + s; }

    function take(r) {
      D = r; R = {}; KEYS = []; F = {}; KID = {}; ITS = {}; IT = {}; saved = {};
      r.groups.forEach(function (g) { g.rights.forEach(function (x) { R[x.k] = x; KEYS.push(x.k); }); });
      r.folders.forEach(function (f) { F[f.id] = f; });
      r.folders.forEach(function (f) { var p = f.parent_id && F[f.parent_id] ? f.parent_id : ""; (KID[p] = KID[p] || []).push(f); });
      Object.keys(KID).forEach(function (k) { KID[k].sort(byName); });
      r.items.forEach(function (i) { IT[i.id] = i; (ITS[i.folder_id] = ITS[i.folder_id] || []).push(i); });
      Object.keys(ITS).forEach(function (k) { ITS[k].sort(byName); });
      r.rules.forEach(function (x) { var o = saved[sKey(x.subject_type, x.subject)] = {}; x.places.forEach(function (p) { o[p.type + "|" + p.id] = p.rights; }); });
      draft = dup(saved);
    }
    function byName(a, b) { return String(a.name).localeCompare(String(b.name), undefined, { numeric: true, sensitivity: "base" }); }
    function load() {
      return M.get(API).then(function (r) { if (!ctx.alive()) return; take(r); draw(); },
        function (e) { M.clear(box).appendChild(el("div", { "class": "notice bad", text: e.message })); });
    }

    // ── places ──
    function chain(p) {   // the place itself, then every place above it
      var a = p.split("|"), out = [p], f = a[0] === "PRESET" ? (IT[a[1]] || {}).folder_id : a[0] === "FOLDER" ? (F[a[1]] || {}).parent_id : null, n = 0;
      while (f && F[f] && n++ < 40) { out.push("FOLDER|" + f); f = F[f].parent_id; }
      if (a[0] !== "ALL") out.push("ALL|"); return out;
    }
    function placeName(p) {
      var a = p.split("|"); if (a[0] === "ALL") return "All of CENTRAL-REPORTS";
      if (a[0] === "ONLY") return "only the places given";
      return a[0] === "FOLDER" ? (F[a[1]] || { name: "a deleted folder" }).name : (IT[a[1]] || { name: "a deleted preset" }).name;
    }
    function placePath(p) {
      return chain(p).slice().reverse().filter(function (x) { return x !== "ALL|"; }).map(placeName).join(" › ") || placeName(p);
    }
    // ── rights of one subject (the draft) ──
    function rules(k) { return draft[k] || (draft[k] = {}); }
    function at(k, p) { return rules(k)[p] || {}; }
    function setAt(k, p, o) { if (Object.keys(o).length) rules(k)[p] = o; else delete rules(k)[p]; }
    function onlyGiven(k) { var o = rules(k); return (o["ALL|"] || {}).view === undefined && Object.keys(o).some(function (p) { return p !== "ALL|" && o[p].view; }); }
    function decide(k, p, r) {
      var c = chain(p), i;
      for (i = 0; i < c.length; i++) { var o = rules(k)[c[i]]; if (o && o[r] !== undefined) return { ok: o[r], at: c[i] }; }
      if (r === "view" && onlyGiven(k)) return { ok: false, at: "ONLY|" };
      if (r === "menu") return decide(k, "ALL|", "view");
      return null;
    }
    var LEVELS = [
      ["As above", "No rule at this place: what is set above it counts.", function () { return {}; }],
      ["Full access", "Every right is allowed.", function () { var o = {}; KEYS.forEach(function (k) { o[k] = true; }); return o; }],
      ["View only", "Open, filter, drill and download to Excel. Nothing can be changed or saved.", function () { var o = {}; KEYS.forEach(function (k) { o[k] = ["view", "act.filter", "act.drill", "act.export"].indexOf(k) >= 0; }); return o; }],
      ["Hidden", "Not listed and cannot be opened.", function () { return { view: false }; }]];
    function levelOf(o) {
      var i; for (i = 0; i < LEVELS.length; i++) if (same(o, LEVELS[i][2]())) return i;
      return -1;
    }
    function badge(o) {
      var n = Object.keys(o || {}).length; if (!n) return null;
      var l = levelOf(o);
      return el("span", { "class": "chip " + (l === 1 ? "ok" : l === 3 ? "bad" : l === 2 ? "warn" : ""), text: l > 0 ? LEVELS[l][0] : n + " set" });
    }
    function dirty() {   // [[subject, [places]]]
      var out = [], ks = {}; Object.keys(saved).concat(Object.keys(draft)).forEach(function (k) { ks[k] = 1; });
      Object.keys(ks).forEach(function (k) {
        var a = saved[k] || {}, b = draft[k] || {}, ps = {}; Object.keys(a).concat(Object.keys(b)).forEach(function (p) { ps[p] = 1; });
        var d = Object.keys(ps).filter(function (p) { return !same(a[p], b[p]); });
        if (d.length) out.push([k, d]);
      });
      return out;
    }
    function subjName(k) {
      var a = k.split("|"); if (a[0] === "ROLE") return (D.roles.filter(function (r) { return r.code === a[1]; })[0] || { name: a[1] }).name;
      var p = D.people[a[1]]; return p ? p.display_name + " (" + a[1] + ")" : a[1];
    }

    // ── search for a person (code or name) ──
    function finder(onPick, ph) {
      var inp = el("input", { type: "search", placeholder: ph || "Employee code or name, e.g. V27807", "aria-label": "Employee code or name" }), res = el("div"), seq = 0;
      inp.addEventListener("input", M.debounce(function () {
        var q = inp.value.trim(), my = ++seq; M.clear(res); if (q.length < 2) return;
        M.get(API + "/people?q=" + encodeURIComponent(q)).then(function (r) {
          if (my !== seq) return; M.clear(res);
          if (!r.people.length) res.appendChild(el("div", { "class": "la-empty", text: "No active employee matches." }));
          r.people.forEach(function (p) {
            var b = el("button", { type: "button", "class": "la-it", title: [p.designation, p.hr_department].filter(Boolean).join(" · ") }, [el("span", { "class": "t", text: p.display_name }), el("span", { "class": "s", text: p.emp_code })]);
            b.addEventListener("click", function () { seq++; inp.value = ""; M.clear(res); onPick(p); }); res.appendChild(b);
          });
        }, function (e) { if (my === seq) M.clear(res).appendChild(el("div", { "class": "la-empty", text: e.message })); });
      }, 250));
      return [el("div", { "class": "la-pad" }, inp), res];
    }
    function pickPerson(p) {
      if (D.panel_users.indexOf(p.emp_code) >= 0) { M.toast(p.emp_code + " manages this page and always has every right.", "ok"); return; }
      D.people[p.emp_code] = p; who = sKey("USER", p.emp_code); rules(who); redraw();
    }

    // ── SET RIGHTS ──
    var body = el("div");
    function count(k) { return Object.keys(draft[k] || {}).length; }
    function rcount(k) { var r = rdraft[k]; return !r ? 0 : r.all ? 1 : Object.keys(r.store || {}).length + Object.keys(r.product || {}).length + (r.grid || []).length; }
    function redraw() { if (tab === "rows") drawRows(); else drawSet(); }
    function whoCol() {
      var c = el("div", { "class": "card la-col" }, el("h3", { text: "1. Who" })), seg = el("div", { "class": "seg", role: "group", "aria-label": "Role or employee" });
      [["ROLE", "Roles"], ["USER", "Employees"]].forEach(function (x) {
        var b = el("button", { type: "button", "aria-pressed": String(kind === x[0]), text: x[1] });
        b.addEventListener("click", function () { if (kind === x[0]) return; kind = x[0]; if (who && who.indexOf(kind) !== 0) who = null; redraw(); }); seg.appendChild(b);
      });
      c.appendChild(el("div", { "class": "la-pad" }, seg));
      var list = el("div", { "class": "la-list" });
      function row(k, name, sub) {
        var n = tab === "rows" ? rcount(k) : count(k), b = el("button", { type: "button", "class": "la-it" + (who === k ? " on" : ""), "aria-pressed": String(who === k), title: name + (sub ? " · " + sub : "") }, [el("span", { "class": "t", text: name }), sub ? el("span", { "class": "s", text: sub }) : null,
          n ? el("span", { "class": "chip", text: n + (n === 1 ? " rule" : " rules") }) : null]);
        b.addEventListener("click", function () { who = k; redraw(); }); list.appendChild(b);
      }
      if (kind === "ROLE") D.roles.forEach(function (r) { row(sKey("ROLE", r.code), r.name, Number(r.users).toLocaleString("en-IN")); });
      else {
        finder(pickPerson).forEach(function (x) { c.appendChild(x); });
        var ks = Object.keys(tab === "rows" ? Object.assign({}, draft, rdraft) : draft).filter(function (k) { return k.indexOf("USER|") === 0 && (count(k) || rcount(k) || k === who || Object.keys(saved[k] || {}).length); });
        ks.sort(function (a, b) { return subjName(a).localeCompare(subjName(b)); });
        list.appendChild(el("div", { "class": "la-h", text: "Employees with their own rules" }));
        ks.forEach(function (k) { row(k, (D.people[k.slice(5)] || {}).display_name || k.slice(5), k.slice(5)); });
        if (!ks.length) list.appendChild(el("div", { "class": "la-empty", text: "None yet. Search for an employee above." }));
      }
      c.appendChild(list); return c;
    }
    function treeInto(list, cur, mark, pick) {
      function row(p, name, depth, icon, has, sub) {
        var isOpen = !!open[p], tw = el("span", { "class": "tw", text: has ? (isOpen ? "▾" : "▸") : "" });
        var b = el("div", { "class": "la-it" + (cur === p ? " on" : ""), role: "button", tabindex: "0", "aria-pressed": String(cur === p), style: { paddingLeft: 8 + depth * 14 + "px" }, title: name + (sub ? " · " + sub : "") },
          [tw, M.icon(icon, 14), el("span", { "class": "t", text: name }), mark(p)]);
        tw.addEventListener("click", function (e) { if (!has) return; e.stopPropagation(); open[p] = !isOpen; pick(cur); });
        b.addEventListener("click", function () { open[p] = true; pick(p); });
        b.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); b.click(); } });
        list.appendChild(b); return isOpen;
      }
      row("ALL|", "All of CENTRAL-REPORTS", 0, "folder", false);
      (function walk(pid, depth) {
        (KID[pid] || []).forEach(function (f) {
          var its = ITS[f.id] || [];
          if (row("FOLDER|" + f.id, f.name, depth, "folder", (KID[f.id] || []).length + its.length > 0)) {
            walk(f.id, depth + 1); its.forEach(function (i) { row("PRESET|" + i.id, i.name, depth + 1, "star", false, i.report); });
          }
        });
      })("", 1);
    }
    function whereCol() {
      var c = el("div", { "class": "card la-col" }, [el("h3", { text: "2. Where" }), el("div", { "class": "la-pad muted small", text: "A rule on a folder covers everything in it. A rule closer to the preset wins." })]), list = el("div", { "class": "la-list" });
      treeInto(list, place, function (p) { return who ? badge(at(who, p)) : null; }, function (p) { place = p; drawSet(); });
      c.appendChild(list); return c;
    }
    function seg3(v, label, set) {   // undefined / true / false
      var s = el("div", { "class": "seg", role: "group", "aria-label": label });
      [["", "As above", undefined], ["y", "Allow", true], ["n", "Deny", false]].forEach(function (x) {
        var b = el("button", { type: "button", "data-v": x[0], "aria-pressed": String(v === x[2]), text: x[1] });
        b.addEventListener("click", function () { set(x[2]); drawSet(); }); s.appendChild(b);
      });
      return s;
    }
    function effect(k, p, x) {
      var d = decide(k, p, x.k), own = d && d.at === p, from = d && d.at === "ONLY|" ? " (only the places given are seen)" : d && !own ? " (set on “" + placeName(d.at) + "”)" : "";
      if (d) return el("div", { "class": "e " + (d.ok ? "y" : "n"), text: (d.ok ? "Allowed" : "Denied") + from });
      return el("div", { "class": "e q", text: (k.indexOf("USER|") === 0 ? "Not set for this person: their roles count, else " : "Not set: ") + (x.base === "all" ? "everyone may" : x.k === "folder.create" && p === "ALL|" ? "everyone may make a folder of their own at the top" : x.base === "rule" ? "only whoever is given it here may" : "only the folder's owner may") });
    }
    function rightsCol() {
      var c = el("div", { "class": "card la-col" }, el("h3", { text: "3. Rights" }));
      if (!who) { c.appendChild(el("div", { "class": "la-empty", text: kind === "ROLE" ? "Pick a role on the left." : "Search for an employee on the left." })); return c; }
      var cur = at(who, place), lv = levelOf(cur);
      c.appendChild(el("div", { "class": "la-pad" }, [el("b", { text: subjName(who) }), el("span", { "class": "muted", text: " in " + placePath(place) })]));
      var bar = el("div", { "class": "la-lv", role: "group", "aria-label": "Level for the whole place" });
      LEVELS.forEach(function (l, i) {
        var b = el("button", { type: "button", "class": "btn sm" + (i === lv ? " on" : ""), "aria-pressed": String(i === lv), title: l[1], text: i ? l[0] : place === "ALL|" ? "No rule" : "As above" });
        b.addEventListener("click", function () { setAt(who, place, l[2]()); drawSet(); }); bar.appendChild(b);
      });
      var cp = el("button", { type: "button", "class": "btn sm ghost", text: "Copy all rules from…" });
      cp.addEventListener("click", function () {
        var ks = Object.keys(draft).filter(function (k) { return k !== who && count(k); });
        if (!ks.length) { M.toast("No other role or employee has rules yet."); return; }
        M.menu(cp, ks.map(function (k) { return { label: subjName(k) + " (" + count(k) + ")", fn: function () { draft[who] = dup(draft[k]); drawSet(); M.toast("Copied. Save to keep it.", "ok"); } }; }));
      });
      bar.appendChild(cp); c.appendChild(bar);
      if (onlyGiven(who)) c.appendChild(el("div", { "class": "la-pad small" }, el("b", { text: "Sees only the folders and presets given here. Everything else is hidden, and so are the reports in the MIS menu." })));
      var list = el("div", { "class": "la-list" });
      D.groups.forEach(function (g) {
        var vs = g.rights.map(function (x) { return cur[x.k]; }), all = vs.every(function (v) { return v === vs[0]; }) ? vs[0] : null;
        list.appendChild(el("div", { "class": "la-g" }, [el("span", { text: g.name }), g.rights.length > 1 ? seg3(all, "All of " + g.name, function (v) { var o = dup(at(who, place)); g.rights.forEach(function (x) { if (v === undefined) delete o[x.k]; else o[x.k] = v; }); setAt(who, place, o); }) : null]));
        g.rights.forEach(function (x) {
          list.appendChild(el("div", { "class": "la-r" }, [el("div", {}, [el("div", { text: x.label }), x.tip ? el("div", { "class": "d", text: x.tip }) : null, effect(who, place, x)]),
            seg3(cur[x.k], x.label, function (v) { var o = dup(at(who, place)); if (v === undefined) delete o[x.k]; else o[x.k] = v; setAt(who, place, o); })]));
        });
      });
      c.appendChild(list); return c;
    }
    function saveBar() {
      var d = dirty(), rd = rdirty(); if (!d.length && !rd.length) return null;
      var n = d.reduce(function (s, x) { return s + x[1].length; }, 0), names = {}; d.forEach(function (x) { names[x[0]] = 1; }); rd.forEach(function (k) { names[k] = 1; });
      var said = [n ? n + (n === 1 ? " place" : " places") : "", rd.length ? "rows" : ""].filter(Boolean).join(" and ");
      var ok = el("button", { type: "button", "class": "btn primary", text: "Save" }), no = el("button", { type: "button", "class": "btn", text: "Discard" });
      no.addEventListener("click", function () { draft = dup(saved); rdraft = dup(rsaved); if (who) rules(who); draw(); });
      ok.addEventListener("click", function () {
        M.action(ok, "Saving…", function () {
          return d.reduce(function (p, x) {
            return p.then(function () {
              var a = x[0].split("|");
              return M.api("PUT", API + "/rules", { subject_type: a[0], subject: a[1], places: x[1].map(function (q) { var b = q.split("|"); return { type: b[0], id: b[1], rights: (draft[x[0]] || {})[q] || {} }; }) })
                .then(function () { saved[x[0]] = dup(draft[x[0]]); });
            });
          }, Promise.resolve()).then(function () {
            return rd.reduce(function (p, k) {
              return p.then(function () {
                var a = k.split("|"), r = rcount(k) ? rdraft[k] : null;
                return M.api("PUT", API + "/rows", { subject_type: a[0], subject: a[1], rule: r }).then(function () { if (r) rsaved[k] = dup(r); else { delete rsaved[k]; delete rdraft[k]; } });
              });
            }, Promise.resolve());
          });
        }).then(function () { M.toast("Saved. It counts for everyone within about half a minute.", "ok"); chk = null; draw(); }, function () { draw(); });
      });
      return el("div", { "class": "card la-save" }, [el("b", { text: said.charAt(0).toUpperCase() + said.slice(1) + " changed for " + Object.keys(names).map(subjName).join(", ") }), no, ok]);
    }
    function keepScroll(fn) {
      var tops = [].map.call(body.querySelectorAll(".la-list"), function (x) { return x.scrollTop; }); fn();
      [].forEach.call(body.querySelectorAll(".la-list"), function (x, i) { x.scrollTop = tops[i] || 0; });
    }
    function drawSet() {
      keepScroll(function () { M.clear(body); body.appendChild(el("div", { "class": "la-cols" }, [whoCol(), whereCol(), rightsCol()])); var s = saveBar(); if (s) body.appendChild(s); });
    }

    // ── ROWS THEY SEE (stores, products, a report's own column) ──
    function rkey(r) { return JSON.stringify([r && r.all, r && Object.keys(r.store || {}).sort().map(function (c) { return [c, r.store[c].slice().sort()]; }), r && Object.keys(r.product || {}).sort().map(function (c) { return [c, r.product[c].slice().sort()]; }),
      r && (r.grid || []).map(function (g) { return g.api + "|" + g.level + "|" + g.values.slice().sort().join("~"); }).sort(), r && r.other === "show"]); }
    function rdirty() { return Object.keys(Object.assign({}, rsaved, rdraft)).filter(function (k) { return (rcount(k) || rsaved[k]) && (!rcount(k) || rkey(rsaved[k]) !== rkey(rdraft[k])); }); }
    function rrule() { return rdraft[who] || (rdraft[who] = { store: {}, product: {}, grid: [], other: "block" }); }
    function loadRows() {
      M.clear(body).appendChild(el("div", { "class": "la-empty", html: '<span class="spin"></span> Reading the store and product master…' }));
      return M.get(API + "/rows").then(function (r) {
        RW = r; D.people = Object.assign({}, r.people, D.people); rsaved = {}; r.rules.forEach(function (x) { rsaved[sKey(x.subject_type, x.subject)] = Object.assign({ store: {}, product: {}, grid: [], other: "block" }, x.rule); }); rdraft = dup(rsaved);
      });
    }
    function rget(c) {   // the values picked for a column {m: store | product | grid, c, api}
      var r = rdraft[who]; if (!r) return [];
      if (c.m !== "grid") return (r[c.m] || {})[c.c] || [];
      return ((r.grid || []).filter(function (g) { return g.api === c.api && g.level === c.c; })[0] || { values: [] }).values;
    }
    function rset(c, v) {
      var r = rrule(); delete r.all;
      if (c.m !== "grid") { r[c.m] = r[c.m] || {}; if (v.length) r[c.m][c.c] = v; else delete r[c.m][c.c]; return; }
      r.grid = (r.grid || []).filter(function (g) { return !(g.api === c.api && g.level === c.c); }); if (v.length) r.grid.push({ api: c.api, level: c.c, values: v });
    }
    function sameCol(a, b) { return !!a && !!b && a.m === b.m && a.c === b.c && (a.api || "") === (b.api || ""); }
    function repTitle(api) { return (RW.reports.filter(function (x) { return x.api === api; })[0] || { title: api.split("/").pop().toUpperCase() }).title; }
    function fits(m, but) {   // how many stores / maj-cats the picked columns leave
      var M1 = RW.masters[m], r = (rdraft[who] || {})[m] || {}, cs = Object.keys(r).filter(function (c) { return c !== but; }).map(function (c) { return [M1.cols.indexOf(c), r[c]]; });
      return M1.rows.filter(function (x) { return cs.every(function (c) { return c[1].indexOf(x[c[0]]) >= 0; }); });
    }
    function saidRule(r) {
      if (r.all) return ["Every row"];
      var one = function (c, v) { return c + ": " + v.slice(0, 5).join(", ") + (v.length > 5 ? " +" + (v.length - 5) : ""); };
      return Object.keys(r.store || {}).map(function (c) { return one(c, r.store[c]); }).concat(Object.keys(r.product || {}).map(function (c) { return one(c, r.product[c]); }), (r.grid || []).map(function (g) { return repTitle(g.api) + " › " + one(g.level, g.values); }));
    }
    function colsCol() {
      var c = el("div", { "class": "card la-col" }, [el("h3", { text: "2. Column" }), el("div", { "class": "la-pad muted small", text: "Pick from several columns to narrow it down: a row must fit all of them." })]), list = el("div", { "class": "la-list" });
      function row(o, name, depth) {
        var n = who ? rget(o).length : 0, b = el("button", { type: "button", "class": "la-it" + (sameCol(rcol, o) ? " on" : ""), "aria-pressed": String(sameCol(rcol, o)), style: { paddingLeft: 14 + (depth || 0) * 16 + "px" } }, [el("span", { "class": "t", text: name }), n ? el("span", { "class": "chip ok", text: n + " picked" }) : null]);
        b.addEventListener("click", function () { rcol = o; drawRows(); }); list.appendChild(b);
      }
      ["store", "product"].forEach(function (m) {
        list.appendChild(el("div", { "class": "la-h", text: RW.masters[m].label }));
        var k = RW.masters[m].key; [k].concat(RW.masters[m].cols.filter(function (x) { return x !== k; })).forEach(function (x) { row({ m: m, c: x }, x); });
      });
      list.appendChild(el("div", { "class": "la-h", text: "A column of one report (e.g. GRID)" }));
      RW.reports.forEach(function (r) {
        var has = who && ((rdraft[who] || {}).grid || []).filter(function (g) { return g.api === r.api; }).length, isOpen = open["R|" + r.api];
        var b = el("button", { type: "button", "class": "la-it", "aria-expanded": String(!!isOpen) }, [el("span", { "class": "tw", text: isOpen ? "▾" : "▸" }), el("span", { "class": "t", text: r.title }), has ? el("span", { "class": "chip ok", text: String(has) }) : null]);
        b.addEventListener("click", function () {
          open["R|" + r.api] = !isOpen; drawRows();
          if (!isOpen && !LV[r.api]) M.get(r.api + "/meta").then(function (m) { LV[r.api] = m.levels; if (tab === "rows") drawRows(); }, function (e) { LV[r.api] = []; M.toast(e.message, "bad"); if (tab === "rows") drawRows(); });
        });
        list.appendChild(b);
        if (isOpen) { if (!LV[r.api]) list.appendChild(el("div", { "class": "la-empty", html: '<span class="spin"></span>' })); else LV[r.api].filter(function (l) { return l.col.charAt(0) !== "'"; }).forEach(function (l) { row({ m: "grid", c: l.key, api: r.api }, l.label || l.key, 2); }); }
      });
      c.appendChild(list); return c;
    }
    var vq = "", vseq = 0;
    function valsCol() {
      var c = el("div", { "class": "card la-col" }, el("h3", { text: "3. Values they see" }));
      if (!who) { c.appendChild(el("div", { "class": "la-empty", text: kind === "ROLE" ? "Pick a role on the left." : "Search for an employee on the left." })); return c; }
      var r = rdraft[who] || {}, n = rcount(who), sum = el("div", { "class": "la-pad" }, [el("b", { text: subjName(who) }), el("div", { "class": "small", text: n ? saidRule(r).join(" · ") : "No rule: " + (who.indexOf("USER|") === 0 ? "the rules of their roles count, else every row." : "every row.") })]);
      if (n && !r.all) {
        var t = []; if (Object.keys(r.store || {}).length) t.push(fits("store").length + " stores"); if (Object.keys(r.product || {}).length) t.push(fits("product").length + " maj-cats of the product master");
        if (t.length) sum.appendChild(el("div", { "class": "small la-y", text: "Leaves " + t.join(" and ") }));
      }
      c.appendChild(sum);
      var bar = el("div", { "class": "la-lv" });
      function btn(label, tip, fn, on) { var b = el("button", { type: "button", "class": "btn sm" + (on ? " on" : ""), text: label, title: tip }); if (on !== undefined) b.setAttribute("aria-pressed", String(!!on)); b.addEventListener("click", function () { fn(); drawRows(); }); bar.appendChild(b); }
      if (n) btn("Remove all", "No rule any more", function () { rdraft[who] = { store: {}, product: {}, grid: [], other: "block" }; });
      if (who.indexOf("USER|") === 0) btn("Every row", "This employee sees every row, whatever their roles say", function () { rdraft[who] = r.all ? { store: {}, product: {}, grid: [], other: "block" } : { all: true }; }, !!r.all);
      if (n && !r.all && (Object.keys(r.store || {}).length || Object.keys(r.product || {}).length)) btn("Open reports without store / product", "Company totals have no column to limit. Off: such reports are closed for them. On: they see them in full.", function () { rrule().other = r.other === "show" ? "block" : "show"; }, r.other === "show");
      if (bar.firstChild) c.appendChild(bar);
      if (r.all) return c;
      if (!rcol) { c.appendChild(el("div", { "class": "la-empty", text: "Pick a column in the middle, then tick its values." })); return c; }
      var inp = el("input", { type: "search", value: vq, placeholder: "Search values of " + rcol.c, "aria-label": "Search values" }), list = el("div", { "class": "la-list" }), tools = el("div", { "class": "la-lv" });
      c.appendChild(el("div", { "class": "la-pad" }, inp)); c.appendChild(tools); c.appendChild(list);
      var col = rcol, shown = [];
      function show(all) {   // [[value, what stands next to it]]
        var on = {}; rget(col).forEach(function (v) { on[v] = 1; });
        var q = vq.trim().toUpperCase(), have = {}; all.forEach(function (x) { have[x[0]] = 1; });
        Object.keys(on).forEach(function (v) { if (!have[v]) all.unshift([v, ""]); });
        var hit = all.filter(function (x) { return !q || (x[0] + " " + x[1]).toUpperCase().indexOf(q) >= 0; }), y = list.scrollTop;
        hit.sort(function (a, b) { return (on[b[0]] || 0) - (on[a[0]] || 0); }); shown = hit;
        M.clear(list); M.clear(tools);
        function tool(label, fn) { var b = el("button", { type: "button", "class": "btn sm", text: label }); b.addEventListener("click", function () { fn(); drawRows(); }); tools.appendChild(b); }
        if (hit.length && hit.length <= 2000) tool("Tick these " + hit.length, function () { hit.forEach(function (x) { on[x[0]] = 1; }); rset(col, Object.keys(on)); });
        if (Object.keys(on).length) tool("Untick all " + Object.keys(on).length, function () { rset(col, []); });
        if (q && !have[q] && col.m === "product" && col.c === "MAJ_CAT") tool("Add “" + q + "” (not in the master)", function () { on[q] = 1; rset(col, Object.keys(on)); vq = ""; });
        hit.slice(0, 600).forEach(function (x) {
          var i = el("input", { type: "checkbox" }); i.checked = !!on[x[0]];
          i.addEventListener("change", function () { if (i.checked) on[x[0]] = 1; else delete on[x[0]]; rset(col, Object.keys(on)); drawRows(); });
          list.appendChild(el("label", { "class": "la-it" }, [i, el("span", { "class": "t", text: x[0] }), x[1] ? el("span", { "class": "s", text: x[1] }) : null]));
        });
        if (hit.length > 600) list.appendChild(el("div", { "class": "la-empty", text: "600 of " + hit.length.toLocaleString("en-IN") + " shown - search for the others." }));
        if (!hit.length) list.appendChild(el("div", { "class": "la-empty", text: "No value matches." })); list.scrollTop = y;
      }
      function fromMaster() {
        var m = RW.masters[col.m], ix = m.cols.indexOf(col.c), nx = m.name && col.c === m.key ? m.cols.indexOf(m.name) : -1, by = {};
        fits(col.m, col.c).forEach(function (x) { var o = by[x[ix]] = by[x[ix]] || { n: 0, t: nx >= 0 ? x[nx] : "" }; o.n++; });
        return Object.keys(by).sort(function (a, b) { return a.localeCompare(b, undefined, { numeric: true }); }).map(function (v) { return [v, by[v].t || (col.c === m.key ? "" : by[v].n + (col.m === "store" ? " stores" : " maj-cats"))]; });
      }
      function paint() {
        if (col.m !== "grid") return show(fromMaster());
        var q = vq.trim(), k = col.api + "|" + col.c + "|" + q, my = ++vseq; if (VAL[k]) return show(VAL[k].slice());
        M.clear(list).appendChild(el("div", { "class": "la-empty", html: '<span class="spin"></span>' }));
        M.api("POST", col.api + "/values", { level: col.c, filters: {}, q: q || null }).then(function (r) {
          var seen = {}; VAL[k] = r.values.map(function (v) { var x = v.value; return x === null || x === "" ? "(blank)" : String(x).trim().replace(/\s+/g, " ").toUpperCase(); }).filter(function (v) { return !seen[v] && (seen[v] = 1); }).map(function (v) { return [v, ""]; });
          if (my === vseq && c.isConnected) show(VAL[k].slice());
        }, function (e) { if (my === vseq) M.clear(list).appendChild(el("div", { "class": "la-empty", text: e.message })); });
      }
      inp.addEventListener("input", M.debounce(function () { vq = inp.value; paint(); }, 250));
      paint(); return c;
    }
    function drawRows() {
      if (!RW) { loadRows().then(function () { if (ctx.alive() && tab === "rows") drawRows(); }, function (e) { M.clear(body).appendChild(el("div", { "class": "notice bad", text: e.message })); }); return; }
      keepScroll(function () { M.clear(body); body.appendChild(el("div", { "class": "la-cols" }, [whoCol(), colsCol(), valsCol()])); var s = saveBar(); if (s) body.appendChild(s); });
    }

    // ── CHECK A PERSON ──
    function cell(line, g) {
      var ks = g.rights.map(function (x) { return x.k; }), y = ks.filter(function (k) { return line[k].ok; });
      var t = g.rights.map(function (x) { return (line[x.k].ok ? "✓ " : "✗ ") + x.label; }).join("\n");
      return el("td", { "class": "c", title: t }, el("span", { "class": y.length === ks.length ? "la-y" : y.length ? "la-m" : "la-n", text: y.length === ks.length ? "Yes" : y.length ? y.length + " of " + ks.length : "No" }));
    }
    function lineOf(p) { var a = p.split("|"); return a[0] === "ALL" ? chk.all : a[0] === "FOLDER" ? chk.folders[a[1]] : chk.items[a[1]]; }
    function whyText(w) {
      if (w.at && w.at[0] === "ONLY") return "only the places given to " + (w.by === "USER" ? "the employee" : "the role " + subjName("ROLE|" + w.by)) + " are seen";
      if (w.by === "panel") return "manages this page";
      if (w.by === "v2pulse") return "their V2Pulse role does not have this right";
      if (w.by === "owner") return "owner of the folder";
      if (!w.by) return "no rule";
      return (w.by === "USER" ? "rule for the employee" : "rule for the role " + subjName("ROLE|" + w.by)) + " on “" + placeName(w.at.join("|")) + "”";
    }
    function runCheck(code) {
      return M.get(API + "/check?emp=" + encodeURIComponent(code)).then(function (r) { chk = r; chkAt = "ALL|"; drawCheck(); }, function (e) { M.toast(e.message, "bad"); });
    }
    function drawCheck() {
      M.clear(body);
      var c = el("div", { "class": "card la-col" }, el("h3", { text: "Check a person" }));
      finder(function (p) { runCheck(p.emp_code); }).forEach(function (x) { c.appendChild(x); });
      body.appendChild(c);
      if (dirty().length) body.appendChild(el("div", { "class": "notice warn", style: { marginTop: "12px" }, text: "Changes that are not saved yet are not counted here." }));
      if (!chk) return;
      c.appendChild(el("div", { "class": "la-pad" }, [el("b", { text: chk.name + " (" + chk.emp_code + ")" }), el("span", { "class": "muted", text: " · roles: " + chk.roles.map(function (r) { return subjName("ROLE|" + r); }).join(", ") + (chk.panel ? " · manages this page" : "") })]));
      c.appendChild(el("div", { "class": "la-pad" }, [el("b", { text: "Rows: " }), el("span", { text: chk.rows ? chk.rows : "every row" })]));
      var tb = el("tbody"), wrap = el("div", { "class": "la-wrap" }, el("table", { "class": "la-t" }, [el("thead", {}, el("tr", {}, [el("th", { text: "Folder / preset" })].concat(D.groups.map(function (g) { return el("th", { "class": "c", text: g.name }); })))), tb]));
      function row(p, name, depth, icon) {
        var line = lineOf(p); if (!line) return;
        var tr = el("tr", { "class": "p" }, [el("td", { style: { paddingLeft: 10 + depth * 16 + "px" } }, el("span", { style: { display: "inline-flex", gap: "6px", alignItems: "center" } }, [M.icon(icon, 14), el("span", { text: name })]))].concat(D.groups.map(function (g) { return cell(line, g); })));
        tr.addEventListener("click", function () { chkAt = chkAt === p ? "" : p; var y = wrap.scrollTop; paint(); wrap.scrollTop = y; });
        tb.appendChild(tr);
        if (chkAt === p) tb.appendChild(el("tr", {}, el("td", { colspan: String(D.groups.length + 1), style: { background: "var(--surface-2)" } }, el("div", { style: { display: "grid", gridTemplateColumns: "repeat(auto-fill,minmax(300px,1fr))", gap: "3px 16px" } }, KEYS.map(function (k) {
          return el("div", {}, [el("span", { "class": line[k].ok ? "la-y" : "la-n", text: line[k].ok ? "✓ " : "✗ " }), R[k].label, el("span", { "class": "muted small", text: " · " + whyText(line[k]) })]);
        })))));
      }
      function paint() {
        M.clear(tb); row("ALL|", "All of CENTRAL-REPORTS", 0, "folder");
        (function walk(pid, d) { (KID[pid] || []).forEach(function (f) { row("FOLDER|" + f.id, f.name, d, "folder"); walk(f.id, d + 1); (ITS[f.id] || []).forEach(function (i) { row("PRESET|" + i.id, i.name, d + 1, "star"); }); }); })("", 1);
      }
      paint(); c.appendChild(el("div", { "class": "la-pad muted small", text: "Click a line to see each right and which rule decides it." })); c.appendChild(wrap);
    }

    // ── ALL RULES ──
    function drawAll() {
      if (!RW) { loadRows().then(function () { if (ctx.alive() && tab === "all") drawAll(); }, function (e) { M.clear(body).appendChild(el("div", { "class": "notice bad", text: e.message })); }); return; }
      M.clear(body);
      var rk = Object.keys(rdraft).filter(rcount).sort(), ks = Object.keys(draft).filter(count).sort(function (a, b) { return a < b ? -1 : 1; }), c = el("div", { "class": "card la-col" });
      body.appendChild(c);
      if (!ks.length && !rk.length) c.appendChild(el("div", { "class": "la-empty", text: "No rule has been set. Everyone sees and opens everything, and only a folder's owner can change it." }));
      else {
        var tb = el("tbody");
        ks.forEach(function (k) {
          Object.keys(draft[k]).forEach(function (p) {
            var o = draft[k][p], l = levelOf(o), chips = l > 0 ? [badge(o)] : KEYS.filter(function (r) { return o[r] !== undefined; }).map(function (r) { return el("span", { "class": "chip " + (o[r] ? "ok" : "bad"), text: (o[r] ? "✓ " : "✗ ") + R[r].label }); });
            var tr = el("tr", { "class": "p", title: "Open this rule" }, [el("td", { text: k.indexOf("ROLE|") === 0 ? "Role" : "Employee" }), el("td", { text: subjName(k) }), el("td", { text: placePath(p) }), el("td", {}, el("div", { "class": "la-chips" }, chips))]);
            tr.addEventListener("click", function () { who = k; kind = k.split("|")[0]; place = p; chain(p).forEach(function (x) { open[x] = true; }); tab = "set"; draw(); });
            tb.appendChild(tr);
          });
        });
        rk.forEach(function (k) {
          var tr = el("tr", { "class": "p", title: "Open this rule" }, [el("td", { text: k.indexOf("ROLE|") === 0 ? "Role" : "Employee" }), el("td", { text: subjName(k) }), el("td", { text: "Rows they see" }), el("td", {}, el("div", { "class": "la-chips" }, saidRule(rdraft[k]).map(function (x) { return el("span", { "class": "chip", text: x }); })))]);
          tr.addEventListener("click", function () { who = k; kind = k.split("|")[0]; tab = "rows"; draw(); }); tb.appendChild(tr);
        });
        c.appendChild(el("div", { "class": "la-wrap" }, el("table", { "class": "la-t" }, [el("thead", {}, el("tr", {}, ["Type", "Who", "Where", "Rights"].map(function (h) { return el("th", { text: h }); }))), tb])));
      }
      var s = saveBar(); if (s) body.appendChild(s);
    }

    function draw() {
      M.clear(box);
      var t = el("div", { "class": "la-tabs", role: "tablist" });
      [["set", "Set rights"], ["rows", "Rows they see"], ["check", "Check a person"], ["all", "All rules"]].forEach(function (x) {
        var b = el("button", { type: "button", role: "tab", "aria-selected": String(tab === x[0]), text: x[1] });
        b.addEventListener("click", function () { tab = x[0]; draw(); }); t.appendChild(b);
      });
      box.appendChild(t);
      if (tab === "set") box.appendChild(el("div", { "class": "muted small", text: "A rule for an employee beats the rules of their roles. With several roles, one Allow is enough. Without any rule nothing changes: everyone opens everything, only a folder's owner changes it. Give someone a folder and they see only what is given." }));
      if (tab === "rows") box.appendChild(el("div", { "class": "muted small", text: "The stores, products or values a role or an employee sees. It counts in every report: rows, totals, filters and Excel. An employee's rule replaces those of their roles; several roles add up." }));
      box.appendChild(body); if (tab === "set") drawSet(); else if (tab === "rows") drawRows(); else if (tab === "check") drawCheck(); else drawAll();
    }
    function warn(e) { if (D && (dirty().length || rdirty().length)) { e.preventDefault(); e.returnValue = ""; } }
    window.addEventListener("beforeunload", warn); ctx.onLeave(function () { window.removeEventListener("beforeunload", warn); });
    box.appendChild(el("div", { "class": "la-empty", html: '<span class="spin"></span> Reading the rights…' }));
    return load();
  } });
})();
