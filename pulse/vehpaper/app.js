// SCM > LOG-OPS > MASTER > VEHICLE PAPER DETAILS page (index.html): one folder's files, each opening its Cloudflare copy (23-Dec-2026).
(function () {
  var API = document.body.getAttribute("data-api"), P = new URLSearchParams(location.search), F = P.get("f") || "";
  var rows = [], st = "", $ = function (id) { return document.getElementById(id); };
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function get(p) {
    return fetch(API + p, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
      if (!r.ok) throw new Error("Could not load (" + r.status + ").");
      return r.json();
    });
  }
  function size(b) { return b >= 1048576 ? (b / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1024)) + " KB"; }
  function fail(e) { $("box").innerHTML = '<div class="err">' + esc(e.message || e) + "</div>"; $("sub").textContent = ""; }

  get("").then(function (m) {
    if (!m.folders.some(function (f) { return f.key === F; })) F = m.folders.length ? m.folders[0].key : "";
    $("ol-link").href = "/scm-oneliner/scm-vehpaper-" + encodeURIComponent(F);   // its one-liner dashboard (29-Dec-2026)
    $("tabs").innerHTML = m.folders.map(function (f) {
      return '<a href="?f=' + encodeURIComponent(f.key) + '"' + (f.key === F ? ' aria-current="page"' : "") + ">" + esc(f.name) + "<small>" + f.count + "</small></a>";
    }).join("");
    $("sub").innerHTML = "Logistics share 05-MASTER REPORT › 03-VEHICLE PAPER DETAILS · files open from Cloudflare · list as of <b>" + esc(m.built_at || "-") + "</b>";
    return get("/" + encodeURIComponent(F));
  }).then(function (f) {
    rows = f.rows;
    document.title = f.name + " · VEHICLE PAPER DETAILS · V2Pulse";
    $("ttl").textContent = "VEHICLE PAPER DETAILS · " + f.name;
    var veh = {}, act = 0, old = 0;
    rows.forEach(function (r) { if (r.vehicle) veh[r.vehicle] = 1; if (r.status === "ACTIVE") act++; else if (r.status === "OLD") old++; });
    $("cards").innerHTML = [["Files", rows.length], ["Vehicles", Object.keys(veh).length], ["Active files", act], ["Old files", old]].map(function (c) {
      return '<div class="card"><div class="l">' + c[0] + '</div><div class="v">' + c[1].toLocaleString("en-IN") + "</div></div>";
    }).join("");
    draw();
  }).catch(fail);

  function draw() {
    var q = $("q").value.trim().toUpperCase().replace(/[\s-]+/g, "");
    var list = rows.filter(function (r) {
      if (st && r.status !== st) return false;
      return !q || (r.vehicle + r.file + r.sub).toUpperCase().replace(/[\s-]+/g, "").indexOf(q) >= 0;
    });
    $("n").textContent = list.length.toLocaleString("en-IN") + " of " + rows.length.toLocaleString("en-IN") + " files";
    if (!list.length) { $("box").innerHTML = '<div class="na">No files for this search.</div>'; return; }
    $("box").innerHTML = '<table><thead><tr><th class="r">S.NO.</th><th>VEHICLE NO.</th><th>FILE</th><th>STATUS</th><th>SUB-FOLDER</th><th>TYPE</th><th class="r">SIZE</th><th>MODIFIED</th><th>OPEN</th></tr></thead><tbody>' +
      list.map(function (r, i) {
        return '<tr><td class="r">' + (i + 1) + "</td><td><b>" + esc(r.vehicle || "—") + '</b></td><td class="file" title="' + esc(r.file) + '">' + esc(r.file) + "</td><td>" +
          (r.status ? '<span class="tag ' + r.status + '">' + r.status + "</span>" : "") + "</td><td>" + esc(r.sub) + "</td><td>" + esc(r.type) + '</td><td class="r">' +
          size(r.size) + "</td><td>" + esc(r.mtime) + '</td><td><a class="open" href="' + esc(r.url) + '" target="_blank" rel="noopener">Open</a></td></tr>';
      }).join("") + "</tbody></table>";
  }
  $("q").addEventListener("input", draw);
  Array.prototype.forEach.call(document.querySelectorAll(".bar button"), function (b) {
    b.onclick = function () {
      st = b.getAttribute("data-s");
      Array.prototype.forEach.call(document.querySelectorAll(".bar button"), function (x) { x.setAttribute("aria-pressed", String(x === b)); });
      draw();
    };
  });
})();
