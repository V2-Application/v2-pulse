/* 23-Nov-2026: CLICKABLE KPI TILES ON DYNAMIC DASHBOARDS (Pratham)
   Request: clicking a KPI tile should filter the dashboard, the same way clicking a chart bar does.
   How: V2Pulse already filters the page when a column/bar of a chart is clicked. A tile click finds the chart bar
   that means the same thing and clicks it, so the filter, the "Showing:" chip and every tile/table update exactly
   as if the bar had been clicked. Clicking the same tile again clicks the bar again (V2Pulse toggles it off).
   - Rules per dashboard are in MAP below: tile title -> { chart: chart title regex, bar: bar label regex }.
   - Any other tile whose title matches a bar label of a chart on the same page (ignoring "1. " style prefixes)
     works automatically, so new dashboards need no change when the tile and bar share a name.
   - Tiles with no matching bar are left as they are (no pointer, no click).
   - Only changes the page in the browser; no data, report or setting is saved.
   Loaded from index.html: <script defer src="/assets/pulse-kpiclick.js?v=20261123kc2"></script>
   kc2: skips the designer (/edit), scans charts once per pass, and does nothing when the page has not changed.
   kc3: a label must sit under its own bar (hidden labels no longer mis-map), byValue rules for unlabeled bars,
        ANY = shared rules for DG service tiles on every dashboard.
   kc4: rules with slicer/values set the value in the page's filter dropdown instead of clicking a bar, so a tile click
        ADDS to filters already applied (e.g. Equipment = AC, then NW WIP). Falls back to the bar click if the
        dropdown level is not on the page. Same tile again = that filter removed.
   kc8 (25-Nov-2026): DG DASHBOARD rules (slicer + clear = remove all filters); waits/polls cut ~4x so a click
        applies in well under a second. */
