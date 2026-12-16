/* pulse-foldermove.js - 16-Dec-2026 (user: "there should be option to move folders up and down easy to use").
   The library's own up / down buttons sit on the folder cards, which the report table hides, and dragging a folder in the
   tree could only put it INSIDE another one. In Edit mode this adds to every folder row of the tree:
     - up and down arrow buttons (one place among the folders of the same level; keep clicking to go further);
     - dragging to the edge of a row: a line shows, and the folder is dropped right there. The middle still means "inside".
   Uses POST /api/v1/<reports|masters>/folders/{id}/move {parent_id, before_id}. The order is changed on screen at once
   (the web app's own query cache), saved in the background one by one, and re-read when the last one is saved.
   Loaded from static/index.html: <script defer src="/assets/pulse-foldermove.js?v=..."></script>. Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulseFolderMove) return;
  window.__pulseFolderMove = true;

  var TREE = 'aside[aria-label="Folders"]', ROW = TREE + ' li[role="treeitem"] > div';
  function onLibrary() { return /^\/(reports|masters)\/?$/.test(location.pathname); }
  function csrf() { var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/); return m ? decodeURIComponent(m[1]) : ""; }

  // ------------------------------------------------------------------ the web app's own data
  function fiberOf(el) {
    for (var k in el) if (k.indexOf("__reactFiber") === 0) return el[k];
    return null;
  }
  function folderId(li) {
    for (var f = fiberOf(li), i = 0; f && i < 6; i++, f = f.return) {
      var p = f.memoizedProps;
      if (p && p.f && p.f.id && p.idx) return String(p.f.id);
    }
    return null;
  }
  var client = null;
  function queryClient(el) {
    for (var f = client ? null : fiberOf(el); f; f = f.return) {
      var c = f.memoizedProps && f.memoizedProps.client;
      if (c && c.getQueryCache && c.setQueryData) { client = c; break; }
    }
    return client;
  }
  // The loaded tree that holds this folder: { key: ["lib-tree", section, tree], folders }
  function treeOf(li, id) {
    var c = queryClient(li);
    if (!c) return null;
    var qs = c.getQueryCache().getAll();
    for (var i = 0; i < qs.length; i++) {
      var k = qs[i].queryKey, d = k && k[0] === "lib-tree" && qs[i].state.data;
      var fs = d && d.data && d.data.folders;
      if (fs && fs.some(function (x) { return x.id === id; })) return { key: k, folders: fs };
    }
    return null;
  }
  function byId(t, id) { return t.folders.filter(function (f) { return f.id === id; })[0] || null; }
  function siblings(t, parent) {   // same order as the tree shows
    return t.folders.filter(function (f) { return (f.parent_id || null) === (parent || null); })
      .sort(function (a, b) { return a.sort_order - b.sort_order || a.name.localeCompare(b.name); });
  }
  function isInside(t, id, top) {   // id is top, or somewhere under it
    for (var f = byId(t, id), n = 0; f && n < 50; f = f.parent_id ? byId(t, f.parent_id) : null, n++) if (f.id === top) return true;
    return false;
  }

  // ------------------------------------------------------------------ move: on screen first, then saved
  var queue = Promise.resolve(), waiting = 0;
  function move(t, id, parent, beforeId) {
    parent = parent || null;
    var me = byId(t, id), list = siblings(t, parent).filter(function (f) { return f.id !== id; }), at = list.length;
    if (beforeId) list.forEach(function (f, i) { if (f.id === beforeId) at = i; });
    list.splice(at, 0, me);
    var place = {};
    list.forEach(function (f, i) { place[f.id] = (i + 1) * 10; });
    client.cancelQueries({ queryKey: t.key });   // a re-read already under way would put the old order back
    client.setQueryData(t.key, function (old) {
      if (!old) return old;
      return Object.assign({}, old, { data: Object.assign({}, old.data, { folders: old.data.folders.map(function (f) {
        if (!(f.id in place)) return f;
        return Object.assign({}, f, { sort_order: place[f.id] }, f.id === id ? { parent_id: parent } : null);
      }) }) });
    });
    waiting++;
    queue = queue.then(function () {
      var body = { parent_id: parent };
      if (beforeId) body.before_id = beforeId; else body.sort_order = list.length;
      return fetch("/api/v1/" + t.key[1] + "/folders/" + encodeURIComponent(id) + "/move", {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", Accept: "application/json", "X-CSRF-Token": csrf() },
        body: JSON.stringify(body)
      }).then(function (r) {
        if (r.ok) return;
        return r.json().catch(function () { return {}; }).then(function (j) {
          throw new Error((j.error && j.error.message) || (typeof j.detail === "string" && j.detail) || "HTTP " + r.status);
        });
      });
    }).catch(function (e) { toast('"' + me.name + '" was not moved: ' + (e.message || e)); }).then(function () {
      if (!--waiting) client.invalidateQueries({ queryKey: t.key });
    });
  }

  function toast(text) {
    var d = document.createElement("div");
    d.setAttribute("role", "alert");
    d.textContent = text;
    d.style.cssText = "position:fixed;bottom:20px;left:50%;transform:translateX(-50%);z-index:9999;background:#991b1b;color:#fff;" +
      "padding:8px 14px;border-radius:8px;font-size:13px;box-shadow:0 6px 20px rgba(0,0,0,.2)";
    document.body.appendChild(d);
    setTimeout(function () { d.remove(); }, 6000);
  }

  // ------------------------------------------------------------------ arrow buttons
  function step(li, dir) {
    var id = folderId(li), t = id && treeOf(li, id);
    if (!t) return;
    var me = byId(t, id), list = siblings(t, me.parent_id), to = list.indexOf(me) + dir;
    if (to < 0 || to >= list.length) return;
    var before = dir < 0 ? list[to] : list[to + 1];
    move(t, id, me.parent_id, before ? before.id : null);
    setTimeout(function () {   // the row has moved: keep the focus on its button, in view, and show which one it was
      decorate();
      var row = li.firstElementChild, b = row && row.querySelector(dir < 0 ? ".pulse-fm-up" : ".pulse-fm-down");
      if (!b) return;
      if (b.disabled) b = row.querySelector(".pulse-fm button:not(:disabled)");
      if (b) b.focus({ preventScroll: true });
      row.scrollIntoView({ block: "nearest" });
      row.classList.remove("pulse-fm-moved");
      void row.offsetWidth;
      row.classList.add("pulse-fm-moved");
    }, 60);
  }
  function button(cls, sign, li, dir) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = cls;
    b.textContent = sign;
    b.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); step(li, dir); });
    return b;
  }
  function decorate() {
    if (!onLibrary()) return;
    Array.prototype.forEach.call(document.querySelectorAll(ROW), function (row) {
      var box = row.querySelector(":scope > .pulse-fm"), li = row.parentNode;
      if (row.getAttribute("draggable") !== "true") { if (box) box.remove(); return; }   // not in Edit mode
      var name = (row.querySelector(".truncate") || row).textContent;
      if (!box) {
        box = document.createElement("span");
        box.className = "pulse-fm";
        box.appendChild(button("pulse-fm-up", "▲", li, -1));
        box.appendChild(button("pulse-fm-down", "▼", li, 1));
        row.appendChild(box);
      }
      var up = box.firstChild, down = box.lastChild;
      up.disabled = !li.previousElementSibling;
      down.disabled = !li.nextElementSibling;
      if (up.title !== "Move " + name + " up") {
        up.title = "Move " + name + " up"; up.setAttribute("aria-label", up.title);
        down.title = "Move " + name + " down"; down.setAttribute("aria-label", down.title);
      }
    });
  }

  // ------------------------------------------------------------------ drag to the edge of a row = drop between
  var dragged = null, mark = null;   // mark = { row, where }
  function rowAt(e) { return e.target && e.target.closest ? e.target.closest(ROW) : null; }
  function setMark(row, where) {
    if (mark && mark.row === row && mark.where === where) return;
    if (mark) mark.row.classList.remove("pulse-fm-before", "pulse-fm-after");
    mark = row ? { row: row, where: where } : null;
    if (!mark) return;
    row.classList.add("pulse-fm-" + where);
    row.dispatchEvent(new DragEvent("dragleave", { bubbles: true }));   // clears the web app's "inside" outline
  }
  function edge(e, row) {
    var r = row.getBoundingClientRect(), y = (e.clientY - r.top) / r.height;
    if (y < 0.3) return "before";
    // below an open folder's row come its own sub-folders, so "after" is not offered there
    if (y > 0.7 && row.parentNode.getAttribute("aria-expanded") !== "true") return "after";
    return null;
  }
  document.addEventListener("dragstart", function (e) {
    var row = onLibrary() && rowAt(e);
    dragged = row ? folderId(row.parentNode) : null;
  }, true);
  document.addEventListener("dragover", function (e) {
    if (!dragged) return;
    var row = rowAt(e), where = row && edge(e, row);
    if (!where) return setMark(null);
    var id = folderId(row.parentNode), t = id && treeOf(row.parentNode, id);
    if (!t || !byId(t, dragged) || isInside(t, id, dragged)) return setMark(null);
    e.preventDefault();
    e.stopPropagation();
    e.dataTransfer.dropEffect = "move";
    setMark(row, where);
  }, true);
  document.addEventListener("drop", function (e) {
    var m = mark, id = dragged;
    setMark(null);
    dragged = null;
    if (!m || !id || rowAt(e) !== m.row) return;
    e.preventDefault();
    e.stopPropagation();
    var li = m.row.parentNode, target = folderId(li), t = target && treeOf(li, target);
    if (!t) return;
    var parent = byId(t, target).parent_id || null, me = byId(t, id), all = siblings(t, parent), before = target;
    if (m.where === "after") {
      var rest = all.filter(function (f) { return f.id !== id; });
      var next = rest[rest.map(function (f) { return f.id; }).indexOf(target) + 1];
      before = next ? next.id : null;
    }
    if ((me.parent_id || null) === parent) {   // dropped where it already is
      var after = all[all.indexOf(me) + 1];
      if ((after ? after.id : null) === before) return;
    }
    move(t, id, parent, before);
  }, true);
  document.addEventListener("dragend", function () { setMark(null); dragged = null; }, true);

  // ------------------------------------------------------------------ styles, start
  var css = document.createElement("style");
  css.textContent =
    ".pulse-fm{display:inline-flex;gap:2px;flex-shrink:0;padding-right:3px}" +
    ".pulse-fm button{width:22px;height:22px;padding:0;border:1px solid var(--border,#d4d4d8);border-radius:5px;" +
    "background:var(--surface,#fff);color:var(--text,#111);font-size:9px;line-height:1;cursor:pointer}" +
    ".pulse-fm button:hover:not(:disabled){background:var(--brand,#b91c1c);border-color:var(--brand,#b91c1c);color:#fff}" +
    ".pulse-fm button:disabled{opacity:.3;cursor:default}" +
    "@media (pointer:coarse){.pulse-fm button{width:34px;height:34px;font-size:12px}}" +
    ".pulse-fm-before{box-shadow:0 -3px 0 var(--brand,#b91c1c)}.pulse-fm-after{box-shadow:0 3px 0 var(--brand,#b91c1c)}" +
    "@keyframes pulse-fm-moved{from{background-color:var(--info-soft,#dbeafe)}}.pulse-fm-moved{animation:pulse-fm-moved 1.2s}";
  document.head.appendChild(css);
  var timer = null;
  new MutationObserver(function () {
    if (onLibrary() && !timer) timer = setTimeout(function () { timer = null; decorate(); }, 80);
  }).observe(document.documentElement, { childList: true, subtree: true });
})();
