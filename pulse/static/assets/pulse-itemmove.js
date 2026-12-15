/* pulse-itemmove.js - 15-Dec-2026 ("next to arrow buttons, add another button - Move which when clicked should give
   folder where it should move"). In the report library's Edit mode a report row only had up / down / remove, so a
   report could not change folder without being removed and added again. This adds a "Move" button after the arrows;
   it opens a folder picker (any department tree the user can edit, current one first) and calls the existing
   PUT /api/v1/reports/items/{id} {folder_id}, which keeps the same library entry and puts it last in the new folder.
   The page then reloads and comes back in Edit mode on the same folder.
   Same button in web/src/pages/reports/Browser.tsx (ItemMoveDialog) for the next build.
   Loaded from static/index.html: <script defer src="/assets/pulse-itemmove.js?v=..."></script>. Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulseItemMove) return;
  window.__pulseItemMove = true;

  var API = "/api/v1/reports";
  var REEDIT = "pulse-itemmove-reedit";

  function onLibrary() { return /^\/reports\/?$/.test(location.pathname); }
  function qp(k) { return new URLSearchParams(location.search).get(k); }
  function csrf() { var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/); return m ? decodeURIComponent(m[1]) : ""; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return "&#" + c.charCodeAt(0) + ";"; }); }
  function getJSON(url) {
    return fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    });
  }

  // ------------------------------------------------------------------ which report does a row stand for
  // The web app lists the open folder's items sorted by sort_order, then title; each edit-mode row has a
  // "Remove <title>" button. The row's position in that list + its title identify the item.
  function rowsOf(list) { return Array.prototype.filter.call(list.children, function (li) { return li.tagName === "LI"; }); }
  function titleOf(li) {
    var rm = li.querySelector('button[aria-label^="Remove "]');
    return rm ? rm.getAttribute("aria-label").slice(7) : null;
  }
  function folderItems(tree, folderId) {
    return (tree.items || []).filter(function (it) { return it.folder_id === folderId; })
      .sort(function (a, b) { return a.sort_order - b.sort_order || String(a.title).localeCompare(String(b.title)); });
  }

  // ------------------------------------------------------------------ inject the buttons
  function decorate() {
    if (!onLibrary() || !qp("folder")) return;
    var removes = document.querySelectorAll('section[aria-label="Folder contents"] li button[aria-label^="Remove "]');
    Array.prototype.forEach.call(removes, function (rm) {
      var span = rm.parentNode;
      if (!span || span.querySelector(".pulse-itemmove-btn")) return;
      var b = document.createElement("button");
      b.type = "button";
      b.className = "btn btn-sm pulse-itemmove-btn";
      b.textContent = "Move";
      b.title = "Move this report to another folder";
      b.setAttribute("aria-label", "Move " + titleOf(rm.closest("li")) + " to another folder");
      b.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); start(rm.closest("li")); });
      span.insertBefore(b, rm);
    });
  }

  // ------------------------------------------------------------------ picker
  var state = null;   // { item, trees, tree, folders, target }

  function start(li) {
    var tree = qp("tree"), folder = qp("folder"), title = titleOf(li);
    var list = li.parentNode, idx = rowsOf(list).indexOf(li);
    Promise.all([getJSON(API + "/tree?tree=" + encodeURIComponent(tree)), getJSON(API + "/trees")]).then(function (r) {
      var items = folderItems(r[0].data, folder);
      var item = items[idx] && items[idx].title === title ? items[idx]
        : items.filter(function (it) { return it.title === title; })[0];
      if (!item) throw new Error("Could not find this report in the folder. Refresh the page and try again.");
      var trees = (r[1].data || []).filter(function (t) { return t.can_edit; });
      trees.sort(function (a, b) { return (a.tree === tree ? -1 : 0) - (b.tree === tree ? -1 : 0); });
      state = { item: item, from: folder, trees: trees, tree: tree, folders: r[0].data.folders, target: null };
      dialog();
    }).catch(function (e) { alert(e.message || String(e)); });
  }

  function folderOptions() {
    var kids = {};
    state.folders.forEach(function (f) { (kids[f.parent_id || ""] = kids[f.parent_id || ""] || []).push(f); });
    Object.keys(kids).forEach(function (k) {
      kids[k].sort(function (a, b) { return a.sort_order - b.sort_order || a.name.localeCompare(b.name); });
    });
    var out = [];
    (function walk(p, d) {
      (kids[p] || []).forEach(function (f) {
        out.push('<option value="' + esc(f.id) + '"' + (f.id === state.from ? " disabled" : "") + ">" +
          esc(new Array(d + 1).join("   ") + (d ? "└ " : "") + f.name) +
          (f.id === state.from ? " (current)" : "") + "</option>");
        walk(f.id, d + 1);
      });
    })("", 0);
    return out.join("");
  }

  function dialog() {
    close();
    var ov = document.createElement("div");
    ov.id = "pulse-itemmove";
    ov.setAttribute("role", "dialog");
    ov.setAttribute("aria-modal", "true");
    ov.setAttribute("aria-label", "Move report");
    ov.style.cssText = "position:fixed;inset:0;z-index:9999;background:rgba(15,23,42,.45);display:flex;align-items:flex-start;justify-content:center;padding:6vh 12px;";
    ov.innerHTML =
      '<div style="background:var(--surface,#fff);color:var(--text,#111);border:1px solid var(--border,#ddd);border-radius:12px;width:min(560px,100%);box-shadow:0 20px 50px rgba(0,0,0,.25);">' +
      '<div style="padding:14px 18px;border-bottom:1px solid var(--border,#ddd);font-weight:600">Move "' + esc(state.item.title) + '" to…</div>' +
      '<div style="padding:14px 18px;display:flex;flex-direction:column;gap:10px">' +
      '<label style="font-size:13px">Department<br><select class="select pim-tree" style="width:100%">' +
      state.trees.map(function (t) {
        return '<option value="' + esc(t.tree) + '"' + (t.tree === state.tree ? " selected" : "") + ">" + esc(t.name || t.tree) + "</option>";
      }).join("") + "</select></label>" +
      '<label style="font-size:13px">Folder<br><select class="select pim-folder" size="14" style="width:100%;height:auto;white-space:pre">' +
      folderOptions() + "</select></label>" +
      '<p class="pim-err" role="alert" style="color:var(--bad,#b91c1c);margin:0;display:none"></p></div>' +
      '<div style="padding:12px 18px;border-top:1px solid var(--border,#ddd);display:flex;justify-content:flex-end;gap:8px">' +
      '<button type="button" class="btn pim-cancel">Cancel</button>' +
      '<button type="button" class="btn btn-primary pim-go" disabled>Move</button></div></div>';
    document.body.appendChild(ov);

    var sel = ov.querySelector(".pim-folder"), go = ov.querySelector(".pim-go"), err = ov.querySelector(".pim-err");
    function showErr(t) { err.textContent = t; err.style.display = t ? "" : "none"; }
    sel.addEventListener("change", function () { state.target = sel.value || null; go.disabled = !state.target; showErr(""); });
    sel.addEventListener("dblclick", function () { if (state.target) go.click(); });
    ov.querySelector(".pim-tree").addEventListener("change", function (e) {
      var t = e.target.value;
      getJSON(API + "/tree?tree=" + encodeURIComponent(t)).then(function (r) {
        state.tree = t; state.folders = r.data.folders || []; state.target = null;
        sel.innerHTML = folderOptions() || '<option disabled>(no folders in this department)</option>';
        go.disabled = true; showErr("");
      }).catch(function (x) { showErr("Could not load folders: " + x.message); });
    });
    ov.querySelector(".pim-cancel").addEventListener("click", close);
    ov.addEventListener("click", function (e) { if (e.target === ov) close(); });
    ov.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
    go.addEventListener("click", function () {
      if (!state.target) return;
      go.disabled = true; go.textContent = "Moving…";
      fetch(API + "/items/" + encodeURIComponent(state.item.id), {
        method: "PUT", credentials: "same-origin",
        headers: { "Content-Type": "application/json", Accept: "application/json", "X-CSRF-Token": csrf() },
        body: JSON.stringify({ folder_id: state.target })
      }).then(function (r) {
        if (r.ok) {
          sessionStorage.setItem(REEDIT, JSON.stringify({ at: Date.now(), msg: 'Moved "' + state.item.title + '".' }));
          location.reload();
          return;
        }
        return r.json().catch(function () { return {}; }).then(function (j) {
          throw new Error((j && (j.detail || (j.error && j.error.message))) || "HTTP " + r.status);
        });
      }).catch(function (x) { go.disabled = false; go.textContent = "Move"; showErr("Move failed: " + (x.message || x)); });
    });
    sel.focus();
  }

  function close() { var o = document.getElementById("pulse-itemmove"); if (o) o.parentNode.removeChild(o); }

  // ------------------------------------------------------------------ after the reload: back into Edit mode
  function reEdit() {
    var raw = sessionStorage.getItem(REEDIT);
    if (!raw) return;
    var s; try { s = JSON.parse(raw); } catch (e) { s = null; }
    if (!s || Date.now() - s.at > 60000) { sessionStorage.removeItem(REEDIT); return; }
    var tries = 0;
    (function poll() {
      var btn = Array.prototype.filter.call(document.querySelectorAll('aside button[aria-pressed]'), function (b) {
        return /edit/i.test(b.textContent || "");
      })[0];
      if (btn) {
        sessionStorage.removeItem(REEDIT);
        if (btn.getAttribute("aria-pressed") !== "true") btn.click();
        toast(s.msg);
        return;
      }
      if (++tries < 60) setTimeout(poll, 250); else sessionStorage.removeItem(REEDIT);
    })();
  }
  function toast(t) {
    var d = document.createElement("div");
    d.setAttribute("role", "status");
    d.textContent = t;
    d.style.cssText = "position:fixed;bottom:20px;left:50%;transform:translateX(-50%);z-index:9999;background:#065f46;color:#fff;padding:8px 14px;border-radius:8px;font-size:13px;box-shadow:0 6px 20px rgba(0,0,0,.2)";
    document.body.appendChild(d);
    setTimeout(function () { if (d.parentNode) d.parentNode.removeChild(d); }, 3500);
  }

  var t = null;
  function schedule() { if (!t) t = setTimeout(function () { t = null; decorate(); }, 120); }
  new MutationObserver(function () { if (onLibrary()) schedule(); })
    .observe(document.documentElement, { childList: true, subtree: true });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", reEdit); else reEdit();
})();
