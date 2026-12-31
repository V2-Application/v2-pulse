/* pulse-kidsatr.js - KIDS VAR ATR REPORT (Masters page mdm-kids-var-atr), 31-Dec-2026, V16530: STATUS (OPEN / CLOSED) and REMARKS are typed in the grid.
   Pencil in the STATUS and REMARKS cells -> one box with both; Enter / Save keeps it, Esc / Cancel closes. PUT /api/v1/kids-var-atr
   (pulse/modules/kidsatr.py) -> Snowflake PULSE.MDM_KIDS_VAR_GAP_ATR. CLOSED = the article leaves KIDS VAR GAP REPORT.
   Loaded from index.html. Undo: remove that tag. */
(function () {
  "use strict";
  var MAX = 500, saved = {}, box = null, timer = 0;
  function on() { return /^\/masters\/view\/mdm-kids-var-atr\/?$/.test(location.pathname); }
  function head(th) { var t = (th.getAttribute("title") || "").replace(/\s+-\s+drag to move.*$/i, "").trim(); return (t || th.textContent || "").replace(/\s+/g, " ").trim().toUpperCase(); }
  function csrf() { var m = /(?:^|;\s*)pulse_csrf=([^;]+)/.exec(document.cookie); return m ? decodeURIComponent(m[1]) : ""; }
  function css() {
    if (document.getElementById("kat-css")) return;
    var s = document.createElement("style"); s.id = "kat-css";
    s.textContent = "td.kat{position:relative;padding-right:24px !important;min-width:90px}td.kat-r{min-width:180px}td.kat.kat-over{font-size:0 !important}td.kat .kat-v{font-size:12px}" +
      ".kat-b{position:absolute;right:2px;top:50%;transform:translateY(-50%);width:18px;height:18px;padding:0;border:1px solid var(--border,#ccd);border-radius:4px;background:var(--surface,#fff);color:var(--text,#222);font:12px/16px system-ui,sans-serif;cursor:pointer;opacity:.6}" +
      "tr:hover .kat-b,.kat-b:focus{opacity:1}" +
      "#kat-box{position:fixed;z-index:9999;width:340px;padding:10px;border:1px solid var(--border-strong,#999);border-radius:8px;background:var(--surface,#fff);color:var(--text,#222);box-shadow:0 6px 18px rgba(0,0,0,.22);font:12px system-ui,sans-serif}" +
      "#kat-box label{display:block;font-weight:600;margin:6px 0 2px}#kat-box select,#kat-box textarea{width:100%;box-sizing:border-box;font:12px system-ui,sans-serif;background:var(--surface,#fff);color:inherit;border:1px solid var(--border,#ccd);border-radius:4px;padding:4px}" +
      "#kat-box textarea{height:64px;resize:vertical}#kat-box .row{display:flex;gap:6px;align-items:center;margin-top:8px}#kat-box .msg{flex:1;color:var(--muted,#666)}#kat-box .err{color:#c62828}";
    document.head.appendChild(s);
  }
  function close() { if (box) { box.remove(); box = null; } }
  function text(td) {   // the grid's own text, without the pencil and the just-saved value
    var o = "";
    for (var n = td.firstChild; n; n = n.nextSibling) if (!(n.nodeType === 1 && /\bkat-[bv]\b/.test(n.className))) o += n.textContent;
    o = o.trim(); return o === "\u2014" ? "" : o;
  }
  function open(td, key, st, rm) {
    close();
    box = document.createElement("div"); box.id = "kat-box"; box.setAttribute("role", "dialog"); box.setAttribute("aria-label", "ATR status and remarks");
    box.innerHTML = "<b></b><label for='kat-s'>STATUS</label><select id='kat-s'><option>OPEN</option><option>CLOSED</option></select><label for='kat-t'>REMARKS</label><textarea id='kat-t' maxlength='" + MAX + "'></textarea>" +
      "<div class='row'><span class='msg'></span><button type='button' class='btn btn-sm c'>Cancel</button><button type='button' class='btn btn-sm btn-primary s'>Save</button></div>";
    box.firstChild.textContent = "ARTICLE " + key;
    var me = box, se = box.querySelector("select"), ta = box.querySelector("textarea"), msg = box.querySelector(".msg"), sv = box.querySelector(".s");
    se.value = st === "CLOSED" ? "CLOSED" : "OPEN"; ta.value = rm;
    ["mousedown", "click", "dblclick", "keydown", "copy", "paste"].forEach(function (ev) { me.addEventListener(ev, function (e) { e.stopPropagation(); }); });
    me.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { e.preventDefault(); close(); } else if (e.key === "Enter" && !e.shiftKey && e.target === ta) { e.preventDefault(); save(); }
    });
    me.querySelector(".c").onclick = close; sv.onclick = save;
    function save() {
      if (sv.disabled) return;
      sv.disabled = true; msg.className = "msg"; msg.textContent = "Saving...";
      fetch("/api/v1/kids-var-atr", { method: "PUT", credentials: "include", headers: { "Content-Type": "application/json", Accept: "application/json", "X-CSRF-Token": csrf() },
        body: JSON.stringify({ key: key, status: se.value, remarks: ta.value }) })
        .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok || !j.ok) throw new Error(typeof j.detail === "string" ? j.detail : j.message || "HTTP " + r.status); return j; }); })
        .then(function (j) { saved[key] = { STATUS: j.status, REMARKS: j.remarks || "" }; if (box === me) close(); run(); })
        .catch(function (e) { sv.disabled = false; msg.className = "msg err"; msg.textContent = "Not saved: " + e.message; });
    }
    document.body.appendChild(box);
    var r = td.getBoundingClientRect();
    box.style.left = Math.max(8, Math.min(r.left, innerWidth - 356)) + "px";
    box.style.top = (r.bottom + 220 < innerHeight ? r.bottom + 4 : Math.max(8, r.top - 214)) + "px";
    se.focus();
  }
  function run() {
    var t = on() && document.querySelector("main table.data");
    if (!on()) { close(); return; }
    if (!t || !t.tHead || !t.tHead.rows.length) return;
    css();
    var h = t.tHead.rows[t.tHead.rows.length - 1].cells, ix = {};
    for (var i = 0; i < h.length; i++) { var n = head(h[i]); if (/^(VARIANT ARTICLE|STATUS|REMARKS)$/.test(n)) ix[n] = i; }
    if (ix["VARIANT ARTICLE"] == null || !t.tBodies[0]) return;
    [].forEach.call(t.tBodies[0].rows, function (row) {
      var kc = row.cells[ix["VARIANT ARTICLE"]], key = kc ? kc.textContent.trim() : "";
      if (!/^\d+$/.test(key)) return;
      ["STATUS", "REMARKS"].forEach(function (c) {
        var td = ix[c] != null && row.cells[ix[c]]; if (!td) return;
        td.classList.add("kat"); if (c === "REMARKS") td.classList.add("kat-r");
        td.setAttribute("data-kat", key);
        var b = td.querySelector(".kat-b"), v = td.querySelector(".kat-v"), sv = saved[key], over = sv && sv[c] !== text(td);
        if (!b) {
          b = document.createElement("button"); b.type = "button"; b.className = "kat-b"; b.textContent = "\u270E"; b.title = "Type STATUS / REMARKS"; b.setAttribute("aria-label", b.title);
          ["mousedown", "dblclick"].forEach(function (ev) { b.addEventListener(ev, function (e) { e.stopPropagation(); e.preventDefault(); }); });
          b.addEventListener("click", function (e) {
            e.stopPropagation(); e.preventDefault();
            var cell = this.closest("td"), k = cell.getAttribute("data-kat"), rw = cell.parentNode, s = saved[k], g = function (x) { return s ? s[x] : ix[x] != null ? text(rw.cells[ix[x]]) : ""; };
            open(cell, k, g("STATUS"), g("REMARKS"));
          });
          td.appendChild(b);
        }
        if (over) {
          if (!v) { v = document.createElement("span"); v.className = "kat-v"; td.insertBefore(v, b); }
          if (v.textContent !== (sv[c] || "\u2014")) v.textContent = sv[c] || "\u2014";
        } else if (v) v.remove();
        if (td.classList.contains("kat-over") !== !!over) td.classList.toggle("kat-over", !!over);
      });
    });
  }
  function soon() { if (!timer) timer = setTimeout(function () { timer = 0; try { run(); } catch (e) { /* never break the page */ } }, 150); }
  new MutationObserver(function () { if (on() || box) soon(); }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", soon);
  soon();
})();