(function () {
  "use strict";
  var MAP = {
    // EQUIPMENT DASHBOARD
    // slicer = the filter-dropdown level + values to tick; it ADDS to filters already set (a chart bar click replaces them)
    "942f8de3-75de-4791-bda6-4dc39ec02430": {
      "Open issues":    { slicer: /^NW status$/i,  values: /NW\s*-\s*(PENDING|WIP)/i },
      "NW pending":     { chart: /NW status/i,  bar: /NW\s*-\s*PEN/i,  slicer: /^NW status$/i, values: /NW\s*-\s*PENDING/i },
      "NW WIP":         { chart: /NW status/i,  bar: /NW\s*-\s*WIP/i,  slicer: /^NW status$/i, values: /NW\s*-\s*WIP/i },
      "Done issues":    { chart: /NW status/i,  bar: /NW\s*-\s*DONE/i, slicer: /^NW status$/i, values: /NW\s*-\s*DONE/i },
      "Stores with NW": { slicer: /^NW status$/i,  values: /NW\s*-\s*(PENDING|WIP)/i },
      "PMS filled":     { chart: /PMS status/i, bar: /^FILLED$/i,     slicer: /^PMS status$/i, values: /^FILLED$/i },
      "PMS not filled": { chart: /PMS status/i, bar: /^NOT FILLED$/i, slicer: /^PMS status$/i, values: /^NOT FILLED$/i },
      "PMS gap stores": { chart: /PMS status/i, bar: /^NOT FILLED$/i, slicer: /^PMS status$/i, values: /^NOT FILLED$/i },
      "DG service pending": { chart: /Equipment/i, bar: /^DG$/i,    slicer: /^Equipment$/i,  values: /^DG$/i }
    },
    // DG DASHBOARD (ADMIN library) - tables only, so every rule ticks the page's Parameter filter (25-Nov-2026, kc8)
    // clear = tile shows the whole data -> removes all filters on the page
    "76ee581a-8910-4b37-a471-442bb116055e": {
      // tab 1: DG Service Tracker (Parameter levels: Service status, Next service due, DG KVA, 2 DG store, Pending stage)
      "Gensets":            { clear: true },
      "Total Gensets":      { clear: true },
      "Stores":             { clear: true },
      "Service done":       { slicer: /^Service status$/i,   values: /^SERVICE DONE$/i },
      "Service done %":     { slicer: /^Service status$/i,   values: /^SERVICE DONE$/i },
      "Service done - not due": { slicer: /^Next service due$/i, values: /^NOT DUE$/i },
      "Service pending":    { slicer: /^Service status$/i,   values: /^SERVICE PENDING$/i },
      "Landlord service":   { slicer: /^Service status$/i,   values: /^DG SERVICE BY LANDLORD$/i },
      "Status blank":       { slicer: /^Service status$/i,   values: /^NOT UPDATED$/i },
      "Overdue":            { slicer: /^Next service due$/i, values: /^OVERDUE$/i },
      "Due soon":           { slicer: /^Next service due$/i, values: /^DUE SOON$/i },
      "Need action":        { slicer: /^Next service due$/i, values: /^(OVERDUE|DUE SOON|SERVICE PENDING)$/i },
      "2 DG stores":        { slicer: /^2 DG store$/i,       values: /^Y$/i },
      "Avg running hrs/day":{ clear: true },
      // tabs 2-3: KARMA diesel (Parameter levels: DG KVA, Genset no., Actual vs expected (+-20%))
      // kc14: diesel totals filter to the days the DG actually ran (NO RUN / NO DATA left out); Entries / Stores = all data
      "Days above 20%":     { slicer: /^Actual vs expected/i, values: /^ABOVE \+20%$/i },
      "Diesel ltr":         { slicer: /^Actual vs expected/i, values: /^(BELOW -20%|WITHIN 20%|ABOVE \+20%)$/i },
      "Diesel value":       { slicer: /^Actual vs expected/i, values: /^(BELOW -20%|WITHIN 20%|ABOVE \+20%)$/i },
      "Run hours":          { slicer: /^Actual vs expected/i, values: /^(BELOW -20%|WITHIN 20%|ABOVE \+20%)$/i },
      "Actual ltr/hr":      { slicer: /^Actual vs expected/i, values: /^(BELOW -20%|WITHIN 20%|ABOVE \+20%)$/i },
      "Expected ltr/hr (by KVA)": { slicer: /^Actual vs expected/i, values: /^(BELOW -20%|WITHIN 20%|ABOVE \+20%)$/i },
      "Entries":            { clear: true }
    },
    // GENSET SERVICE TRACKER-PAN INDIA (Admin > DG > MASTER > 1.5 DG MASTER, 30-Dec-2026): the DG DASHBOARD tiles on the routing
    // portal's tracker; a tile ticks its Parameter level and the Excel grid follows (pulse-bdrouting.js sends the filter into the frame)
    "846603a6-b505-594f-bae0-18d3c350cd8f": {
      "Gensets":            { clear: true },
      "Stores":             { clear: true },
      "Service done":       { slicer: /^Service status$/i,   values: /^SERVICE DONE$/i },
      "Service done %":     { slicer: /^Service status$/i,   values: /^SERVICE DONE$/i },
      "Service done - not due": { slicer: /^Next service due$/i, values: /^NOT DUE$/i },
      "Service pending":    { slicer: /^Service status$/i,   values: /^SERVICE PENDING$/i },
      "Landlord service":   { slicer: /^Service status$/i,   values: /^SERVICED BY LANDLORD$/i },
      "Status blank":       { slicer: /^Service status$/i,   values: /^NOT UPDATED$/i },
      "Overdue":            { slicer: /^Next service due$/i, values: /^OVERDUE$/i },
      "Due soon":           { slicer: /^Next service due$/i, values: /^DUE SOON$/i },
      "Need action":        { slicer: /^Next service due$/i, values: /^(OVERDUE|DUE SOON|SERVICE PENDING)$/i },
      "2 DG stores":        { slicer: /^2 DG store$/i,       values: /^Y$/i },
      "Avg running hrs/day":{ clear: true }
    },
    // ELECTRICITY DASHBOARD
    // kc19 (25-Nov-2026): same behaviour as DG DASHBOARD - Parameter filter, one tile at a time, other tiles hold their totals
    "b6f139ad-848d-4f65-9dcb-bcc90dd26b26": {
      "Total connections":      { clear: true },
      "Bill amount":            { clear: true },
      "No. of stores":          { clear: true },
      "Bills received":         { slicer: /^KPI status$/i, values: /^(2\. PROCESS PENDING|3\. PAYMENT PENDING|4\. PAID)$/i },
      "Processed":              { slicer: /^KPI status$/i, values: /^(3\. PAYMENT PENDING|4\. PAID)$/i },
      "Process Pending":        { slicer: /^KPI status$/i, values: /^2\. PROCESS PENDING$/i },
      "Process Pending Amount": { slicer: /^KPI status$/i, values: /^2\. PROCESS PENDING$/i },
      "Payment pending":        { slicer: /^KPI status$/i, values: /^3\. PAYMENT PENDING$/i },
      "Paid":                   { slicer: /^KPI status$/i, values: /^4\. PAID$/i },
      "Pending Bills":          { slicer: /^KPI status$/i, values: /^1\. PENDING BILLS$/i },
      "All Bills (FinanceHUB)": { slicer: /^Status tile \(FinanceHUB\)$/i, values: /^(PENDING|APPROVED|ON HOLD)$/i },
      "Pending (FinanceHUB)":   { slicer: /^Status tile \(FinanceHUB\)$/i, values: /^PENDING$/i },
      "Approved (FinanceHUB)":  { slicer: /^Status tile \(FinanceHUB\)$/i, values: /^APPROVED$/i },
      "Rejected (FinanceHUB)":  { slicer: /^Status tile \(FinanceHUB\)$/i, values: /^REJECTED$/i },
      "On Hold (FinanceHUB)":   { slicer: /^Status tile \(FinanceHUB\)$/i, values: /^ON HOLD$/i },
      "Due Soon (FinanceHUB)":  { slicer: /^Urgency \(FinanceHUB\)$/i, values: /^(Overdue|Due in 3 days|Due in 10 days)$/i }
    }
  };
  // rules for every dashboard (used when the report has no own rule for that tile) - DG service tile names
  var ANY = {
    "Service pending":   { chart: /Service status/i, bar: /SERVICE PEN/i },
    "Landlord DG":       { chart: /Service due hrs/i, bar: /LANDLORD/i },
    "Landlord service":  { chart: /Service due hrs/i, bar: /LANDLORD/i },
    "Due soon":          { chart: /Due status/i, byValue: true },          // its bar label is hidden -> match the bar showing the same number
    "Overdue":           { chart: /Due status/i, byValue: true },
    "Stores with 2 DG":  { chart: /2 DG/i, bar: /^Y$/i },
    "2 DG stores":       { chart: /2 DG/i, bar: /^Y$/i },
    "Not updated":       { chart: /Service status/i, bar: /NOT UPDATED/i },
    "Status blank":      { chart: /Service status/i, bar: /NOT UPDATED/i }
  };
  function ruleFor(tileTitle) {
    var own = (MAP[reportId()] || {})[tileTitle];
    if (own) return own;
    for (var k in ANY) if (tileTitle === k || tileTitle.indexOf(k + " (") === 0) return ANY[k];   // "Due soon (<=100 hrs / 30 days)"
    return null;
  }

  function txt(e) { return (e && e.textContent || "").replace(/\s+/g, " ").trim(); }
  function norm(s) { return s.replace(/^\s*\d+\s*[.)-]\s*/, "").toUpperCase(); }
  // view pages only ("/reports/dynamic/<id>"); the designer ("/<id>/edit") is left alone
  function reportId() { var m = /^\/reports\/dynamic\/([^\/?#]+)\/?$/.exec(location.pathname); return m ? decodeURIComponent(m[1]) : null; }

  // every chart card on the page with its bars: [{title, bars:[{label, el}]}]
  function charts() {
    var out = [], cards = document.querySelectorAll("main .card");
    for (var i = 0; i < cards.length; i++) {
      var h = cards[i].querySelector("header h3");
      var svg = null, ss = cards[i].querySelectorAll("svg");
      for (var k = 0; k < ss.length; k++) if (ss[k].querySelector("rect")) { svg = ss[k]; break; }
      if (!h || !svg) continue;
      var rects = svg.querySelectorAll("rect"), texts = [], ts = svg.querySelectorAll("text");
      for (var t = 0; t < ts.length; t++) {
        var s = txt(ts[t]); if (!s) continue;
        var bb = ts[t].getBBox ? ts[t].getBBox() : { x: 0, width: 0, y: 0 };
        texts.push({ s: s, cx: bb.x + bb.width / 2, y: bb.y, num: /^[\d.,\s]+\s*(K|L|Cr|%)?$/i.test(s) });
      }
      // a text belongs to a bar only if it sits within that bar's width (V2Pulse hides some labels when space is tight,
      // so "nearest label" would point at the wrong bar). Category label = non-number text; value label = number text.
      var bars = [];
      for (var r = 0; r < rects.length; r++) {
        var rc = rects[r], x0 = Number(rc.getAttribute("x")), w = Number(rc.getAttribute("width") || 0), label = null, value = null;
        for (var l = 0; l < texts.length; l++) {
          if (texts[l].cx < x0 || texts[l].cx > x0 + w) continue;
          if (texts[l].num) { if (value === null) value = texts[l].s; } else if (label === null) label = texts[l].s;
        }
        bars.push({ label: label || "", value: value, el: rc });
      }
      out.push({ title: txt(h), bars: bars });
    }
    return out;
  }

  function findBar(tileTitle, cs, tileValue) {
    var rule = ruleFor(tileTitle), i, j, hit = null, n = 0;
    cs = cs || charts();
    if (rule) {
      for (i = 0; i < cs.length; i++) if (rule.chart.test(cs[i].title))
        for (j = 0; j < cs[i].bars.length; j++) {
          var b = cs[i].bars[j];
          if (rule.byValue ? (tileValue && b.value === tileValue) : rule.bar.test(b.label)) { hit = b.el; n++; }
        }
      return n === 1 ? hit : null;                                        // never guess when two bars qualify
    }
    var want = norm(tileTitle);
    for (i = 0; i < cs.length; i++) for (j = 0; j < cs[i].bars.length; j++) {
      var lb = norm(cs[i].bars[j].label), cut = /…$/.test(lb);            // long labels are drawn cut short with "…"
      if (lb && (lb === want || (cut && want.indexOf(lb.replace(/…$/, "")) === 0))) return cs[i].bars[j].el;
    }
    return null;
  }

  function tileValue(card) { var v = card.querySelector(".num"); return v ? txt(v) : null; }

  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  async function waitFor(fn, ms) { for (var t = 0; t < ms; t += 40) { var v = fn(); if (v) return v; await sleep(40); } return null; }
  function visibleButtons() { return Array.prototype.filter.call(document.querySelectorAll("button"), function (b) { return b.offsetParent; }); }

  // Set the tile's values in the page's filter dropdown (e.g. "Parameter hierarchy" > "NW status").
  // Ticks exactly the matching values; if they are already the only ticked ones, unticks them (= toggle off).
  function anyOpen() {
    return document.querySelector("[role=listbox]") ||
           visibleButtons().some(function (b) { var t = txt(b); return t === "Done" || /^Next:/.test(t); });
  }
  async function closeAll() {                                              // Escape until no filter dropdown is open
    for (var k = 0; k < 5 && anyOpen(); k++) {
      document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      await sleep(60);
    }
  }
  // kc22: "Clear all" INSIDE the open Parameter dropdown clears only the Parameter filter (month, plant ... stay);
  // the page's own "Clear filters" button would clear every filter, so tiles never use it.
  function panelClearAll() {
    return visibleButtons().filter(function (b) { return txt(b) === "Clear all" && b.closest(".absolute") && b.closest(".toolbar"); })[0];
  }
  async function clearParam() {
    if (/:\s*All$/i.test(chipSig())) return;                              // nothing set on Parameter
    var head = visibleButtons().filter(function (b) { return /^Parameter hierarchy\s*:/i.test(txt(b)) && b.closest("main"); })[0];
    if (!head) return;
    await closeAll();
    head.click();
    var ca = await waitFor(panelClearAll, 2000);
    if (ca) { ca.click(); await sleep(100); }
    var d = visibleButtons().filter(function (b) { return txt(b) === "Done"; })[0];
    if (d) d.click();
    await sleep(80); await closeAll();
  }
  async function applySlicer(rule, clearFirst) {
    // only the "... hierarchy: X" dropdown buttons - never the active filter chips ("Equipment: AC x"), which remove a filter
    var heads = visibleButtons().filter(function (b) { return /^\S.*hierarchy\s*:/i.test(txt(b)) && b.closest("main"); });
    heads.sort(function (a, b) { return (/^Parameter/i.test(txt(b)) ? 1 : 0) - (/^Parameter/i.test(txt(a)) ? 1 : 0); });   // Parameter first
    for (var h = 0; h < heads.length; h++) {
      await closeAll();                                                    // start from a closed state every time
      heads[h].click();
      var lvl = await waitFor(function () {
        return visibleButtons().filter(function (b) { return rule.slicer.test(txt(b)); })[0];
      }, 1500);
      if (!lvl) continue;                                                  // not in this dropdown - try the next
      if (clearFirst) {                                                    // previous tile's Parameter filter off, in the same dropdown visit
        var pca = panelClearAll();
        if (pca) { pca.click(); await sleep(150); }
      }
      var hasWant = function () {                                          // THIS level's values are showing (one of them matches)
        var ls = Array.prototype.slice.call(document.querySelectorAll("[role=listbox] label"));
        return ls.some(function (l) { return rule.values.test(txt(l)); }) ? ls : null;
      };
      // kc11: the dropdown ignores a level click made the instant it opens (only the default level worked) ->
      // wait until its value list has rendered, click the level, and click it again if the values did not switch.
      await waitFor(function () { return document.querySelector("[role=listbox] label"); }, 1500);
      await sleep(120);
      var labels = hasWant();
      for (var tries = 0; !labels && tries < 4; tries++) {
        var lv = visibleButtons().filter(function (b) { return rule.slicer.test(txt(b)); })[0] || lvl;
        lv.click();
        labels = await waitFor(hasWant, tries < 3 ? 700 : 6000);
      }
      if (!labels) { await closeAll(); return false; }
      var want = labels.filter(function (l) { return rule.values.test(txt(l)); });
      if (!want.length) { await closeAll(); return false; }
      var onlyWantOn = labels.every(function (l) { var c = l.querySelector("input"); return c && (c.checked === (want.indexOf(l) >= 0)); });
      if (onlyWantOn) {                                                    // same tile again -> remove just this filter
        var clr = visibleButtons().filter(function (b) { return /^Clear\s+(?!all)/i.test(txt(b)); })[0];
        if (clr) { clr.click(); await sleep(60); }
        else labels.forEach(function (l) { var c = l.querySelector("input"); if (c && c.checked) c.click(); });
        var d0 = visibleButtons().filter(function (b) { return txt(b) === "Done"; })[0];
        if (d0) d0.click();
        await sleep(80); await closeAll();
        return true;
      }
      labels.forEach(function (l) {
        var c = l.querySelector("input"); if (!c) return;
        var target = onlyWantOn ? false : want.indexOf(l) >= 0;
        if (c.checked !== target) c.click();
      });
      await sleep(40);
      var done = visibleButtons().filter(function (b) { return txt(b) === "Done"; })[0];
      if (done) done.click();
      await sleep(80); await closeAll();
      return true;
    }
    await closeAll();
    return false;
  }

  var busy = false, lastTile = "", lastFilterOnly = false, lastErr = "", lastClick = "";   // lastFilterOnly: the page's only filter is the last tile's

  // kc17 HOLD TILES (EXCLUSIVE reports): a tile click filters the tables, but every tile keeps showing its own
  // all-data number. The all-data numbers are remembered whenever the page shows no filter at all; while the only
  // filter is the one a tile set, each tile is shown with its remembered number and the clicked tile is outlined.
  // Any other filter change (the user's own dropdown pick, Clear filters) ends the hold and V2Pulse's own numbers show.
  var base = {}, frozen = null, cand = { key: "", sig: "", t: 0 };
  // read-only state for troubleshooting from the browser console: window.__kcState()
  window.__kcState = function () { return { ver: "kc21", lastClick: lastClick, busy: busy, warming: !!warming, warmedFor: warmedFor, lastTile: lastTile,
    frozen: frozen, baseKeys: Object.keys(base), chip: chipSig(), ctx: ctxSig(), lastErr: lastErr }; };
  // filter buttons of the page toolbar ("Bill month: All", "Plant hierarchy: All", "Parameter hierarchy: X")
  function heads() {
    return visibleButtons().filter(function (b) { return b.closest("main") && b.closest(".toolbar") && /^[A-Za-z][^:]{1,40}:\s*\S/.test(txt(b)); });
  }
  function chipSig() {                                                   // the Parameter filter (the one tiles set)
    return heads().filter(function (b) { return /^Parameter hierarchy\s*:/i.test(txt(b)); }).map(function (b) { return txt(b); }).join("|");
  }
  function ctxSig() {                                                    // every other filter (month, plant ...)
    return heads().filter(function (b) { return !/^Parameter hierarchy\s*:/i.test(txt(b)); }).map(function (b) { return txt(b); }).join("|");
  }
  function noFilter() { var s = chipSig(); return !!s && /:\s*All$/i.test(s); }
  function tileCards() {
    return Array.prototype.filter.call(document.querySelectorAll("main .card"), function (c) { return !c.querySelector("header h3") && c.querySelector(".num"); });
  }
  function holdTiles() {
    if (!EXCLUSIVE[reportId()]) return;
    var key = pageKey() + "#" + ctxSig(), cards = tileCards();           // remembered numbers are per tab AND per other filters
    // wait until every TILE has its number (slow tables further down may still be loading - kc23)
    if (Array.prototype.some.call(document.querySelectorAll("main .card"), function (c) { return !c.querySelector("header h3") && c.querySelector(".skeleton"); })) return;
    if (noFilter()) {                                                     // remember the all-data numbers of this tab
      var m = {};
      cards.forEach(function (c) { var v = c.querySelector(".num"); var s = v.nextElementSibling;
        m[txt(v.previousElementSibling)] = { num: txt(v), sub: s ? txt(s) : "" }; });
      // kc20: V2Pulse animates the numbers (counts up) - remember them only once they read the same 700 ms apart
      var sig = JSON.stringify(m);
      if (cards.length && !(frozen && frozen.key === key)) {
        if (cand.key === key && cand.sig === sig && Date.now() - cand.t >= 650) base[key] = m;
        else if (cand.key !== key || cand.sig !== sig) { cand = { key: key, sig: sig, t: Date.now() }; setTimeout(holdTiles, 750); }
        else setTimeout(holdTiles, 200);
      }
      if (frozen && frozen.chips !== null) frozen = null;                // the filter was there and is gone -> stop holding
    }
    if (frozen && frozen.chips === null && frozen.key === key && !noFilter() && !anyOpen()) frozen.chips = chipSig();   // label settled
    var active = frozen && frozen.key === key && (frozen.chips === null || frozen.chips === chipSig()) && base[key];
    if (frozen && !active && frozen.key === key && !busy) frozen = null;   // the user changed the filters -> stop holding
    cards.forEach(function (c) {
      var v = c.querySelector(".num"), s = v.nextElementSibling, t = txt(v.previousElementSibling);
      if (active && base[key][t]) {
        if (txt(v) !== base[key][t].num) v.textContent = base[key][t].num;
        if (s && txt(s) !== base[key][t].sub) s.textContent = base[key][t].sub;
        c.style.outline = t === frozen.title ? "2px solid #2563eb" : "";
      } else if (c.style.outline) c.style.outline = "";
    });
  }
  var EXCLUSIVE = { "76ee581a-8910-4b37-a471-442bb116055e": true,       // DG DASHBOARD: one tile filter at a time (kc10)
                    "b6f139ad-848d-4f65-9dcb-bcc90dd26b26": true,      // ELECTRICITY DASHBOARD (kc19)
                    "846603a6-b505-594f-bae0-18d3c350cd8f": true };    // GENSET SERVICE TRACKER-PAN INDIA (30-Dec-2026)
  async function onTileClick(ev) {
    var tile = ev.currentTarget, nv = tile.querySelector(".num");
    // kc21: read the title live - V2Pulse can reuse a tile element for another tile, so a stored title can be stale
    var title = (nv && txt(nv.previousElementSibling)) || tile.getAttribute("data-kc-title"), rule = ruleFor(title);
    ev.preventDefault(); ev.stopPropagation();
    lastClick = title + (rule ? " -> " + String(rule.slicer || "") + " " + String(rule.values || (rule.clear ? "clear" : "")) : " (no rule)");
    if (busy) return;
    busy = true;
    try {
      if (warming) { try { await warming; } catch (e) { /* ignore */ } }   // let the background warm-up close its dropdown first
      var clearBtn = function () { return visibleButtons().filter(function (b) { return /^Clear (all|filters)$/i.test(txt(b)) && b.closest("main"); })[0]; };
      if (rule && rule.clear) {                                              // "whole data" tile -> remove the tile (Parameter) filter
        if (EXCLUSIVE[reportId()]) await clearParam();
        else { var ca = clearBtn(); if (ca) ca.click(); }
        lastTile = ""; frozen = null; holdTiles();
        return;
      }
      // reports listed in EXCLUSIVE: a tile REPLACES the previous tile's filter; the same tile again clears it
      if (rule && rule.slicer && EXCLUSIVE[reportId()]) {
        var again = lastTile === reportId() + "|" + title, cb = clearBtn();
        var prev = lastTile ? ruleFor(lastTile.split("|").slice(1).join("|")) : null;
        // same filter level as the previous tile -> the dropdown just swaps the ticked values (one reload, not two)
        var sameLevel = !again && prev && prev.slicer && String(prev.slicer) === String(rule.slicer) && lastFilterOnly;
        // another tile with exactly the same filter (e.g. Diesel ltr -> Run hours): it is already applied, keep it
        if (sameLevel && String(prev.values) === String(rule.values)) { lastTile = reportId() + "|" + title; if (frozen) frozen.title = title; holdTiles(); return; }
        lastTile = again ? "" : reportId() + "|" + title;
        lastFilterOnly = !again;
        if (again) { await clearParam(); frozen = null; holdTiles(); return; }  // same tile again -> its filter off, month etc. kept
        var okApplied = await applySlicer(rule, !sameLevel && !/:\s*All$/i.test(chipSig()));
        frozen = okApplied ? { key: pageKey() + "#" + ctxSig(), title: title, chips: null } : null;
        holdTiles();
        return;
      }
      if (rule && rule.slicer && await applySlicer(rule)) return;            // stacks with other filters
      var bar = findBar(title, null, tileValue(tile));                       // fallback: chart bar (replaces chart filter)
      if (bar) bar.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, view: window }));
    } catch (e) { lastErr = String(e && e.message || e); } finally { busy = false; }
  }

  // kc13 WARM-UP: the first time a filter level is opened on a page, V2Pulse first fetches that level's value list
  // (1.5-8 s while the page is still loading) and only then can a value be ticked. Once the page has finished
  // loading, open every level the page's tiles use with the dropdown panel made invisible, so those lists are
  // fetched and kept by V2Pulse in advance; a tile click then only ticks a value. Runs once per page/tab, only
  // for EXCLUSIVE reports, and is skipped as soon as the user is busy with a dropdown or a tile.
  var warmedFor = "", warming = null;
  (function () { var st = document.createElement("style");
    st.textContent = ".kc-warm > .absolute{opacity:0!important;pointer-events:none!important}"; (document.head || document.documentElement).appendChild(st); })();
  function pageKey() { return location.pathname + location.search; }
  async function warm() {
    var rid = reportId(), rules = MAP[rid] || {}, key = pageKey();
    var levels = [];
    for (var k in rules) {                                                 // levels used by tiles on THIS tab
      var r = rules[k]; if (!r.slicer) continue;
      var onPage = document.querySelector('main .card[data-kc-title="' + k.replace(/"/g, '\\"') + '"]');
      if (onPage && !levels.some(function (x) { return String(x.slicer) === String(r.slicer); })) levels.push(r);
    }
    if (!levels.length) { warmedFor = key; return; }
    var head = visibleButtons().filter(function (b) { return /^Parameter hierarchy\s*:/i.test(txt(b)) && b.closest("main"); })[0];
    if (!head || anyOpen()) return;
    var wrap = head.parentElement;
    wrap.classList.add("kc-warm");
    try {
      head.click();
      await waitFor(function () { return document.querySelector("[role=listbox] label"); }, 4000);
      for (var i = 0; i < levels.length; i++) {
        if (pageKey() !== key) break;
        var rule = levels[i];
        var has = function () { return Array.prototype.some.call(document.querySelectorAll("[role=listbox] label"), function (l) { return rule.values.test(txt(l)); }); };
        if (has()) continue;
        for (var t = 0; t < 3 && !has(); t++) {
          var lv = visibleButtons().filter(function (b) { return rule.slicer.test(txt(b)); })[0];
          if (!lv) break;
          lv.click();
          await waitFor(has, t < 2 ? 1500 : 5000);
        }
      }
    } catch (e) { /* never break the page */ }
    finally {
      for (var n = 0; n < 4 && anyOpen(); n++) { document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); await sleep(60); }
      wrap.classList.remove("kc-warm");
    }
    warmedFor = key;
  }
  function maybeWarm() {
    if (!EXCLUSIVE[reportId()] || warming || busy || warmedFor === pageKey()) return;
    if (document.querySelector("main .card .skeleton") || anyOpen()) return;     // page still loading / user in a dropdown
    if (!document.querySelector('main .card[data-kc="1"]')) return;
    warming = warm().finally(function () { warming = null; });
  }

  var lastSig = "";
  function run() {
    if (!reportId()) { lastSig = ""; return; }
    setTimeout(maybeWarm, 600);
    try { holdTiles(); } catch (e) { /* never break the page */ }
    var cards = document.querySelectorAll("main .card");
    // nothing new on the page since the last pass -> do nothing (keeps the page light)
    var sig = location.pathname + "|" + cards.length + "|" + document.querySelectorAll("main .card .num").length + "|" +
              document.querySelectorAll("main .card svg rect").length + "|" + document.querySelectorAll("main .card .skeleton").length + "|" +
              document.querySelectorAll('[data-kc="1"]').length;            // tiles redrawn after a filter lose their link -> count drops -> re-link
    if (sig === lastSig) return;
    lastSig = sig;
    var cs = charts();
    for (var i = 0; i < cards.length; i++) {
      var c = cards[i];
      if (c.querySelector("header h3")) continue;                       // charts / tables have a header; tiles do not
      var v = c.querySelector(".num"); if (!v) continue;
      var title = txt(v.previousElementSibling);
      if (!title) continue;
      var r0 = ruleFor(title);
      var ok = !!(r0 && (r0.slicer || r0.clear)) || !!findBar(title, cs, txt(v));
      if (ok && c.getAttribute("data-kc") === "1" && c.getAttribute("data-kc-title") !== title) c.setAttribute("data-kc-title", title);
      if (ok && c.getAttribute("data-kc") !== "1") {
        c.setAttribute("data-kc", "1"); c.setAttribute("data-kc-title", title);
        c.style.cursor = "pointer"; c.title = "Click to filter the dashboard (click again to clear)";
        c.addEventListener("click", onTileClick);
      } else if (!ok && c.getAttribute("data-kc") === "1") {
        c.removeAttribute("data-kc"); c.style.cursor = ""; c.removeAttribute("title");
        c.removeEventListener("click", onTileClick);
      }
    }
  }

  var timer = 0;
  function sched() { if (timer) return; timer = setTimeout(function () { timer = 0; try { run(); } catch (e) { /* never break the page */ } }, 150); }
  function start() { new MutationObserver(sched).observe(document.body, { childList: true, subtree: true }); sched(); }
  if (window.__kcOn) return; window.__kcOn = true;
  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
})();
