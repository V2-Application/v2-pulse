/* Retail Support > MASTER one-liners (31-Dec-2026, V64150). Every figure comes counted from /api/v1/rs-master-oneliner/<code> for the filters
   chosen, so the cards, the charts and the table always agree. The Filter button (rsmp/rs-filter.js) keeps any values of any grouping; a click
   on a chart bar, a card or a table row opens its stores. A row = [value, store name, stores, records, sums...]. */
(function () {
  var CODE = decodeURIComponent(location.pathname.split("/").pop()), API = "/api/v1/rs-master-oneliner/" + encodeURIComponent(CODE);
  var $ = function (id) { return document.getElementById(id); }, BLANK = "(Blanks)", MAXBARS = 12;
  var all = null, d = null, flt = {}, tab = 0, sort = null, shown = 100, seq = 0;

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function fmt(x) { return x == null ? "-" : Number(x).toLocaleString("en-IN", { maximumFractionDigits: Math.abs(x) < 100 && x % 1 ? 2 : 0 }); }
  function get(f) {
    return fetch(API + (Object.keys(f).length ? "?f=" + encodeURIComponent(JSON.stringify(f)) : ""), { credentials: "same-origin" }).then(function (r) {
      if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
      return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok) throw new Error(j.detail || "Could not load (" + r.status + ")."); return j; });
    });
  }
  function load() {
    var my = ++seq;
    return get(flt).then(function (j) { if (my !== seq) return; d = j; if (!all) { all = j; head(); } shown = 100; draw(); })
      .catch(function (e) { if (my !== seq) return; $("cards").innerHTML = $("ol-charts").innerHTML = ""; $("list").innerHTML = '<div class="ol-err">' + esc(e.message) + "</div>"; if (!all) $("sub").textContent = ""; });
  }
  function head() {
    document.title = d.name + " - One liner · V2Pulse";
    $("h1").textContent = d.name + " - One liner"; $("cr").textContent = d.name + " - ONE LINER";
    if (d.folder) { $("cf").textContent = d.folder[1]; $("cf").href = "/reports?tree=custom%3Aretailsupport&folder=" + d.folder[0]; $("cf").hidden = $("cs").hidden = false; }
    $("det").href = d.detail; $("det").hidden = false;
    $("sub").innerHTML = "<span>Data read <b>" + esc(new Date(d.as_of).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })) + "</b></span>" +
      (d.latest ? "<span>Month / version <b>" + esc(d.latest.slice(0, 10)) + "</b></span>" : "") + (d.scope ? "<span>Your sites: <b>" + esc(d.scope) + "</b></span>" : "");
  }
  function heads(g) { return [g.label].concat(g.store ? ["NAME"] : [d.unit], ["RECORDS"], d.sums.map(function (s) { return s[0]; })); }
  function cells(g, r) { return [r[0], g.store ? r[1] : r[2]].concat(r.slice(3)); }

  function draw() {
    var t = d.total || [], cs = [[d.unit, t[2]], ["RECORDS", t[3]]].concat(d.sums.map(function (s, i) { return [s[0], t[4 + i]]; }));
    var nf = Object.keys(flt).length;
    $("bar").innerHTML = '<button type="button" class="ol-btn pri" id="flt"><span aria-hidden="true">▽</span> Filter' + (nf ? " (" + nf + ")" : "") + "</button>" + all.groups.map(function (g) {
      var on = flt[g.col], vs = g.rows.map(function (r) { return r[0]; }).sort(function (a, b) { return !a - !b || a.localeCompare(b, "en", { numeric: true }); });
      return '<label class="ol-chip' + (on ? " on" : "") + '">' + esc(g.label) + ': <select data-c="' + esc(g.col) + '"><option value="">All</option>' + (on && on.length > 1 ? '<option value="*" selected>' + on.length + " selected</option>" : "") +
        vs.map(function (v) { return '<option value="=' + esc(v) + '"' + (on && on.length === 1 && on[0] === v ? " selected" : "") + ">" + esc(v || BLANK) + "</option>"; }).join("") + "</select></label>";
    }).join("") + '<button type="button" class="ol-clear" id="clr"' + (Object.keys(flt).length ? "" : " disabled") + ">Clear filters</button>" +
      '<span class="ol-show">Showing: <b>' + fmt(t[3] || 0) + " of " + fmt((all.total || [])[3] || 0) + " records</b></span>";
    $("cards").innerHTML = cs.map(function (c) { return '<div class="ol-card" role="button" tabindex="0" title="' + esc(c[0]) + ': click for the details"><div class="l">' + esc(c[0]) + '</div><div class="v">' + fmt(c[1]) + "</div></div>"; }).join("");
    charts(); table();
  }
  function charts() {   // one per grouping: its stores (records where a store repeats per value would hide the size)
    $("ol-charts").innerHTML = d.groups.slice(0, -1).filter(function (g, i) { return all.groups[i].rows.length > 1; }).map(function (g) {   // one value only: nothing to compare
      var L = g.rows.slice().sort(function (a, b) { return b[2] - a[2] || b[3] - a[3]; }), top = L.slice(0, MAXBARS), mx = Math.max.apply(null, top.map(function (r) { return r[2]; }).concat([1]));
      return '<section class="ic"><h2>' + esc(d.unit + " BY " + g.label) + '</h2><div class="ic-s">' + (L.length > MAXBARS ? "Highest " + MAXBARS + " of " + L.length : "Highest first") + "</div>" +
        (top.map(function (r) {
          return '<button type="button" class="ic-r" data-c="' + esc(g.col) + '" data-v="' + esc(r[0]) + '" title="' + esc((r[0] || BLANK) + ": " + fmt(r[2]) + " " + d.unit.toLowerCase() + ", " + fmt(r[3]) + " records. Click for the details") +
            '"><span class="n">' + esc(r[0] || BLANK) + '</span><span class="ic-sb"><b style="left:0;width:' + (r[2] / mx * 100).toFixed(2) + '%"></b></span><span class="v">' + fmt(r[2]) + "</span></button>";
        }).join("") || '<div class="ic-na">Nothing to show for this selection.</div>') + "</section>";
    }).join("");
  }
  function sorted(g) {
    var L = g.rows.map(function (r) { return cells(g, r); });
    if (sort) L.sort(function (a, b) {
      var x = a[sort[0]], y = b[sort[0]];
      if (x == null || x === "" || y == null || y === "") return (x == null || x === "") - (y == null || y === "");
      return (sort[1] ? -1 : 1) * (typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "en", { numeric: true }));
    });
    return L;
  }
  function table() {
    var g = d.groups[tab], H = heads(g), L = sorted(g), isN = function (i) { return i > 1 || (i === 1 && !g.store); }, t = d.total && cells(g, d.total);
    if (t) { t[0] = "TOTAL"; if (g.store) t[1] = fmt(d.total[2]) + " " + d.unit.toLowerCase(); }
    var td = function (v, i) { return '<td class="' + (isN(i) ? "n" + (v < 0 ? " neg" : "") : "") + '" title="' + esc(isN(i) ? "" : v) + '">' + esc(isN(i) ? fmt(v) : v || (i ? "" : BLANK)) + "</td>"; };
    $("list").innerHTML = '<div class="ol-bh"><h2>One liner</h2><span class="ol-n">' + fmt(Math.min(shown, L.length)) + " of " + fmt(L.length) + ' rows</span></div><nav class="ol-tabs" aria-label="Group by">' +
      d.groups.map(function (x, i) { return '<button type="button" data-t="' + i + '" aria-pressed="' + (i === tab) + '">' + esc(x.label) + " WISE</button>"; }).join("") + "</nav>" +
      '<div class="ol-tw"><table class="ol-t"><thead><tr>' + H.map(function (h, i) { return '<th class="' + (isN(i) ? "n" : "") + '"><button type="button" data-s="' + i + '">' + esc(h) + (sort && sort[0] === i ? '<span class="ar">' + (sort[1] ? "▼" : "▲") + "</span>" : "") + "</button></th>"; }).join("") +
      "</tr></thead><tbody>" + (t && L.length ? '<tr class="tot">' + t.map(td).join("") + "</tr>" : "") + L.slice(0, shown).map(function (r) { return "<tr" + (g.store ? "" : ' data-v="' + esc(r[0]) + '" class="go" title="Click for the details"') + ">" + r.map(td).join("") + "</tr>"; }).join("") + "</tbody></table></div>" +
      (L.length ? "" : '<div class="ol-na">No rows for this selection.</div>') + (L.length > shown ? '<div class="ol-more"><button type="button" class="ol-btn" id="more">Show more</button></div>' : "");
  }
  function pick(c, v) { if (v === null) delete flt[c]; else flt[c] = [v]; load(); }
  function details(g, v) {   // the stores (the last grouping) of one value, or of the whole page (no g)
    var f = {}, last = d.groups[d.groups.length - 1], H = heads(last); Object.keys(flt).forEach(function (k) { f[k] = flt[k]; });
    if (g) f[g.col] = [v];
    var r = g ? g.rows.filter(function (x) { return x[0] === v; })[0] : d.total; if (!r) return;
    var cols = H.map(function (h, i) { return { name: h, fmt: i > 1 || (i === 1 && !last.store) ? "num" : "text" }; });
    RSF.details({
      title: g ? g.label + " · " + (v || BLANK) : "ALL " + last.label + "S",
      sub: d.name + (nfText() ? " · " + nfText() : ""),
      stats: [[d.unit, fmt(r[2])], ["RECORDS", fmt(r[3])]].concat(d.sums.map(function (s, i) { return [s[0], fmt(r[4 + i])]; })),
      get: function (off) {
        return (g ? get(f) : Promise.resolve(d)).then(function (j) {
          var L = j.groups[j.groups.length - 1].rows.map(function (x) { return cells(last, x); });
          return { columns: cols, rows: L.slice(off, off + 200), total: L.length };
        });
      },
      filter: g ? function () { pick(g.col, v); window.scrollTo(0, 0); } : null,
      report: d.detail ? { href: d.detail, text: "Open detailed report" } : null
    });
  }
  function nfText() { return Object.keys(flt).map(function (k) { var g = all.groups.filter(function (x) { return x.col === k; })[0]; return (g ? g.label : k) + ": " + (flt[k].length > 2 ? flt[k].length + " selected" : flt[k].map(function (v) { return v || BLANK; }).join(", ")); }).join(" · "); }
  function filter() {
    RSF.panel({ cols: all.groups.map(function (g) { return { id: g.col, name: g.label, group: "" }; }), sel: flt,
      values: function (id, rest) {   // counted under the other columns' picks
        return get(rest).then(function (j) { return { values: j.groups.filter(function (g) { return g.col === id; })[0].rows.map(function (r) { return [r[0], r[3]]; }).sort(function (a, b) { return a[0].localeCompare(b[0], "en", { numeric: true }); }) }; });
      },
      apply: function (s) { flt = s; load(); } });
  }
  $("bar").addEventListener("change", function (e) { var c = e.target.getAttribute("data-c"); if (c && e.target.value !== "*") pick(c, e.target.value ? e.target.value.slice(1) : null); });
  $("bar").addEventListener("click", function (e) { if (e.target.id === "clr") { flt = {}; load(); } else if (e.target.closest("#flt")) filter(); });
  $("cards").addEventListener("click", function (e) { if (d && e.target.closest(".ol-card")) details(); });
  $("cards").addEventListener("keydown", function (e) { if (d && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); details(); } });
  $("ol-charts").addEventListener("click", function (e) {
    var b = e.target.closest("button[data-c]"); if (!b) return;
    details(d.groups.filter(function (g) { return g.col === b.getAttribute("data-c"); })[0], b.getAttribute("data-v"));
  });
  $("list").addEventListener("click", function (e) {
    var b = e.target.closest("button"), tr = e.target.closest("tr[data-v]"); if (!b && tr) return details(d.groups[tab], tr.getAttribute("data-v")); if (!b) return;
    if (b.id === "more") shown += 300;
    else if (b.hasAttribute("data-t")) { tab = +b.getAttribute("data-t"); sort = null; shown = 100; }
    else { var i = +b.getAttribute("data-s"); sort = sort && sort[0] === i ? [i, !sort[1]] : [i, i > 1]; }
    table();
  });
  $("csv").onclick = function () {
    if (!d) return;
    var g = d.groups[tab], q = function (v) { v = v == null ? "" : String(v); if (/^[=+@\t\r]/.test(v) || (/^-/.test(v) && isNaN(v))) v = "'" + v; return '"' + v.replace(/"/g, '""') + '"'; };
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + [heads(g)].concat(sorted(g)).map(function (r) { return r.map(q).join(","); }).join("\r\n")], { type: "text/csv" }));
    a.download = (d.name + " - ONE LINER - " + g.label).replace(/[^\w -]+/g, "") + ".csv"; a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
  };
  $("copy").onclick = function () {
    var b = this;
    (navigator.clipboard ? navigator.clipboard.writeText(location.href) : Promise.reject()).then(function () { b.textContent = "Copied"; }, function () { b.textContent = "Copy failed"; });
    setTimeout(function () { b.textContent = "Copy link"; }, 1600);
  };
  load();
})();
