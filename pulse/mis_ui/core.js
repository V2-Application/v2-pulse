// V2Pulse MIS workspace - core: helpers, API, the app shell (sidebar with the 19 DFS MIS tabs + masthead), a small
// router that loads one page module per tab (/mis/static/pages/<id>.js), and the shared widgets.
// Plain JS, no build step (CSP script-src 'self'). Pages register with MIS.page(id, {render(ctx)}).
(function () {
  "use strict";
  var MIS = window.MIS = { pages: {}, cache: {} };

  // ── DOM helpers ───────────────────────────────────────────────────────────────────────────────
  var el = MIS.el = function (tag, attrs, kids) {
    var e = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (v === null || v === undefined || v === false) return;
      if (k === "text") e.textContent = v;
      else if (k === "html") e.innerHTML = v;
      else if (k === "class") e.className = v;
      else if (k === "style" && typeof v === "object") Object.assign(e.style, v);
      else if (k.slice(0, 2) === "on" && typeof v === "function") e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? "" : v);
    });
    [].concat(kids === undefined ? [] : kids).forEach(function (c) {
      if (c === null || c === undefined || c === false) return;
      e.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
    });
    return e;
  };
  MIS.$ = function (s, r) { return (r || document).querySelector(s); };
  MIS.clear = function (n) { while (n && n.firstChild) n.removeChild(n.firstChild); return n; };
  // 18-Nov-2026: a report viewed in place (MIS.embed with a query) reads ITS query (?rpt=, ?preset=), not the host page's
  MIS.qs = function (k) {
    var e = MIS.current && MIS.current.embed;
    if (e && e.qs) return Object.prototype.hasOwnProperty.call(e.qs, k) ? String(e.qs[k]) : null;
    return new URLSearchParams(location.search).get(k);
  };
  MIS.debounce = function (fn, ms) { var t; return function () { var a = arguments, s = this; clearTimeout(t); t = setTimeout(function () { fn.apply(s, a); }, ms || 250); }; };
  // 08-Dec-2026 security: MIS.esc also encodes the single quote (defence in depth for attribute values)
  MIS.esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };

  // ── icons (inline SVG, 24px grid) ──────────────────────────────────────────────────────────────
  var P = {
    report: "M4 4h16v16H4z M8 9h8 M8 13h8 M8 17h5", trend: "M3 17l6-6 4 4 8-8 M15 7h6v6", stock: "M3 7l9-4 9 4-9 4z M3 12l9 4 9-4 M3 17l9 4 9-4",
    day: "M4 5h16v15H4z M4 9h16 M8 3v4 M16 3v4", box: "M3 8l9-5 9 5v8l-9 5-9-5z M3 8l9 5 9-5 M12 13v8", bin: "M4 4h16v6H4z M4 14h16v6H4z M8 7h2 M8 17h2",
    alloc: "M12 3v6 M5 21v-6h14v6 M12 9l-7 6 M12 9l7 6", gap: "M4 12h4 M16 12h4 M10 6v12 M14 6v12", plan: "M12 3a9 9 0 1 0 9 9 M12 3v9h9",
    tna: "M4 6h10 M4 12h16 M4 18h7 M17 4l3 3-3 3", scm: "M3 7h13v10H3z M16 10h3l2 3v4h-5 M7 19a2 2 0 1 0 0-.01 M17 19a2 2 0 1 0 0-.01",
    master: "M4 5h16v4H4z M4 11h16v4H4z M4 17h16v2H4z", store: "M4 10l2-6h12l2 6 M5 10v10h14V10 M9 20v-6h6v6", monitor: "M3 12h4l3-8 4 16 3-8h4",
    deps: "M6 6a2 2 0 1 0 0-.01 M18 6a2 2 0 1 0 0-.01 M12 18a2 2 0 1 0 0-.01 M6 8v3h12V8 M12 11v5", dash: "M4 13h7V4H4z M13 20h7v-9h-7z M13 4h7v5h-7z M4 20h7v-5H4z",
    variant: "M12 3l8 4.5v9L12 21l-8-4.5v-9z M12 12l8-4.5 M12 12v9 M12 12L4 7.5", tree: "M4 4h6v4H4z M14 10h6v4h-6z M14 17h6v4h-6z M7 8v11h7 M7 12h7", clock: "M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18z M12 7v5l3 2",
    home: "M3 11l9-7 9 7 M5 10v10h14V10", menu: "M4 6h16 M4 12h16 M4 18h16", filter: "M4 5h16l-6 7v6l-4 2v-8z", cols: "M4 4h5v16H4z M10 4h4v16h-4z M15 4h5v16h-5z",
    down: "M12 4v12 M6 11l6 6 6-6 M4 20h16", save: "M5 4h11l3 3v13H5z M8 4v5h7 M8 20v-6h8v6", refresh: "M20 12a8 8 0 1 1-2.3-5.6 M20 4v5h-5", x: "M6 6l12 12 M18 6L6 18",
    search: "M11 18a7 7 0 1 1 0-14 7 7 0 0 1 0 14z M21 21l-5-5", gear: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M19 12h2 M3 12h2 M12 3v2 M12 19v2 M5.6 5.6l1.4 1.4 M17 17l1.4 1.4 M5.6 18.4L7 17 M17 7l1.4-1.4",
    folder: "M3 6.5h6.5l2 2H21V19H3z", sort: "M7 4v16 M3 8l4-4 4 4 M17 20V4 M13 16l4 4 4-4", view: "M3 5h18v14H3z M3 10h18 M9 10v9", star: "M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z", plus: "M12 5v14 M5 12h14", play: "M7 4l12 8-12 8z", upload: "M12 20V8 M6 13l6-6 6 6 M4 4h16", trash: "M4 7h16 M9 7V4h6v3 M6 7l1 13h10l1-13",
    edit: "M4 20h4L20 8l-4-4L4 16z", copy: "M8 8h12v12H8z M4 16V4h12", density: "M4 6h16 M4 10h16 M4 14h16 M4 18h16", chev: "M9 6l6 6-6 6", info: "M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18z M12 11v6 M12 7.5v.5"
  };
  MIS.icon = function (name, size) {
    var s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor");
    s.setAttribute("stroke-width", "1.8"); s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round"); s.setAttribute("aria-hidden", "true");
    if (size) { s.setAttribute("width", size); s.setAttribute("height", size); }
    var p = document.createElementNS("http://www.w3.org/2000/svg", "path"); p.setAttribute("d", P[name] || P.report); s.appendChild(p);
    return s;
  };

  // ── formatting ─────────────────────────────────────────────────────────────────────────────────
  var nf0 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }), nf2 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
  MIS.isNum = function (v) { return typeof v === "number" || (typeof v === "string" && /^-?\d+(\.\d+)?(e[+-]?\d+)?$/i.test(v) && !/^-?0\d/.test(v)); };
  MIS.fmt = function (v, kind) {
    if (v === null || v === undefined || v === "") return "";
    if (kind === "text") return String(v);
    var n = Number(v);
    if (!isFinite(n)) return String(v);
    if (kind === "pct") return nf2.format(n) + "%";
    if (kind === "int") return nf0.format(n);
    if (kind === "dec") return nf2.format(n);
    return Math.abs(n) >= 100 || Number.isInteger(n) ? nf0.format(n) : nf2.format(n);
  };
  MIS.compact = function (v) {   // 12.3 Cr / 4.5 L / 12.3 K, Indian style
    var n = Number(v); if (!isFinite(n)) return v == null ? "" : String(v);
    var a = Math.abs(n), s = n < 0 ? "-" : "";
    if (a >= 1e7) return s + nf2.format(a / 1e7) + " Cr"; if (a >= 1e5) return s + nf2.format(a / 1e5) + " L";
    if (a >= 1e3) return s + nf2.format(a / 1e3) + " K"; return s + nf2.format(a);
  };
  MIS.label = function (c) { return String(c).replace(/__/g, " · ").replace(/_/g, " "); };
  MIS.today = function () { return new Date(Date.now() + 330 * 60000).toISOString().slice(0, 10); };
  MIS.addDays = function (iso, n) { var d = new Date(iso + "T00:00:00Z"); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
  MIS.fmtDate = function (iso, withTime) {
    if (!iso) return ""; var d = new Date(iso); if (isNaN(d)) return String(iso);
    return d.toLocaleString("en-IN", withTime === false || String(iso).length <= 10 ? { day: "2-digit", month: "short", year: "numeric" }
      : { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
  };
  MIS.ago = function (iso) {
    if (!iso) return ""; var s = (Date.now() - new Date(iso).getTime()) / 1000;
    if (s < 60) return "just now"; if (s < 3600) return Math.round(s / 60) + " min ago"; if (s < 86400) return Math.round(s / 3600) + " h ago";
    return Math.round(s / 86400) + " d ago";
  };

  // ── API ────────────────────────────────────────────────────────────────────────────────────────
  function csrf() { var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/); return m ? decodeURIComponent(m[1]) : ""; }
  MIS.csrf = csrf;
  // SESSION ENDED (10-Nov-2026): straight to the V2Pulse sign-in page, coming back to this page afterwards - the same
  // /login?next=... the main V2Pulse app uses (once per page, however many requests fail together)
  MIS.toLogin = function () {
    if (MIS._toLogin) return; MIS._toLogin = true;
    var p = location.pathname + location.search;
    location.replace("/login" + (p && p !== "/" ? "?next=" + encodeURIComponent(p) : ""));
  };
  function errText(status, d) {
    if (status === 401) { setTimeout(MIS.toLogin, 0); return "Your V2Pulse session has ended - opening the sign-in page…"; }
    if (status === 403 && (!d || !d.detail)) return "You do not have access to this.";
    if (d) {
      if (typeof d.detail === "string") return d.detail;
      if (Array.isArray(d.detail)) return d.detail.map(function (x) { return x.msg || JSON.stringify(x); }).join("; ");
      if (d.title) return d.title; if (d.error) return d.error;
    }
    return "The request failed (error " + status + ").";
  }
  MIS.api = function (method, url, body, opts) {
    opts = opts || {};
    var o = { method: method, credentials: "same-origin", headers: { Accept: "application/json" }, signal: opts.signal };
    if (method !== "GET") o.headers["X-CSRF-Token"] = csrf();
    if (body instanceof FormData) o.body = body;
    else if (body !== undefined) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(body); }
    if (!opts.quiet) busyOn();
    return fetch(url, o).then(function (r) {
      return r.text().then(function (t) {
        var d = null; try { d = t ? JSON.parse(t) : null; } catch (e) { d = null; }
        if (!r.ok) { var err = new Error(errText(r.status, d)); err.status = r.status; throw err; }
        return d;
      });
    }).then(function (d) { if (!opts.quiet) busyOff(); return d; }, function (e) { if (!opts.quiet) busyOff(); throw e; });
  };
  // 10-Dec-2026 (user: "whenever I filter the data show loading or a loader so we know data is loading"; then: "add the
  // loader inside the table, else 2 loadings show at the same time"): while a data request runs, the report's table is
  // dimmed and a "Loading data..." spinner sits in the middle of its visible part. No table on the page yet (the page's
  // own "Loading <report>..." card is showing) or a pop-up / dialog open (they carry their own loader) = nothing extra.
  // Shown only after 250 ms, so quick calls do not flicker; it goes as soon as the last request answers (or fails).
  var busyN = 0, busyT = null, busyEl = null, busyTgt = null;
  function busyBox() {
    if (busyEl) return busyEl;
    var css = document.createElement("style");
    css.textContent = "#mis-busy{position:fixed;z-index:900;pointer-events:none;display:none;align-items:center;justify-content:center;" +
      "background:rgba(255,255,255,.55);border-radius:6px}#mis-busy.on{display:flex}" +
      "#mis-busy .pill{display:flex;align-items:center;gap:8px;padding:8px 16px;border-radius:999px;background:var(--card,#fff);" +
      "border:1px solid var(--line,#ddd);box-shadow:0 4px 14px rgba(0,0,0,.15);font-size:13px;font-weight:600}";
    document.head.appendChild(css);
    busyEl = el("div", { id: "mis-busy", role: "status", "aria-live": "polite" },
      [el("div", { "class": "pill", html: '<span class="spin"></span> Loading data…' })]);
    document.body.appendChild(busyEl);
    return busyEl;
  }
  function busyFind() {
    if (document.querySelector(".modal-bg, .pop")) return null;
    var ws = document.querySelectorAll(".sx-wrap");
    for (var i = 0; i < ws.length; i++) if (ws[i].offsetParent && ws[i].querySelector("table")) return ws[i];
    return null;
  }
  function busyPlace() {
    if (!busyTgt || !busyEl) return;
    var r = busyTgt.getBoundingClientRect(), top = Math.max(r.top, 0), bot = Math.min(Math.max(r.bottom, r.top + 140), window.innerHeight),
      lft = Math.max(r.left, 0), rgt = Math.min(r.right, window.innerWidth);
    if (!busyTgt.isConnected || bot - top < 30 || rgt - lft < 60) { busyEl.classList.remove("on"); return; }
    busyEl.style.top = top + "px"; busyEl.style.left = lft + "px"; busyEl.style.width = (rgt - lft) + "px"; busyEl.style.height = (bot - top) + "px";
    busyEl.classList.add("on");
  }
  // the table may not be drawn yet when loading starts (a tab just opened: /meta first, then the rows) - look again
  // every 200 ms while data is still loading, so every tab gets the same loader once its table is on the page
  function busyShow() {
    busyTgt = busyFind();
    if (!busyTgt) { if (busyN > 0) busyT = setTimeout(function () { busyT = null; if (busyN > 0) busyShow(); }, 200); return; }
    busyBox(); busyPlace();
    window.addEventListener("scroll", busyPlace, true); window.addEventListener("resize", busyPlace);
  }
  function busyOn() {
    busyN++;
    if (busyN === 1 && !busyT) busyT = setTimeout(function () { busyT = null; if (busyN > 0) busyShow(); }, 250);
  }
  function busyOff() {
    busyN = Math.max(0, busyN - 1);
    if (busyN) return;
    if (busyT) { clearTimeout(busyT); busyT = null; }
    busyTgt = null; window.removeEventListener("scroll", busyPlace, true); window.removeEventListener("resize", busyPlace);
    if (busyEl) busyEl.classList.remove("on");
  }
  MIS.get = function (url, opts) { return MIS.api("GET", url, undefined, opts); };
  MIS.post = function (url, body, opts) { return MIS.api("POST", url, body, opts); };
  MIS.download = function (method, url, body, fallback) {
    var o = { method: method, credentials: "same-origin", headers: {} };
    if (method !== "GET") o.headers["X-CSRF-Token"] = csrf();
    if (body !== undefined) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(body); }
    return fetch(url, o).then(function (r) {
      if (!r.ok) return r.text().then(function (t) { var d = null; try { d = JSON.parse(t); } catch (e) { /* text */ } throw new Error(errText(r.status, d)); });
      var cd = r.headers.get("Content-Disposition") || "", m = cd.match(/filename="?([^";]+)"?/), name = m ? m[1] : (fallback || "export");
      return r.blob().then(function (b) {
        var a = el("a", { href: URL.createObjectURL(b), download: name }); document.body.appendChild(a); a.click();
        setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 3000); return name;
      });
    });
  };
  // A button that runs an async action: busy state, toast on success / failure.
  MIS.action = function (btn, label, fn, okMsg) {
    var old = btn.innerHTML; btn.disabled = true; btn.innerHTML = '<span class="spin"></span> ' + MIS.esc(label || "Working…");
    return Promise.resolve().then(fn).then(function (r) {
      btn.disabled = false; btn.innerHTML = old; if (okMsg) MIS.toast(typeof okMsg === "function" ? okMsg(r) : okMsg, "ok"); return r;
    }, function (e) { btn.disabled = false; btn.innerHTML = old; MIS.toast(e.message, "bad"); throw e; });
  };

  // ── toast / modal / popover / confirm ───────────────────────────────────────────────────────────
  MIS.toast = function (msg, kind) {
    var box = MIS.$(".toasts") || document.body.appendChild(el("div", { "class": "toasts", "aria-live": "polite" }));
    var t = el("div", { "class": "toast" + (kind ? " " + kind : ""), role: "status" }, [el("span", { text: msg })]);
    box.appendChild(t); setTimeout(function () { t.remove(); }, kind === "bad" ? 10000 : 4500);
  };
  MIS.modal = function (title, body, buttons, opts) {
    opts = opts || {};
    var bg = el("div", { "class": "modal-bg", role: "dialog", "aria-modal": "true", "aria-label": title });
    var close = el("button", { type: "button", "class": "btn ghost sm", "aria-label": "Close" }, [MIS.icon("x")]);
    var m = el("div", { "class": "modal" + (opts.wide ? " wide" : "") }, [
      el("div", { "class": "modal-h" }, [el("h2", { text: title }), el("span", { "class": "spacer" }), close]),
      el("div", { "class": "modal-b" }, body), buttons && buttons.length ? el("div", { "class": "modal-f" }, buttons) : null]);
    bg.appendChild(m);
    function done() { bg.remove(); document.removeEventListener("keydown", esc); if (opts.onClose) opts.onClose(); }
    function esc(e) { if (e.key === "Escape") done(); }
    close.addEventListener("click", done); document.addEventListener("keydown", esc);
    bg.addEventListener("mousedown", function (e) { if (e.target === bg) done(); });
    document.body.appendChild(bg);
    var f = m.querySelector(".modal-b input, .modal-b select, .modal-b textarea"); if (f) f.focus({ preventScroll: true });
    return { close: done, el: m };
  };
  MIS.confirm = function (title, text, okLabel, danger) {
    return new Promise(function (res) {
      var ok = el("button", { type: "button", "class": "btn " + (danger ? "danger" : "primary"), text: okLabel || "OK" });
      var cancel = el("button", { type: "button", "class": "btn", text: "Cancel" });
      var m = MIS.modal(title, [el("p", { style: "margin:0", text: text })], [cancel, ok], { onClose: function () { res(false); } });
      ok.addEventListener("click", function () { res(true); m.close(); }); cancel.addEventListener("click", function () { m.close(); });
    });
  };
  var openPop = null;
  MIS.closePop = function () { if (openPop) { openPop.remove(); openPop = null; } };
  MIS.popover = function (anchor, content, opts) {
    MIS.closePop(); opts = opts || {};
    var p = el("div", { "class": "pop", role: "dialog" }, content); document.body.appendChild(p);
    // 2026-11-04: always inside the window - below the anchor if it fits, else above, else on the roomier side with
    // its own scroll; placed again when its content grows (panels that draw after opening) or the window resizes
    p.style.overflow = "auto"; openPop = p;
    var lastR = null, lastPY = null;   // the anchor's last real position (see place)
    function place() {
      if (!p.isConnected) { window.removeEventListener("resize", place); if (ro) ro.disconnect(); if (pw) pw.removeEventListener("scroll", place); return; }
      var vw = window.innerWidth, vh = window.innerHeight, r = anchor.getBoundingClientRect();
      // 26-Nov-2026 (T&A GRC testing: the filter box jumped to the top-left corner): the anchor (a heading's hover icon) is
      // hidden once the mouse moves into the box, or replaced when the grid redraws - it then measures 0 x 0 at 0,0.
      // Keep the last real position (moved by any page scroll since), so the box stays under its column
      if (!anchor.isConnected || (!r.width && !r.height)) {
        if (lastR) { var dy = lastPY !== null ? (lastPY - window.scrollY) : 0; r = { top: lastR.top + dy, bottom: lastR.bottom + dy, left: lastR.left, right: lastR.right, width: lastR.width, height: lastR.height }; }
      } else { lastR = { top: r.top, bottom: r.bottom, left: r.left, right: r.right, width: r.width, height: r.height }; lastPY = window.scrollY; }
      p.style.maxWidth = (vw - 16) + "px"; p.style.maxHeight = (vh - 16) + "px";
      var xmBox = p.querySelector(".sx-xl") && /^\/mis\/(tna-grc-explorer|srm-grc-tracker|tna-po-deletion|tna-gap-explorer|audit-scrap-sale|audit-scrap-summary|hr-retail|hr-gap)/.test(location.pathname);
      // 26-Nov-2026 (T&A GRC testing: "filter pop-up should open as per the screen's top and bottom"): shown inside the V2Pulse
      // report page, only part of this frame may be on the screen - measure against that visible part (vT..vB), not the frame
      var vT = 0, vB = vh;
      if (xmBox && pw) { try {
        var fr0 = window.frameElement.getBoundingClientRect();
        // the grid is not wholly on the screen (page scrolled): bring the frame up under the page's top bar first, so the
        // box has the whole screen - the frame is sized to fit the screen
        if (!p.__scrolled && (fr0.top > 64 || fr0.bottom > pw.innerHeight + 2 || fr0.top < 0)) { p.__scrolled = true; pw.scrollBy(0, fr0.top - 60); fr0 = window.frameElement.getBoundingClientRect(); r = anchor.getBoundingClientRect(); }
        vT = Math.max(0, 60 - fr0.top); vB = Math.max(vT + 200, Math.min(vh, pw.innerHeight - fr0.top));
      } catch (e0) { /* not our frame */ } }
      var w = p.offsetWidth, h = p.offsetHeight, below = vB - r.bottom - 14, above = r.top - vT - 14, top, mh = vh - 16;
      // 26-Nov-2026 (T&A GRC testing: "filter opens above / below as per the space, default below"): the Excel filter box
      // on the T&A GRC explorer opens BELOW its heading and scrolls inside when it is taller than the room there; it goes
      // above only when the room below is small (< 260 px) and there is more room above
      if (xmBox) {
        // 01-Dec-2026 (LIVE GRC TRACKER review point 6: "filter dropdown should be standard size and easily usable"): in a
        // short report frame the box was squeezed into the room under the heading (value list ~2 rows). Now it always opens
        // at its standard size (value list up to 260 px, ~10 values): below the heading when it fits there, otherwise
        // moved up over the grid so the whole box is on screen; the list shrinks only when the visible area itself is shorter
        var vl = p.querySelector(".sx-vl"), room = Math.max(160, vB - vT - 16);
        if (vl) vl.style.maxHeight = "";
        var fullH = function () { var b = p.firstElementChild; return Math.max(p.scrollHeight, b ? b.scrollHeight + (p.offsetHeight - p.clientHeight) : 0); };
        h = fullH();   // full height - the inner .pop-b scrolls, and offsetHeight is capped by the last max-height
        if (h <= below) { top = r.bottom + 6; mh = Math.max(160, below); }
        else if (h <= room) { top = vB - h - 8; mh = room; }
        else {
          top = vT + 8; mh = room;
          if (vl) { var over = h - mh + 6; if (over > 0) vl.style.maxHeight = Math.max(120, vl.clientHeight - over) + "px"; h = fullH(); }
        }
      }
      else if (h <= below) top = r.bottom + 6;                  // below the anchor
      else if (h <= above) top = r.top - h - 6;                 // above it
      else top = Math.min(Math.max(8, r.bottom + 6), vh - Math.min(h, mh) - 8);   // whole popup over the anchor; scrolls only if taller than the window
      p.style.maxHeight = mh + "px";
      p.style.left = Math.min(Math.max(8, opts.alignRight ? r.right - w : r.left), Math.max(8, vw - w - 8)) + "px";
      p.style.top = Math.max(vT + 8, Math.min(top, vB - Math.min(h, mh) - 8)) + "px";   // never outside the window (or its visible part)
    }
    var ro = window.ResizeObserver ? new ResizeObserver(function () { place(); }) : null;
    var pw = null; try { if (window.parent !== window && window.frameElement) pw = window.parent; } catch (e1) { pw = null; }
    place(); if (ro) ro.observe(p); window.addEventListener("resize", place);
    if (pw) pw.addEventListener("scroll", place, { passive: true });   // the report page scrolled: place it again
    setTimeout(function () {
      function out(e) { if (!p.contains(e.target) && e.target !== anchor && !anchor.contains(e.target)) { document.removeEventListener("mousedown", out); if (openPop === p) MIS.closePop(); } }
      document.addEventListener("mousedown", out);
    });
    return p;
  };
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") MIS.closePop(); });
  MIS.menu = function (anchor, items, opts) {
    var m = el("div", { "class": "menu" });
    items.forEach(function (it) {
      if (it === "-") { m.appendChild(el("hr")); return; }
      var b = el("button", { type: "button", "class": it.on ? "on" : null }, [it.icon ? MIS.icon(it.icon, 15) : null, el("span", { text: it.label })]);
      b.addEventListener("click", function () { MIS.closePop(); it.fn(); }); m.appendChild(b);
    });
    return MIS.popover(anchor, [m], opts);
  };

  // ── widgets ────────────────────────────────────────────────────────────────────────────────────
  // Checklist of values in groups, with search / all / none. groups: [{label, items:[v | {value,label,count}]}]
  MIS.checklist = function (groups, selected, opts) {
    opts = opts || {}; var chosen = {}; (selected || []).forEach(function (v) { chosen[v] = true; });
    var q = el("input", { type: "search", placeholder: opts.placeholder || "Search", "aria-label": "Search" });
    var list = el("div", { "class": "checks", style: opts.height ? { maxHeight: opts.height } : null }), cnt = el("span", { "class": "muted tiny" });
    function norm(i) { return i !== null && typeof i === "object" ? i : { value: i, label: i }; }
    function match(i, s) { return !s || String(i.label).toLowerCase().indexOf(s) >= 0 || String(i.value).toLowerCase().indexOf(s) >= 0; }
    function visible() { var s = q.value.trim().toLowerCase(), o = []; groups.forEach(function (g) { g.items.map(norm).forEach(function (i) { if (match(i, s)) o.push(i.value); }); }); return o; }
    function fire() { cnt.textContent = Object.keys(chosen).length + " selected"; if (opts.onChange) opts.onChange(api.get()); }
    function draw() {
      MIS.clear(list); var s = q.value.trim().toLowerCase(), n = 0;
      groups.forEach(function (g) {
        var items = g.items.map(norm).filter(function (i) { return match(i, s); }); if (!items.length) return;
        if (g.label) list.appendChild(el("div", { "class": "grp", text: g.label }));
        items.slice(0, opts.max || 1000).forEach(function (i) {
          n++; var cb = el("input", { type: opts.single ? "radio" : "checkbox", name: opts.single ? "rad" + Math.random() : null, checked: !!chosen[i.value] });
          cb.addEventListener("change", function () { if (opts.single) chosen = {}; if (cb.checked) chosen[i.value] = true; else delete chosen[i.value]; fire(); });
          list.appendChild(el("label", {}, [cb, el("span", { text: i.label === i.value && opts.prettify !== false ? MIS.label(i.label) : String(i.label) }),
            i.count != null ? el("span", { "class": "cnt", text: MIS.fmt(i.count) }) : null]));
        });
      });
      if (!n) list.appendChild(el("div", { "class": "muted small", style: "padding:8px", text: "Nothing matches." }));
      cnt.textContent = Object.keys(chosen).length + " selected";
    }
    q.addEventListener("input", draw);
    var head = el("div", { "class": "row", style: "margin-bottom:6px" }, [q,
      opts.single ? null : el("button", { type: "button", "class": "btn ghost sm", text: "All", onclick: function () { visible().forEach(function (v) { chosen[v] = true; }); draw(); fire(); } }),
      el("button", { type: "button", "class": "btn ghost sm", text: "None", onclick: function () { visible().forEach(function (v) { delete chosen[v]; }); draw(); fire(); } }), cnt]);
    var api = { el: el("div", {}, [head, list]),
      get: function () { var o = []; groups.forEach(function (g) { g.items.map(norm).forEach(function (i) { if (chosen[i.value] && o.indexOf(i.value) < 0) o.push(i.value); }); });
                         Object.keys(chosen).forEach(function (k) { if (o.indexOf(k) < 0) o.push(k); }); return o; },
      set: function (v) { chosen = {}; (v || []).forEach(function (x) { chosen[x] = true; }); draw(); },
      setGroups: function (g) { groups = g; draw(); } };
    draw(); return api;
  };

  // A dropdown button that opens a checklist (multi-select filter). load() -> Promise<items> (lazy).
  MIS.multiSelect = function (label, load, selected, onChange, opts) {
    opts = opts || {}; var vals = (selected || []).slice(), items = null;
    var b = el("button", { type: "button", "class": "btn dd-btn" }), wrap = el("label", { "class": "f" }, [label, b]);
    function paint() { MIS.clear(b); b.appendChild(el("span", { "class": "t", text: vals.length ? (vals.length === 1 ? String(vals[0]) : vals.length + " selected") : (opts.allText || "All") }));
      b.appendChild(vals.length ? el("span", { "class": "cnt", text: vals.length }) : MIS.icon("chev", 13)); }
    b.addEventListener("click", function () {
      var body = el("div", { "class": "pop-b" }, [el("div", { "class": "muted small", html: '<span class="spin"></span> Loading values…' })]);
      var ok = el("button", { type: "button", "class": "btn primary sm", text: "Apply" }), clr = el("button", { type: "button", "class": "btn sm", text: "Clear" });
      MIS.popover(b, [el("div", { "class": "pop-h" }, [el("b", { text: label })]), body, el("div", { "class": "pop-f" }, [clr, ok])]);
      var cl = null;
      Promise.resolve(items || load()).then(function (it) {
        items = it; MIS.clear(body); cl = MIS.checklist([{ items: it }], vals, { height: "300px", single: opts.single, prettify: false }); body.appendChild(cl.el);
      }, function (e) { MIS.clear(body).appendChild(el("div", { "class": "notice bad", text: e.message })); });
      ok.addEventListener("click", function () { if (cl) vals = cl.get(); MIS.closePop(); paint(); onChange(vals.slice()); });
      clr.addEventListener("click", function () { vals = []; MIS.closePop(); paint(); onChange([]); });
    });
    paint();
    return { el: wrap, get: function () { return vals.slice(); }, set: function (v) { vals = (v || []).slice(); paint(); }, reset: function () { items = null; } };
  };

  // Excel-style conditions [{col, op, v1, v2, vals}] (DFS lib/misConds.js operators)
  var OPS = [["eq", "="], ["ne", "≠"], ["gt", ">"], ["gte", "≥"], ["lt", "<"], ["lte", "≤"], ["between", "between"], ["in", "is any of"], ["not_in", "is none of"],
             ["contains", "contains"], ["not_contains", "does not contain"], ["starts", "starts with"], ["ends", "ends with"], ["blank", "is blank"], ["nonblank", "is not blank"]];
  MIS.OPS = OPS;
  MIS.condLabel = function (c) {
    var op = (OPS.filter(function (o) { return o[0] === c.op; })[0] || [c.op, c.op])[1];
    var v = c.vals ? c.vals.join(", ") : (c.v1 == null ? "" : c.v1) + (c.op === "between" ? " and " + c.v2 : "");
    return MIS.label(c.col) + " " + op + (c.op === "blank" || c.op === "nonblank" ? "" : " " + v);
  };
  MIS.condEditor = function (columns, initial, onChange) {
    var rows = JSON.parse(JSON.stringify(initial || [])), box = el("div", { "class": "stack" }), list = el("div", { "class": "stack" });
    box.appendChild(list);
    box.appendChild(el("div", {}, el("button", { type: "button", "class": "btn sm", onclick: function () { rows.push({ col: columns[0] || "", op: "gt", v1: "" }); draw(); } }, [MIS.icon("plus", 14), "Add condition"])));
    function fire() { if (onChange) onChange(api.get()); }
    function draw() {
      MIS.clear(list);
      rows.forEach(function (r, i) {
        var col = el("select", { "aria-label": "Column" }, columns.map(function (c) { return el("option", { value: c, selected: c === r.col, text: MIS.label(c) }); }));
        if (r.col && columns.indexOf(r.col) < 0) col.appendChild(el("option", { value: r.col, selected: true, text: r.col }));
        var op = el("select", { "aria-label": "Operator" }, OPS.map(function (o) { return el("option", { value: o[0], selected: o[0] === r.op, text: o[1] }); }));
        var v1 = el("input", { type: "text", value: r.vals ? r.vals.join(", ") : (r.v1 == null ? "" : r.v1), placeholder: "value", "aria-label": "Value", style: "width:150px" });
        var v2 = el("input", { type: "text", value: r.v2 || "", placeholder: "and", "aria-label": "Second value", style: "width:100px" });
        function vis() { v2.classList.toggle("hidden", op.value !== "between"); v1.classList.toggle("hidden", op.value === "blank" || op.value === "nonblank"); }
        function sync() { r.col = col.value; r.op = op.value;
          if (r.op === "in" || r.op === "not_in") { r.vals = v1.value.split(",").map(function (s) { return s.trim(); }).filter(Boolean); delete r.v1; } else { r.v1 = v1.value; delete r.vals; }
          r.v2 = v2.value; vis(); fire(); }
        [col, op, v1, v2].forEach(function (x) { x.addEventListener("change", sync); }); vis();
        list.appendChild(el("div", { "class": "row" }, [col, op, v1, v2, el("button", { type: "button", "class": "btn ghost sm", "aria-label": "Remove condition", onclick: function () { rows.splice(i, 1); draw(); fire(); } }, [MIS.icon("x", 14)])]));
      });
    }
    var api = { el: box, get: function () { return rows.filter(function (r) { return r.col && r.op; }); }, set: function (v) { rows = JSON.parse(JSON.stringify(v || [])); draw(); },
                setColumns: function (c) { columns = c; draw(); } };
    draw(); return api;
  };

  // Date range control with presets. onChange({from, to}).
  MIS.dateRange = function (from, to, onChange, opts) {
    opts = opts || {};
    var f = el("input", { type: "date", value: from, "aria-label": "From" }), t = el("input", { type: "date", value: to, "aria-label": "To" });
    var y = MIS.addDays(MIS.today(), -1);
    var presets = [["Yesterday", y, y], ["Last 7 days", MIS.addDays(y, -6), y], ["MTD", y.slice(0, 8) + "01", y], ["Last 30 days", MIS.addDays(y, -29), y]];
    var pre = el("select", { "aria-label": "Date preset" }, [el("option", { value: "", text: "Custom" })].concat(presets.map(function (p, i) { return el("option", { value: i, text: p[0] }); })));
    pre.addEventListener("change", function () { if (pre.value === "") return; var p = presets[+pre.value]; f.value = p[1]; t.value = p[2]; fire(); });
    function fire() { onChange({ from: f.value, to: t.value }); }
    f.addEventListener("change", function () { pre.value = ""; fire(); }); t.addEventListener("change", function () { pre.value = ""; fire(); });
    return { el: el("div", { "class": "row", style: "gap:6px" }, [el("label", { "class": "f" }, [opts.label || "Period", el("div", { "class": "row", style: "gap:6px" }, [pre, f, el("span", { "class": "muted", text: "→" }), t])])]),
             get: function () { return { from: f.value, to: t.value }; }, set: function (a, b) { f.value = a; t.value = b; } };
  };

  // Range-health strip: is the date range fully loaded? (MIS Load Monitor)
  MIS.rangeHealth = function (box, from, to) {
    MIS.clear(box); if (!from || !to) return;
    MIS.get("/api/v1/mis/monitor/range-health?from=" + from + "&to=" + to).then(function (h) {
      MIS.clear(box); if (!h || !h.level || String(h.level).toLowerCase() === "ok") return;
      box.appendChild(el("div", { "class": "notice " + (h.level === "error" ? "bad" : "warn") }, [MIS.icon("info", 16), el("span", { text: h.headline + " " }),
        el("a", { href: "/mis/monitor?from=" + from + "&to=" + to, "data-nav": "1", text: "Open the Load Monitor" })]));
    }, function () { /* say nothing */ });
  };

  // Saved views (column layout / filters / sort) per user and page, in V2Pulse Postgres.
  MIS.views = {
    list: function (page) { return MIS.get("/api/v1/mis/views/" + encodeURIComponent(page)).then(function (r) { return r.data || []; }); },
    save: function (page, name, state, isDefault) { return MIS.post("/api/v1/mis/views/" + encodeURIComponent(page), { name: name, state: state, is_default: !!isDefault }); },
    remove: function (page, id) { return MIS.api("DELETE", "/api/v1/mis/views/" + encodeURIComponent(page) + "/" + id); }
  };

  // KPI tiles in the masthead. tiles: [{k, v, s, cls}]
  MIS.tiles = function (box, tiles) {
    MIS.clear(box); box.classList.toggle("hidden", !tiles || !tiles.length);
    (tiles || []).forEach(function (t) {
      box.appendChild(el("div", { "class": "tile" + (t.skel ? " skel" : ""), title: t.title || [t.k, t.v, t.s].filter(function (x) { return x != null && x !== ""; }).join(" · ") || null }, [el("div", { "class": "k" }, [t.dot ? el("span", { "class": "dot", style: { background: t.dot, width: "8px", height: "8px", borderRadius: "50%", display: "inline-block" } }) : null, t.k]),
        el("div", { "class": "v" + (t.v != null && String(t.v).length > 12 ? " long" : ""), text: t.skel ? "—" : (t.v == null ? "–" : String(t.v)) }), t.s ? el("div", { "class": "s " + (t.cls || ""), text: t.s }) : null]));
    });
  };

  // ── the 19 DFS MIS tabs (same names and order as dfs.v2retail.net) ────────────────────────────────
  MIS.TABS = [
    { g: "Library", id: "preset-library", path: "/mis/preset-library", label: "CENTRAL-REPORTS", icon: "folder" },   // 18-Nov-2026: presets in folders, like a file manager (Preset Library; renamed CENTRAL-REPORTS by the user)
    { g: "Library", id: "lib-access", path: "/mis/lib-access", label: "REPORT ACCESS", icon: "key", perm: "lib_access" },   // 30-Dec-2026: who may do what in CENTRAL-REPORTS (RTNR63 only)
    { g: "Reports", id: "reports", path: "/mis", label: "Reports", icon: "report" },
    { g: "Reports", id: "day-trend-reports", path: "/mis/day-trend-reports", label: "Day Wise Trend Reports", icon: "day" },
    { g: "Reports", id: "inv-reports", path: "/mis/inv-reports", label: "Inventory Reports", icon: "box" },
    { g: "Trends", id: "sale-trend", path: "/mis/sale-trend", label: "Sale Trend", icon: "trend" },
    { g: "Trends", id: "stock-trend", path: "/mis/stock-trend", label: "Stock Trend", icon: "stock" },
    { g: "Trends", id: "day-trend", path: "/mis/day-trend", label: "Day Wise Trend", icon: "day" },
    { g: "Inventory", id: "vert-inv", path: "/mis/vert-inv", label: "Vertical Inventory (Article)", icon: "box" },
    { g: "Inventory", id: "inv-dashboard", path: "/mis/inv-dashboard", label: "Inventory Dashboard", icon: "dash" },
    { g: "Inventory", id: "bin-wise", path: "/mis/bin-wise", label: "Bin Wise", icon: "bin" },
    { g: "Inventory", id: "variant-data", path: "/mis/variant-data", label: "Variant Article Data", icon: "variant" },
    { g: "Inventory", id: "var-explorer", path: "/mis/var-explorer", label: "Variant Explorer", icon: "tree" },
    { g: "Inventory", id: "stmj-explorer", path: "/mis/stmj-explorer", label: "ST-MJ Explorer (MRST)", icon: "tree" },
    { g: "Inventory", id: "inv-vert-explorer", path: "/mis/inv-vert-explorer", label: "ST-MJ Vertical Explorer", icon: "tree" },
    { g: "Inventory", id: "inv-grid-explorer", path: "/mis/inv-grid-explorer", label: "ST-MJ ALL-GRID Explorer", icon: "tree" },
    { g: "Inventory", id: "st-art-explorer", path: "/mis/st-art-explorer", label: "ST-ARTICLE Explorer", icon: "tree" },
    { g: "Inventory", id: "day-trend-explorer", path: "/mis/day-trend-explorer", label: "Day Wise Trend Explorer", icon: "day" },
    { g: "Inventory", id: "inv-stk-summary", path: "/mis/inv-stk-summary", label: "INVENTORY SUMMARY", icon: "tree" },   // 21-Dec-2026 V64150: store opening / purchase / sale / closing per month (Inventory > REPORTS > INVENTORY SUMMARY)
    { g: "Inventory", id: "stmj-gap", path: "/mis/stmj-gap", label: "ST-MJ Gap Dashboard", icon: "gap" },   // 19-Nov-2026: DFS /sf-stmj-gap in the MRST-LINE-ITEM-WISE-DASHBOARD layout
    { g: "Inventory", id: "display-gap", path: "/mis/display-gap", label: "Display Gap", icon: "gap" },   // 23-Nov-2026: DISPLAY GAP RAM SIR FORMAT (06-ST-MJ)
    { g: "Inventory", id: "sales-gap", path: "/mis/sales-gap", label: "Sales Gap", icon: "gap" },   // 23-Nov-2026: SALES GAP RAM SIR FORMAT (06-ST-MJ)
    { g: "Inventory", id: "dc-mj", path: "/mis/dc-mj", label: "DC Maj-cat", icon: "gap" },   // 23-Nov-2026: DC-MAJ-CAT FORMAT AS PER RAM SIR (DC-MJ)
    { g: "Inventory", id: "dc-gen", path: "/mis/dc-gen", label: "DC Generic", icon: "gap" },   // 23-Nov-2026: DC-GEN-ART FORMAT AS PER RAM SIR (DC-GEN-ART)
    { g: "Inventory", id: "dfs-explorer", path: "/mis/dfs-explorer", label: "Day Wise RXL Summary", icon: "day" },   // 18-Nov-2026: DFS saved report DAY-WISE-RXL-SUMMARY (?rpt=)
    { g: "Inventory", id: "dt-rxl-summary", path: "/mis/dfs-explorer?rpt=dt-day-wise-rxl-summary", label: "Day Wise RXL Summary (DT)", icon: "day" },   // 14-Dec-2026: DFS Day Wise Trend report SILVER.VW_DT_DAY_WISE_RXL_SUMMARY (TD + MTD)
    { g: "Sourcing", id: "tna-rtng-explorer", path: "/mis/tna-rtng-explorer", label: "T&A Routing Explorer", icon: "tree" },
    { g: "Sourcing", id: "tna-grc-explorer", path: "/mis/tna-grc-explorer", label: "T&A GRC Pending Explorer", icon: "tree" },   // 19-Nov-2026
    { g: "Sourcing", id: "tna-grc-dsbd", path: "/mis/tna-grc-dsbd", label: "T&A GRC Pending Dashboards", icon: "tree" },   // 19-Nov-2026 phase 2
    { g: "Sourcing", id: "srm-grc-tracker", path: "/mis/srm-grc-tracker", label: "T&A One Liner - Live GRC Tracker", icon: "tree" },
    { g: "Sourcing", id: "asn-report", path: "/mis/asn-report", label: "ASN DETAILED REPORT", icon: "tree" },   // 16-Dec-2026 Pinku: SRM ASNs - PENDING APPROVAL / ON HOLD / REJECTED / COMPLETED tabs (PO COMT > ASN), GRC PEND PO WISE look
    { g: "Sourcing", id: "asn-summary", path: "/mis/asn-summary", label: "ASN DAILY SUMMARY REPORT", icon: "report" },   // 16-Dec-2026 Pinku: the SRM portal's ASN Daily Report (Division / Sub-Division / User), pages/asn-summary.js
    { g: "Sourcing", id: "asn-dashboard", path: "/mis/asn-dashboard", label: "ASN DASHBOARD", icon: "report" },
    { g: "Sourcing", id: "ppt-report", path: "/mis/ppt-report", label: "PRESENTATION DETAILED REPORT", icon: "tree" },
    { g: "Planning", id: "plng-nat-model", path: "/mis/plng-nat-model", label: "PLANOGRAM — NATIONAL MODEL", icon: "tree" },
    { g: "Planning", id: "plng-st-bom", path: "/mis/plng-st-bom", label: "PLANOGRAM — ST BOM", icon: "tree" },   // 28-Dec-2026 V65022: the 3 BOM masters as Excel grids too
    { g: "Planning", id: "plng-st-bom-summary", path: "/mis/plng-st-bom-summary", label: "PLANOGRAM — ST BOM SUMMARY", icon: "tree" },
    { g: "Planning", id: "plng-co-bom-summary", path: "/mis/plng-co-bom-summary", label: "PLANOGRAM — CO BOM SUMMARY", icon: "tree" },   // 24-Dec-2026 V65022: the master as an Excel grid, like CURRENT MRST
    { g: "Planning", id: "pln-prj-tracker", path: "/mis/pln-prj-tracker", label: "PLANNING - PROJECT TRACKER 2026-27", icon: "tree" },   // 31-Dec-2026 V65022: the uploaded tracker workbook as an Excel grid (mis_plnprj_explorer.py)
    { g: "Sourcing", id: "ppt-summary", path: "/mis/ppt-summary", label: "PRESENTATION SUMMARY REPORT", icon: "report" },   // 22-Dec-2026 Pinku: portal Lot / Process Ageing Wise Summary, pages/ppt-summary.js
    { g: "Sourcing", id: "ppt-dashboard", path: "/mis/ppt-dashboard", label: "PRESENTATION DASHBOARD", icon: "report" },   // 22-Dec-2026 Pinku: pages/ppt-dashboard.js   // 22-Dec-2026 Pinku: buying portal PPT -> PO Routing - PENDING / DONE / ON HOLD / REJECTED tabs (PO COMT > PRESENTATION)
    { g: "Sourcing", id: "vgrt-report", path: "/mis/vgrt-report", label: "VENDOR GRT DETAILED REPORT - KOLKATA DC", icon: "tree" },
    { g: "Sourcing", id: "grt-report", path: "/mis/grt-report", label: "VENDOR GRT DETAILED REPORT - SHED-C DC", icon: "tree" },   // 22-Dec-2026 Pinku: "separte link vgrt and grt" - Shed-C DC, same builder (stmj-explorer.js)   // 22-Dec-2026 Pinku: Kolkata DC vendor GRT Excel - DISPATCH PENDING / DONE tabs (PO COMT > VENDOR GRT)
    { g: "Sourcing", id: "vgrt-summary", path: "/mis/vgrt-summary", label: "VENDOR GRT SUMMARY REPORT", icon: "report" },
    { g: "Sourcing", id: "vmeet-summary", path: "/mis/vmeet-summary", label: "NEXT 7 DAYS VENDOR MEETING", icon: "report" },   // 23-Dec-2026 Pinku: pages/vmeet-summary.js (SRM appointments)
    { g: "Sourcing", id: "vmeet-report", path: "/mis/vmeet-report", label: "VENDOR MEETING DETAILED REPORT", icon: "report" },   // 23-Dec-2026 Pinku: pages/vmeet-report.js (SRM meeting reports)   // 22-Dec-2026 Pinku: pages/vgrt-summary.js
    { g: "Sourcing", id: "vgrt-dashboard", path: "/mis/vgrt-dashboard", label: "VENDOR GRT DASHBOARD", icon: "report" },   // 22-Dec-2026 Pinku: pages/vgrt-dashboard.js
    { g: "Sourcing", id: "pp-report", path: "/mis/pp-report", label: "PP SAMPLE DETAILED REPORT", icon: "tree" },   // 16-Dec-2026 Pinku: SRM PP Sample Approval - 6 portal tabs (PO COMT > PP)
    { g: "Sourcing", id: "pp-summary", path: "/mis/pp-summary", label: "PP SAMPLE SUMMARY REPORT", icon: "report" },   // 16-Dec-2026 Pinku: pages/pp-summary.js
    { g: "Sourcing", id: "pp-dashboard", path: "/mis/pp-dashboard", label: "PP SAMPLE DASHBOARD", icon: "report" },   // 16-Dec-2026 Pinku: pages/pp-dashboard.js   // 16-Dec-2026 Pinku: SRM ASN dashboard - KPI cards and charts (PO COMT > ASN, One liner), pages/asn-dashboard.js
    { g: "Sourcing", id: "sampling-oneliner", path: "/mis/sampling-oneliner", label: "SAMPLING PRODUCTIVITY - ONE LINER", icon: "report" },   // 24-Dec-2026: pages/sampling-oneliner.js (SRM Sampling Productivity, PO COMT > PP)
    { g: "Sourcing", id: "sampling-report", path: "/mis/sampling-report", label: "SAMPLING PRODUCTIVITY - DETAIL", icon: "tree" },   // 24-Dec-2026: stmj-explorer.js (the DETAIL SHEET, PO COMT > PP)
    { g: "Sourcing", id: "tna-po-deletion", path: "/mis/tna-po-deletion", label: "T&A PO Deletion", icon: "tree" },   // 30-Nov-2026 Pinku: PO deletion Excel grid   // 27-Nov-2026 Pinku: SRM Live GRC Tracker (Excel grid)
    { g: "Sourcing", id: "vnd-mj-cap", path: "/mis/vnd-mj-cap", label: "VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE", icon: "tree" },   // 30-Dec-2026: T&A > VENDOR MANAGEMENT, the team's Excel
    { g: "Sourcing", id: "audit-scrap-sale", path: "/mis/audit-scrap-sale", label: "Audit Scrap Sale (SALES CONSILDATE)", icon: "tree" },   // 02-Dec-2026 Pinku: Audit scrap sale Excel grid (report a60d93aa)
    { g: "Sourcing", id: "audit-scrap-summary", path: "/mis/audit-scrap-summary", label: "AUDIT SCRAP SALE REPORT - Summary Detailed", icon: "tree" },   // 11-Dec-2026 V64150: Region > Area > Store tree, grouped columns (was dashboard c11f3d56)
    { g: "HR", id: "hr-retail", path: "/mis/hr-retail", label: "HR Retail (HR DASHBOARD ONE LINER)", icon: "tree" },   // 09-Dec-2026 V64150: HR RETAIL Excel grid (Retail Support > 03-RETAIL HR > Dashboard)
    { g: "HR", id: "hr-gap", path: "/mis/hr-gap", label: "Retail HR gap reports (SEAT / NAPS / GEO / PUNCH)", icon: "tree" },   // 10-Dec-2026 V65022: Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT Excel grids (?rpt=)
    { g: "HR", id: "hr-manpower-plan", path: "/mis/hr-manpower-plan", label: "HIERARCHY TRACKER - MANPOWER PLAN", icon: "tree" },   // 10-Dec-2026 V64150: manpower plan tree (Retail Support > 01-PAN INDIA SUPPORT)
    { g: "HR", id: "hr-attrition-gap", path: "/mis/hr-attrition-gap", label: "HIGH ATTRITION STORE GAP REPORT", icon: "tree" },   // 10-Dec-2026 Pinku: Retail HR attrition trend Excel (Retail Support > 01-PAN INDIA SUPPORT)
    { g: "Projects", id: "bd-routing", path: "/mis/bd-routing", label: "BD ROUTING SUMMARY REPORT", icon: "tree" },   // 24-Dec-2026: the 7 sheets (?rpt=) shown in BD > SUB DEPT > ROUTING
    { g: "Projects", id: "bd-gap", path: "/mis/bd-gap", label: "BD GAP REPORTS", icon: "tree" },   // 24-Dec-2026: the 14 gap reports (?rpt=b01-pending ...), same folder
    { g: "HR", id: "hr-seat-gap", path: "/mis/hr-seat-gap", label: "SEAT BGT VS ACT MANPOWER - GAP REPORT", icon: "tree" },   // 11-Dec-2026 Pinku: seat gap report in the GRC PEND PO WISE look
    { g: "Sourcing", id: "vendor-perf", path: "/mis/vendor-perf", label: "Vendor Performance (SRM)", icon: "tree" },   // 10-Dec-2026 V60755: SRM /analytics/vendor-performance (B&M > VENDOR)
    { g: "HR", id: "hr-gender-ratio", path: "/mis/hr-gender-ratio", label: "GENDER RATIO GAP REPORT", icon: "tree" },   // 10-Dec-2026 V64150: gender ratio tree (Retail Support > 01-PAN INDIA SUPPORT, Gap · Detailed)
    { g: "Finance", id: "fbcj-entry-gap", path: "/mis/fbcj-entry-gap", label: "FBCJ ENTRY GAP REPORT", icon: "tree" },   // 11-Dec-2026 V64150: FBCJ entry gap Excel (Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > Retail Finance)
    { g: "Allocation & supply", id: "gnd-gap", path: "/mis/gnd-gap", label: "GND GAP REPORT", icon: "tree" },   // 15-Dec-2026 Pinku: Retail Allocation GND gap Excel (Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT)
    { g: "Planning", id: "space-sale-gap", path: "/mis/space-sale-gap", label: "DIV / SSN WISE SPACE VS SALE CONTRIBUTION", icon: "tree" },   // 14-Dec-2026 V64150: DIV_SSN_WISE_SPACE_VS_SALE Excel (Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT)
    { g: "HR", id: "hr-smasm-gap", path: "/mis/hr-smasm-gap", label: "SM-ASM E-CODE RELEASE GAP REPORT", icon: "tree" },   // 11-Dec-2026 V64150: SM / ASM joinings and leavers from HRMS (Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT)
    { g: "HR", id: "hr-bgv-gap", path: "/mis/hr-bgv-gap", label: "BGV BGT VS ACT REPORT REVIEW", icon: "tree" },   // 14-Dec-2026 V64150: BGV of local staff per store, HRMS Candidate List + joinings (Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT)
    { g: "HR", id: "hr-local-bgv", path: "/mis/hr-local-bgv", label: "LOCAL STAFF BGV GAP REPORT", icon: "tree" },   // 14-Dec-2026 V64150: tree of the flat LOCAL STAFF BGV GAP REPORT, daily HRMS candidate sync (Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT)
    { g: "HR", id: "hr-salary-gap", path: "/mis/hr-salary-gap", label: "DESIGNATION WISE SALARY GAP REPORT", icon: "tree" },   // 14-Dec-2026 V64150: tree of the Excel 2.82 DESIGNATION WISE HIGH SALARY GAP, previous month payroll (Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT)
    { g: "HR", id: "hr-recruit", path: "/mis/hr-recruit", label: "RETAIL RECRUITMENT TRACKER", icon: "tree" },   // 14-Dec-2026 V64150: the 5 sheets of RETAIL_RECRUITMENT_TRACKER.xlsx as trees (Retail Support > 03-RETAIL HR > Recruitment)
    { g: "Sourcing", id: "tna-gap-explorer", path: "/mis/tna-gap-explorer", label: "T&A Gap Report - function wise", icon: "tree" },   // 28-Nov-2026 Pinku: T&A gap parameters (Excel grid)
    { g: "Sourcing", id: "po-var-explorer", path: "/mis/po-var-explorer", label: "PO Variant Explorer", icon: "tree" },   // 12-Nov-2026: DFS PO Variant / PO Pending
    { g: "Sourcing", id: "pd-nomfab", path: "/mis/pd-nomfab", label: "Nominated Fabric to PO (PD)", icon: "report" },   // 20-Nov-2026 piyush: B&M PD NOMINATED FABRIC TO PO CREAT-DASHBOARD.xlsx layout (pages/pd-nomfab.js, data = master pd-nominated-fab-to-po)
    { g: "Sourcing", id: "nomfab-weave", path: "/mis/nomfab-weave", label: "Weave Wise Nominate Report", icon: "report" },   // 01-Dec-2026 piyush: link-only (opens from V2Pulse B&M one liner folder), pages/nomfab-weave.js, data = master pd-nomfab-oneliner
    { g: "Sourcing", id: "nomfab-div", path: "/mis/nomfab-div", label: "Division Wise Nominate Report", icon: "report" },   // 01-Dec-2026 piyush: link-only (opens from V2Pulse B&M one liner folder), pages/nomfab-div.js, data = master pd-nomfab-oneliner
    { g: "Sourcing", id: "nomfab-subdiv", path: "/mis/nomfab-subdiv", label: "Sub Division Wise Nominate Report", icon: "report" },   // 01-Dec-2026 piyush: link-only (opens from V2Pulse B&M one liner folder), pages/nomfab-subdiv.js, data = master pd-nomfab-oneliner
    { g: "Sourcing", id: "ppt-to-po", path: "/mis/ppt-to-po", label: "PPT TO PO Report", icon: "report" },   // 26-Nov-2026 piyush: link-only (opens from V2Pulse B&M > PPT TO PO), pages/ppt-to-po.js, data = master bm-ppt-to-po
    { g: "Sourcing", id: "insp-pic-gap", path: "/mis/insp-pic-gap", label: "INSP. PIC. GAP REPORT", icon: "report" },   // 18-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/insp-pic.js, data = master pd-insp-pic (PLM inspirations)
    { g: "Sourcing", id: "insp-pic-app-delay", path: "/mis/insp-pic-app-delay", label: "INSP. PIC. APP DELAY GAP REPORT", icon: "report" },   // 18-Dec-2026 piyush: link-only, pages/insp-pic.js, master pd-insp-pic
    { g: "Sourcing", id: "pd-tp-plan", path: "/mis/pd-tp-plan", label: "TECH PACK PREP PLAN VS ACTUAL", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-tp-app-delay", path: "/mis/pd-tp-app-delay", label: "TECHPACK APP. DELAY", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-fab-ident", path: "/mis/pd-fab-ident", label: "FABRIC IDENTIFICATION PLAN VS ACTUAL", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-final-samp", path: "/mis/pd-final-samp", label: "FINAL SAMPLE APPROVAL PENDING", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-samp-dev", path: "/mis/pd-samp-dev", label: "SAMPLE APPROVAL WITH DEVIATIONS", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-samp-app-rej", path: "/mis/pd-samp-app-rej", label: "SAMPLE APPROVAL REJECTION", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-samp-rej", path: "/mis/pd-samp-rej", label: "SAMPLE REJECTION", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-des-chg", path: "/mis/pd-des-chg", label: "DESIGN CHANGED AFTER SAMPLE APPROVAL", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-fab-opt", path: "/mis/pd-fab-opt", label: "FABRIC OPTIONS SUBMISSION DELAY", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-trim-ident", path: "/mis/pd-trim-ident", label: "TRIM & ACCESSORIES IDENTIFICATION DELAY", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-samp-qc", path: "/mis/pd-samp-qc", label: "SAMPLE QUALITY FAILURE", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-tp-mismatch", path: "/mis/pd-tp-mismatch", label: "APPROVED SAMPLE AND TECH PACK MISMATCH", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-fab-chg", path: "/mis/pd-fab-chg", label: "FABRIC CHANGED AFTER SAMPLE APPROVAL", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-handover-delay", path: "/mis/pd-handover-delay", label: "APPROVED SAMPLE HANDOVER DELAY", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-samp-sub", path: "/mis/pd-samp-sub", label: "SAMPLE SUBMISSION PLAN VS ACTUAL", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-tna-not-upd", path: "/mis/pd-tna-not-upd", label: "PD TNA NOT UPDATED", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "pd-no-bulk-ref", path: "/mis/pd-no-bulk-ref", label: "FINAL APPROVED SAMPLE NOT AVAILABLE", icon: "report" },   // 22-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT), pages/pd-plm-gap.js, master pd-plm-gap (PLM)
    { g: "Sourcing", id: "ppt-oneliner", path: "/mis/ppt-oneliner", label: "PPT TO PO One Liner", icon: "report" },   // 26-Nov-2026 piyush: link-only (opens from V2Pulse B&M > PPT TO PO), pages/ppt-oneliner.js, data = master bm-ppt-to-po
    { g: "Sourcing", id: "pd-weave-wise", path: "/mis/pd-weave-wise", label: "WEAVE WISE REPORT", icon: "report" },   // 07-Dec-2026 piyush: link-only (opens from V2Pulse B&M > PRODUCT DEVELOPMENT > DETAILED), pages/pd-weave-wise.js, data = master pd-weave-wise
    { g: "Library", id: "sf-explorer", path: "/mis/sf-explorer", label: "SNOWFLAKE TABLE", icon: "tree" },   // 18-Dec-2026: link-only - a Snowflake table / view added in CENTRAL-REPORTS, as a full explorer (?t=schema.name; server mis_sf_table.py)
    { g: "Sourcing", id: "pd-prod-styles", path: "/mis/pd-prod-styles", label: "PRODUCTION STYLES - APPROVED", icon: "report" },   // 15-Dec-2026 piyush: link-only (opens from V2Pulse B&M > PRODUCT DEVELOPMENT > DETAILED), pages/pd-prod-styles.js, data = master pd-prod-styles, photos /api/v1/pd-style-photo
    { g: "Sourcing", id: "vendor-ppt", path: "/mis/vendor-ppt", label: "VENDOR PPT - ROUTING WISE REPORT PPT TO PO", icon: "report" },   // 16-Dec-2026 piyush: link-only (B&M > PPT TO PO), pages/vendor-ppt.js, data = master bm-vendor-ppt (buying portal ppt-routing table, 14-step routing)
    { g: "Sourcing", id: "ppt-gap", path: "/mis/ppt-gap", label: "PPT TO PO GAP REPORTS", icon: "report" },   // 16-Dec-2026 piyush: link-only (B&M > PRODUCT DEVELOPMENT > PPT TO PO GAP REPORTS), pages/ppt-gap.js ?r=1..7, data = master bm-ppt-to-po (PENDING)
    { g: "Allocation & supply", id: "alc-explorer", path: "/mis/alc-explorer", label: "Allocation Explorer", icon: "tree" },
    { g: "Planning", id: "pln-explorer", path: "/mis/pln-explorer", label: "Planning Explorer", icon: "tree" },   // 17-Nov-2026: the Planning department's DFS reports (?rpt=<code>)   // 13-Nov-2026: the 30 V2Pulse allocation reports (?rpt=<code>)
    { g: "Planning", id: "stk-plan-explorer", path: "/mis/stk-plan-explorer", label: "CURRENT MRST DISPLAY GAP", icon: "tree" },   // 08-Dec-2026: MRST by ST DIV / ST FL DIV / ST FL SUBDIV / ST-SSN / ST_MAJCAT tabs (?tab=), link-only
    { g: "Planning", id: "stk-plan-mrst-gap-c1", path: "/mis/stk-plan-mrst-gap-c1", label: "MRST - BGT VS AUTO", icon: "tree" },   // 22-Dec-2026: copies of CURRENT MRST DISPLAY GAP with own layouts, link-only
    { g: "Planning", id: "stk-plan-mrst-gap-c2", path: "/mis/stk-plan-mrst-gap-c2", label: "MRST - BGT VS MODEL", icon: "tree" },
    { g: "Planning", id: "stk-plan-mrst-gap-c3", path: "/mis/stk-plan-mrst-gap-c3", label: "MRDC - BGT VS AUTO", icon: "tree" },
    { g: "Planning", id: "stk-plan-mrst-gap-c4", path: "/mis/stk-plan-mrst-gap-c4", label: "MRDC - BGT VS MODEL", icon: "tree" },
    { g: "Planning", id: "stk-plan-mrst-gap-c5", path: "/mis/stk-plan-mrst-gap-c5", label: "CURRENT MRST 5", icon: "tree" },
    { g: "Planning", id: "stk-plan-mrst-gap-c6", path: "/mis/stk-plan-mrst-gap-c6", label: "CURRENT MRST 6", icon: "tree" },
    { g: "Planning", id: "stk-plan-mrst-gap-c7", path: "/mis/stk-plan-mrst-gap-c7", label: "CURRENT MRST 7", icon: "tree" },
    { g: "Planning", id: "stk-plan-mrst-gap-c8", path: "/mis/stk-plan-mrst-gap-c8", label: "CURRENT MRST 8", icon: "tree" },
    { g: "Planning", id: "stk-plan-mrst-gap-c9", path: "/mis/stk-plan-mrst-gap-c9", label: "MRDC - BGT VS AUTO < 70%", icon: "tree" },   // 23-Dec-2026
    { g: "Planning", id: "stk-plan-mrst-gap-c10", path: "/mis/stk-plan-mrst-gap-c10", label: "MRDC - BGT VS AUTO > 130%", icon: "tree" },
    { g: "Planning", id: "stk-plan-mrst-gap-c13", path: "/mis/stk-plan-mrst-gap-c13", label: "MRDC - BGT VS MODEL < 70%", icon: "tree" },
    { g: "Planning", id: "stk-plan-mrst-gap-c14", path: "/mis/stk-plan-mrst-gap-c14", label: "MRDC - BGT VS MODEL > 130%", icon: "tree" },
    { g: "Planning", id: "stk-plan-mrst-gap-c11", path: "/mis/stk-plan-mrst-gap-c11", label: "MRST - BGT VS MODEL < 70%", icon: "tree" },
    { g: "Planning", id: "stk-plan-mrst-gap-c12", path: "/mis/stk-plan-mrst-gap-c12", label: "MRST - BGT VS MODEL > 130%", icon: "tree" },
    { g: "Planning", id: "stk-plan-mrst-gap-c21", path: "/mis/stk-plan-mrst-gap-c21", label: "MRST - BGT VS AUTO < 70%", icon: "tree" },
    { g: "Planning", id: "stk-plan-mrst-gap-c22", path: "/mis/stk-plan-mrst-gap-c22", label: "MRST - BGT VS AUTO > 130%", icon: "tree" },
    { g: "Planning", id: "stk-plan-dc", path: "/mis/stk-plan-dc", label: "CURRENT MRDC DISPLAY GAP", icon: "tree" },   // 11-Dec-2026: CURRENT MRST format at DC level (maj-cat, all stores) from the DC Maj-cat rows, link-only
    { g: "Planning", id: "stk-plan-mrst-gap-fix", path: "/mis/stk-plan-mrst-gap-fix", label: "MRST FIXTURE GAP", icon: "tree" },   // 14-Dec-2026: one gap of CURRENT MRST as a tree, link-only
    { g: "Planning", id: "stk-plan-mrst-gap-qty", path: "/mis/stk-plan-mrst-gap-qty", label: "MRST QTY GAP", icon: "tree" },   // 14-Dec-2026: one gap of CURRENT MRST as a tree, link-only
    { g: "Planning", id: "stk-plan-mrst-gap-contb", path: "/mis/stk-plan-mrst-gap-contb", label: "MRST CONTB% GAP", icon: "tree" },   // 14-Dec-2026: one gap of CURRENT MRST as a tree, link-only
    { g: "Planning", id: "stk-plan-mrst-gap-dfixmdl", path: "/mis/stk-plan-mrst-gap-dfixmdl", label: "BGT VS MODEL-FIX", icon: "tree" },   // 15-Dec-2026: STK PLAN > DISPLAY, one gap of CURRENT MRST, link-only
    { g: "Planning", id: "stk-plan-mrst-gap-dfixmdlpct", path: "/mis/stk-plan-mrst-gap-dfixmdlpct", label: "BGT VS MODEL-G/D%", icon: "tree" },   // 15-Dec-2026: STK PLAN > DISPLAY, one gap of CURRENT MRST, link-only
    { g: "Planning", id: "stk-plan-mrst-gap-dfixl7d", path: "/mis/stk-plan-mrst-gap-dfixl7d", label: "BGT VS AUTO(L7D)-FIX", icon: "tree" },   // 15-Dec-2026: STK PLAN > DISPLAY, one gap of CURRENT MRST, link-only
    { g: "Planning", id: "stk-plan-mrst-gap-dfixl7dpct", path: "/mis/stk-plan-mrst-gap-dfixl7dpct", label: "BGT VS AUTO(L7D)-G/D%", icon: "tree" },   // 15-Dec-2026: STK PLAN > DISPLAY, one gap of CURRENT MRST, link-only
    { g: "Planning", id: "stk-plan-mrst-gap-dfixinst", path: "/mis/stk-plan-mrst-gap-dfixinst", label: "INST GONDOLA VS BGT FIX", icon: "tree" },   // 15-Dec-2026: STK PLAN > DISPLAY, one gap of CURRENT MRST, link-only
    { g: "Planning", id: "stk-plan-mrst-gap-dqtymdl", path: "/mis/stk-plan-mrst-gap-dqtymdl", label: "BGT VS MODEL QTY GAP", icon: "tree" },   // 15-Dec-2026: STK PLAN > DISPLAY, one gap of CURRENT MRST, link-only
    { g: "Planning", id: "stk-plan-mrst-gap-dqtyauto", path: "/mis/stk-plan-mrst-gap-dqtyauto", label: "BGT VS AUTO QTY GAP", icon: "tree" },   // 15-Dec-2026: STK PLAN > DISPLAY, one gap of CURRENT MRST, link-only
    { g: "Planning", id: "stk-plan-mrst-gap-dqtylysp", path: "/mis/stk-plan-mrst-gap-dqtylysp", label: "BGT VS LYSP QTY GAP", icon: "tree" },   // 15-Dec-2026: STK PLAN > DISPLAY, one gap of CURRENT MRST, link-only
    { g: "Planning", id: "stk-plan-mrdc-gap-gnd", path: "/mis/stk-plan-mrdc-gap-gnd", label: "MRDC GND GAP", icon: "tree" },   // 14-Dec-2026: one gap of CURRENT MRDC as a tree, link-only
    { g: "Planning", id: "stk-plan-mrdc-gap-qty", path: "/mis/stk-plan-mrdc-gap-qty", label: "MRDC QTY GAP", icon: "tree" },   // 14-Dec-2026: one gap of CURRENT MRDC as a tree, link-only
    { g: "Planning", id: "stk-plan-mrdc-gap-fill", path: "/mis/stk-plan-mrdc-gap-fill", label: "MRDC FILL RATE GAP", icon: "tree" },   // 14-Dec-2026: one gap of CURRENT MRDC as a tree, link-only
    { g: "Allocation & supply", id: "allocation", path: "/mis/allocation", label: "Allocation", icon: "alloc" },
    { g: "Allocation & supply", id: "alloc-gaps", path: "/mis/alloc-gaps", label: "Allocation Gaps", icon: "gap" },
    { g: "Allocation & supply", id: "plan-360", path: "/mis/plan-360", label: "Plan Live 360", icon: "plan" },
    { g: "Allocation & supply", id: "tna", path: "/mis/tna", label: "TNA Report", icon: "tna" },
    { g: "Allocation & supply", id: "scm", path: "/mis/scm", label: "SCM Report", icon: "scm" },
    { g: "Allocation & supply", id: "scm-summary", path: "/mis/alc-explorer?rpt=scm-central-summary-all", label: "Central SCM Summary", icon: "scm" },   // 10-Dec-2026: Excel layout (allocation explorer engine); old sheet page = /mis/scm-summary
    { g: "Allocation & supply", id: "alc-st-gen-clr", path: "/mis/alc-explorer?rpt=alc-st-gen-clr-alc", label: "ST-GEN-CLR ALC", icon: "alloc" },   // 03-Dec-2026: ARS report SILVER.VW_ALC_ST_GEN_CLR_ALC (allocation explorer, ?rpt=)   // 24-Nov-2026 piyush: CENTRAL SCM-SUMMRY-RPT.xlsb layout (pages/scm-summary.js, data = master scm-central-summary)
    { g: "Masters", id: "product-master", path: "/mis/product-master", label: "Product Master", icon: "master" },
    { g: "Masters", id: "store-master", path: "/mis/store-master", label: "Store Master", icon: "store" },
    { g: "Operations", id: "monitor", path: "/mis/monitor", label: "Monitor", icon: "monitor" },
    { g: "Operations", id: "lineage", path: "/mis/lineage", label: "Dependencies", icon: "deps" },
    { g: "Operations", id: "dumps", path: "/mis/dumps", label: "Dump Scheduler", icon: "clock", perm: "dumps" },
    { g: "Operations", id: "fast-copy", path: "/mis/fast-copy", label: "Fast Copy", icon: "monitor", perm: "admin" }   // 26-Dec-2026: DuckDB copies of the added tables
  ];
  // 30-Oct-2026: the workspace shows only these pages (owner's ask); every other tab and sub-page is hidden and
  // its URL lands on MIS.HOME. Pages and APIs stay in place - add an id here to bring a tab back.
  MIS.VISIBLE = ["preset-library", "lib-access", "stmj-explorer", "inv-vert-explorer", "inv-grid-explorer", "st-art-explorer", "day-trend-explorer", "dfs-explorer", "dt-rxl-summary", "po-var-explorer", "stmj-gap", "display-gap", "sales-gap", "dc-mj", "dc-gen", "pd-nomfab", "scm-summary", "alc-st-gen-clr", "fast-copy"];   // 23-Nov-2026: + DC Maj-cat / DC Generic   // + ST-ARTICLE 6-Nov-2026
  // 25-Nov-2026 piyush (Nikhil): pages that open only by their own link, with no sidebar tab - the Allocation / Planning explorers
  // (13-Nov) and the 3 T&A pages, which open from V2Pulse B&M > T&A
  MIS.LINK_ONLY = ["vnd-mj-cap", "plng-nat-model", "plng-st-bom", "plng-st-bom-summary", "plng-co-bom-summary", "pln-prj-tracker", "bd-routing", "bd-gap", "sf-explorer", "asn-report", "asn-dashboard", "asn-summary", "ppt-report", "ppt-summary", "ppt-dashboard", "vgrt-report", "grt-report", "vgrt-summary", "vgrt-dashboard", "vmeet-summary", "vmeet-report", "pp-report", "pp-dashboard", "pp-summary", "sampling-oneliner", "sampling-report", "alc-explorer", "pln-explorer", "stk-plan-explorer", "stk-plan-mrst-gap-c1", "stk-plan-mrst-gap-c2", "stk-plan-mrst-gap-c3", "stk-plan-mrst-gap-c4", "stk-plan-mrst-gap-c5", "stk-plan-mrst-gap-c6", "stk-plan-mrst-gap-c7", "stk-plan-mrst-gap-c8", "stk-plan-mrst-gap-c11", "stk-plan-mrst-gap-c12", "stk-plan-mrst-gap-c21", "stk-plan-mrst-gap-c22", "stk-plan-dc", "stk-plan-mrst-gap-fix", "stk-plan-mrst-gap-qty", "stk-plan-mrst-gap-contb", "stk-plan-mrst-gap-c9", "stk-plan-mrst-gap-c10", "stk-plan-mrst-gap-c13", "stk-plan-mrst-gap-c14", "stk-plan-mrst-gap-dfixmdl", "stk-plan-mrst-gap-dfixmdlpct", "stk-plan-mrst-gap-dfixl7d", "stk-plan-mrst-gap-dfixl7dpct", "stk-plan-mrst-gap-dfixinst", "stk-plan-mrst-gap-dqtymdl", "stk-plan-mrst-gap-dqtyauto", "stk-plan-mrst-gap-dqtylysp", "stk-plan-mrdc-gap-gnd", "stk-plan-mrdc-gap-qty", "stk-plan-mrdc-gap-fill", "tna-rtng-explorer", "tna-grc-explorer", "tna-grc-dsbd", "srm-grc-tracker", "tna-po-deletion", "audit-scrap-sale", "audit-scrap-summary", "hr-retail", "hr-gap", "hr-manpower-plan", "hr-attrition-gap", "hr-seat-gap", "vendor-perf", "hr-gender-ratio", "fbcj-entry-gap", "gnd-gap", "space-sale-gap", "hr-smasm-gap", "hr-bgv-gap", "hr-local-bgv", "inv-stk-summary", "hr-salary-gap", "hr-recruit", "tna-gap-explorer", "ppt-to-po", "ppt-oneliner", "nomfab-weave", "nomfab-div", "nomfab-subdiv", "pd-weave-wise", "pd-prod-styles", "vendor-ppt", "ppt-gap", "insp-pic-gap", "insp-pic-app-delay", "pd-tp-plan", "pd-tp-app-delay", "pd-fab-ident", "pd-final-samp", "pd-samp-dev", "pd-samp-app-rej", "pd-samp-rej", "pd-des-chg", "pd-fab-opt", "pd-trim-ident", "pd-samp-qc", "pd-tp-mismatch", "pd-fab-chg", "pd-handover-delay", "pd-samp-sub", "pd-tna-not-upd", "pd-no-bulk-ref"];
  MIS.HOME = "/mis/preset-library";   // 30-Dec-2026 (Nikhil): "MIS workspace" opens CENTRAL-REPORTS (was the ST-MJ Explorer)
  // path -> page id (+ params). Sub-pages: /mis/r/<slug>, /mis/inv-reports/r/<slug>, /mis/day-trend-reports/r/<slug>, /mis/tna/r/<slug>.
  MIS.route = function (path) {
    var r = routeAll(path);
    // 13-Nov-2026: the Allocation Explorer opens by its link from the V2Pulse allocation reports, without a menu tab
    return MIS.VISIBLE.indexOf(r.tab) >= 0 || MIS.LINK_ONLY.indexOf(r.tab) >= 0 ? r : { id: "home", tab: null };
  };
  function routeAll(path) {
    var p = path.replace(/\/+$/, "") || "/mis", m;
    if ((m = p.match(/^\/mis\/r\/([^/]+)$/))) return { id: "report", slug: decodeURIComponent(m[1]), tab: "reports" };
    if ((m = p.match(/^\/mis\/inv-reports\/r\/([^/]+)$/))) return { id: "inv-report", slug: decodeURIComponent(m[1]), tab: "inv-reports" };
    if ((m = p.match(/^\/mis\/day-trend-reports\/r\/([^/]+)$/))) return { id: "day-trend", slug: decodeURIComponent(m[1]), tab: "day-trend-reports" };
    if ((m = p.match(/^\/mis\/tna\/r\/([^/]+)$/))) return { id: "tna", slug: decodeURIComponent(m[1]), tab: "tna" };
    if (p === "/mis/trend") return { id: MIS.qs("kind") === "stock" ? "stock-trend" : "sale-trend", tab: MIS.qs("kind") === "stock" ? "stock-trend" : "sale-trend" };
    var t = MIS.TABS.filter(function (x) { return x.path === p; })[0];
    return t ? { id: t.id, tab: t.id } : { id: "not-found", tab: null };
  }
  // Which page module file a page id lives in (several ids share a module).
  var MODULE = { "sampling-report": "stmj-explorer", "insp-pic-gap": "insp-pic", "insp-pic-app-delay": "insp-pic", "pd-tp-plan": "pd-plm-gap", "pd-tp-app-delay": "pd-plm-gap", "pd-fab-ident": "pd-plm-gap", "pd-final-samp": "pd-plm-gap", "pd-samp-dev": "pd-plm-gap", "pd-samp-app-rej": "pd-plm-gap", "pd-samp-rej": "pd-plm-gap", "pd-des-chg": "pd-plm-gap", "pd-fab-opt": "pd-plm-gap", "pd-trim-ident": "pd-plm-gap", "pd-samp-qc": "pd-plm-gap", "pd-tp-mismatch": "pd-plm-gap", "pd-fab-chg": "pd-plm-gap", "pd-handover-delay": "pd-plm-gap", "pd-samp-sub": "pd-plm-gap", "pd-tna-not-upd": "pd-plm-gap", "pd-no-bulk-ref": "pd-plm-gap", "report": "reports", "sale-trend": "trend", "stock-trend": "trend", "inv-report": "inv-reports", "variant-data": "variant", "day-trend-reports": "day-trend-reports",
    "stk-plan-mrst-gap-c1": "stmj-explorer", "stk-plan-mrst-gap-c2": "stmj-explorer", "stk-plan-mrst-gap-c3": "stmj-explorer", "stk-plan-mrst-gap-c4": "stmj-explorer", "stk-plan-mrst-gap-c5": "stmj-explorer", "stk-plan-mrst-gap-c6": "stmj-explorer", "stk-plan-mrst-gap-c7": "stmj-explorer", "stk-plan-mrst-gap-c8": "stmj-explorer", "stk-plan-mrst-gap-c11": "stmj-explorer", "stk-plan-mrst-gap-c12": "stmj-explorer", "stk-plan-mrst-gap-c21": "stmj-explorer", "stk-plan-mrst-gap-c22": "stmj-explorer", "stk-plan-dc": "stmj-explorer", "ppt-report": "stmj-explorer", "plng-nat-model": "stmj-explorer", "plng-st-bom": "stmj-explorer", "plng-st-bom-summary": "stmj-explorer", "plng-co-bom-summary": "stmj-explorer", "pln-prj-tracker": "stmj-explorer", "vgrt-report": "stmj-explorer", "grt-report": "stmj-explorer", "stk-plan-mrst-gap-fix": "stmj-explorer", "stk-plan-mrst-gap-qty": "stmj-explorer", "stk-plan-mrst-gap-contb": "stmj-explorer", "stk-plan-mrst-gap-c9": "stmj-explorer", "stk-plan-mrst-gap-c10": "stmj-explorer", "stk-plan-mrst-gap-c13": "stmj-explorer", "stk-plan-mrst-gap-c14": "stmj-explorer", "stk-plan-mrst-gap-dfixmdl": "stmj-explorer", "stk-plan-mrst-gap-dfixmdlpct": "stmj-explorer", "stk-plan-mrst-gap-dfixl7d": "stmj-explorer", "stk-plan-mrst-gap-dfixl7dpct": "stmj-explorer", "stk-plan-mrst-gap-dfixinst": "stmj-explorer", "stk-plan-mrst-gap-dqtymdl": "stmj-explorer", "stk-plan-mrst-gap-dqtyauto": "stmj-explorer", "stk-plan-mrst-gap-dqtylysp": "stmj-explorer", "stk-plan-mrdc-gap-gnd": "stmj-explorer", "stk-plan-mrdc-gap-qty": "stmj-explorer", "stk-plan-mrdc-gap-fill": "stmj-explorer", "inv-vert-explorer": "stmj-explorer", "inv-grid-explorer": "stmj-explorer", "st-art-explorer": "stmj-explorer", "day-trend-explorer": "stmj-explorer", "tna-rtng-explorer": "stmj-explorer", "tna-grc-explorer": "stmj-explorer", "tna-grc-dsbd": "stmj-explorer", "srm-grc-tracker": "stmj-explorer", "tna-po-deletion": "stmj-explorer", "audit-scrap-sale": "stmj-explorer", "hr-retail": "stmj-explorer", "hr-gap": "stmj-explorer", "hr-manpower-plan": "stmj-explorer", "hr-gender-ratio": "stmj-explorer", "fbcj-entry-gap": "stmj-explorer", "gnd-gap": "stmj-explorer", "space-sale-gap": "stmj-explorer", "hr-smasm-gap": "stmj-explorer", "hr-bgv-gap": "stmj-explorer", "hr-local-bgv": "stmj-explorer", "inv-stk-summary": "stmj-explorer", "hr-salary-gap": "stmj-explorer", "hr-recruit": "stmj-explorer", "audit-scrap-summary": "stmj-explorer", "hr-attrition-gap": "stmj-explorer", "hr-seat-gap": "stmj-explorer", "vnd-mj-cap": "stmj-explorer", "bd-routing": "stmj-explorer", "bd-gap": "stmj-explorer", "asn-report": "stmj-explorer", "pp-report": "stmj-explorer", "vendor-perf": "stmj-explorer", "tna-gap-explorer": "stmj-explorer", "po-var-explorer": "stmj-explorer", "alc-explorer": "stmj-explorer", "pln-explorer": "stmj-explorer", "stk-plan-explorer": "stmj-explorer", "dfs-explorer": "stmj-explorer", "sf-explorer": "stmj-explorer", "stmj-gap": "stmj-explorer", "display-gap": "stmj-explorer", "sales-gap": "stmj-explorer", "dc-mj": "stmj-explorer", "dc-gen": "stmj-explorer" };   // 23-Nov-2026: + DC reports   // 19-Nov-2026: ST-MJ Gap is an explorer

  // ── shell ──────────────────────────────────────────────────────────────────────────────────────
  // RESPONSIVE (12-Nov-2026): html.mis-phone (up to 640 px wide) / html.mis-tablet (641-1024 px) / neither = desktop;
  // mis.css and the pages key their phone / tablet layouts on these, kept up to date on resize and rotation
  function devClass() {
    var w = window.innerWidth, h = document.documentElement;
    h.classList.toggle("mis-phone", w <= 640); h.classList.toggle("mis-tablet", w > 640 && w <= 1024);
  }
  devClass(); window.addEventListener("resize", devClass); window.addEventListener("orientationchange", devClass);
  MIS.isPhone = function () { return document.documentElement.classList.contains("mis-phone"); };
  var S = {};
  function buildShell() {
    var app = el("div", { "class": "app" + (localStorageGet("mis.side") === "collapsed" ? " collapsed" : "") });
    var side = el("nav", { "class": "side", "aria-label": "MIS" });
    // 6-Nov-2026: « hides the whole menu (the page gets the full width); ☰ in the header brings it back - remembered
    var hideBtn = el("button", { type: "button", "class": "side-hide", title: "Hide the menu (☰ in the header brings it back)", "aria-label": "Hide the menu", text: "«" });
    side.appendChild(el("div", { "class": "side-top" }, [el("a", { "class": "side-brand", href: "/" }, [el("i", { "aria-hidden": "true" }), el("span", {}, ["V2Pulse", el("small", { text: "MIS workspace" })])]), hideBtn]));
    var search = el("input", { type: "search", placeholder: "Find a page or report…", "aria-label": "Find a page" });
    side.appendChild(el("div", { "class": "side-search" }, search));
    var navBox = el("div"); side.appendChild(navBox);
    side.appendChild(el("div", { "class": "side-foot" }, [el("a", { href: "/" }, [MIS.icon("home", 15), el("span", { "class": "t", text: " Back to V2Pulse" })])]));
    var main = el("div", { "class": "main" });
    var tilesBox = el("div", { "class": "tiles hidden", "aria-live": "polite" });
    var titleH = el("h1"), sub = el("div", { "class": "sub" }), actions = el("div", { "class": "mast-actions" }), crumbs = el("div", { "class": "crumbs" });
    var toggle = el("button", { type: "button", "class": "icon-btn", "aria-label": "Collapse or expand the menu" }, [MIS.icon("menu", 18)]);
    function setSide(hidden) {
      app.classList.toggle("collapsed", hidden); localStorageSet("mis.side", hidden ? "collapsed" : "");
      toggle.title = hidden ? "Show the menu" : "Hide the menu";
      window.dispatchEvent(new Event("resize"));   // pages that size themselves to the window (the explorers' grid) re-fit
    }
    toggle.title = app.classList.contains("collapsed") ? "Show the menu" : "Hide the menu";
    toggle.addEventListener("click", function () {
      if (window.innerWidth <= 900) { app.classList.toggle("menu-open"); return; }
      setSide(!app.classList.contains("collapsed"));
    });
    hideBtn.addEventListener("click", function () { if (window.innerWidth <= 900) { app.classList.remove("menu-open"); return; } setSide(true); });
    // 20-Nov-2026 (user: "in every page remove this to get more space"): ONE slim bar - menu, breadcrumb (the page's name
    // is its last crumb, its description the crumb's tooltip) and the page's buttons on the right; no big title / text
    // 20-Nov-2026 (user: "remove it from every page - keep only the three icons Refresh, Rebuild, Excel"): the bar holds the
    // menu button and the page's own buttons, nothing else - no breadcrumb, no title, no KPI tiles (the pages still set
    // them; they are simply not on the page). The page name stays in the browser tab and the menu.
    var mast = el("header", { "class": "mast slim" }, el("div", { "class": "mast-in" }, [el("div", { "class": "mast-top" }, [toggle, el("span", { "class": "spacer" }), actions])]));
    var content = el("main", { "class": "content", id: "content" });
    main.appendChild(mast); main.appendChild(content);
    // phone / tablet: the menu slides over the page with a dimmed backdrop - a tap on it closes the menu
    var sideBg = el("div", { "class": "side-bg", "aria-hidden": "true" });
    sideBg.addEventListener("click", function () { app.classList.remove("menu-open"); });
    app.appendChild(side); app.appendChild(sideBg); app.appendChild(main);
    document.body.appendChild(app);
    S = { app: app, nav: navBox, search: search, title: titleH, sub: sub, actions: actions, tiles: tilesBox, crumbs: crumbs, content: content };
    search.addEventListener("input", function () { drawNav(); });
    // In-workspace links (data-nav, or any /mis link) switch page without a reload.
    document.addEventListener("click", function (e) {
      var a = e.target.closest ? e.target.closest("a[href]") : null;
      if (!a || a.target === "_blank" || e.ctrlKey || e.metaKey || e.shiftKey || e.button !== 0) return;
      var u = new URL(a.href, location.href);
      if (u.origin !== location.origin || !/^\/mis(\/|$)/.test(u.pathname) || /^\/mis\/static\//.test(u.pathname)) return;
      e.preventDefault(); MIS.go(u.pathname + u.search);
    });
    window.addEventListener("popstate", function () { render(); });
  }
  function localStorageGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function localStorageSet(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } }
  MIS.store = { get: function (k, d) { var v = localStorageGet("mis." + k); try { return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
                set: function (k, v) { localStorageSet("mis." + k, JSON.stringify(v)); } };

  function drawNav() {
    MIS.clear(S.nav); var s = S.search.value.trim().toLowerCase(), cur = MIS.current && MIS.current.tab, groups = {};
    MIS.TABS.forEach(function (t) { if (MIS.VISIBLE.indexOf(t.id) >= 0) (groups[t.g] = groups[t.g] || []).push(t); });
    Object.keys(groups).forEach(function (g) {
      if (g !== "Library" && MIS.me && MIS.me.can.menu === false) return;   // 30-Dec-2026: given some folders of CENTRAL-REPORTS only
      var items = groups[g].filter(function (t) { return !s || t.label.toLowerCase().indexOf(s) >= 0; });
      var subs = [];
      var invSubs = [];
      if (g === "Reports" && MIS.sidebarReports) subs = MIS.sidebarReports.filter(function (r) { return !s || r.name.toLowerCase().indexOf(s) >= 0; });
      if (g === "Reports" && MIS.sidebarInvReports) invSubs = MIS.sidebarInvReports.filter(function (r) { return !s || r.name.toLowerCase().indexOf(s) >= 0; });
      var tnaSubs = groups[g].some(function (t) { return t.id === "tna"; }) && MIS.sidebarTnaReports ? MIS.sidebarTnaReports.filter(function (r) { return !s || r.name.toLowerCase().indexOf(s) >= 0; }) : [];
      if (tnaSubs.length && !items.some(function (t) { return t.id === "tna"; })) items = items.concat(groups[g].filter(function (t) { return t.id === "tna"; }));
      if (!items.length && !subs.length && !invSubs.length) return;
      var box = el("div", { "class": "side-group" }, [el("h4", { text: g })]);
      items.forEach(function (t) {
        if (t.perm === "dumps" && MIS.me && !MIS.me.can.dumps) return;
        if (t.perm === "lib_access" && !(MIS.me && MIS.me.can.lib_access)) return;
        if (t.perm === "admin" && !(MIS.me && MIS.me.can.admin)) return;
        // 14-Dec-2026: a ?rpt= tab that matches the URL is the one lit (not also its page's own tab: Day Wise RXL Summary / (DT))
        var rptOf = function (p) { var i = p.indexOf("?"); return i > 0 ? p.slice(0, i) + "|" + (new URLSearchParams(p.slice(i)).get("rpt") || "") : null; };
        var here = location.pathname + "|" + (MIS.qs("rpt") || ""), qTab = MIS.TABS.some(function (x) { return rptOf(x.path) === here; });
        var on = qTab ? rptOf(t.path) === here : t.id === cur;   // 03-Dec-2026: tabs that are a ?rpt= link
        box.appendChild(el("a", { "class": "item" + (on ? " on" : ""), href: t.path, title: t.label, "aria-current": on ? "page" : null },
          [MIS.icon(t.icon), el("span", { text: t.label }), t.wave ? el("span", { "class": "soon", text: "soon" }) : null]));
        if (t.id === "reports" && subs.length) subs.slice(0, 40).forEach(function (r) {
          box.appendChild(el("a", { "class": "item sub" + (MIS.current && MIS.current.slug === r.slug && MIS.current.id === "report" ? " on" : ""), href: "/mis/r/" + encodeURIComponent(r.slug), title: r.name }, [el("span", { text: r.name })]));
        });
        if (t.id === "tna" && tnaSubs.length) tnaSubs.slice(0, 40).forEach(function (r) {
          box.appendChild(el("a", { "class": "item sub" + (MIS.current && MIS.current.slug === r.slug && MIS.current.id === "tna" ? " on" : ""), href: "/mis/tna/r/" + encodeURIComponent(r.slug), title: r.name }, [el("span", { text: r.name })]));
        });
        if (t.id === "inv-reports" && invSubs.length) invSubs.slice(0, 40).forEach(function (r) {
          box.appendChild(el("a", { "class": "item sub" + (MIS.current && MIS.current.slug === r.slug && MIS.current.id === "inv-report" ? " on" : ""), href: "/mis/inv-reports/r/" + encodeURIComponent(r.slug), title: r.name }, [el("span", { text: r.name })]));
        });
      });
      S.nav.appendChild(box);
    });
  }

  // Page context handed to a page module.
  MIS.setHeader = function (o) {
    o = o || {};
    if (o.title !== undefined) { S.title.textContent = o.title; document.title = o.title + " · MIS · V2Pulse"; }
    if (o.sub !== undefined) S.sub.textContent = o.sub || "";
    if (o.sub !== undefined || o.crumbs !== undefined) { var lastC = S.crumbs.lastElementChild; if (lastC) lastC.title = S.sub.textContent || ""; }
    if (o.actions !== undefined) {
      MIS.clear(S.actions);
      var em = MIS.current && MIS.current.embed;
      if (em) {   // VIEW IN PLACE: the way back to the page this report is shown in
        var bk = el("button", { type: "button", "class": "btn", title: "Back to " + em.hostLabel }, [el("span", { text: "‹ " + em.hostLabel })]);
        bk.addEventListener("click", function () { MIS.unembed(); });
        S.actions.appendChild(bk);
      }
      (o.actions || []).forEach(function (a) { if (a) S.actions.appendChild(a); });
    }
    if (o.tiles !== undefined) MIS.tiles(S.tiles, o.tiles);
    if (o.crumbs !== undefined) {
      var em2 = MIS.current && MIS.current.embed;
      MIS.clear(S.crumbs); var parts = [{ label: "V2Pulse", href: "/" }, { label: "MIS", href: MIS.HOME }].concat(em2 ? [{ label: em2.hostLabel, href: location.pathname }] : []).concat(o.crumbs || []);
      parts.forEach(function (p, i) { if (i) S.crumbs.appendChild(el("span", { "class": "sep", text: "/" }));
        S.crumbs.appendChild(p.href && i < parts.length - 1 ? el("a", { href: p.href, text: p.label }) : el("span", { text: p.label })); });
      var lc = S.crumbs.lastElementChild; if (lc) { lc.className = "cur"; lc.title = S.sub.textContent || ""; }
    }
  };
  // VIEW IN PLACE (12-Nov-2026, user: "view the report in the store article report - not a new tab, not a new route"):
  // another page's report is shown inside the current page; the address stays, the sidebar stays on the host page.
  // Kept per tab (sessionStorage) so a reload keeps it; the ‹ host button or any menu link goes back.
  function embedKey(path) { return "mis.embed:" + (path || location.pathname); }
  function readEmbed() { try { var v = sessionStorage.getItem(embedKey()); return v ? JSON.parse(v) : null; } catch (e) { return null; } }
  // tabs / ti (28-Dec-2026, CENTRAL-REPORTS presets with tabs): [{id, label, title, tip, qs, missing}] and the one in view -
  // a row of tabs above the report, each opening its own report in place
  MIS.presetTab = function (t, ro, deny, item) {   // a preset {api, owner, name, page, label, report} as a tab of MIS.embed
    var u = new URL(t.page || "/", location.origin), qs = {};
    u.searchParams.forEach(function (v, k) { qs[k] = v; });
    qs.preset = "@" + t.owner + ":" + t.name; if (ro) qs.ro = "1"; if (deny) qs.deny = deny; if (item) qs.li = item;   // 30-Dec-2026: deny = the rights not given here (mis_lib_access), li = the filed preset they come from
    return { k: t.api + "|" + t.owner + "|" + t.name, id: u.pathname.replace(/^\/mis\//, ""), label: t.label, title: t.name + " · " + t.report, qs: qs, sub: !!t.sub,
      missing: !!t.missing || !t.page, tip: t.name + " · " + t.report + (t.missing ? " · no longer saved" : "") };
  };
  // edit: {id, name} of the filed preset when the viewer owns its folder - the bar then has Add tab / Add sub tab / Edit tabs
  MIS.embed = function (id, label, qs, tabs, ti, edit) {
    MIS._embedOnce = { id: id, label: label || id, qs: qs && typeof qs === "object" ? Object.assign({}, qs) : null, tabs: tabs || null, ti: ti || 0, edit: edit || null };
    try { sessionStorage.setItem(embedKey(), JSON.stringify(MIS._embedOnce)); } catch (e) { /* private mode: shown this once */ }
    render(); window.scrollTo(0, 0);
  };
  // ANY NUMBER OF TABS (28-Dec-2026, Nikhil: "do not set limit, just adjust the UI responsive"): each row stays one line at
  // any width. When its tabs do not fit, it scrolls (arrows, wheel, swipe) and a list of all of them shows at its end
  var tabsAt = {};   // where each row was scrolled to: kept when the bar is drawn again
  function tabRow(cls, label, btns, tools) {
    var sc = el("div", { "class": "scr", role: "tablist", "aria-label": label }, btns);
    function arrow(ch, d, tip) {
      var b = el("button", { type: "button", "class": "ar", title: tip, "aria-label": tip, text: ch });
      b.addEventListener("click", function () { sc.scrollBy({ left: d * sc.clientWidth * 0.8, behavior: "smooth" }); }); return b;
    }
    var L = arrow("‹", -1, "Earlier " + label.toLowerCase()), R = arrow("›", 1, "More " + label.toLowerCase());
    var all = el("select", { "class": "all", title: "Go to a tab", "aria-label": "All " + label.toLowerCase() }, [el("option", { value: "", text: "All " + btns.length })].concat(btns.map(function (b, i) {
      return el("option", { value: String(i), text: (b.classList.contains("on") ? "✓ " : "") + b.textContent });
    })));
    all.addEventListener("change", function () { var b = btns[all.value]; all.value = ""; if (b) b.click(); });
    var r = el("div", { "class": "tr " + cls }, [L, sc, R, all, tools || null]);
    function mark() {
      r.classList.toggle("over", sc.scrollWidth > r.clientWidth - (tools && window.innerWidth > 760 ? tools.offsetWidth + 6 : 0) + 1 || sc.scrollWidth > sc.clientWidth + 1);
      L.disabled = sc.scrollLeft < 2; R.disabled = sc.scrollLeft + sc.clientWidth > sc.scrollWidth - 2;
    }
    function show() {   // the tab in view is never scrolled out of sight
      var on = sc.querySelector(".on"); if (!on) return;
      var a = on.getBoundingClientRect(), b = sc.getBoundingClientRect();
      if (a.left < b.left || a.right > b.right) sc.scrollLeft += a.left - b.left - (b.width - a.width) / 2;
    }
    sc.addEventListener("scroll", function () { tabsAt[label] = sc.scrollLeft; mark(); });
    sc.addEventListener("wheel", function (ev) {
      if (!r.classList.contains("over") || Math.abs(ev.deltaX) > Math.abs(ev.deltaY)) return;
      ev.preventDefault(); sc.scrollLeft += ev.deltaY;
    }, { passive: false });
    r.fit = function () {
      var at = tabsAt[label] || 0; mark(); sc.scrollLeft = at; show(); mark();
      if (window.ResizeObserver) new ResizeObserver(function () { if (r.isConnected) { mark(); show(); } }).observe(r);
    };
    return r;
  }
  function drawEmbedTabs() {
    var old = document.querySelector(".emb-tabs"); if (old) old.remove();
    var e = MIS.current && MIS.current.embed, tabs = (e && e.tabs) || [];
    if (tabs.length < 2 && !(e && e.edit && tabs.length)) return;
    // main tabs in one row; the sub tabs (t.sub: under the main tab before them) of the main tab in view in a second row
    var g = MIS.tabGroups(tabs), cur = g.filter(function (x) { return x.indexOf(e.ti) >= 0; })[0] || g[0];
    function btn(i, on) {
      var t = tabs[i], b = el("button", { type: "button", role: "tab", "class": (on ? "on" : "") + (t.missing ? " miss" : ""), "aria-selected": String(on), title: t.tip || t.label, text: t.label });
      b.addEventListener("click", function () {
        if (t.missing) { MIS.toast("This preset is no longer saved - its owner may have renamed or deleted it.", "bad"); return; }
        if (i !== e.ti) MIS.embed(t.id, t.title, t.qs, tabs, i, e.edit);
      });
      return b;
    }
    var tools = !e.edit ? null : el("span", { "class": "tools" }, [["plus", "Add tab", "tab", "Show another preset as a tab here"], ["plus", "Add sub tab", "sub", "Show another preset under the tab in view"], ["edit", "Edit tabs", "", "Rename, reorder or remove tabs"]].map(function (x) {
      var b = el("button", { type: "button", title: x[3] }, [MIS.icon(x[0], 13), el("span", { text: x[1] })]);
      b.addEventListener("click", function () {
        loadModule("preset-library").then(function () { MIS.editItemTabs(e.edit.id, e.edit.name, function () { MIS.reloadEmbedTabs(); }, { add: x[2], at: cur[0] }); }, function (er) { MIS.toast(er.message, "bad"); });
      });
      return b;
    }));
    var row = el("div", { "class": "emb-tabs" }, [
      g.length > 1 || tools ? tabRow("", "Tabs", g.map(function (x) { return btn(x[0], x === cur); }), tools) : null,
      cur.length > 1 ? tabRow("sub", "Sub tabs", cur.map(function (i) { return btn(i, i === e.ti); })) : null]);
    S.content.parentNode.insertBefore(row, S.content);
    Array.prototype.forEach.call(row.children, function (r) { r.fit(); });
  }
  // the tabs were changed while a report is open: the bar follows, the report itself stays as it is. show: the tab now in
  // view (its key) - a view just saved as a new tab
  MIS.reloadEmbedTabs = function (show) {
    var e = MIS.current && MIS.current.embed; if (!e || !e.edit) return Promise.resolve();
    return MIS.get("/api/v1/mis/preset-lib/items/" + e.edit.id + "/tabs").then(function (r) {
      if (!MIS.current || MIS.current.embed !== e) return;
      var key = show || (e.tabs[e.ti] || {}).k, tabs = r.tabs.map(function (t) { return MIS.presetTab(t, e.qs && e.qs.ro === "1", e.qs && e.qs.deny, e.qs && e.qs.li); }), ti = tabs.findIndex(function (t) { return t.k === key; });
      if (ti < 0) { MIS.embed(tabs[0].id, tabs[0].title, tabs[0].qs, tabs, 0, e.edit); return; }   // the tab in view was taken out
      e.tabs = tabs; e.ti = ti;
      [MIS._embedOnce, readEmbed()].forEach(function (o, i) {
        if (!o) return; o.tabs = tabs; o.ti = ti;
        if (i) try { sessionStorage.setItem(embedKey(), JSON.stringify(o)); } catch (x) { /* private mode */ }
      });
      drawEmbedTabs(); window.dispatchEvent(new Event("resize"));   // the grid fits the height left
    });
  };
  // RIGHTS AFTER A PAGE RELOAD (30-Dec-2026): a report kept open in place gets the rights of now, not those it was opened with
  // (the server refuses in any case; this keeps the buttons right). Hidden or taken out meanwhile: back to the folders.
  MIS.LOCK = ["lay.columns", "lay.size", "lay.group", "des.heading", "des.format", "des.formula", "des.template", "save.own", "save.all"];
  function recheckEmbed() {
    var e = MIS.current && MIS.current.embed, li = e && e.qs && e.qs.li; if (!li) return;
    MIS.get("/api/v1/mis/preset-lib/items/" + li + "/tabs").then(function (r) {
      if (!MIS.current || MIS.current.embed !== e || !r.deny) return;
      var deny = r.deny.join(","), ro = MIS.LOCK.every(function (k) { return r.deny.indexOf(k) >= 0; }), edit = r.can_edit ? { id: li, name: r.title } : null;
      if ((e.qs.deny || "") === deny && !!e.edit === !!edit) return;
      var tabs = (e.tabs || []).map(function (t) { var q = Object.assign({}, t.qs, { deny: deny }); if (ro) q.ro = "1"; else delete q.ro; if (!deny) delete q.deny; return Object.assign({}, t, { qs: q }); });
      var qs = Object.assign({}, e.qs, { deny: deny }); if (ro) qs.ro = "1"; else delete qs.ro; if (!deny) delete qs.deny;
      MIS.embed(e.id, e.label, qs, tabs, e.ti, edit);
    }, function (x) { if (x && (x.status === 403 || x.status === 404) && MIS.current && MIS.current.embed === e) { MIS.toast(x.message, "bad"); MIS.unembed(); } });
  }
  MIS.tabGroups = function (tabs) {   // [[main, sub, sub], [main] ...] as positions in the list
    var g = []; tabs.forEach(function (t, i) { if (t.sub && g.length) g[g.length - 1].push(i); else g.push([i]); }); return g;
  };
  // a one-time query value (?preset=) is used once: dropped from the in-place view (or the address) after it is read
  MIS.qsDrop = function (k) {
    var e = MIS.current && MIS.current.embed;
    if (e && e.qs) {
      delete e.qs[k];
      if (MIS._embedOnce && MIS._embedOnce.qs) delete MIS._embedOnce.qs[k];
      var sv = readEmbed(); if (sv && sv.qs) { delete sv.qs[k]; try { sessionStorage.setItem(embedKey(), JSON.stringify(sv)); } catch (x) { /* ignore */ } }
      return;
    }
    try { var u = new URL(location.href); u.searchParams.delete(k); history.replaceState(history.state, "", u.pathname + u.search + u.hash); } catch (x) { /* old browser */ }
  };
  MIS.unembed = function () { try { sessionStorage.removeItem(embedKey()); } catch (e) { /* ignore */ } MIS._embedOnce = null; render(); window.scrollTo(0, 0); };
  MIS.go = function (url, replace) {
    // a menu / link to a page (not a page reloading itself) leaves any report viewed in place
    if (!replace) { try { sessionStorage.removeItem(embedKey(String(url).split("?")[0])); } catch (e) { /* ignore */ } MIS._embedOnce = null; }
    // KEEP PLACE (12-Nov-2026, user: "on submit / save / update / any action button the page refreshes or scrolls up"):
    // a page re-drawing itself after an action (same address, replace) keeps the window's and the grids' scroll
    var same = replace && String(url).split("?")[0] === location.pathname, keep = same ? snapScroll() : null;
    history[replace ? "replaceState" : "pushState"]({}, "", url); render();
    if (keep) holdScroll(keep); else window.scrollTo(0, 0);
  };
  function scrollKey(n) { return n.tagName + "." + String(n.className || "").replace(/\s+/g, "."); }
  function snapScroll() {
    var inner = [], seen = {};
    Array.prototype.forEach.call(S.content.querySelectorAll("*"), function (n) {
      var k = scrollKey(n); seen[k] = (seen[k] || 0) + 1;
      if (n.scrollTop > 0 || n.scrollLeft > 0) inner.push({ k: k, i: seen[k] - 1, top: n.scrollTop, left: n.scrollLeft });
    });
    return { x: window.scrollX, y: window.scrollY, h: S.content.offsetHeight, inner: inner };
  }
  var holdSeq = 0;
  function holdScroll(keep) {
    var my = ++holdSeq, t0 = Date.now(), stop = false;
    S.content.style.minHeight = keep.h + "px";   // the page stays as tall while it re-draws - the window does not jump to the top
    window.scrollTo(keep.x, keep.y);
    function quit() { stop = true; }
    var evs = ["wheel", "touchstart", "keydown", "mousedown"];
    evs.forEach(function (e) { window.addEventListener(e, quit, { passive: true, once: true }); });
    function find(it) {
      var hit = null, c = 0;
      Array.prototype.some.call(S.content.querySelectorAll(it.k.split(".")[0]), function (n) { if (scrollKey(n) !== it.k) return false; if (c++ === it.i) { hit = n; return true; } return false; });
      return hit;
    }
    (function tick() {
      if (my !== holdSeq) return;
      var late = Date.now() - t0 > 12000, left = keep.inner.filter(function (it) {
        if (it.done) return false;
        var n = find(it); if (!n) return true;
        var fitsY = n.scrollHeight - n.clientHeight >= it.top - 1, fitsX = n.scrollWidth - n.clientWidth >= it.left - 1;
        if (fitsY || late) n.scrollTop = it.top;
        if (fitsX || late) n.scrollLeft = it.left;
        if (fitsY && fitsX) { it.done = true; return false; }
        return true;
      });
      if (!stop && Math.abs(window.scrollY - keep.y) > 2 && document.documentElement.scrollHeight - window.innerHeight >= keep.y - 1) window.scrollTo(keep.x, keep.y);
      if ((left.length && !late) || (!stop && Date.now() - t0 < 1500)) { setTimeout(tick, 120); return; }
      S.content.style.minHeight = "";
      evs.forEach(function (e) { window.removeEventListener(e, quit); });
    })();
  }
  // NEW VERSION, OPEN TABS (20-Nov-2026, user saw old screens in tabs left open): a tab that stays open keeps running the
  // version it loaded. Every minute (and when the tab comes back to the front) the page's own HTML is re-read (no-cache);
  // when it names a newer core.js the tab reloads itself - the view settings are kept per user, so nothing is lost.
  (function () {
    var mine = ((document.querySelector('script[src*="/mis/static/core.js"]') || {}).src || "").replace(/^.*[?&]v=/, "");
    if (!mine || !window.fetch) return;
    var busy = false;
    function check() {
      if (busy || document.visibilityState !== "visible") return;
      var a = document.activeElement;
      if (a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && a.type !== "button") return;   // not while typing
      if (document.querySelector(".modal-bg")) return;   // not while a dialog is open
      busy = true;
      fetch(location.pathname + location.search, { cache: "no-store", credentials: "same-origin" }).then(function (r) { return r.ok ? r.text() : ""; })
        .then(function (t) { busy = false; var m = t.match(/\/mis\/static\/core\.js\?v=([\w.-]+)/); if (m && m[1] !== mine) location.reload(); }, function () { busy = false; });
    }
    setInterval(check, 60000);
    document.addEventListener("visibilitychange", check);
  })();
  var PAGES_V = "20261217adplive2-stmjtr1-dcmjtr1-contst1pgap3-asns3-oppr1-cname1-hidall1-natsz1-stsz1-pp1-pprcv3-ppappr2-ovag2-sfx1-mvtg1-insp1-ppnd1-pprej1-ppdisp1-pplay1-asnap2-asnav1-asnoh1-asnrj1-plnaf1-prgrd1-mvmain1-frzr1-tpl3-subp2-rfqc1-qcdn1-git1-ggrc1-tgdel2-pocr1-fabo1-fabr1-nomac1-pprej2-pptr2-plmgap1-vgrt1-hvtr1-vgrt3-cut1-stch1-prnt1-embr1-vadd1-fin1-barc1-dext1-dovr1-ovag3-mrstc2-cfx2-noco2-hier1-glim3-tplsrch2-pdims1-rolnk1-vmeet3-clrpic8-cohv1-mrdc9-samp1-plngnm1-fastcp4-nonote1-cltabs4-grcxl1-bdmst1-plngbom1-acnw1-eqgap1-fmm1b-fbcjp1-dptabC-bdm22-zero1-vndmj2-ckdg1-arspick3-gaplk2-opprotb1-libacc3-plnprj4-mthpick1";
  MIS.page = function (id, def) { MIS.pages[id] = def; };

  function loadModule(id) {
    var file = MODULE[id] || id;
    if (MIS.pages[id]) return Promise.resolve(MIS.pages[id]);
    if (MIS.cache["mod:" + file]) return MIS.cache["mod:" + file].then(function () { return MIS.pages[id]; });
    MIS.cache["mod:" + file] = new Promise(function (res, rej) {
      // 18-Nov-2026: the page scripts' version - was always "1", so browsers kept old copies after an update; change
      // PAGES_V with every page-script deploy (core.js itself is versioned in index.html)
      var s = el("script", { src: "/mis/static/pages/" + file + ".js?v=" + (window.MIS_VERSION || PAGES_V) });
      s.onload = res; s.onerror = function () { rej(new Error("This page could not be loaded.")); }; document.head.appendChild(s);
    });
    return MIS.cache["mod:" + file].then(function () { return MIS.pages[id]; });
  }

  var renderSeq = 0, leaveFns = [];
  function render() {
    leaveFns.splice(0).forEach(function (fn) { try { fn(); } catch (e) { /* ignore */ } });
    // 10-Dec-2026 (user: "i need the excel layout" like the allocation reports): CENTRAL SCM SUMMARY opens the Excel-layout
    // explorer (same data, REGULAR + GRT); ?old=1 keeps the old sheet page
    if (location.pathname === "/mis/scm-summary" && !/[?&]old=1(&|$)/.test(location.search)) {
      location.replace("/mis/alc-explorer?rpt=scm-central-summary-all" + (/[?&]embed=1(&|$)/.test(location.search) ? "&embed=1" : ""));
      return;
    }
    var seq = ++renderSeq, r = MIS.route(location.pathname);
    if (r.id === "home") { history.replaceState({}, "", MIS.HOME); r = MIS.route(MIS.HOME); }
    MIS.current = r; MIS.closePop(); drawNav();
    if (S.app.classList.contains("menu-open")) S.app.classList.remove("menu-open");
    var tab = MIS.TABS.filter(function (t) { return t.id === r.tab; })[0];
    MIS.setHeader({ title: tab ? tab.label : "MIS", sub: "", actions: [], tiles: [], crumbs: tab ? [{ label: tab.label, href: tab.path }] : [] });
    // 03-Dec-2026 (user: DC Generic "TBL stores" popup showed DC Generic instead of the ST-ARTICLE preset): a report opened
    // in a FRAME (?embed=1) or by a DC count popup token (?hvt=) is exactly the page its address names - sessionStorage is
    // shared with the host tab, so a report the tab views in place (DC Generic inside ST-ARTICLE) must not take over the frame
    var direct = /[?&](embed=1|hvt=)/.test(location.search);
    var reloaded = !MIS._embedOnce, emb = direct ? null : (readEmbed() || MIS._embedOnce);
    if (emb && r.id === "preset-library" && emb.edit === undefined) { emb = null; try { sessionStorage.removeItem(embedKey()); } catch (e) { /* ignore */ } }   // kept from before the tabs bar: back to the folder
    if (emb && emb.id && emb.id !== r.id && MIS.TABS.some(function (t) { return t.id === emb.id; })) {
      r = { id: emb.id, tab: r.tab, embed: { id: emb.id, label: emb.label, hostLabel: tab ? tab.label : "Back", qs: emb.qs || null, tabs: emb.tabs || null, ti: emb.ti || 0, edit: emb.edit || null } };
      MIS.current = r;
    } else MIS._embedOnce = null;
    MIS.clear(S.content); drawEmbedTabs(); if (reloaded) recheckEmbed();
    if (MIS.current.id === "not-found") { S.content.appendChild(el("div", { "class": "notice bad", text: "There is no such MIS page." })); return; }
    if (tab && tab.wave) {
      S.content.appendChild(el("div", { "class": "card" }, el("div", { "class": "card-b stack" }, [el("h2", { style: "margin:0", text: tab.label + " is on its way" }),
        el("p", { "class": "muted", style: "margin:0", text: "This DFS tab is being brought into V2Pulse in wave " + tab.wave + ". Until then it is available in DFS." }),
        el("div", {}, el("a", { "class": "btn", href: "https://dfs.v2retail.net", target: "_blank", rel: "noopener", text: "Open DFS" }))])));
      return;
    }
    S.content.appendChild(el("div", { "class": "card" }, el("div", { "class": "card-b muted", html: '<span class="spin"></span> Loading…' })));
    loadModule(r.id).then(function (pg) {
      if (seq !== renderSeq) return;
      MIS.clear(S.content);
      if (!pg) throw new Error("This page is not available yet.");
      return pg.render({ main: S.content, route: r, me: MIS.me, alive: function () { return seq === renderSeq; },
                         onLeave: function (fn) { leaveFns.push(fn); } });
    }).catch(function (e) {
      if (seq !== renderSeq) return;
      MIS.clear(S.content).appendChild(el("div", { "class": "notice bad", text: e.message }));
    });
  }

  // Saved MIS reports with "show in sidebar", listed under Reports (as DFS does).
  MIS.refreshSidebarReports = function () {
    MIS.get("/api/v1/mis/saved/tna").then(function (r) {
      MIS.sidebarTnaReports = (r.reports || []).filter(function (x) { return x.showInSidebar !== false; }).sort(function (a, b) { return a.name.localeCompare(b.name); });
      drawNav();
    }, function () { MIS.sidebarTnaReports = []; });
    MIS.get("/api/v1/mis/inv-report/reports").then(function (r) {
      MIS.sidebarInvReports = (r.reports || []).filter(function (x) { return x.showInSidebar !== false; }).sort(function (a, b) { return a.name.localeCompare(b.name); });
      drawNav();
    }, function () { MIS.sidebarInvReports = []; });
    return MIS.get("/api/v1/mis/report/reports").then(function (r) {
      MIS.sidebarReports = (r.reports || []).filter(function (x) { return x.showInSidebar !== false; }).sort(function (a, b) { return a.name.localeCompare(b.name); });
      drawNav(); return r.reports || [];
    }, function () { MIS.sidebarReports = []; return []; });
  };

  function boot() {
    buildShell();
    MIS.get("/api/v1/mis/me").then(function (me) {
      MIS.me = me; render(); MIS.refreshSidebarReports();
    }, function (e) {
      MIS.setHeader({ title: "MIS", sub: "" });
      S.content.appendChild(el("div", { "class": "notice bad", text: e.status === 403 ? "You do not have access to the MIS pages. Ask your V2Pulse administrator for MIS access." : e.message }));
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
})();
