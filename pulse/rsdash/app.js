/* Retail Support Dashboard page script (/retail-support-dashboard/app.js): external, as V2Pulse's CSP allows no inline script.
   The Retail Support tab (/api/v1/reports/tree?tree=custom:retailsupport, the user's folder / report rules applied there) as the Retail Ops
   Dashboard shows its reports: a tile per subject, then a section per subject with a card per report. A card opens the report itself. */
(function () {
  "use strict";
  var TREE = "custom:retailsupport", DASH = "RETAIL SUPPORT DASHBOARD";
  var ALL = { reports: [], subjects: [] }, state = { subj: "", type: "", team: "", q: "" };

  // ── theme: same switch and storage as the Retail Ops Dashboard, so both pages follow the user's choice
  try { var saved = localStorage.getItem("rodash-theme"); if (saved === "dark" || saved === "light") document.documentElement.setAttribute("data-theme", saved); } catch (e) { /* no storage */ }
  function isDark() {
    var t = document.documentElement.getAttribute("data-theme");
    return t ? t === "dark" : !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
  }
  function themeBtn() { var b = document.getElementById("theme"), d = isDark(); b.textContent = d ? "☀ Light" : "☾ Dark"; b.setAttribute("aria-label", d ? "Switch to light theme" : "Switch to dark theme"); }

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }

  // ── what a folder item is and where it opens (the library's own rules: matrix column first, else GAP in the name)
  function kindOf(it) {
    var ref = it.report || it.master || {}, m = ref.matrix || "", name = (it.title || ref.name || "").toUpperCase();
    if (/DASHBOARD/.test(name) || (it.report && it.report.kind === "dashboard")) return { t: "dash", label: "Dashboard" };
    var gap = m.indexOf("gap") === 0 || (!m && /\bGAP\b/.test(name));
    var detail = m ? /detail$/.test(m) : !/ONE\s*LINER/.test(name);
    if (it.master && !gap) return { t: "report", label: "Master", cls: "mst" };
    return gap ? { t: "gap", label: "Gap · " + (detail ? "Detailed" : "One liner") } : { t: "report", label: "Report · " + (detail ? "Detailed" : "One liner") };
  }
  function urlOf(it) {
    if (it.report) return "/reports/view/" + encodeURIComponent(it.report.code);
    if (it.master) return "/masters/view/" + encodeURIComponent(it.master.code);
    if (it.portal) return it.portal.url || "";
    return it.url || "";
  }

  function load() {
    return fetch("/api/v1/reports/tree?tree=" + encodeURIComponent(TREE), { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) {
        if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload.");
        if (r.status === 403) throw new Error("You cannot see the Retail Support reports.");
        if (!r.ok) throw new Error("The Retail Support reports could not be loaded (" + r.status + ").");
        return r.json();
      }).then(function (j) { build(j.data || {}); });
  }

  // folders -> subject (top level) and the path below it; items -> one card each (the dashboard folder itself left out)
  function build(d) {
    var byId = {}, folders = d.folders || [];
    folders.forEach(function (f) { byId[f.id] = f; });
    function chain(id) { var c = []; for (var f = byId[id]; f; f = byId[f.parent_id]) c.unshift(f); return c; }
    var subj = {}, order = [];
    folders.forEach(function (f) {
      if (!f.parent_id && f.name.toUpperCase() !== DASH) { subj[f.id] = { id: f.id, name: f.name, sort: f.sort_order, n: 0, gap: 0, teams: {} }; order.push(subj[f.id]); }
    });
    var reports = [], seen = {};
    (d.items || []).forEach(function (it) {
      var c = chain(it.folder_id);
      if (!c.length || !subj[c[0].id]) return;
      var url = urlOf(it);
      if (!url || url === "/retail-support-dashboard") return;   // this page's own link (in REVIEW SCORE CARD): not a card
      var s = subj[c[0].id], k = kindOf(it), key = s.id + "|" + url;
      if (seen[key]) return;   // the same report filed twice under one subject: one card
      seen[key] = 1;
      var team = c.length > 1 ? c[1].name : "";
      s.n++; if (k.t === "gap") s.gap++;
      if (team) s.teams[team] = 1;
      reports.push({ subj: s.id, title: it.title, url: url, k: k, team: team, path: c.slice(1).map(function (f) { return f.name; }).join(" › "),
                     desc: ((it.report || it.master || {}).description || "").trim(),
                     hay: (it.title + " " + c.map(function (f) { return f.name; }).join(" ")).toLowerCase() });
    });
    order.sort(function (a, b) { return a.sort - b.sort || a.name.localeCompare(b.name); });
    ALL = { reports: reports, subjects: order };
    var teams = {};
    reports.forEach(function (r) { if (r.team) teams[r.team] = 1; });
    var sel = document.getElementById("team");
    Object.keys(teams).sort().forEach(function (t) { var o = document.createElement("option"); o.value = t; o.textContent = t; sel.appendChild(o); });
    var used = order.filter(function (s) { return s.n; }).length;
    document.getElementById("who").textContent = reports.length + " reports in " + used + " subjects ·";
    render();
  }

  function match(r) {
    return (!state.subj || r.subj === state.subj) && (!state.type || r.k.t === state.type) && (!state.team || r.team === state.team)
      && (!state.q || r.hay.indexOf(state.q) >= 0);
  }

  function tiles() {
    var box = document.getElementById("tiles"), html = [];
    var tot = ALL.reports.filter(function (r) { return (!state.type || r.k.t === state.type) && (!state.team || r.team === state.team) && (!state.q || r.hay.indexOf(state.q) >= 0); });
    html.push('<button type="button" class="tile" data-s="" aria-pressed="' + (!state.subj) + '"><span class="k">All reports</span><span class="v">' + tot.length +
              '</span><span class="s">' + ALL.subjects.filter(function (s) { return s.n; }).length + " subjects</span></button>");
    ALL.subjects.forEach(function (s) {
      if (!s.n) return;   // a subject with no report yet: in the folders, not a tile
      var n = tot.filter(function (r) { return r.subj === s.id; }).length, t = Object.keys(s.teams);
      html.push('<button type="button" class="tile" data-s="' + esc(s.id) + '" aria-pressed="' + (state.subj === s.id) + '"><span class="k">' + esc(s.name) +
                '</span><span class="v">' + n + '</span><span class="s">' + (s.gap ? s.gap + " gap · " : "") + esc(t.length ? t.join(", ") : "reports") + "</span></button>");
    });
    box.innerHTML = html.join("");
  }

  function card(r) {
    return '<article class="kcard"><div class="ktop"><span class="idx" title="' + esc(r.path) + '">' + esc(r.path || "—") + '</span><span class="pill ' +
      (r.k.cls || (r.k.t === "gap" ? "gap" : r.k.t === "dash" ? "dash" : "")) + '">' + esc(r.k.label) + "</span></div>" +
      '<h3><a href="' + esc(r.url) + '" target="_top">' + esc(r.title) + "</a></h3>" + (r.desc ? '<div class="sub">' + esc(r.desc) + "</div>" : "") +
      '<div class="kfoot"><span>' + esc(r.team || "") + '</span><a class="open" href="' + esc(r.url) + '" target="_top">Open report ↗</a></div></article>';
  }

  function render() {
    tiles();
    var main = document.getElementById("main"), html = [], any = false;
    ALL.subjects.forEach(function (s) {
      var rs = ALL.reports.filter(function (r) { return r.subj === s.id && match(r); });
      if (!rs.length) return;
      any = true;
      html.push('<section class="sec" aria-label="' + esc(s.name) + '"><div class="sec-h"><h2>' + esc(s.name) + "</h2><span>" + rs.length + " report" + (rs.length > 1 ? "s" : "") +
                '</span></div><div class="cards">' + rs.map(card).join("") + "</div></section>");
    });
    main.innerHTML = html.join("");
    document.getElementById("empty").hidden = any;
  }

  document.getElementById("tiles").addEventListener("click", function (e) {
    var b = e.target.closest(".tile"); if (!b) return;
    state.subj = state.subj === b.getAttribute("data-s") ? "" : b.getAttribute("data-s"); render();
  });
  document.getElementById("tf").addEventListener("click", function (e) {
    var b = e.target.closest("button"); if (!b) return;
    state.type = b.getAttribute("data-t");
    Array.prototype.forEach.call(this.querySelectorAll("button"), function (x) { x.setAttribute("aria-pressed", String(x === b)); });
    render();
  });
  document.getElementById("team").addEventListener("change", function () { state.team = this.value; render(); });
  document.getElementById("q").addEventListener("input", function () { state.q = this.value.trim().toLowerCase(); render(); });
  themeBtn();
  document.getElementById("theme").addEventListener("click", function () {
    var t = isDark() ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", t);
    try { localStorage.setItem("rodash-theme", t); } catch (e) { /* no storage */ }
    themeBtn();
  });
  load().catch(function (e) { document.getElementById("main").innerHTML = '<div class="msg err">' + esc(e.message) + "</div>"; });
})();
