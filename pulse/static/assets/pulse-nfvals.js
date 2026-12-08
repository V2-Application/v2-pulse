/* pulse-nfvals.js - 27-Nov-2026 Pinku ("show values on every bar" in the VENDOR WISE column chart of
   NOMINATED FABRIC TO PO - PD DASHBOARD, report 4a94f571, B&M > PRODUCT DEVELOPMENT).
   V2Pulse charts print values only when a chart has ONE series; this chart has five. This add-on keeps the
   chart's own /bi/query answer (dataset pd_nomfab_dash, the 5 vendor measures) and writes each value
   above its column (inside the column, white, when the column is tall enough). Static add-on, no server change.
   Loaded from static/index.html: <script defer src="/assets/pulse-nfvals.js?v=..."></script>. Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulseNfVals) return;
  window.__pulseNfVals = true;
  var RID = "4a94f571";
  var DS = "pd_nomfab_dash";
  var NEED = ["fabrics", "fab_qty", "fg_arts", "po_qty", "po_val_k"];
  var last = null;          // { measures: [...], rows: [[dim, m...], ...] }
  var NS = "http://www.w3.org/2000/svg";

  function onReport() { return location.pathname.indexOf("/reports/dynamic/" + RID) === 0; }

  // ---- keep the chart's own query answer ----
  var origFetch = window.fetch;
  window.fetch = function (input, init) {
    var p = origFetch.apply(this, arguments);
    try {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      if (/\/bi\/query(\?|$)/.test(url) && init && typeof init.body === "string" && init.body.indexOf(DS) >= 0) {
        var req = JSON.parse(init.body);
        var ms = req.measures || [];
        if (req.dataset === DS && NEED.every(function (k) { return ms.indexOf(k) >= 0; }) && (req.dims || []).length === 1) {
          p.then(function (r) { return r.clone().json(); }).then(function (j) {
            var d = (j && (j.data || j)) || {};
            if (d.rows) { last = { measures: ms, rows: d.rows }; schedule(); }
          }).catch(function () {});
        }
      }
    } catch (e) { /* ignore */ }
    return p;
  };

  function fmt(v) {
    if (v === null || v === undefined || isNaN(v)) return "";
    return Math.round(Number(v)).toLocaleString("en-IN");
  }

  function rgb(c) {   // normalise a CSS colour to "r,g,b"
    var d = document.createElement("span"); d.style.color = c; document.body.appendChild(d);
    var s = getComputedStyle(d).color; d.remove();
    return (s.match(/\d+/g) || []).slice(0, 3).join(",");
  }

  function draw() {
    if (!onReport() || !last) return;
    var svg = Array.prototype.find.call(document.querySelectorAll("svg[aria-label]"), function (s) {
      return /^FABRIC TOTAL QTY, FABRIC CONSUMPTION QTY, FG CREATED QTY, PO QTY, PO VAL/i.test(s.getAttribute("aria-label"));
    });
    if (!svg) return;
    var sig = JSON.stringify(last.rows).length + ":" + svg.getAttribute("width") + "x" + svg.getAttribute("height");
    if (svg.__nfSig === sig && svg.querySelector("text.nfv-cat")) return;
    svg.__nfSig = sig;
    Array.prototype.forEach.call(svg.querySelectorAll("text.nfv, rect.nfv-bar, text.nfv-cat"), function (t) { t.remove(); });

    // series order = legend order (legend swatches carry the series colours)
    var card = svg.parentElement;
    var legend = card && card.querySelector('[aria-label="Legend"]');
    var colors = legend ? Array.prototype.map.call(legend.children, function (sp) {
      var sw = sp.querySelector("span"); return sw ? rgb(sw.style.background) : "";
    }) : [];
    var labels = legend ? Array.prototype.map.call(legend.children, function (sp) { return sp.textContent.trim(); }) : [];
    // measure index for each legend series
    var keyOrder = NEED.slice();  // chart series = report measures order = NEED
    var groups = Array.prototype.filter.call(svg.children, function (g) {
      return g.tagName.toLowerCase() === "g" && g.querySelector(":scope > rect");
    });
    var H = Number(svg.getAttribute("height")) || svg.getBBox().height;
    groups.forEach(function (g, i) {
      var row = last.rows[i]; if (!row) return;
      // ---- vendor name: full name (minus PRIVATE LIMITED / LTD), wrapped on 2 lines, hover = full name ----
      var hit = g.querySelector(":scope > rect");
      var cw = hit ? Number(hit.getAttribute("width")) : 70;
      var cx0 = hit ? Number(hit.getAttribute("x")) + cw / 2 : 0;
      Array.prototype.forEach.call(g.querySelectorAll(":scope > text:not(.nfv):not(.nfv-cat)"), function (tx) {
        if (Number(tx.getAttribute("y")) > H - 34) tx.style.display = "none";
      });
      var full = String(row[0] == null ? "" : row[0]);
      var short = full.replace(/\b(PRIVATE|PVT\.?)\s+(LIMITED|LTD\.?)\b/ig, "").replace(/\b(LIMITED|LTD\.?)\b/ig, "").replace(/\s+/g, " ").trim() || full;
      var maxc = Math.max(6, Math.floor((cw - 2) / 5.1));
      var words = short.split(" "), lines = [""];
      words.forEach(function (w) {
        var cur = lines[lines.length - 1];
        if (!cur) lines[lines.length - 1] = w;
        else if ((cur + " " + w).length <= maxc) lines[lines.length - 1] = cur + " " + w;
        else lines.push(w);
      });
      if (lines.length > 2) lines = [lines[0], lines.slice(1).join(" ")];
      lines = lines.map(function (l) { return l.length > maxc ? l.slice(0, maxc - 1) + "…" : l; });
      var ct = document.createElementNS(NS, "text");
      ct.setAttribute("class", "nfv-cat");
      ct.setAttribute("text-anchor", "middle");
      ct.setAttribute("font-size", "9.5");
      ct.setAttribute("font-weight", "600");
      ct.setAttribute("fill", "var(--text-2)");
      lines.forEach(function (l, k) {
        var ts = document.createElementNS(NS, "tspan");
        ts.setAttribute("x", cx0); ts.setAttribute("y", H - 34 + 13 + k * 12);
        ts.textContent = l; ct.appendChild(ts);
      });
      var ttl = document.createElementNS(NS, "title"); ttl.textContent = full; ct.appendChild(ttl);
      g.appendChild(ct);
      Array.prototype.forEach.call(g.querySelectorAll(":scope > path"), function (p) {
        var si = colors.indexOf(rgb(p.getAttribute("fill")));
        if (si < 0) return;
        var mi = last.measures.indexOf(keyOrder[si]);
        if (mi < 0) return;
        var v = row[1 + mi];
        if (!Number(v)) return;          // no label for 0
        var txt = fmt(v); if (!txt) return;
        var b = p.getBBox();
        var MIN = 6;                     // small values (e.g. FABRIC TOTAL QTY 20 on a 50,000 axis) get a visible stub
        if (b.height < MIN) {
          var base = b.y + b.height;
          var r = document.createElementNS(NS, "rect");
          r.setAttribute("class", "nfv-bar");
          r.setAttribute("x", b.x); r.setAttribute("y", base - MIN);
          r.setAttribute("width", Math.max(2, b.width)); r.setAttribute("height", MIN);
          r.setAttribute("rx", 1.5);
          r.setAttribute("fill", p.getAttribute("fill"));
          r.setAttribute("pointer-events", "none");
          g.appendChild(r);
          b = { x: b.x, y: base - MIN, width: b.width, height: MIN };
        }
        var t = document.createElementNS(NS, "text");
        t.setAttribute("class", "nfv");
        t.setAttribute("font-size", "10");
        t.setAttribute("font-weight", "600");
        t.setAttribute("pointer-events", "none");
        t.textContent = txt;
        var cx = b.x + b.width / 2;
        var need = txt.length * 6 + 8;
        var inside = b.height > need;
        var y = inside ? b.y + 4 : b.y - 4;
        t.setAttribute("x", cx); t.setAttribute("y", y);
        t.setAttribute("text-anchor", inside ? "end" : "start");
        t.setAttribute("dominant-baseline", "central");
        t.setAttribute("transform", "rotate(-90 " + cx + " " + y + ")");
        t.setAttribute("fill", inside ? "#fff" : "var(--text)");
        t.setAttribute("aria-label", (labels[si] || "") + " " + txt);
        g.appendChild(t);
      });
    });
  }

  var pending = 0;
  function schedule() { if (pending) return; pending = setTimeout(function () { pending = 0; try { draw(); } catch (e) { /* ignore */ } }, 250); }
  new MutationObserver(function () { if (onReport()) schedule(); }).observe(document.documentElement, { childList: true, subtree: true });
})();
