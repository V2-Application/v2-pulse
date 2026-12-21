/* pulse-remarks.js - Remarks on every report page (21-Dec-2026).
   A "Remarks" button (bottom right) opens a side panel: every remark on this page, newest first, with name, employee code
   and time (IST). Anyone can add a remark (with one optional attachment), mark any remark Done or reopen it; the author can
   delete their own. Back end pulse/modules/remarks.py (/api/v1/remarks); the worker copies remarks to Snowflake
   PULSE.REPORT_REMARKS every 5 minutes.
   Loaded from index.html: <script defer src="/assets/pulse-remarks.js?v=..."></script>      Undo: remove that tag.
   Not shown on the home page, sign-in, admin and library browse pages (SKIP), nor inside embedded frames. */
(function () {
  "use strict";
  if (window.__pulseRemarks && window.__pulseRemarks.stop) window.__pulseRemarks.stop();
  if (window.top !== window) return;   // embedded report: the outer page has the panel

  var SKIP = [/^\/$/, /^\/home$/, /^\/login/, /^\/logout/, /^\/auth/, /^\/admin/, /^\/me$/, /^\/profile/, /^\/portals?$/,
              /^\/reports$/, /^\/masters$/, /^\/search/, /^\/mis$/];
  var API = "/api/v1/remarks";
  var state = { key: null, data: null, open: false, filter: "ALL", draft: "" };
  var els = {};
  var timer = null;

  function path() {
    var p = location.pathname.replace(/\/{2,}/g, "/").replace(/\/+$/, "").toLowerCase();
    return p || "/";
  }
  function wanted(p) { return !SKIP.some(function (re) { return re.test(p); }); }
  function csrf() { var m = /(?:^|;\s*)pulse_csrf=([^;]+)/.exec(document.cookie); return m ? decodeURIComponent(m[1]) : ""; }
  function title() {
    var h = document.querySelector("main h1, h1");
    var t = (h && h.textContent) || document.title || "";
    return t.replace(/\s+/g, " ").trim().slice(0, 300);
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function when(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    try {
      return d.toLocaleString("en-IN", { timeZone: "Asia/Kolkata", day: "2-digit", month: "short", year: "numeric",
                                         hour: "2-digit", minute: "2-digit", hour12: true });
    } catch (e) { return d.toISOString(); }
  }
  function size(n) { return n == null ? "" : n < 1024 ? n + " B" : n < 1048576 ? Math.round(n / 1024) + " KB" : (n / 1048576).toFixed(1) + " MB"; }

  function call(method, url, body) {
    var h = { Accept: "application/json" };
    if (method !== "GET") h["X-CSRF-Token"] = csrf();
    if (body && !(body instanceof FormData)) { h["Content-Type"] = "application/json"; body = JSON.stringify(body); }
    return fetch(url, { method: method, credentials: "include", headers: h, body: body }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok) throw new Error((j && (j.detail || j.message)) || ("Error " + r.status));
        return j;
      });
    });
  }

  function css() {
    if (document.getElementById("prm-css")) return;
    var s = document.createElement("style");
    s.id = "prm-css";
    s.textContent =
      ".prm-btn{position:fixed;right:0;top:45%;z-index:9990;display:flex;align-items:center;gap:6px;padding:12px 6px;writing-mode:vertical-rl;" +
      "border-radius:8px 0 0 8px;border:1px solid #c7d2fe;border-right:0;background:#4f46e5;color:#fff;font:600 13px system-ui,sans-serif;" +
      "box-shadow:-2px 2px 10px rgba(0,0,0,.18);cursor:pointer}" +
      ".prm-btn:hover{background:#4338ca}.prm-badge{background:#fff;color:#4f46e5;border-radius:999px;padding:6px 1px;font-size:11px}" +
      ".prm-panel{position:fixed;top:0;right:0;bottom:0;width:min(420px,100vw);z-index:9991;background:#fff;color:#111827;" +
      "box-shadow:-6px 0 24px rgba(0,0,0,.2);display:flex;flex-direction:column;font:13px system-ui,sans-serif}" +
      ".prm-head{display:flex;align-items:center;gap:8px;padding:12px 14px;border-bottom:1px solid #e5e7eb}" +
      ".prm-head b{flex:1;font-size:15px}.prm-x{border:0;background:none;font-size:20px;cursor:pointer;color:#6b7280}" +
      ".prm-sub{padding:6px 14px;color:#6b7280;font-size:12px;border-bottom:1px solid #f3f4f6;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
      ".prm-tabs{display:flex;gap:6px;padding:8px 14px}.prm-tabs button{border:1px solid #d1d5db;background:#fff;border-radius:999px;padding:2px 10px;cursor:pointer;font-size:12px}" +
      ".prm-tabs button.on{background:#eef2ff;border-color:#818cf8;color:#3730a3}" +
      ".prm-list{flex:1;overflow:auto;padding:4px 14px 10px}" +
      ".prm-item{border:1px solid #e5e7eb;border-radius:8px;padding:9px 10px;margin:8px 0}.prm-item.done{background:#f9fafb}" +
      ".prm-who{display:flex;justify-content:space-between;gap:8px;font-size:12px;color:#374151}.prm-who span{color:#6b7280}" +
      ".prm-body{margin:6px 0;white-space:pre-wrap;word-break:break-word}.prm-item.done .prm-body{color:#6b7280}" +
      ".prm-meta{display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-size:12px}" +
      ".prm-chip{border-radius:999px;padding:1px 8px;font-size:11px;font-weight:600}.prm-chip.open{background:#fef3c7;color:#92400e}" +
      ".prm-chip.done{background:#dcfce7;color:#166534}.prm-meta button{border:1px solid #d1d5db;background:#fff;border-radius:6px;padding:1px 8px;cursor:pointer;font-size:12px}" +
      ".prm-meta a{color:#4f46e5;text-decoration:underline;cursor:pointer}.prm-mk{color:#6b7280;font-size:11px;margin-top:4px}" +
      ".prm-form{border-top:1px solid #e5e7eb;padding:10px 14px;display:flex;flex-direction:column;gap:6px}" +
      ".prm-form textarea{width:100%;min-height:70px;resize:vertical;border:1px solid #d1d5db;border-radius:6px;padding:6px;font:13px system-ui,sans-serif;box-sizing:border-box}" +
      ".prm-row{display:flex;align-items:center;gap:8px;justify-content:space-between}.prm-row input[type=file]{font-size:12px;max-width:240px}" +
      ".prm-post{background:#4f46e5;color:#fff;border:0;border-radius:6px;padding:6px 14px;font-weight:600;cursor:pointer}.prm-post:disabled{opacity:.5}" +
      ".prm-err{color:#b91c1c;font-size:12px;min-height:14px}.prm-empty{color:#6b7280;text-align:center;padding:30px 0}" +
      "@media print{.prm-btn,.prm-panel{display:none!important}}";
    document.head.appendChild(s);
  }

  function button() {
    if (els.btn && document.body.contains(els.btn)) return;
    css();
    els.btn = el("button", "prm-btn");
    els.btn.type = "button";
    els.btn.title = "Remarks on this report: everyone can see and add";
    els.btn.appendChild(el("span", null, "\uD83D\uDCAC Remarks"));
    els.badge = el("span", "prm-badge", "");
    els.badge.style.display = "none";
    els.btn.appendChild(els.badge);
    els.btn.addEventListener("click", function () { state.open ? close() : openPanel(); });
    document.body.appendChild(els.btn);
  }
  function badge() {
    if (!els.badge) return;
    var d = state.data;
    var n = d ? d.open : 0;
    els.badge.textContent = d ? (n ? n + " open" : String(d.total)) : "";
    els.badge.style.display = d && d.total ? "" : "none";
  }
  function removeAll() {
    close();
    if (els.btn) els.btn.remove();
    els = {};
  }

  function load() {
    var key = state.key;
    return call("GET", API + "?page=" + encodeURIComponent(key)).then(function (j) {
      if (key !== state.key) return;
      state.data = j;
      badge();
      if (state.open) render();
    }).catch(function () {
      if (key !== state.key) return;
      state.data = null;   // page not open to this user, or not signed in: keep the button hidden
      if (els.btn) els.btn.style.display = "none";
    });
  }

  function openPanel() {
    state.open = true;
    if (!els.panel) {
      els.panel = el("aside", "prm-panel");
      els.panel.setAttribute("role", "dialog");
      els.panel.setAttribute("aria-label", "Remarks");
      document.body.appendChild(els.panel);
    }
    render();
    load();
  }
  function close() {
    state.open = false;
    if (els.panel) { els.panel.remove(); els.panel = null; }
  }

  function render() {
    var p = els.panel, d = state.data;
    if (!p) return;
    p.textContent = "";
    var head = el("div", "prm-head");
    head.appendChild(el("b", null, "Remarks"));
    var x = el("button", "prm-x", "\u00D7");
    x.type = "button"; x.title = "Close"; x.addEventListener("click", close);
    head.appendChild(x);
    p.appendChild(head);
    p.appendChild(el("div", "prm-sub", (title() || state.key) + " \u00B7 visible to everyone who opens this report"));

    var tabs = el("div", "prm-tabs");
    [["ALL", "All"], ["OPEN", "Open"], ["DONE", "Done"]].forEach(function (t) {
      var n = !d ? "" : t[0] === "ALL" ? d.total : t[0] === "OPEN" ? d.open : d.total - d.open;
      var b = el("button", state.filter === t[0] ? "on" : "", t[1] + (d ? " (" + n + ")" : ""));
      b.type = "button";
      b.addEventListener("click", function () { state.filter = t[0]; render(); });
      tabs.appendChild(b);
    });
    p.appendChild(tabs);

    var list = el("div", "prm-list");
    if (!d) list.appendChild(el("div", "prm-empty", "Loading\u2026"));
    else {
      var rows = d.remarks.filter(function (r) { return state.filter === "ALL" || r.status === state.filter; });
      if (!rows.length) list.appendChild(el("div", "prm-empty", d.total ? "Nothing here." : "No remarks yet. Be the first to add one."));
      rows.forEach(function (r) { list.appendChild(item(r)); });
    }
    p.appendChild(list);
    p.appendChild(form(d));
  }

  function item(r) {
    var box = el("div", "prm-item" + (r.status === "DONE" ? " done" : ""));
    var who = el("div", "prm-who");
    var nm = el("b", null, r.emp_name || r.emp_code);
    if (r.emp_name) { nm.appendChild(el("span", null, " (" + r.emp_code + ")")); }
    who.appendChild(nm);
    who.appendChild(el("span", null, when(r.created_at)));
    box.appendChild(who);
    box.appendChild(el("div", "prm-body", r.body));
    var meta = el("div", "prm-meta");
    meta.appendChild(el("span", "prm-chip " + (r.status === "DONE" ? "done" : "open"), r.status === "DONE" ? "Done" : "Open"));
    if (r.file_name) {
      var a = el("a", null, "\uD83D\uDCCE " + r.file_name + (r.file_size ? " (" + size(r.file_size) + ")" : ""));
      a.href = API + "/" + r.id + "/file";
      a.setAttribute("download", r.file_name);
      meta.appendChild(a);
    }
    var mk = el("button", null, r.status === "DONE" ? "Reopen" : "Mark done");
    mk.type = "button";
    mk.addEventListener("click", function () { act(mk, "POST", API + "/" + r.id + "/mark", { status: r.status === "DONE" ? "OPEN" : "DONE" }); });
    meta.appendChild(mk);
    if (r.can_delete) {
      var del = el("button", null, "Delete");
      del.type = "button";
      del.addEventListener("click", function () {
        if (del.dataset.sure) act(del, "DELETE", API + "/" + r.id);
        else { del.dataset.sure = "1"; del.textContent = "Click again to delete"; }
      });
      meta.appendChild(del);
    }
    box.appendChild(meta);
    if (r.marked_at) {
      box.appendChild(el("div", "prm-mk", (r.status === "DONE" ? "Marked done by " : "Reopened by ") +
        (r.marked_by_name || r.marked_by) + " \u00B7 " + when(r.marked_at)));
    }
    return box;
  }

  function act(btn, method, url, body) {
    btn.disabled = true;
    call(method, url, body).then(load).catch(function (e) {
      btn.disabled = false;
      if (els.err) els.err.textContent = e.message;
    });
  }

  function form(d) {
    var f = el("form", "prm-form");
    var ta = el("textarea");
    ta.placeholder = "Add a remark for everyone on this report\u2026";
    ta.maxLength = (d && d.max_body) || 2000;
    ta.value = state.draft;
    ta.addEventListener("input", function () { state.draft = ta.value; });
    f.appendChild(ta);
    var row = el("div", "prm-row");
    var file = el("input");
    file.type = "file";
    if (d && d.file_types) file.accept = d.file_types.join(",");
    file.title = "Optional attachment, up to " + ((d && d.max_file_mb) || 10) + " MB";
    if (d && d.uploads === false) file.disabled = true;
    row.appendChild(file);
    var post = el("button", "prm-post", "Post");
    post.type = "submit";
    row.appendChild(post);
    f.appendChild(row);
    els.err = el("div", "prm-err", "");
    f.appendChild(els.err);
    ta.addEventListener("keydown", function (e) { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); f.requestSubmit(); } });
    f.addEventListener("submit", function (e) {
      e.preventDefault();
      var text = ta.value.trim();
      if (!text) { els.err.textContent = "Type a remark."; return; }
      var fd = new FormData();
      fd.append("page", state.key);
      fd.append("title", title());
      fd.append("body", text);
      if (file.files && file.files[0]) {
        var mb = (d && d.max_file_mb) || 10;
        if (file.files[0].size > mb * 1048576) { els.err.textContent = "The attachment is larger than " + mb + " MB."; return; }
        fd.append("file", file.files[0]);
      }
      post.disabled = true;
      els.err.textContent = "";
      call("POST", API, fd).then(function () { state.filter = "ALL"; state.draft = ""; return load(); }).catch(function (er) {
        post.disabled = false;
        els.err.textContent = er.message;
      });
    });
    return f;
  }

  function tick() {
    var p = path();
    if (p === state.key) return;
    state.key = p;
    state.draft = "";
    state.data = null;
    if (!wanted(p)) { removeAll(); return; }
    close();
    button();
    els.btn.style.display = "";
    badge();
    load();
  }

  function onKey(e) { if (e.key === "Escape" && state.open) close(); }
  window.addEventListener("popstate", tick);
  document.addEventListener("keydown", onKey);
  timer = setInterval(tick, 1000);   // SPA navigation does not always fire popstate
  if (document.body) tick(); else document.addEventListener("DOMContentLoaded", tick);

  window.__pulseRemarks = {
    stop: function () {
      clearInterval(timer);
      window.removeEventListener("popstate", tick);
      document.removeEventListener("keydown", onKey);
      removeAll();
    }
  };
})();
