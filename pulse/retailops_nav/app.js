(function () {
  var CELLS = ["oneliner_report", "oneliner_gap", "detail_report", "detail_gap"], data = [];
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
  // 08-Dec-2026 security: report links from the API must be same-site paths or http(s) - a javascript:/data: URL becomes "#"
  function safeUrl(u) { u = String(u == null ? "" : u).trim(); return /^(\/(?![\/\\])|https?:\/\/)/i.test(u) ? u : "#"; }
  function cell(list) {
    if (!list.length) return '<span class="na">Not available</span>';
    return "<ul>" + list.map(function (r) { return '<li><a href="' + esc(safeUrl(r.url)) + '">' + esc(r.name) + "</a></li>"; }).join("") + "</ul>";
  }
  function render() {
    var q = document.getElementById("q").value.trim().toLowerCase(), html = "", shown = 0, links = 0;
    data.forEach(function (r) {
      var hay = (r.subject + " " + CELLS.map(function (c) { return r[c].map(function (x) { return x.name; }).join(" "); }).join(" ")).toLowerCase();
      if (q && hay.indexOf(q) < 0) return;
      shown++;
      html += '<tr><td class="sn">' + esc(r.sn) + '</td><td class="dept">' + esc(r.department) + '</td><td class="subj">' + esc(r.subject) + "</td>";
      CELLS.forEach(function (c) { links += r[c].length; html += "<td>" + cell(r[c]) + "</td>"; });
      html += "</tr>";
    });
    document.getElementById("rows").innerHTML = html || '<tr><td colspan="7" class="na">No subject matches.</td></tr>';
    document.getElementById("stat").textContent = shown + " subjects · " + links + " reports";
  }
  fetch("/api/v1/retail-ops-nav", { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
    if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
    if (!r.ok) throw new Error("Could not load the navigation (" + r.status + ").");
    return r.json();
  }).then(function (j) { data = j.rows; render(); }).catch(function (e) {
    document.getElementById("rows").innerHTML = '<tr><td colspan="7" class="err">' + esc(e.message) + "</td></tr>";
  });
  document.getElementById("q").addEventListener("input", render);
})();
