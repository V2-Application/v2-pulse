/* pulse-bmprpo.js - 15-Dec-2026 piyush (user: "hide the columns REV PR and TTL DEL PEN and give the + option to show them for all
   the month wise PR-PO month"). B&M DASHBOARD only (report 6297b3ba-...), every table of it (DIV and SUB-DIV tabs).

   The report definition marks REV PR and TTL DEL PEN of each "PR-PO <MON-YY>" block as hidden (V2Pulse's own column setting),
   so they start hidden. This adds a small "+" button to each PR-PO block heading: "+" shows that month's REV PR and TTL DEL PEN,
   "-" hides them again. It works through V2Pulse's own "Columns" menu (ticks / unticks those two boxes of that block), so the
   choice is remembered per user like any other column choice, and "Columns > Report default" puts every month back to hidden.
   Clicking the heading text still folds the block as before; only the button toggles the two columns.
   No server change (static file). Loaded from index.html: <script defer src="/assets/pulse-bmprpo.js?v=..."></script>.
   Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulseBmPrpo) return;
  window.__pulseBmPrpo = true;
  var RID = "6297b3ba";
  var BAND = /PR-PO\s+[A-Z]{3}-\d{2}/;          // "PR-PO DEC-26"
  var TOGGLED = ["REV PR", "TTL DEL PEN"];      // the two columns the button shows / hides
  var onPage = function () { return location.pathname.indexOf(RID) >= 0; };
  var up = function (s) { return String(s || "").replace(/\s+/g, " ").trim().toUpperCase(); };

  function css() {
    if (document.getElementById("bmprpo-css")) return;
    var s = document.createElement("style"); s.id = "bmprpo-css";
    s.textContent =
      "button.bmprpo-btn{display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;margin-left:6px;padding:0;" +
      "border:1px solid var(--border,#cfd6e4);border-radius:4px;background:var(--surface,#fff);color:inherit;font:700 13px/1 system-ui,sans-serif;" +
      "cursor:pointer;vertical-align:middle}" +
      "button.bmprpo-btn:hover{background:var(--surface-2,#eef2f8)}" +
      "button.bmprpo-btn[disabled]{opacity:.5;cursor:wait}";
    document.head.appendChild(s);
  }

  // the "Columns" button of the toolbar that belongs to this table (same search as pulse-bmppt.js uses for "Reset")
  function columnsButton(t) {
    var el = t;
    for (var i = 0; i < 8 && el; i++) {
      el = el.parentElement; if (!el) break;
      var btns = el.querySelectorAll("button");
      for (var j = 0; j < btns.length; j++) if (/^\s*Columns\b/i.test(btns[j].textContent || "") && !t.contains(btns[j])) return btns[j];
    }
    return null;
  }
  function dialogOf(btn) {
    var box = btn.parentElement;
    for (var i = 0; i < 4 && box; i++) {
      var d = box.querySelector('[role="dialog"][aria-label="Columns"]');
      if (d) return d;
      box = box.parentElement;
    }
    return document.querySelector('[role="dialog"][aria-label="Columns"]');
  }
  function waitFor(fn, ms) {
    return new Promise(function (ok) {
      var t0 = Date.now();
      (function loop() { var v = fn(); if (v || Date.now() - t0 > ms) return ok(v || null); setTimeout(loop, 30); })();
    });
  }

  // show (true) or hide (false) REV PR + TTL DEL PEN of one block, through the Columns menu
  function setBand(t, band, show) {
    var btn = columnsButton(t);
    if (!btn) return Promise.resolve("no Columns button");
    var wasOpen = !!dialogOf(btn);
    if (!wasOpen) btn.click();
    return waitFor(function () { return dialogOf(btn); }, 1500).then(function (dlg) {
      if (!dlg) return "Columns menu did not open";
      var head = null;
      dlg.querySelectorAll("span").forEach(function (s) { if (!head && up(s.textContent) === band && s.parentElement && s.parentElement.parentElement) head = s; });
      var msg = "";
      if (!head) msg = "block " + band + " not in the Columns menu";
      else {
        var grp = head.parentElement.parentElement;
        grp.querySelectorAll("label").forEach(function (lab) {
          var name = up(lab.textContent), box = lab.querySelector('input[type="checkbox"]');
          if (box && TOGGLED.indexOf(name) >= 0 && box.checked !== show) box.click();
        });
      }
      if (!wasOpen && dialogOf(btn)) btn.click();      // close the menu again
      return msg;
    });
  }

  // 17-Dec-2026: the heading's own name. pulse-asnholdtheme.js (GRC PEND PO WISE look, on this report since 17-Dec) adds
  // its hover tools ("+" / "x") and a resize handle inside every heading cell, so textContent read "REV PR+x" and the
  // button never saw the two columns as shown (every click asked to show them again).
  function labelOf(c) {
    var k = c.cloneNode(true);
    k.querySelectorAll(".ahx-tools, .ahx-rz").forEach(function (x) { x.remove(); });
    return up(k.textContent);
  }

  var busy = false;
  function draw() {
    if (!onPage()) return;
    document.querySelectorAll("table.tree").forEach(function (t) {
      var head = t.tHead; if (!head) return;
      var rows = Array.prototype.filter.call(head.rows, function (r) { return !r.classList.contains("bm-super"); });
      if (rows.length < 2) return;
      var bandRow = rows[0], labRow = rows[1];
      // which label cells sit under which block heading (colSpan walk; the first heading cell spans the row-label column)
      var cells = Array.prototype.slice.call(bandRow.cells), labs = Array.prototype.slice.call(labRow.cells), at = 0;
      cells.forEach(function (th, i) {
        var span = th.colSpan || 1;
        if (i === 0 && th.rowSpan > 1) return;           // row-label heading
        var under = labs.slice(at, at + span).map(labelOf);
        at += span;
        var m = up(th.textContent).match(BAND);
        var btn = th.querySelector("button.bmprpo-btn");
        if (!m) { if (btn) btn.remove(); return; }
        var band = m[0];
        var shown = under.indexOf(TOGGLED[0]) >= 0 || under.indexOf(TOGGLED[1]) >= 0;
        if (!btn) {
          css();
          btn = document.createElement("button");
          btn.type = "button"; btn.className = "bmprpo-btn";
          var stop = function (e) { e.stopPropagation(); };
          btn.addEventListener("mousedown", stop); btn.addEventListener("pointerdown", stop);
          btn.addEventListener("click", function (e) {
            e.preventDefault(); e.stopPropagation();
            if (busy) return;
            busy = true; btn.disabled = true;
            var want = btn.getAttribute("data-shown") !== "1";
            setBand(t, btn.getAttribute("data-band"), want).then(function (err) {
              busy = false; btn.disabled = false;
              if (err) { btn.title = "Could not change the columns: " + err; console.warn("pulse-bmprpo:", err); }
              setTimeout(draw, 60);
            });
          });
          th.appendChild(btn);
        }
        var txt = shown ? "−" : "+";
        if (btn.textContent !== txt) btn.textContent = txt;
        btn.setAttribute("data-band", band);
        btn.setAttribute("data-shown", shown ? "1" : "0");
        btn.title = (shown ? "Hide" : "Show") + " REV PR and TTL DEL PEN of " + band;
        btn.setAttribute("aria-label", btn.title);
      });
    });
  }

  var timer = null;
  new MutationObserver(function () { if (timer) return; timer = setTimeout(function () { timer = null; if (onPage()) draw(); }, 150); })
    .observe(document.documentElement, { childList: true, subtree: true });
  setInterval(function () { if (onPage()) draw(); }, 2000);
})();
