/* MERCHANDISE ISSUES page (pulse/miss/index.html, miss.py), 23-Dec-2026. ?view=HO (territory / zone / cluster / store) | STORE. */
(function () {
  var API = "/api/v1/merch-issues", M = null, D = null, vw = "HO", view = "by", lvl = "", page = 0, PER = 100, seq = 0;
  var $ = function (id) { return document.getElementById(id); };
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function nf(n) { return n == null || n === "" ? "" : Number(n).toLocaleString("en-IN"); }
  function fig(k, v) { return v == null ? "" : k === "DONE %" ? (v * 100).toFixed(1) + "%" : k === "AVG AGE (OPEN)" ? Number(v).toFixed(1) : nf(v); }
  function cap(l) { return l.charAt(0) + l.slice(1).toLowerCase(); }
  function hs() { return window.HierFilter ? HierFilter.scope() : ""; }
  function qs() {
    var h = hs();
    return "view=" + vw + "&frm=" + $("from").value + "&to=" + $("to").value + (h ? "&h=" + encodeURIComponent(h) : "");
  }
  function keep() {
    var u = new URL(location.href); u.searchParams.set("view", vw); u.searchParams.set("frm", $("from").value); u.searchParams.set("to", $("to").value);
    history.replaceState(null, "", u.pathname + u.search);
  }
  function get(url) {
    return fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (r.status === 401) { location.href = "/login?next=" + encodeURIComponent(location.pathname + location.search); throw new Error("Sign in"); }
      return r.json().then(function (j) { if (!r.ok) throw new Error(j.detail || ("Error " + r.status)); return j; });
    });
  }
  function tiles() {
    var s = D ? D.stats : {};
    $("tiles").innerHTML = M.figures.map(function (x, i) {
      return '<div class="tile' + (i ? "" : " tot") + '"><div class="k">' + esc(x.label) + '</div><div class="v">' + (D ? fig(x.key, s[x.key]) || "-" : "…") + "</div></div>";
    }).join("");
  }
  function filt(list, txt) {
    var q = $("q").value.trim().toLowerCase();
    return q ? list.filter(function (r) { return txt(r).toLowerCase().indexOf(q) >= 0; }) : list;
  }
  function sc(st) {   // 23-Dec-2026 (user): issues per SUB CAT, one column each (most issues first)
    return D.subcats.map(function (k, i) { var v = (st.SC || {})[k]; return '<td class="n"' + (i ? "" : ' style="border-left:2px solid var(--brand)"') + ">" + (v ? nf(v) : "") + "</td>"; }).join("");
  }
  function render() {
    if (!D) return;
    var html, rows, n;
    $("lvls").innerHTML = view === "by" && M.levels.length > 1 ? M.levels.map(function (l) {
      return '<button type="button" class="tab sm" data-l="' + l + '" aria-pressed="' + (l === lvl) + '">' + cap(l) + "</button>";
    }).join(" ") : "";
    if (view === "by") {
      rows = filt(D.by, function (r) { return r.key.join(" "); });
      var kh = lvl === "STORE" ? ["Store", "Store Name", "Territory", "Zone", "Cluster"] : [cap(lvl)];
      html = "<table><thead><tr>" + kh.map(function (k) { return "<th>" + k + "</th>"; }).join("") +
        M.figures.map(function (f) { return "<th>" + esc(f.label) + "</th>"; }).join("") +
        D.subcats.map(function (k, i) { return '<th class="sc"' + (i ? "" : ' style="border-left:2px solid var(--brand)"') + ' title="SUB CAT">' + esc(k) + "</th>"; }).join("") + "</tr></thead><tbody>";
      html += '<tr class="tot"><td>TOTAL</td>' + kh.slice(1).map(function () { return "<td></td>"; }).join("") +
        M.figures.map(function (f) { return '<td class="n">' + fig(f.key, D.stats[f.key]) + "</td>"; }).join("") + sc(D.stats) + "</tr>";
      n = rows.length;
      rows.slice(page * PER, (page + 1) * PER).forEach(function (r) {
        html += "<tr>" + r.key.map(function (k) { return '<td class="t">' + esc(k) + "</td>"; }).join("") +
          M.figures.map(function (f, i) { var v = r.stats[f.key]; return '<td class="n">' + (i ? (v ? fig(f.key, v) : "") : "<b>" + nf(v) + "</b>") + "</td>"; }).join("") + sc(r.stats) + "</tr>";
      });
    } else {
      rows = filt(D.rows, function (r) { return r.slice(0, 18).join(" "); });
      n = rows.length;
      html = "<table><thead><tr>" + M.columns.map(function (c) { return "<th>" + esc(c.name) + "</th>"; }).join("") + "</tr></thead><tbody>";
      rows.slice(page * PER, (page + 1) * PER).forEach(function (r) {
        html += "<tr>" + M.columns.map(function (c, i) {
          var v = r[i];
          if (c.kind === "num") return '<td class="n">' + esc(v == null ? "" : v) + "</td>";
          return '<td class="t" title="' + esc(v) + '">' + esc(v) + "</td>";
        }).join("") + "</tr>";
      });
    }
    html += "</tbody></table>";
    $("wrap").innerHTML = n ? html : '<div class="na">No B&amp;M SUPPORT issues for this period and filter.</div>';
    var pages = Math.max(1, Math.ceil(n / PER));
    if (page >= pages) page = pages - 1;
    $("stat").textContent = nf(n) + (view === "by" ? " rows" : " issues") + (pages > 1 ? " · page " + (page + 1) + " of " + pages : "");
    $("prev").disabled = page <= 0; $("next").disabled = page >= pages - 1;
  }
  function load() {
    var my = ++seq; D = null; tiles(); keep();
    $("wrap").innerHTML = '<div class="na">Loading…</div>'; $("xl").disabled = true;
    get(API + "/data?" + qs() + "&lvl=" + lvl).then(function (d) {
      if (my !== seq) return;
      D = d; page = 0; tiles(); render(); $("xl").disabled = !d.stats.TOTAL;
    }).catch(function (e) { if (my === seq) $("wrap").innerHTML = '<div class="err">' + esc(e.message) + "</div>"; });
  }
  function quick(k) {
    var t = M.last_day, f = t;
    if (k === "MTD") f = t.slice(0, 8) + "01";
    if (k === "ALL") f = M.first_day;
    $("from").value = f; $("to").value = t; load();
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("button"); if (!b) return;
    if (b.dataset.q) quick(b.dataset.q);
    else if (b.dataset.v) { view = b.dataset.v; page = 0; Array.prototype.forEach.call(document.querySelectorAll("[data-v]"), function (x) { x.setAttribute("aria-pressed", String(x === b)); }); render(); }
    else if (b.dataset.l) { lvl = b.dataset.l; load(); }
    else if (b.id === "prev") { page--; render(); } else if (b.id === "next") { page++; render(); }
    else if (b.id === "xl") {
      b.disabled = true; var old = b.textContent; b.textContent = "Preparing…";
      fetch(API + "/export?" + qs(), { credentials: "same-origin" }).then(function (r) {
        if (!r.ok) return r.json().then(function (j) { throw new Error(j.detail || "Download failed"); });
        var cd = r.headers.get("Content-Disposition") || "", m = /filename="([^"]+)"/.exec(cd);
        return r.blob().then(function (bl) { var a = document.createElement("a"); a.href = URL.createObjectURL(bl); a.download = m ? m[1] : "Merchandise_Issues.xlsx"; a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000); });
      }).catch(function (e) { alert(e.message); }).then(function () { b.disabled = false; b.textContent = old; });
    }
  });
  $("from").addEventListener("change", load); $("to").addEventListener("change", load);
  $("q").addEventListener("input", function () { page = 0; render(); });
  var u0 = new URL(location.href);
  vw = (u0.searchParams.get("view") || "HO").toUpperCase() === "STORE" ? "STORE" : "HO";
  get(API + "/meta?view=" + vw).then(function (m) {
    M = m; lvl = M.levels[0];
    if (vw === "STORE") { $("h1").textContent = "MERCHANDISE ISSUES · STORE WISE"; document.title = "MERCHANDISE ISSUES · STORE WISE · V2Pulse"; }
    $("from").value = u0.searchParams.get("frm") || M.first_day; $("to").value = u0.searchParams.get("to") || M.last_day;
    if (M.loaded_at) $("src").textContent = "Karma issues that went to B&M SUPPORT · Central › KARMA › All Issues, Karma copy of " + M.loaded_at + " IST (issues to " + M.last_day + ")";
    tiles();
    var sc = document.createElement("script"); sc.src = "/theme/hier-filter.js";
    sc.onload = function () { HierFilter.mount($("hfbar"), { onChange: function () { load(); } }).then(load, load); };
    sc.onerror = load; document.head.appendChild(sc);
  }).catch(function (e) { $("wrap").innerHTML = '<div class="err">' + esc(e.message) + "</div>"; });
})();
