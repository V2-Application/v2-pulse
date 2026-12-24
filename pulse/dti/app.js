/* DISCOUNT TABLE IMPLEMENTATION page (pulse/dti/index.html, dti.py), 24-Dec-2026. */
(function () {
  var API = "/api/v1/discount-table", M = null, D = null, page = 0, PER = 200, seq = 0;
  var $ = function (id) { return document.getElementById(id); };
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function nf(n) { return n == null || n === "" ? "" : Number(n).toLocaleString("en-IN"); }
  function hs() { return window.HierFilter ? HierFilter.scope() : ""; }
  function qs() { var h = hs(); return "frm=" + $("from").value + "&to=" + $("to").value + (h ? "&h=" + encodeURIComponent(h) : ""); }
  function keep() {
    var u = new URL(location.href); u.searchParams.set("frm", $("from").value); u.searchParams.set("to", $("to").value);
    history.replaceState(null, "", u.pathname + u.search);
  }
  function get(url) {
    return fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (r.status === 401) { location.href = "/login?next=" + encodeURIComponent(location.pathname + location.search); throw new Error("Sign in"); }
      return r.json().then(function (j) { if (!r.ok) throw new Error(j.detail || ("Error " + r.status)); return j; });
    });
  }
  function tiles() {
    var s = D ? D.summary : {}, k = [["assigned", "Assigned stores"], ["filled_stores", "Filled stores"], ["not_filled", "Not filled"],
      ["submissions", "Checklists"], ["floor_rows", "Floor rows"]];
    $("tiles").innerHTML = k.map(function (x) { return '<div class="tile"><div class="k">' + x[1] + '</div><div class="v">' + (D ? nf(s[x[0]] || 0) : "…") + "</div></div>"; }).join("");
    document.querySelectorAll("[data-q]").forEach(function (b) {
      var t = M.today, on = $("to").value === t && ((b.dataset.q === "TD" && $("from").value === t) || (b.dataset.q === "MTD" && $("from").value === mtd()));
      b.setAttribute("aria-pressed", String(!!on));
    });
  }
  function shown() {
    var q = $("q").value.trim().toLowerCase(), st = $("st").value, out = [];
    D.rows.forEach(function (r, i) {
      if (st && r[D.flr_at - 11] !== st) return;
      if (q && [r[1], r[2], r[3], r[4], r[5], r[6], r[D.flr_at - 4], r[D.flr_at - 3]].join(" ").toLowerCase().indexOf(q) < 0) return;
      out.push(i);
    });
    return out;
  }
  function render() {
    if (!D) return;
    var idx = shown(), n = idx.length, ncol = D.rows.length ? D.rows[0].length : 0, html = "<table><thead>";
    D.header.forEach(function (hr) {
      html += "<tr>" + hr.map(function (c) { return '<th colspan="' + c.cs + '" rowspan="' + c.rs + '">' + esc(c.t) + "</th>"; }).join("") + "</tr>";
    });
    html += "</thead><tbody>";
    // TOTAL of the rows shown: number columns (scores, questions, the discount table cells)
    var tot = [], numCol = function (j) { return (j >= D.num_from && j <= D.num_from + 5) || (j > D.flr_at && j < ncol - 3); };
    idx.forEach(function (i) { D.rows[i].forEach(function (v, j) { if (numCol(j) && typeof v === "number") tot[j] = (tot[j] || 0) + v; }); });
    html += '<tr class="tot">';
    for (var j = 0; j < ncol; j++) html += j === 0 ? "<td>TOTAL</td>" : '<td class="n">' + (numCol(j) && tot[j] != null && j !== D.num_from + 5 ? nf(Math.round(tot[j] * 100) / 100) : "") + "</td>";
    html += "</tr>";
    var pages = Math.max(1, Math.ceil(n / PER));
    if (page >= pages) page = pages - 1;
    idx.slice(page * PER, (page + 1) * PER).forEach(function (i) {
      var r = D.rows[i], link = D.links[i];
      html += '<tr class="' + (r[D.flr_at - 11] === "Not Filled" ? "nf" : "") + '">' + r.map(function (v, j) {
        if (j === ncol - 3 && link) return '<td><a href="' + esc(link) + '" target="_blank" rel="noopener">' + esc(v) + "</a></td>";
        if (typeof v === "number") return '<td class="n">' + v + "</td>";
        return '<td class="t" title="' + esc(v) + '">' + esc(v) + "</td>";
      }).join("") + "</tr>";
    });
    html += "</tbody></table>";
    $("wrap").innerHTML = html;
    var th = $("wrap").querySelectorAll("thead tr");
    if (th.length === 3) {
      var a = th[0].getBoundingClientRect().height, b = th[1].getBoundingClientRect().height, c = th[2].getBoundingClientRect().height;
      $("wrap").style.setProperty("--h1", a + "px"); $("wrap").style.setProperty("--h2", (a + b) + "px"); $("wrap").style.setProperty("--h3", (a + b + c) + "px");
    }
    $("stat").textContent = nf(n) + " rows" + (pages > 1 ? " · page " + (page + 1) + " of " + pages : "");
    $("prev").disabled = page <= 0; $("next").disabled = page >= pages - 1;
  }
  function load() {
    var my = ++seq; D = null; tiles(); keep();
    $("wrap").innerHTML = '<div class="na">Loading…</div>'; $("xl").disabled = true;
    get(API + "/data?" + qs()).then(function (d) {
      if (my !== seq) return;
      D = d; page = 0; tiles(); render(); $("xl").disabled = !d.rows.length;
    }).catch(function (e) { if (my === seq) $("wrap").innerHTML = '<div class="err">' + esc(e.message) + "</div>"; });
  }
  function mtd() { var f = M.today.slice(0, 8) + "01"; return f < M.first_day ? M.first_day : f; }
  function quick(k) { $("from").value = k === "MTD" ? mtd() : M.today; $("to").value = M.today; load(); }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("button"); if (!b) return;
    if (b.dataset.q) quick(b.dataset.q);
    else if (b.id === "prev") { page--; render(); } else if (b.id === "next") { page++; render(); }
    else if (b.id === "xl") {
      b.disabled = true; var old = b.textContent; b.textContent = "Preparing…";
      fetch(API + "/export?" + qs(), { credentials: "same-origin" }).then(function (r) {
        if (!r.ok) return r.json().then(function (j) { throw new Error(j.detail || "Download failed"); });
        var cd = r.headers.get("Content-Disposition") || "", m = /filename="([^"]+)"/.exec(cd);
        return r.blob().then(function (bl) { var a = document.createElement("a"); a.href = URL.createObjectURL(bl); a.download = m ? m[1] : "DISCOUNT_TABLE.xlsx"; a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000); });
      }).catch(function (e) { alert(e.message); }).then(function () { b.disabled = false; b.textContent = old; });
    }
  });
  $("from").addEventListener("change", load); $("to").addEventListener("change", load);
  $("q").addEventListener("input", function () { page = 0; render(); });
  $("st").addEventListener("change", function () { page = 0; render(); });
  get(API + "/meta").then(function (m) {
    M = m;
    var u = new URL(location.href);
    $("from").value = u.searchParams.get("frm") || M.today; $("to").value = u.searchParams.get("to") || M.today;
    $("from").min = $("to").min = M.first_day; $("from").max = $("to").max = M.today;
    if (M.loaded_at) $("src").textContent = "Retail app Karma checklist · Summarized Report (group-wise) · copied every 2 hours (last copy " + M.loaded_at + " IST)";
    tiles();
    var sc = document.createElement("script"); sc.src = "/theme/hier-filter.js";
    sc.onload = function () { HierFilter.mount($("hfbar"), { onChange: function () { load(); } }).then(load, load); };
    sc.onerror = load; document.head.appendChild(sc);
  }).catch(function (e) { $("wrap").innerHTML = '<div class="err">' + esc(e.message) + "</div>"; });
})();
