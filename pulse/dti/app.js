/* DISCOUNT TABLE IMPLEMENTATION page (pulse/dti/index.html, dti.py), 24-Dec-2026. */
(function () {
  var API = "/api/v1/discount-table", M = null, D = null, page = 0, PER = 200, seq = 0, flt = {}, srt = null, pop = null;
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
  function key(v) { return v == null ? "" : String(v); }
  function gparams() {
    return (Object.keys(flt).length ? "&f=" + encodeURIComponent(JSON.stringify(flt)) : "") + (srt ? "&s=" + srt[0] + ":" + srt[1] : "");
  }
  // rows passing the status / search boxes and the grid filters (except column `skip`, for that column's value list)
  function pass(skip) {
    var q = $("q").value.trim().toLowerCase(), st = $("st").value, out = [], sets = {};
    Object.keys(flt).forEach(function (c) { if (Number(c) !== skip) sets[c] = new Set(flt[c]); });
    D.rows.forEach(function (r, i) {
      if (st && r[D.flr_at - 11] !== st) return;
      if (q && [r[1], r[2], r[3], r[4], r[5], r[6], r[D.flr_at - 4], r[D.flr_at - 3]].join(" ").toLowerCase().indexOf(q) < 0) return;
      for (var c in sets) if (!sets[c].has(key(r[c]))) return;
      out.push(i);
    });
    return out;
  }
  // sort as the server's export: numbers (ascending), then text A to Z, blanks last; Z to A reverses all but the blanks
  function cmp(a, b) {
    var na = typeof a === "number", nb = typeof b === "number";
    if (na && nb) return a - b;
    if (na) return -1; if (nb) return 1;
    a = String(a).toLowerCase(); b = String(b).toLowerCase();
    return a < b ? -1 : a > b ? 1 : 0;
  }
  function shown() {
    var idx = pass(-1);
    if (srt) {
      var c = srt[0], d = srt[1] === "d" ? -1 : 1, blank = function (i) { var v = D.rows[i][c]; return v === "" || v == null; };
      var full = idx.filter(function (i) { return !blank(i); }), empty = idx.filter(blank);
      full.sort(function (x, y) { return d * cmp(D.rows[x][c], D.rows[y][c]) || (x - y) * d; });
      idx = full.concat(empty);
    }
    return idx;
  }
  function closePop() { if (pop) { pop.remove(); pop = null; } }
  function openPop(btn) {
    closePop();
    var col = Number(btn.dataset.col), name = btn.dataset.name, sel = flt[col] ? new Set(flt[col]) : null, counts = {};
    pass(col).forEach(function (i) { var k = key(D.rows[i][col]); counts[k] = (counts[k] || 0) + 1; });
    if (sel) flt[col].forEach(function (k) { if (!(k in counts)) counts[k] = 0; });
    var vals = Object.keys(counts).sort(function (a, b) {
      if (a === "") return 1; if (b === "") return -1;
      var x = Number(a), y = Number(b), nx = a.trim() !== "" && isFinite(x), ny = b.trim() !== "" && isFinite(y);
      return nx && ny ? x - y : nx ? -1 : ny ? 1 : cmp(a, b);
    });
    pop = document.createElement("div"); pop.className = "fpop"; pop.setAttribute("role", "dialog"); pop.setAttribute("aria-label", "Filter " + name); pop._col = col;
    pop.innerHTML = '<div class="fh">' + esc(name) + "</div>" +
      '<button type="button" class="fm" data-a="a"' + (srt && srt[0] === col && srt[1] === "a" ? ' aria-pressed="true"' : "") + ">↑ Sort A to Z</button>" +
      '<button type="button" class="fm" data-a="d"' + (srt && srt[0] === col && srt[1] === "d" ? ' aria-pressed="true"' : "") + ">↓ Sort Z to A</button>" +
      (srt ? '<button type="button" class="fm" data-a="ns">Clear sort</button>' : "") +
      '<input type="search" class="fs" placeholder="Search" aria-label="Search values">' +
      '<label class="fa"><input type="checkbox" class="fall"> (Select all)</label><div class="fl">' +
      (vals.map(function (v) {
        return '<label class="fv"><input type="checkbox" value="' + esc(v) + '"' + (!sel || sel.has(v) ? " checked" : "") + "> <span>" +
          esc(v === "" ? "(Blanks)" : v) + "</span><em>" + nf(counts[v]) + "</em></label>";
      }).join("") || '<div class="na">No values.</div>') + "</div>" +
      '<div class="fbt"><button type="button" class="fclr">Clear filter</button><span class="sp"></span>' +
      '<button type="button" class="fcan">Cancel</button><button type="button" class="fok">OK</button></div>';
    document.body.appendChild(pop);
    var r = btn.getBoundingClientRect(), w = 280;
    pop.style.left = Math.max(8, Math.min(r.left, window.innerWidth - w - 8)) + "px";
    pop.style.top = Math.max(8, Math.min(r.bottom + 4, window.innerHeight - 460)) + "px";
    var boxes = function (vis) { return Array.prototype.filter.call(pop.querySelectorAll(".fv"), function (l) { return !vis || !l.hidden; }).map(function (l) { return l.querySelector("input"); }); };
    var sync = function () { var b = boxes(true), a = pop.querySelector(".fall"); a.checked = b.length > 0 && b.every(function (x) { return x.checked; }); a.indeterminate = !a.checked && b.some(function (x) { return x.checked; }); };
    pop.querySelector(".fs").addEventListener("input", function () {
      var t = this.value.trim().toLowerCase();
      Array.prototype.forEach.call(pop.querySelectorAll(".fv"), function (l) { l.hidden = !!t && l.querySelector("span").textContent.toLowerCase().indexOf(t) < 0; });
      sync();
    });
    pop.querySelector(".fall").addEventListener("change", function () { var on = this.checked; boxes(true).forEach(function (x) { x.checked = on; }); });
    pop.querySelector(".fl").addEventListener("change", sync);
    pop.querySelector(".fcan").addEventListener("click", closePop);
    pop.querySelector(".fclr").addEventListener("click", function () { delete flt[col]; closePop(); page = 0; render(); });
    pop.querySelector(".fok").addEventListener("click", function () {
      var all = boxes(false), searching = pop.querySelector(".fs").value.trim();
      // as in Excel: with a search typed, only the ticked values that are shown
      var v = all.filter(function (x) { return x.checked && (!searching || !x.parentNode.hidden); }).map(function (x) { return x.value; });
      if (!searching && v.length === all.length) delete flt[col]; else flt[col] = v;
      closePop(); page = 0; render();
    });
    Array.prototype.forEach.call(pop.querySelectorAll(".fm"), function (b) {
      b.addEventListener("click", function () { var a = b.dataset.a; srt = a === "ns" ? null : [col, a]; closePop(); page = 0; render(); });
    });
    pop.addEventListener("keydown", function (e) { if (e.key === "Escape") closePop(); if (e.key === "Enter" && e.target.classList.contains("fs")) pop.querySelector(".fok").click(); });
    sync(); pop.querySelector(".fs").focus();
  }
  function render() {
    if (!D) return;
    var idx = shown(), n = idx.length, ncol = D.rows.length ? D.rows[0].length : 0, html = "<table><thead>";
    D.header.forEach(function (hr) {
      html += "<tr>" + hr.map(function (c) {
        var fb = c.c == null ? "" : ' <button type="button" class="fb' + (flt[c.c] || (srt && srt[0] === c.c) ? " on" : "") + '" data-col="' + c.c +
          '" data-name="' + esc(c.name) + '" title="Filter / sort ' + esc(c.name) + '" aria-label="Filter ' + esc(c.name) + '">' +
          (srt && srt[0] === c.c ? (srt[1] === "a" ? "↑" : "↓") : "▾") + "</button>";
        return '<th colspan="' + c.cs + '" rowspan="' + c.rs + '"><span class="hd">' + esc(c.t) + fb + "</span></th>";
      }).join("") + "</tr>";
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
    var nfl = Object.keys(flt).length;
    $("stat").textContent = nf(n) + " of " + nf(D.rows.length) + " rows" + (nfl ? " · " + nfl + " grid filter" + (nfl > 1 ? "s" : "") : "") +
      (pages > 1 ? " · page " + (page + 1) + " of " + pages : "");
    $("clr").hidden = !nfl && !srt;
    $("prev").disabled = page <= 0; $("next").disabled = page >= pages - 1;
  }
  function load() {
    var my = ++seq; D = null; tiles(); keep();
    $("wrap").innerHTML = '<div class="na">Loading…</div>'; $("xl").disabled = true;
    get(API + "/data?" + qs()).then(function (d) {
      if (my !== seq) return;
      D = d; page = 0;
      // a grid filter on a discount table column that is not there any more (other divisions) is dropped
      var ncol = d.rows.length ? d.rows[0].length : 0;
      Object.keys(flt).forEach(function (c) { if (Number(c) >= ncol) delete flt[c]; });
      if (srt && srt[0] >= ncol) srt = null;
      tiles(); render(); $("xl").disabled = !d.rows.length;
    }).catch(function (e) { if (my === seq) $("wrap").innerHTML = '<div class="err">' + esc(e.message) + "</div>"; });
  }
  function mtd() { var f = M.today.slice(0, 8) + "01"; return f < M.first_day ? M.first_day : f; }
  function quick(k) { $("from").value = k === "MTD" ? mtd() : M.today; $("to").value = M.today; load(); }
  document.addEventListener("click", function (e) {
    var fbt = e.target.closest(".fb");
    if (fbt) { e.stopPropagation(); if (pop && pop._col === Number(fbt.dataset.col)) { closePop(); return; } openPop(fbt); return; }
    if (pop && !pop.contains(e.target)) closePop();
    var b = e.target.closest("button"); if (!b || (pop && pop.contains(b))) return;
    if (b.id === "clr") { flt = {}; srt = null; page = 0; render(); }
    else if (b.dataset.q) quick(b.dataset.q);
    else if (b.id === "prev") { page--; render(); } else if (b.id === "next") { page++; render(); }
    else if (b.id === "xl") {
      b.disabled = true; var old = b.textContent; b.textContent = "Preparing…";
      fetch(API + "/export?" + qs() + gparams(), { credentials: "same-origin" }).then(function (r) {
        if (!r.ok) return r.json().then(function (j) { throw new Error(j.detail || "Download failed"); });
        var cd = r.headers.get("Content-Disposition") || "", m = /filename="([^"]+)"/.exec(cd);
        return r.blob().then(function (bl) { var a = document.createElement("a"); a.href = URL.createObjectURL(bl); a.download = m ? m[1] : "DISCOUNT_TABLE.xlsx"; a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000); });
      }).catch(function (e) { alert(e.message); }).then(function () { b.disabled = false; b.textContent = old; });
    }
  });
  $("from").addEventListener("change", load); $("to").addEventListener("change", load);
  $("q").addEventListener("input", function () { page = 0; render(); });
  $("wrap").addEventListener("scroll", closePop); window.addEventListener("resize", closePop);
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
