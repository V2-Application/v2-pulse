/* ALL VEHICLE MASTER REPORT (/scm-vehicle-master) KPI cards (16-Dec-2026, V64150: "dashboard kpi cards on the top and it will change on
   the filtering columns"). After /sop-checklist/app.js draws the sheet it sends "pulse:rendered" with the data it drew: the rows the
   server returned for the tab, its search box and every column filter. The cards are counted from exactly those rows, so a filter
   (e.g. VEHICLE STATION = DC-DH24, FUEL = EV) changes them. A sheet holds at most a few hundred vehicles: one page (2000 rows) is all.
   24-Dec-2026 (V64150: "add all possible cards showing first total then on filter selection changes"): every card the sheet's columns
   give, in groups - FLEET (vehicles, stations, brands, EMI, CHASIS / ENGINE / MODEL NO), one card per VEH IS AT / FUEL / SIZE value,
   and the ONLINE PAPER DETAILS (expired / due in 30 days, per paper and any paper). The first draw of a tab has no
   filter, so it shows the tab's totals; a filter then recounts every card from the filtered rows. A tab's value cards (each FUEL,
   SIZE...) stay on with 0 when a filter leaves none, so the cards do not jump. NOT REQ / _ / OK / blank paper cells are not dates:
   not counted as expired or due. */
