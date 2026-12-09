/* pulse-tnagap.js - 28-Nov-2026 Pinku ("T&A GAP REPORT - PARAMETER WISE": hide the Total row, attractive UI).
   Only on the dynamic report 92ae0cc5 (B&M > T&A). Static add-on, no server change.
   - "Rows by" grid: Total row hidden (one PO breaks several parameters, so adding them up double counts);
     navy headings; each parameter row tinted by its group (acceptance / overdue / revalidation / production / ASN-logistics
     / TNA update) with a coloured left bar; degree-range rows get a severity chip 1-5 green -> > 20 red; COUNT (POs) bold.
   - "Parameter x range" grids: heat colours by value (white -> red), TTL / headings navy.
   - KPI tiles: coloured top strip.
   - Grid card shrinks to the table (no blank space), as pulse-srmgrc.js.
   Loaded from static/index.html: <script defer src="/assets/pulse-tnagap.js?v=..."></script>. Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulseTnaGap) return;
  window.__pulseTnaGap = true;
  var RID = "92ae0cc5";
  // parameter number -> [group name, strong colour, light tint]
  function grp(n) {
    if (n === 1) return ["PO ACCEPTANCE", "#2563EB", "#EAF1FE"];
    if (n === 2) return ["CAPACITY", "#9333EA", "#F5EDFE"];
    if (n === 18) return ["PRODUCTION", "#0F766E", "#E6F5F3"];
    if (n === 24 || n === 25) return ["SHORT / EXCESS", "#BE185D", "#FCEAF3"];
    if (n >= 26 && n <= 29) return ["DELIVERY COMPLIANCE", "#4D7C0F", "#EEF6E4"];
    if (n === 3) return ["OVERDUE", "#DC2626", "#FDECEC"];
    if (n === 4) return ["REVALIDATION", "#7C3AED", "#F2ECFE"];
    if (n >= 5 && n <= 13) return ["PRODUCTION", "#0F766E", "#E6F5F3"];
    if (n === 17) return ["COMPLIANCE", "#B45309", "#FDF3E4"];
    if (n >= 14 && n <= 22) return ["ASN / LOGISTICS", "#0369A1", "#E6F2FA"];
    return ["TNA UPDATE", "#475569", "#EEF1F5"];
  }
  // degree range chip colours by its leading number (0 = earlier, 1 = 1-5 ... 5 = > 20)
  var SEV = { "0": ["#E2E8F0", "#334155"], "1": ["#DCFCE7", "#166534"], "2": ["#FEF9C3", "#854D0E"], "3": ["#FFEDD5", "#9A3412"],
    "4": ["#FED7AA", "#9A3412"], "5": ["#FEE2E2", "#991B1B"], "T": ["#DBEAFE", "#1E3A8A"] };
  var CSS =
    "html.tnagap table.data.tree{font-family:Calibri,'Segoe UI',Arial,sans-serif;border-collapse:separate;border-spacing:0}" +
    "html.tnagap table.data.tree th,html.tnagap table.data.tree td{border-right:1px solid #D5DDEB!important;border-bottom:1px solid #D5DDEB!important}" +
    "html.tnagap table.data.tree thead th{background:#0F1E4A!important;color:#fff!important;font-weight:700;letter-spacing:.3px}" +
    "html.tnagap table.data.tree thead th *{color:inherit!important}" +
    "html.tnagap table.data.tree thead tr:first-child th{background:#1E3A8A!important}" +
    "html.tnagap table.data.tree tbody tr.tg-total{display:none}" +
    "html.tnagap table.data.tree tbody tr.tg-p td{font-weight:700;color:#0F172A;background:var(--tg-l)!important}" +
    "html.tnagap table.data.tree tbody tr.tg-p td:first-child{box-shadow:inset 5px 0 0 var(--tg-c)}" +
    "html.tnagap table.data.tree:not(.tg-xlt) tbody tr.tg-p td:nth-child(2){color:var(--tg-c);font-size:1.05em}" +
    "html.tnagap table.data.tree.tg-xlt tbody tr td.tg-cnt{font-weight:800;color:var(--tg-c)}" +
    "html.tnagap table.data.tree.tg-xlt tbody tr.tg-p td.tg-cnt{font-size:1.05em}" +
    "html.tnagap table.data.tree.tg-xlt tbody tr.tg-p td{font-size:11.5px}" +
    "html.tnagap table.data.tree.tg-xlt thead th.tg-cnth{background:#B45309!important}" +
    // Excel outline bar over the column groups ([-] / [+] box, line across the group, end tick)
    "html.tnagap table.data.tree.tg-xlt thead th.tg-ol,html.tnagap table.data.tree.tg-xlt thead th.tg-ol0{background:#F8FAFF!important;border-left:0!important;border-right:0!important;height:26px;padding:0 4px!important;text-align:left!important;position:relative}" +
    "html.tnagap table.data.tree.tg-xlt thead th.tg-ol::before{content:'';position:absolute;left:14px;right:8px;top:50%;border-top:2px solid var(--ol)}" +
    "html.tnagap table.data.tree.tg-xlt thead th.tg-ol::after{content:'';position:absolute;right:8px;top:calc(50% - 6px);height:12px;border-right:2px solid var(--ol)}" +
    "html.tnagap table.data.tree.tg-xlt thead th.tg-ol:has(.th-btn[aria-expanded=false])::before,html.tnagap table.data.tree.tg-xlt thead th.tg-ol:has(.th-btn[aria-expanded=false])::after{display:none}" +
    "html.tnagap table.data.tree.tg-xlt thead th.tg-ol .th-btn{position:relative;z-index:1;font-size:0!important;display:inline-flex;align-items:center;gap:6px;background:#F8FAFF;padding:0 6px 0 2px;cursor:pointer}" +
    "html.tnagap table.data.tree.tg-xlt thead th.tg-ol .th-btn::before{content:'\\2212';display:inline-block;width:16px;height:16px;line-height:13px;text-align:center;font-size:14px;font-weight:800;color:var(--ol);background:#fff;border:1.5px solid var(--ol);border-radius:3px;box-shadow:0 1px 2px rgba(15,30,74,.15)}" +
    "html.tnagap table.data.tree.tg-xlt thead th.tg-ol .th-btn[aria-expanded=false]::before{content:'+';background:var(--ol);color:#fff}" +
    "html.tnagap table.data.tree.tg-xlt thead th.tg-ol .th-btn::after{content:attr(data-band);font-size:10.5px;font-weight:800;letter-spacing:.5px;color:var(--ol);background:#F8FAFF;padding:0 4px}" +
    "html.tnagap table.data.tree.tg-xlt thead th.tg-ol .th-btn:hover::before{transform:scale(1.12)}" +
    "html.tnagap table.data.tree.tg-xlt thead tr.tg-noband{display:none!important}" +
    "html.tnagap table.data.tree.tg-xlt thead th.tg-ol .th-btn.tg-nofold{pointer-events:none;cursor:default;padding-left:6px}" +
    "html.tnagap table.data.tree.tg-xlt thead th.tg-ol .th-btn.tg-nofold::before{display:none!important}" +
    "html.tnagap table.data.tree.tg-xlt thead th.tg-ol:has(.tg-nofold)::after{display:none}" +
    // grouping column = DEGREE RANGE 110 | VENDOR 250 | PO NO 130 (= 490 px); S.NO / GAP PARAMETER are own columns now
    "html.tnagap table.data.tree.tg-xlt td.tg-lab,html.tnagap table.data.tree.tg-xlt thead th:first-child{position:static!important}" +
    "html.tnagap table.data.tree.tg-xlt td.tg-lab{overflow:hidden;" +
      "background-image:linear-gradient(90deg,transparent 109px,#BFBFBF 109px,#BFBFBF 110px,transparent 110px)," +
      "linear-gradient(90deg,transparent 359px,#BFBFBF 359px,#BFBFBF 360px,transparent 360px)!important}" +
    "html.tnagap table.data.tree.tg-xlt td.tg-d0{padding-left:4px!important}" +
    "html.tnagap table.data.tree.tg-xlt td.tg-d1{padding-left:4px!important}" +
    "html.tnagap table.data.tree.tg-xlt td.tg-d2{padding-left:114px!important}" +
    "html.tnagap table.data.tree.tg-xlt td.tg-d3{padding-left:364px!important}" +
    "html.tnagap table.data.tree.tg-xlt .tg-hide-o,html.tnagap table.data.tree.tg-xlt .tg-grp,html.tnagap table.data.tree.tg-xlt .tg-sno,html.tnagap table.data.tree.tg-xlt .tg-pname{display:none!important}" +
    "html.tnagap table.data.tree.tg-xlt td.tg-d1 .tg-cellx,html.tnagap table.data.tree.tg-xlt td.tg-d1 .tg-chip{display:inline-block;width:82px;text-align:center}" +
    "html.tnagap table.data.tree.tg-xlt td.tg-d2 .tg-cellx{display:inline-block;max-width:222px;overflow:hidden;text-overflow:ellipsis;vertical-align:middle}" +
    "html.tnagap table.data.tree.tg-xlt td.tg-d3 .tg-cellx{display:inline-block;max-width:104px;overflow:hidden;text-overflow:ellipsis;vertical-align:middle}" +
    "html.tnagap table.data.tree.tg-xlt th.tg-labh{font-size:0!important;padding:0!important;vertical-align:bottom}" +
    "html.tnagap table.data.tree.tg-xlt th.tg-labh>*:not(.tg-hcols){display:none!important}" +
    "html.tnagap table.data.tree.tg-xlt .tg-hcols{display:flex;align-items:stretch;height:100%;min-height:44px}" +
    "html.tnagap table.data.tree.tg-xlt .tg-hcols span{display:flex;align-items:center;justify-content:center;text-align:center;padding:2px 4px;box-sizing:border-box;border-right:1px solid #A6A6A6;font:700 11px Calibri,'Segoe UI',Arial,sans-serif;color:#000}" +
    "html.tnagap table.data.tree tbody tr.tg-p .tg-grp{display:inline-block;margin-left:8px;padding:1px 7px;border-radius:9px;font-size:10px;font-weight:700;letter-spacing:.3px;color:#fff;background:var(--tg-c);vertical-align:1px}" +
    "html.tnagap table.data.tree tbody tr.tg-r td:first-child{box-shadow:inset 5px 0 0 var(--tg-c)}" +
    "html.tnagap table.data.tree tbody tr.tg-r .tg-chip{display:inline-block;min-width:74px;text-align:center;padding:1px 8px;border-radius:10px;font-weight:700;background:var(--tg-sb);color:var(--tg-sf)}" +
    "html.tnagap table.data.tree tbody tr.tg-r td:nth-child(2){font-weight:700}" +
    "html.tnagap table.data.tree tbody tr.tg-d td:first-child{box-shadow:inset 5px 0 0 var(--tg-c)}" +
    "html.tnagap table.data.tree tbody tr.tg-z td{background:#FAFBFE}" +
    "html.tnagap table.data.tree tbody tr:hover td{background:#FFF8DC!important}" +
    "html.tnagap section.card:has(table.data.tree){border:1px solid #1E3A8A;box-shadow:0 6px 18px rgba(15,30,74,.12)}" +
    "html.tnagap table.tg-heat th{background:#0F1E4A!important;color:#fff!important}" +
    "html.tnagap table.tg-heat th *{color:inherit!important}" +
    "html.tnagap table.tg-heat td.tg-h{font-weight:700}" +
    "html.tnagap .tg-kpi{border-top:4px solid var(--tg-k)!important;background:linear-gradient(180deg,var(--tg-kl),#fff 70%)!important}" +
    // ===== Excel look of the Gap report tab (28-Nov, Pinku: "everything same like Excel") =====
    "html.tnagap table.data.tree.tg-xlt{font-family:Calibri,'Segoe UI',Arial,sans-serif;border-collapse:separate;border-spacing:0;background:#fff}" +
    "html.tnagap table.data.tree.tg-xlt thead tr:last-child th{background:#DDEBF7!important;color:#000!important;font:700 11px Calibri,'Segoe UI',Arial,sans-serif!important;letter-spacing:0;text-align:center!important;vertical-align:middle!important;white-space:normal!important;border:1px solid #A6A6A6!important;border-bottom:10px solid #E2EFDA!important;padding:2px 4px!important}" +
    "html.tnagap table.data.tree.tg-xlt thead tr:last-child th *{color:#000!important;justify-content:center}" +
    "html.tnagap table.data.tree.tg-xlt thead th.tg-cnth{background:#DDEBF7!important}" +
    "html.tnagap table.data.tree.tg-xlt tbody td{background:#fff!important;color:#000!important;font:700 11px Calibri,'Segoe UI',Arial,sans-serif!important;text-align:center!important;border:1px solid #BFBFBF!important;border-top:0!important;border-left:0!important;box-shadow:none!important;padding:2px 4px!important;white-space:normal!important;overflow-wrap:anywhere}" +
    "html.tnagap table.data.tree.tg-xlt tbody td.tg-lab{text-align:left!important;white-space:nowrap!important}" +
    "html.tnagap table.data.tree.tg-xlt tbody tr.tg-p td{border-top:1.5px solid #595959!important}" +
    "html.tnagap table.data.tree.tg-xlt tbody tr:hover td{background:#FFF2CC!important}" +
    "html.tnagap table.data.tree.tg-xlt .tg-chip{background:none!important;color:#000!important;padding:0!important;border-radius:0!important;min-width:0!important}" +
    "html.tnagap table.data.tree.tg-xlt td.tg-cnt{color:#000!important}" +
    "html.tnagap table.data.tree.tg-xlt tbody td button{color:#000!important}" +
    "html.tnagap section.card:has(table.tg-xlt){border:1px solid #A6A6A6;box-shadow:none}" +
    "html.tnagap section.card:has(table.tg-xlt) h2,html.tnagap section.card:has(table.tg-xlt) h3{display:inline-block;background:#FFFF00;color:#000;font:700 12px Calibri,'Segoe UI',Arial,sans-serif;padding:3px 10px;border:1px solid #BFBF00}" +
    "html.tnagap table.data.tree.tg-xlt.tg-flex{display:block!important;width:max-content!important}" +
    "html.tnagap table.data.tree.tg-xlt.tg-flex>thead,html.tnagap table.data.tree.tg-xlt.tg-flex>tbody{display:block!important}" +
    "html.tnagap table.data.tree.tg-xlt.tg-flex tr{display:flex!important}" +
    "html.tnagap table.data.tree.tg-xlt.tg-flex th,html.tnagap table.data.tree.tg-xlt.tg-flex td{box-sizing:border-box;display:flex;align-items:center;justify-content:center}" +
    "html.tnagap table.data.tree.tg-xlt.tg-flex td.tg-lab{justify-content:flex-start}" +
    "html.tnagap table.data.tree.tg-xlt.tg-flex thead th.tg-ol,html.tnagap table.data.tree.tg-xlt.tg-flex thead th.tg-ol0{justify-content:flex-start}" +
    // fixes 28-Nov 13:05 (Pinku screenshot): old label heading text showing, Total row back, rows tinted
    "html.tnagap table.data.tree.tg-xlt thead tr:last-child th.tg-labh{font-size:0!important;padding:0!important;border-bottom:10px solid #E2EFDA!important;align-items:stretch!important}" +
    "html.tnagap table.data.tree.tg-xlt thead tr:last-child th.tg-labh>*:not(.tg-hcols){display:none!important}" +
    "html.tnagap table.data.tree.tg-xlt thead tr:last-child th.tg-labh .tg-hcols{width:100%}" +
    "html.tnagap table.data.tree.tg-xlt.tg-flex tbody tr.tg-total{display:none!important}" +
    "html.tnagap table.data.tree.tg-xlt tbody tr td,html.tnagap table.data.tree.tg-xlt tbody tr.tg-p td,html.tnagap table.data.tree.tg-xlt tbody tr.tg-z td{background:#fff!important;box-shadow:none!important}" +
    "html.tnagap table.data.tree.tg-xlt tbody tr:hover td{background:#FFF2CC!important}" +
    "html.tnagap table.data.tree.tg-xlt thead tr:first-child th.tg-ol0{background:#fff!important}";
  var KPI = [["#1E3A8A", "#EEF2FF"], ["#0F766E", "#E6F5F3"], ["#B45309", "#FDF3E4"], ["#DC2626", "#FDECEC"], ["#7C3AED", "#F2ECFE"], ["#0369A1", "#E6F2FA"]];

  function on() { return location.pathname.indexOf("/reports/dynamic/" + RID) === 0; }
  function txt(el) { return String(el && el.textContent || "").replace(/^[▾▸›‹\s]+/, "").trim(); }

  // Gap report tab: the tree's label column = the grouping column DEGREE RANGE | VENDOR | PO NO (S.NO, GAP PARAMETER and the
  // other Excel columns are their own columns). Each level's text is indented into its sub-column; the tree keeps its buttons.
  var SPLIT_W = [110, 250, 130];
  function splitLabel(lab, depth) {
    for (var d = 0; d < 4; d++) lab.classList.toggle("tg-d" + d, d === depth);
    lab.classList.add("tg-lab");
    var o = lab.querySelector("span[title]"); if (!o) return;
    if (depth === 0) o.classList.add("tg-hide-o");          // the parameter row shows only its open button here
    else o.classList.add("tg-cellx");
  }
  // Excel column widths (px) by heading; the grouping column sits between STD DEGREE and COUNT, as in the Excel
  var XW = { "S.NO.": 46, "DEPT.": 52, "ATTRIBUTE": 92, "LOCATION": 72, "SUB DEPT.": 58, "SUBJECT": 170, "RPT SL NO": 56,
    "GAP PARAMETER": 290, "STD DEGREE": 74, "COUNT": 84, "QTY": 104, "HL": 52, "OWNERSHIP HL": 86, "SGT ACTION POINTS(HL)": 106, "RCA(HL)": 70 };
  var LAB_W = 490, FOLD_W = 44;
  function layoutXl(t) {
    var hd = t.tHead; if (!hd || !t.tBodies[0]) return;
    var hr = hd.rows[hd.rows.length - 1], top = hd.rows.length > 1 ? hd.rows[0] : null;
    var n = hr.cells.length, w = [], band = [];
    for (var i = 0; i < n; i++) {
      var c = hr.cells[i], k = txt(c).toUpperCase().replace(/[\s▲▼]+$/, "");
      w[i] = i === 0 ? LAB_W : (c.style.display === "none" ? 0 : (XW[k] || FOLD_W));
    }
    // which block (band) each heading column belongs to, from the outline row's colspans (cell 0 = over the grouping column)
    if (top) { var col = 1; for (var b = 1; b < top.cells.length; b++) { var tc = top.cells[b], sp = tc.colSpan || 1, nm = txt(tc).replace(/\s*\(\d+\)\s*$/, ""); for (var q = 0; q < sp; q++) band[col + q] = nm; col += sp; } }
    var labOrd = n * 10;
    for (var j = 1; j < n; j++) if (band[j] && !/PARAMETER DETAILS/i.test(band[j])) { labOrd = j * 10 - 5; break; }
    t.classList.add("tg-flex");
    function put(cell, ord, px) { if (!cell) return; cell.style.order = ord; if (cell.style.display === "none") return; cell.style.flex = "0 0 " + px + "px"; cell.style.width = px + "px"; cell.style.minWidth = px + "px"; cell.style.maxWidth = px + "px"; }
    for (var h = 0; h < n; h++) put(hr.cells[h], h === 0 ? labOrd : h * 10, w[h]);
    if (top) {
      put(top.cells[0], labOrd, LAB_W);
      var cc = 1;
      for (var bb = 1; bb < top.cells.length; bb++) { var cl = top.cells[bb], spn = cl.colSpan || 1, sum = 0; for (var z2 = 0; z2 < spn; z2++) sum += w[cc + z2] || 0; put(cl, cc * 10, sum); cc += spn; }
    }
    var rows = t.tBodies[0].rows, total = 0;
    for (var x = 0; x < n; x++) total += w[x];
    for (var r = 0; r < rows.length; r++) {
      var tr = rows[r];
      if (tr.cells.length === 1) { var only = tr.cells[0]; only.style.flex = "1 0 " + total + "px"; continue; }   // "Loading ..." rows
      for (var m = 0; m < tr.cells.length && m < n; m++) put(tr.cells[m], m === 0 ? labOrd : m * 10, w[m]);
    }
  }

  function paintTree(t) {
    var rows = t.tBodies[0] ? t.tBodies[0].rows : [];
    var cur = null, z = 0;
    // Gap report tab (Excel columns in a Rows-by tree): hide the sort helper column, blank "—" in text columns, mark COUNT
    var hd = t.tHead, hr = hd && hd.rows[hd.rows.length - 1], xi = { hide: -1, cnt: -1, qty: -1, text: {} };
    var TEXTH = { "S.NO.": 1, "GAP PARAMETER": 1, "DEPT.": 1, "ATTRIBUTE": 1, "LOCATION": 1, "DEPTT": 1, "SUB DEPT.": 1, "SUBJECT": 1, "RPT SL NO": 1, "STD DEGREE": 1, "HL": 1, "OWNERSHIP HL": 1, "SGT ACTION POINTS(HL)": 1, "RCA(HL)": 1 };
    var xlt = false;
    if (hr) for (var hc = 0; hc < hr.cells.length; hc++) {
      var hx = txt(hr.cells[hc]).toUpperCase().replace(/[\s▲▼]+$/, "");
      if (hx === "STD DEGREE") xlt = true;
      if (/^ROW ORD/.test(hx)) xi.hide = hc;
      if (/^QTY/.test(hx)) xi.qty = hc;
      if (/^COUNT$/.test(hx)) xi.cnt = hc;
      if (TEXTH[hx]) xi.text[hc] = 1;
    }
    // also when the PARAMETER DETAILS block is folded (STD DEGREE heading gone): the label heading starts "S.NO."
    if (!xlt && hr && hr.cells[0] && (/^S\.NO\./i.test(txt(hr.cells[0])) || hr.cells[0].classList.contains("tg-labh"))) xlt = true;
    t.classList.toggle("tg-xlt", xlt);
    if (xlt && hr.cells[0] && !hr.cells[0].querySelector(".tg-hcols")) {
      // 28-Nov (Pinku: "GAP PARAMETER > DEGREE RANGE > VENDOR > PO NO separate column"): one heading per level
      var h0 = hr.cells[0]; h0.classList.add("tg-labh");
      var hc2 = document.createElement("div"); hc2.className = "tg-hcols";
      ["DEGREE RANGE", "VENDOR", "PO NO"].forEach(function (n, k) { var sp = document.createElement("span"); sp.textContent = n; sp.style.width = SPLIT_W[k] + "px"; hc2.appendChild(sp); });
      h0.appendChild(hc2);
    }
    if (xlt) {
      // 28-Nov (Pinku: "expand columns same like Excel, as T&A - GRC PEND PO WISE"): the block heading row becomes an
      // Excel outline bar - [-] box + line over each column group, [+] when folded (click = the tree's own fold button)
      var trow = hd.rows[0];
      if (trow !== hr) for (var oc = 0; oc < trow.cells.length; oc++) {
        var oth = trow.cells[oc], ob = oth.querySelector("button.th-btn");
        if (oc === 0) { oth.classList.add("tg-ol0"); continue; }
        if (!ob) continue;
        var bn = ob.textContent.replace(/^[▾▸\s]+/, "").replace(/\s*\(\d+\)\s*$/, "").trim();
        if (bn === "SORT") continue;
        oth.classList.add("tg-ol");
        if (ob.getAttribute("data-band") !== bn) ob.setAttribute("data-band", bn);
        var ocol = /^GAP$/.test(bn) ? "#B45309" : /^HL$/.test(bn) ? "#0F766E" : "#1E3A8A";
        oth.style.setProperty("--ol", ocol);
        // 30-Nov (Pinku: "remove collapse column", keep HL): no folding - reopen a folded band once, bar = plain label
        if (ob.getAttribute("aria-expanded") === "false" && !ob.dataset.tgOpen) { ob.dataset.tgOpen = "1"; setTimeout(function (b) { return function () { b.click(); }; }(ob), 0); }
        ob.classList.add("tg-nofold"); ob.title = bn;
      }
      if (xi.hide >= 0) hr.cells[xi.hide].style.display = "none";
      var top = hd.rows[0]; if (top !== hr) for (var tb = 0; tb < top.cells.length; tb++) if (/^\W*SORT$/i.test(txt(top.cells[tb]))) top.cells[tb].style.display = "none";
      if (xi.cnt >= 0) hr.cells[xi.cnt].classList.add("tg-cnth");
      // 30-Nov (Pinku, Pictures\remove collpase.png): no band bar at all - hide the PARAMETER DETAILS / GAP / HL row
      // (bands stay open, see above) and the "opens a level · heading sorts · block heading folds" hint
      if (trow !== hr && !trow.classList.contains("tg-noband")) trow.classList.add("tg-noband");
      var card = t.parentElement; for (var up = 0; up < 8 && card && !/Rows by/.test(card.textContent.slice(0, 4000)); up++) card = card.parentElement;
      if (card) { var hs = card.querySelectorAll("span,div,p,small"); for (var hi = 0; hi < hs.length; hi++) { var he = hs[hi]; if (!he.children.length && /opens a level/.test(he.textContent) && he.style.display !== "none") he.style.display = "none"; } }
    }
    for (var r = 0; r < rows.length; r++) {
      var tr = rows[r], lab = tr.cells[0]; if (!lab) continue;
      var s = txt(lab);
      if (r === 0 && /^Total$/i.test(s)) { tr.classList.add("tg-total"); continue; }
      if (tr.cells.length < 2) continue;
      if (xlt) {
        if (xi.hide >= 0 && tr.cells[xi.hide]) tr.cells[xi.hide].style.display = "none";
        if (xi.cnt >= 0 && tr.cells[xi.cnt]) tr.cells[xi.cnt].classList.add("tg-cnt");
        for (var tk in xi.text) { var tcx = tr.cells[+tk]; if (tcx && tcx.textContent.trim() === "—") tcx.textContent = ""; }
        var qcx = xi.qty >= 0 ? tr.cells[xi.qty] : null, ccx = xi.cnt >= 0 ? tr.cells[xi.cnt] : null;
        if (qcx && /\.\d+$/.test(qcx.textContent.trim())) { var qv = parseFloat(qcx.textContent.replace(/,/g, "")); if (isFinite(qv)) qcx.textContent = Math.round(qv).toLocaleString("en-IN"); }
        if (qcx && ccx && qcx.textContent.trim() === "—" && /^(0|—)$/.test(ccx.textContent.trim())) { qcx.textContent = ""; ccx.textContent = ""; ccx.title = "Not in the GRC pending master"; tr.style.opacity = "0.75"; }
      }
      // level from the tree's own inline indent (8 + 18 x level); the CSS below re-indents the Gap report tab
      var ip = parseFloat(lab.style.paddingLeft);
      var pad = isFinite(ip) ? ip : (parseFloat(getComputedStyle(lab).paddingLeft) || 0);
      var depth = Math.max(0, Math.round((pad - 8) / 18));
      if (xlt) splitLabel(lab, depth);
      tr.classList.remove("tg-p", "tg-r", "tg-d", "tg-z");
      // parameter rows: "01. NAME (> 3)" (drill-down tab) or "1 · NAME" (Gap report tab, S.NO + rowLabel)
      var m = /^(\d{1,2})(?:\.\s|\s*·\s*)/.exec(s);
      if (depth === 0 && m) {
        cur = grp(parseInt(m[1], 10));
        tr.classList.add("tg-p");
        tr.style.setProperty("--tg-c", cur[1]); tr.style.setProperty("--tg-l", cur[2]);
        if (!lab.querySelector(".tg-grp")) { var b = document.createElement("span"); b.className = "tg-grp"; b.textContent = cur[0]; lab.appendChild(b); }
        z = 0;
        continue;
      }
      if (!cur) continue;
      tr.style.setProperty("--tg-c", cur[1]);
      // range rows: "1. 1-5" (drill-down tab) or plain "1-5" / "> 20" / "0 OR EARLIER" / "TTL" / "10% GAP" (Gap report tab)
      var rk = null, pm = /^(\d)\.\s/.exec(s);
      if (pm) rk = pm[1];
      else if (s === "TTL" || / GAP$/.test(s)) rk = "T";
      else if (/^0 OR/.test(s)) rk = "0";
      else if (/^1-/.test(s)) rk = "1";
      else if (/^(5-10|10-20)$/.test(s)) rk = "2";
      else if (/^10-15$/.test(s)) rk = "3";
      else if (/^15-/.test(s)) rk = "4";
      else if (/^>\s?\d/.test(s)) rk = "5";
      if (depth === 1 && rk) {
        tr.classList.add("tg-r");
        var sv = SEV[rk] || SEV.T;
        tr.style.setProperty("--tg-sb", sv[0]); tr.style.setProperty("--tg-sf", sv[1]);
        if (!lab.querySelector(".tg-chip")) {
          // wrap the label text node (keep the open/close button)
          var nodes = lab.childNodes;
          for (var i = nodes.length - 1; i >= 0; i--) {
            var nd = nodes[i];
            if (nd.nodeType === 3 && nd.textContent.trim()) {
              var c = document.createElement("span"); c.className = "tg-chip"; c.textContent = nd.textContent.trim().replace(/^\d\.\s*/, "");
              lab.replaceChild(c, nd); break;
            }
            if (nd.nodeType === 1 && !nd.querySelector("button") && nd.tagName !== "BUTTON" && nd.textContent.trim() === s) {
              nd.classList.add("tg-chip"); nd.textContent = s.replace(/^\d\.\s*/, ""); break;
            }
          }
        }
      } else {
        tr.classList.add("tg-d");
        if (z++ % 2 === 1) tr.classList.add("tg-z");
      }
    }
    if (xlt) layoutXl(t);
    fitCard(t);
  }

  function paintHeat(t) {
    t.classList.add("tg-heat");
    var tds = t.querySelectorAll("tbody td"), vals = [], max = 0;
    for (var i = 0; i < tds.length; i++) {
      var td = tds[i];
      if (td.cellIndex === 0) continue;
      var v = parseFloat(String(td.textContent).replace(/[^0-9.\-]/g, ""));
      var isTot = /total/i.test(txt(td.parentElement.cells[0])) || td === td.parentElement.lastElementChild && /total/i.test(txt(t.tHead && t.tHead.rows[t.tHead.rows.length - 1].lastElementChild));
      if (isFinite(v) && !isTot) { vals.push([td, v]); if (v > max) max = v; }
    }
    for (var k = 0; k < vals.length; k++) {
      var f = max > 0 ? Math.sqrt(vals[k][1] / max) : 0;   // sqrt so small cells still show
      var a = (0.08 + 0.72 * f).toFixed(3);
      vals[k][0].style.setProperty("background", "rgba(220,38,38," + a + ")", "important");
      vals[k][0].style.setProperty("color", f > 0.55 ? "#fff" : "#7F1D1D", "important");
      vals[k][0].classList.add("tg-h");
    }
  }

  function paintKpis() {
    var tiles = document.querySelectorAll("section.card"), n = 0;
    for (var i = 0; i < tiles.length; i++) {
      var c = tiles[i];
      if (c.querySelector("table,svg,canvas")) continue;
      if (c.getBoundingClientRect().height > 170) continue;   // KPI tiles are short cards with no table / chart
      var k = KPI[n++ % KPI.length];
      c.classList.add("tg-kpi"); c.style.setProperty("--tg-k", k[0]); c.style.setProperty("--tg-kl", k[1]);
    }
  }

  // ---------- 2nd report: "T&A GAP REPORT - FUNCTION WISE (EXCEL)" 554c7bc7 = the Excel sheet look ----------
  var RID_XL = "554c7bc7";
  var XCSS =
    "html.tnagapxl table.tgx{font-family:Calibri,'Segoe UI',Arial,sans-serif;font-size:12px;border-collapse:collapse}" +
    "html.tnagapxl table.tgx th,html.tnagapxl table.tgx td{border:1px solid #A6A6A6!important;text-align:center!important;font-weight:700;padding:3px 6px!important}" +
    "html.tnagapxl table.tgx thead th{background:#DDEBF7!important;color:#000!important;vertical-align:middle;white-space:normal;line-height:1.15}" +
    "html.tnagapxl table.tgx thead th *{color:#000!important;justify-content:center}" +
    "html.tnagapxl table.tgx .tgx-hide{display:none!important}" +
    "html.tnagapxl table.tgx tbody tr td{background:#fff!important;color:#000}" +
    "html.tnagapxl table.tgx tbody tr.tgx-ttl td{border-top:2px solid #595959!important}" +
    "html.tnagapxl table.tgx tbody tr.tgx-ttl td.tgx-par{text-align:left!important}" +
    "html.tnagapxl table.tgx tbody tr.tgx-na td{color:#7F7F7F!important;font-style:italic}" +
    "html.tnagapxl table.tgx tbody tr:hover td{background:#FFF8DC!important}" +
    "html.tnagapxl table.tgx .tgx-chip{display:inline-block;min-width:64px;padding:0 8px;border-radius:9px;background:var(--tg-sb);color:var(--tg-sf)}" +
    "html.tnagapxl table.tgx td.tgx-cnt{color:#1F3A93!important}" +
    "html.tnagapxl table.tgx td.tgx-par,html.tnagapxl table.tgx th.tgx-parh{white-space:normal!important;min-width:175px!important;max-width:270px;width:auto!important}" +
    "html.tnagapxl section.card:has(table.tgx) h2,html.tnagapxl section.card:has(table.tgx) h3{background:#FFFF00;color:#000;font-family:Calibri,Arial,sans-serif;font-weight:700;padding:3px 8px;margin:-2px -2px 6px;border:1px solid #BFBF00}";
  var XHEAD = ["HL", "OWNERSHIP HL", "SGT ACTION POINTS(HL)", "RCA(HL)"];
  // 28-Nov (Pinku: Gap report tab of 92ae0cc5 in the Excel format, with filters): the same Excel look now applies to any
  // flat table of this report that has the S.NO. + DEGREE RANGE headings (the removed 554c7bc7 report used it first).
  function onXl() { return on() || location.pathname.indexOf("/reports/dynamic/" + RID_XL) === 0; }
  function paintXl() {
    var root = document.documentElement;
    if (!onXl()) { root.classList.remove("tnagapxl"); return false; }
    root.classList.add("tnagapxl");
    if (!document.getElementById("tnagapxl-css")) { var s = document.createElement("style"); s.id = "tnagapxl-css"; s.textContent = XCSS; document.head.appendChild(s); }
    var ts = document.querySelectorAll("table.data:not(.tree)");
    for (var i = 0; i < ts.length; i++) {
      var t = ts[i], hr = t.tHead && t.tHead.rows[t.tHead.rows.length - 1]; if (!hr || !t.tBodies[0]) continue;
      var idx = {}, hide = [];
      for (var c = 0; c < hr.cells.length; c++) {
        var h = txt(hr.cells[c]).toUpperCase(); idx[h] = c;
        if (h === "P NO" || h === "ROW ORD") hide.push(c);
      }
      if (idx["DEGREE RANGE"] == null || idx["S.NO."] == null) continue;   // only the Excel-format table
      t.classList.add("tgx");
      hide.forEach(function (k) { hr.cells[k].classList.add("tgx-hide"); });
      if (!hr.querySelector(".tgx-add")) XHEAD.forEach(function (n) { var th = document.createElement("th"); th.className = "tgx-add"; th.textContent = n; hr.appendChild(th); });
      var rows = t.tBodies[0].rows, iS = idx["S.NO."], iR = idx["DEGREE RANGE"], iC = idx["COUNT"], iQ = idx["QTY"], iP = idx["GAP PARAMETER"], iSub = idx["SUBJECT"];
      for (var r = 0; r < rows.length; r++) {
        var tr = rows[r]; if (tr.cells.length < hr.cells.length - XHEAD.length) continue;
        hide.forEach(function (k) { if (tr.cells[k]) tr.cells[k].classList.add("tgx-hide"); });
        if (!tr.querySelector(".tgx-add")) for (var a = 0; a < XHEAD.length; a++) { var td = document.createElement("td"); td.className = "tgx-add"; tr.appendChild(td); }
        var rv0 = txt(tr.cells[iR]);
        var ttl = rv0 === "TTL" || / GAP$/.test(rv0) || (!tr.cells[iR].querySelector(".tgx-chip") && rv0 === "");
        if (tr.cells[iR].querySelector(".tgx-chip")) ttl = false;
        tr.classList.toggle("tgx-ttl", ttl);
        // range rows: S.NO .. STD DEGREE blank, as in the Excel (the values stay on the TTL row above)
        if (!ttl) for (var bc = 0; bc < iR; bc++) if (tr.cells[bc] && !tr.cells[bc].classList.contains("tgx-hide") && tr.cells[bc].textContent !== "") tr.cells[bc].textContent = "";
        if (iP != null) { tr.cells[iP].classList.add("tgx-par"); hr.cells[iP].classList.add("tgx-parh"); }
        if (iSub != null) { tr.cells[iSub].classList.add("tgx-par"); hr.cells[iSub].classList.add("tgx-parh"); }
        var cnt = tr.cells[iC], qty = tr.cells[iQ];
        var na = txt(qty) === "—" && (txt(cnt) === "0" || txt(cnt) === "—");
        tr.classList.toggle("tgx-na", na);
        if (na) { cnt.textContent = ""; if (qty) qty.textContent = ""; cnt.title = "Not in the GRC pending master"; }
        if (cnt) cnt.classList.add("tgx-cnt");
        if (qty && /\.\d+$/.test(txt(qty))) qty.textContent = txt(qty).replace(/\.\d+$/, "");
        var rc = tr.cells[iR], rv = txt(rc);
        if (!ttl && rv && !rc.querySelector(".tgx-chip")) {
          var key = /^0 OR/.test(rv) ? "0" : /^1-/.test(rv) ? "1" : /^(5-|10-20)/.test(rv) ? "2" : /^10-15/.test(rv) ? "3" : /^15-/.test(rv) ? "4" : /^>/.test(rv) ? "5" : "T";
          var sv = SEV[key]; var chip = document.createElement("span"); chip.className = "tgx-chip"; chip.textContent = rv;
          chip.style.setProperty("--tg-sb", sv[0]); chip.style.setProperty("--tg-sf", sv[1]); rc.textContent = ""; rc.appendChild(chip);
        }
      }
      fitCard(t);
    }
    return true;
  }

  // ---------- 28-Nov (Pinku: "same like the T&A - GRC PEND PO WISE grid"): the Gap report tab shows the MIS explorer
  // /mis/tna-gap-explorer (Excel grid: block headings + [+] outline, TOTAL / SUB TOTAL, filter row, Excel download) in its
  // table card, as pulse-grcclr.js does for GRC PEND. Only once the server frames that page (web.py list, after a V2Pulse
  // restart) and this viewer may read it (meta 200); otherwise the report's own grouped table stays.
  var GX_URL = "/mis/tna-gap-explorer?embed=1", gxOk = null;
  // tg22 (02-Dec-2026, Pinku: "on reload the old report page shows for at least 2 seconds"): the report drew its own grouped
  // table first; the grid frame came only after two server checks AND once the table existed (the card was found through
  // it), and the debounce below kept restarting while the report drew. Now (preview: viewers matching FL_PREVIEW, FL_ALL =
  // false): html.tgx-wait hides the old table at once with "Loading Excel grid...", the check result is remembered 12 h in
  // this browser (frame starts at once, re-checked in the background), the card is found by its title (no need to wait
  // for the table), the frame's own MIS menu / header are hidden as soon as its <head> exists, and later() is a throttle.
  var FL_ALL = true, FL_PREVIEW = /pinku/i,   /* 04-Dec-2026 Pinku: "visible every user" (tg27) */ MEKEY = "pulse.me.name", OKKEY = "pulse.tnagap.ok", OKTTL = 12 * 3600 * 1000;
  function lsGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function lsSet(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private window */ } }
  function flOn() { return FL_ALL || FL_PREVIEW.test(lsGet(MEKEY) || ""); }
  if (!FL_ALL && lsGet(MEKEY) === null) fetch("/api/v1/me", { credentials: "include" }).then(function (r) { return r.json(); })
    .then(function (j) { lsSet(MEKEY, String((j && j.user && j.user.display_name) || "")); }, function () { /* next load */ });
  function okSaved() { try { var v = JSON.parse(lsGet(OKKEY) || "null"); return v && Date.now() - v.at < OKTTL ? v.ok : null; } catch (e) { return null; } }
  if (flOn() && okSaved() === "y") gxOk = "y";
  var gxChecked = false;
  function gxRecheck() {
    if (gxChecked) return; gxChecked = true;
    Promise.all([
      fetch("/mis/tna-gap-explorer", { method: "GET", credentials: "same-origin", cache: "no-store" }).then(function (r) { return r.ok && /sameorigin/i.test(r.headers.get("x-frame-options") || ""); }),
      fetch("/api/v1/mis/tna-gap-explorer/meta", { credentials: "same-origin" }).then(function (r) { return r.ok; })
    ]).then(function (a) { var v = a[0] && a[1] ? "y" : "n"; lsSet(OKKEY, JSON.stringify({ ok: v, at: Date.now() })); gxOk = v; later(); },
      function () { if (gxOk !== "y") gxOk = "n"; later(); });
  }
  function gxWait(v) { document.documentElement.classList.toggle("tgx-wait", !!v); }
  if (flOn()) {
    var wcss = document.createElement("style"); wcss.id = "tnagap-wait-css";
    wcss.textContent =
      // tg25 (03-Dec-2026, Pinku: "divide width equally"): the "Gap value" tile was removed, leaving 5 KPI tiles on the
      // report's 12-column grid (spans 3/3/2/2/2). A grid holding ONLY tiles (the KPI row) gets one equal column per tile;
      // grids that also hold other cards (PO list: "Last refreshed" is tagged tg-kpi too) keep their layout.
      "html.tnagap .grid:has(>section.tg-kpi):not(:has(>:not(section.tg-kpi))){grid-template-columns:none!important;grid-auto-flow:column!important;grid-auto-columns:minmax(0,1fr)!important}" +
      "html.tnagap .grid:not(:has(>:not(section.tg-kpi)))>section.tg-kpi{grid-column:auto!important}" +
      "html.tgx-wait main section.card:has(table.data):not([data-gapx])>:not(:first-child){visibility:hidden!important}" +
      "html.tgx-wait main section.card:has(table.data):not([data-gapx]){position:relative}" +
      "html.tgx-wait main section.card:has(table.data):not([data-gapx])::after{content:'Loading Excel grid...';position:absolute;left:50%;top:120px;" +
      "transform:translateX(-50%);color:var(--text-3,#6b7280);font-size:13px}";
    (document.head || document.documentElement).appendChild(wcss);
    if (on() && new URLSearchParams(location.search).get("page") === "1" && okSaved() !== "n") gxWait(true);
  }
  function gxFrameCss(fd) {
    if (fd && fd.head && !fd.getElementById("gapx-in")) {
      var sx = fd.createElement("style"); sx.id = "gapx-in";
      sx.textContent = "header.mast{display:none!important}.content{padding:4px 6px 4px!important}" +
        ".sx-tb{gap:4px!important}.sx-tb input[type=search],.sx-tb input[type=text]{width:140px!important;min-width:0!important}" +
        (flOn() ? ".side,.mast-top,#pa-root{display:none!important}.app{grid-template-columns:minmax(0,1fr)!important}" +
          // tg23 (02-Dec-2026, Pinku picture: notice cut off at the bottom): the grid's notices sit 20 px higher
          ".toasts{bottom:var(--gx-tb,20px)!important}" : "");
      fd.head.appendChild(sx);
    }
  }
  // tg24 (02-Dec-2026, Pinku: "not working properly" - notice still under the screen edge): .toasts bottom = the part of the
  // frame below the window + 20 px, so the notice always shows 20 px above the screen bottom; kept on scroll / resize
  function gxToastPos(f) {
    var fd = null; try { fd = f.contentDocument; } catch (e) { fd = null; }
    if (!fd || !fd.documentElement) return;
    var r = f.getBoundingClientRect(), hidden = Math.max(0, r.bottom - window.innerHeight);
    var v = Math.round(Math.min(Math.max(20, hidden + 20), Math.max(20, r.height - 80))) + "px";
    if (fd.documentElement.style.getPropertyValue("--gx-tb") !== v) fd.documentElement.style.setProperty("--gx-tb", v);
    if (!f.__gxTp) {
      f.__gxTp = true;
      var q = null, upd = function () { if (q) return; q = requestAnimationFrame(function () { q = null; gxToastPos(f); }); };
      document.addEventListener("scroll", upd, { passive: true, capture: true }); window.addEventListener("resize", upd);
      f.addEventListener("load", upd);
    }
  }
  function gxCard() {
    var ts = document.querySelectorAll("table.data.tree");
    for (var i = 0; i < ts.length; i++) {
      var c = ts[i].closest("section.card");
      if (c && /GAP REPORTS - FUNCTION WISE/.test((c.firstElementChild && c.firstElementChild.textContent) || "")) return c;
    }
    if (flOn()) {   // tg22: by its title, before the report's table is drawn
      var cs = document.querySelectorAll("main section.card");
      for (var j = 0; j < cs.length; j++) if (/GAP REPORTS - FUNCTION WISE/.test((cs[j].firstElementChild && cs[j].firstElementChild.textContent) || "")) return cs[j];
    }
    return document.querySelector("section.card[data-gapx]");
  }
  function gxFit(card, f) {
    // tg26 (04-Dec-2026, review with Yogi ji: "freeze the header and filter"): the frame was ~540 px high and started ~420 px
    // down the page, so on a laptop screen most of it sat below the window and the mouse wheel scrolled inside the frame -
    // headings / filter row looked lost. Preview: the frame = the screen under V2Pulse's top bar (as the separate gap reports,
    // pulse-tnagaprpt.js tr4) and the page scrolls once so it sits right under the top bar; after that only the grid rows
    // scroll (headings, TOTAL / SUB TOTAL, filter row and S.NO. column stay frozen inside the grid).
    if (flOn()) {
      var hs = Math.max(420, window.innerHeight - 64);
      // tg28 (09-Dec-2026, Pinku: "show the starting point"): no one-time page scroll to the grid any more - the report
      // opens at the top; the grid keeps its screen-fitting height below the summary.
      var tp = f.getBoundingClientRect().top - card.getBoundingClientRect().top;
      var pb = parseFloat(getComputedStyle(card).paddingBottom) || 0;
      var sp = "span " + Math.max(4, Math.ceil((tp + hs + pb + 12) / 68));
      if (card.style.gridRow !== sp) card.style.gridRow = sp;
      // tg29: the span is rounded up to whole 68 px grid rows; the card ends under the frame instead of stretching over them
      if (card.style.alignSelf !== "start") card.style.alignSelf = "start";
      if (f.style.height !== hs + "px") f.style.height = hs + "px";
      return;
    }
    var headH = card.firstElementChild ? card.firstElementChild.offsetHeight : 30;
    var h = Math.max(460, window.innerHeight - 56 - headH - 40);
    var top = f.getBoundingClientRect().top - card.getBoundingClientRect().top;
    var padB = parseFloat(getComputedStyle(card).paddingBottom) || 0;
    var n = Math.max(4, Math.ceil((top + h + padB + 12) / 68)), want = "span " + n;
    if (card.style.gridRow !== want) card.style.gridRow = want;
    var fill = n * 68 - 12 - top - padB;
    if (f.style.height !== fill + "px") f.style.height = fill + "px";
  }
  function embedGap() {
    if (!on()) return false;
    var pg = new URLSearchParams(location.search).get("page");
    if (pg !== "1") { gxWait(false); return false; }
    if (flOn()) gxRecheck();
    if (gxOk === "n") gxWait(false);
    if (gxOk === null) {
      gxOk = "?";
      Promise.all([
        // 30-Nov: the server answers HEAD with 405, so this check never passed -> plain GET (the page is small)
        fetch("/mis/tna-gap-explorer", { method: "GET", credentials: "same-origin", cache: "no-store" }).then(function (r) { return r.ok && /sameorigin/i.test(r.headers.get("x-frame-options") || ""); }),
        fetch("/api/v1/mis/tna-gap-explorer/meta", { credentials: "same-origin" }).then(function (r) { return r.ok; })
      ]).then(function (a) { gxOk = a[0] && a[1] ? "y" : "n"; later(); }, function () { gxOk = "n"; });
      return false;
    }
    if (gxOk !== "y") return false;
    var card = gxCard(); if (!card) return false;
    var f = card.querySelector("iframe.gapx-frame");
    if (!f) {
      f = document.createElement("iframe"); f.className = "gapx-frame"; f.src = GX_URL; f.title = "GAP REPORTS - FUNCTION WISE - RPT HL (Excel view)";
      f.style.cssText = "display:block;width:100%;border:1px solid #A6A6A6;border-radius:6px;background:#fff";
      card.appendChild(f);
      f.addEventListener("load", later);
      if (flOn()) { var t0 = Date.now(), iv = setInterval(function () {   // tg22: frame rules as soon as its <head> exists
        var d = null; try { d = f.contentDocument; } catch (e) { d = null; }
        if (d && /\/mis\//.test(d.URL || "") && d.head) { gxFrameCss(d); clearInterval(iv); } else if (Date.now() - t0 > 15000) clearInterval(iv);
      }, 25); }
      window.addEventListener("resize", function () { var c = gxCard(), fr = c && c.querySelector("iframe.gapx-frame"); if (c && fr) gxFit(c, fr); });
    }
    card.setAttribute("data-gapx", "on"); gxWait(false);
    for (var i = 1; i < card.children.length; i++) {
      var k = card.children[i], want = k === f ? "block" : "none";
      if (k.style.display !== want) k.style.display = want;
    }
    gxFit(card, f);
    if (flOn()) gxToastPos(f);
    var fd = null; try { fd = f.contentDocument; } catch (e) { fd = null; }
    gxFrameCss(fd);
    return true;
  }

  function paint() {
    var root = document.documentElement;
    embedGap();
    paintXl();
    if (!on()) { root.classList.remove("tnagap"); return; }
    root.classList.add("tnagap");
    if (!document.getElementById("tnagap-css")) { var s = document.createElement("style"); s.id = "tnagap-css"; s.textContent = CSS; document.head.appendChild(s); }
    var ts = document.querySelectorAll("table.data");
    for (var i = 0; i < ts.length; i++) {
      var t = ts[i];
      if (t.classList.contains("tree")) { paintTree(t); continue; }
      var card = t.closest("section.card"), title = card ? txt(card.querySelector("h2,h3")) : "";
      if (/x degree range/i.test(title)) paintHeat(t);
    }
    paintKpis();
  }

  // the report grid gives the table a fixed height; the card spans just enough grid rows for the table as it is
  function fitCard(t) {
    var card = t.closest("section.card"), grid = card && card.parentElement, area = t.parentElement;
    if (!card || !grid || !area) return;
    // tg29 (09-Dec-2026, Pinku picture: empty band under the Excel grid): a card showing the Excel view (data-gapx) is sized
    // by gxFit; its table is hidden (0 px), so measuring it here counted the whole card as chrome and added a grid row
    if (card.hasAttribute("data-gapx")) return;
    var gs = getComputedStyle(grid), rowH = parseFloat(gs.gridAutoRows) || 56, gap = parseFloat(gs.rowGap) || 12;
    var chrome = card.getBoundingClientRect().height - area.getBoundingClientRect().height;
    var want = Math.min(t.getBoundingClientRect().height + 30, Math.max(300, window.innerHeight * 0.8 - chrome)) + chrome;
    var span = Math.max(4, Math.ceil((want + gap) / (rowH + gap)));
    var start = getComputedStyle(card).gridRowStart;
    var val = (/^\d+$/.test(String(start).trim()) ? start + " / " : "") + "span " + span;
    if (card.style.gridRow !== val) card.style.gridRow = val;
  }
  var tmr = null, busy = false;
  function later() {
    if (busy) return;
    if (flOn()) { if (tmr) return; tmr = setTimeout(function () { tmr = null; busy = true; try { paint(); } finally { setTimeout(function () { busy = false; }, 0); } }, 60); return; }   // tg22: throttle, never starves
    clearTimeout(tmr); tmr = setTimeout(function () { busy = true; try { paint(); } finally { setTimeout(function () { busy = false; }, 0); } }, 120);
  }
  new MutationObserver(later).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("resize", later);
  window.addEventListener("popstate", later);
  later();
})();
