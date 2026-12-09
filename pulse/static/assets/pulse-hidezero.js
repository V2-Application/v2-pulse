/* pulse-hidezero.js - 09-Dec-2026 (user, Planning > PLANNOGRAM & DPN: "when I filter the MAJ CAT, the columns which contain
   0 or blank will be hidden, for all 4 reports"). Masters page (/masters/view/<code>) of the planogram masters in CODES:
   while the page has a MAJ CAT filter on, every column that is 0 / blank on ALL the filtered rows (not only the page on
   screen) is hidden - asked from the server (/api/v1/masters/<code>/emptycols, same search + filters as the page's last
   /rows request). Clear the MAJ CAT filter and they come back; "Show" brings them back until the filter changes.
   Never hidden: MAJ CAT itself and MONTH. A master without a MAJ CAT column is left alone.
   No data change. Loaded from index.html: <script defer src="/assets/pulse-hidezero.js?v=..."></script>. Undo: remove the tag. */
(function () {
  "use strict";
  if (window.__pulseHideZero) return;
  window.__pulseHideZero = true;
  var CODES = ["planogram2-nat-model", "planogram2-st-bom", "planogram2-st-bom-summary", "planogram2-co-bom-summary"];
  var TRIGGER = "MAJ_CAT", KEEP = { MAJ_CAT: 1, MONTH: 1 };

  function code() { var m = /^\/masters\/view\/([^\/?#]+)/.exec(location.pathname); return m ? decodeURIComponent(m[1]) : null; }

  var defs = {};
  function def(c) {
    if (!defs[c]) defs[c] = fetch("/api/v1/masters/" + encodeURIComponent(c), { credentials: "same-origin" })
      .then(function (r) { return r.json(); }).then(function (j) { return j.data || j; }).catch(function () { defs[c] = null; return null; });
    return defs[c];
  }
  function lastRowsUrl(c) {
    var es = performance.getEntriesByType("resource"), re = new RegExp("/api/v1/masters/" + c.replace(/[-]/g, "\\-") + "/rows\\?");
    for (var i = es.length - 1; i >= 0; i--) if (re.test(es[i].name)) return es[i].name;
    return null;
  }

  var st = { key: null, empty: null, busy: null, shown: null };
  function want(c, cb) {
    var u = lastRowsUrl(c); if (!u) return cb(null);
    var url = new URL(u, location.origin), f = url.searchParams.get("filters") || "", list = [];
    try { list = f ? JSON.parse(f) : []; } catch (e) { list = []; }
    if (!list.some(function (x) { return x && x.col === TRIGGER; })) return cb(null);
    var q = new URL("/api/v1/masters/" + encodeURIComponent(c) + "/emptycols", location.origin);
    q.searchParams.set("filters", f); if (url.searchParams.get("q")) q.searchParams.set("q", url.searchParams.get("q"));
    var key = q.toString();
    if (st.key === key) return cb(st.empty);
    if (st.busy === key) return;
    st.busy = key;
    fetch(key, { credentials: "same-origin" }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      st.busy = null; st.key = key; st.empty = j && j.empty ? j.empty : []; cb(st.empty);
    }).catch(function () { st.busy = null; });
  }

  function apply(t, hide, n) {
    var hr = t.tHead.rows[0], rows = [hr].concat([].slice.call(t.tHead.rows, 1), [].slice.call(t.tBodies[0] ? t.tBodies[0].rows : []));
    rows.forEach(function (tr) {
      for (var j = 0; j < tr.cells.length; j++) {
        var td = tr.cells[j], h = !!hide[j];
        if (h && td.style.display !== "none") { td.style.display = "none"; td.setAttribute("data-hz", "1"); }
        else if (!h && td.getAttribute("data-hz")) { td.style.display = ""; td.removeAttribute("data-hz"); }
      }
    });
    var note = document.getElementById("pulse-hz-note");
    if (!n) { if (note) note.remove(); return; }
    if (!note) {
      note = document.createElement("div"); note.id = "pulse-hz-note";
      note.style.cssText = "font-size:12px;color:#475569;margin:4px 0 6px;display:flex;gap:8px;align-items:center";
      var wrap = t.closest(".overflow-x-auto") || t; wrap.parentNode.insertBefore(note, wrap);
    }
    var txt = n + " column" + (n > 1 ? "s" : "") + " with only 0 / blank for this MAJ CAT filter hidden";
    if (note.getAttribute("data-t") !== txt) {
      note.setAttribute("data-t", txt); note.innerHTML = "";
      var s = document.createElement("span"); s.textContent = txt; note.appendChild(s);
      var b = document.createElement("button"); b.type = "button"; b.textContent = "Show";
      b.style.cssText = "border:1px solid #cbd5e1;border-radius:6px;padding:1px 8px;background:#fff;cursor:pointer;font-size:12px";
      b.addEventListener("click", function () { st.shown = st.key; sched(); });
      note.appendChild(b);
    }
  }

  function paint() {
    var c = code(), t = document.querySelector("main table.data");
    if (!c || CODES.indexOf(c) < 0 || !t || !t.tHead || !t.tHead.rows[0]) {
      var old = document.getElementById("pulse-hz-note"); if (old) old.remove(); return;
    }
    def(c).then(function (d) {
      if (!d || !d.columns || !d.columns.some(function (x) { return x.name === TRIGGER; })) return;
      var byLabel = {}; d.columns.forEach(function (x) { byLabel[(x.label || x.name).trim()] = x.name; });
      want(c, function (empty) {
        var t2 = document.querySelector("main table.data"); if (!t2 || !t2.tHead || !t2.tHead.rows[0]) return;
        var off = !empty || !empty.length || st.shown === st.key, set = {}, hide = {}, n = 0;
        if (!off) empty.forEach(function (k) { if (!KEEP[k]) set[k] = 1; });
        var h = t2.tHead.rows[0];
        for (var j = 0; j < h.cells.length; j++) {
          var name = byLabel[(h.cells[j].textContent || "").trim()];
          if (name && set[name]) { hide[j] = 1; n++; }
        }
        apply(t2, hide, n);
      });
    });
  }

  var timer = null;
  function sched() { if (timer) return; timer = setTimeout(function () { timer = null; try { paint(); } catch (e) { /* never break the page */ } }, 300); }
  new MutationObserver(function (ms) {
    for (var i = 0; i < ms.length; i++) { var n = ms[i].target; if (n && n.closest && n.closest("#pulse-hz-note")) continue; sched(); return; }
  }).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", sched);
  sched();
})();
