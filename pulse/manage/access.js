// Access console (/manage/access). 23-Nov-2026 redesign (user: "UI is very disturbed - think like a professional designer,
// enterprise solution"): app shell with tabs Users | Sessions | Bulk access; users as master-detail (list + profile with
// Roles / Store scope / Sign-ins / Effective access); in-page confirm dialog and toasts instead of browser pop-ups.
// Uses only the admin API (/api/v1/admin/...), so the server keeps enforcing admin.users.view / admin.users.manage, the
// PORTAL_ADMIN guard, "only give permissions you hold" (bulk) and the action log. Controls the viewer cannot use are hidden.
// Session cookie + double-submit CSRF token (pulse_csrf cookie -> X-CSRF-Token).
(function () {
  "use strict";
  var A = "/api/v1/admin";
  var ME = null, CAN_MANAGE = false, ROLES = [], ROLE_BY = {}, CUR = null, LIST = [], SUB = "roles";

  // ------------------------------------------------------------ helpers
  function $(id) { return document.getElementById(id); }
  function csrf() { var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/); return m ? decodeURIComponent(m[1]) : ""; }
  function api(method, url, body) {
    var o = { method: method, credentials: "same-origin", headers: { "Accept": "application/json" } };
    if (method !== "GET") o.headers["X-CSRF-Token"] = csrf();
    if (body !== undefined) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(body); }
    return fetch(url, o).then(function (r) {
      return r.text().then(function (t) { var d = null; try { d = t ? JSON.parse(t) : null; } catch (e) { d = null; } return { status: r.status, ok: r.ok, data: d }; });
    }, function () { return { status: 0, ok: false, data: null }; });
  }
  function errText(res) {
    var d = res.data || {};
    if (Array.isArray(d.detail)) return d.detail.map(function (x) { return (x.loc || []).slice(-1)[0] + ": " + x.msg; }).join("; ");
    if (d.detail || d.title) return d.detail || d.title;
    if (res.status === 0) return "Could not reach V2Pulse.";
    return "Failed (error " + res.status + ").";
  }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function badge(text, cls) { return el("span", "b" + (cls ? " " + cls : ""), text); }
  var ICON = {
    check: '<path d="M20 6L9 17l-5-5"/>', x: '<path d="M18 6L6 18M6 6l12 12"/>', alert: '<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>',
    out: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"/>',
    app: '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M3 8h18"/>', browser: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
    inbox: '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.5 5h13l3.5 7v6a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-6z"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 8h.01M11 12h1v4h1"/>'
  };
  function icon(n) { var s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "i"); s.innerHTML = ICON[n] || ""; return s; }
  function initials(name) { return String(name || "?").split(/\s+/).filter(Boolean).slice(0, 2).map(function (w) { return w[0]; }).join("").toUpperCase(); }
  var PAL = ["#4f46e5", "#0891b2", "#059669", "#d97706", "#dc2626", "#7c3aed", "#2563eb", "#db2777", "#0d9488", "#65a30d"];
  function avColor(k) { var h = 0; String(k || "").split("").forEach(function (c) { h = (h * 31 + c.charCodeAt(0)) >>> 0; }); return PAL[h % PAL.length]; }
  function avatar(cls, name, key) { var a = el("div", cls, initials(name)); a.style.background = avColor(key || name); return a; }
  function day(v) { if (!v) return "—"; var d = new Date(v); return isNaN(d) ? String(v).slice(0, 10) : d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }); }
  function when(v) { if (!v) return "—"; var d = new Date(v); return isNaN(d) ? String(v) : d.toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }); }
  function ago(v) {
    if (!v) return "—"; var s = (Date.now() - new Date(v).getTime()) / 1000; if (isNaN(s)) return "—";
    if (s < 90) return "just now"; if (s < 3600) return Math.round(s / 60) + " min ago"; if (s < 86400) return Math.round(s / 3600) + " h ago";
    if (s < 86400 * 30) return Math.round(s / 86400) + " d ago"; return day(v);
  }
  function endOfDay(v) { return v ? v + "T23:59:59+05:30" : null; }
  function device(ua) {
    ua = ua || "";
    var os = /Android/.test(ua) ? "Android" : /iPhone/.test(ua) ? "iPhone" : /iPad/.test(ua) ? "iPad" : /Windows/.test(ua) ? "Windows" :
      /Mac OS X/.test(ua) ? "Mac" : /Linux/.test(ua) ? "Linux" : "";
    var br = /Edg\//.test(ua) ? "Edge" : /OPR\//.test(ua) ? "Opera" : /Firefox|FxiOS/.test(ua) ? "Firefox" : /CriOS|Chrome\//.test(ua) ? "Chrome" :
      /Safari\//.test(ua) ? "Safari" : (ua ? ua.slice(0, 30) : "Unknown");
    return br + (os ? " on " + os : "");
  }
  var CHN = { app: "App", browser: "Browser" };
  function chBadge(c) { var b = badge(CHN[c] || c, c === "app" ? "app" : "browser"); b.insertBefore(icon(c === "app" ? "app" : "browser"), b.firstChild); b.firstChild.style.width = b.firstChild.style.height = "12px"; return b; }
  function debounce(fn, ms) { var t; return function () { var a = arguments, s = this; clearTimeout(t); t = setTimeout(function () { fn.apply(s, a); }, ms); }; }
  function emptyRow(tb, cols, title, text) {
    var tr = el("tr"), td = el("td"); td.colSpan = cols; var e = el("div", "empty"); e.appendChild(icon("inbox"));
    e.appendChild(el("b", null, title)); if (text) e.appendChild(document.createTextNode(text)); td.appendChild(e); tr.appendChild(td); tb.appendChild(tr);
  }
  function busy(btn, on) { if (!btn) return; btn.disabled = !!on; }

  // toasts
  function toast(text, ok) {
    var t = el("div", "toast " + (ok === false ? "bad" : "ok")); t.appendChild(icon(ok === false ? "alert" : "check")); t.appendChild(el("div", null, text));
    $("toasts").appendChild(t); setTimeout(function () { t.style.transition = "opacity .3s"; t.style.opacity = "0"; setTimeout(function () { t.remove(); }, 320); }, ok === false ? 7000 : 4200);
  }
  // confirm dialog -> Promise<boolean>
  function ask(opts) {
    return new Promise(function (resolve) {
      var scrim = el("div", "scrim"), d = el("div", "dlg"); d.setAttribute("role", "dialog"); d.setAttribute("aria-modal", "true");
      var h = el("div", "dh" + (opts.danger ? "" : " info")); var ic = el("div", "ic"); ic.appendChild(icon(opts.danger ? "alert" : "info")); h.appendChild(ic);
      var tx = el("div"); tx.appendChild(el("h3", null, opts.title)); tx.appendChild(el("p", null, opts.text)); h.appendChild(tx); d.appendChild(h);
      var f = el("div", "df"), no = el("button", "btn", "Cancel"), yes = el("button", "btn " + (opts.danger ? "danger" : "primary"), opts.ok || "Confirm");
      f.appendChild(no); f.appendChild(yes); d.appendChild(f); scrim.appendChild(d); document.body.appendChild(scrim);
      function done(v) { document.removeEventListener("keydown", key); scrim.remove(); resolve(v); }
      function key(e) { if (e.key === "Escape") done(false); }
      no.addEventListener("click", function () { done(false); }); yes.addEventListener("click", function () { done(true); });
      scrim.addEventListener("click", function (e) { if (e.target === scrim) done(false); });
      document.addEventListener("keydown", key); yes.focus();
    });
  }

  // ------------------------------------------------------------ tabs
  function showTab(name, push) {
    if (name === "bulk" && !CAN_MANAGE) name = "users";
    document.querySelectorAll(".tabs .tab[data-tab]").forEach(function (t) { t.setAttribute("aria-selected", t.getAttribute("data-tab") === name ? "true" : "false"); });
    document.querySelectorAll("[data-view]").forEach(function (v) { v.hidden = v.getAttribute("data-view") !== name; });
    if (push !== false) try { history.replaceState(null, "", "#" + name + (name === "users" && CUR ? "/" + CUR.id : "")); } catch (e) { /* file */ }
    if (name === "sessions") who();
  }
  function showSub(name) {
    SUB = name;
    document.querySelectorAll(".stabs .tab").forEach(function (t) { t.setAttribute("aria-selected", t.getAttribute("data-sub") === name ? "true" : "false"); });
    document.querySelectorAll("[data-pane]").forEach(function (p) { p.hidden = p.getAttribute("data-pane") !== name; });
  }

  function fillRoleSelect(sel) {
    sel.innerHTML = ""; var o = el("option", null, "Choose a role…"); o.value = ""; sel.appendChild(o);
    ROLES.forEach(function (r) { var x = el("option", null, r.code + " — " + (r.name || "") + (r.user_count != null ? "  (" + r.user_count + " users)" : "")); x.value = r.code; sel.appendChild(x); });
  }

  // ------------------------------------------------------------ start
  function start() {
    api("GET", "/api/v1/me").then(function (res) {
      var g = $("gate");
      if (res.status === 401) { g.className = "notice bad"; g.innerHTML = 'You are not signed in. <a href="/">Sign in to V2Pulse</a>, then reload this page.'; return; }
      if (!res.ok) { g.className = "notice bad"; g.textContent = errText(res); return; }
      ME = res.data;
      var perms = ME.permissions || [], canView = perms.indexOf("admin.users.view") >= 0;
      CAN_MANAGE = perms.indexOf("admin.users.manage") >= 0;
      var isPA = (ME.roles || []).indexOf("PORTAL_ADMIN") >= 0;
      var w = $("who"); w.innerHTML = "";
      w.appendChild(avatar("av", ME.user.display_name, ME.user.emp_code));
      var nm = el("div", "nm"); nm.appendChild(el("b", null, ME.user.display_name)); nm.appendChild(el("span", null, ME.user.emp_code + (ME.user.designation ? " · " + ME.user.designation : ""))); w.appendChild(nm);
      var c = $("mychips"); c.innerHTML = "";
      c.appendChild(badge(canView ? "Can view users" : "Cannot view users", canView ? "ok dot" : "bad dot"));
      c.appendChild(badge(CAN_MANAGE ? "Can change access" : "View only", CAN_MANAGE ? "ok dot" : "warn dot"));
      if (isPA) c.appendChild(badge("Portal administrator", "brand dot"));
      if (!canView) {
        g.className = "notice bad";
        g.textContent = "This console needs the admin.users.view permission (and admin.users.manage to make changes). Ask a portal administrator for the PORTAL_ADMIN or IT_ADMIN role.";
        return;
      }
      $("gate").hidden = true; $("app").hidden = false;
      $("tab-bulk").hidden = !CAN_MANAGE; $("wall").hidden = !CAN_MANAGE;
      $("rform").hidden = !CAN_MANAGE; $("sform").hidden = !CAN_MANAGE;
      api("GET", A + "/roles").then(function (r) {
        ROLES = (r.ok && r.data && r.data.data) || []; ROLE_BY = {}; ROLES.forEach(function (x) { ROLE_BY[x.code] = x; });
        fillRoleSelect($("arole")); fillRoleSelect($("brole")); if (CUR) renderUser(CUR);
      });
      api("GET", A + "/permissions").then(function (r) {
        var dl = $("allperms"); dl.innerHTML = "";
        ((r.ok && r.data && r.data.data) || []).forEach(function (p) { var o = el("option"); o.value = p.code; o.label = p.description || ""; dl.appendChild(o); });
      });
      sessionCount();
      search();
      var h = (location.hash || "").replace(/^#/, "").split("/");
      if (h[0] === "users" && h[1]) loadUser(h[1]);
      showTab(["users", "sessions", "bulk"].indexOf(h[0]) >= 0 ? h[0] : "users", false);
      $("q").focus();
    });
  }

  // ------------------------------------------------------------ users list
  function search() {
    var q = $("q").value.trim();
    var ul = $("ulist"); ul.innerHTML = "";
    for (var i = 0; i < 6; i++) { var s = el("div", "uitem"); var k = el("div", "skel"); k.style.width = (50 + (i * 7) % 40) + "%"; s.appendChild(k); ul.appendChild(s); }
    api("GET", A + "/users?limit=50&status=" + encodeURIComponent($("qstatus").value) + "&q=" + encodeURIComponent(q)).then(function (res) {
      if ($("q").value.trim() !== q) return;   // a newer search is on its way
      ul.innerHTML = "";
      if (!res.ok) { $("ufoot").textContent = errText(res); return; }
      LIST = (res.data && res.data.data) || [];
      if (!LIST.length) { var e = el("div", "empty"); e.appendChild(icon("users")); e.appendChild(el("b", null, "No users found")); e.appendChild(document.createTextNode(q ? "Nothing matches “" + q + "”." : "")); ul.appendChild(e); }
      LIST.forEach(function (u) {
        var it = el("div", "uitem"); it.tabIndex = 0; it.setAttribute("role", "option"); it.dataset.id = u.id;
        it.setAttribute("aria-selected", CUR && CUR.id === u.id ? "true" : "false");
        it.appendChild(avatar("av", u.display_name, u.emp_code));
        var tx = el("div", "tx"); tx.appendChild(el("b", null, u.display_name));
        tx.appendChild(el("span", null, [u.emp_code, u.designation, u.location_code].filter(Boolean).join(" · "))); it.appendChild(tx);
        if (u.locked) it.appendChild(badge("Locked", "bad"));
        else if (u.status !== "active") it.appendChild(badge(u.status, "bad"));
        else if ((u.roles || []).length) it.appendChild(badge((u.roles || []).length + (u.roles.length === 1 ? " role" : " roles")));
        it.addEventListener("click", function () { loadUser(u.id); });
        it.addEventListener("keydown", function (e) { if (e.key === "Enter") loadUser(u.id); });
        ul.appendChild(it);
      });
      var more = res.data && (res.data.next_cursor || (res.data.meta && res.data.meta.next_cursor));
      $("ufoot").textContent = LIST.length ? (more ? "First 50 shown · refine the search to see others" : LIST.length + " user" + (LIST.length === 1 ? "" : "s")) : "";
    });
  }
  function markSelected() { document.querySelectorAll("#ulist .uitem").forEach(function (x) { x.setAttribute("aria-selected", CUR && x.dataset.id === CUR.id ? "true" : "false"); }); }

  // ------------------------------------------------------------ one user
  function loadUser(uid, keepSub) {
    return api("GET", A + "/users/" + encodeURIComponent(uid)).then(function (res) {
      if (!res.ok) { toast(errText(res), false); return; }
      CUR = res.data.data || res.data;
      showTab("users");
      renderUser(CUR);
      if (!keepSub) showSub(SUB || "roles");
      markSelected();
      if (window.innerWidth < 960) $("detail").scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }
  function reload() { return CUR ? loadUser(CUR.id, true) : Promise.resolve(); }

  function renderUser(u) {
    $("dempty").hidden = true; $("dbody").hidden = false;
    var av = $("pav"); av.textContent = initials(u.display_name); av.style.background = avColor(u.emp_code);
    $("pname").textContent = u.display_name;
    var m = $("pmeta"); m.innerHTML = "";
    [u.emp_code, u.designation, u.hr_department, [u.location_code, u.location_name].filter(Boolean).join(" "), u.email].filter(Boolean)
      .forEach(function (x) { m.appendChild(el("span", null, x)); });
    var ch = $("pchips"); ch.innerHTML = "";
    ch.appendChild(badge(u.status === "active" ? "Active" : u.status, u.status === "active" ? "ok dot" : "bad dot"));
    var live = (u.sessions || []).filter(function (x) { return x.live; });
    var nApp = live.filter(function (x) { return x.channel === "app"; }).length, nBr = live.length - nApp;
    ch.appendChild(badge(live.length ? "Signed in" : "Not signed in", live.length ? "brand dot" : "dot"));
    if (u.has_local_password) ch.appendChild(badge("Local password"));
    var lk = u.lock || {};
    if (lk.locked) ch.appendChild(badge("Sign-in locked", "bad dot"));
    var st = $("pstatus"); st.innerHTML = "";
    var msgs = [];
    if (u.status !== "active") msgs.push("This user is " + u.status + ": their roles are kept but they have no effective access.");
    // 21-Dec-2026: 5 wrong passwords lock the employee-code sign-in for 15 minutes; an admin can now clear it early
    if (lk.locked) msgs.push((lk.kind === "parivar" ? "V2 Parivar sign-in" : "Employee-code (V2Pulse password) sign-in") + " is locked after " +
      lk.failed_count + " wrong password" + (lk.failed_count === 1 ? "" : "s") + ", until " + when(lk.locked_until) + ".");
    else if (lk.failed_count) msgs.push(lk.failed_count + " recent wrong password" + (lk.failed_count === 1 ? "" : "s") + ".");
    st.hidden = !msgs.length;
    if (msgs.length) {
      st.className = "notice " + (u.status !== "active" || lk.locked ? "bad" : "warn");
      st.appendChild(el("span", null, msgs.join(" ")));
      if (CAN_MANAGE && (lk.locked || lk.failed_count)) {
        var ub = el("button", "btn sm", lk.locked ? "Unlock sign-in" : "Reset wrong-password count");
        ub.style.marginLeft = "10px"; ub.addEventListener("click", function () { unlockUser(ub); }); st.appendChild(ub);
      }
    }

    // roles
    var grants = u.role_grants || []; $("nroles").textContent = grants.length;
    var rb = $("rtab").querySelector("tbody"); rb.innerHTML = "";
    if (!grants.length) emptyRow(rb, 5, "No roles", "Give a role above.");
    grants.forEach(function (g) {
      var tr = el("tr"), expired = g.valid_to && new Date(g.valid_to) < new Date();
      var c = el("td", "cell-2"); var b = el("b"); b.appendChild(badge(g.role_code, "brand")); if (expired) { b.appendChild(document.createTextNode(" ")); b.appendChild(badge("expired", "bad")); }
      c.appendChild(b); if (ROLE_BY[g.role_code]) c.appendChild(el("span", null, ROLE_BY[g.role_code].name || "")); tr.appendChild(c);
      var s = el("td"); s.appendChild(g.source === "manual" ? badge("Manual") : badge("HR rule", "warn")); tr.appendChild(s);
      tr.appendChild(el("td", null, g.valid_to ? day(g.valid_to) : "No end date"));
      var gb = el("td", "cell-2"); gb.appendChild(el("b", null, g.granted_by || "—")); if (g.reason) gb.appendChild(el("span", null, g.reason)); tr.appendChild(gb);
      var a = el("td", "act");
      if (CAN_MANAGE && g.source === "manual") { var x = el("button", "btn sm ghost-danger", "Remove"); x.addEventListener("click", function () { removeRole(g.role_code, x); }); a.appendChild(x); }
      tr.appendChild(a); rb.appendChild(tr);
    });

    // scope
    var sg = u.scope_grants || []; $("nscope").textContent = sg.length;
    var sb = $("stab").querySelector("tbody"); sb.innerHTML = "";
    if (!sg.length) emptyRow(sb, 4, "No scope grants", "Scope may still come from their home store.");
    sg.forEach(function (g) {
      var tr = el("tr"); var c = el("td", "cell-2"); var b = el("b"); b.appendChild(badge(g.node.type)); b.appendChild(document.createTextNode(" " + g.node.code + " — " + g.node.name));
      c.appendChild(b); if (g.reason) c.appendChild(el("span", null, g.reason)); tr.appendChild(c);
      var s = el("td"); s.appendChild(g.source === "manual" ? badge("Manual") : badge("HR rule", "warn")); tr.appendChild(s);
      tr.appendChild(el("td", null, g.valid_to ? day(g.valid_to) : "No end date"));
      var a = el("td", "act");
      if (CAN_MANAGE && g.source === "manual") { var x = el("button", "btn sm ghost-danger", "Remove"); x.addEventListener("click", function () { removeScope(g.id, x); }); a.appendChild(x); }
      tr.appendChild(a); sb.appendChild(tr);
    });

    // sign-ins
    $("nsign").textContent = live.length;
    var uc = $("uchan"); uc.innerHTML = "";
    [["app", nApp], ["browser", nBr]].forEach(function (p) {
      var box = el("div", "c"); var ic = el("div", "kpi"); ic.style.cssText = "border:0;box-shadow:none;padding:0;background:none";
      var i = el("div", "ic"); i.style.background = p[0] === "app" ? "var(--app-soft)" : "var(--br-soft)"; i.style.color = p[0] === "app" ? "var(--app)" : "var(--br)";
      i.appendChild(icon(p[0])); ic.appendChild(i); box.appendChild(ic);
      var tx = el("div", "tx"); tx.appendChild(el("b", null, p[1] + (p[1] === 1 ? " device" : " devices"))); tx.appendChild(el("span", "note", CHN[p[0]] + " sign-ins")); box.appendChild(tx);
      if (CAN_MANAGE && p[1]) { var bt = el("button", "btn sm ghost-danger"); bt.appendChild(icon("out")); bt.appendChild(document.createTextNode("Sign out of " + CHN[p[0]])); bt.addEventListener("click", function () { endUser(p[0]); }); box.appendChild(bt); }
      uc.appendChild(box);
    });
    if (CAN_MANAGE && nApp && nBr) {
      var both = el("div", "c"); both.appendChild(el("div", "tx note", "Sign this user out everywhere: App and Browser, on every device."));
      var bb = el("button", "btn sm danger"); bb.appendChild(icon("out")); bb.appendChild(document.createTextNode("Sign out of both")); bb.addEventListener("click", function () { endUser("both"); });
      both.appendChild(bb); uc.appendChild(both);
    }
    var xb = $("xtab").querySelector("tbody"); xb.innerHTML = "";
    var all = u.sessions || [];
    if (!all.length) emptyRow(xb, 7, "No sign-ins recorded");
    all.forEach(function (x) {
      var tr = el("tr");
      var c = el("td"); c.appendChild(chBadge(x.channel)); tr.appendChild(c);
      tr.appendChild(el("td", null, device(x.user_agent)));
      tr.appendChild(el("td", null, x.ip || "—"));
      tr.appendChild(el("td", null, when(x.created_at)));
      var la = el("td", "cell-2"); la.appendChild(el("b", null, ago(x.last_seen_at))); la.appendChild(el("span", null, when(x.last_seen_at))); tr.appendChild(la);
      var s = el("td"); s.appendChild(x.live ? badge("Live", "ok dot") : badge(x.revoked_at ? "Signed out" : "Ended", "dot")); tr.appendChild(s);
      var a = el("td", "act");
      if (CAN_MANAGE && x.live) { var b = el("button", "btn sm ghost-danger", "Sign out"); b.title = "Sign out this device only"; b.addEventListener("click", function () { endOne(x, u.display_name, b); }); a.appendChild(b); }
      tr.appendChild(a); xb.appendChild(tr);
    });

    // effective access
    var eff = u.effective, er = $("eroles"); er.innerHTML = "";
    if (eff && (eff.roles || []).length) eff.roles.forEach(function (r) { er.appendChild(badge(r, "brand")); }); else er.appendChild(el("span", "note", eff ? "None" : "None (user not active)"));
    $("escope").textContent = eff ? (eff.scope_label || "None") : "None";
    $("ecount").textContent = eff ? (eff.permissions || []).length : 0;
    renderPerms(); $("tres").innerHTML = "";
    ["ago", "nadd"].forEach(function (id) { busy($(id), false); });
  }
  function renderPerms() {
    var eff = CUR && CUR.effective, f = $("pfilter").value.trim().toLowerCase();
    var list = (eff ? eff.permissions || [] : []).filter(function (p) { return !f || p.toLowerCase().indexOf(f) >= 0; });
    var box = $("eperms"); box.innerHTML = "";
    if (!list.length) { box.appendChild(el("div", "note", f ? "No permission matches." : "No permissions.")); return; }
    list.forEach(function (p) { box.appendChild(el("div", null, p)); });
  }

  // ------------------------------------------------------------ role / scope actions
  function giveRole() {
    var code = $("arole").value, reason = $("areason").value.trim();
    if (!code) { toast("Choose a role first.", false); return; }
    if (reason.length < 3) { toast("Write a reason of at least 3 characters - it goes into the action log.", false); $("areason").focus(); return; }
    var go = function () {
      busy($("ago"), true);
      api("POST", A + "/users/" + CUR.id + "/roles", { role_code: code, reason: reason, valid_to: endOfDay($("avalid").value) }).then(function (res) {
        busy($("ago"), false);
        if (!res.ok) { toast(errText(res), false); return; }
        $("areason").value = ""; $("avalid").value = ""; $("arole").value = "";
        reload(); toast(code + " given to " + CUR.emp_code + ". It applies on their next page load.");
      });
    };
    if (code === "PORTAL_ADMIN") ask({ title: "Make " + CUR.display_name + " a portal administrator?", text: "They will be able to change everyone's access.", ok: "Give PORTAL_ADMIN", danger: true }).then(function (y) { if (y) go(); });
    else go();
  }
  function removeRole(code, btn) {
    ask({ title: "Remove role " + code + "?", text: CUR.display_name + " (" + CUR.emp_code + ") loses what this role gives on their next page load.", ok: "Remove role", danger: true }).then(function (y) {
      if (!y) return; busy(btn, true);
      api("DELETE", A + "/users/" + CUR.id + "/roles/" + encodeURIComponent(code)).then(function (res) {
        if (!res.ok) { busy(btn, false); toast(errText(res), false); return; }
        reload(); toast(code + " removed from " + CUR.emp_code + ".");
      });
    });
  }
  var findNodes = debounce(function () {
    var q = $("nq").value.trim(); if (!q && !$("ntype").value) return;
    api("GET", A + "/org/nodes?type=" + encodeURIComponent($("ntype").value) + "&q=" + encodeURIComponent(q)).then(function (res) {
      var sel = $("nsel"); sel.innerHTML = "";
      if (!res.ok) { toast(errText(res), false); return; }
      var rows = (res.data && res.data.data) || [];
      var o0 = el("option", null, rows.length ? "Choose one of " + rows.length + (rows.length >= 200 ? "+ (refine the search)" : "") : "Nothing found"); o0.value = ""; sel.appendChild(o0);
      rows.forEach(function (n) { var o = el("option", null, n.node_type + " · " + n.code + " — " + n.name); o.value = n.id; sel.appendChild(o); });
      if (rows.length === 1) sel.value = rows[0].id;
    });
  }, 300);
  function giveScope() {
    var nid = $("nsel").value, reason = $("nreason").value.trim();
    if (!nid) { toast("Find and choose a scope first.", false); return; }
    if (reason.length < 3) { toast("Write a reason of at least 3 characters.", false); $("nreason").focus(); return; }
    busy($("nadd"), true);
    api("POST", A + "/users/" + CUR.id + "/scopes", { node_id: nid, reason: reason, valid_to: endOfDay($("nvalid").value) }).then(function (res) {
      busy($("nadd"), false);
      if (!res.ok) { toast(errText(res), false); return; }
      $("nreason").value = ""; $("nvalid").value = ""; reload(); toast("Scope given to " + CUR.emp_code + ".");
    });
  }
  function removeScope(gid, btn) {
    ask({ title: "Remove this scope grant?", text: CUR.display_name + " loses access to that store / area on their next page load.", ok: "Remove scope", danger: true }).then(function (y) {
      if (!y) return; busy(btn, true);
      api("DELETE", A + "/users/" + CUR.id + "/scopes/" + encodeURIComponent(gid)).then(function (res) {
        if (!res.ok) { busy(btn, false); toast(errText(res), false); return; }
        reload(); toast("Scope removed.");
      });
    });
  }
  function testPerm() {
    var p = $("tperm").value.trim(), out = $("tres"); out.innerHTML = "";
    if (!p || !CUR) return;
    var eff = CUR.effective, perms = eff ? eff.permissions || [] : [], has = perms.indexOf(p) >= 0;
    var r = el("div", "result " + (has ? "yes" : "no")); r.appendChild(icon(has ? "check" : "x"));
    var tx = el("div"); tx.appendChild(el("b", null, CUR.emp_code + (has ? " has " : " does not have ") + p));
    if (!has) {
      var givers = ROLES.filter(function (x) { return (x.permissions || []).indexOf(p) >= 0; }).map(function (x) { return x.code; });
      tx.appendChild(el("div", "note", givers.length ? "Roles that include it: " + givers.join(", ") : "No role includes it" + (eff ? "" : " (user not active)") + ". Check the spelling."));
    } else if (eff) tx.appendChild(el("div", "note", "Applies to: " + (eff.scope_label || "none")));
    r.appendChild(tx); out.appendChild(r);
  }

  // ------------------------------------------------------------ sign-ins
  function unlockUser(btn) {
    if (!CUR) return;
    var lk = CUR.lock || {};
    ask({ title: (lk.locked ? "Unlock sign-in for " : "Reset wrong passwords for ") + CUR.display_name + "?",
      text: CUR.emp_code + " can sign in with their employee code and password again straight away. Their password, roles and sign-ins are not changed.",
      ok: lk.locked ? "Unlock" : "Reset" }).then(function (y) {
      if (!y) return;
      busy(btn, true);
      api("POST", A + "/users/" + CUR.id + "/unlock").then(function (res) {
        busy(btn, false);
        if (!res.ok) { toast(errText(res), false); return; }
        reload(); search(); toast(CUR.emp_code + " can sign in again.");
      });
    });
  }
  function endUser(channel) {
    if (!CUR) return;
    var what = channel === "both" ? "the App and the Browser" : "the " + CHN[channel];
    ask({ title: "Sign " + CUR.display_name + " out of " + what + "?", text: "Every " + (channel === "both" ? "" : CHN[channel] + " ") + "sign-in of " + CUR.emp_code +
        " ends now, on every device. They can sign in again." + (channel === "both" ? "" : " Their " + (channel === "app" ? "Browser" : "App") + " sign-in is not touched."),
      ok: "Sign out", danger: true }).then(function (y) {
      if (!y) return;
      api("POST", A + "/users/" + CUR.id + "/sessions/revoke", { channel: channel, reason: "Access console" }).then(function (res) {
        if (!res.ok) { toast(errText(res), false); return; }
        var e = res.data.ended; reload(); sessionCount(); if (!$("wtab").closest("[data-view]").hidden) who();
        toast(CUR.emp_code + " signed out of " + what + " · " + e + " sign-in" + (e === 1 ? "" : "s") + " ended.");
      });
    });
  }
  function endOne(x, name, btn) {
    ask({ title: "Sign out this device?", text: name + " · " + (CHN[x.channel] || x.channel) + " · " + device(x.user_agent) + (x.ip ? " · " + x.ip : "") +
        ". Their other sign-ins are not touched.", ok: "Sign out", danger: true }).then(function (y) {
      if (!y) return; busy(btn, true);
      api("POST", A + "/sessions/" + encodeURIComponent(x.id) + "/revoke").then(function (res) {
        if (!res.ok) { busy(btn, false); toast(errText(res), false); return; }
        if (CUR) reload(); sessionCount(); if (!$("wtab").closest("[data-view]").hidden) who();
        toast(name + " signed out of that " + (CHN[x.channel] || x.channel) + ".");
      });
    });
  }
  function segVal(id) { var b = document.querySelector("#" + id + " button[aria-pressed='true']"); return b ? b.getAttribute("data-v") : null; }
  function segInit(id, cb) {
    document.querySelectorAll("#" + id + " button").forEach(function (b) {
      b.addEventListener("click", function () { document.querySelectorAll("#" + id + " button").forEach(function (o) { o.setAttribute("aria-pressed", o === b ? "true" : "false"); }); if (cb) cb(); });
    });
  }
  function kpi(label, value, sub, color, soft, ic) {
    var k = el("div", "kpi"), i = el("div", "ic"); i.style.background = soft; i.style.color = color; i.appendChild(icon(ic)); k.appendChild(i);
    var t = el("div"); t.appendChild(el("b", null, Number(value || 0).toLocaleString("en-IN"))); t.appendChild(el("span", null, label + (sub ? " · " + sub : ""))); k.appendChild(t); return k;
  }
  function sessionCount() {
    api("GET", A + "/sessions?limit=1").then(function (res) { if (res.ok) $("nsess").textContent = Number(res.data.users || 0).toLocaleString("en-IN"); });
  }
  function who() {
    var tb = $("wtab").querySelector("tbody");
    if (!tb.children.length) { for (var i = 0; i < 5; i++) { var tr0 = el("tr"), td0 = el("td"); td0.colSpan = 7; var sk = el("div", "skel"); sk.style.width = (40 + i * 11) + "%"; td0.appendChild(sk); tr0.appendChild(td0); tb.appendChild(tr0); } }
    var url = A + "/sessions?limit=1000&channel=" + encodeURIComponent(segVal("wch") || "") + "&q=" + encodeURIComponent($("wq").value.trim());
    api("GET", url).then(function (res) {
      tb.innerHTML = "";
      if (!res.ok) { toast(errText(res), false); return; }
      var d = res.data || {}, t = d.totals || {}, k = $("wkpi"); k.innerHTML = "";
      $("nsess").textContent = Number(d.users || 0).toLocaleString("en-IN");
      k.appendChild(kpi("Users signed in", d.users, "", "var(--brand)", "var(--brand-soft)", "users"));
      k.appendChild(kpi("App sign-ins", (t.app || {}).sessions, ((t.app || {}).users || 0) + " users", "var(--app)", "var(--app-soft)", "app"));
      k.appendChild(kpi("Browser sign-ins", (t.browser || {}).sessions, ((t.browser || {}).users || 0) + " users", "var(--br)", "var(--br-soft)", "browser"));
      var rows = d.data || [];
      if (!rows.length) emptyRow(tb, 7, "Nobody matches", "Change the filter or channel.");
      rows.forEach(function (x) {
        var tr = el("tr");
        var u = el("td"); var wrap = el("div"); wrap.style.cssText = "display:flex;gap:10px;align-items:center";
        var av = avatar("av", x.display_name, x.emp_code); av.style.cssText += ";width:30px;height:30px;border-radius:50%;display:grid;place-items:center;font-size:11px;font-weight:650;color:#fff;flex:none";
        wrap.appendChild(av); var c2 = el("div", "cell-2"); var lk = el("a", null, x.display_name); lk.href = "#users/" + x.user_id;
        lk.addEventListener("click", function (e) { e.preventDefault(); loadUser(x.user_id).then(function () { showSub("signins"); }); });
        var bb = el("b"); bb.appendChild(lk); c2.appendChild(bb); c2.appendChild(el("span", null, [x.emp_code, x.designation, x.location_code].filter(Boolean).join(" · ")));
        wrap.appendChild(c2); u.appendChild(wrap); tr.appendChild(u);
        var c = el("td"); c.appendChild(chBadge(x.channel)); if (x.me) { c.appendChild(document.createTextNode(" ")); c.appendChild(badge("You", "ok")); } tr.appendChild(c);
        tr.appendChild(el("td", null, device(x.user_agent)));
        tr.appendChild(el("td", null, x.ip || "—"));
        tr.appendChild(el("td", null, when(x.created_at)));
        var la = el("td", "cell-2"); la.appendChild(el("b", null, ago(x.last_seen_at))); la.appendChild(el("span", null, when(x.last_seen_at))); tr.appendChild(la);
        var a = el("td", "act");
        if (CAN_MANAGE && !x.me) { var b = el("button", "btn sm ghost-danger", "Sign out"); b.title = "Sign out this " + (CHN[x.channel] || x.channel) + " sign-in only"; b.addEventListener("click", function () { endOne(x, x.display_name, b); }); a.appendChild(b); }
        tr.appendChild(a); tb.appendChild(tr);
      });
      $("wfoot").textContent = rows.length >= 1000 ? "Showing the 1,000 most recently active · filter to see others" : rows.length + " sign-in" + (rows.length === 1 ? "" : "s");
    });
  }
  function endAll() {
    var ch = segVal("wallch"), reason = $("wallreason").value.trim();
    if (!ch) { toast("Pick App, Browser, or App and Browser.", false); return; }
    if (reason.length < 3) { toast("Write a reason of at least 3 characters - it goes into the action log.", false); $("wallreason").focus(); return; }
    var what = ch === "both" ? "the App and the Browser" : "the " + CHN[ch];
    ask({ title: "Sign ALL users out of " + what + "?", text: "Everyone will have to sign in again " + (ch === "both" ? "everywhere" : "in the " + CHN[ch]) +
        ". Your own sign-in here is kept. This cannot be undone.", ok: "Sign out all users", danger: true }).then(function (y) {
      if (!y) return; busy($("wallgo"), true);
      api("POST", A + "/sessions/revoke-all", { channel: ch, reason: reason }).then(function (res) {
        busy($("wallgo"), false);
        if (!res.ok) { toast(errText(res), false); return; }
        $("wallreason").value = ""; document.querySelectorAll("#wallch button").forEach(function (b) { b.setAttribute("aria-pressed", "false"); });
        toast("All users signed out of " + what + " · " + res.data.ended + " sign-in(s) ended."); who(); if (CUR) reload();
      });
    });
  }

  // ------------------------------------------------------------ bulk
  function codes() { return $("bcodes").value.split(/[\s,;]+/).map(function (s) { return s.trim().toUpperCase(); }).filter(Boolean); }
  function bulk() {
    var code = $("brole").value, reason = $("breason").value.trim(), cs = codes(), out = $("bres"); out.innerHTML = "";
    if (!code) { toast("Choose a role.", false); return; }
    if (!cs.length) { toast("Enter at least one employee code.", false); return; }
    if (cs.length > 500) { toast("At most 500 codes at a time.", false); return; }
    if (reason.length < 3) { toast("Write a reason of at least 3 characters.", false); $("breason").focus(); return; }
    ask({ title: "Give " + code + " to " + cs.length + " employee" + (cs.length === 1 ? "" : "s") + "?", text: "Each of them gets the role on their next page load. Codes that are not found or not active are skipped and listed.", ok: "Give role" }).then(function (y) {
      if (!y) return; busy($("bgo"), true);
      api("POST", A + "/roles/" + encodeURIComponent(code) + "/members", { emp_codes: cs, reason: reason, valid_to: endOfDay($("bvalid").value) }).then(function (res) {
        busy($("bgo"), false);
        if (!res.ok) { toast(errText(res), false); return; }
        var unk = res.data.unknown || [];
        var r = el("div", "result " + (unk.length ? "no" : "yes")); r.appendChild(icon(unk.length ? "alert" : "check"));
        var tx = el("div"); tx.appendChild(el("b", null, code + " given to " + res.data.added + " user" + (res.data.added === 1 ? "" : "s") + "."));
        if (unk.length) tx.appendChild(el("div", "note", "Not found or not active: " + unk.join(", "))); r.appendChild(tx); out.appendChild(r);
        if (!unk.length) { $("bcodes").value = ""; $("breason").value = ""; $("bcount").textContent = "0 codes"; }
        if (CUR) reload();
      });
    });
  }

  // ------------------------------------------------------------ wiring
  document.querySelectorAll(".tabs .tab[data-tab]").forEach(function (t) { t.addEventListener("click", function () { showTab(t.getAttribute("data-tab")); }); });
  document.querySelectorAll(".stabs .tab").forEach(function (t) { t.addEventListener("click", function () { showSub(t.getAttribute("data-sub")); }); });
  $("q").addEventListener("input", debounce(search, 300));
  $("qstatus").addEventListener("change", search);
  $("ago").addEventListener("click", giveRole);
  $("nq").addEventListener("input", findNodes);
  $("ntype").addEventListener("change", findNodes);
  $("nadd").addEventListener("click", giveScope);
  $("tgo").addEventListener("click", testPerm);
  $("tperm").addEventListener("keydown", function (e) { if (e.key === "Enter") testPerm(); });
  $("pfilter").addEventListener("input", renderPerms);
  $("wgo").addEventListener("click", who);
  $("wq").addEventListener("input", debounce(who, 300));
  segInit("wch", who); segInit("wallch");
  $("wallgo").addEventListener("click", endAll);
  $("bgo").addEventListener("click", bulk);
  $("bcodes").addEventListener("input", function () { var n = codes().length; $("bcount").textContent = n + (n === 1 ? " code" : " codes"); });
  start();
})();
