/* V2Pulse report grids: "Columns" box (hide / show columns, like Excel's hide column) and "Freeze columns" (like Excel). Pick a column in the box above the grid: that column and every column before it stay
   fixed on the left while the rest scroll sideways (the header row already stays fixed while the rows scroll). The choice is remembered per
   report in this browser. Works on every table report; it only adds a stylesheet and one small floating box (outside the app's own markup).
   "Columns" opens a list of the report's columns with a tick box each: untick to hide a column, tick to show it again (the CSV download is
   not affected). Remembered per report in this browser. Added 2026-10-22. */
(function () {
  "use strict";
  var CARD = ".overflow-x-auto.card > table.data";
  var bar, sel, style, hideStyle, colBtn, panel, lastSig = "", lastCols = "", lastPanel = "", lastHide = "", busy = false;

  function key() { return "pulse.freeze:" + location.pathname; }
  function load() { try { return localStorage.getItem(key()) || ""; } catch (e) { return ""; } }
  function save(v) { try { if (v) localStorage.setItem(key(), v); else localStorage.removeItem(key()); } catch (e) { /* private mode */ } }

  function hkey() { return "pulse.hide:" + location.pathname; }
  function loadHidden() { try { return JSON.parse(localStorage.getItem(hkey()) || "[]") || []; } catch (e) { return []; } }
  function saveHidden(a) { try { if (a.length) localStorage.setItem(hkey(), JSON.stringify(a)); else localStorage.removeItem(hkey()); } catch (e) { /* private mode */ } }

  function table() { return document.querySelector(CARD); }
  function heads(t) { return t ? Array.prototype.slice.call(t.querySelectorAll("thead th")) : []; }
  function label(th) { return (th.textContent || "").replace(/\s+/g, " ").trim(); }

  function build() {
    if (bar) return;
    style = document.createElement("style");
    style.id = "pf-style";
    document.head.appendChild(style);
    hideStyle = document.createElement("style");
    hideStyle.id = "pf-hide";
    document.head.appendChild(hideStyle);
    bar = document.createElement("div");
    bar.id = "pf-bar";
    bar.style.cssText = "position:fixed;z-index:30;display:none;align-items:center;gap:6px;padding:4px 8px;border:1px solid var(--border);" +
      "border-radius:var(--radius-sm,7px);background:var(--surface);color:var(--text);box-shadow:var(--shadow);font-size:12px";
    var lab = document.createElement("span");
    lab.textContent = "Freeze columns up to";
    lab.style.color = "var(--text-2)";
    sel = document.createElement("select");
    sel.title = "That column and all columns before it stay fixed while you scroll sideways";
    sel.style.cssText = "max-width:170px;min-height:28px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font:inherit";
    sel.addEventListener("change", function () { save(sel.value); lastSig = ""; refresh(); });
    var clr = document.createElement("button");
    clr.type = "button";
    clr.textContent = "Unfreeze";
    clr.className = "btn";
    clr.style.cssText = "min-height:28px;padding:0 8px;font-size:12px";
    clr.addEventListener("click", function () { save(""); sel.value = ""; lastSig = ""; refresh(); });
    colBtn = document.createElement("button");
    colBtn.type = "button";
    colBtn.className = "btn";
    colBtn.textContent = "Columns \u25BE";
    colBtn.title = "Hide or show columns";
    colBtn.style.cssText = "min-height:28px;padding:0 8px;font-size:12px";
    colBtn.addEventListener("click", function (ev) {
      ev.stopPropagation();
      panel.style.display = panel.style.display === "block" ? "none" : "block";
      lastSig = ""; refresh();
    });
    panel = document.createElement("div");
    panel.id = "pf-panel";
    panel.style.cssText = "position:fixed;z-index:31;display:none;width:270px;max-height:min(60vh,460px);overflow:auto;padding:8px;" +
      "border:1px solid var(--border);border-radius:var(--radius-sm,7px);background:var(--surface);color:var(--text);box-shadow:var(--shadow-lg,var(--shadow));font-size:12px";
    panel.addEventListener("click", function (ev) { ev.stopPropagation(); });
    document.addEventListener("click", function () { if (panel.style.display === "block") panel.style.display = "none"; });
    bar.appendChild(colBtn); bar.appendChild(lab); bar.appendChild(sel); bar.appendChild(clr);
    document.body.appendChild(bar);
    document.body.appendChild(panel);
  }

  function setHidden(a) { saveHidden(a); lastSig = ""; lastPanel = ""; refresh(); }

  function renderPanel(names, hidden) {
    var sig = names.join("\u0001") + "|" + hidden.join("\u0001");
    if (sig === lastPanel) return;
    lastPanel = sig;
    while (panel.firstChild) panel.removeChild(panel.firstChild);
    var top = document.createElement("div");
    top.style.cssText = "display:flex;gap:6px;margin-bottom:6px";
    [["Show all", function () { setHidden([]); }], ["Hide all", function () { setHidden(names.filter(Boolean)); }]].forEach(function (b) {
      var x = document.createElement("button");
      x.type = "button"; x.className = "btn"; x.textContent = b[0];
      x.style.cssText = "min-height:26px;padding:0 8px;font-size:12px";
      x.addEventListener("click", b[1]);
      top.appendChild(x);
    });
    panel.appendChild(top);
    names.forEach(function (n) {
      if (!n) return;
      var row = document.createElement("label");
      row.style.cssText = "display:flex;align-items:center;gap:8px;padding:3px 2px;cursor:pointer";
      var cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = hidden.indexOf(n) < 0;
      cb.addEventListener("change", function () {
        var cur = loadHidden().filter(function (h) { return h !== n; });
        if (!cb.checked) cur.push(n);
        setHidden(cur);
      });
      var t = document.createElement("span");
      t.textContent = n;
      row.appendChild(cb); row.appendChild(t);
      panel.appendChild(row);
    });
    colBtn.textContent = (hidden.length ? "Columns (" + hidden.length + " hidden)" : "Columns") + " \u25BE";
  }

  function hideCss(names, hidden) {
    var base = ".overflow-x-auto.card > table.data ", out = [];
    names.forEach(function (n, i) {
      if (n && hidden.indexOf(n) >= 0) out.push(base + "th:nth-child(" + (i + 1) + ")", base + "td:nth-child(" + (i + 1) + ")");
    });
    return out.length ? out.join(",") + "{display:none!important}" : "";
  }

  function fillOptions(ths) {
    var names = ths.map(label);
    var sig = names.join("\u0001");
    if (sig === lastCols) return;
    lastCols = sig;
    while (sel.firstChild) sel.removeChild(sel.firstChild);
    var o = document.createElement("option");
    o.value = ""; o.textContent = "None";
    sel.appendChild(o);
    names.forEach(function (n) {
      if (!n) return;
      var p = document.createElement("option");
      p.value = n; p.textContent = n;
      sel.appendChild(p);
    });
  }

  /* 04-Dec-2026: on table reports the box sits IN the row above the grid (the one with "Download CSV"), so it scrolls with the
     page like the rest of it. Before, it floated (position:fixed) and was re-placed up to 150 ms after each scroll, so it trailed
     behind the page. Pages without that row keep the floating box. */
  function host(t) {
    var prev = t.parentElement && t.parentElement.previousElementSibling;
    return prev && prev.querySelector && prev.querySelector("a[download]") ? prev : null;
  }

  function dock(h) {
    var a = h.querySelector("a[download]");
    if (bar.parentElement !== h || bar.nextElementSibling !== a) h.insertBefore(bar, a);
    bar.style.position = "static"; bar.style.top = ""; bar.style.right = ""; bar.style.marginLeft = "auto"; bar.style.display = "flex";
    var br = bar.getBoundingClientRect();
    panel.style.top = (br.bottom + 4) + "px";
    panel.style.right = Math.max(window.innerWidth - br.right, 12) + "px";
  }

  function undock() {
    if (bar.parentElement !== document.body) document.body.appendChild(bar);
    bar.style.position = "fixed"; bar.style.marginLeft = "";
  }

  function place(t) {
    var h = host(t);
    if (h) { dock(h); return; }
    undock();
    var card = t.parentElement, r = card.getBoundingClientRect();
    if (r.bottom < 90 || r.top > window.innerHeight - 40) { bar.style.display = "none"; return; }
    bar.style.display = "flex";
    var top = Math.max(r.top - 42, 70);
    bar.style.top = Math.min(top, window.innerHeight - 50) + "px";
    bar.style.right = Math.max(window.innerWidth - r.right + 150, 12) + "px";
    panel.style.top = (Math.min(top, window.innerHeight - 50) + 42) + "px";
    panel.style.right = bar.style.right;
  }

  function css(ths, want) {
    var k = -1, i;
    for (i = 0; i < ths.length; i++) if (label(ths[i]) === want) { k = i; break; }
    if (k < 0) return "";
    var base = ".overflow-x-auto.card > table.data ", sel = [], offs = [], left = 0;
    for (i = 0; i <= k; i++) {
      sel.push(base + "th:nth-child(" + (i + 1) + ")", base + "td:nth-child(" + (i + 1) + ")");
      offs.push(base + "th:nth-child(" + (i + 1) + "),", base + "td:nth-child(" + (i + 1) + "){left:" + left + "px}");
      left += ths[i].offsetWidth;
    }
    return sel.join(",") + "{position:sticky;background:var(--surface)!important}" +
      base + "th:nth-child(-n+" + (k + 1) + "){z-index:4}" +
      base + "td:nth-child(-n+" + (k + 1) + "){z-index:3}" +
      base + "th:nth-child(" + (k + 1) + ")," + base + "td:nth-child(" + (k + 1) + "){box-shadow:2px 0 0 var(--border-strong,#c9d1dd)}" +
      offs.join("");
  }

  /* Folder pages: in these folders the reports / dashboards are listed first and the sub-folders (e.g. ABP) after them.
     Matched by the folder id in the address (?folder=...). Add more ids here to do the same for other folders. */
  var ITEMS_FIRST = ["aef7620a-046f-4bf4-8207-65fde8112669"];   // Retail Operations > RETAIL NAVIGATION

  function order() {
    var g = document.querySelector('ul.grid[style*="auto-fill"]');
    var on = false;
    try { on = ITEMS_FIRST.indexOf(new URLSearchParams(location.search).get("folder")) >= 0; } catch (e) { /* no query */ }
    if (g && on) {
      var p = g.parentElement;
      p.setAttribute("data-pf-order", "1");
      p.style.display = "flex"; p.style.flexDirection = "column";
      g.style.order = "2"; g.style.margin = "16px 0 0";
      return;
    }
    var q = document.querySelector('[data-pf-order]');   // navigated away: put the page back as the app drew it
    if (q) {
      q.removeAttribute("data-pf-order");
      q.style.display = ""; q.style.flexDirection = "";
      var h = q.querySelector('ul.grid[style*="auto-fill"]');
      if (h) { h.style.order = ""; h.style.margin = ""; }
    }
  }

  function refresh() {
    if (busy) return;
    busy = true;
    try {
      build();
      order();
      var t = table();
      if (!t) { undock(); bar.style.display = "none"; panel.style.display = "none"; style.textContent = ""; hideStyle.textContent = ""; lastSig = ""; lastCols = ""; lastPanel = ""; lastHide = ""; return; }
      var ths = heads(t);
      var names = ths.map(label);
      var hidden = loadHidden().filter(function (n) { return names.indexOf(n) >= 0; });
      var hcss = hideCss(names, hidden);
      if (hcss !== lastHide) { hideStyle.textContent = hcss; lastHide = hcss; lastSig = ""; }   // hidden columns first, so the freeze offsets below are measured without them
      renderPanel(names, hidden);
      fillOptions(ths);
      var want = load();
      if (want && ths.map(label).indexOf(want) < 0) want = "";
      sel.value = want;
      var rules = want ? css(ths, want) : "";
      var sig = want + "|" + hidden.join(",") + "|" + ths.map(function (h) { return h.offsetWidth; }).join(",");
      if (sig !== lastSig) { style.textContent = rules; lastSig = sig; }
      place(t);
    } catch (e) { /* never break the page */ }
    finally { busy = false; }   // also when the grid is not on the page yet (early return above)
  }

  var timer = 0;
  function soon() { if (timer) return; timer = setTimeout(function () { timer = 0; refresh(); }, 150); }
  window.addEventListener("scroll", soon, true);
  window.addEventListener("resize", soon);
  new MutationObserver(soon).observe(document.documentElement, { childList: true, subtree: true });
  soon();
})();
