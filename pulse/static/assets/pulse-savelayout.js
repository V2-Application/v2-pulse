/* 26-Nov-2026: SAVE MY DEFAULT LAYOUT - Inventory reports (dynamic reports whose category is "Inventory").
   Request: "Need option in inventory reports to save default layout".
   Adds two buttons at the end of the report's filter bar:
     "Save my layout"  - remembers, for the signed-in user, the filters picked (except the date - the report always opens on
                          the latest date), the open tab, and each table's layout (hidden columns, "Rows by" choice, folded
                          bands, period / metric switches). Saved on the V2Pulse server (/api/v1/mis/views/bi-<report id>,
                          per user), so it follows the user to any PC; a local copy makes it apply instantly.
     "Reset"           - forgets it and reopens the report as designed.
   Next time the user opens the report, the saved layout is applied automatically (a link that names a tab with ?page= wins).
   Loaded from index.html: <script defer src="/assets/pulse-savelayout.js?v=..."></script>
   To use on more reports: add the category to CATEGORIES or the report id to REPORT_IDS. */
(function () {
  "use strict";
  var CATEGORIES = [/^inventory$/i];
  var REPORT_IDS = [];
  var VIEW_NAME = "My default";
  var API = "/api/v1";
  var meta = {};          // report id -> {ok, vids, dateDims}
  var applied = {};       // route key -> true (applied once per visit)
  var lastPath = "";

  function rid() { var m = /^\/reports\/dynamic\/([^\/?#]+)/.exec(location.pathname); return m ? decodeURIComponent(m[1]) : ""; }
  function cookie(n) { var m = document.cookie.match(new RegExp("(?:^|; )" + n + "=([^;]*)")); return m ? decodeURIComponent(m[1]) : ""; }
  function req(method, url, body) {
    var h = { Accept: "application/json" };
    if (body !== undefined) h["Content-Type"] = "application/json";
    if (method !== "GET") h["X-CSRF-Token"] = cookie("pulse_csrf");
    return fetch(API + url, { method: method, headers: h, credentials: "same-origin", body: body === undefined ? undefined : JSON.stringify(body) })
      .then(function (r) { if (!r.ok) throw new Error(method + " " + url + " " + r.status); return r.json(); });
  }
  function lsGet(k) { try { return window.localStorage.getItem(k); } catch (e) { return null; } }
  function lsSet(k, v) { try { if (v === null) window.localStorage.removeItem(k); else window.localStorage.setItem(k, v); } catch (e) {} }
  function lsKeys() { var a = []; try { for (var i = 0; i < localStorage.length; i++) a.push(localStorage.key(i)); } catch (e) {} return a; }
  function cacheKey(id) { return "pulse.savedlayout." + id; }

  function loadMeta(id) {
    if (meta[id]) return meta[id].p;
    var m = meta[id] = {};
    m.p = req("GET", "/bi/reports/" + encodeURIComponent(id)).then(function (r) {
      var rep = r.data || r;
      m.ok = REPORT_IDS.indexOf(id) >= 0 || CATEGORIES.some(function (re) { return re.test(rep.category || ""); });
      m.vids = [];
      (rep.definition && rep.definition.pages || []).forEach(function (p) { (p.visuals || []).forEach(function (v) { if (v.id) m.vids.push(v.id); }); });
      if (!m.ok) return m;
      return req("GET", "/bi/datasets/" + encodeURIComponent(rep.dataset)).then(function (d) {
        var ds = d.data || d; m.dateDims = (ds.dimensions || []).filter(function (x) { return x.type === "date" || x.key === ds.snapshot_dim; }).map(function (x) { return x.key; });
        return m;
      });
    }).catch(function () { m.ok = false; return m; });
    return m.p;
  }

  // table layout keys kept by V2Pulse in this browser for this report
  function layoutKeys(id, m) {
    return lsKeys().filter(function (k) {
      if (k.indexOf("pulse.") !== 0 || k.indexOf("pulse.savedlayout.") === 0) return false;
      if (k.indexOf(id) >= 0) return true;                       // pulse.periods/kinds.<id>, pulse.tbl.<id>.<visual> (columns)
      if (k.indexOf("pulse.tree.") !== 0) return false;
      var rest = k.slice(11);
      return m.vids.some(function (v) { var i = rest.indexOf("." + v); return i >= 0 && (rest.length === i + 1 + v.length || rest.charAt(i + 1 + v.length) === "."); })
             && (rest.indexOf(id) >= 0 || rest.charAt(0) === ".");
    });
  }

  // ---- the report page's filter state (React state of the report view) ----
  function fiberOf(el) { for (var k in el) if (k.indexOf("__reactFiber$") === 0) return el[k]; return null; }
  function isObj(x) { return x !== null && typeof x === "object" && !Array.isArray(x); }
  function filterHook() {
    var bar = document.querySelector(".toolbar"); if (!bar) return null;
    for (var f = fiberOf(bar); f; f = f.return) {
      if (typeof f.type !== "function") continue;
      for (var h = f.memoizedState; h; h = h.next) {
        var s = [], x = h;
        for (var i = 0; i < 8 && x; i++, x = x.next) s.push(x);
        if (s.length === 8 && s.every(function (q) { return q.queue && typeof q.queue.dispatch === "function"; }) &&
            isObj(s[0].memoizedState) && Array.isArray(s[2].memoizedState) && typeof s[5].memoizedState === "boolean" && typeof s[7].memoizedState === "string")
          return h;
      }
    }
    return null;
  }
  function stripDates(f, m) { var o = {}; for (var k in f) if (m.dateDims.indexOf(k) < 0) o[k] = f[k]; return o; }

  function toast(t, bad) {
    var d = document.createElement("div");
    d.textContent = t;
    d.style.cssText = "position:fixed;right:18px;bottom:18px;z-index:99999;padding:8px 14px;border-radius:8px;font-size:13px;box-shadow:0 4px 14px rgba(0,0,0,.18);color:#fff;background:" + (bad ? "#b42318" : "#1f7a3a");
    document.body.appendChild(d); setTimeout(function () { d.remove(); }, 2600);
  }

  function save(id, m) {
    var h = filterHook(); if (!h) { toast("Could not read the filters - try again once the report has loaded.", true); return; }
    var page = Number(new URLSearchParams(location.search).get("page") || 0);
    var keys = {}; layoutKeys(id, m).forEach(function (k) { keys[k] = lsGet(k); });
    var state = { v: 1, filters: stripDates(h.memoizedState, m), page: page, keys: keys };
    req("POST", "/mis/views/bi-" + id, { name: VIEW_NAME, state: state, is_default: true }).then(function () {
      lsSet(cacheKey(id), JSON.stringify(state)); toast("Layout saved - the report will open like this for you.");
    }).catch(function (e) { toast("Could not save the layout (" + e.message + ").", true); });
  }

  function reset(id, m) {
    req("GET", "/mis/views/bi-" + id).then(function (r) {
      return Promise.all((r.data || []).map(function (v) { return req("DELETE", "/mis/views/bi-" + id + "/" + v.id); }));
    }).then(function () {
      lsSet(cacheKey(id), null); layoutKeys(id, m).forEach(function (k) { lsSet(k, null); });
      var u = new URL(location.href); u.searchParams.delete("page"); location.replace(u.toString());
    }).catch(function (e) { toast("Could not reset (" + e.message + ").", true); });
  }

  function applyKeys(st) { if (st && st.keys) for (var k in st.keys) lsSet(k, st.keys[k]); }

  function applyFilters(st, m, tries) {
    var h = filterHook();
    if (!h) { if (tries < 60) setTimeout(function () { applyFilters(st, m, tries + 1); }, 250); return; }
    var f = stripDates(st.filters || {}, m);
    if (Object.keys(f).length) h.queue.dispatch(function (cur) { var o = {}; for (var k in cur) o[k] = cur[k]; for (var j in f) o[j] = f[j]; return o; });
  }

  function apply(id, m, st, routeKey) {
    if (!st || applied[routeKey]) return;
    applied[routeKey] = true;
    applyKeys(st);
    var sp = new URLSearchParams(location.search);
    if (!sp.has("page") && st.page) {
      sp.set("page", String(st.page));
      history.replaceState(history.state, "", location.pathname + "?" + sp.toString() + location.hash);
      window.dispatchEvent(new PopStateEvent("popstate", { state: history.state }));
    }
    applyFilters(st, m, 0);
  }

  // ---- collapse the summary tiles (KPI cards): choice kept per report in pulse.tiles.<id>, part of the saved layout ----
  function tilesKey(id) { return "pulse.tiles." + id; }
  function isKpi(sec) {
    return /padding:\s*8px 12px/.test(sec.getAttribute("style") || "") && !sec.querySelector("table,svg,canvas") && (sec.textContent || "").length < 300;
  }
  function applyTiles(id) {
    var hide = lsGet(tilesKey(id)) === "hidden";
    var css = document.getElementById("v2sl-css");
    if (!css) { css = document.createElement("style"); css.id = "v2sl-css"; css.textContent = ".v2sl-hide{display:none!important}"; document.head.appendChild(css); }
    var main = document.querySelector(".toolbar"); main = main && main.parentElement; if (!main) return;
    [].forEach.call(main.querySelectorAll("section.card"), function (s) {
      var k = isKpi(s); var g = s.parentElement;
      var allKpi = g && [].every.call(g.children, function (c) { return c.tagName === "SECTION" && isKpi(c); });
      if (allKpi) g.classList.toggle("v2sl-hide", hide);
      else { if (g) g.classList.remove("v2sl-hide"); s.classList.toggle("v2sl-hide", hide && k); }
    });
    var b = document.querySelector(".v2sl .v2sl-tiles");
    if (b) { b.textContent = hide ? "▾ Show tiles" : "▴ Hide tiles"; }
  }

  function buttons(id, m) {
    var bar = document.querySelector(".toolbar"); if (!bar || bar.querySelector(".v2sl")) return;
    var w = document.createElement("span"); w.className = "v2sl"; w.style.cssText = "margin-left:auto;display:inline-flex;gap:6px";
    var b0 = document.createElement("button"); b0.type = "button"; b0.className = "btn btn-sm btn-ghost v2sl-tiles";
    b0.title = "Collapse or expand the summary tiles";
    b0.onclick = function () { lsSet(tilesKey(id), lsGet(tilesKey(id)) === "hidden" ? null : "hidden"); applyTiles(id); };
    w.appendChild(b0);
    var b1 = document.createElement("button"); b1.type = "button"; b1.className = "btn btn-sm btn-ghost"; b1.textContent = "★ Save my layout";
    b1.title = "Open this report with the current filters (except date), tab and column layout every time";
    b1.onclick = function () { save(id, m); };
    var b2 = document.createElement("button"); b2.type = "button"; b2.className = "btn btn-sm btn-ghost"; b2.textContent = "↺ Reset";
    b2.title = "Forget my saved layout and show the report as designed";
    b2.onclick = function () { if (confirm("Forget your saved layout for this report?")) reset(id, m); };
    w.appendChild(b1); w.appendChild(b2); bar.appendChild(w);
  }

  function tick() {
    var id = rid();
    if (location.pathname !== lastPath) { lastPath = location.pathname; applied = {}; }
    if (!id) return;
    loadMeta(id).then(function (m) {
      if (!m || !m.ok || rid() !== id) return;
      buttons(id, m);
      applyTiles(id);
      var routeKey = id;
      if (applied[routeKey] || m.fetching) return;
      var cached = null; try { cached = JSON.parse(lsGet(cacheKey(id)) || "null"); } catch (e) {}
      if (cached) apply(id, m, cached, routeKey);
      m.fetching = true;
      req("GET", "/mis/views/bi-" + id).then(function (r) {
        m.fetching = false;
        var v = (r.data || []).filter(function (x) { return x.name === VIEW_NAME; })[0];
        if (!v) { lsSet(cacheKey(id), null); return; }
        var fresh = JSON.stringify(v.state);
        if (!cached) {                       // first open on this PC: tables are already drawn, so reload once to lay them out
          lsSet(cacheKey(id), fresh);
          if (v.state.keys && Object.keys(v.state.keys).length && !sessionStorage.getItem("v2sl.reloaded." + id)) {
            sessionStorage.setItem("v2sl.reloaded." + id, "1"); location.reload(); return;
          }
          apply(id, m, v.state, routeKey);
        }
        else if (fresh !== JSON.stringify(cached)) lsSet(cacheKey(id), fresh);   // saved on another PC - used from the next open
      }).catch(function () { m.fetching = false; });
    });
  }

  // apply the local copy of table layouts before the report's tables mount
  (function early() { var id = rid(); if (!id) return; try { applyKeys(JSON.parse(lsGet(cacheKey(id)) || "null")); } catch (e) {} })();
  setInterval(tick, 400);
})();
