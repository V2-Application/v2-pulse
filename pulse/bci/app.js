/* BARCODE ISSUE page (pulse/bci/index.html, bci.py), 22-Dec-2026. */
(function () {
  var API = "/api/v1/barcode-issue", M = null, D = null, tab = "NBC", view = "by", lvl = "STORE", page = 0, PER = 100, seq = 0;
  var $ = function (id) { return document.getElementById(id); };
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function nf(n) { return n == null || n === "" ? "" : Number(n).toLocaleString("en-IN"); }
  function hs() { return window.HierFilter ? HierFilter.scope() : ""; }
  function qs() {
    var h = hs();
    return "tab=" + encodeURIComponent(tab) + "&frm=" + $("from").value + "&to=" + $("to").value + (h ? "&h=" + encodeURIComponent(h) : "");
  }
  function keep() {
    var u = new URL(location.href); u.searchParams.set("tab", tab); u.searchParams.set("frm", $("from").value); u.searchParams.set("to", $("to").value);
    history.replaceState(null, "", u.pathname + u.search);
  }
  function get(url) {
    return fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (r.status === 401) { location.href = "/login?next=" + encodeURIComponent(location.pathname + location.search); throw new Error("Sign in"); }
      return r.json().then(function (j) { if (!r.ok) throw new Error(j.detail || ("Error " + r.status)); return j; });
    });
  }
  function tabs() {
    $("tabs").innerHTML = M.tabs.map(function (t) {
      return '<button type="button" class="tab" data-t="' + t.key + '" aria-pressed="' + (t.key === tab) + '">' + esc(t.label) + "</button>";
    }).join("");
  }
  function tiles() {
    var s = D ? D.stages : {}, h = '<div class="tile tot"><div class="k">Total</div><div class="v">' + (D ? nf(D.total) : "…") + "</div></div>";
    M.stages.forEach(function (x) { h += '<div class="tile"><div class="k">' + esc(x.label) + '</div><div class="v">' + (D ? nf(s[x.key] || 0) : "…") + "</div></div>"; });
    $("tiles").innerHTML = h;
  }
  function filt(list, txt) {
    var q = $("q").value.trim().toLowerCase();
    return q ? list.filter(function (r) { return txt(r).toLowerCase().indexOf(q) >= 0; }) : list;
  }
  function render() {
    if (!D) return;
    var html, rows, n;
    $("lvls").innerHTML = view === "by" ? ["TERRITORY", "ZONE", "CLUSTER", "STORE"].map(function (l) {
      return '<button type="button" class="tab sm" data-l="' + l + '" aria-pressed="' + (l === lvl) + '">' + l.charAt(0) + l.slice(1).toLowerCase() + "</button>";
    }).join(" ") : "";
    if (view === "by") {
      rows = filt(D.by, function (r) { return r.key.join(" "); });
      var kh = lvl === "STORE" ? ["Store", "Store Name", "Territory", "Zone", "Cluster"] : [lvl.charAt(0) + lvl.slice(1).toLowerCase()];
      html = "<table><thead><tr>" + kh.map(function (k) { return "<th>" + k + "</th>"; }).join("") + "<th>Total</th>" +
        M.stages.map(function (s) { return "<th>" + esc(s.label) + "</th>"; }).join("") + "</tr></thead><tbody>";
      var tot = { total: 0, stages: {} };
      rows.forEach(function (r) { tot.total += r.total; M.stages.forEach(function (s) { tot.stages[s.key] = (tot.stages[s.key] || 0) + (r.stages[s.key] || 0); }); });
      html += '<tr class="tot"><td>TOTAL</td>' + kh.slice(1).map(function () { return "<td></td>"; }).join("") + '<td class="n">' + nf(tot.total) + "</td>" +
        M.stages.map(function (s) { return '<td class="n">' + nf(tot.stages[s.key]) + "</td>"; }).join("") + "</tr>";
      n = rows.length;
      rows.slice(page * PER, (page + 1) * PER).forEach(function (r) {
        html += "<tr>" + r.key.map(function (k) { return '<td class="t">' + esc(k) + "</td>"; }).join("") + '<td class="n"><b>' + nf(r.total) + "</b></td>" +
          M.stages.map(function (s) { return '<td class="n">' + (r.stages[s.key] ? nf(r.stages[s.key]) : "") + "</td>"; }).join("") + "</tr>";
      });
    } else {
      rows = filt(D.rows, function (r) { return r.slice(0, 13).join(" "); });
      n = rows.length;
      html = "<table><thead><tr>" + M.columns.map(function (c) { return "<th>" + esc(c.name) + "</th>"; }).join("") + "</tr></thead><tbody>";
      rows.slice(page * PER, (page + 1) * PER).forEach(function (r) {
        html += "<tr>" + M.columns.map(function (c, i) {
          var v = r[i];
          if (c.kind === "photo") return "<td>" + (v ? '<a href="' + esc(v) + '" target="_blank" rel="noopener">View photo</a>' : "") + "</td>";
          if (c.kind === "photos") return "<td>" + (v || []).map(function (u, j) { return '<a href="' + esc(u) + '" target="_blank" rel="noopener">Photo ' + (j + 1) + "</a>"; }).join(" ") + "</td>";
          if (c.kind === "time") return "<td>" + esc(v ? String(v).replace("T", " ").slice(0, 16) : "") + "</td>";
          if (c.kind === "num" || c.kind === "int" || c.kind === "hrs") return '<td class="n">' + (v == null ? "" : c.kind === "hrs" ? Number(v).toFixed(1) : nf(v)) + "</td>";
          return '<td class="t" title="' + esc(v) + '">' + esc(v) + "</td>";
        }).join("") + "</tr>";
      });
    }
    html += "</tbody></table>";
    $("wrap").innerHTML = n || view === "by" ? html : '<div class="na">No requests of this issue type in this period.</div>';
    var pages = Math.max(1, Math.ceil(n / PER));
    if (page >= pages) page = pages - 1;
    $("stat").textContent = nf(n) + (view === "by" ? " rows" : " requests") + (pages > 1 ? " · page " + (page + 1) + " of " + pages : "");
    $("prev").disabled = page <= 0; $("next").disabled = page >= pages - 1;
  }
  function load() {
    var my = ++seq; D = null; tiles(); keep();
    $("wrap").innerHTML = '<div class="na">Loading…</div>'; $("xl").disabled = true;
    get(API + "/data?" + qs() + "&lvl=" + lvl).then(function (d) {
      if (my !== seq) return;
      D = d; page = 0; tiles(); render(); $("xl").disabled = !d.total;
    }).catch(function (e) { if (my === seq) $("wrap").innerHTML = '<div class="err">' + esc(e.message) + "</div>"; });
  }
  function quick(k) {
    var t = M.today, f = t;
    if (k === "MTD") f = t.slice(0, 8) + "01";
    if (k === "L30") f = M.default_from;
    if (f < M.first_day) f = M.first_day;
    $("from").value = f; $("to").value = t; load();
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("button"); if (!b) return;
    if (b.dataset.t) { tab = b.dataset.t; tabs(); load(); }
    else if (b.dataset.q) quick(b.dataset.q);
    else if (b.dataset.v) { view = b.dataset.v; page = 0; Array.prototype.forEach.call(document.querySelectorAll("[data-v]"), function (x) { x.setAttribute("aria-pressed", String(x === b)); }); render(); }
    else if (b.dataset.l) { lvl = b.dataset.l; load(); }
    else if (b.id === "prev") { page--; render(); } else if (b.id === "next") { page++; render(); }
    else if (b.id === "xl") {
      b.disabled = true; var old = b.textContent; b.textContent = "Preparing…";
      fetch(API + "/export?" + qs(), { credentials: "same-origin" }).then(function (r) {
        if (!r.ok) return r.json().then(function (j) { throw new Error(j.detail || "Download failed"); });
        var cd = r.headers.get("Content-Disposition") || "", m = /filename="([^"]+)"/.exec(cd);
        return r.blob().then(function (bl) { var a = document.createElement("a"); a.href = URL.createObjectURL(bl); a.download = m ? m[1] : "Barcode_Requests.xlsx"; a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000); });
      }).catch(function (e) { alert(e.message); }).then(function () { b.disabled = false; b.textContent = old; });
    }
  });
  $("from").addEventListener("change", load); $("to").addEventListener("change", load);
  $("q").addEventListener("input", function () { page = 0; render(); });
  get(API + "/meta").then(function (m) {
    M = m;
    var u = new URL(location.href), t = (u.searchParams.get("tab") || "NBC").toUpperCase();
    tab = M.tabs.some(function (x) { return x.key === t; }) ? t : "NBC";
    $("from").value = u.searchParams.get("frm") || M.default_from; $("to").value = u.searchParams.get("to") || M.today;
    $("from").min = $("to").min = M.first_day; $("from").max = $("to").max = M.today;
    if (M.loaded_at) $("src").textContent = "Status of every request, by step · retail app Barcode Issue, copied every 2 hours (last copy " + M.loaded_at + " IST)";
    tabs(); tiles();
    var sc = document.createElement("script"); sc.src = "/theme/hier-filter.js";
    sc.onload = function () { HierFilter.mount($("hfbar"), { onChange: function () { load(); } }).then(load, load); };
    sc.onerror = load; document.head.appendChild(sc);
  }).catch(function (e) { $("wrap").innerHTML = '<div class="err">' + esc(e.message) + "</div>"; });
})();
