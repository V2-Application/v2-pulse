/* ALL VEHICLE MASTER REPORT (/scm-vehicle-master) KPI cards (16-Dec-2026, V64150: "dashboard kpi cards on the top and it will change on
   the filtering columns"). After /sop-checklist/app.js draws the sheet it sends "pulse:rendered" with the data it drew: the rows the
   server returned for the tab, its search box and every column filter. The cards are counted from exactly those rows, so a filter
   (e.g. VEHICLE STATION = DC-DH24, FUEL = EV) changes them. A sheet holds at most a few hundred vehicles: one page (2000 rows) is all. */
(function () {
  var B_VEH = "VEHICLE DETAILS", B_ON = "ONLINE PAPER DETAILS", B_PH = "PHYSICAL PAPER DETAILS";

  function today(add) {   // YYYY-MM-DD on this computer's calendar (the dates are stored so)
    var t = new Date(); t.setDate(t.getDate() + (add || 0));
    return t.getFullYear() + "-" + ("0" + (t.getMonth() + 1)).slice(-2) + "-" + ("0" + t.getDate()).slice(-2);
  }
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
    var iStn = at(B_VEH, "VEHICLE STATION"), iEmi = at(B_VEH, "EMI STATUS"), iRent = at(B_VEH, "MONTHLY EMI/RENT"), iFuel = at(B_VEH, "FUEL");
    var onl = [], phy = [];
    cols.forEach(function (c, i) {
      var g = (c.groups || [])[0];
      if (g === B_ON && c.fmt === "date") onl.push(i);
      if (g === B_PH) phy.push(i);
    });
    var rows = (d.rows || []).filter(function (r) { return !/^(TOTAL|TTL|SUB TOTAL)$/i.test(String(r[0] == null ? "" : r[0]).trim()); });
    var t0 = today(0), t30 = today(30), stn = {}, fuel = {}, k = { act: 0, free: 0, rent: 0, exp: 0, due: 0, phy: 0 };
    rows.forEach(function (r) {
      var s = String(r[iStn] || "").trim(); if (s) stn[s] = 1;
      var m = String(r[iEmi] || "").trim().toUpperCase();
      if (m === "ACTIVE") k.act++; else if (m === "EMI FREE") k.free++;
      k.rent += Number(r[iRent]) || 0;
      var f = String(r[iFuel] || "").trim().toUpperCase(); if (f) fuel[f] = (fuel[f] || 0) + 1;
      var ex = false, du = false;
      onl.forEach(function (i) {   // a validity date; NOT REQ / _ are not dates
        var v = String(r[i] || "");
        if (!/^\d{4}-\d{2}-\d{2}/.test(v)) return;
        v = v.slice(0, 10);
        if (v < t0) ex = true; else if (v <= t30) du = true;
      });
      if (ex) k.exp++;
      if (du) k.due++;
      if (phy.some(function (i) { return /PENDING|EXP|CHALLAN/i.test(String(r[i] || "")); })) k.phy++;
    });
    var fl = ["DIESEL", "CNG", "EV"].map(function (x) { return x + " " + (fuel[x] || 0); }).join(" · ");
    var tiles = [
      ["TOTAL VEHICLES", inr(rows.length), ""],
      ["VEHICLE STATIONS", inr(Object.keys(stn).length), ""],
      ["EMI ACTIVE", inr(k.act), ""],
      ["EMI FREE", inr(k.free), ""],
      ["MONTHLY EMI / RENT", "₹ " + inr(k.rent), ""],
      ["ONLINE PAPER EXPIRED", inr(k.exp), k.exp ? " xbad" : " xgood", "Vehicles with at least one online paper (fitness, PUCC, road tax, insurance, permit, NP auth) past its validity date"],
      ["DUE IN 30 DAYS", inr(k.due), k.due ? " xwarn" : "", "Vehicles with an online paper valid for 30 days or less"],
      ["PHY. PAPER PENDING", inr(k.phy), k.phy ? " xbad" : " xgood", "Vehicles with a physical paper marked PENDING, EXP. or CHALLAN"],
      ["FUEL", fl, " sm"]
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
