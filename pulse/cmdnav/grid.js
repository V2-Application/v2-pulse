/* The grid of the commandant sheets (/commandant-nav, /commandant-tcode): filter on every column, sort, show / hide and resize columns, Excel.
   CommandantGrid(cfg): id (storage prefix), sheet, cols, api, unit, search, title, file, denied, line (column with a line between its groups),
   optional (columns left out when the sheet has nothing in them), tabs (the sheets to switch between; default T1 / T2, [] = none).
   template (true = Export Excel works with no rows too: the empty sheet, to fill in and send back).
   cols: key, heading, group heading, kind: t = text, w = text that wraps, c = centred, d = date, n = number, name = the frozen column,
   f = folder link, r = report links. */
window.CommandantGrid = function (cfg) {
  "use strict";
  var BLANK = "(Blank)", YES = "Available", NO = "Not in Pulse";
  var COLS = cfg.cols, sheet = cfg.sheet, data = [];
  var KCOLS = cfg.id + ".hidden", KWID = cfg.id + ".widths", KVIEW = cfg.id + ".view." + sheet;   // columns: kept in this browser; filters and sort: kept in this tab, per sheet
  var $ = function (id) { return document.getElementById(id); };
  function load(store, k, d) { try { return JSON.parse(store.getItem(k)) || d; } catch (e) { return d; } }
  function save(store, k, v) { try { store.setItem(k, JSON.stringify(v)); } catch (e) { /* private window: not kept */ } }
  function col(k) { return COLS.filter(function (c) { return c[0] === k; })[0]; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
  // links must be same-site paths or http(s)
  function safeUrl(u) { u = String(u == null ? "" : u).trim(); return /^(\/(?![\/\\])|https?:\/\/)/i.test(u) ? u : "#"; }
  function day(s) { var m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(s || ""); return m ? m[3] + "-" + m[2] + "-" + m[1] : s; }
  function txt(v, c) { return c[3] === "d" ? day(v) : v; }   // a value as it is shown
  function label(c) { return (c[2].trim() ? c[2] + " - " : "") + (c[3] === "f" ? "HL (FOLDER)" : c[1]); }

  $("grid").innerHTML =
    '<div class="bar"><span id="tabs"></span><input id="q" type="search" placeholder="' + esc(cfg.search) + '" aria-label="Search">' +
    (cfg.filterButton ? '<button type="button" class="btn" id="flt" disabled>▽ Filter</button>' : "") +
    '<button type="button" class="btn" id="cols" aria-haspopup="dialog" aria-expanded="false">Columns</button><button type="button" class="btn" id="clear" disabled title="Remove every filter, the search and the sort">Clear filters</button>' +
    '<button type="button" class="btn" id="xl" disabled title="The rows and columns shown, with their links">Export Excel</button><span class="muted" id="stat" role="status"></span><span class="err" id="xerr" role="alert"></span></div>' +
    '<div class="chips" id="chips"></div>' +
    '<div class="wrap">' +
    '<table id="tbl">' +
    '<colgroup id="cg"></colgroup>' +
    '<thead id="head"></thead>' +
    '<tbody id="rows"><tr><td colspan="' + COLS.length + '" class="msg">Loading…</td></tr></tbody>' +
    '</table>' +
    '</div>';
  document.body.insertAdjacentHTML("beforeend",
    '<div class="pop" id="fp" role="dialog" aria-labelledby="ft" hidden>' +
    '<h2 id="ft"></h2>' +
    '<div class="row"><button type="button" class="btn" id="fasc">Sort A → Z</button><button type="button" class="btn" id="fdesc">Sort Z → A</button></div>' +
    '<input id="fs" type="search" placeholder="Search values" aria-label="Search values">' +
    '<label><input type="checkbox" id="fall"><span>Select all</span></label>' +
    '<div class="list" id="fl"></div>' +
    '<div class="row"><button type="button" class="btn main" id="fok">Apply</button><button type="button" class="btn" id="frm">Clear</button><button type="button" class="btn" id="fcx">Cancel</button></div>' +
    '</div>' +
    '<div class="pop" id="cp" role="dialog" aria-labelledby="ct" hidden>' +
    '<h2 id="ct">Show or hide columns</h2>' +
    '<div class="list" id="cl"></div>' +
    '<div class="row"><button type="button" class="btn" id="call">Show all</button><button type="button" class="btn" id="cw" title="Back to the automatic widths">Reset widths</button><button type="button" class="btn main" id="cdone">Done</button></div>' +
    '</div>' +
    '<dialog id="dlg" aria-labelledby="dt"><div class="dh"><h2 id="dt"></h2><button type="button" id="dx">Close</button></div><ul id="dl"></ul></dialog>');

  var hidden = load(localStorage, KCOLS, []), view = load(sessionStorage, KVIEW, {});
  hidden = Array.isArray(hidden) ? hidden.filter(function (k) { return col(k) && col(k)[3] !== "name"; }) : [];
  var filt = {}, sort = view.sort && col(view.sort.k) ? view.sort : null, open = null;
  Object.keys(view.filt || {}).forEach(function (k) { if (col(k) && Array.isArray(view.filt[k])) filt[k] = view.filt[k]; });
  $("q").value = view.q || "";
  // column widths in px, {} = fitted by the browser; the first change fixes every column so only the dragged one moves
  var MINW = 44, MAXW = 900, wid = {}, w0 = load(localStorage, KWID, {});
  COLS.forEach(function (c) { if (w0[c[0]] >= MINW && w0[c[0]] <= MAXW) wid[c[0]] = +w0[c[0]]; });

  function shownCols() { return COLS.filter(function (c) { return hidden.indexOf(c[0]) < 0; }); }
  function val(r, c) {   // what the column's filter lists
    if (c[3] === "f") return r.folder ? YES : NO;
    if (c[3] === "r") return r[c[0]].length ? YES : NO;
    return r[c[0]] === "" || r[c[0]] == null ? BLANK : String(r[c[0]]);
  }
  function hit(r, skip) {
    var q = $("q").value.trim().toLowerCase();
    return Object.keys(filt).every(function (k) { return k === skip || filt[k].indexOf(val(r, col(k))) >= 0; }) &&
      (!q || COLS.map(function (c) { return c[3] === "r" ? r[c[0]].map(function (x) { return x.name; }).join(" ") : c[3] === "f" ? "" : txt(r[c[0]], c); }).join(" ").toLowerCase().indexOf(q) >= 0);
  }
  function cmp(a, b) { return a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" }); }
  function rowsNow() {
    var out = data.filter(function (r) { return hit(r); });
    if (!sort) return out;
    var c = col(sort.k), key = function (r) { return c[3] === "r" ? r[c[0]].length : c[3] === "f" ? (r.folder ? 1 : 0) : c[3] === "n" ? r[c[0]] : val(r, c); };
    return out.sort(function (a, b) {
      var x = key(a), y = key(b);
      if (x === BLANK || y === BLANK) return (x === BLANK) - (y === BLANK) || a.sn - b.sn;   // blanks last both ways
      return (typeof x === "number" ? x - y : cmp(x, y)) * (sort.d ? -1 : 1) || a.sn - b.sn;
    });
  }
  function cell(r, c) {
    var k = c[0], none = '<td class="c na" title="Not in Pulse yet">–</td>';
    if (c[3] === "f") return r.folder ? '<td class="c"><a href="' + esc(safeUrl(r.folder)) + '" title="Open the folder in Pulse">HL</a></td>' : none;
    if (c[3] !== "r") return '<td class="' + ({ name: "name", t: "o", w: "w" }[c[3]] || "c") + '">' + esc(txt(r[k], c)) + "</td>";
    if (!r[k].length) return none;
    if (r[k].length === 1) return '<td class="c"><a href="' + esc(safeUrl(r[k][0].url)) + '" title="' + esc(r[k][0].name + (r[k][0].folder ? " · " + r[k][0].folder : "")) + '">HL</a></td>';
    if (r[k + "_folder"]) return '<td class="c"><a href="' + esc(safeUrl(r[k + "_folder"])) + '" title="' + esc("Open the folder of these reports: " + r[k].map(function (x) { return x.name; }).join(", ")) + '">HL (' + r[k].length + ")</a></td>";   // HR MASTER: the folder, no list
    return '<td class="c"><button type="button" class="pick" data-r="' + r.sn + '" data-k="' + k + '" aria-haspopup="dialog">HL (' + r[k].length + ")</button></td>";
  }
  function widths() {
    var t = $("tbl"), cs = shownCols(), fixed = Object.keys(wid).length > 0, sum = 0;
    t.classList.toggle("fixed", fixed);
    $("cg").innerHTML = fixed ? cs.map(function (c) { var w = wid[c[0]] || 120; sum += w; return '<col style="width:' + w + 'px">'; }).join("") : "";
    t.style.width = fixed ? sum + "px" : "";
    $("cw").disabled = !fixed;
  }
  function freeze() {   // take the widths on screen for the columns that have none yet
    Array.prototype.forEach.call($("head").querySelectorAll("[data-w]"), function (h) {
      if (!wid[h.dataset.w]) wid[h.dataset.w] = Math.min(MAXW, Math.max(MINW, Math.ceil(h.parentNode.getBoundingClientRect().width) + 1));
    });
  }
  function setWidth(k, w) { wid[k] = Math.min(MAXW, Math.max(MINW, Math.round(w))); widths(); }
  function fit(k) {   // as wide as its longest text
    var t = $("tbl"), n = shownCols().map(function (c) { return c[0]; }).indexOf(k);
    freeze();
    t.classList.remove("fixed"); t.classList.add("measure"); t.style.width = "auto"; $("cg").innerHTML = "";
    var w = $("head").rows[1].cells[n].offsetWidth + 2;
    t.classList.remove("measure"); setWidth(k, w); save(localStorage, KWID, wid);
  }
  function head() {
    var cs = shownCols(), top = [], h = "";
    cs.forEach(function (c) { var l = top[top.length - 1]; if (l && l[0] === c[2]) l[1]++; else top.push([c[2], 1]); });
    h = "<tr>" + top.map(function (t) { return '<th colspan="' + t[1] + '">' + esc(t[0].trim()) + "</th>"; }).join("") + "</tr><tr>";
    h += cs.map(function (c) {
      var on = !!filt[c[0]], s = sort && sort.k === c[0] ? (sort.d ? "descending" : "ascending") : "none";
      return '<th class="' + (c[3] === "name" ? "name" : "") + '" aria-sort="' + s + '"><span class="hc"><button type="button" class="srt" data-s="' + c[0] + '" title="Sort by ' + esc(label(c)) + '">' + esc(c[1]) +
        (s === "none" ? "" : s === "descending" ? " ▼" : " ▲") + '</button><button type="button" class="fb' + (on ? " on" : "") + '" data-f="' + c[0] + '" aria-haspopup="dialog" aria-label="Filter ' + esc(label(c)) + (on ? " (filtered)" : "") +
        '" title="Filter"><svg viewBox="0 0 12 12" width="11" height="11" aria-hidden="true"><path d="M1 1.5h10L7.2 6.3V11L4.8 9.6V6.3z" fill="currentColor"/></svg></button></span><span class="rz" data-w="' + c[0] + '" role="separator" aria-orientation="vertical" tabindex="0" aria-label="Width of ' + esc(label(c)) + '" title="Drag to change the width, double-click to fit"></span></th>';
    }).join("") + "</tr>";
    $("head").innerHTML = h;
    widths();
  }
  function render() {
    var rows = rowsNow(), cs = shownCols(), prev = null;
    head();
    $("rows").innerHTML = rows.map(function (r) {
      var line = cfg.line && !sort && prev !== null && prev !== r[cfg.line];   // only means something in sheet order
      if (cfg.line) prev = r[cfg.line];
      return "<tr" + (line ? ' class="first"' : "") + ">" + cs.map(function (c) { return cell(r, c); }).join("") + "</tr>";
    }).join("") || '<tr><td colspan="' + cs.length + '" class="msg">Nothing matches. Use Clear filters to see all ' + esc(cfg.unit) + '.</td></tr>';
    $("stat").textContent = rows.length + (rows.length === data.length ? "" : " of " + data.length) + " " + cfg.unit;
    var fk = COLS.filter(function (c) { return filt[c[0]]; });
    if ($("flt")) $("flt").textContent = "▽ Filter" + (fk.length ? " (" + fk.length + ")" : "");
    $("chips").innerHTML = fk.map(function (c) {
      var v = filt[c[0]];
      return '<button type="button" class="chip" data-x="' + c[0] + '" title="Remove this filter">' + esc(label(c)) + ": " + esc(v.length === 1 ? txt(v[0], c) : v.length + " selected") + " ✕</button>";
    }).join("");
    $("clear").disabled = !fk.length && !$("q").value && !sort;
    $("xl").disabled = !rows.length && !cfg.template;
    $("cols").textContent = "Columns" + (COLS.length > shownCols().length ? " (" + (COLS.length - shownCols().length) + " hidden)" : "");
    save(sessionStorage, KVIEW, { filt: filt, sort: sort, q: $("q").value });
  }

  // ---- popups (a column's filter, the column list)
  function place(p, at) {
    p.hidden = false;
    var b = at.getBoundingClientRect(), w = p.offsetWidth, h = p.offsetHeight;
    p.style.left = Math.max(8, Math.min(b.left, innerWidth - w - 8)) + "px";
    p.style.top = Math.max(8, Math.min(b.bottom + 4, innerHeight - h - 8)) + "px";
  }
  function closePops(back) {
    $("fp").hidden = $("cp").hidden = true;
    $("cols").setAttribute("aria-expanded", "false");
    var k = open; open = null;
    if (back) { var b = k ? document.querySelector('[data-f="' + k + '"]') : $("cols"); if (b) b.focus(); }
  }
  function visible() { return Array.prototype.filter.call($("fl").querySelectorAll("label"), function (l) { return !l.hidden; }); }
  function syncAll() {
    var v = visible(), on = v.filter(function (l) { return l.firstChild.checked; }).length;
    $("fall").checked = v.length > 0 && on === v.length; $("fall").indeterminate = on > 0 && on < v.length;
    $("fok").disabled = !on;
  }
  function openFilter(k, at) {
    var c = col(k), n = {};
    closePops(); open = k;
    data.forEach(function (r) { if (hit(r, k)) n[val(r, c)] = (n[val(r, c)] || 0) + 1; });   // the values left by the other filters
    (filt[k] || []).forEach(function (v) { n[v] = n[v] || 0; });
    $("fl").innerHTML = Object.keys(n).sort(function (a, b) { return (a === BLANK) - (b === BLANK) || cmp(a, b); }).map(function (v) {
      return '<label><input type="checkbox" value="' + esc(v) + '"' + (!filt[k] || filt[k].indexOf(v) >= 0 ? " checked" : "") + "><span>" + esc(txt(v, c)) + '</span><i>' + n[v] + "</i></label>";
    }).join("");
    $("ft").textContent = label(c); $("fs").value = ""; $("frm").disabled = !filt[k];
    syncAll(); place($("fp"), at); $("fs").focus();
  }
  function applyFilter() {
    if (!open || $("fok").disabled) return;
    var all = $("fl").querySelectorAll("input"), on = visible().filter(function (l) { return l.firstChild.checked; }).map(function (l) { return l.firstChild.value; });
    if (on.length === all.length) delete filt[open]; else filt[open] = on;   // as in Excel, a search keeps only what it lists
    var k = open; render(); open = k; closePops(true);
  }
  $("head").addEventListener("click", function (e) {
    var f = e.target.closest("[data-f]"), s = e.target.closest("[data-s]");
    if (f) { if (open === f.dataset.f) closePops(); else openFilter(f.dataset.f, f); }
    else if (s) {
      var k = s.dataset.s;
      sort = !sort || sort.k !== k ? { k: k, d: false } : sort.d ? null : { k: k, d: true };
      closePops(); render(); document.querySelector('[data-s="' + k + '"]').focus();
    }
  });
  $("fs").addEventListener("input", function () {
    var q = this.value.trim().toLowerCase();
    Array.prototype.forEach.call($("fl").querySelectorAll("label"), function (l) { l.hidden = q && l.querySelector("span").textContent.toLowerCase().indexOf(q) < 0; });
    syncAll();
  });
  $("fs").addEventListener("keydown", function (e) { if (e.key === "Enter") applyFilter(); });
  $("fall").addEventListener("change", function () { var on = this.checked; visible().forEach(function (l) { l.firstChild.checked = on; }); syncAll(); });
  $("fl").addEventListener("change", syncAll);
  $("fok").addEventListener("click", applyFilter);
  $("fcx").addEventListener("click", function () { closePops(true); });
  $("frm").addEventListener("click", function () { var k = open; delete filt[k]; render(); open = k; closePops(true); });
  ["fasc", "fdesc"].forEach(function (id) { $(id).addEventListener("click", function () { var k = open; sort = { k: k, d: id === "fdesc" }; render(); open = k; closePops(true); }); });

  // ---- column widths: drag the right edge of a heading, double-click to fit, or arrow keys
  $("head").addEventListener("pointerdown", function (e) {
    var h = e.target.closest("[data-w]");
    if (!h || e.button) return;
    e.preventDefault(); closePops(); freeze(); widths();
    var k = h.dataset.w, x = e.clientX, w = wid[k], moved = false;
    h.setPointerCapture(e.pointerId); h.classList.add("on");
    function move(ev) { if (ev.clientX !== x) moved = true; if (moved) setWidth(k, w + ev.clientX - x); }
    function end() {
      h.removeEventListener("pointermove", move); h.removeEventListener("pointerup", end); h.removeEventListener("pointercancel", end);
      h.classList.remove("on"); if (moved) save(localStorage, KWID, wid);
    }
    h.addEventListener("pointermove", move); h.addEventListener("pointerup", end); h.addEventListener("pointercancel", end);
  });
  $("head").addEventListener("dblclick", function (e) { var h = e.target.closest("[data-w]"); if (h) fit(h.dataset.w); });
  $("head").addEventListener("keydown", function (e) {
    var h = e.target.closest("[data-w]"), d = { ArrowLeft: -10, ArrowRight: 10 }[e.key];
    if (!h || !(d || e.key === "Enter")) return;
    e.preventDefault();
    if (d) { freeze(); setWidth(h.dataset.w, wid[h.dataset.w] + d); save(localStorage, KWID, wid); } else fit(h.dataset.w);
  });
  $("cw").addEventListener("click", function () { wid = {}; save(localStorage, KWID, wid); widths(); });

  function colList() {
    $("cl").innerHTML = COLS.map(function (c) {
      var fixed = c[3] === "name";
      return '<label><input type="checkbox" value="' + c[0] + '"' + (hidden.indexOf(c[0]) < 0 ? " checked" : "") + (fixed ? " disabled" : "") + "><span>" + esc(label(c)) + (fixed ? " (always shown)" : "") + "</span></label>";
    }).join("");
  }
  function setHidden(h) { hidden = h; save(localStorage, KCOLS, hidden); render(); }
  // 31-Dec-2026 (V64150: a Filter button on the Retail Support detailed reports): every column's values in one panel (rsmp/rs-filter.js),
  // the same filters as the headings'
  if (cfg.filterButton) {
    var fjs = document.createElement("script"); fjs.src = "/rsmp/rs-filter.js";
    fjs.onload = function () { $("flt").disabled = false; }; document.head.appendChild(fjs);
    $("flt").addEventListener("click", function () {
      closePops();
      window.RSF.panel({ cols: COLS.map(function (c) { return { id: c[0], name: c[3] === "f" ? "HL (FOLDER)" : c[1], group: c[2].trim() }; }), sel: filt,
        values: function (k, rest) {
          var keep = filt, n = {}, c = col(k); filt = rest || {};
          try { data.forEach(function (r) { if (hit(r, k)) n[val(r, c)] = (n[val(r, c)] || 0) + 1; }); } finally { filt = keep; }
          return Promise.resolve({ values: Object.keys(n).sort(function (a, b) { return (a === BLANK) - (b === BLANK) || cmp(a, b); }).map(function (v) { return [v, n[v]]; }) });
        },
        apply: function (s) { filt = s; render(); } });
    });
  }
  $("cols").addEventListener("click", function () {
    var was = $("cp").hidden; closePops();
    if (was) { colList(); place($("cp"), this); this.setAttribute("aria-expanded", "true"); }
  });
  $("cl").addEventListener("change", function () {
    setHidden(Array.prototype.filter.call($("cl").querySelectorAll("input"), function (i) { return !i.checked; }).map(function (i) { return i.value; })
      .concat(hidden.filter(function (k) { return !col(k); })));   // a column this sheet does not have stays as it was
  });
  $("call").addEventListener("click", function () { setHidden([]); colList(); });
  $("cdone").addEventListener("click", function () { closePops(true); });
  document.addEventListener("mousedown", function (e) { if (!e.target.closest(".pop, [data-f], #cols")) closePops(); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && (!$("fp").hidden || !$("cp").hidden)) closePops(true); });
  document.querySelector(".wrap").addEventListener("scroll", function () {   // the list stays with its heading, and closes once that is out of sight
    if (!open) return;
    var h = document.querySelector('[data-f="' + open + '"]').getBoundingClientRect(), w = this.getBoundingClientRect();
    if (h.right < w.left || h.left > w.right) closePops(); else place($("fp"), document.querySelector('[data-f="' + open + '"]'));
  });
  window.addEventListener("resize", function () { closePops(); });

  $("chips").addEventListener("click", function (e) { var b = e.target.closest("[data-x]"); if (b) { delete filt[b.dataset.x]; render(); } });
  $("clear").addEventListener("click", function () { filt = {}; sort = null; $("q").value = ""; closePops(); render(); });
  $("xl").addEventListener("click", function () {
    var b = this, u = cfg.api + "/export?sheet=" + sheet + "&rows=" + rowsNow().map(function (r) { return r.sn; }).join(",") + "&cols=" + shownCols().map(function (c) { return c[0]; }).join(",");
    b.disabled = true; b.textContent = "Preparing…"; $("xerr").textContent = "";
    fetch(u, { credentials: "same-origin" }).then(function (r) {
      if (!r.ok) throw new Error(r.status === 401 ? "Your session has ended. Sign in again, then retry." : "Could not make the Excel file (" + r.status + ").");
      return r.blob();
    }).then(function (bl) {
      var a = document.createElement("a"); a.href = URL.createObjectURL(bl); a.download = sheet + "_" + cfg.file + ".xlsx"; a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000);
    }).catch(function (e) { $("xerr").textContent = e.message; }).then(function () { b.disabled = false; b.textContent = "Export Excel"; });
  });
  $("rows").addEventListener("click", function (e) {
    var b = e.target.closest("button.pick");
    if (!b) return;
    var r = data.filter(function (x) { return x.sn === +b.dataset.r; })[0], c = col(b.dataset.k);
    $("dt").textContent = r[COLS.filter(function (x) { return x[3] === "name"; })[0][0]] + " · " + label(c);
    $("dl").innerHTML = r[c[0]].map(function (x) { return '<li><a href="' + esc(safeUrl(x.url)) + '">' + esc(x.name) + "</a>" + (x.folder ? '<div class="muted">' + esc(x.folder) + "</div>" : "") + "</li>"; }).join("");
    $("dlg").showModal();
  });
  $("dx").addEventListener("click", function () { $("dlg").close(); });
  $("dlg").addEventListener("click", function (e) { if (e.target === this) this.close(); });
  $("q").addEventListener("input", render);
  $("tabs").innerHTML = (cfg.tabs || ["T1", "T2"]).map(function (s) { return '<a class="tab" href="?sheet=' + s + '"' + (s === sheet ? ' aria-current="page"' : "") + ">" + s + "</a> "; }).join("");
  head();
  fetch(cfg.api + "?sheet=" + sheet, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
    if (r.status === 401) throw new Error("Your session has ended. Sign in to V2Pulse again, then reload this page.");
    if (r.status === 403) throw new Error(cfg.denied);
    if (!r.ok) throw new Error("Could not load the report (" + r.status + ").");
    return r.json();
  }).then(function (j) { $("h1").textContent = sheet + " · " + j.title; document.title = sheet + " · " + cfg.title + " · V2Pulse"; data = j.rows;
    COLS = COLS.filter(function (c) { return (cfg.optional || []).indexOf(c[0]) < 0 || data.some(function (r) { return r[c[0]]; }); });
    Object.keys(filt).forEach(function (k) { if (!col(k)) delete filt[k]; });
    if (sort && !col(sort.k)) sort = null;
    render(); })
    .catch(function (e) { $("rows").innerHTML = '<tr><td colspan="' + COLS.length + '" class="msg err">' + esc(e.message) + "</td></tr>"; });
};
