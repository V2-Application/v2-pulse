/* Retail Support report grid (16-Dec-2026, V64150: "wrap larger texts and maintain the clean professional structure"): after the
   shared /sop-checklist/app.js draws a table it sends "pulse:rendered"; every text cell is then held to 2 lines ("..." after), with
   the whole text on hover, and a click on a cut cell opens it in a box with Copy. Only the pages in pulse/rsmp load this file. */
(function () {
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

  function clamp() {
    var cells = document.querySelectorAll("#wrap tbody td.t");
    Array.prototype.forEach.call(cells, function (td) {
      if (td.children.length || !td.textContent.trim()) return;   // links (Open / Copy path / tab links) stay as they are
      var full = td.textContent, box = document.createElement("div");
      box.className = "rs-cl"; box.textContent = full; box.title = full;
      td.textContent = ""; td.appendChild(box);
      if (box.scrollHeight > box.clientHeight + 1) td.classList.add("rs-more");
    });
  }

  document.addEventListener("pulse:rendered", clamp);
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
