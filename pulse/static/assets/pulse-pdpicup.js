/* pulse-pdpicup.js - 07-Dec-2026 (user: BODY FABRIC CONSUMPTION - PD "only image upload option for pic column, nothing
   else; the uploaded images open in MAJ_CAT"). Only on dynamic report 40330b25, only for editors (server rule
   pdbody_edit.can_edit = V2S192 + V2Pulse admins); everyone else sees no change.
   Each PIC cell gets a small upload button: pick a picture -> resized in the browser (JPEG, big <= 1000 px, thumb 140 px)
   -> PUT /api/v1/pd-body-photo/<body> (pulse/modules/pdbody_photo.py) -> the cell shows the new photo at once and the
   MAJ_CAT photo grid (pulse-pdmajpics.js) shows it on the next MAJ_CAT click.
   Body of a row: BODY SAP ART NO column when shown, else S.NO -> body article (all bodies, with or without photo).
   pulse-pdbody.js (teammates') is not edited. Undo: remove the tag. Source: Desktop\REPORTS\reports\pulse-pdpicup.js */
(function () {
  "use strict";
  if (window.__pdPicUp) return;
  window.__pdPicUp = true;
  // 07-Dec later (Pinku): works with pulse-asnholdtheme.js on this report - the heading row is the last thead row that is
  // not the theme's filter row (tr.ahx-fr) / band row (tr.ahx-band), and a heading's name is its .th-btn text.
  var RID = "40330b25", DS = "pd_body_fab_cons", API = "/api/v1/pd-body-photo";
  var META = null, SNO = null, snoBusy = false, NEWTH = {};
  function on() { return location.pathname.indexOf("/reports/dynamic/" + RID) === 0; }
  function csrf() { return decodeURIComponent((document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/) || [])[1] || ""); }
  function unwrap(j) { return j && j.data !== undefined && j.ok === undefined ? j.data : j; }
  function meta() {
    if (META) return META;
    META = fetch(API + "/meta", { credentials: "include" }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { j = unwrap(j) || {}; return { up: !!(j.can_upload && j.ready) }; })
      .catch(function () { return { up: false }; });
    return META;
  }
  function loadSno() {   // S.NO -> body article for every body (pulse-pdbody.js's map only has bodies with a photo)
    if (SNO || snoBusy) return; snoBusy = true;
    fetch("/api/v1/bi/query", { method: "POST", credentials: "include", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
      body: JSON.stringify({ dataset: DS, dims: ["s_no", "body_article"], measures: ["bodies"], limit: 5000 }) })
      .then(function (r) { return r.json(); })
      .then(function (j) { var m = {}; (((j && (j.data || j)) || {}).rows || []).forEach(function (r) { m[String(r[0])] = String(r[1]); }); SNO = m; paint(); })
      .catch(function () { setTimeout(function () { snoBusy = false; }, 30000); });
  }
  // ---- picture -> JPEG data: URIs (big + thumb)
  function shrink(file) {
    return new Promise(function (ok, bad) {
      if (!file || !/^image\//.test(file.type)) return bad(new Error("Choose a picture file (JPG / PNG)."));
      if (file.size > 25 * 1024 * 1024) return bad(new Error("The picture is over 25 MB."));
      var fr = new FileReader();
      fr.onload = function () {
        var im = new Image();
        im.onload = function () {
          function mk(max, q) {
            var s = Math.min(1, max / Math.max(im.naturalWidth, im.naturalHeight));
            var c = document.createElement("canvas"); c.width = Math.max(1, Math.round(im.naturalWidth * s)); c.height = Math.max(1, Math.round(im.naturalHeight * s));
            var x = c.getContext("2d"); x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); x.drawImage(im, 0, 0, c.width, c.height);
            return c.toDataURL("image/jpeg", q);
          }
          var big = mk(1000, 0.82); if (big.length > 500000) big = mk(800, 0.7);
          if (big.length > 850000) return bad(new Error("The picture is too large."));
          ok({ big: big, thumb: mk(140, 0.72) });
        };
        im.onerror = function () { bad(new Error("This file is not a picture.")); };
        im.src = fr.result;
      };
      fr.onerror = function () { bad(new Error("This file could not be read.")); };
      fr.readAsDataURL(file);
    });
  }
  var CSS =
    "span.pdpu{position:absolute;right:1px;bottom:1px;font-size:11px;line-height:1;z-index:2}" +
    "html.pdbody table.data.tree.pdb tbody td.pdb-pic > span.pdpu{display:block!important}" +   // pulse-pdbody.js hides all but the photo in a photo cell
    "html.pdbody table.data.tree.pdb tbody td.pdpu-c{position:relative}" +
    "span.pdpu button{width:20px;height:20px;padding:0;border-radius:10px;border:1px solid #2F5597;background:#fff;color:#1F3864;font:700 12px/18px Calibri,'Segoe UI',sans-serif;cursor:pointer;opacity:.85;box-shadow:0 1px 2px rgba(0,0,0,.2)}" +
    "span.pdpu button:hover{background:#2F5597;color:#fff;opacity:1}" +
    "span.pdpu.none button{width:auto;padding:0 6px;border-radius:4px}" +
    "html.pdbody table.data.tree.pdb tbody td.pdpu-c span.pdpu.none{position:static;display:block;text-align:center}" +
    "span.pdpu.busy button{cursor:progress;opacity:.5}" +
    "img.pdpu-th{display:block;margin:0 auto;height:34px;width:34px;object-fit:cover;border-radius:4px;border:2px solid #70AD47;background:#fff;cursor:zoom-in}" +
    "#pdpu-msg{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:10070;background:#1F3864;color:#fff;padding:9px 16px;border-radius:8px;font:600 13px Calibri,'Segoe UI',sans-serif;box-shadow:0 6px 20px rgba(0,0,0,.3)}" +
    "#pdpu-msg.err{background:#C00000}" +
    "#pdpu-big{position:fixed;inset:0;z-index:10060;background:rgba(10,14,24,.88);display:flex;align-items:center;justify-content:center;cursor:zoom-out}" +
    "#pdpu-big img{max-width:92vw;max-height:90vh;object-fit:contain;background:#fff;border-radius:6px}";
  function css() { if (!document.getElementById("pdpu-css")) { var s = document.createElement("style"); s.id = "pdpu-css"; s.textContent = CSS; document.head.appendChild(s); } }
  function toast(t, bad) {
    var m = document.getElementById("pdpu-msg"); if (!m) { m = document.createElement("div"); m.id = "pdpu-msg"; document.body.appendChild(m); }
    m.className = bad ? "err" : ""; m.textContent = t; clearTimeout(m.__t); m.__t = setTimeout(function () { m.remove(); }, bad ? 7000 : 4500);
  }
  function txt(el) { return String(el && el.textContent || "").replace(/[​­]/g, "").replace(/^[▾▸›‹\s]+/, "").replace(/[▲▼]\s*$/, "").replace(/\s+/g, " ").trim().toUpperCase(); }
  function bodyOf(cells, heads) {
    var ba = heads.indexOf("BODY SAP ART NO");
    var m = /^(\d{10})\b/.exec(ba > 0 && cells[ba] ? cells[ba].textContent.trim() : cells[0].textContent.trim());
    if (m) return m[1];
    var lab = cells[0].textContent.trim();
    if (/^\d+$/.test(lab)) { if (!SNO) loadSno(); return SNO ? SNO[lab] || null : null; }
    return null;
  }
  function showNew(td, ba) {
    var src = NEWTH[ba]; if (!src) return;
    var th = td.querySelector("img.pdb-th");
    if (th) { if (th.src !== src.thumb) th.src = src.thumb; return; }   // pulse-pdbody.js photo: swap the picture (its click shows the big one after reload)
    var im = td.querySelector("img.pdpu-th");
    if (!im) {
      im = document.createElement("img"); im.className = "pdpu-th"; im.alt = "photo";
      im.addEventListener("click", function (e) {
        e.preventDefault(); e.stopPropagation();
        var o = document.createElement("div"); o.id = "pdpu-big"; var b = document.createElement("img"); b.src = (NEWTH[im.getAttribute("data-ba")] || {}).big || im.src;
        o.appendChild(b); o.addEventListener("click", function () { o.remove(); }); document.body.appendChild(o);
      });
      td.insertBefore(im, td.firstChild);
    }
    im.setAttribute("data-ba", ba); im.title = "New photo - " + ba; if (im.src !== src.thumb) im.src = src.thumb;
  }
  function upload(td, ba, wrap) {
    var inp = document.createElement("input"); inp.type = "file"; inp.accept = "image/*"; inp.style.display = "none";
    inp.addEventListener("change", function () {
      var f = inp.files && inp.files[0]; inp.remove(); if (!f) return;
      wrap.classList.add("busy"); toast("Uploading photo for " + ba + "…");
      shrink(f).then(function (p) {
        return fetch(API + "/" + ba, { method: "PUT", credentials: "include", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
          body: JSON.stringify({ thumb: p.thumb, big: p.big }) })
          .then(function (r) { return r.text().then(function (t) {
            var j = null; try { j = JSON.parse(t); } catch (x) { /* ignore */ }
            if (!r.ok) { var d = j && (j.detail || j.title || j.message); throw new Error(typeof d === "string" && d ? d : "Could not save (HTTP " + r.status + ")."); }
            return unwrap(j) || {};
          }); })
          .then(function (j) {
            NEWTH[ba] = p; showNew(td, ba);
            if (window.__pdMajPicsReset) window.__pdMajPicsReset();   // MAJ_CAT photo grid reads the photos again
            toast("Photo saved for " + ba + (j.mc ? " - click " + j.mc + " to see all its photos" : ""));
          });
      }).catch(function (e) { toast(e.message, true); })
        .then(function () { wrap.classList.remove("busy"); paint(); });
    });
    document.body.appendChild(inp); inp.click();
  }
  function headRow(t) {   // 07-Dec: skip pulse-asnholdtheme.js's filter / band rows
    var rs = t.tHead ? t.tHead.rows : [];
    for (var i = rs.length - 1; i >= 0; i--) if (!/(^| )ahx-(fr|band)( |$)/.test(rs[i].className)) return rs[i];
    return null;
  }
  function paint() {
    if (!on()) return;
    meta().then(function (m) {
      if (!m.up || !on()) return;
      css();
      var ts = document.querySelectorAll("table.data.tree");
      for (var i = 0; i < ts.length; i++) {
        var t = ts[i], hr = headRow(t); if (!hr) continue;
        var heads = [].map.call(hr.cells, function (c) { return txt(c.querySelector(".th-btn") || c); }), pic = heads.indexOf("PIC"); if (pic < 1) continue;
        var rows = t.tBodies[0] ? t.tBodies[0].rows : [];
        for (var r = 0; r < rows.length; r++) {
          var cells = rows[r].cells; if (cells.length !== heads.length) continue;
          var td = cells[pic], ba = bodyOf(cells, heads), w = td.querySelector("span.pdpu");
          if (!ba) { if (w) w.remove(); continue; }
          if (!td.classList.contains("pdpu-c")) td.classList.add("pdpu-c");
          if (NEWTH[ba]) showNew(td, ba);
          var has = !!td.querySelector("img.pdb-th,img.pdpu-th") || td.classList.contains("pdb-wait");
          // pu3 (09-Dec-2026, Pinku: "remove upload icon from pic row"): no upload badge on a photo - only bodies without a
          // photo keep the "Upload" pill
          if (has) { if (w) w.remove(); continue; }
          if (!w || w.getAttribute("data-ba") !== ba) {
            if (w) w.remove();
            w = document.createElement("span"); w.className = "pdpu"; w.setAttribute("data-ba", ba);
            var b = document.createElement("button"); b.type = "button";
            b.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); var s = e.currentTarget.parentNode; if (!s.classList.contains("busy")) upload(s.parentNode, s.getAttribute("data-ba"), s); });
            w.appendChild(b); td.appendChild(w);
          }
          w.classList.toggle("none", !has);
          var bt = w.firstChild, lab = has ? "↑" : "↑ Upload", tip = (has ? "Change the photo of " : "Upload a photo for ") + ba;
          if (bt.textContent !== lab) bt.textContent = lab;
          if (bt.title !== tip) bt.title = tip;
        }
      }
    });
  }
  var tm = null;
  new MutationObserver(function (ms) {
    for (var i = 0; i < ms.length; i++) { var n = ms[i].target; if (n && n.closest && n.closest("span.pdpu,#pdpu-msg")) return; }
    if (!tm) tm = setTimeout(function () { tm = null; paint(); }, 250);
  }).observe(document.documentElement, { childList: true, subtree: true });
  paint();
})();
