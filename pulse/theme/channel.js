// V2Pulse sign-in channel (23-Nov-2026). Loaded first by every page (pulse/web.py _with_channel_script).
// The installed app (PWA / "open as window") and a normal browser tab share one cookie jar, so the server keeps a
// separate sign-in for each (pulse/auth/sessions.py) and needs to know which one every request comes from:
//   app     - the page runs in its own app window (display-mode standalone / minimal-ui / fullscreen /
//             window-controls-overlay, or iOS home-screen)
//   browser - anything else
// Same-origin fetch / XMLHttpRequest calls get an X-Pulse-Channel header. A frame or a pop-up takes its parent's
// channel. A short-lived hint cookie covers Microsoft sign-in, which returns by redirect and carries no header.
(function () {
  "use strict";
  if (window.__pulseCh) return;
  var ch = "browser";
  try {
    var modes = ["standalone", "minimal-ui", "fullscreen", "window-controls-overlay"];
    for (var i = 0; i < modes.length; i++) if (window.matchMedia("(display-mode: " + modes[i] + ")").matches) ch = "app";
    if (window.navigator.standalone === true) ch = "app";
  } catch (e) { /* old browser: browser */ }
  try { if (window.top !== window && window.top.__pulseCh) ch = window.top.__pulseCh; } catch (e) { /* other origin */ }
  try { if (window.opener && window.opener.__pulseCh) ch = window.opener.__pulseCh; } catch (e) { /* other origin */ }
  window.__pulseCh = ch;

  var HDR = "X-Pulse-Channel";
  function same(u) {
    try { return new URL(u, location.href).origin === location.origin; } catch (e) { return true; }
  }

  var of = window.fetch;
  if (of) {
    window.fetch = function (input, init) {
      try {
        var url = typeof input === "string" ? input : (input && input.url) || String(input);
        if (same(url)) {
          if (typeof Request !== "undefined" && input instanceof Request) {
            var rq = new Request(input, init);
            rq.headers.set(HDR, ch);
            return of.call(this, rq);
          }
          init = Object.assign({}, init || {});
          var h = new Headers(init.headers || {});
          h.set(HDR, ch);
          init.headers = h;
        }
      } catch (e) { /* send unchanged */ }
      return of.call(this, input, init);
    };
  }

  var X = window.XMLHttpRequest && window.XMLHttpRequest.prototype;
  if (X) {
    var oOpen = X.open, oSend = X.send;
    X.open = function (method, url) { this.__pulseSame = same(url); return oOpen.apply(this, arguments); };
    X.send = function () {
      try { if (this.__pulseSame) this.setRequestHeader(HDR, ch); } catch (e) { /* already sent */ }
      return oSend.apply(this, arguments);
    };
  }

  function hint() {
    try { document.cookie = "pulse_login_ch=" + ch + "; path=/; max-age=1800; samesite=lax"; } catch (e) { /* no cookies */ }
  }
  hint();
  window.addEventListener("focus", hint);
  document.addEventListener("visibilitychange", function () { if (!document.hidden) hint(); });
})();

// 02-Dec-2026 security (user: "dont allow to edit from front end where developer do by doing ctrl shift I"):
// block the developer-tools / view-source shortcuts and the right-click menu on V2Pulse pages. This only discourages
// casual editing: V2Pulse never trusts the page - every permission, owner and store scope is checked on the server, so
// a page changed in developer tools gets nothing extra. Right-click still works in text boxes, on links and on
// selected text (copy / open in new tab).
(function () {
  "use strict";
  if (window.__pulseNoDevtools) return;
  window.__pulseNoDevtools = true;
  function blocked(e) {
    var k = (e.key || "").toUpperCase(), c = e.ctrlKey || e.metaKey;
    if (k === "F12") return true;
    if (c && e.shiftKey && (k === "I" || k === "J" || k === "C" || k === "K")) return true;   // Chrome / Edge / Firefox tools
    if (e.metaKey && e.altKey && (k === "I" || k === "J" || k === "C" || k === "U")) return true; // macOS
    if (c && !e.shiftKey && !e.altKey && k === "U") return true;                                 // view source
    return false;
  }
  window.addEventListener("keydown", function (e) {
    if (blocked(e)) { e.preventDefault(); e.stopPropagation(); }
  }, true);
  window.addEventListener("contextmenu", function (e) {
    var t = e.target;
    try {
      if (t && t.closest && t.closest("input, textarea, select, a[href], [contenteditable=''], [contenteditable='true']")) return;
      var sel = window.getSelection && String(window.getSelection());
      if (sel) return;
    } catch (x) { /* fall through */ }
    e.preventDefault();
  }, true);
})();
