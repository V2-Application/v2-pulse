// V2Pulse web-app add-ons, injected into every page by pulse/app.py (spa), outside static/ so a web-app rebuild
// keeps them.
//  1. Sidebar labels: the web app looks each tab's label up in its built-in dictionary and shows nothing for a tab
//     it does not know (e.g. Analytics). The label then comes from /api/v1/me instead.
//  2. Server pages: /analytics, /mis, /dumps (and anything under /manage/) are pages of their own, not web-app screens. A click
//     on their sidebar entry, or an in-app jump to them, loads them as a full page.
//  3. Active tab: the web app marks a tab active by its path alone, so a tab that links into a library with a query
//     (Scheduled Reports = /reports?tree=custom:scheduledreports) lights up together with Reports. The tab whose
//     query matches the address wins; the other gets data-pulse-inactive, which overrides.css draws as not active.
//     aria-current is left to the web app (it re-renders it), we only add our own attribute.
//  4. Library split: the Scheduled Reports section is reached from its own sidebar tab, so on the Reports page its
//     chip is hidden, and on the Scheduled Reports tab (?tree=custom:scheduledreports) every other chip is hidden.
//     Sections listed in HIDDEN_TREES are also left out of the Reports page (empty department sections).
//  5. Compact library (2026-10-28): once a department is picked (?tree= on /reports), the page subtitle, the
//     Static/Dynamic switcher and the department chips fold into one slim bar ("Central 34 · Change department"),
//     so the folders get the screen. The bar's button unfolds them; picking a chip folds them again.
//     The bar's "Hide folders" button also folds the folder tree on the left (remembered in this browser), and the
//     folder cards take the full width.
//  5b. Department rail (2026-12-15, user: "vertical ... once i click on one department all gets hide"): the
//     department chips are a vertical list on the left (Central pinned on top, a filter box, counts right-aligned)
//     whenever no department is picked yet or the list is reopened. The current department's contents stay on the
//     right. A click on a department hides the list: the left column becomes that department's folder tree, and the
//     bar's "All departments" button brings the list back ("Back to <dept>" closes it again).
//  6. Report matrix (2026-10-28, "UI changes recommendation.xlsx"): a folder's reports are shown in four columns,
//     Report (One liner | Detailed) and Gap (One liner | Detailed), instead of one long list. Sorted by name: GAP in
//     the report or folder name -> Gap, ONE LINER / ONELINER -> One liner, everything else -> Report, Detailed.
//     In edit mode the web app's own list comes back (it has the reorder / remove buttons).
//     The columns hold the open folder's reports and those of every folder under it (the whole department at its top
//     level), each sub-folder's under its path. The folder cards and the catalog hint are hidden: the folder tree on
//     the left is the navigation (with "Hide folders" the cards come back, as then they are the only way in).
//     One fixed table, no subject column (the folders on the left are the subjects); until a folder is picked it
//     only asks for one.
//     A column set by an admin wins over the name: Admin > Reports catalog has a "Matrix column" dropdown per report
//     (saved with PUT /api/v1/admin/reports/<code>/matrix, read back from the library tree's report.matrix).
(function () {
  "use strict";
  // 24-Dec-2026 (V65022: "when clicking on PLANOGRAM — NATIONAL MODEL it should open the excel report"): the master's
  // address goes to its Excel grid page (mis_plng_nat_explorer.py), from the library card, a link, search or a typed URL.
  var XL_REDIRECT = { "/masters/view/planogram2-nat-model": "/mis/plng-nat-model",
                      // 28-Dec-2026 V65022: + ST BOM / ST BOM SUMMARY / CO BOM SUMMARY (mis_plng_bom_explorer.py)
                      // they open as report pages (library path, title, the grid inside), like the NATIONAL MODEL card
                      "/masters/view/planogram2-st-bom": "/reports/view/planogram2-st-bom-xl",
                      "/masters/view/planogram2-st-bom-summary": "/reports/view/planogram2-st-bom-summary-xl",
                      "/masters/view/planogram2-co-bom-summary": "/reports/view/planogram2-co-bom-summary-xl" };
  function XL_PAGE(href) {
    try { return XL_REDIRECT[new URL(String(href), location.href).pathname.replace(/\/+$/, "")] || null; } catch (e) { return null; }
  }
  if (XL_PAGE(location.pathname)) { location.replace(XL_PAGE(location.pathname)); }
  var SERVER_PAGES = /^\/(analytics|manage|mis|dumps|simulation|gap|fraud|report-builder|tcode-master|maker-checker)(\/|$|\?)/;   // MIS and Dump Scheduler pages too (2026-10-17)
  var SCHED_TREE = "custom:scheduledreports";
  var HIDDEN_TREES = ["dept:PLATFORM"];
  var hiddenNames = [];
  var labels = null;
  var schedName = null;

  function loadTrees() {
    fetch("/api/v1/reports/trees", { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (res) {
        var data = (res && res.data) || [];
        hiddenNames = data.filter(function (x) { return HIDDEN_TREES.indexOf(x.tree) >= 0; })
          .map(function (x) { return x.name || x.default_name; });
        var t = data.filter(function (x) { return x.tree === SCHED_TREE; })[0];
        if (!t) return;
        schedName = t.name || "Scheduled Reports";
        schedule();
      })
      .catch(function () { /* signed out or offline */ });
  }

  // The chip's own text (the section name), without the item-count tag inside it.
  function chipName(chip) {
    var s = "";
    for (var i = 0; i < chip.childNodes.length; i++) {
      if (chip.childNodes[i].nodeType === 3) s += chip.childNodes[i].textContent;
    }
    return s.trim();
  }

  function splitLibrary() {
    if (!schedName || location.pathname !== "/reports") return;
    var onSched = new URLSearchParams(location.search).get("tree") === SCHED_TREE;
    var chips = document.querySelectorAll('[role="group"][aria-label="Library"] button.chip');
    for (var i = 0; i < chips.length; i++) {
      var name = chipName(chips[i]), isSched = name === schedName;
      var hide = onSched ? !isSched : (isSched || hiddenNames.indexOf(name) >= 0);
      if (hide) { if (!chips[i].hasAttribute("data-pulse-hidden")) chips[i].setAttribute("data-pulse-hidden", ""); }
      else if (chips[i].hasAttribute("data-pulse-hidden")) chips[i].removeAttribute("data-pulse-hidden");
    }
  }

  var libOpen = false;   // the user unfolded the department chips with the bar's button
  var TREE_KEY = "pulse.lib.treeHidden";
  var treeHidden = false;
  try { treeHidden = localStorage.getItem(TREE_KEY) === "1"; } catch (e) { /* storage blocked */ }
  /* MDM FOLDER PANEL 2026-11-27 (user): custom:mdm opens with the folder tree hidden; its own remembered choice */
  var MDM_TREE_KEY = "pulse.lib.treeHidden.mdm";
  function mdmTreeHidden() { try { var v = localStorage.getItem(MDM_TREE_KEY); return v === "1"; } catch (e) { return false; } }   /* 27-Nov user: back to shown by default */
  function isMdm() { return location.pathname === "/reports" && new URLSearchParams(location.search).get("tree") === "custom:mdm"; }
  function treeHiddenNow() { return isMdm() ? mdmTreeHidden() : treeHidden; }

  function setAttr(el, name, on) {
    if (on) { if (!el.hasAttribute(name)) el.setAttribute(name, ""); }
    else if (el.hasAttribute(name)) el.removeAttribute(name);
  }

  function setText(el, s) {
    if (el.textContent !== s) el.textContent = s;
  }

  function compactLibrary() {
    var chips = document.querySelector('[role="group"][aria-label="Library"]');
    var root = chips && chips.parentElement;
    if (!root) return;
    var onReports = location.pathname === "/reports";
    var tree = new URLSearchParams(location.search).get("tree");
    var picked = onReports && !!tree;
    var sched = tree === SCHED_TREE;   // the Scheduled Reports tab has one section only: nothing to change to
    if (sched) libOpen = false;
    setAttr(root, "data-pulse-lib", onReports);
    setAttr(root, "data-pulse-compact", picked && !libOpen);
    setAttr(root, "data-pulse-notree", picked && treeHiddenNow());
    setAttr(root, "data-pulse-mdmtree", picked && isMdm());
    var rail = onReports && !sched && (!picked || libOpen);
    setAttr(root, "data-pulse-rail", rail);
    deptFilter(chips, rail);
    var seg = root.querySelector('[aria-label="Report library section"]');
    if (seg && seg.parentElement && seg.parentElement.parentElement === root) setAttr(seg.parentElement, "data-pulse-switcher", true);

    var bar = root.querySelector(".pulse-lib-bar");
    if (!picked) { if (bar && !bar.hidden) bar.hidden = true; return; }
    if (!bar) {
      bar = document.createElement("div");
      bar.className = "pulse-lib-bar";
      bar.innerHTML = '<button type="button" class="btn btn-sm pulse-lib-tree"></button>' +
        '<span class="pulse-lib-cur"><nav class="pulse-lib-crumbs" aria-label="Breadcrumb"></nav><span class="tag pulse-lib-count"></span></span>' +
        '<button type="button" class="btn btn-sm pulse-lib-toggle"></button>';
      root.insertBefore(bar, chips);
    }
    if (bar.hidden) bar.hidden = false;
    var cur = chips.querySelector('button.chip[aria-pressed="true"]');
    var tag = cur && cur.querySelector(".tag");
    renderCrumbs(bar.querySelector(".pulse-lib-crumbs"), root, cur ? chipName(cur) : "");
    var count = bar.querySelector(".pulse-lib-count");
    setText(count, tag ? tag.textContent : "");
    var inFolder = !!new URLSearchParams(location.search).get("folder");   // the count is the department's, not the folder's
    if (count.hidden !== (!tag || inFolder)) count.hidden = !tag || inFolder;
    var tbtn = bar.querySelector(".pulse-lib-tree");
    var th = treeHiddenNow();
    setText(tbtn, th ? "▸ Show folders" : "◂ Hide folders");
    if (tbtn.getAttribute("aria-pressed") !== String(th)) tbtn.setAttribute("aria-pressed", String(th));
    if (tbtn.hidden !== libOpen) tbtn.hidden = libOpen;   // the department list holds the left column then
    var btn = bar.querySelector(".pulse-lib-toggle");
    if (btn.hidden !== sched) btn.hidden = sched;
    setText(btn, libOpen ? "✕ Back to " + (cur ? chipName(cur) : "folders") : "☰ All departments");
    if (btn.getAttribute("aria-expanded") !== String(libOpen)) btn.setAttribute("aria-expanded", String(libOpen));
  }

  // The department rail's filter box (first child of the chip group; React leaves foreign nodes alone). Chips whose
  // name does not contain the typed text get data-pulse-nomatch; the box empties when the list closes.
  function deptFilter(chips, rail) {
    var box = chips.querySelector(".pulse-dept-filter");
    if (!rail) {
      if (box && box.value) { box.value = ""; applyDeptFilter(chips, ""); }
      return;
    }
    if (!box) {
      box = document.createElement("input");
      box.type = "search";
      box.className = "input pulse-dept-filter";
      box.placeholder = "Filter departments";
      box.setAttribute("aria-label", "Filter departments");
      box.autocomplete = "off";
      box.addEventListener("input", function () { applyDeptFilter(chips, box.value); });
      box.addEventListener("keydown", function (e) {   // Enter opens the first department that matches
        if (e.key !== "Enter") return;
        var first = chips.querySelector("button.chip:not([data-pulse-nomatch]):not([data-pulse-hidden])");
        if (first) { e.preventDefault(); first.click(); }
      });
      chips.insertBefore(box, chips.firstChild);
    }
    applyDeptFilter(chips, box.value);
  }
  function applyDeptFilter(chips, q) {
    q = (q || "").trim().toLowerCase();
    var list = chips.querySelectorAll("button.chip"), shown = 0;
    for (var i = 0; i < list.length; i++) {
      var miss = !!q && chipName(list[i]).toLowerCase().indexOf(q) < 0;
      setAttr(list[i], "data-pulse-nomatch", miss);
      if (!miss && !list[i].hasAttribute("data-pulse-hidden")) shown++;
    }
    var none = chips.querySelector(".pulse-dept-none");
    if (!none) {
      none = document.createElement("p");
      none.className = "pulse-dept-none muted";
      none.textContent = "No department matches.";
      chips.appendChild(none);
    }
    if (none.hidden !== (shown > 0 || !q)) none.hidden = shown > 0 || !q;
  }

  var GAP_RE = /(^|[^A-Z])GAPS?([^A-Z]|$)/i;
  // 2026-11-12 (user): a DASHBOARD always goes in the One liner column (Report or Gap side), never in Detailed.
  var ONE_RE = /ONE[\s_-]*LINER|1[\s_-]*LINER|DASHBOARD|DSHBRD/i;   // 27-Nov-2026: short names 1_LINER / DSHBRD (MDM)
  var MATRIX = [["Report", "One liner"], ["Report", "Detailed"], ["Gap", "One liner"], ["Gap", "Detailed"]];
  // 2026-12-10 (user: "make them look like mdm again", Planning > GAP REPORTS > BGT VS LYSP SALE GAP): these Planning gap folders
  // use MDM's row matrix too (one band per sub-folder, its 1_LINER / GAP REPORT side by side) - GAP REPORTS and BGT VS LYSP SALE GAP
  var PLN_BAND = false;   // set while the one top heading of a Planning gap folder is drawn
  var PLN_GAP_ROWS = { "e7094994-7430-4261-9a57-95ce2b695726": 1, "6eac7e7f-4e1f-499e-b917-6b1dc4c4073f": 1,
                       "5ae29f2d-499f-40c9-816b-f79a091edc19": 1, "1605763e-fee9-48c2-a036-755a0ffc7571": 1,   // 10-Dec-2026: + BGT VS AUTO / ACTUAL SALE GAP
                       "a4453a65-7035-43a0-9c76-c5eefda1dadb": 1 };   // 24-Dec-2026: + DISPLAY (one heading per sub-folder, see PLN_HEADS)
  // 24-Dec-2026 (user: "divide it in section wise reports under headings ... put reports acc to headings"): the Planning folders
  // drawn with one heading per main sub-folder (GAP REPORTS, DISPLAY - deploy/display_section_folders.sql); in DISPLAY the reports
  // filed in the folder itself (AUTO DISPLAY LIVE PLAN) sit on top without a heading
  var PLN_HEADS = { "e7094994-7430-4261-9a57-95ce2b695726": 1, "a4453a65-7035-43a0-9c76-c5eefda1dadb": 1 };
  var MATRIX_KEYS = ["report_one", "report_detail", "gap_one", "gap_detail"];
  var MDM_ATR_FOLDERS = ["f3461795-f179-41f7-9928-3803bd2ccf3e",    // MDM > PO RAISING (was GAP REPORT): the folders with the ATR group (14-Dec-2026)
                         "29eb557b-bead-472c-9f7b-83524f35952d",    // MDM > ARTICLE CREATION (16-Dec-2026)
                         "26f9a98a-0972-4403-ae7d-c5e9f85b78ed"];   // MDM > MASTERS > B&M > FG PRODUCT MASTER > ARTICLE MASTER (16-Dec-2026)
  var ATR_RE = /(^|[^A-Z])ATR([^A-Z]|$)/i;
  var ATR_MATRIX = [["ATR", "ATR- Oneliner"], ["ATR", "ATR- Detailed Report"]];
  // true when folder is top or anywhere under it in the library tree data
  function inFolder(data, folder, top) {
    var parent = {};
    data.folders.forEach(function (f) { parent[String(f.id)] = f.parent_id ? String(f.parent_id) : ""; });
    for (var id = folder ? String(folder) : "", n = 0; id && n < 50; id = parent[id], n++) if (id === top) return true;
    return false;
  }
  // 30-Nov-2026 (Pinku): folder LINKS have no admin "Matrix column" (only catalog reports do), so a link whose name lost
  // "ONE LINER" fell to Detailed. Links listed here keep a fixed column (match = part of the link URL).
  var LINK_MATRIX = [["/reports/dynamic/f7cb2540-0b54-4563-bb47-1a391e293e50", "report_one"],   // LIVE GRC TRACKER (B&M > T&A)
                     ["/reports/dynamic/92ae0cc5-738e-4725-8d5c-228830a4da55", "gap_one"],      // 04-Dec-2026: T&A GAP REPORT - PARAMETER WISE (B&M > T&A)
                     ["/mis/hr-retail", "report_detail"],   // 10-Dec-2026 V64150: HR RETAIL - STORE ONE LINER (TREE) (Retail Support > 03-RETAIL HR), opens directly
                     ["/mis/ppt-oneliner", "gap_one"],      // 17-Dec-2026 piyush: PPT TO PO - ONE LINER (B&M > PRESENTATION > PPT TO PO) on the Gap side
                     ["/reports/dynamic/846603a6-b505-594f-bae0-18d3c350cd8f", "report_one"]];   // 30-Dec-2026: GENSET SERVICE TRACKER-PAN INDIA (Admin > DG > MASTER > 1.5 DG MASTER) in One liner
  // 23-Dec-2026 (user: "can we have the gap report against its report", Finance > COMMERCIAL): a gap report listed here is
  // drawn on the same row as its report (match = part of each link URL), when both are in the open folder's view.
  // [gap, its report]; a report may have several gaps (they stack in its row). A folder with no pair in view keeps the
  // plain column layout.
  var R = "/reports/dynamic/";
  var GAP_PAIRS = [[R + "5fd00900-de12-4ded-bcaf-ee542e6af25b", R + "c7f83058-5390-46b8-9bbb-3ade15209f79"],   // VND-PUR GST INPUT GAP -> 02-VND-PUR-DATE-WISE-INV-WISE-GST-INPUT (COMMERCIAL)
                   // 28-Dec-2026 (user: "Vendor STO Purchase Gaps ... have this infront of the sto gap report"), COMMERCIAL
                   [R + "cff1068b-4e59-451a-a547-6decb5ab785e", R + "b68488ea-c347-4f2d-8238-eed9b896ea9b"],   // STO-PUR GST INPUT GAP -> 05-STO-PUR-INV-WISE-GST-INPUT
                   // 23-Dec-2026 (user: "pair the head cashier gap reports too"), Finance > REVENUE: the head cashier gaps beside
                   // the report they are cut from, and each GAPS ONLY copy beside its full report
                   [R + "49193b24-a6f7-407d-a2e0-28785d0e2a73", R + "60e0b879-c57a-41c6-987b-4013d5a7d79e"],   // AMT REC FROM CASHIER NOT POSTED -> 1.1-HEAD CASHIER
                   [R + "0fee22e5-8b81-40f4-8b2b-0c8afb8db43c", R + "60e0b879-c57a-41c6-987b-4013d5a7d79e"],   // CLOSING BAL BGT VS COUNTED -> 1.1-HEAD CASHIER
                   [R + "37eee43b-777b-4100-bb9f-f9444ef4d230", R + "60e0b879-c57a-41c6-987b-4013d5a7d79e"],   // SH&EX IN CASH COLLECTED -> 1.1-HEAD CASHIER
                   [R + "f40ef96b-24c8-40d0-9812-33fb7be0145a", R + "4a38b001-7671-4fdf-8279-d157ed503ff5"],   // 1.2-CASHIER WISE-GAP RPT -> 1.2-CASHIER WISE-CASH-RPT
                   [R + "057bea44-a69e-45b7-9536-671bb9560a2e", R + "4a38b001-7671-4fdf-8279-d157ed503ff5"],   // CASH PAID TO HC NOT POSTED -> 1.2-CASHIER WISE-CASH-RPT
                   [R + "5975aa64-5f1f-4c6a-b83d-d3a310ea74bd", R + "4a38b001-7671-4fdf-8279-d157ed503ff5"],   // CASH SALES NOT POSTED -> 1.2-CASHIER WISE-CASH-RPT
                   [R + "f072b675-780e-4dbe-930d-92d1d820905b", R + "a73d5d6f-0c75-42e1-b0ca-ff6416122bb4"],   // 1.5-ST-WISE-MOP-WISE-RPT - GAPS ONLY -> 1.5
                   [R + "06a53ea8-feb9-4627-8bcd-e2d26474ce08", R + "e58f4eb1-9083-4333-abb2-95d75ed8d4ef"],   // 3.1-AXAPTA VS SAP-SALE-RPT - GAPS ONLY -> 3.1
                   [R + "9d6425a2-8e50-4870-9bcb-faa917464c83", R + "bd429392-d7f3-40de-92f2-c6670dd1de68"],   // 3.2-MOP VS SAP-SALE-RPT - GAPS ONLY -> 3.2
                   // 28-Dec-2026 (user: "have the brs gap report against the brs ..."), Finance > REVENUE: each bank's 4 BRS
                   // gap reports beside its BANK RECONCILIATION STATEMENT
                   [R + "6ef0be2c-4ae2-4505-afc1-4fb2aceb5b08", R + "e101050e-be65-4981-af4b-4361be288697"],   // BRS BOM-7601 GAP S1 -> BRS BOM-7601
                   [R + "5c8c0ccb-219a-40b7-a514-a7a0f849f6af", R + "e101050e-be65-4981-af4b-4361be288697"],   // BRS BOM-7601 GAP S2 -> BRS BOM-7601
                   [R + "1b7b2f76-8773-490c-9adb-a3837a44e40c", R + "e101050e-be65-4981-af4b-4361be288697"],   // BRS BOM-7601 GAP S3 -> BRS BOM-7601
                   [R + "3e720e77-18a6-4349-b9a2-7e6ae947c375", R + "e101050e-be65-4981-af4b-4361be288697"],   // BRS BOM-7601 GAP S4 -> BRS BOM-7601
                   [R + "25c2ac76-8f14-4eb7-9c10-7c8e02b78293", R + "d3f33412-8f54-468f-8e6b-2f66c34f376b"],   // BRS PNB-0252 GAP S1 -> BRS PNB-0252
                   [R + "224253ad-0fef-46fe-9ce1-bbf03bd46d66", R + "d3f33412-8f54-468f-8e6b-2f66c34f376b"],   // BRS PNB-0252 GAP S2 -> BRS PNB-0252
                   [R + "53c7a718-c9cd-44d3-874d-e4e51f46b113", R + "d3f33412-8f54-468f-8e6b-2f66c34f376b"],   // BRS PNB-0252 GAP S3 -> BRS PNB-0252
                   [R + "d04b2a61-c974-4843-b8ed-21fdbdb4d620", R + "d3f33412-8f54-468f-8e6b-2f66c34f376b"]];  // BRS PNB-0252 GAP S4 -> BRS PNB-0252
  // The plain layout as rows when a GAP_PAIRS gap report and its report are both in view: every column keeps its order
  // packed from the top, a paired gap item moves to its report's row (several stack there) and the other items of its
  // column fill the rows whose cell is still empty. Returns per column one list of items per row, or null when no pair
  // is in view.
  function pairedRows(cols) {
    var rowOf = {}, grid = cols.map(function () { return []; }), hit = false;
    [0, 1].forEach(function (n) {
      (cols[n] || []).forEach(function (x, r) {
        grid[n][r] = [x];
        GAP_PAIRS.forEach(function (p) { if (x.url && x.url.indexOf(p[1]) >= 0 && !(p[1] in rowOf)) rowOf[p[1]] = r; });
      });
    });
    [2, 3].forEach(function (n) {
      var rest = [];
      (cols[n] || []).forEach(function (x) {
        var r = -1;
        GAP_PAIRS.forEach(function (p) { if (r < 0 && x.url && x.url.indexOf(p[0]) >= 0 && p[1] in rowOf) r = rowOf[p[1]]; });
        if (r >= 0) { (grid[n][r] = grid[n][r] || []).push(x); hit = true; } else rest.push(x);
      });
      var r = 0;
      rest.forEach(function (x) { while (grid[n][r] && grid[n][r].length) r++; grid[n][r] = [x]; });
    });
    if (!hit) return null;
    var nr = Math.max.apply(null, grid.map(function (c) { return c.length; }));
    return grid.map(function (c) { for (var r = 0; r < nr; r++) if (!c[r]) c[r] = []; return c; });
  }

  function linkMatrix(it) {
    var u = String((it && it.url) || "");
    for (var k = 0; k < LINK_MATRIX.length; k++) if (u.indexOf(LINK_MATRIX[k][0]) >= 0) return MATRIX_KEYS.indexOf(LINK_MATRIX[k][1]);
    return -1;
  }

  function byName(title, folder) {
    return ((GAP_RE.test(title) || GAP_RE.test(folder || "")) ? 2 : 0) + (ONE_RE.test(title) ? 0 : 1);
  }

  function csrfToken() {
    var m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]*)/);
    return m ? decodeURIComponent(m[1]) : "";
  }

  // The library tree as the API gives it (folders, and items carrying report.matrix), fetched per tree, kept 30 s.
  var treeCache = {};
  function treeData(tree) {
    var c = treeCache[tree];
    if (c && (c.loading || Date.now() - c.at < 30000)) return c.data;
    treeCache[tree] = { loading: true, at: Date.now(), data: c ? c.data : null };
    fetch("/api/v1/reports/tree?tree=" + encodeURIComponent(tree), { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (res) {
        var d = res && (res.data || res);
        treeCache[tree] = { loading: false, at: Date.now(), data: d && d.items ? { folders: d.folders || [], items: d.items } : null };
        schedule();
      })
      .catch(function () { treeCache[tree] = { loading: false, at: Date.now(), data: null }; });
    return c ? c.data : null;
  }

  function sectionChild(section, tag, cls) {
    for (var i = 0; i < section.children.length; i++) {
      var c = section.children[i];
      if (c.tagName === tag && c.classList.contains(cls)) return c;
    }
    return null;
  }
  function itemList(section) { return sectionChild(section, "UL", "card"); }

  function editing(section) {
    var bs = section.querySelectorAll(":scope > div > button");
    for (var i = 0; i < bs.length; i++) if (bs[i].textContent.trim() === "New folder") return true;
    return false;
  }

  // Every item in the open folder and the folders under it (the whole department at its top level), depth first in
  // the tree's own order, each with the folder path below the open folder ("REVENUE > GAP REPORTS").
  // 15-Dec-2026 (user: "root folder to show reports which are only tagged to root, not all reports of sub folder"):
  // ownOnly = just the folder's own items, no sub-folders (used for top-level folders, see reportMatrix).
  function matrixEntries(data, folderId, ownOnly) {
    var kids = {}, byId = {};
    data.folders.forEach(function (f) {
      var id = String(f.id), parent = f.parent_id ? String(f.parent_id) : "";
      byId[id] = f;
      (kids[parent] = kids[parent] || []).push(id);
    });
    var itemsOf = {};
    data.items.forEach(function (it) { (itemsOf[it.folder_id] = itemsOf[it.folder_id] || []).push(it); });
    var out = [];
    (function walk(id, trail) {
      (itemsOf[id] || []).forEach(function (it) { out.push({ it: it, where: trail.join(" \u203A "), names: trail }); });
      if (!ownOnly) (kids[id] || []).forEach(function (k) { walk(k, trail.concat([byId[k].name])); });
    })(folderId || "", []);
    return out;
  }

  function openEntry(it) {
    var path = it.kind === "report" && it.report ? "/reports/view/" + encodeURIComponent(it.report.code)
      : it.kind === "master" && it.master ? "/masters/view/" + encodeURIComponent(it.master.code) : null;
    if (path) {
      var idx = history.state && typeof history.state.idx === "number" ? history.state.idx + 1 : 0;
      history.pushState({ usr: null, key: Math.random().toString(36).slice(2, 10), idx: idx }, "", path);
      window.dispatchEvent(new PopStateEvent("popstate", { state: history.state }));   // the web app's router follows
    } else if (it.kind === "portal" && it.portal && it.portal.url) window.open(it.portal.url, "_blank", "noopener");
    else if (it.url) window.open(it.url, "_blank", "noopener");
  }

  function reportMatrix(root) {
    var section = root.querySelector('section[aria-label="Folder contents"]');
    if (!section) return;
    var box = section.querySelector(":scope > .pulse-matrix");
    var q = new URLSearchParams(location.search), tree = q.get("tree") || "";
    if (PANELS[tree] && root.hasAttribute("data-pulse-lib")) { tcodePanel(root, section, q, tree); return; }
    var tcb = section.querySelector(":scope > .pulse-tc");
    if (tcb && !tcb.hidden) tcb.hidden = true;
    var data = tree && root.hasAttribute("data-pulse-lib") && !editing(section) ? treeData(tree) : null;
    if (!data) {   // editing, another library, or the tree is still loading: the web app's own view
      setAttr(section, "data-pulse-matrix", false);
      if (box && !box.hidden) box.hidden = true;
      return;
    }
    // Only after a folder is picked on the left: the folders are the subjects, the table shows the picked one.
    // 15-Dec-2026 (user): a TOP-LEVEL folder shows only the reports filed in it, not its sub-folders' (open a sub-folder
    // on the left for those); deeper folders still include their sub-folders. Not for the row layouts built to show
    // sub-folders side by side: MDM (custom:mdm) and Planning GAP REPORTS (PLN_GAP_ROWS).
    var fsel = q.get("folder"), frec = fsel ? data.folders.filter(function (f) { return String(f.id) === String(fsel); })[0] : null;
    var ownOnly = !!(frec && !frec.parent_id && tree !== "custom:mdm" && !(tree === "dept:MERCH" && PLN_GAP_ROWS[String(fsel)]));
    var entries = fsel ? matrixEntries(data, fsel, ownOnly) : [];
    var crumbs = crumbParts(root) || [];
    var here = crumbs.length > 1 ? crumbs[crumbs.length - 1].text : "";   // the open folder's name, for the Gap rule
    // 14-Dec-2026 (user, mdm.png): MDM > PO RAISING and ARTICLE CREATION (and their sub-folders) only - a third group ATR (ATR- Oneliner | ATR- Detailed
    // Report) after Gap. A report with ATR in its name goes there: a one liner -> ATR- Oneliner, anything else -> ATR- Detailed Report.
    var atr = tree === "custom:mdm" && MDM_ATR_FOLDERS.some(function (top) { return inFolder(data, q.get("folder"), top); });
    var cols = atr ? [[], [], [], [], [], []] : [[], [], [], []];
    entries.forEach(function (e, i) {
      var t = e.it.title || "";
      var set = e.it.report ? MATRIX_KEYS.indexOf(e.it.report.matrix) : linkMatrix(e.it);   // 30-Nov: + fixed column for listed links
      if (!e.it.report && MATRIX_KEYS.indexOf(e.it.matrix) >= 0) set = MATRIX_KEYS.indexOf(e.it.matrix);   // 18-Dec-2026: an item's own column (published MIS presets)
      if (set < 0) set = byName(t, [here].concat(e.names).join(" | "));
      if (atr && ATR_RE.test(t)) set = set % 2 === 0 ? 4 : 5;
      cols[set].push({ i: i, title: t, where: e.where,
        meta: e.it.report ? e.it.report.code + " \u00B7 " + e.it.report.kind : e.it.kind, url: String(e.it.url || "") });
    });
    var sig = tree + "\u0002" + q.get("folder") + "\u0002" + cols.map(function (c) {
      return c.map(function (x) { return x.i + ":" + x.title; }).join("\u0001");
    }).join("\u0002");
    if (!box) {
      box = document.createElement("div");
      box.className = "pulse-matrix";
      var cards = sectionChild(section, "UL", "grid");   // after the folder cards (shown with "Hide folders")
      var before = itemList(section) || (cards ? cards.nextSibling : sectionChild(section, "P", "text-xs"));
      if (before) section.insertBefore(box, before); else section.appendChild(box);
    }
    if (box.hidden) box.hidden = false;
    setAttr(section, "data-pulse-matrix", true);
    box._entries = entries;
    if (box.getAttribute("data-sig") === sig) return;
    box.setAttribute("data-sig", sig);
    box.textContent = "";
    // One fixed table, Report (One liner | Detailed) and Gap (One liner | Detailed), no subject column: the subjects are
    // the folders in the tree on the left, and the table shows the one picked there (and its sub-folders, each
    // sub-folder's reports under its path).
    var table = document.createElement("table");
    table.className = "pulse-mx-table";
    var thead = document.createElement("thead");
    thead.innerHTML = '<tr><th colspan="2" class="pulse-mx-head">Report</th>' +
      '<th colspan="2" class="pulse-mx-head pulse-mx-gaph">Gap</th>' +
      (atr ? '<th colspan="2" class="pulse-mx-head pulse-mx-atrh">ATR</th>' : "") + "</tr><tr>" + (atr ? MATRIX.concat(ATR_MATRIX) : MATRIX).map(function (m, n) {
        return '<th class="pulse-mx-sub">' + m[1] + " (" + cols[n].length + ")</th>";
      }).join("") + "</tr>";
    table.appendChild(thead);
    var tbody = document.createElement("tbody");
    if (!q.get("folder")) {
      var hint = document.createElement("tr"), td0 = document.createElement("td");
      td0.colSpan = cols.length;
      td0.className = "pulse-mx-pick";
      td0.textContent = "Select a folder on the left to see its reports and gap reports.";
      hint.appendChild(td0);
      tbody.appendChild(hint);
    } else if ((tree === "custom:mdm" || (tree === "dept:MERCH" && PLN_GAP_ROWS[String(q.get("folder"))])) && entries.some(function (e) { return e.where; })) {   /* MDM ROW MATRIX 2026-11-18 */
      // MDM (user 18-Nov-2026): one row per sub-folder, its four columns side by side, so each folder's one liner /
      // detailed / gap dashboard / gap report sit in one straight row (easy to trace). Folder name as a band above the row.
      var groups = [], gi = {};
      cols.forEach(function (list, n) {
        list.forEach(function (x) {
          var k = x.where || "";
          if (!(k in gi)) { gi[k] = groups.length; groups.push({ where: k, first: x.i, cells: cols.map(function () { return []; }) }); }
          var g = groups[gi[k]];
          if (x.i < g.first) g.first = x.i;
          g.cells[n].push(x);
        });
      });
      groups.sort(function (a, b) { return a.first - b.first; });
      /* MDM ROW MATRIX v3 2026-11-27 (user): every folder directly under the open one is a MAIN folder with the same dark
         band (shown even when empty); its sub-folders get a light labelled band; deeper folders are plain rows under that. */
      var SEP = " \u203A ";
      var mains = [], fid = String(q.get("folder"));
      data.folders.forEach(function (f) { if (String(f.parent_id || "") === fid) mains.push(f.name); });
      function band(text, main) {
        // 2026-12-10 (user: "these headers are not needed" / "just one BGT VS LYSP SALE GAP heading was enough"): in the Planning gap
        // folders only the top heading stays - under GAP REPORTS the BGT VS LYSP SALE GAP band, no › DIFF GAP ... sub-bands (each
        // link's name already says its condition); inside BGT VS LYSP SALE GAP itself (its name is the page title) no bands
        if (tree === "dept:MERCH" && PLN_GAP_ROWS[fid] && !PLN_BAND) return;
        var lr = document.createElement("tr"), lt = document.createElement("td");
        lt.colSpan = cols.length;
        lt.className = main ? "pulse-mx-rowlab pulse-mx-main" : "pulse-mx-rowlab pulse-mx-subband";
        lt.style.cssText = main
          ? "background:transparent;color:var(--text,#1d2733);font-weight:700;font-size:13px;padding:10px 10px 4px;letter-spacing:.02em;border-bottom:1px solid var(--border,#d5dce5)"
          : "background:var(--surface-2,#eef2f7);color:var(--text,#1d2733);font-weight:600;font-size:12px;padding:4px 10px 4px 26px;letter-spacing:.02em";
        lt.textContent = (main ? "" : "\u203A ") + text;
        lr.appendChild(lt);
        tbody.appendChild(lr);
      }
      function cellsRow(cells, dashed) {
        var rr = document.createElement("tr");
        if (dashed) rr.style.borderTop = "1px dashed var(--border,#d5dce5)";
        cells.forEach(function (list) {
          var td = document.createElement("td"), ul = document.createElement("ul");
          list.forEach(function (x) {
            var item = document.createElement("li"), b = document.createElement("button");
            b.type = "button";
            b.className = "pulse-mx-item";
            b.setAttribute("data-mx", String(x.i));
            b.title = x.meta;
            b.textContent = x.title;
            item.appendChild(b);
            ul.appendChild(item);
          });
          if (!list.length) {
            var none = document.createElement("li");
            none.className = "pulse-mx-none";
            none.textContent = "\u2014";
            ul.appendChild(none);
          }
          td.appendChild(ul);
          rr.appendChild(td);
        });
        tbody.appendChild(rr);
      }
      if (tree === "dept:MERCH" && PLN_GAP_ROWS[fid]) {
        // 2026-12-10 (user: "one blank in gap one liner is not needed, bring it up"): the Planning gap folders list each column
        // from the top - REPORT's two entries and the four conditions' GAP entries share rows, no empty cells between them.
        // Under GAP REPORTS one BGT VS LYSP SALE GAP heading on top.
        // 2026-12-10 (user, screenshot "bring this here"): under GAP REPORTS each main folder (BGT VS LYSP SALE GAP, BGT VS AUTO
        // SALE GAP ...) gets its own heading and its own packed rows, one block below the other, instead of all in one block.
        var blocks = [], bi = {};
        groups.filter(function (g) { return !g.where; }).concat(groups.filter(function (g) { return g.where; })).forEach(function (g) {
          var m = g.where ? g.where.split(SEP)[0] : "";
          if (!PLN_HEADS[fid]) m = "";   // inside one gap folder: one block, no heading
          else if (!m && fid === "e7094994-7430-4261-9a57-95ce2b695726") m = blocks.length ? blocks[0].name : "";   // GAP REPORTS: loose reports join the first block, as before
          if (!(m in bi)) { bi[m] = blocks.length; blocks.push({ name: m, pc: [[], [], [], []] }); }
          var b = blocks[bi[m]];
          g.cells.forEach(function (l, n) { b.pc[n] = b.pc[n].concat(l); });
        });
        blocks.forEach(function (b) {
          // 24-Dec-2026 (user, MDM screenshot "i want like this"): DISPLAY's headings are MDM's light "› NAME" bands
          if (b.name) { PLN_BAND = true; band(b.name, fid !== "a4453a65-7035-43a0-9c76-c5eefda1dadb"); PLN_BAND = false; }
          var nr = Math.max(b.pc[0].length, b.pc[1].length, b.pc[2].length, b.pc[3].length);
          for (var ri = 0; ri < nr; ri++) cellsRow(b.pc.map(function (l) { return l[ri] ? [l[ri]] : []; }), ri > 0);
        });
      } else {
      groups.filter(function (g) { return !g.where; }).forEach(function (g) { cellsRow(g.cells, false); });
      groups.forEach(function (g) {   // a main folder with reports but not in the folder list (should not happen) still shows
        var t = g.where ? g.where.split(SEP)[0] : "";
        if (t && mains.indexOf(t) < 0) mains.push(t);
      });
      mains.forEach(function (m) {
        band(m, true);
        var mine = groups.filter(function (g) { return g.where && g.where.split(SEP)[0] === m; });
        if (!mine.length) {
          var er = document.createElement("tr"), et = document.createElement("td");
          et.colSpan = cols.length;
          et.className = "pulse-mx-none";
          et.style.cssText = "padding:6px 10px;color:var(--text-3,#8a94a3);font-size:12px";
          et.textContent = "No reports yet";
          er.appendChild(et);
          tbody.appendChild(er);
          return;
        }
        var lastSub = null;
        mine.forEach(function (g) {
          var parts = g.where.split(SEP), sub = parts.length > 1 ? parts[1] : "";
          var newSub = sub !== lastSub;
          if (sub && newSub) band(sub, false);
          cellsRow(g.cells, !newSub);
          lastSub = sub;
        });
      });
      }
    } else if (tree === "custom:mdm" && q.get("folder") === "81817ade-400e-4599-902a-f24e8933761d") {   /* MDM TCODE ONE COLUMN 2026-11-27 (user) */
      // T_CODE MASTER: one detailed column, process pages in sequence, bold header = "[SUBJECT]" at the start of the report description.
      thead.innerHTML = '<tr><th class="pulse-mx-head">PROCESS T-CODE</th></tr>';
      var list = entries.map(function (e, i) { return { e: e, i: i }; }).sort(function (a, b) { return (a.e.it.sort_order || 0) - (b.e.it.sort_order || 0); });
      var lastH = null, ul = null;
      list.forEach(function (o) {
        var d = (o.e.it.report && o.e.it.report.description) || "", m = /^\[([^\]]+)\]/.exec(d), hh = m ? m[1].toUpperCase() : "OTHERS";
        if (hh !== lastH) {
          var lr = document.createElement("tr"), lt = document.createElement("td");
          lt.className = "pulse-mx-rowlab pulse-mx-main";
          lt.style.cssText = "background:transparent;color:var(--text,#1d2733);font-weight:700;font-size:13px;padding:10px 10px 4px;letter-spacing:.02em;border-bottom:1px solid var(--border,#d5dce5)";
          lt.textContent = hh;
          lr.appendChild(lt); tbody.appendChild(lr);
          var rr = document.createElement("tr"), td = document.createElement("td");
          ul = document.createElement("ul"); td.appendChild(ul); rr.appendChild(td); tbody.appendChild(rr);
          lastH = hh;
        }
        var li = document.createElement("li"), b = document.createElement("button");
        b.type = "button"; b.className = "pulse-mx-item"; b.setAttribute("data-mx", String(o.i));
        b.title = o.e.it.report ? o.e.it.report.code : ""; b.textContent = o.e.it.title || "";
        li.appendChild(b); ul.appendChild(li);
      });
    } else if (tree === "custom:mdm" && (function () {   /* MDM TITLE HEADERS 2026-11-27 (user): flat folder, header = title up to VDR */
      var HRX = /^(.*?\bVDRS?\b)\s*(?:-\s*([A-Z0-9&\/]+)\b)?/i;
      var hs = {}, order = [];
      cols.forEach(function (list, n) {
        list.forEach(function (x) {
          var m = HRX.exec(x.title || ""), h = m ? m[1].trim().toUpperCase() : "OTHERS", sub = m && m[2] ? m[2].toUpperCase() : "";
          if (!hs[h]) { hs[h] = { first: x.i, subs: {}, so: [] }; order.push(h); }
          var H = hs[h];
          if (x.i < H.first) H.first = x.i;
          if (!H.subs[sub]) { H.subs[sub] = { first: x.i, cells: cols.map(function () { return []; }) }; H.so.push(sub); }
          if (x.i < H.subs[sub].first) H.subs[sub].first = x.i;
          H.subs[sub].cells[n].push(x);
        });
      });
      var named = order.filter(function (h) { return h !== "OTHERS"; }).length;   // 27-Nov: one header is enough when every report has it
      if (named < 1 || (named < 2 && (order.length > 1 || /^VDRS?$/.test(order[0])))) return false;
      order.sort(function (a, b) { return a === "OTHERS" ? 1 : b === "OTHERS" ? -1 : hs[a].first - hs[b].first; });
      order.forEach(function (h) {
        var H = hs[h];
        var lr = document.createElement("tr"), lt = document.createElement("td");
        lt.colSpan = cols.length;
        lt.className = "pulse-mx-rowlab pulse-mx-main";
        lt.style.cssText = "background:transparent;color:var(--text,#1d2733);font-weight:700;font-size:13px;padding:10px 10px 4px;letter-spacing:.02em;border-bottom:1px solid var(--border,#d5dce5)";   /* 27-Nov user: no colour, bold name only */
        lt.textContent = h;
        lr.appendChild(lt);
        tbody.appendChild(lr);
        H.so.sort(function (a, b) { return a === "" ? -1 : b === "" ? 1 : H.subs[a].first - H.subs[b].first; });
        H.so.forEach(function (sub, k) {
          var rr = document.createElement("tr");
          if (k) rr.style.borderTop = "1px dashed var(--border,#d5dce5)";
          H.subs[sub].cells.forEach(function (list) {
            var td = document.createElement("td"), ul = document.createElement("ul");
            list.forEach(function (x) {
              var item = document.createElement("li"), b = document.createElement("button");
              b.type = "button";
              b.className = "pulse-mx-item";
              b.setAttribute("data-mx", String(x.i));
              b.title = x.meta;
              b.textContent = x.title;
              item.appendChild(b);
              ul.appendChild(item);
            });
            if (!list.length) {
              var none = document.createElement("li");
              none.className = "pulse-mx-none";
              none.textContent = "\u2014";
              ul.appendChild(none);
            }
            td.appendChild(ul);
            rr.appendChild(td);
          });
          tbody.appendChild(rr);
        });
      });
      return true;
    })()) {
      /* rendered above */
    } else if (cols.length === 4 && (function () {   /* GAP BESIDE ITS REPORT 2026-12-23 (user), see GAP_PAIRS */
      var grid = pairedRows(cols);
      if (!grid) return false;
      var last = cols.map(function () { return null; });
      function label(text, blank) {   // a sub-folder's path above its first item, as in the plain layout
        var lab = document.createElement("li");
        lab.className = "pulse-mx-folder";
        lab.textContent = blank ? "\u00A0" : text;
        if (blank) lab.style.visibility = "hidden";   // keeps the row's first items level with a labelled cell beside
        return lab;
      }
      for (var r = 0; r < grid[0].length; r++) {
        var rr = document.createElement("tr");
        if (r) rr.style.borderTop = "1px dashed var(--border,#d5dce5)";
        var labs = grid.map(function (col, n) {   // which cells start with a sub-folder label
          return !!(col[r][0] && col[r][0].where && col[r][0].where !== last[n]);
        });
        var anyLab = labs.some(Boolean);
        grid.forEach(function (col, n) {
          var td = document.createElement("td"), ul = document.createElement("ul");
          td.style.verticalAlign = "top";
          if (anyLab && !labs[n] && col[r].length) ul.appendChild(label("", true));
          col[r].forEach(function (x) {
            if (x.where && x.where !== last[n]) ul.appendChild(label(x.where, false));
            last[n] = x.where;
            var item = document.createElement("li"), b = document.createElement("button");
            b.type = "button";
            b.className = "pulse-mx-item";
            b.setAttribute("data-mx", String(x.i));
            b.title = x.meta;
            b.textContent = x.title;
            item.appendChild(b);
            ul.appendChild(item);
          });
          if (!col[r].length && !r && !cols[n].length) {
            var none = document.createElement("li");
            none.className = "pulse-mx-none";
            none.textContent = "\u2014";
            ul.appendChild(none);
          }
          td.appendChild(ul);
          rr.appendChild(td);
        });
        tbody.appendChild(rr);
      }
      return true;
    })()) {
      /* rendered above */
    } else {
      var tr = document.createElement("tr");
      cols.forEach(function (list) {
        var td = document.createElement("td"), ul = document.createElement("ul"), lastWhere = null;
        list.forEach(function (x) {
          if (x.where && x.where !== lastWhere) {   // a sub-folder's reports under its path
            var lab = document.createElement("li");
            lab.className = "pulse-mx-folder";
            lab.textContent = x.where;
            ul.appendChild(lab);
          }
          lastWhere = x.where;
          var item = document.createElement("li");
          var b = document.createElement("button");
          b.type = "button";
          b.className = "pulse-mx-item";
          b.setAttribute("data-mx", String(x.i));
          b.title = x.meta;
          b.textContent = x.title;
          item.appendChild(b);
          ul.appendChild(item);
        });
        if (!list.length) {
          var none = document.createElement("li");
          none.className = "pulse-mx-none";
          none.textContent = "\u2014";
          ul.appendChild(none);
        }
        td.appendChild(ul);
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    }
    if (ownOnly && !entries.length && matrixEntries(data, fsel).length) {   // 15-Dec-2026: point to the sub-folders
      var sh = document.createElement("tr"), sd = document.createElement("td");
      sd.colSpan = cols.length;
      sd.className = "pulse-mx-pick";
      sd.textContent = "No reports are filed directly in this folder. Open a sub-folder on the left to see its reports.";
      sh.appendChild(sd);
      tbody.insertBefore(sh, tbody.firstChild);
    }
    table.appendChild(tbody);
    box.appendChild(table);
  }

  // 8. Master-list sections shown as one table inside the library (2026-11-10 T-code master, 2026-11-26 Maker-Checker):
  //    in ?tree=custom:tcode / custom:makerchecker the folders are departments. Picking one shows that department's rows right here
  //    (search, column filters, pages of 200, CSV export, "Columns" picker to show / hide columns); the top of the section shows every
  //    department. Data and the full Excel-style page come from a sopchk.py pack (PANELS[tree].api / .page).
  //    Column choice is remembered per section + department in this browser; columns blank for the whole department start hidden.
  var PANELS = {
    "custom:tcode": { api: "/api/v1/tcode-master", page: "/tcode-master", label: "T-code master", ph: "Search function, T-code, owner",
      filters: [[3, "Sub Dept"], [10, "Medium"]] },
    "custom:makerchecker": { api: "/api/v1/maker-checker", page: "/maker-checker", label: "Maker-Checker", ph: "Search function, maker, checker",
      filters: [[3, "Sub Dept"], [6, "Maker"], [7, "Checker"]] }
  };
  var TC_CSS = ".pulse-tc{margin:0 0 16px;position:relative}.pulse-tc[hidden]{display:none}" +
    ".pulse-tc-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:8px}" +
    ".pulse-tc-bar h3{margin:0 8px 0 0;font-size:15px}" +
    ".pulse-tc-bar input,.pulse-tc-bar select{padding:5px 9px;border:1px solid #d5dce5;border-radius:6px;background:#fff;color:inherit;font:inherit;font-size:13px}" +
    ".pulse-tc-bar input{min-width:220px}.pulse-tc-bar .sp{flex:1}.pulse-tc-bar .muted{color:#6a7787;font-size:12.5px}" +
    ".pulse-tc-bar button,.pulse-tc-bar a{border:1px solid #d5dce5;background:#fff;color:inherit;border-radius:6px;padding:4px 10px;font:inherit;font-size:12.5px;cursor:pointer;text-decoration:none}" +
    ".pulse-tc-bar button:disabled{opacity:.45;cursor:default}.pulse-tc-bar button[hidden]{display:none}" +
    ".pulse-tc-bar .pulse-tc-cols[aria-expanded=true]{background:#1d4ed8;border-color:#1d4ed8;color:#fff}" +
    ".pulse-tc-cpop{position:absolute;z-index:40;right:0;top:40px;width:260px;background:#fff;border:1px solid #d5dce5;border-radius:8px;box-shadow:0 8px 28px rgba(0,0,0,.18);padding:8px;font-size:13px}" +
    ".pulse-tc-cpop[hidden]{display:none}.pulse-tc-cpop .ch{display:flex;gap:6px;margin-bottom:6px}" +
    ".pulse-tc-cpop .ch button{flex:1;border:1px solid #d5dce5;background:#fff;color:inherit;border-radius:6px;padding:4px 6px;font:inherit;font-size:12px;cursor:pointer}" +
    ".pulse-tc-cpop .cl{max-height:320px;overflow:auto}.pulse-tc-cpop label{display:flex;align-items:center;gap:7px;padding:3px 4px;border-radius:4px;cursor:pointer}" +
    ".pulse-tc-cpop label:hover{background:#f6f8fb}.pulse-tc-cpop label em{margin-left:auto;font-style:normal;color:#6a7787;font-size:11.5px}" +
    ".pulse-tc-wrap{overflow:auto;max-height:calc(100vh - 260px);border:1px solid #d5dce5;border-radius:8px;background:#fff}" +
    ".pulse-tc table{border-collapse:separate;border-spacing:0;font-size:12.5px}" +
    ".pulse-tc th,.pulse-tc td{border-right:1px solid #e3e8ee;border-bottom:1px solid #e3e8ee;padding:4px 8px;white-space:nowrap;text-align:left}" +
    ".pulse-tc th{position:sticky;top:0;background:#e9eef5;font-size:11.5px;z-index:1}.pulse-tc td.n{text-align:right}" +
    ".pulse-tc td.t{max-width:320px;overflow:hidden;text-overflow:ellipsis}.pulse-tc tbody tr:hover td{background:#f6f8fb}" +
    ".pulse-tc .na{padding:14px;color:#6a7787}.pulse-tc .err{padding:14px;color:#b3261e}" +
    "@media (prefers-color-scheme:dark){.pulse-tc-wrap,.pulse-tc-bar input,.pulse-tc-bar select,.pulse-tc-bar button,.pulse-tc-bar a,.pulse-tc-cpop,.pulse-tc-cpop .ch button{background:#131c27;border-color:#2a394b}" +
    ".pulse-tc th{background:#1c2735}.pulse-tc th,.pulse-tc td{border-color:#2a394b}.pulse-tc tbody tr:hover td,.pulse-tc-cpop label:hover{background:#18222f}" +
    ".pulse-tc-bar .muted,.pulse-tc .na,.pulse-tc-cpop label em{color:#93a1b0}}";
  var tc = { tree: null, cfg: null, sheets: {}, loading: {}, fail: {}, key: null, q: "", f: {}, offset: 0, sig: null, opts: {}, empty: {}, cols: {} };

  // 08-Dec-2026 security: tcEsc / esc helpers in this file also encode the single quote; option counts from the API escaped
  function tcEsc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; });
  }
  function tcId(key) { return tc.tree + "|" + key; }
  function tcGet(path) {
    return fetch(tc.cfg.api + path, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (!r.ok) return r.json().catch(function () { return {}; }).then(function (b) { throw new Error(b.detail || b.title || ("HTTP " + r.status)); });
      return r.json();
    });
  }
  function tcSheets() {
    var t = tc.tree;
    if (tc.sheets[t] || tc.loading[t]) return tc.sheets[t];
    tc.loading[t] = true;
    tcGet("").then(function (m) { tc.sheets[t] = m.sheets || []; tc.loading[t] = false; schedule(); })
      .catch(function (e) { tc.loading[t] = false; tc.sheets[t] = []; tc.fail[t] = e.message; schedule(); });
    return null;
  }
  // Columns blank in every row of a department's sheet start hidden. Worked out once per sheet over all its rows (unfiltered).
  function tcEmpty(key) {
    var id = tcId(key);
    if (tc.empty[id]) return tc.empty[id] === "loading" ? null : tc.empty[id];
    tc.empty[id] = "loading";
    var used = null;
    (function page(off) {
      tcGet("/" + encodeURIComponent(key) + "?offset=" + off).then(function (d) {
        var n = (d.columns || []).length;
        if (!used) { used = []; for (var i = 0; i < n; i++) used.push(false); }
        (d.rows || []).forEach(function (r) {
          r.forEach(function (v, i) { if (v != null && String(v).trim() !== "") used[i] = true; });
        });
        if (d.rows && d.rows.length && off + d.rows.length < d.total) return page(off + d.rows.length);
        var out = {};
        used.forEach(function (u, i) { if (!u) out[i] = true; });
        tc.empty[id] = out;
        if (tcId(tc.key) === id) { tc.sig = null; schedule(); }
      }).catch(function () { tc.empty[id] = {}; if (tcId(tc.key) === id) { tc.sig = null; schedule(); } });
    })(0);
    return null;
  }
  // The viewer's own show / hide choices: {column index: true (shown) | false (hidden)}, kept in localStorage per section + sheet
  function tcPrefs(key) {
    var id = tcId(key);
    if (!tc.cols[id]) {
      var p = {};
      try { p = JSON.parse(localStorage.getItem("pulse-tc-cols:" + id) || "{}") || {}; } catch (e) { p = {}; }
      tc.cols[id] = p;
    }
    return tc.cols[id];
  }
  function tcSavePrefs(key) {
    try { localStorage.setItem("pulse-tc-cols:" + tcId(key), JSON.stringify(tc.cols[tcId(key)] || {})); } catch (e) { }
  }
  function tcShown(key, i) {
    var p = tcPrefs(key), e = tc.empty[tcId(key)];
    if (p.hasOwnProperty(i)) return !!p[i];
    return !(e && e !== "loading" && e[i]);
  }
  // The department of the open folder: its top-level folder's name (a sub-folder made by hand inside a department stays in it).
  function tcDept(data, folderId) {
    if (!folderId || !data) return "";
    var byId = {};
    data.folders.forEach(function (f) { byId[String(f.id)] = f; });
    var f = byId[String(folderId)], n = 0;
    while (f && f.parent_id && byId[String(f.parent_id)] && n++ < 20) f = byId[String(f.parent_id)];
    return f ? f.name : "";
  }
  function tcFilter() {
    var f = {};
    Object.keys(tc.f).forEach(function (c) { if (tc.f[c]) f[c] = [tc.f[c]]; });
    return Object.keys(f).length ? "&f=" + encodeURIComponent(JSON.stringify(f)) : "";
  }
  function tcOptions(box, col, sel, label) {
    var k = tcId(tc.key) + ":" + col, key = tc.key;
    if (tc.opts[k] && tc.opts[k] !== "loading") return fill();
    if (tc.opts[k]) return;
    tc.opts[k] = "loading";
    tcGet("/" + encodeURIComponent(key) + "/values?col=" + col).then(function (r) { tc.opts[k] = r.values || []; fill(); })
      .catch(function () { tc.opts[k] = null; });
    function fill() {
      if (box.getAttribute("data-key") !== tcId(key) || !Array.isArray(tc.opts[k])) return;
      sel.innerHTML = '<option value="">' + tcEsc(label) + ": all</option>" + tc.opts[k].filter(function (v) { return v[0] !== ""; })
        .map(function (v) { return '<option value="' + tcEsc(v[0]) + '">' + tcEsc(v[0]) + " (" + tcEsc(v[1]) + ")</option>"; }).join("");
      sel.value = tc.f[col] || "";
    }
  }
  // "Columns" picker: a tick per column of the open sheet; Show all / Reset (back to the default: blank columns hidden)
  function tcColsPop(box) {
    var pop = box.querySelector(".pulse-tc-cpop"), cols = tc.columns || [];
    var e = tc.empty[tcId(tc.key)];
    pop.querySelector(".cl").innerHTML = cols.map(function (c, i) {
      return '<label><input type="checkbox" data-i="' + i + '"' + (tcShown(tc.key, i) ? " checked" : "") + "> <span>" +
        tcEsc(String(c.name).replace(/\n/g, " ")) + "</span>" + (e && e !== "loading" && e[i] ? "<em>blank</em>" : "") + "</label>";
    }).join("") || '<div class="na">No columns</div>';
  }
  function tcColsCount(box) {
    var cols = tc.columns || [], n = 0;
    cols.forEach(function (c, i) { if (!tcShown(tc.key, i)) n++; });
    box.querySelector(".pulse-tc-cols").textContent = "Columns" + (n ? " (" + n + " hidden)" : "") + " ▾";
  }
  function tcLoad(box) {
    var ec = tc.empty[tcId(tc.key)];
    if (!ec || ec === "loading") return;   // drawn once the blank columns are known (tcEmpty re-schedules), so they never flash
    var sig = [tc.tree, tc.key, tc.q, JSON.stringify(tc.f), tc.offset].join("\u0001");
    if (tc.sig === sig) return;
    tc.sig = sig;
    var wrap = box.querySelector(".pulse-tc-wrap"), stat = box.querySelector(".pulse-tc-stat");
    tcGet("/" + encodeURIComponent(tc.key) + "?offset=" + tc.offset + "&q=" + encodeURIComponent(tc.q) + tcFilter()).then(function (d) {
      if (tc.sig !== sig) return;
      tc.last = d;
      tcDraw(box);
      var to = Math.min(d.offset + d.rows.length, d.total);
      stat.textContent = d.total ? (d.offset + 1) + "–" + to + " of " + d.total + " rows" : "0 rows";
      box.querySelector(".pulse-tc-prev").disabled = d.offset <= 0;
      box.querySelector(".pulse-tc-next").disabled = to >= d.total;
    }).catch(function (e) {
      if (tc.sig !== sig) return;
      tc.sig = null;
      wrap.innerHTML = '<div class="err">' + tcEsc(e.message) + "</div>";
    });
  }
  function tcDraw(box) {   // the last page of rows, with the shown columns only (re-drawn right away when a column is ticked)
    var d = tc.last, wrap = box.querySelector(".pulse-tc-wrap");
    if (!d) return;
    var cols = d.columns || [];
    tc.columns = cols;
    var show = function (i) { return tcShown(tc.key, i); };
    var vis = cols.map(function (c, i) { return i; }).filter(show);
    tcColsCount(box);
    if (!box.querySelector(".pulse-tc-cpop").hidden) tcColsPop(box);
    if (!vis.length) { wrap.innerHTML = '<div class="na">All columns are hidden. Pick some under Columns.</div>'; return; }
    var html = "<table><thead><tr>" + vis.map(function (i) { return "<th>" + tcEsc(String(cols[i].name).replace(/\n/g, " ")) + "</th>"; }).join("") +
      "</tr></thead><tbody>" + (d.rows || []).map(function (r) {
        return "<tr>" + vis.map(function (i) {
          var v = r[i], t = v == null ? "" : String(v);
          return '<td class="' + (cols[i] && cols[i].fmt === "num" ? "n" : "t") + '" title="' + tcEsc(t) + '">' + tcEsc(t) + "</td>";
        }).join("") + "</tr>";
      }).join("") + "</tbody></table>";
    wrap.innerHTML = d.rows && d.rows.length ? html : '<div class="na">No rows match.</div>';
  }
  function tcodePanel(root, section, q, tree) {
    var box = section.querySelector(":scope > .pulse-tc");
    var mx = section.querySelector(":scope > .pulse-matrix");
    if (mx && !mx.hidden) mx.hidden = true;
    var data = treeData(tree);
    if (editing(section)) {   // the web app's own list (new folder, reorder) while editing
      setAttr(section, "data-pulse-matrix", false);
      if (box && !box.hidden) box.hidden = true;
      return;
    }
    setAttr(section, "data-pulse-matrix", true);   // hides the web app's item list; the panel is the content
    if (!document.getElementById("pulse-tc-css")) {
      var st = document.createElement("style"); st.id = "pulse-tc-css"; st.textContent = TC_CSS; document.head.appendChild(st);
    }
    if (box && box.getAttribute("data-tree") !== tree) { box.parentNode.removeChild(box); box = null; }   // another section: rebuild the bar
    if (!box) {
      tc.tree = tree; tc.cfg = PANELS[tree]; tc.key = null; tc.last = null; tc.sig = null;
      box = document.createElement("div");
      box.className = "pulse-tc";
      box.setAttribute("data-tree", tree);
      box.innerHTML = '<div class="pulse-tc-bar"><h3 class="pulse-tc-title"></h3>' +
        '<input type="search" class="pulse-tc-q" placeholder="' + tcEsc(tc.cfg.ph) + '" aria-label="Search">' +
        tc.cfg.filters.map(function (f) {
          return '<select class="pulse-tc-f" data-col="' + f[0] + '" aria-label="' + tcEsc(f[1]) + '"><option value="">' + tcEsc(f[1]) + ": all</option></select>";
        }).join("") +
        '<span class="muted pulse-tc-stat"></span><span class="sp"></span>' +
        '<button type="button" class="pulse-tc-prev">‹ Previous</button><button type="button" class="pulse-tc-next">Next ›</button>' +
        '<button type="button" class="pulse-tc-cols" aria-expanded="false" aria-haspopup="true" title="Show or hide columns">Columns ▾</button>' +
        '<a class="pulse-tc-export" title="Download these rows as CSV (Excel)">⬇ Export</a>' +
        '<a class="pulse-tc-full" title="Excel-style column filters and sort">Open full view</a></div>' +
        '<div class="pulse-tc-cpop" hidden role="dialog" aria-label="Show or hide columns"><div class="ch">' +
        '<button type="button" data-a="all">Show all</button><button type="button" data-a="none">Hide all</button>' +
        '<button type="button" data-a="reset">Reset</button></div><div class="cl"></div></div>' +
        '<div class="pulse-tc-wrap"><div class="na">Loading…</div></div>';
      var cards = sectionChild(section, "UL", "grid");
      var before = itemList(section) || (cards ? cards.nextSibling : sectionChild(section, "P", "text-xs"));
      if (before) section.insertBefore(box, before); else section.appendChild(box);
      var timer = null;
      box.querySelector(".pulse-tc-q").addEventListener("input", function (e) {
        clearTimeout(timer);
        var v = e.target.value;
        timer = setTimeout(function () { tc.q = v.trim(); tc.offset = 0; tcLoad(box); tcLinks(box); }, 350);
      });
      Array.prototype.forEach.call(box.querySelectorAll(".pulse-tc-f"), function (sel) {
        sel.addEventListener("change", function (e) { tc.f[sel.getAttribute("data-col")] = e.target.value; tc.offset = 0; tcLoad(box); tcLinks(box); });
      });
      box.querySelector(".pulse-tc-prev").addEventListener("click", function () { tc.offset = Math.max(0, tc.offset - 200); tcLoad(box); });
      box.querySelector(".pulse-tc-next").addEventListener("click", function () { tc.offset += 200; tcLoad(box); });
      var cb = box.querySelector(".pulse-tc-cols"), pop = box.querySelector(".pulse-tc-cpop");
      cb.addEventListener("click", function (e) {
        e.stopPropagation();
        pop.hidden = !pop.hidden;
        cb.setAttribute("aria-expanded", String(!pop.hidden));
        if (!pop.hidden) { pop.style.top = (cb.offsetTop + cb.offsetHeight + 4) + "px"; tcColsPop(box); }
      });
      pop.addEventListener("click", function (e) { e.stopPropagation(); });
      pop.addEventListener("change", function (e) {
        var i = e.target.getAttribute && e.target.getAttribute("data-i");
        if (i == null || !tc.key) return;
        tcPrefs(tc.key)[i] = e.target.checked;
        tcSavePrefs(tc.key); tcDraw(box);
      });
      Array.prototype.forEach.call(pop.querySelectorAll(".ch button"), function (b) {
        b.addEventListener("click", function () {
          if (!tc.key) return;
          var a = b.getAttribute("data-a"), p = {};
          if (a !== "reset") (tc.columns || []).forEach(function (c, i) { p[i] = a === "all"; });
          tc.cols[tcId(tc.key)] = p;
          tcSavePrefs(tc.key); tcDraw(box); tcColsPop(box);
        });
      });
      document.addEventListener("click", function () {
        if (!pop.hidden) { pop.hidden = true; cb.setAttribute("aria-expanded", "false"); }
      });
    }
    if (box.hidden) box.hidden = false;
    var sheets = tcSheets();
    if (!sheets || !data) return;   // re-run by schedule() once loaded
    if (!sheets.length) {
      box.querySelector(".pulse-tc-wrap").innerHTML = '<div class="err">' + tcEsc(tc.cfg.label) + " is not available" +
        (tc.fail[tree] ? ": " + tcEsc(tc.fail[tree]) : "") + "</div>";
      return;
    }
    var dept = tcDept(data, q.get("folder")), want = null;
    sheets.forEach(function (s) { if (dept && s.sheet.toUpperCase() === dept.trim().toUpperCase()) want = s; });
    if (!want) want = sheets.filter(function (s) { return s.key === "ALL"; })[0] || sheets[0];
    if (dept && want.key === "ALL") want = { key: null, sheet: dept };   // a folder that is not a department of the list
    if (box.getAttribute("data-key") !== tcId(want.key)) {
      box.setAttribute("data-key", tcId(want.key));
      tc.key = want.key; tc.q = ""; tc.f = {}; tc.offset = 0; tc.sig = null; tc.last = null;
      box.querySelector(".pulse-tc-wrap").innerHTML = '<div class="na">Loading…</div>';
      box.querySelector(".pulse-tc-stat").textContent = "";
      box.querySelector(".pulse-tc-q").value = "";
      box.querySelector(".pulse-tc-cpop").hidden = true;
      box.querySelector(".pulse-tc-cols").setAttribute("aria-expanded", "false");
      box.querySelector(".pulse-tc-cols").textContent = "Columns ▾";
      setText(box.querySelector(".pulse-tc-title"), want.key ? tc.cfg.label + " · " + want.sheet : want.sheet);
      Array.prototype.forEach.call(box.querySelectorAll(".pulse-tc-f"), function (sel) {
        var col = sel.getAttribute("data-col"), label = sel.getAttribute("aria-label");
        sel.innerHTML = '<option value="">' + tcEsc(label) + ": all</option>";
        if (want.key) tcOptions(box, col, sel, label);
      });
      if (!want.key) {
        box.querySelector(".pulse-tc-wrap").innerHTML = '<div class="na">This folder is not a department of the ' + tcEsc(tc.cfg.label) + ".</div>";
        return;
      }
      tcLinks(box);
    }
    if (tc.key) { tcEmpty(tc.key); tcLoad(box); }
  }
  function tcLinks(box) {
    if (!tc.key) return;
    box.querySelector(".pulse-tc-export").href = tc.cfg.api + "/" + encodeURIComponent(tc.key) + "/export?x=1&q=" + encodeURIComponent(tc.q) + tcFilter();
    box.querySelector(".pulse-tc-full").href = tc.cfg.page + "?sheet=" + encodeURIComponent(tc.key);
  }

  // Admin > Reports catalog: a "Matrix column" dropdown in every row, saved as soon as it changes.
  var catalog = null, catalogLoading = false;
  function loadCatalog() {
    if (catalogLoading) return;
    catalogLoading = true;
    fetch("/api/v1/reports/catalog", { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (res) {
        catalogLoading = false;
        catalog = {};
        ((res && res.data) || []).forEach(function (r) { catalog[r.code] = r.matrix || ""; });
        schedule();
      })
      .catch(function () { catalogLoading = false; });
  }

  function matrixSelect(code, name) {
    var s = document.createElement("select");
    s.className = "select pulse-mx-select";
    s.setAttribute("aria-label", "Matrix column for " + name);
    s.setAttribute("data-code", code);
    var auto = MATRIX[byName(name, "")];
    [["", "Auto: " + auto[0] + " · " + auto[1]]].concat(MATRIX_KEYS.map(function (k, n) {
      return [k, MATRIX[n][0] + " · " + MATRIX[n][1]];
    })).forEach(function (o) {
      var opt = document.createElement("option");
      opt.value = o[0];
      opt.textContent = o[1];
      s.appendChild(opt);
    });
    return s;
  }

  function catalogColumn() {
    if (location.pathname !== "/admin/reports") return;
    var table = document.querySelector("table.data");
    var headRow = table && table.querySelector("thead tr");
    if (!headRow || !headRow.firstElementChild || headRow.firstElementChild.textContent.trim() !== "Report") return;
    if (!catalog) { loadCatalog(); return; }
    if (!headRow.querySelector(".pulse-mx-th")) {
      var th = document.createElement("th");
      th.scope = "col";
      th.className = "pulse-mx-th";
      th.textContent = "Matrix column";
      th.title = "Where the report shows in a library folder: Report / Gap, One liner / Detailed. Auto = from the report name.";
      headRow.insertBefore(th, headRow.lastElementChild);
    }
    var rows = table.querySelectorAll("tbody > tr");
    for (var i = 0; i < rows.length; i++) {
      var tr = rows[i];
      var codeEl = tr.firstElementChild && tr.firstElementChild.querySelector(".text-xs");
      var nameEl = tr.firstElementChild && tr.firstElementChild.querySelector("a");
      if (!codeEl) continue;
      var code = codeEl.textContent.trim();
      var td = tr.querySelector(":scope > .pulse-mx-td");
      if (td && td.getAttribute("data-code") !== code) { td.remove(); td = null; }   // a reused row
      if (!td) {
        td = document.createElement("td");
        td.className = "pulse-mx-td";
        td.setAttribute("data-code", code);
        td.appendChild(matrixSelect(code, nameEl ? nameEl.textContent.trim() : code));
        tr.insertBefore(td, tr.lastElementChild);
      }
      var sel = td.querySelector("select");
      var want = catalog[code] || "";
      if (!sel.hasAttribute("data-busy") && sel.value !== want) sel.value = want;
    }
  }

  document.addEventListener("change", function (e) {
    var sel = e.target;
    if (!sel.classList || !sel.classList.contains("pulse-mx-select")) return;
    var code = sel.getAttribute("data-code"), before = catalog ? catalog[code] || "" : "";
    sel.setAttribute("data-busy", "");
    sel.disabled = true;
    fetch("/api/v1/admin/reports/" + encodeURIComponent(code) + "/matrix", {
      method: "PUT", credentials: "same-origin",
      headers: { "Content-Type": "application/json", Accept: "application/json", "X-CSRF-Token": csrfToken() },
      body: JSON.stringify({ matrix: sel.value || null }),
    }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      if (catalog) catalog[code] = sel.value;
      treeCache = {};   // the library picks the new column up on its next look
      sel.classList.add("pulse-mx-saved");
      setTimeout(function () { sel.classList.remove("pulse-mx-saved"); }, 1500);
    }).catch(function (err) {
      sel.value = before;
      window.alert("Could not save the matrix column for " + code + " (" + err.message + ").");
    }).then(function () {
      sel.removeAttribute("data-busy");
      sel.disabled = false;
    });
  });

  function libMatrix() {
    var chips = document.querySelector('[role="group"][aria-label="Library"]');
    if (chips && chips.parentElement) reportMatrix(chips.parentElement);
  }

  // The web app's breadcrumb (department > folder > ...) takes a row of its own above the folders. Its parts are
  // copied into the bar instead (the row is hidden by overrides.css); a click on a copy clicks the original, so
  // the web app does the navigating. Rebuilt only when the path changes, so the observer does not loop.
  function crumbParts(root) {
    var nav = root.querySelector('section[aria-label="Folder contents"] > nav[aria-label="Breadcrumb"]');
    if (!nav) return null;
    var parts = [];
    for (var i = 0; i < nav.children.length; i++) {
      var c = nav.children[i];
      var el = c.tagName === "BUTTON" ? c : c.querySelector("button, [aria-current]");
      if (el) parts.push({ text: el.textContent.trim(), button: el.tagName === "BUTTON" ? el : null });
    }
    return parts;
  }

  function renderCrumbs(box, root, fallback) {
    var parts = crumbParts(root) || [{ text: fallback, button: null }];
    var sig = parts.map(function (p) { return (p.button ? "b:" : "s:") + p.text; }).join("\u0001");
    if (box.getAttribute("data-sig") === sig) return;
    box.setAttribute("data-sig", sig);
    box.textContent = "";
    parts.forEach(function (p, i) {
      if (i > 0) {
        var sep = document.createElement("span");
        sep.className = "pulse-crumb-sep";
        sep.setAttribute("aria-hidden", "true");
        sep.textContent = "›";
        box.appendChild(sep);
      }
      var last = i === parts.length - 1;
      var el = document.createElement(p.button && !last ? "button" : "span");
      el.className = "pulse-crumb";
      el.textContent = p.text;
      if (el.tagName === "BUTTON") { el.type = "button"; el.setAttribute("data-crumb", String(i)); }
      if (last) el.setAttribute("aria-current", "page");
      box.appendChild(el);
    });
  }

  document.addEventListener("click", function (e) {
    if (!e.target.closest) return;
    var mx = e.target.closest(".pulse-matrix button[data-mx]");
    if (mx) {
      var box = mx.closest(".pulse-matrix");
      var entry = box && box._entries && box._entries[Number(mx.getAttribute("data-mx"))];
      if (entry) openEntry(entry.it);
      return;
    }
    var crumb = e.target.closest(".pulse-lib-crumbs button[data-crumb]");
    if (crumb) {
      var root = crumb.closest("[data-pulse-lib]");
      var parts = root && crumbParts(root);
      var p = parts && parts[Number(crumb.getAttribute("data-crumb"))];
      if (p && p.button) p.button.click();
      return;
    }
    if (e.target.closest(".pulse-lib-toggle")) { libOpen = !libOpen; schedule(); }
    else if (e.target.closest(".pulse-lib-tree")) {
      if (isMdm()) { try { localStorage.setItem(MDM_TREE_KEY, mdmTreeHidden() ? "0" : "1"); } catch (err) { /* storage blocked */ } }
      else {
      treeHidden = !treeHidden;
      try { localStorage.setItem(TREE_KEY, treeHidden ? "1" : "0"); } catch (err) { /* storage blocked */ }
      }
      schedule();
    }
    else if (e.target.closest('[role="group"][aria-label="Library"] button.chip')) { libOpen = false; schedule(); }
  });

  function loadLabels() {
    fetch("/api/v1/me", { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (me) {
        if (!me || !me.nav) return;
        labels = {};
        me.nav.forEach(function (n) { labels[n.path] = n.label; });
        fixLabels();
      })
      .catch(function () { /* signed out or offline: nothing to fix */ });
  }

  function fixLabels() {
    if (!labels) return;
    var links = document.querySelectorAll("a.rail-link");
    for (var i = 0; i < links.length; i++) {
      var a = links[i], label = labels[a.getAttribute("href")];
      if (!label) continue;
      if (!a.getAttribute("title")) a.setAttribute("title", label);
      if (!a.getAttribute("aria-label")) a.setAttribute("aria-label", label);
      var span = a.querySelector("span.truncate");
      if (span && !span.textContent.trim()) span.textContent = label;
    }
  }

  // A rail link with a query is active only when every one of its query values is in the address; a plain link
  // gives way when a query link on the same path is active.
  function fixActive() {
    var links = document.querySelectorAll("a.rail-link");
    var here = new URLSearchParams(location.search), winners = {}, i, a, u;
    for (i = 0; i < links.length; i++) {
      a = links[i];
      u = new URL(a.getAttribute("href") || "", location.href);
      if (!u.search) continue;
      var match = u.pathname === location.pathname;
      u.searchParams.forEach(function (v, k) { if (here.get(k) !== v) match = false; });
      setInactive(a, !match);
      if (match) winners[u.pathname] = true;
    }
    for (i = 0; i < links.length; i++) {
      a = links[i];
      u = new URL(a.getAttribute("href") || "", location.href);
      if (!u.search) setInactive(a, !!winners[u.pathname]);
    }
  }

  function setInactive(a, off) {
    if (off) { if (!a.hasAttribute("data-pulse-inactive")) a.setAttribute("data-pulse-inactive", ""); }
    else if (a.hasAttribute("data-pulse-inactive")) a.removeAttribute("data-pulse-inactive");
  }

  var queued = false;
  // 7. Report builder (2026-10-30): on Dynamic reports, two cards above the report list - Report grid and Analysis
  //    grid - open /report-builder raw (no levels, no columns yet). Saved builder views are opened on that page.
  var RB_CSS = ".pulse-rb{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));margin:0 0 16px}" +
    ".pulse-rb a{display:flex;gap:12px;align-items:flex-start;padding:14px 16px;border:1px solid #dde3ea;border-radius:12px;background:#fff;color:inherit;text-decoration:none}" +
    ".pulse-rb a:hover{border-color:#1d4ed8;box-shadow:0 2px 10px rgba(29,78,216,.12)}" +
    ".pulse-rb i{flex:0 0 34px;height:34px;border-radius:9px;background:#e3ecfd;color:#1d4ed8;display:grid;place-items:center;font-style:normal;font-weight:700}" +
    ".pulse-rb b{display:block;font-size:14px}.pulse-rb span{display:block;font-size:12.5px;color:#6a7787;margin-top:2px}" +
    ".pulse-rb em{font-style:normal;font-size:10.5px;font-weight:700;letter-spacing:.05em;padding:1px 7px;border-radius:999px;background:#eef1f5;color:#3f4c5c;margin-left:6px;vertical-align:1px}" +
    "@media (prefers-color-scheme:dark){.pulse-rb a{background:#131c27;border-color:#243243}.pulse-rb i{background:#152447;color:#8fb0ff}.pulse-rb em{background:#18222f;color:#c3cdd8}}";
  // The cards appear only once the server serves the builder (after update.bat); until then its address falls to
  // the web app's catch-all, which answers HTML instead of the script.
  var rbLive = null;
  function builderEntry() {
    var box = document.querySelector(".pulse-rb");
    var on = location.pathname === "/reports" && new URLSearchParams(location.search).get("section") === "dynamic";
    if (!on) { if (box) box.remove(); return; }
    if (box) return;
    if (rbLive === null) {
      rbLive = false;
      fetch("/report-builder/app.js", { credentials: "same-origin" })   // the server answers HEAD with 405
        .then(function (r) { rbLive = r.ok && /javascript/.test(r.headers.get("content-type") || ""); if (rbLive) schedule(); })
        .catch(function () { /* offline */ });
      return;
    }
    if (!rbLive) return;
    var input = document.querySelector('input[placeholder="Search reports"]');
    var bar = input && input.closest(".toolbar");
    if (!bar || !bar.parentNode) return;
    if (!document.getElementById("pulse-rb-css")) {
      var st = document.createElement("style"); st.id = "pulse-rb-css"; st.textContent = RB_CSS; document.head.appendChild(st);
    }
    box = document.createElement("div");
    box.className = "pulse-rb";
    box.innerHTML =
      '<a href="/report-builder?grid=report"><i>▦</i><div><b>Report grid <em>RAW</em></b><span>Department → time, product, plant, parameter → Report / Gap, one liner or detailed → KPI columns.</span></div></a>' +
      '<a href="/report-builder?grid=analysis"><i>⊞</i><div><b>Analysis grid <em>RAW</em></b><span>The same picks as a cross-tab: rows by hierarchy, columns across periods or any field.</span></div></a>';
    bar.parentNode.insertBefore(box, bar);
  }

  // 7. Own pages are not external (11-Dec-2026, V64150: "why external link?"): the web app's report page says
  //    "External report" and opens a new tab for every link report, also for V2Pulse's own pages (the MIS Excel grids
  //    /mis/...). When the link's address is this site (a path, or the V2Pulse host), the card says "Opens in V2Pulse",
  //    the button loses its external-link icon and opens the page in the same tab. The open is still logged
  //    (POST /reports/<code>/open, as the web app does). Real external links are left as they are.
  var OWN_HOSTS = ["v2pulse.v2retail.com"];
  function ownPath(url) {
    var u = String(url || "").trim();
    if (/^\/(?!\/)/.test(u)) return u;
    try {
      var p = new URL(u);
      if (p.host === location.host || OWN_HOSTS.indexOf(p.host) >= 0) return p.pathname + p.search + p.hash;
    } catch (e) { /* not a URL */ }
    return null;
  }
  // same addresses as pulse-misxl.js embed(): those stay in the report page
  // 15-Dec-2026: + the MRST / MRDC GAP pages (/mis/stk-plan-mrst-gap-*, /mis/stk-plan-mrdc-gap-*, incl. Planning > DISPLAY) -
  // pulse-misxl.js frames them since 14-Dec but they were missing here, so the report page jumped to the MIS workspace
  var EMBEDDED = /^\/mis\/(?:(?:alc|pln|stk-plan)-explorer\?|stk-plan-(?:dc|mrst-gap-\w+|mrdc-gap-\w+)(?:[?#]|$)|hr-gap\?|scm-summary(?:[?#]|$)|(?:asn|pp)-(?:report|dashboard|summary)(?:[?#]|$)|sampling-(?:oneliner|report)(?:[?#]|$)|ppt-(?:report|summary|dashboard)(?:[?#]|$)|vgrt-(?:report|summary|dashboard)(?:[?#]|$)|grt-report(?:[?#]|$)|vmeet-(?:summary|report)(?:[?#]|$)|plng-(?:nat-model|st-bom|st-bom-summary|co-bom-summary)(?:[?#]|$)|pln-prj-tracker(?:[?#]|$))/;   // 31-Dec-2026 V65022: + PLANNING - PROJECT TRACKER 2026-27 (opens inside its report page, not the MIS workspace)   // 16-Dec-2026: + ASN DETAILED REPORT (PO COMT > ASN); 22-Dec-2026: + PRESENTATION (ppt-*), else its report page reloaded without end   // 24-Dec-2026: + PLANOGRAM — NATIONAL MODEL
  function ownLinkCard() {
    var m = /^\/reports\/view\/([^/?#]+)/.exec(location.pathname);
    if (!m) return;
    [].forEach.call(document.querySelectorAll("div.font-semibold"), function (t) {
      if (t.getAttribute("data-pulse-own") || t.textContent.trim() !== "External report") return;
      var box = t.parentNode, urlEl = box && box.querySelector(".muted"), path = urlEl && ownPath(urlEl.textContent);
      var btn = box && box.parentNode && box.parentNode.querySelector("button.btn-primary");
      if (!path || !btn) return;
      // 14-Dec-2026 (user: "these reports are not opening" - the 8 allocation GAP reports): the MIS Excel grids that
      // pulse-misxl.js shows INSIDE this report page (embed=1 frame) must not be opened top-level here - the explorer
      // sends a top-level open back to its report page, so the two redirects looped and the report never showed.
      if (EMBEDDED.test(path)) return;
      t.setAttribute("data-pulse-own", "1");
      setText(t, "Opens in V2Pulse");
      var ic = btn.querySelector("svg"); if (ic) ic.style.display = "none";
      var open = function (replace) {
        var go = function () { if (replace) location.replace(path); else location.href = path; };
        fetch("/api/v1/reports/" + m[1] + "/open", { method: "POST", credentials: "same-origin",
          headers: { Accept: "application/json", "X-CSRF-Token": csrfToken() } }).then(go, go);
      };
      btn.addEventListener("click", function (e) { e.preventDefault(); e.stopImmediatePropagation(); open(false); }, true);
      // "no external link, direct open" (11-Dec-2026, V64150): an own page opens straight away; the viewer card is
      // replaced in the history, so Back returns to the folder.
      setText(t, "Opening…");
      open(true);
    });
  }

  function schedule() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(function () { queued = false; fixLabels(); fixActive(); splitLibrary(); compactLibrary(); libMatrix(); catalogColumn(); builderEntry(); ownLinkCard(); });
  }
  new MutationObserver(schedule).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", schedule);

  document.addEventListener("click", function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest ? e.target.closest("a[href]") : null;
    if (!a || a.target === "_blank") return;
    var href = a.getAttribute("href");
    var xl = href && XL_PAGE(href);   // 24-Dec-2026 V65022: PLANOGRAM — NATIONAL MODEL opens its Excel grid
    if (xl) { e.preventDefault(); e.stopPropagation(); window.location.assign(xl); return; }
    if (href && SERVER_PAGES.test(href)) {
      e.preventDefault();
      e.stopPropagation();
      window.location.assign(href);
    }
  }, true);

  // Jumps made inside the web app (command palette, search) would land on its catch-all route, which sends you
  // home; load those as pages instead.
  ["pushState", "replaceState"].forEach(function (fn) {
    var orig = history[fn];
    history[fn] = function (state, title, url) {
      if (url != null) {
        var path = new URL(String(url), location.href);
        var xl = path.origin === location.origin && XL_PAGE(path.pathname);
        if (xl) { window.location.assign(xl); return; }
        if (path.origin === location.origin && SERVER_PAGES.test(path.pathname)) {
          window.location.assign(path.pathname + path.search);
          return;
        }
      }
      var r = orig.apply(this, arguments);
      schedule(); // a query-only change (switching library tree) may not touch the sidebar DOM
      return r;
    };
  });

  loadLabels();
  loadTrees();
})();

// 7. ARTICLE 360 DEGREE drill-down + compact columns + ONE LINER dashboard (2026-11-11, user request, MDM).
//    Only on the masters mdm-art360-one-liner / -summary / -detailed.
//    - ONE LINER: a click on an FG-ARTICLE cell opens the SUMMARY filtered to that article.
//    - SUMMARY:   a click on an FG-ARTICLE cell opens the DETAILED filtered to that article.
//      (filter in the URL: ?f=[{"col":"FG_ARTICLE","op":"eq","value":"<article>"}]; Ctrl/middle click = new tab.)
//    - HL cells (image URL) open the article image in a new tab.
//    - Columns fit their content (no stretching to the full width, tighter padding), like Excel auto-fit.
//    - ONE LINER only: a small tabular DASHBOARD above the grid (no separate report). It reads the ONE LINER's own rows
//      (CRTN_DT in the last 30 days up to LD = yesterday IST) and counts articles per gap range for LD / LAST 7 DAYS /
//      LAST 30 DAYS, with DIV chips. A click on a count filters the grid below
//      (CRTN_DT period + DIV + the gap's range column). The range columns are hidden ONE LINER columns (view
//      PULSE.V_MST_ART360_ONE_LINER). "Hide" folds the panel (remembered in this browser).
//    The grid cells are only marked with data-a360 attributes; the web app's own markup is not changed.
(function () {
  "use strict";
  var NEXT = { "mdm-art360-one-liner": "mdm-art360-summary", "mdm-art360-summary": "mdm-art360-detailed",
    /* 23-Dec-2026 (user): GAP and ATR the same way */ "mdm-art360-gap-lines": "mdm-art360-summary",
    "mdm-art360-gap": "mdm-art360-gap-summary", "mdm-art360-gap-summary": "mdm-art360-gap-detailed",
    "mdm-art360-gap-atr": "mdm-art360-atr-summary", "mdm-art360-atr-summary": "mdm-art360-atr-detailed" };
  var OL = "mdm-art360-one-liner";
  var RX = /^\/masters\/view\/(mdm-art360-[a-z-]+)/;
  var queued = false;

  // 11-Nov-2026 (user): only two tables - BGT-VDR and ACT-V2 - VDR (first column header DESC since 12-Nov). The rest (DIFF %, VDR vs ACT-V2, ACT-V2 vs BGT,
  // COST % OF MRP, FINAL COST, VENDOR WISE, FG-MAJ WISE) were removed.
  var GAPS = [
    { t: "BGT - VDR (VDR PR PC COST vs AUTO-BGT)", c: "VDR_VS_BGT", r: ["ABOVE BGT >20%", "ABOVE BGT 0-20%", "WITHIN BGT", "NO BGT", "NO VDR COST"], bad: 2 },
    { t: "ACT-V2 - VDR (DIFF IN VALUE Rs)", c: "DIFF_RANGE", r: ["MORE THAN 100", "50 TO 100", "LESS THAN 50", "NO VDR COST"], bad: 1 }
  ];
  var OPTIONAL = { "SAME": 1, "NO VDR COST": 1, "NO BGT": 1, "NO MRP": 1, "NO ACT-V2": 1 }; // shown only when > 0

  function code() { var m = RX.exec(location.pathname); return m ? m[1] : null; }

  function css() {
    if (document.getElementById("a360-style")) return;
    var st = document.createElement("style");
    st.id = "a360-style";
    st.textContent =
      "body[data-a360] main table.data{width:max-content;min-width:0}" +
      "body[data-a360] main table.data th{padding:6px 6px}" +
      "body[data-a360] main table.data td{padding:5px 6px}" +
      "body[data-a360] td[data-a360=art]{color:#1d4ed8;text-decoration:underline;cursor:pointer;font-weight:600}" +
      "body[data-a360] td[data-a360=art]:hover{background:#dbeafe !important}" +
      "body[data-a360] td[data-a360=hl]{cursor:pointer;font-size:0 !important;white-space:nowrap}" +   /* 18-Nov user: show only HL */
      "body[data-a360] td[data-a360=hl]::after{content:\"HL\";font-size:12px;font-weight:600;color:#1d4ed8;text-decoration:underline}" +
      // dashboard
      ".a360-db{border:1px solid var(--border,#e2e8f0);border-radius:8px;background:var(--surface,#fff);margin:0 0 10px;padding:8px 10px;font-size:12px}" +
      ".a360-db .hd{display:flex;align-items:center;gap:8px;flex-wrap:wrap}" +
      ".a360-db .hd b{font-size:13px;letter-spacing:.02em}" +
      ".a360-db .hd .sp{flex:1}.a360-db .muted{color:var(--text-2,#64748b)}" +
      ".a360-db .chip{border:1px solid var(--border,#cbd5e1);border-radius:999px;padding:1px 9px;cursor:pointer;background:transparent;font:inherit;color:inherit}" +
      ".a360-db .chip.on{background:#1d4ed8;border-color:#1d4ed8;color:#fff}" +
      ".a360-db .kpis{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}" +
      ".a360-db .kpi{border:1px solid var(--border,#e2e8f0);border-radius:6px;padding:4px 10px;min-width:118px}" +
      ".a360-db .kpi span{display:block;font-size:10.5px;color:var(--text-2,#64748b);text-transform:uppercase}" +
      ".a360-db .kpi strong{font-size:16px}.a360-db .kpi.warn strong{color:#b91c1c}" +
      ".a360-db .grid{display:flex;flex-wrap:wrap;gap:8px;align-items:flex-start}" +
      ".a360-db table{border-collapse:collapse;font-size:11.5px;width:max-content}" +
      ".a360-db caption{text-align:left;font-weight:700;padding:0 0 2px;font-size:11.5px}" +
      ".a360-db th,.a360-db td{border:1px solid var(--border,#e2e8f0);padding:2px 6px;white-space:nowrap}" +
      ".a360-db th{background:var(--surface-2,#f1f5f9);font-weight:600;text-align:center}" +
      ".a360-db td.n{text-align:right}.a360-db td.p{text-align:right;color:var(--text-2,#64748b)}" +
      ".a360-db td.c{color:#1d4ed8;cursor:pointer;font-weight:600}.a360-db td.c:hover{background:#dbeafe;text-decoration:underline}" +
      ".a360-db tr.bad td:first-child{color:#b91c1c;font-weight:600}.a360-db tr.tot td{font-weight:700;background:var(--surface-2,#f8fafc)}";
    document.head.appendChild(st);
  }

  function colIndex(table, label) {
    var row = table.tHead && table.tHead.rows[0];
    if (!row) return -1;
    for (var i = 0; i < row.cells.length; i++) {
      var th = row.cells[i], t = (th.getAttribute("title") || "").split(" - drag")[0].trim();
      if (!t) t = (th.textContent || "").trim();
      if (t === label) return i;
    }
    return -1;
  }

  // ---------- dashboard (ONE LINER) ----------
  var DB = { rows: null, loading: false, err: null, div: "TOTAL", el: null, at: 0 };
  function hidden() { try { return localStorage.getItem("a360.db.hide") === "1"; } catch (e) { return false; } }
  function setHidden(v) { try { if (v) localStorage.setItem("a360.db.hide", "1"); else localStorage.removeItem("a360.db.hide"); } catch (e) { /* private */ } }
  function isoDay(d) { return d.toISOString().slice(0, 10); }
  function periods() {
    var ist = new Date(Date.now() + 330 * 60000), ld = new Date(Date.UTC(ist.getUTCFullYear(), ist.getUTCMonth(), ist.getUTCDate() - 1));
    var back = function (n) { return isoDay(new Date(ld.getTime() - n * 86400000)); };
    return [{ k: "LD", f: back(0), t: back(0) }, { k: "LAST 7 DAYS", f: back(6), t: back(0) }, { k: "LAST 30 DAYS", f: back(29), t: back(0) }];
  }
  function mtd() { var t = periods()[0].t; return { k: "MTD", f: t.slice(0, 8) + "01", t: t }; }   // 1st of LD's month to LD
  function fmtDay(s) { var m = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]; return s.slice(8, 10) + "-" + m[+s.slice(5, 7) - 1]; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function num(n) { return Number(n || 0).toLocaleString("en-IN"); }

  function load() {
    if (DB.loading || (DB.rows && Date.now() - DB.at < 600000)) return;
    DB.loading = true; DB.err = null;
    var P = periods(), all = [], page = 1;
    var from = mtd().f < P[2].f ? mtd().f : P[2].f;
    var f = JSON.stringify([{ col: "CRTN_DT", op: "gte", value: from }, { col: "CRTN_DT", op: "lte", value: P[2].t }]);
    (function next() {
      fetch("/api/v1/masters/" + OL + "/rows?size=500&page=" + page + "&filters=" + encodeURIComponent(f),
            { credentials: "same-origin", headers: { Accept: "application/json" } })
        .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
        .then(function (res) {
          all = all.concat(res.data || []);
          var pages = (res.meta && res.meta.pages) || 1;
          if (page < pages && page < 40) { page++; next(); return; }
          DB.rows = all; DB.at = Date.now(); DB.loading = false; render();
        })
        .catch(function (e) { DB.loading = false; DB.err = String(e.message || e); render(); });
    })();
  }

  // 12-Nov-2026 (user): the DIV chips filter the grid too (TOTAL clears the DIV filter); a DIV filter set in the grid
  // (URL f=, op eq or a single-value in) selects the matching chip.
  function urlFilters() { try { var f = new URLSearchParams(location.search).get("f"); return f ? JSON.parse(f) : []; } catch (e) { return []; } }
  function urlDiv() {
    var fl = urlFilters();
    for (var i = 0; i < fl.length; i++) {
      var x = fl[i]; if (x.col !== "DIV") continue;
      if (x.op === "eq") return String(x.value);
      if (x.op === "in" && x.value && x.value.length === 1) return String(x.value[0]);
      return null;
    }
    return "TOTAL";
  }
  function setDiv(d) {
    DB.div = d;
    var fl = urlFilters().filter(function (x) { return x.col !== "DIV"; });
    if (d !== "TOTAL") fl.push({ col: "DIV", op: "eq", value: d });
    var u = "/masters/view/" + OL + (fl.length ? "?f=" + encodeURIComponent(JSON.stringify(fl)) + "&" : "?") + "sort=SORT_KEY&dir=asc";
    history.pushState(null, "", u);
    window.dispatchEvent(new PopStateEvent("popstate"));   // the panel re-renders from the URL change (mark)
  }
  function drill(fl) {
    var u = "/masters/view/" + OL + "?f=" + encodeURIComponent(JSON.stringify(fl)) + "&sort=SORT_KEY&dir=asc";
    history.pushState(null, "", u);
    window.dispatchEvent(new PopStateEvent("popstate"));
    setTimeout(function () {   // bring the filtered grid into view
      var tb = document.querySelector("main table.data"), card = tb && (tb.closest(".card") || tb);
      var bar = DB.el && DB.el.nextElementSibling;
      (bar || card) && (bar || card).scrollIntoView({ behavior: "smooth", block: "start" });
    }, 150);
  }
  function periodFilter(p) {
    return p.f === p.t ? [{ col: "CRTN_DT", op: "eq", value: p.f }]
      : [{ col: "CRTN_DT", op: "gte", value: p.f }, { col: "CRTN_DT", op: "lte", value: p.t }];
  }

  function render() {
    var el = DB.el;
    if (!el) return;
    var P = periods(), divs = ["TOTAL"], h = [];
    var rows = DB.rows || [];
    rows.forEach(function (r) { if (r.DIV && divs.indexOf(r.DIV) < 0) divs.push(r.DIV); });
    divs = ["TOTAL"].concat(divs.slice(1).sort());
    if (divs.indexOf(DB.div) < 0) DB.div = "TOTAL";
    var hide = hidden();
    h.push('<div class="hd"><b>DASHBOARD</b><span class="muted">LD ' + fmtDay(P[0].t) + ' · LAST 7 DAYS ' + fmtDay(P[1].f) + ' to ' +
      fmtDay(P[1].t) + ' · LAST 30 DAYS ' + fmtDay(P[2].f) + ' to ' + fmtDay(P[2].t) + ' · MTD ' + fmtDay(mtd().f) + ' to ' + fmtDay(mtd().t) + ' (by CRTN_DT)</span>');
    if (!hide) divs.forEach(function (d) { h.push('<button class="chip' + (d === DB.div ? " on" : "") + '" data-div="' + esc(d) + '">' + esc(d) + "</button>"); });
    h.push('<span class="sp"></span>');
    if (/[?&]f=/.test(location.search)) h.push('<button class="chip" data-clear="1" title="Show all rows in the grid">✕ Clear grid filter</button>');
    h.push('<button class="chip" data-toggle="1">' + (hide ? "Show dashboard" : "Hide") + "</button></div>");
    if (hide) { el.innerHTML = h.join(""); return; }
    if (DB.err) { h.push('<div class="muted" style="margin-top:6px">Could not load the dashboard (' + esc(DB.err) + ').</div>'); el.innerHTML = h.join(""); return; }
    if (!DB.rows) { h.push('<div class="muted" style="margin-top:6px">Loading dashboard…</div>'); el.innerHTML = h.join(""); return; }

    var sel = rows.filter(function (r) { return DB.div === "TOTAL" || r.DIV === DB.div; });
    var inP = function (r, p) { var d = String(r.CRTN_DT || "").slice(0, 10); return d >= p.f && d <= p.t; };
    var byP = P.map(function (p) { return sel.filter(function (r) { return inP(r, p); }); });
    var divF = DB.div === "TOTAL" ? [] : [{ col: "DIV", op: "eq", value: DB.div }];
    var cnt = function (list, fn) { var n = 0; for (var i = 0; i < list.length; i++) if (fn(list[i])) n++; return n; };
    
    // KPI tiles
    var k = [];
    var kp = function (label, val, warn, drillF) { k.push('<div class="kpi' + (warn ? " warn" : "") + '"' + (drillF ? ' data-f="' + esc(JSON.stringify(drillF)) + '" style="cursor:pointer"' : "") + '><span>' + label + "</span><strong>" + val + "</strong></div>"); };
    P.forEach(function (p, i) { kp(p.k + " articles", num(byP[i].length), false, periodFilter(p).concat(divF)); });
    kp("LD BGT - VDR &gt;20%", num(cnt(byP[0], function (r) { return r.VDR_VS_BGT === "ABOVE BGT >20%"; })), true,
      periodFilter(P[0]).concat(divF, [{ col: "VDR_VS_BGT", op: "eq", value: "ABOVE BGT >20%" }]));
    kp("LD ACT-V2 - VDR &gt;100 Rs", num(cnt(byP[0], function (r) { return r.DIFF_RANGE === "MORE THAN 100"; })), true,
      periodFilter(P[0]).concat(divF, [{ col: "DIFF_RANGE", op: "eq", value: "MORE THAN 100" }]));
    h.push('<div class="kpis">' + k.join("") + "</div>");

    // gap tables: range x (LD | % | 7D | % | 30D | %)
    var head = "<tr><th>DESC</th>" + P.map(function (p) { return "<th>" + (p.k === "LD" ? "LD" : p.k === "LAST 7 DAYS" ? "7 DAYS" : "30 DAYS") + "</th><th>%</th>"; }).join("") + "</tr>";
    h.push('<div class="grid">');
    GAPS.forEach(function (g) {
      var t = ["<table><caption>" + esc(g.t) + "</caption><thead>" + head + "</thead><tbody>"];
      g.r.forEach(function (rg, ri) {
        var n = byP.map(function (list) { return cnt(list, function (r) { return r[g.c] === rg; }); });
        if (OPTIONAL[rg] && !n[2]) return;
        t.push('<tr' + (ri < g.bad ? ' class="bad"' : "") + "><td>" + esc(rg) + "</td>");
        n.forEach(function (v, i) {
          var fl = periodFilter(P[i]).concat(divF, [{ col: g.c, op: "eq", value: rg }]);
          t.push('<td class="n' + (v ? " c" : "") + '"' + (v ? ' data-f="' + esc(JSON.stringify(fl)) + '"' : "") + ">" + num(v) + "</td>" +
            '<td class="p">' + (byP[i].length ? (v / byP[i].length * 100).toFixed(1) : "0.0") + "</td>");
        });
        t.push("</tr>");
      });
      t.push('<tr class="tot"><td>TOTAL</td>' + byP.map(function (l) { return '<td class="n">' + num(l.length) + '</td><td class="p">' + (l.length ? "100.0" : "") + "</td>"; }).join("") + "</tr>");
      t.push("</tbody></table>");
      h.push(t.join(""));
    });

    // 12-Nov-2026 (user): PRECISE FG ARTICLE - FG articles whose body article is in the portal Precise Body Article list
    // (ONE LINER hidden column PRECISE_STATUS), LD and MTD created.
    var PM = [P[0], mtd()];
    var byPM = PM.map(function (p) { return sel.filter(function (r) { return inP(r, p); }); });
    var pt = ["<table><caption>PRECISE FG ARTICLE (created)</caption><thead><tr><th>DESC</th><th>LD</th><th>%</th><th>MTD</th><th>%</th></tr></thead><tbody>"];
    ["PRECISE", "WITHOUT PRECISE"].forEach(function (st) {
      pt.push("<tr><td>" + st + "</td>");
      byPM.forEach(function (list, i) {
        var v = cnt(list, function (r) { return (r.PRECISE_STATUS || (r.PRECISE_ARTICLE ? "PRECISE" : "WITHOUT PRECISE")) === st; });
        var fl = periodFilter(PM[i]).concat(divF, [{ col: "PRECISE_STATUS", op: "eq", value: st }]);
        pt.push('<td class="n' + (v ? " c" : "") + '"' + (v ? ' data-f="' + esc(JSON.stringify(fl)) + '"' : "") + ">" + num(v) + "</td>" +
          '<td class="p">' + (list.length ? (v / list.length * 100).toFixed(1) : "0.0") + "</td>");
      });
      pt.push("</tr>");
    });
    pt.push('<tr class="tot"><td>TOTAL</td>' + byPM.map(function (l, i) {
      var fl = periodFilter(PM[i]).concat(divF);
      return '<td class="n' + (l.length ? " c" : "") + '"' + (l.length ? ' data-f="' + esc(JSON.stringify(fl)) + '"' : "") + ">" + num(l.length) + '</td><td class="p">' + (l.length ? "100.0" : "") + "</td>";
    }).join("") + "</tr></tbody></table>");
    h.push(pt.join(""));

    h.push("</div>");

    // VDR WISE / MJ_CAT WISE tables added 12-Nov and removed the same day (user: too slow).
    el.innerHTML = h.join("");
  }

  function placeDashboard(c) {
    var old = document.querySelector(".a360-db");
    var tab = new URLSearchParams(location.search).get("tab");
    if (c !== OL || (tab && tab !== "data")) { if (old) old.remove(); return; }
    var tbl = document.querySelector("main table.data"), card = tbl && (tbl.closest(".card") || tbl.parentNode);
    if (!card) return;
    // the toolbar (search / filter) and the grid share a parent; the panel goes before the toolbar.
    // The grid's own search box is the "Search ..." input that is closest to the grid (not the top bar search).
    var anchor = card, parent = card.parentNode, best = 99;
    var inputs = document.querySelectorAll('input[placeholder^="Search"]');
    for (var i = 0; i < inputs.length; i++) {
      var a = inputs[i], up = 0, cd = 0, q = card;
      // 11-Nov-2026 fix: a column-filter popup has its own "Search values" box inside the grid card; anchoring on it
      // moved the panel into the card on every re-render and the popup hung on "Loading..." (filter not working).
      if (card.contains(a) || (a.closest && a.closest('[role=dialog],[role=menu],[role=listbox]')) || !/^Search /.test(a.placeholder) || /^Search values/i.test(a.placeholder)) continue;
      while (a && a.parentNode && !a.parentNode.contains(card)) { a = a.parentNode; up++; }
      if (!a || !a.parentNode || up > 6) continue;
      while (q && q !== a.parentNode) { q = q.parentNode; cd++; }   // how far the shared parent is above the grid
      if (q && cd < best) { best = cd; anchor = a; parent = a.parentNode; }
    }
    if (old && old.parentNode === parent && old.nextSibling === anchor) return;
    if (!old) {
      old = document.createElement("div");
      old.className = "a360-db";
      old.addEventListener("click", function (e) {
        var t = e.target.closest("[data-f],[data-div],[data-toggle],[data-clear]");
        if (!t) return;
        if (t.hasAttribute("data-toggle")) { setHidden(!hidden()); if (!hidden()) load(); render(); return; }
        if (t.hasAttribute("data-div")) { setDiv(t.getAttribute("data-div")); return; }
        if (t.hasAttribute("data-clear")) { history.pushState(null, "", "/masters/view/" + OL + "?sort=SORT_KEY&dir=asc"); window.dispatchEvent(new PopStateEvent("popstate")); return; }
        try { drill(JSON.parse(t.getAttribute("data-f"))); } catch (err) { /* bad data */ }
      });
      DB.el = old;
    }
    parent.insertBefore(old, anchor);
    render();
    if (!hidden()) load();
  }

  var lastSearch = "";
  function mark() {
    queued = false;
    var c = code();
    if (!c) { if (document.body) document.body.removeAttribute("data-a360"); var o = document.querySelector(".a360-db"); if (o) o.remove(); return; }
    css();
    document.body.setAttribute("data-a360", c);
    var tables = document.querySelectorAll("main table.data");
    for (var k = 0; k < tables.length; k++) {
      var tb = tables[k], ia = NEXT[c] ? colIndex(tb, "FG-ARTICLE") : -1, ih = colIndex(tb, "HL");
      var rows = tb.tBodies[0] ? tb.tBodies[0].rows : [];
      for (var r = 0; r < rows.length; r++) {
        var cells = rows[r].cells;
        for (var j = 0; j < cells.length; j++) {
          var want = j === ia ? "art" : j === ih ? "hl" : null;
          if (want) { if (cells[j].getAttribute("data-a360") !== want) cells[j].setAttribute("data-a360", want); }
          else if (cells[j].hasAttribute("data-a360")) cells[j].removeAttribute("data-a360");
        }
      }
    }
    // 2026-11-12 (user): the ONE LINER inline dashboard is removed - the separate dashboard report is live.
    { var od = document.querySelector(".a360-db"); if (od) od.remove(); }
    if (lastSearch !== location.search) { lastSearch = location.search; var ud = urlDiv(); if (ud) DB.div = ud; if (DB.el && DB.rows) render(); }
  }

  function schedule() { if (!queued) { queued = true; requestAnimationFrame(mark); } }

  function target(td) {
    var c = code(), kind = td.getAttribute("data-a360");
    if (kind === "hl") {
      var u = (td.textContent || "").trim();
      return /^https?:\/\//i.test(u) ? { url: u, blank: true } : null;
    }
    var art = (td.textContent || "").replace(/[^0-9A-Za-z]/g, "");
    if (!art || !NEXT[c]) return null;
    var f = JSON.stringify([{ col: "FG_ARTICLE", op: "eq", value: art }]);
    return { url: "/masters/view/" + NEXT[c] + "?f=" + encodeURIComponent(f) + "&sort=SORT_KEY&dir=asc", blank: false };
  }

  function go(e, newTab) {
    var td = e.target.closest ? e.target.closest("td[data-a360]") : null;
    if (!td || !code()) return;
    var t = target(td);
    if (!t) return;
    e.preventDefault();
    e.stopPropagation();
    if (t.blank || newTab) window.open(t.url, "_blank", "noopener");
    else window.location.assign(t.url);
  }

  document.addEventListener("click", function (e) {
    if (e.button !== 0 || e.shiftKey || e.altKey) return;
    go(e, e.ctrlKey || e.metaKey);
  }, true);
  document.addEventListener("auxclick", function (e) { if (e.button === 1) go(e, true); }, true);

  new MutationObserver(function (muts) {
    // ignore our own panel's re-renders
    for (var i = 0; i < muts.length; i++) {
      var t = muts[i].target;
      if (!(t.closest && t.closest(".a360-db")) && !(t.classList && t.classList.contains("a360-db"))) { schedule(); return; }
    }
  }).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* 2026-11-12 inventory reports: fit table columns to their content instead of stretching to the full width.
   Only for ST-MJ vertical inventory (5a01a40a) and ST-MJ vertical ALL-GRID (57d42f6e); see overrides.css "data-pulse-fitcols". */
(function () {
  var IDS = ["5a01a40a-33f8-4239-8943-52cc8d0876fa", "57d42f6e-03d4-4395-90ad-412155e0c347", "05fa15fe-8cd7-4ee0-a1b8-50304c088719"];
  function fit() {
    var on = IDS.some(function (i) { return location.pathname.indexOf("/reports/dynamic/" + i) === 0; });
    var el = document.documentElement;
    if (on) { if (!el.hasAttribute("data-pulse-fitcols")) el.setAttribute("data-pulse-fitcols", "1"); }
    else if (el.hasAttribute("data-pulse-fitcols")) el.removeAttribute("data-pulse-fitcols");
  }
  fit();
  window.addEventListener("popstate", fit);
  ["pushState", "replaceState"].forEach(function (k) {
    var orig = history[k];
    history[k] = function () { var r = orig.apply(this, arguments); fit(); return r; };
  });
  setInterval(fit, 1000);
})();

/* 8. MDM GAP BRIEF (2026-11-12, user): every MDM gap report (masters in CFG) gets a brief dashboard on top of its grid:
      period tabs TD / LAST 7 DAYS / MTD / YTD / ALL (a tab also filters the grid on the report's date column),
      KPI tiles (no of PO where the report has POs, gap lines, articles, qty, value) and a DIV WISE table
      (a DIV row filters the grid). Numbers come from master mdm-gap-brief (Snowflake PULSE.MDM_GAP_BRIEF, hourly).
      Source: C:\Users\anand.singh\mdm_gap_brief\brief_addon.js */
(function () {
  "use strict";
  var BRIEF = "mdm-gap-brief";
  // m = tiles in order: [field in mdm-gap-brief, label, kind]   kind: n = count, q = qty, v = value (Rs, shown in lakh)
  var PO = [["POS", "NO OF PO", "n"], ["LINES", "GAP LINES", "n"], ["ARTS", "ARTICLES", "n"], ["QTY", "PO QTY", "q"], ["VAL", "PO VALUE", "v"]];
  var CFG = {
    "mdm-art-po-vdr-gap": { title: "ART VDR VS PO VDR GAP", dt: "PO_DATE", dtl: "PO DATE", m: PO },
    "mdm-md-gap-gt45": { title: "MARKDOWN GAP ABOVE 45%", dt: "PO_DATE", dtl: "PO DATE", m: PO.concat([["VAL2", "PO MRP VALUE", "v"]]) },
    "mdm-md-gap-lt20": { title: "MARKDOWN GAP BELOW 20%", dt: "PO_DATE", dtl: "PO DATE", m: PO.concat([["VAL2", "PO MRP VALUE", "v"]]) },
    "mdm-bnm-sap-costing-gap": { title: "APPROVED COSTING VS SAP COSTING GAP", dt: "PO_DATE", dtl: "PO DATE",
      m: [["POS", "NO OF PO", "n"], ["LINES", "GAP LINES", "n"], ["ARTS", "ARTICLES", "n"], ["QTY", "PENDING QTY", "q"], ["VAL", "PENDING VALUE", "v"], ["VAL2", "DIFF VALUE", "v"]] },
    "mdm-range-seg-gap": { title: "RANGE SEGMENT GAP", dt: "ARTICLE_CREATED_ON", dtl: "ARTICLE CREATED DATE",
      m: [["LINES", "GAP LINES", "n"], ["ARTS", "ARTICLES", "n"], ["QTY", "STOCK QTY", "q"], ["QTY2", "PO PENDING QTY", "q"]] },
    "mdm-article-rng-seg-gap": { title: "RANGE SEG GAP", dt: "ART_CRTN_DT", dtl: "ARTICLE CREATED DATE",
      m: [["ARTS", "ARTICLES", "n"], ["QTY", "STOCK QTY", "q"], ["QTY2", "PO QTY", "q"]] }
    // mdm-article-master-gap (GRID GAP): no panel on the report since 2026-11-12 - the user wants the dashboard separate
    // (BI report 3ef5b8b2 GRID GAP REPORT - DASHBOARD, linked in the same folder)
  };
  var PERIODS = ["TD", "LAST 7 DAYS", "MTD", "YTD", "ALL"];
  var RX = /^\/masters\/view\/([a-z0-9-]+)/;
  var S = { code: null, rows: null, loading: false, err: null, at: 0, el: null };
  var queued = false, lastKey = "";

  function code() { var m = RX.exec(location.pathname); return m && CFG[m[1]] ? m[1] : null; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function fmt(v, kind) {
    v = Number(v || 0);
    if (kind === "v") return (v / 100000).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " L";
    return Math.round(v).toLocaleString("en-IN");
  }
  function day(s) { if (!s) return ""; var m = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]; s = String(s).slice(0, 10); return s.slice(8, 10) + "-" + m[+s.slice(5, 7) - 1]; }
  function hidden() { try { return localStorage.getItem("mgb.hide") === "1"; } catch (e) { return false; } }
  function setHidden(v) { try { if (v) localStorage.setItem("mgb.hide", "1"); else localStorage.removeItem("mgb.hide"); } catch (e) { /* private */ } }

  function css() {
    if (document.getElementById("mgb-style")) return;
    var st = document.createElement("style");
    st.id = "mgb-style";
    st.textContent =
      ".mgb{border:1px solid var(--border,#e2e8f0);border-radius:8px;background:var(--surface,#fff);margin:0 0 10px;padding:8px 10px;font-size:12px}" +
      ".mgb .hd{display:flex;align-items:center;gap:6px;flex-wrap:wrap}.mgb .hd b{font-size:13px;margin-right:6px}" +
      ".mgb .sp{flex:1}.mgb .muted{color:var(--text-2,#64748b);font-size:11px}" +
      ".mgb .tab{border:1px solid var(--border,#cbd5e1);border-radius:6px;padding:3px 12px;cursor:pointer;background:transparent;font:inherit;font-weight:600;color:inherit}" +
      ".mgb .tab.on{background:#1d4ed8;border-color:#1d4ed8;color:#fff}" +
      ".mgb .tab small{font-weight:400;opacity:.8;margin-left:4px}" +
      ".mgb .lnk{border:0;background:transparent;color:#1d4ed8;cursor:pointer;font:inherit;text-decoration:underline}" +
      ".mgb .kpis{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}" +
      ".mgb .kpi{border:1px solid var(--border,#e2e8f0);border-radius:6px;padding:4px 10px;min-width:110px}" +
      ".mgb .kpi span{display:block;font-size:10.5px;color:var(--text-2,#64748b);text-transform:uppercase}.mgb .kpi strong{font-size:16px}" +
      ".mgb .wrap{max-height:260px;overflow:auto;display:inline-block;max-width:100%}" +
      ".mgb table{border-collapse:collapse;font-size:11.5px;width:max-content}" +
      ".mgb caption{text-align:left;font-weight:700;padding:0 0 2px}" +
      ".mgb th,.mgb td{border:1px solid var(--border,#e2e8f0);padding:2px 8px;white-space:nowrap}" +
      ".mgb th{background:var(--surface-2,#f1f5f9);font-weight:600;position:sticky;top:0}" +
      ".mgb td.n{text-align:right}.mgb tr[data-div]{cursor:pointer}.mgb tr[data-div]:hover td{background:#dbeafe}" +
      ".mgb tr.on td{background:#dbeafe;font-weight:600}.mgb tr.tot td{font-weight:700;background:var(--surface-2,#f8fafc)}";
    document.head.appendChild(st);
  }

  // the rows API returns at most 100 rows a page: read every page
  function fetchAll(base, done, fail) {
    var all = [];
    (function next(page) {
      fetch(base + "&size=100&page=" + page, { credentials: "same-origin" })
        .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
        .then(function (res) {
          all = all.concat(res.data || []);
          var m = res.meta || {};
          if (m.pages && page < m.pages && page < 30) next(page + 1); else done(all);
        })
        .catch(fail);
    })(1);
  }
  function load(c) {
    if (S.code !== c) { S.code = c; S.rows = null; S.at = 0; S.err = null; }
    if (S.loading || (S.rows && Date.now() - S.at < 300000)) return;
    S.loading = true;
    var f = JSON.stringify([{ col: "REPORT", op: "eq", value: c }]);
    fetchAll("/api/v1/masters/" + BRIEF + "/rows?sort=SORT_KEY&dir=asc&filters=" + encodeURIComponent(f),
      function (rows) { if (S.code !== c) return; S.rows = rows; S.at = Date.now(); S.loading = false; render(); },
      function (e) { S.loading = false; S.err = String(e.message || e); render(); });
  }

  function urlFilters() { try { var f = new URLSearchParams(location.search).get("f"); return f ? JSON.parse(f) : []; } catch (e) { return []; } }
  function periodRow(p) { var r = (S.rows || []).filter(function (x) { return x.PERIOD === p && x.DIV === "TOTAL"; }); return r[0] || null; }
  function periodFilter(cfg, p) {
    var r = periodRow(p);
    if (!r || !r.FROM_DT) return [];
    var f = String(r.FROM_DT).slice(0, 10), t = String(r.TO_DT).slice(0, 10);
    return f === t ? [{ col: cfg.dt, op: "eq", value: f }] : [{ col: cfg.dt, op: "gte", value: f }, { col: cfg.dt, op: "lte", value: t }];
  }
  // the active tab is read back from the grid's own filter on the date column
  function activePeriod(cfg) {
    var fl = urlFilters().filter(function (x) { return x.col === cfg.dt; });
    if (!fl.length) return "ALL";
    var key = JSON.stringify(fl);
    for (var i = 0; i < PERIODS.length - 1; i++) if (JSON.stringify(periodFilter(cfg, PERIODS[i])) === key) return PERIODS[i];
    return null;   // a date filter set by hand in the grid
  }
  function activeDiv() { var d = urlFilters().filter(function (x) { return x.col === "DIV" && x.op === "eq"; }); return d.length ? String(d[0].value) : "TOTAL"; }

  function go(fl) {
    var u = new URL(location.href);
    if (fl.length) u.searchParams.set("f", JSON.stringify(fl)); else u.searchParams.delete("f");
    u.searchParams.delete("page");
    history.pushState(null, "", u.pathname + u.search);
    window.dispatchEvent(new PopStateEvent("popstate"));
  }
  function setPeriod(cfg, p) {
    var keep = urlFilters().filter(function (x) { return x.col !== cfg.dt && !(cfg.base || []).some(function (b) { return b.col === x.col; }); });
    go(p === "ALL" ? keep : (cfg.base || []).concat(periodFilter(cfg, p), keep));
  }
  function setDiv(cfg, d) {
    var keep = urlFilters().filter(function (x) { return x.col !== "DIV"; });
    if (d !== "TOTAL") keep.push({ col: "DIV", op: "eq", value: d });
    go(keep);
  }

  function render() {
    var el = S.el, c = code();
    if (!el || !c) return;
    var cfg = CFG[c], hide = hidden(), per = S.rows ? activePeriod(cfg) : "ALL", shown = per || "ALL", dv = activeDiv();
    var h = ['<div class="hd"><b>' + esc(cfg.title) + " - BRIEF DASHBOARD</b>"];
    if (!hide) PERIODS.forEach(function (p) {
      var r = S.rows && periodRow(p), sub = r && r.FROM_DT ? (p === "TD" ? day(r.TO_DT) : day(r.FROM_DT) + " to " + day(r.TO_DT)) : "";
      h.push('<button class="tab' + (p === per ? " on" : "") + '" data-p="' + p + '">' + p + (sub ? "<small>" + sub + "</small>" : "") + "</button>");
    });
    h.push('<span class="sp"></span>');
    if (!hide && S.rows && S.rows.length) h.push('<span class="muted">by ' + esc(cfg.dtl) + " · updated " + esc(String(S.rows[0].LOADED_AT || "").replace("T", " ").slice(0, 16)) + " IST</span>");
    h.push('<button class="lnk" data-toggle="1">' + (hide ? "Show dashboard" : "Hide") + "</button></div>");
    if (hide) { el.innerHTML = h.join(""); return; }
    if (S.err) { el.innerHTML = h.join("") + '<div class="muted">Could not load the dashboard (' + esc(S.err) + ").</div>"; return; }
    if (!S.rows) { el.innerHTML = h.join("") + '<div class="muted">Loading dashboard…</div>'; return; }
    if (!per) h.push('<div class="muted" style="margin-top:4px">The grid has its own date filter; the numbers below are for ALL.</div>');
    var rows = S.rows.filter(function (x) { return x.PERIOD === shown; });
    var tot = rows.filter(function (x) { return x.DIV === "TOTAL"; })[0] || {};
    var sel = dv === "TOTAL" ? tot : (rows.filter(function (x) { return x.DIV === dv; })[0] || {});
    h.push('<div class="kpis">');
    cfg.m.forEach(function (m) { h.push('<div class="kpi"><span>' + m[1] + (m[2] === "v" ? " (Rs L)" : "") + "</span><strong>" + fmt(sel[m[0]], m[2]) + "</strong></div>"); });
    if (dv !== "TOTAL") h.push('<div class="kpi"><span>DIV</span><strong>' + esc(dv) + "</strong></div>");
    h.push("</div>");
    // DIV WISE table for the active period
    var t = ['<div class="wrap"><table><caption>DIV WISE - ' + shown + "</caption><tr><th>DIV</th>"];
    cfg.m.forEach(function (m) { t.push("<th>" + m[1] + (m[2] === "v" ? " (L)" : "") + "</th>"); });
    t.push("</tr>");
    rows.filter(function (x) { return x.DIV !== "TOTAL"; }).sort(function (a, b) { return (b.LINES || 0) - (a.LINES || 0); }).concat([tot]).forEach(function (r) {
      var d = r.DIV || "TOTAL";
      t.push('<tr data-div="' + esc(d) + '" class="' + (d === "TOTAL" ? "tot" : "") + (d === dv && d !== "TOTAL" ? " on" : "") + '" title="Show ' + esc(d) + ' rows in the grid"><td>' + esc(d) + "</td>");
      cfg.m.forEach(function (m) { t.push('<td class="n">' + fmt(r[m[0]], m[2]) + "</td>"); });
      t.push("</tr>");
    });
    t.push("</table></div>");
    el.innerHTML = h.join("") + t.join("");
  }

  function place(c) {
    var old = document.querySelector(".mgb");
    var tab = new URLSearchParams(location.search).get("tab");
    if (!c || (tab && tab !== "data")) { if (old) old.remove(); return; }
    var tbl = document.querySelector("main table.data"), card = tbl && (tbl.closest(".card") || tbl.parentNode);
    if (!card) return;
    // same anchor rule as section 7: the panel goes before the grid's own toolbar (its "Search ..." box), never inside the grid card
    var anchor = card, parent = card.parentNode, best = 99;
    var inputs = document.querySelectorAll('input[placeholder^="Search"]');
    for (var i = 0; i < inputs.length; i++) {
      var a = inputs[i], up = 0, cd = 0, q = card;
      if (card.contains(a) || (a.closest && a.closest("[role=dialog],[role=menu],[role=listbox]")) || /^Search values/i.test(a.placeholder)) continue;
      while (a && a.parentNode && !a.parentNode.contains(card)) { a = a.parentNode; up++; }
      if (!a || !a.parentNode || up > 6) continue;
      while (q && q !== a.parentNode) { q = q.parentNode; cd++; }
      if (q && cd < best) { best = cd; anchor = a; parent = a.parentNode; }
    }
    if (old && old.parentNode === parent && old.nextSibling === anchor) return;
    if (!old) {
      old = document.createElement("div");
      old.className = "mgb";
      old.addEventListener("click", function (e) {
        var cfg = CFG[code()], t = e.target.closest("[data-p],[data-div],[data-toggle]");
        if (!t || !cfg) return;
        if (t.hasAttribute("data-toggle")) { setHidden(!hidden()); render(); return; }
        if (!S.rows) return;
        if (t.hasAttribute("data-p")) setPeriod(cfg, t.getAttribute("data-p"));
        else setDiv(cfg, t.getAttribute("data-div"));
      });
      S.el = old;
    }
    parent.insertBefore(old, anchor);
    render();
  }

  function mark() {
    queued = false;
    var c = code();
    if (!c) { var o = document.querySelector(".mgb"); if (o) o.remove(); return; }
    css();
    load(c);
    place(c);
    var key = location.pathname + location.search;
    if (key !== lastKey) { lastKey = key; render(); }
  }
  function schedule() { if (!queued) { queued = true; requestAnimationFrame(mark); } }
  new MutationObserver(function (muts) {
    for (var i = 0; i < muts.length; i++) {
      var t = muts[i].target;
      if (!(t.closest && t.closest(".mgb")) && !(t.classList && t.classList.contains("mgb"))) { schedule(); return; }
    }
  }).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* 10. PRODUCT MASTER GAP DASHBOARD (2026-11-12, user): a SEPARATE dashboard page (user: "separate, not merged in the main report")
      = master view bm-product-gap-sum, its data grid is hidden and the dashboard is the page. Tabs ALL / APP / GM / MKT / FA & CO / SRV
      (SEG; NT = FA & CO). Gap counts open PRODUCT MASTER GAP REPORT (bm-product-gap) filtered. bm-product itself has no panel.
      Numbers from master bm-product-gap-sum (Snowflake PULSE.V_MST_BM_PRODUCT_GAP_SUM, task T_BM_PRODUCT_GAP).
      Source: C:\Users\anand.singh\mdm_gap_brief\product_addon.js */
(function () {
  "use strict";
  var PAGES = { "bm-product-gap-sum": 1 };
  var GAP_URL = "/masters/view/bm-product-gap";
  var TABS = [["ALL", null], ["APP", "APP"], ["GM", "GM"], ["MKT", "MKT"], ["FA & CO", "NT"], ["SRV", "SRV"]];
  var GAPS = ["BLANK FIELD", "MAJ CAT UNDER >1 DIV / SUB-DIV", "MAJ CAT CODE WITH >1 NAME", "MAJ CAT NAME WITH >1 CODE", "CODE NOT UNDER MAJ CAT CODE",
              "MIXED STATUS IN MAJ CAT", "DUPLICATE MC DESC", "MAJ CAT NAME NOT AS DIV", "IN-ACTIVE MAJ CAT WITH OPEN PO", "MAJ CAT USED BUT NOT IN PRODUCT MASTER"];
  var RX = /^\/masters\/view\/([a-z0-9-]+)/;
  var S = { rows: null, loading: false, err: null, at: 0, el: null, tab: "ALL" };
  var queued = false, lastKey = "";

  function code() { var m = RX.exec(location.pathname); return m && PAGES[m[1]] ? m[1] : null; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function num(v) { return Math.round(Number(v || 0)).toLocaleString("en-IN"); }
  function hidden() { try { return localStorage.getItem("pmg.hide") === "1"; } catch (e) { return false; } }
  function setHidden(v) { try { if (v) localStorage.setItem("pmg.hide", "1"); else localStorage.removeItem("pmg.hide"); } catch (e) { /* private */ } }

  function css() {
    if (document.getElementById("pmg-style")) return;
    var st = document.createElement("style");
    st.id = "pmg-style";
    st.textContent =
      ".pmg{border:1px solid var(--border,#e2e8f0);border-radius:8px;background:var(--surface,#fff);margin:0 0 10px;padding:8px 10px;font-size:12px}" +
      ".pmg .hd{display:flex;align-items:center;gap:6px;flex-wrap:wrap}.pmg .hd b{font-size:13px;margin-right:6px}" +
      ".pmg .sp{flex:1}.pmg .muted{color:var(--text-2,#64748b);font-size:11px}" +
      ".pmg .tab{border:1px solid var(--border,#cbd5e1);border-radius:6px;padding:3px 12px;cursor:pointer;background:transparent;font:inherit;font-weight:600;color:inherit}" +
      ".pmg .tab.on{background:#1d4ed8;border-color:#1d4ed8;color:#fff}.pmg .tab small{font-weight:400;opacity:.85;margin-left:5px}" +
      ".pmg .lnk{border:0;background:transparent;color:#1d4ed8;cursor:pointer;font:inherit;text-decoration:underline}" +
      ".pmg .kpis{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}" +
      ".pmg .kpi{border:1px solid var(--border,#e2e8f0);border-radius:6px;padding:4px 10px;min-width:110px}" +
      ".pmg .kpi span{display:block;font-size:10.5px;color:var(--text-2,#64748b);text-transform:uppercase}.pmg .kpi strong{font-size:16px}" +
      ".pmg .kpi.warn strong{color:#b91c1c}.pmg .kpi[data-f]{cursor:pointer}.pmg .kpi[data-f]:hover{background:#dbeafe}" +
      ".pmg .grid{display:flex;flex-wrap:wrap;gap:10px;align-items:flex-start}" +
      ".pmg .wrap{max-height:300px;overflow:auto;max-width:100%}" +
      ".pmg table{border-collapse:collapse;font-size:11.5px;width:max-content}.pmg caption{text-align:left;font-weight:700;padding:0 0 2px}" +
      ".pmg th,.pmg td{border:1px solid var(--border,#e2e8f0);padding:2px 7px;white-space:nowrap}" +
      ".pmg th{background:var(--surface-2,#f1f5f9);font-weight:600;position:sticky;top:0}" +
      ".pmg td.n{text-align:right}.pmg td.z{text-align:right;color:var(--text-2,#94a3b8)}" +
      ".pmg td[data-f]{color:#1d4ed8;cursor:pointer;font-weight:600}.pmg td[data-f]:hover{background:#dbeafe;text-decoration:underline}" +
      ".pmg tr.tot td{font-weight:700;background:var(--surface-2,#f8fafc)}";
    document.head.appendChild(st);
  }

  // the rows API returns at most 100 rows a page: read every page
  function fetchAll(base, done, fail) {
    var all = [];
    (function next(page) {
      fetch(base + "&size=100&page=" + page, { credentials: "same-origin" })
        .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
        .then(function (res) {
          all = all.concat(res.data || []);
          var m = res.meta || {};
          if (m.pages && page < m.pages && page < 30) next(page + 1); else done(all);
        })
        .catch(fail);
    })(1);
  }
  function load() {
    if (S.loading || (S.rows && Date.now() - S.at < 300000)) return;
    S.loading = true;
    fetchAll("/api/v1/masters/bm-product-gap-sum/rows?sort=SORT_KEY&dir=asc",
      function (rows) { S.rows = rows; S.at = Date.now(); S.loading = false; render(); },
      function (e) { S.loading = false; S.err = String(e.message || e); render(); });
  }

  function urlFilters() { try { var f = new URLSearchParams(location.search).get("f"); return f ? JSON.parse(f) : []; } catch (e) { return []; } }
  function activeTab() { return S.tab; }
  function push(url) { history.pushState(null, "", url); window.dispatchEvent(new PopStateEvent("popstate")); }
  function setTab(c, t) { S.tab = t; render(); }
  function gapUrl(fl) { return GAP_URL + "?sort=SORT_KEY&dir=asc" + (fl.length ? "&f=" + encodeURIComponent(JSON.stringify(fl)) : ""); }
  function openGap(c, fl) { location.assign(gapUrl(fl)); }

  function render() {
    var el = S.el, c = code();
    if (!el || !c) return;
    var hide = hidden(), tab = activeTab(), R = S.rows || [];
    var get = function (t, d, g) { for (var i = 0; i < R.length; i++) if (R[i].TAB === t && R[i].DIV === d && R[i].GAP_TYPE === g) return R[i]; return null; };
    var h = ['<div class="hd"><b>PRODUCT MASTER - GAP DASHBOARD</b>'];
    if (!hide) TABS.forEach(function (t) {
      var r = get(t[0], "TOTAL", "TOTAL");
      h.push('<button class="tab' + (t[0] === tab ? " on" : "") + '" data-t="' + esc(t[0]) + '">' + esc(t[0]) + (S.rows ? "<small>" + num(r ? r.MCS : 0) + " gap MC</small>" : "") + "</button>");
    });
    h.push('<span class="sp"></span>');
    if (!hide && R.length) h.push('<span class="muted">updated ' + esc(String(R[0].LOADED_AT || "").replace("T", " ").slice(0, 16)) + " IST</span>");
    if (!hide) h.push('<button class="lnk" data-go="1">Open gap report</button>');
    h.push('<button class="lnk" data-toggle="1">' + (hide ? "Show dashboard" : "Hide") + "</button></div>");
    if (hide) { el.innerHTML = h.join(""); return; }
    if (S.err) { el.innerHTML = h.join("") + '<div class="muted">Could not load the dashboard (' + esc(S.err) + ").</div>"; return; }
    if (!S.rows) { el.innerHTML = h.join("") + '<div class="muted">Loading dashboard…</div>'; return; }
    var tf = tab === "ALL" ? [] : [{ col: "TAB", op: "eq", value: tab }];
    var F = function (fl) { return ' data-f="' + esc(JSON.stringify(fl)) + '"'; };
    var tot = get(tab, "TOTAL", "TOTAL") || {}, base = R.filter(function (r) { return r.TAB === tab && r.TAB_MCS; })[0] || {};
    var g = function (name) { return get(tab, "TOTAL", name) || {}; };
    var k = ['<div class="kpis">'];
    var kp = function (label, val, warn, fl) { k.push('<div class="kpi' + (warn ? " warn" : "") + '"' + (fl ? F(fl) : "") + "><span>" + label + "</span><strong>" + val + "</strong></div>"); };
    // 12-Nov-2026 (user): a master has no qty / value - only MC and MAJ CAT counts; the gap total is broken up by gap type.
    var SHORT = ["BLANK FIELD", "MAJ CAT IN >1 DIV/SUB-DIV", "CODE WITH >1 NAME", "NAME WITH >1 CODE", "CODE NOT UNDER MAJ CAT", "MIXED ACT/IN STATUS",
                 "DUPLICATE MC DESC", "NAME NOT AS DIV", "IN-ACTIVE WITH OPEN PO", "NOT IN PRODUCT MASTER"];
    kp("TOTAL MC", num(base.TAB_MCS));
    kp("MC WITH GAP (ANY TYPE)", num(tot.MCS), true, tf);
    kp("GAP %", base.TAB_MCS ? (100 * (tot.MCS || 0) / base.TAB_MCS).toFixed(1) + "%" : "-", true);
    kp("TOTAL MAJ CAT", num(base.TAB_MAJ_CATS));
    kp("MAJ CAT WITH GAP", num(tot.MAJ_CATS), true, tf);
    k.push('</div><div class="muted">MC WITH GAP ' + num(tot.MCS) + ' = by gap type (one MC can have more than one gap, so the types add up to more):</div><div class="kpis">');
    GAPS.forEach(function (name, i) {
      var r = g(name), v = i === 9 ? r.MAJ_CATS : r.MCS;
      kp((i + 1) + ". " + SHORT[i] + (i === 9 ? " (MAJ CAT)" : ""), num(v), !!v, v ? tf.concat([{ col: "GAP_TYPE", op: "eq", value: name }]) : null);
    });
    k.push("</div>");
    // table 1: gap type summary (counts only)
    var t1 = ['<div class="wrap"><table><caption>GAP TYPE - ' + esc(tab) + "</caption><tr><th>#</th><th>GAP TYPE</th><th>MC</th><th>MAJ CAT</th><th>% OF MC</th></tr>"];
    GAPS.forEach(function (name, i) {
      var r = g(name), fl = tf.concat([{ col: "GAP_TYPE", op: "eq", value: name }]), z = !r.MAJ_CATS;
      t1.push("<tr><td>" + (i + 1) + "</td><td>" + esc(name) + "</td><td class=\"" + (z ? "z" : "n") + "\"" + (z ? "" : F(fl)) + ">" + num(r.MCS) +
        '</td><td class="' + (z ? "z" : "n") + '"' + (z ? "" : F(fl)) + ">" + num(r.MAJ_CATS) + '</td><td class="n">' +
        (base.TAB_MCS ? (100 * (r.MCS || 0) / base.TAB_MCS).toFixed(1) + "%" : "-") + "</td></tr>");
    });
    t1.push('<tr class="tot"><td></td><td>TOTAL (distinct MC with any gap)</td><td class="n"' + F(tf) + ">" + num(tot.MCS) + '</td><td class="n"' + F(tf) + ">" + num(tot.MAJ_CATS) +
      '</td><td class="n">' + (base.TAB_MCS ? (100 * (tot.MCS || 0) / base.TAB_MCS).toFixed(1) + "%" : "-") + "</td></tr></table></div>");
    // table 2: DIV wise x gap type (MC count; MAJ CAT for "not in master")
    var divs = [];
    R.forEach(function (r) { if (r.TAB === tab && r.DIV !== "TOTAL" && divs.indexOf(r.DIV) < 0) divs.push(r.DIV); });
    var divTot = function (d) { return get(tab, d, "TOTAL") || {}; };
    divs.sort(function (a, b) { return (divTot(b).MCS || 0) - (divTot(a).MCS || 0) || (a < b ? -1 : 1); });
    var t2 = ['<div class="wrap"><table><caption>DIV WISE - ' + esc(tab) + " (MC with gap)</caption><tr><th>DIV</th>"];
    GAPS.forEach(function (name, i) { t2.push('<th title="' + esc(name) + '">' + (i + 1) + "</th>"); });
    t2.push("<th>TOTAL</th></tr>");
    divs.concat(["TOTAL"]).forEach(function (d) {
      var dfl = d === "TOTAL" ? tf : tf.concat([{ col: "DIV", op: "eq", value: d }]);
      t2.push("<tr" + (d === "TOTAL" ? ' class="tot"' : "") + "><td>" + esc(d) + "</td>");
      GAPS.forEach(function (name, i) {
        var r = get(tab, d, name), v = r ? (i === 9 ? r.MAJ_CATS : r.MCS) : 0;
        t2.push(v ? '<td class="n"' + F(dfl.concat([{ col: "GAP_TYPE", op: "eq", value: name }])) + ">" + num(v) + "</td>" : '<td class="z">-</td>');
      });
      var dt = divTot(d);
      t2.push('<td class="n"' + F(dfl) + ">" + num(d === "TOTAL" ? tot.MCS : dt.MCS) + "</td></tr>");
    });
    t2.push('</table><div class="muted">Column numbers = GAP TYPE # (hover for the name). Col 10 counts MAJ CATs.</div></div>');
    el.innerHTML = h.join("") + k.join("") + '<div class="grid">' + t1.join("") + t2.join("") + "</div>";
  }

  function place(c) {
    var old = document.querySelector(".pmg");
    var tab = new URLSearchParams(location.search).get("tab");
    if (!c || (tab && tab !== "data")) { if (old) old.remove(); return; }
    var tbl = document.querySelector("main table.data"), card = tbl && (tbl.closest(".card") || tbl.parentNode);
    if (!card) return;
    var anchor = card, parent = card.parentNode, best = 99;
    var inputs = document.querySelectorAll('input[placeholder^="Search"]');
    for (var i = 0; i < inputs.length; i++) {
      var a = inputs[i], up = 0, cd = 0, q = card;
      if (card.contains(a) || (a.closest && a.closest("[role=dialog],[role=menu],[role=listbox]")) || /^Search values/i.test(a.placeholder)) continue;
      while (a && a.parentNode && !a.parentNode.contains(card)) { a = a.parentNode; up++; }
      if (!a || !a.parentNode || up > 6) continue;
      while (q && q !== a.parentNode) { q = q.parentNode; cd++; }
      if (q && cd < best) { best = cd; anchor = a; parent = a.parentNode; }
    }
    if (old && old.parentNode === parent && old.nextSibling === anchor) return;
    if (!old) {
      old = document.createElement("div");
      old.className = "pmg";
      old.addEventListener("click", function (e) {
        var c2 = code(), t = e.target.closest("[data-t],[data-f],[data-toggle],[data-go]");
        if (!t || !c2) return;
        if (t.hasAttribute("data-toggle")) { setHidden(!hidden()); if (!hidden()) load(); render(); return; }
        if (t.hasAttribute("data-go")) { var at = activeTab(); openGap(c2, at === "ALL" ? [] : [{ col: "TAB", op: "eq", value: at }]); return; }
        if (t.hasAttribute("data-t")) { setTab(c2, t.getAttribute("data-t")); return; }
        try { openGap(c2, JSON.parse(t.getAttribute("data-f"))); } catch (err) { /* bad data */ }
      });
      S.el = old;
    }
    parent.insertBefore(old, anchor);
    render();
  }
  // the dashboard page shows only the dashboard: the data grid and its toolbar (siblings after the panel) are hidden
  function hideGrid() {
    var p = document.querySelector(".pmg");
    if (!p) return;
    for (var n = p.nextElementSibling; n; n = n.nextElementSibling) if (n.style.display !== "none") n.style.display = "none";
    var tabs = document.querySelectorAll('main [role=tab], main a[href*="tab=columns"], main a[href*="tab=about"]');
    for (var i = 0; i < tabs.length; i++) { var tl = tabs[i].closest("[role=tablist]") || tabs[i].parentNode; if (tl && tl.style.display !== "none") tl.style.display = "none"; }
  }

  function mark() {
    queued = false;
    var c = code();
    if (!c) { var o = document.querySelector(".pmg"); if (o) o.remove(); return; }
    css();
    if (!hidden()) load();
    place(c);
    hideGrid();
    var key = location.pathname + location.search;
    if (key !== lastKey) { lastKey = key; render(); }
  }
  function schedule() { if (!queued) { queued = true; requestAnimationFrame(mark); } }
  new MutationObserver(function (muts) {
    for (var i = 0; i < muts.length; i++) {
      var t = muts[i].target;
      if (!(t.closest && t.closest(".pmg")) && !(t.classList && t.classList.contains("pmg"))) { schedule(); return; }
    }
  }).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* inventory-row-logic: hover tooltips with the calculation logic of the Inventory Summary rows
   (reports 05fa15fe Inventory Summary, 0c99e047 Inventory Summary - Article / Vendor). Added 2026-11-16; MR-DC-MJ basis. */
(function () {
  var REPORTS = ["05fa15fe-8cd7-4ee0-a1b8-50304c088719", "0c99e047-1bbc-4360-9086-041636c1fdaf"];
  var SRC = "Source: BRONZE.DAY_WISE_ST_VAR_STOCK, latest stock date on or before the report date per plant x KPI; opening = same at the previous day. Value = SAP stock value. APP+GM (+MKT at stores), MIS article types.";
  var PO = "Open PO lines (not deleted, pending qty > 0) from GOLD.PO_PENDING_DAILY_SNAP (latest PO snapshot on or before the report date), APP+GM. Pending PO qty / value shown in the CL_STK QTY / VAL columns. Bucket = DC delivery date minus report date.";
  var NOSRC = "No data source yet - row kept blank so the layout matches the MIS Excel.";
  var PIPE = {
    "INBOUND-PIPELINE": "INBOUND-PIPELINE = all open PO pending, every DC delivery bucket (incl. overdue, after 30 days and no date). " + PO,
    "N-7D-PO": "N-7D-PO = open PO with DC delivery date 1-7 days after the report date. " + PO,
    "N-15D-PO": "N-15D-PO = open PO with DC delivery date 8-15 days after the report date. " + PO,
    "N-30D-PO": "N-30D-PO = open PO with DC delivery date 16-30 days after the report date. " + PO,
    "SSN-DEL-PND": "SSN-DEL-PND = open PO whose DC delivery date is on or before the report date (delivery overdue, still pending). " + PO,
    "N-7D-OTB": "N-7D-OTB: " + NOSRC,
    "N-15D-OTB": "N-15D-OTB: " + NOSRC,
    "N-30D-OTB": "N-30D-OTB = open-to-buy qty for the current month: GOLD.PRPO_OTB OTB_POS where MONTH_IDX = 0, latest OTB plan, latest report date only. By Maj Cat (not by vendor / article). Shown in CL_STK QTY.",
    "SSN-OTB": "SSN-OTB = season open-to-buy qty: GOLD.PRPO_OTB OTB_POS for the Immediate + Near term horizon months, latest OTB plan, latest report date only. By Maj Cat. Shown in CL_STK QTY.",
    "DC-SH": "DC-SH: " + NOSRC,
    "ALC-SH": "ALC-SH: " + NOSRC
  };
  // [loc, KPI / source, meaning, counted in CO-TTL]
  var ST = [
    ["1", "SLoc 0001", "store sales area (display) stock; BGT-Q/BGT-V = month display plan (MBQ) on this row", "Y"],
    ["2", "SLoc 0002", "store DC / back-room stock", "Y"], ["3", "SLoc 0003", "short qty SLoc", "N"],
    ["4", "SLoc 0004", "customer return stock", "Y"], ["5", "SLoc 0005", "store GRT stock", "Y"],
    ["6", "SLoc 0006", "discounted sale stock", "Y"], ["7", "SLoc 0007", "SEST location", "N"],
    ["9", "SLoc 0009", "base stock", "Y"], ["13", "SLoc 0013", "SEST location", "N"],
    ["17", "SLoc 0017", "unprocessed C-articles", "Y"], ["99", "SLoc 0099", "in transit to the store", "Y"],
    ["DH24-PRD", "KPI DH24_PRD", "stock at DH24 PRD (produced / picked) for this store", "N"],
    ["DW01-PRD", "KPI DW01_PRD", "stock at DW01 PRD for this store", "N"],
    ["PTL", "KPI PTL", "PTL stock for the store (all V types)", "N"],
    ["ST_HUB_PRD", "KPI F_HUBPRD", "hub PRD fresh stock for the store", "Y"],
    ["ST_HUB_PRD_GRT", "KPI G_HUBPRD", "hub PRD GRT stock for the store", "N"],
    ["ST_STK_V01", "KPI SDC_V01", "ST-RECV: store receiving stock at the DC (WM V01)", "N"]];
  var DC = [
    ["32", "SLoc 0032", "store GRT / refinishing location", "Y"], ["33", "SLoc 0033", "old short / excess", "N"],
    ["44", "SLoc 0044", "DC short / excess", "N"], ["99", "SLoc 0099", "DC to store in transit", "Y"],
    ["DH24-PRD", "KPI DH24_PRD", "DH24 PRD stock booked on the DC itself", "N"],
    ["DW01-PRD", "KPI DW01_PRD", "DW01 PRD stock booked on the DC itself", "N"],
    ["HUB_FRESH", "KPI F_HUBPRD", "hub PRD fresh stock booked on the DC", "N"],
    ["MSA_G01", "WM bin V2R_G01", "MSA GRT bin G01 (counted for DH24 / DW01 only, not DK04)", "Y"],
    ["MSA_G03", "WM bin V2R_G03", "MSA GRT bin G03 (counted for DH24 / DW01 only, not DK04)", "Y"],
    ["MSA_G04", "WM bin V2R_G04", "MSA GRT bin G04 (counted for DH24 / DW01 only, not DK04)", "Y"],
    ["MSA_V01", "WM type V2R_V01", "MSA V01", "Y"],
    ["MSA_V02", "WM types V2R_E01 + E03 + E04 minus LQB_F1 and LQB_G1 bins", "MSA V02 stock outside the fresh / GRT bins", "N"],
    ["MSA_V02_FRESH", "WM bin LQB_F1", "MSA V02 fresh (F1 bins)", "Y"],
    ["MSA_V02_GRT", "WM bin LQB_G1", "MSA V02 GRT (G1 bins)", "Y"],
    ["MSA_V04", "WM type V2R_V04", "MSA V04", "Y"], ["MSA_V08", "WM type V2R_V08", "MSA V08", "Y"],
    ["MSA_V11", "WM type V2R_V11", "MSA V11", "Y"], ["MSA_V15", "WM type V2R_V15", "MSA V15", "Y"],
    ["MSA_V16", "WM type V2R_V16", "MSA V16", "Y"], ["MSA_V21", "WM type V2R_V21", "MSA V21", "N"],
    ["MSA_V51", "WM type V2R_V51", "MSA V51", "N"],
    ["PTL-V05", "WM type V2R_V05", "PTL V05", "Y"], ["PTL-V06", "WM type V2R_V06", "PTL V06", "Y"],
    ["PTL-V07", "WM type V2R_V07", "PTL V07", "Y"], ["PTL-V09", "WM type V2R_V09", "PTL V09", "Y"],
    ["PTL-V10", "WM type V2R_V10", "PTL V10", "Y"], ["PTL-V18", "WM type V2R_V18", "PTL V18", "N"],
    ["PTL-V19", "WM type V2R_V19", "PTL V19", "N"], ["PTL-V23", "WM type V2R_V23", "PTL V23", "N"],
    ["PTL-V24", "WM type V2R_V24", "PTL V24", "N"], ["PTL-V25", "WM type V2R_V25", "PTL V25", "N"],
    ["PTL-V26", "WM type V2R_V26", "PTL V26", "N"],
    ["ST_HUB_PRD", "KPI G_HUBPRD", "hub PRD GRT stock booked on the DC", "N"]];
  var HB = [
    ["HUB_STK", "SLoc 0001 at the hub", "hub stock (fresh + GRT)", "N"], ["32", "SLoc 0032", "hub refinishing location", "N"],
    ["33", "SLoc 0033", "old short / excess", "N"], ["44", "SLoc 0044", "short / excess", "N"],
    ["99", "SLoc 0099", "hub in transit", "N"], ["DH24-PRD", "KPI DH24_PRD", "DH24 PRD stock booked on the hub", "N"],
    ["DW01-PRD", "KPI DW01_PRD", "DW01 PRD stock booked on the hub", "N"], ["ST_HUB_PRD", "KPI G_HUBPRD", "hub PRD GRT stock", "N"]];
  function mk(list, where) {
    var m = {};
    list.forEach(function (r) {
      m[r[0]] = r[0] + " (" + where + ") = " + r[2] + ". Source: " + r[1] + ". " +
        (r[3] === "Y" ? "Counted in CL_STK and CO-TTL (MIS MR-DC-MJ company stock, APP+GM; MKT not counted)." :
          "Not counted in CL_STK / CO-TTL (not in MIS MR-DC-MJ company stock); CL_STK shows blank, OP_STK and negatives still shown.") + " " + SRC;
    });
    return m;
  }
  var SEC = { S: mk(ST, "store location"), D: mk(DC, "DC location, DH24 = FRK, DW01 = KOL, DK04 = BNGLR"), H: mk(HB, "hub location, all ACT hubs") };
  function sec(t) {
    if (t === "STORE") return "S";
    if (t === "HUB") return "H";
    if (t === "FRK" || t === "KOL" || t === "BNG" || t === "BNGLR" || t === "RDC-FRK" || t === "RDC-KOL" || t === "RDC-BNGLR") return "D";
    return null;
  }
  function on() { for (var i = 0; i < REPORTS.length; i++) if (location.pathname.indexOf(REPORTS[i]) >= 0) return true; return false; }
  function tag(td, tip) {
    if (td.getAttribute("data-pulse-tip") === tip) return;
    td.setAttribute("data-pulse-tip", tip); td.title = tip;
    td.style.cursor = "help"; td.style.textDecoration = "underline dotted"; td.style.textUnderlineOffset = "3px";
  }
  function apply() {
    queued = false;
    if (!on()) return;
    var rows = document.querySelectorAll("table tbody tr");
    for (var i = 0; i < rows.length; i++) {
      var tds = rows[i].children, txt = [], cells = [];
      for (var j = 0; j < tds.length; j++) {
        if (tds[j].classList.contains("num")) continue;
        cells.push(tds[j]); txt.push((tds[j].textContent || "").trim());
      }
      if (!cells.length) continue;
      var tip = null, k;
      for (k = 0; k < txt.length && !tip; k++) if (PIPE[txt[k]]) tip = PIPE[txt[k]];
      if (!tip) {
        var s = sec(txt[0]);
        if (s) for (k = 1; k < txt.length && !tip; k++) if (SEC[s][txt[k]]) tip = SEC[s][txt[k]];
      }
      if (!tip) continue;
      for (k = 0; k < cells.length; k++) if (txt[k] && txt[k] !== "ACT" && txt[k] !== "UPC") tag(cells[k], tip);
    }
  }
  var queued = false;
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 150); } }
  new MutationObserver(function () { if (on()) schedule(); }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* 11. FABRIC ARTICLE MASTER photo link (2026-11-16, user, MDM): on /masters/view/mdm-fabric-article-master the "Photo Hl"
   cells (image URL on Cloudflare R2) show a short "HL" link; click opens the article photo in a new tab.
   Source: C:\Users\anand.singh\fabric_master\fabric_hl_addon.js */
(function () {
  var RX = /^\/masters\/view\/(mdm-pog-[a-z0-9-]+|bm-body-master|mdm-fabric-article-master|mdm-fabric-article-master-old|mdm-gm-article-master-new|mdm-app-article-master|mdm-app-art-gap|mdm-app-art-gap-action|mdm-app-art-archive|mdm-app-art-archive-atr|mdm-app-hh-h|mdm-app-vv-v|mdm-app-gencolor-master|mdm-app-variant-master|mdm-fab-art-gap|mdm-app-vv-v-gap|mdm-app-hh-h-gap|mdm-app-art-archive-gap|mdm-app-var-gap|mdm-big-size|mdm-big-size-gap|mdm-big-size-atr|mdm-nominated-article|mdm-nom-art-gap|mdm-focus-bm|mdm-focus-sf|mdm-focus-final|mdm-rsa-all|mdm-rsa-all-gap|mdm-rsa-atr-all|mdm-rsa-gm|mdm-rsa-gm-gap|mdm-rsa-gm-atr)(\/|$)/, queued = false;
  var FOCUS = /^\/masters\/view\/(mdm-big-size|mdm-big-size-gap|mdm-big-size-atr|mdm-focus-(bm|sf|final)|mdm-rsa-(all|all-gap|atr-all|gm|gm-gap|gm-atr))(\/|$)/;   // FOCUSED MENU: the photo column is titled just "HL"
  var VARHL = /^\/masters\/view\/mdm-pog-cmp-art-(stch|vadd|facc)(-old)?(\/|$)/;   // COMPONENT STCH / V.ADD / F-ACC ART MASTER (28-Dec user): HL = photo of the VARIANT article; no variant = generic; a link on fabric-accessory.v2retail.net already points to the picture that exists, so it is kept
  function on() { return RX.test(location.pathname) || KIDS.test(location.pathname); }
  var KIDS = /^\/masters\/view\/mdm-kids-var(-gap|-atr)?(\/|$)/;   // KIDS VAR REPORT / GAP / ATR (31-Dec user)
  function css() {
    if (document.getElementById("fhl-css")) return;
    var st = document.createElement("style"); st.id = "fhl-css";
    st.textContent = 'td[data-fhl]{cursor:pointer;font-size:0 !important;white-space:nowrap}' +
      'td[data-fhl]::after{content:"HL";font-size:12px;font-weight:600;color:#2563eb;text-decoration:underline}' +
      'td[data-fhl]:hover::after{color:#1d4ed8}';
    document.head.appendChild(st);
  }
  function apply() {
    queued = false;
    if (!on()) return;
    css();
    var tables = document.querySelectorAll("main table.data");
    for (var k = 0; k < tables.length; k++) {
      var tb = tables[k], ix = -1, hr = tb.tHead ? tb.tHead.rows : [];
      for (var r0 = 0; r0 < hr.length && ix < 0; r0++)
        for (var j0 = 0; j0 < hr[r0].cells.length; j0++)
          if (/photo\s*hl/i.test(hr[r0].cells[j0].textContent || "") || ((FOCUS.test(location.pathname) || KIDS.test(location.pathname)) && /^HL\b/.test((hr[r0].cells[j0].textContent || "").trim()))) { ix = j0; break; }
      var iv = -1, hv = VARHL.test(location.pathname) && hr.length ? hr[hr.length - 1].cells : [];
      for (var j2 = 0; j2 < hv.length; j2++) if (/^VAR[ _-]*ART/i.test((hv[j2].textContent || "").trim())) iv = j2;
      var rows = tb.tBodies[0] ? tb.tBodies[0].rows : [];
      for (var r = 0; r < rows.length; r++) {
        var cells = rows[r].cells, va = iv >= 0 && cells[iv] ? (cells[iv].textContent || "").trim() : "";
        for (var j = 0; j < cells.length; j++) {
          var u = j === ix ? (cells[j].textContent || "").trim() : "";
          if (u && /^\d{10,}$/.test(va) && u.indexOf("//fabric-accessory.") < 0) u = u.replace(/[^\/]+\.jpg$/i, va + ".jpg");
          var ok = /^https?:\/\//i.test(u);
          if (ok) { if (cells[j].getAttribute("data-fhl") !== u) { cells[j].setAttribute("data-fhl", u); cells[j].title = "Open photo"; } }
          else if (cells[j].hasAttribute("data-fhl")) cells[j].removeAttribute("data-fhl");
        }
      }
    }
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 120); } }
  document.addEventListener("click", function (e) {
    if (!on() || e.button !== 0) return;
    var td = e.target.closest ? e.target.closest("td[data-fhl]") : null;
    if (!td) return;
    e.preventDefault(); e.stopPropagation();
    window.open(td.getAttribute("data-fhl"), "_blank", "noopener");
  }, true);
  new MutationObserver(function () { if (on()) schedule(); }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* 12. ONE LINER click navigation (2026-11-16, user, MDM) for FABRIC ARTICLE ONE LINER (a954c4f0) and GM ARTICLE ONE LINER - OLD (31c6b078) and GM ARTICLE ONE LINER (NEW, c90461b6 -> mdm-gm-article-master-new):
   every non-zero count (KPI tiles + table cells: TD / LD / MTD / YTD CREATED, fashion type counts, TOTAL ARTICLES) is
   clickable and opens the matching master (FABRIC ARTICLE MASTER / GM ARTICLE MASTER) filtered to those articles (period / fashion
   type + the row's segment, fashion type, division, MJ, month, date ...) via hidden master columns IS_TD/IS_LD/IS_MTD/IS_YTD,
   SEGMENT_GROUP, ART_MONTH (+ FASHION_TYPE_GROUP fabric / FASHION_TYPE gm). Dashboards show fashion type text
   (CORE = C, FASHION = F, REGULAR FASHION = RF) - mapped back to the code. Ctrl/middle click = new tab.
   Source: C:\Users\anand.singh\fabric_master\fabric_one_liner_nav_addon.js */
(function () {
  var P = { "TD CREATED": [["IS_TD", "Y"]], "LD CREATED": [["IS_LD", "Y"]], "MTD CREATED": [["IS_MTD", "Y"]], "YTD CREATED": [["IS_YTD", "Y"]],
            "TOTAL ARTICLES": [] };
  function ext(a, b) { var o = {}, k; for (k in a) o[k] = a[k]; for (k in b) o[k] = b[k]; return o; }
  var FT_TXT = { "CORE": "C", "FASHION": "F", "REGULAR FASHION": "RF", "REGULAR CORE": "RC" };
  var CFGS = [
    /* KIDS VAR ARTICLES 1_LINERs (2026-12-31) */
    { rx: /^\/reports\/dynamic\/e492f770-bbb2-4c73-94c3-265403d8ba28(\/|$)/, base: "/masters/view/mdm-kids-var?sort=ARTICLE_DATE&dir=desc", always: [], kdate: "ARTICLE_DATE",
      meas: {"KIDS VARIANTS": [], "OK": [["STATUS", "OK"]], "GAP": [["STATUS", "GAP"]], "KIDS VARIANTS (VAR ART)": [], "OK (VAR ART)": [["STATUS", "OK"]], "GAP (VAR ART)": [["STATUS", "GAP"]]},
      dims: {"SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "SIZE": "SIZE", "VENDOR NAME": "VENDOR_NAME", "GAP TYPE": "REMARKS", "ARTICLE DATE": "ARTICLE_DATE"}, ftcol: "-" },
    { rx: /^\/reports\/dynamic\/fcfa5dfb-318a-47a9-99da-4818aefb9f37(\/|$)/, base: "/masters/view/mdm-kids-var-gap?sort=ARTICLE_DATE&dir=desc", always: [], kdate: "ARTICLE_DATE",
      meas: {"GAP": [], "OPEN GAP": [], "GAP (VAR ART)": [], "OPEN GAP (VAR ART)": []},
      dims: {"SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "SIZE": "SIZE", "VENDOR NAME": "VENDOR_NAME", "GAP TYPE": "REMARKS", "ARTICLE DATE": "ARTICLE_DATE"}, ftcol: "-" },
    { rx: /^\/reports\/dynamic\/73a079fd-b3d1-472c-8450-7ea9aba4d384(\/|$)/, base: "/masters/view/mdm-kids-var-atr?sort=ARTICLE_DATE&dir=desc", always: [], kdate: "ARTICLE_DATE",
      meas: {"TTL GAP": [], "CLOSED": [["STATUS", "CLOSED"]], "OPEN": [["STATUS", "OPEN"]], "OPENING": [["OLD_NEW", "OLD"]], "OLD - OPENING GAP": [["OLD_NEW", "OLD"]], "OPENING CLOSED": [["OLD_NEW", "OLD"], ["STATUS", "CLOSED"]], "OLD - CLOSED": [["OLD_NEW", "OLD"], ["STATUS", "CLOSED"]], "OPENING OPEN": [["OLD_NEW", "OLD"], ["STATUS", "OPEN"]], "OLD - OPEN": [["OLD_NEW", "OLD"], ["STATUS", "OPEN"]], "NEW": [["OLD_NEW", "NEW"]], "NEW GAP": [["OLD_NEW", "NEW"]], "NEW CLOSED": [["OLD_NEW", "NEW"], ["STATUS", "CLOSED"]], "NEW - CLOSED": [["OLD_NEW", "NEW"], ["STATUS", "CLOSED"]], "NEW OPEN": [["OLD_NEW", "NEW"], ["STATUS", "OPEN"]], "NEW - OPEN": [["OLD_NEW", "NEW"], ["STATUS", "OPEN"]], "TTL GAP (VAR ART)": [], "CLOSED (VAR ART)": [["STATUS", "CLOSED"]], "OPEN (VAR ART)": [["STATUS", "OPEN"]], "OPENING (VAR ART)": [["OLD_NEW", "OLD"]], "OLD - OPENING GAP (VAR ART)": [["OLD_NEW", "OLD"]], "OPENING CLOSED (VAR ART)": [["OLD_NEW", "OLD"], ["STATUS", "CLOSED"]], "OLD - CLOSED (VAR ART)": [["OLD_NEW", "OLD"], ["STATUS", "CLOSED"]], "OPENING OPEN (VAR ART)": [["OLD_NEW", "OLD"], ["STATUS", "OPEN"]], "OLD - OPEN (VAR ART)": [["OLD_NEW", "OLD"], ["STATUS", "OPEN"]], "NEW (VAR ART)": [["OLD_NEW", "NEW"]], "NEW GAP (VAR ART)": [["OLD_NEW", "NEW"]], "NEW CLOSED (VAR ART)": [["OLD_NEW", "NEW"], ["STATUS", "CLOSED"]], "NEW - CLOSED (VAR ART)": [["OLD_NEW", "NEW"], ["STATUS", "CLOSED"]], "NEW OPEN (VAR ART)": [["OLD_NEW", "NEW"], ["STATUS", "OPEN"]], "NEW - OPEN (VAR ART)": [["OLD_NEW", "NEW"], ["STATUS", "OPEN"]]},
      dims: {"SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "SIZE": "SIZE", "VENDOR NAME": "VENDOR_NAME", "GAP TYPE": "GAP_REASON", "REMARKS": "REMARKS"}, ftcol: "-" },
    /* MDM PO RAISING GAP ATR (2026-12-08) BEGIN - mdm_po_gap\patch_atr_nav.py */
    { rx: /^\/reports\/dynamic\/57de95f2-0643-467c-91fc-bdfa4431cdbd(\/|$)/,
      base: "/masters/view/mdm-pog-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/ce68a6fa-0273-404d-9863-e4de9f77641c(\/|$)/,
      base: "/masters/view/mdm-pog-margin-high-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/9711dea6-4dd7-46af-8c9c-593f38627503(\/|$)/,
      base: "/masters/view/mdm-pog-margin-low-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/42213322-df9a-40d9-a981-000ceb187a79(\/|$)/,
      base: "/masters/view/mdm-pog-cost-lov-gt0-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/350aa902-9c1a-4715-a92a-51d3fe37d9f4(\/|$)/,
      base: "/masters/view/mdm-pog-cost-lov-lt0-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/578ab92b-8117-4c50-964f-2269310fe993(\/|$)/,
      base: "/masters/view/mdm-pog-age-lt7-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/82343874-0a1d-42b9-8593-6ccf077a48ee(\/|$)/,
      base: "/masters/view/mdm-pog-age-gt200-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/6d4a87e9-593b-46ac-9252-06ac625d697d(\/|$)/,
      base: "/masters/view/mdm-pog-qty-low-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/0f8cae38-604d-4417-b19e-c0947528b15a(\/|$)/,
      base: "/masters/view/mdm-pog-qty-high-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/13c957a9-7f36-4056-a531-c8bd49248bcc(\/|$)/,
      base: "/masters/view/mdm-pog-vcap-over-atr?sort=PO_MONTH_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/f14f96db-6e5a-4606-b756-ba2392f31212(\/|$)/,
      base: "/masters/view/mdm-pog-vcap-under-atr?sort=PO_MONTH_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/866c8915-8ae8-4a5f-bd9e-92ecb28f6103(\/|$)/,
      base: "/masters/view/mdm-pog-diff-vdr-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/1cc032dd-79dc-4a4d-a4e0-5b3476f3ade6(\/|$)/,
      base: "/masters/view/mdm-pog-c-art-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/93ffef4d-34cb-4e63-bf94-3d8eb85cd4be(\/|$)/,
      base: "/masters/view/mdm-pog-vv-art-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/52e720fa-0b08-45bc-8d4c-ca0b1a3681e8(\/|$)/,
      base: "/masters/view/mdm-pog-rpt-cost-gt0-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/be01e56a-4864-41a2-8dbc-7f0d5d518035(\/|$)/,
      base: "/masters/view/mdm-pog-rpt-cost-lt0-atr?sort=PO_DATE&dir=desc", always: [],
      meas: {"TTL GAP COUNT": [], "OPENING": [], "NEW": [], "CLOSED": [["STATUS", "CLOSED"]], "BALANCE": [["STATUS", "OPEN"]], "BALANCE PO-VAL": [["STATUS", "OPEN"]], "OPENING CLOSED": [["STATUS", "CLOSED"]], "OPENING BALANCE": [["STATUS", "OPEN"]], "NEW CLOSED": [["STATUS", "CLOSED"]], "NEW BALANCE": [["STATUS", "OPEN"]]},
      dims: {"DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "GAP": "GAP", "ACTION TAKEN": "ACTION_TAKEN", "REMARKS": "ATR_REMARKS", "SEG": "SEG"},
      ftcol: "-" },
    /* MDM PO RAISING GAP ATR NAV END */
    /* MDM PO RAISING GAP (2026-11-30) BEGIN - mdm_po_gap\patch_nav.py */
    { rx: /^\/reports\/dynamic\/d41d3eb3-dfb5-413e-809c-1f435b10a67a(\/|$)/,
      base: "/masters/view/mdm-pog-margin-high?sort=PO_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/41db8161-1ef2-49ad-a310-b78f9946d1ea(\/|$)/,
      base: "/masters/view/mdm-pog-margin-low?sort=PO_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/b0615b90-1cc1-4199-836a-0ac5432541d7(\/|$)/,
      base: "/masters/view/mdm-pog-cost-lov-gt0?sort=PO_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VEND_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/dca3107d-a4bd-474e-9181-7bf5f1c980ad(\/|$)/,
      base: "/masters/view/mdm-pog-cost-lov-lt0?sort=PO_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VEND_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/0fec81a7-f429-428e-96a8-d8d146b0bb07(\/|$)/,
      base: "/masters/view/mdm-pog-age-lt7?sort=PO_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/72b48482-f3ce-4328-9db3-e48b9c012480(\/|$)/,
      base: "/masters/view/mdm-pog-age-gt200?sort=PO_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/38d3eb5a-ac6c-4552-8140-d9b07ac2c03f(\/|$)/,
      base: "/masters/view/mdm-pog-qty-low?sort=PO_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/91a66776-40d9-4d46-a3f8-5c045b02e05f(\/|$)/,
      base: "/masters/view/mdm-pog-qty-high?sort=PO_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/54508eea-7582-4aa0-b64b-7a40d9ecf276(\/|$)/,
      base: "/masters/view/mdm-pog-vcap-over?sort=PO_MONTH_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VEND_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/90881246-2735-4fb9-8fc1-70c113848ba7(\/|$)/,
      base: "/masters/view/mdm-pog-vcap-under?sort=PO_MONTH_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VEND_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/dcf4665f-bba7-4c4e-8492-e543b92c0f4f(\/|$)/,
      base: "/masters/view/mdm-pog-c-art?sort=PO_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/1b94e49a-188b-463d-a426-7c1c8787263d(\/|$)/,
      base: "/masters/view/mdm-pog-vv-art?sort=PO_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/7658f4a2-3607-4a29-b7e4-6d602bbd5809(\/|$)/,
      base: "/masters/view/mdm-pog-rpt-cost-gt0?sort=PO_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/a2a5f4bf-aa9a-40d2-9c2c-90855d6c1df6(\/|$)/,
      base: "/masters/view/mdm-pog-rpt-cost-lt0?sort=PO_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/b650c515-5df1-4717-8f25-cc944368a3aa(\/|$)/,
      base: "/masters/view/mdm-pog-diff-vdr?sort=PO_DATE&dir=desc", always: [],
      meas: {"PO COUNT": [], "PO-VAL": [], "PO Q": [], "NO OF VDR": [], "ARTICLE COUNT": [], "MJ COUNT": [], "GAP VAL": [], "BGT CAP Q": [], "EXCESS Q": [], "GAP Q": [], "TTL PO COUNT": [], "TTL PO VAL": [], "NO OF VENDOR": [], "TTL PO QTY": [], "TTL PO CNT": [], "TTL ART COUNT": [], "TTL GAP QTY": [], "TTL GAP VAL": [], "TTL ARTICLE COUNT": [], "ARTICLE QTY": [], "ARTICLE VAL": [], "TTL NO OF VDR": [], "TTL VDR QTY (BGT CAP)": [], "TTL VDR ACT PO QTY": [], "TTL VDR EXCESS QTY": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MJ_CAT", "VDR NM": "VDR_NM", "PO MONTH": "PO_MONTH", "REMARKS": "REMARKS"},
      ftcol: "-" },
    /* MDM PO RAISING GAP NAV END */
    /* VENDOR NAV 2026-11-24 BEGIN - vendor_nav/nav_patch.py */
    { rx: /^\/reports\/dynamic\/ab330b02-ab47-4d8f-abb8-cb69e7890bf1(\/|$)/,
      base: "/masters/view/mdm-ready-stock-vendor?sort=GRC_QTY&dir=desc", always: [],
      meas: {"GRC QTY (LAST 365D)": [], "GRC VALUE (LAST 365D)": [], "PO COUNT (GRC LAST 365D)": [], "QTY ABOVE 30 DAYS (LAST 365D)": [], "QTY WITHIN 30 DAYS (LAST 365D)": [], "READY STOCK VENDORS": [], "PO COUNT": [], "GRC QTY": [], "GRC VALUE": [], "QTY WITHIN 30 DAYS": [], "QTY ABOVE 30 DAYS": [], "GRC QTY (365 DAYS)": [], "GRC VALUE (365 DAYS)": []},
      dims: {"VENDOR CATEGORY": "VENDOR_CATEGORY", "STATE": "VND_STATE", "CITY": "VND_CITY", "STATUS": "VND_STAT", "VENDOR NAME": "VND_NM", "AVG AGEING BAND": "AVG_AGEING_BAND", "% WITHIN 30 DAYS BAND": "WITHIN_30D_BAND"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/9d749eda-abd8-4a12-8709-97554b82c1ef(\/|$)/,
      base: "/masters/view/mdm-vdr-mj-master?sort=GRC_QTY&dir=desc", always: [],
      meas: {"GRC QTY (LAST 2Y)": [], "GRC VALUE (LAST 2Y)": [], "PO COUNT (GRC LAST 2Y)": [], "VENDORS": [], "MAJOR CATEGORIES": [], "VENDOR X MJ": [], "PO COUNT": [], "GRC QTY": [], "GRC VALUE": [], "TRADING VENDORS": [], "GRC QTY (2 YEARS)": []},
      dims: {"VENDOR CATEGORY": "VENDOR_CATEGORY", "STATE": "VND_STATE", "CITY": "VND_CITY", "STATUS": "VND_STAT", "VENDOR NAME": "VND_NM", "DIVISION": "DIVISION", "SUB-DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "LAST GRC BAND": "LAST_GRC_BAND"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/de7e3e73-1a6f-4307-ab43-8fdb56741dca(\/|$)/,
      base: "/masters/view/bm-vendor-trading-machine?sort=NO_OF_MACHINES&dir=desc", always: [],
      meas: {"VENDORS": [], "NO OF MACHINES": [], "VDR CAP": [], "AVG MACHINES / VENDOR": [], "MAX MACHINES": [], "ALL VENDORS (ACT + IN-ACT)": [], "ACT VENDORS": [["VND_STAT", "ACT"]], "ACT NO OF MACHINES": [["VND_STAT", "ACT"]], "ACT AVG MACHINES / VENDOR": [["VND_STAT", "ACT"]], "0-50 MACHINE VDR COUNT": [["VND_STAT", "ACT"], ["MACHINE_BAND", "0-50"]], "51-100 MACHINE VDR COUNT": [["VND_STAT", "ACT"], ["MACHINE_BAND", "51-100"]], "101-150 MACHINE VDR COUNT": [["VND_STAT", "ACT"], ["MACHINE_BAND", "101-150"]], "150 ABOVE MACHINE VDR COUNT": [["VND_STAT", "ACT"], ["MACHINE_BAND", "150 ABOVE"]]},
      dims: {"STATUS": "VND_STAT", "MACHINE BAND": "MACHINE_BAND", "STATE": "VND_STATE", "CITY": "VND_CITY", "VENDOR NAME": "VND_NM", "TRANSACTION STATUS": "TXN_STATUS", "DIVISION": "GRC_DIVISION", "SUB-DIVISION": "GRC_SUB_DIVISION", "MAJOR CATEGORY": "GRC_MAJOR_CATEGORY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/54d25286-7bfb-43ec-83c1-d93a71b785fd(\/|$)/,
      base: "/masters/view/bm-vendor-trading-bpkind?sort=VND_CR_DT&dir=desc", always: [],
      meas: {"VENDORS": [], "TOTAL TRADING VENDORS": [], "PLANNED VENDORS": [["ONE_TIME_PLANNED_VENDOR", "PLANNED"]], "ONE TIME VENDORS": [["ONE_TIME_PLANNED_VENDOR", "ONE TIME"]], "NOT MAINTAINED": [["ONE_TIME_PLANNED_VENDOR", "NOT MAINTAINED"]]},
      dims: {"ONE TIME / PLANNED VENDOR": "ONE_TIME_PLANNED_VENDOR", "STATUS": "VND_STAT", "STATE": "VND_STATE", "CITY": "VND_CITY", "VENDOR NAME": "VND_NM", "TRANSACTION STATUS": "TXN_STATUS", "MSME": "MSME_ST"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/1df20689-43d5-4022-832d-12f924785699(\/|$)/,
      base: "/masters/view/mdm-art-po-vdr-gap?sort=PO_DATE&dir=desc", always: [],
      meas: {"LAST DAY - GAP POS": [["LAST_DAY_PO", "Y"]], "LAST DAY - GAP LINES": [["LAST_DAY_PO", "Y"]], "LAST DAY - GAP PO QTY": [["LAST_DAY_PO", "Y"]], "LAST DAY GAP POS": [["LAST_DAY_PO", "Y"]], "LAST DAY GAP LINES": [["LAST_DAY_PO", "Y"]], "LAST DAY GAP PO QTY": [["LAST_DAY_PO", "Y"]], "MTD - GAP POS": [["MTD_PO", "Y"]], "MTD - GAP LINES": [["MTD_PO", "Y"]], "MTD - GAP PO QTY": [["MTD_PO", "Y"]], "MTD GAP POS": [["MTD_PO", "Y"]], "MTD GAP LINES": [["MTD_PO", "Y"]], "MTD GAP PO QTY": [["MTD_PO", "Y"]], "TOTAL - GAP POS": [], "TOTAL - GAP LINES": [], "TOTAL - GAP PO QTY": [], "TOTAL GAP POS": [], "TOTAL GAP LINES": [], "TOTAL GAP PO QTY": [], "TOTAL GAP PO VALUE": [], "GAP GENERIC ARTICLES": [], "GAP PO VENDORS": []},
      dims: {"SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MJ_CAT": "MJ_CAT", "PO MONTH": "PO_MONTH", "PO DATE": "PO_DATE", "GAP": "GAP_REMARK", "PO VDR_CD": "PO_VDR_CD", "PO VDR_NM": "PO_VDR_NM", "ART VDR_CD": "ART_VDR_CD", "GEN_ART_VDR_NM": "ART_VDR_NM", "V2R-PO-NO": "PO_NO", "GENERIC ARTICLE": "GEN_ART", "PO MRG VDR": "PO_MRG_VDR", "ART MRG VDR": "ART_MRG_VDR"},
      ftcol: "-" },
    /* VENDOR NAV 2026-11-24 END */
    /* TRADING VENDOR GRC & DELIVERY + DIAMOND / GOLD / SILVER / NORMAL (2026-11-18) BEGIN - nav_ovr.py */
    { rx: /^\/reports\/dynamic\/ba8fb187-b543-430d-b42d-67c108071ee4(\/|$)/,
      base: "/masters/view/bm-vendor-trading-grc?sort=YTD_GRC_VAL&dir=desc", always: [["VENDOR_CATEGORY", "DIAMOND"]],
      meas: {"TOTAL VENDORS": [], "ACTIVE VENDORS": [["VND_STAT", "ACT"]], "YTD GRC VENDORS": [["IS_YTD_GRC", "Y"]], "DELAYED VENDORS (<90%)": [["IS_DELAYED", "Y"]], "YTD GRC QTY": [["IS_YTD_GRC", "Y"]], "YTD GRC VALUE": [["IS_YTD_GRC", "Y"]], "DELIVERY COMPL %": [["IS_YTD_GRC", "Y"]], "YTD DELAYED QTY": [["IS_DELAYED", "Y"]], "DIAMOND": [["VENDOR_CATEGORY", "DIAMOND"]], "GOLD": [["VENDOR_CATEGORY", "GOLD"]], "SILVER": [["VENDOR_CATEGORY", "SILVER"]], "BRONZE": [["VENDOR_CATEGORY", "BRONZE"]], "NORMAL": [["VENDOR_CATEGORY", "NORMAL"]]},
      dims: {"VENDOR STATUS": "VND_STAT", "STATE": "VND_STATE", "CITY": "VND_CITY", "VENDOR CATEGORY": "VENDOR_CATEGORY", "TRANSACTION STATUS": "TXN_STATUS", "VENDOR": "VENDOR_KEY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/6ecf3873-242f-4d7c-825c-5fb241dfb3e7(\/|$)/,
      base: "/masters/view/bm-vendor-grc-gap?sort=PRIORITY_RANK&dir=asc", always: [["VENDOR_CATEGORY", "DIAMOND"]],
      meas: {"GAP COUNT": [], "GAP VENDORS": [], "DELAYED DELIVERY": [["GAP_TYPE", "DELAYED DELIVERY"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "P1 DIAMOND": [["PRIORITY", "P1 - DIAMOND"]], "P2 GOLD": [["PRIORITY", "P2 - GOLD"]], "P3 SILVER": [["PRIORITY", "P3 - SILVER"]], "P4 BRONZE": [["PRIORITY", "P4 - BRONZE"]], "P5 NORMAL": [["PRIORITY", "P5 - NORMAL"]], "YTD DELAYED QTY": [["GAP_TYPE", "DELAYED DELIVERY"]], "YTD GRC VALUE (DELAYED VENDORS)": [["GAP_TYPE", "DELAYED DELIVERY"]]},
      dims: {"GAP TYPE": "GAP_TYPE", "PRIORITY": "PRIORITY", "VENDOR CATEGORY": "VENDOR_CATEGORY", "STATE": "VND_STATE", "VENDOR": "VENDOR_KEY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/5b6e2c06-6a17-401d-a85e-492d8b822586(\/|$)/,
      base: "/masters/view/bm-vendor-grc-gap-atr?sort=RESOLVED_ON&dir=desc", always: [["VENDOR_CATEGORY", "DIAMOND"]],
      meas: {"GAPS RECTIFIED": [], "VENDORS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "GAP TYPE": "GAP_TYPE", "VENDOR CATEGORY": "VENDOR_CATEGORY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/041841ca-2640-4b5f-be22-4f86799247f0(\/|$)/,
      base: "/masters/view/bm-vendor-trading-grc?sort=YTD_GRC_VAL&dir=desc", always: [["VENDOR_CATEGORY", "GOLD"]],
      meas: {"TOTAL VENDORS": [], "ACTIVE VENDORS": [["VND_STAT", "ACT"]], "YTD GRC VENDORS": [["IS_YTD_GRC", "Y"]], "DELAYED VENDORS (<90%)": [["IS_DELAYED", "Y"]], "YTD GRC QTY": [["IS_YTD_GRC", "Y"]], "YTD GRC VALUE": [["IS_YTD_GRC", "Y"]], "DELIVERY COMPL %": [["IS_YTD_GRC", "Y"]], "YTD DELAYED QTY": [["IS_DELAYED", "Y"]], "DIAMOND": [["VENDOR_CATEGORY", "DIAMOND"]], "GOLD": [["VENDOR_CATEGORY", "GOLD"]], "SILVER": [["VENDOR_CATEGORY", "SILVER"]], "BRONZE": [["VENDOR_CATEGORY", "BRONZE"]], "NORMAL": [["VENDOR_CATEGORY", "NORMAL"]]},
      dims: {"VENDOR STATUS": "VND_STAT", "STATE": "VND_STATE", "CITY": "VND_CITY", "VENDOR CATEGORY": "VENDOR_CATEGORY", "TRANSACTION STATUS": "TXN_STATUS", "VENDOR": "VENDOR_KEY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/25cb8c98-02a1-4eb1-8438-57ca57606401(\/|$)/,
      base: "/masters/view/bm-vendor-grc-gap?sort=PRIORITY_RANK&dir=asc", always: [["VENDOR_CATEGORY", "GOLD"]],
      meas: {"GAP COUNT": [], "GAP VENDORS": [], "DELAYED DELIVERY": [["GAP_TYPE", "DELAYED DELIVERY"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "P1 DIAMOND": [["PRIORITY", "P1 - DIAMOND"]], "P2 GOLD": [["PRIORITY", "P2 - GOLD"]], "P3 SILVER": [["PRIORITY", "P3 - SILVER"]], "P4 BRONZE": [["PRIORITY", "P4 - BRONZE"]], "P5 NORMAL": [["PRIORITY", "P5 - NORMAL"]], "YTD DELAYED QTY": [["GAP_TYPE", "DELAYED DELIVERY"]], "YTD GRC VALUE (DELAYED VENDORS)": [["GAP_TYPE", "DELAYED DELIVERY"]]},
      dims: {"GAP TYPE": "GAP_TYPE", "PRIORITY": "PRIORITY", "VENDOR CATEGORY": "VENDOR_CATEGORY", "STATE": "VND_STATE", "VENDOR": "VENDOR_KEY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/940b8be2-1365-446a-9a1c-7e9d1a850664(\/|$)/,
      base: "/masters/view/bm-vendor-grc-gap-atr?sort=RESOLVED_ON&dir=desc", always: [["VENDOR_CATEGORY", "GOLD"]],
      meas: {"GAPS RECTIFIED": [], "VENDORS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "GAP TYPE": "GAP_TYPE", "VENDOR CATEGORY": "VENDOR_CATEGORY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/614ca98a-cbfa-4db5-b647-452c0b9edf71(\/|$)/,
      base: "/masters/view/bm-vendor-trading-grc?sort=YTD_GRC_VAL&dir=desc", always: [["VENDOR_CATEGORY", "SILVER"]],
      meas: {"TOTAL VENDORS": [], "ACTIVE VENDORS": [["VND_STAT", "ACT"]], "YTD GRC VENDORS": [["IS_YTD_GRC", "Y"]], "DELAYED VENDORS (<90%)": [["IS_DELAYED", "Y"]], "YTD GRC QTY": [["IS_YTD_GRC", "Y"]], "YTD GRC VALUE": [["IS_YTD_GRC", "Y"]], "DELIVERY COMPL %": [["IS_YTD_GRC", "Y"]], "YTD DELAYED QTY": [["IS_DELAYED", "Y"]], "DIAMOND": [["VENDOR_CATEGORY", "DIAMOND"]], "GOLD": [["VENDOR_CATEGORY", "GOLD"]], "SILVER": [["VENDOR_CATEGORY", "SILVER"]], "BRONZE": [["VENDOR_CATEGORY", "BRONZE"]], "NORMAL": [["VENDOR_CATEGORY", "NORMAL"]]},
      dims: {"VENDOR STATUS": "VND_STAT", "STATE": "VND_STATE", "CITY": "VND_CITY", "VENDOR CATEGORY": "VENDOR_CATEGORY", "TRANSACTION STATUS": "TXN_STATUS", "VENDOR": "VENDOR_KEY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/c340ee1c-9cc0-4aba-991e-84cc650a1d4b(\/|$)/,
      base: "/masters/view/bm-vendor-grc-gap?sort=PRIORITY_RANK&dir=asc", always: [["VENDOR_CATEGORY", "SILVER"]],
      meas: {"GAP COUNT": [], "GAP VENDORS": [], "DELAYED DELIVERY": [["GAP_TYPE", "DELAYED DELIVERY"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "P1 DIAMOND": [["PRIORITY", "P1 - DIAMOND"]], "P2 GOLD": [["PRIORITY", "P2 - GOLD"]], "P3 SILVER": [["PRIORITY", "P3 - SILVER"]], "P4 BRONZE": [["PRIORITY", "P4 - BRONZE"]], "P5 NORMAL": [["PRIORITY", "P5 - NORMAL"]], "YTD DELAYED QTY": [["GAP_TYPE", "DELAYED DELIVERY"]], "YTD GRC VALUE (DELAYED VENDORS)": [["GAP_TYPE", "DELAYED DELIVERY"]]},
      dims: {"GAP TYPE": "GAP_TYPE", "PRIORITY": "PRIORITY", "VENDOR CATEGORY": "VENDOR_CATEGORY", "STATE": "VND_STATE", "VENDOR": "VENDOR_KEY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/f6bce660-2d7b-4547-8c06-626f4b481f6e(\/|$)/,
      base: "/masters/view/bm-vendor-grc-gap-atr?sort=RESOLVED_ON&dir=desc", always: [["VENDOR_CATEGORY", "SILVER"]],
      meas: {"GAPS RECTIFIED": [], "VENDORS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "GAP TYPE": "GAP_TYPE", "VENDOR CATEGORY": "VENDOR_CATEGORY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/93beacf6-3ebf-4f6c-b27c-86884af722e8(\/|$)/,
      base: "/masters/view/bm-vendor-trading-grc?sort=YTD_GRC_VAL&dir=desc", always: [["VENDOR_CATEGORY", "BRONZE"]],
      meas: {"TOTAL VENDORS": [], "ACTIVE VENDORS": [["VND_STAT", "ACT"]], "YTD GRC VENDORS": [["IS_YTD_GRC", "Y"]], "DELAYED VENDORS (<90%)": [["IS_DELAYED", "Y"]], "YTD GRC QTY": [["IS_YTD_GRC", "Y"]], "YTD GRC VALUE": [["IS_YTD_GRC", "Y"]], "DELIVERY COMPL %": [["IS_YTD_GRC", "Y"]], "YTD DELAYED QTY": [["IS_DELAYED", "Y"]], "DIAMOND": [["VENDOR_CATEGORY", "DIAMOND"]], "GOLD": [["VENDOR_CATEGORY", "GOLD"]], "SILVER": [["VENDOR_CATEGORY", "SILVER"]], "BRONZE": [["VENDOR_CATEGORY", "BRONZE"]], "NORMAL": [["VENDOR_CATEGORY", "NORMAL"]]},
      dims: {"VENDOR STATUS": "VND_STAT", "STATE": "VND_STATE", "CITY": "VND_CITY", "VENDOR CATEGORY": "VENDOR_CATEGORY", "TRANSACTION STATUS": "TXN_STATUS", "VENDOR": "VENDOR_KEY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/17fabde6-6803-4147-ac63-5a1f70a440d1(\/|$)/,
      base: "/masters/view/bm-vendor-grc-gap?sort=PRIORITY_RANK&dir=asc", always: [["VENDOR_CATEGORY", "BRONZE"]],
      meas: {"GAP COUNT": [], "GAP VENDORS": [], "DELAYED DELIVERY": [["GAP_TYPE", "DELAYED DELIVERY"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "P1 DIAMOND": [["PRIORITY", "P1 - DIAMOND"]], "P2 GOLD": [["PRIORITY", "P2 - GOLD"]], "P3 SILVER": [["PRIORITY", "P3 - SILVER"]], "P4 BRONZE": [["PRIORITY", "P4 - BRONZE"]], "P5 NORMAL": [["PRIORITY", "P5 - NORMAL"]], "YTD DELAYED QTY": [["GAP_TYPE", "DELAYED DELIVERY"]], "YTD GRC VALUE (DELAYED VENDORS)": [["GAP_TYPE", "DELAYED DELIVERY"]]},
      dims: {"GAP TYPE": "GAP_TYPE", "PRIORITY": "PRIORITY", "VENDOR CATEGORY": "VENDOR_CATEGORY", "STATE": "VND_STATE", "VENDOR": "VENDOR_KEY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/598954d3-e1f4-479a-aa24-57530fbee692(\/|$)/,
      base: "/masters/view/bm-vendor-grc-gap-atr?sort=RESOLVED_ON&dir=desc", always: [["VENDOR_CATEGORY", "BRONZE"]],
      meas: {"GAPS RECTIFIED": [], "VENDORS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "GAP TYPE": "GAP_TYPE", "VENDOR CATEGORY": "VENDOR_CATEGORY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/24407451-073c-4910-9b18-f9f2ccbed037(\/|$)/,
      base: "/masters/view/bm-vendor-trading-grc?sort=YTD_GRC_VAL&dir=desc", always: [["VENDOR_CATEGORY", "NORMAL"]],
      meas: {"TOTAL VENDORS": [], "ACTIVE VENDORS": [["VND_STAT", "ACT"]], "YTD GRC VENDORS": [["IS_YTD_GRC", "Y"]], "DELAYED VENDORS (<90%)": [["IS_DELAYED", "Y"]], "YTD GRC QTY": [["IS_YTD_GRC", "Y"]], "YTD GRC VALUE": [["IS_YTD_GRC", "Y"]], "DELIVERY COMPL %": [["IS_YTD_GRC", "Y"]], "YTD DELAYED QTY": [["IS_DELAYED", "Y"]], "DIAMOND": [["VENDOR_CATEGORY", "DIAMOND"]], "GOLD": [["VENDOR_CATEGORY", "GOLD"]], "SILVER": [["VENDOR_CATEGORY", "SILVER"]], "BRONZE": [["VENDOR_CATEGORY", "BRONZE"]], "NORMAL": [["VENDOR_CATEGORY", "NORMAL"]]},
      dims: {"VENDOR STATUS": "VND_STAT", "STATE": "VND_STATE", "CITY": "VND_CITY", "VENDOR CATEGORY": "VENDOR_CATEGORY", "TRANSACTION STATUS": "TXN_STATUS", "VENDOR": "VENDOR_KEY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/9dbc2fbd-6c88-4103-ba7a-f158834e1b24(\/|$)/,
      base: "/masters/view/bm-vendor-grc-gap?sort=PRIORITY_RANK&dir=asc", always: [["VENDOR_CATEGORY", "NORMAL"]],
      meas: {"GAP COUNT": [], "GAP VENDORS": [], "DELAYED DELIVERY": [["GAP_TYPE", "DELAYED DELIVERY"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "P1 DIAMOND": [["PRIORITY", "P1 - DIAMOND"]], "P2 GOLD": [["PRIORITY", "P2 - GOLD"]], "P3 SILVER": [["PRIORITY", "P3 - SILVER"]], "P4 BRONZE": [["PRIORITY", "P4 - BRONZE"]], "P5 NORMAL": [["PRIORITY", "P5 - NORMAL"]], "YTD DELAYED QTY": [["GAP_TYPE", "DELAYED DELIVERY"]], "YTD GRC VALUE (DELAYED VENDORS)": [["GAP_TYPE", "DELAYED DELIVERY"]]},
      dims: {"GAP TYPE": "GAP_TYPE", "PRIORITY": "PRIORITY", "VENDOR CATEGORY": "VENDOR_CATEGORY", "STATE": "VND_STATE", "VENDOR": "VENDOR_KEY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/8d19aedd-9e72-40c5-9a0f-a269a2f3a4f1(\/|$)/,
      base: "/masters/view/bm-vendor-grc-gap-atr?sort=RESOLVED_ON&dir=desc", always: [["VENDOR_CATEGORY", "NORMAL"]],
      meas: {"GAPS RECTIFIED": [], "VENDORS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "GAP TYPE": "GAP_TYPE", "VENDOR CATEGORY": "VENDOR_CATEGORY"},
      ftcol: "-" },
    /* TRADING VENDOR GRC NAV END */
    /* VENDOR CAPACITY VS PO (2026-11-18) BEGIN - vendor_capacity_po\publish_pulse.py */
    { rx: /^\/reports\/dynamic\/8c37ce93-9c5b-42d2-a547-cfc6ac4c865a(\/|$)/,
      base: "/masters/view/vendor-capacity-po?sort=PO_MONTH&dir=desc", always: [],
      meas: {"VENDORS": [], "VENDORS WITH PO": [], "CAPACITY (PCS)": [], "PO RAISED QTY (PCS)": [], "CAPACITY UTILISATION %": [], "VENDOR MONTHS": [], "OVER CAPACITY": [["CAP_STATUS", "OVER CAPACITY"]], "OVER CAPACITY VENDORS": [["CAP_STATUS", "OVER CAPACITY"]], "FULLY UTILISED": [["CAP_STATUS", "FULLY UTILISED"]], "UNDER UTILISED": [["CAP_STATUS", "UNDER UTILISED"]], "NO PO RAISED": [["CAP_STATUS", "NO PO RAISED"]], "CAPACITY NOT IN MASTER": [["CAP_STATUS", "CAPACITY NOT IN MASTER"]], "EXCESS QTY (PCS)": [["CAP_STATUS", "OVER CAPACITY"]]},
      dims: {"PO MONTH": "PO_MONTH", "PO YEAR": "PO_YEAR", "STATUS": "CAP_STATUS", "VENDOR TYPE": "VENDOR_TYPE", "STATE": "VND_STATE", "VENDOR STATUS": "VND_STAT", "VENDOR": "VENDOR_KEY"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/814fa6ad-cd83-43d8-864d-cc7167f4d147(\/|$)/,
      base: "/masters/view/vendor-capacity-po-gap?sort=PRIORITY_RANK&dir=asc", always: [],
      meas: {"GAP COUNT": [], "GAP VENDORS": [], "OVER CAPACITY": [["GAP_TYPE", "OVER CAPACITY"]], "CAPACITY NOT IN MASTER": [["GAP_TYPE", "CAPACITY NOT IN MASTER"]], "CURRENT MONTH GAPS": [["IS_CUR_MONTH", "Y"]], "LAST 12 MONTHS GAPS": [["IS_LAST_12M", "Y"]], "EXCESS QTY (PCS)": [["GAP_TYPE", "OVER CAPACITY"]]},
      dims: {"PRIORITY": "PRIORITY", "GAP TYPE": "GAP_TYPE", "PO MONTH": "PO_MONTH", "VENDOR TYPE": "VENDOR_TYPE", "STATE": "VND_STATE", "VENDOR": "VENDOR_KEY"},
      ftcol: "-" },
    /* VENDOR CAPACITY VS PO NAV END */
    /* APPAREL VARIANT GAP (2026-11-18) BEGIN - app_article_archive\publish_variant_gap.py */
    { rx: /^\/reports\/dynamic\/89f7d981-a14e-4a27-a937-d01f399d21e1(\/|$)/,
      base: "/masters/view/mdm-app-var-gap?sort=PRIORITY_RANK&dir=asc", always: [],
      meas: {"GAP COUNT": [], "GAP ARTICLES": [], "GENERIC ARTICLES": [], "STOCK QTY": [], "PO PENDING QTY": [], "WITHOUT SIZE": [["GAP_TYPE", "WITHOUT SIZE"]], "IN-ACTIVE SIZE": [["GAP_TYPE", "IN-ACTIVE SIZE"]], "WRONG SIZE": [["GAP_TYPE", "WRONG SIZE"]], "DESCRIPTION MISSING": [["GAP_TYPE", "DESCRIPTION MISSING"]], "P1 STOCK + PO": [["PRIORITY", "P1 - STOCK + PO"]], "P2 PO ONLY": [["PRIORITY", "P2 - PO ONLY"]], "P3 STOCK ONLY": [["PRIORITY", "P3 - STOCK ONLY"]], "P4 NO STOCK / PO": [["PRIORITY", "P4 - NO STOCK / PO"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "MTD NEW GAPS": [["IS_MTD_FOUND", "Y"]]},
      dims: {"GAP TYPE": "GAP_TYPE", "PRIORITY": "PRIORITY", "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "SAP SIZE": "SAP_SIZE"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/ef744666-3aa6-483e-8cf9-c621f8124473(\/|$)/,
      base: "/masters/view/mdm-app-var-gap-atr?sort=RESOLVED_ON&dir=desc", always: [],
      meas: {"GAPS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "GAP TYPE": "GAP_TYPE", "DIVISION": "DIVISION"},
      ftcol: "-" },
    /* APPAREL VARIANT GAP NAV END */
    /* HH & H PO GAP (2026-11-18) BEGIN - app_article_archive\publish_hh_gap.py */
    { rx: /^\/reports\/dynamic\/633d01e7-64cd-4c2c-b300-848996e0e529(\/|$)/,
      base: "/masters/view/mdm-app-hh-h?sort=SALE_ACH_30D_PCT&dir=desc", always: [],
      meas: {"TOTAL HH & H ARTICLES": [], "GENERIC ARTICLES": [], "STOCK QTY": [], "HH ARTICLES": [["HV_GRADE", "HH"]], "H ARTICLES": [["HV_GRADE", "H"]], "PO RAISED ARTICLES": [["PO_RAISED_FLAG", "Y"]], "PO NOT RAISED ARTICLES": [["PO_RAISED_FLAG", "N"]], "PO NOT RAISED GENERICS": [["PO_RAISED_FLAG", "N"]], "PO NOT RAISED + NO STOCK": [["PO_RAISED_FLAG", "N"], ["STOCK_BAND", "NO STOCK"]], "PO PENDING QTY": [["PO_RAISED_FLAG", "Y"]], "PO QTY LAST 30 DAYS": [["PO_RAISED_FLAG", "Y"]]},
      dims: {"HH / H": "HV_GRADE", "PO STATUS": "PO_RAISE_STATUS", "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "STOCK BAND": "STOCK_BAND", "SEGMENT": "SEGMENT"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/e2892a9e-c09a-4d76-9b20-d6da3ce2c5ad(\/|$)/,
      base: "/masters/view/mdm-app-hh-h-gap-atr?sort=RESOLVED_ON&dir=desc", always: [],
      meas: {"GAPS CLOSED": [], "TD CLOSED": [["IS_TD_RES", "Y"]], "MTD CLOSED": [["IS_MTD_RES", "Y"]], "PO RAISED (ATR)": [["ATR_TYPE", "PO RAISED"]]},
      dims: {"DATE": "RESOLVED_ON", "HH / H": "HV_GRADE_WHEN_FOUND", "DIVISION": "DIVISION", "ATR TYPE": "ATR_TYPE"},
      ftcol: "-" },
    /* HH & H PO GAP NAV END */
    /* ARCHIVE / KILL GAP (2026-11-18) BEGIN - app_article_archive\publish_archive_gap.py */
    { rx: /^\/reports\/dynamic\/a77c27b6-06ff-4478-853b-1ac1e96d18c7(\/|$)/,
      base: "/masters/view/mdm-app-art-archive-gap?sort=PRIORITY_RANK&dir=asc", always: [],
      meas: {"GAP ARTICLES": [], "P1 OLD ARTICLES": [["PRIORITY", "P1 - OLD ARTICLE - NO MOVEMENT 2 YRS"]], "P2 NEW - NEVER USED": [["PRIORITY", "P2 - NEW ARTICLE - NEVER USED"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "MTD NEW GAPS": [["IS_MTD_FOUND", "Y"]]},
      dims: {"PRIORITY": "PRIORITY", "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "SEGMENT": "SEGMENT"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/db821a5f-7ebd-4d47-8077-870d0c5948e4(\/|$)/,
      base: "/masters/view/mdm-app-art-archive-atr?sort=OUT_ON&dir=desc", always: [],
      meas: {"GAPS CLOSED": []},
      dims: {"DATE": "OUT_ON", "DIVISION": "DIVISION"},
      ftcol: "-" },
    /* ARCHIVE / KILL GAP NAV END */
    /* ARTICLE 360 GAP (2026-11-18) BEGIN - art_360_gap\pulse\publish_art360_gap.py */
    { rx: /^\/reports\/dynamic\/1a117a58-c367-40c8-80c0-e6400d36d91a(\/|$)/,
      base: "/masters/view/mdm-art360-gap?sort=PRIORITY_RANK&dir=asc", always: [],
      meas: {"GAP COUNT (ARTICLE X GAP TYPE)": [], "GAP ARTICLES (ARTICLE COUNT)": [], "TOTAL GAP VALUE (RS PER PC)": [], "BGT VS VDR RS 50-100 (ARTICLE COUNT)": [["GAP_TYPE", "1. BGT VS VDR COST"], ["GAP_BAND", "2. RS 50-100"]], "BGT VS VDR ABOVE RS 100 (ARTICLE COUNT)": [["GAP_TYPE", "1. BGT VS VDR COST"], ["GAP_BAND", "1. ABOVE RS 100"]], "ACT VS VDR RS 50-100 (ARTICLE COUNT)": [["GAP_TYPE", "2. ACT VS VDR COST"], ["GAP_BAND", "2. RS 50-100"]], "ACT VS VDR ABOVE RS 100 (ARTICLE COUNT)": [["GAP_TYPE", "2. ACT VS VDR COST"], ["GAP_BAND", "1. ABOVE RS 100"]], "BGT VS VDR GAP (ARTICLE COUNT)": [["GAP_TYPE", "1. BGT VS VDR COST"]], "ACT VS VDR GAP (ARTICLE COUNT)": [["GAP_TYPE", "2. ACT VS VDR COST"]], "VDR COST HIGHER (GAP COUNT)": [["DIRECTION", "1. VDR HIGHER"]], "TD NEW GAPS (GAP COUNT)": [["IS_TD_FOUND", "Y"]], "MTD NEW GAPS (GAP COUNT)": [["IS_MTD_FOUND", "Y"]]},
      dims: {"GAP TYPE": "GAP_TYPE", "GAP BAND": "GAP_BAND", "DIRECTION": "DIRECTION", "PRIORITY": "PRIORITY", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "FG-MAJ": "FG_MAJ", "VENDOR": "VDR_NM", "SEGMENT": "SEGMENT", "CREATION DATE": "CRTN_DT"},
      ftcol: "-" },
    /* ATR DASHBOARD 3be281c1: section 20 since 23-Dec-2026 (this entry ignored the page picks and the ACT-V2 filter) */
    /* ARTICLE 360 GAP NAV END */
    /* FABRIC ARTICLE GAP (2026-11-18) BEGIN - fabric_master\publish_fabric_gap.py */
    { rx: /^\/reports\/dynamic\/34acfe01-dd3e-477a-89e1-1ee22c1de703(\/|$)/,
      base: "/masters/view/mdm-fab-art-gap?sort=PRIORITY_RANK&dir=asc", always: [],
      meas: {"GAP COUNT": [], "GAP ARTICLES (ARTICLE COUNT)": [], "TD CREATED GAP ARTICLES": [["IS_TD", "Y"]], "MTD CREATED GAP ARTICLES": [["IS_MTD", "Y"]], "YTD CREATED GAP ARTICLES": [["IS_YTD", "Y"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "IN-ACTIVE MC": [["GAP_TYPE", "IN-ACTIVE MC"]], "MC NOT IN ZMC MASTER": [["GAP_TYPE", "MC NOT IN ZMC MASTER"]], "SEGMENT MISSING": [["GAP_TYPE", "SEGMENT MISSING"]], "DESCRIPTION MISSING": [["GAP_TYPE", "DESCRIPTION MISSING"]], "VENDOR MISSING": [["GAP_TYPE", "VENDOR MISSING"]], "INVALID GRID VALUE": [["GAP_TYPE", "INVALID GRID VALUE"]]},
      dims: {"GAP TYPE": "GAP_TYPE", "GAP FIELD": "GAP_FIELD", "MAJOR CATEGORY": "MAJOR_CATEGORY", "SEGMENT": "SEGMENT", "SOURCE": "SOURCE", "VENDOR NAME": "VENDOR_NAME"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/c64a8802-64ac-42ca-9b4c-3772cd877fab(\/|$)/,
      base: "/masters/view/mdm-fab-art-gap-atr?sort=RESOLVED_ON&dir=desc", always: [],
      meas: {"GAPS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "GAP TYPE": "GAP_TYPE"},
      ftcol: "-" },
    /* FABRIC ARTICLE GAP NAV END */
    /* VV & V PO GAP (2026-11-18) BEGIN - app_article_archive\publish_vv_gap.py */
    { rx: /^\/reports\/dynamic\/70682685-2a64-4da2-8362-69281f687085(\/|$)/,
      base: "/masters/view/mdm-app-vv-v-gap?sort=PRIORITY_RANK&dir=asc", always: [],
      meas: {"PO RAISED ARTICLES (GAP)": [], "PO NUMBERS": [], "VENDORS": [], "PO RAISED QTY": [], "PO RAISED VALUE": [], "PO PENDING QTY": [["PO_STATUS", "OPEN PO"]], "PO PENDING VALUE": [["PO_STATUS", "OPEN PO"]], "VV PO RAISED ARTICLES": [["HV_GRADE", "VV"]], "V PO RAISED ARTICLES": [["HV_GRADE", "V"]]},
      dims: {"VV / V": "HV_GRADE", "PO STATUS": "PO_STATUS", "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "VENDOR NAME": "VENDOR_NAME"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/3bad660c-54f9-4159-b2ea-e863d1fb0865(\/|$)/,
      base: "/masters/view/mdm-app-vv-v-gap-atr?sort=RESOLVED_ON&dir=desc", always: [],
      meas: {"GAPS CLOSED": [], "TD CLOSED": [["IS_TD_RES", "Y"]], "MTD CLOSED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "VV / V": "HV_GRADE_WHEN_FOUND", "DIVISION": "DIVISION", "ATR TYPE": "ATR_TYPE"},
      ftcol: "-" },
    /* VV & V PO GAP NAV END */
    /* NOMINATED ARTICLE (2026-11-18) BEGIN - nominated_article\publish_pulse.py */
    { rx: /^\/reports\/dynamic\/71433124-4b56-48f2-ab54-adcc99ae5235(\/|$)/,
      base: "/masters/view/mdm-nominated-article?sort=ARTICLE_DATE&dir=desc", always: [],
      meas: {"TOTAL NOMINATED ARTICLES": [], "FABRIC ARTICLES USED": [], "VENDORS": [], "TD CREATED": [["IS_TD", "Y"]], "LD CREATED": [["IS_LD", "Y"]], "MTD CREATED": [["IS_MTD", "Y"]], "YTD CREATED": [["IS_YTD", "Y"]], "FABRIC IN FABRIC MASTER": [["IS_FAB_IN_MASTER", "Y"]], "FABRIC NOT IN FABRIC MASTER": [["IS_FAB_IN_MASTER", "N"]]},
      dims: {"DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "SEGMENT": "SEGMENT_GROUP", "VENDOR NAME": "VENDOR_NAME", "FABRIC MASTER STATUS": "FABRIC_MASTER_STATUS", "MC STATUS": "MC_STATUS", "MONTH": "ART_MONTH", "ARTICLE DATE": "ARTICLE_DATE"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/e49d53d0-82dd-4e1f-8171-34e60d0246b1(\/|$)/,   /* 23-Dec user: gap = NO PO RAISED */
      base: "/masters/view/mdm-nom-art-gap?sort=PRIORITY_RANK&dir=asc", always: [],
      meas: {"NO PO ARTICLES": [], "MENS": [["DIVISION", "MENS"]], "LADIES": [["DIVISION", "LADIES"]], "KIDS": [["DIVISION", "KIDS"]], "TD CREATED": [["IS_TD", "Y"]], "MTD CREATED": [["IS_MTD", "Y"]], "YTD CREATED": [["IS_YTD", "Y"]], "0-7 DAYS": [["AGEING_BUCKET", "0-7 DAYS"]], "8-15 DAYS": [["AGEING_BUCKET", "8-15 DAYS"]], "16-30 DAYS": [["AGEING_BUCKET", "16-30 DAYS"]], "ABOVE 30 DAYS": [["AGEING_BUCKET", "ABOVE 30 DAYS"]]},
      dims: {"GAP TYPE": "GAP_TYPE", "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "VENDOR NAME": "VENDOR_NAME", "FABRIC VDR NAME": "FABRIC_VENDOR_NAME", "AGEING": "AGEING_BUCKET"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/dc041805-f49d-4099-961a-c08394414faa(\/|$)/,
      base: "/masters/view/mdm-nom-art-gap-atr?sort=RESOLVED_ON&dir=desc", always: [],
      meas: {"GAPS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "GAP TYPE": "GAP_TYPE"},
      ftcol: "-" },
    /* NOMINATED ARTICLE NAV END */
    /* VENDOR TYPE ONE LINERS + VENDOR GAP / CORRECTION DASHBOARDS (2026-11-18, user) -> type masters, bm-vendor-gap, bm-vendor-gap-atr; COMPANY one liner -> bm-vendor (status / type / state only). Source: C:\Users\anand.singh\vendor_type_master\patch_ovr.py */
    { rx: /^\/reports\/dynamic\/747c83e8-f962-4ebe-ba5f-06d501e9df5c(\/|$)/,
      base: "/masters/view/bm-vendor-trading?sort=VND_CR_DT&dir=desc", always: [],
      meas: {"TOTAL VENDORS": [], "ACTIVE VENDORS": [["VND_STAT", "ACT"]], "IN-ACTIVE VENDORS": [["VND_STAT", "IN-ACT"]], "TD CREATED": [["IS_TD", "Y"]], "LD CREATED": [["IS_LD", "Y"]], "MTD CREATED": [["IS_MTD", "Y"]], "YTD CREATED": [["IS_YTD", "Y"]], "DATA COMPLETE": [["DATA_STATUS", "COMPLETE"]], "DATA INCOMPLETE": [["DATA_STATUS", "INCOMPLETE"]], "GST MISSING": [["NO_GST", "Y"]], "PAN MISSING": [["NO_PAN", "Y"]], "ACCOUNT NO MISSING": [["NO_BANK", "Y"]], "ADDRESS MISSING": [["NO_ADDRESS", "Y"]], "CONTACT MISSING": [["NO_MOBILE", "Y"]], "EMAIL MISSING": [["NO_EMAIL", "Y"]], "PAYMENT TERM MISSING": [["NO_PAYTERM", "Y"]], "MERGED VENDORS": [["MERGE_STATUS", "MERGED"]]},
      dims: {"VENDOR STATUS": "VND_STAT", "STATE": "VND_STATE", "CITY": "VND_CITY", "CREDIT TERM": "CREDIT_TERM_BUCKET", "DATA STATUS": "DATA_STATUS", "MERGE STATUS": "MERGE_STATUS", "TRANSACTION STATUS": "TXN_STATUS", "YEAR": "CR_YEAR", "MONTH": "CR_MONTH", "WEEK": "CR_WEEK", "CREATED DATE": "VND_CR_DT"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/4f3621e2-cfef-4d0d-b0df-b7bea11d73cf(\/|$)/,
      base: "/masters/view/bm-vendor-non-trading?sort=VND_CR_DT&dir=desc", always: [],
      meas: {"TOTAL VENDORS": [], "ACTIVE VENDORS": [["VND_STAT", "ACT"]], "IN-ACTIVE VENDORS": [["VND_STAT", "IN-ACT"]], "TD CREATED": [["IS_TD", "Y"]], "LD CREATED": [["IS_LD", "Y"]], "MTD CREATED": [["IS_MTD", "Y"]], "YTD CREATED": [["IS_YTD", "Y"]], "DATA COMPLETE": [["DATA_STATUS", "COMPLETE"]], "DATA INCOMPLETE": [["DATA_STATUS", "INCOMPLETE"]], "GST MISSING": [["NO_GST", "Y"]], "PAN MISSING": [["NO_PAN", "Y"]], "ACCOUNT NO MISSING": [["NO_BANK", "Y"]], "ADDRESS MISSING": [["NO_ADDRESS", "Y"]], "CONTACT MISSING": [["NO_MOBILE", "Y"]], "EMAIL MISSING": [["NO_EMAIL", "Y"]], "PAYMENT TERM MISSING": [["NO_PAYTERM", "Y"]], "MERGED VENDORS": [["MERGE_STATUS", "MERGED"]]},
      dims: {"VENDOR STATUS": "VND_STAT", "STATE": "VND_STATE", "CITY": "VND_CITY", "CREDIT TERM": "CREDIT_TERM_BUCKET", "DATA STATUS": "DATA_STATUS", "MERGE STATUS": "MERGE_STATUS", "TRANSACTION STATUS": "TXN_STATUS", "YEAR": "CR_YEAR", "MONTH": "CR_MONTH", "WEEK": "CR_WEEK", "CREATED DATE": "VND_CR_DT"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/0958cf81-1b6a-4444-95ef-7c6980f8c689(\/|$)/,
      base: "/masters/view/bm-vendor-service?sort=VND_CR_DT&dir=desc", always: [],
      meas: {"TOTAL VENDORS": [], "ACTIVE VENDORS": [["VND_STAT", "ACT"]], "IN-ACTIVE VENDORS": [["VND_STAT", "IN-ACT"]], "TD CREATED": [["IS_TD", "Y"]], "LD CREATED": [["IS_LD", "Y"]], "MTD CREATED": [["IS_MTD", "Y"]], "YTD CREATED": [["IS_YTD", "Y"]], "DATA COMPLETE": [["DATA_STATUS", "COMPLETE"]], "DATA INCOMPLETE": [["DATA_STATUS", "INCOMPLETE"]], "GST MISSING": [["NO_GST", "Y"]], "PAN MISSING": [["NO_PAN", "Y"]], "ACCOUNT NO MISSING": [["NO_BANK", "Y"]], "ADDRESS MISSING": [["NO_ADDRESS", "Y"]], "CONTACT MISSING": [["NO_MOBILE", "Y"]], "EMAIL MISSING": [["NO_EMAIL", "Y"]], "PAYMENT TERM MISSING": [["NO_PAYTERM", "Y"]], "MERGED VENDORS": [["MERGE_STATUS", "MERGED"]]},
      dims: {"VENDOR STATUS": "VND_STAT", "STATE": "VND_STATE", "CITY": "VND_CITY", "CREDIT TERM": "CREDIT_TERM_BUCKET", "DATA STATUS": "DATA_STATUS", "MERGE STATUS": "MERGE_STATUS", "TRANSACTION STATUS": "TXN_STATUS", "YEAR": "CR_YEAR", "MONTH": "CR_MONTH", "WEEK": "CR_WEEK", "CREATED DATE": "VND_CR_DT"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/792a6af5-e67b-4def-a3d2-51c0b3b091cb(\/|$)/,
      base: "/masters/view/bm-vendor-fabric?sort=VND_CR_DT&dir=desc", always: [],
      meas: {"TOTAL VENDORS": [], "ACTIVE VENDORS": [["VND_STAT", "ACT"]], "IN-ACTIVE VENDORS": [["VND_STAT", "IN-ACT"]], "TD CREATED": [["IS_TD", "Y"]], "LD CREATED": [["IS_LD", "Y"]], "MTD CREATED": [["IS_MTD", "Y"]], "YTD CREATED": [["IS_YTD", "Y"]], "DATA COMPLETE": [["DATA_STATUS", "COMPLETE"]], "DATA INCOMPLETE": [["DATA_STATUS", "INCOMPLETE"]], "GST MISSING": [["NO_GST", "Y"]], "PAN MISSING": [["NO_PAN", "Y"]], "ACCOUNT NO MISSING": [["NO_BANK", "Y"]], "ADDRESS MISSING": [["NO_ADDRESS", "Y"]], "CONTACT MISSING": [["NO_MOBILE", "Y"]], "EMAIL MISSING": [["NO_EMAIL", "Y"]], "PAYMENT TERM MISSING": [["NO_PAYTERM", "Y"]], "MERGED VENDORS": [["MERGE_STATUS", "MERGED"]]},
      dims: {"VENDOR STATUS": "VND_STAT", "STATE": "VND_STATE", "CITY": "VND_CITY", "CREDIT TERM": "CREDIT_TERM_BUCKET", "DATA STATUS": "DATA_STATUS", "MERGE STATUS": "MERGE_STATUS", "TRANSACTION STATUS": "TXN_STATUS", "YEAR": "CR_YEAR", "MONTH": "CR_MONTH", "WEEK": "CR_WEEK", "CREATED DATE": "VND_CR_DT"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/00234132-75ab-444c-8f7e-99d5d8122f58(\/|$)/,
      base: "/masters/view/bm-vendor-job-worker?sort=VND_CR_DT&dir=desc", always: [],
      meas: {"TOTAL VENDORS": [], "ACTIVE VENDORS": [["VND_STAT", "ACT"]], "IN-ACTIVE VENDORS": [["VND_STAT", "IN-ACT"]], "TD CREATED": [["IS_TD", "Y"]], "LD CREATED": [["IS_LD", "Y"]], "MTD CREATED": [["IS_MTD", "Y"]], "YTD CREATED": [["IS_YTD", "Y"]], "DATA COMPLETE": [["DATA_STATUS", "COMPLETE"]], "DATA INCOMPLETE": [["DATA_STATUS", "INCOMPLETE"]], "GST MISSING": [["NO_GST", "Y"]], "PAN MISSING": [["NO_PAN", "Y"]], "ACCOUNT NO MISSING": [["NO_BANK", "Y"]], "ADDRESS MISSING": [["NO_ADDRESS", "Y"]], "CONTACT MISSING": [["NO_MOBILE", "Y"]], "EMAIL MISSING": [["NO_EMAIL", "Y"]], "PAYMENT TERM MISSING": [["NO_PAYTERM", "Y"]], "MERGED VENDORS": [["MERGE_STATUS", "MERGED"]]},
      dims: {"VENDOR STATUS": "VND_STAT", "STATE": "VND_STATE", "CITY": "VND_CITY", "CREDIT TERM": "CREDIT_TERM_BUCKET", "DATA STATUS": "DATA_STATUS", "MERGE STATUS": "MERGE_STATUS", "TRANSACTION STATUS": "TXN_STATUS", "YEAR": "CR_YEAR", "MONTH": "CR_MONTH", "WEEK": "CR_WEEK", "CREATED DATE": "VND_CR_DT"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/38423195-4343-4927-95bd-35c08f5421fd(\/|$)/,   /* COMPANY VENDOR ONE LINER + VENDOR CATEGORY (2026-11-18, publish_company_cat.py) */
      base: "/masters/view/bm-vendor?sort=VND_CD&dir=asc", always: [],
      meas: {"TOTAL VENDORS": [], "ACTIVE VENDORS": [["VND_STAT", "ACT"]], "IN-ACTIVE VENDORS": [["VND_STAT", "IN-ACT"]], "TD CREATED": [["IS_TD", "Y"]], "LD CREATED": [["IS_LD", "Y"]], "MTD CREATED": [["IS_MTD", "Y"]], "YTD CREATED": [["IS_YTD", "Y"]], "DATA COMPLETE": [["DATA_STATUS", "COMPLETE"]], "DATA INCOMPLETE": [["DATA_STATUS", "INCOMPLETE"]], "GST MISSING": [["NO_GST", "Y"]], "PAN MISSING": [["NO_PAN", "Y"]], "ACCOUNT NO MISSING": [["NO_BANK", "Y"]], "ADDRESS MISSING": [["NO_ADDRESS", "Y"]], "CONTACT MISSING": [["NO_MOBILE", "Y"]], "EMAIL MISSING": [["NO_EMAIL", "Y"]], "PAYMENT TERM MISSING": [["NO_PAYTERM", "Y"]], "MERGED VENDORS": [["MERGE_STATUS", "MERGED"]], "DIAMOND": [["VENDOR_CATEGORY", "DIAMOND"]], "GOLD": [["VENDOR_CATEGORY", "GOLD"]], "SILVER": [["VENDOR_CATEGORY", "SILVER"]], "BRONZE": [["VENDOR_CATEGORY", "BRONZE"]], "NORMAL": [["VENDOR_CATEGORY", "NORMAL"]], "NO GRC (365 DAYS)": [["VENDOR_CATEGORY", "NO GRC (365 DAYS)"]], "DELAYED VENDORS (<90%)": [["IS_DELAYED", "Y"]], "YTD GRC QTY": [["IS_YTD_GRC", "Y"]], "YTD GRC VALUE": [["IS_YTD_GRC", "Y"]], "DELIVERY COMPL %": [["IS_YTD_GRC", "Y"]], "YTD DELAYED QTY": [["IS_DELAYED", "Y"]]},
      dims: {"VENDOR TYPE": "VENDOR_TYPE", "VENDOR STATUS": "VND_STAT", "STATE": "VND_STATE", "CITY": "VND_CITY", "VENDOR CATEGORY": "VENDOR_CATEGORY", "CREDIT TERM": "CREDIT_TERM_BUCKET", "DATA STATUS": "DATA_STATUS", "MERGE STATUS": "MERGE_STATUS", "TRANSACTION STATUS": "TXN_STATUS", "YEAR": "CR_YEAR", "MONTH": "CR_MONTH", "WEEK": "CR_WEEK"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/b2704311-b1dd-4e2b-b6c3-ef6b6dadc88d(\/|$)/,
      base: "/masters/view/bm-vendor-gap?sort=PRIORITY_RANK&dir=asc", always: [],
      meas: {"GAP COUNT": [], "GAP VENDORS": [], "P1 VENDORS": [["PRIORITY", "P1 - TXN IN LAST 90 DAYS"]], "P2 VENDORS": [["PRIORITY", "P2 - TXN IN 2 YEARS"]], "P3 VENDORS": [["PRIORITY", "P3 - NO TXN IN 2 YEARS"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "NO TRANSACTION 2 YEARS": [["GAP_TYPE", "NO TRANSACTION 2 YEARS"]], "GST MISSING": [["GAP_TYPE", "GST MISSING"]], "PAN MISSING": [["GAP_TYPE", "PAN MISSING"]], "ACCOUNT NO MISSING": [["GAP_TYPE", "ACCOUNT NO MISSING"]], "ADDRESS MISSING": [["GAP_TYPE", "ADDRESS MISSING"]], "CONTACT MISSING": [["GAP_TYPE", "CONTACT MISSING"]], "EMAIL MISSING": [["GAP_TYPE", "EMAIL MISSING"]], "PAYMENT TERM MISSING": [["GAP_TYPE", "PAYMENT TERM MISSING"]]},
      dims: {"VENDOR TYPE": "VENDOR_TYPE", "GAP TYPE": "GAP_TYPE", "PRIORITY": "PRIORITY", "STATE": "VND_STATE", "TRANSACTION STATUS": "TXN_STATUS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/5b7f7e30-5899-4c34-95ea-5c58fba61e3b(\/|$)/,
      base: "/masters/view/bm-vendor-gap-atr?sort=RESOLVED_ON&dir=desc", always: [],
      meas: {"GAPS RECTIFIED": [], "VENDORS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "VENDOR TYPE": "VENDOR_TYPE", "GAP TYPE": "GAP_TYPE"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/b4b870ed-8270-41d5-99dc-b02580a6612d(\/|$)/,
      base: "/masters/view/bm-vendor-gap?sort=PRIORITY_RANK&dir=asc", always: [["VENDOR_TYPE", "TRADING"]],
      meas: {"GAP COUNT": [], "GAP VENDORS": [], "P1 VENDORS": [["PRIORITY", "P1 - TXN IN LAST 90 DAYS"]], "P2 VENDORS": [["PRIORITY", "P2 - TXN IN 2 YEARS"]], "P3 VENDORS": [["PRIORITY", "P3 - NO TXN IN 2 YEARS"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "NO TRANSACTION 2 YEARS": [["GAP_TYPE", "NO TRANSACTION 2 YEARS"]], "GST MISSING": [["GAP_TYPE", "GST MISSING"]], "PAN MISSING": [["GAP_TYPE", "PAN MISSING"]], "ACCOUNT NO MISSING": [["GAP_TYPE", "ACCOUNT NO MISSING"]], "ADDRESS MISSING": [["GAP_TYPE", "ADDRESS MISSING"]], "CONTACT MISSING": [["GAP_TYPE", "CONTACT MISSING"]], "EMAIL MISSING": [["GAP_TYPE", "EMAIL MISSING"]], "PAYMENT TERM MISSING": [["GAP_TYPE", "PAYMENT TERM MISSING"]]},
      dims: {"VENDOR TYPE": "VENDOR_TYPE", "GAP TYPE": "GAP_TYPE", "PRIORITY": "PRIORITY", "STATE": "VND_STATE", "TRANSACTION STATUS": "TXN_STATUS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/eaa1b90a-9cad-41c0-b58a-ea1c57de4fdb(\/|$)/,
      base: "/masters/view/bm-vendor-gap-atr?sort=RESOLVED_ON&dir=desc", always: [["VENDOR_TYPE", "TRADING"]],
      meas: {"GAPS RECTIFIED": [], "VENDORS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "VENDOR TYPE": "VENDOR_TYPE", "GAP TYPE": "GAP_TYPE"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/02819cbc-c130-46db-a789-528f10f3bb25(\/|$)/,
      base: "/masters/view/bm-vendor-gap?sort=PRIORITY_RANK&dir=asc", always: [["VENDOR_TYPE", "NON TRADING"]],
      meas: {"GAP COUNT": [], "GAP VENDORS": [], "P1 VENDORS": [["PRIORITY", "P1 - TXN IN LAST 90 DAYS"]], "P2 VENDORS": [["PRIORITY", "P2 - TXN IN 2 YEARS"]], "P3 VENDORS": [["PRIORITY", "P3 - NO TXN IN 2 YEARS"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "NO TRANSACTION 2 YEARS": [["GAP_TYPE", "NO TRANSACTION 2 YEARS"]], "GST MISSING": [["GAP_TYPE", "GST MISSING"]], "PAN MISSING": [["GAP_TYPE", "PAN MISSING"]], "ACCOUNT NO MISSING": [["GAP_TYPE", "ACCOUNT NO MISSING"]], "ADDRESS MISSING": [["GAP_TYPE", "ADDRESS MISSING"]], "CONTACT MISSING": [["GAP_TYPE", "CONTACT MISSING"]], "EMAIL MISSING": [["GAP_TYPE", "EMAIL MISSING"]], "PAYMENT TERM MISSING": [["GAP_TYPE", "PAYMENT TERM MISSING"]]},
      dims: {"VENDOR TYPE": "VENDOR_TYPE", "GAP TYPE": "GAP_TYPE", "PRIORITY": "PRIORITY", "STATE": "VND_STATE", "TRANSACTION STATUS": "TXN_STATUS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/45018f26-ec73-46dc-938c-a3a11a0603ca(\/|$)/,
      base: "/masters/view/bm-vendor-gap-atr?sort=RESOLVED_ON&dir=desc", always: [["VENDOR_TYPE", "NON TRADING"]],
      meas: {"GAPS RECTIFIED": [], "VENDORS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "VENDOR TYPE": "VENDOR_TYPE", "GAP TYPE": "GAP_TYPE"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/71d4ccfc-9398-42de-b71f-c76855e3c9fd(\/|$)/,
      base: "/masters/view/bm-vendor-gap?sort=PRIORITY_RANK&dir=asc", always: [["VENDOR_TYPE", "SERVICE"]],
      meas: {"GAP COUNT": [], "GAP VENDORS": [], "P1 VENDORS": [["PRIORITY", "P1 - TXN IN LAST 90 DAYS"]], "P2 VENDORS": [["PRIORITY", "P2 - TXN IN 2 YEARS"]], "P3 VENDORS": [["PRIORITY", "P3 - NO TXN IN 2 YEARS"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "NO TRANSACTION 2 YEARS": [["GAP_TYPE", "NO TRANSACTION 2 YEARS"]], "GST MISSING": [["GAP_TYPE", "GST MISSING"]], "PAN MISSING": [["GAP_TYPE", "PAN MISSING"]], "ACCOUNT NO MISSING": [["GAP_TYPE", "ACCOUNT NO MISSING"]], "ADDRESS MISSING": [["GAP_TYPE", "ADDRESS MISSING"]], "CONTACT MISSING": [["GAP_TYPE", "CONTACT MISSING"]], "EMAIL MISSING": [["GAP_TYPE", "EMAIL MISSING"]], "PAYMENT TERM MISSING": [["GAP_TYPE", "PAYMENT TERM MISSING"]]},
      dims: {"VENDOR TYPE": "VENDOR_TYPE", "GAP TYPE": "GAP_TYPE", "PRIORITY": "PRIORITY", "STATE": "VND_STATE", "TRANSACTION STATUS": "TXN_STATUS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/c6355568-00bd-4e07-bcd3-0fb4d5c0299d(\/|$)/,
      base: "/masters/view/bm-vendor-gap-atr?sort=RESOLVED_ON&dir=desc", always: [["VENDOR_TYPE", "SERVICE"]],
      meas: {"GAPS RECTIFIED": [], "VENDORS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "VENDOR TYPE": "VENDOR_TYPE", "GAP TYPE": "GAP_TYPE"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/9a49e750-d0b9-4037-82ad-aedd6e7f9603(\/|$)/,
      base: "/masters/view/bm-vendor-gap?sort=PRIORITY_RANK&dir=asc", always: [["VENDOR_TYPE", "FABRIC"]],
      meas: {"GAP COUNT": [], "GAP VENDORS": [], "P1 VENDORS": [["PRIORITY", "P1 - TXN IN LAST 90 DAYS"]], "P2 VENDORS": [["PRIORITY", "P2 - TXN IN 2 YEARS"]], "P3 VENDORS": [["PRIORITY", "P3 - NO TXN IN 2 YEARS"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "NO TRANSACTION 2 YEARS": [["GAP_TYPE", "NO TRANSACTION 2 YEARS"]], "GST MISSING": [["GAP_TYPE", "GST MISSING"]], "PAN MISSING": [["GAP_TYPE", "PAN MISSING"]], "ACCOUNT NO MISSING": [["GAP_TYPE", "ACCOUNT NO MISSING"]], "ADDRESS MISSING": [["GAP_TYPE", "ADDRESS MISSING"]], "CONTACT MISSING": [["GAP_TYPE", "CONTACT MISSING"]], "EMAIL MISSING": [["GAP_TYPE", "EMAIL MISSING"]], "PAYMENT TERM MISSING": [["GAP_TYPE", "PAYMENT TERM MISSING"]]},
      dims: {"VENDOR TYPE": "VENDOR_TYPE", "GAP TYPE": "GAP_TYPE", "PRIORITY": "PRIORITY", "STATE": "VND_STATE", "TRANSACTION STATUS": "TXN_STATUS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/e74533c1-d3f3-4f73-b43b-452d8930d817(\/|$)/,
      base: "/masters/view/bm-vendor-gap-atr?sort=RESOLVED_ON&dir=desc", always: [["VENDOR_TYPE", "FABRIC"]],
      meas: {"GAPS RECTIFIED": [], "VENDORS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "VENDOR TYPE": "VENDOR_TYPE", "GAP TYPE": "GAP_TYPE"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/893c5623-ca81-46ca-906a-270b0985b9d9(\/|$)/,
      base: "/masters/view/bm-vendor-gap?sort=PRIORITY_RANK&dir=asc", always: [["VENDOR_TYPE", "JOB WORKER"]],
      meas: {"GAP COUNT": [], "GAP VENDORS": [], "P1 VENDORS": [["PRIORITY", "P1 - TXN IN LAST 90 DAYS"]], "P2 VENDORS": [["PRIORITY", "P2 - TXN IN 2 YEARS"]], "P3 VENDORS": [["PRIORITY", "P3 - NO TXN IN 2 YEARS"]], "TD NEW GAPS": [["IS_TD_FOUND", "Y"]], "NO TRANSACTION 2 YEARS": [["GAP_TYPE", "NO TRANSACTION 2 YEARS"]], "GST MISSING": [["GAP_TYPE", "GST MISSING"]], "PAN MISSING": [["GAP_TYPE", "PAN MISSING"]], "ACCOUNT NO MISSING": [["GAP_TYPE", "ACCOUNT NO MISSING"]], "ADDRESS MISSING": [["GAP_TYPE", "ADDRESS MISSING"]], "CONTACT MISSING": [["GAP_TYPE", "CONTACT MISSING"]], "EMAIL MISSING": [["GAP_TYPE", "EMAIL MISSING"]], "PAYMENT TERM MISSING": [["GAP_TYPE", "PAYMENT TERM MISSING"]]},
      dims: {"VENDOR TYPE": "VENDOR_TYPE", "GAP TYPE": "GAP_TYPE", "PRIORITY": "PRIORITY", "STATE": "VND_STATE", "TRANSACTION STATUS": "TXN_STATUS"},
      ftcol: "-" },
    { rx: /^\/reports\/dynamic\/f3fb1c22-9200-4c21-80b2-d581a6c0b978(\/|$)/,
      base: "/masters/view/bm-vendor-gap-atr?sort=RESOLVED_ON&dir=desc", always: [["VENDOR_TYPE", "JOB WORKER"]],
      meas: {"GAPS RECTIFIED": [], "VENDORS RECTIFIED": [], "TD RECTIFIED": [["IS_TD_RES", "Y"]], "MTD RECTIFIED": [["IS_MTD_RES", "Y"]]},
      dims: {"DATE": "RESOLVED_ON", "VENDOR TYPE": "VENDOR_TYPE", "GAP TYPE": "GAP_TYPE"},
      ftcol: "-" },
    /* MJ MRP SEGMENT ONE LINER (2026-11-18) -> bm-mj-range-seg (SAP ZMM_MJSEG_MASTER). Source: C:\Users\anand.singh\mj_mrp_segment\patch_ovr.py */
    { rx: /^\/reports\/dynamic\/191aca30-5f8a-4840-93da-ec9d3a0c6718(\/|$)/,
      base: "/masters/view/bm-mj-range-seg?sort=SORT_KEY&dir=asc", always: [],
      meas: {"TOTAL MJ": [], "MJ X MRP": [], "ACTIVE MJ": [["MAJ_CAT_STATUS", "ACT"]], "IN-ACTIVE MJ": [["MAJ_CAT_STATUS", "IN"]], "T-ACT MJ": [["MAJ_CAT_STATUS", "T-ACT"]], "ACTIVE MRP": [["MRP_STATUS", "ACT"]], "MIX MRP": [["MRP_STATUS", "MIX"]], "E - ECONOMIC": [["PBC", "E"]], "V - VALUE": [["PBC", "V"]], "P - PREMIUM": [["PBC", "P"]], "SP - SUPER PREMIUM": [["PBC", "SP"]]},
      dims: {"SEGMENT": "SEGMENT", "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "MJ STATUS": "MAJ_CAT_STATUS", "SEASON": "SEASON", "MRP STATUS": "MRP_STATUS", "MRP BAND": "MRP_BAND"},
      ftcol: "-" },
    /* PRODUCT MASTER ONE LINER (2026-11-18) -> bm-product (SAP ZMC_MASTER). Source: C:\Users\anand.singh\product_master_one_liner\patch_ovr.py */
    { rx: /^\/reports\/dynamic\/52d04beb-f51f-4fca-a227-9e2892448186(\/|$)/,
      base: "/masters/view/bm-product?sort=MC_CD&dir=asc", always: [],
      meas: {"SEGMENTS": [], "DIVISIONS": [], "SUB DIVISIONS": [], "MAJOR CATEGORIES": [], "SUB CATEGORIES": [], "TOTAL MC": [], "ACTIVE MJ": [["MAJ_CAT_ST", "ACT"]], "IN-ACTIVE MJ": [["MAJ_CAT_ST", "IN"]], "ACTIVE MC": [["MAJ_CAT_ST", "ACT"]], "IN-ACTIVE MC": [["MAJ_CAT_ST", "IN"]]},
      dims: {"SEGMENT": "SEG", "DIVISION": "DIV", "SUB DIVISION": "SUB_DIV", "MAJOR CATEGORY": "MAJ_CAT_NM", "SEASON": "SSN", "MJ STATUS": "MAJ_CAT_ST"},
      ftcol: "-" },
    /* APPAREL ARTICLE ARCHIVE / KILL ONE LINER (2026-11-18) -> mdm-app-art-archive (candidates) */
    { rx: /^\/reports\/dynamic\/9e5dce37-e925-46e4-985e-754b3a96e4a3(\/|$)/,
      base: "/masters/view/mdm-app-art-archive?sort=DAYS_SINCE_MOVEMENT&dir=desc", always: [],
      meas: { "ARCHIVE / KILL ARTICLES": [], "OLD - NO MOVEMENT 2 YRS": [["CANDIDATE_TYPE", "OLD ARTICLE - NO MOVEMENT 2 YRS"]],
        "NEW - NEVER USED": [["CANDIDATE_TYPE", "NEW ARTICLE - NEVER USED"]], "NEVER MOVED": [["LAST_MOVEMENT_BUCKET", "NEVER MOVED (SINCE DEC-2021)"]],
        "TD NEW FLAGGED": [["IS_TD", "Y"]], "MTD NEW FLAGGED": [["IS_MTD", "Y"]] },
      dims: { "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "MJ STATUS": "MJ_STATUS",
        "SEGMENT": "SEGMENT_GROUP", "ARTICLE YEAR": "ARTICLE_YEAR", "CANDIDATE TYPE": "CANDIDATE_TYPE", "LAST MOVEMENT BUCKET": "LAST_MOVEMENT_BUCKET",
        "FLAGGED DATE": "FIRST_FLAGGED_ON" },
      ftcol: "-" },
    /* HH & H ARTICLE ONE LINER (2026-11-18) -> mdm-app-hh-h (latest day) */
    { rx: /^\/reports\/dynamic\/af2e629b-75e9-4445-a1bb-ebdfa0b15893(\/|$)/,
      base: "/masters/view/mdm-app-hh-h?sort=SALE_ACH_30D_PCT&dir=desc", always: [],
      meas: { "HH ARTICLES": [["HV_GRADE", "HH"]], "H ARTICLES": [["HV_GRADE", "H"]], "HH + H ARTICLES": [],
        "HH GEN ARTICLES": [["HV_GRADE", "HH"]], "H GEN ARTICLES": [["HV_GRADE", "H"]],
        "NEW HH": [["HV_GRADE", "HH"], ["IS_NEW_IN_GRADE", "Y"]], "NEW H": [["HV_GRADE", "H"], ["IS_NEW_IN_GRADE", "Y"]],
        "HH/H WITH NO STOCK": [["STOCK_BAND", "NO STOCK"]] },
      dims: { "HV GRADE": "HV_GRADE", "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY",
        "SEGMENT": "SEGMENT", "VENDOR NAME": "VENDOR_NAME", "FASHION TYPE": "FASHION_TYPE", "STOCK BAND": "STOCK_BAND", "PO STATUS": "PO_STATUS" },
      ftcol: "-" },
    /* VV & V ARTICLE ONE LINER (2026-11-18) -> mdm-app-vv-v (latest day) */
    { rx: /^\/reports\/dynamic\/292fb481-52a5-4b47-a47c-4f1e4bb75588(\/|$)/,
      base: "/masters/view/mdm-app-vv-v?sort=SALE_ACH_30D_PCT&dir=asc", always: [],
      meas: { "VV ARTICLES": [["HV_GRADE", "VV"]], "V ARTICLES": [["HV_GRADE", "V"]], "VV + V ARTICLES": [],
        "VV GEN ARTICLES": [["HV_GRADE", "VV"]], "V GEN ARTICLES": [["HV_GRADE", "V"]],
        "NEW VV": [["HV_GRADE", "VV"], ["IS_NEW_IN_GRADE", "Y"]], "NEW V": [["HV_GRADE", "V"], ["IS_NEW_IN_GRADE", "Y"]],
        "VV/V WITH NO STOCK": [["STOCK_BAND", "NO STOCK"]] },
      dims: { "HV GRADE": "HV_GRADE", "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY",
        "SEGMENT": "SEGMENT", "VENDOR NAME": "VENDOR_NAME", "FASHION TYPE": "FASHION_TYPE", "STOCK BAND": "STOCK_BAND", "PO STATUS": "PO_STATUS" },
      ftcol: "-" },
    /* GENERIC COLOR ARTICLE ONE LINER (2026-11-18) -> mdm-app-gencolor-master */
    { rx: /^\/reports\/dynamic\/7a9d61f5-e714-4d99-bff5-0f3d60409539(\/|$)/,
      base: "/masters/view/mdm-app-gencolor-master?sort=ARTICLE_DATE&dir=desc", always: [],
      meas: { "GEN COLOR ARTICLES": [], "TD CREATED": [["IS_TD", "Y"]], "LD CREATED": [["IS_LD", "Y"]], "MTD CREATED": [["IS_MTD", "Y"]],
        "YTD CREATED": [["IS_YTD", "Y"]], "GEN COLORS IN STOCK": [["STOCK_STATUS", "IN STOCK"]] },
      dims: { "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "MJ STATUS": "MJ_STATUS",
        "SEGMENT": "SEGMENT_GROUP", "COLOR": "COLOR_DESCRIPTION", "STOCK STATUS": "STOCK_STATUS", "BEST MRDC GRADE": "BEST_MRDC_GRADE",
        "MONTH": "ART_MONTH", "ARTICLE DATE": "ARTICLE_DATE" },
      ftcol: "-" },
    /* BIG SIZE 1_LINER -> mdm-big-size, BIG SIZE GAP 1_LINER -> mdm-big-size-gap (2026-12-30) */
    { rx: /^\/reports\/dynamic\/efe16fa5-db00-4cba-bd90-ddd4fc67f64e(\/|$)/, base: "/masters/view/mdm-big-size?sort=ARTICLE_DATE&dir=desc", always: [],
      meas: { "BIG SIZE ARTICLES": [], "CREATED OK": [["STATUS", "OK"]], "GAP": [["STATUS", "GAP"]] },
      dims: { "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "SIZE": "SIZE", "VENDOR NAME": "VENDOR_NAME", "ARTICLE DATE": "ARTICLE_DATE" }, dcol: "ARTICLE_DATE", ftcol: "-" },
    { rx: /^\/reports\/dynamic\/fef56903-253d-40b7-93e6-b7e86e0b2ccc(\/|$)/, base: "/masters/view/mdm-big-size-gap?sort=ARTICLE_DATE&dir=desc", always: [["STATUS", "GAP"]],
      meas: { "GAP": [] },
      dims: { "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "SIZE": "SIZE", "VENDOR NAME": "VENDOR_NAME", "ARTICLE DATE": "ARTICLE_DATE" }, dcol: "ARTICLE_DATE", ftcol: "-" },
    /* BIG SIZE ATR 1_LINER -> mdm-big-size-atr (2026-12-31) */
    { rx: /^\/reports\/dynamic\/f05b9e61-4bd4-491d-80da-feaa5a2e4a26(\/|$)/, base: "/masters/view/mdm-big-size-atr?sort=ARTICLE_DATE&dir=desc", always: [],
      meas: { "TTL GAP": [], "OPEN": [["GAP_STATUS", "OPEN"]], "CLOSED": [["GAP_STATUS", "CLOSED"]] },
      dims: { "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "SIZE": "SIZE", "VENDOR NAME": "VENDOR_NAME", "ARTICLE DATE": "ARTICLE_DATE" }, dcol: "ARTICLE_DATE", ftcol: "-" },
    /* VARIANT ARTICLE ONE LINER (SIZE WISE) (2026-11-18) -> mdm-app-variant-master */
    { rx: /^\/reports\/dynamic\/922d9301-3f09-4f65-9aeb-df7069f21f6f(\/|$)/,
      base: "/masters/view/mdm-app-variant-master?sort=ARTICLE_DATE&dir=desc", always: [],
      meas: { "VARIANT ARTICLES": [], "TD CREATED": [["IS_TD", "Y"]], "MTD CREATED": [["IS_MTD", "Y"]], "YTD CREATED": [["IS_YTD", "Y"]],
        "VARIANTS IN STOCK": [["STOCK_STATUS", "IN STOCK"]] },
      dims: { "SIZE": "SIZE", "SIZE ORDER": "SIZE_ORDER", "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "MAJOR CATEGORY": "MAJOR_CATEGORY", "MJ STATUS": "MJ_STATUS",
        "SEGMENT": "SEGMENT_GROUP", "COLOR": "COLOR_DESCRIPTION", "STOCK STATUS": "STOCK_STATUS", "MRDC GRADE": "MRDC_GRADE", "MONTH": "ART_MONTH" },
      ftcol: "-" },
    /* APPAREL ARTICLE GAP DASHBOARD (2026-11-16) -> mdm-app-art-gap (open gaps) */
    { rx: /^\/reports\/dynamic\/2d1e6b67-365e-4f1b-9c16-262ed8ff6c91(\/|$)/,
      base: "/masters/view/mdm-app-art-gap?sort=PRIORITY_RANK&dir=asc", always: [],
      meas: { "GAP ARTICLES": [], "GAP COUNT": [], "P1 ARTICLES": [["PRIORITY", "P1 - STOCK + PO PENDING"]], "P2 ARTICLES": [["PRIORITY", "P2 - PO PENDING"]],
        "P3 ARTICLES": [["PRIORITY", "P3 - STOCK"]], "P4 ARTICLES": [["PRIORITY", "P4 - NO STOCK NO PO"]], "IN-ACTIVE MJ ARTICLES": [["MJ_STATUS", "IN-ACTIVE"]] },
      dims: { "GAP TYPE": "GAP_TYPE", "GAP FIELD": "GAP_FIELD", "PRIORITY": "PRIORITY", "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION",
        "MAJOR CATEGORY": "MAJOR_CATEGORY", "MJ STATUS": "MJ_STATUS", "SEGMENT": "SEGMENT", "GRID SOURCE": "GRID_SOURCE" },
      ftcol: "-" },
    /* APPAREL ARTICLE GAP CORRECTION DASHBOARD (2026-11-16) -> mdm-app-art-gap-action (rectified gaps) */
    { rx: /^\/reports\/dynamic\/849df5b8-1ac3-4982-9d3a-638b17d4efb5(\/|$)/,
      base: "/masters/view/mdm-app-art-gap-action?sort=RESOLVED_ON&dir=desc", always: [],
      meas: { "GAPS RECTIFIED": [], "ARTICLES RECTIFIED": [], "TOTAL RECTIFIED": [] },
      dims: { "DATE": "RESOLVED_ON", "GAP TYPE": "GAP_TYPE", "GAP FIELD": "GAP_FIELD", "ACTION TAKEN": "ACTION_TAKEN", "DIVISION": "DIVISION",
        "MAJOR CATEGORY": "MAJOR_CATEGORY", "MJ STATUS": "MJ_STATUS" },
      ftcol: "-" },
    /* APPAREL ARTICLE ONE LINER (2026-11-16) -> mdm-app-article-master */
    { rx: /^\/reports\/dynamic\/70e4abd2-b825-44b8-b726-c00fb491cbf0(\/|$)/,
      base: "/masters/view/mdm-app-article-master?sort=ARTICLE_DATE&dir=desc", always: [],
      meas: ext(P, { "CORE ARTICLE": [["FASHION_TYPE", "C"]], "FASHION ARTICLE": [["FASHION_TYPE", "F"]],
        "REGULAR FASHION ARTICLE": [["FASHION_TYPE", "RF"]], "REGULAR CORE ARTICLE": [["FASHION_TYPE", "RC"]], "BLANK FASHION TYPE": [["FASHION_TYPE", "BLANK"]],
        "ACTIVE MJ ARTICLE": [["MJ_STATUS", "ACTIVE"]], "IN-ACTIVE MJ ARTICLE": [["MJ_STATUS", "IN-ACTIVE"]], "NO MJ ARTICLE": [["MJ_STATUS", "NO MJ"]] }),
      dims: { "SEGMENT": "SEGMENT_GROUP", "ARTICLE FASHION TYPE": "FASHION_TYPE", "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION",
        "MAJOR CATEGORY": "MAJOR_CATEGORY", "MONTH": "ART_MONTH", "ARTICLE DATE": "ARTICLE_DATE", "ARTICLE TYPE": "ARTICLE_TYPE", "SOURCE": "SOURCE", "VENDOR NAME": "VENDOR_NAME", "ARTICLE LEVEL": "ARTICLE_LEVEL", "MJ STATUS": "MJ_STATUS", "GRID SOURCE": "GRID_SOURCE" },
      ftcol: "FASHION_TYPE" },
    { rx: /^\/reports\/dynamic\/a954c4f0-2eca-4a28-b67a-411264bd729f(\/|$)/,
      base: "/masters/view/mdm-fabric-article-master?sort=APPROVED_AT&dir=desc", always: [],
      meas: ext(P, { "HH ARTICLE": [["FASHION_TYPE_GROUP", "HH"]], "H ARTICLE": [["FASHION_TYPE_GROUP", "H"]],
        "C ARTICLE": [["FASHION_TYPE_GROUP", "C"]], "CORE ARTICLE": [["FASHION_TYPE_GROUP", "C"]], "RC ARTICLE": [["FASHION_TYPE_GROUP", "RC"]],
        "YTD HH": [["IS_YTD", "Y"], ["FASHION_TYPE_GROUP", "HH"]], "YTD H": [["IS_YTD", "Y"], ["FASHION_TYPE_GROUP", "H"]],
        "YTD C": [["IS_YTD", "Y"], ["FASHION_TYPE_GROUP", "C"]], "YTD CORE": [["IS_YTD", "Y"], ["FASHION_TYPE_GROUP", "C"]],
        "YTD RC": [["IS_YTD", "Y"], ["FASHION_TYPE_GROUP", "RC"]] }),
      dims: { "SEGMENT": "SEGMENT_GROUP", "ARTICLE FASHION TYPE": "FASHION_TYPE_GROUP", "M_FAB_DIV": "M_FAB_DIV", "MAJOR CATEGORY": "MAJOR_CATEGORY",
        "MONTH": "ART_MONTH", "ARTICLE DATE": "ARTICLE_DATE", "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION", "SOURCE": "SOURCE",
        "VENDOR NAME": "VENDOR_NAME" },
      ftcol: "FASHION_TYPE_GROUP" },
    { rx: /^\/reports\/dynamic\/(31c6b078-b9fa-46e2-88fe-3bb8fe408ee0|c90461b6-428d-46ec-9823-0536eeac4505)(\/|$)/,
      base: "/masters/view/mdm-gm-article-master?sort=ARTICLE_DATE&dir=desc", always: [],
      meas: ext(P, { "CORE ARTICLE": [["FASHION_TYPE", "C"]], "FASHION ARTICLE": [["FASHION_TYPE", "F"]],
        "REGULAR FASHION ARTICLE": [["FASHION_TYPE", "RF"]], "RC ARTICLE": [["FASHION_TYPE", "RC"]] }),
      dims: { "SEGMENT": "SEGMENT_GROUP", "ARTICLE FASHION TYPE": "FASHION_TYPE", "DIVISION": "DIVISION", "SUB DIVISION": "SUB_DIVISION",
        "MAJOR CATEGORY": "MAJOR_CATEGORY", "MONTH": "ART_MONTH", "ARTICLE DATE": "ARTICLE_DATE", "ARTICLE TYPE": "ARTICLE_TYPE", "SOURCE": "SOURCE", "VENDOR NAME": "VENDOR_NAME" },
      ftcol: "FASHION_TYPE" }];
  var queued = false;
  function cfg() { for (var i = 0; i < CFGS.length; i++) if (CFGS[i].rx.test(location.pathname)) return CFGS[i]; return null; }
  function norm(t) { return (t || "").replace(/\s+/g, " ").trim().toUpperCase(); }
  function css() {
    if (document.getElementById("fol-css")) return;
    var st = document.createElement("style"); st.id = "fol-css";
    st.textContent = '[data-fol]{cursor:pointer}td[data-fol]{color:#2563eb;text-decoration:underline}td[data-fol]:hover{color:#1d4ed8;background:#eff6ff}' +
      'section[data-fol]:hover{box-shadow:0 0 0 2px #93c5fd}';
    document.head.appendChild(st);
  }
  function baseUrl(c) { return /c90461b6-428d-46ec-9823-0536eeac4505/.test(location.pathname) ? c.base.replace("mdm-gm-article-master?", "mdm-gm-article-master-new?") : c.base; }
  function link(c, m, dimPairs) {
    var f = Array.isArray(m) ? m : m.f, pairs = (Array.isArray(m) || !m.noAlways ? c.always : []).concat(f, dimPairs);
    var j = pairs.map(function (p) {
      if (c.kdate && (p[1] === "" || p[1] === "\u2014")) return { col: p[0], op: "empty", value: "" };
      var dm = c.kdate === p[0] && /^(\d{2})-([A-Za-z]{3})-(\d{4})$/.exec(p[1]);   // shown 24-Dec-2026, stored 2026-12-24
      return { col: p[0], op: "eq", value: dm ? dm[3] + "-" + ("0" + ("JanFebMarAprMayJunJulAugSepOctNovDec".indexOf(dm[2]) / 3 + 1)).slice(-2) + "-" + dm[1] : p[1] };
    });
    return baseUrl(c) + (j.length ? "&f=" + encodeURIComponent(JSON.stringify(j)) : "");
  }
  function isZero(t) { return !/[1-9]/.test(t || ""); }
  function apply() {
    queued = false;
    var c = cfg(); if (!c) return;
    css();
    var tables = document.querySelectorAll("main table.data");
    for (var k = 0; k < tables.length; k++) {
      var tb = tables[k], hr = tb.tHead && tb.tHead.rows.length ? tb.tHead.rows[tb.tHead.rows.length - 1].cells : [];
      var heads = [];
      for (var j = 0; j < hr.length; j++) heads.push(norm(hr[j].textContent));
      var rows = tb.tBodies[0] ? tb.tBodies[0].rows : [];
      for (var r = 0; r < rows.length; r++) {
        var cells = rows[r].cells, dimPairs = [];
        for (var d = 0; d < cells.length && d < heads.length; d++) {
          var col = c.dims[heads[d]];
          if (!col) continue;
          var dv = (cells[d].textContent || "").trim();
          if (col === c.ftcol && FT_TXT[dv.toUpperCase()]) dv = FT_TXT[dv.toUpperCase()];
          if (c.dcol === col) { var dm = /^(\d{2})-([A-Za-z]{3})-(\d{4})$/.exec(dv), mi = dm ? "JanFebMarAprMayJunJulAugSepOctNovDec".indexOf(dm[2]) / 3 + 1 : 0; if (mi >= 1) dv = dm[3] + "-" + ("0" + mi).slice(-2) + "-" + dm[1]; }   // shown 24-Dec-2026, stored 2026-12-24
          dimPairs.push([col, dv]);
        }
        for (var x = 0; x < cells.length && x < heads.length; x++) {
          var m = c.meas[heads[x]], txt = (cells[x].textContent || "").trim();
          if (m && !isZero(txt)) {
            var u = link(c, m, dimPairs);
            if (cells[x].getAttribute("data-fol") !== u) { cells[x].setAttribute("data-fol", u); cells[x].title = "Open articles"; }
          } else if (cells[x].hasAttribute("data-fol")) cells[x].removeAttribute("data-fol");
        }
      }
    }
    var cards = document.querySelectorAll("main section.card");
    for (var i = 0; i < cards.length; i++) {
      if (cards[i].querySelector("table")) continue;
      var tl = cards[i].querySelector(".font-semibold"), key = tl ? norm(tl.textContent) : "";
      var mm = c.meas[key], val = (cards[i].textContent || "").replace(tl ? tl.textContent : "", "");
      if (mm && !isZero(val.split("Company")[0])) {
        var uu = link(c, mm, []);
        if (cards[i].getAttribute("data-fol") !== uu) { cards[i].setAttribute("data-fol", uu); cards[i].title = "Open articles"; }
      } else if (cards[i].hasAttribute("data-fol")) cards[i].removeAttribute("data-fol");
    }
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 150); } }
  function go(e) {
    if (!cfg()) return;
    var el = e.target.closest ? e.target.closest("[data-fol]") : null;
    if (!el || (e.type === "click" && e.button !== 0) || (e.type === "auxclick" && e.button !== 1)) return;
    e.preventDefault(); e.stopPropagation();
    var u = el.getAttribute("data-fol");
    if (window.__mdmGapNav) u = window.__mdmGapNav(u);   /* section 16 (2026-12-01): picked TIME PERIOD */
    if (e.ctrlKey || e.metaKey || e.button === 1) window.open(u, "_blank", "noopener"); else location.href = u;
  }
  document.addEventListener("click", go, true);
  document.addEventListener("auxclick", go, true);
  new MutationObserver(function () { if (cfg()) schedule(); }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* 13. NEW GM ARTICLE MASTER grid-wise columns (2026-11-16, user, MDM): on /masters/view/mdm-gm-article-master-new and mdm-gm-article-master (OLD) only the
   GM_* grid families required for the major categories on screen are shown (per GM_GRID_MASTER, carried per row in the
   "Grid Fields" column, '*' = mandatory). Filter one Major Category -> exactly its grid. Cells of a family that is not in a
   row's grid are greyed; an empty MANDATORY family is red. The helper "Grid Fields" column itself is hidden.
   Source: C:\Users\anand.singh\gm_article_master\gm_grid_view_addon.js */
(function () {
  var RX = /^\/masters\/view\/(mdm-gm-article-master(-new)?|mdm-app-article-master)(\/|$)/, queued = false;
  /* APPAREL ARTICLE MASTER (2026-11-16): families = ZGRID_MASTER M_* characteristics of the major category (GM pages keep GM_*) */
  function famRx() { return /mdm-app-article-master/.test(location.pathname) ? /^(M_[A-Z0-9_]+|PRICE_BAND_CATEGORY)/ : /^(GM_[A-Z0-9_]+)/; }
  function on() { return RX.test(location.pathname); }
  function norm(t) { return (t || "").replace(/\s+/g, " ").trim().toUpperCase(); }
  function css() {
    if (document.getElementById("ggv-css")) return;
    var st = document.createElement("style"); st.id = "ggv-css";
    st.textContent = '[data-ggv-hide]{display:none !important}' +
      'td[data-ggv="na"]{background:#f1f5f9 !important;color:#94a3b8 !important}' +
      'td[data-ggv="miss"]{background:#fee2e2 !important}' +
      'th[data-ggv-mand]::after{content:" *";color:#dc2626;font-weight:700}' +
      '.ggv-note{font-size:12px;color:#475569;margin:4px 0 6px}';
    document.head.appendChild(st);
  }
  function apply() {
    queued = false;
    if (!on()) return;
    css();
    var tables = document.querySelectorAll("main table.data");
    for (var k = 0; k < tables.length; k++) {
      var tb = tables[k], hr = tb.tHead && tb.tHead.rows.length ? tb.tHead.rows[tb.tHead.rows.length - 1].cells : [];
      var gi = -1, fam = {}, j;
      for (j = 0; j < hr.length; j++) {
        var h = norm(hr[j].textContent).replace(/\s*\*$/, "");
        if (h === "GRID FIELDS") gi = j;
        else { var m = h.match(famRx()); if (m) fam[j] = m[1]; }
      }
      if (gi < 0) continue;
      var rows = tb.tBodies[0] ? tb.tBodies[0].rows : [], union = {}, mandAll = {}, rowSets = [];
      for (var r = 0; r < rows.length; r++) {
        var set = {}, txt = (rows[r].cells[gi] ? rows[r].cells[gi].textContent : "") || "";
        txt.split(",").forEach(function (x) {
          x = x.trim(); if (!famRx().test(x)) return;
          var mand = /\*$/.test(x); x = x.replace(/\*$/, "");
          set[x] = mand ? 2 : 1; union[x] = 1; if (mand) mandAll[x] = 1;
        });
        rowSets.push(set);
      }
      var anyRow = rows.length > 0;
      for (j = 0; j < hr.length; j++) {
        var hide = j === gi || (fam[j] && anyRow && !union[fam[j]]);
        if (hide) hr[j].setAttribute("data-ggv-hide", ""); else hr[j].removeAttribute("data-ggv-hide");
        if (fam[j] && mandAll[fam[j]]) hr[j].setAttribute("data-ggv-mand", ""); else hr[j].removeAttribute("data-ggv-mand");
        if (fam[j]) hr[j].title = fam[j] + (mandAll[fam[j]] ? " (mandatory for some major categories on screen)" : "");
      }
      for (r = 0; r < rows.length; r++) {
        var cells = rows[r].cells;
        for (j = 0; j < cells.length && j < hr.length; j++) {
          var c = cells[j];
          if (j === gi || (fam[j] && !union[fam[j]])) c.setAttribute("data-ggv-hide", ""); else c.removeAttribute("data-ggv-hide");
          if (!fam[j]) continue;
          var need = rowSets[r][fam[j]], empty = !(c.textContent || "").trim() || (c.textContent || "").trim() === "—";
          var st = !need ? "na" : (need === 2 && empty ? "miss" : "");
          if (st) { if (c.getAttribute("data-ggv") !== st) c.setAttribute("data-ggv", st); c.title = st === "na" ? "Not in the grid of this major category" : "Mandatory grid field is empty"; }
          else if (c.hasAttribute("data-ggv")) { c.removeAttribute("data-ggv"); c.removeAttribute("title"); }
        }
      }
    }
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 150); } }
  new MutationObserver(function () { if (on()) schedule(); }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* 14. ARTICLE LINKS (2026-11-19, user, MDM). Source: C:\Users\anand.singh\app_article_vertical\vert_links_addon.js
   a) APPAREL ARTICLE MASTER VERTICAL masters (mdm-app-vert-*): "HL-2" cells (photo URL) show "HL" -> photo in a new tab;
      "ARTICLE 360" cells -> ARTICLE 360 DEGREE ONE LINER of the article ("-" = not in ARTICLE 360); narrow columns
      (max width, "..." for long text, full text on hover).
   b) ARTICLE 360 DEGREE - ONE LINER: "GRID" cells -> the article in <DIV> ARTICLE MASTER VERTICAL.
   c) Article reports without a photo column: the article number cell gets an "HL" mark; a click opens the Cloudflare photo
      (FG: articlemaster.v2retail.net/<generic>.jpg, fabric: R2 fabric_article/<no>.jpg).
   Link clicks open in the same tab, except photos; Ctrl / middle click = new tab. */
(function () {
  var VERT = /^\/masters\/view\/mdm-app-vert-[a-z-]+(\/|$)/;
  var A360 = /^\/masters\/view\/mdm-art360-(one-liner|gap|gap-lines|gap-atr)(\/|$)/;   // 23-Dec-2026 (user): GAP + GAP ATR reports = same format and links as the 1_LINER
  var NOPHOTO = /^\/masters\/view\/(mdm-gm-article-master|mdm-app-var-gap-atr|mdm-fab-art-gap-atr|mdm-nom-art-gap-atr|mdm-app-hh-h-gap-atr|mdm-app-vv-v-gap-atr|mdm-art360-detailed)(\/|$)/;
  var FAB_R2 = "https://pub-6d446c8877b540c49d306be2eedbf3b4.r2.dev/fabric_article/";
  var FG_IMG = "https://articlemaster.v2retail.net/";
  var queued = false;
  function page() { var p = location.pathname; return VERT.test(p) ? "vert" : A360.test(p) ? "a360" : NOPHOTO.test(p) ? "nophoto" : null; }
  function css() {
    if (document.getElementById("avl-css")) return;
    var st = document.createElement("style"); st.id = "avl-css";
    st.textContent = 'td[data-avl]{cursor:pointer}' +
      'td[data-avl=hl],td[data-avl=a360],td[data-avl=grid]{font-size:0 !important;white-space:nowrap}' +
      'td[data-avl=hl]::after{content:"HL";font-size:12px;font-weight:600;color:#2563eb;text-decoration:underline}' +
      'td[data-avl=a360]::after{content:"ARTICLE 360";font-size:12px;font-weight:600;color:#2563eb;text-decoration:underline}' +
      'td[data-avl=grid]::after{content:"GRID";font-size:12px;font-weight:600;color:#2563eb;text-decoration:underline}' +
      'td[data-avl=photo]::after{content:" HL";font-size:11px;font-weight:700;color:#2563eb;text-decoration:underline;margin-left:6px}' +
      'td[data-avl]:hover::after{color:#1d4ed8}' +
      'body[data-avl-vert] main table.data th,body[data-avl-vert] main table.data td{max-width:140px !important;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding-left:6px !important;padding-right:6px !important}' +
      'body[data-avl-vert] main table.data th{font-size:11px}';
    document.head.appendChild(st);
  }
  function hdr(tb) {
    var out = [], hr = tb.tHead ? tb.tHead.rows : [];
    for (var r = 0; r < hr.length; r++) for (var j = 0; j < hr[r].cells.length; j++) out[j] = (hr[r].cells[j].textContent || "").trim().toUpperCase().replace(/[_-]+/g, " ");
    return out;
  }
  function mark(c, kind, u, title) {
    if (c.getAttribute("data-avl-u") !== u || c.getAttribute("data-avl") !== kind) {
      c.setAttribute("data-avl", kind); c.setAttribute("data-avl-u", u); c.title = title;
    }
  }
  function unmark(c) { if (c.hasAttribute("data-avl")) { c.removeAttribute("data-avl"); c.removeAttribute("data-avl-u"); c.removeAttribute("title"); } }
  function apply() {
    queued = false;
    var pg = page();
    if (pg === "vert") document.body.setAttribute("data-avl-vert", ""); else document.body.removeAttribute("data-avl-vert");
    if (!pg) return;
    css();
    var tables = document.querySelectorAll("main table.data");
    for (var k = 0; k < tables.length; k++) {
      var tb = tables[k], h = hdr(tb), kind = {}, artCol = -1, fabric = false;
      for (var j0 = 0; j0 < h.length; j0++) {
        var t = h[j0] || "";
        if (pg === "vert" && /^HL 2\b/.test(t)) kind[j0] = "hl";
        else if (pg === "vert" && /^ARTICLE 360\b/.test(t)) kind[j0] = "a360";
        else if (pg === "a360" && /^GRID\b/.test(t)) kind[j0] = "grid";
      }
      if (pg === "nophoto") {
        var pref = [/^GEN ARTICLE$/, /^ARTICLE NUMBER$/, /^FG ARTICLE$/, /^FABRIC ARTICLE NUMBER$/];
        for (var p = 0; p < pref.length && artCol < 0; p++) for (var j1 = 0; j1 < h.length; j1++) if (pref[p].test((h[j1] || "").replace(/\s+[⇅↑↓].*$/, ""))) { artCol = j1; fabric = p === 3; break; }
      }
      var rows = tb.tBodies[0] ? tb.tBodies[0].rows : [];
      for (var r = 0; r < rows.length; r++) {
        var cells = rows[r].cells;
        for (var j = 0; j < cells.length; j++) {
          var c = cells[j], v = (c.textContent || "").trim();
          if (kind[j] && /^https?:\/\//i.test(v)) mark(c, kind[j], v, kind[j] === "hl" ? "Open photo" : kind[j] === "a360" ? "Open ARTICLE 360 DEGREE ONE LINER" : "Open the article grid (ARTICLE MASTER VERTICAL)");
          else if (j === artCol && /^\d{6,}$/.test(v)) mark(c, "photo", fabric ? FAB_R2 + v + ".jpg" : FG_IMG + (v.length > 10 ? v.slice(0, 10) : v) + ".jpg", "Open photo");
          else unmark(c);
        }
      }
    }
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 120); } }
  function go(e, newTab) {
    if (!page()) return;
    var td = e.target.closest ? e.target.closest("td[data-avl]") : null;
    if (!td) return;
    e.preventDefault(); e.stopPropagation();
    var u = td.getAttribute("data-avl-u"), k = td.getAttribute("data-avl");
    if (k === "hl" || k === "photo" || newTab) window.open(u, "_blank", "noopener"); else location.href = u;
  }
  document.addEventListener("click", function (e) { if (e.button === 0) go(e, e.ctrlKey || e.metaKey); }, true);
  document.addEventListener("auxclick", function (e) { if (e.button === 1) go(e, true); }, true);
  new MutationObserver(schedule).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* 14b. DEFAULT SORT newest article first (2026-11-19, user): MENS / LADIES / KIDS ARTICLE MASTER VERTICAL (SR_NO asc =
   newest created first, fields in order) and APPAREL ARTICLE MASTER (ARTICLE_DATE desc). Applied whenever the page is
   opened without a sort in the address; a header click still sorts by that column for the visit. */
(function () {
  var DEF = { "mdm-app-vert-mens": ["SR_NO", "asc"], "mdm-app-vert-ladies": ["SR_NO", "asc"], "mdm-app-vert-kids": ["SR_NO", "asc"],
              "mdm-app-article-master": ["ARTICLE_DATE", "desc"] };
  function check() {
    var m = /^\/masters\/view\/([a-z0-9-]+)\/?$/.exec(location.pathname), d = m && DEF[m[1]];
    if (!d) return;
    var q = new URLSearchParams(location.search);
    if (q.get("sort")) return;
    q.set("sort", d[0]); q.set("dir", d[1]);
    location.replace(location.pathname + "?" + q.toString() + location.hash);
  }
  var push = history.pushState;
  history.pushState = function () { var r = push.apply(this, arguments); setTimeout(check, 0); return r; };
  window.addEventListener("popstate", check);
  check();
})();

/* FULL VIEW (2026-11-24, user ANAND / MDM) BEGIN - mfr_vendor\ui\fullview.js
   24-Nov (user): every master report anywhere in the MDM reports tree (custom:mdm, all folders); toolbar (search / Filter / S M L / Columns) stays visible; - list read at run time
   from /api/v1/reports/tree + /catalog (links + report links to /masters/view/<code>), kept for the browser session.
   Master report pages: button "FULL VIEW" hides everything above and below the data (app header, menu, title, filters)
   so the table fills the whole screen; the page bar (prev / next) stays at the bottom. Click "EXIT FULL VIEW" or press Esc to return.
   Nothing saved on the server; choice remembered in this browser. Undo: delete this block. */
(function () {
  "use strict";
  var KEY = "pv-fullview", ON = false, btn, bar, back = null;
  var CK = "pv-full-codes-mdm", CODES = null, loading = false;
  function codeOf(u) { var m = /\/masters\/view\/([a-z0-9-]+)/.exec(u || ""); return m ? m[1] : null; }
  function loadCodes() {
    if (CODES || loading) return;
    try { var c = sessionStorage.getItem(CK); if (c) { CODES = JSON.parse(c); return; } } catch (e) {}
    loading = true;
    var get = function (u) { return fetch(u, { credentials: "same-origin" }).then(function (r) { if (!r.ok) throw 0; return r.json(); }); };
    Promise.all([get("/api/v1/reports/tree?tree=custom%3Amdm"), get("/api/v1/reports/catalog")]).then(function (res) {
      var tr = res[0].data, cat = {}, ids = {}, out = {}, more = true;
      (res[1].data || []).forEach(function (x) { cat[x.code] = x.url; });
      tr.folders.forEach(function (f) { ids[f.id] = 1; });   /* whole MDM tree (user 24-Nov) */
      tr.items.forEach(function (i) {
        if (!ids[i.folder_id]) return;
        var c = codeOf(i.url) || (i.master && i.master.code) || (i.report && codeOf(cat[i.report.code]));
        if (c) out[c] = 1;
      });
      CODES = out;
      try { sessionStorage.setItem(CK, JSON.stringify(out)); } catch (e) {}
      apply();
    }).catch(function () { CODES = { "*": 1 }; apply(); }).then(function () { loading = false; });
  }
  var ART = /^mdm-(focus-(ref|bm|sf|final)|art360-.+|app-.+|nom-art-gap.*|nominated-article|big-size(-gap|-atr)?|gm-article-master.*|acg-.+|pog-acg-grid.*)$|^bm-grid-(raw|compile|m-.+)$|^bm-product-(app|nt|gm|mkt)$/;   /* ARTICLE MASTER folder (23-Dec user), MJ TO ALL GRID (24-Dec user) */
  function onMaster() {
    var c = codeOf(location.pathname);
    if (c && (ART.test(c) || /^mdm-kids-var(-gap|-atr)?$/.test(c)) && /^\/masters\/view\/[^/]+\/?$/.test(location.pathname)) return true;
    if (!c || !/^\/masters\/view\/[^/]+\/?$/.test(location.pathname)) return false;
    if (/^mdm-rsa-(all|all-gap|atr-all|gm|gm-gap|gm-atr)$/.test(c)) return true;   /* RNG SEG reports (23-Dec user): GM tab is in no folder */
    if (!CODES) { loadCodes(); return false; }
    return !!(CODES[c] || CODES["*"]);
  }
  /* real master page: div.card.overflow-hidden > div.overflow-auto (max-height calc(100vh - 410px)) > table.data ; page bar inside the same card */
  function scrollBox() { var tb = document.querySelector("div.card > div.overflow-auto > table.data"); return tb ? tb.parentElement : null; }
  function card() { var s = scrollBox(); return s ? s.parentElement : null; }
  function pager() { return null; }
  function css() {
    if (document.getElementById("pv-full-css")) return;
    var s = document.createElement("style"); s.id = "pv-full-css";
    s.textContent =
      "#pv-full-btn{position:fixed;right:78px;bottom:18px;z-index:40;padding:6px 12px;border-radius:8px;border:1px solid var(--border);" +
      "background:var(--surface);color:inherit;font:600 12px/1.2 inherit;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.18)}" +
      "#pv-full-bar{position:fixed;left:0;right:0;top:0;height:40px;z-index:39;display:flex;align-items:center;gap:10px;padding:0 12px;" +
      "background:var(--surface);border-bottom:1px solid var(--border);font:600 13px/1 inherit}" +
      ".pv-full-hide{display:none!important}" +
      ".pv-full-anc{display:block!important;margin:0!important;padding:0!important;max-width:none!important;width:100%!important;" +
      "height:auto!important;min-height:0!important;max-height:none!important;overflow:visible!important;transform:none!important;" +
      "filter:none!important;grid-template-columns:none!important;left:auto!important}" +
      "body.pv-full #pv-full-btn{top:6px;bottom:auto;right:12px}" +
      ".pv-full-card{margin:0 6px!important}" +
      ".pv-full-tools{margin:44px 6px 6px 6px!important}.pv-full-top{margin-top:44px!important}" +
      ".pv-full-scroll{max-height:calc(100vh - 150px)!important;height:calc(100vh - 150px)!important}" +
      ".pv-full-pager{margin:4px 8px 0 8px!important;height:44px;align-items:center}" +
      "body.pv-full{overflow:hidden!important}";
    document.head.appendChild(s);
  }
  var lastTitle = "REPORT";
  function title() { var h = document.querySelector("h1"); if (h && h.textContent.trim()) lastTitle = h.textContent.trim(); return lastTitle; }
  function keep(el) {
    if (el.id && /^(pv-full-|pf-)/.test(el.id) || el.tagName === "SCRIPT" || el.tagName === "STYLE") return true;
    if (el.classList.contains("mtf") && el.classList.contains("art")) return true;   /* TIME / PRODUCT HIERARCHY bar of the article reports */
    if (el.classList.contains("rsatab") || el.classList.contains("fnav")) return true;   /* RNG SEG tabs MENS / LADIES / KIDS / GM stay */
    /* table options bar (search / Filter / S M L / Columns) stays (user 24-Nov) */
    if (el.classList.contains("toolbar") && el.querySelector('input[type="search"], [aria-label="Row density"]')) return true;
    /* never hide pop-ups: filter / columns panels, dialogs, drawers */
    if (el.matches('[role="dialog"], [aria-modal="true"]') || el.querySelector('[role="dialog"], [aria-modal="true"]')) return true;
    try { if (getComputedStyle(el).position === "fixed") return true; } catch (e) {}
    return false;
  }
  function clear() {
    ["pv-full-hide", "pv-full-anc", "pv-full-card", "pv-full-pager", "pv-full-scroll", "pv-full-tools", "pv-full-top"].forEach(function (k) {
      document.querySelectorAll("." + k).forEach(function (x) { x.classList.remove(k); });
    });
  }
  function apply() {
    var c = card(), on = ON && onMaster() && !!c;
    clear();
    document.body.classList.toggle("pv-full", on);
    bar.style.display = on ? "" : "none";
    if (back) back.style.display = "none";
    var lbl = on ? "✕ EXIT FULL VIEW (Esc)" : "⛶ FULL VIEW";
    if (btn.textContent !== lbl) btn.textContent = lbl;   /* only on change: avoids observer loop */
    btn.style.display = onMaster() && c ? "" : "none";
    if (!on) return;
    var p = pager(c);
    c.classList.add("pv-full-card");
    scrollBox().classList.add("pv-full-scroll");
    if (p) p.classList.add("pv-full-pager");
    for (var el = c; el && el !== document.body; el = el.parentElement) {
      if (el !== c) el.classList.add("pv-full-anc");
      var par = el.parentElement; if (!par) break;
      for (var k = 0; k < par.children.length; k++) {
        var sib = par.children[k];
        if (sib !== el && sib !== p && !keep(sib)) sib.classList.add("pv-full-hide");
      }
    }
    var tl = c.parentElement && Array.prototype.filter.call(c.parentElement.children, function (x) {
      return x.classList.contains("toolbar") && x.querySelector('input[type="search"], [aria-label="Row density"]'); })[0];
    if (tl) tl.classList.add("pv-full-tools"); else c.classList.add("pv-full-top");
    var tt = title(); if (bar.firstChild.textContent !== tt) bar.firstChild.textContent = tt;
  }
  function set(v) { ON = v; try { localStorage.setItem(KEY, v ? "1" : "0"); } catch (e) {} apply(); }
  function init() {
    css();
    try { ON = localStorage.getItem(KEY) === "1"; } catch (e) {}
    bar = document.createElement("div"); bar.id = "pv-full-bar"; bar.style.display = "none";
    bar.appendChild(document.createElement("span"));
    btn = document.createElement("button"); btn.id = "pv-full-btn"; btn.type = "button";
    btn.addEventListener("click", function () { set(!ON); });
    document.body.appendChild(bar); document.body.appendChild(btn);
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && ON) set(false); });
    var t = null;
    new MutationObserver(function () { if (!t) t = setTimeout(function () { t = null; apply(); }, 150); })
      .observe(document.body, { childList: true, subtree: true });
    apply();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
/* FULL VIEW END */
/* 16. MDM GAP REPORT - TIME PERIOD + PRODUCT HIERARCHY filter (2026-12-01, user, MDM). Folder custom:mdm > GAP REPORT.
   Periods: TD / MTD / LAST 1 WEEK / FORTNIGHTLY / LAST 1 MONTH / LAST 3 MONTH / LAST 6 MONTH / LAST 1 YEAR / ALL (IST dates).
   a) DETAILED reports (masters in M): a bar above the grid - period buttons filter the report's date column, DIV / SUB-DIV / MAJ CAT
      drop-downs filter the hierarchy columns (all through the grid's own URL filter, so Export follows it).
   b) PO RAISING GAP 1_LINERs (BI in BI): the same bar on top of the tables (period buttons + DIV / SUB-DIV / MAJ CAT drop-downs);
      user: not a filter inside the report - the report's own filter chips are hidden and driven from the bar (dataset views
      V_MDM_POG_<KEY>_T carry TIME_PERIOD). ALL is picked on open; the picked period is carried into section 12 number clicks.
   Source: C:\Users\anand.singh\mdm_po_gap\time_addon.js */
(function () {
  "use strict";
  var PER = [["1. TD", "TD"], ["2. MTD", "MTD"], ["3. LAST 1 WEEK", "LAST 1 WEEK"], ["4. FORTNIGHTLY", "FORTNIGHTLY"],
             ["5. LAST 1 MONTH", "LAST 1 MONTH"], ["6. LAST 3 MONTH", "LAST 3 MONTH"], ["7. LAST 6 MONTH", "LAST 6 MONTH"],
             ["8. LAST 1 YEAR", "LAST 1 YEAR"], ["9. ALL", "ALL"]];
  function P(dt, d, s, m, month) { return { dt: dt, h: [[d, "DIV"], [s, "SUB-DIV"], [m, "MAJ CAT"]], month: !!month }; }
  var M = {
    "mdm-pog-margin-high": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"), "mdm-pog-margin-low": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"),
    "mdm-pog-cost-lov-gt0": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"), "mdm-pog-cost-lov-lt0": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"),
    "mdm-pog-age-lt7": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"), "mdm-pog-age-gt200": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"),
    "mdm-pog-qty-low": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"), "mdm-pog-qty-high": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"),
    "mdm-pog-vcap-over": P("PO_MONTH_DATE", "DIV", "SUB_DIV", "MJ_CAT", 1), "mdm-pog-vcap-under": P("PO_MONTH_DATE", "DIV", "SUB_DIV", "MJ_CAT", 1),
    "mdm-pog-c-art": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"), "mdm-pog-vv-art": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"),
    "mdm-pog-rpt-cost-gt0": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"), "mdm-pog-rpt-cost-lt0": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"),
    "mdm-pog-diff-vdr": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"),
    "mdm-article-master-gap": P("ART_CRTN_DT", "DIV", "SUB_DIV", "FG_MAJ_CAT"),
    "mdm-art-po-vdr-gap": P("PO_DATE", "DIV", "SUB_DIV", "MJ_CAT"),
    "mdm-range-seg-gap": P("ARTICLE_CREATED_ON", "DIV", "SUB_DIV", "MAJ_CAT"),
    "mdm-app-art-gap": P("ARTICLE_DATE", "DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY"),
    "mdm-app-art-gap-action": P("RESOLVED_ON", "DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY")
  };
  /* ARTICLE MASTER folder (2026-12-23, user): TIME HIERARCHY (LD / LAST 7 DAYS / MTD / YTD / LAST 2 YEAR on the article creation date, up to
     yesterday; YTD from 01-Apr) + PRODUCT HIERARCHY on every article report. No creation date in the master = PRODUCT HIERARCHY only.
     FOCUSED MENU BM / SF / FINAL have no article creation date: ADDED_ON (date added on the buying portal). */
  var PERA = [["LD", "LD"], ["LAST 7 DAYS", "LAST 7 DAYS"], ["MTD", "MTD"], ["YTD", "YTD"], ["LAST 2 YEAR", "LAST 2 YEAR"], ["9. ALL", "ALL"]];
  function A(codes, dt, d, s, m, only) {
    codes.split(" ").forEach(function (c) {
      M[c] = { art: true, dt: dt, only: only || null, h: [[d, "DIV"], [s, "SUB-DIV"], [m, "MAJ CAT"]].filter(function (x) { return x[0]; }) };
    });
  }
  A("mdm-rsa-all mdm-rsa-all-gap mdm-rsa-atr-all mdm-rsa-gm mdm-rsa-gm-gap mdm-rsa-gm-atr", "ART_CRTN_DT", "DIV", "SUB_DIV", "MAJ_CAT");
  A("mdm-acg-atr mdm-acg-grid mdm-acg-grid-atr mdm-acg-mrp-seg mdm-acg-mrp-seg-atr", "ART_CRTN_DT", "DIV", "SUB_DIV", "FG_MAJ_CAT");
  A("mdm-app-hh-h-gap mdm-app-hh-h-gap-atr mdm-app-vv-v-gap mdm-app-vv-v-gap-atr mdm-app-hh-h-summary mdm-app-vv-v-summary", null, "DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY");
  A("mdm-art360-gap-lines", "CRTN_DT", "DIV", "SUB_DIV", "FG_MAJ");   // the lines a figure of the ART 360 GAP 1_LINER opens
  M["mdm-art360-gap-lines"].tp = "TIME_PERIOD";   // holds every line once per TIME_PERIOD of that 1_LINER: a pick here must stay inside one of them
  A("mdm-acg-gap mdm-pog-acg-grid mdm-pog-acg-grid-all mdm-pog-acg-grid-atr", "ART_CRTN_DT", "DIV", "SUB_DIV", "FG_MAJ_CAT");
  A("mdm-art360-one-liner mdm-art360-summary mdm-art360-detailed mdm-art360-gap mdm-art360-gap-summary mdm-art360-gap-detailed mdm-art360-gap-atr " +
    "mdm-art360-atr-summary mdm-art360-atr-detailed", "CRTN_DT", "DIV", "SUB_DIV", "FG_MAJ");
  A("mdm-gm-article-master mdm-gm-article-master-new mdm-app-article-master mdm-app-art-archive mdm-app-art-archive-gap mdm-app-gencolor-master " +
    "mdm-app-variant-master mdm-app-var-gap mdm-app-hh-h mdm-app-vv-v mdm-nominated-article mdm-nom-art-gap", "ARTICLE_DATE", "DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY");
  // BIG SIZE (30-Dec): REPORT = all big size articles, GAP = the same rows locked to STATUS = GAP (fix); the gap link opens on IS_LD = Y (ld), shown and changed here as TIME HIERARCHY LD
  A("mdm-big-size mdm-big-size-gap mdm-big-size-atr", "ARTICLE_DATE", "DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY");
  M["mdm-big-size-gap"].ld = "IS_LD"; M["mdm-big-size-gap"].fix = { col: "STATUS", op: "eq", value: "GAP" };
  A("mdm-nom-art-gap-atr", "ARTICLE_DATE", "DIVISION", null, "MAJOR_CATEGORY");
  A("mdm-app-art-archive-atr mdm-app-var-gap-atr", null, "DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY");
  A("mdm-focus-bm mdm-focus-sf mdm-focus-final", "ADDED_ON", "DIV", "SUB_DIV", "MAJ_CAT");
  A("mdm-focus-ref", null, "DIV", "SUB_DIV", "MAJ_CAT");
  A("mdm-kids-var mdm-kids-var-gap mdm-kids-var-atr", "ARTICLE_DATE", "DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY", "KIDS");   // KIDS VAR ARTICLES (31-Dec user)
  // MJ TO ALL GRID (2026-12-24, user): every grid master + COMPILE MJ GRID; no article date in them = PRODUCT HIERARCHY only
  A("bm-grid-m-zip-type bm-grid-m-zip-col bm-grid-m-yarn bm-grid-m-width bm-grid-m-weave-02 bm-grid-m-weave-01 bm-grid-m-wash " +
    "bm-grid-m-sleeve-fold bm-grid-m-sleeves-main-style bm-grid-m-print-type bm-grid-m-print-style bm-grid-m-print-placement " +
    "bm-grid-m-pocket bm-grid-m-patch-style bm-grid-m-placket bm-grid-m-patche-type bm-grid-m-ounz bm-grid-m-no-of-pocket " +
    "bm-grid-m-neck-type bm-grid-m-lycra bm-grid-m-length bm-grid-m-imp-atbt bm-grid-m-htrf-type bm-grid-m-htrf-style bm-grid-m-gsm " +
    "bm-grid-m-fit bm-grid-m-finish bm-grid-m-fab-main-mvgr-2 bm-grid-m-fab-main-mvgr-1 bm-grid-m-fab-div bm-grid-m-extra-pocket " +
    "bm-grid-m-emb-type bm-grid-m-emb-placement bm-grid-m-embroidery-style bm-grid-m-dc-style bm-grid-m-dc-shape bm-grid-m-count " +
    "bm-grid-m-construction bm-grid-m-composition bm-grid-m-collar-type bm-grid-m-btn-type bm-grid-m-btn-clr bm-grid-m-collar-style " +
    "bm-grid-m-btm-fold bm-grid-m-neck-style bm-grid-m-blt-type bm-grid-m-body-style bm-grid-m-age-group bm-grid-m-blt-style " +
    "bm-grid-compile", null, "DIVISION", "SUB_DIVISION", "MAJCAT");
  A("bm-grid-raw", null, "DIVISION", "SUB_DIVISION", "FG_MAJ_CAT");
  A("bm-product-app bm-product-nt bm-product-gm bm-product-mkt", null, "DIV", "SUB_DIV", "MAJ_CAT_NM");   // LOB TO MJ folders (24-Dec user)
  ["MENS", "LADIES", "KIDS"].forEach(function (d) {
    var k = d.toLowerCase();
    A("mdm-app-vert-" + k + " mdm-app-vert-gap-" + k, "ART_CRTN_DT", "DIVISION", "SUB_DIVISION", "FG_MAJ_CAT", d);
    A("mdm-app-vert-atr-" + k, null, "DIVISION", null, "FG_MAJ_CAT", d);
  });
  // the division the open tab (or the report itself) stands for: only its SUB-DIV / MAJ CAT can be picked, Clear keeps it
  function gridM() { return /^bm-grid-/.test(mcode() || ""); }   // MJ TO ALL GRID masters: MENS / LADIES / KIDS = DIVISION, GM = SEG (section 21)
  function only(cfg) {
    /* + APP ARTICLE MASTER (24-Dec user): MENS / LADIES / KIDS tabs */ if (gridM() || /^mdm-(app-article-master|big-size(-gap|-atr)?)$/.test(mcode() || "")) { var gd = hval("DIVISION"); return /^(MENS|LADIES|KIDS)$/.test(gd) && gd || null; }
    return cfg.only || (/^(mdm-rsa-(all|all-gap|atr-all)|bm-product-app)$/.test(mcode() || "") ? hval("DIV") : "") || null;
  }
  function PL(cfg) { return cfg.art ? PERA : PER; }
  var BI = {
    "d41d3eb3-dfb5-413e-809c-1f435b10a67a": "mdm-pog-margin-high",
    "41db8161-1ef2-49ad-a310-b78f9946d1ea": "mdm-pog-margin-low",
    "b0615b90-1cc1-4199-836a-0ac5432541d7": "mdm-pog-cost-lov-gt0",
    "dca3107d-a4bd-474e-9181-7bf5f1c980ad": "mdm-pog-cost-lov-lt0",
    "0fec81a7-f429-428e-96a8-d8d146b0bb07": "mdm-pog-age-lt7",
    "72b48482-f3ce-4328-9db3-e48b9c012480": "mdm-pog-age-gt200",
    "38d3eb5a-ac6c-4552-8140-d9b07ac2c03f": "mdm-pog-qty-low",
    "91a66776-40d9-4d46-a3f8-5c045b02e05f": "mdm-pog-qty-high",
    "54508eea-7582-4aa0-b64b-7a40d9ecf276": "mdm-pog-vcap-over",
    "90881246-2735-4fb9-8fc1-70c113848ba7": "mdm-pog-vcap-under",
    "dcf4665f-bba7-4c4e-8492-e543b92c0f4f": "mdm-pog-c-art",
    "1b94e49a-188b-463d-a426-7c1c8787263d": "mdm-pog-vv-art",
    "7658f4a2-3607-4a29-b7e4-6d602bbd5809": "mdm-pog-rpt-cost-gt0",
    "a2a5f4bf-aa9a-40d2-9c2c-90855d6c1df6": "mdm-pog-rpt-cost-lt0",
    "b650c515-5df1-4717-8f25-cc944368a3aa": "mdm-pog-diff-vdr"
  };
  var ATR = {"57de95f2-0643-467c-91fc-bdfa4431cdbd": 1, "ce68a6fa-0273-404d-9863-e4de9f77641c": 1, "9711dea6-4dd7-46af-8c9c-593f38627503": 1, "42213322-df9a-40d9-a981-000ceb187a79": 1, "350aa902-9c1a-4715-a92a-51d3fe37d9f4": 1, "578ab92b-8117-4c50-964f-2269310fe993": 1, "82343874-0a1d-42b9-8593-6ccf077a48ee": 1, "6d4a87e9-593b-46ac-9252-06ac625d697d": 1, "0f8cae38-604d-4417-b19e-c0947528b15a": 1, "13c957a9-7f36-4056-a531-c8bd49248bcc": 1, "f14f96db-6e5a-4606-b756-ba2392f31212": 1, "866c8915-8ae8-4a5f-bd9e-92ecb28f6103": 1, "1cc032dd-79dc-4a4d-a4e0-5b3476f3ade6": 1, "93ffef4d-34cb-4e63-bf94-3d8eb85cd4be": 1, "52e720fa-0b08-45bc-8d4c-ca0b1a3681e8": 1, "be01e56a-4864-41a2-8dbc-7f0d5d518035": 1};   /* ATR_IDS (08-Dec-2026) - PO RAISING GAP ATR 1_LINERs: ALL auto-picked on open; filled by patch_time.py */
  var RXM = /^\/masters\/view\/([a-z0-9-]+)/, RXB = /^\/reports\/dynamic\/([0-9a-f-]{36})\/?$/;
  var queued = false, lastKey = "", vals = {}, autoDone = {}, note = "";

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function ist() { var n = new Date(Date.now() + (330 + new Date().getTimezoneOffset()) * 60000); return new Date(n.getFullYear(), n.getMonth(), n.getDate()); }
  function ymd(d) { return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2); }
  function addM(d, m) { var x = new Date(d.getFullYear(), d.getMonth() + m, 1), last = new Date(x.getFullYear(), x.getMonth() + 1, 0).getDate(); x.setDate(Math.min(d.getDate(), last)); return x; }
  // same windows as the Snowflake views V_MDM_POG_<KEY>_T
  function range(p, month) {
    var t = ist(), f, y = new Date(t.getFullYear(), t.getMonth(), t.getDate() - 1);
    switch (p) {
      case "LD": return [ymd(y), ymd(y)];
      case "LAST 7 DAYS": return [ymd(new Date(y.getFullYear(), y.getMonth(), y.getDate() - 6)), ymd(y)];
      case "MTD": return [ymd(new Date(y.getFullYear(), y.getMonth(), 1)), ymd(y)];
      case "YTD": return [ymd(new Date(y.getMonth() < 3 ? y.getFullYear() - 1 : y.getFullYear(), 3, 1)), ymd(y)];
      case "LAST 2 YEAR": f = addM(y, -24); f.setDate(f.getDate() + 1); return [ymd(f), ymd(y)];
      case "1. TD": f = t; break;
      case "2. MTD": f = new Date(t.getFullYear(), t.getMonth(), 1); break;
      case "3. LAST 1 WEEK": f = new Date(t.getFullYear(), t.getMonth(), t.getDate() - 6); break;
      case "4. FORTNIGHTLY": f = new Date(t.getFullYear(), t.getMonth(), t.getDate() - 13); break;
      case "5. LAST 1 MONTH": f = addM(t, -1); f.setDate(f.getDate() + 1); break;
      case "6. LAST 3 MONTH": f = addM(t, -3); f.setDate(f.getDate() + 1); break;
      case "7. LAST 6 MONTH": f = addM(t, -6); f.setDate(f.getDate() + 1); break;
      case "8. LAST 1 YEAR": f = addM(t, -12); f.setDate(f.getDate() + 1); break;
      default: return null;
    }
    if (month) return [ymd(new Date(f.getFullYear(), f.getMonth(), 1)), null];
    return [ymd(f), ymd(t)];
  }
  function dateFilters(cfg, p) {
    var r = range(p, cfg.month);
    if (!r) return [];
    var o = [{ col: cfg.dt, op: "gte", value: r[0] }];
    if (r[1]) o.push({ col: cfg.dt, op: "lte", value: r[1] });
    return o;
  }
  function css() {
    if (document.getElementById("mtf-css")) return;
    var st = document.createElement("style"); st.id = "mtf-css";
    st.textContent =
      ".mtf{border:1px solid var(--border,#e2e8f0);border-radius:8px;background:var(--surface,#fff);margin:0 0 10px;padding:6px 10px;font-size:12px;display:flex;flex-wrap:wrap;gap:6px;align-items:center}" +
      ".mtf .dd{position:relative}.mtf .dbtn{border:1px solid var(--border,#cbd5e1);border-radius:6px;padding:4px 10px;cursor:pointer;background:var(--surface,#fff);font:inherit;color:inherit}" +
      ".mtf .dbtn b{margin-left:4px}.mtf .dbtn.on{border-color:#1d4ed8;box-shadow:0 0 0 1px #1d4ed8}" +
      ".mtf .pop{position:absolute;left:0;top:calc(100% + 4px);z-index:40;background:var(--surface,#fff);border:1px solid var(--border,#e2e8f0);border-radius:8px;box-shadow:0 10px 25px rgba(0,0,0,.15);padding:8px;display:flex;gap:8px}" +
      ".mtf .lv{display:flex;flex-direction:column;gap:2px;width:130px}.mtf .lv button{text-align:left;border:0;background:transparent;padding:4px 8px;border-radius:6px;cursor:pointer;font:inherit;color:inherit}" +
      ".mtf .lv button.on{background:#dbeafe;font-weight:600}.mtf .lv small{display:block;color:#1d4ed8;font-size:10.5px;font-weight:400}" +
      ".mtf .ls{width:240px}.mtf .ls input[type=search]{width:100%;border:1px solid var(--border,#cbd5e1);border-radius:6px;padding:3px 6px;font:inherit;margin-bottom:6px;background:transparent;color:inherit}" +
      ".mtf .lst{max-height:260px;overflow:auto}.mtf .lst label{display:flex;gap:6px;align-items:center;padding:3px 6px;border-radius:6px;cursor:pointer;font-size:12.5px}" +
      ".mtf .lstt label{display:flex;gap:6px;align-items:center;padding:4px 6px;border-radius:6px;cursor:pointer;font-size:12.5px}.mtf .lstt label:hover{background:#eff6ff}" +
      ".mtf .lst label:hover{background:#eff6ff}.mtf .ft{display:flex;justify-content:space-between;margin-top:6px}" +
      ".mtf .ft button{border:1px solid var(--border,#cbd5e1);border-radius:6px;padding:2px 10px;background:transparent;cursor:pointer;font:inherit;color:inherit}.mtf .ft button.pri{background:#1d4ed8;border-color:#1d4ed8;color:#fff}" +
      ".mtf .muted{color:var(--text-2,#64748b);font-size:11px}.mtf .clr{border:0;background:transparent;color:#1d4ed8;cursor:pointer;font:inherit;text-decoration:underline}" +
      ".mtf .fv{margin-left:auto;padding:5px 12px;border-radius:8px;border:1px solid var(--brand);background:var(--surface,#fff);color:var(--brand);font:600 12px/1.2 inherit;cursor:pointer}.mtf .fv:hover{background:var(--brand);color:#fff}" +
      "body:not(.pv-full):has(.mtf.art .fv) #pv-full-btn{display:none !important}body.pv-full .mtf .fv,.rsatab .mtf .fv{display:none}" +
      "body.pv-full .mtf.art:not(.intab){margin:44px 6px 6px !important}body.pv-full .mtf.art ~ .pv-full-tools{margin-top:6px !important}" +
      "body.pv-full .mtf.art ~ .card .pv-full-scroll{height:calc(100vh - 200px) !important;max-height:calc(100vh - 200px) !important}" +
      ".mtf.art .dbtn{background:#dcfce7;border-color:#86efac;color:#14532d}.mtf.art .dbtn .muted{color:#166534}.mtf.art .dbtn:hover,.mtf.art .dbtn.on{background:#bbf7d0}.mtf.art .dbtn.on{border-color:#16a34a;box-shadow:0 0 0 1px #16a34a}" +
      ".mtf.intab{flex:1;border:0;background:transparent;padding:0;margin:0 0 5px 10px}" +
      "body.pv-full .fnav{margin:44px 6px 6px !important}body.pv-full .fnav ~ .pv-full-tools{margin-top:6px !important}" +
      "body.pv-full .fnav ~ .card .pv-full-scroll{height:calc(100vh - 196px) !important;max-height:calc(100vh - 196px) !important}";
    document.head.appendChild(st);
  }

  /* ---------------- a) detailed report (master grid) ---------------- */
  function urlF() {
    var f; try { f = new URLSearchParams(location.search).get("f"); f = f ? JSON.parse(f) : []; } catch (e) { return []; }
    var c = M[mcode()], o = [];
    if (!c || !c.ld || !Array.isArray(f)) return f;
    f.forEach(function (x) { if (x.col === c.ld && x.value === "Y") o = o.concat(dateFilters(c, "LD")); else o.push(x); });
    return o;
  }
  function go(fl) {
    var u = new URL(location.href), tp = (M[mcode()] || {}).tp;
    if (tp && !fl.some(function (x) { return x.col === tp; })) fl = fl.concat([{ col: tp, op: "eq", value: "9. ALL" }]);
    if (fl.length) u.searchParams.set("f", JSON.stringify(fl)); else u.searchParams.delete("f");
    u.searchParams.delete("page");
    history.pushState(null, "", u.pathname + u.search);
    window.dispatchEvent(new PopStateEvent("popstate"));
  }
  function activeP(cfg) {
    var fl = urlF().filter(function (x) { return x.col === cfg.dt; });
    if (!fl.length) return "9. ALL";
    if (cfg.art) {   // links of the 1_LINERs write the same period in other ways (eq, or up to today)
      var lo = "", hi = "", odd = false, td = ymd(ist());
      fl.forEach(function (x) { var v = String(x.value).slice(0, 10); if (x.op === "eq") lo = hi = v; else if (x.op === "gte") lo = v; else if (x.op === "lte") hi = v; else odd = true; });
      for (var j = 0; j < PERA.length - 1 && !odd; j++) { var w = range(PERA[j][0]); if (w[0] === lo && (w[1] === hi || (j > 1 && hi === td))) return PERA[j][0]; }
      return null;
    }
    var k = JSON.stringify(fl);
    for (var i = 0; i < PER.length - 1; i++) if (JSON.stringify(dateFilters(cfg, PER[i][0])) === k) return PER[i][0];
    return null;
  }
  function hval(col) {
    var x = urlF().filter(function (f) { return f.col === col && (f.op === "eq" || (f.op === "in" && Array.isArray(f.value) && f.value.length === 1)); });
    return x.length ? String(Array.isArray(x[0].value) ? x[0].value[0] : x[0].value) : "";
  }
  function hlabel(col) {   // article reports: also a filter this bar cannot pick (several values, contains ...)
    var v = hval(col), x = v ? [] : urlF().filter(function (f) { return f.col === col; });
    return v || (x.length ? (Array.isArray(x[0].value) ? x[0].value.length + " PICKED" : "OWN FILTER") : "");
  }
  function loadVals(code, col) {
    var k = code + "|" + col;
    if (vals[k]) return vals[k] === "…" ? null : vals[k];
    vals[k] = "…";
    fetch("/api/v1/masters/" + code + "/values?column=" + encodeURIComponent(col), { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        var d = j.data || [];
        vals[k] = d.map(function (x) { return x && typeof x === "object" ? (x.value != null ? x.value : x[col]) : x; })
                   .filter(function (x) { return x != null && x !== ""; }).map(String).sort();
        lastKey = ""; paintList(); schedule();
      })
      .catch(function () { vals[k] = []; });
    return null;
  }
  function gridBar(code, cfg) {
    var tab = new URLSearchParams(location.search).get("tab"), old = document.querySelector(".mtf.grid");
    if (tab && tab !== "data") { if (old) old.remove(); return; }
    if (cfg.fix && !urlF().some(function (x) { return x.col === cfg.fix.col && x.op === "eq" && x.value === cfg.fix.value; })) {   // locked filter taken off: put it back
      var fu = new URL(location.href);
      fu.searchParams.set("f", JSON.stringify([cfg.fix].concat(urlF().filter(function (x) { return x.col !== cfg.fix.col; })))); fu.searchParams.delete("page");
      history.replaceState(null, "", fu.pathname + fu.search); window.dispatchEvent(new PopStateEvent("popstate"));
      return;
    }
    var tbl = document.querySelector("main table.data"), card = tbl && (tbl.closest(".card") || tbl.parentNode);
    if (!card) {   // 01-Dec user: bar visible at once, not only after the (slow) grid has loaded -> anchor on the grid toolbar
      var si = [].filter.call(document.querySelectorAll('main input[placeholder^="Search"]'), function (x) { return !/^Search values/i.test(x.placeholder) && !(x.closest && x.closest("[role=dialog],[role=menu],[role=listbox]")); })[0];
      card = si && si.closest(".toolbar");
      if (!card) return;
    }
    // same anchor rule as sections 7 / 8: before the grid's own toolbar (its "Search ..." box); above the section 8 brief panel when present
    var anchor = card, parent = card.parentNode, best = 99, inputs = document.querySelectorAll('input[placeholder^="Search"]');
    for (var i = 0; i < inputs.length; i++) {
      var a = inputs[i], up = 0, cd = 0, q = card;
      if (card.contains(a) || (a.closest && a.closest("[role=dialog],[role=menu],[role=listbox]")) || /^Search values/i.test(a.placeholder)) continue;
      while (a && a.parentNode && !a.parentNode.contains(card)) { a = a.parentNode; up++; }
      if (!a || !a.parentNode || up > 6) continue;
      while (q && q !== a.parentNode) { q = q.parentNode; cd++; }
      if (q && cd < best) { best = cd; anchor = a; parent = a.parentNode; }
    }
    var prev = anchor.previousElementSibling;
    while (prev && prev !== old && prev.classList && prev.classList.contains("mgb")) { anchor = prev; prev = anchor.previousElementSibling; }
    if (!old) {
      old = document.createElement("div"); old.className = "mtf grid";
      old.addEventListener("click", function (e) { if (e.target.closest("[data-full]")) { var x = document.getElementById("pv-full-btn"); if (x) x.click(); } });
      old.addEventListener("click", function (e) {
        var c = M[mcode()], t = e.target.closest("[data-open],[data-p],[data-lv],[data-v],[data-clr],[data-clv],[data-done]");
        if (!c || !t) return;
        if (t.hasAttribute("data-open")) { UI.open = UI.open === t.getAttribute("data-open") ? null : t.getAttribute("data-open"); UI.q = ""; if (UI.open === "h") UI.lv = only(c) ? 1 : 0; paint(); return; }
        if (t.hasAttribute("data-done")) { UI.open = null; paint(); return; }
        if (t.hasAttribute("data-lv")) { UI.lv = +t.getAttribute("data-lv"); UI.q = ""; paint(); return; }
        if (t.hasAttribute("data-clr")) { UI.open = null; paint(); go(urlF().filter(function (x) { return x.col !== c.dt && !c.h.some(function (h, i) { return h[0] === x.col && !(i === 0 && only(c)); }); })); return; }
        if (t.hasAttribute("data-p")) { e.preventDefault(); UI.open = null; go(dateFilters(c, t.getAttribute("data-p")).concat(urlF().filter(function (x) { return x.col !== c.dt; }))); return; }
        if (UI.lv === 0 && only(c) && (t.hasAttribute("data-clv") || t.hasAttribute("data-v"))) { e.preventDefault(); UI.lv = 1; UI.q = ""; paint(); return; }
        if (t.hasAttribute("data-clv")) { var cc = c.h[UI.lv][0]; go(urlF().filter(function (x) { return x.col !== cc; })); return; }
        if (t.hasAttribute("data-v")) {
          e.preventDefault();
          var col = c.h[UI.lv][0], v = t.getAttribute("data-v"), keep = urlF().filter(function (x) { return x.col !== col; });
          if (hval(col) !== v) keep.push({ col: col, op: "eq", value: v });
          keep = keep.filter(function (x) { return !c.h.slice(UI.lv + 1).some(function (h) { return h[0] === x.col; }); });
          if (UI.lv < c.h.length - 1) UI.lv++;   // on to the next level, like the 1_LINER
          UI.q = ""; go(keep);
        }
      });
      old.addEventListener("input", function (e) { if (e.target.hasAttribute && e.target.hasAttribute("data-q")) { UI.q = e.target.value; clearTimeout(qT); qT = setTimeout(paintList, 250); } });
      if (!UI.bound) document.addEventListener("mousedown", function (e) { if (UI.open && !(e.target.closest && e.target.closest(".mtf.grid"))) { UI.open = null; paint(); } });
      UI.bound = true;
    }
    old.classList.toggle("art", !!cfg.art);
    var tl = cfg.art && document.querySelector('main [role="tablist"]');
    // article reports (user 23-Dec): in the row of the report's own tabs, beside the last tab; no such tabs = above Data / Columns / About
    var row = cfg.art && document.querySelector("main .rsatab, main .fnav");
    if (!row && /^(mdm-(rsa-(all|all-gap|atr-all|gm|gm-gap|gm-atr)|focus-ref|app-article-master)|bm-product-app|bm-grid-.+)$/.test(code) && tl) return;   // the tab row is on its way
    if (row) { parent = row; anchor = row.querySelector(":scope > button"); }
    else if (tl) { anchor = tl; parent = tl.parentNode; }
    old.classList.toggle("intab", !!row);
    if (!(old.parentNode === parent && old.nextSibling === anchor)) parent.insertBefore(old, anchor);
    var key = code + "|" + location.search + "|" + (UI.open || "");
    if (old.getAttribute("data-k") === key) return;
    old.setAttribute("data-k", key);
    paint();
  }
  // 01-Dec user: same as the 1_LINER - ONE drop-down for TIME PERIOD, ONE for PRODUCT HIERARCHY (levels DIV > SUB-DIV > MAJ CAT)
  var UI = { open: null, lv: 0, q: "" };
  // PRODUCT HIERARCHY lists come from the product master bm-product (DIV / SUB_DIV / MAJ_CAT_NM), not the slow gap views
  var PM = "bm-product", PMC = ["DIV", "SUB_DIV", "MAJ_CAT_NM"];
  function pmc(h) { return PMC[["DIV", "SUB-DIV", "MAJ CAT"].indexOf(h[1])]; }
  function hierVals(cfg, lv, q) {
    var par = [], col = pmc(cfg.h[lv]), own = cfg.art ? mcode() : null;
    if (only(cfg) && lv === 0) return [only(cfg)];
    for (var i = 0; i < lv; i++) { var v = hval(cfg.h[i][0]) || (i === 0 && only(cfg)) || ""; if (v) par.push({ col: pmc(cfg.h[i]), op: "eq", value: v }); }
    // article reports: without a parent pick the list is the report's own values
    var seg = gridM() && hval("SEG") ? "&filters=" + encodeURIComponent(JSON.stringify([{ col: "SEG", op: "eq", value: hval("SEG") }])) : "";   // GM tab: GM values only
    var k = (own && !par.length ? own + seg : "pm") + "|" + col + "|" + JSON.stringify(par) + "|" + (par.length ? "" : q);
    if (vals[k]) return vals[k] === "…" ? null : vals[k];
    vals[k] = "…";
    var fin = function (arr) { vals[k] = arr.filter(function (x) { return x != null && x !== ""; }).map(String).filter(function (x, i, a) { return a.indexOf(x) === i; }).sort(); paintList(); };
    if (par.length) {
      var all = [];
      (function next(pg) {
        fetch("/api/v1/masters/" + PM + "/rows?size=100&page=" + pg + "&filters=" + encodeURIComponent(JSON.stringify(par)), { credentials: "same-origin" })
          .then(function (r) { return r.json(); })
          .then(function (j) {
            (j.data || []).forEach(function (r) { all.push(r[col]); });
            var m = j.meta || {};
            if (m.pages && pg < m.pages && pg < 40) next(pg + 1); else fin(all);
          }).catch(function () { fin(all); });
      })(1);
    } else {
      fetch("/api/v1/masters/" + (own || PM) + "/values?column=" + (own ? cfg.h[lv][0] : col) + seg + (q ? "&q=" + encodeURIComponent(q) : ""), { credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(function (j) { fin((j.data || []).map(function (x) { return x && typeof x === "object" ? x.value : x; })); })
        .catch(function () { fin([]); });
    }
    return null;
  }
  var qT = null;
  function paintList() {
    var el = document.querySelector(".mtf.grid .lst"), code = mcode(), c = code && M[code];
    if (!el || !c || UI.open !== "h") return;
    var col = c.h[UI.lv][0], v = hierVals(c, UI.lv, UI.q.trim()), cur = hval(col) || (UI.lv === 0 && only(c)) || "", q = UI.q.trim().toLowerCase(), o = [];
    if (!v) o.push('<div class="muted" style="padding:6px">Loading values ...</div>');
    else v.filter(function (s) { return !q || s.toLowerCase().indexOf(q) >= 0; }).forEach(function (s) {
      o.push('<label data-v="' + esc(s) + '"><input type="radio"' + (s === cur ? " checked" : "") + ">" + esc(s) + "</label>");
    });
    if (v && !o.length) o.push('<div class="muted" style="padding:6px">No match</div>');
    el.innerHTML = o.join("");
  }
  function paint() {
    var el = document.querySelector(".mtf.grid"), code = mcode(), cfg = code && M[code];
    if (!el || !cfg) return;
    var ap = cfg.dt ? activeP(cfg) : "9. ALL", apl = ap ? PL(cfg).filter(function (p) { return p[0] === ap; })[0][1] : "OWN DATE FILTER";
    var hs = cfg.h.map(function (h) { return cfg.art ? hlabel(h[0]) : hval(h[0]); }).filter(Boolean), h = [];
    if (cfg.dt) {
    h.push('<div class="dd"><button type="button" class="dbtn' + (ap !== "9. ALL" ? " on" : "") + '" data-open="t"><span class="muted">' + (cfg.art ? "TIME HIERARCHY" : "TIME PERIOD") + ':</span><b>' + esc(apl) + "</b> &#9662;</button>");
    if (UI.open === "t") {
      h.push('<div class="pop"><div class="ls" style="width:220px"><div class="lstt">');
      PL(cfg).forEach(function (p) {
        var r = range(p[0], cfg.month);
        h.push('<label class="pl" data-p="' + esc(p[0]) + '" title="' + esc(r ? cfg.dt + " " + r[0] + (r[1] ? " to " + r[1] : " onwards") : "No date filter") + '"><input type="radio"' + (ap === p[0] ? " checked" : "") + "> " + esc(p[1]) + "</label>");
      });
      h.push("</div></div></div>");
    }
    h.push("</div>");
    }
    h.push('<div class="dd"><button type="button" class="dbtn' + (hs.length ? " on" : "") + '" data-open="h"><span class="muted">PRODUCT HIERARCHY:</span><b>' + esc(hs.length ? hs.join(" / ") : "ALL") + "</b> &#9662;</button>");
    if (UI.open === "h") {
      h.push('<div class="pop"><div class="lv"><span class="muted" style="padding:0 8px">LEVELS</span>');
      cfg.h.forEach(function (x, i) { var cv = hval(x[0]); h.push('<button type="button" data-lv="' + i + '" class="' + (UI.lv === i ? "on" : "") + '">' + esc(x[1]) + (cv ? "<small>" + esc(cv) + "</small>" : "") + "</button>"); });
      h.push('</div><div class="ls"><input type="search" data-q="1" placeholder="Find ' + esc(cfg.h[UI.lv][1].toLowerCase()) + '" value="' + esc(UI.q) + '"><div class="lst"></div>' +
             '<div class="ft"><button type="button" data-clv="1">Clear ' + esc(cfg.h[UI.lv][1]) + '</button><button type="button" class="pri" data-done="1">Done</button></div></div></div>');
    }
    h.push("</div>");
    h.push('<button type="button" class="clr" data-clr="1">Clear</button>');
    if (cfg.art && !document.querySelector(".rsatab")) h.push('<button type="button" class="fv" data-full="1" title="Show only the table on the full page. EXIT FULL VIEW or Esc brings this view back.">&#x26F6; FULL VIEW</button>');
    if (cfg.month) h.push('<span class="muted">vendor x month report: period = PO months in the window</span>');
    var fo = document.activeElement && document.activeElement.hasAttribute && document.activeElement.hasAttribute("data-q");
    el.innerHTML = h.join("");
    paintList();
    if (fo) { var qi = el.querySelector("[data-q]"); if (qi) { qi.focus(); qi.setSelectionRange(qi.value.length, qi.value.length); } }
  }

  /* ---------------- b) PO RAISING GAP 1_LINER (BI) ----------------
     user 01-Dec: NOT as a filter inside the report - a bar on TOP of the tables; the report's own TIME PERIOD / Product hierarchy
     chips are hidden and driven from this bar (one change at a time, queued). */
  var Q = [], running = false, sel = { rid: null, div: "", sub_div: "", mj_cat: "" };
  var LV = { div: "DIV", sub_div: "SUB-DIV", mj_cat: "MAJ CAT" };
  function chip(rx) {
    var b = document.querySelectorAll("main button");
    for (var i = 0; i < b.length; i++) if (rx.test(b[i].textContent.trim())) return b[i];
    return null;
  }
  function slicerBtn() { return chip(/^TIME PERIOD\s*:/i); }
  function hierBtn() { return chip(/^Product hierarchy\s*:/i); }
  function curPeriod() { var b = slicerBtn(); if (!b) return null; var t = b.textContent.replace(/^TIME PERIOD\s*:/i, "").trim(); return /^all$/i.test(t) ? "" : t; }
  function dsCode(rid) { return "mdm_pog_" + BI[rid].replace(/^mdm-pog-/, "").replace(/-/g, "_"); }
  function biVals(rid, dim) {
    var k = "bi|" + rid + "|" + dim;
    if (vals[k]) return vals[k] === "…" ? null : vals[k];
    vals[k] = "…";
    fetch("/api/v1/bi/datasets/" + dsCode(rid) + "/values?dim=" + dim, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (j) { vals[k] = (j.data || []).map(String).sort(); render(); })
      .catch(function () { vals[k] = []; render(); });
    return null;
  }
  // one slicer change: open the chip, (level tab), wait for the list, clear, tick the value, Done
  function drive(job, done) {
    var btn = job.time ? slicerBtn() : hierBtn();
    if (!btn) return done("filter not found");
    var wrap = btn.parentNode, t0 = Date.now(), step = 0;
    if (!wrap.querySelector(".card")) btn.click();
    (function wait() {
      if (Date.now() - t0 > 150000) return done("list did not load - try again");
      var card = wrap.querySelector(".card");
      if (!card) return setTimeout(wait, 300);
      if (job.level && step === 0) {
        var tabs = card.querySelectorAll("[role=tab]"), tab = null;
        for (var i = 0; i < tabs.length; i++) if (tabs[i].textContent.trim().toUpperCase() === job.level) tab = tabs[i];
        if (!tab) return setTimeout(wait, 300);
        if (tab.getAttribute("aria-selected") !== "true") tab.click();
        step = 1; return setTimeout(wait, 300);
      }
      var box = card.querySelector("input[type=search]"), ph = box ? box.placeholder.toUpperCase() : "";
      if (job.level && ph !== "FIND " + job.level) return setTimeout(wait, 300);
      var lb = card.querySelector("[role=listbox]");
      if (!lb || lb.querySelector(".skeleton")) return setTimeout(wait, 300);
      var bs = card.querySelectorAll("button"), doneB = null, clr = null;
      for (var j = 0; j < bs.length; j++) {
        var tx = bs[j].textContent.trim().toUpperCase();
        if (tx === "DONE") doneB = bs[j];
        if (job.level && tx === "CLEAR " + job.level) clr = bs[j];
      }
      if (clr && !clr.disabled && step < 2) { clr.click(); step = 2; return setTimeout(wait, 300); }
      var labels = lb.querySelectorAll("label"), hit = null, msg = "";
      for (var k = 0; k < labels.length; k++) if (labels[k].textContent.trim() === job.value) hit = labels[k];
      if (job.value && hit) { var inp = hit.querySelector("input"); if (inp && !inp.checked) inp.click(); }
      else if (job.value) msg = "No gap in " + job.value.replace(/^\d\. /, "");
      setTimeout(function () { if (doneB) doneB.click(); else btn.click(); done(msg); }, 250);
    })();
  }
  function enqueue(job) { Q.push(job); note = "Loading ..."; render(); pump(); }
  function pump() {
    if (running || !Q.length) return;
    running = true; render();
    var job = Q.shift();
    drive(job, function (msg) { running = false; note = msg || (Q.length ? "Loading ..." : ""); render(); setTimeout(pump, 200); });
  }
  function render() {
    var el = document.querySelector(".mtf.bi"), m = RXB.exec(location.pathname), rid = m && m[1];
    if (!el || !BI[rid]) return;
    var cur = curPeriod(), h = ["<b>TIME PERIOD</b>"];
    PER.forEach(function (p) { h.push('<button type="button" class="pb' + (cur === p[0] ? " on" : "") + '" data-p="' + esc(p[0]) + '"' + (running ? " disabled" : "") + ">" + esc(p[1]) + "</button>"); });
    h.push('<span class="sep"></span><b>PRODUCT HIERARCHY</b>');
    [["div", "DIV"], ["sub_div", "SUB-DIV"], ["mj_cat", "MAJ CAT"]].forEach(function (x) {
      var v = biVals(rid, x[0]), cv = sel[x[0]], o = ['<option value="">' + x[1] + ": ALL</option>"];
      (v || []).forEach(function (s) { o.push('<option value="' + esc(s) + '"' + (s === cv ? " selected" : "") + ">" + esc(s) + "</option>"); });
      if (cv && (!v || v.indexOf(cv) < 0)) o.push('<option selected value="' + esc(cv) + '">' + esc(cv) + "</option>");
      h.push('<select data-d="' + x[0] + '"' + (running ? " disabled" : "") + ">" + o.join("") + "</select>");
    });
    h.push('<span class="muted">' + esc(note) + "</span>");
    var html = h.join("");
    if (el.getAttribute("data-h") !== html) { el.setAttribute("data-h", html); el.innerHTML = html; }
  }
  function biStrip(rid) {
    // 01-Dec user (final): the 1_LINER keeps its own two drop-downs (TIME PERIOD, Product hierarchy) on top of the tables - no extra bar
    var b = slicerBtn(), old = document.querySelector(".mtf.bi");
    if (old) old.remove();
    if (!b) return;
    if (!autoDone[rid] && curPeriod() === "") { autoDone[rid] = 1; enqueue({ time: 1, value: "9. ALL" }); }
  }
  // section 12 number-click navigation: carry the picked period into the GAP REPORT link
  window.__mdmGapNav = function (u) {
    var m = RXB.exec(location.pathname), code = m && BI[m[1]], p = code && curPeriod();
    if (!p || p === "9. ALL") return u;
    try {
      var url = new URL(u, location.origin), f = JSON.parse(url.searchParams.get("f") || "[]"), c = M[code];
      f = f.filter(function (x) { return x.col !== c.dt; }).concat(dateFilters(c, p));
      url.searchParams.set("f", JSON.stringify(f));
      return url.pathname + url.search;
    } catch (e) { return u; }
  };

  window.__mdmArtTime = { periods: PERA, range: range, dt: function (c) { return M[c] && M[c].art ? M[c].dt : null; } };   /* section 22 */

  function mcode() { var m = RXM.exec(location.pathname); return m && M[m[1]] ? m[1] : null; }
  function tick() {
    queued = false;
    var c = mcode(), b = RXB.exec(location.pathname), rid = b && (BI[b[1]] || ATR[b[1]]) ? b[1] : null;
    if (!c) { var g = document.querySelector(".mtf.grid"); if (g) g.remove(); }
    if (!rid) { var o = document.querySelector(".mtf.bi"); if (o) o.remove(); }
    if (!c && !rid) return;
    css();
    if (c) gridBar(c, M[c]); else biStrip(rid);
  }
  function schedule() { if (!queued) { queued = true; setTimeout(tick, 120); } }
  new MutationObserver(function (muts) {
    for (var i = 0; i < muts.length; i++) { var t = muts[i].target; if (!(t.closest && t.closest(".mtf"))) { schedule(); return; } }
  }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();
/* MDM GAP TIME FILTER END */

/* 17. PLANNING GAP 1_LINER click-through (2026-12-10, user: "where does clicking on those blue values take you to?" [MDM's 1_LINER
   number opens its GAP REPORT filtered to the clicked row, section 12] -> "Yes, add it"). On the BGT VS LYSP SALE GAP 1_LINER
   dashboards (deploy/gen_pln_gap_1liners.py) every number - KPI card or table cell - opens BGT vs LYSP SALE GAP
   (/mis/pln-explorer?rpt=pln-sale-mth-gap), locked to that 1_LINER's condition (&gap=) and opened on the clicked row plus the
   dashboard's slicer picks (&pick=, read by stmj-explorer.js). The slicer picks are read from the dashboard's own /bi/query calls.
   On the folder's own 1_LINER, a row of the GAP V / GAP Q tables opens that condition (70-130% has no gap report: no link). */
(function () {
  var BASE = "/mis/pln-explorer?rpt=pln-sale-mth-gap", DS = "pln_sale_mth_gap";
  var RIDS = { "0763bdb0-090a-57ee-aa61-0756d4a8df4a": "", "803506a4-4fe4-5506-a65e-7d3006b434ca": "v-gt130",
    "03c1d451-0d51-582e-998c-83a10e6ac672": "v-lt70", "c5702d1e-3b90-5c2d-9f6c-3ecb77fac8fb": "q-gt130", "3d7f7405-c514-5463-a51e-d04324b52697": "q-lt70" };
  var RX = /^\/reports\/dynamic\/([0-9a-f-]{36})(\/|$)/;
  // the dashboard's dimension keys / table headings -> the report's slicer levels
  var DIMLV = { year: "YEAR", month: "MONTH", seg: "SEG", div: "DIV", sub_div: "SUB_DIV", mj_cat: "MAJ_CAT", ssn: "SSN", state: "STATE",
    st_status: "OLD_NEW", st_cd: "ST" };
  var HEADLV = { "YEAR": "YEAR", "MONTH": "MONTH", "SEG": "SEG", "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MAJ_CAT", "SEASON": "SSN",
    "STATE": "STATE", "STATUS (OLD / NEW)": "OLD_NEW", "ST-CD": "ST" };
  var MEAS = { "GAP ROWS (ST X MAJ-CAT)": 1, "NO OF STORES": 1, "NO OF MAJ-CAT": 1, "BGT SALE V": 1, "LYSP SALE V": 1, "BGT SALE Q": 1, "LYSP QTY": 1 };
  var CARDS = { "TTL GAP ROWS": 1, "TTL ROWS": 1, "NO OF STORES": 1, "NO OF MAJ-CAT": 1, "TTL BGT SALE V": 1, "TTL BGT SALE Q": 1 };
  var GAPHEAD = { "BGT VS LYSP DIFF GAP V": "v", "BGT VS LYSP DIFF GAP Q": "q" }, GAPVAL = { ">130%": "gt130", "<70%": "lt70" };
  var slic = {}, queued = false;
  function rid() { var m = RX.exec(location.pathname); return m && Object.prototype.hasOwnProperty.call(RIDS, m[1]) ? m[1] : null; }
  function norm(t) { return (t || "").replace(/\s+/g, " ").trim().toUpperCase(); }
  function isZero(t) { return !/[1-9]/.test(t || ""); }
  // the slicer picks, from the dashboard's latest query of this dataset
  var of = window.fetch;
  if (of && !window.__plnGapFetch) {
    window.__plnGapFetch = true;
    window.fetch = function (u, o) {
      try {
        var url = typeof u === "string" ? u : (u && u.url) || "";
        if (rid() && /\/api\/v1\/bi\/query/.test(url) && o && typeof o.body === "string") {
          var b = JSON.parse(o.body);
          if (b && b.dataset === DS) {
            var s = {};
            (b.filters || []).forEach(function (f) { var lv = DIMLV[f.dim]; if (lv && (f.op || "in") === "in" && (f.values || []).length) s[lv] = f.values.map(String); });
            slic = s;
          }
        }
      } catch (e) { /* not ours */ }
      return of.apply(this, arguments);
    };
  }
  // 10-Dec-2026: every number opens BGT vs LYSP SALE GAP in the explorer - locked to the 1_LINER's condition (&gap=), on the row
  // + slicer picks (&pick=). (A Masters-page version, MDM style, was tried and dropped - user: "make it look like this again".)
  function link(gap, rowPicks) {
    var p = {}, k;
    for (k in slic) p[k] = slic[k].slice();
    for (k in rowPicks) p[k] = [rowPicks[k]];
    var u = BASE + (gap ? "&gap=" + gap : "");
    return Object.keys(p).length ? u + "&pick=" + encodeURIComponent(JSON.stringify(p)) : u;
  }
  function css() {
    if (document.getElementById("plg-css")) return;
    var st = document.createElement("style"); st.id = "plg-css";
    st.textContent = '[data-plg]{cursor:pointer}td[data-plg]{color:#2563eb;text-decoration:underline}td[data-plg]:hover{color:#1d4ed8;background:#eff6ff}' +
      'section[data-plg]:hover{box-shadow:0 0 0 2px #93c5fd}';
    document.head.appendChild(st);
  }
  function mark(el, u) { if (el.getAttribute("data-plg") !== u) { el.setAttribute("data-plg", u); el.title = "Open the GAP REPORT"; } }
  function unmark(el) { if (el.hasAttribute("data-plg")) { el.removeAttribute("data-plg"); el.removeAttribute("title"); } }
  function apply() {
    queued = false;
    var r = rid(); if (!r) return;
    css();
    var gap0 = RIDS[r];
    var tables = document.querySelectorAll("main table.data");
    for (var t = 0; t < tables.length; t++) {
      var tb = tables[t], hr = tb.tHead && tb.tHead.rows.length ? tb.tHead.rows[tb.tHead.rows.length - 1].cells : [], heads = [];
      for (var j = 0; j < hr.length; j++) heads.push(norm(hr[j].textContent));
      var rows = tb.tBodies[0] ? tb.tBodies[0].rows : [];
      for (var i = 0; i < rows.length; i++) {
        var cells = rows[i].cells, picks = {}, gap = gap0, noLink = false;
        for (var d = 0; d < cells.length && d < heads.length; d++) {
          var v = (cells[d].textContent || "").trim();
          if (HEADLV[heads[d]]) picks[HEADLV[heads[d]]] = v;
          else if (GAPHEAD[heads[d]]) { if (GAPVAL[v]) gap = GAPHEAD[heads[d]] + "-" + GAPVAL[v]; else noLink = true; }
        }
        if (/^total$/i.test((cells[0] && cells[0].textContent || "").trim())) noLink = true;
        for (var x = 0; x < cells.length && x < heads.length; x++) {
          var txt = (cells[x].textContent || "").trim();
          if (MEAS[heads[x]] && !noLink && !isZero(txt)) mark(cells[x], link(gap, picks)); else unmark(cells[x]);
        }
      }
    }
    var cards = document.querySelectorAll("main section.card");
    for (var c = 0; c < cards.length; c++) {
      if (cards[c].querySelector("table")) continue;
      var tl = cards[c].querySelector(".font-semibold"), key = tl ? norm(tl.textContent) : "";
      var val = (cards[c].textContent || "").replace(tl ? tl.textContent : "", "");
      if (CARDS[key] && !isZero(val)) mark(cards[c], link(gap0, {})); else unmark(cards[c]);
    }
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 150); } }
  function go(e) {
    if (!rid()) return;
    var el = e.target.closest ? e.target.closest("[data-plg]") : null;
    if (!el || (e.type === "click" && e.button !== 0) || (e.type === "auxclick" && e.button !== 1)) return;
    e.preventDefault(); e.stopPropagation();
    var u = el.getAttribute("data-plg");
    if (e.ctrlKey || e.metaKey || e.button === 1) window.open(u, "_blank", "noopener"); else location.href = u;
  }
  document.addEventListener("click", go, true);
  document.addEventListener("auxclick", go, true);
  new MutationObserver(function () { if (rid()) schedule(); }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();


// Dynamic report breadcrumb (2026-12-10): the web app titles /reports/dynamic/<id> "Reports > Dynamic > <category>",
// where the category is a free-text label of the dashboard, not where it lives in the library. The crumb row is
// replaced (the web app's own row is hidden, not removed) by the library folder that holds the report:
// "Reports > <department> > <folder> > ...", each part a link to that folder (/reports?tree=..&folder=..), from
// GET /api/v1/reports/placements?url=/reports/dynamic/<id>. A report filed in no library folder keeps the web app's row.
// 29-Dec-2026: ?folder=<id> (the links of HR MASTER, hrmaster.py) = the folder it was opened from, when the report is filed in several.
(function () {
  "use strict";
  var cache = {}, queued = false;
  function rid() { var m = /^\/reports\/dynamic\/([0-9a-f-]{36})\/?$/i.exec(location.pathname); return m ? m[1].toLowerCase() : null; }
  function load(id) {
    if (cache[id] !== undefined) return;
    cache[id] = null;   // loading
    fetch("/api/v1/reports/placements?url=" + encodeURIComponent("/reports/dynamic/" + id),
          { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (res) { cache[id] = (res && res.data && res.data.length && res.data) || false; schedule(); })
      .catch(function () { cache[id] = false; });
  }
  function folderUrl(tree, fid) { return "/reports?tree=" + encodeURIComponent(tree) + (fid ? "&folder=" + encodeURIComponent(fid) : ""); }
  function sep() {
    var s = document.createElement("span");
    s.className = "pulse-dyn-sep"; s.setAttribute("aria-hidden", "true"); s.textContent = "›";
    return s;
  }
  function link(text, href) {
    var a = document.createElement("a");
    a.href = href; a.textContent = text; a.setAttribute("data-pulse-nav", "1");
    return a;
  }
  function build(p) {
    var nav = document.createElement("nav");
    nav.className = "pulse-dyn-crumbs"; nav.setAttribute("aria-label", "Breadcrumb");
    nav.appendChild(link("Reports", "/reports"));
    nav.appendChild(sep()); nav.appendChild(link(p.tree_name, folderUrl(p.tree, null)));
    p.path.forEach(function (f) { nav.appendChild(sep()); nav.appendChild(link(f.name, folderUrl(p.tree, f.id))); });
    return nav;
  }
  function apply() {
    queued = false;
    var id = rid();
    var old = document.querySelectorAll(".pulse-dyn-crumbs");
    if (!id) { for (var i = 0; i < old.length; i++) old[i].remove(); return; }
    load(id);
    var from = new URLSearchParams(location.search).get("folder"), all = cache[id];
    var p = all && (all.filter(function (x) { return x.folder_id === from; })[0] || all[0]);
    var dyn = document.querySelector('main a[href="/reports?section=dynamic"]');
    var row = dyn && dyn.parentElement;
    if (!p || !row) return;
    var mine = row.previousElementSibling;
    if (mine && mine.classList.contains("pulse-dyn-crumbs") && mine.getAttribute("data-rid") === id + (p.folder_id || "") && row.hasAttribute("data-pulse-dyn-hidden")) return;
    for (var j = 0; j < old.length; j++) old[j].remove();
    var nav = build(p);
    nav.setAttribute("data-rid", id + (p.folder_id || ""));
    row.setAttribute("data-pulse-dyn-hidden", "");
    row.parentElement.insertBefore(nav, row);
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 60); } }
  // In-app navigation for the crumb links (the web app's router follows popstate), new tab on ctrl/middle click.
  document.addEventListener("click", function (e) {
    var a = e.target.closest ? e.target.closest(".pulse-dyn-crumbs a[data-pulse-nav]") : null;
    if (!a || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault();
    history.pushState(null, "", a.getAttribute("href"));
    window.dispatchEvent(new PopStateEvent("popstate"));
  }, true);
  var st = document.createElement("style");
  st.textContent = "[data-pulse-dyn-hidden]{display:none!important}" +
    ".pulse-dyn-crumbs{display:flex;flex-wrap:wrap;align-items:center;gap:6px;font-size:13px;margin-bottom:4px}" +
    ".pulse-dyn-crumbs a{color:var(--brand);text-decoration:none}.pulse-dyn-crumbs a:hover{text-decoration:underline}" +
    ".pulse-dyn-crumbs a:last-child{color:inherit;font-weight:600}.pulse-dyn-sep{color:var(--text-2,#888)}";
  document.head.appendChild(st);
  new MutationObserver(function () { if (rid() || document.querySelector(".pulse-dyn-crumbs")) schedule(); })
    .observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

// Report viewer section names (2026-12-10): /reports/view/<code> titles a placement "MERCH › GAP REPORTS › ..." because
// the web app labels a section by its code (dept:MERCH -> "MERCH", custom:x -> "custom:x"). The label's first text
// is swapped for the section's name from /api/v1/reports/trees ("Planning › GAP REPORTS › ..."); only that text node
// changes, so the web app's link stays its own.
(function () {
  "use strict";
  var names = null, loading = false, queued = false;
  function code(tree) { return tree === "central" ? "Central" : tree.indexOf("dept:") === 0 ? tree.slice(5) : tree; }
  function load() {
    if (loading) return;
    loading = true;
    fetch("/api/v1/reports/trees", { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (res) {
        names = {};
        ((res && res.data) || []).forEach(function (t) { names[t.tree] = t.name || t.default_name; });
        schedule();
      })
      .catch(function () { loading = false; });
  }
  function apply() {
    queued = false;
    if (location.pathname.indexOf("/reports/view/") !== 0) return;
    if (!names) { load(); return; }
    var links = document.querySelectorAll('main a[href^="/reports?tree="]');
    for (var i = 0; i < links.length; i++) {
      var tree = new URLSearchParams(links[i].getAttribute("href").split("?")[1]).get("tree");
      var first = links[i].firstChild, name = tree && names[tree];
      if (name && first && first.nodeType === 3 && first.nodeValue === code(tree) && name !== first.nodeValue) first.nodeValue = name;
    }
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 60); } }
  new MutationObserver(function () { if (location.pathname.indexOf("/reports/view/") === 0) schedule(); })
    .observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

// Flat masters replaced by a tree grid (14-Dec-2026, V64150): the library entry of the flat master opens the tree. LOCAL STAFF
// BGV GAP REPORT (Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT) -> /mis/hr-local-bgv (pulse/modules/mis_hr_local_bgv_explorer.py).
// The redirect is here, not in the nav database, so it goes live together with the tree's code.
(function () {
  // 15-Dec-2026: the Retail Support gap masters open their Retail Ops design page (pulse/modules/rs_xpack.py, /rs/<slug>)
  // 18-Dec-2026: they are the Detailed entries - they open the STORE WISE (punch: DETAIL) tab; '<NAME> - ONE LINER' opens the
  // SUMMARY (pulse/modules/rs_oneliners.py). A ?sheet= on the master's address still wins.
  var TREE = { "/masters/view/hr-local-staff-bgv-gap-report": "/rs/local-staff-bgv-gap?sheet=STORE",
               "/masters/view/hr-seat-bgt-vs-act": "/rs/seat-bgt-vs-act?sheet=STORE", "/masters/view/hr-naps-bgt-vs-act": "/rs/naps-bgt-vs-act?sheet=STORE",
               "/masters/view/hr-geo-attendance": "/rs/geo-attendance-gap?sheet=STORE", "/masters/view/hr-punch-location-gap": "/rs/punch-location-gap?sheet=DETAIL",
               "/masters/view/hr-mngmt-gap-report": "/rs/management-gap?sheet=STORE", "/masters/view/hr-non-mngmt-gap-report": "/rs/non-management-gap?sheet=STORE",
               // 18-Dec-2026: HRMS INACTIVE VS LAST PUNCH - ABSCONDING GAP REPORT (employee rows: DETAIL)
               "/masters/view/hr-inactive-lpunch-absc-gap": "/rs/inactive-lpunch-absconding-gap?sheet=DETAIL" };
  function to(path) { return TREE[String(path || "").replace(/\/+$/, "")]; }
  function check() { var t = to(location.pathname); if (t) location.replace(location.search ? t.split("?")[0] + location.search : t); }
  // links to the flat master go straight to the tree (no flash of the flat page)
  document.addEventListener("click", function (e) {
    var a = e.target.closest ? e.target.closest("a[href]") : null;
    if (!a) return;
    var t = to(a.pathname);
    if (!t) return;
    e.preventDefault(); e.stopPropagation();
    if (e.ctrlKey || e.metaKey || e.button === 1 || a.target === "_blank") window.open(t, "_blank", "noopener"); else location.assign(t);
  }, true);
  var last = "";
  new MutationObserver(function () { if (location.pathname !== last) { last = location.pathname; check(); } })
    .observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", check);
  check();
})();

/* FOCUSED MENU navigation (2026-12-22, user, MDM): REF ART / BM / SF / FINAL reports (masters mdm-focus-ref|bm|sf|final).
   1. REF ART only: REF LEVEL tabs (ALL REF, REF-01 .. REF-06); each tab = the rows of that level, the other filters are kept.
   2. REF ART: click HL, ACT OPT or BM -> BM report filtered to exactly the articles of that REF (its own grid values, blank = "empty").
      Ctrl / middle click = new tab. SF / FINAL counts are not links: they count BM articles that moved on, not rows of those reports.
   Source: focus_menu\focus_nav_addon.js */
(function () {
  "use strict";
  var RX = /^\/masters\/view\/mdm-focus-(ref|bm|sf|final)\/?$/;
  var FAB = ["M_FAB_MAIN_MVGR_1", "M_WEAVE_01"], SHAPE = ["M_NECK_TYPE", "M_COLLAR_TYPE", "M_BLT_TYPE"];
  var LV = {   // same parts as LEVELS in focus_menu\sync.py
    "REF-01": ["MAJ_CAT", "SEG"].concat(FAB, ["M_FIT"]), "REF-02": ["MAJ_CAT", "MRP", "SEG"].concat(FAB, ["M_FIT"]),
    "REF-03": ["MAJ_CAT", "SEG"].concat(FAB, SHAPE, ["M_FIT", "M_BODY_STYLE"]),
    "REF-04": ["MAJ_CAT", "MRP", "SEG"].concat(FAB, SHAPE, ["M_FIT", "M_BODY_STYLE"]),
    "REF-05": ["MAJ_CAT"].concat(SHAPE, ["M_FIT", "M_BODY_STYLE"]), "REF-06": ["MAJ_CAT"].concat(FAB, SHAPE, ["M_FIT", "M_BODY_STYLE"]) };
  var LINK = { "HL": 1, "ACT OPT": 1, "BM": 1 }, queued = false;
  function page() { var m = RX.exec(location.pathname); return m ? m[1] : null; }
  function filters() { try { var a = JSON.parse(new URLSearchParams(location.search).get("f") || "[]"); return Array.isArray(a) ? a : []; } catch (e) { return []; } }
  function url(code, fl, q) {
    return "/masters/view/mdm-focus-" + code + "?" + (fl.length ? "f=" + encodeURIComponent(JSON.stringify(fl)) + "&" : "") +
      (q ? "q=" + encodeURIComponent(q) + "&" : "") + "sort=SR_NO&dir=asc";
  }
  function go(u) { history.pushState(null, "", u); window.dispatchEvent(new PopStateEvent("popstate")); }
  function level() {   // the level the REF page is filtered to: "" = all, null = something else (several levels)
    var f = filters().filter(function (x) { return x.col === "REF_LEVEL"; });
    if (!f.length) return "";
    var v = Array.isArray(f[0].value) ? (f[0].value.length === 1 ? f[0].value[0] : null) : f[0].value;
    return f.length === 1 && (f[0].op === "eq" || f[0].op === "in") && LV[v] ? v : null;
  }
  function levelUrl(v) {
    var fl = filters().filter(function (x) { return x.col !== "REF_LEVEL"; });
    if (v) fl.push({ col: "REF_LEVEL", op: "eq", value: v });
    return url("ref", fl, new URLSearchParams(location.search).get("q"));
  }
  function css() {
    if (document.getElementById("fnav-css")) return;
    var st = document.createElement("style"); st.id = "fnav-css";
    st.textContent = ".fnav{display:flex;flex-wrap:wrap;align-items:flex-end;gap:4px;margin:4px 0 12px;border-bottom:2px solid var(--brand)}" +
      ".fnav a{font-weight:700;font-size:14px;text-decoration:none;padding:8px 18px;border:1px solid var(--border,#d5dbe5);border-bottom:0;border-radius:8px 8px 0 0;color:var(--text);background:var(--brand-soft)}" +
      ".fnav a:hover{color:var(--brand)}.fnav a[aria-current]{background:var(--brand);border-color:var(--brand);color:#fff}" +
      "td[data-fnav]{cursor:pointer;color:#2563eb !important;font-weight:600;text-decoration:underline}" +
      'td[data-fnav="HL"]{font-size:0 !important}td[data-fnav="HL"]::after{content:"HL";font-size:12px;text-decoration:underline}';
    document.head.appendChild(st);
  }
  function bar(p) {
    var old = document.querySelector(".fnav"), tl = p === "ref" && document.querySelector('main [role="tablist"]');
    var tab = new URLSearchParams(location.search).get("tab");
    if (!tl || (tab && tab !== "data")) { if (old) old.remove(); return; }
    var sig = location.pathname + location.search;
    if (old && old.getAttribute("data-sig") === sig && old.previousElementSibling === tl) return;
    var mtf = old && old.querySelector(".mtf");   // TIME / PRODUCT HIERARCHY (section 16) moves into the new row
    if (old) old.remove();
    var d = document.createElement("div"), cur = level();
    d.className = "fnav"; d.setAttribute("data-sig", sig); d.setAttribute("role", "group"); d.setAttribute("aria-label", "REF level");
    [""].concat(Object.keys(LV)).forEach(function (v) {
      var a = document.createElement("a");
      a.href = levelUrl(v); a.textContent = v || "ALL REF";
      a.title = v ? "REF ART REPORT - " + v : "REF ART REPORT - all levels"; a.setAttribute("data-fnav-level", v || "ALL");
      if (cur === v) a.setAttribute("aria-current", "true");
      d.appendChild(a);
    });
    if (mtf) d.appendChild(mtf);
    tl.parentNode.insertBefore(d, tl.nextSibling);
  }
  function heads(tb) {
    var r = tb.tHead && tb.tHead.rows[0];
    return r ? [].map.call(r.cells, function (c) { var b = c.querySelector("button"); return ((b || c).textContent || "").trim().toUpperCase(); }) : [];
  }
  function cells(p) {
    var i, tds;
    if (p !== "ref") { tds = document.querySelectorAll("td[data-fnav]"); for (i = 0; i < tds.length; i++) tds[i].removeAttribute("data-fnav"); return; }
    [].forEach.call(document.querySelectorAll("main table.data"), function (tb) {
      var h = heads(tb), can = h.indexOf("ART_NO") >= 0;   // the REF is read from ART_NO, so it must be shown
      [].forEach.call(tb.tBodies[0] ? tb.tBodies[0].rows : [], function (row) {
        for (var j = 0; j < row.cells.length; j++) {
          var k = can && LINK[h[j]] && row.cells.length === h.length ? h[j] : null, td = row.cells[j];
          if (td.hasAttribute("data-fhl")) { td.removeAttribute("data-fhl"); td.removeAttribute("title"); }   // photo mark left by section 11 when the page reuses BM cells
          if (k) { if (td.getAttribute("data-fnav") !== k) { td.setAttribute("data-fnav", k); td.title = "Open these articles in BM REPORT"; } }
          else if (td.hasAttribute("data-fnav")) { td.removeAttribute("data-fnav"); td.removeAttribute("title"); }
        }
      });
    });
  }
  function apply() { queued = false; var p = page(); if (p) css(); bar(p); cells(p); }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 80); } }
  function bmUrl(ref) {
    var f = JSON.stringify([{ col: "ART_NO", op: "eq", value: ref }]);
    return fetch("/api/v1/masters/mdm-focus-ref/rows?size=1&filters=" + encodeURIComponent(f), { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (j) {
        var x = j.data && j.data[0], cols = x && LV[x.REF_LEVEL];
        if (!cols || x.ART_NO !== ref) throw new Error(ref + " not found");
        return url("bm", cols.map(function (c) {
          return x[c] === null || x[c] === undefined || x[c] === "" ? { col: c, op: "empty" } : { col: c, op: "eq", value: x[c] };
        }));
      });
  }
  function click(e) {
    if (!page() || !e.target.closest || (e.button !== 0 && e.button !== 1)) return;
    var nt = e.ctrlKey || e.metaKey || e.button === 1;
    var a = e.target.closest("a[data-fnav-level]");
    if (a) { if (!nt && !e.shiftKey) { e.preventDefault(); e.stopPropagation(); go(a.getAttribute("href")); } return; }
    var td = e.target.closest("td[data-fnav]");
    if (!td) return;
    var ref = (td.parentNode.cells[heads(td.closest("table")).indexOf("ART_NO")].textContent || "").trim();
    e.preventDefault(); e.stopPropagation();
    var from = location.href, w = nt ? window.open("about:blank", "_blank") : null;   // opened at once so it is not blocked
    bmUrl(ref).then(function (u) {
      if (w) { w.opener = null; w.location.href = u; } else if (location.href === from) go(u);
    }).catch(function (err) { if (w) w.close(); alert("Could not open the BM articles of " + ref + ": " + err.message); });
  }
  document.addEventListener("click", click, true);
  document.addEventListener("auxclick", click, true);
  new MutationObserver(function () { if (page() || document.querySelector(".fnav")) schedule(); })
    .observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* FOCUSED MENU attribute filters (2026-12-22, user, MDM): "Attributes" button on REF ART / BM / SF / FINAL reports, like the buying portal.
   Opens a row of grid dropdowns (multi-select, search, counts); a pick is a normal report filter (?f=, op "in"), so chips, Clear all,
   Copy link and Download Excel follow it. Lists cascade: they show only values left by the other filters.
   An attribute whose column is not in the master is not shown (WASH, IMP ATBT, FASHION TYPE appear once the column is added).
   REF ART: only the attributes that build the open REF level have data, the others are greyed.
   Source: focus_menu\focus_attr_addon.js */
(function () {
  "use strict";
  var RX = /^\/masters\/view\/(mdm-focus-(?:ref|bm|sf|final))\/?$/, BL = "(Blanks)", KEY = "pulse-focus-attr-open";
  var ATT = [["FAB_DIV", "M_FAB_DIV"], ["YARN", "M_YARN"], ["MVGR-01", "M_FAB_MAIN_MVGR_1"], ["MVGR-02", "M_FAB_MAIN_MVGR_2"], ["WEAVE-01", "M_WEAVE_01"],
             ["OUNZ", "M_OUNZ"], ["LYCRA", "M_LYCRA"], ["NECK", "M_NECK_TYPE"], ["COLLAR", "M_COLLAR_TYPE"], ["BTM FOLD", "M_BTM_FOLD"],
             ["FIT", "M_FIT"], ["BODY STYLE", "M_BODY_STYLE"], ["WASH", "M_WASH"], ["IMP ATBT", "M_IMP_ATBT"], ["ARTICLE FASHION TYPE", "FASHION_TYPE"]];
  var FAB = ["M_FAB_MAIN_MVGR_1", "M_WEAVE_01", "M_FIT"], SH = ["M_NECK_TYPE", "M_COLLAR_TYPE", "M_FIT", "M_BODY_STYLE"];
  var REFCOL = { "REF-01": FAB, "REF-02": FAB, "REF-03": FAB.concat(SH), "REF-04": FAB.concat(SH), "REF-05": SH, "REF-06": FAB.concat(SH) };
  var cols = {}, queued = false, pop = null;
  function code() { var m = RX.exec(location.pathname); return m ? m[1] : null; }
  function get(u) { return fetch(u, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); }); }
  function filters() { try { var a = JSON.parse(new URLSearchParams(location.search).get("f") || "[]"); return Array.isArray(a) ? a : []; } catch (e) { return []; } }
  function picked(col) {   // the values ticked for a column, whatever way the filter was written
    var out = [];
    filters().forEach(function (x) {
      if (x.col !== col) return;
      if (x.op === "empty") out.push(BL); else if (x.op === "in" || x.op === "eq") out = out.concat(x.value);
    });
    return out.map(String);
  }
  function set(fl) {
    var q = new URLSearchParams(location.search); q.delete("page");
    if (fl.length) q.set("f", JSON.stringify(fl)); else q.delete("f");
    history.pushState(null, "", location.pathname + "?" + q.toString()); window.dispatchEvent(new PopStateEvent("popstate"));
  }
  function apply1(col, vals) {
    var fl = filters().filter(function (x) { return x.col !== col; });
    if (vals.length === 1 && vals[0] === BL) fl.push({ col: col, op: "empty" }); else if (vals.length) fl.push({ col: col, op: "in", value: vals });
    set(fl);
  }
  function isOpen() { try { return sessionStorage.getItem(KEY) === "1"; } catch (e) { return false; } }
  function usable(c, col) {   // REF ART: does the open level hold this attribute
    if (c !== "mdm-focus-ref") return true;
    var v = picked("REF_LEVEL"), l = v.length ? v : Object.keys(REFCOL);
    return l.some(function (x) { return (REFCOL[x] || []).indexOf(col) >= 0; });
  }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
  function css() {
    if (document.getElementById("fatt-css")) return;
    var st = el("style"); st.id = "fatt-css";
    st.textContent = ".fatt{margin:0 0 12px}.fatt-top{display:flex;align-items:center;gap:8px}.fatt-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;margin-top:8px}" +
      "@media(max-width:1100px){.fatt-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}" +
      ".fatt-dd{display:flex;align-items:center;gap:8px;min-width:0;padding:6px 10px;border:1px solid var(--border,#d5dbe5);border-radius:6px;background:var(--surface,#fff);color:var(--text);font:inherit;font-size:12px;cursor:pointer;text-align:left}" +
      ".fatt-dd b{font-weight:600;white-space:nowrap}.fatt-dd span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.fatt-dd.on{border-color:var(--brand);background:var(--brand-soft)}.fatt-dd:disabled{opacity:.45;cursor:not-allowed}" +
      ".fatt-pop{position:fixed;z-index:80;width:290px;max-height:360px;display:flex;flex-direction:column;gap:8px;padding:10px;font-size:13px;box-shadow:var(--shadow-lg,0 8px 24px rgba(0,0,0,.2))}" +
      ".fatt-list{overflow:auto;min-height:60px}.fatt-list label{display:flex;gap:8px;padding:3px 2px;cursor:pointer}.fatt-list label i{margin-left:auto;font-style:normal;opacity:.6}.fatt-act{display:flex;gap:8px;justify-content:flex-end}";
    document.head.appendChild(st);
  }
  function close() { if (pop) { pop.remove(); pop = null; } }
  function open(btn, label, col) {
    close();
    var c = code(), sel = picked(col), p = el("div", "fatt-pop card"), box = el("input", "input"), list = el("div", "fatt-list"), act = el("div", "fatt-act"), t = null, n = 0;
    p.setAttribute("role", "dialog"); p.setAttribute("aria-label", "Filter " + label); p.setAttribute("data-col", col);
    box.type = "search"; box.placeholder = "Search " + label; box.setAttribute("aria-label", "Search " + label);
    function load() {
      var my = ++n, q = new URLSearchParams({ column: col }), s = new URLSearchParams(location.search).get("q");
      var others = filters().filter(function (x) { return x.col !== col; });
      if (box.value.trim()) q.set("q", box.value.trim());
      if (others.length) q.set("filters", JSON.stringify(others));
      if (s) q.set("search", s);
      list.textContent = "Loading...";
      get("/api/v1/masters/" + c + "/values?" + q).then(function (j) {
        if (my !== n) return;
        var d = j.data || []; list.textContent = d.length ? "" : "No values";
        d.forEach(function (v) {
          var val = String(v.value), l = el("label"), cb = el("input"); cb.type = "checkbox"; cb.value = val; cb.checked = sel.indexOf(val) >= 0;
          cb.onchange = function () { if (cb.checked) sel.push(val); else sel = sel.filter(function (x) { return x !== val; }); };
          l.appendChild(cb); l.appendChild(el("span", "", val)); l.appendChild(el("i", "", Number(v.count).toLocaleString("en-IN"))); list.appendChild(l);
        });
        if (d.length >= 100) list.appendChild(el("div", "muted", "First 100 shown - type to search more"));
      }).catch(function (e) { if (my === n) list.textContent = "Could not load the values (" + e.message + ")"; });
    }
    box.oninput = function () { clearTimeout(t); t = setTimeout(load, 300); };
    var clr = el("button", "btn btn-sm", "Clear"), ok = el("button", "btn btn-sm btn-primary", "Apply");
    clr.onclick = function () { close(); apply1(col, []); };
    ok.onclick = function () { close(); apply1(col, sel); };
    box.onkeydown = function (e) { if (e.key === "Enter") ok.click(); };
    act.appendChild(clr); act.appendChild(ok); p.appendChild(box); p.appendChild(list); p.appendChild(act);
    document.body.appendChild(p); pop = p;
    var r = btn.getBoundingClientRect();
    p.style.left = Math.max(8, Math.min(r.left, document.documentElement.clientWidth - 298)) + "px";
    p.style.top = Math.max(8, Math.min(r.bottom + 4, window.innerHeight - 368)) + "px";
    box.focus(); load();
  }
  function render() {
    queued = false;
    var c = code(), old = document.querySelector(".fatt"), tl = c && document.querySelector('main [role="tablist"]'), tab = new URLSearchParams(location.search).get("tab");
    if (!tl || (tab && tab !== "data")) { if (old) old.remove(); close(); return; }
    if (!cols[c]) {
      cols[c] = [];
      get("/api/v1/masters/" + c).then(function (j) { cols[c] = j.data.columns.map(function (x) { return x.name; }); schedule(); }).catch(function () { delete cols[c]; });
    }
    if (!cols[c].length) return;
    var after = tl.nextElementSibling && tl.nextElementSibling.classList.contains("fnav") ? tl.nextElementSibling : tl;
    if (c === "mdm-focus-ref" && after === tl) return;   // the REF tabs come first
    var sig = c + location.search + isOpen();
    if (old && old.getAttribute("data-sig") === sig && old.previousElementSibling === after) return;
    if (old) old.remove();
    close(); css();
    var list = ATT.filter(function (a) { return cols[c].indexOf(a[1]) >= 0; }), used = list.filter(function (a) { return picked(a[1]).length; });
    var d = el("div", "fatt"), top = el("div", "fatt-top"), b = el("button", "btn btn-sm" + (isOpen() || used.length ? " btn-primary" : ""), "Attributes (" + used.length + ")");
    d.setAttribute("data-sig", sig); b.setAttribute("aria-expanded", String(isOpen())); b.setAttribute("data-fatt-btn", "");
    b.onclick = function () { try { sessionStorage.setItem(KEY, isOpen() ? "0" : "1"); } catch (e) {} render(); };
    top.appendChild(b);
    if (used.length) {
      var x = el("button", "btn btn-sm btn-ghost", "Clear attributes");
      x.onclick = function () { set(filters().filter(function (f) { return !list.some(function (a) { return a[1] === f.col; }); })); };
      top.appendChild(x);
    }
    d.appendChild(top);
    if (isOpen()) {
      var g = el("div", "fatt-grid");
      list.forEach(function (a) {
        var v = picked(a[1]), k = el("button", "fatt-dd" + (v.length ? " on" : ""));
        k.type = "button"; k.setAttribute("data-col", a[1]); k.setAttribute("aria-haspopup", "dialog");
        k.appendChild(el("b", "", a[0])); k.appendChild(el("span", "", v.length ? (v.length > 2 ? v.length + " selected" : v.join(", ")) : "All")); k.appendChild(el("i", "", "\u25BE"));
        if (!v.length && !usable(c, a[1])) { k.disabled = true; k.title = "Not part of this REF level"; }
        k.onclick = function () { if (pop && pop.getAttribute("data-col") === a[1]) close(); else open(k, a[0], a[1]); };
        g.appendChild(k);
      });
      d.appendChild(g);
    }
    after.parentNode.insertBefore(d, after.nextSibling);
  }
  function schedule() { if (!queued) { queued = true; setTimeout(render, 100); } }
  document.addEventListener("mousedown", function (e) { if (pop && !pop.contains(e.target) && !(e.target.closest && e.target.closest(".fatt-dd"))) close(); }, true);
  document.addEventListener("keydown", function (e) { if (pop && e.key === "Escape") close(); });
  new MutationObserver(function () { if (code() || document.querySelector(".fatt")) schedule(); }).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* FOCUSED MENU 1_LINERs (2026-12-22, user, MDM): REF ART / BM / SF / FINAL 1_LINER in the format of Desktop\22.12.2026\NEW.xlsx.
   Tiles NO OF ART per DIV, then DIV / SUB-DIV / MJ level by VENDOR (historical, new PPT), PD (historical, insp pic),
   PD SAMPLE (approved, pending) and OPTION. REF ART: one tab per REF level. FINAL: tabs ALL and MONTH WISE.
   Every figure except 0 opens the matching report filtered to exactly those articles.
   Counts: /api/v1/focus-one-liner/<stage> (pulse/modules/focus_menu.py). Replaces the page's own tiles and tables.
   Source: focus_menu\focus_one_liner_addon.js */
(function () {
  "use strict";
  var IDS = { "fc2f4376-8200-4409-aaae-dafe241b38dd": "ref", "ca2788fc-d5c4-42ec-a2f4-7313968abf26": "bm",
              "76f39289-70b9-4690-bad9-d01c9c447d39": "sf", "f17a5e99-34dc-4445-bda3-e45544fb3d4d": "final" };
  var DIVS = ["MENS", "LADIES", "KIDS", "GM"], MON = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(" ");
  var GRP = ["VENDOR HISTORICAL", "VENDOR NEW PPT", "PD HISTORICAL", "PD INSP PIC", "PD SAMPLE APPROVED", "PD SAMPLE PENDING"];
  var HEAD = [["VENDOR", ["HISTORICAL", "NEW PPT"]], ["PD", ["HISTORICAL", "INSP PIC"]], ["PD SAMPLE", ["APPROVED", "PENDING"]]];
  var data = {}, find = "", queued = false;
  function stage() { var m = /^\/reports\/dynamic\/([0-9a-f-]{36})\/?$/.exec(location.pathname); return m ? IDS[m[1]] || null : null; }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
  function view(s) {
    var v = new URLSearchParams(location.search).get("v");
    if (s === "ref") return /^REF-0[1-6]$/.test(v || "") ? v : "REF-01";
    return s === "final" && v === "MONTH" ? "MONTH" : "ALL";
  }
  function href(s, f) {   // the report, filtered to the articles behind a figure
    return "/masters/view/mdm-focus-" + s + "?f=" + encodeURIComponent(JSON.stringify(f)) + "&sort=SR_NO&dir=asc";
  }
  function flt(col, v) { return v === null || v === "" ? { col: col, op: "empty" } : { col: col, op: "eq", value: v }; }
  function divf(v) { return v === "MENS" ? { col: "DIV", op: "in", value: ["MENS", "MEN"] } : flt("DIV", v); }   // some rows say MEN
  function groupf(s, i) {
    if (s === "ref") return { col: "HAS_" + GRP[i].replace(/ /g, "_"), op: "eq", value: "Y" };
    return { col: "SOURCE_GROUP", op: "eq", value: i === "x" ? "NOT MAPPED" : GRP[i] };
  }
  function num(tag, n, s, f, title) {
    var c = el(tag, tag === "td" ? "num" : "f1l-n");
    n = Number(n) || 0;
    if (!n) { c.textContent = "0"; return c; }
    var a = el("a", "", n.toLocaleString("en-IN")); a.href = href(s, f); a.title = title || "Open these articles";
    c.appendChild(a); return c;
  }
  function add(t, r) { for (var k in r) if (/^(g\d|gx|ttl)$/.test(k)) t[k] = (t[k] || 0) + (Number(r[k]) || 0); return t; }
  function group(rows, keys) {
    var m = {}, out = [];
    rows.forEach(function (r) {
      var k = JSON.stringify(keys.map(function (x) { return r[x]; }));
      if (!m[k]) { m[k] = {}; keys.forEach(function (x) { m[k][x] = r[x]; }); out.push(m[k]); }
      add(m[k], r);
    });
    return out;
  }
  function order(a, b) {
    var i = DIVS.indexOf(a.div), j = DIVS.indexOf(b.div);
    return (i < 0 ? 9 : i) - (j < 0 ? 9 : j) || String(a.sub_div || "").localeCompare(String(b.sub_div || "")) || String(a.maj_cat || "").localeCompare(String(b.maj_cat || ""));
  }
  function table(title, s, keys, rows, base, opt) {   // keys: [[field, heading, filter]]
    var card = el("section", "card f1l-card"), wrap = el("div", "f1l-wrap"), t = el("table", "data compact f1l"), th = el("thead"), r1 = el("tr"), r2 = el("tr"), tb = el("tbody");
    var nm = opt.unmapped, pre = opt.divs ? DIVS.slice(0, 3) : [];
    card.appendChild(el("h3", "m-0 text-[13.5px] font-semibold", title));
    keys.forEach(function (k) { var h = el("th", "", k[1]); h.rowSpan = 2; r1.appendChild(h); });
    pre.forEach(function (d) { var h = el("th", "num", d); h.rowSpan = 2; r1.appendChild(h); });
    HEAD.forEach(function (g) { var h = el("th", "f1l-g", g[0]); h.colSpan = 2; r1.appendChild(h); g[1].forEach(function (x, i) { r2.appendChild(el("th", "num" + (i ? "" : " f1l-g"), x)); }); });
    if (nm) { var h0 = el("th", "num f1l-g", "NOT MAPPED"); h0.rowSpan = 2; h0.title = "Articles without a type on the buying portal (not in the Broader Menu)"; r1.appendChild(h0); }
    if (s !== "ref") { var h1 = el("th", "f1l-g", "OPTION"); h1.colSpan = 2; r1.appendChild(h1); r2.appendChild(el("th", "num f1l-g", "BGT OPT")); r2.appendChild(el("th", "num", "ACT OPTION")); }
    th.appendChild(r1); th.appendChild(r2); t.appendChild(th);
    function line(r, total) {
      var tr = el("tr", total ? "f1l-t" : ""), f = base.slice();
      keys.forEach(function (k, i) { tr.appendChild(el("td", "", total ? (i ? "" : "TOTAL") : r[k[0]] || "(Blanks)")); if (!total) f.push(k[2](r[k[0]])); });
      pre.forEach(function (d) { tr.appendChild(num("td", r.divs[d], s, f.concat(divf(d)))); });
      GRP.forEach(function (g, i) { tr.appendChild(num("td", r["g" + i], s, f.concat(groupf(s, i)))); });
      if (nm) tr.appendChild(num("td", r.gx, s, f.concat(groupf(s, "x"))));
      if (s !== "ref") { tr.appendChild(el("td", "num", "")); tr.appendChild(num("td", r.ttl, s, f)); }
      tb.appendChild(tr);
    }
    rows.forEach(function (r) { line(r); });
    if (rows.length && !opt.found) {
      var sum = { divs: {} }; rows.forEach(function (r) { add(sum, r); if (r.divs) pre.forEach(function (d) { sum.divs[d] = (sum.divs[d] || 0) + (r.divs[d] || 0); }); });
      line(sum, true);
    }
    if (!rows.length) { var e = el("td", "muted", "No rows"); e.colSpan = 20; var er = el("tr"); er.appendChild(e); tb.appendChild(er); }
    t.appendChild(tb); wrap.appendChild(t); card.appendChild(wrap); return card;
  }
  function months(rows) {   // DEC-26 .. DEC-27 as in the format, plus any other month that has articles
    var m = {}, k, y;
    function key(x) { var p = String(x || "").split("-"); return p.length === 2 ? Number(p[1]) * 12 + MON.indexOf(p[0]) : 1e6; }
    for (k = 26 * 12 + 11; k <= 27 * 12 + 11; k++) { y = MON[k % 12] + "-" + Math.floor(k / 12); m[y] = { split: y, divs: {} }; }
    rows.forEach(function (r) { var o = m[r.split] || (m[r.split] = { split: r.split, divs: {} }); add(o, r); o.divs[r.div] = (o.divs[r.div] || 0) + Number(r.ttl); });
    return Object.keys(m).map(function (x) { return m[x]; }).sort(function (a, b) { return key(a.split) - key(b.split); });
  }
  function tables(s, rows, base, box) {
    box.textContent = "";
    var D = ["div", "DIV", divf], S = ["sub_div", "SUB-DIV", function (v) { return flt("SUB_DIV", v); }], M = ["maj_cat", "MAJ_CAT", function (v) { return flt("MAJ_CAT", v); }];
    var nm = rows.some(function (r) { return Number(r.gx) > 0; }), q = find.trim().toUpperCase();
    if (view(s) === "MONTH") {
      box.appendChild(table("MONTH WISE", s, [["split", "M-NM", function (v) { return flt("MONTH", v); }]], months(rows), base, { unmapped: nm, divs: true })); return;
    }
    var d = group(rows, ["div"]); DIVS.forEach(function (x) { if (!d.some(function (r) { return r.div === x; })) d.push({ div: x }); });
    if (!q) box.appendChild(table("DIV LEVEL", s, [D], d.sort(order), base, { unmapped: nm }));
    var hit = function (r) { return !q || (String(r.sub_div) + " " + String(r.maj_cat || "")).toUpperCase().indexOf(q) >= 0; };
    box.appendChild(table("SUB-DIV LEVEL", s, [D, S], group(rows, ["div", "sub_div"]).filter(function (r) { return hit(r); }).sort(order), base, { unmapped: nm, found: !!q }));
    box.appendChild(table("MJ LEVEL", s, [D, S, M], group(rows, ["div", "sub_div", "maj_cat"]).filter(hit).sort(order), base, { unmapped: nm, found: !!q }));
  }
  function css() {
    if (document.getElementById("f1l-css")) return;
    var st = el("style"); st.id = "f1l-css";
    st.textContent = "main.f1l-on>div>*:not(header):not(.f1l-root){display:none!important}main.f1l-on>div>header>div:nth-child(n+2){display:none!important}main.f1l-on>div>header>div:first-child>div:nth-child(2){display:none!important}" +
      ".f1l-root{display:flex;flex-direction:column;gap:12px;margin-top:8px}.f1l-tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.f1l-tiles .card{padding:12px 16px}" +
      ".f1l-n{font-size:24px;font-weight:700}.f1l-n a,.f1l td a{color:#2563eb;text-decoration:underline}.f1l-bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.f1l-bar .input{max-width:260px;margin-left:auto}" +
      ".f1l-card{padding:12px}.f1l-wrap{overflow:auto;max-height:560px;margin-top:8px}.f1l th.num,.f1l td.num{text-align:right}.f1l thead th{text-align:center;border:1px solid var(--border,#d5dbe5)}" +
      ".f1l thead{position:sticky;top:0;z-index:2}.f1l thead th{position:static}.f1l-t td{font-weight:700;background:var(--brand-soft,#eef3fb)}@media(max-width:700px){.f1l-tiles{grid-template-columns:repeat(2,minmax(0,1fr))}}";
    document.head.appendChild(st);
  }
  function build(s, root) {
    root.textContent = "";
    if (data[s] === "wait") { root.appendChild(el("div", "card muted", "Loading...")); return; }
    if (data[s].error) {
      var er = el("div", "card"), again = el("button", "btn btn-sm", "Try again"); er.setAttribute("role", "alert");
      er.appendChild(el("span", "", "The figures could not be loaded (" + data[s].error + "). ")); again.onclick = function () { delete data[s]; schedule(); };
      er.appendChild(again); root.appendChild(er); return;
    }
    var v = view(s), rows = data[s].data, base = [];
    if (s === "ref") { rows = rows.filter(function (r) { return r.split === v; }); base = [{ col: "REF_LEVEL", op: "eq", value: v }]; }
    var names = s === "ref" ? [1, 2, 3, 4, 5, 6].map(function (n) { return ["REF-0" + n, "REF-0" + n]; }) : s === "final" ? [["ALL", "ALL"], ["MONTH", "MONTH WISE"]] : [];
    var bar = el("div", "f1l-bar"), box = el("div", "f1l-root"), tiles = el("div", "f1l-tiles");
    names.forEach(function (n) {
      var b = el("button", "btn btn-sm" + (n[0] === v ? " btn-primary" : ""), n[1]); b.setAttribute("data-f1l-tab", n[0]); b.setAttribute("aria-pressed", String(n[0] === v));
      b.onclick = function () { var q = new URLSearchParams(location.search); q.set("v", n[0]); history.replaceState(history.state, "", location.pathname + "?" + q); schedule(); };
      bar.appendChild(b);
    });
    if (rows.length) bar.appendChild(el("span", "muted text-[12px]", "Data of " + String(rows[0].loaded_at || "").slice(0, 16).replace("T", " ") + ". Click a figure to open its articles."));
    if (v !== "MONTH") {
      var i = el("input", "input"); i.type = "search"; i.placeholder = "Search SUB-DIV / MAJ_CAT"; i.setAttribute("aria-label", i.placeholder); i.value = find;
      i.oninput = function () { find = i.value; tables(s, rows, base, box); }; bar.appendChild(i);
    }
    DIVS.forEach(function (d) {
      var c = el("section", "card"), n = 0; rows.forEach(function (r) { if (r.div === d) n += Number(r.ttl); });
      c.appendChild(el("div", "muted text-[12px]", "TTL " + d)); c.appendChild(num("div", n, s, base.concat(divf(d)))); c.appendChild(el("div", "muted text-[12px]", s === "ref" ? "NO OF REF ART" : "NO OF ART")); tiles.appendChild(c);
    });
    root.appendChild(bar); root.appendChild(tiles); root.appendChild(box); tables(s, rows, base, box);
  }
  function render() {
    queued = false;
    var s = stage(), main = document.querySelector("main"), old = document.querySelector("[data-f1l]");
    if (!s || !main) { if (old) old.remove(); if (main) main.classList.remove("f1l-on"); find = ""; return; }
    var hd = main.querySelector(":scope > div > header"); if (!hd) return;
    css(); main.classList.add("f1l-on");
    if (!data[s]) {
      data[s] = "wait";
      fetch("/api/v1/focus-one-liner/" + s, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
        .then(function (j) { data[s] = j; }).catch(function (e) { data[s] = { error: e.message }; }).then(schedule);
    }
    var sig = s + view(s) + (data[s] === "wait" ? "w" : data[s].error ? "e" : "d");
    if (old && old.getAttribute("data-f1l") === sig && old.previousElementSibling === hd) return;
    if (old) old.remove();
    var root = el("div", "f1l-root"); root.setAttribute("data-f1l", sig); build(s, root); hd.parentNode.insertBefore(root, hd.nextSibling);
  }
  function schedule() { if (!queued) { queued = true; setTimeout(render, 80); } }
  new MutationObserver(function () { if (stage() || document.querySelector("[data-f1l], main.f1l-on")) schedule(); }).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* ART MASTER CENTRAL GAP 1_LINER figure navigation (2026-12-22, user, MDM): report 05783bdc in ARTICLE MASTER > DASHBOARD.
   Layout, figures and pop-ups are unchanged; a figure now opens its detailed report, filtered to exactly the lines it counts
   (row + column + the page's DIV / SUB-DIV / MAJ CAT / TIME PERIOD picks):
   - rows 1-4 (GRID, RANGE SEG, ART 360) -> ARTICLE CREATION GAP REPORT (mdm-acg-gap)
   - row 5 (NOMINATED): keeps the row pop-up; so do SUB-DIV / MAJ CAT picks.
   COMPL %, zero figures and the text columns keep the row pop-up as well. Ctrl / middle click = new tab.
   SUB-DIV WISE tab (same day, user: "also want navigation on sub-div level"): one figure adds up several gaps, so the click first asks the
   dataset which gaps are behind it. All in one report -> that report opens; in more (nominated lines, open / closed) -> a small chooser lists
   each report with its line count (they add up to the figure). Row levels added by the user (DIV / PARAMETER / DEGREE) and Total work too. */
(function () {
  "use strict";
  var RID = "05783bdc-ed5d-415b-9b93-c1064730ba25", DS = "mdm_acg_central";
  var ACG = "/masters/view/mdm-acg-gap?sort=ART_CRTN_DT&dir=desc", NOM = "/masters/view/mdm-nominated-article?sort=ARTICLE_DATE&dir=desc";
  var KEYS = { "1": ["GRID"], "2": ["RSEG_GT", "RSEG_LT", "RSEG_NA"], "3": ["A360_LT_0_20", "A360_LT_21_50", "A360_LT_50"], "4": ["A360_GT_50"] };
  var OLD = ["GAP_TYPE", "in", ["OPENING (09-DEC-26)", "OPENING (17-DEC-26)"]], NEW = ["GAP_TYPE", "in", ["NEW", "REOPENED"]];
  var OPEN = ["ATR_STATUS", "eq", "OPEN"], CLOSED = ["ATR_STATUS", "eq", "CLOSED"];
  var COLS = {
    "MENS": [["DIV", "eq", "MENS"]], "LADIES": [["DIV", "eq", "LADIES"]], "KIDS": [["DIV", "eq", "KIDS"]], "GM": [["SEG", "eq", "GM"]],
    "TTL GAP LINE ITEM": [], "OPENING GAP LINE ITEM": [OLD], "OPENING CLOSED": [OLD, CLOSED], "OPENING BAL": [OLD, OPEN],
    "NEW": [NEW], "NEW CLOSED": [NEW, CLOSED], "NEW BAL": [NEW, OPEN]
  };
  // 23-Dec (user): the NOMINATED GAP / ATR reports hold only NO PO RAISED. The MIX FAB VDR lines are therefore not in them: row 5 keeps its pop-up of lines,
  // the SUB-DIV tab opens the NOMINATED ARTICLE REPORT on the article numbers.
  var NOM_COLS = {};
  var picked = [], queued = false;
  function on() { return location.pathname.replace(/\/$/, "") === "/reports/dynamic/" + RID; }
  // the page's own filters = those of the main table's last query
  var of = window.fetch;
  if (of) window.fetch = function (input, init) {
    try {
      var u = typeof input === "string" ? input : input && input.url;
      if (on() && u && /\/api\/v1\/bi\/query/.test(u) && init && typeof init.body === "string") {
        var b = JSON.parse(init.body);
        if (b.dataset === DS && (b.dims || []).join() === "desc,parameter") { picked = b.filters || []; schedule(); }
      }
    } catch (e) { /* not ours */ }
    return of.apply(this, arguments);
  };
  // TIME PERIOD = article creation date windows of the view (IST)
  function ymd(d) { return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2); }
  function dates(col, p) {
    var n = new Date(Date.now() + (330 + new Date().getTimezoneOffset()) * 60000), y = n.getFullYear(), m = n.getMonth(), d = n.getDate(), f;
    function back(k) { var last = new Date(y, m - k + 1, 0).getDate(); return new Date(y, m - k, Math.min(d, last) + 1); }
    switch (String(p).charAt(0)) {
      case "1": f = new Date(y, m, d); break;
      case "2": f = new Date(y, m, 1); break;
      case "3": f = new Date(y, m, d - 6); break;
      case "4": f = new Date(y, m, d - 13); break;
      case "5": f = back(1); break;
      case "6": f = back(3); break;
      case "7": f = back(6); break;
      case "8": f = back(12); break;
      case "9": return [];
      default: return null;
    }
    return [[col, "gte", ymd(f)], [col, "lte", ymd(new Date(y, m, d))]];
  }
  // page picks / row values [{dim, op, values}] -> report filters; null = the report cannot show exactly that
  function where(flt, nom) {
    var f = [];
    for (var i = 0; i < flt.length; i++) {
      var p = flt[i], v = p.values || (p.value !== undefined ? [p.value] : []);
      if (!v.length) continue;
      if (p.op && p.op !== "in" && p.op !== "eq") return null;
      var blank = v.length === 1 && (v[0] === null || v[0] === "");
      if (p.dim === "time_period") {
        var w = v.length === 1 ? dates(nom ? "ARTICLE_DATE" : "ART_CRTN_DT", v[0]) : null;
        if (!w) return null;
        f = f.concat(w);
      } else if (p.dim === "div" || p.dim === "lv_div") {
        if (blank) return null;
        if (nom) f.push(["DIVISION", "in", [].concat.apply([], v.map(function (x) { return [x, x.charAt(0) + x.slice(1).toLowerCase()]; }))]);
        else if (v.indexOf("GM") < 0) f.push(["DIV", "in", v]);
        else if (v.length === 1) f.push(["SEG", "eq", "GM"]);
        else return null;                                    // GM together with another DIV: the report has no such single filter
      } else if (!nom && (p.dim === "sub_div" || p.dim === "mj_cat")) {
        var c = p.dim === "sub_div" ? "SUB_DIV" : "FG_MAJ_CAT";
        f.push(blank ? [c, "empty"] : [c, "in", v]);
      } else return null;
    }
    return f;
  }
  function href(to, f) { return to + "&f=" + encodeURIComponent(JSON.stringify(f.map(function (x) { return { col: x[0], op: x[1], value: x[2] }; }))); }
  function link(row, head) {
    var nom = row === "5", spec = nom ? NOM_COLS[head] : COLS[head], w = spec && where(picked, nom);
    if (!w || (!nom && !KEYS[row])) return null;
    return nom ? href(spec[0], spec[1].concat(w)) : href(ACG, [["GAP_KEY", "in", KEYS[row]]].concat(spec, w));
  }
  function txt(el) { return (el.textContent || "").replace(/[▼▲▾▸↑↓⇅]/g, "").replace(/\s+/g, " ").trim(); }
  function target(td) {
    var tb = td.closest("table"), tr = td.parentNode, hr = tb && tb.tHead && tb.tHead.rows[tb.tHead.rows.length - 1];
    if (!hr || !tr.cells || hr.cells.length !== tr.cells.length || txt(hr.cells[0]).toUpperCase() !== "DESC") return null;
    var m = /^([1-5])\. /.exec(txt(tr.cells[0]));
    return m && /[1-9]/.test(txt(td)) ? link(m[1], txt(hr.cells[td.cellIndex]).toUpperCase()) : null;
  }
  /* ---------- SUB-DIV WISE tab: "Rows by" tree table ---------- */
  var MEAS = { t_mens: "MENS", t_ladies: "LADIES", t_kids: "KIDS", t_gm: "GM", ttl: "TTL GAP LINE ITEM", opening: "OPENING GAP LINE ITEM", opn_closed: "OPENING CLOSED",
               opn_balance: "OPENING BAL", "new": "NEW", new_closed: "NEW CLOSED", new_balance: "NEW BAL" };
  var GAPS = { "1": "GRID", "2": "RANGE SEG", "3": "ART 360 DIFF >0", "4": "ART 360 DIFF <50 & ABOVE" };
  function fiber(el) { for (var k in el) if (k.indexOf("__reactFiber") === 0) return el[k]; return null; }
  function rowCtx(tr) {                                       // same reading of the page as assets/pulse-drill.js (treeCtxOf)
    var path = null;
    for (var f = fiber(tr), i = 0; f && i < 12; i++, f = f.return) {
      if (path === null && typeof f.key === "string" && f.key.charAt(0) === "[") { try { path = JSON.parse(f.key); } catch (e) { /* not a path */ } }
      var p = f.memoizedProps;
      if (p && p.ctx && p.ctx.ds && Array.isArray(p.ctx.rows) && Array.isArray(p.path)) return Array.isArray(path) ? { ctx: p.ctx, path: path } : null;
    }
    return null;
  }
  function treeCell(td) {                                     // {m: measure, flt: filters behind the figure, label} or null
    if (!td.closest("table.data.tree") || !/[1-9]/.test(txt(td))) return null;
    var cf = fiber(td), m = cf && cf.return && cf.return.key;
    if (!MEAS[m]) return null;
    var tr = td.parentNode, rc = rowCtx(tr), path;
    if (rc) path = rc.path;
    else {
      if (!/^total$/i.test(txt(tr.cells[0]))) return null;
      for (var i = 0, rs = tr.parentNode.rows; i < rs.length && !rc; i++) if (rs[i] !== tr) rc = rowCtx(rs[i]);
      path = [];
    }
    if (!rc || rc.ctx.ds.code && rc.ctx.ds.code !== DS) return null;
    var base = (rc.ctx.filters || []).slice(), flt = base.slice();
    path.forEach(function (v, n) {
      var d = rc.ctx.rows[n];
      flt = flt.filter(function (x) { return x.dim !== d; }); flt.push({ dim: d, op: "in", values: [v] });
    });
    if (Array.isArray(rc.ctx.serverF) && rc.ctx.serverF.length) return null;   // column filters of the table: keep the pop-up
    return where(place(flt), false) ? { m: m, flt: flt, base: base, levels: rc.ctx.rows, path: path, label: path.map(function (x) { return x === null || x === "" ? "(blank)" : x; }).join(" › ") || "Total" } : null;
  }
  // PARAMETER / DEGREE picks and levels choose gaps, not report columns: the gaps found by the query stand for them
  function place(flt) { return flt.filter(function (x) { return x.dim !== "lv_param" && x.dim !== "lv_degree"; }); }
  // the gaps behind every row, read once per picks + row levels (a click must not wait for its own query)
  var ALL = Object.keys(MEAS), memo = {};
  function query(dims, flt) {
    var k = /(?:^|;\s*)pulse_csrf=([^;]+)/.exec(document.cookie);
    return of.call(window, "/api/v1/bi/query", { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": k ? decodeURIComponent(k[1]) : "" },
      body: JSON.stringify({ dataset: DS, dims: dims, measures: ALL, filters: flt, limit: 5000 }) })
      .then(function (r) { if (!r.ok) throw new Error("query " + r.status); return r.json(); })
      .then(function (j) { var d = j.data || j; if (d.truncated || d.rows.length >= 5000) throw new Error("too many rows"); return d.rows; });
  }
  function load(c) {
    var k = JSON.stringify([c.levels, c.base]), m = memo[k];
    if (m && Date.now() - m.t < 600000) return m.p;
    var nom = c.base.concat([{ dim: "desc", op: "in", values: ["5. NOMINATED ART"] }]);
    m = memo[k] = { t: Date.now(), p: Promise.all([query(c.levels.concat(["desc", "status"]), c.base), query(c.levels.concat(["art_no", "status"]), nom)]) };
    m.p.catch(function () { delete memo[k]; });
    return m.p;
  }
  function mine(c, rows) {                                    // rows of the clicked path with a value in the clicked column -> [a, status, value]
    var n = c.levels.length, at = n + 2 + ALL.indexOf(c.m);
    return rows.filter(function (r) { return Number(r[at]) > 0 && c.path.every(function (v, i) { return (r[i] === null ? "" : String(r[i])) === (v === null ? "" : String(v)); }); })
      .map(function (r) { return [r[n], r[n + 1], Number(r[at])]; });
  }
  function choices(c) {                                       // -> [{name, note, n, url}]
    return load(c).then(function (d) {
      var head = MEAS[c.m], keys = [], names = [], n = 0, open = 0, closed = 0;
      mine(c, d[0]).forEach(function (r) {
        var g = String(r[0]).charAt(0);
        if (g === "5") { if (r[1] === "OPEN") open += r[2]; else closed += r[2]; return; }
        if (!KEYS[g]) throw new Error("gap " + r[0]);
        n += r[2];
        if (names.indexOf(GAPS[g]) < 0) { names.push(GAPS[g]); keys = keys.concat(KEYS[g]); }
      });
      var out = n ? [{ name: "ARTICLE CREATION GAP REPORT", note: names.sort().join(", "), n: n, url: href(ACG, [["GAP_KEY", "in", keys]].concat(COLS[head], where(place(c.flt), false))) }] : [];
      if (!open && !closed) return out;
      var arts = mine(c, d[1]).map(function (r) { return String(r[0]); });
      if (closed || !arts.length || arts.length > 200) throw new Error("keep the pop-up of lines");   // closed = may no longer be nominated
      out.push({ name: "NOMINATED ARTICLE REPORT", note: "MIX FAB VDR - open", n: open, url: href(NOM, [["ARTICLE_NUMBER", "in", arts]]) });
      return out;
    });
  }
  function close() { var b = document.getElementById("cgn-box"); if (b) b.remove(); }
  function choose(c, list) {
    close();
    var bk = document.createElement("div"), box = document.createElement("div"), h = document.createElement("strong"); bk.id = "cgn-box";
    h.textContent = MEAS[c.m] + " - " + c.label; box.appendChild(h); bk.appendChild(box);
    list.forEach(function (o) {
      var a = document.createElement("a"), l = document.createElement("span"), s = document.createElement("small"), n = document.createElement("b");
      a.href = o.url; l.textContent = o.name; s.textContent = o.note; n.textContent = o.n.toLocaleString("en-IN"); l.appendChild(s); a.appendChild(l); a.appendChild(n); box.appendChild(a);
    });
    bk.addEventListener("mousedown", function (e) { if (e.target === bk) close(); });
    document.body.appendChild(bk); box.querySelector("a").focus();
  }
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
  window.addEventListener("popstate", close);
  var busy = false, pass = false;
  function goTree(td, c, tab) {
    if (busy) return;
    busy = true; td.style.opacity = ".5";
    choices(c).then(function (l) {
      if (!l.length) throw new Error("no lines");
      if (l.length > 1) choose(c, l); else if (tab) window.open(l[0].url, "_blank", "noopener"); else location.href = l[0].url;
    }).catch(function () { pass = true; try { td.click(); } finally { pass = false; } })   // fall back to the pop-up of lines
      .then(function () { busy = false; td.style.opacity = ""; });
  }
  function apply() {
    queued = false;
    if (!on()) return;
    if (!document.getElementById("cgn-css")) {
      var st = document.createElement("style"); st.id = "cgn-css";
      st.textContent = "td[data-cgn]{cursor:pointer;color:var(--brand,#1d4ed8);text-decoration:underline dotted}td[data-cgn]:hover{background:rgba(29,78,216,.1)}" +
        "#cgn-box{position:fixed;inset:0;z-index:9000;background:rgba(15,23,42,.45);display:flex;align-items:center;justify-content:center;padding:24px}" +
        "#cgn-box>div{background:var(--surface,#fff);border-radius:10px;border-top:3px solid var(--brand,#1d4ed8);box-shadow:0 20px 50px rgba(0,0,0,.3);padding:14px;width:min(460px,94vw);display:flex;flex-direction:column;gap:8px}" +
        "#cgn-box a{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:9px 12px;border:1px solid var(--border,#d1d5db);border-radius:8px;font-size:13px;color:var(--brand,#1d4ed8);text-decoration:none}" +
        "#cgn-box a:hover{background:rgba(29,78,216,.07)}#cgn-box small{display:block;color:var(--muted,#64748b)}";
      document.head.appendChild(st);
    }
    var first = null;
    document.querySelectorAll("main table tbody td").forEach(function (td) {
      var c = target(td) ? null : treeCell(td), yes = !!(c || target(td));
      if (c && !first) { first = c; load(c).catch(function () { /* asked again on click */ }); }
      if (yes !== td.hasAttribute("data-cgn")) { if (yes) td.setAttribute("data-cgn", ""); else td.removeAttribute("data-cgn"); }
    });
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 150); } }
  function go(e) {
    if (!on() || (e.type === "click" ? e.button !== 0 : e.button !== 1)) return;
    var td = e.target.closest ? e.target.closest("td[data-cgn]") : null, u = td && target(td), c = td && !u && !pass ? treeCell(td) : null;
    if (c) { e.preventDefault(); e.stopImmediatePropagation(); goTree(td, c, e.ctrlKey || e.metaKey || e.button === 1); return; }
    if (!u) return;
    e.preventDefault(); e.stopImmediatePropagation();        // window capture = before the row pop-up's own click
    if (e.ctrlKey || e.metaKey || e.button === 1) window.open(u, "_blank", "noopener"); else location.href = u;
  }
  window.addEventListener("click", go, true);
  window.addEventListener("auxclick", go, true);
  new MutationObserver(function () { if (on()) schedule(); }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  schedule();
})();

/* 19. RANGE SEG + GRID DASHBOARD FIGURE NAVIGATION (2026-12-18, user, MDM): "same way navigate the figure in GRID GAP and in RANGE SEGMENT
   report from dashboard to main report" (reference: MARGIN GAP 1_LINER d41d3eb3, section 11). Every tile / table figure opens the main
   (detailed) report of its block, filtered to that figure: row (DIV / SUB-DIV / MAJ CAT) + column meaning + the dashboard's own picks
   (DIV / SUB-DIV / MAJ CAT, TIME PERIOD = ARTICLE CREATION DATE windows as in the views and section 16).
   - RNG SEG 1_LINER (cf4ce43f) -> RNG SEG REPORT (mdm-rsa-all); RNG SEG GAP 1_LINER (5f865e03) -> RNG SEG GAP (mdm-rsa-all-gap):
     PO / SALE / NEW ART (PORTAL) = SOURCE contains PO / SALE / PORTAL; MENS / LADIES / KIDS tiles = DIV.
   - RNG SEG GAP ATR 1_LINER (42666d1a) -> RNG SEG GAP ATR (mdm-rsa-atr-all): OPENING / NEW = GAP_TYPE, CLOSED / BAL = ATR_STATUS.
   - GRID 1_LINER (645b8c34) -> GRID REPORT (mdm-pog-acg-grid-all): TD / MTD / YTD (01-Apr) = ARTICLE CREATION DATE.
   - MJ GRID GAP 1_LINER (02a0d5a2) -> MJ GRID GAP REPORT (mdm-pog-acg-grid); its OPENING / NEW / CLOSED / BAL figures -> MJ GRID GAP ATR.
   - MJ GRID GAP ATR 1_LINER (57934389) -> MJ GRID GAP ATR (mdm-pog-acg-grid-atr).
   GRID reports have one row per article x grid attribute, the dashboards count articles. An article is CLOSED there only when all its gap lines
   are, NEW only when none was open on 09-Dec: the report has no such filter, so the articles of those figures are looked up on click (up to 200). Ctrl / middle click = new tab.
   */
(function () {
  "use strict";
  var SRC = {
    PO: ["PO", "SALE + PO", "SALE + PO + PORTAL", "PO + PORTAL"],
    SALE: ["SALE", "SALE + PO", "SALE + PO + PORTAL", "SALE + PORTAL"],
    PORTAL: ["PORTAL", "SALE + PO + PORTAL", "PO + PORTAL", "SALE + PORTAL"]
  };
  function src(k) { return [["SOURCE", "in", SRC[k]]]; }
  var DIVT = { "MENS": [["DIV", "eq", "MENS"]], "LADIES": [["DIV", "eq", "LADIES"]], "KIDS": [["DIV", "eq", "KIDS"]] };
  function ext(a, b) { var o = {}, k; for (k in a) o[k] = a[k]; for (k in b) o[k] = b[k]; return o; }
  var RSA_ROW = { "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "MAJ_CAT" }, RSA_PICK = { div: "DIV", sub_div: "SUB_DIV", maj_cat: "MAJ_CAT" };
  var GRD_ROW = { "DIV": "DIV", "SUB-DIV": "SUB_DIV", "MAJ CAT": "FG_MAJ_CAT" }, GRD_PICK = { div: "DIV", sub_div: "SUB_DIV", mj_cat: "FG_MAJ_CAT" };
  var RSA_ATR = "/masters/view/mdm-rsa-atr-all?sort=ART_CRTN_DT&dir=desc", GRD_GAP = "/masters/view/mdm-pog-acg-grid?sort=SORT_KEY&dir=asc",
      GRD_ATR = "/masters/view/mdm-pog-acg-grid-atr?sort=ART_CRTN_DT&dir=desc";
  var OPN = ["GAP_TYPE", "eq", "OPENING (16-DEC-26)"], NEWT = ["GAP_TYPE", "eq", "NEW"], CL = ["ATR_STATUS", "eq", "CLOSED"], OP = ["ATR_STATUS", "eq", "OPEN"];
  var GOPN = ["GAP_TYPE", "in", ["OPENING (09-DEC-26)"]], GNEW = ["GAP_TYPE", "in", ["NEW", "REOPENED"]];
  function td() { return [["@D", "TD"]]; }
  var GRID_T = { "TD": [["@D", "TD"]], "MTD": [["@D", "MTD"]], "YTD": [["@D", "YTD"]], "ALL": [] };
  function gridGap(atrOnly) {
    var b = atrOnly ? null : GRD_GAP;
    var c = {
      "VAL NOT IN Z GRID (GAP ART)": { to: b, f: [["GAP_REMARKS", "eq", "NOT IN ZGRID"]] },
      "MJ NOT IN Z GRID (GAP ART)": { to: b, f: [["GAP_REMARKS", "eq", "MAJ_CAT NOT IN ZGRID MASTER"]] },
      "TTL GAP ART CNT": { to: b, f: [] },
      "OPENING GAP ART": { to: GRD_ATR, f: [GOPN] }, "OPENING CLOSED GAP ART": { to: GRD_ATR, f: [GOPN, CL], art: ["OPENING", "CLOSED"] }, "OPENING BAL GAP ART": { to: GRD_ATR, f: [GOPN, OP] },
      "NEW GAP ART": { to: GRD_ATR, f: [GNEW], art: ["NEW"] },
      "NEW CLOSED GAP ART": { to: GRD_ATR, f: [GNEW, CL], art: ["NEW", "CLOSED"] }, "NEW BAL GAP ART": { to: GRD_ATR, f: [GNEW, OP], art: ["NEW", "OPEN"] }
    };
    var t = { "TD GAP ART CNT": { to: b, f: GRID_T.TD }, "MTD GAP ART CNT": { to: b, f: GRID_T.MTD }, "YTD GAP ART CNT": { to: b, f: GRID_T.YTD },
              "LAST 2 YEAR GAP ART CNT": { to: b, f: [] } };
    return { cols: c, tiles: t };
  }
  var GG = gridGap(false), GA = gridGap(true);
  var C = {
    "cf4ce43f-11b2-4997-9d19-fa1baa351002": { ds: "mdm_rsa_all", base: "/masters/view/mdm-rsa-all?sort=ART_CRTN_DT&dir=desc", row: RSA_ROW, pick: RSA_PICK, dt: "ART_CRTN_DT",
      cols: { "PO ART": src("PO"), "SALE ART": src("SALE"), "NEW ART (PORTAL)": src("PORTAL"), "TTL ARTICLE CNT": [] },
      tiles: ext({ "TTL ARTICLE CNT": [] }, DIVT) },
    "5f865e03-c6d2-45ac-949a-4b3392eebed9": { ds: "mdm_rsa_all_gap", base: "/masters/view/mdm-rsa-all-gap?sort=ART_CRTN_DT&dir=desc", row: RSA_ROW, pick: RSA_PICK, dt: "ART_CRTN_DT",
      cols: { "PO ART GAP": src("PO"), "SALE ART GAP": src("SALE"), "NEW ART GAP (PORTAL)": src("PORTAL"), "TTL SEG GAP ART CNT": [] },
      tiles: ext({ "TTL SEG GAP ART": [] }, DIVT) },
    "42666d1a-5825-4216-bc79-bda0bcde2a49": { ds: "mdm_rsa_atr_all", base: RSA_ATR, row: RSA_ROW, pick: RSA_PICK, dt: "ART_CRTN_DT",
      cols: { "TTL GAP ART CNT": [], "OPENING GAP CNT": [OPN], "OPENING CLOSED": [OPN, CL], "OPENING BAL": [OPN, OP],
              "NEW GAP": [NEWT], "NEW CLOSED": [NEWT, CL], "NEW BAL": [NEWT, OP] },
      tiles: ext({ "TTL GAP ART (ATR)": [] }, DIVT) },
    "645b8c34-9180-4c2f-9dfe-f52a6df97783": { ds: "mdm_acg_grid_all", base: "/masters/view/mdm-pog-acg-grid-all?sort=SORT_KEY&dir=asc", row: GRD_ROW, pick: GRD_PICK, dt: "ART_CRTN_DT",
      cols: { "TD ART CREATED": GRID_T.TD, "MTD ART CREATED": GRID_T.MTD, "YTD ARTICLE": GRID_T.YTD, "LAST 2 YEAR ART CREATED": [] },
      tiles: { "TD ART CREATED": GRID_T.TD, "MTD ART CREATED": GRID_T.MTD, "YTD ARTICLE": GRID_T.YTD, "LAST 2 YEAR ART CREATED": [] } },
    "02a0d5a2-743a-4c5c-8457-c15a95918691": { ds: "mdm_acg_atr", base: GRD_GAP, row: GRD_ROW, pick: GRD_PICK, dt: "ART_CRTN_DT", cols: GG.cols, tiles: GG.tiles },
    "57934389-65de-4e83-8a40-5b9f15b56cca": { ds: "mdm_acg_atr", base: GRD_ATR, row: GRD_ROW, pick: GRD_PICK, dt: "ART_CRTN_DT", cols: GA.cols, tiles: GA.tiles }
  };
  var RX = /^\/reports\/dynamic\/([0-9a-f-]{36})\/?$/, Q = {}, queued = false, DS = {};
  for (var k in C) DS[C[k].ds + "|" + k] = k;
  function rid() { var m = RX.exec(location.pathname); return m && C[m[1]] ? m[1] : null; }
  var of = window.fetch;
  if (of) window.fetch = function (input, init) {
    try {
      var url = typeof input === "string" ? input : input && input.url, r = rid();
      if (r && url && /\/api\/v1\/bi\/query/.test(url) && init && typeof init.body === "string") {
        var b = JSON.parse(init.body);
        if (b.dataset === C[r].ds && b.dims && b.dims.length) Q[r] = b.filters || [];
      }
    } catch (e) { /* not ours */ }
    return of.apply(this, arguments);
  };
  // dates (IST), same windows as the views (TD / MTD / YTD from 01-Apr) and section 16 (TIME PERIOD)
  function today() { var n = new Date(Date.now() + (330 + new Date().getTimezoneOffset()) * 60000); return new Date(n.getFullYear(), n.getMonth(), n.getDate()); }
  function ymd(d) { return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2); }
  function addM(d, m) { var x = new Date(d.getFullYear(), d.getMonth() + m, 1), last = new Date(x.getFullYear(), x.getMonth() + 1, 0).getDate(); x.setDate(Math.min(d.getDate(), last)); return x; }
  function win(p) {
    var t = today(), f;
    switch (p) {
      case "TD": case "1. TD": f = t; break;
      case "MTD": case "2. MTD": f = new Date(t.getFullYear(), t.getMonth(), 1); break;
      case "YTD": f = new Date(t.getMonth() < 3 ? t.getFullYear() - 1 : t.getFullYear(), 3, 1); break;
      case "3. LAST 1 WEEK": f = new Date(t.getFullYear(), t.getMonth(), t.getDate() - 6); break;
      case "4. FORTNIGHTLY": f = new Date(t.getFullYear(), t.getMonth(), t.getDate() - 13); break;
      case "5. LAST 1 MONTH": f = addM(t, -1); f.setDate(f.getDate() + 1); break;
      case "6. LAST 3 MONTH": f = addM(t, -3); f.setDate(f.getDate() + 1); break;
      case "7. LAST 6 MONTH": f = addM(t, -6); f.setDate(f.getDate() + 1); break;
      case "8. LAST 1 YEAR": f = addM(t, -12); f.setDate(f.getDate() + 1); break;
      default: return null;
    }
    return ymd(f) === ymd(t) ? [[null, "eq", ymd(t)]] : [[null, "gte", ymd(f)], [null, "lte", ymd(t)]];
  }
  function dates(dt, p) { var w = win(p); return w ? w.map(function (x) { return [dt, x[1], x[2]]; }) : []; }
  function picks(r) {
    var c = C[r], out = [];
    (Q[r] || []).forEach(function (f) {
      var v = f.values || (f.value !== undefined ? [f.value] : []);
      if (!v.length || (f.op && f.op !== "in")) return;
      if (f.dim === "time_period") { out = out.concat(dates(c.dt, String(v[0]))); return; }
      var col = c.pick[f.dim];
      if (col) out.push([col, v.length > 1 ? "in" : "eq", v.length > 1 ? v : v[0]]);
    });
    return out;
  }
  function url(r, spec, rowPairs) {
    var c = C[r], to = c.base, f = spec;
    if (!Array.isArray(spec)) { to = spec.to || c.base; f = spec.f; }
    var pairs = [];
    f.forEach(function (p) { if (p[0] === "@D") pairs = pairs.concat(dates(c.dt, p[1])); else pairs.push(p); });
    var all = picks(r).concat(rowPairs, pairs), seen = {}, j = [];
    // a row / column value replaces the same column's page pick
    var own = {}; rowPairs.concat(pairs).forEach(function (p) { if (p[1] === "eq" || p[1] === "in") own[p[0]] = 1; });
    all.forEach(function (p, i) {
      if (i < all.length - rowPairs.length - pairs.length && own[p[0]] && (p[1] === "eq" || p[1] === "in")) return;
      var key = JSON.stringify(p); if (seen[key]) return; seen[key] = 1;
      j.push({ col: p[0], op: p[1], value: p[2] });
    });
    return to + (j.length ? "&f=" + encodeURIComponent(JSON.stringify(j)) : "");
  }
  function norm(t) { return (t || "").replace(/[▼▲▾▸↑↓⇅]/g, "").replace(/\s+/g, " ").trim().toUpperCase(); }
  function zero(t) { return !/[1-9]/.test(t || ""); }
  // bottom-most heading per column (banded headings: rowspan / colspan)
  function heads(tb) {
    var out = [], rows = tb.tHead ? tb.tHead.rows : [], taken = [];
    for (var r = 0; r < rows.length; r++) {
      var col = 0;
      for (var i = 0; i < rows[r].cells.length; i++) {
        var th = rows[r].cells[i];
        while (taken[r] && taken[r][col]) col++;
        var cs = th.colSpan || 1, rs = th.rowSpan || 1, t = norm(th.textContent);
        for (var a = 0; a < cs; a++) {
          for (var b = 0; b < rs; b++) { taken[r + b] = taken[r + b] || []; taken[r + b][col + a] = 1; }
          if (cs === 1 || r === rows.length - 1) out[col + a] = t; else if (out[col + a] === undefined) out[col + a] = t;
        }
        col += cs;
      }
    }
    return out;
  }
  // the levels of a "Rows by" row ([col, op, value]) from the page itself (as assets/pulse-drill.js treeCtxOf); null = not readable
  function rowOf(tr, pick) {
    var f = null, path = null, k, i;
    if (/^total$/i.test((tr.cells[0].textContent || "").trim())) return [];
    for (k in tr) if (k.indexOf("__reactFiber") === 0) { f = tr[k]; break; }
    for (i = 0; f && i < 12; i++, f = f.return) {
      if (path === null && typeof f.key === "string" && f.key.charAt(0) === "[") { try { path = JSON.parse(f.key); } catch (e) { /* not a path */ } }
      var p = f.memoizedProps;
      if (p && p.ctx && Array.isArray(p.ctx.rows) && Array.isArray(p.path)) {
        if (!Array.isArray(path) || (p.ctx.serverF || []).length || path.some(function (_, n) { return !pick[p.ctx.rows[n]]; })) return null;
        return path.map(function (v, n) { return v === null || v === "" ? [pick[p.ctx.rows[n]], "empty"] : [pick[p.ctx.rows[n]], "eq", v]; });
      }
    }
    return null;
  }
  function css() {
    if (document.getElementById("rgn-css")) return;
    var st = document.createElement("style"); st.id = "rgn-css";
    st.textContent = "td[data-rgn]{cursor:pointer;color:#2563eb;text-decoration:underline}td[data-rgn]:hover{background:#eff6ff}section[data-rgn]{cursor:pointer}section[data-rgn]:hover{box-shadow:0 0 0 2px #93c5fd}";
    document.head.appendChild(st);
  }
  function mark(el, u) {
    if (u) { if (el.getAttribute("data-rgn") !== u) { el.setAttribute("data-rgn", u); el.title = "Open the main report"; } }
    else if (el.hasAttribute("data-rgn")) el.removeAttribute("data-rgn");
  }
  // figure counted per article (spec.art = [ART_GAP_TYPE, ART_GAP_STATUS]) -> the same report, limited to exactly those articles
  function exact(td) {
    var r = rid(), c = C[r], u = td.getAttribute("data-rgn"), spec = td.closest("table") && c.cols[heads(td.closest("table"))[td.cellIndex]];
    var rp = spec && spec.art ? rowOf(td.parentNode, c.pick) : null;
    if (!rp || rp.some(function (x) { return x[1] !== "eq"; })) return Promise.resolve(u);
    var dimOf = {}, own = {}, d; for (d in c.pick) dimOf[c.pick[d]] = d;
    var flt = rp.map(function (x) { own[dimOf[x[0]]] = 1; return { dim: dimOf[x[0]], op: "in", values: [x[2]] }; });
    flt = (Q[r] || []).filter(function (x) { return !own[x.dim] && x.dim !== "gap_key"; }).concat(flt, [{ dim: "gap_key", op: "in", values: ["GRID"] }, { dim: "art_gap_type", op: "in", values: [spec.art[0]] }]);
    if (spec.art[1]) flt.push({ dim: "art_gap_status", op: "in", values: [spec.art[1]] });
    var k = /(?:^|;\s*)pulse_csrf=([^;]+)/.exec(document.cookie);
    return of.call(window, "/api/v1/bi/query", { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": k ? decodeURIComponent(k[1]) : "" },
      body: JSON.stringify({ dataset: c.ds, dims: ["art_no"], measures: ["ttl"], filters: flt, limit: 201 }) })
      .then(function (x) { return x.ok ? x.json() : null; })
      .then(function (j) {
        var a = j ? (j.data || j).rows.map(function (x) { return Number(x[0]); }) : [];
        return a.length && a.length <= 200 ? spec.to + "&f=" + encodeURIComponent(JSON.stringify([{ col: "ART_NO", op: "in", value: a }])) : u;
      }).catch(function () { return u; });
  }
  function apply() {
    queued = false;
    var r = rid(); if (!r) return;
    var c = C[r]; css();
    document.querySelectorAll("main table.data").forEach(function (tb) {
      var h = heads(tb); if (!h.length) return;
      var rows = tb.tBodies[0] ? tb.tBodies[0].rows : [];
      for (var i = 0; i < rows.length; i++) {
        var cells = rows[i].cells, rp = cells.length ? rowOf(rows[i], c.pick) : null;
        for (var j = 1; j < cells.length; j++) {
          var spec = c.cols[h[j]];
          mark(cells[j], spec && rp && !zero(cells[j].textContent) ? url(r, spec, rp) : null);
        }
      }
    });
    document.querySelectorAll("main section.card").forEach(function (cd) {
      if (cd.querySelector("table")) return;
      var tl = cd.querySelector(".font-semibold"), t = tl ? norm(tl.textContent) : "", spec = c.tiles[t];
      var val = (cd.textContent || "").replace(tl ? tl.textContent : "", "").split("Company")[0];
      mark(cd, spec && !zero(val) ? url(r, spec, []) : null);
    });
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 150); } }
  function go(e) {
    if (!rid()) return;
    var el = e.target.closest ? e.target.closest("[data-rgn]") : null;
    if (!el || (e.type === "click" && e.button !== 0) || (e.type === "auxclick" && e.button !== 1)) return;
    e.preventDefault(); e.stopImmediatePropagation();
    apply();   // picks may have changed since the cell was marked
    var tab = e.ctrlKey || e.metaKey || e.button === 1;
    exact(el).then(function (u) { if (tab) window.open(u, "_blank", "noopener"); else location.href = u; });
  }
  window.addEventListener("click", go, true);      // before the pop-up of assets/pulse-drill.js
  window.addEventListener("auxclick", go, true);
  new MutationObserver(function () { if (rid()) schedule(); }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* 20. ARTICLE 360 DEGREE FIGURE NAVIGATION (2026-12-23, user, MDM): "navigation with article 360 degree one liner with atr".
   Every table / tile figure opens the main report, filtered to exactly the lines behind it (row + column + the page's own picks):
   - ARTICLE 360 DEGREE DSHBRD (36c730a8) -> ARTICLE 360 DEGREE - 1_LINER (mdm-art360-one-liner): LD / LAST 7 / MTD = CRTN_DT up to yesterday IST.
   - ARTICLE 360 DEGREE GAP DSHBRD (4b8b84a2) -> its gap line items (mdm-art360-gap-lines, same view as the dashboard). The GAP - 1_LINER report
     holds only gaps above Rs 50, the dashboard counts every gap.
   - ARTICLE 360 DEGREE GAP ATR DSHBRD (3be281c1) -> RECTIFIED = GAP ATR - 1_LINER (mdm-art360-gap-atr); OPEN GAPS of today = GAP - 1_LINER
     (mdm-art360-gap; older days are only stored as counts, so they are not linked); FOUND = still open + rectified, in two reports:
     a small box shows both with their counts when both have lines.
   A pick the report has no filter for -> the figure keeps its pop-up. Ctrl / middle click = new tab. */
(function () {
  "use strict";
  var REP = "36c730a8-e4b0-45a8-b855-8bae7703a5d7", GAP = "4b8b84a2-107d-483a-8637-f44b800afe24", ATR = "3be281c1-4e36-458b-b7af-138bb9b759d9";
  var TO = { one: "mdm-art360-one-liner?sort=SORT_KEY&dir=asc", lines: "mdm-art360-gap-lines?sort=CRTN_DT&dir=desc",
             gap: "mdm-art360-gap?sort=PRIORITY_RANK&dir=asc", atr: "mdm-art360-gap-atr?sort=RESOLVED_ON&dir=desc" };
  var RX = /^\/reports\/dynamic\/([0-9a-f-]{36})\/?$/, ACT = ["GAP_TYPE", "eq", "2. ACT VS VDR COST"], queued = false;
  function rid() { var m = RX.exec(location.pathname); return m && (m[1] === REP || m[1] === GAP || m[1] === ATR) ? m[1] : null; }
  function day(n) { return new Date(Date.now() + 330 * 60000 - n * 86400000).toISOString().slice(0, 10); }
  function since(f) { var e = day(1); return [["CRTN_DT", "gte", f], ["CRTN_DT", "lte", e]]; }
  function month(col, v) {
    var m = /^(\d{4})-(\d{2})/.exec(String(v)); if (!m) return null;
    return [[col, "gte", m[0] + "-01"], [col, "lte", new Date(Date.UTC(+m[1], +m[2], 0)).toISOString().slice(0, 10)]];
  }
  // measure -> filters; null / missing = no link
  function OLD(k, st) { return [["OLD_NEW", "eq", k]].concat(st ? [["STATUS", "eq", st]] : []); }
  function measure(r, m) {
    var e = day(1), w = { ld: [["CRTN_DT", "eq", e]], d7: since(day(7)), mtd: since(e.slice(0, 8) + "01") };
    if (r === REP) return { ld_arts: w.ld, d7_arts: w.d7, mtd_arts: w.mtd, arts: [] }[m];
    return { mens: [["DIV", "eq", "MENS"]], ladies: [["DIV", "eq", "LADIES"]], kids: [["DIV", "eq", "KIDS"]], gm: [["DIV", "eq", "GM"]], ttl: [],
      opening: OLD("OPENING"), opn_closed: OLD("OPENING", "CLOSED"), opn_bal: OLD("OPENING", "OPEN"),
      "new": OLD("NEW"), new_closed: OLD("NEW", "CLOSED"), new_bal: OLD("NEW", "OPEN"),
      t_ld: w.ld, t_7d: w.d7, t_mtd: w.mtd,
      t_ytd: [["CRTN_DT", "gte", (+e.slice(5, 7) >= 4 ? +e.slice(0, 4) : +e.slice(0, 4) - 1) + "-04-01"]] }[m];
  }
  // page picks / row values [{dim, op, values}] -> report filters; null = the report cannot show exactly that
  var CREATED = { div: "DIV", sub_div: "SUB_DIV", fg_maj: "FG_MAJ", crtn_date: "CRTN_DT", time_period: "TIME_PERIOD", degree: "DEGREE", diff_degree: "DIFF_V", old_new: "OLD_NEW", status: "STATUS" };
  var RESOLVED = { div: "DIV", gap_band: "BAND_WHEN_FOUND", atr_type: "ATR_TYPE", event_date: "RESOLVED_ON", gap_type: "GAP_TYPE", diff_degree: "DIFF_WHEN_FOUND" };
  var OPENED = { div: "DIV", gap_band: "GAP_BAND", event_date: "GAP_FOUND_ON", gap_type: "GAP_TYPE", diff_degree: "ACT_VDR_DIFF" };
  // DEGREE = VDR COST - ACT V2, less than (-) / greater than (+): the reports show the difference itself, so filter that column
  var DEGREE = { 1: [["lt", "0"], ["gte", "-20"]], 2: [["lt", "-20"], ["gte", "-50"]], 3: [["lt", "-50"]], 4: [["gt", "0"], ["lte", "20"]], 5: [["gt", "20"], ["lte", "50"]], 6: [["gt", "50"]],
                 7: [["eq", "0"]], 8: [["empty"]] };
  function where(flt, cols, dt) {
    var out = [];
    for (var i = 0; i < flt.length; i++) {
      var p = flt[i], v = p.values || (p.value !== undefined ? [p.value] : []), c = cols[p.dim];
      if (!v.length) continue;
      if (p.dim === "diff_degree") {
        var g = v.length === 1 && c && DEGREE[String(v[0]).charAt(0)];
        if (!g) return null;
        g.forEach(function (x) { out.push([c].concat(x)); }); continue;
      }
      if (p.op && p.op !== "in" && p.op !== "eq") return null;
      if (p.dim === "crtn_month" || p.dim === "event_month") {
        var w = v.length === 1 ? month(dt, v[0]) : null;
        if (!w) return null;
        out = out.concat(w); continue;
      }
      if (!c) return null;
      if (v.length === 1 && (v[0] === null || v[0] === "")) out.push([c, "empty"]);
      else out.push([c, v.length > 1 ? "in" : "eq", v.length > 1 ? v : v[0]]);
    }
    return out;
  }
  function href(to, f) {
    var seen = {}, j = [];
    f.forEach(function (x) { var k = JSON.stringify(x); if (!seen[k]) { seen[k] = 1; j.push({ col: x[0], op: x[1], value: x[2] }); } });
    return "/masters/view/" + TO[to] + (j.length ? "&f=" + encodeURIComponent(JSON.stringify(j)) : "");
  }
  // -> [url] or [open url, rectified url]
  function links(r, m, flt) {
    var w;
    if (r !== ATR) {
      var spec = measure(r, m);
      w = spec && where(flt, CREATED, "CRTN_DT");
      if (!w) return null;
      if (r === GAP && !flt.some(function (x) { return x.dim === "time_period" && (x.values || []).length; })) w.unshift(["TIME_PERIOD", "eq", "9. ALL"]);
      return [href(r === REP ? "one" : "lines", w.concat(spec))];
    }
    var ev = flt.filter(function (x) { return x.dim === "event"; })[0], f = flt.filter(function (x) { return x.dim !== "event"; });
    var res = { res: [], tdres: [["IS_TD_RES", "eq", "Y"]], mtdres: [["IS_MTD_RES", "eq", "Y"]] }[m];
    if (res) return (w = where(f, RESOLVED, "RESOLVED_ON")) ? [href("atr", [ACT].concat(w, res))] : null;
    if (m === "found" && !ev) {
      if (f.some(function (x) { return x.dim === "atr_type"; })) return null;
      var a = where(f, OPENED, "GAP_FOUND_ON"), b = where(f, ext(RESOLVED, { event_date: "GAP_FOUND_ON" }), "GAP_FOUND_ON");
      return a && b ? [href("gap", [ACT].concat(a)), href("atr", [ACT].concat(b))] : null;
    }
    if (m === "open" || m === "oart") {                      // the day's snapshot: only today's lines can be listed
      var today = f.some(function (x) { return x.dim === "event_date" && x.values.length === 1 && x.values[0] === day(0); });
      w = today && where(f.filter(function (x) { return x.dim !== "event_date" && x.dim !== "event_month"; }), OPENED, "GAP_FOUND_ON");
      return w ? [href("gap", [ACT].concat(w))] : null;
    }
    return null;
  }
  function ext(a, b) { var o = {}, k; for (k in a) o[k] = a[k]; for (k in b) o[k] = b[k]; return o; }
  function txt(el) { return (el.textContent || "").replace(/[▼▲▾▸↑↓⇅]/g, "").replace(/\s+/g, " ").trim(); }
  function fiber(el) { for (var k in el) if (k.indexOf("__reactFiber") === 0) return el[k]; return null; }
  function up(el, n, test) { for (var f = fiber(el), i = 0; f && i < n; i++, f = f.return) { var p = f.memoizedProps; if (p && typeof p === "object" && test(p)) return p; } return null; }
  function visual(el) { return up(el, 30, function (p) { return p.v && p.v.type && p.ds && Array.isArray(p.filters); }); }
  function rowPath(tr) {                                      // levels of a "Rows by" row; [] = Total (as assets/pulse-drill.js treeCtxOf)
    if (/^total$/i.test(txt(tr.cells[0]))) return { rows: [], path: [] };
    var path = null;
    for (var f = fiber(tr), i = 0; f && i < 12; i++, f = f.return) {
      if (path === null && typeof f.key === "string" && f.key.charAt(0) === "[") { try { path = JSON.parse(f.key); } catch (e) { /* not a path */ } }
      var p = f.memoizedProps;
      if (p && p.ctx && Array.isArray(p.ctx.rows) && Array.isArray(p.path)) return Array.isArray(path) && !(p.ctx.serverF || []).length ? { rows: p.ctx.rows, path: path } : null;
    }
    return null;
  }
  function put(flt, dim, v) { return flt.filter(function (x) { return x.dim !== dim; }).concat([{ dim: dim, op: "in", values: [v] }]); }
  function cellLinks(td) {
    var r = rid(), tb = td.closest("table.data"), tr = td.parentNode;
    if (!r || !tb || !td.cellIndex || !/[1-9]/.test(txt(td))) return null;
    var p = visual(td); if (!p) return null;
    var flt = p.filters.slice(), m;
    if (tb.classList.contains("tree")) {
      var cf = fiber(td), rp = rowPath(tr); m = cf && cf.return && cf.return.key;
      if (!rp) return null;
      rp.path.forEach(function (v, n) { flt = put(flt, rp.rows[n], v); });
    } else {
      var hd = tb.tHead.rows[tb.tHead.rows.length - 1].cells, key = {};
      p.ds.dimensions.concat(p.ds.measures).forEach(function (x) { key[x.label.replace(/\s+/g, " ").trim()] = x.key; });
      if (hd.length !== tr.cells.length) return null;
      m = key[txt(hd[td.cellIndex])];
      for (var i = 0; i < hd.length; i++) { var d = key[txt(hd[i])]; if ((p.v.dims || []).indexOf(d) >= 0) flt = put(flt, d, txt(tr.cells[i])); }
    }
    return links(r, m, flt);
  }
  function tileLinks(cd) {
    var r = rid(), p = r && visual(cd.firstElementChild || cd);
    if (!p || p.v.type !== "kpi") return null;
    var t = cd.querySelector(".font-semibold"), v = (cd.textContent || "").replace(t ? t.textContent : "", "").split("Company")[0];
    return /[1-9]/.test(v) ? links(r, p.v.measures[0], p.filters) : null;
  }
  function css() {
    if (document.getElementById("a3n-css")) return;
    var st = document.createElement("style"); st.id = "a3n-css";
    st.textContent = "td[data-a3n]{cursor:pointer;color:#2563eb;text-decoration:underline}td[data-a3n]:hover{background:#eff6ff}section[data-a3n]{cursor:pointer}section[data-a3n]:hover{box-shadow:0 0 0 2px #93c5fd}" +
      "#a3n-box{position:fixed;z-index:9999;background:var(--surface,#fff);color:var(--text,#1d2733);border:1px solid var(--border,#cbd5e1);border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.18);padding:6px;font-size:12px}" +
      "#a3n-box a{display:flex;justify-content:space-between;gap:18px;padding:6px 10px;border-radius:6px;color:#2563eb;text-decoration:none}#a3n-box a:hover{background:#eff6ff}";
    document.head.appendChild(st);
  }
  function mark(el, l) {
    var v = l ? l.join("\n") : null;
    if (v) { if (el.getAttribute("data-a3n") !== v) { el.setAttribute("data-a3n", v); el.title = "Open the main report"; } }
    else if (el.hasAttribute("data-a3n")) { el.removeAttribute("data-a3n"); el.removeAttribute("title"); }
  }
  function apply() {
    queued = false;
    if (!rid()) { shut(); return; }
    css();
    document.querySelectorAll("main table.data tbody td").forEach(function (td) { mark(td, cellLinks(td)); });
    if (rid() === ATR) document.querySelectorAll("main table.data tbody tr").forEach(function (tr) {   // daily open counts are stored without a degree: an all-0 row
      var x = tr.cells[0] && txt(tr.cells[0]) === "7. DAILY OPEN COUNT (NOT SPLIT)" ? "none" : ""; if (tr.style.display !== x) tr.style.display = x;
    });
    document.querySelectorAll("main section.card").forEach(function (cd) { if (!cd.querySelector("table")) mark(cd, tileLinks(cd)); });
  }
  function shut() { var b = document.getElementById("a3n-box"); if (b) b.remove(); }
  function count(u) {
    var q = new URL(u, location.href), code = q.pathname.split("/").pop();
    return fetch("/api/v1/masters/" + code + "/rows?limit=1&filters=" + encodeURIComponent(q.searchParams.get("f") || "[]"), { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) { var t = j.total !== undefined ? j.total : (j.data || {}).total !== undefined ? j.data.total : (j.meta || {}).total; if (t === undefined) throw new Error("no total"); return t; });
  }
  function open(u, tab) { if (tab) window.open(u, "_blank", "noopener"); else location.href = u; }
  function choose(el, us, tab) {
    var at = el.getBoundingClientRect();
    Promise.all(us.map(count)).catch(function () { return null; }).then(function (n) {
      if (n && !n[1]) return open(us[0], tab);
      if (n && !n[0]) return open(us[1], tab);
      shut();
      var b = document.createElement("div"); b.id = "a3n-box";
      ["STILL OPEN - GAP 1_LINER", "RECTIFIED - GAP ATR 1_LINER"].forEach(function (t, i) {
        var a = document.createElement("a"), s = document.createElement("span"), c = document.createElement("b");
        a.href = us[i]; s.textContent = t; c.textContent = n ? Number(n[i]).toLocaleString("en-IN") : ""; a.appendChild(s); a.appendChild(c); b.appendChild(a);
      });
      document.body.appendChild(b);
      b.style.left = Math.max(8, Math.min(at.left, innerWidth - b.offsetWidth - 8)) + "px";
      b.style.top = Math.max(8, Math.min(at.bottom + 4, innerHeight - b.offsetHeight - 8)) + "px";
    });
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 150); } }
  function go(e) {
    var box = e.target.closest && e.target.closest("#a3n-box"); if (box) return;
    shut();
    if (!rid()) return;
    var el = e.target.closest ? e.target.closest("[data-a3n]") : null;
    if (!el || (e.type === "click" && e.button !== 0) || (e.type === "auxclick" && e.button !== 1)) return;
    var l = el.tagName === "TD" ? cellLinks(el) : tileLinks(el);   // the picks as they are now
    if (!l) return;
    e.preventDefault(); e.stopImmediatePropagation();
    var tab = e.ctrlKey || e.metaKey || e.button === 1;
    if (l.length > 1) choose(el, l, tab); else open(l[0], tab);
  }
  window.addEventListener("click", go, true);                 // before the pop-up of assets/pulse-drill.js
  window.addEventListener("auxclick", go, true);
  window.addEventListener("keydown", function (e) { if (e.key === "Escape") shut(); }, true);
  new MutationObserver(function () { if (rid()) schedule(); }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* 21. RANGE SEG report tabs (2026-12-23, user, MDM): MENS / LADIES / KIDS / GM above the table of RNG SEG REPORT, GAP and GAP ATR, same look as the
   REF ART level tabs. MENS, LADIES, GM = generic articles, KIDS = variant articles. MENS / LADIES / KIDS = DIV filter on mdm-rsa-all | -all-gap | -atr-all;
   GM has its own masters (mdm-rsa-gm | -gm-gap | -gm-atr). SOURCE and other filters are kept; SUB-DIV / MAJ CAT differ per tab, so they are cleared.
   Default sort = ART CRTN DT, latest first: also when a report is opened by its old links (DIV or GAP OPEN DT, desc); a sort picked on the page is kept.
   FULL VIEW / EXIT FULL VIEW button at the right end of the tabs (same switch as the FULL VIEW block). */
(function () {
  "use strict";
  var APP = ["mdm-rsa-all", "mdm-rsa-all-gap", "mdm-rsa-atr-all"], GM = ["mdm-rsa-gm", "mdm-rsa-gm-gap", "mdm-rsa-gm-atr"];
  var APM = "mdm-app-article-master";   // APP ARTICLE MASTER (24-Dec user): MENS / LADIES / KIDS as in NOMINATED, no GM
  var BIG = /^mdm-big-size(-gap|-atr)?$/;   // BIG SIZE REPORT / GAP / ATR (30-Dec user): MENS / LADIES as in NOMINATED, no KIDS, no GM
  var NOM = ["mdm-nominated-article", "mdm-nom-art-gap", APM, "mdm-big-size", "mdm-big-size-gap", "mdm-big-size-atr"];   // NOMINATED ARTICLE REPORT + GAP REPORT (23-Dec user): MENS / LADIES / KIDS on its DIVISION column, no GM
  var GRD = /^bm-grid-(raw|compile|m-.+)$/;   // MJ TO ALL GRID masters + COMPILE MJ GRID (24-Dec user): MENS / LADIES / KIDS = DIVISION, GM = SEG GM (all GM divisions)
  var PRD = "bm-product-app";   // LOB TO MJ > APP PRODUCT MASTER (24-Dec user): MENS / LADIES / KIDS = DIV
  var CMP = /^mdm-pog-cmp-art-(stch|vadd|facc)(-old)?$/;   // COMPONENT STCH / V.ADD / F-ACC ART MASTER (28-Dec user): NEW = MCs of today's SAP MC master, OLD = articles on the old MCs; one master each
  var FABR = /^mdm-fabric-article-master(-old)?$/;   // FABRIC ARTICLE MASTER (28-Dec user): NEW = portal articles, OLD = every other SAP article 21110*; both open latest first
  function isCmp(c) { return CMP.test(c || "") || FABR.test(c || ""); }
  var TABS = ["MENS", "LADIES", "KIDS", "GM"], queued = false, seen = null;
  function code() { var m = /^\/masters\/view\/([a-z0-9-]+)\/?$/.exec(location.pathname); return m && (GRD.test(m[1]) || isCmp(m[1]) || m[1] === PRD || APP.indexOf(m[1]) >= 0 || GM.indexOf(m[1]) >= 0 || NOM.indexOf(m[1]) >= 0) ? m[1] : null; }
  function filters() { try { var a = JSON.parse(new URLSearchParams(location.search).get("f") || "[]"); return Array.isArray(a) ? a : []; } catch (e) { return []; } }
  function current(c) {   // null = no single tab (all divisions)
    if (isCmp(c)) return /-old$/.test(c) ? "OLD" : "NEW";
    if (GM.indexOf(c) >= 0) return "GM";
    if (GRD.test(c)) {
      var one = function (col) { var g = filters().filter(function (x) { return x.col === col; }), w = g.length === 1 && (g[0].op === "eq" || g[0].op === "in") ? [].concat(g[0].value) : []; return w.length === 1 ? w[0] : null; };
      var gv = one("DIVISION");
      return one("SEG") === "GM" ? "GM" : gv !== "GM" && TABS.indexOf(gv) >= 0 ? gv : null;
    }
    if (NOM.indexOf(c) >= 0) {   // the portal holds KIDS and Kids: one tab for both
      var n = filters().filter(function (x) { return x.col === "DIVISION"; });
      var u = n.length === 1 && (n[0].op === "eq" || n[0].op === "in") ? [].concat(n[0].value).map(function (x) { return String(x).toUpperCase(); }) : [];
      return u.length && TABS.indexOf(u[0]) >= 0 && u.every(function (x) { return x === u[0]; }) ? u[0] : null;
    }
    var f = filters().filter(function (x) { return x.col === "DIV"; });
    if (f.length !== 1 || (f[0].op !== "eq" && f[0].op !== "in")) return null;
    var v = Array.isArray(f[0].value) ? (f[0].value.length === 1 ? f[0].value[0] : null) : f[0].value;
    return TABS.indexOf(v) >= 0 ? v : null;
  }
  function url(c, v) {
    if (FABR.test(c)) return "/masters/view/mdm-fabric-article-master" + (v === "OLD" ? "-old?sort=ARTICLE_DATE" : "?sort=APPROVED_AT") + "&dir=desc";   // division / MJ names differ, so filters start fresh
    if (isCmp(c)) {   // same columns in both; only the SUB DIV pick is common, MJ-CAT / MC differ
      var cf = filters().filter(function (x) { return x.col === "SUB_DIV"; });
      return "/masters/view/" + c.replace(/-old$/, "") + (v === "OLD" ? "-old" : "") + (cf.length ? "?f=" + encodeURIComponent(JSON.stringify(cf)) : "");
    }
    if (c === PRD) {
      var pq = new URLSearchParams(location.search), pf = filters().filter(function (x) { return ["DIV", "SUB_DIV", "MAJ_CAT_CD", "MAJ_CAT_NM"].indexOf(x.col) < 0; });
      pf.push({ col: "DIV", op: "eq", value: v });
      pq.set("f", JSON.stringify(pf)); pq.delete("page");
      return "/masters/view/" + c + "?" + pq.toString();
    }
    if (GRD.test(c)) {
      var gq = new URLSearchParams(location.search), gf = filters().filter(function (x) { return ["SEG", "DIVISION", "SUB_DIVISION", "MAJCAT", "FG_MAJ_CAT"].indexOf(x.col) < 0; });
      gf.push(v === "GM" ? { col: "SEG", op: "eq", value: "GM" } : { col: "DIVISION", op: "eq", value: v });
      gq.set("f", JSON.stringify(gf)); gq.delete("page");
      return "/masters/view/" + c + "?" + gq.toString();
    }
    if (NOM.indexOf(c) >= 0) {
      var q = new URLSearchParams(location.search), nf = filters().filter(function (x) { return ["DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY"].indexOf(x.col) < 0; });
      nf.push(c === APM || BIG.test(c) ? { col: "DIVISION", op: "eq", value: v } : { col: "DIVISION", op: "in", value: v === "KIDS" ? ["KIDS", "Kids"] : [v] });
      q.set("f", JSON.stringify(nf)); q.delete("page");
      return "/masters/view/" + c + "?" + q.toString();
    }
    var gm = GM.indexOf(c) >= 0, i = (gm ? GM : APP).indexOf(c), to = v === "GM", p = new URLSearchParams(location.search);
    var fl = filters().filter(function (x) { return x.col !== "DIV" && x.col !== "SUB_DIV" && x.col !== "MAJ_CAT" && (gm === to || x.col !== "GAP_TYPE"); });
    if (!to) fl.push({ col: "DIV", op: "eq", value: v });
    return "/masters/view/" + (to ? GM : APP)[i] + "?" + (fl.length ? "f=" + encodeURIComponent(JSON.stringify(fl)) + "&" : "") +
      (p.get("q") ? "q=" + encodeURIComponent(p.get("q")) + "&" : "") + "sort=" + encodeURIComponent(p.get("sort") || "ART_CRTN_DT") + "&dir=" + (p.get("dir") === "asc" ? "asc" : "desc");
  }
  function css() {
    if (document.getElementById("rsatab-css")) return;
    var st = document.createElement("style"); st.id = "rsatab-css";
    st.textContent = ".rsatab{display:flex;flex-wrap:wrap;align-items:flex-end;gap:4px;margin:4px 0 12px;border-bottom:2px solid var(--brand)}" +
      ".rsatab a{font-weight:700;font-size:14px;text-decoration:none;padding:8px 18px;border:1px solid var(--border,#d5dbe5);border-bottom:0;border-radius:8px 8px 0 0;color:var(--text);background:var(--brand-soft)}" +
      ".rsatab a:hover{color:var(--brand)}.rsatab a[aria-current]{background:var(--brand);border-color:var(--brand);color:#fff}" +
      ".rsatab>button{margin:0 0 5px auto;padding:6px 12px;border-radius:8px;border:1px solid var(--brand);background:var(--surface);color:var(--brand);font:600 13px/1.2 inherit;cursor:pointer}" +
      ".rsatab>button:hover{background:var(--brand);color:#fff}" +
      "body:not(.pv-full):has(.rsatab) #pv-full-btn{display:none !important}body.pv-full .rsatab>button{display:none}" +
      "body.pv-full .rsatab{margin:44px 6px 6px !important}body.pv-full .rsatab ~ .pv-full-tools{margin-top:6px !important}" +
      "body.pv-full .rsatab ~ .card .pv-full-scroll{height:calc(100vh - 196px) !important;max-height:calc(100vh - 196px) !important}";
    document.head.appendChild(st);
  }
  function latestFirst(c) {   // true = address changed, the page reloads the rows
    if (!c || NOM.indexOf(c) >= 0 || GRD.test(c) || (isCmp(c) && !FABR.test(c)) || c === PRD) { seen = null; return false; }
    var first = !seen, p = new URLSearchParams(location.search), s = p.get("sort"), tab = p.get("tab");
    if (tab && tab !== "data") return false;
    seen = c;
    if (s && !(first && p.get("dir") === "desc" && (s === "DIV" || s === "OPEN_DT"))) return false;
    p.set("sort", !FABR.test(c) ? "ART_CRTN_DT" : /-old$/.test(c) ? "ARTICLE_DATE" : "APPROVED_AT"); p.set("dir", "desc");
    history.replaceState(history.state, "", location.pathname + "?" + p.toString() + location.hash);
    window.dispatchEvent(new PopStateEvent("popstate", { state: history.state }));
    return true;
  }
  function apply() {
    queued = false;
    if (latestFirst(code())) return;
    var c = code(), old = document.querySelector(".rsatab"), tl = c && document.querySelector('main [role="tablist"]');
    var tab = new URLSearchParams(location.search).get("tab");
    if (!tl || (tab && tab !== "data")) { if (old) old.remove(); return; }
    css();
    var sig = location.pathname + location.search;
    if (old && old.getAttribute("data-sig") === sig && old.previousElementSibling === tl) return;
    var mtf = old && old.querySelector(".mtf");   // TIME / PRODUCT HIERARCHY (section 16) moves into the new row
    if (old) old.remove();
    var d = document.createElement("div"), cur = current(c);
    d.className = "rsatab"; d.setAttribute("data-sig", sig); d.setAttribute("role", "group"); d.setAttribute("aria-label", isCmp(c) ? "New / old articles" : "Division");
    var nom = NOM.indexOf(c) >= 0;
    (isCmp(c) ? ["NEW", "OLD"] : TABS).forEach(function (v) {
      if ((nom || c === PRD) && v === "GM" || BIG.test(c) && v === "KIDS") return;
      var a = document.createElement("a");
      a.href = url(c, v); a.textContent = v; a.title = FABR.test(c) ? (v === "OLD" ? "Other SAP fabric articles starting with 21110" : "Fabric articles created on the portal") : isCmp(c) ? (v === "OLD" ? "Articles on the old MCs" : "Articles on the new MCs") : GRD.test(c) ? v + " - major category grid" : c === PRD ? v + " - product master" : c === APM ? v + " - apparel articles" : BIG.test(c) ? v + " - big size articles" : nom ? v + " - nominated articles" : v + (v === "KIDS" ? " - variant articles" : " - generic articles"); a.setAttribute("data-rsatab", v);
      if (cur === v) a.setAttribute("aria-current", "true");
      d.appendChild(a);
    });
    if (mtf) d.appendChild(mtf);
    var fb = document.createElement("button");
    fb.type = "button"; fb.textContent = "\u26F6 FULL VIEW"; fb.title = "Show only the table on the full page. EXIT FULL VIEW or Esc brings this view back.";
    fb.addEventListener("click", function () { var x = document.getElementById("pv-full-btn"); if (x) x.click(); });
    d.appendChild(fb);
    tl.parentNode.insertBefore(d, tl.nextSibling);
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 80); } }
  document.addEventListener("click", function (e) {
    var a = e.target.closest ? e.target.closest("a[data-rsatab]") : null;
    if (!a || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault(); e.stopPropagation();
    history.pushState(null, "", a.getAttribute("href")); window.dispatchEvent(new PopStateEvent("popstate"));
  }, true);
  new MutationObserver(function () { if (code() || document.querySelector(".rsatab")) schedule(); }).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();
/* 22. ARTICLE MASTER 1_LINERs (2026-12-23, user, MDM): TIME HIERARCHY (LD / LAST 7 DAYS / MTD / YTD / LAST 2 YEAR on the article creation date) beside the
   dashboard's own Product hierarchy, only where the dashboard had no time filter (map DT: dashboard -> dataset, date field), and FULL VIEW on every one.
   The pick is kept in the address (?th=MTD), added to the dashboard's own /bi/query calls and carried into the report a figure opens. */
(function () {
  "use strict";
  var DT = {
    "b141999e-ef41-45f9-bb53-9ffd17440d9f": ["mdm_app_vert", "art_date"], "289a4d66-79f6-46a3-b81c-9a6b3ebf31ee": ["mdm_app_vert", "art_date"],
    "57e544ae-7f66-4b0f-a24e-319e287988eb": ["mdm_app_vert", "art_date"], "7a9d61f5-e714-4d99-bff5-0f3d60409539": ["mdm_app_gencolor", "article_date"],
    "71433124-4b56-48f2-ab54-adcc99ae5235": ["mdm_nominated_article", "art_date"], "e49d53d0-82dd-4e1f-8171-34e60d0246b1": ["mdm_nom_art_gap", "art_date"],
    "efe16fa5-db00-4cba-bd90-ddd4fc67f64e": ["mdm_big_size", "article_date"], "fef56903-253d-40b7-93e6-b7e86e0b2ccc": ["mdm_big_size", "article_date"],
    "f05b9e61-4bd4-491d-80da-feaa5a2e4a26": ["mdm_big_size_atr", "article_date"]
  };
  var ALL = ("36c730a8-e4b0-45a8-b855-8bae7703a5d7 645b8c34-9180-4c2f-9dfe-f52a6df97783 05783bdc-ed5d-415b-9b93-c1064730ba25 " +
    "70e4abd2-b825-44b8-b726-c00fb491cbf0 7a9d61f5-e714-4d99-bff5-0f3d60409539 ca2788fc-d5c4-42ec-a2f4-7313968abf26 " +
    "f17a5e99-34dc-4445-bda3-e45544fb3d4d 31c6b078-b9fa-46e2-88fe-3bb8fe408ee0 02a0d5a2-743a-4c5c-8457-c15a95918691 " +
    "c90461b6-428d-46ec-9823-0536eeac4505 9e5dce37-e925-46e4-985e-754b3a96e4a3 71433124-4b56-48f2-ab54-adcc99ae5235 " +
    "b141999e-ef41-45f9-bb53-9ffd17440d9f 289a4d66-79f6-46a3-b81c-9a6b3ebf31ee 57e544ae-7f66-4b0f-a24e-319e287988eb " +
    "af2e629b-75e9-4445-a1bb-ebdfa0b15893 89f7d981-a14e-4a27-a937-d01f399d21e1 a77c27b6-06ff-4478-853b-1ac1e96d18c7 " +
    "e49d53d0-82dd-4e1f-8171-34e60d0246b1 6a4d8560-51e5-42f4-8308-4378e8baf888 a4d17ed8-5aab-4627-9161-6c797f12f9e6 " +
    "1b3db4eb-bd87-4910-ab20-3169c7e0d3fd 57934389-65de-4e83-8a40-5b9f15b56cca 4b8b84a2-107d-483a-8637-f44b800afe24 " +
    "ef744666-3aa6-483e-8cf9-c621f8124473 db821a5f-7ebd-4d47-8077-870d0c5948e4 dc041805-f49d-4099-961a-c08394414faa " +
    "bc6c4671-d56e-448c-a8da-1038d453cbc1 8f3825ed-f358-4a06-bb9e-6708bf5380d4 a5308c9c-9821-47e6-92aa-4704641b786c " +
    "3be281c1-4e36-458b-b7af-138bb9b759d9 fc2f4376-8200-4409-aaae-dafe241b38dd cf4ce43f-11b2-4997-9d19-fa1baa351002 " +
    "5f865e03-c6d2-45ac-949a-4b3392eebed9 42666d1a-5825-4216-bc79-bda0bcde2a49 76f39289-70b9-4690-bad9-d01c9c447d39 " +
    "292fb481-52a5-4b47-a47c-4f1e4bb75588 922d9301-3f09-4f65-9aeb-df7069f21f6f " +
    "efe16fa5-db00-4cba-bd90-ddd4fc67f64e fef56903-253d-40b7-93e6-b7e86e0b2ccc f05b9e61-4bd4-491d-80da-feaa5a2e4a26").split(" ");
  var RX = /^\/reports\/dynamic\/([0-9a-f-]{36})\/?$/, T = window.__mdmArtTime, full = false, open = false, queued = false, of = window.fetch;
  /* KIDS VAR ARTICLES (31-Dec user): report + gap 1_LINER get TIME HIERARCHY, the ATR 1_LINER keeps its own TIME PERIOD filter */
  DT["e492f770-bbb2-4c73-94c3-265403d8ba28"] = ["mdm_kids_var", "article_date"]; DT["fcfa5dfb-318a-47a9-99da-4818aefb9f37"] = ["mdm_kids_var_gap", "article_date"];
  ALL.push("e492f770-bbb2-4c73-94c3-265403d8ba28", "fcfa5dfb-318a-47a9-99da-4818aefb9f37", "73a079fd-b3d1-472c-8450-7ea9aba4d384");
  function rid() { var m = RX.exec(location.pathname); return m && ALL.indexOf(m[1]) >= 0 ? m[1] : null; }
  function pick() { var r = rid(), p = r && DT[r] && new URLSearchParams(location.search).get("th"); return p && p !== "9. ALL" && T.periods.some(function (x) { return x[0] === p; }) ? p : null; }
  if (of && T) window.fetch = function (u, o) {
    try {
      var p = typeof u === "string" && /\/api\/v1\/bi\/query(\?|$)/.test(u) && o && typeof o.body === "string" && pick(), c = p && DT[rid()];
      if (c) {
        var b = JSON.parse(o.body), w = T.range(p);
        if (b.dataset === c[0]) {
          b.filters = (b.filters || []).concat([{ dim: c[1], op: "gte", values: [w[0]] }, { dim: c[1], op: "lte", values: [w[1]] }]);
          o = Object.assign({}, o, { body: JSON.stringify(b) });
        }
      }
    } catch (e) { /* the dashboard's own query goes out as it is */ }
    return of.call(this, u, o);
  };
  function kidsAtr(u) {   // KIDS VAR ATR 1_LINER: its picked TIME PERIOD -> the same article dates in the ATR report
    var b = [].filter.call(document.querySelectorAll("main .toolbar button"), function (x) { return /^\s*TIME PERIOD\s*:/i.test(x.textContent); })[0];
    var k = b && { "1": "LD", "2": "LAST 7 DAYS", "3": "MTD", "4": "YTD", "5": "LAST 2 YEAR" }[(/:\s*(\d)\./.exec(b.textContent) || [])[1]], w = k && T.range(k);
    if (!w) return u;
    var url = new URL(u, location.origin), f = JSON.parse(url.searchParams.get("f") || "[]");
    url.searchParams.set("f", JSON.stringify(f.concat([{ col: "ARTICLE_DATE", op: "gte", value: w[0] }, { col: "ARTICLE_DATE", op: "lte", value: w[1] }])));
    return url.pathname + url.search;
  }
  var nav = window.__mdmGapNav;
  window.__mdmGapNav = function (u) {   // figure click: the opened report gets the same period
    if (nav) u = nav(u);
    if (location.pathname.indexOf("73a079fd-b3d1-472c-8450-7ea9aba4d384") > 0) u = kidsAtr(u);
    var p = pick(), m = p && /\/masters\/view\/([a-z0-9-]+)/.exec(u), dt = m && T.dt(m[1]);
    if (!dt) return u;
    try {
      var url = new URL(u, location.origin), f = JSON.parse(url.searchParams.get("f") || "[]"), w = T.range(p);
      if (f.some(function (x) { return x.col === dt; })) return u;
      url.searchParams.set("f", JSON.stringify(f.concat([{ col: dt, op: "gte", value: w[0] }, { col: dt, op: "lte", value: w[1] }])));
      return url.pathname + url.search;
    } catch (e) { return u; }
  };
  function css() {
    if (document.getElementById("ath-css")) return;
    var s = document.createElement("style"); s.id = "ath-css";
    s.textContent = ".ath{position:relative}.ath .pop{position:absolute;left:0;top:calc(100% + 4px);z-index:40;min-width:180px;background:var(--surface,#fff);border:1px solid var(--border,#e2e8f0);border-radius:8px;box-shadow:0 10px 25px rgba(0,0,0,.15);padding:6px}" +
      ".ath .pop button{display:block;width:100%;text-align:left;border:0;background:transparent;color:inherit;padding:5px 8px;border-radius:6px;cursor:pointer;font:inherit}.ath .pop button:hover,.ath .pop button.on{background:var(--brand-soft,#dbeafe)}" +
      ".afv{color:var(--brand) !important;border-color:var(--brand) !important;font-weight:600}.afv.fix{position:fixed;right:78px;bottom:18px;z-index:40}" +
      "body.pv-dfull aside.rail,body.pv-dfull header.sticky{display:none !important}body.pv-dfull main{max-width:none !important;padding-top:10px !important}";
    document.head.appendChild(s);
  }
  function setFull(v) { full = v; document.body.classList.toggle("pv-dfull", v); schedule(); }
  function go(p) {
    var u = new URL(location.href);
    if (p === "9. ALL") u.searchParams.delete("th"); else u.searchParams.set("th", p);
    location.assign(u.pathname + u.search);
  }
  function bar() {   // the dashboard's own filter row (Product hierarchy ...)
    var b = [].filter.call(document.querySelectorAll("main .toolbar button[aria-haspopup=dialog]"), function (x) { return /:/.test(x.textContent) && x.getClientRects().length; })[0];
    return b ? b.closest(".toolbar") : null;
  }
  function paint(r, tb) {
    var el = document.querySelector(".ath"), p = pick(), cur = p || "9. ALL", key = r + "|" + cur + "|" + open;
    if (!DT[r] || !tb) { if (el) el.remove(); return; }
    if (!el) {
      el = document.createElement("div"); el.className = "ath";
      el.addEventListener("click", function (e) {
        var t = e.target.closest("[data-p],[data-o]"); if (!t) return;
        e.stopPropagation();
        if (t.hasAttribute("data-p")) { open = false; go(t.getAttribute("data-p")); return; }
        open = !open; schedule();
      });
    }
    var first = tb.querySelector(":scope > .relative");
    if (el.parentNode !== tb) tb.insertBefore(el, first);
    if (el.getAttribute("data-k") === key) return;
    el.setAttribute("data-k", key);
    var w = p && T.range(p);
    el.innerHTML = '<button type="button" class="btn btn-sm" data-o="1" title="' + (w ? "Article creation date " + w[0] + " to " + w[1] : "Article creation date") + '"><span class="muted">Time hierarchy:</span> <span class="font-semibold">' +
      (p || "All") + "</span> &#9662;</button>" + (open ? '<div class="pop">' + T.periods.map(function (x) {
        var g = T.range(x[0]);
        return '<button type="button" data-p="' + x[0] + '" class="' + (x[0] === cur ? "on" : "") + '" title="' + (g ? g[0] + " to " + g[1] : "No date filter") + '">' + x[1] + "</button>";
      }).join("") + "</div>" : "");
  }
  function tick() {
    queued = false;
    var r = rid(), fb = document.querySelector(".afv");
    if (!r) { if (fb) fb.remove(); if (full) { full = false; document.body.classList.remove("pv-dfull"); } var e = document.querySelector(".ath"); if (e) e.remove(); return; }
    if (!document.querySelector("main h1")) return;
    css();
    var tb = bar();
    paint(r, tb);
    if (!fb) { fb = document.createElement("button"); fb.type = "button"; fb.addEventListener("click", function () { setFull(!full); }); }
    var cls = "btn btn-sm afv" + (tb ? "" : " fix"), txt = full ? "\u2715 EXIT FULL VIEW (Esc)" : "\u26F6 FULL VIEW";
    if (fb.className !== cls) fb.className = cls;
    if (fb.textContent !== txt) fb.textContent = txt;
    if (fb.parentNode !== (tb || document.body)) (tb || document.body).appendChild(fb);
  }
  function schedule() { if (!queued) { queued = true; setTimeout(tick, 150); } }
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && full) setFull(false); });
  document.addEventListener("mousedown", function (e) { if (open && !(e.target.closest && e.target.closest(".ath"))) { open = false; schedule(); } });
  new MutationObserver(function () { if (rid() || document.querySelector(".afv,.ath")) schedule(); }).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* 23. NOMINATED ARTICLE reports: dashboard flag filters stay hidden (2026-12-23, user, MDM). A figure of the 1_LINER / GAP DASHBOARD opens the report
   with a flag filter (IS_TD, IS_MTD, IS_FAB_IN_MASTER, AGEING_BUCKET ...). The filter still works and the rows are the figure's articles; only its chip is not drawn.
   Chips are in the order of ?f=. Filters the user sets on normal columns keep their chip. */
(function () {
  "use strict";
  var RX = /^\/masters\/view\/mdm-(nominated-article|nom-art-gap|nom-art-gap-atr)\/?$/, queued = false;
  function apply() {
    queued = false;
    var on = RX.test(location.pathname), f = [], p = new URLSearchParams(location.search);
    if (on) { try { f = JSON.parse(p.get("f") || "[]"); } catch (e) { f = []; } }
    if (!Array.isArray(f)) f = [];
    if (!document.getElementById("nomflag-css")) {
      var st = document.createElement("style"); st.id = "nomflag-css"; st.textContent = "[data-nomflag]{display:none !important}"; document.head.appendChild(st);
    }
    var x = document.querySelectorAll('main button[aria-label^="Remove filter on"]'), want = [];
    if (on && x.length === f.length) {
      for (var i = 0; i < x.length; i++) if (/^(IS_|AGEING_BUCKET$|GAP_TYPE$)/.test(f[i].col)) want.push(x[i].parentElement);
      if (want.length && want.length === f.length && !p.get("q")) {   // nothing else to clear
        document.querySelectorAll("main .toolbar button").forEach(function (b) { if (b.textContent.trim() === "Clear all") want.push(b); });
      }
    }
    document.querySelectorAll("[data-nomflag]").forEach(function (e) { if (want.indexOf(e) < 0) e.removeAttribute("data-nomflag"); });
    want.forEach(function (e) { if (!e.hasAttribute("data-nomflag")) e.setAttribute("data-nomflag", "1"); });
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 30); } }
  new MutationObserver(function () { if (RX.test(location.pathname) || document.querySelector("[data-nomflag]")) schedule(); }).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* 24. HRMS CHANGE LOGS stay in Reports (24-Dec-2026, user: "why this report is landing in masters after opening"). The five reports
   of Reports > HR > SUB DEPT > HRMS CHANGE LOGS are masters (filters, search, Excel), so the web app opens them under /masters. On those
   pages only: the sidebar and the phone bar show Reports as the active tab, and the path reads Reports > HR > ... and leads
   back to the Reports library. The web app reuses the same links on other masters, so everything is put back on leaving. */
(function () {
  "use strict";
  var RX = /^\/masters\/view\/hrms-chg-(all|employee|attendance|rbac|role-module)\/?$/, queued = false;
  function on() { return RX.test(location.pathname); }
  function flag(a, name, yes) {
    if (yes) { if (!a.hasAttribute(name)) a.setAttribute(name, ""); } else if (a.hasAttribute(name)) a.removeAttribute(name);
  }
  function crumbs() {
    var h = document.querySelector("main header h1"), row = h && h.previousElementSibling;
    return row ? Array.prototype.slice.call(row.querySelectorAll("a[href]")) : [];
  }
  function swap(a, from, to) {
    var h = a.getAttribute("href");
    if (h === from || h.indexOf(from + "?") === 0) a.setAttribute("href", to + h.slice(from.length));
    var t = a.firstChild, F = from === "/masters" ? "Masters" : "Reports", T = to === "/reports" ? "Reports" : "Masters";
    if (t && t.nodeType === 3 && t.nodeValue.trim() === F) t.nodeValue = T;
  }
  function apply() {
    queued = false;
    var yes = on();
    if (!document.getElementById("rptnav-css")) {
      var st = document.createElement("style"); st.id = "rptnav-css";
      st.textContent = ".rail-link[data-rptnav-on]{background:var(--rail-active);color:var(--rail-text-strong);font-weight:600}" +
        ".rail-link[data-rptnav-on]:before{content:'';background:var(--rail-accent);border-radius:0 3px 3px 0;width:3px;position:absolute;top:8px;bottom:8px;left:-8px}" +
        ".rail-link[data-rptnav-off][aria-current=page]{background:transparent;color:var(--rail-text);font-weight:500}" +
        ".rail-link[data-rptnav-off][aria-current=page]:hover{background:var(--rail-2);color:var(--rail-text-strong)}" +
        ".rail-link[data-rptnav-off][aria-current=page]:before{display:none}" +
        "nav a:not(.rail-link)[data-rptnav-on]{color:var(--brand) !important;font-weight:600 !important}" +
        "nav a:not(.rail-link)[data-rptnav-off]{color:var(--text-2) !important;font-weight:500 !important}";
      document.head.appendChild(st);
    }
    document.querySelectorAll('nav a[href="/reports"], a.rail-link[href="/reports"]').forEach(function (a) { flag(a, "data-rptnav-on", yes); });
    document.querySelectorAll('nav a[href="/masters"], a.rail-link[href="/masters"]').forEach(function (a) { flag(a, "data-rptnav-off", yes); });
    crumbs().forEach(function (a) {
      if (yes) { swap(a, "/masters", "/reports"); flag(a, "data-rptnav-crumb", true); }
      else if (a.hasAttribute("data-rptnav-crumb")) { swap(a, "/reports", "/masters"); flag(a, "data-rptnav-crumb", false); }
    });
  }
  // the web app's links go to the address they were made with, not to the href: a plain click is taken over here
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[data-rptnav-crumb]");
    if (!a || !on() || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    e.preventDefault(); e.stopPropagation();
    history.pushState(null, "", a.getAttribute("href"));
    window.dispatchEvent(new PopStateEvent("popstate"));
  }, true);
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 30); } }
  new MutationObserver(function () { if (on() || document.querySelector("[data-rptnav-on],[data-rptnav-crumb]")) schedule(); })
    .observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

// Cash flow - all banks (24-Dec-2026, user: "apply the grey color for this row"): the total rows listed in GREY are grey in the
// dashboard's tables. Report tables have no row colour setting, so the row is marked here, on this dashboard only.
(function () {
  "use strict";
  var PAGE = "/reports/dynamic/5ee99011-08bc-4fef-9d56-8f017c30cbe3", queued = false;
  var GREY = { "TTL INFLOW": 1, "TTL OUTFLOW": 1, "INFLOW": 1, "OUTFLOW": 1, "TTL BAL": 1, "BUSINESS EXPENSES": 1, "Closing Balance (A+E)": 1 };
  // 28-Dec-2026, user: "zero row logic" - a row whose figures are all 0 / blank is hidden in the Particulars tables (also for a date
  // range and for inter-bank rows that net to 0). The total rows always stay.
  var STAY = { "TTL CLOSING BALANCE": 1, "Sales": 1 };
  function textCols(t) {   // number of leading text columns (#, Particulars, GL no, GL name); 0 = not a Particulars table
    var n = 0, part = false;
    [].forEach.call(t.tHead ? t.tHead.querySelectorAll("th") : [], function (c) {
      var s = c.textContent.trim();
      if (/^Particulars/.test(s)) part = true;
      if (/^(Particulars|GL no|GL name)/.test(s)) n = Math.max(n, c.cellIndex + 1);
    });
    return part ? n : 0;
  }
  function zeroRow(tr, n) {
    if (!n || tr.cells.length <= n) return false;
    for (var i = 0; i < n; i++) { var s = tr.cells[i].textContent.trim(); if (GREY[s] || STAY[s]) return false; }
    for (i = n; i < tr.cells.length; i++) if (!/^[\s\u2014\u2013\u2212+()-]*(0+([.,]0+)*)?[\s)]*$/.test(tr.cells[i].textContent)) return false;
    return true;
  }
  function mark() {
    queued = false;
    if (location.pathname !== PAGE) return;
    if (!document.getElementById("pulse-cfgrey")) {
      var st = document.createElement("style");
      st.id = "pulse-cfgrey";
      st.textContent = "table.data.xl tbody tr[data-cfgrey]>td{background:color-mix(in srgb,var(--text) 16%,var(--surface)) !important;font-weight:650}" +
        "table.data.xl thead[data-cfblue] th{background:#1f4e9e !important;color:#fff !important}" +   // user: "Particulars row in blue color"
        "table.data.xl thead[data-cfblue] th div,table.data.xl thead[data-cfblue] th input,table.data.xl thead[data-cfblue] th select{color:var(--text)}" +
        "table.data.xl thead[data-cfblue] th>button[title^='Filter ']{color:#c9d8f0 !important}";
      st.textContent += "table.data.xl tbody tr[data-cfzero]{display:none}";
      document.head.appendChild(st);
    }
    document.querySelectorAll("table.data.xl").forEach(function (t) {
      var n = textCols(t);
      t.querySelectorAll("tbody tr").forEach(function (tr) {
        var z = zeroRow(tr, n);
        if (z !== tr.hasAttribute("data-cfzero")) { if (z) tr.setAttribute("data-cfzero", ""); else tr.removeAttribute("data-cfzero"); }
      });
    });
    document.querySelectorAll("table.data.xl thead").forEach(function (h) {
      var yes = [].some.call(h.querySelectorAll("th"), function (c) { return /^Particulars/.test(c.textContent.trim()); });
      if (yes !== h.hasAttribute("data-cfblue")) { if (yes) h.setAttribute("data-cfblue", ""); else h.removeAttribute("data-cfblue"); }
    });
    document.querySelectorAll("table.data.xl tbody tr").forEach(function (tr) {
      var yes = false;   // rows are reused when the table is sorted or paged, so the mark is also taken off
      for (var i = 0; i < tr.cells.length && i < 4; i++) if (GREY[tr.cells[i].textContent.trim()]) yes = true;
      if (yes !== tr.hasAttribute("data-cfgrey")) { if (yes) tr.setAttribute("data-cfgrey", ""); else tr.removeAttribute("data-cfgrey"); }
    });
  }
  function schedule() { if (!queued && location.pathname === PAGE) { queued = true; requestAnimationFrame(mark); } }
  new MutationObserver(schedule).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

// Cash flow - all banks (29-Dec-2026, user: "Bill Month - Expenses for the month"): the OUTFLOW DETAIL column "Bill month" (dim exp_month
// of dataset fin_cash_flow_all) reads "Expenses for the month". The label is changed in the answers this dashboard loads, so the heading,
// its filter and the Excel download agree; the dataset itself keeps its label.
(function () {
  "use strict";
  var PAGE = "/reports/dynamic/5ee99011-08bc-4fef-9d56-8f017c30cbe3", of = window.fetch;
  var RX = /\/api\/v1\/bi\/(query|datasets\/fin_cash_flow_all)(\?|$)/, LABEL = /("label"\s*:\s*)"Bill month"/g;
  if (of) window.fetch = function (input) {
    var p = of.apply(this, arguments), u = typeof input === "string" ? input : String((input && input.url) || input || "");
    if (location.pathname.replace(/\/$/, "") !== PAGE || !RX.test(u)) return p;
    return p.then(function (r) {
      if (!r.ok) return r;
      return r.clone().text().then(function (t) {
        var n = t.replace(LABEL, '$1"Expenses for the month"');
        return n === t ? r : new Response(n, { status: r.status, statusText: r.statusText, headers: r.headers });
      }, function () { return r; });   // unreadable: the page gets the answer as it came
    });
  };
})();

/* 25. MJ TO ALL GRID - ARTICLE column (2026-12-24, user, MDM): last column of every grid master (bm-grid-m-* | -raw | -compile). A click opens the
   APP ARTICLE MASTER with only the articles of that row: same DIV, MAJ CAT and grid value (MENS + M_TEES_HS + M_NECK_TYPE RN). GM rows open the
   GM ARTICLE MASTER (NEW; OLD when NEW has no article of that row). Grids the article masters do not hold (MJ_SIZE, FATHER / CHILD COLOR) show "-". On the page only, not a column of the master (not in the Excel). */
(function () {
  "use strict";
  var RX = /^\/masters\/view\/bm-grid-(raw|compile|m-[a-z0-9-]+)\/?$/, queued = false;
  var DIVS = {};
  var MAP = { "M_SEG": "SEGMENT", "ARTICLE FASHION TYPE": "FASHION_TYPE" };
  function on() { return RX.exec(location.pathname); }
  function css() {
    if (document.getElementById("gart-css")) return;
    var st = document.createElement("style"); st.id = "gart-css";
    st.textContent = "td[data-gart],th[data-gart]{position:sticky !important;right:0;box-shadow:-1px 0 0 var(--border,#d5dbe5)}td[data-gart]{z-index:1;background:var(--surface)}th[data-gart]{z-index:3 !important}" +   // user 24-Dec: ARTICLE always in sight, no scrolling to the right
      "td[data-gart]{white-space:nowrap;text-align:center}td[data-gart] a{color:#2563eb;font-weight:600;text-decoration:underline;cursor:pointer}td[data-gart] a:hover{color:#1d4ed8}";
    document.head.appendChild(st);
  }
  function label(th) { return (th.getAttribute("title") || "").replace(/ - drag to move.*$/, "").trim(); }
  function href(dv, mj, col, v) {   // newest article first; the DIV opens the MENS / LADIES / KIDS tab
    return "/masters/view/mdm-app-article-master?f=" + encodeURIComponent(JSON.stringify((dv ? [{ col: "DIVISION", op: "eq", value: dv }] : []).concat({ col: "MAJOR_CATEGORY", op: "eq", value: mj }, { col: col, op: "eq", value: v }))) + "&sort=ARTICLE_DATE&dir=desc";
  }
  var GMN = "mdm-gm-article-master-new", GMO = "mdm-gm-article-master";
  function gmHref(code, f) { return "/masters/view/" + code + "?f=" + encodeURIComponent(JSON.stringify(f)) + "&sort=ARTICLE_DATE&dir=desc"; }
  function drop() { document.querySelectorAll("[data-gart]").forEach(function (x) { x.remove(); }); }
  function last(tr, tag) {   // our cell of the row, always the last one
    var c = tr.querySelector(":scope > [data-gart]");
    if (!c) { c = document.createElement(tag); c.setAttribute("data-gart", ""); }
    if (tr.lastElementChild !== c) tr.appendChild(c);
    return c;
  }
  function apply() {
    queued = false;
    var m = on(), tb = m && document.querySelector("main table.data"), hr = tb && tb.tHead && tb.tHead.rows[0];
    if (!hr) { if (!m) drop(); return; }
    css();
    var multi = m[1] === "raw" || m[1] === "compile", own = multi ? null : m[1].toUpperCase().replace(/-/g, "_"), ix = {};
    [].forEach.call(hr.cells, function (th, i) {
      var l = label(th), n = l.replace(/[ _]+/g, "_");
      if (l === "SEG") ix.seg = i;
      else if (l === "DIV") ix.div = i;
      else if (l === "MAJCAT" || l === "FG_MAJ_CAT") ix.mj = i;
      else if (multi && (l === "GRID" || l === "FATHER COMP MAJ_CAT")) ix.grid = i;
      else if (multi ? l === "GRID VALUE" || l === "MAIN MVGR" : n === own) ix.val = i;
    });
    var h = last(hr, "th");
    if (h.textContent !== "ARTICLE") { h.textContent = "ARTICLE"; h.scope = "col"; h.title = "Opens the articles of the row's MAJ CAT and grid value"; }
    var ready = ix.mj != null && ix.val != null && (!multi || ix.grid != null);
    [].forEach.call(tb.tBodies[0] ? tb.tBodies[0].rows : [], function (tr) {
      var c = tr.cells, k = "", tip = "";
      if (c.length < 2 || c[0].colSpan > 1) return;   // loading / no data row
      var tx = function (i) { return (c[i].getAttribute("title") || c[i].textContent || "").trim(); };
      if (!ready) tip = "Show the MAJCAT, grid and value columns to open the articles";
      else {
        var sg = ix.seg != null ? tx(ix.seg) : "APP", g = own || tx(ix.grid), col = MAP[g] || ((sg === "GM" ? /^GM_/ : /^M_/).test(g) ? g : null), mj = tx(ix.mj), v = tx(ix.val);
        if (sg !== "APP" && sg !== "GM") tip = "Apparel and GM articles only";
        else if (!col) tip = g + " is not in the article master";
        else if (mj && v) { k = sg === "GM" ? gmHref(GMN, [{ col: "MAJOR_CATEGORY", op: "eq", value: mj }, { col: col, op: "eq", value: v }]) : href(ix.div != null ? tx(ix.div) : "", mj, col, v); tip = "Open the articles: " + mj + " / " + g + " = " + v; }
      }
      var d = last(tr, "td");
      if (d.getAttribute("data-gart") === (k || tip)) return;
      d.setAttribute("data-gart", k || tip); d.title = tip; d.textContent = "";
      if (!k) { d.textContent = "-"; return; }
      var a = document.createElement("a"); a.href = k; a.textContent = "ARTICLE"; d.appendChild(a);
    });
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 80); } }
  window.addEventListener("click", function (e) {
    var a = e.target.closest ? e.target.closest("td[data-gart] a") : null;
    if (!a) return;
    e.stopPropagation();
    if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) return;   // new tab
    e.preventDefault();
    var u = a.getAttribute("href"), f = JSON.parse(new URLSearchParams(u.split("?")[1]).get("f")), from = location.href, code = location.pathname.split("/")[3];
    var go = function (dv) {
      if (location.href !== from) return;   // the user moved on meanwhile
      if (dv) u = href(dv, f[0].value, f[1].col, f[1].value);
      history.pushState(null, "", u); window.dispatchEvent(new PopStateEvent("popstate"));
    };
    if (f[0].col === "DIVISION") return go();
    if (u.indexOf("/" + GMN + "?") > 0) {   // no article in NEW but some in OLD -> OLD; no answer = NEW
      var cnt = function (c) {
        return fetch("/api/v1/masters/" + c + "/rows?size=1&filters=" + encodeURIComponent(JSON.stringify(f)), { credentials: "same-origin" })
          .then(function (r) { return r.ok ? r.json() : {}; }).then(function (j) { return (j.meta || {}).total || 0; });
      };
      Promise.race([
        Promise.all([cnt(GMN), cnt(GMO)]).then(function (n) { if (!n[0] && n[1]) u = gmHref(GMO, f); }),
        new Promise(function (r) { setTimeout(r, 5000); })
      ]).then(function () { go(); }, function () { go(); });
      return;
    }
    // DIV is hidden in the grid masters (24-Dec user): ask it for the MAJ CAT, so that the MENS / LADIES / KIDS tab opens; no answer = without the DIV
    var mj = f[0].value;
    if (DIVS[mj]) return go(DIVS[mj]);
    Promise.race([
      fetch("/api/v1/masters/" + code + "/values?column=DIVISION&filters=" + encodeURIComponent(JSON.stringify([{ col: code === "bm-grid-raw" ? "FG_MAJ_CAT" : "MAJCAT", op: "eq", value: mj }])), { credentials: "same-origin" })
        .then(function (r) { return r.json(); }).then(function (j) { var x = j.data || []; return x.length === 1 ? (DIVS[mj] = String(x[0].value)) : ""; }),
      new Promise(function (r) { setTimeout(r, 4000); })
    ]).then(go, function () { go(); });
  }, true);
  new MutationObserver(function () { if (on() || document.querySelector("[data-gart]")) schedule(); }).observe(document.documentElement, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ["title"] });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* 26. LOB TO MJ - PRODUCT MASTER 1_LINER navigation (2026-12-24, user, MDM): APP / NT / GM / MKT PRODUCT MASTER 1_LINER -> every tile and table figure
   opens that segment's PRODUCT MASTER, filtered to the row, the measure (active / in-active) and the page's own picks. The master holds one line per MC, so
   the MC figures match its line count; SUB DIV / MJ / SUB CAT figures open all MC lines behind them. Ctrl / middle click = new tab. */
(function () {
  "use strict";
  var REP = { "7efb66d8-21ca-43ec-9763-39fb7d63b951": "app", "5039b30d-63a8-4b2d-9fb8-b3d8e3c93017": "nt", "19fd7926-48b2-4199-9ba0-4c7eb75532b2": "gm", "7fc72511-8457-4352-b2b0-ecbd01c4258d": "mkt" };
  var A = ["MAJ_CAT_ST", "ACT"], I = ["MAJ_CAT_ST", "IN"], queued = false;
  var MEAS = { "SEGMENTS": [], "DIVISIONS": [], "SUB DIVISIONS": [], "MAJOR CATEGORIES": [], "SUB CATEGORIES": [], "TOTAL MC": [], "ACTIVE MJ": [A], "IN-ACTIVE MJ": [I], "ACTIVE MC": [A], "IN-ACTIVE MC": [I] };
  var DIMS = { "SEGMENT": "SEG", "DIVISION": "DIV", "SUB DIVISION": "SUB_DIV", "MAJOR CATEGORY": "MAJ_CAT_NM", "SEASON": "SSN", "MJ STATUS": "MAJ_CAT_ST" };
  var PICK = { seg: "SEG", division: "DIV", sub_div: "SUB_DIV", maj_cat_nm: "MAJ_CAT_NM", ssn: "SSN", maj_cat_st: "MAJ_CAT_ST" };
  function seg() { var m = /^\/reports\/dynamic\/([0-9a-f-]{36})\/?$/.exec(location.pathname); return m && REP[m[1]]; }
  function txt(el) { return ((el && el.textContent) || "").replace(/[▼▲▾▸↑↓⇅]/g, "").replace(/\s+/g, " ").trim(); }
  function css() {
    if (document.getElementById("pmn-css")) return;
    var st = document.createElement("style"); st.id = "pmn-css";
    st.textContent = "[data-pmn]{cursor:pointer}td[data-pmn]{color:#2563eb;text-decoration:underline}td[data-pmn]:hover{color:#1d4ed8;background:#eff6ff}section[data-pmn]:hover{box-shadow:0 0 0 2px #93c5fd}";
    document.head.appendChild(st);
  }
  function picks(el) {   // the page's own filters, from the visual the figure stands in; null = not known
    for (var k in el) if (k.indexOf("__reactFiber") === 0) for (var f = el[k], i = 0; f && i < 30; i++, f = f.return) {
      var p = f.memoizedProps; if (p && typeof p === "object" && p.v && p.v.type && p.ds && Array.isArray(p.filters)) return p.filters;
    }
    return null;
  }
  function heads(tb) { var r = tb.tHead && tb.tHead.rows; return r && r.length ? [].map.call(r[r.length - 1].cells, function (c) { return txt(c).toUpperCase(); }) : []; }
  function href(el) {
    var s = seg(), pk = picks(el), by = {}, meas, ok = true;
    if (!s || !pk) return null;
    pk.forEach(function (x) {
      var v = x.values || (x.value !== undefined ? [x.value] : []);
      if (!v.length) return;
      if (!PICK[x.dim] || (x.op && x.op !== "in" && x.op !== "eq")) { ok = false; return; }
      by[PICK[x.dim]] = v;
    });
    if (el.tagName === "TD") {
      var h = heads(el.closest("table")), c = el.parentNode.cells;
      meas = MEAS[h[el.cellIndex]];
      if (!/^total$/i.test(txt(c[0]))) h.forEach(function (n, i) { if (DIMS[n] && c[i]) by[DIMS[n]] = [txt(c[i])]; });
    } else meas = MEAS[txt(el.querySelector(".font-semibold")).toUpperCase()];
    if (!ok || !meas) return null;
    var out = [], none = false;
    meas.forEach(function (m) { if (by[m[0]] && by[m[0]].indexOf(m[1]) < 0) none = true; by[m[0]] = [m[1]]; });
    if (none) return null;
    for (var col in by) {
      var v = by[col].map(String), blank = v.filter(function (x) { return x === "BLANK" || x === "" || x === "—"; });
      if (blank.length && v.length > 1) return null;   // blank together with values: no such filter in the report
      out.push(blank.length ? { col: col, op: "empty" } : v.length > 1 ? { col: col, op: "in", value: v } : { col: col, op: "eq", value: v[0] });
    }
    return "/masters/view/bm-product-" + s + "?sort=MC_CD&dir=asc" + (out.length ? "&f=" + encodeURIComponent(JSON.stringify(out)) : "");
  }
  function mark(el, on) {
    if (on === el.hasAttribute("data-pmn")) return;
    if (on) { el.setAttribute("data-pmn", ""); el.title = "Open these lines in the PRODUCT MASTER"; } else { el.removeAttribute("data-pmn"); el.removeAttribute("title"); }
  }
  function apply() {
    queued = false;
    if (!seg()) return;
    css();
    document.querySelectorAll("main table.data").forEach(function (tb) {
      var h = heads(tb);
      [].forEach.call(tb.tBodies[0] ? tb.tBodies[0].rows : [], function (tr) {
        [].forEach.call(tr.cells, function (td, i) { mark(td, !!MEAS[h[i]] && /[1-9]/.test(txt(td))); });
      });
    });
    document.querySelectorAll("main section.card").forEach(function (s) {
      if (s.querySelector("table")) return;
      var l = s.querySelector(".font-semibold"), n = txt(l).toUpperCase();
      mark(s, !!MEAS[n] && !s.querySelector("svg.recharts-surface,canvas") && /[1-9]/.test(txt(s).slice(n.length).split("Company")[0]));
    });
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 150); } }
  function go(e) {
    if (!seg() || !e.target.closest) return;
    var el = e.target.closest("[data-pmn]");
    if (!el || e.target.closest("button,a,input") || (e.type === "click" ? e.button !== 0 : e.button !== 1)) return;
    var u = href(el);
    if (!u) return;   // keeps the pop-up of the dashboard
    e.preventDefault(); e.stopImmediatePropagation();
    if (e.ctrlKey || e.metaKey || e.button === 1) window.open(u, "_blank", "noopener"); else location.href = u;
  }
  window.__mdmPmHref = href;   // test_pm_nav.py
  window.addEventListener("click", go, true);
  window.addEventListener("auxclick", go, true);
  new MutationObserver(function () { if (seg()) schedule(); }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();

/* 27. DIVISION TABS - no old rows under a new tab (2026-12-24, user, MDM): "if i click in mens then only mens data should come". The page keeps the rows of
   the previous tab until the server answers. On every report with the MENS / LADIES / KIDS tabs (section 21) those rows and their count are hidden from
   the moment new rows are asked for, with "Loading MENS ..." in their place, until the answer (or an error) is there. */
(function () {
  "use strict";
  var token = 0, of = window.fetch;
  if (!document.getElementById("rsawait-css")) {
    var st = document.createElement("style"); st.id = "rsawait-css";
    st.textContent = "body.rsa-wait .rsatab ~ .card table.data tbody{visibility:hidden}body.rsa-wait [data-rsa-foot]{visibility:hidden}" +
      ".rsa-load{margin:0 0 10px;padding:8px 12px;border-radius:8px;background:var(--brand-soft);color:var(--brand);font-weight:700}";
    (document.head || document.documentElement).appendChild(st);
  }
  function start() {
    var bar = document.querySelector(".rsatab"), n = ++token;
    if (!bar) return n;
    document.querySelectorAll(".rsatab ~ .card *").forEach(function (x) { if (!x.closest("table") && !x.hasAttribute("data-rsa-foot") && x.children.length < 4 && /^[\d,]+\s*[\u2013-]\s*[\d,]+ of [\d,]+ rows/.test((x.textContent || "").trim())) x.setAttribute("data-rsa-foot", ""); });
    document.body.classList.add("rsa-wait");
    setTimeout(function () {   // only when it takes a moment
      if (n !== token || !document.body.classList.contains("rsa-wait")) return;
      var b = document.querySelector(".rsatab"), l = document.querySelector(".rsa-load"), cur = b && b.querySelector("a[aria-current]");
      if (!b) return;
      if (!l) { l = document.createElement("div"); l.className = "rsa-load"; l.setAttribute("role", "status"); }
      l.textContent = "Loading " + (cur ? cur.textContent + " " : "") + "data ...";
      if (b.nextElementSibling !== l) b.parentNode.insertBefore(l, b.nextSibling);
    }, 300);
    setTimeout(function () { end(n); }, 120000);   // never leave the page hidden
    return n;
  }
  function end(n) {
    if (n !== token) return;   // a newer tab is loading
    document.body.classList.remove("rsa-wait");
    var l = document.querySelector(".rsa-load"); if (l) l.remove();
  }
  window.fetch = function (u) {
    var s = String((u && u.url) || u), m = /\/api\/v1\/masters\/([a-z0-9-]+)\/rows\?/.exec(s), p = of.apply(this, arguments);
    // the page's own rows only (size and page in the address), not the counts other sections ask for
    if (!m || location.pathname.split("/")[3] !== m[1] || !/[?&]page=/.test(s) || /[?&]size=1(&|$)/.test(s) || !document.querySelector(".rsatab")) return p;
    var n = start(), done = function () { setTimeout(function () { end(n); }, 200); };   // 200 ms: the new rows are drawn
    p.then(function (r) { return r.clone().text(); }).then(done, done);
    return p;
  };
})();

/* 28. BODY MJ TO ALL GRID - HYPERLINK column (2026-12-29, user, MDM): "HL" opens the picture of the grid value on the same page.
   Pictures: master cmp-body-grid-pic (one row per FAT_GRID + CHILD_GRID, JPEG as base64), loaded only on click. Only this report. */
(function () {
  var RX = /^\/masters\/view\/cmp-body-mj-grid(\/|$)/, queued = false, asked = 0;
  function on() { return RX.test(location.pathname); }
  /* A column list remembered in the browser before HYPERLINK existed keeps the new column hidden: add it once (the viewer can still hide it later). */
  try {
    var CK = "pulse.master.cols.cmp-body-mj-grid", DK = "bgp.col.added", sv = localStorage.getItem(DK) ? null : JSON.parse(localStorage.getItem(CK) || "null");
    if (Array.isArray(sv) && sv.indexOf("HYPERLINK") < 0) { var at = sv.indexOf("GRID_ATT"); sv.splice(at < 0 ? sv.length : at + 1, 0, "HYPERLINK"); localStorage.setItem(CK, JSON.stringify(sv)); } else sv = null;
    localStorage.setItem(DK, "1");
    if (sv && on()) location.reload();   // once: the page may already have read the old list
  } catch (e) { /* storage blocked */ }
  function css() {
    if (document.getElementById("bgp-css")) return;
    var st = document.createElement("style"); st.id = "bgp-css";
    st.textContent = "td[data-bgp]{cursor:pointer;font-weight:600;color:#2563eb;text-decoration:underline}td[data-bgp]:hover{color:#1d4ed8}" +
      "#bgp{position:fixed;inset:0;z-index:9999;background:rgba(15,23,42,.6);display:flex;align-items:center;justify-content:center}" +
      "#bgp>div{background:#fff;color:#0f172a;border-radius:10px;padding:14px 16px;max-width:92vw;max-height:94vh;box-shadow:0 10px 40px rgba(0,0,0,.35)}" +
      "#bgp header{display:flex;justify-content:space-between;align-items:center;gap:24px;font-weight:600;margin-bottom:10px}" +
      "#bgp button{border:0;background:none;color:inherit;font-size:22px;line-height:1;cursor:pointer}#bgp img{display:block;margin:auto;max-width:88vw;max-height:80vh}";
    document.head.appendChild(st);
  }
  function cols(tb) {
    var o = {}, hr = tb.tHead ? tb.tHead.rows : [];
    for (var i = 0; i < hr.length; i++) for (var j = 0; j < hr[i].cells.length; j++) {
      var m = /^(FAT_GRID|CHILD_GRID|GRID_ATT|HYPERLINK)\b/.exec((hr[i].cells[j].textContent || "").trim());
      if (m && !(m[1] in o)) o[m[1]] = j;
    }
    return o;
  }
  function apply() {
    queued = false;
    if (!on()) { close(); return; }
    css();
    document.querySelectorAll("main table.data").forEach(function (tb) {
      var ix = cols(tb).HYPERLINK, rows = tb.tBodies[0] ? tb.tBodies[0].rows : [];
      for (var r = 0; r < rows.length; r++) for (var j = 0; j < rows[r].cells.length; j++) {
        var c = rows[r].cells[j], hl = j === ix && (c.textContent || "").trim() === "HL";
        if (hl !== c.hasAttribute("data-bgp")) { if (hl) { c.setAttribute("data-bgp", "1"); c.title = "Open picture"; } else { c.removeAttribute("data-bgp"); c.removeAttribute("title"); } }
      }
    });
  }
  function close() { var b = document.getElementById("bgp"); asked++; if (b) b.remove(); }
  function show(title) {
    close();
    var bg = document.createElement("div"), box = document.createElement("div"), hd = document.createElement("header"), t = document.createElement("span"), x = document.createElement("button"), body = document.createElement("div");
    bg.id = "bgp"; box.setAttribute("role", "dialog"); box.setAttribute("aria-label", title); t.textContent = title; x.type = "button"; x.textContent = "\u00d7"; x.setAttribute("aria-label", "Close"); body.textContent = "Loading picture...";
    hd.appendChild(t); hd.appendChild(x); box.appendChild(hd); box.appendChild(body); bg.appendChild(box); document.body.appendChild(bg);
    bg.addEventListener("click", function (e) { if (e.target === bg || e.target === x) close(); });
    x.focus();
    return body;
  }
  function open(td) {
    var tr = td.parentNode, ix = cols(tr.closest("table")), v = function (n) { return ix[n] >= 0 && tr.cells[ix[n]] ? (tr.cells[ix[n]].textContent || "").trim() : ""; };
    var fg = v("FAT_GRID"), ch = v("CHILD_GRID"), body = show(fg + " - " + (v("GRID_ATT") || ch)), n = asked;
    if (!fg || !ch) { body.textContent = "Show the FAT_GRID and CHILD_GRID columns to open the picture."; return; }
    fetch("/api/v1/masters/cmp-body-grid-pic/rows?size=1&filters=" + encodeURIComponent(JSON.stringify([{ col: "FAT_GRID", op: "eq", value: fg }, { col: "CHILD_GRID", op: "eq", value: ch }])), { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) {
        if (n !== asked) return;   // closed or another picture opened meanwhile
        var p = j.data && j.data[0] && j.data[0].IMG_B64;
        if (!p) { body.textContent = "No picture for this grid value."; return; }
        var im = document.createElement("img"); im.alt = fg + " " + ch; im.src = "data:image/jpeg;base64," + p;
        body.textContent = ""; body.appendChild(im);
      }, function () { if (n === asked) body.textContent = "Picture could not be loaded. Please try again."; });
  }
  function schedule() { if (!queued) { queued = true; setTimeout(apply, 120); } }
  document.addEventListener("click", function (e) {
    var td = on() && e.button === 0 && e.target.closest ? e.target.closest("td[data-bgp]") : null;
    if (!td) return;
    e.preventDefault(); e.stopPropagation(); open(td);
  }, true);
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && document.getElementById("bgp")) close(); });
  new MutationObserver(function () { if (on() || document.getElementById("bgp")) schedule(); }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", schedule);
  schedule();
})();