(function () {
  // 18-Dec-2026 (V64150): PHYSICAL PAPER DETAILS and MONTHLY EMI/RENT are off the page, so their cards (PHY. PAPER PENDING,
  // MONTHLY EMI / RENT) are gone too
  var B_VEH = "VEHICLE DETAILS", B_ON = "ONLINE PAPER DETAILS";
  // (card label, band, column heading) - the dated columns whose expiry is counted
  var PAPERS = [["FITNESS", B_ON, "FITNESS REGN"], ["PUCC", B_ON, "PUCC"], ["ROAD TAX", B_ON, "ROAD TAX/TAX VALID UPTO"],
                ["INSURANCE", B_ON, "Insurance validity"], ["PERMIT", B_ON, "PERMIT Valid upto:"], ["NP AUTH", B_ON, "NP Auth upto:"]];
  // 24-Dec-2026 (V64150: "remove the vehicle owner, REGISTRATION EXPIRED, REGISTRATION DUE"): the registration END DATE is not a
  // paper card any more and VEHICLE OWNERS is gone.
  // "3 cards of CHASIS NUMBER / ENGINE NUMBER / MODEL NO: by default the count, on vehicle selection the names": a card shows the
  // column's distinct count; once the rows shown are SHOW_UPTO vehicles or fewer (a VEHICLE NO filter or search) it shows their values
  var IDS = [["CHASIS NUMBER", "CHASIS NUMBER"], ["ENGINE NUMBER", "ENGINE NUMBER"], ["MODEL NO", "MODEL NO"]];
  var SHOW_UPTO = 3;
  var DUE_DAYS = 30;
  var MON = { JAN: 0, FEB: 1, MAR: 2, APR: 3, MAY: 4, JUN: 5, JUL: 6, AUG: 7, SEP: 8, OCT: 9, NOV: 10, DEC: 11 };
  var seen = {};   // per tab: the values met so far for each value group (its first draw = all of them), in their first order

  function inr(x) { return Number(x || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 }); }
  function txt(v) { return String(v == null ? "" : v).trim(); }

  // 2027-01-29 | 29-Jan-2027 | 29-01-2027 | 29/01/2027 -> Date; anything else (NOT REQ, _, OK, blank) -> null
  function date(v) {
    var s = txt(v), m;
    if ((m = /^(\d{4})-(\d{1,2})-(\d{1,2})/.exec(s))) return new Date(+m[1], m[2] - 1, +m[3]);
    if ((m = /^(\d{1,2})[-\/ ]([A-Za-z]{3})[A-Za-z]*[-\/ ](\d{2,4})$/.exec(s)) && MON[m[2].toUpperCase()] != null)
      return new Date(m[3].length === 2 ? 2000 + +m[3] : +m[3], MON[m[2].toUpperCase()], +m[1]);
    if ((m = /^(\d{1,2})[-\/.](\d{1,2})[-\/.](\d{4})$/.exec(s))) return new Date(+m[3], m[2] - 1, +m[1]);
    return null;
  }

  function css() {
    if (document.getElementById("svm-css")) return;
    var s = document.createElement("style"); s.id = "svm-css";
    s.textContent =
      // 24-Dec-2026 (V64150: "the cards are too small"): a bit bigger, and each line of groups stretches to the full width (a group
      // grows by its number of cards, its cards share it equally) - still one short row per line
      "#svm-tiles.svm{display:flex;flex-wrap:wrap;gap:8px 16px;margin:0 0 10px;align-items:stretch}" +
      "#svm-tiles .svm-g{display:flex;flex-direction:column;gap:3px;min-width:0}" +
      "#svm-tiles .svm-h{font-size:11px;font-weight:600;letter-spacing:.04em;color:var(--muted);white-space:nowrap}" +
      "#svm-tiles .svm-r{display:flex;gap:6px;flex:1}" +
      "#svm-tiles .rs-tile{flex:1 1 0;padding:6px 10px;min-width:0}" +
      "#svm-tiles .rs-tile .l{font-size:11px;letter-spacing:.02em}" +
      "#svm-tiles .rs-tile .v{font-size:19px;margin-top:2px;line-height:1.25;font-weight:600}" +
      "#svm-tiles .rs-tile.sm{flex:1.6 1 0}" +
      "#svm-tiles .rs-tile.sm .v{font-size:12.5px;font-weight:500;white-space:pre;padding-top:2px;line-height:1.4}";
    document.head.appendChild(s);
  }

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
    var I = { stn: at(B_VEH, "VEHICLE STATION"), emi: at(B_VEH, "EMI STATUS"), at: at(B_VEH, "VEH IS AT"), fuel: at(B_VEH, "FUEL"),
              size: at(B_VEH, "SIZE"), brand: at(B_VEH, "VEHICLE BRAND"), veh: at(B_VEH, "VEHICLE NO") };
    var rows = (d.rows || []).filter(function (r) { return !/^(TOTAL|TTL|SUB TOTAL)$/i.test(txt(r[0])); });

    var today = new Date(); today.setHours(0, 0, 0, 0);
    var due = new Date(today); due.setDate(due.getDate() + DUE_DAYS);
    var pi = PAPERS.map(function (p) { return at(p[1], p[2]); });

    function distinct(i) {
      var o = {};
      if (i >= 0) rows.forEach(function (r) { var v = txt(r[i]); if (v) o[v.toUpperCase()] = 1; });
      return Object.keys(o).length;
    }
    // CHASIS / ENGINE / MODEL NO card: the distinct count, or the values themselves when SHOW_UPTO vehicles or fewer are shown
    var nVeh = I.veh >= 0 ? distinct(I.veh) : rows.length;
    function ids(i) {
      if (!rows.length || nVeh > SHOW_UPTO) return distinct(i);
      var o = [];
      rows.forEach(function (r) { var v = txt(r[i]) || "-"; if (o.indexOf(v) < 0) o.push(v); });
      return o.join("\n");   // 24-Dec-2026 (V64150: "on the selection of multiple vehicle separate them line wise"): one per line
    }
    // per-value counts of a column; the tab's value list grows with every value met (first draw = no filter = all values)
    var tab = seen[d.sheet] = seen[d.sheet] || {};
    function byValue(key, i) {
      var c = {}, list = tab[key] = tab[key] || [];
      if (i < 0) return [];
      rows.forEach(function (r) { var v = txt(r[i]).toUpperCase() || "(BLANK)"; c[v] = (c[v] || 0) + 1; });
      Object.keys(c).sort(function (a, b) { return c[b] - c[a]; }).forEach(function (v) { if (list.indexOf(v) < 0) list.push(v); });
      return list.map(function (v) { return [v, c[v] || 0]; });
    }

    var emiAct = 0, emiFree = 0, anyExp = 0, anyDue = 0;
    var exp = pi.map(function () { return 0; }), soon = pi.map(function () { return 0; });
    rows.forEach(function (r) {
      var m = txt(r[I.emi]).toUpperCase();
      if (m === "ACTIVE") emiAct++; else if (m === "EMI FREE") emiFree++;
      var e1 = false, d1 = false;
      pi.forEach(function (i, k) {
        var dt = i >= 0 ? date(r[i]) : null;
        if (!dt) return;
        if (dt < today) { exp[k]++; e1 = true; }
        else if (dt <= due) { soon[k]++; d1 = true; }
      });
      if (e1) anyExp++;
      if (d1) anyDue++;
    });

    // [label, value, class, tooltip]; a group = [heading, tiles]
    var bad = function (n) { return n ? " xbad" : ""; };
    // 24-Dec-2026 (V64150: "exact excel data nothing else"): a card shows only when the sheet has its column (the V2 MASTER sheet of
    // VEHICLE ONLINE PAPER MASTER REPORT-2026 has no station / brand / EMI / online paper columns); the ANY PAPER card only with 2+ papers
    var has = function (i) { return i >= 0; };
    var nPap = pi.filter(has).length;
    var groups = [
      ["FLEET", [
        ["TOTAL VEHICLES", rows.length, "", "", 0],
        ["VEHICLE STATIONS", distinct(I.stn), "", "", I.stn],
        ["VEHICLE BRANDS", distinct(I.brand), "", "", I.brand],
        ["EMI ACTIVE", emiAct, "", "", I.emi],
        ["EMI FREE", emiFree, "", "", I.emi]]
        .concat(IDS.map(function (c) {
          var i = at(B_VEH, c[1]), v = i >= 0 ? ids(i) : 0;
          return [c[0], v, typeof v === "string" ? " sm" : "",
                  typeof v === "string" ? c[1] + ":\n" + v : c[1] + ": distinct count (filter " + SHOW_UPTO + " vehicles or fewer to see them)", i];
        })).filter(function (t) { return has(t[4]); })],
      ["VEH IS AT", byValue("at", I.at).map(function (x) { return [x[0], x[1], ""]; })],
      ["FUEL", byValue("fuel", I.fuel).map(function (x) { return [x[0], x[1], ""]; })],
      ["SIZE", byValue("size", I.size).map(function (x) { return [x[0], x[1], ""]; })],
      ["PAPERS - EXPIRED", (nPap > 1 ? [["ANY PAPER EXPIRED", anyExp, bad(anyExp), "Vehicles with at least one online paper past its date"]] : [])
        .concat(PAPERS.map(function (p, k) { return [p[0] + " EXPIRED", exp[k], bad(exp[k]), p[2] + " before today", pi[k]]; }).filter(function (t) { return has(t[4]); }))],
      ["PAPERS - DUE IN " + DUE_DAYS + " DAYS", (nPap > 1 ? [["ANY PAPER DUE", anyDue, "", "Vehicles with at least one paper ending in the next " + DUE_DAYS + " days"]] : [])
        .concat(PAPERS.map(function (p, k) { return [p[0] + " DUE", soon[k], "", p[2] + " from today to " + DUE_DAYS + " days ahead", pi[k]]; }).filter(function (t) { return has(t[4]); }))]
    ].filter(function (g) { return g[1].length && !(g[0] === "VEH IS AT" && g[1].length < 2); });   // one VEH IS AT value = TOTAL

    // 24-Dec-2026 (V64150: "shorten the card sizes ... my main highlight will the table but the table view is too down"): small
    // cards, each group a block (its heading on top, its cards in one line) and the blocks side by side, wrapping only when the
    // screen is full - about 3 short rows of cards instead of one row per group of big ones.
    css();
    var box = document.createElement("div");
    box.id = "svm-tiles"; box.className = "rs-tiles svm";
    groups.forEach(function (g) {
      var grp = document.createElement("div"); grp.className = "svm-g";
      // its share of the line = its number of cards; a card is never under ~110 px wide (the group then goes to the next line)
      var nc = g[1].length + g[1].filter(function (t) { return typeof t[1] === "string"; }).length * 0.6;
      grp.style.flex = nc + " 1 " + Math.round(nc * 116) + "px";
      var h = document.createElement("div"); h.className = "svm-h"; h.textContent = g[0];
      var line = document.createElement("div"); line.className = "svm-r";
      g[1].forEach(function (t) {
        var el = document.createElement("div"); el.className = "rs-tile" + (t[2] || "");
        el.title = t[3] || t[0];
        var l = document.createElement("div"); l.className = "l"; l.textContent = t[0];
        var v = document.createElement("div"); v.className = "v";
        v.textContent = typeof t[1] === "string" ? t[1] : inr(t[1]);   // CHASIS / ENGINE / MODEL NO of the selected vehicles, one a line
        el.appendChild(l); el.appendChild(v); line.appendChild(el);
      });
      grp.appendChild(h); grp.appendChild(line); box.appendChild(grp);
    });
    var wrap = document.getElementById("wrap");
    if (wrap && wrap.parentNode) wrap.parentNode.insertBefore(box, wrap);
  }
  document.addEventListener("pulse:rendered", draw);
})();
