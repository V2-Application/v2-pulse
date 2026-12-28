(function () {
  "use strict";
  var sheet = /^T1$/i.test(new URLSearchParams(location.search).get("sheet") || "") ? "T1" : "T2", data = [];
  var PICK = [["f_sub", "sub", "All sub depts."], ["f_func", "func", "All functions"], ["f_frq", "frq", "All frequencies"], ["f_after", "after", "All T-codes (after)"]];
  var $ = function (id) { return document.getElementById(id); };
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
  // links must be same-site paths or http(s)
  function safeUrl(u) { u = String(u == null ? "" : u).trim(); return /^(\/(?![\/\\])|https?:\/\/)/i.test(u) ? u : "#"; }
  function day(s) { var m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(s || ""); return m ? m[3] + "-" + m[2] + "-" + m[1] : s; }
  function hl(r, n) {
    if (!r.links.length) return '<td class="c na" title="No report in Pulse yet">–</td>';
    if (r.links.length === 1) return '<td class="c"><a href="' + esc(safeUrl(r.links[0].url)) + '" title="' + esc(r.links[0].name) + '">HL</a></td>';
    return '<td class="c"><button type="button" class="pick" data-r="' + n + '" aria-haspopup="dialog">HL (' + r.links.length + ")</button></td>";
  }
  function hit(r, skip) {
    var q = $("q").value.trim().toLowerCase();
    return PICK.every(function (p) { return p[0] === skip || !$(p[0]).value || r[p[1]] === $(p[0]).value; }) &&
      (!q || [r.sub, r.func, r.micro, r.owner, r.co_owner, r.super_owner, r.remarks].join(" ").toLowerCase().indexOf(q) >= 0);
  }
  function render() {
    PICK.forEach(function (p) {   // each list offers the values left by the other filters
      var cur = $(p[0]).value, vals = {};
      data.forEach(function (r) { if (r[p[1]] && hit(r, p[0])) vals[r[p[1]]] = 1; });
      if (cur) vals[cur] = 1;
      $(p[0]).innerHTML = '<option value="">' + p[2] + "</option>" + Object.keys(vals).sort().map(function (v) { return "<option" + (v === cur ? " selected" : "") + ' value="' + esc(v) + '">' + esc(v) + "</option>"; }).join("");
    });
    var shown = 0, html = "";
    data.forEach(function (r, n) {
      if (!hit(r)) return;
      shown++;
      var c = function (v) { return '<td class="c">' + esc(v) + "</td>"; }, o = function (v) { return '<td class="o">' + esc(v) + "</td>"; };
      html += "<tr>" + c(r.sn) + c(r.dept) + c(r.attribute) + c(r.sub) + '<td class="o fn">' + esc(r.func) + "</td>" + '<td class="name">' + esc(r.micro) + "</td>" + hl(r, n) + o(r.owner) + o(r.co_owner) + o(r.super_owner) +
        c(r.frq) + c(r.status) + c(r.before) + c(r.after) + c(day(r.auto_date)) + "<td>" + esc(r.remarks) + "</td></tr>";
    });
    $("rows").innerHTML = html || '<tr><td colspan="16" class="msg">Nothing matches.</td></tr>';
    $("stat").textContent = shown + (shown === data.length ? "" : " of " + data.length) + " functions";
  }
  $("rows").addEventListener("click", function (e) {
    var b = e.target.closest("button.pick");
    if (!b) return;
    var r = data[+b.dataset.r];
    $("dt").textContent = r.micro;
    $("dl").innerHTML = r.links.map(function (x) { return '<li><a href="' + esc(safeUrl(x.url)) + '">' + esc(x.name) + "</a></li>"; }).join("");
    $("dlg").showModal();
  });
  $("dx").addEventListener("click", function () { $("dlg").close(); });
  $("dlg").addEventListener("click", function (e) { if (e.target === this) this.close(); });
  $("q").addEventListener("input", render);
  PICK.forEach(function (p) { $(p[0]).addEventListener("change", render); });
  $("back").href = "/commandant-nav?sheet=" + sheet;
  fetch("/api/v1/commandant-tcode?sheet=" + sheet, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
    if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
    if (r.status === 403) throw new Error("You do not have access to this report.");
    if (r.status === 404) throw new Error("The T-Code sheet of " + sheet + " is not in Pulse yet.");
    if (!r.ok) throw new Error("Could not load the T-Code sheet (" + r.status + ").");
    return r.json();
  }).then(function (j) {
    $("h1").textContent = sheet + " · " + j.title; document.title = sheet + " · T-CODE FUNCTION WISE · V2Pulse"; data = j.rows;
    if (j.sheets.length > 1) $("tabs").innerHTML = j.sheets.slice().sort().map(function (s) { return '<a class="tab" href="?sheet=' + s + '"' + (s === sheet ? ' aria-current="page"' : "") + ">" + s + "</a> "; }).join("");
    if (!data.some(function (r) { return r.func; })) { document.body.classList.add("nofn"); $("lead").colSpan = 11; }
    render();
  }).catch(function (e) { $("rows").innerHTML = '<tr><td colspan="16" class="msg err">' + esc(e.message) + "</td></tr>"; });
})();
