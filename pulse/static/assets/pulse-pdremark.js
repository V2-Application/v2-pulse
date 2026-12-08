/* pulse-pdremark.js - editable REMARK on CRTN WIP REPORT - DD03 (B&M > PRODUCT DEVELOPMENT, Masters page crtn-wip-dd03), 30-Nov-2026, V65022.
   Every REMARK cell gets a small pencil button. Click it (or press F2 on the cell) -> a box opens: type the remark, Enter / Save keeps it,
   Esc / Cancel closes. Saved for everyone through PUT /api/v1/pd-remarks/<code> (back end pulse/modules/pdremark.py), one remark per
   MASTER PRODUCTION ORDER, into Snowflake PULSE.CRTN_WIP_REMARK - so it shows in filters, sorting and the Excel download.
   Anyone who can open the report can edit. An empty remark clears it.
   Loaded from index.html: <script defer src="/assets/pulse-pdremark.js?v=..."></script>      Undo: remove that tag.
   More reports: add the master code to the back end REPORTS and to CODES below. */
(function () {
  "use strict";
  if (window.__pdRemark && window.__pdRemark.stop) window.__pdRemark.stop();
  var CODES = { "crtn-wip-dd03": { keyLabel: "MASTER PRODUCTION ORDER", remarkLabel: "REMARK" } };
  var MAX = 500;
  var TITLE_SUFFIX = /\s+-\s+drag to move.*$/i;
  var saved = {};   // code|key -> remark saved in this visit (shown until the grid reloads it from the server)

  function code() {
    var m = /^\/(?:masters|reports)\/view\/([^\/?#]+)/.exec(location.pathname);
    return m && CODES[m[1].toLowerCase()] ? m[1].toLowerCase() : null;
  }
  function grid() { return document.querySelector("table.data.zebra.xl"); }
  function headText(th) {
    var t = (th.getAttribute("title") || "").replace(TITLE_SUFFIX, "").trim();
    return (t || (th.textContent || "").replace(/\s+/g, " ").trim()).toUpperCase();
  }
  function csrf() { var m = /(?:^|;\s*)pulse_csrf=([^;]+)/.exec(document.cookie); return m ? decodeURIComponent(m[1]) : ""; }
  function css() {
    if (document.getElementById("pdr-css")) return;
    var s = document.createElement("style");
    s.id = "pdr-css";
    s.textContent =
      "td.pdr-cell{position:relative;padding-right:22px !important;min-width:140px}" +
      "td.pdr-cell.pdr-over{font-size:0 !important}" +
      "td.pdr-cell .pdr-val{font-size:12px}" +
      ".pdr-btn{position:absolute;right:2px;top:50%;transform:translateY(-50%);width:18px;height:18px;padding:0;border:1px solid var(--border,#ccd);" +
        "border-radius:4px;background:var(--surface,#fff);color:var(--text,#222);font:12px/16px system-ui,sans-serif;cursor:pointer;opacity:.55}" +
      "tr:hover .pdr-btn,.pdr-btn:focus{opacity:1}" +
      "#pdr-box{position:fixed;z-index:9999;width:340px;padding:8px;border:1px solid var(--border-strong,#999);border-radius:8px;background:var(--surface,#fff);" +
        "color:var(--text,#222);box-shadow:0 6px 18px rgba(0,0,0,.22);font:12px system-ui,sans-serif}" +
      "#pdr-box textarea{width:100%;box-sizing:border-box;height:70px;font:12px system-ui,sans-serif;resize:vertical}" +
      "#pdr-box .pdr-row{display:flex;gap:6px;justify-content:flex-end;align-items:center;margin-top:6px}" +
      "#pdr-box .pdr-msg{flex:1;color:var(--muted,#666)}#pdr-box .pdr-err{color:#c62828}";
    document.head.appendChild(s);
  }

  var box = null;
  function closeBox() { if (box) { box.remove(); box = null; } }
  function openBox(td, c, key, current) {
    closeBox();
    box = document.createElement("div");
    box.id = "pdr-box";
    box.innerHTML = "<div style='font-weight:600;margin-bottom:4px'></div><textarea maxlength='" + MAX + "'></textarea>" +
      "<div class='pdr-row'><span class='pdr-msg'></span><button type='button' class='btn btn-sm pdr-cancel'>Cancel</button>" +
      "<button type='button' class='btn btn-sm btn-primary pdr-save'>Save</button></div>";
    box.firstChild.textContent = "REMARK - MPO " + key;
    var ta = box.querySelector("textarea"), msg = box.querySelector(".pdr-msg"), sv = box.querySelector(".pdr-save");
    ta.value = current;
    msg.textContent = current.length + " / " + MAX;
    ta.addEventListener("input", function () { msg.className = "pdr-msg"; msg.textContent = ta.value.length + " / " + MAX; });
    ["mousedown", "click", "dblclick", "keydown", "copy", "paste"].forEach(function (ev) { box.addEventListener(ev, function (e) { e.stopPropagation(); }); });
    ta.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { e.preventDefault(); closeBox(); }
      else if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); save(); }
    });
    box.querySelector(".pdr-cancel").onclick = closeBox;
    sv.onclick = save;
    function save() {
      sv.disabled = true; msg.className = "pdr-msg"; msg.textContent = "Saving...";
      fetch("/api/v1/pd-remarks/" + c, {
        method: "PUT", credentials: "include",
        headers: { "Content-Type": "application/json", Accept: "application/json", "X-CSRF-Token": csrf() },
        body: JSON.stringify({ key: key, remark: ta.value })
      }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (j) { return { ok: r.ok, status: r.status, j: j }; });
      }).then(function (res) {
        if (!res.ok || !res.j || !res.j.ok) throw new Error((res.j && (res.j.detail || res.j.message)) || ("HTTP " + res.status));
        saved[c + "|" + key] = res.j.remark || "";
        closeBox(); run();
      }).catch(function (e) {
        sv.disabled = false; msg.className = "pdr-msg pdr-err"; msg.textContent = "Not saved: " + (e && e.message ? e.message : e);
      });
    }
    document.body.appendChild(box);
    var r = td.getBoundingClientRect();
    box.style.left = Math.max(8, Math.min(r.left, window.innerWidth - 356)) + "px";
    box.style.top = (r.bottom + 160 < window.innerHeight ? r.bottom + 4 : Math.max(8, r.top - 150)) + "px";
    ta.focus(); ta.select();
  }

  function cellText(td) {
    var own = "";
    for (var n = td.firstChild; n; n = n.nextSibling) {
      if (n.nodeType === 1 && (n.classList.contains("pdr-btn") || n.classList.contains("pdr-val"))) continue;
      own += n.textContent;
    }
    own = own.trim();
    return own === "—" ? "" : own;   // the grid shows an em dash for an empty cell
  }

  var busy = false;
  function run() {
    if (busy) return;
    busy = true;
    try {
      var c = code(), t = grid();
      if (!c || !t || !t.tHead || !t.tHead.rows.length) { if (!c) closeBox(); return; }
      css();
      var cfg = CODES[c], ths = t.tHead.rows[t.tHead.rows.length - 1].cells, ki = -1, ri = -1;
      for (var i = 0; i < ths.length; i++) {
        var h = headText(ths[i]);
        if (h === cfg.keyLabel) ki = i; else if (h === cfg.remarkLabel) ri = i;
      }
      if (ki < 0 || ri < 0) return;
      var rows = t.tBodies.length ? t.tBodies[0].rows : [];
      for (var r = 0; r < rows.length; r++) {
        var kc = rows[r].cells[ki], td = rows[r].cells[ri];
        if (!kc || !td) continue;
        var key = (kc.textContent || "").trim();
        if (!key || key === "—") continue;
        if (!td.classList.contains("pdr-cell")) td.classList.add("pdr-cell");
        if (td.getAttribute("data-pdr-key") !== key) td.setAttribute("data-pdr-key", key);
        var btn = td.querySelector(".pdr-btn");
        if (!btn) {
          btn = document.createElement("button");
          btn.type = "button"; btn.className = "pdr-btn"; btn.textContent = "✎"; btn.title = "Edit remark";
          ["mousedown", "dblclick"].forEach(function (ev) { btn.addEventListener(ev, function (e) { e.stopPropagation(); e.preventDefault(); }); });
          btn.addEventListener("click", function (e) {
            e.stopPropagation(); e.preventDefault();
            var cell = this.closest("td"), k = cell.getAttribute("data-pdr-key"), sk = code() + "|" + k;
            openBox(cell, code(), k, Object.prototype.hasOwnProperty.call(saved, sk) ? saved[sk] : cellText(cell));
          });
          td.appendChild(btn);
        }
        // a value saved in this visit wins until the grid shows the same text from the server
        var sk = c + "|" + key, over = Object.prototype.hasOwnProperty.call(saved, sk) && saved[sk] !== cellText(td);
        var val = td.querySelector(".pdr-val");
        if (over) {
          if (!val) { val = document.createElement("span"); val.className = "pdr-val"; td.insertBefore(val, btn); }
          if (val.textContent !== (saved[sk] || "—")) val.textContent = saved[sk] || "—";
          if (!td.classList.contains("pdr-over")) td.classList.add("pdr-over");
        } else {
          if (val) val.remove();
          if (td.classList.contains("pdr-over")) td.classList.remove("pdr-over");
        }
      }
    } catch (e) { /* never break the page */ }
    finally { busy = false; }
  }
  function onKey(e) {   // F2 on a selected / focused REMARK cell opens the box
    if (e.key !== "F2" || !code()) return;
    var td = document.activeElement && document.activeElement.closest ? document.activeElement.closest("td.pdr-cell") : null;
    td = td || document.querySelector("td.pdr-cell[aria-selected='true'], td.pdr-cell.selected, td.pdr-cell.sel");
    var b = td && td.querySelector(".pdr-btn");
    if (b) { e.preventDefault(); b.click(); }
  }
  var timer = 0;
  function soon() { if (timer) return; timer = setTimeout(function () { timer = 0; run(); }, 150); }
  var mo = new MutationObserver(soon);
  mo.observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  document.addEventListener("keydown", onKey, true);
  window.addEventListener("popstate", soon);
  soon();
  window.__pdRemark = { stop: function () { mo.disconnect(); document.removeEventListener("keydown", onKey, true); window.removeEventListener("popstate", soon); closeBox(); }, run: run };
})();
