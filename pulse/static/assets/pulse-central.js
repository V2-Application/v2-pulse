/* 18-Nov-2026: CENTRAL-REPORTS in the V2 workspace's Report library (user: "central report shows in the V2 workspace where
   there are only view rights - can't add a folder, can't modify, only view presets"; "whatever is developed or changed in
   the MIS workspace's CENTRAL-REPORTS tab reflects live in the V2 workspace - view only"; "not embed type"; "why a separate
   tab - just put it in Reports").
   A "CENTRAL-REPORTS" chip in the Report library's chip row (right after Central, with its preset count). Picked
   (/reports?view=central-reports): the library's own header, tabs and chips stay; below them the CENTRAL-REPORTS folders
   (tree on the left, folder / preset cards on the right, breadcrumb, search) in the library's layout, read live from the
   MIS workspace's CENTRAL-REPORTS (GET /api/v1/mis/preset-lib/tree - folders are made and presets filed there). Nothing
   here changes anything. A preset opens on its own page (&open=<id>): a back button, its name / report / owner and the
   report itself, view only (the explorer with ?embed=1&ro=1&preset=: no MIS menu; columns, headings, filters, layout
   locked). Any other chip or tab goes back to the library. Loaded from index.html with ?v=. */
(function () {
  "use strict";
  var KEY = "central-reports", API = "/api/v1/mis/preset-lib/tree";
  var FOLDER = '<path d="M3 6a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z"></path>';
  var STAR = '<path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z"></path>';
  var MINI_STAR = '<path d="M12 10.5l1.1 2.2 2.4.4-1.7 1.7.4 2.4-2.2-1.1-2.2 1.1.4-2.4-1.7-1.7 2.4-.4z"></path>';
  function svg(p, sz, cls) { return '<svg class="' + (cls || "") + '" width="' + sz + '" height="' + sz + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + p + "</svg>"; }
  function qp() { return new URLSearchParams(location.search); }
  function onLib() { return location.pathname === "/reports"; }
  function on() { return onLib() && (qp().get("view") === KEY || pubOn()); }
  // 18-Dec-2026: an MIS preset PUBLISHED into a Static reports folder (modules/report_presets.py) opens at
  // /reports?view=preset&item=<id> - the same view-only page as a CENTRAL-REPORTS preset, its back button returns to
  // the folder it was opened from
  function pubOn() { return onLib() && qp().get("view") === "preset" && !!qp().get("item"); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function href(f, open) { var u = "/reports?view=" + KEY; if (f) u += "&f=" + encodeURIComponent(f); if (open) u += "&open=" + encodeURIComponent(open); return u; }
  function nav(u) { history.pushState({}, "", u); sched(); }

  function css() {
    if (document.getElementById("v2c-css")) return;
    var s = document.createElement("style"); s.id = "v2c-css";
    s.textContent = [
      // library mode: the library's own body (after the chip row) gives way to CENTRAL-REPORTS; open mode: the whole page
      "main.v2c-lib>*>*:not(.v2c-host){display:none!important}",
      // 18-Nov-2026 (user: "when clicking central report, open in full screen"): V2Pulse's menu and top bar hidden, the page
      // uses the whole window (Exit full screen / Esc brings them back; the choice is kept per browser)
      "html.v2c-full aside,html.v2c-full nav.fixed,html.v2c-full div:has(>main.v2c-on)>header,html.v2c-full div:has(>main.v2c-lib)>header,html.v2c-full div:has(>main.v2c-open)>header{display:none!important}",
      "html.v2c-full main.v2c-lib,html.v2c-full main.v2c-open{max-width:none!important;padding:10px 16px 16px!important}",
      "html.v2c-full .v2c-tree{top:10px;max-height:calc(100vh - 100px)}html.v2c-full .v2c-frame{height:calc(100vh - 120px)}",
      ".v2c-fs{display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:1px solid var(--border,#dde3ea);border-radius:8px;background:var(--surface,#fff);cursor:pointer;font:inherit;font-size:13px;color:inherit;white-space:nowrap}",
      ".v2c-fs:hover,.v2c-back:hover{border-color:#9db3ee}",
      // 20-Nov-2026: slim one-line headers; tree / cards / report fill the window (fit() sets the exact heights)
      ".v2c-head{flex-wrap:nowrap;gap:10px}.v2c-ttl{display:inline-flex;align-items:center;gap:8px;min-width:0}.v2c-ttl h1{font-size:16px!important;white-space:nowrap}",
      ".v2c-top{align-items:center!important;flex-wrap:nowrap!important;gap:10px!important}.v2c-top .v2c-crumbs{flex:1 1 auto;flex-wrap:nowrap;overflow:hidden;white-space:nowrap;font-size:13.5px}",
      ".v2c-top .v2c-crumbs b{font-size:15px}.v2c-info{font-size:12.5px;margin-left:10px;overflow:hidden;text-overflow:ellipsis}",
      ".v2c-top .v2c-back,.v2c-head .v2c-back{flex:none;white-space:nowrap;max-width:240px;overflow:hidden;text-overflow:ellipsis;display:inline-block;line-height:32px}.v2c-top .v2c-fs,.v2c-top .v2c-ro{flex:none}",
      ".v2c-host{gap:8px!important}.v2c-tree{overflow:hidden}.v2c-right{overflow:auto;min-height:0}",
      ".v2c-head{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.v2c-head .sp{flex:1}.v2c-head h1{margin:0;font-size:20px;font-weight:600;line-height:1.2}",
      "main.v2c-open>*>*:not(.v2c-host){display:none!important}",
      ".v2c-chip .v2c-fold{color:inherit;fill:none}",
      ".v2c-host{display:flex;flex-direction:column;gap:12px}",
      ".v2c-body{display:grid;grid-template-columns:280px minmax(0,1fr);gap:16px;align-items:start}",
      ".v2c-tree{padding:12px 8px}.v2c-tree h3{margin:0 8px 8px;font-size:15px;font-weight:600;display:flex;align-items:center;gap:8px}",
      ".v2c-ro{font-size:11.5px;padding:2px 8px;border-radius:10px;border:1px solid #e2c26b;background:#fff7e0;color:#7a5a00;white-space:nowrap;font-weight:500}",
      ".v2c-node{display:flex;align-items:center;gap:8px;width:100%;border:0;background:none;text-align:left;padding:6px 8px;border-radius:6px;cursor:pointer;font:inherit;font-size:14px;color:inherit}",
      ".v2c-node:hover{background:rgba(36,83,211,.06)}.v2c-node.on{background:rgba(36,83,211,.12);font-weight:600}",
      ".v2c-node .tw{width:12px;flex:none;text-align:center;font-size:10px;opacity:.6}",
      ".v2c-node span.nm{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}",
      ".v2c-fold{color:#d39a2c;fill:#f6cd62;flex:none}.v2c-star{color:#2453d3;flex:none}",
      ".v2c-bar{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px}",
      ".v2c-crumbs{display:flex;flex-wrap:wrap;align-items:center;gap:4px;font-size:14px;flex:1;min-width:0}",
      ".v2c-crumbs a{color:#2453d3;text-decoration:none;cursor:pointer}.v2c-crumbs a:hover{text-decoration:underline}.v2c-crumbs .sep{opacity:.5}",
      ".v2c-q{width:260px;max-width:100%;height:34px;padding:0 12px;border:1px solid var(--border,#dde3ea);border-radius:8px;background:var(--surface,#fff);color:inherit;font:inherit;font-size:13.5px}",
      ".v2c-grid{list-style:none;margin:0 0 16px;padding:0;display:grid;gap:8px;grid-template-columns:repeat(auto-fill,minmax(260px,1fr))}",
      ".v2c-grid li{display:flex;align-items:center;gap:8px;padding:8px}",
      ".v2c-grid li button{display:flex;align-items:center;gap:12px;flex:1;min-width:0;text-align:left;padding:4px;border:0;background:none;cursor:pointer;font:inherit;color:inherit}",
      ".v2c-grid .t{display:block;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}",
      ".v2c-grid .s{display:block;font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}",
      ".v2c-sec{font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:.04em;margin:4px 0 8px}",
      ".v2c-empty{padding:28px 12px;text-align:center}",
      ".v2c-top{display:flex;align-items:flex-start;gap:12px;flex-wrap:wrap}.v2c-top .sp{flex:1}",
      ".v2c-back{display:inline-flex;align-items:center;gap:6px;height:34px;padding:0 12px;border:1px solid var(--border,#dde3ea);border-radius:8px;background:var(--surface,#fff);cursor:pointer;font:inherit;font-size:13.5px;color:inherit}",
      ".v2c-frame{display:block;width:100%;border:1px solid var(--border,#dde3ea);border-radius:10px;background:var(--surface,#fff);height:calc(100vh - 190px);min-height:480px}",
      ".v2c-frame.v2c-full{position:fixed;inset:0;width:100vw!important;height:100vh!important;height:100dvh!important;min-height:0;z-index:9999;border-radius:0;border:0}",
      ".v2c-tabs{display:flex;align-items:center;gap:6px;margin:2px 0 2px;min-width:0}.v2c-scr{display:flex;gap:6px;flex:0 1 auto;min-width:0;overflow-x:auto;scrollbar-width:none;overscroll-behavior-x:contain}.v2c-scr::-webkit-scrollbar{display:none}.v2c-tab{flex:none;max-width:min(320px,70vw);overflow:hidden;text-overflow:ellipsis;height:30px;padding:0 14px;border:1px solid var(--border,#dde3ea);border-radius:16px;background:var(--surface,#fff);cursor:pointer;font:inherit;font-size:13px;color:inherit;white-space:nowrap}",
      ".v2c-tab:hover{border-color:#9db3ee}.v2c-tab.on{border-color:#2453d3;color:#2453d3;font-weight:600;box-shadow:inset 0 0 0 1px #2453d3}",
      ".v2c-subs{padding-left:14px;margin-top:4px}.v2c-subs .v2c-tab{height:26px;border-radius:6px;font-size:12.5px}",
      ".v2c-ar,.v2c-all{display:none;flex:none;height:28px;border:1px solid var(--border,#dde3ea);border-radius:14px;background:var(--surface,#fff);color:inherit;font:inherit;font-size:12.5px;cursor:pointer}.v2c-over .v2c-ar{display:block;width:28px;padding:0;font-size:16px;line-height:1}.v2c-ar:disabled{opacity:.35;cursor:default}.v2c-over .v2c-all{display:block;width:86px;padding:0 6px 0 10px}",
      ".v2c-note{padding:24px;border:1px dashed #e2c26b;border-radius:10px;background:#fff7e0;color:#7a5a00;text-align:center}",
      "html.v2c-lock:has(.v2c-frame.v2c-full),html.v2c-lock:has(.v2c-frame.v2c-full) body{overflow:hidden!important}",
      ".v2c-tree{position:sticky;top:72px;max-height:calc(100vh - 96px);display:flex;flex-direction:column;min-height:0}",
      ".v2c-tlist{overflow:auto;min-height:0;flex:1;margin:0 -4px;padding:0 4px}",
      ".v2c-tf{height:30px;margin:0 6px 8px;padding:0 10px;border:1px solid var(--border,#dde3ea);border-radius:7px;background:var(--surface,#fff);color:inherit;font:inherit;font-size:13px}",
      ".v2c-node{user-select:none}.v2c-node .cnt{margin-left:auto;font-size:11.5px;opacity:.6;padding-left:6px}.v2c-node .tw[data-tw]{cursor:pointer;border-radius:4px}.v2c-node .tw[data-tw]:hover{background:rgba(36,83,211,.15)}",
      ".v2c-tmore{font-size:12px;padding:6px 10px}",
      ".v2c-sum{display:flex;align-items:center;gap:8px;margin:0 0 8px;font-size:13px}.v2c-sum .sp{flex:1}",
      ".v2c-seg{display:inline-flex;border:1px solid var(--border,#dde3ea);border-radius:7px;overflow:hidden}.v2c-seg button{border:0;background:var(--surface,#fff);padding:4px 12px;cursor:pointer;font:inherit;font-size:12.5px;color:inherit}.v2c-seg button.on{background:rgba(36,83,211,.12);color:#2453d3;font-weight:600}",
      ".v2c-hint{font-size:12.5px;margin:-2px 0 8px}",
      ".v2c-tblw{padding:0;overflow:auto;margin-bottom:12px}.v2c-tbl{width:100%;border-collapse:collapse;font-size:13.5px}",
      ".v2c-tbl th{text-align:left;font-weight:600;font-size:12px;padding:8px 12px;border-bottom:1px solid var(--border,#dde3ea);white-space:nowrap}",
      ".v2c-tbl td{padding:7px 12px;border-bottom:1px solid var(--border,#eef1f5);cursor:pointer}.v2c-tbl tr:hover td{background:rgba(36,83,211,.05)}",
      ".v2c-tbl .nmc{display:inline-flex;align-items:center;gap:8px;font-weight:600}",
      "@media (max-width:860px){.v2c-body{grid-template-columns:minmax(0,1fr)}.v2c-tree{display:none}.v2c-q{width:100%}}"
    ].join("\n");
    document.head.appendChild(s);
  }

  // ── data (read only), re-read at most every 20 s; INDEXED once per read (18-Nov-2026, user: "a folder can hold 100 or
  // lots - think before develop"): children / presets per folder and each folder's preset total are worked out once, so a
  // library of thousands of folders and presets draws as fast as a small one ──
  var D = null, X = null, at = 0, loading = null, q = "", tq = "", more = 1;
  var PAGE = 120, HITS = 200;
  function load(force) {
    if (!force && D && Date.now() - at < 20000) return Promise.resolve(D);
    if (loading) return loading;
    loading = fetch(API, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (!r.ok) throw new Error(r.status === 403 ? "You do not have access to CENTRAL-REPORTS." : "CENTRAL-REPORTS could not be loaded (" + r.status + ").");
      return r.json();
    }).then(function (j) {
      D = { folders: j.folders || [], items: (j.items || []).filter(function (i) { return !i.missing; }) }; X = index(D); at = Date.now(); loading = null; sched(); return D;
    }, function (e) { loading = null; throw e; });
    return loading;
  }
  function cmp(a, b) { return String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: "base" }); }
  function index(d) {
    var by = {}, kid = {}, its = {}, item = {};
    d.folders.forEach(function (f) { by[f.id] = f; });
    d.folders.forEach(function (f) { var p = f.parent_id && by[f.parent_id] ? f.parent_id : ""; (kid[p] = kid[p] || []).push(f); });
    d.items.forEach(function (i) { item[i.id] = i; if (by[i.folder_id]) (its[i.folder_id] = its[i.folder_id] || []).push(i); });
    Object.keys(kid).forEach(function (k) { kid[k].sort(function (a, b) { return cmp(a.name, b.name); }); });
    Object.keys(its).forEach(function (k) { its[k].sort(function (a, b) { return cmp(a.name, b.name); }); });
    return { by: by, kid: kid, its: its, item: item, tot: {}, sub: {}, path: {} };
  }
  function F(id) { return (id && X.by[id]) || null; }
  function kids(id) { return X.kid[id || ""] || []; }
  function items(id) { return (id && X.its[id]) || []; }
  function path(id) {
    if (!id) return [];
    if (X.path[id]) return X.path[id];
    var o = [], f = F(id), n = 0; while (f && n++ < 40) { o.unshift(f); f = F(f.parent_id); }
    return (X.path[id] = o);
  }
  function where(id) { return path(id).map(function (f) { return f.name; }).join(" › ") || "CENTRAL-REPORTS"; }
  function count(id, d) {   // presets in the folder and everything under it (memo)
    if (X.tot[id] !== undefined) return X.tot[id];
    if ((d || 0) > 40) return 0;
    var n = items(id).length; kids(id).forEach(function (k) { n += count(k.id, (d || 0) + 1); });
    return (X.tot[id] = n);
  }
  function subs(id, d) {    // folders under it, all levels (memo)
    if (X.sub[id] !== undefined) return X.sub[id];
    if ((d || 0) > 40) return 0;
    var n = 0; kids(id).forEach(function (k) { n += 1 + subs(k.id, (d || 0) + 1); });
    return (X.sub[id] = n);
  }
  var OPEN = {}; try { OPEN = JSON.parse(localStorage.getItem("v2c.open") || "{}") || {}; } catch (e) { OPEN = {}; }
  function saveOpen() { try { localStorage.setItem("v2c.open", JSON.stringify(OPEN)); } catch (e) { /* private mode */ } }
  var FULL = true; try { FULL = localStorage.getItem("v2c.full") !== "0"; } catch (e) { /* ignore */ }
  function fsBtn() { return '<button type="button" class="v2c-fs" data-full="1" title="' + (FULL ? "Show the V2Pulse menu again (Esc)" : "Use the whole window") + '">' + (FULL ? "⤡ Exit full screen" : "⤢ Full screen") + "</button>"; }
  function applyFull() { document.documentElement.classList.toggle("v2c-full", !!(FULL && on())); }
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && on() && FULL && !document.querySelector(".pop,.modal-bg")) { FULL = false; try { localStorage.setItem("v2c.full", "0"); } catch (x) { /* ignore */ } applyFull(); var b = document.querySelector(".v2c-fs"); if (b) b.outerHTML = fsBtn(); } });
  var MODE = "cards"; try { MODE = localStorage.getItem("v2c.mode") === "list" ? "list" : "cards"; } catch (e) { /* ignore */ }

  // ── the chip, right after "Central"; picking it shows CENTRAL-REPORTS, any other chip / tab goes back ──
  var pressed = [];   // the library chips we showed as not picked while CENTRAL-REPORTS is (given back on leaving)
  function chips() {
    var main = document.querySelector("main");
    var any = main && main.querySelector("button.chip:not(.v2c-chip)");
    var row = any && any.parentElement;
    if (!onLib() || !row) return null;
    if (!row.classList.contains("v2c-chiprow")) {
      row.classList.add("v2c-chiprow");
      // leaving: another chip or a tab (Static / Dynamic / My reports) - drop our view first, the library handles the click
      main.addEventListener("click", function (e) {
        if (!on()) return;
        var b = e.target.closest && e.target.closest("button");
        if (!b || b.classList.contains("v2c-chip") || b.closest(".v2c-host")) return;
        if (b.classList.contains("chip") || (row.previousElementSibling && row.previousElementSibling.contains(b))) {
          history.replaceState({}, "", "/reports"); sched();
        }
      }, true);
    }
    var c = row.querySelector("button.v2c-chip");
    if (!c) {
      c = document.createElement("button"); c.type = "button"; c.className = "chip v2c-chip";
      c.title = "CENTRAL-REPORTS - the central reports kept by the MIS team (view only)";
      c.addEventListener("click", function () { q = ""; nav(href()); });
      var first = row.querySelector("button.chip:not(.v2c-chip)");
      row.insertBefore(c, first ? first.nextSibling : row.firstChild);
    }
    var n = D ? D.items.length : "", html = svg(FOLDER + MINI_STAR, 16, "v2c-fold") + "<span>CENTRAL-REPORTS</span>" + (n !== "" ? '<span class="tag">' + n + "</span>" : "");
    if (c.getAttribute("data-h") !== html) { c.innerHTML = html; c.setAttribute("data-h", html); }
    var mine = on() && !pubOn();
    if (c.getAttribute("aria-pressed") !== String(mine)) c.setAttribute("aria-pressed", String(mine));
    if (mine) {
      row.querySelectorAll('button.chip[aria-pressed="true"]:not(.v2c-chip)').forEach(function (b) { b.setAttribute("aria-pressed", "false"); pressed.push(b); });
    } else if (pressed.length) {
      pressed.splice(0).forEach(function (b) { if (b.isConnected) b.setAttribute("aria-pressed", "true"); });
    }
    if (!D && !loading) load(false).catch(function () { /* the chip shows no count */ });
    return row;
  }

  // ── the view ──
  var host = null, drawn = "";
  function page(row) {
    var main = document.querySelector("main");
    if (!main) return;
    host = main.querySelector(".v2c-host");
    var open = on() && (qp().get("open") || pubOn());
    if (!on() || !row) {
      main.classList.remove("v2c-lib", "v2c-open"); applyFull();
      if (host) host.remove();
      drawn = ""; return;
    }
    main.classList.toggle("v2c-lib", !open); main.classList.toggle("v2c-open", !!open); applyFull();
    if (!host) { host = document.createElement("div"); host.className = "v2c-host"; host.addEventListener("click", onClick); drawn = ""; }
    if (host.previousElementSibling !== row) row.parentNode.insertBefore(host, row.nextSibling);
    var key = location.search;
    if (drawn === key) return;
    drawn = key;
    if (pubOn()) { host.innerHTML = '<div class="muted" style="padding:20px">Opening the preset…</div>'; return pubLoad(key); }
    host.innerHTML = '<div class="muted" style="padding:20px">Loading CENTRAL-REPORTS…</div>';
    load(false).then(function () { if (drawn === key) draw(); }, function (e) { if (drawn === key) host.innerHTML = '<div class="v2c-note">' + esc(e.message) + "</div>"; });
  }
  function draw() {
    var p = qp(), open = p.get("open"), fid = p.get("f");
    if (open) { var it = X.item[open]; if (it) return drawOpen(it); }
    if (fid && !F(fid)) fid = null;
    path(fid).forEach(function (f) { OPEN[f.id] = 1; });
    host.innerHTML = '<div class="v2c-head"><button type="button" class="v2c-back" data-lib="1" title="Back to the Report library">‹ Report library</button>' +
      '<span class="v2c-ttl" title="The central reports, kept by the MIS team">' + svg(FOLDER + MINI_STAR, 18, "v2c-fold") + '<h1>CENTRAL-REPORTS</h1></span>' +
      '<span class="sp"></span><span class="v2c-ro">View only</span>' + fsBtn() + "</div>" +
      '<div class="v2c-body"><div class="card v2c-tree"><h3>CENTRAL-REPORTS <span class="v2c-ro" title="Kept by the MIS team in the MIS workspace">View only</span></h3>' +
      (D.folders.length > 12 ? '<input type="search" class="v2c-tf" placeholder="Filter folders…" aria-label="Filter folders" value="' + esc(tq) + '">' : "") +
      '<div class="v2c-tlist" role="tree"></div></div><div class="min-w-0">' +
      '<div class="v2c-bar"><div class="v2c-crumbs"><a data-f="">CENTRAL-REPORTS</a>' + path(fid).map(function (f) { return '<span class="sep">›</span>' + (f.id === fid ? "<b>" + esc(f.name) + "</b>" : '<a data-f="' + esc(f.id) + '">' + esc(f.name) + "</a>"); }).join("") + "</div>" +
      '<input type="search" class="v2c-q" placeholder="Search folders and presets" aria-label="Search CENTRAL-REPORTS" value="' + esc(q) + '"></div>' +
      '<div class="v2c-right"></div></div></div>';
    var t, s = host.querySelector(".v2c-q"), tf = host.querySelector(".v2c-tf");
    s.addEventListener("input", function () { clearTimeout(t); t = setTimeout(function () { q = s.value.trim(); more = 1; drawRight(); }, 200); });
    if (tf) tf.addEventListener("input", function () { clearTimeout(t); t = setTimeout(function () { tq = tf.value.trim(); drawTree(); }, 200); });
    drawTree(); drawRight(); requestAnimationFrame(fit); setTimeout(fit, 250);
  }
  function curF() { var f = qp().get("f"); return f && F(f) ? f : null; }
  // ── the tree: every level expands / collapses on its own (remembered); the folder in view stays open and in sight ──
  function drawTree() {
    var box = host.querySelector(".v2c-tlist"); if (!box) return;
    var fid = curF(), out = "", n = 0, LIMIT = 1500;
    function node(f, d, label) {
      var has = kids(f.id).length > 0, isOpen = !!OPEN[f.id], c = count(f.id);
      return '<div class="v2c-node' + (f.id === fid ? " on" : "") + '" role="treeitem" data-f="' + esc(f.id) + '" style="padding-left:' + (6 + d * 14) + 'px" title="' + esc(where(f.id)) + '">' +
        '<span class="tw"' + (has ? ' data-tw="' + esc(f.id) + '" title="' + (isOpen ? "Collapse" : "Expand") + '"' : "") + ">" + (has ? (isOpen ? "▾" : "▸") : "") + "</span>" +
        svg(FOLDER, 17, "v2c-fold") + '<span class="nm">' + esc(label || f.name) + '</span><span class="cnt">' + (c || "") + "</span></div>";
    }
    out += '<div class="v2c-node' + (fid ? "" : " on") + '" data-f=""><span class="tw"></span>' + svg(FOLDER, 17, "v2c-fold") + '<span class="nm">All folders</span><span class="cnt">' + (D.items.length || "") + "</span></div>";
    if (tq) {   // filtering: the matching folders, flat, with where they are
      var qq = tq.toLowerCase(), hits = D.folders.filter(function (f) { return f.name.toLowerCase().indexOf(qq) >= 0; }).sort(function (a, b) { return cmp(a.name, b.name); });
      hits.slice(0, 300).forEach(function (f) { out += node(f, 1, f.name + (f.parent_id ? "  ·  " + where(f.parent_id) : "")); });
      out += hits.length ? (hits.length > 300 ? '<div class="v2c-tmore muted">First 300 of ' + hits.length + " - type more to narrow</div>" : "") : '<div class="v2c-tmore muted">No folder matches.</div>';
    } else {
      (function walk(pid, d) {
        kids(pid).forEach(function (f) {
          if (n++ > LIMIT) return;
          out += node(f, d);
          if (OPEN[f.id] && kids(f.id).length) walk(f.id, d + 1);
        });
      })(null, 1);
      if (n > LIMIT) out += '<div class="v2c-tmore muted">Many folders open - collapse some or use Filter folders.</div>';
    }
    box.innerHTML = out;
    var on = box.querySelector(".v2c-node.on"); if (on && on.scrollIntoView) on.scrollIntoView({ block: "nearest" });
  }
  // ── the right side: the folder's folders + presets (or the search hits), Cards or List, 120 at a time ──
  function drawRight() {
    var box = host.querySelector(".v2c-right"); if (!box) return;
    var fid = curF(), rows = [], note = "";
    if (q) {
      var qq = q.toLowerCase(), fs = [], is = [];
      D.folders.forEach(function (f) { if ((f.name + " " + where(f.id)).toLowerCase().indexOf(qq) >= 0) fs.push(f); });
      D.items.forEach(function (i) { if ((i.name + " " + i.report + " " + where(i.folder_id)).toLowerCase().indexOf(qq) >= 0) is.push(i); });
      fs.sort(function (a, b) { return cmp(a.name, b.name); }); is.sort(function (a, b) { return cmp(a.name, b.name); });
      var all = fs.length + is.length;
      rows = fs.map(function (f) { return { f: f, w: 1 }; }).concat(is.map(function (i) { return { i: i, w: 1 }; }));
      if (all > HITS) { rows = rows.slice(0, HITS); note = "First " + HITS + " of " + all + " matches - type more to narrow the search."; }
      if (!all) { box.innerHTML = '<div class="card v2c-empty muted">Nothing in CENTRAL-REPORTS matches “' + esc(q) + "”.</div>"; return; }
    } else {
      rows = kids(fid).map(function (f) { return { f: f }; }).concat(items(fid).map(function (i) { return { i: i }; }));
      if (!rows.length) { box.innerHTML = '<div class="card v2c-empty muted">' + (fid ? "This folder is empty." : "Nothing has been filed in CENTRAL-REPORTS yet.") + "</div>"; return; }
    }
    var nf = rows.filter(function (x) { return x.f; }).length, np = rows.length - nf, shown = rows.slice(0, PAGE * more);
    var h = '<div class="v2c-sum"><span class="muted">' + (q ? "Matches: " : "") + nf + " folder" + (nf === 1 ? "" : "s") + " · " + np + " preset" + (np === 1 ? "" : "s") + "</span>" +
      '<span class="sp"></span><span class="v2c-seg"><button type="button" data-mode="cards" class="' + (MODE === "cards" ? "on" : "") + '">Cards</button><button type="button" data-mode="list" class="' + (MODE === "list" ? "on" : "") + '">List</button></span></div>';
    if (note) h += '<div class="v2c-hint muted">' + esc(note) + "</div>";
    if (MODE === "list") {
      h += '<div class="card v2c-tblw"><table class="v2c-tbl"><thead><tr><th>Name</th><th>Type</th><th>Contents / report</th>' + (q ? "<th>In folder</th>" : "") + "</tr></thead><tbody>" +
        shown.map(function (x) {
          if (x.f) return '<tr data-f="' + esc(x.f.id) + '"><td><span class="nmc">' + svg(FOLDER, 17, "v2c-fold") + esc(x.f.name) + '</span></td><td class="muted">Folder</td><td class="muted">' +
            subs(x.f.id) + " folder" + (subs(x.f.id) === 1 ? "" : "s") + " · " + count(x.f.id) + " preset" + (count(x.f.id) === 1 ? "" : "s") + "</td>" + (q ? '<td class="muted">' + esc(where(x.f.parent_id)) + "</td>" : "") + "</tr>";
          return '<tr data-open="' + esc(x.i.id) + '"><td><span class="nmc">' + svg(STAR, 16, "v2c-star") + esc(x.i.name) + '</span></td><td class="muted">Preset</td><td class="muted">' + esc(x.i.report) + "</td>" +
            (q ? '<td class="muted">' + esc(where(x.i.folder_id)) + "</td>" : "") + "</tr>";
        }).join("") + "</tbody></table></div>";
    } else {
      var fsC = shown.filter(function (x) { return x.f; }), isC = shown.filter(function (x) { return x.i; });
      if (fsC.length) h += '<ul class="v2c-grid">' + fsC.map(function (x) { return folderCard(x.f, x.w); }).join("") + "</ul>";
      if (isC.length) h += (fsC.length ? '<div class="v2c-sec muted">Presets</div>' : "") + '<ul class="v2c-grid">' + isC.map(function (x) { return presetCard(x.i, x.w ? where(x.i.folder_id) : ""); }).join("") + "</ul>";
    }
    if (rows.length > shown.length) h += '<div style="text-align:center;margin:6px 0 16px"><button type="button" class="v2c-back" data-more="1">Show more (' + (rows.length - shown.length) + " more)</button></div>";
    box.innerHTML = h;
  }
  function folderCard(f, w) {
    var nf = subs(f.id), np = count(f.id);
    return '<li class="card"><button type="button" data-f="' + esc(f.id) + '" title="' + esc(where(f.id)) + '">' + svg(FOLDER, 24, "v2c-fold") +
      '<span class="min-w-0"><span class="t">' + esc(f.name) + '</span><span class="s muted">' + (w ? "in " + esc(where(f.parent_id)) + " · " : "") + nf + " folder" + (nf === 1 ? "" : "s") + " · " + np + " preset" + (np === 1 ? "" : "s") + "</span></span></button></li>";
  }
  function presetCard(i, w) {
    return '<li class="card"><button type="button" data-open="' + esc(i.id) + '" title="Open “' + esc(i.name) + '” - ' + esc(i.report) + ' (view only)">' + svg(STAR, 22, "v2c-star") +
      '<span class="min-w-0"><span class="t">' + esc(i.name) + '</span><span class="s muted">' + esc(i.report) + ((i.tabs || []).length > 1 ? " · " + i.tabs.length + " tabs" : "") + (w ? " · in " + esc(w) : "") + "</span></span></button></li>";
  }
  // one click handler for the whole view (folders, presets, tree arrows, Cards / List, Show more)
  function onClick(e) {
    var t = e.target && e.target.closest ? e.target : null; if (!t) return;
    if (t.closest("[data-lib]")) { q = ""; nav("/reports"); return; }
    var ptab = t.closest("[data-pubtab]");
    if (ptab) { goTab(ptab.getAttribute("data-pubtab")); return; }
    var par = t.closest("[data-tabscr]");
    if (par) { var ps = par.parentNode.querySelector(".v2c-scr"); ps.scrollBy({ left: Number(par.getAttribute("data-tabscr")) * ps.clientWidth * 0.8, behavior: "smooth" }); return; }
    var pb = t.closest("[data-pubback]");
    if (pb) { location.assign(pb.getAttribute("data-pubback")); return; }
    var fb = t.closest("[data-full]");
    if (fb) { FULL = !FULL; try { localStorage.setItem("v2c.full", FULL ? "1" : "0"); } catch (x) { /* ignore */ } applyFull(); fb.outerHTML = fsBtn(); setTimeout(fit, 60); return; }
    var tw = t.closest("[data-tw]");
    if (tw) { e.stopPropagation(); var id = tw.getAttribute("data-tw"); if (OPEN[id]) delete OPEN[id]; else OPEN[id] = 1; saveOpen(); drawTree(); return; }
    var md = t.closest("[data-mode]");
    if (md) { MODE = md.getAttribute("data-mode"); try { localStorage.setItem("v2c.mode", MODE); } catch (x) { /* ignore */ } drawRight(); return; }
    if (t.closest("[data-more]")) { more++; drawRight(); return; }
    var op = t.closest("[data-open]");
    if (op) { var it = X.item[op.getAttribute("data-open")]; nav(href(it ? it.folder_id : null, op.getAttribute("data-open"))); return; }
    var fo = t.closest("[data-f]");
    if (fo) { q = ""; more = 1; nav(href(fo.getAttribute("data-f") || null)); }
  }


  // 20-Nov-2026 (user: "check screen size and use it accordingly"): the tree, the cards and an opened report end 16px above
  // the bottom of the window, whatever the screen, zoom or full-screen state
  function fit() {
    if (window.innerWidth <= 860) return;
    var H = window.innerHeight;
    document.querySelectorAll(".v2c-tree, .v2c-frame:not(.v2c-full)").forEach(function (el) {
      var top = el.getBoundingClientRect().top; if (top < 0 || top > H) return;
      var h = Math.max(320, Math.round(H - top - 16));
      if (el.classList.contains("v2c-tree")) { el.style.height = h + "px"; el.style.maxHeight = h + "px"; } else el.style.height = h + "px";
    });
    var r = document.querySelector(".v2c-right");
    if (r) { var t = r.getBoundingClientRect().top; if (t > 0 && t < H) r.style.maxHeight = Math.max(240, Math.round(H - t - 16)) + "px"; }
  }
  window.addEventListener("resize", function () { requestAnimationFrame(fit); });
  // ── an opened preset: its own page, the report view only ──
  var FRAME_OK = {};
  function drawOpen(it) {
    // 28-Dec-2026 (Nikhil): a preset with more presets as TABS (set in the MIS workspace) - the tab in view is &tab=<n>
    var tabs = it.tabs || [], base = it, ti = Math.max(0, Math.min(tabs.length - 1, parseInt(qp().get("tab") || "0", 10) || 0));
    if (tabs.length > 1) it = Object.assign({}, base, tabs[ti]);
    var fo = F(it.folder_id);
    var info = it.report + " · saved by " + (it.owner_name || it.owner) + (it.saved_at ? " · " + String(it.saved_at).slice(0, 16).replace("T", " ") : "");
    // 20-Nov-2026 (user: "do the same in V2 workspace CENTRAL-REPORTS"): ONE slim line - back, the folder path and the
    // preset (its report / owner / save time as the tooltip), View only, Full screen; the report gets the rest of the window
    host.innerHTML = '<div class="v2c-top"><button type="button" class="v2c-back" data-f="' + esc(it.folder_id) + '">‹ ' + esc(fo ? fo.name : "CENTRAL-REPORTS") + "</button>" +
      '<div class="v2c-crumbs" title="' + esc(info) + '"><a data-f="">CENTRAL-REPORTS</a>' + path(it.folder_id).map(function (f) { return '<span class="sep">›</span><a data-f="' + esc(f.id) + '">' + esc(f.name) + "</a>"; }).join("") +
      '<span class="sep">›</span><b>' + esc(base.name) + '</b><span class="v2c-info muted">' + esc(info) + "</span></div>" +
      '<span class="v2c-ro">View only</span>' + fsBtn() + "</div>" +
      pubTabs(base) + '<div class="v2c-slot muted">Opening the report…</div>';
    fitTabs();
    if (it.missing) { host.querySelector(".v2c-slot").outerHTML = '<div class="v2c-note">This preset is no longer saved - its owner may have renamed or deleted it.</div>'; return; }
    if (!it.page) { host.querySelector(".v2c-slot").outerHTML = '<div class="v2c-note">This preset\'s report is not available.</div>'; return; }
    var u = new URL(it.page, location.origin);
    u.searchParams.set("embed", "1"); u.searchParams.set("ro", "1"); u.searchParams.set("preset", "@" + it.owner + ":" + it.name);
    var src = u.pathname + u.search, key = u.pathname, id = base.id, slot = host.querySelector(".v2c-slot");
    function put() {
      if (!slot.isConnected || qp().get("open") !== id) return;
      if (FRAME_OK[key] === "y") {
        var f = document.createElement("iframe"); f.className = "v2c-frame"; f.title = it.name; f.src = src; slot.replaceWith(f); requestAnimationFrame(fit);
      } else slot.outerHTML = '<div class="v2c-note">The report opens here once the V2Pulse server has restarted with today\'s update (update.bat).</div>';
    }
    if (FRAME_OK[key]) { put(); return; }
    fetch(key, { method: "HEAD", credentials: "same-origin" }).then(function (r) {
      FRAME_OK[key] = /sameorigin/i.test(r.headers.get("x-frame-options") || "") ? "y" : "n"; put();
    }, function () { FRAME_OK[key] = "n"; put(); });
  }

  // ── 18-Dec-2026: a preset PUBLISHED into a Static reports folder (no MIS access needed - read from the library) ──
  function pubLoad(key) {
    var id = qp().get("item");
    fetch("/api/v1/report-presets/item/" + encodeURIComponent(id), { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (!r.ok) return r.json().catch(function () { return {}; }).then(function (j) { throw new Error((j && (j.detail || (j.error && j.error.message))) || "This preset could not be opened (" + r.status + ")."); });
      return r.json();
    }).then(function (it) { if (drawn === key) drawPub(it); }, function (e) {
      if (drawn !== key) return;
      host.innerHTML = '<div class="v2c-top"><button type="button" class="v2c-back" data-lib="1">‹ Report library</button></div><div class="v2c-note">' + esc(e.message) + "</div>";
    });
  }
  function goTab(n) { var u = new URL(location.href); u.searchParams.set("tab", n); history.replaceState({}, "", u.pathname + u.search); drawn = ""; sched(); }
  // 28-Dec-2026 (Nikhil: "do not set limit, just adjust the UI responsive"): each row of tabs stays one line at any width;
  // when they do not fit it scrolls (arrows, wheel, swipe) and a list of all of them shows at its end
  var tabsAt = {};
  function fitTabs() {
    host.querySelectorAll(".v2c-tabs").forEach(function (r, n) {
      var sc = r.querySelector(".v2c-scr"), all = r.querySelector(".v2c-all"), ar = r.querySelectorAll(".v2c-ar"), k = r.classList.contains("v2c-subs") ? "sub" : "main";
      function mark() {
        r.classList.toggle("v2c-over", sc.scrollWidth > r.clientWidth - parseFloat(getComputedStyle(r).paddingLeft) + 1);
        ar[0].disabled = sc.scrollLeft < 2; ar[1].disabled = sc.scrollLeft + sc.clientWidth > sc.scrollWidth - 2;
      }
      function show() {   // the tab in view is never scrolled out of sight
        var on = sc.querySelector(".on"); if (!on) return;
        var a = on.getBoundingClientRect(), b = sc.getBoundingClientRect();
        if (a.left < b.left || a.right > b.right) sc.scrollLeft += a.left - b.left - (b.width - a.width) / 2;
      }
      var at = tabsAt[k] || 0; mark(); sc.scrollLeft = at; show(); mark();
      sc.addEventListener("scroll", function () { tabsAt[k] = sc.scrollLeft; mark(); });
      sc.addEventListener("wheel", function (e) {
        if (!r.classList.contains("v2c-over") || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
        e.preventDefault(); sc.scrollLeft += e.deltaY;
      }, { passive: false });
      all.addEventListener("change", function () { var v = all.value; all.value = ""; if (v) goTab(v); });
      if (window.ResizeObserver) new ResizeObserver(function () { if (r.isConnected) { mark(); show(); } }).observe(r);
    });
  }
  function pubTabs(it) {
    var tabs = it.tabs || [];
    if (tabs.length < 2) return "";
    var ti = Math.max(0, Math.min(tabs.length - 1, parseInt(qp().get("tab") || "0", 10) || 0));
    // 28-Dec-2026 (Nikhil: "readable tabs and sub tabs"): main tabs in one row, the sub tabs of the one in view below it
    var g = []; tabs.forEach(function (t, i) { if (t.sub && g.length) g[g.length - 1].push(i); else g.push([i]); });
    var cur = g.filter(function (x) { return x.indexOf(ti) >= 0; })[0];
    function btn(i, on) {
      var t = tabs[i];
      return '<button type="button" role="tab" class="v2c-tab' + (on ? " on" : "") + '" aria-selected="' + on + '" data-pubtab="' + i + '" title="' + esc(t.name + " · " + t.report + (t.missing ? " · no longer saved" : "")) + '">' + esc(t.label || t.name) + "</button>";
    }
    function line(cls, label, l) {   // l: [[place in the list, in view], ...]
      var low = label.toLowerCase();
      return '<div class="v2c-tabs' + cls + '"><button type="button" class="v2c-ar" data-tabscr="-1" title="Earlier ' + low + '" aria-label="Earlier ' + low + '">‹</button>' +
        '<div class="v2c-scr" role="tablist" aria-label="' + label + '">' + l.map(function (x) { return btn(x[0], x[1]); }).join("") + "</div>" +
        '<button type="button" class="v2c-ar" data-tabscr="1" title="More ' + low + '" aria-label="More ' + low + '">›</button>' +
        '<select class="v2c-all" title="Go to a tab" aria-label="All ' + low + '"><option value="">All ' + l.length + "</option>" +
        l.map(function (x) { return '<option value="' + x[0] + '">' + (x[1] ? "✓ " : "") + esc(tabs[x[0]].label || tabs[x[0]].name) + "</option>"; }).join("") + "</select></div>";
    }
    return (g.length > 1 ? line("", "Tabs", g.map(function (x) { return [x[0], x === cur]; })) : "") +
      (cur.length > 1 ? line(" v2c-subs", "Sub tabs", cur.map(function (i) { return [i, i === ti]; })) : "");
  }
  function drawPub(it) {
    var back = "/reports?tree=" + encodeURIComponent(it.tree) + "&folder=" + encodeURIComponent(it.folder_id);
    var info = it.report + " · saved by " + (it.owner_name || it.owner) + (it.saved_at ? " · " + String(it.saved_at).slice(0, 16).replace("T", " ") : "");
    var crumbs = it.crumbs || [];
    host.innerHTML = '<div class="v2c-top"><button type="button" class="v2c-back" data-pubback="' + esc(back) + '">‹ ' + esc(crumbs[crumbs.length - 1] || "Report library") + "</button>" +
      '<div class="v2c-crumbs" title="' + esc(info) + '">' + crumbs.map(function (c, i) { return (i ? '<span class="sep">›</span>' : "") + esc(c); }).join("") +
      '<span class="sep">›</span><b>' + esc(it.title || it.name) + '</b><span class="v2c-info muted">' + esc(info) + "</span></div>" +
      '<span class="v2c-ro" title="Kept by the MIS team in the MIS workspace">View only</span>' + fsBtn() + "</div>" +
      pubTabs(it) + '<div class="v2c-slot muted">Opening the report…</div>';
    fitTabs();
    // 18-Dec-2026 (Nikhil): a published report with more presets shows them as TABS (PR-PO | TRF IN | PURCHASE ...);
    // the tab in view is kept in the address (&tab=<n>), so Back / refresh stay on it
    var tabs = it.tabs || [], ti = Math.max(0, Math.min(tabs.length - 1, parseInt(qp().get("tab") || "0", 10) || 0));
    if (tabs.length > 1) it = Object.assign({}, it, tabs[ti], { title: it.title, crumbs: it.crumbs, tree: it.tree, folder_id: it.folder_id });
    var slot = host.querySelector(".v2c-slot");
    if (it.missing) { slot.outerHTML = '<div class="v2c-note">This preset is no longer saved - its owner may have renamed or deleted it. Ask the MIS team to publish it again.</div>'; return; }
    if (!it.page) { slot.outerHTML = '<div class="v2c-note">This preset\'s report is not available.</div>'; return; }
    var u = new URL(it.page, location.origin);
    u.searchParams.set("embed", "1"); u.searchParams.set("ro", "1"); u.searchParams.set("preset", "@" + it.owner + ":" + it.name);
    var f = document.createElement("iframe"); f.className = "v2c-frame"; f.title = it.title || it.name; f.src = u.pathname + u.search;
    slot.replaceWith(f); requestAnimationFrame(fit);
  }

  // Full screen inside the report (the explorer's Full screen button posts {type: "sx-full", on})
  window.addEventListener("message", function (e) {
    if (e.origin !== location.origin || !e.data || e.data.type !== "sx-full") return;
    var f = document.querySelector("iframe.v2c-frame");
    // !important above: fit() writes the frame's height on it, which kept full screen short (29-Dec-2026, Nikhil)
    if (f && e.source === f.contentWindow) { f.classList.toggle("v2c-full", !!e.data.on); document.documentElement.classList.toggle("v2c-lock", !!e.data.on); if (!e.data.on) requestAnimationFrame(fit); }
  });

  var busy = false;
  function run() {
    busy = false; css();
    var old = document.querySelector("a.v2c-link"); if (old) old.remove();   // 18-Nov-2026: no separate menu item - it lives in Reports
    var row = chips(); page(row);
  }
  function sched() { if (!busy) { busy = true; requestAnimationFrame(run); } }
  ["pushState", "replaceState"].forEach(function (k) {
    var o = history[k];
    history[k] = function () { var r = o.apply(this, arguments); sched(); return r; };
  });
  window.addEventListener("popstate", sched);
  new MutationObserver(sched).observe(document.documentElement, { childList: true, subtree: true });
  sched();
})();
