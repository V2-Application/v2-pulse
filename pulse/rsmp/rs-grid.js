/* Retail Support report grid (16-Dec-2026, V64150: "wrap larger texts and maintain the clean professional structure"): after the
   shared /sop-checklist/app.js draws a table it sends "pulse:rendered"; every text cell is then held to 2 lines ("..." after), with
   the whole text on hover, and a click on a cut cell opens it in a box with Copy. Only the pages in pulse/rsmp load this file. */
(function () {
  // 31-Dec-2026: the Filter button of the Retail Support pages (rsmp/rs-filter.js)
  if (/custom:retailsupport/.test(document.body.getAttribute("data-back") || "") || document.body.getAttribute("data-api") === "/api/v1/inst-vs-alc-gnd-gap") {
    document.addEventListener("pulse:rendered", function (e) { window.__rsDrawn = e.detail; });
    var fl = document.createElement("script"); fl.src = "/rsmp/rs-filter.js"; document.head.appendChild(fl);
  }
  var pop = null;
  function close() { if (pop) { pop.remove(); pop = null; } }

  function heading(td) {
    var tr = td.parentNode, tbl = td.closest("table"), idx = Array.prototype.indexOf.call(tr.children, td);
    var hs = tbl ? tbl.querySelectorAll("thead th[data-c]") : [];
    for (var i = 0; i < hs.length; i++) {   // the column's own heading: the th whose first / last shown column is this one
      if (+hs[i].getAttribute("data-c") === idx && +hs[i].getAttribute("data-e") === idx && !hs[i].classList.contains("grp")) {
        var hd = hs[i].querySelector(".hd");
        return ((hd || hs[i]).textContent || "").replace(/[▾▼↑↓]/g, "").replace(/\s+/g, " ").trim();
      }
    }
    return "";
  }

  function open(td, full) {
    close();
    pop = document.createElement("div");
    pop.className = "rs-pop";
    pop.setAttribute("role", "dialog");
    var h = document.createElement("div"); h.className = "h"; h.textContent = heading(td) || "Full text";
    var b = document.createElement("div"); b.className = "b"; b.textContent = full;
    var f = document.createElement("div"); f.className = "f";
    var cp = document.createElement("button"); cp.type = "button"; cp.textContent = "Copy";
    cp.addEventListener("click", function (e) {
      e.stopPropagation();
      if (navigator.clipboard) navigator.clipboard.writeText(full).then(function () { cp.textContent = "Copied"; }, function () {});
    });
    var ok = document.createElement("button"); ok.type = "button"; ok.className = "pri"; ok.textContent = "Close";
    ok.addEventListener("click", function (e) { e.stopPropagation(); close(); });
    f.appendChild(cp); f.appendChild(ok);
    pop.appendChild(h); pop.appendChild(b); pop.appendChild(f);
    document.body.appendChild(pop);
    var r = td.getBoundingClientRect(), pw = pop.offsetWidth, ph = pop.offsetHeight;
    var x = Math.min(Math.max(8, r.left), window.innerWidth - pw - 8);
    var y = r.bottom + 6 + ph > window.innerHeight ? Math.max(8, r.top - ph - 6) : r.bottom + 6;
    pop.style.left = x + "px"; pop.style.top = y + "px";
    ok.focus();
  }

  // 18-Dec-2026 (V64150: STORE & HUB MASTER > STORE-HUB MAPPING "not working" - the tab froze the page ~15 s): every cell was wrapped
  // AND measured in one pass, so each scrollHeight read laid out the whole table again (200 rows x ~60 text columns = ~12,000 layouts).
  // Now all cells are wrapped first, then measured (one layout), then marked.
  // 18-Dec-2026 (V64150: "fix the text and col and row allignment in all reports", decided: Excel style): a short text (a name, a
  // code, a date) stays on one line - "PANASH IMPEX" made its rows twice as tall as the rest; only long text (addresses, remarks)
  // is held to 2 lines. Each column's heading sits as its cells do: left over text, right over numbers (alignHeads).
  var SHORT = 30;
  function clamp() {
    var cells = document.querySelectorAll("#wrap tbody td.t"), boxes = [];
    Array.prototype.forEach.call(cells, function (td) {
      if (td.children.length || !td.textContent.trim()) return;   // links (Open / Copy path / tab links) stay as they are
      if (td.textContent.trim().length <= SHORT) { td.classList.add("rs-1"); return; }
      var full = td.textContent, box = document.createElement("div");
      box.className = "rs-cl"; box.textContent = full;   // no hover text (16-Dec-2026, V64150); a click on a cut cell shows it whole
      td.textContent = ""; td.appendChild(box);
      boxes.push(box);
    });
    var cut = boxes.filter(function (box) { return box.scrollHeight > box.clientHeight + 1; });
    cut.forEach(function (box) { box.parentNode.classList.add("rs-more"); });
    alignHeads();
  }

  // a column's heading: right when its cells are numbers (td.n / td.p), else left; the group bands above stay centred
  function alignHeads() {
    Array.prototype.forEach.call(document.querySelectorAll("#wrap table"), function (tbl) {
      var rows = tbl.querySelectorAll("tbody tr"), n = Math.min(rows.length, 30);
      Array.prototype.forEach.call(tbl.querySelectorAll("thead th[data-c]"), function (th) {
        if (th.classList.contains("grp") || th.getAttribute("data-c") !== th.getAttribute("data-e")) return;
        var idx = +th.getAttribute("data-c"), num = false, mid = false;
        for (var i = 0; i < n; i++) {
          var td = rows[i].children[idx];
          // 22-Dec-2026 (V64150, gap pages): a column the spec centres ("al": "c" - S.NO., codes) gets a centred heading too
          if (td && td.textContent.trim()) { num = td.classList.contains("n") || td.classList.contains("p"); mid = td.style.textAlign === "center"; break; }
        }
        th.classList.remove("rs-hl", "rs-hr", "rs-hc");
        th.classList.add(mid ? "rs-hc" : num ? "rs-hr" : "rs-hl");
      });
    });
  }

  // ---- SUMMARY tab (16-Dec-2026, V64150: "for all gap reports add a summary tab which contains the summary dashboard" - decided: KPI
  // tiles + Territory > Zone table): over the SUMMARY sheet's table, one tile per column the server marks "tile" (its label), the
  // value from the TOTAL row (else the rows summed - the Excel's own zone-wise SUMMARY has no TOTAL row). Gap columns keep their
  // green / red. Territory rows (ZONE = TERRITORY TOTAL) get a light fill under their zones.
  var cur = { api: "", sheet: "", date: "" }, tileCache = {};
  document.addEventListener("pulse:sheet", function (e) { cur = e.detail || cur; });

  function fmtTile(c, v) {
    if (v === null || v === undefined || v === "" || !isFinite(Number(v))) return "—";
    var x = Number(v);
    if (c.fmt === "pct") return (x * 100).toFixed(c.dp === undefined ? 1 : c.dp) + "%";
    var dp = c.dp === undefined ? (Math.abs(x) % 1 ? 1 : 0) : c.dp;
    return x.toLocaleString("en-IN", { minimumFractionDigits: dp, maximumFractionDigits: dp });
  }
  function signOf(c, v) {
    var x = Number(v);
    if (!c.rules || !isFinite(x)) return "";
    for (var k = 0; k < c.rules.length; k++) {
      var r = c.rules[k];
      if ((r[0] === "gt" && x > r[1]) || (r[0] === "lt" && x < r[1])) return " x" + r[2];
    }
    return "";
  }
  function drawTiles(d) {
    var old = document.getElementById("rs-tiles");
    if (old) old.remove();
    if (!d) return;
    var cols = d.columns || [], rows = d.rows || [], idx = [];
    cols.forEach(function (c, i) { if (c.tile) idx.push(i); });
    if (!idx.length) return;
    var tot = rows.filter(function (r) { return /^(TOTAL|TTL)$/i.test(String(r[0] || "").trim()); })[0];
    var body = rows.filter(function (r) { return !/^(TOTAL|TTL|SUB TOTAL)$/i.test(String(r[0] || "").trim()); });
    var box = document.createElement("div");
    box.id = "rs-tiles"; box.className = "rs-tiles";
    idx.forEach(function (i) {
      var c = cols[i], v = tot ? tot[i] : (c.fmt === "pct" ? null : body.reduce(function (a, r) { return a + (Number(r[i]) || 0); }, 0));
      var t = document.createElement("div"); t.className = "rs-tile" + signOf(c, v);
      var l = document.createElement("div"); l.className = "l"; l.textContent = typeof c.tile === "string" ? c.tile : c.name; l.title = l.textContent;
      var n = document.createElement("div"); n.className = "v"; n.textContent = fmtTile(c, v);
      t.appendChild(l); t.appendChild(n); box.appendChild(t);
    });
    var wrap = document.getElementById("wrap");
    if (wrap && wrap.parentNode) wrap.parentNode.insertBefore(box, wrap);
  }
  function summaryTab() {
    if (cur.sheet !== "SUMMARY" || !cur.api) { drawTiles(null); return; }
    Array.prototype.forEach.call(document.querySelectorAll("#wrap tbody tr"), function (tr) {
      var z = tr.children[1];
      if (z && (z.textContent || "").trim().toUpperCase() === "TERRITORY TOTAL") tr.classList.add("rs-terr");
    });
    var key = cur.api + "|" + (cur.date || ""), my = key;
    if (tileCache[key]) { drawTiles(tileCache[key]); return; }
    fetch(cur.api + "/SUMMARY?offset=0" + (cur.date ? "&d=" + encodeURIComponent(cur.date) : ""), { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (!d) return; tileCache[key] = d; if (cur.sheet === "SUMMARY" && cur.api + "|" + (cur.date || "") === my) drawTiles(d); })
      .catch(function () {});
  }

  // ---- TOTAL / SUB TOTAL rows fixed under the headings while the rows scroll (16-Dec-2026, V64150: "fix the total, subtotal row while
  // scrolling"). app.js pins them once, right after drawing - before the 2-line text cells above change the row heights, so the pinned
  // rows sat at the wrong height and slid away. Pinned again here after the cells are final, on a resize and when the fonts load.
  function stick() {
    var tb = document.querySelector("#wrap table"), th = tb && tb.querySelector("thead");
    if (!th) return;
    var top = th.getBoundingClientRect().height;
    var rows = tb.querySelectorAll("tbody tr");
    for (var i = 0; i < rows.length; i++) {
      var tr = rows[i];
      if (!tr.classList.contains("tot")) break;   // only the TOTAL / SUB TOTAL rows at the top
      tr.classList.add("stk");
      for (var k = 0; k < tr.children.length; k++) tr.children[k].style.top = top + "px";
      top += tr.getBoundingClientRect().height;
    }
  }
  var rT = 0;
  window.addEventListener("resize", function () { clearTimeout(rT); rT = setTimeout(stick, 120); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(stick);

  document.addEventListener("pulse:rendered", clamp);
  document.addEventListener("pulse:rendered", stick);
  document.addEventListener("pulse:rendered", summaryTab);
  document.addEventListener("click", function (e) {
    var td = e.target.closest && e.target.closest("#wrap td.rs-more");
    if (td && !(pop && pop.contains(e.target))) {
      if (td.closest("tr.clk")) return;   // a row that opens another sheet keeps its click
      e.stopPropagation();
      open(td, td.querySelector(".rs-cl").textContent);
      return;
    }
    if (pop && !pop.contains(e.target)) close();
  }, true);
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
  window.addEventListener("scroll", function (e) { if (!(pop && e.target instanceof Node && pop.contains(e.target))) close(); }, true);
})();
