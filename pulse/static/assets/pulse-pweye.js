// SIGN-IN PAGE: an eye button in the password box shows / hides what is typed (30-Dec-2026, Nikhil: "eye button to view password").
// The sign-in form belongs to the built app (its source is lost), so the button is added next to the box when the form appears.
(function () {
  "use strict";
  var OPEN = '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>', SHUT = OPEN + '<path d="M4 20 20 4"/>';
  function add() {
    var pw = document.getElementById("pw");
    if (!pw || pw.type !== "password" || pw.dataset.eye || !pw.parentNode) return;
    pw.dataset.eye = "1";
    if (!document.getElementById("pweye-css")) {
      var st = document.createElement("style"); st.id = "pweye-css";
      st.textContent = "#pw::-ms-reveal,#pw::-ms-clear{display:none}#pw{padding-right:46px}.pweye{position:absolute;right:2px;bottom:0;width:44px;border:0;background:none;color:#5b6675;cursor:pointer;display:flex;align-items:center;justify-content:center;border-radius:8px}.pweye:focus-visible{outline:2px solid #2553d8;outline-offset:-3px}";
      document.head.appendChild(st);
    }
    var box = pw.parentNode, b = document.createElement("button"); box.style.position = "relative";
    b.type = "button"; b.className = "pweye"; b.style.height = pw.offsetHeight + "px";
    function draw() {
      var on = pw.type === "text"; b.title = on ? "Hide password" : "Show password";
      b.setAttribute("aria-label", b.title); b.setAttribute("aria-pressed", String(on));
      b.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (on ? SHUT : OPEN) + "</svg>";
    }
    b.addEventListener("click", function () { pw.type = pw.type === "password" ? "text" : "password"; draw(); pw.focus(); });
    if (pw.form) pw.form.addEventListener("submit", function () { pw.type = "password"; draw(); });   // never left readable on the screen
    draw(); box.appendChild(b);
  }
  new MutationObserver(add).observe(document.documentElement, { childList: true, subtree: true }); add();
})();
