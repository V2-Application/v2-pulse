(function () {
  const $ = id => document.getElementById(id);
  // 08-Dec-2026 security: esc also encodes the single quote; note kinds / exception days from the API are escaped where shown
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const num = v => v === null || v === undefined || v === '' || isNaN(+v) ? null : +v;
  const f = (v, d = 1) => { v = num(v); return v === null ? '–' : v.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d }); };
  const FMT = {
    cr: v => num(v) === null ? '–' : '₹' + f(v / 1e7, 2) + ' Cr',
    L: v => num(v) === null ? '–' : '₹' + f(v / 1e5, 2) + ' L',
    lakh: v => num(v) === null ? '–' : f(v / 1e5, 2),
    pcsL: v => num(v) === null ? '–' : f(v / 1e5, 2) + ' L pcs',
    pct: v => num(v) === null ? '–' : f(v * 100, 1) + '%',
    int: v => num(v) === null ? '–' : f(v, 0),
    d1: v => num(v) === null ? '–' : f(v, 1),
    rs: v => num(v) === null ? '–' : '₹' + f(v, 0),
    txt: v => esc(v ?? ''),
  };
  const PLABEL = { TD: 'TD', L7D: 'L-7D', MTD: 'MTD', YTD: 'YTD' };
  // Phase 2 (2026-12-07): the period buttons are a focus, not a filter: every flow figure shows TD, MTD and YTD side by side
  const PERS = ['TD', 'MTD', 'YTD'];
  const dmy = s => s ? new Date(s + 'T00:00:00').toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : '';

  // ---- the cockpit layout: the CEO sheet, row by row --------------------------------------------------------------
  // kind: flow = follows the period buttons; pos = a position on a date (period buttons pick the snapshot date);
  //       fixed = its own cells say the period (OTB, allocation, PO, GRC, floor, funds, expenditure)
  // chip: [cell, label, tone, show] - show: 'n' count of stores etc. with value; 'val' value; 'qty'; 'po' actual vs budget
  const BLOCKS = [
    { name: 'Sale', c: '--t-sale', rows: [
      { row: 'SALE_ST', label: 'Store sale vs budget', sub: 'Budget vs actual', kind: 'flow', ent: 'STORE', head: 'ach',
        chips: [['LT70', 'Stores below 70% of budget', 'bad', 'n'], ['GT130', 'Stores above 130% of budget', 'good', 'n'],
                ['NOBGT', 'Trading with no budget', 'warn', 'n'], ['@SSG', 'Same-store growth', '', 'ssg'],
                ['@SSGUP', 'Stores growing (same store)', 'good', 'ssg'], ['@SSGDN', 'Stores degrowing (same store)', 'bad', 'ssg']] },
      { row: 'SALE_SD', label: 'Category sale vs budget', sub: 'Division-wise budget vs actual', kind: 'flow', ent: 'SUBDIV', head: 'ach',
        chips: [['@DIV', 'Division-wise budget vs actual', '', 'div'], ['LT70', 'Sub-divisions below 70%', 'bad', 'n'], ['GT130', 'Sub-divisions above 130%', 'good', 'n']] },
      { row: 'SALE_SSN', label: 'Season sale', sub: 'Sale and contribution by season', kind: 'flow', ent: 'SSNDIV', head: 'ssn',
        chips: [['W', 'Winter', '', 'ssn'], ['PW', 'Pre-winter', '', 'ssn'], ['A', 'Autumn', '', 'ssn'], ['S', 'Summer', '', 'ssn'], ['OC', 'Off-season', '', 'ssn'], ['SSNL', 'Seasonal', '', 'ssn']] },
      { row: 'SALE_PSF', label: 'Sale per sq ft', sub: 'Sale ₹ per sq ft per month', kind: 'flow', ent: 'STORE', head: 'psf',
        chips: [['@STATE', 'State-wise PSF', '', 'state'], ['@SSG', 'Same-store growth by state', '', 'ssg'], ['@SSGUP', 'States growing (same store)', 'good', 'ssg'],
                ['@SSGDN', 'States degrowing (same store)', 'bad', 'ssg'], ['B1', 'Stores below ₹500', 'bad', 'n'], ['B2', 'Stores ₹500 – 800', '', 'n'], ['B3', 'Stores ₹801 – 1,000', '', 'n'],
                ['B4', 'Stores ₹1,000 – 1,300', '', 'n'], ['B5', 'Stores above ₹1,300', 'good', 'n']] },
    ] },
    { name: 'Margin', c: '--t-margin', rows: [
      { row: 'MRG_ST', label: 'Store GM %', sub: 'GM % vs 30% target', kind: 'flow', ent: 'STORE', head: 'gm',
        chips: [['LT70', 'Below 70% of target (GM < 21%)', 'bad', 'gm'], ['GT130', 'Above 130% of target (GM > 39%)', 'good', 'gm']] },
      { row: 'MRG_SD', label: 'Sub-division GM %', sub: 'GM % vs 30% target', kind: 'flow', ent: 'SUBDIV', head: 'gm',
        chips: [['LT70', 'Below 70% of target (GM < 21%)', 'bad', 'gm'], ['GT130', 'Above 130% of target (GM > 39%)', 'good', 'gm']] },
      { row: 'GPPSF_SD', label: 'GP per sq ft (sub-divisions)', sub: 'GM ₹ per sq ft per day', kind: 'flow', ent: 'SUBDIV', head: 'gppsf',
        chips: [['LT8', 'Sub-divisions below ₹8', 'bad', 'n'], ['GT15', 'Sub-divisions above ₹15', 'good', 'n']] },
    ] },
    { name: 'Inventory', c: '--t-inv', rows: [
      { row: 'INV_CO', label: 'Company stock', sub: 'Net stock, APP + GM (same basis as the CEO Command Centre)', kind: 'pos', head: 'stock',
        chips: [['STORES', 'Stores', '', 'stock'], ['DC', 'RDCs', '', 'stock'], ['HUBS', 'Hubs', '', 'stock']] },
      { row: 'INV_SSN', label: 'Season-wise stock', sub: 'All locations; with a store status, those stores only', kind: 'pos', ent: 'SSNSTK', head: 'ssnstk',
        chips: [['W', 'Winter', '', 'ssnstk'], ['PW', 'Pre-winter', '', 'ssnstk'], ['A', 'Autumn', '', 'ssnstk'], ['S', 'Summer', '', 'ssnstk'], ['OC', 'Off-season', '', 'ssnstk'], ['SSNL', 'Seasonal', '', 'ssnstk']] },
      // the four slices add up to the headline; C-article is a part of main stock, not an extra slice
      { row: 'INV_STSL', label: 'Store stock by type', sub: 'By storage location; the slices add up to the total', kind: 'pos', ent: 'STSTK', head: 'stock',
        chips: [['S0001', 'Main stock (#0001)', '', 'share'], ['CART', 'of which C-article (in #0001)', '', 'share'], ['S0617', 'Clearance transfer (#0006 + #0017)', '', 'share'],
                ['S0005', 'Received, not opened (#0005)', '', 'share'], ['OTHER', 'Other locations (0099, 0002, 0003 … net of 0013)', '', 'share']] },
      { row: 'INV_STPD', label: 'Stock pending at store', sub: 'Received at the store, not yet on the floor', kind: 'pos', ent: 'STPND',
        chips: [['V01GT2', 'Awaiting put-away above 2 days (V01)', 'bad', 'v01'], ['S0005', 'Received, not opened (#0005)', '', 'st5'], ['PRD', 'Unopened cartons (PRD)', '', 'prd']] },
      { row: 'INV_FR', label: 'Store fill rate', sub: 'Stock ÷ MBQ', kind: 'pos', ent: 'STFR', head: 'fr',
        chips: [['GT140', 'Stores above 140% fill rate', 'warn', 'n'], ['LT80', 'Stores below 80% fill rate', 'bad', 'n']] },
      // fresh + store returns + other bins = RDC stock; above 90 days is an age cut across all bins
      { row: 'INV_PSF', label: 'Stock per sq ft', kind: 'x', fn: () => psfRow() },
      { row: 'INV_RDC', label: 'RDC stock', sub: 'RDC-1 FRK, RDC-2 KOL, RDC-3 KAR · fresh + returns + other bins = total', kind: 'pos', ent: 'RDC', head: 'stock',
        chips: [['FRESH', 'Fresh stock bins', 'good', 'share'], ['GRT', 'Store returns (GRT bins)', '', 'share'], ['OTHER', 'Other bins', '', 'share'],
                ['AGE90', 'Above 90 days since receipt (any bin)', 'bad', 'share']] },
    ] },
    { name: 'Loyalty', c: '--t-loy', rows: [
      { row: 'LOY', label: 'V2 VIP card', sub: 'Card sales and member business (same data as the loyalty dashboard)', kind: 'flow', ent: 'LOYST',
        chips: [['CARDS', 'Cards sold', '', 'loycards'], ['CONV', 'Conversion (cards ÷ bills)', '', 'loyconv'], ['MSALE', "Members' sale", '', 'loymsale'],
                ['BENEFIT', 'Benefit given', 'warn', 'loyben'], ['REPEAT', 'Repeat members', 'good', 'loyrep'], ['MEMBERS', 'Members to date', '', 'loymem']] },
    ] },
    { name: 'C-article', c: '--t-cart', rows: [
      { row: 'CART_SALE', label: 'C-article sale', sub: 'Articles on the C-article clearance list, APP + GM', kind: 'flow', ent: 'CARTST',
        chips: [['ALL', 'C-article sale', '', 'csale'], ['@CDIV', 'By division', '', 'cdiv']] },
      { row: 'INV_STSL', label: 'C-article stock', sub: 'At stores, SLoc #0001 · store-wise with sale and days of cover', kind: 'pos', ent: 'CARTST',
        chips: [['CART', 'C-article stock at stores', 'warn', 'stock']] },
    ] },
    { name: 'Total Supply Chain', c: '--t-pur', rows: [
      { row: 'OTB', label: 'OTB', sub: 'Open-to-buy pcs (negative = over-bought)', kind: 'fixed', ent: 'OTBDIV',
        chips: [['CUR', 'Division-wise qty, current month', '', 'otb'], ['FUT', 'Division-wise qty, future months', '', 'otb']] },
      { row: 'INV_HUB', label: 'Hubs: received, not dispatched', sub: 'Cartons (HUs) at the hubs', kind: 'pos', ent: 'HUB', head: 'hub',
        chips: [['GT15', 'Cartons older than 15 days', 'bad', 'hu']] },
      { row: 'INV_ITUP', label: 'In-transit to stores', sub: 'RDC → hub → store', kind: 'pos', ent: 'ITUP',
        chips: [['ALL', 'On the road (value, cartons)', '', 'hu'], ['GT3', 'On the road over 3 days', 'bad', 'hu']] },
      { row: 'INV_ITDN', label: 'In-transit from stores', sub: 'Store → hub → RDC', kind: 'pos', ent: 'ITDN',
        chips: [['ALL', 'On the road (value, cartons)', '', 'hu'], ['GT3', 'On the road over 3 days', 'bad', 'hu']] },
      { row: 'ALLOC', label: 'Allocation', sub: 'Approved auto-replenishment (ARS) sessions, ship qty', kind: 'fixed', ent: 'ALCDIV',
        chips: [['YD', 'Yesterday', '', 'alloc'], ['MTD', 'MTD', '', 'alloc'], ['YTD', 'Year to date (from 1 April)', '', 'alloc']] },
      { row: 'PO', label: 'PO raised', sub: 'Merchandise POs to RDCs, against the whole month budget', kind: 'fixed', ent: 'PODIV',
        chips: [['TD', 'Raised on the day', '', 'po'], ['MTD', 'Raised this month', '', 'po'], ['YTD', 'Raised this year (from 1 April)', '', 'poytd']] },
      { row: 'GRC', label: 'GRC value', sub: 'Vendor GRC at RDCs', kind: 'fixed', ent: 'GRCDIV',
        chips: [['TD', 'TD GRC', '', 'grc'], ['MTD', 'MTD GRC', '', 'grc'], ['YTD', 'YTD GRC (from 1 April)', '', 'grcytd']] },
      // GRC against the month's PR (PR/PO plan), capped at the PR per category; one tile per division, built from the cells
      { row: 'GRCPR', label: 'GRC against PR', sub: "This month's GRC pcs ÷ PR pcs, against the pro-rata pace of the month", kind: 'fixed', ent: 'GRCPRMC', head: 'grcpr', dyn: 'grcpr' },
      { row: 'FLOOR_GE', label: 'RDC floor pending · stage 1', sub: 'Gate-in done, GRC pending', kind: 'fixed', ent: 'FLOORGE',
        chips: [['CO', 'Company', '', 'ge'], ['DH24', 'RDC-1 FRK', '', 'ge'], ['DW01', 'RDC-2 KOL', '', 'ge'], ['DK04', 'RDC-3 KAR', '', 'ge']] },
      { row: 'FLOOR_PA', label: 'RDC floor pending · stage 2', sub: 'GRC done, put-away pending', kind: 'fixed', ent: 'FLOORPA',
        chips: [['CO', 'Company', '', 'pa'], ['DH24', 'RDC-1 FRK', '', 'pa'], ['DW01', 'RDC-2 KOL', '', 'pa'], ['DK04', 'RDC-3 KAR', '', 'pa']] },
    ] },
    // 2026-12-10: pending POs, presentations and ready-for-ASN
    { name: 'Purchase orders', c: '--t-pur', rows: [
      { row: 'POPND', label: 'Pending POs', kind: 'x', fn: () => poRows() },
    ] },
    { name: 'Finance', c: '--t-fund', rows: [
      { row: 'FIN_BANK', label: 'Banks and working capital', kind: 'x', fn: () => { const x = finRows(); return x.r1 + x.r2 + x.r3 + x.r4 + x.r5 + x.r6; } },
      { row: '@FUNDS', label: 'Fund outlook', sub: 'Worked out from the rows above', kind: 'funds' },
      { row: 'FUND_OD', label: 'Creditors overdue', sub: 'Open vendor items past due', kind: 'pos', ent: 'FUNDOD', head: 'od',
        chips: [['TRADING', 'Trading creditors', 'bad', 'od'], ['NON_TRADING', 'Non-trading creditors', 'bad', 'od']] },
    ] },
    { name: 'Expenditure', c: '--t-exp', rows: [
      { row: 'EXP_RENT', label: 'Rent bills', sub: 'Stores in the rent plan with no bill booked', kind: 'fixed', ent: 'EXP',
        chips: [['LM', 'Not submitted, last month', 'bad', 'exp'], ['CUR', 'Not yet booked, this month', 'warn', 'exp']] },
      { row: 'EXP_POW', label: 'Electricity bills', sub: 'Stores in the power plan with no bill booked', kind: 'fixed', ent: 'EXP',
        chips: [['LM', 'Not submitted, last month', 'bad', 'exp'], ['CUR', 'Not yet booked, this month', 'warn', 'exp']] },
    ] },
    { name: 'New stores', c: '--t-cart', rows: [
      { row: 'NSO', label: "This year's openings: cost", kind: 'x', fn: () => nsoRows() },
    ] },
  ];

  // ---- drill columns per entity ------------------------------------------------------------------------------------
  const ID = [['ent_code', 'Code', 'txt'], ['ent_name', 'Name', 'txt']];
  const ST = [['ent_code', 'Store', 'txt'], ['ent_name', 'Name', 'txt'], ['grp1', 'Zone', 'txt'], ['grp2', 'Region', 'txt']];
  const DCOLS = {
    STORE: [...ST, ['ssg', 'Same-store growth', 'pct'], ['m11', 'Same-store sale ₹ L', 'lakh'], ['m12', 'Same-store LY ₹ L', 'lakh'], ['m1', 'Sale ₹ L', 'lakh'], ['m2', 'Budget ₹ L', 'lakh'], ['m3', 'Ach %', 'pct'], ['m5', 'GM %', 'pct'], ['m6', 'PSF / month', 'rs'], ['m7', 'GP PSF / day', 'd1'], ['m8', 'Area sq ft', 'int']],
    SUBDIV: [['ent_code', 'Sub-division', 'txt'], ['grp1', 'Division', 'txt'], ['m1', 'Sale ₹ L', 'lakh'], ['m2', 'Budget ₹ L', 'lakh'], ['m3', 'Ach %', 'pct'], ['m4', 'GM ₹ L', 'lakh'], ['m5', 'GM %', 'pct'], ['m6', 'GP PSF / day', 'd1'], ['m7', 'Floor area sq ft', 'int']],
    DIV: [['ent_code', 'Division', 'txt'], ['m1', 'Sale ₹ L', 'lakh'], ['m2', 'Budget ₹ L', 'lakh'], ['m3', 'Ach %', 'pct'], ['m4', 'GM ₹ L', 'lakh'], ['m5', 'GM %', 'pct']],
    STSTK: [...ST, ['m7', 'All locations ₹ L', 'lakh'], ['m1', 'Main #0001 ₹ L', 'lakh'], ['m2', 'C-article ₹ L', 'lakh'], ['m3', 'Clearance #0006+17 ₹ L', 'lakh'], ['m9', 'Not opened #0005 ₹ L', 'lakh'],
      ['oth', 'Other locations ₹ L', 'lakh'], ['m4', '#0001 pcs', 'int'], ['m5', 'C-article pcs', 'int'], ['m6', '#0006+17 pcs', 'int'], ['m10', '#0005 pcs', 'int']],
    SSNDIV: [['grp1', 'Season', 'txt'], ['grp2', 'Division', 'txt'], ['m1', 'Sale ₹ L', 'lakh'], ['m3', 'Share of season', 'pct'], ['m6', 'Share of all sale', 'pct'], ['m2', 'Pcs', 'int'], ['m4', 'GM ₹ L', 'lakh'], ['m5', 'GM %', 'pct']],
    SSNSTK: [['grp1', 'Season', 'txt'], ['grp2', 'Division', 'txt'], ['m1', 'Stock ₹ L', 'lakh'], ['m3', 'Share of season', 'pct'], ['m5', 'Share of all stock', 'pct'], ['m2', 'Pcs', 'int'], ['m4', 'Of which at stores ₹ L', 'lakh']],
    LOYST: [...ST, ['m1', 'Cards sold', 'int'], ['m2', 'Card value ₹ L', 'lakh'], ['m3', 'Bills', 'int'], ['m4', 'Conversion', 'pct'], ['m5', "Members' sale ₹ L", 'lakh'],
      ['m6', 'Member share of sale', 'pct'], ['m11', 'Member bills', 'int'], ['m7', 'Benefit ₹ L', 'lakh'], ['m8', 'Repeat members', 'int'], ['m9', 'Members to date (home store)', 'int']],
    CARTST: [...ST, ['m1', 'C-article sale ₹ L', 'lakh'], ['m5', 'Share of store sale', 'pct'], ['m6', 'C GM %', 'pct'], ['m2', 'C pcs sold', 'int'], ['m4', 'Store sale ₹ L', 'lakh'],
      ['m7', 'C stock ₹ L (#0001)', 'lakh'], ['m8', 'C stock pcs', 'int'], ['m9', 'Days of cover', 'int']],
    CARTDIV: [['ent_code', 'Division', 'txt'], ['m1', 'C-article sale ₹ L', 'lakh'], ['m5', 'Share of division sale', 'pct'], ['m6', 'C GM %', 'pct'], ['m2', 'C pcs sold', 'int'], ['m4', 'Division sale ₹ L', 'lakh']],
    STATE: [['ent_code', 'State', 'txt'], ['m3', 'PSF / month', 'rs'], ['m10', 'Same-store growth', 'pct'], ['m11', 'Same-store sale ₹ L', 'lakh'], ['m12', 'Same-store LY ₹ L', 'lakh'], ['m4', 'Stores', 'int'], ['m1', 'Sale ₹ L', 'lakh'], ['m5', 'Budget ₹ L', 'lakh'], ['m6', 'Ach %', 'pct'], ['m8', 'GM %', 'pct'], ['m2', 'Area sq ft', 'int']],
    STPND: [...ST, ['m2', 'V01 > 2 days pcs', 'int'], ['m3', 'V01 > 2 days ₹ L', 'lakh'], ['m1', 'All V01 pcs', 'int'], ['m4', '#0005 pcs', 'int'], ['m5', '#0005 ₹ L', 'lakh'], ['m6', 'PRD HUs', 'int'], ['m8', 'PRD HUs > 2 days', 'int'], ['m7', 'PRD pcs', 'int'], ['m9', 'PRD ₹ L', 'lakh']],
    STFR: [...ST, ['m1', 'Fill rate', 'pct'], ['m2', 'MBQ pcs', 'int'], ['m3', 'Stock pcs', 'int'], ['m4', 'Short ₹ L', 'lakh'], ['m5', 'Categories < 85%', 'int'], ['m6', 'Categories', 'int']],
    RDC: [...ID, ['m7', 'All stock ₹ L', 'lakh'], ['m8', 'All stock pcs', 'int'], ['m4', 'Fresh ₹ L', 'lakh'], ['m3', 'Fresh pcs', 'int'], ['m6', 'Store returns (GRT) ₹ L', 'lakh'], ['m5', 'GRT pcs', 'int'],
      ['m9', 'Other bins ₹ L', 'lakh'], ['m10', 'Other bins pcs', 'int'], ['m1', '> 90 days ₹ L', 'lakh'], ['m2', '> 90 days pcs', 'int']],
    HUB: [...ID, ['m1', 'Stock ₹ L', 'lakh'], ['m2', 'HUs', 'int'], ['m3', '> 15 days ₹ L', 'lakh'], ['m4', '> 15 days HUs', 'int'], ['m5', 'Oldest (days)', 'int']],
    ITUP: [['ent_name', 'Lane', 'txt'], ['m1', 'HUs', 'int'], ['m2', 'Value ₹ L', 'lakh'], ['m3', 'HUs > 3 days', 'int'], ['m4', 'Value > 3 days ₹ L', 'lakh'], ['m5', 'Oldest (days)', 'int']],
    OTBDIV: [['ent_code', 'Division', 'txt'], ['m1', 'Current month pcs', 'int'], ['m3', 'Current over-bought pcs', 'int'], ['m5', 'Current budget pcs', 'int'], ['m2', 'Future months pcs', 'int'], ['m4', 'Future over-bought pcs', 'int'], ['m6', 'Future budget pcs', 'int']],
    ALCDIV: [['ent_code', 'Division', 'txt'], ['m1', 'Yesterday pcs', 'int'], ['m2', 'MTD pcs', 'int'], ['m7', 'YTD pcs', 'int'], ['m8', 'YTD sessions', 'int'], ['m3', 'Yesterday hold pcs', 'int'], ['m4', 'MTD hold pcs', 'int']],
    PODIV: [['ent_code', 'Division', 'txt'], ['m1', 'PO raised on the day ₹ L', 'lakh'], ['m3', 'PO raised this month ₹ L', 'lakh'], ['m5', 'Month budget ₹ L', 'lakh'], ['used', 'Month budget used', 'pct'], ['m6', 'PO raised this year ₹ L', 'lakh']],
    GRCDIV: [['ent_code', 'Division', 'txt'], ['m1', 'TD GRC ₹ L', 'lakh'], ['m2', 'TD pcs', 'int'], ['m5', 'TD POs', 'int'], ['m3', 'MTD GRC ₹ L', 'lakh'], ['m4', 'MTD pcs', 'int'], ['m6', 'MTD POs', 'int'], ['m7', 'YTD GRC ₹ L', 'lakh'], ['m8', 'YTD pcs', 'int']],
    FUNDOD: [['ent_name', 'Creditors', 'txt'], ['m1', 'Outstanding ₹ L', 'lakh'], ['m2', 'Overdue ₹ L', 'lakh'], ['m3', 'Overdue items', 'int'], ['m4', 'Avg days overdue', 'int'], ['m5', '1–30 d ₹ L', 'lakh'], ['m6', '31–60 d ₹ L', 'lakh'], ['m7', '61–90 d ₹ L', 'lakh'], ['m8', '> 90 d ₹ L', 'lakh']],
    EXP: [...ST, ['m1', 'Rent plan this month ₹ L', 'lakh'], ['m2', 'Rent plan last month ₹ L', 'lakh'], ['m3', 'Power plan this month ₹ L', 'lakh'], ['m4', 'Power plan last month ₹ L', 'lakh']],
  };
  DCOLS.ITDN = DCOLS.ITUP;
  // Phase 3 lists
  DCOLS.FLOORGE = [['ent_code', 'Gate entry', 'txt'], ['ent_name', 'Vendor', 'txt'], ['grp1', 'RDC', 'txt'], ['grp2', 'PO', 'txt'], ['m1', 'Invoice value ₹ L', 'lakh'],
    ['m2', 'Invoice qty', 'int'], ['m3', 'Days pending', 'int'], ['m4', 'Crates scanned', 'int'], ['m6', 'POs', 'int']];
  DCOLS.FLOORPA = [['ent_code', 'PO', 'txt'], ['ent_name', 'Vendor', 'txt'], ['grp1', 'RDC', 'txt'], ['m1', 'Value ₹ L', 'lakh'], ['m2', 'Pcs', 'int'], ['m4', 'Crates', 'int'],
    ['m3', 'Oldest (days)', 'int'], ['m5', 'Articles', 'int']];
  // 2026-12-10 lists
  DCOLS.POPNDDIV = [['ent_code', 'Division', 'txt'], ['grp1', 'Group', 'txt'], ['m3', 'Pending ₹ L', 'lakh'], ['m2', 'Pending pcs', 'int'], ['m1', 'POs', 'int'], ['m4', 'Ex-factory passed ₹ L', 'lakh'],
    ['m6', 'Ex-factory passed POs', 'int'], ['m5', 'Not released ₹ L', 'lakh'], ['m7', 'Plan POs ₹ L', 'lakh'], ['m8', 'Ad-hoc POs ₹ L', 'lakh']];
  DCOLS.PPTDIV = [['grp2', 'Division', 'txt'], ['grp1', 'Type', 'txt'], ['m1', 'Pending', 'int'], ['m2', 'Older than 7 days', 'int'], ['m3', 'Average age (days)', 'd1'], ['m4', 'At approval', 'int']];
  DCOLS.ASNDIV = [['grp1', 'Group', 'txt'], ['ent_code', 'Division', 'txt'], ['m1', 'POs ready', 'int'], ['m2', 'Pcs', 'int'], ['m3', 'Ready over 3 days', 'int'], ['m4', 'Average days ready', 'd1']];
  DCOLS.GRADEDIV = [['ent_code', 'Division', 'txt'], ['grp1', 'Group', 'txt'], ['m1', 'HH', 'int'], ['m2', 'H', 'int'], ['m3', 'N', 'int'], ['m4', 'V', 'int'], ['m5', 'VV', 'int'], ['m6', 'Graded articles', 'int'], ['m7', 'Sale MTD ₹ L', 'lakh']];
  DCOLS.STPSF = [...ST, ['m4', 'Stock ₹ / sq ft', 'rs'], ['m5', 'Floor #0001 ₹ / sq ft', 'rs'], ['m6', 'Pcs / sq ft', 'd1'], ['m7', 'Sale PSF / month, MTD', 'rs'], ['m1', 'Stock ₹ L', 'lakh'], ['m2', '#0001 ₹ L', 'lakh'], ['m3', 'Area sq ft', 'int']];
  DCOLS.BANK = [['ent_code', 'Bank', 'txt'], ['ent_name', 'Account', 'txt'], ['m1', 'Book balance ₹ L', 'lakh'], ['m2', 'Cash credit used ₹ L', 'lakh'], ['m3', 'WCDL ₹ L', 'lakh'],
    ['lim', 'Limit ₹ L', 'lakh'], ['unused', 'Unused limit ₹ L', 'lakh'], ['m6', 'Last SAP entry', 'ymd'], ['m7', 'Days since', 'int']];
  DCOLS.CASHST = [...ST, ['m1', 'Cash not deposited ₹ L', 'lakh'], ['m2', 'Cash collected, last 7 days ₹ L', 'lakh'], ['m3', 'Days of cash held', 'd1'], ['m4', 'Last deposit', 'ymd'],
    ['m5', 'Days since deposit', 'int'], ['m6', 'All tenders not settled ₹ L', 'lakh']];
  DCOLS.PAIDV = [['ent_code', 'Payee', 'txt'], ['ent_name', 'Name', 'txt'], ['grp1', 'Paid for', 'txt'], ['m1', 'Paid this month ₹ L', 'lakh'], ['m2', 'Paid on the day ₹ L', 'lakh'], ['m3', 'Payments', 'int']];
  DCOLS.DUEV = [['ent_code', 'Vendor', 'txt'], ['ent_name', 'Name', 'txt'], ['grp1', 'Type', 'txt'], ['m1', 'Still to pay this month ₹ L', 'lakh'], ['m2', 'Overdue ₹ L', 'lakh'], ['m3', 'Due next 7 days ₹ L', 'lakh'],
    ['m4', 'Paid this month ₹ L', 'lakh'], ['m5', 'Due later ₹ L', 'lakh'], ['m6', 'Open, no payment term ₹ L', 'lakh']];
  DCOLS.NSOST = [['ent_code', 'Store', 'txt'], ['ent_name', 'Name', 'txt'], ['grp1', 'Zone', 'txt'], ['grp2', 'State', 'txt'], ['m10', 'Opened', 'ymd'], ['m1', 'Cost ₹ L', 'lakh'], ['m2', 'Area sq ft', 'int'],
    ['m3', 'Cost ₹ / sq ft', 'rs'], ['m4', 'Budget ₹ L', 'lakh'], ['m5', 'Budget ₹ / sq ft', 'rs'], ['m6', 'Over budget ₹ L', 'lakh'], ['m7', 'Contribution / month ₹ L', 'lakh'],
    ['m8', 'Payback (months)', 'd1'], ['m9', 'Payback month', 'ym'], ['m11', 'Committed ₹ L', 'lakh'], ['m12', 'Still to pay ₹ L', 'lakh']];
  DCOLS.NSOHD = [['ent_code', 'Store', 'txt'], ['ent_name', 'Name', 'txt'], ['grp1', 'Head', 'txt'], ['grp2', 'Status', 'txt'], ['m1', 'Actual ₹ L', 'lakh'], ['m2', 'Budget ₹ L', 'lakh'], ['m3', '₹ / sq ft', 'rs']];
  DCOLS.GRCPRMC = [['ent_code', 'Major category', 'txt'], ['grp1', 'Division', 'txt'], ['grp2', 'Sub-division', 'txt'], ['m1', 'PR pcs', 'int'], ['m2', 'GRC pcs (to PR)', 'int'],
    ['m3', 'GRC % of PR', 'pct'], ['m6', 'Pace', 'pct'], ['m4', 'Over PR pcs', 'int'], ['m5', 'PO pcs', 'int']];

  let P = 'MTD', G = 'ALL', DATA = null, ASOF = null;
  // rows built per store status; every other row is company level and ignores the status buttons
  const STORE_ROWS = new Set(['LYS', 'STHRU', 'LOY', 'CART_SALE', 'SALE_SSN', 'INV_SSN', 'SALE_ST', 'SALE_SD', 'SALE_DIV', 'SALE_PSF', 'MRG_ST', 'MRG_SD', 'GPPSF_SD', 'INV_STSL', 'INV_STPD', 'INV_FR', 'EXP_RENT', 'EXP_POW']);
  const GLABEL = { ALL: 'All stores', OLD: 'Old stores', NEW: 'New stores', UPC: 'UPC stores' };
  try { P = localStorage.getItem('ceoCockpitPeriod') || 'MTD'; G = localStorage.getItem('ceoCockpitGroup') || 'ALL'; } catch (e) { /* storage off */ }
  if (!PERS.includes(P)) P = 'MTD';   // L-7D was retired from the focus buttons

  function api(path, opt = {}) {
    const o = { credentials: 'same-origin', headers: { Accept: 'application/json' }, ...opt };
    if (o.method && o.method !== 'GET') {
      const m = document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/);
      o.headers['X-CSRF-Token'] = m ? decodeURIComponent(m[1]) : '';
      o.headers['Content-Type'] = 'application/json';
    }
    return fetch(path, o).then(async r => {
      const j = await r.json().catch(() => ({}));
      if (r.status === 401) { location.href = '/?next=' + encodeURIComponent(location.pathname); throw new Error('Sign in'); }
      if (!r.ok) throw new Error(j.detail || j.error || ('HTTP ' + r.status));
      return j.data;
    });
  }

  const gOf = row => STORE_ROWS.has(row) ? G : 'ALL';
  const cellOf = (row, cell, per) => (DATA.cells || []).find(c => c.row === row && c.cell === cell && c.period === per && (c.grp || 'ALL') === gOf(row));

  // rows with no headline of their own show their main tile here (MTD for the TD / MTD pairs, last month for bills)
  const HEAD_CELL = { LOY: 'CARDS', ALLOC: 'MTD', PO: 'MTD', GRC: 'MTD', FLOOR_GE: 'CO', FLOOR_PA: 'CO', EXP_RENT: 'LM', EXP_POW: 'LM', INV_ITUP: 'ALL', INV_ITDN: 'ALL' };
  // the headline's main figure for one period (flow rows show it for TD, MTD and YTD side by side)
  function headMain(r, p) {
    if (!r.head && r.chips) {
      const ch = r.chips.find(c => c[0] === HEAD_CELL[r.row]) || r.chips.find(c => !c[0].startsWith('@'));
      return ch ? chipBody(ch[3], cellOf(r.row, ch[0], p))[0] : '–';
    }
    const a = cellOf(r.row, 'ALL', p);
    if (!a) return '–';
    return { ach: FMT.pct(a.pct), psf: FMT.rs(a.pct), ssn: FMT.cr(a.val), gm: FMT.pct(a.pct), gppsf: num(a.pct) === null ? '–' : '₹' + f(a.pct, 1) }[r.head] || '–';
  }
  // TD | MTD | YTD side by side; the focus period is the larger one
  const ppHtml = (fn, per) => `<div class="pp">${PERS.map(p => `<span class="${p === per ? 'f' : ''}"><i>${p}</i><b class="num">${fn(p)}</b></span>`).join('')}</div>`;

  function headline(r, per) {
    const tri = r.kind === 'flow';
    const out = h => tri ? h.replace(/<div class="v[^"]*">[\s\S]*?<\/div>/, ppHtml(p => headMain(r, p), per)) : h;
    return out(headline1(r, per));
  }
  function headline1(r, per) {
    if (r.head === 'grcpr') {
      const c = cellOf('GRCPR', 'CUR', 'TD');
      if (!c) return '<div class="hl"><div class="v na">–</div><div class="s">no PR for this month</div></div>';
      const pace = num(c.note), gap = CFGV('GRC_BEHIND') ?? 0.1;
      const t = pace === null ? '' : c.pct < pace - gap ? 'bad' : c.pct < pace ? 'warn' : 'good';
      return `<div class="hl"><div class="v num ${t}" style="color:var(--${t || 'ink'})">${FMT.pct(c.pct)}</div><div class="s num">GRC ${FMT.pcsL(c.val)} of PR ${FMT.pcsL(c.bgt)} · pro-rata pace ${FMT.pct(pace)} · ${f(c.n, 0)} categories over ${f(gap * 100, 0)} pts behind</div></div>`;
    }
    if (!r.head && r.chips) {
      const ch = r.chips.find(c => c[0] === HEAD_CELL[r.row]) || r.chips.find(c => !c[0].startsWith('@'));
      if (!ch) return '<div class="hl"></div>';
      const c = cellOf(r.row, ch[0], per);
      if (!c) return `<div class="hl"><div class="v na">–</div><div class="s">${esc(ch[1])}: no data</div></div>`;
      const [v, sub] = chipBody(ch[3], c);
      return `<div class="hl"><div class="v num">${v}</div><div class="s num">${esc(ch[1])} · ${sub}</div></div>`;
    }
    const a = cellOf(r.row, 'ALL', per);
    if (!a) return '<div class="hl"><div class="v na">–</div></div>';
    switch (r.head) {
      case 'ach': return `<div class="hl"><div class="v num">${FMT.pct(a.pct)}</div><div class="s num">Sale ${FMT.cr(a.val)} vs budget ${FMT.cr(a.bgt)} · ${f(a.n, 0)} ${r.ent === 'STORE' ? 'stores' : 'sub-divisions'}</div></div>`;
      case 'psf': return `<div class="hl"><div class="v num">${FMT.rs(a.pct)}</div><div class="s num">Company sale per sq ft per month · ${f(a.n, 0)} stores</div></div>`;
      case 'loy': {
        const k = cellOf('LOY', 'CARDS', per), m = cellOf('LOY', 'MSALE', per);
        return k ? `<div class="hl"><div class="v num">${f(k.n, 0)} cards</div><div class="s num">${FMT.cr(k.val)} card value${m ? ' · members ' + FMT.pct(m.pct) + ' of till sale (incl. GST)' : ''}</div></div>` : '<div class="hl"><div class="v na">–</div></div>';
      }
      case 'ssn': return `<div class="hl"><div class="v num">${FMT.cr(a.val)}</div><div class="s num">APP + GM sale · ${FMT.pcsL(a.qty)} · GM ${FMT.pct(num(a.val) ? a.bgt / a.val : null)}</div></div>`;
      case 'gm': return `<div class="hl"><div class="v num">${FMT.pct(a.pct)}</div><div class="s num">GM ${FMT.cr(a.val)} · ${f(a.pct / 0.3 * 100, 0)}% of the 30% target</div></div>`;
      case 'gppsf': return `<div class="hl"><div class="v num">₹${f(a.pct, 1)}</div><div class="s num">Company GM per sq ft per day</div></div>`;
      case 'stock': return `<div class="hl"><div class="v num">${FMT.cr(a.val)}</div><div class="s num">${FMT.pcsL(a.qty)} · ${f(a.n, 0)} ${r.row === 'INV_RDC' ? 'RDCs' : r.row === 'INV_STSL' ? 'stores' : 'locations'}</div></div>`;
      // season stock: the headline is the stock at stores (the company total is already the row above)
      case 'ssnstk': return `<div class="hl"><div class="v num">${FMT.cr(a.bgt)}</div><div class="s num">at stores, of ${FMT.cr(a.val)} in all locations · ${FMT.pcsL(a.qty)} · ${f(a.n, 0)} seasons</div></div>`;
      case 'fr': return `<div class="hl"><div class="v num">${FMT.pct(a.pct)}</div><div class="s num">Stock ÷ MBQ · ${f(a.n, 0)} stores</div></div>`;
      case 'hub': return `<div class="hl"><div class="v num">${FMT.cr(a.val)}</div><div class="s num">${f(a.n, 0)} HUs at hubs</div></div>`;
      case 'od': return `<div class="hl"><div class="v num">${FMT.cr(a.val)}</div><div class="s num">overdue of ${FMT.cr(a.bgt)} outstanding</div></div>`;
      default: return '<div class="hl"></div>';
    }
  }

  function chipBody(show, c) {
    if (!c) return ['–', 'no data'];
    switch (show) {
      case 'n': return [f(c.n, 0), c.bgt !== null && c.bgt !== undefined ? `sale ${FMT.cr(c.val)} · ach ${FMT.pct(c.pct)}` : `${FMT.cr(c.val)}`];
      case 'gm': return [f(c.n, 0), `GM ${FMT.cr(c.val)} · ${FMT.pct(c.pct)}`];
      case 'stock': return [FMT.cr(c.val), `${FMT.pcsL(c.qty)}${c.n !== null ? ' · ' + f(c.n, 0) + (c.n === 1 ? ' location' : ' locations') : ''}`];
      case 'share': return [FMT.cr(c.val), `${FMT.pcsL(c.qty)}${c.tot ? ' · ' + FMT.pct(c.val / c.tot) + ' of total' : ''}`];
      case 'ssn': return [FMT.cr(c.val), `${FMT.pct(c.pct)} of sale · ${FMT.pcsL(c.qty)} · GM ${FMT.pct(num(c.val) ? c.bgt / c.val : null)}`];
      case 'ssnstk': return [FMT.cr(c.val), `${FMT.pct(c.pct)} of stock · ${FMT.pcsL(c.qty)}`];
      case 'loycards': return [f(c.n, 0) + ' cards', `${FMT.cr(c.val)} · ${esc(c.note || '')}`];
      case 'loyconv': return [FMT.pct(c.pct), `${f(c.qty, 0)} cards on ${f(c.n, 0)} bills`];
      // till figures include GST, so the share is member till sale ÷ all till sale (both incl. GST), not ÷ the Sale section's figure
      case 'loymsale': return [FMT.cr(c.val), `${FMT.pct(c.pct)} of till sale ${FMT.cr(c.bgt)} (both incl. GST) · ${f(c.n, 0)} member bills`];
      case 'loyben': return [FMT.cr(c.val), `${FMT.pct(c.pct)} of members' sale`];
      case 'loyrep': return [f(c.n, 0) + ' members', `${FMT.pct(c.pct)} of ${f(c.qty, 0)} active members came back`];
      case 'loymem': return [f(c.n, 0), 'card holders to date'];
      case 'csale': return [FMT.cr(c.val), `${FMT.pct(c.pct)} of sale · GM ${FMT.pct(num(c.val) ? c.bgt / c.val : null)} · ${FMT.pcsL(c.qty)} · ${f(c.n, 0)} stores`];
      case 'v01': return [FMT.pcsL(c.qty), `${FMT.cr(c.val)} · ${f(c.n, 0)} stores · of ${FMT.pcsL(c.bgt)} in V01`];
      case 'st5': return [FMT.cr(c.val), `${FMT.pcsL(c.qty)} · ${f(c.n, 0)} stores`];
      case 'prd': return [f(c.n, 0) + ' HUs', `${FMT.pcsL(c.qty)} · ${FMT.cr(c.val)} · ${f(c.pct, 0)} HUs above 2 days`];
      case 'hu': return [f(c.n, 0) + ' HUs', FMT.cr(c.val)];
      case 'otb': return [FMT.pcsL(c.qty), `${f(c.n, 0)} divisions over-bought`];
      case 'alloc': return [FMT.pcsL(c.qty), `${f(c.n, 0)} ARS session${c.n === 1 ? '' : 's'}`];
      case 'po': return [FMT.cr(c.val), `${FMT.pct(c.pct)} of the month budget ${FMT.cr(c.bgt)}`];
      case 'grc': return [FMT.cr(c.val), `${FMT.pcsL(c.qty)} · ${f(c.n, 0)} POs`];
      case 'grcytd': return [FMT.cr(c.val), FMT.pcsL(c.qty)];
      case 'poytd': return [FMT.cr(c.val), 'no annual PO budget in the plan'];
      case 'grcpr': return [FMT.pct(c.pct), `${FMT.pcsL(c.val)} of PR ${FMT.pcsL(c.bgt)} · pace ${FMT.pct(c.note)}${num(c.qty) ? ' · ' + FMT.pcsL(c.qty) + ' over PR' : ''}`];
      case 'ge': return c.n ? [f(c.n, 0) + ' gate entries', `${FMT.cr(c.val)} · oldest ${f(c.pct, 0)} d`] : ['–', 'no gate entry pending'];
      case 'pa': return c.n ? [f(c.n, 0) + ' crates', `${FMT.pcsL(c.qty)} · ${FMT.cr(c.val)} · oldest ${f(c.pct, 0)} d`] : ['–', 'no put-away data'];
      case 'od': return [FMT.cr(c.val), `${f(c.n, 0)} items · avg ${f(c.pct, 0)} days late`];
      case 'exp': return [f(c.n, 0) + ' stores', `plan ${FMT.cr(c.bgt)}`];
      default: return [f(c.n, 0), ''];
    }
  }

  // 'data of 05 Nov · updated 06 Nov, 05:32'; amber 'previous day' when the source is behind the as-on day
  function freshNote(row) {
    const x = (DATA.fresh || {})[row === 'SALE_DIV' ? 'SALE_SD' : row];
    if (!x) return '';
    const ts = x.refreshed_at ? new Date(x.refreshed_at.replace(' ', 'T')) : null;
    const tsTxt = ts ? ts.toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false }) : '';
    const morningAfter = new Date(DATA.as_of + 'T00:00:00'); morningAfter.setDate(morningAfter.getDate() + 1);
    const behind = x.data_date ? x.data_date < DATA.as_of : (ts ? ts < morningAfter : false);
    const what = x.data_date ? 'data of ' + dmy(x.data_date).slice(0, 6) : '';
    const txt = [what, tsTxt ? 'updated ' + tsTxt : ''].filter(Boolean).join(' · ');
    // on time: only a small ⓘ with the detail on hover; late: the amber line stays on the page
    if (!behind) return `<span class="fr" title="${esc(txt + ' · source ' + x.src)}" style="cursor:help">ⓘ</span>`;
    return `<span class="fr old" title="Source ${esc(x.src)}">⚠ previous day · ${txt}</span>`;
  }

  function renderRow(r, blk) {
    if (r.kind === 'funds') return outlookRow(r);
    if (r.kind === 'x') return r.fn(r);
    // stock-type (pos) rows always show the latest position; another period adds a comparison with that earlier snapshot
    const per = r.kind === 'flow' ? P : 'TD';
    const cmpP = r.kind === 'pos' && P !== 'TD' ? P : null;
    const posNote = r.kind === 'flow' ? '' : 'as on ' + dmy(DATA.as_of) + (cmpP ? ` · vs ${dmy(DATA.position_dates[cmpP])}` : '');
    const chipDef = r.dyn === 'grcpr'
      ? (DATA.cells || []).filter(c => c.row === 'GRCPR' && c.cell !== 'CUR' && c.period === 'TD').sort((a, b) => (num(b.bgt) || 0) - (num(a.bgt) || 0))
          .map(c => [c.cell, c.cell, (() => { const pace = num(c.note), gap = CFGV('GRC_BEHIND') ?? 0.1; return pace === null ? '' : c.pct < pace - gap ? 'bad' : c.pct < pace ? 'warn' : 'good'; })(), 'grcpr'])
          .reduce((a, x) => a.concat([x]), cellOf('GRCPR', 'CUR', 'TD') ? [['CUR', 'All categories', '', 'grcpr']] : [])
      : (r.chips || []);
    const chips = chipDef.map(([cell, label, tone, show]) => {
      const tone0 = tone;
      if (cell === '@CDIV') {
        const c = cellOf(r.row, 'ALL', per);
        return `<button class="chip" ${c ? '' : 'disabled'} data-ent="CARTDIV" data-per="${per}" data-grp="${G}" data-flag="CART_SALE:DIV"
          data-title="C-article sale by division · ${PLABEL[per]}${G !== 'ALL' ? ' · ' + GLABEL[G] : ''}">
          <div class="l">${esc(label)}</div><div class="v">Open</div><div class="s">C-article sale and its share of each division's sale</div></button>`;
      }
      if (cell === '@STATE') {
        const c = cellOf('SALE_PSF', 'STATE', per);
        return `<button class="chip" ${c ? '' : 'disabled'} data-ent="STATE" data-per="${per}" data-grp="${G}" data-sort="m3"
          data-title="State-wise PSF · ${PLABEL[per]}${G !== 'ALL' ? ' · ' + GLABEL[G] : ''}">
          <div class="l">${esc(label)}</div><div class="v num">${c ? f(c.n, 0) + ' states' : '–'}</div><div class="s">${c ? esc(c.note || '') : 'no data'}</div></button>`;
      }
      if (cell === '@SSG' || cell === '@SSGUP' || cell === '@SSGDN') {
        // same-store growth: by state in the PSF row, by store in the Stores row
        const cfg = r.row === 'SALE_PSF' ? { ent: 'STATE', up: 'SSG_STATE:GROW', dn: 'SSG_STATE:DEGROW', unit: 'states', sort: 'm10', what: 'Same-store growth by state' }
          : { ent: 'STORE', up: 'SALE_ST:SSGUP', dn: 'SALE_ST:SSGDN', unit: 'stores', sort: 'ssg', what: 'Same-store growth by store' };
        const c = cellOf(r.row, 'SSG', per);
        const sg = num(c && c.pct);
        const flag = cell === '@SSGUP' ? cfg.up : cell === '@SSGDN' ? cfg.dn : '';
        const v = !c ? '–' : cell === '@SSG' ? (sg === null ? '–' : (sg >= 0 ? '+' : '') + f(sg * 100, 1) + '%')
          : f(cell === '@SSGUP' ? c.n : c.qty, 0) + ' ' + cfg.unit;
        // the state-wise PSF tile counts every state with sale; growth counts only states with a same-store base: say so
        const st = r.row === 'SALE_PSF' ? cellOf('SALE_PSF', 'STATE', per) : null;
        const base = c ? f((c.n || 0) + (c.qty || 0), 0) : '';
        const sub = !c ? 'no data' : cell === '@SSG' ? `${FMT.cr(c.val)} vs LY ${FMT.cr(c.bgt)} · ${esc(c.note || '')}${st ? ` · ${base} of ${f(st.n, 0)} states have a same-store base` : ''}`
          : `of ${base} ${cfg.unit} with a full-period same-store base`;
        const tone = cell === '@SSG' ? (sg === null ? '' : sg >= 0 ? 'good' : 'bad') : tone0;
        const vOf = p => { const x = cellOf(r.row, 'SSG', p); if (!x) return '–'; const g = num(x.pct);
          return cell === '@SSG' ? (g === null ? '–' : (g >= 0 ? '+' : '') + f(g * 100, 1) + '%') : f(cell === '@SSGUP' ? x.n : x.qty, 0); };
        const sn = !c ? '' : cell === '@SSGUP' ? c.n : cell === '@SSGDN' ? c.qty : '';
        return `<button class="chip ${c ? tone : 'na'}" ${c ? '' : 'disabled'} data-ent="${cfg.ent}" data-per="${per}" data-grp="${G}" data-flag="${flag}" data-sort="${cfg.sort}" data-row="${r.row}" data-cell="${cell}" data-label="${esc(label)}" data-n="${sn ?? ''}"
          data-title="${cfg.what}${flag ? (cell === '@SSGUP' ? ' · growing' : ' · degrowing') : ''} · ${PLABEL[per]}${G !== 'ALL' ? ' · ' + GLABEL[G] : ''}">
          <div class="l">${esc(label)}</div>${ppHtml(vOf, per)}<div class="s num">${sub}</div></button>`;
      }
      if (cell === '@DIV') {
        const n = (DATA.cells || []).filter(c => c.row === 'SALE_DIV' && c.period === per && c.cell === 'LT70' && (c.grp || 'ALL') === G).reduce((s, c) => s + (c.n || 0), 0);
        return `<button class="chip" data-ent="DIV" data-per="${per}" data-grp="${G}" data-title="Division-wise budget vs actual · ${PLABEL[per]} · ${GLABEL[G]}"><div class="l">${esc(label)}</div><div class="v">Open</div><div class="s">${n ? n + ' below 70%' : 'all divisions'}</div></button>`;
      }
      let c = cellOf(r.row, cell, per);
      const all = cellOf(r.row, 'ALL', per);
      // tiles hidden while empty (2026-12-07): no store trading without a budget, no SSNL season sale / stock
      if ((r.row === 'SALE_ST' && cell === 'NOBGT' || cell === 'SSNL') && (!c || Math.abs(num(c.val) || 0) < 5e4 && !num(c.n))) return '';
      if (c && show === 'share') c = { ...c, tot: num(all && all.val) };
      let [v, s] = chipBody(show, c);
      // a band with no store in it has no cell: show 0 (the row was built), not "no data"
      if (!c && all && (show === 'n' || show === 'gm')) { v = '0'; s = 'none in this band'; }
      if (cmpP && c) {
        const o = cellOf(r.row, cell, cmpP);
        const key = num(c.val) !== null && num(o && o.val) !== null ? 'val' : 'n';
        if (!o || num(o[key]) === null) s += ` · no ${dmy(DATA.position_dates[cmpP])} snapshot`;
        else {
          const d = c[key] - o[key];
          s += ` · ${d >= 0 ? '▲' : '▼'} ${key === 'val' ? FMT.cr(Math.abs(d)) : f(Math.abs(d), 0)} vs ${dmy(DATA.position_dates[cmpP])}`;
        }
      }
      const flag = r.row === 'GRCPR' ? (cell === 'CUR' ? '' : 'GRCPR:' + cleanDiv(cell))
        : (['ALL', 'S0001', 'CART', 'S0617', 'AGE90', 'FRESH', 'GRT', 'CUR', 'FUT', 'YD', 'MTD', 'TD', 'YTD', 'TRADING', 'NON_TRADING', 'GT3', 'CO'].includes(cell) || r.row === 'INV_STSL' || r.row === 'INV_RDC')
        && r.row !== 'EXP_RENT' && r.row !== 'EXP_POW' ? '' : `${r.row}:${cell}`;
      // the count the window checks its list against (only where the tile counts the list's lines)
      const tileN = c && ['n', 'gm', 'v01', 'exp', 'ge', 'grcpr', 'hu', 'pa'].includes(show) ? num(c.n) : null;
      const can = r.ent && c && !(show === 'n' && !c.n);
      const flag2 = r.row === 'LOY' ? '' : flag;
      const sort = (r.row === 'INV_STSL' ? { S0001: 'm1', CART: 'm2', S0617: 'm3', S0005: 'm9', OTHER: 'oth' }[cell]
        : r.row === 'INV_RDC' ? { FRESH: 'm4', GRT: 'm6', OTHER: 'm9', AGE90: 'm1' }[cell]
        : r.row === 'GRCPR' ? 'm1' : r.row === 'FLOOR_GE' ? 'm1' : r.row === 'FLOOR_PA' ? 'm1'
        : { V01GT2: 'm3', S0005: 'm5', PRD: 'm9', GT3: 'm4', ALL: 'm2', TRADING: 'm2', NON_TRADING: 'm2' }[cell]) || '';
      const dper = '';
      const tone2 = !c || num(c.n) === 0 && show === 'n' ? 'na' : tone;
      return `<button class="chip ${tone2}" ${can ? '' : 'disabled'} data-ent="${r.ent || ''}" data-per="${r.kind === 'flow' ? per : 'TD'}" data-flag="${flag2}" data-sort="${r.row === 'LOY' ? ({ CARDS: 'm1', CONV: 'm4', MSALE: 'm5', BENEFIT: 'm7', REPEAT: 'm8', MEMBERS: 'm9' }[cell] || 'm1') : sort}" data-asof="${dper}" data-grp="${gOf(r.row)}" data-row="${r.row}" data-cell="${esc(cell)}" data-label="${esc(label)}" data-n="${tileN ?? ''}"
        data-title="${esc(blk.name + ' · ' + r.label + ' · ' + label + (r.kind === 'flow' ? ' · ' + PLABEL[per] : '') + (gOf(r.row) !== 'ALL' ? ' · ' + GLABEL[G] : ''))}">
        <div class="l">${esc(label)}</div>${r.kind === 'flow' ? ppHtml(p => { const x = cellOf(r.row, cell, p); return x ? chipBody(show, x)[0] : (all && (show === 'n' || show === 'gm') ? '0' : '–'); }, per) : `<div class="v num">${v}</div>`}<div class="s num">${s}</div></button>`;
    }).join('');
    return `<div class="row${G !== 'ALL' && !STORE_ROWS.has(r.row) ? ' co' : ''}" ${rowIdOnce(r.row)}><div class="pl"><b>${esc(r.label)}</b><small>${esc(r.sub || '')}</small>${posNote ? `<br><small>${posNote}</small>` : ''}${freshNote(r.row)}</div>
      ${headline(r, per)}<div class="chips">${chips}</div></div>`;
  }

  function fundsRow(r) {
    const fd = DATA.funds || {};
    const one = (k, label) => {
      const x = fd[k] || {};
      const v = num(x.amount_cr);
      const tone = v === null ? 'na' : v < 0 ? 'bad' : 'good';
      return `<button class="chip ${tone}" disabled><div class="l">${label}</div><div class="v num">${v === null ? 'Not entered' : (v < 0 ? 'Negative ' : 'Positive ') + '₹' + f(Math.abs(v), 2) + ' Cr'}</div>
        <div class="s">${x.entered_by ? 'by ' + esc(x.entered_by) + ' · ' + new Date(x.entered_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : 'period from ' + dmy(x.period_start)}${x.note ? ' · ' + esc(x.note) : ''}</div></button>`;
    };
    return `<div class="row" ${rowIdOnce(r.row)}><div class="pl"><b>${esc(r.label)}</b><small>${esc(r.sub)}</small></div><div class="hl"><div class="s">Surplus or shortfall of funds, ₹ crore</div>
      ${DATA.can_edit_funds ? '<button class="btn" id="fedit" style="margin-top:6px">Enter outlook</button>' : ''}</div>
      <div class="chips">${one('month', 'Month outlook')}${one('week', 'Current-week outlook')}</div></div>`;
  }


  // ==== change set of 2026-12-10 (PULSE.SP_CEO_CKPT_EXT): B&M divisions and grades, PO menu, stock per sq ft, Finance and new stores ====
  // Figures no system holds (bank WC limits, new-store budget per sq ft, GST rate) are entered on this page into Pulse's own
  // database (DATA.settings, ops.ceo_setting); the page adds them to the built figures: unused limit, available funds, weeks
  // of payments covered, the fund outlook and budget vs actual. The build itself stays read-only for Pulse.
  const BUCKETS = [['MENS', 'Mens'], ['LADIES', 'Ladies'], ['KIDS', 'Kids'], ['GM', 'GM']];
  const GRADES = ['HH', 'H', 'N', 'V', 'VV'];
  const NSO_HEADS = [['FITOUT', 'Fit-out'], ['FIXTURE', 'Fixtures'], ['IT', 'IT'], ['LAUNCH', 'Signage and launch'], ['DEPOSIT', 'Security deposit'],
    ['PREOPEN', 'Pre-opening rent and salaries'], ['STOCK', 'Opening stock'], ['GST', 'GST on capex (estimate)'], ['OTHER', 'Other (brokerage, project)']];
  const PAID_CATS = [['VENDORS', 'Vendors (goods)'], ['RENT', 'Rent'], ['SALARY', 'Salaries'], ['ELEC', 'Electricity'], ['CAPEX', 'New-store capex'],
    ['TAXES', 'Taxes'], ['SERVICES', 'Other services'], ['LOANS', 'Loan repayments'], ['OTHER', 'Other']];
  const SETV = k => { const s = (DATA && DATA.settings || {})[k]; return s ? num(s.val) : null; };
  const c0 = (row, cell, per) => cellG(row, cell, per || 'TD', 'ALL');
  const ymd = v => { v = num(v); if (!v) return '–'; const s = String(Math.round(v)); return dmy(`${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}`); };
  const ym = v => { v = num(v); if (!v) return '–'; const s = String(Math.round(v)); return new Date(`${s.slice(0, 4)}-${s.slice(4, 6)}-01T00:00:00`).toLocaleDateString('en-IN', { month: 'short', year: '2-digit' }); };
  FMT.ymd = ymd; FMT.ym = ym;
  // a tile that opens a list; o: ent, per, flag, sort, grp, row, cell, label, title, n, tone, v, s, pp (TD | MTD | YTD values)
  function xchip(o) {
    const can = !!o.ent && o.ok !== false;
    return `<button class="chip ${o.tone || ''}" ${can ? '' : 'disabled'} data-ent="${o.ent || ''}" data-per="${o.per || 'TD'}" data-flag="${o.flag || ''}" data-sort="${o.sort || ''}" data-grp="${o.grp || 'ALL'}"
      data-row="${o.row || ''}" data-cell="${esc(o.cell || '')}" data-label="${esc(o.label)}" data-n="${o.n ?? ''}" data-title="${esc(o.title || o.label)}">
      <div class="l">${esc(o.label)}</div>${o.pp ? ppHtml(o.pp, P) : `<div class="v num">${o.v}</div>`}<div class="s num">${o.s || ''}</div></button>`;
  }
  const xhl = (v, s, t) => `<div class="hl"><div class="v num"${t ? ` style="color:var(--${t})"` : ''}>${v}</div><div class="s num">${s || ''}</div></div>`;
  const xrow = (row, label, sub, hl, chips, extra) => `<div class="row" ${rowIdOnce(row)}><div class="pl"><b>${esc(label)}</b><small>${esc(sub || '')}</small>${extra || ''}${freshNote(row)}</div>${hl}<div class="chips">${chips}</div></div>`;
  const setBtn = (what, label) => DATA.can_edit_funds ? `<br><button class="btn sm" data-set="${what}" style="margin-top:6px">${label}</button>` : '';

  // ---- banks, limits and available funds (the page's own arithmetic on top of the build) ----
  function bankLines() {
    return (DATA.banks || []).map(b => {
      const used = (num(b.m2) || 0) + (num(b.m3) || 0), lim = SETV('WC_LIMIT_' + b.ent_code) ?? num(b.m4);
      return { ...b, used, lim, unused: lim === null ? null : Math.max(0, lim - used) };
    });
  }
  function fundsCalc() {
    const B = bankLines(), cash = num((c0('FIN_BANK', 'CASH') || {}).val) || 0;
    const wc = B.filter(b => b.used > 0), noLim = wc.filter(b => b.lim === null);
    const lim = B.reduce((s, b) => s + (b.lim || 0), 0), used = B.reduce((s, b) => s + b.used, 0), unused = B.reduce((s, b) => s + (b.unused || 0), 0);
    const avail = cash + unused, wk = c0('FIN_OUTLOOK', 'WEEKS'), weekly = num(wk && wk.qty);
    const adj = k => { const c = c0('FIN_OUTLOOK', k); if (!c) return null; const sp = num(String(c.note || '').split('|')[0]) || 0; return { ...c, v: num(c.val) - sp + avail, parts: String(c.note || '').split('|').map(num) }; };
    return { B, cash, lim, used, unused, avail, noLim, weekly, weeks: weekly ? avail / weekly : null, month: adj('MONTH'), week: adj('WEEK') };
  }

  // ---- the B&M division panel: always open, under the strip ----
  function pieSvg(parts, title) {
    const tot = parts.reduce((s, p) => s + (num(p[1]) || 0), 0);
    if (!tot) return '<svg viewBox="-1 -1 2 2"></svg>';
    let a = -Math.PI / 2;
    return `<svg viewBox="-1.05 -1.05 2.1 2.1" role="img" aria-label="${esc(title)}">${parts.map(([g, n]) => {
      n = num(n) || 0; if (!n) return '';
      const tip = `<title>${esc(title)} · ${g}: ${f(n, 0)} articles (${FMT.pct(n / tot)})</title>`;
      if (n >= tot) return `<circle r="1" class="g-${g}">${tip}</circle>`;
      const a2 = a + n / tot * 2 * Math.PI, d = `M0 0L${Math.cos(a).toFixed(4)} ${Math.sin(a).toFixed(4)}A1 1 0 ${a2 - a > Math.PI ? 1 : 0} 1 ${Math.cos(a2).toFixed(4)} ${Math.sin(a2).toFixed(4)}Z`;
      a = a2; return `<path d="${d}" class="g-${g}">${tip}</path>`;
    }).join('')}</svg>`;
  }
  function gradePie(b, label) {
    const parts = GRADES.map(g => [g, (c0('GRADE', b + ':' + g) || {}).n]), tot = parts.reduce((s, p) => s + (num(p[1]) || 0), 0);
    return `<button class="bml pie" ${tot ? '' : 'disabled'} data-ent="GRADEDIV" data-per="TD" data-sort="m1" data-grp="ALL" data-row="GRADE" data-label="Article grades" data-title="Article grades by division${b === 'ALL' ? '' : ' · ' + esc(label)}">
      ${pieSvg(parts, label)}<ul>${parts.map(([g, n]) => `<li><i class="g-${g}"></i>${g} <b class="num">${f(n, 0)}</b> <small>${tot ? FMT.pct(n / tot) : ''}</small></li>`).join('')}</ul></button>`;
  }
  function bml(o) {
    return `<button class="bml ${o.tone || ''}" ${o.ent ? '' : 'disabled'} data-ent="${o.ent || ''}" data-per="${o.per || 'TD'}" data-flag="${o.flag || ''}" data-sort="${o.sort || ''}" data-grp="ALL"
      data-row="${o.row || ''}" data-label="${esc(o.label)}" data-title="${esc(o.title || o.label)}"><span class="l">${esc(o.label)}</span><span class="v num">${o.v}</span><span class="s num">${o.s || ''}</span></button>`;
  }
  function bmPanel() {
    if (!(DATA.cells || []).some(c => c.row === 'BM_SALE' || c.row === 'BM_POPND')) return '';
    const per = P, bper = P === 'YTD' ? 'YTD' : 'MTD', thr = CFGV('SALE_ACH_RED'), gmT = CFGV('GM_TARGET'), gap = CFGV('GRC_BEHIND') ?? 0.1;
    const card = ([b, name]) => {
      const s = c0('BM_SALE', b, per), g = c0('BM_GM', b, per), r = c0('BM_GRC', b), o = c0('BM_OTB', b), y = c0('BM_BUY', b, bper), p = c0('BM_POPND', b);
      const pace = r ? num(r.note) : null, oq = o ? num(o.qty) : null;
      const ratio = y && num(y.val) ? `1 : ${f(y.qty / y.val, 1)}` : '–';
      return `<div class="bmc"><h3>${name}</h3>
        ${bml({ label: `Sale · ${per}`, v: FMT.pct(s && s.pct), s: s ? `${FMT.cr(s.val)} of budget ${FMT.cr(s.bgt)}` : 'no data', tone: s ? toneOf(s.pct, thr, 1) : '',
          ent: 'DIV', per, sort: 'm3', row: 'SALE_SD', title: `Division sale vs budget · ${per}` })}
        ${bml({ label: `Gross profit · ${per}`, v: FMT.cr(g && g.val), s: g ? `GM ${FMT.pct(g.pct)} on sale ${FMT.cr(g.qty)}` : 'no data', tone: g ? toneOf(g.pct, gmT, 1) : '',
          ent: 'DIV', per, sort: 'm4', row: 'MRG_SD', title: `Division GM · ${per}` })}
        ${bml({ label: 'GRC against PR · month', v: FMT.pct(r && r.pct), s: r ? `${FMT.pcsL(r.val)} of PR ${FMT.pcsL(r.bgt)} · pace ${FMT.pct(pace)}` : 'no PR this month',
          tone: !r || pace === null ? '' : r.pct < pace - gap ? 'bad' : r.pct < pace ? 'warn' : 'good', ent: 'GRCPRMC', flag: b === 'GM' ? '' : 'GRCPR:' + b, sort: 'm1', row: 'GRCPR', title: `GRC against PR · ${name}` })}
        ${bml({ label: 'OTB pending · this month', v: FMT.pcsL(oq), s: o ? `${oq < 0 ? 'over-bought · ' : ''}budget ${FMT.pcsL(o.bgt)} · future months ${FMT.pcsL(o.val)}` : 'no data',
          tone: oq === null ? '' : oq < 0 ? 'bad' : 'good', ent: 'OTBDIV', sort: 'm1', row: 'OTB', title: 'OTB by division' })}
        ${bml({ label: `Ready-stock : planned buying · ${bper}`, v: ratio, s: y ? `ready ${FMT.pct(y.pct)} of PO value · ${FMT.cr(y.val)} ready vs ${FMT.cr(y.qty)} planned · ${f(y.n, 0)} ready-stock vendors` : 'no PO',
          ent: 'PODIV', per: 'TD', sort: 'm3', row: 'PO', title: 'PO raised by division' })}
        ${bml({ label: 'Pending POs', v: FMT.cr(p && p.val), s: p ? `${FMT.pcsL(p.qty)} · ${f(p.n, 0)} POs` : 'none', ent: 'POPNDDIV', flag: 'POPND:' + b, sort: 'm3', row: 'POPND', title: `Pending POs · ${name}` })}
        ${gradePie(b, name)}</div>`;
    };
    return `<section class="blk bmx" style="--c:var(--t-pur)"><div class="bh"><span class="dot"></span><h2>Divisions</h2><span class="sum num">sale, GP, GRC, OTB, buying mix, pending POs and article grades · ${per}</span></div>
      <div class="bmg">${BUCKETS.map(card).join('')}<div class="bmc"><h3>All divisions · article grades</h3>${gradePie('ALL', 'All divisions')}
      <p class="note" style="margin:6px 0 0">Article count by SRM grade (HH, H, N, V, VV), latest vendor-performance snapshot. Click a pie for the division list.</p></div></div></section>`;
  }

  // ---- extra rows inside the existing sections ----
  function psfRow() {
    const co = c0('INV_PSF', 'CO'), st = cellG('INV_PSF', 'STORE', 'TD', G), fl = cellG('INV_PSF', 'FLOOR', 'TD', G);
    return xrow('INV_PSF', 'Stock per sq ft', 'Stock ₹ ÷ store area', xhl(co ? FMT.rs(co.pct) : '–', co ? `company stock ${FMT.cr(co.val)} ÷ ${f(co.qty, 0)} sq ft of ${f(co.n, 0)} stores` : 'no data'),
      xchip({ label: 'Store stock per sq ft', v: FMT.rs(st && st.pct), s: st ? `${FMT.cr(st.val)} · ${f(st.n, 0)} stores${G !== 'ALL' ? ' · ' + GLABEL[G] : ''}` : 'no data', ent: st && 'STPSF', grp: G, sort: 'm4', row: 'INV_PSF', title: 'Stock per sq ft by store' })
      + xchip({ label: 'Store floor stock per sq ft (#0001)', v: FMT.rs(fl && fl.pct), s: fl ? `${FMT.cr(fl.val)} on the floor` : 'no data', ent: fl && 'STPSF', grp: G, sort: 'm5', row: 'INV_PSF', title: 'Floor stock per sq ft by store' }),
      `<br><small>as on ${dmy(DATA.as_of)}</small>`);
  }
  function poRows() {
    const a = c0('POPND', 'ALL'), x = c0('POPND', 'EXF'), u = c0('POPND', 'UNREL');
    const r1 = xrow('POPND', 'Pending POs', 'Open merchandise PO quantity and value', xhl(FMT.cr(a && a.val), a ? `${FMT.pcsL(a.qty)} · ${f(a.n, 0)} POs` : 'no data'),
      BUCKETS.map(([b, name]) => { const c = c0('BM_POPND', b); return xchip({ label: name, v: FMT.cr(c && c.val), s: c ? `${FMT.pcsL(c.qty)} · ${f(c.n, 0)} POs` : 'none', ent: c && 'POPNDDIV', flag: 'POPND:' + b, sort: 'm3', row: 'POPND', title: `Pending POs · ${name}` }); }).join('')
      + xchip({ label: 'Ex-factory date passed', tone: x && num(x.val) ? 'bad' : '', v: FMT.cr(x && x.val), s: x ? `${FMT.pcsL(x.qty)} · ${f(x.n, 0)} POs` : 'none', ent: 'POPNDDIV', sort: 'm4', row: 'POPND', title: 'Pending POs past the ex-factory date' })
      + xchip({ label: 'Not yet released', tone: 'warn', v: FMT.cr(u && u.val), s: u ? `${FMT.pcsL(u.qty)} · ${f(u.n, 0)} POs` : 'none', ent: 'POPNDDIV', sort: 'm5', row: 'POPND', title: 'Pending POs not yet released' }),
      `<br><small>as on ${dmy(DATA.as_of)}</small>`);
    const pr = c0('PPT', 'PRES'), pd = c0('PPT', 'V2PD'), g7 = c0('PPT', 'GT7');
    const tot = (num(pr && pr.n) || 0) + (num(pd && pd.n) || 0);
    const r2 = xrow('PPT', 'Presentations pending', 'SRM presentations and product development not yet closed', xhl(f(tot, 0), `${g7 ? f(g7.n, 0) : 0} older than 7 days`, g7 && num(g7.n) ? 'bad' : ''),
      xchip({ label: 'Presentations', v: f(pr && pr.n, 0), s: pr ? `${f(pr.qty, 0)} older than 7 days · average ${f(pr.pct, 0)} days` : 'none', ent: 'PPTDIV', flag: 'PPT:PRES', sort: 'm1', row: 'PPT', title: 'Presentations pending by division' })
      + xchip({ label: 'Product development (V2PD)', v: f(pd && pd.n, 0), s: pd ? `${f(pd.qty, 0)} older than 7 days · average ${f(pd.pct, 0)} days` : 'none', ent: 'PPTDIV', flag: 'PPT:V2PD', sort: 'm1', row: 'PPT', title: 'Product development pending by division' })
      + xchip({ label: 'Older than 7 days', tone: 'bad', v: f(g7 && g7.n, 0), s: `of ${f(tot, 0)} pending`, ent: 'PPTDIV', flag: 'PPT:GT7', sort: 'm2', row: 'PPT', title: 'Presentations older than 7 days' }));
    const asn = c0('ASNRDY', 'ALL');
    const r3 = xrow('ASNRDY', 'Ready for ASN', 'POs the vendor has marked ready, ASN not yet made', xhl(asn ? f(asn.n, 0) + ' POs' : '–', asn ? FMT.pcsL(asn.qty) : 'none'),
      xchip({ label: 'Ready over 3 days', tone: asn && num(asn.pct) ? 'bad' : '', v: f(asn && asn.pct, 0) + ' POs', s: `of ${f(asn && asn.n, 0)} ready`, ent: 'ASNDIV', sort: 'm3', row: 'ASNRDY', title: 'Ready for ASN by division' }));
    return r1 + r2 + r3;
  }
  function finRows() {
    const F = fundsCalc(), per = P;
    // banks and working capital
    const stale = c0('FIN_BANK', 'STALE');
    const bankChips = F.B.map(b => xchip({ label: b.ent_name || b.ent_code, tone: /STALE/.test(b.flags || '') ? 'warn' : '',
      v: num(b.m1) < 0 ? '−' + FMT.cr(-b.m1) : FMT.cr(b.m1), s: `${b.used > 0 ? `WC used ${FMT.cr(b.used)} · ${b.lim === null ? '<b>limit not entered</b>' : `limit ${FMT.cr(b.lim)} · unused ${FMT.cr(b.unused)}`} · ` : ''}last entry ${ymd(b.m6)}`,
      ent: 'BANK', sort: 'm1', row: 'FIN_BANK', title: 'Balance by bank' })).join('')
      + (stale && num(stale.n) ? xchip({ label: 'No entry for over 3 days', tone: 'warn', v: f(stale.n, 0) + ' banks', s: `${FMT.cr(stale.val)} · reconcile with the bank statement`, ent: 'BANK', flag: 'FIN_BANK:STALE', sort: 'm7', row: 'FIN_BANK', n: stale.n, title: 'Banks with no SAP entry for over 3 days' }) : '');
    const r1 = xrow('FIN_BANK', 'Banks and working capital', 'SAP book balance by bank; limits entered here',
      xhl(FMT.cr(F.avail), `available funds = bank balance ${FMT.cr(F.cash)} + unused limit ${FMT.cr(F.unused)} · WC used ${FMT.cr(F.used)}${F.lim ? ' of ' + FMT.cr(F.lim) : ''}${F.noLim.length ? ` · <b>${F.noLim.length} bank limit${F.noLim.length > 1 ? 's' : ''} not entered</b>` : ''}`, F.avail < 0 ? 'bad' : ''),
      bankChips, `<br><small>as on ${dmy(DATA.as_of)}</small>${setBtn('WC', 'Enter limits')}`);
    // collections
    const co = p => c0('FIN_COLL', 'ALL', p), cc = co(per);
    const r2 = xrow('FIN_COLL', 'Sale collected and banked', 'Store collections (all tenders) and what the bank has credited',
      xhl(FMT.pct(cc && cc.pct), cc ? `banked ${FMT.cr(cc.val)} of ${FMT.cr(cc.bgt)} collected · ${per}` : 'no data'),
      xchip({ label: 'Collected (reported)', pp: p => FMT.cr((co(p) || {}).bgt), s: 'all tenders, as reported by the stores' })
      + xchip({ label: 'Banked / settled', pp: p => FMT.cr((co(p) || {}).val), s: 'cash deposits and card / UPI settlements credited' })
      + xchip({ label: 'Banked against reported', pp: p => FMT.pct((co(p) || {}).pct), s: 'card and UPI settle a day or two late, so TD and early MTD run low' })
      + xchip({ label: 'of which cash collected', pp: p => FMT.cr((co(p) || {}).qty), s: 'cash tender only' }));
    const ca = c0('FIN_CASH', 'ALL'), c2 = c0('FIN_CASH', 'GT2D'), cm = c0('FIN_CASH', 'ALLMOP');
    const r3 = xrow('FIN_CASH', 'Store cash not yet deposited', 'Cash at stores not yet in the bank', xhl(FMT.cr(ca && ca.val), ca ? `${f(ca.n, 0)} stores · cash collected in the last 7 days ${FMT.cr(ca.qty)}` : 'no data', 'warn'),
      xchip({ label: `Held over ${f(CFGV('CASH_HELD_DAYS') ?? 2, 0)} days of cash`, tone: 'bad', v: f(c2 && c2.n, 0) + ' stores', s: c2 ? FMT.cr(c2.val) : 'none', ent: 'CASHST', flag: 'FIN_CASH:GT2D', sort: 'm1', row: 'FIN_CASH', n: c2 && c2.n, title: 'Stores holding cash over the limit' })
      + xchip({ label: 'All stores', v: FMT.cr(ca && ca.val), s: ca ? `${f(ca.n, 0)} stores` : '', ent: 'CASHST', sort: 'm1', row: 'FIN_CASH', title: 'Store cash not yet deposited' })
      + xchip({ label: 'All tenders not yet settled', v: FMT.cr(cm && cm.val), s: 'cash + card + UPI', ent: 'CASHST', sort: 'm6', row: 'FIN_CASH', title: 'All tenders not yet settled by store' }), `<br><small>as on ${dmy(DATA.as_of)}</small>`);
    // paid out
    const pa = (k, p) => c0('FIN_PAID', k, p), fd = pa('FD', per);
    const r4 = xrow('FIN_PAID', 'Paid out', 'Payments from the bank accounts, by what they paid', xhl(FMT.cr((pa('ALL', per) || {}).val), `${per} · fixed deposits placed are not counted${fd ? ' (' + FMT.cr(fd.val) + ')' : ''}`),
      PAID_CATS.map(([k, l]) => xchip({ label: l, pp: p => FMT.cr((pa(k, p) || { val: 0 }).val), s: (() => { const c = pa(k, per); return c ? `${f(c.n, 0)} payments · ${FMT.pct(c.val / ((pa('ALL', per) || {}).val || 1))} of ${per}` : 'none in ' + per; })(),
        ent: 'PAIDV', flag: 'FIN_PAID:' + k, sort: 'm1', row: 'FIN_PAID', title: `${l} paid this month, by payee` })).join(''));
    // to be paid this month
    const du = k => c0('FIN_DUE', 'ALL:' + k), tr = k => c0('FIN_DUE', 'TRADING:' + k), nt = k => c0('FIN_DUE', 'NON_TRADING:' + k);
    const split = k => `trading ${FMT.cr((tr(k) || {}).val)} · non-trading ${FMT.cr((nt(k) || {}).val)}`;
    const dc = (k, l, tone, sort, flag) => xchip({ label: l, tone, v: FMT.cr((du(k) || {}).val), s: split(k), ent: 'DUEV', flag, sort, row: 'FIN_DUE', title: l + ' · by vendor' });
    const tot = du('TOTAL'), bal = du('BAL');
    const r5 = xrow('FIN_DUE', 'To be paid this month', 'Vendor items due by month-end (payment-term date)', xhl(FMT.cr(bal && bal.val), `still to pay of ${FMT.cr(tot && tot.val)} due this month · ${FMT.cr((du('PAID') || {}).val)} paid`),
      dc('TOTAL', 'Total due this month', '', 'm1') + dc('PAID', 'Paid so far', 'good', 'm4') + dc('BAL', 'Balance to pay', '', 'm1') + dc('OVERDUE', 'Already overdue', 'bad', 'm2', 'FIN_DUE:OVERDUE')
      + dc('NEXT7', 'Falls due in the next 7 days', 'warn', 'm3', 'FIN_DUE:NEXT7') + dc('NOTERMS', 'Open items with no payment term (not counted above)', '', 'm6', 'FIN_DUE:NOTERMS'), `<br><small>as on ${dmy(DATA.as_of)}</small>`);
    // net cash movement and cover
    const ne = p => c0('FIN_NET', 'ALL', p), l28 = c0('FIN_NET', 'L28'), n0 = ne(per);
    const r6 = xrow('FIN_NET', 'Net cash movement', 'Money in less money out of the bank accounts (fixed deposits left out)', xhl(n0 ? (n0.val >= 0 ? '+' : '−') + FMT.cr(Math.abs(n0.val)) : '–', n0 ? `in ${FMT.cr(n0.qty)} · out ${FMT.cr(n0.bgt)} · ${per}` : 'no data', n0 && n0.val < 0 ? 'bad' : 'good'),
      xchip({ label: 'Money in', pp: p => FMT.cr((ne(p) || {}).qty), s: 'collections, settlements, loans drawn' })
      + xchip({ label: 'Money out', pp: p => FMT.cr((ne(p) || {}).bgt), s: 'all payments' })
      + xchip({ label: 'Net', pp: p => { const x = ne(p); return x ? (x.val >= 0 ? '+' : '−') + FMT.cr(Math.abs(x.val)) : '–'; }, s: l28 ? `last 28 days ${l28.val >= 0 ? '+' : '−'}${FMT.cr(Math.abs(l28.val))}` : '' })
      + xchip({ label: 'Weeks of payments covered', tone: F.weeks === null ? '' : F.weeks < 1 ? 'bad' : F.weeks < 2 ? 'warn' : 'good', v: F.weeks === null ? '–' : f(F.weeks, 1) + ' weeks',
        s: `available funds ${FMT.cr(F.avail)} ÷ average payments ${FMT.cr(F.weekly)} a week (last 28 days)${F.noLim.length ? ' · limits not all entered' : ''}` }));
    return { r1, r2, r3, r4, r5, r6, F };
  }
  // the fund outlook, worked out: available funds + expected money in − vendor dues − other payments, to month-end / week-end
  function outlookRow(r) {
    const F = fundsCalc(), fd = DATA.funds || {};
    const one = (x, label) => {
      if (!x) return xchip({ label, v: '–', s: 'not built today' });
      const [, inn, dues, oth] = x.parts;
      return xchip({ label, tone: x.v < 0 ? 'bad' : 'good', v: (x.v < 0 ? 'Short ' : 'Surplus ') + FMT.cr(Math.abs(x.v)),
        s: `funds ${FMT.cr(F.avail)} + money in ${FMT.cr(inn)} − vendor dues ${FMT.cr(dues)} − other payments ${FMT.cr(oth)}` });
    };
    const fin = k => { const x = fd[k] || {}, v = num(x.amount_cr); return v === null ? '' : xchip({ label: `Finance's view · ${k === 'month' ? 'month' : 'week'}`, tone: v < 0 ? 'bad' : 'good',
      v: (v < 0 ? 'Short ₹' : 'Surplus ₹') + f(Math.abs(v), 2) + ' Cr', s: `${x.entered_by ? 'by ' + esc(x.entered_by) + ' · ' + new Date(x.entered_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : ''}${x.note ? ' · ' + esc(x.note) : ''}` }); };
    return xrow(r.row, 'Fund outlook', 'Worked out from the rows above', xhl(F.month ? (F.month.v < 0 ? 'Short ' : 'Surplus ') + FMT.cr(Math.abs(F.month.v)) : '–', 'by month-end · money in at the last 28 days\' daily rate',
      F.month && F.month.v < 0 ? 'bad' : 'good'),
      one(F.month, 'Month-end') + one(F.week, 'This week (to Sunday)') + fin('month') + fin('week'),
      DATA.can_edit_funds ? '<br><button class="btn sm" id="fedit" style="margin-top:6px">Add Finance\'s own view</button>' : '');
  }
  // new stores: this year's openings against budget, by head; stores under fit-out
  function nsoBudget() {
    const rates = NSO_HEADS.map(([h]) => [h, SETV('NSO_BGT_' + h)]), set = rates.filter(x => x[1] !== null);
    return { rates: Object.fromEntries(rates), psf: set.length ? set.reduce((s, x) => s + x[1], 0) : null, nSet: set.length };
  }
  function nsoGst() {
    const r = SETV('NSO_GST_RATE'), sf = c0('NSO', 'GST');
    if (r === null || !sf) return null;
    const base = ['FITOUT', 'FIXTURE', 'IT'].reduce((s, h) => s + (num((c0('NSO', h) || {}).val) || 0), 0);
    return { val: base * r, delta: base * r - (num(sf.val) || 0) };
  }
  function nsoRows() {
    const all = c0('NSO', 'ALL'); if (!all) return '';
    const bg = nsoBudget(), gst = nsoGst(), area = num(all.qty) || 0, n = num(all.n) || 0;
    const tot = (num(all.val) || 0) + (gst ? gst.delta : 0), psf = area ? tot / area : null, perSt = n ? tot / n : null;
    const vsB = bg.psf === null ? 'no budget entered' : `budget ${FMT.rs(bg.psf)} / sq ft${bg.nSet < NSO_HEADS.length ? ` (${bg.nSet} of ${NSO_HEADS.length} heads)` : ''} · ${psf > bg.psf ? '▲ over by ' : '▼ under by '}${FMT.rs(Math.abs(psf - bg.psf))}`;
    const pb = c0('NSO', 'PAYBACK');
    const heads = NSO_HEADS.map(([h, l]) => {
      const c = c0('NSO', h); let v = num(c && c.val); if (h === 'GST' && gst) v = gst.val;
      const r = bg.rates[h], ps = area && v !== null ? v / area : null;
      return xchip({ label: l, tone: r === null || ps === null ? '' : ps > r ? 'bad' : 'good', v: FMT.rs(ps) + ' / sq ft', s: `${FMT.cr(v)}${r === null ? '' : ' · budget ' + FMT.rs(r)}${n ? ' · ' + FMT.L(v / n) + ' a store' : ''}`,
        ent: 'NSOHD', sort: 'm1', row: 'NSO', title: `New-store cost by head and store` });
    }).join('');
    const r1 = xrow('NSO', "This year's openings: cost", 'Capex, deposits, pre-opening costs, GST and opening stock per store',
      xhl(`${FMT.cr(perSt)} a store`, `${FMT.rs(psf)} per sq ft · ${f(n, 0)} stores · ${FMT.cr(tot)} in all · ${vsB}`, bg.psf === null ? '' : psf > bg.psf ? 'bad' : 'good'),
      heads + xchip({ label: 'Payback (median)', v: pb ? f(pb.pct, 0) + ' months' : '–', s: pb ? `${f(pb.n, 0)} stores with 3 full months of trading · cost ÷ monthly contribution` : 'no store with 3 full months yet',
        ent: 'NSOST', flag: 'NSO:OPENED', sort: 'm8', row: 'NSO', title: "This year's openings · cost, budget and payback" }),
      setBtn('NSO', 'Enter budgets'));
    const u = c0('NSO_UC', 'ALL');
    const r2 = u ? xrow('NSO_UC', 'Stores under fit-out', 'UPC stores: fit-out and service POs raised', xhl(FMT.cr(u.val) + ' committed', `${FMT.cr(u.qty)} still to pay · ${f(u.n, 0)} stores`),
      xchip({ label: 'Committed', v: FMT.cr(u.val), s: `${f(u.n, 0)} stores`, ent: 'NSOST', flag: 'NSO:UPC', sort: 'm11', row: 'NSO_UC', title: 'Stores under fit-out' })
      + xchip({ label: 'Still to pay', tone: 'warn', v: FMT.cr(u.qty), s: 'PO value not yet invoiced', ent: 'NSOST', flag: 'NSO:UPC', sort: 'm12', row: 'NSO_UC', title: 'Stores under fit-out · still to pay' })
      + xchip({ label: 'Expected payback (median)', v: f(u.pct, 0) + ' months', s: 'estimate: the larger of committed or the average cost per sq ft, ÷ the average contribution per sq ft', ent: 'NSOST', flag: 'NSO:UPC', sort: 'm8', row: 'NSO_UC', title: 'Stores under fit-out · expected payback' })) : '';
    return r1 + r2;
  }

  // ---- settings entry: bank limits, new-store budget per sq ft, GST rate ----
  function openSettings(what) {
    const S = DATA.settings || {}, by = k => S[k] ? ` <small>· ${esc(S[k].by)}, ${new Date(S[k].at).toLocaleDateString('en-IN', { day: '2-digit', month: 'short' })}</small>` : '';
    const fields = what === 'WC'
      ? bankLines().map(b => [`WC_LIMIT_${b.ent_code}`, `${b.ent_name || b.ent_code} · limit, ₹ crore`, b.lim === null ? '' : +(b.lim / 1e7).toFixed(2), 1e7])
      : NSO_HEADS.map(([h, l]) => [`NSO_BGT_${h}`, `${l} · ₹ per sq ft`, SETV('NSO_BGT_' + h) ?? '', 1]).concat([['NSO_GST_RATE', 'GST rate on capex, %', SETV('NSO_GST_RATE') === null ? '' : SETV('NSO_GST_RATE') * 100, 0.01]]);
    $('stitle').textContent = what === 'WC' ? 'Working-capital limits' : 'New-store budget';
    $('snote').textContent = what === 'WC' ? 'Sanctioned limit per bank (cash credit + WCDL). Leave blank where there is none.' : 'Budget per sq ft of store area, entered once; the cockpit multiplies it by each store\'s area.';
    $('sfields').innerHTML = fields.map(([k, l, v, mul]) => `<label>${esc(l)}${by(k)}<input type="number" step="any" min="0" data-k="${k}" data-mul="${mul}" data-was="${v}" value="${v}"></label>`).join('');
    $('sdlg').showModal();
  }
  $('sform').addEventListener('submit', ev => {
    if (ev.submitter && ev.submitter.value !== 'ok') return;
    ev.preventDefault();
    const ch = [...$('sfields').querySelectorAll('input')].filter(i => i.value !== i.dataset.was)
      .map(i => ({ key: i.dataset.k, val: i.value === '' ? null : +i.value * +i.dataset.mul }));
    if (!ch.length) { $('sdlg').close(); return; }
    $('ssave').disabled = true;
    ch.reduce((p, b) => p.then(() => api('/api/v1/ceo/settings', { method: 'PUT', body: JSON.stringify(b) })), Promise.resolve())
      .then(() => { $('sdlg').close(); load(ASOF); })
      .catch(e => { const i = $('sfields').querySelector('input'); if (i) { i.setCustomValidity(e.message); i.reportValidity(); setTimeout(() => i.setCustomValidity(''), 3000); } })
      .finally(() => { $('ssave').disabled = false; });
  });

  // ==== Phase 2 (2026-12-07): summary strip, needs-attention list, collapsible sections, data-pending list ===========
  const cellG = (row, cell, per, grp) => (DATA.cells || []).find(c => c.row === row && c.cell === cell && c.period === per && (c.grp || 'ALL') === grp);
  // thresholds and owners come from PULSE.CEO_CKPT_SETTING via the build (ROW_CODE 'CFG'): VAL in PCT, owner in NOTE
  const CFGV = k => { const c = DATA && cellG('CFG', k, 'TD', 'ALL'); return c ? num(c.pct) : null; };
  const OWNER = k => { const c = DATA && cellG('CFG', 'OWN_' + k, 'TD', 'ALL'); return (c && c.note) || null; };
  // 30-day trend per key: NOTE 'YYYY-MM-DD:v,…'
  function series(key) {
    const c = cellG('TREND', key, 'TD', 'ALL');
    return !c || !c.note ? [] : c.note.split(',').map(x => { const [d, v] = x.split(':'); return [d, num(v)]; }).filter(x => x[1] !== null).sort((a, b) => a[0] < b[0] ? -1 : 1);
  }
  // worse three periods running: the last three day-on-day moves all in the bad direction (dir +1 = higher is better)
  function worsening(key, dir) {
    const v = series(key).map(x => x[1]).slice(-4);
    return v.length === 4 && [1, 2, 3].every(i => Math.sign(v[i] - v[i - 1]) === -dir);
  }
  // red = on the wrong side of the threshold; amber = within AMBER_BAND of it, or worse three periods running; grey = no threshold
  function toneOf(v, thr, dir, key) {
    v = num(v); if (v === null) return 'na';
    if (thr === null || thr === undefined) return '';
    if ((v - thr) * dir < 0) return 'bad';
    const band = CFGV('AMBER_BAND') ?? 0.1;
    if (thr !== 0 && Math.abs(v - thr) <= band * Math.abs(thr)) return 'warn';
    return key && worsening(key, dir) ? 'warn' : 'good';
  }
  function spark(key) {
    const s = series(key);
    if (s.length < 2) return `<div class="s">trend starts ${s.length ? dmy(s[0][0]).slice(0, 6) : 'with the next build'}</div>`;
    const v = s.map(x => x[1]), lo = Math.min(...v), hi = Math.max(...v), w = 100 / (v.length - 1);
    const pts = v.map((y, i) => `${(i * w).toFixed(1)},${(22 - (hi > lo ? (y - lo) / (hi - lo) : 0.5) * 20).toFixed(1)}`).join(' ');
    return `<svg viewBox="0 0 100 24" preserveAspectRatio="none" aria-label="${v.length}-day trend"><title>${esc(dmy(s[0][0]))} – ${esc(dmy(s[s.length - 1][0]))}</title><polyline points="${pts}"/></svg>`;
  }
  const arrow = (a, b) => num(a) === null || num(b) === null ? '' : a > b ? '▲' : a < b ? '▼' : '■';
  const sgn = v => num(v) === null ? '–' : (v >= 0 ? '+' : '') + f(v * 100, 1) + '%';

  // the twelve tiles of the summary strip: each says what, how much, compared with what, which way, and its colour
  function tiles() {
    const per = P, T = [];
    const lys = p => cellOf('LYS', 'ALL', p);
    const sale = p => cellOf('SALE_ST', 'ALL', p);
    { const c = sale(per), l = lys(per);
      T.push({ l: 'Net sale', go: 'SALE_ST', key: 'ACH_MTD', pp: p => FMT.pct((sale(p) || {}).pct),
        v: FMT.cr(c && c.val), s: c ? `${FMT.pct(c.pct)} of budget ${FMT.cr(c.bgt)} · ${l && num(l.val) ? `${arrow(c.val, l.val)} ${sgn(c.val / l.val - 1)} vs LY ${FMT.cr(l.val)}` : 'no LY'}` : 'no data',
        t: toneOf(c && c.pct, CFGV('SALE_ACH_RED'), 1, 'ACH_MTD'), cap: 'achievement' }); }
    { const c = cellOf('SALE_ST', 'SSG', per);
      T.push({ l: 'Same-store growth', go: 'SALE_ST', key: 'SSG_MTD', pp: p => sgn((cellOf('SALE_ST', 'SSG', p) || {}).pct),
        v: sgn(c && c.pct), s: c ? `${f(c.n, 0)} stores growing, ${f(c.qty, 0)} degrowing · ${FMT.cr(c.val)} vs LY ${FMT.cr(c.bgt)}` : 'no data',
        t: toneOf(c && c.pct, CFGV('SSG_RED'), 1, 'SSG_MTD') }); }
    { const c = cellOf('SALE_PSF', 'ALL', per), b = cellOf('SALE_PSF', 'B1', per), low = CFGV('PSF_LOW');
      T.push({ l: 'Sale per sq ft / month', go: 'SALE_PSF', key: 'PSF_MTD', pp: p => FMT.rs((cellOf('SALE_PSF', 'ALL', p) || {}).pct),
        v: FMT.rs(c && c.pct), s: `${b ? f(b.n, 0) : 0} stores below ₹${f(low ?? 500, 0)}${c ? ' · ' + f(c.n, 0) + ' stores' : ''}`, t: '' }); }
    { const c = cellOf('MRG_ST', 'ALL', per), l = lys(per), tg = CFGV('GM_TARGET');
      T.push({ l: 'Gross margin', go: 'MRG_ST', key: 'GM_MTD', pp: p => FMT.pct((cellOf('MRG_ST', 'ALL', p) || {}).pct),
        v: FMT.pct(c && c.pct), s: `target ${FMT.pct(tg)}${l && num(l.val) ? ` · LY ${FMT.pct(l.bgt / l.val)} ${arrow(c && c.pct, l.bgt / l.val)}` : ''}${c ? ' · GM ' + FMT.cr(c.val) : ''}`,
        t: toneOf(c && c.pct, tg, 1, 'GM_MTD') }); }
    { const top = ['01', '02', '03', '04', '05'].map(k => cellG('TOPMC', k, per, 'ALL')).filter(Boolean);
      T.push({ l: `Top 5 categories · ${per}`, go: 'SALE_SD', key: 'TOPMC', v: top.length ? FMT.cr(top.reduce((a, c) => a + (num(c.val) || 0), 0)) : '–',
        s: top.map(c => { const [mc] = (c.note || '').split('|'); return `${esc(mc)} ${FMT.cr(c.val)} <span class="${c.val >= c.bgt ? 'up2' : 'dn2'}">${num(c.bgt) ? sgn(c.val / c.bgt - 1) : ''}</span>`; }).join('<br>') || 'no data', t: '' }); }
    { const co = cellG('STR', 'CO', 'TD', 'ALL'), st = cellG('STR', 'STORES', 'TD', G), stk = cellOf('INV_CO', 'ALL', 'TD'), nrm = CFGV('STR_NORM');
      T.push({ l: 'Stock and STR', go: 'INV_CO', key: 'STR', v: co ? f(co.pct, 0) + ' days' : '–',
        s: `company stock ${FMT.cr(stk ? stk.val : co && co.val)} · stores ${st ? f(st.pct, 0) + ' days' : '–'}${nrm === null ? ' · no stock norm set' : ' · norm ' + f(nrm, 0) + ' days'}${(() => { const p = cellG('POPND', 'ALL', 'TD', 'ALL'); return p ? `<br>pending POs ${FMT.cr(p.val)} · ${FMT.pcsL(p.qty)}` : ''; })()}`,
        t: toneOf(co && co.pct, nrm, -1, 'STR') }); }
    { const c = cellOf('INV_FR', 'ALL', 'TD'), lo = cellOf('INV_FR', 'LT80', 'TD');
      T.push({ l: 'Store fill rate', go: 'INV_FR', key: 'FR', v: FMT.pct(c && c.pct),
        s: `${lo ? f(lo.n, 0) : 0} stores below ${FMT.pct(CFGV('FR_LOW') ?? 0.8)}${lo ? ' · short ' + FMT.cr(lo.val) : ''}`, t: toneOf(c && c.pct, CFGV('FR_RED'), 1, 'FR') }); }
    { const c = cellG('GRCPR', 'CUR', 'TD', 'ALL'), pace = c ? num(c.note) : null, gap = CFGV('GRC_BEHIND') ?? 0.1;
      T.push({ l: 'GRC against PR · month', go: 'GRCPR', key: 'GRCPR', v: FMT.pct(c && c.pct),
        s: c ? `pace ${FMT.pct(pace)} · ${FMT.pcsL(c.val)} of ${FMT.pcsL(c.bgt)} · ${f(c.n, 0)} categories over ${f(gap * 100, 0)} pts behind` : 'no PR for this month',
        t: !c || pace === null ? '' : c.pct < pace - gap ? 'bad' : c.pct < pace ? 'warn' : 'good' }); }
    { const c = cellG('OTB', 'CUR', 'TD', 'ALL'), fu = cellG('OTB', 'FUT', 'TD', 'ALL'), thr = CFGV('OTB_RED');
      const q = c ? num(c.qty) : null, band = CFGV('AMBER_BAND') ?? 0.1;
      const t = q === null || thr === null ? '' : q < thr ? 'bad' : (num(c.bgt) && q < thr + band * c.bgt) || worsening('OTB', 1) ? 'warn' : 'good';
      T.push({ l: 'OTB balance', go: 'OTB', key: 'OTB', v: FMT.pcsL(q), s: `this month${q < 0 ? ' (over-bought)' : ''}, ${c ? f(c.n, 0) : 0} divisions over · future months ${FMT.pcsL(fu && fu.qty)}`, t }); }
    { const c = cellOf('STHRU', 'ALL', per), w = cellOf('STHRU', 'W', 'YTD'), plan = CFGV('STHRU_PLAN');
      T.push({ l: 'Sell-through', go: 'SALE_SSN', key: 'STHRU', pp: p => FMT.pct((cellOf('STHRU', 'ALL', p) || {}).pct),
        v: FMT.pct(c && c.pct), s: `sold ÷ (sold + stock), pcs · winter YTD ${FMT.pct(w && w.pct)}${plan === null ? ' · no plan set' : ''}`, t: toneOf(c && c.pct, plan, 1, 'STHRU') }); }
    { const c = cellG('FUND_OD', 'ALL', 'TD', 'ALL'), m0 = cellG('FUND_OD', 'ALL', 'MTD', 'ALL'), fo = fundsCalc().month, fm = fo ? fo.v / 1e7 : null;
      const rose = (DATA.cells || []).some(x => x.row === 'ATTN' && x.cell === 'FUND_OD');
      T.push({ l: 'Creditors overdue · funds', go: 'FUND_OD', key: 'OD', v: FMT.cr(c && c.val),
        s: `${m0 ? `${arrow(c && c.val, m0.val)} ${FMT.cr(Math.abs((c ? c.val : 0) - m0.val))} since month start · ` : ''}month-end funds ${fm === null ? '–' : (fm < 0 ? 'short ₹' : 'surplus ₹') + f(Math.abs(fm), 2) + ' Cr'}`,
        t: fm !== null && fm < 0 || rose ? 'bad' : '' }); }
    { const tr = cellG('STORES', 'TRADING', 'TD', 'ALL'), om = cellG('STORES', 'OPENED_M', 'TD', 'ALL'), oy = cellG('STORES', 'OPENED_Y', 'TD', 'ALL'), pl = cellG('STORES', 'PIPELINE', 'TD', 'ALL');
      const plan = CFGV('STORES_PLAN_M'), n = om ? num(om.n) || 0 : 0;
      T.push({ l: 'Stores', go: 'SALE_ST', key: 'STORES', v: tr ? f(tr.n, 0) + ' trading' : '–',
        s: `opened this month ${n}${om && om.note ? ' (' + esc(om.note) + ')' : ''}${plan === null ? '' : ' of ' + f(plan, 0) + ' planned'} · this FY ${oy ? f(oy.n, 0) : 0} · pipeline ${pl ? f(pl.n, 0) : 0}`,
        t: plan === null ? '' : n >= plan ? 'good' : 'bad' }); }
    return T;
  }
  // Phase 3: each strip tile opens its detail window (ent, period, list sort, row for the trend and the exception list)
  const TILE_W = { 'Net sale': ['STORE', 'flow', 'm1', 'SALE_ST', 'Net sale by store'], 'Same-store growth': ['STORE', 'flow', 'ssg', 'SALE_ST', 'Same-store growth by store', 'SALE_ST:SSGDN', 'Stores degrowing (same store)', '@SSGDN'],
    'Sale per sq ft / month': ['STORE', 'flow', 'm6', 'SALE_PSF', 'Sale per sq ft by store'], 'Gross margin': ['STORE', 'flow', 'm5', 'MRG_ST', 'Gross margin by store'],
    'Top 5 categories': ['SUBDIV', 'flow', 'm1', 'SALE_SD', 'Category sale vs budget'], 'Stock and STR': ['STSTK', 'TD', 'm7', 'INV_CO', 'Stock by store'],
    'Store fill rate': ['STFR', 'TD', 'm1', 'INV_FR', 'Store fill rate'], 'GRC against PR · month': ['GRCPRMC', 'TD', 'm1', 'GRCPR', 'GRC against PR by category'],
    'OTB balance': ['OTBDIV', 'TD', 'm1', 'OTB', 'OTB by division'], 'Sell-through': ['SSNDIV', 'flow', 'm1', 'SALE_SSN', 'Season sale by division'],
    'Creditors overdue · funds': ['FUNDOD', 'TD', 'm2', 'FUND_OD', 'Creditors overdue'], 'Stores': ['STORE', 'flow', 'm1', 'STORES', 'Stores trading'] };
  function tileAttrs(x) {
    const k = Object.keys(TILE_W).find(t => x.l.startsWith(t)), w = k && TILE_W[k];
    if (!w) return `data-go="${x.go}"`;
    const per = w[1] === 'flow' ? P : w[1], grp = STORE_E.has(w[0]) || ['SUBDIV', 'SSNDIV'].includes(w[0]) ? G : 'ALL';
    const n = w[3] === 'GRCPR' ? num((cellG('GRCPR', 'CUR', 'TD', 'ALL') || {}).n) : w[5] === 'SALE_ST:SSGDN' ? num((cellOf('SALE_ST', 'SSG', per) || {}).qty) : null;
    return `data-ent="${w[0]}" data-per="${per}" data-sort="${w[2]}" data-row="${w[3]}" data-grp="${grp}" data-flag="${w[5] || ''}" data-label="${esc(w[6] || '')}" data-cell="${w[7] || ''}"
      data-n="${n ?? ''}" data-title="${esc(w[4] + (w[1] === 'flow' ? ' · ' + per : '') + (grp !== 'ALL' ? ' · ' + GLABEL[grp] : ''))}"`;
  }
  function strip() {
    return `<div class="strip" role="list">${tiles().map(x => `<button class="st ${x.t || ''}" role="listitem" ${tileAttrs(x)} title="Open the detail window">
      <span class="l">${esc(x.l)}</span>${x.pp ? (x.cap ? `<span class="v num">${x.v}</span>${ppHtml(x.pp, P).replace('class="pp"', 'class="pp" title="' + x.cap + ', TD | MTD | YTD"')}` : ppHtml(x.pp, P)) : `<span class="v num">${x.v}</span>`}
      <span class="s num">${x.s}</span>${x.key ? spark(x.key) : ''}</button>`).join('')}</div>`;
  }

  // ---- needs attention: ATTN cells of the build (NOTE 'what|size|section|owner', VAL = rupee impact, QTY = days running) ----
  const RULE_ROW = { FUND_OD: 'FUND_OD', OTB_OVER: 'OTB', GRC_BEHIND: 'GRCPR', HUB_GT15: 'INV_HUB', RDC_AGE90: 'INV_RDC', FR_LT80: 'INV_FR', ITDN_GT3: 'INV_ITDN',
    ITUP_GT3: 'INV_ITUP', SALE_LT70: 'SALE_ST', SALE_ACH: 'SALE_ST', GM_LOW: 'MRG_ST', FLOOR_PA: 'FLOOR_PA', FLOOR_GE: 'FLOOR_GE', NOBGT: 'SALE_ST', FUND_OUTLOOK: '@FUNDS' };
  const TREND_ROW = { SALE_TD: 'SALE_ST', ACH_MTD: 'SALE_ST', SSG_MTD: 'SALE_ST', PSF_MTD: 'SALE_PSF', GM_MTD: 'MRG_ST', STOCK: 'INV_CO', STR: 'INV_CO', FR: 'INV_FR',
    GRCPR: 'GRCPR', OTB: 'OTB', STHRU: 'SALE_SSN', OD: 'FUND_OD', STORES: 'SALE_ST', TOPMC: 'SALE_SD' };
  // the store / division list behind a rule, where the cockpit has one
  const RULE_DRILL = { SALE_LT70: ['STORE', 'MTD', 'SALE_ST:LT70', 'm3'], FR_LT80: ['STFR', 'TD', 'INV_FR:LT80', 'm1'], HUB_GT15: ['HUB', 'TD', 'INV_HUB:GT15', 'm3'],
    RDC_AGE90: ['RDC', 'TD', '', 'm1'], ITUP_GT3: ['ITUP', 'TD', '', 'm4'], ITDN_GT3: ['ITDN', 'TD', '', 'm4'], OTB_OVER: ['OTBDIV', 'TD', '', 'm3'],
    FUND_OD: ['FUNDOD', 'TD', '', 'm2'], NOBGT: ['STORE', 'MTD', 'SALE_ST:NOBGT', 'm1'] };
  function attnItems() {
    const it = (DATA.cells || []).filter(c => c.row === 'ATTN' && c.period === 'TD' && (c.grp || 'ALL') === 'ALL').map(c => {
      const [what, size, sec, own] = (c.note || '').split('|');
      const row = c.cell.startsWith('WORSE_') ? TREND_ROW[c.cell.slice(6)] : RULE_ROW[c.cell];
      return { k: c.cell, what, size, sec, own: own || OWNER(c.cell.startsWith('WORSE_') ? 'WORSE' : c.cell), val: num(c.val), days: num(c.qty) || 1, row };
    });
    // 2026-12-10: the outlook is worked out, not entered; a month-end shortfall is an attention item
    const fo = fundsCalc().month;
    if (fo && fo.v < 0) it.push({ k: 'FUND_OUTLOOK', what: 'Funds short by month-end', size: `${FMT.cr(-fo.v)} short on the worked-out outlook`,
      sec: 'Finance', own: OWNER('FUND_OUTLOOK') || OWNER('FIN'), val: -fo.v, days: null, row: '@FUNDS' });
    // ranked by rupee impact; items with no rupee figure follow
    return it.sort((a, b) => (b.val ?? -1) - (a.val ?? -1)).slice(0, 10);
  }
  function attention(items) {
    if (!items.length) return `<div class="att"><h2>Needs attention</h2><p class="note" style="padding:8px 14px;margin:0">Nothing crosses a threshold today.</p></div>`;
    return `<div class="att"><h2>Needs attention · ${items.length}</h2><ol>${items.map(x => {
      const d = RULE_DRILL[x.k];
      const n = NOTES['RULE|' + x.k];
      const dattrs = d ? `data-ent="${d[0]}" data-per="${d[1]}" data-flag="${d[2]}" data-sort="${d[3]}" data-grp="ALL" data-row="${x.row || ''}" data-label="${esc(x.what)}" data-title="${esc(x.what)}"` : '';
      return `<li data-go="${x.row || ''}" ${dattrs} title="${d ? 'Open the list' : 'Open the section'}"><span><b>${esc(x.what)}</b><br><span class="sz">${esc(x.size || '')}</span>${n ? `<br>${lastNote('RULE|' + x.k, false)}` : ''}</span>
        <span class="sz">${x.val === null ? '' : FMT.cr(x.val)}</span>
        <span class="since">${x.days === null ? '' : x.days <= 1 ? 'since today' : x.days + ' days running'}</span>
        <span class="own${x.own ? '' : ' no'}">${x.own ? esc(x.own) : 'owner not set'}</span>
        ${DATA.can_note ? `<button class="btn sm" data-note="RULE|${esc(x.k)}" data-nlabel="${esc(x.what)}">${n && n.kind === 'ack' ? 'Update' : 'Acknowledge'}</button>` : '<span></span>'}</li>`;
    }).join('')}</ol></div>`;
  }

  // ---- data pending: what the page cannot vouch for today ----------------------------------------------------------
  function isBehind(x) {
    if (!x) return false;
    const ts = x.refreshed_at ? new Date(x.refreshed_at.replace(' ', 'T')) : null;
    const morningAfter = new Date(DATA.as_of + 'T00:00:00'); morningAfter.setDate(morningAfter.getDate() + 1);
    return x.data_date ? x.data_date < DATA.as_of : (ts ? ts < morningAfter : false);
  }
  const ROWNAME = () => { const m = {}; BLOCKS.forEach(b => b.rows.forEach(r => { if (!m[r.row]) m[r.row] = r.label; })); return m; };
  function pending() {
    const names = ROWNAME(), L = [];
    const failed = (DATA.runs || []).filter(x => (x.STATUS || x.status) !== 'OK');
    failed.forEach(x => L.push(`Build step <b>${esc(x.SECTION || x.section)}</b> failed today: its rows show the last good figures or a dash.`));
    Object.entries(DATA.fresh || {}).filter(([, x]) => isBehind(x)).forEach(([k, x]) =>
      L.push(`<b>${esc(names[k] || k)}</b>: source ${esc(x.src || '')} has data to ${x.data_date ? dmy(x.data_date) : 'an earlier day'}, not ${dmy(DATA.as_of)}.`));
    const nl = fundsCalc().noLim;
    if (nl.length) L.push(`Working-capital limit not entered for ${nl.map(b => esc(b.ent_name || b.ent_code)).join(', ')}: available funds and the outlook leave out their unused limit.`);
    if (DATA.cells.some(c => c.row === 'NSO') && nsoBudget().psf === null) L.push('New-store budget per sq ft not entered: the openings show cost without a budget.');
    const cfg = (DATA.cells || []).filter(c => c.row === 'CFG');
    // bank limits and new-store budgets are entered on this page (ops.ceo_setting), not in the Snowflake settings
    const noThr = cfg.filter(c => !c.cell.startsWith('OWN_') && !/^(WC_LIMIT_|NSO_BGT_)/.test(c.cell) && num(c.pct) === null).map(c => c.cell);
    if (noThr.length) L.push(`Thresholds not set (their tiles stay grey): ${noThr.map(esc).join(', ')}.`);
    const noOwn = cfg.filter(c => c.cell.startsWith('OWN_') && !c.note).map(c => c.cell.slice(4));
    if (noOwn.length) L.push(`Owners not set for ${noOwn.length} attention rules: ${noOwn.map(esc).join(', ')}.`);
    if (!cfg.length) L.push('Settings table not loaded in this build: no thresholds or owners.');
    return `<div class="pend"><h2>Data pending · ${L.length}</h2>${L.length ? `<ul>${L.map(x => `<li>${x}</li>`).join('')}</ul>` : '<p class="note" style="padding:8px 14px;margin:0">Every source is up to date.</p>'}</div>`;
  }

  // ---- collapsible sections: shut by default, a one-line summary in the bar, open state remembered ------------------
  let OPEN = new Set();
  try { OPEN = new Set(JSON.parse(localStorage.getItem('ceoCockpitOpen') || '[]')); } catch (e) { /* storage off */ }
  const saveOpen = () => { try { localStorage.setItem('ceoCockpitOpen', JSON.stringify([...OPEN])); } catch (e) { /* storage off */ } };
  function blockSum(b) {
    const c = (row, cell, per) => cellOf(row, cell, per);
    switch (b.name) {
      case 'Sale': { const a = c('SALE_ST', 'ALL', P); return a ? `${FMT.cr(a.val)} · ${FMT.pct(a.pct)} of budget · ${P}` : ''; }
      case 'Margin': { const a = c('MRG_ST', 'ALL', P); return a ? `GM ${FMT.pct(a.pct)} · ${P}` : ''; }
      case 'Inventory': { const a = c('INV_CO', 'ALL', 'TD'), r = c('INV_FR', 'ALL', 'TD'); return `${a ? FMT.cr(a.val) + ' stock' : ''}${r ? ' · fill rate ' + FMT.pct(r.pct) : ''}`; }
      case 'Loyalty': { const a = c('LOY', 'CARDS', P); return a ? `${f(a.n, 0)} cards · ${P}` : ''; }
      case 'C-article': { const a = c('CART_SALE', 'ALL', P); return a ? `${FMT.cr(a.val)} sale · ${P}` : ''; }
      case 'Total Supply Chain': { const o = c('OTB', 'CUR', 'TD'), h = c('INV_HUB', 'GT15', 'TD'); return `${o ? 'OTB ' + FMT.pcsL(o.qty) : ''}${h ? ' · ' + f(h.n, 0) + ' HUs at hubs over 15 days' : ''}`; }
      case 'Finance': { const F = fundsCalc(), a = c('FUND_OD', 'ALL', 'TD'); return `funds ${FMT.cr(F.avail)}${F.month ? ` · month-end ${F.month.v < 0 ? 'short' : 'surplus'} ${FMT.cr(Math.abs(F.month.v))}` : ''}${a ? ' · ' + FMT.cr(a.val) + ' overdue' : ''}`; }
      case 'Purchase orders': { const a = cellG('POPND', 'ALL', 'TD', 'ALL'), g = cellG('PPT', 'GT7', 'TD', 'ALL'); return `${a ? FMT.cr(a.val) + ' pending · ' + FMT.pcsL(a.qty) : ''}${g ? ' · ' + f(g.n, 0) + ' presentations over 7 days' : ''}`; }
      case 'New stores': { const a = cellG('NSO', 'PERSTORE', 'TD', 'ALL'), u = cellG('NSO_UC', 'ALL', 'TD', 'ALL'); return `${a ? FMT.cr(a.val) + ' a store · ' + f(a.n, 0) + ' openings' : ''}${u ? ' · ' + FMT.cr(u.val) + ' committed on ' + f(u.n, 0) + ' under fit-out' : ''}`; }
      case 'Expenditure': { const a = c('EXP_RENT', 'LM', 'TD'), e = c('EXP_POW', 'LM', 'TD'); return `${a ? f(a.n, 0) + ' rent' : ''}${e ? ' · ' + f(e.n, 0) + ' power bills' : ''} not submitted last month`; }
      default: return '';
    }
  }
  let SEEN = new Set();
  const rowIdOnce = row => { if (SEEN.has(row)) return ''; SEEN.add(row); return `id="r-${row.replace('@', '_')}"`; };
  function goRow(row) {
    const el = document.getElementById('r-' + String(row).replace('@', '_')); if (!el) return;
    const sec = el.closest('section.blk');
    if (sec && sec.classList.contains('shut')) { sec.classList.remove('shut'); OPEN.add(sec.dataset.b); saveOpen(); }
    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    el.classList.add('flash'); setTimeout(() => el.classList.remove('flash'), 1600);
  }

  function render() {
    document.querySelectorAll('#per button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.p === P)));
    document.querySelectorAll('#grp button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.g === G)));
    const failed = (DATA.runs || []).filter(x => (x.STATUS || x.status) !== 'OK');
    // pinned header: one data date, when it was built, the next refresh and how many sources are late
    const late = Object.values(DATA.fresh || {}).filter(isBehind).length;
    const nowH = new Date().getHours(), next = nowH < 7 ? '07:00' : nowH < 11 ? '11:00' : nowH < 15 ? '15:00' : 'tomorrow 07:00';
    $('sub').textContent = `Data as on ${dmy(DATA.as_of)} · built ${DATA.built_at ? new Date(DATA.built_at.replace(' ', 'T')).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : '–'} · next refresh ${next}`
      + (failed.length || late ? ` · ${failed.length ? failed.length + ' step' + (failed.length > 1 ? 's' : '') + ' failed' : ''}${failed.length && late ? ', ' : ''}${late ? late + ' source' + (late > 1 ? 's' : '') + ' late' : ''} (see Data pending)` : ' · all sources current');
    let h = failed.length ? `<div class="warnbar">Not refreshed today: ${failed.map(x => esc(x.SECTION || x.section)).join(', ')}. Those rows show the last good figures or a dash.</div>` : '';
    const items = attnItems(), rowBlk = {};
    BLOCKS.forEach(b => b.rows.forEach(r => { rowBlk[r.row] = rowBlk[r.row] || b.name; }));
    const nAtt = name => items.filter(x => rowBlk[x.row] === name).length;
    SEEN = new Set();
    h += strip() + bmPanel() + attention(items);
    h += BLOCKS.map(b => `<section class="blk${OPEN.has(b.name) ? '' : ' shut'}" data-b="${esc(b.name)}" style="--c:var(${b.c})"><div class="bh" role="button" tabindex="0" aria-expanded="${OPEN.has(b.name)}"><span class="car">▶</span><span class="dot"></span><h2>${b.name}</h2>
      ${nAtt(b.name) ? `<span class="chip-n bad">${nAtt(b.name)} need${nAtt(b.name) > 1 ? '' : 's'} attention</span>` : ''}<span class="sum num">${blockSum(b)}</span></div>${b.rows.map(r => renderRow(r, b)).join('')}</section>`).join('');
    h += pending() + definitions();
    $('main').innerHTML = h;
    const fe = $('fedit'); if (fe) fe.onclick = openFunds;
  }

  function definitions() {
    return `<details class="defs"><summary>How each figure is worked out</summary><ul>
      <li><b>Periods.</b> TD = the as-on day; MTD; YTD from 1 April. Every flow figure (sale, margin, loyalty, C-article) shows TD, MTD and YTD side by side; the TD / MTD / YTD buttons set the <i>focus</i>: the larger figure, the sub-line, the colour and the drill-down period. Stock-type rows (inventory, creditors) always show the position on the as-on day; with MTD / YTD in focus they add the change against the snapshot at the month opening or the year opening, where that snapshot exists.</li>
      <li><b>Summary strip.</b> Twelve tiles, each with its comparison, an arrow, a 30-day trend line (one point a day from the build; new measures start with one point) and a colour. Red = on the wrong side of its threshold; amber = within the amber band of it (10% by default) or worse three days running; green = clear of it; grey = no threshold set yet. Every threshold and owner sits in the settings table PULSE.CEO_CKPT_SETTING, which the business can edit; the next build picks the change up. Net sale: the colour is the budget achievement; LY = the same calendar days last year. STR = stock ÷ cost of goods sold per day over the last 30 days (company and stores). Sell-through = pcs sold in the period ÷ (sold + stock at stores), by season. GRC against PR: this month's GRC pcs ÷ PR pcs, capped at the PR per category, against the share of the month gone (pro-rata pace); red when more than 10 points behind. Stores: trading on the as-on day; opened = first sale this month / this FY; pipeline = UPC stores with no sale yet.</li>
      <li><b>Needs attention.</b> Up to ten items, ranked by rupee impact: what, how much, how many days running, the owner (from the settings table; "owner not set" until one is entered) and a link to its section and list. Rules: creditors overdue rising, OTB over-bought, GRC behind PR, cartons at hubs over 15 days, RDC stock over 90 days, stores below 80% fill rate, in-transit over 3 days, stores below 70% of budget, sale or GM below threshold, RDC floor pending, stores trading with no budget, any strip figure worse three days running, and the fund outlook not entered.</li>
      <li><b>Data pending</b> (bottom of the page): sources that have not loaded the as-on day, build steps that failed, fund outlook not entered, thresholds and owners not yet set.</li>
      <li><b>Updated</b> — under each row: the latest day of data its source holds and when that source last refreshed. "⚠ previous day" means the source has not yet loaded the as-on day (it catches up in the 11:00 / 15:00 refreshes).</li>
      <li><b>Loyalty</b> — the V2 VIP card, from the same Snowflake views as the loyalty dashboard: cards sold (₹200 / ₹500 / ₹1000, returns netted, voided bills out); conversion = cards ÷ posted sale bills; members' sale = bills by card holders after their card, and its share of all till sale; both are till figures including GST, so they are higher than the Sale section's figures; benefit = card discount availed; repeat = members with a bill after the day they bought the card, counted once across the company. YTD starts 1 April, so it is the whole life of the card.</li>
      <li><b>C-article</b> — articles on the C-article clearance list (BUDGET_C_ART_DATA, variant level; last loaded 1-Jul-2026), APP + GM. Sale from the article-level day-wise sale; share = C-article sale ÷ all APP + GM sale. Stock = SLoc #0001 at stores on the as-on day; days of cover = C stock value ÷ C sale per day of the selected period.</li>
      <li><b>Season</b> — the article's season in the product master (names from the planning season master AKS_SILVER.SLV_SEASON_GROUP: W Winter, PW Pre-winter, A Autumn, S Summer, OC Off-season, SSNL Seasonal), APP + GM. Season sale comes from the article-level day-wise sale (within about 0.5% of the store-day sale); contribution = the season's share of the period's sale. Season-wise stock is SAP stock at every location, or only the selected status's stores. Click a season for its divisions.</li>
      <li><b>Store status</b> — Old / New / UPC as set in the MIS store master. The status buttons apply to the sale, margin, store stock, fill-rate and bill rows; RDC, hub, in-transit, OTB, PO, GRC, floor and funds rows are company level.</li>
      <li><b>Sale vs budget</b> — store sale against the store-day budget of the MIS store-day table; stores missing from that annual budget (opened since) take their team plan for the month, spread evenly over its days. Achievement counts only sale on days that carry a budget; stores trading with no budget at all are shown separately. Categories split each store's budget by its month category plan (from November, the team plan) and run to the category mart's last loaded day. Stores with no sale in the period are left out.</li>
      <li><b>PSF</b> — sale ÷ store area ÷ the days the store traded in the period × 30 (₹ per sq ft per month), so a store opened mid-year is not spread over the whole year. Same-store growth (by store, and by state in the PSF row) = sale of the MIS same-store stores ÷ their last-year sale − 1, counting a store only when it traded on every day of the period this year and last year (closed, partial-period and renovating stores drop out); growing = 0% or more. A state with no such store is left out of the growth count. State-wise PSF = the state's sale ÷ the sum of its stores' area × trading days × 30 (state from the MIS store attributes). <b>GP PSF</b> — GM ÷ the sub-division's floor area (planners' gondola model) ÷ days (₹ per sq ft per day). <b>GM %</b> — GM ÷ sale, net of returns for categories; the margin target is 30%, flagged below 70% of it (GM under 21%) and above 130% of it (GM over 39%).</li>
      <li><b>Inventory</b> — net SAP stock (APP + GM) on the same basis as the CEO Command Centre and the SCM stock report: stores all SLocs; RDCs without SLoc 0044 and less the WM interim area V04 (valued at the RDC's article rate); hubs except DB01; own factories, offices and other plants left out. Company and season-wise stock use this basis; RDC ageing leaves out SLoc 0044. C-article = articles on the C-article clearance list. Store stock by type: main stock #0001 + clearance transfer #0006/#0017 + received-not-opened #0005 + other locations (0099, 0002, 0003, 0009 … less the negative stock in 0013) = store stock; C-article is a part of #0001. Pending at store: V01 = WM goods-receipt area not yet put away, quants older than 2 days by GR date, valued at the store's article rate; #0005 = SAP stock in SLoc 0005; PRD = HUs in #0005 not yet opened, with those older than 2 days (APP + GM, store plants only). Fill rate = stock ÷ MBQ per store over categories with an MBQ. RDC stock = the company stock basis for the three RDCs. Fresh / store returns (GRT) = WM bin classes, APP + GM, valued at the RDC's article rate; other bins = RDC stock − fresh − GRT (bins with no fresh / GRT class). Above 90 days = APP + GM stock whose last goods receipt is over 90 days old, in any bin (consumables such as tags and hangers are left out). Hubs = HUs received at the hub and not yet sent on. In-transit = live HUs on the road, ageing from PGI.</li>
      <li><b>OTB</b> — adjusted OTB of the PR/PO plan, pcs. <b>Allocation</b> — ship qty of the approved ARS sessions. <b>PO raised</b> — merchandise POs to the RDCs raised on the day / in the month (deleted lines out), against the whole month's budget (OTB plan × last-12-month PO rate, an estimate). POs are raised in lumps early in the month, so a day-by-day pro-rated budget is not used. <b>GRC value</b> — vendor goods receipts on those POs.</li>
      <li><b>Floor pending</b> — gate entry done but GRC pending (invoice value per gate entry), and GRC done but crates not yet put away (valued at the RDC's article rate).</li>
      <li><b>Creditors overdue</b> — open vendor items past their payment-term date, plus items paid after the as-on day. Items with no payment term are never counted as overdue.</li>
      <li><b>Divisions</b> (panel under the strip) — Mens, Ladies, Kids, and GM = every other merchandise division. Sale and GP follow the focus period; GRC against PR, OTB and pending POs are this month / as on the day. Ready-stock : planned buying = PO value raised with ready-stock vendors (trading vendors that delivered 75%+ within 30 days) against PO value with the rest, MTD (YTD with YTD in focus). Grades = article count per SRM grade, latest vendor-performance snapshot.</li>
      <li><b>Purchase orders</b> — pending = open PO lines (qty and value) as on the day; ex-factory passed = ex-factory date already gone; not released = PO not yet released. Presentations = SRM PRES and V2PD items not closed. Ready for ASN = POs the vendor has marked ready with no ASN yet.</li>
      <li><b>Stock per sq ft</b> — company stock ÷ the area of all trading stores; store stock (all SLocs) and floor stock (#0001) ÷ store area.</li>
      <li><b>Finance</b> — bank balances are SAP book balances (house banks, company 1100) to the day, this year's opening carry-forward included; a negative cash-credit balance is working capital in use. Limits are entered on this page by Finance; unused limit = limit − (cash credit + WCDL used); available funds = positive bank balances + unused limits. Collected = all tenders reported by the stores (DC documents); banked = what the bank has credited (cash deposits and card / UPI settlements), so TD and early MTD run low. Store cash not deposited = MOP-cash GL balance per store. Paid out = bank payments split by what they cleared (fixed deposits and inter-unit transfers left out). To be paid this month = vendor items with a payment-term date this month or earlier. Net cash = money into the bank accounts − money out. Weeks covered = available funds ÷ the average weekly payments of the last 28 days. <b>Fund outlook</b> — worked out: available funds + money in to month-end (week-end) at the last 28 days' daily rate − vendor balance due − other payments at the 28-day rate. Finance can add its own view next to it.</li>
      <li><b>New stores</b> — this year's openings: fit-out, fixtures and IT capex posted to the store's profit centre, security deposit, pre-opening rent and salaries, signage and launch marketing (90 days before to 30 days after opening), GST estimated at the rate set here on capex (SAP does not carry GST per store), and opening stock (the first stock snapshot after opening). Budget = ₹ per sq ft per head, entered once, × store area. Payback = cost ÷ the average monthly contribution (GM − rent − power − staff cost) of the last 3 full months, for stores with 3 full months. Under fit-out = UPC stores: committed = fit-out and service POs raised; still to pay = PO value not yet invoiced; expected payback is an estimate on the average cost and contribution per sq ft.</li>
      <li><b>Rent / electricity bills</b> — stores in the ABP rent / power plan for the month with no bill booked in SAP against the store's profit centre for that month. "This month" fills up as bills arrive.</li>
    </ul></details>`;
  }

  // ==== Phase 3 (2026-12-07): detail windows ==========================================================================
  // Every tile opens one side panel with the same four parts: trend (30 days, and 12 months for sale), the exception list
  // (named lines with days in exception, owner and the last action logged), the breakdown (sortable, rolled up by the
  // natural hierarchy) and the controls (export, a link of its own, how the figure is worked out). A store name opens
  // the store page. Every window and store page has its own link (#w=… / #s=…), so it can be sent on WhatsApp or e-mail.
  let NOTES = {}, WIN = null, W = null, STACK = [], VIEW = null;
  const STORE_E = new Set(['STORE', 'STSTK', 'STPND', 'STFR', 'LOYST', 'CARTST', 'EXP', 'CASHST', 'STPSF']);
  const DIVCODE_E = new Set(['DIV', 'OTBDIV', 'PODIV', 'GRCDIV', 'ALCDIV', 'CARTDIV', 'POPNDDIV', 'ASNDIV', 'GRADEDIV']);
  const SC_E = new Set(['RDC', 'HUB', 'ITUP', 'ITDN', 'FLOORGE', 'FLOORPA']);
  // a flag that picks a slice (season, RDC, division) filters the list; any other flag is an exception band
  const FILTER_RE = /^(SALE_SSN|INV_SSN|INV_GRCYR|CART_SALE|FLOOR_GE|FLOOR_PA|POPND|FIN_PAID):|^GRCPR:(?!BEHIND$|BH_)|^PPT:(PRES|V2PD)$|^FIN_DUE:(TRADING|NON_TRADING)$|^NSO:(OPENED|UPC)$/;
  const cleanDiv = d => String(d || '').toUpperCase().replace(/[^A-Z0-9_]/g, '');
  // the exception list a window shows when its tile is not itself a band
  const DEFEXC = { SALE_ST: 'SALE_ST:LT70', SALE_PSF: 'SALE_PSF:B1', MRG_ST: 'MRG_ST:LT70', SALE_SD: 'SALE_SD:LT70', MRG_SD: 'MRG_SD:LT70',
    GPPSF_SD: 'GPPSF_SD:LT8', INV_FR: 'INV_FR:LT80', INV_STPD: 'INV_STPD:V01GT2', INV_HUB: 'INV_HUB:GT15', EXP_RENT: 'EXP_RENT:LM',
    EXP_POW: 'EXP_POW:LM', GRCPR: 'GRCPR:BEHIND', PPT: 'PPT:GT7', FIN_BANK: 'FIN_BANK:STALE', FIN_CASH: 'FIN_CASH:GT2D', FIN_DUE: 'FIN_DUE:OVERDUE' };
  const DEFEXC_LABEL = { SALE_ST: 'Stores below 70% of budget', SALE_PSF: 'Stores below ₹500 per sq ft', MRG_ST: 'Stores below 70% of the GM target',
    SALE_SD: 'Sub-divisions below 70% of budget', MRG_SD: 'Sub-divisions below 70% of the GM target', GPPSF_SD: 'Sub-divisions below ₹8 GP per sq ft',
    INV_FR: 'Stores below 80% fill rate', INV_STPD: 'Stores with put-away pending over 2 days', INV_HUB: 'Hubs with cartons over 15 days',
    EXP_RENT: 'Rent bills not submitted, last month', EXP_POW: 'Electricity bills not submitted, last month', GRCPR: 'Categories behind the pro-rata pace',
    PPT: 'Older than 7 days', FIN_BANK: 'Banks with no SAP entry for over 3 days', FIN_CASH: 'Stores holding cash over the limit', FIN_DUE: 'Vendors with overdue items' };
  // lists with no exception flag: the exception is read from the line itself
  const EXCFN = { ITUP: [r => num(r.m3) > 0, 'Lanes with HUs on the road over 3 days'], ITDN: [r => num(r.m3) > 0, 'Lanes with HUs on the road over 3 days'],
    RDC: [r => num(r.m1) > 0, 'RDCs with stock above 90 days'], OTBDIV: [r => num(r.m3) > 0 || num(r.m4) > 0, 'Divisions over-bought'],
    FUNDOD: [r => num(r.m2) > 0, 'Creditors with overdue items'], FLOORGE: [r => num(r.m3) > 7, 'Gate entries pending over 7 days'],
    FLOORPA: [r => num(r.m3) > 2, 'POs with crates pending put-away over 2 days'],
    POPNDDIV: [r => num(r.m4) > 0, 'Divisions with POs past the ex-factory date'], ASNDIV: [r => num(r.m3) > 0, 'Divisions with POs ready over 3 days'] };
  // the 30-day series (TREND keys) behind each row; sale rows also get the 12-month chart (TRENDM)
  const ROW_TREND = { SALE_ST: ['ACH_MTD', 'SALE_TD'], SALE_SD: ['SD_ACH'], SALE_SSN: ['SSN', 'STHRU'], SALE_PSF: ['PSF_MTD', 'PSF_B1'], MRG_ST: ['GM_MTD'],
    MRG_SD: ['MRGSD'], GPPSF_SD: ['GPPSF'], INV_CO: ['STOCK', 'STR'], INV_SSN: ['SSNSTK'], INV_STSL: ['STSTK'], INV_STPD: ['V01'], INV_FR: ['FR', 'FR80'],
    INV_RDC: ['RDC', 'RDC90'], LOY: ['CARDS'], CART_SALE: ['CSALE'], OTB: ['OTB'], INV_HUB: ['HUB15'], INV_ITUP: ['ITUP3'], INV_ITDN: ['ITDN3'],
    ALLOC: ['ALC_MTD'], PO: ['PO_MTD'], GRC: ['GRC_MTD'], GRCPR: ['GRCPR'], FLOOR_GE: ['FLGE'], FLOOR_PA: ['FLPA'], FUND_OD: ['OD', 'ODALL'],
    EXP_RENT: ['EXPR'], EXP_POW: ['EXPP'], STORES: ['STORES'], TOPMC: ['TOPMC'] };
  const MONTHLY = new Set(['SALE_ST', 'SALE_PSF', 'MRG_ST', 'STORES']);
  const KEYS = { ACH_MTD: ['Sale achievement, MTD', 'pct'], SALE_TD: ['Sale on the day', 'cr'], SD_ACH: ['Category achievement, MTD', 'pct'], SSN: ['Season sale, MTD', 'cr'],
    STHRU: ['Sell-through, MTD', 'pct'], PSF_MTD: ['Sale per sq ft, MTD', 'rs'], PSF_B1: ['Stores below ₹500 per sq ft', 'int'], GM_MTD: ['GM %, MTD', 'pct'],
    MRGSD: ['Category GM %, MTD', 'pct'], GPPSF: ['GP per sq ft per day, MTD', 'd1'], STOCK: ['Company stock', 'cr'], STR: ['STR, days', 'int'],
    SSNSTK: ['Season-wise stock', 'cr'], STSTK: ['Store stock', 'cr'], V01: ['Awaiting put-away over 2 days, pcs', 'pcsL'], FR: ['Store fill rate', 'pct'],
    FR80: ['Stores below 80% fill rate', 'int'], RDC: ['RDC stock', 'cr'], RDC90: ['RDC stock above 90 days', 'cr'], CARDS: ['VIP cards sold, MTD', 'int'],
    CSALE: ['C-article sale, MTD', 'cr'], OTB: ['OTB balance, this month', 'pcsL'], HUB15: ['Hub cartons over 15 days', 'cr'], ITUP3: ['To stores, over 3 days', 'cr'],
    ITDN3: ['From stores, over 3 days', 'cr'], ALC_MTD: ['Allocation, MTD', 'pcsL'], PO_MTD: ['PO raised, MTD', 'cr'], GRC_MTD: ['GRC, MTD', 'cr'],
    GRCPR: ['GRC against PR', 'pct'], FLGE: ['Gate entry done, GRC pending', 'cr'], FLPA: ['Put-away pending', 'cr'], OD: ['Trading creditors overdue', 'cr'],
    ODALL: ['All creditors overdue', 'cr'], EXPR: ['Rent bills not submitted', 'int'], EXPP: ['Power bills not submitted', 'int'], STORES: ['Stores trading', 'int'],
    TOPMC: ['Top category sale, MTD', 'cr'], LT70: ['Stores below 70% of budget, MTD', 'int'], SSG_MTD: ['Same-store growth, MTD', 'pct'] };
  // roll-ups of the breakdown: by the natural hierarchy of the list; ratios recomputed where the list holds both parts
  const STG = [['grp1', 'Zone'], ['grp2', 'Region']];
  const GROUPBY = { STORE: STG, STSTK: STG, STPND: STG, STFR: STG, LOYST: STG, CARTST: STG, EXP: STG, SUBDIV: [['grp1', 'Division']],
    GRCPRMC: [['grp1', 'Division'], ['grp2', 'Sub-division']], SSNDIV: [['grp1', 'Season'], ['grp2', 'Division']], SSNSTK: [['grp1', 'Season'], ['grp2', 'Division']],
    FLOORGE: [['grp1', 'RDC'], ['ent_name', 'Vendor']], FLOORPA: [['grp1', 'RDC'], ['ent_name', 'Vendor']],
    STPSF: STG, CASHST: STG, POPNDDIV: [['grp1', 'Group']], ASNDIV: [['grp1', 'Group']], GRADEDIV: [['grp1', 'Group']], PPTDIV: [['grp1', 'Type'], ['grp2', 'Division']],
    PAIDV: [['grp1', 'Paid for']], DUEV: [['grp1', 'Type']], NSOST: [['grp1', 'Zone'], ['grp2', 'State']], NSOHD: [['grp1', 'Head'], ['grp2', 'Status'], ['ent_code', 'Store']] };
  const ROLL = { STORE: r => ({ m3: r.m2 ? r.m1 / r.m2 : null, ssg: r.m12 ? r.m11 / r.m12 - 1 : null }), SUBDIV: r => ({ m3: r.m2 ? r.m1 / r.m2 : null, m5: r.m1 ? r.m4 / r.m1 : null }),
    GRCPRMC: r => ({ m3: r.m1 ? r.m2 / r.m1 : null }), STFR: r => ({ m1: r.m2 ? r.m3 / r.m2 : null }), LOYST: r => ({ m4: r.m3 ? r.m1 / r.m3 : null }),
    STPSF: r => ({ m4: r.m3 ? r.m1 / r.m3 : null, m5: r.m3 ? r.m2 / r.m3 : null }), CASHST: r => ({ m3: r.m2 ? r.m1 / (r.m2 / 7) : null }),
    NSOST: r => ({ m3: r.m2 ? r.m1 / r.m2 : null, m5: r.m2 && r.m4 ? r.m4 / r.m2 : null }) };
  // columns a roll-up adds up (values, pieces, counts); every other number is a ratio or a maximum and is left blank
  const SUMMABLE = t => t === 'lakh' || t === 'int';
  const SUMN = { HUB: sp => [sp.flag ? 'm4' : 'm2', 'HUs'], ITUP: sp => [/GT3/.test(sp.flag || '') ? 'm3' : 'm1', 'HUs'],
    ITDN: sp => [/GT3/.test(sp.flag || '') ? 'm3' : 'm1', 'HUs'], FLOORPA: () => ['m4', 'crates'] };
  const NOSUM = new Set(['STORE:m8', 'STFR:m5', 'STFR:m6', 'HUB:m5', 'ITUP:m5', 'ITDN:m5', 'FUNDOD:m4', 'CARTST:m9', 'FLOORGE:m3', 'FLOORPA:m3', 'FLOORGE:m7', 'BANK:m7', 'CASHST:m5']);
  const METHOD = {
    STORE: 'Store sale against the store-day budget of the MIS store-day table (stores missing from the annual budget take their team plan). Achievement counts sale on budgeted days. Same-store growth counts a store only when it traded on every day of the period this year and last year. PSF = sale ÷ area ÷ days traded × 30. GM % = GM ÷ sale.',
    SUBDIV: "Category sale and GM net of returns; budget = each store's budget split by its month category plan. GP per sq ft = GM ÷ the sub-division's floor area ÷ days.",
    DIV: 'Division sale and GM against the store budget split by the category plan.', STATE: "A state's sale ÷ the sum of its stores' area × days traded × 30; growth on the same-store base.",
    SSNDIV: "The article's season in the product master, APP + GM sale from the article-level day-wise sale.", SSNSTK: "SAP stock by season at every location (or the status's stores), APP + GM.",
    STSTK: 'SAP store stock by storage location: #0001 main, #0006 + #0017 clearance transfer, #0005 received not opened, other locations; C-article is part of #0001.',
    STPND: 'V01 = WM goods-receipt area not yet put away (quants older than 2 days by GR date); #0005 stock; PRD = unopened HUs in #0005.',
    STFR: 'Stock ÷ MBQ per store over the categories with an MBQ (SILVER.STORE_FILL_RATE).', LOYST: "V2 VIP card: cards sold, conversion = cards ÷ bills, members' sale share, benefit, repeat members.",
    CARTST: 'Articles on the C-article clearance list; stock = #0001 at stores; days of cover = stock ÷ sale per day.', CARTDIV: "C-article sale and its share of each division's sale.",
    RDC: 'RDC stock on the company stock basis; fresh / store-return bins from WM bin classes; above 90 days = APP + GM stock whose last receipt is over 90 days old.',
    HUB: 'HUs received at the hub and not yet sent on; ageing from receipt. The tile counts HUs; this list has one line per hub; the count check adds up the HU column.', ITUP: 'Live HUs on the road, ageing from PGI.', ITDN: 'Live HUs on the road, ageing from PGI.',
    OTBDIV: 'Adjusted OTB of the PR/PO plan in pcs, current and future months; negative = over-bought.', ALCDIV: 'Ship qty of the approved ARS sessions.',
    PODIV: 'Merchandise POs to the RDCs (ZMNB, deleted lines out) against the whole month budget.', GRCDIV: 'Vendor goods receipts on those POs.',
    GRCPRMC: "This month's GRC pcs ÷ PR pcs per category (GOLD.PRPO_OTB), capped at the PR; behind = more than the GRC_BEHIND setting below the share of the month gone.",
    FLOORGE: 'Gate entry done, GRC pending (GOLD.GE_GRC_PENDING): invoice value per gate entry, days since the gate entry.',
    FLOORPA: 'GRC done, crates not yet put away (WM GRC vs put-away lines), valued at the RDC article rate; one line per RDC + PO; the tile counts crates, and the count check adds up the crates column.',
    FUNDOD: 'Open vendor items past their payment-term date (BSIK, plus items paid after the day from BSAK), recon GL 132*.',
    EXP: "Stores in the ABP rent / power plan for the month with no bill booked against the store's profit centre.",
    POPNDDIV: 'Open merchandise PO lines (GOLD.PO_PND_REPORT, as on the day): pending pcs and value; ex-factory passed = ex-factory date before the day; not released = PO not yet released to the vendor; plan vs ad-hoc as the PO is tagged.',
    PPTDIV: 'SRM presentations (PRES) and product development (V2PD) not yet closed, latest snapshot (GOLD.V_SRM_PPT_PENDING); age in days since raised.',
    ASNDIV: 'POs the vendor has marked ready for ASN with no ASN yet (GOLD.V_SRM_ASN_READY); days since marked ready.',
    GRADEDIV: 'Article count by SRM grade per division (BRONZE.SRM_VENDOR_PERF_MV, latest snapshot).',
    STPSF: 'Store stock (all SLocs) and floor stock (#0001) on the day ÷ store area (MIS store attributes); sale PSF from the Sale section.',
    BANK: 'SAP book balance of each house-bank GL (company 1100), this year including the opening carry-forward, to the day. A negative balance on a cash-credit account is working capital in use; WCDL = working-capital demand loans (1230* GLs). Limits are entered on this page. Banks with no SAP entry for over 3 days and a balance over ₹1 L are flagged: reconcile with the bank statement.',
    CASHST: "Cash tender collected (MOP-CASH GL 2358000010) not yet credited to the bank, per store; days of cash held = not deposited ÷ the store's average daily cash over the last 7 days.",
    PAIDV: "Payments out of the bank accounts this month by payee. Each payment document is split by what it cleared: trading vendors' goods, rent, electricity, store capex, other services (by the vendor's last 12 months of invoices), salaries, taxes and loans (by GL). Inter-unit clearing and fixed deposits are left out.",
    DUEV: 'Open vendor items whose payment-term date falls in this month or earlier (BSIK), and items cleared this month (BSAK). Overdue = term date before the day; items with no payment term are listed separately and not counted as due.',
    NSOST: "This year's openings: capex posted to the store (fit-out, fixtures, IT), security deposit, pre-opening rent and salaries, launch marketing (90 days before to 30 days after opening), GST estimated on capex, and opening stock (first stock snapshot after opening). Budget = budget per sq ft entered here × area. Payback = cost ÷ the average monthly contribution (GM − rent − power − staff) of the last 3 full months. Under fit-out: committed = fit-out / service POs raised; still to pay = not yet invoiced.",
    NSOHD: "New-store cost by head and store; budget = the head's budget per sq ft entered here × the store's area." };

  const divOf = (ent, r) => ent === 'SUBDIV' || ent === 'GRCPRMC' ? r.grp1 : ent === 'SSNDIV' || ent === 'SSNSTK' || ent === 'PPTDIV' ? r.grp2 : DIVCODE_E.has(ent) ? r.ent_code : null;
  function ownerOf(ent, r) {
    if (STORE_E.has(ent)) return r.owner_cm || r.owner_zm ? `${esc(r.owner_cm || '–')} <small>CM</small> · ${esc(r.owner_zm || '–')} <small>ZM</small>` : '';
    const d = divOf(ent, r);
    if (d) return esc(OWNER('DIV_' + cleanDiv(d)) || OWNER('DIV_GM') || '');
    if (SC_E.has(ent)) return esc(OWNER('SC') || '');
    if (ent === 'FUNDOD' || ent === 'BANK' || ent === 'PAIDV' || ent === 'DUEV') return esc(OWNER('FIN') || '');
    if (ent === 'NSOST' || ent === 'NSOHD') return esc(OWNER('NSO') || '');
    return '';
  }
  const lineKey = (ent, code) => STORE_E.has(ent) ? 'STORE|' + String(code).toUpperCase()
    : DIVCODE_E.has(ent) ? 'DIV|' + cleanDiv(code) : 'ENT|' + (ent + ':' + code).toUpperCase().replace(/[^A-Z0-9_:()./ -]/g, '-').slice(0, 60);
  const KIND = { ack: 'Acknowledged', action: 'Action', note: 'Note', resolved: 'Resolved' };
  function lastNote(key, withBtn, label) {
    const n = NOTES[key];
    const txt = n ? `<span class="nt" title="${esc((n.by_name || n.by) + ', ' + new Date(n.at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }))}"><b>${KIND[n.kind] || esc(n.kind)}</b>${n.action_date ? ' · ' + dmy(n.action_date).slice(0, 6) : ''}${n.note ? ': ' + esc(n.note) : ''} <small>— ${esc(n.by_name || n.by)}, ${dmy(n.at.slice(0, 10)).slice(0, 6)}${n.count > 1 ? ` · ${n.count} notes` : ''}</small></span>` : '<span class="nt na">–</span>';
    return txt + (withBtn && DATA.can_note ? ` <button class="btn sm" data-note="${esc(key)}" data-nlabel="${esc(label || '')}">Log</button>` : '');
  }

  // ---- charts -------------------------------------------------------------------------------------------------------
  function lineChart(key) {
    const s = series(key), [lbl, fm] = KEYS[key] || [key, 'd1'];
    const F = FMT[fm] || FMT.d1;
    if (s.length < 2) return `<div class="tc"><div class="tl">${esc(lbl)}</div><p class="note">${s.length ? `One point so far (${F(s[0][1])} on ${dmy(s[0][0])}); the line builds up with each daily build.` : 'No history yet.'}</p></div>`;
    const v = s.map(x => x[1]), lo = Math.min(...v), hi = Math.max(...v), W0 = 300, H0 = 90, w = W0 / (v.length - 1);
    const y = val => 6 + (hi > lo ? (hi - val) / (hi - lo) : 0.5) * (H0 - 16);
    const pts = v.map((val, i) => `${(i * w).toFixed(1)},${y(val).toFixed(1)}`).join(' ');
    const dots = s.map(([d, val], i) => `<circle cx="${(i * w).toFixed(1)}" cy="${y(val).toFixed(1)}" r="5" fill="transparent"><title>${dmy(d)}: ${F(val)}</title></circle>`).join('');
    const first = v[0], last = v[v.length - 1];
    return `<div class="tc"><div class="tl">${esc(lbl)} <b class="num">${F(last)}</b> <small>${arrow(last, first)} from ${F(first)} on ${dmy(s[0][0]).slice(0, 6)}</small></div>
      <svg viewBox="-4 0 ${W0 + 8} ${H0}" preserveAspectRatio="none" class="ch1"><polyline points="${pts}"/>${dots}</svg>
      <div class="tx"><span>${dmy(s[0][0]).slice(0, 6)}</span><span>low ${F(lo)} · high ${F(hi)}</span><span>${dmy(s[s.length - 1][0]).slice(0, 6)}</span></div></div>`;
  }
  // 12 months + this month: sale bars, budget and last-year marks (store status follows the page filter)
  function monthChart(gmMode) {
    const c = cellG('TRENDM', 'SALE', 'TD', G) || cellG('TRENDM', 'SALE', 'TD', 'ALL');
    if (!c || !c.note) return '';
    const M = c.note.split(',').map(x => { const [m, s, b, l, g] = x.split(':'); return { m, s: num(s), b: num(b), l: num(l), g: num(g) }; });
    const mon = m => new Date(m + '-01T00:00:00').toLocaleDateString('en-IN', { month: 'short' }) + ' ' + m.slice(2, 4);
    if (gmMode) {
      const pts = M.filter(x => x.s).map(x => [x.m, x.g / x.s]);
      if (pts.length < 2) return '';
      const lo = Math.min(...pts.map(p => p[1])), hi = Math.max(...pts.map(p => p[1])), w = 300 / (pts.length - 1);
      const y = v => 6 + (hi > lo ? (hi - v) / (hi - lo) : 0.5) * 74;
      return `<div class="tc wide"><div class="tl">GM % by month · ${GLABEL[G]}</div><svg viewBox="-4 0 308 90" preserveAspectRatio="none" class="ch1"><polyline points="${pts.map((p, i) => `${(i * w).toFixed(1)},${y(p[1]).toFixed(1)}`).join(' ')}"/>
        ${pts.map((p, i) => `<circle cx="${(i * w).toFixed(1)}" cy="${y(p[1]).toFixed(1)}" r="5" fill="transparent"><title>${mon(p[0])}: ${FMT.pct(p[1])}</title></circle>`).join('')}</svg>
        <div class="tx">${pts.map(p => `<span>${mon(p[0])}</span>`).join('')}</div></div>`;
    }
    const hi = Math.max(...M.map(x => Math.max(x.s || 0, x.b || 0, x.l || 0))) || 1, bw = 100 / M.length;
    const bars = M.map((x, i) => {
      const X = i * bw, h = v => (v || 0) / hi * 80;
      const tip = `${mon(x.m)}: sale ${FMT.cr(x.s)}${x.b ? ' · budget ' + FMT.cr(x.b) + ' (' + FMT.pct(x.s / x.b) + ')' : ' · no budget'}${x.l ? ' · LY ' + FMT.cr(x.l) + ' (' + sgn(x.s / x.l - 1) + ')' : ' · no LY'}${i === M.length - 1 ? ' · month to date' : ''}`;
      return `<g><title>${esc(tip)}</title><rect x="${X}" y="0" width="${bw}" height="90" fill="transparent"/><rect x="${X + bw * 0.18}" y="${88 - h(x.s)}" width="${bw * 0.64}" height="${h(x.s)}" class="bs${i === M.length - 1 ? ' mtd' : ''}"/>
        ${x.b ? `<line x1="${X + bw * 0.08}" x2="${X + bw * 0.92}" y1="${88 - h(x.b)}" y2="${88 - h(x.b)}" class="bb"/>` : ''}
        ${x.l ? `<line x1="${X + bw * 0.3}" x2="${X + bw * 0.7}" y1="${88 - h(x.l)}" y2="${88 - h(x.l)}" class="bl"/>` : ''}</g>`;
    }).join('');
    return `<div class="tc wide"><div class="tl">Sale by month vs budget and last year · ${GLABEL[G]} <small><span class="lg bs"></span>sale <span class="lg bb"></span>budget <span class="lg bl"></span>last year · hover a month</small></div>
      <svg viewBox="0 0 100 90" preserveAspectRatio="none" class="ch2">${bars}</svg><div class="tx">${M.map(x => `<span>${mon(x.m)}</span>`).join('')}</div></div>`;
  }
  function trendPart(spec) {
    const keys = [...(ROW_TREND[spec.row] || [])];
    if (spec.row === 'SALE_ST' && spec.cell === 'LT70') keys.unshift('LT70');
    if (spec.row === 'SALE_ST' && (spec.cell || '').startsWith('@SSG')) keys.unshift('SSG_MTD');
    const m = MONTHLY.has(spec.row) ? monthChart(spec.row === 'MRG_ST') : '';
    if (!keys.length && !m) return '';
    return `<h4>Trend</h4><div class="trend">${m}${keys.slice(0, 2).map(lineChart).join('')}</div>`;
  }

  // ---- tables -------------------------------------------------------------------------------------------------------
  const tdv = (c, r) => c[2] === 'gpct' ? sgn(r[c[0]]) : FMT[c[2]] ? FMT[c[2]](r[c[0]]) : esc(r[c[0]] ?? '');
  function cellHtml(ent, c, r) {
    if (c[0] === 'ent_code' && STORE_E.has(ent) && r.ent_code && !r._roll) return `<a href="#s=${encodeURIComponent(r.ent_code)}" data-store="${esc(r.ent_code)}">${esc(r.ent_code)}</a>`;
    return tdv(c, r);
  }
  function tableHtml(id, cols, rows, sort, ent, foot) {
    const isN = t => t !== 'txt';
    return `<table data-t="${id}"><thead><tr>${cols.map((c, i) => `<th class="${isN(c[2]) ? 'n' : ''}" data-i="${i}">${esc(c[1])}${sort && sort.k === c[0] ? (sort.d > 0 ? ' ▲' : ' ▼') : ''}</th>`).join('')}</tr></thead>
      <tbody>${rows.map(r => `<tr>${cols.map(c => `<td class="${isN(c[2]) ? 'n num' : ''}">${c[3] ? c[3](r) : cellHtml(ent, c, r)}</td>`).join('')}</tr>`).join('')}</tbody>${foot || ''}</table>`;
  }
  const sortRows = (rows, s, cols) => {
    if (!s) return rows;
    const c = cols.find(x => x[0] === s.k), txt = c && c[2] === 'txt';
    return [...rows].sort((a, b) => s.d * (txt ? String(a[s.k] ?? '').localeCompare(String(b[s.k] ?? '')) : (num(a[s.k]) ?? -1e18) - (num(b[s.k]) ?? -1e18)));
  };
  const sums = (ent, c) => SUMMABLE(c[2]) && !NOSUM.has(ent + ':' + c[0]);
  function rollUp(ent, rows, key, cols) {
    const m = new Map();
    for (const r of rows) {
      const k = r[key] || '(none)', a = m.get(k) || { [key]: k, _n: 0, _roll: true };
      a._n++;
      for (const c of cols) if (sums(ent, c) || c[0] === 'm11' || c[0] === 'm12') a[c[0]] = (a[c[0]] || 0) + (num(r[c[0]]) || 0);
      m.set(k, a);
    }
    return [...m.values()].map(a => ({ ...a, ...(ROLL[ent] ? ROLL[ent](a) : {}) }));
  }
  function enrich(ent, rows) {
    return (rows || []).map(r => ({ ...r, ssg: num(r.m11) > 0 && num(r.m12) > 0 ? r.m11 / r.m12 - 1 : null,
      oth: ent === 'STSTK' ? (num(r.m7) || 0) - (num(r.m1) || 0) - (num(r.m3) || 0) - (num(r.m9) || 0) : null,
      used: ent === 'PODIV' && num(r.m5) ? (num(r.m3) || 0) / r.m5 : null, ...extraOf(ent, r) }));
  }
  // limits and budgets entered on the page, applied to the lines
  function extraOf(ent, r) {
    if (ent === 'BANK') { const b = bankLines().find(x => x.ent_code === r.ent_code); return b ? { lim: b.lim, unused: b.unused } : {}; }
    const bg = nsoBudget();
    if (ent === 'NSOST' && bg.psf !== null && num(r.m2)) { const m4 = bg.psf * r.m2; return { m4, m5: bg.psf, m6: Math.max(0, (num(r.m1) || 0) - m4) }; }
    if (ent === 'NSOHD' && bg.rates[r.grp1] != null && num(r.m3)) return { m2: bg.rates[r.grp1] * (num(r.m1) || 0) / r.m3 };
    return {};
  }

  // ---- the window ---------------------------------------------------------------------------------------------------
  const specOf = el => { const d = el.dataset; return { ent: d.ent, per: d.per || 'TD', flag: d.flag || '', grp: d.grp || 'ALL', sort: d.sort || '', title: d.title || '',
    row: d.row || '', cell: d.cell || '', label: d.label || '', n: d.n === undefined || d.n === '' ? null : +d.n, exc: d.exc || '' }; };
  function setHash(h) { try { history.replaceState(null, '', location.pathname + location.search + (h || '')); } catch (e) { /* not allowed */ } }
  function openDrill(el) { openWin(specOf(el), false); }
  function showDrawer(title) {
    document.getElementById('dr').classList.add('open'); document.body.style.overflow = 'hidden';
    $('dtitle').textContent = title; $('dsub').textContent = 'Loading…'; $('dbody').innerHTML = ''; $('dback').hidden = !STACK.length;
  }
  async function openWin(spec, push) {
    if (!spec || !spec.ent) return;
    if (push && VIEW) STACK.push(VIEW); else if (!push) STACK = [];
    VIEW = { t: 'w', spec }; WIN = spec;
    setHash('#w=' + encodeURIComponent(JSON.stringify(spec)));
    showDrawer(spec.title);
    const ent = spec.ent, isFilter = !!spec.flag && FILTER_RE.test(spec.flag);
    let exc = spec.exc || (spec.flag && !isFilter ? spec.flag : '') || DEFEXC[spec.row] || '';
    if (spec.row === 'GRCPR' && isFilter) exc = 'GRCPR:BH_' + spec.flag.split(':')[1];
    const q = fl => '/api/v1/ceo/cockpit/drill?' + new URLSearchParams({ ent, period: spec.per, as_of: DATA.as_of, grp: spec.grp, ...(fl ? { flag: fl } : {}) });
    try {
      const [all, ex] = await Promise.all([api(q(isFilter ? spec.flag : '')), exc ? api(q(exc)) : Promise.resolve(null)]);
      if (WIN !== spec) return;
      const rows = enrich(ent, all.rows);
      let excRows = ex ? enrich(ent, ex.rows) : null;
      let excLabel = spec.flag && !isFilter ? spec.label : DEFEXC_LABEL[spec.row] || 'Exceptions';
      if (spec.row === 'GRCPR') excLabel = 'Categories behind the pro-rata pace';
      if (!ex && EXCFN[ent]) { excRows = rows.filter(EXCFN[ent][0]); excLabel = EXCFN[ent][1]; }
      W = { spec, ent, rows, exc: excRows, excLabel, isFilter, grpBy: '', sortB: spec.sort ? { k: spec.sort, d: -1 } : null,
        sortE: { k: excRows && excRows.some(r => r.exc_days) ? 'exc_days' : spec.sort || 'm1', d: -1 }, truncated: all.truncated };
      drawWin();
    } catch (e) { $('dsub').textContent = ''; $('dbody').innerHTML = `<p class="note" style="padding:16px">${esc(e.message)}</p>`; }
  }
  function drawWin() {
    const { spec, ent, rows } = W, cols = DCOLS[ent] || ID;
    // the tile's count is checked against its own list: the exception list for a band tile, the whole list otherwise
    const band = spec.flag && !W.isFilter || spec.row === 'GRCPR';
    // tiles that count cartons or crates are checked against the sum of that column, not the number of lines (one line per hub / lane / PO)
    const sc = SUMN[ent] && SUMN[ent](spec), base = band && W.exc ? W.exc : rows;
    const listN = sc ? Math.round(base.reduce((t, r) => t + (num(r[sc[0]]) || 0), 0)) : base.length, tn = spec.n;
    const unitN = sc ? ' ' + sc[1] : '';
    $('dsub').innerHTML = `${rows.length} line${rows.length === 1 ? '' : 's'} · ${PLABEL[spec.per] || spec.per} · as on ${dmy(DATA.as_of)}${spec.grp !== 'ALL' ? ' · ' + GLABEL[spec.grp] : ''}`
      + (tn !== null && !isNaN(tn) ? (Math.abs(tn - listN) < 0.5 ? ` · <span class="up2">✓ ${f(listN, 0)}${unitN} = the tile</span>` : ` · <span class="dn2">tile shows ${f(tn, 0)}${unitN}, list has ${f(listN, 0)}${unitN}</span>`) : '')
      + (W.truncated ? ' · <span class="dn2">list cut at 5,000 lines</span>' : '');
    let h = trendPart(spec);
    // exception list: named lines, days in exception, owner, last action
    if (W.exc) {
      const ids = cols.filter(c => c[2] === 'txt').slice(0, 2);
      const sortC = cols.find(c => c[0] === (spec.sort || 'm1'));
      const metric = [sortC, ...cols.filter(c => c[2] !== 'txt' && c !== sortC)].filter(Boolean).slice(0, 4);
      const hasDays = W.exc.some(r => r.exc_days);
      const ecols = [...ids, ...metric,
        ...(hasDays ? [['exc_days', 'Days in exception', 'int', r => r.exc_days ? `${esc(r.exc_days)}${r.exc_capped ? '+' : ''} <small>since ${dmy(r.exc_since).slice(0, 6)}</small>` : '–']] : []),
        ['_own', 'Owner', 'txt', r => ownerOf(ent, r) || '<span class="dn2">owner not set</span>'],
        ['_note', 'Last action', 'txt', r => lastNote(lineKey(ent, r.ent_code), true, `${r.ent_code}${r.ent_name && r.ent_name !== r.ent_code ? ' · ' + r.ent_name : ''}`)]];
      W.ecols = ecols;
      h += `<h4>${esc(W.excLabel)} · ${W.exc.length} <button class="btn sm" data-csv="e">Export to Excel</button></h4>`
        + (W.exc.length ? `<div class="tw">${tableHtml('e', ecols, sortRows(W.exc, W.sortE, ecols), W.sortE, ent)}</div>` : '<p class="note" style="margin:0 16px">None today.</p>');
    }
    // breakdown: every line, or rolled up by the hierarchy
    const gb = GROUPBY[ent] || [];
    let bcols = cols, brows = rows;
    if (W.grpBy) {
      const g = gb.find(x => x[0] === W.grpBy);
      bcols = [[W.grpBy, g ? g[1] : W.grpBy, 'txt'], ['_n', 'Lines', 'int'], ...cols.filter(c => c[2] !== 'txt' && (sums(ent, c) || (ROLL[ent] && c[0] in ROLL[ent]({}))))];
      brows = rollUp(ent, rows, W.grpBy, cols);
    }
    W.bcols = bcols; W.brows = brows;
    const tot = {};
    bcols.forEach(c => { if (c[0] === '_n' || sums(ent, c)) tot[c[0]] = brows.reduce((s, r) => s + (num(r[c[0]]) || 0), 0); });
    const foot = `<tfoot><tr>${bcols.map((c, i) => `<td class="${c[2] !== 'txt' ? 'n num' : ''}">${i === 0 ? 'Total' : tot[c[0]] !== undefined ? FMT[c[2]](tot[c[0]]) : ''}</td>`).join('')}</tr></tfoot>`;
    h += `<h4>Breakdown${gb.length ? ` <span class="seg2">${[['', 'Each line'], ...gb].map(g => `<button class="btn sm" data-gb="${g[0]}" aria-pressed="${W.grpBy === g[0]}">${esc(g[1])}</button>`).join('')}</span>` : ''}
      <button class="btn sm" data-csv="b">Export to Excel</button></h4><div class="tw">${tableHtml('b', bcols, sortRows(brows, W.sortB, bcols), W.sortB, ent, foot)}</div>`;
    h += `<details class="defs" style="margin:12px 16px"><summary>How this figure is worked out</summary><p>${esc(METHOD[ent] || '')}</p>
      <p class="note">Owners: store lines show the store's cluster head (CM) and zone head (ZM) from the V2Pulse store hierarchy; product lines the division's B&amp;M head; supply-chain and creditor lines the owner in the settings table. Days in exception count from the first day the line entered this list, read from the cockpit's own daily history (up to 120 days; "+" = in the list on every day the history holds).</p></details>`;
    $('dbody').innerHTML = h;
  }

  // ---- store page ---------------------------------------------------------------------------------------------------
  async function openStore(code, push) {
    if (push && VIEW) STACK.push(VIEW); else if (!push) STACK = [];
    VIEW = { t: 's', code }; WIN = null; W = null;
    setHash('#s=' + encodeURIComponent(code));
    showDrawer('Store ' + code);
    try {
      const d = await api('/api/v1/ceo/cockpit/store?' + new URLSearchParams({ code, as_of: DATA.as_of }));
      if (!VIEW || VIEW.code !== code) return;
      drawStore(d);
    } catch (e) { $('dsub').textContent = ''; $('dbody').innerHTML = `<p class="note" style="padding:16px">${esc(e.message)}</p>`; }
  }
  function drawStore(d) {
    const h0 = d.head || {}, L = (e, p) => (d.lines || []).find(x => x.ent_type === e && x.period === p);
    $('dtitle').textContent = `${h0.code} · ${h0.name || ''}`;
    $('dsub').textContent = `${[h0.state, h0.zone, h0.cluster].filter(Boolean).join(' · ')} · ${f(h0.area, 0)} sq ft · ${h0.grp || ''}${h0.opened ? ' · opened ' + dmy(h0.opened) : ''} · as on ${dmy(d.as_of)}`;
    const kv = (k, v) => `<div class="kv"><span>${k}</span><b class="num">${v}</b></div>`;
    const S = p => L('STORE', p) || {};
    let h = `<div class="sp-head">${kv('Cluster head (CM)', esc(h0.cm || 'not set'))}${kv('Zone head (ZM)', esc(h0.zm || 'not set'))}${kv('Status', esc(h0.grp || '–'))}</div>`;
    const sale = [['m1', 'Sale', 'L'], ['m2', 'Budget', 'L'], ['m3', 'Achievement', 'pct'], ['ssg', 'Same-store growth', 'gpct'], ['m5', 'GM %', 'pct'], ['m6', 'Sale per sq ft / month', 'rs'], ['m7', 'GP per sq ft / day', 'd1']];
    const per = PERS.map(p => { const x = S(p); return { ...x, ssg: num(x.m11) > 0 && num(x.m12) > 0 ? x.m11 / x.m12 - 1 : null }; });
    h += `<h4>Sale and margin</h4><div class="tw"><table><thead><tr><th></th>${PERS.map(p => `<th class="n">${p}</th>`).join('')}</tr></thead><tbody>
      ${sale.map(([k, l, t]) => `<tr><td>${l}</td>${per.map(x => `<td class="n num">${t === 'gpct' ? sgn(x[k]) : FMT[t](x[k])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    if ((d.days || []).length) {
      const hi = Math.max(...d.days.map(x => Math.max(num(x.sale) || 0, num(x.ly) || 0, num(x.bgt) || 0))) || 1, bw = 100 / d.days.length;
      h += `<div class="trend"><div class="tc wide"><div class="tl">Daily sale, last 30 days <small><span class="lg bs"></span>sale <span class="lg bb"></span>budget <span class="lg bl"></span>last year · hover a day</small></div>
        <svg viewBox="0 0 100 90" preserveAspectRatio="none" class="ch2">${d.days.map((x, i) => { const hh = v => (num(v) || 0) / hi * 80, X = i * bw;
          return `<g><title>${dmy(x.d)}: sale ${FMT.L(x.sale)} · budget ${FMT.L(x.bgt)} · LY ${FMT.L(x.ly)}</title><rect x="${X}" y="0" width="${bw}" height="90" fill="transparent"/><rect x="${X + bw * .15}" y="${88 - hh(x.sale)}" width="${bw * .7}" height="${hh(x.sale)}" class="bs"/>
          ${num(x.bgt) ? `<line x1="${X}" x2="${X + bw}" y1="${88 - hh(x.bgt)}" y2="${88 - hh(x.bgt)}" class="bb"/>` : ''}${num(x.ly) ? `<line x1="${X + bw * .25}" x2="${X + bw * .75}" y1="${88 - hh(x.ly)}" y2="${88 - hh(x.ly)}" class="bl"/>` : ''}</g>`; }).join('')}</svg>
        <div class="tx"><span>${dmy(d.days[0].d).slice(0, 6)}</span><span>${dmy(d.days[d.days.length - 1].d).slice(0, 6)}</span></div></div></div>`;
    }
    const st = L('STSTK', 'TD') || {}, pd = L('STPND', 'TD') || {}, fr = L('STFR', 'TD') || {};
    h += `<h4>Stock</h4><div class="sp-head">${kv('Store stock', FMT.L(st.m7))}${kv('Main #0001', FMT.L(st.m1))}${kv('of which C-article', FMT.L(st.m2))}${kv('Clearance #0006+17', FMT.L(st.m3))}
      ${kv('Not opened #0005', FMT.L(st.m9))}${kv('Fill rate', FMT.pct(fr.m1))}${kv('Categories below 85%', f(fr.m5, 0) + ' of ' + f(fr.m6, 0))}${kv('Short of MBQ', FMT.L(fr.m4))}
      ${kv('Put-away pending > 2 days', f(pd.m2, 0) + ' pcs')}${kv('Unopened cartons', f(pd.m6, 0) + ' HUs')}</div>`;
    const ly = L('LOYST', 'MTD') || {}, ca = L('CARTST', 'MTD') || {}, ex = L('EXP', 'TD');
    const bill = k => !ex ? 'not in the plan' : String(ex.flags || '').includes(k) ? '<span class="dn2">not submitted</span>' : 'booked';
    h += `<h4>Customers, C-article and bills · MTD</h4><div class="sp-head">${kv('VIP cards sold', f(ly.m1, 0))}${kv('Card conversion', FMT.pct(ly.m4))}${kv("Members' share of sale", FMT.pct(ly.m6))}
      ${kv('C-article sale', FMT.L(ca.m1))}${kv('C-article stock', FMT.L(ca.m7))}${kv('C days of cover', f(ca.m9, 0))}
      ${kv('Rent bill, last month', bill('EXP_RENT:LM'))}${kv('Power bill, last month', bill('EXP_POW:LM'))}</div>
      <p class="note" style="margin:4px 16px">Footfall, bill value, costs, manpower and checklist scores come with phase 5 (their feeds are not in the cockpit yet).</p>`;
    const FL = { 'SALE_ST:LT70': 'Below 70% of budget', 'SALE_ST:GT130': 'Above 130% of budget', 'SALE_ST:NOBGT': 'Trading with no budget', 'SALE_ST:SSGUP': 'Same-store growing',
      'SALE_ST:SSGDN': 'Same-store degrowing', 'MRG_ST:LT70': 'GM below 21%', 'MRG_ST:GT130': 'GM above 39%', 'INV_FR:LT80': 'Fill rate below 80%', 'INV_FR:GT140': 'Fill rate above 140%',
      'INV_STPD:V01GT2': 'Put-away pending over 2 days', 'EXP_RENT:LM': 'Rent bill not submitted', 'EXP_POW:LM': 'Power bill not submitted' };
    const tags = [];
    (d.lines || []).filter(x => x.period === 'MTD' || x.period === 'TD').forEach(x => String(x.flags || '').split(',').filter(Boolean).forEach(k => {
      const t = FL[k] || (/^SALE_PSF:B\d$/.test(k) ? 'PSF band ' + k.slice(-1) : null);
      if (t) tags.push(`<span class="tag2 ${/GT130|SSGUP|B5/.test(k) ? 'good' : /B[234]/.test(k) ? '' : 'bad'}">${t} · ${x.period}</span>`);
    }));
    h += `<h4>In these lists today</h4><div style="padding:0 16px">${[...new Set(tags)].join(' ') || '<span class="note">None.</span>'}</div>`;
    h += `<h4>Actions and notes ${DATA.can_note ? `<button class="btn sm" data-note="STORE|${esc(h0.code)}" data-nlabel="${esc(h0.code + ' · ' + (h0.name || ''))}">Log an action</button>` : ''}</h4>`
      + ((d.notes || []).length ? `<ul class="nl">${d.notes.map(n => `<li><b>${KIND[n.kind] || esc(n.kind)}</b>${n.action_date ? ' · ' + dmy(n.action_date) : ''}${n.note ? ': ' + esc(n.note) : ''} <small>— ${esc(n.by_name || n.by)}, ${new Date(n.at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}</small></li>`).join('')}</ul>` : '<p class="note" style="margin:0 16px">No actions logged yet.</p>');
    $('dbody').innerHTML = h;
  }

  function closeDrill() { document.getElementById('dr').classList.remove('open'); document.body.style.overflow = ''; VIEW = null; WIN = null; W = null; STACK = []; setHash(''); }
  function goBack() {
    const v = STACK.pop(); if (!v) return;
    const keep = STACK.slice(); VIEW = null;
    (v.t === 'w' ? openWin(v.spec, false) : openStore(v.code, false));
    STACK = keep; $('dback').hidden = !STACK.length;
  }
  // 08-Dec-2026 security: CSV formula injection - text cells starting = + - @ (or tab/CR) get a leading ' (numbers unchanged)
  const csvSafe = v => { const s = String(v ?? ''); return typeof v === 'string' && /^[=+\-@\t\r]/.test(s) && !/^[+-]?\d+(\.\d+)?$/.test(s) ? "'" + s : s; };
  function csvOf(cols, rows, name) {
    const q = v => '"' + csvSafe(v).replace(/"/g, '""') + '"';
    const val = (c, r) => {
      if (c[0] === '_own') return ownerOf(W.ent, r).replace(/<[^>]+>/g, '');
      if (c[0] === '_note') { const n = NOTES[lineKey(W.ent, r.ent_code)]; return n ? `${KIND[n.kind]}: ${n.note} (${n.by_name || n.by}, ${n.at.slice(0, 10)})` : ''; }
      const v = r[c[0]];
      return c[2] === 'txt' ? v : num(v) === null ? '' : c[2] === 'lakh' ? (v / 1e5).toFixed(2) : (c[2] === 'pct' || c[2] === 'gpct') ? (v * 100).toFixed(1) : Math.round(v * 100) / 100;
    };
    const head = `${name} · ${PLABEL[W.spec.per] || W.spec.per} · as on ${DATA.as_of}${W.spec.grp !== 'ALL' ? ' · ' + GLABEL[W.spec.grp] : ''}`;
    const lines = [q(head), cols.map(c => q(c[1])).join(',')].concat(rows.map(r => cols.map(c => q(val(c, r))).join(',')));
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + lines.join('\r\n')], { type: 'text/csv' }));
    a.download = name.replace(/[^\w.-]+/g, '_') + '_' + DATA.as_of + '.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }
  $('dbody').addEventListener('click', ev => {
    const st = ev.target.closest('a[data-store]'); if (st) { ev.preventDefault(); openStore(st.dataset.store, true); return; }
    const nb = ev.target.closest('[data-note]'); if (nb) { openNote(nb.dataset.note, nb.dataset.nlabel); return; }
    const gb = ev.target.closest('[data-gb]'); if (gb && W) { W.grpBy = gb.dataset.gb; W.sortB = null; drawWin(); return; }
    const cv = ev.target.closest('[data-csv]'); if (cv && W) { if (cv.dataset.csv === 'e') csvOf(W.ecols, sortRows(W.exc, W.sortE, W.ecols), W.excLabel); else csvOf(W.bcols, sortRows(W.brows, W.sortB, W.bcols), W.spec.title); return; }
    const th = ev.target.closest('th[data-i]'); if (th && W) {
      const t = th.closest('table').dataset.t, cols = t === 'e' ? W.ecols : W.bcols, k = cols[+th.dataset.i][0], key = t === 'e' ? 'sortE' : 'sortB';
      W[key] = { k, d: W[key] && W[key].k === k ? -W[key].d : -1 }; drawWin();
    }
  });
  $('dback').onclick = goBack;
  $('dlink').onclick = () => {
    const done = () => { $('dlink').textContent = 'Link copied'; setTimeout(() => { $('dlink').textContent = 'Copy link'; }, 1800); };
    if (navigator.clipboard) navigator.clipboard.writeText(location.href).then(done, () => prompt('Copy this link', location.href)); else prompt('Copy this link', location.href);
  };
  // a link with #w=… / #s=… opens its window once the cockpit has loaded
  function openFromHash() {
    const h = decodeURIComponent(location.hash || '');
    try {
      if (h.startsWith('#w=')) openWin(JSON.parse(h.slice(3)), false);
      else if (h.startsWith('#s=')) openStore(h.slice(3), false);
    } catch (e) { /* a bad link: stay on the page */ }
  }

  // ---- notes ----------------------------------------------------------------------------------------------------------
  function loadNotes() { return api('/api/v1/ceo/notes').then(n => { NOTES = n || {}; }).catch(() => { NOTES = {}; }); }
  function openNote(key, label) {
    $('nkey').value = key; $('nlabel').textContent = label || key.split('|')[1]; $('ntext').value = ''; $('ndate').value = '';
    $('nkind').value = key.startsWith('RULE|') ? 'ack' : 'action';
    $('nlast').innerHTML = NOTES[key] ? 'Last: ' + lastNote(key, false) : 'No note yet on this line.';
    $('ndlg').showModal();
  }
  $('nform').addEventListener('submit', ev => {
    if (ev.submitter && ev.submitter.value !== 'ok') return;
    ev.preventDefault();
    const key = $('nkey').value, i = key.indexOf('|');
    const body = { scope: key.slice(0, i), code: key.slice(i + 1), kind: $('nkind').value, note: $('ntext').value, action_date: $('ndate').value || null, as_of: DATA.as_of };
    $('nsave').disabled = true;
    api('/api/v1/ceo/notes', { method: 'POST', body: JSON.stringify(body) }).then(loadNotes).then(() => {
      $('ndlg').close(); render();
      if (VIEW && VIEW.t === 'w' && W) drawWin(); else if (VIEW && VIEW.t === 's') { const s = STACK.slice(); openStore(VIEW.code, false); STACK = s; $('dback').hidden = !STACK.length; }
    }).catch(e => { $('ntext').setCustomValidity(e.message); $('ntext').reportValidity(); setTimeout(() => $('ntext').setCustomValidity(''), 3000); })
      .finally(() => { $('nsave').disabled = false; });
  });

  // ---- fund outlook entry --------------------------------------------------------------------------------------------
  function openFunds() { $('famt').value = ''; $('fnote').value = ''; $('fdlg').showModal(); }
  $('fform').addEventListener('submit', ev => {
    if (ev.submitter && ev.submitter.value !== 'ok') return;
    ev.preventDefault();
    const today = new Date(DATA.as_of + 'T00:00:00'); today.setDate(today.getDate() + 1);
    const body = { kind: $('fkind').value, period_start: today.toISOString().slice(0, 10), amount_cr: +$('famt').value, note: $('fnote').value };
    $('fsave').disabled = true;
    api('/api/v1/ceo/funds', { method: 'PUT', body: JSON.stringify(body) }).then(() => { $('fdlg').close(); load(ASOF); })
      .catch(e => alertBox(e.message)).finally(() => { $('fsave').disabled = false; });
  });
  function alertBox(msg) { $('fnote').setCustomValidity(msg); $('fnote').reportValidity(); setTimeout(() => $('fnote').setCustomValidity(''), 3000); }

  // ---- wiring --------------------------------------------------------------------------------------------------------
  document.querySelectorAll('#per button').forEach(b => b.onclick = () => {
    P = b.dataset.p; try { localStorage.setItem('ceoCockpitPeriod', P); } catch (e) { /* storage off */ }
    if (DATA) render();
  });
  document.querySelectorAll('#grp button').forEach(b => b.onclick = () => {
    G = b.dataset.g; try { localStorage.setItem('ceoCockpitGroup', G); } catch (e) { /* storage off */ }
    if (DATA) render();
  });
  $('main').addEventListener('click', ev => {
    const nb = ev.target.closest('[data-note]'); if (nb) { openNote(nb.dataset.note, nb.dataset.nlabel); return; }
    const sb = ev.target.closest('[data-set]'); if (sb) { openSettings(sb.dataset.set); return; }
    const b = ev.target.closest('.chip, .bml'); if (b && !b.disabled) { openDrill(b); return; }
    const t = ev.target.closest('.st, .att li'); if (t) { if (t.dataset.ent) openDrill(t); else if (t.dataset.go) goRow(t.dataset.go); return; }
    const bh = ev.target.closest('.bh'); if (bh && !bh.closest('.bmx')) toggleBlk(bh);
  });
  $('main').addEventListener('keydown', ev => { const bh = ev.target.closest('.bh'); if (bh && !bh.closest('.bmx') && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); toggleBlk(bh); } });
  function toggleBlk(bh) {
    const sec = bh.closest('section.blk'); const shut = sec.classList.toggle('shut');
    bh.setAttribute('aria-expanded', String(!shut));
    if (shut) OPEN.delete(sec.dataset.b); else OPEN.add(sec.dataset.b); saveOpen();
  }
  $('scrim').onclick = closeDrill; $('dclose').onclick = closeDrill;
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape') closeDrill(); });
  $('asof').onchange = () => load($('asof').value || null);

  // ---- compare dates: two calendar ranges, store-wise sale ---------------------------------------------------------
  const iso = d => d.toISOString().slice(0, 10);
  const addD = (s, n) => { const d = new Date(s + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return iso(d); };
  const lyDate = s => { const d = new Date(s + 'T00:00:00Z'); d.setUTCFullYear(d.getUTCFullYear() - 1); return iso(d); };
  let CST = [], CPICK = [], CROWS = [], CSORT = { k: 'ty_sale', d: -1 }, CREQ = null, CVIEW = null;
  const CCOLS = [
    ['code', 'Store', 'txt', 'fz fz0'], ['name', 'Name', 'txt', 'fz fz1'], ['zone', 'Zone', 'txt'], ['region', 'Region', 'txt'], ['state', 'State', 'txt'], ['grp', 'Status', 'txt'],
    ['ty_sale', 'Sale ₹ L · this', 'lakh'], ['ly_sale', 'Sale ₹ L · compare', 'lakh'], ['gr', 'Growth %', 'gpct'], ['diff', 'Change ₹ L', 'lakh'],
    ['ty_gmp', 'GM % · this', 'pct'], ['ly_gmp', 'GM % · compare', 'pct'], ['ty_qty', 'Pcs · this', 'int'], ['ly_qty', 'Pcs · compare', 'int'],
    ['ty_psf', 'PSF / month · this', 'rs'], ['ly_psf', 'PSF / month · compare', 'rs'], ['ty_days', 'Days traded · this', 'int'], ['ly_days', 'Days traded · compare', 'int']];
  const SCOLS = [
    ['state', 'State', 'txt', 'fz fz0'], ['n_ty', 'Stores · this', 'int', 'fz fz1'], ['n_ly', 'Stores · compare', 'int'],
    ['ty_sale', 'Sale ₹ L · this', 'lakh'], ['ly_sale', 'Sale ₹ L · compare', 'lakh'], ['gr', 'Growth %', 'gpct'], ['ssg', 'Same-store growth %', 'gpct'],
    ['n_both', 'Same stores', 'int'], ['diff', 'Change ₹ L', 'lakh'], ['ty_gmp', 'GM % · this', 'pct'], ['ly_gmp', 'GM % · compare', 'pct'],
    ['ty_qty', 'Pcs · this', 'int'], ['ly_qty', 'Pcs · compare', 'int'], ['ty_psf', 'PSF / month · this', 'rs'], ['ly_psf', 'PSF / month · compare', 'rs']];
  function byState(R) {
    const m = new Map();
    for (const r of R) {
      const k = r.state || '(no state)';
      const a = m.get(k) || { state: k, n_ty: 0, n_ly: 0, n_both: 0, ty_sale: 0, ly_sale: 0, ty_gm: 0, ly_gm: 0, ty_qty: 0, ly_qty: 0, b_ty: 0, b_ly: 0, ty_ad: 0, ly_ad: 0, ty_sa: 0, ly_sa: 0 };
      const ty = num(r.ty_sale) || 0, ly = num(r.ly_sale) || 0;
      a.n_ty += ty > 0 ? 1 : 0; a.n_ly += ly > 0 ? 1 : 0;
      a.ty_sale += ty; a.ly_sale += ly; a.ty_gm += num(r.ty_gm) || 0; a.ly_gm += num(r.ly_gm) || 0;
      a.ty_qty += num(r.ty_qty) || 0; a.ly_qty += num(r.ly_qty) || 0;
      if (ty > 0 && ly > 0) { a.n_both++; a.b_ty += ty; a.b_ly += ly; }
      if (r.area > 0) { a.ty_ad += r.area * (r.ty_days || 0); a.ly_ad += r.area * (r.ly_days || 0); a.ty_sa += ty; a.ly_sa += ly; }
      m.set(k, a);
    }
    return [...m.values()].map(a => ({ ...a, gr: a.ly_sale > 0 ? a.ty_sale / a.ly_sale - 1 : null, ssg: a.b_ly > 0 ? a.b_ty / a.b_ly - 1 : null,
      diff: a.ty_sale - a.ly_sale, ty_gmp: a.ty_sale ? a.ty_gm / a.ty_sale : null, ly_gmp: a.ly_sale ? a.ly_gm / a.ly_sale : null,
      ty_psf: a.ty_ad > 0 ? a.ty_sa / a.ty_ad * 30 : null, ly_psf: a.ly_ad > 0 ? a.ly_sa / a.ly_ad * 30 : null }));
  }
  const gfmt = v => num(v) === null ? '–' : `<span class="${v >= 0 ? 'up2' : 'dn2'}">${v >= 0 ? '+' : ''}${f(v * 100, 1)}%</span>`;
  function cSave() { try { localStorage.setItem('ceoCompare', JSON.stringify({ f1: $('cf1').value, t1: $('ct1').value, f2: $('cf2').value, t2: $('ct2').value, g: $('cgrp').value, z: $('czone').value, st: $('cstate').value, v: $('cview').value, s: CPICK, fz: $('cmpFreeze').getAttribute('aria-pressed') })); } catch (e) { /* storage off */ } }
  function cPreset(p) {
    const t = DATA ? DATA.as_of : iso(new Date(Date.now() - 864e5));
    const f = p === 'yday' ? t : p === 'mtd' ? t.slice(0, 8) + '01' : p === 'l7d' ? addD(t, -6) : (t.slice(5, 7) >= '04' ? t.slice(0, 4) : String(+t.slice(0, 4) - 1)) + '-04-01';
    $('cf1').value = f; $('ct1').value = t; cCompareWith('ly');
  }
  function cCompareWith(c) {
    const f = $('cf1').value, t = $('ct1').value; if (!f || !t) return;
    if (c === 'ly') { $('cf2').value = lyDate(f); $('ct2').value = lyDate(t); }
    else if (c === 'lyw') { $('cf2').value = addD(f, -364); $('ct2').value = addD(t, -364); }
    else { const n = Math.round((new Date(t) - new Date(f)) / 864e5) + 1; $('cf2').value = addD(f, -n); $('ct2').value = addD(t, -n); }
  }
  function cPicked() {
    $('cpicked').innerHTML = CPICK.map(c => `<span data-c="${esc(c)}" title="Remove">${esc(c)} ✕</span>`).join('') + (CPICK.length ? '<span data-c="*">Clear all</span>' : '');
  }
  async function cOpen() {
    $('cmp').classList.add('open'); document.body.style.overflow = 'hidden';
    if (!CST.length) {
      try { CST = await api('/api/v1/ceo/stores'); } catch (e) { $('cmpMsg').textContent = e.message; }
      $('cstoreList').innerHTML = CST.map(x => `<option value="${esc(x.code)} · ${esc(x.name || '')}">`).join('');
      [...new Set(CST.map(x => x.zone).filter(Boolean))].sort().forEach(z => { const o = document.createElement('option'); o.value = z; o.textContent = z; $('czone').appendChild(o); });
      [...new Set(CST.map(x => x.state).filter(Boolean))].sort().forEach(z => { const o = document.createElement('option'); o.value = z; o.textContent = z; $('cstate').appendChild(o); });
      let sv = null; try { sv = JSON.parse(localStorage.getItem('ceoCompare') || 'null'); } catch (e) { /* storage off */ }
      if (sv && sv.f1) { $('cf1').value = sv.f1; $('ct1').value = sv.t1; $('cf2').value = sv.f2; $('ct2').value = sv.t2; $('cgrp').value = sv.g || 'ALL'; $('czone').value = sv.z || ''; $('cstate').value = sv.st || ''; $('cview').value = sv.v || 'store'; CPICK = sv.s || []; if (sv.fz) cFreeze(sv.fz === 'true'); }
      else cPreset('mtd');
      cPicked();
    }
    cRun();
  }
  function cClose() { $('cmp').classList.remove('open'); document.body.style.overflow = ''; }
  function cFreeze(on) { $('cmpFreeze').setAttribute('aria-pressed', String(on)); $('cmpTbl').classList.toggle('frozen', on); }
  async function cRun() {
    const q = { f1: $('cf1').value, t1: $('ct1').value, f2: $('cf2').value, t2: $('ct2').value, grp: $('cgrp').value || 'ALL' };
    if (Object.values(q).some(v => !v)) { $('cmpMsg').textContent = 'Pick both date ranges.'; return; }
    if ($('czone').value) q.zone = $('czone').value;
    if (CPICK.length) q.stores = CPICK.join(',');
    cSave(); $('cmpMsg').textContent = 'Loading…'; const my = CREQ = JSON.stringify(q);
    try {
      const d = await api('/api/v1/ceo/compare?' + new URLSearchParams(q));
      if (my !== CREQ) return;
      CROWS = d.rows.map(r => ({ ...r, gr: num(r.ly_sale) > 0 ? r.ty_sale / r.ly_sale - 1 : null, diff: (r.ty_sale || 0) - (r.ly_sale || 0),
        ty_gmp: num(r.ty_sale) ? r.ty_gm / r.ty_sale : null, ly_gmp: num(r.ly_sale) ? r.ly_gm / r.ly_sale : null,
        ty_psf: r.area > 0 && r.ty_days > 0 ? r.ty_sale / r.area / r.ty_days * 30 : null, ly_psf: r.area > 0 && r.ly_days > 0 ? r.ly_sale / r.area / r.ly_days * 30 : null }));
      $('cmpMsg').textContent = ''; $('cmpSub').textContent = `${dmy(d.f1)} – ${dmy(d.t1)}  vs  ${dmy(d.f2)} – ${dmy(d.t2)}`;
      cDraw();
    } catch (e) { $('cmpMsg').textContent = e.message; }
  }
  function cDraw() {
    const st = $('cstate').value, view = $('cview').value || 'store';
    const R = st ? CROWS.filter(r => (r.state || '(no state)') === st) : CROWS, sum = k => R.reduce((s, r) => s + (num(r[k]) || 0), 0);
    const ty = sum('ty_sale'), ly = sum('ly_sale'), both = R.filter(r => r.ty_sale > 0 && r.ly_sale > 0);
    const lfl = both.reduce((s, r) => s + r.ty_sale, 0) / (both.reduce((s, r) => s + r.ly_sale, 0) || NaN) - 1;
    const up = both.filter(r => r.ty_sale >= r.ly_sale).length;
    const t = (l, v, sub, cls = '') => `<div class="chip ${cls}" style="cursor:default"><div class="l">${l}</div><div class="v num">${v}</div><div class="s num">${sub}</div></div>`;
    $('cmpTiles').innerHTML = t('Sale · this period', FMT.cr(ty), `${R.filter(r => r.ty_sale > 0).length} stores · GM ${FMT.pct(sum('ty_gm') / ty)}`)
      + t('Sale · compare with', FMT.cr(ly), `${R.filter(r => r.ly_sale > 0).length} stores · GM ${FMT.pct(sum('ly_gm') / ly)}`)
      + t('Growth, all stores', gfmt(ly ? ty / ly - 1 : null), `change ${FMT.cr(ty - ly)}`, ty >= ly ? 'good' : 'bad')
      + t('Growth, same stores', gfmt(isFinite(lfl) ? lfl : null), `${both.length} stores with sale in both`, lfl >= 0 ? 'good' : 'bad')
      + t('Stores growing / degrowing', `${up} / ${both.length - up}`, 'same stores', '');
    const COLS = view === 'state' ? SCOLS : CCOLS, BASE = view === 'state' ? byState(R) : R;
    if (!COLS.some(c => c[0] === CSORT.k)) CSORT = { k: 'ty_sale', d: -1 };
    const rows = [...BASE].sort((a, b) => CSORT.d * ((typeof a[CSORT.k] === 'string' || typeof b[CSORT.k] === 'string')
      ? String(a[CSORT.k] ?? '').localeCompare(String(b[CSORT.k] ?? '')) : (num(a[CSORT.k]) ?? -1e18) - (num(b[CSORT.k]) ?? -1e18)));
    const cell = (c, r) => c[2] === 'gpct' ? gfmt(r[c[0]]) : FMT[c[2]](r[c[0]]);
    const tot = view === 'state'
      ? { state: `Total · ${rows.length} states`, n_ty: R.filter(r => r.ty_sale > 0).length, n_ly: R.filter(r => r.ly_sale > 0).length, n_both: both.length,
          ty_sale: ty, ly_sale: ly, gr: ly ? ty / ly - 1 : null, ssg: isFinite(lfl) ? lfl : null, diff: ty - ly, ty_gmp: sum('ty_gm') / ty, ly_gmp: sum('ly_gm') / ly, ty_qty: sum('ty_qty'), ly_qty: sum('ly_qty') }
      : { code: 'Total', name: `${R.length} stores`, ty_sale: ty, ly_sale: ly, gr: ly ? ty / ly - 1 : null, diff: ty - ly, ty_gmp: sum('ty_gm') / ty, ly_gmp: sum('ly_gm') / ly, ty_qty: sum('ty_qty'), ly_qty: sum('ly_qty') };
    $('cmpTbl').innerHTML = `<table><thead><tr>${COLS.map((c, i) => `<th class="${c[2] === 'txt' ? '' : 'n'} ${c[3] || ''}" data-i="${i}">${esc(c[1])}${CSORT.k === c[0] ? (CSORT.d > 0 ? ' ▲' : ' ▼') : ''}</th>`).join('')}</tr></thead>
      <tbody>${rows.map(r => `<tr>${COLS.map(c => `<td class="${c[2] === 'txt' ? '' : 'n num'} ${c[3] || ''}">${cell(c, r)}</td>`).join('')}</tr>`).join('')}</tbody>
      <tfoot><tr>${COLS.map(c => `<td class="${c[2] === 'txt' ? '' : 'n num'} ${c[3] || ''}">${tot[c[0]] === undefined ? '' : c[2] === 'txt' ? esc(tot[c[0]]) : cell(c, tot)}</td>`).join('')}</tr></tfoot></table>`;
    $('cmpTbl').querySelectorAll('th').forEach(th => th.onclick = () => { const k = COLS[+th.dataset.i][0]; CSORT = { k, d: CSORT.k === k ? -CSORT.d : -1 }; cDraw(); });
    CVIEW = { rows, COLS, tot };
  }
  function cCsv() {
    const q = v => '"' + csvSafe(v).replace(/"/g, '""') + '"';   // 08-Dec-2026 security: formula-safe CSV cells
    const val = (c, r) => c[2] === 'txt' ? r[c[0]] : num(r[c[0]]) === null ? '' : c[2] === 'lakh' ? (r[c[0]] / 1e5).toFixed(2) : (c[2] === 'pct' || c[2] === 'gpct') ? (r[c[0]] * 100).toFixed(1) : Math.round(r[c[0]] * 100) / 100;
    if (!CVIEW) return;
    const lines = [CVIEW.COLS.map(c => q(c[1])).join(',')].concat(CVIEW.rows.map(r => CVIEW.COLS.map(c => q(val(c, r))).join(',')),
      [CVIEW.COLS.map(c => q(CVIEW.tot[c[0]] === undefined ? '' : val(c, CVIEW.tot))).join(',')]);
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['﻿' + lines.join('\r\n')], { type: 'text/csv' }));
    a.download = `${$('cview').value === 'state' ? 'state' : 'store'}-sale-${$('cf1').value}_${$('ct1').value}-vs-${$('cf2').value}_${$('ct2').value}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }
  $('cstate').onchange = () => { cSave(); if (CROWS.length) cDraw(); };
  $('cview').onchange = () => { cSave(); if (CROWS.length) cDraw(); };
  $('cmpOpen').onclick = cOpen; $('cmpClose').onclick = cClose; $('cmpGo').onclick = cRun; $('cmpCsv').onclick = cCsv;
  $('cmpFreeze').onclick = () => { cFreeze($('cmpFreeze').getAttribute('aria-pressed') !== 'true'); cSave(); };
  document.querySelectorAll('#cmp .pre button').forEach(b => b.onclick = () => { if (b.dataset.p) cPreset(b.dataset.p); else cCompareWith(b.dataset.c); });
  $('cstore').addEventListener('keydown', ev => {
    if (ev.key !== 'Enter') return;
    const v = $('cstore').value.trim().toUpperCase(); if (!v) return;
    const hit = CST.find(x => v.startsWith(x.code) || (x.name || '').toUpperCase() === v);
    if (hit && !CPICK.includes(hit.code)) CPICK.push(hit.code);
    $('cstore').value = ''; cPicked();
  });
  $('cstore').addEventListener('change', () => { const v = $('cstore').value.split(' · ')[0].trim().toUpperCase(); const hit = CST.find(x => x.code === v); if (hit && !CPICK.includes(hit.code)) { CPICK.push(hit.code); $('cstore').value = ''; cPicked(); } });
  $('cpicked').onclick = ev => { const c = ev.target.dataset.c; if (!c) return; CPICK = c === '*' ? [] : CPICK.filter(x => x !== c); cPicked(); };
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && $('cmp').classList.contains('open')) cClose(); });

  let FIRST = false;
  function load(asof) {
    ASOF = asof;
    api('/api/v1/ceo/cockpit' + (asof ? '?as_of=' + asof : '')).then(d => {
      DATA = d; $('asof').value = d.as_of;
      return loadNotes().then(() => { render(); if (!FIRST) { FIRST = true; openFromHash(); } });
    }).catch(e => { $('main').innerHTML = `<div class="warnbar">${esc(e.message)}</div>`; $('sub').textContent = ''; });
  }
  load(null);
})();
