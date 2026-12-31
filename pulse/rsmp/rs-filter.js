/* Retail Support: the Filter button and the details behind a chart (31-Dec-2026, V64150: the one liners "should have the filter button ...
   and all detailed report which we have created", and "on click on only charts field it should show the details of that").
     RSF.panel(o)    the Filter panel: every column of the report, tick the values to keep. Used by the one liners (rsmp/oneliner.js,
                     rsmol/app.js, scmol/app.js) and by the detailed pages (below).
     RSF.details(o)  the dialog a click on a chart opens: the figures of what was clicked and the rows it counts.
   On a detailed page (/sop-checklist/app.js, data-back = Retail Support) it adds the Filter button itself: rs-grid.js loads this file there,
   or the page does. The filters are the page's own column filters (event pulse:filter), so the list, export and SUB TOTAL follow. */
(function () {
  if (window.RSF) return;
  var BLANK = "(Blanks)", RSF = window.RSF = {};
  var st = document.createElement("style");
  st.textContent =
    ".rsf-b{display:inline-flex;align-items:center;gap:6px;border:1px solid #2453d3!important;background:#2453d3!important;color:#fff!important;border-radius:8px;padding:6px 14px!important;font:inherit;font-size:13px!important;font-weight:600!important;cursor:pointer}" +
    ".rsf-b:hover{filter:brightness(.92)}.rsf-b:disabled{opacity:.55;cursor:default}.rsf-b em{font-style:normal;background:#fff;color:#2453d3;border-radius:9px;padding:0 6px;font-size:12px}" +
    ".rsf-o{position:fixed;inset:0;z-index:900;background:rgba(15,23,42,.35);display:flex;font:14px/1.45 ui-sans-serif,system-ui,'Segoe UI',sans-serif;color:var(--fg,#121826)}" +
    ".rsf-o *{box-sizing:border-box}.rsf-o button{font:inherit;color:inherit}.rsf-o :focus-visible{outline:2px solid #2453d3;outline-offset:1px}" +
    ".rsf-p{margin-left:auto;width:400px;max-width:100vw;height:100%;background:var(--surface,#fff);display:flex;flex-direction:column;box-shadow:-8px 0 30px rgba(0,0,0,.2)}" +
    ".rsf-h{display:flex;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid var(--line,#dfe4ec)}.rsf-h h2{margin:0;font-size:16px;font-weight:700;flex:1;min-width:0;overflow-wrap:anywhere}" +
    ".rsf-x{border:0;background:transparent;font-size:18px!important;line-height:1;cursor:pointer;padding:6px 8px}" +
    ".rsf-s{margin:10px 16px;padding:7px 10px;border:1px solid var(--line,#c9d3e3);background:var(--surface,#fff);color:inherit;font:inherit;font-size:13px;width:calc(100% - 32px)}" +
    ".rsf-l{flex:1;overflow:auto;border-top:1px solid var(--line,#eef1f5)}" +
    ".rsf-c>button{display:flex;width:100%;align-items:center;gap:8px;border:0;border-bottom:1px solid var(--line,#eef1f5);background:transparent;text-align:left;padding:9px 16px;cursor:pointer;font-size:13px}" +
    ".rsf-c>button:hover{background:var(--one,#f6f8fc)}.rsf-c>button b{font-weight:600;flex:1;min-width:0;overflow-wrap:anywhere}.rsf-c small{display:block;font-weight:400;color:var(--muted,#5c6778);font-size:11.5px}" +
    ".rsf-c.on>button b{color:#2453d3}.rsf-c em{font-style:normal;color:#2453d3;font-size:12px;font-weight:600;white-space:nowrap}" +
    ".rsf-v{padding:4px 0 10px;border-bottom:1px solid var(--line,#dfe4ec)}.rsf-v .rsf-s{margin:6px 16px}.rsf-vl{max-height:260px;overflow:auto;padding:0 10px}" +
    ".rsf-vl label{display:flex;gap:8px;align-items:center;padding:4px 6px;font-size:13px;cursor:pointer}.rsf-vl label:hover{background:var(--one,#f6f8fc)}" +
    ".rsf-vl span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.rsf-vl i{font-style:normal;color:var(--muted,#5c6778);font-size:12px}.rsf-n{padding:6px 16px;font-size:12.5px;color:var(--muted,#5c6778)}" +
    ".rsf-f{display:flex;gap:8px;padding:12px 76px 12px 16px;border-top:1px solid var(--line,#dfe4ec)}.rsf-t{border:1px solid var(--line,#c9d3e3);background:var(--surface,#fff);border-radius:8px;padding:7px 14px;font-size:13px!important;cursor:pointer;text-decoration:none;color:inherit;display:inline-flex;align-items:center}" +
    ".rsf-t.pri{background:#2453d3;border-color:#2453d3;color:#fff}.rsf-t:hover{border-color:#8a94a6}.rsf-f .sp{flex:1}" +
    ".rsf-d{margin:auto;width:min(1240px,94vw);max-height:90vh;background:#fff;color:#121826;display:flex;flex-direction:column;box-shadow:0 20px 60px rgba(0,0,0,.3)}" +
    ".rsf-d .sub{font-size:12.5px;color:#5c6778;font-weight:400;margin-top:2px}.rsf-k{display:flex;flex-wrap:wrap;gap:8px;padding:12px 16px 4px}" +
    ".rsf-k div{border:1px solid #dfe4ec;border-left:3px solid #2453d3;padding:6px 12px;min-width:104px;font-size:12px;color:#3f4a5c}.rsf-k b{display:block;font-size:18px;color:#121826;font-variant-numeric:tabular-nums}" +
    ".rsf-k .hl{border-left-color:#c58a00;background:#fdf3dc}.rsf-a{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:10px 16px}.rsf-a .sp{flex:1}.rsf-a>span{font-size:12.5px;color:#5c6778}" +
    ".rsf-w{flex:1;overflow:auto;border-top:1px solid #000;min-height:120px}.rsf-w table{border-collapse:separate;border-spacing:0;width:100%;font-size:13px;font-variant-numeric:tabular-nums}" +
    ".rsf-w th{position:sticky;top:0;background:#f1f4f8;text-align:left;font-weight:600;font-size:12.5px;padding:8px 10px;white-space:nowrap}.rsf-w td{padding:7px 10px;white-space:nowrap;max-width:320px;overflow:hidden;text-overflow:ellipsis}" +
    ".rsf-w th,.rsf-w td{border-right:1px solid #000;border-bottom:1px solid #000}.rsf-w .n{text-align:right}.rsf-w .hl{background:#fdf3dc}.rsf-w td.neg{color:#b42318;font-weight:600}.rsf-w a{color:#2453d3}.rsf-m{padding:10px 16px}.rsf-e{color:#b42318}";
  document.head.appendChild(st);

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function isNum(c) { return c && (c.fmt === "num" || c.fmt === "pct"); }
  function show(v, c) {
    if (!isNum(c) || v === null || v === undefined || v === "" || !isFinite(Number(v))) return v == null ? "" : String(v);
    if (c.fmt === "pct") return (Number(v) * 100).toFixed(1) + "%";
    return Number(v).toLocaleString("en-IN", { maximumFractionDigits: c.dp != null ? c.dp : 2 });
  }
  RSF.show = show;

  // ---- an overlay: Esc or a click outside closes it, the focus goes back to what opened it
  function overlay(cls, label) {
    if (overlay.cur) overlay.cur.close();
    var from = document.activeElement, o = document.createElement("div"), box = document.createElement("div");
    o.className = "rsf-o"; box.className = cls; box.setAttribute("role", "dialog"); box.setAttribute("aria-modal", "true"); box.setAttribute("aria-label", label);
    o.appendChild(box); document.body.appendChild(o);
    function key(e) {
      if (e.key === "Escape") { e.stopPropagation(); me.close(); }
      if (e.key === "Tab") {   // the focus stays in the dialog
        var f = Array.prototype.filter.call(box.querySelectorAll("button,input,a[href]"), function (x) { return !x.disabled && x.offsetParent; });
        if (!f.length) return;
        if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
        else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
      }
    }
    var me = { box: box, open: true, close: function () {
      if (!me.open) return;
      me.open = false; overlay.cur = null; document.removeEventListener("keydown", key, true); o.remove();
      if (from && from.focus && document.contains(from)) from.focus({ preventScroll: true });
    } };
    document.addEventListener("keydown", key, true);
    o.addEventListener("mousedown", function (e) { if (e.target === o) me.close(); });
    overlay.cur = me;
    return me;
  }

  // ---- the Filter panel. o = {title, cols: [{id, name, group, c (the column, for the number format)}], sel: {id: [values]},
  //      values(id, sel, text) -> Promise {values: [[value, rows]], more}, apply(sel)}. No value ticked = the column is not filtered.
  RSF.panel = function (o) {
    var P = overlay("rsf-p", "Filter"), sel = {}, openId = null, find = "", tm = null, seq = 0;
    Object.keys(o.sel || {}).forEach(function (k) { if ((o.sel[k] || []).length) sel[k] = o.sel[k].slice(); });
    P.box.innerHTML = '<div class="rsf-h"><h2>Filter</h2><button type="button" class="rsf-x" data-a="x" aria-label="Close">✕</button></div>' +
      '<input type="search" class="rsf-s" placeholder="Find a column" aria-label="Find a column"><div class="rsf-l"></div>' +
      '<div class="rsf-f"><button type="button" class="rsf-t pri" data-a="ok">Show results</button><button type="button" class="rsf-t" data-a="clear">Clear all</button><span class="sp"></span><button type="button" class="rsf-t" data-a="x">Cancel</button></div>';
    var L = P.box.querySelector(".rsf-l");
    function count(c) { var n = (sel[c.id] || []).length; return n ? n + " selected" : ""; }
    function draw() {
      var t = find.trim().toLowerCase();
      var cs = o.cols.filter(function (c) { return !t || c.id === openId || ((c.group || "") + " " + c.name).toLowerCase().indexOf(t) >= 0; });
      L.innerHTML = cs.map(function (c) {
        return '<div class="rsf-c' + (sel[c.id] ? " on" : "") + '" data-id="' + esc(c.id) + '"><button type="button" aria-expanded="' + (c.id === openId) + '"><b>' + esc(c.name) +
          (c.group ? "<small>" + esc(c.group) + "</small>" : "") + "</b><em>" + count(c) + '</em><span aria-hidden="true">' + (c.id === openId ? "▴" : "▾") + "</span></button></div>";
      }).join("") || '<div class="rsf-n">No such column.</div>';
      if (openId !== null) values();
    }
    function values() {
      var at = Array.prototype.filter.call(L.children, function (x) { return x.getAttribute("data-id") === String(openId); })[0];
      if (!at) return;
      var c = o.cols.filter(function (x) { return x.id === openId; })[0], box = document.createElement("div");
      box.className = "rsf-v";
      box.innerHTML = '<input type="search" class="rsf-s" placeholder="Find a value" aria-label="Find a value"><div class="rsf-vl"><div class="rsf-n">Loading…</div></div>';
      at.appendChild(box);
      var vl = box.querySelector(".rsf-vl"), inp = box.querySelector("input"), all = [], more = false;
      function fetchV(text) {
        var my = ++seq, rest = {};
        Object.keys(sel).forEach(function (k) { if (k !== String(openId)) rest[k] = sel[k]; });
        o.values(openId, rest, text).then(function (r) { if (my === seq && P.open) { all = r.values || []; more = !!r.more; list(); } },
          function (e) { if (my === seq && P.open) vl.innerHTML = '<div class="rsf-n rsf-e">' + esc(e.message || e) + "</div>"; });
      }
      function list() {
        var on = sel[c.id] || [], t = inp.value.trim().toLowerCase();
        var vs = all.filter(function (v) { return !t || (show(v[0], c.c) + " " + v[0]).toLowerCase().indexOf(t) >= 0; });
        var top = vs.filter(function (v) { return on.indexOf(String(v[0])) >= 0; }), rest = vs.filter(function (v) { return on.indexOf(String(v[0])) < 0; });   // the ticked ones first
        if (!t) on.forEach(function (v) { if (!all.some(function (a) { return String(a[0]) === v; })) top.push([v, 0]); });   // ticked, but none left under the other filters
        var out = top.concat(rest);
        vl.innerHTML = (vs.length > 1 ? '<label><input type="checkbox" data-all="1"' + (vs.length === top.length ? " checked" : "") + "><span><b>" + (t ? "Select all found" : "Select all") + "</b></span></label>" : "") +
          out.slice(0, 500).map(function (v) {
            return '<label><input type="checkbox" value="' + esc(v[0]) + '"' + (on.indexOf(String(v[0])) >= 0 ? " checked" : "") + '><span title="' + esc(show(v[0], c.c)) + '">' + esc(v[0] === "" ? BLANK : show(v[0], c.c)) +
              "</span><i>" + (v[1] == null ? "" : Number(v[1]).toLocaleString("en-IN")) + "</i></label>";
          }).join("") + (out.length ? "" : '<div class="rsf-n">No such value.</div>') + (out.length > 500 || more ? '<div class="rsf-n">More values: type to find them.</div>' : "");
      }
      function set(on) { if (on.length) sel[c.id] = on; else delete sel[c.id]; at.classList.toggle("on", !!on.length); at.querySelector("em").textContent = count(c); }
      vl.onchange = function (e) {
        var b = e.target, on = (sel[c.id] || []).slice();
        var bs = b.hasAttribute("data-all") ? all.filter(function (v) { var t = inp.value.trim().toLowerCase(); return !t || (show(v[0], c.c) + " " + v[0]).toLowerCase().indexOf(t) >= 0; }).map(function (v) { return String(v[0]); }) : [b.value];
        on = on.filter(function (v) { return bs.indexOf(v) < 0; });
        if (b.checked) on = on.concat(bs);
        set(on);
        if (b.hasAttribute("data-all")) list();
      };
      inp.oninput = function () { list(); if (!more && inp.value) return; clearTimeout(tm); tm = setTimeout(function () { fetchV(inp.value.trim()); }, 300); };
      fetchV("");
      inp.focus({ preventScroll: true }); at.scrollIntoView({ block: "nearest" });
    }
    L.addEventListener("click", function (e) {
      var b = e.target.closest(".rsf-c>button"); if (!b) return;
      var id = b.parentNode.getAttribute("data-id"), c = o.cols.filter(function (x) { return String(x.id) === id; })[0];
      openId = openId === c.id ? null : c.id; draw();
    });
    P.box.querySelector(".rsf-s").oninput = function () { find = this.value; openId = null; draw(); };
    P.box.addEventListener("click", function (e) {
      var a = e.target.getAttribute("data-a");
      if (a === "x") P.close();
      else if (a === "clear") { sel = {}; draw(); }
      else if (a === "ok") { P.close(); o.apply(sel); }
    });
    draw();
    P.box.querySelector(".rsf-s").focus();
    return P;
  };

  // ---- the details of a clicked chart value. o = {title, sub, stats: [[label, text, clicked?]], note, get(offset) -> Promise {columns, rows,
  //      total}, cols(columns, every?) -> the column indexes shown (null: every one), hl: the clicked figure's column index,
  //      download, report: {href, text}, filter() (Filter the page to this)}
  RSF.details = function (o) {
    var D = overlay("rsf-d", o.title), rows = [], d = null, every = false;
    D.box.innerHTML = '<div class="rsf-h"><h2>' + esc(o.title) + '<div class="sub">' + esc(o.sub || "") + '</div></h2><button type="button" class="rsf-x" data-a="x" aria-label="Close">✕</button></div>' +
      ((o.stats || []).length ? '<div class="rsf-k">' + o.stats.map(function (s) { return "<div" + (s[2] ? ' class="hl"' : "") + ">" + esc(s[0]) + "<b>" + esc(s[1]) + "</b></div>"; }).join("") + "</div>" : "") +
      '<div class="rsf-a"></div><div class="rsf-w"><div class="rsf-m">Loading…</div></div>';
    var A = D.box.querySelector(".rsf-a"), W = D.box.querySelector(".rsf-w");
    function draw() {
      var cs = d.columns || [], all = cs.map(function (c, i) { return i; }).filter(function (i) { return (d.hide || []).indexOf(i) < 0 && !cs[i].omit && !cs[i].xhide; });
      var few = o.cols ? o.cols(cs, all) : null, sh = few && !every ? few : all;
      A.innerHTML = "<span>" + rows.length.toLocaleString("en-IN") + " of " + Number(d.total).toLocaleString("en-IN") + " rows" + (o.note ? " · " + esc(o.note) : "") + '</span><span class="sp"></span>' +
        (few && few.length < all.length ? '<button type="button" class="rsf-t" data-a="cols">' + (every ? "Fewer columns" : "All columns") + "</button>" : "") +
        (o.download && d.total ? '<a class="rsf-t" href="' + esc(o.download) + '">Download</a>' : "") +
        (o.filter ? '<button type="button" class="rsf-t" data-a="filter">Filter the page to this</button>' : "") +
        (o.report ? '<a class="rsf-t pri" href="' + esc(o.report.href) + '">' + esc(o.report.text) + "</a>" : "");
      if (!rows.length) { W.innerHTML = '<div class="rsf-m">' + esc(o.empty || "No rows behind this value.") + "</div>"; return; }
      var left = W.scrollLeft, top = W.scrollTop;
      W.innerHTML = "<table><thead><tr>" + sh.map(function (i) {
        var g = (cs[i].groups || []).filter(Boolean);
        return '<th class="' + (isNum(cs[i]) ? "n" : "") + (i === o.hl ? " hl" : "") + '" title="' + esc(g.concat([cs[i].name]).join(" › ")) + '">' + esc(cs[i].name) + "</th>";
      }).join("") + "</tr></thead><tbody>" + rows.map(function (r) {
        return "<tr>" + sh.map(function (i) {
          var v = show(r[i], cs[i]);
          if (/^https?:\/\//i.test(v)) return '<td><a href="' + esc(v) + '" target="_blank" rel="noopener">Open</a></td>';
          return '<td class="' + (isNum(cs[i]) ? "n" + (Number(r[i]) < 0 ? " neg" : "") : "") + (i === o.hl ? " hl" : "") + '" title="' + esc(v) + '">' + esc(v) + "</td>";
        }).join("") + "</tr>";
      }).join("") + "</tbody></table>" + (rows.length < d.total ? '<div class="rsf-m"><button type="button" class="rsf-t" data-a="more">Show more</button></div>' : "");
      W.scrollLeft = left; W.scrollTop = top;
    }
    function load() {
      return Promise.resolve().then(function () { return o.get(rows.length); }).then(function (x) {
        if (!D.open) return;
        d = x; rows = rows.concat(x.rows || []); if (!(x.rows || []).length) d.total = rows.length; draw();
      }).catch(function (e) { if (D.open) W.innerHTML = '<div class="rsf-m rsf-e">' + esc(e.message || e) + "</div>"; });
    }
    D.box.addEventListener("click", function (e) {
      var a = e.target.getAttribute("data-a");
      if (a === "x") D.close();
      else if (a === "cols") { every = !every; draw(); }
      else if (a === "more") { e.target.disabled = true; load(); }
      else if (a === "filter") { D.close(); o.filter(); }
    });
    D.box.querySelector(".rsf-x").focus();
    D.done = load();
    return D;
  };

  // ---- a detailed page of Retail Support: the Filter button beside its search
  if ((!/custom:retailsupport/.test(document.body.getAttribute("data-back") || "") && document.body.getAttribute("data-api") !== "/api/v1/inst-vs-alc-gnd-gap") || /(^|[?&])view=oneliner(&|$)/.test(location.search.slice(1))) return;
  var cur = null, data = null, API = document.body.getAttribute("data-api") || "";
  function asked() { return new URLSearchParams(String((data && data._url) || "").split("?")[1] || ""); }   // what the shown rows were read with
  function filters() { try { return JSON.parse(asked().get("f") || "{}") || {}; } catch (e) { return {}; } }
  function button() {
    var clr = document.getElementById("clear"), b = document.getElementById("rsf-btn");
    if (!clr || !data) return;
    if (!b) {
      b = document.createElement("button"); b.type = "button"; b.id = "rsf-btn"; b.className = "rsf-b";
      clr.parentNode.insertBefore(b, clr);
      b.addEventListener("click", open);
    }
    var n = Object.keys(filters()).length;
    b.innerHTML = '<span aria-hidden="true">▽</span> Filter' + (n ? " <em>" + n + "</em>" : "");
  }
  function open() {
    var key = data.key, cs = data.columns || [], hide = data.hide || [];
    RSF.panel({
      cols: cs.map(function (c, i) { return { id: String(i), name: String(c.name || "").replace(/\s+/g, " ").trim(), group: (c.groups || []).filter(Boolean).join(" › "), c: c }; })
        .filter(function (c, i) { return hide.indexOf(i) < 0 && !cs[i].omit && !/^(S\.? ?N\.?(O\.?)?|SL\.? ?NO\.?|SR\.? ?NO\.?|#)$/i.test(c.name); }),
      sel: filters(),
      values: function (id, rest, text) {
        var q = asked(); ["offset", "sort", "f", "n", "lvl"].forEach(function (k) { q.delete(k); });
        q.set("col", id); if (Object.keys(rest).length) q.set("f", JSON.stringify(rest)); if (text) q.set("vs", text);
        return fetch(API + "/" + encodeURIComponent(key) + "/values?" + q, { credentials: "same-origin" }).then(function (r) {
          if (!r.ok) throw new Error("The values could not be loaded (" + r.status + ").");
          return r.json();
        });
      },
      apply: function (sel) { document.dispatchEvent(new CustomEvent("pulse:filter", { detail: { all: sel } })); }
    });
  }
  function got(d) { data = d; button(); }
  document.addEventListener("pulse:rendered", function (e) { got(e.detail); });
  if (window.__rsDrawn) got(window.__rsDrawn);   // drawn before this file came
})();
