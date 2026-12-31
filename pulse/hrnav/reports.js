/* Retail Support: every report / gap report, folder by folder (31-Dec-2026). ?show=report|gap, ?col=one|detail (blank = both), ?in=<top folder> (blank = all). Data: hrnav.py all_reports. */
(function () {
  "use strict";
  var p = new URLSearchParams(location.search), show = p.get("show") === "gap" ? "gap" : "report", only = /^(one|detail)$/.test(p.get("col") || "") ? p.get("col") : "";
  var inF = p.get("in") || "", keep = inF ? "&in=" + encodeURIComponent(inF) : "";
  var $ = function (id) { return document.getElementById(id); }, data = [], NAME = { one: "ONE LINER", detail: "DETAILED" };
  var TITLE = "RETAIL SUPPORT - " + (inF ? inF.toUpperCase() + " - " : "") + "ALL " + (show === "gap" ? "GAP REPORTS" : "REPORTS");
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
  function safeUrl(u) { u = String(u == null ? "" : u).trim(); return /^(\/(?![\/\\])|https?:\/\/)/i.test(u) ? u : "#"; }
  function tab(s, c, text) {
    return '<a class="tab" href="?show=' + s + (c ? "&col=" + c : "") + esc(keep) + '"' + (s === show && c === only ? ' aria-current="page"' : "") + ">" + text + "</a> ";
  }
  $("h1").textContent = TITLE; document.title = TITLE + " · V2Pulse";
  $("show").innerHTML = [["report", "REPORT"], ["gap", "GAP REPORT"]].map(function (x) {
    return '<a class="tab" href="?show=' + x[0] + (only ? "&col=" + only : "") + esc(keep) + '"' + (x[0] === show ? ' aria-current="page"' : "") + ">" + x[1] + "</a> "; }).join("");
  $("col").innerHTML = tab(show, "", "Both") + tab(show, "one", "One liner") + tab(show, "detail", "Detailed");
  function render() {
    var q = $("q").value.trim().toLowerCase(), cols = only ? [only] : ["one", "detail"], n = { one: 0, detail: 0 }, sn = 0, top = null, h = "";
    data.forEach(function (r) {
      var inPath = r.path.join(" ").toLowerCase().indexOf(q) >= 0, cells = {}, any = 0;
      cols.forEach(function (c) { cells[c] = r[c].filter(function (x) { return !q || inPath || x.name.toLowerCase().indexOf(q) >= 0; }); any += cells[c].length; });
      if (!any) return;
      if (r.path[0] !== top) { top = r.path[0]; h += '<tr class="band"><td colspan="' + (cols.length + 2) + '">' + esc(top) + "</td></tr>"; }
      h += '<tr><td class="n">' + (++sn) + '</td><td class="fo"><a href="' + esc(safeUrl(r.folder)) + '" title="Open the folder in Pulse">' + esc(r.path.length > 1 ? r.path.slice(1).join(" › ") : r.path[0]) + "</a></td>" +
        cols.map(function (c) {
          n[c] += cells[c].length;
          return "<td>" + (cells[c].length ? "<ul>" + cells[c].map(function (x) { return '<li><a href="' + esc(safeUrl(x.url)) + '">' + esc(x.name) + "</a></li>"; }).join("") + "</ul>" : '<span class="na">–</span>') + "</td>";
        }).join("") + "</tr>";
    });
    $("head").innerHTML = "<tr><th>S.NO.</th><th>FOLDER</th>" + cols.map(function (c) { return "<th>" + NAME[c] + " (" + n[c] + ")</th>"; }).join("") + "</tr>";
    $("rows").innerHTML = h || '<tr><td colspan="' + (cols.length + 2) + '" class="msg">' + (q ? "Nothing matches the search." : "No reports here yet.") + "</td></tr>";
    $("stat").textContent = (n.one + n.detail) + (show === "gap" ? " gap reports" : " reports") + " in " + sn + " folders";
  }
  $("q").addEventListener("input", render);
  fetch("/api/v1/hr-navigation/all?show=" + show, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
    if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
    if (r.status === 403) throw new Error("You do not have access to this report.");
    if (!r.ok) throw new Error("Could not load the reports (" + r.status + ").");
    return r.json();
  }).then(function (j) { data = j.rows.filter(function (r) { return !inF || r.path[0].toUpperCase() === inF.toUpperCase(); }); render(); }).catch(function (e) { $("rows").innerHTML = '<tr><td class="msg err">' + esc(e.message) + "</td></tr>"; });
})();
