/* pulse-pdmajpics.js - 07-Dec-2026 (user: "BODY FABRIC CONSUMPTION - PD": click a MAJ_CAT cell -> all photos of that
   MAJ_CAT at once, fitted to the screen). Only on dynamic report 40330b25, only the MAJ_CAT column of its tables.
   Photos = the same dataset photos pulse-pdbody.js uses (pd_body_fab_cons, x_big data: URIs, has_photo = Y).
   Nothing else changes: pulse-pdbody.js (teammates') is not edited; a click on any other cell still opens its body popup.
   Overlay: every photo in one screen (tile size computed from the count), body article under each, Esc / x / outside = close,
   click a photo = that photo large (click again = back to all).
   LIVE: \\192.168.151.27\Python\v2pulse\pulse\static\assets\pulse-pdmajpics.js + tag in index.html after pulse-pdbody.js.
   mp2 (07-Dec): opens on every click, also when text is selected on the page; photos never follow the page filters.
   mp3 (07-Dec): popup opens at once with the small photos (preloaded with the report), big photos swap in when they arrive (the server needs 20-60 s for them the first time).
   mp4 (07-Dec): window.__pdMajPicsReset() for pulse-pdpicup.js - after a photo upload in the PIC column the next MAJ_CAT click reads the photos again.
   Undo: remove the tag. Source: Desktop\REPORTS\reports\pulse-pdmajpics.js */
