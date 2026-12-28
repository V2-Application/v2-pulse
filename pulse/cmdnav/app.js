(function () {
  "use strict";
  var CELLS = [["report_one", "ONE LINER"], ["report_detail", "DETAIL"], ["gap_one", "GAP - ONE LINER"], ["gap_detail", "GAP - DETAIL"]];
  var sheet = /^T2$/i.test(new URLSearchParams(location.search).get("sheet") || "") ? "T2" : "T1", data = [];
  var $ = function (id) { return document.getElementById(id); };
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
  // links must be same-site paths or http(s)
  function safeUrl(u) { u = String(u == null ? "" : u).trim(); return /^(\/(?![\/\\])|https?:\/\/)/i.test(u) ? u : "#"; }
  function cell(r, k, n) {
    var list = r[k];
    if (!list.length) return '<td class="c na" title="No report in Pulse yet">–</td>';
    if (list.length === 1) return '<td class="c"><a href="' + esc(safeUrl(list[0].url)) + '" title="' + esc(list[0].name) + '">HL</a></td>';
    return '<td class="c"><button type="button" class="pick" data-r="' + n + '" data-k="' + k + '" aria-haspopup="dialog">HL (' + list.length + ")</button></td>";
  }
  function render() {
    var q = $("q").value.trim().toLowerCase(), html = "", shown = 0, prev = null;
    data.forEach(function (r, n) {
      var hay = [r.sub, r.name, r.owner, r.co_owner, r.super_owner].concat(CELLS.map(function (c) { return r[c[0]].map(function (x) { return x.name; }).join(" "); })).join(" ").toLowerCase();
      if (q && hay.indexOf(q) < 0) return;
      shown++;
      html += "<tr" + (prev !== null && prev !== r.sub ? ' class="first"' : "") + '><td class="c">' + r.sn + '</td><td class="c">' + esc(r.dept) + '</td><td class="c">' + esc(r.sub) +
        '</td><td class="name">' + esc(r.name) + '</td><td class="c">' + (r.folder ? '<a href="' + esc(safeUrl(r.folder)) + '" title="Open the folder in Pulse">HL</a>' : '<span class="na">–</span>') + "</td>" +
        CELLS.map(function (c) { return cell(r, c[0], n); }).join("") +
        '<td class="o">' + esc(r.owner) + '</td><td class="o">' + esc(r.co_owner) + '</td><td class="o">' + esc(r.super_owner) + "</td></tr>";
      prev = r.sub;
    });
    $("rows").innerHTML = html || '<tr><td colspan="12" class="msg">Nothing matches.</td></tr>';
    $("stat").textContent = shown + (shown === data.length ? "" : " of " + data.length) + " commandments";
  }
  $("rows").addEventListener("click", function (e) {
    var b = e.target.closest("button.pick");
    if (!b) return;
    var r = data[+b.dataset.r], c = CELLS.filter(function (x) { return x[0] === b.dataset.k; })[0];
    $("dt").textContent = r.name + " · " + c[1];
    $("dl").innerHTML = r[c[0]].map(function (x) { return '<li><a href="' + esc(safeUrl(x.url)) + '">' + esc(x.name) + "</a></li>"; }).join("");
    $("dlg").showModal();
  });
  $("dx").addEventListener("click", function () { $("dlg").close(); });
  $("dlg").addEventListener("click", function (e) { if (e.target === this) this.close(); });
  $("q").addEventListener("input", render);
  $("tabs").innerHTML = ["T1", "T2"].map(function (s) { return '<a class="tab" href="?sheet=' + s + '"' + (s === sheet ? ' aria-current="page"' : "") + ">" + s + "</a> "; }).join("");
  fetch("/api/v1/commandant-nav?sheet=" + sheet, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
    if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
    if (r.status === 403) throw new Error("You do not have access to the Retail Operations reports.");
    if (!r.ok) throw new Error("Could not load the navigation (" + r.status + ").");
    return r.json();
  }).then(function (j) { $("h1").textContent = sheet + " · " + j.title; document.title = sheet + " · COMMANDANT NAVIGATION REPORT · V2Pulse"; data = j.rows; render(); })
    .catch(function (e) { $("rows").innerHTML = '<tr><td colspan="12" class="msg err">' + esc(e.message) + "</td></tr>"; });
})();
