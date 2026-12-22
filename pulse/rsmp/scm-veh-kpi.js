/* ALL VEHICLE MASTER REPORT (/scm-vehicle-master) KPI cards (16-Dec-2026, V64150: "dashboard kpi cards on the top and it will change on
   the filtering columns"). After /sop-checklist/app.js draws the sheet it sends "pulse:rendered" with the data it drew: the rows the
   server returned for the tab, its search box and every column filter. The cards are counted from exactly those rows, so a filter
   (e.g. VEHICLE STATION = DC-DH24, FUEL = EV) changes them. A sheet holds at most a few hundred vehicles: one page (2000 rows) is all. */
(function () {
  // 18-Dec-2026 (V64150): PHYSICAL PAPER DETAILS and MONTHLY EMI/RENT are off the page, so their cards (PHY. PAPER PENDING,
  // MONTHLY EMI / RENT) are gone too
  var B_VEH = "VEHICLE DETAILS";

  function inr(x) { return Number(x || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 }); }

  function draw(e) {
    var old = document.getElementById("svm-tiles");   // its own id: rs-grid.js clears #rs-tiles off its SUMMARY tabs
    if (old) old.remove();
    var d = e && e.detail;
    if (!d || !d.columns) return;
    var cols = d.columns;
    function at(band, name) {
      for (var i = 0; i < cols.length; i++) if ((cols[i].groups || [])[0] === band && cols[i].name === name) return i;
      return -1;
    }
    var iStn = at(B_VEH, "VEHICLE STATION"), iEmi = at(B_VEH, "EMI STATUS");
    var rows = (d.rows || []).filter(function (r) { return !/^(TOTAL|TTL|SUB TOTAL)$/i.test(String(r[0] == null ? "" : r[0]).trim()); });
    var stn = {}, k = { act: 0, free: 0 };
    rows.forEach(function (r) {
      var s = String(r[iStn] || "").trim(); if (s) stn[s] = 1;
      var m = String(r[iEmi] || "").trim().toUpperCase();
      if (m === "ACTIVE") k.act++; else if (m === "EMI FREE") k.free++;
    });
    // 21-Dec-2026 (V64150: "remove last 3 cards"): ONLINE PAPER EXPIRED, DUE IN 30 DAYS and FUEL are gone
    var tiles = [
      ["TOTAL VEHICLES", inr(rows.length), ""],
      ["VEHICLE STATIONS", inr(Object.keys(stn).length), ""],
      ["EMI ACTIVE", inr(k.act), ""],
      ["EMI FREE", inr(k.free), ""]
    ];
    var box = document.createElement("div");
    box.id = "svm-tiles"; box.className = "rs-tiles";
    tiles.forEach(function (t) {
      var el = document.createElement("div"); el.className = "rs-tile" + t[2];
      if (t[3]) el.title = t[3];
      var l = document.createElement("div"); l.className = "l"; l.textContent = t[0];
      var v = document.createElement("div"); v.className = "v"; v.textContent = t[1];
      el.appendChild(l); el.appendChild(v); box.appendChild(el);
    });
    var wrap = document.getElementById("wrap");
    if (wrap && wrap.parentNode) wrap.parentNode.insertBefore(box, wrap);
  }
  document.addEventListener("pulse:rendered", draw);
})();