(function () {
  "use strict";
  if (window.__pdMajPics) return;
  window.__pdMajPics = true;
  var RID = "40330b25", DS = "pd_body_fab_cons", cache = {};
  function on() { return location.pathname.indexOf("/reports/dynamic/" + RID) === 0; }
  function csrf() { return decodeURIComponent((document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/) || [])[1] || ""); }
  function load(mc) {
    if (cache[mc]) return cache[mc];
    cache[mc] = fetch("/api/v1/bi/query", {
      method: "POST", credentials: "include", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
      body: JSON.stringify({ dataset: DS, dims: ["body_article", "body"], measures: ["x_big"],
        filters: [{ dim: "has_photo", op: "in", values: ["Y"] }, { dim: "major_category", op: "in", values: [mc] }], limit: 1000 })
    }).then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (j) {
        return (((j && (j.data || j)) || {}).rows || []).filter(function (r) { return r[2]; })
          .map(function (r) { return { ba: String(r[0]), label: String(r[1] || r[0]), src: r[2] }; })
          .sort(function (a, b) { return a.ba.localeCompare(b.ba); });
      })
      .catch(function (e) { delete cache[mc]; throw e; });
    return cache[mc];
  }
  // mp3: the big photos of a MAJ_CAT take 20-60 s the first time (server), so the popup opens at once with the small
  //   photos (the same x_thumb query pulse-pdbody.js runs on page load -> server cache, ~0.3 s) and a MAJ_CAT -> body list
  //   (both preloaded when the report opens); the big photos replace them as soon as they arrive.
  function post(body) {
    return fetch("/api/v1/bi/query", { method: "POST", credentials: "include", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() }, body: JSON.stringify(body) })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.text(); })
      .then(function (t) { var j = JSON.parse(t); return ((j && (j.data || j)) || {}).rows || []; });
  }
  function retry(fn) { return fn().catch(function () { return new Promise(function (ok) { setTimeout(ok, 1500); }).then(fn); }); }
  var pre = null;
  function preload() {
    if (pre) return pre;
    var hasP = [{ dim: "has_photo", op: "in", values: ["Y"] }];
    var mapQ = retry(function () { return post({ dataset: DS, dims: ["major_category", "body_article", "body"], measures: ["bodies"], filters: hasP, limit: 5000 }); });
    // exactly pulse-pdbody.js's thumbnail query (same body -> answered from the server cache)
    var thQ = retry(function () { return post({ dataset: DS, dims: ["s_no", "body_article"], measures: ["x_thumb"], filters: hasP, limit: 5000 - (Math.floor(Date.now() / 3600000) % 50) }); });
    pre = Promise.all([mapQ, thQ]).then(function (res) {
      var th = {}, by = {};
      res[1].forEach(function (r) { if (r[2]) th[String(r[1])] = r[2]; });
      res[0].forEach(function (r) {
        var mc = String(r[0]), ba = String(r[1]);
        if (!th[ba]) return;
        (by[mc] = by[mc] || {})[ba] = { ba: ba, label: String(r[2] || ba), src: th[ba], small: true };
      });
      var out = {};
      Object.keys(by).forEach(function (mc) { out[mc] = Object.keys(by[mc]).sort().map(function (k) { return by[mc][k]; }); });
      return out;
    }).catch(function (e) { pre = null; throw e; });
    return pre;
  }
  var CSS =
    "#pdmp{position:fixed;inset:0;z-index:10000;background:rgba(10,14,24,.92);display:flex;flex-direction:column;font:12px Calibri,'Segoe UI',Arial,sans-serif}" +
    "#pdmp .pdmp-h{display:flex;align-items:center;gap:12px;padding:8px 14px;color:#fff;flex:0 0 auto}" +
    "#pdmp .pdmp-h b{font-size:16px;letter-spacing:.3px}#pdmp .pdmp-h span{color:#BDD7EE}" +
    "#pdmp .pdmp-x{margin-left:auto;width:32px;height:32px;border-radius:6px;border:1px solid #5B9BD5;background:#1F3864;color:#fff;font-size:18px;cursor:pointer}" +
    "#pdmp .pdmp-g{flex:1 1 auto;display:grid;gap:6px;padding:0 10px 10px;justify-content:center;align-content:center;overflow:hidden}" +
    "#pdmp .pdmp-t{background:#fff;border-radius:6px;display:flex;flex-direction:column;overflow:hidden;cursor:zoom-in;min-width:0;min-height:0}" +
    "#pdmp .pdmp-t img{flex:1 1 auto;min-height:0;width:100%;object-fit:contain;background:#F2F2F2}" +
    "#pdmp .pdmp-t div{flex:0 0 auto;padding:2px 4px;color:#1F3864;font-weight:700;font-size:11px;text-align:center;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
    "#pdmp .pdmp-one{flex:1 1 auto;display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:0;padding:0 10px 10px;cursor:zoom-out}" +
    "#pdmp .pdmp-one img{max-width:100%;max-height:calc(100% - 28px);object-fit:contain;background:#fff;border-radius:6px}" +
    "#pdmp .pdmp-one div{color:#fff;font-weight:700;margin-top:6px;text-align:center}" +
    "#pdmp .pdmp-msg{flex:1;display:flex;align-items:center;justify-content:center;color:#fff;font-size:15px}" +
    "html.pdbody table.data.tree.pdb tbody td.pdmp-cell{cursor:zoom-in;text-decoration:underline dotted #2F5597}";
  // best columns x rows so every tile fits the free area as large as possible
  function layout(g, n) {
    var W = g.clientWidth - 20, H = g.clientHeight - 10, cap = 18, gap = 6, best = { c: 1, s: 0 };
    for (var c = 1; c <= n; c++) {
      var r = Math.ceil(n / c), w = (W - gap * (c - 1)) / c, h = (H - gap * (r - 1)) / r - cap;
      var s = Math.min(w, h);
      if (s > best.s) best = { c: c, s: s };
    }
    var size = Math.max(40, Math.floor(best.s));
    g.style.gridTemplateColumns = "repeat(" + best.c + "," + size + "px)";
    g.style.gridAutoRows = (size + cap) + "px";
  }
  function close() { var o = document.getElementById("pdmp"); if (o) o.remove(); document.removeEventListener("keydown", onKey, true); window.removeEventListener("resize", onResize); }
  function onKey(e) { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); var o = document.getElementById("pdmp"); if (o && o.__one) showAll(o); else close(); } }
  function onResize() { var o = document.getElementById("pdmp"); if (o && !o.__one && o.__list) layout(o.querySelector(".pdmp-g"), o.__list.length); }
  function showAll(o) {
    o.__one = false;
    var body = o.querySelector(".pdmp-b"); body.innerHTML = "";
    var g = document.createElement("div"); g.className = "pdmp-g"; body.appendChild(g);
    o.__list.forEach(function (p, i) {
      var t = document.createElement("div"); t.className = "pdmp-t"; t.title = p.label;
      var im = document.createElement("img"); im.src = p.src; im.alt = p.ba; im.decoding = "async"; p.img = im;
      var cap = document.createElement("div"); cap.textContent = p.ba;
      t.appendChild(im); t.appendChild(cap);
      t.addEventListener("click", function () { showOne(o, i); });
      g.appendChild(t);
    });
    layout(g, o.__list.length);
  }
  function showOne(o, i) {
    o.__one = true;
    var p = o.__list[i], body = o.querySelector(".pdmp-b"); body.innerHTML = "";
    var one = document.createElement("div"); one.className = "pdmp-one"; one.title = "Click = back to all photos";
    var im = document.createElement("img"); im.src = p.src; im.alt = p.ba;
    var cap = document.createElement("div"); cap.textContent = p.label + "   (" + (i + 1) + " / " + o.__list.length + ")";
    one.appendChild(im); one.appendChild(cap); body.appendChild(one);
    one.addEventListener("click", function () { showAll(o); });
  }
  function open(mc) {
    close();
    if (!document.getElementById("pdmp-css")) { var s = document.createElement("style"); s.id = "pdmp-css"; s.textContent = CSS; document.head.appendChild(s); }
    var o = document.createElement("div"); o.id = "pdmp";
    o.innerHTML = '<div class="pdmp-h"><b></b><span>Loading photos…</span><button type="button" class="pdmp-x" title="Close (Esc)">×</button></div>' +
      '<div class="pdmp-b" style="flex:1 1 auto;display:flex;flex-direction:column;min-height:0"><div class="pdmp-msg">Loading photos…</div></div>';
    o.querySelector("b").textContent = mc;
    o.querySelector(".pdmp-x").addEventListener("click", close);
    o.addEventListener("click", function (e) { if (e.target === o || e.target.classList.contains("pdmp-g")) close(); });
    o.addEventListener("contextmenu", function (e) { e.preventDefault(); });
    document.body.appendChild(o);
    document.addEventListener("keydown", onKey, true);
    window.addEventListener("resize", onResize);
    function live() { return document.getElementById("pdmp") === o; }
    function head(sharp) {
      var n = o.__list ? o.__list.length : 0;
      o.querySelector(".pdmp-h span").textContent = n + " photo" + (n === 1 ? "" : "s") + " · click a photo to enlarge · Esc to close" + (sharp ? "" : " · sharper photos loading…");
    }
    var bigDone = false;
    // mp3: small photos at once (preloaded), then the big ones
    preload().then(function (m) {
      if (!live() || bigDone || o.__list) return;
      var l = (m[mc] || []).map(function (p) { return { ba: p.ba, label: p.label, src: p.src, small: true }; });
      if (!l.length) return;   // nothing small -> wait for the big list
      o.__list = l; head(false); if (!o.__one) showAll(o);
    }).catch(function () { /* the big list still comes */ });
    load(mc).then(function (big) {
      bigDone = true;
      if (!live()) return;
      if (!o.__list || !o.__list.length) {
        o.__list = big.slice(); head(true);
        if (!big.length) { o.querySelector(".pdmp-b").innerHTML = '<div class="pdmp-msg">No photos for this MAJ_CAT.</div>'; return; }
        showAll(o); return;
      }
      var have = {}; o.__list.forEach(function (p) { have[p.ba] = p; });
      big.forEach(function (b) { var p = have[b.ba]; if (p) { p.src = b.src; p.small = false; if (p.img) p.img.src = b.src; } else o.__list.push(b); });
      head(true);
      if (!o.__one && o.__list.length !== o.querySelectorAll(".pdmp-t").length) showAll(o);
      var one = o.__one && o.querySelector(".pdmp-one img"); if (one) { o.__list.forEach(function (p) { if (p.ba === one.alt) one.src = p.src; }); }
    }).catch(function () {
      bigDone = true;
      if (!live()) return;
      if (o.__list && o.__list.length) { head(true); return; }   // small photos stay
      o.querySelector(".pdmp-h span").textContent = "";
      o.querySelector(".pdmp-b").innerHTML = '<div class="pdmp-msg">Could not load the photos - please try again.</div>';
    });
  }
  function headText(th) { return (th.textContent || "").replace(/[\u200b\u00ad]/g, "").replace(/\s+/g, " ").trim().toUpperCase(); }
  function majIdx(t) {
    var hr = t.tHead && t.tHead.rows[t.tHead.rows.length - 1]; if (!hr) return -1;
    for (var i = 0; i < hr.cells.length; i++) if (/^MAJ[_ ]?CAT\b/.test(headText(hr.cells[i]))) return i;
    return -1;
  }
  function majCell(target) {
    var td = target.closest && target.closest("table.data.tree > tbody > tr > td"); if (!td) return null;
    var t = td.closest("table"), k = majIdx(t);
    if (k < 0 || td.cellIndex !== k) return null;
    var v = (td.textContent || "").trim();
    return v && v !== "—" && v !== "-" ? v : null;
  }
  // capture phase: runs before pulse-pdbody.js's row popup; only MAJ_CAT cells are taken
  document.addEventListener("click", function (e) {
    if (!on() || e.button !== 0) return;
    var mc = majCell(e.target); if (!mc) return;   // mp2: no "text selected" check - any click on a MAJ_CAT cell opens, filters or not
    try { var sl = window.getSelection(); if (sl && !sl.isCollapsed) sl.removeAllRanges(); } catch (x) { /* ignore */ }
    e.preventDefault(); e.stopPropagation();
    open(mc);
  }, true);
  // hint: zoom-in pointer + dotted underline on MAJ_CAT cells
  function mark() {
    if (!on()) return;
    if (!pre) setTimeout(function () { if (on()) preload().catch(function () { /* tried again on click */ }); }, 1500);   // mp3
    if (!document.getElementById("pdmp-css")) { var s = document.createElement("style"); s.id = "pdmp-css"; s.textContent = CSS; document.head.appendChild(s); }
    var ts = document.querySelectorAll("table.data.tree");
    for (var i = 0; i < ts.length; i++) {
      var t = ts[i], k = majIdx(t), rows = t.tBodies[0] ? t.tBodies[0].rows : [];
      for (var r = 0; r < rows.length; r++) {
        var c = rows[r].cells;
        for (var j = 0; j < c.length; j++) {
          var want = j === k && /\w/.test(c[j].textContent || "");
          if (c[j].classList.contains("pdmp-cell") !== want) { c[j].classList.toggle("pdmp-cell", want); if (want) c[j].title = "Click = all photos of this MAJ_CAT"; }
        }
      }
    }
  }
  window.__pdMajPicsReset = function () { cache = {}; pre = null; };   // mp4
  var tm = null;
  new MutationObserver(function () { if (!tm) tm = setTimeout(function () { tm = null; mark(); }, 200); })
    .observe(document.documentElement, { childList: true, subtree: true });
  mark();
})();
