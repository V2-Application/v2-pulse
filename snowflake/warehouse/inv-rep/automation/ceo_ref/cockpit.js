(function () {
  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const num = v => v === null || v === undefined || v === '' || isNaN(+v) ? null : +v;
  const f = (v, d = 1) => { v = num(v); return v === null ? '–' : v.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d }); };
  const FMT = {
    cr: v => num(v) === null ? '–' : '₹' + f(v / 1e7, 2) + ' Cr',
    lakh: v => num(v) === null ? '–' : f(v / 1e5, 2),
    pcsL: v => num(v) === null ? '–' : f(v / 1e5, 2) + ' L pcs',
    pct: v => num(v) === null ? '–' : f(v * 100, 1) + '%',
    int: v => num(v) === null ? '–' : f(v, 0),
    d1: v => num(v) === null ? '–' : f(v, 1),
    rs: v => num(v) === null ? '–' : '₹' + f(v, 0),
    txt: v => esc(v ?? ''),
  };
  const PLABEL = { TD: 'TD', L7D: 'L-7D', MTD: 'MTD', YTD: 'YTD' };
  const dmy = s => s ? new Date(s + 'T00:00:00').toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : '';

  // ---- the cockpit layout: the CEO sheet, row by row --------------------------------------------------------------
  // kind: flow = follows the period buttons; pos = a position on a date (period buttons pick the snapshot date);
  //       fixed = its own cells say the period (OTB, allocation, PO, GRC, floor, funds, expenditure)
  // chip: [cell, label, tone, show] - show: 'n' count of stores etc. with value; 'val' value; 'qty'; 'po' actual vs budget
  const BLOCKS = [
    { name: 'Sale', c: '--t-sale', rows: [
      { row: 'SALE_ST', label: 'Stores', sub: 'Budget vs actual', kind: 'flow', ent: 'STORE', head: 'ach',
        chips: [['LT70', 'Stores below 70% of budget', 'bad', 'n'], ['GT130', 'Stores above 130% of budget', 'good', 'n'],
                ['NOBGT', 'Trading with no budget', 'warn', 'n']] },
      { row: 'SALE_SD', label: 'Categories', sub: 'Division-wise budget vs actual', kind: 'flow', ent: 'SUBDIV', head: 'ach',
        chips: [['@DIV', 'Division-wise budget vs actual', '', 'div'], ['LT70', 'Sub-divisions below 70%', 'bad', 'n'], ['GT130', 'Sub-divisions above 130%', 'good', 'n']] },
      { row: 'SALE_PSF', label: 'PSF', sub: 'Sale ₹ per sq ft per month', kind: 'flow', ent: 'STORE', head: 'psf',
        chips: [['B1', 'Stores below ₹500', 'bad', 'n'], ['B2', 'Stores ₹500 – 800', '', 'n'], ['B3', 'Stores ₹801 – 1,000', '', 'n'],
                ['B4', 'Stores ₹1,000 – 1,300', '', 'n'], ['B5', 'Stores above ₹1,300', 'good', 'n']] },
    ] },
    { name: 'Margin', c: '--t-margin', rows: [
      { row: 'MRG_ST', label: 'Stores', sub: 'GM % vs 30% target', kind: 'flow', ent: 'STORE', head: 'gm',
        chips: [['LT70', 'Below 70% of target (GM < 21%)', 'bad', 'gm'], ['GT130', 'Above 130% of target (GM > 39%)', 'good', 'gm']] },
      { row: 'MRG_SD', label: 'Sub-division', sub: 'GM % vs 30% target', kind: 'flow', ent: 'SUBDIV', head: 'gm',
        chips: [['LT70', 'Below 70% of target (GM < 21%)', 'bad', 'gm'], ['GT130', 'Above 130% of target (GM > 39%)', 'good', 'gm']] },
      { row: 'GPPSF_SD', label: 'GP PSF (sub-divisions)', sub: 'GM ₹ per sq ft per day', kind: 'flow', ent: 'SUBDIV', head: 'gppsf',
        chips: [['LT8', 'Sub-divisions below ₹8', 'bad', 'n'], ['GT15', 'Sub-divisions above ₹15', 'good', 'n']] },
    ] },
    { name: 'Inventory', c: '--t-inv', rows: [
      { row: 'INV_CO', label: 'Company', sub: 'SAP stock, APP + GM', kind: 'pos', head: 'stock',
        chips: [['STORES', 'Stores', '', 'stock'], ['DC', 'RDCs', '', 'stock'], ['HUBS', 'Hubs', '', 'stock'], ['OTHER', 'Other plants', '', 'stock']] },
      { row: 'INV_STSL', label: 'Stores', sub: 'By storage location', kind: 'pos', ent: 'STSTK', head: 'stock',
        chips: [['S0001', '#0001', '', 'stock'], ['CART', 'C-article (in #0001)', 'warn', 'stock'], ['S0617', '#0006 + #0017', 'warn', 'stock']] },
      { row: 'INV_FR', label: 'Stores', sub: 'Fill rate (stock ÷ MBQ)', kind: 'pos', ent: 'STFR', head: 'fr',
        chips: [['GT140', 'Stores above 140% fill rate', 'warn', 'n'], ['LT80', 'Stores below 80% fill rate', 'bad', 'n']] },
      { row: 'INV_RDC', label: 'RDC', sub: 'RDC-1 FRK, RDC-2 KOL, RDC-3 KAR', kind: 'pos', ent: 'RDC',
        chips: [['AGE90', 'Above 90 days', 'bad', 'stock'], ['FRESH', 'Fresh', 'good', 'stock'], ['GRT', 'GRT', 'warn', 'stock']] },
      { row: 'INV_HUB', label: 'Hubs', sub: 'Received, not dispatched', kind: 'pos', ent: 'HUB', head: 'hub',
        chips: [['GT15', 'Over-ageing above 15 days', 'bad', 'hu']] },
      { row: 'INV_ITUP', label: 'In-transit – Up', sub: 'RDC → hub → store', kind: 'pos', ent: 'ITUP',
        chips: [['ALL', 'Value & no. of HUs', '', 'hu'], ['GT3', 'Above 3 days over-ageing', 'bad', 'hu']] },
      { row: 'INV_ITDN', label: 'In-transit – Down', sub: 'Store → hub → RDC', kind: 'pos', ent: 'ITDN',
        chips: [['ALL', 'Value & no. of HUs', '', 'hu'], ['GT3', 'Above 3 days over-ageing', 'bad', 'hu']] },
    ] },
    { name: 'Total Supply Chain', c: '--t-pur', rows: [
      { row: 'OTB', label: 'OTB', sub: 'Open-to-buy pcs (negative = over-bought)', kind: 'fixed', ent: 'OTBDIV',
        chips: [['CUR', 'Division-wise qty, current month', '', 'otb'], ['FUT', 'Division-wise qty, future months', '', 'otb']] },
      { row: 'ALLOC', label: 'Allocation', sub: 'ARS approved, ship qty', kind: 'fixed', ent: 'ALCDIV',
        chips: [['YD', 'Yesterday', '', 'alloc'], ['MTD', 'MTD', '', 'alloc']] },
      { row: 'PO', label: 'PO value', sub: 'Merchandise POs to RDCs', kind: 'fixed', ent: 'PODIV',
        chips: [['TD', 'TD budget vs actual', '', 'po'], ['MTD', 'MTD budget vs actual', '', 'po']] },
      { row: 'GRC', label: 'GRC value', sub: 'Vendor GRC at RDCs', kind: 'fixed', ent: 'GRCDIV',
        chips: [['TD', 'TD GRC', '', 'grc'], ['MTD', 'MTD GRC', '', 'grc']] },
      { row: 'FLOOR_GE', label: 'Floor pending', sub: 'Gate-in done, GRC pending', kind: 'fixed',
        chips: [['CO', 'Company', 'warn', 'ge'], ['DH24', 'RDC-1 FRK', '', 'ge'], ['DW01', 'RDC-2 KOL', '', 'ge'], ['DK04', 'RDC-3 KAR', '', 'ge']] },
      { row: 'FLOOR_PA', label: 'Floor pending', sub: 'GRC done, put-away pending', kind: 'fixed',
        chips: [['CO', 'Company', 'warn', 'pa'], ['DH24', 'RDC-1 FRK', '', 'pa'], ['DW01', 'RDC-2 KOL', '', 'pa'], ['DK04', 'RDC-3 KAR', '', 'pa']] },
    ] },
    { name: 'Funds', c: '--t-fund', rows: [
      { row: '@FUNDS', label: 'Fund outlook', sub: 'Entered by Finance', kind: 'funds' },
      { row: 'FUND_OD', label: 'Creditors overdue', sub: 'Open vendor items past due', kind: 'pos', ent: 'FUNDOD', head: 'od',
        chips: [['TRADING', 'Trading creditors', 'bad', 'od'], ['NON_TRADING', 'Non-trading creditors', 'bad', 'od']] },
    ] },
    { name: 'Expenditure', c: '--t-exp', rows: [
      { row: 'EXP_RENT', label: 'Rent bills', sub: 'Stores in the rent plan with no bill booked', kind: 'fixed', ent: 'EXP',
        chips: [['LM', 'Not submitted, last month', 'bad', 'exp'], ['CUR', 'Not yet booked, this month', 'warn', 'exp']] },
      { row: 'EXP_POW', label: 'Electricity bills', sub: 'Stores in the power plan with no bill booked', kind: 'fixed', ent: 'EXP',
        chips: [['LM', 'Not submitted, last month', 'bad', 'exp'], ['CUR', 'Not yet booked, this month', 'warn', 'exp']] },
    ] },
  ];

  // ---- drill columns per entity ------------------------------------------------------------------------------------
  const ID = [['ent_code', 'Code', 'txt'], ['ent_name', 'Name', 'txt']];
  const ST = [['ent_code', 'Store', 'txt'], ['ent_name', 'Name', 'txt'], ['grp1', 'Zone', 'txt'], ['grp2', 'Region', 'txt']];
  const DCOLS = {
    STORE: [...ST, ['m1', 'Sale ₹ L', 'lakh'], ['m2', 'Budget ₹ L', 'lakh'], ['m3', 'Ach %', 'pct'], ['m5', 'GM %', 'pct'], ['m6', 'PSF / month', 'rs'], ['m7', 'GP PSF / day', 'd1'], ['m8', 'Area sq ft', 'int']],
    SUBDIV: [['ent_code', 'Sub-division', 'txt'], ['grp1', 'Division', 'txt'], ['m1', 'Sale ₹ L', 'lakh'], ['m2', 'Budget ₹ L', 'lakh'], ['m3', 'Ach %', 'pct'], ['m4', 'GM ₹ L', 'lakh'], ['m5', 'GM %', 'pct'], ['m6', 'GP PSF / day', 'd1'], ['m7', 'Floor area sq ft', 'int']],
    DIV: [['ent_code', 'Division', 'txt'], ['m1', 'Sale ₹ L', 'lakh'], ['m2', 'Budget ₹ L', 'lakh'], ['m3', 'Ach %', 'pct'], ['m4', 'GM ₹ L', 'lakh'], ['m5', 'GM %', 'pct']],
    STSTK: [...ST, ['m1', '#0001 ₹ L', 'lakh'], ['m2', 'C-article ₹ L', 'lakh'], ['m3', '#0006+17 ₹ L', 'lakh'], ['m4', '#0001 pcs', 'int'], ['m5', 'C-article pcs', 'int'], ['m6', '#0006+17 pcs', 'int'], ['m7', 'All SLocs ₹ L', 'lakh']],
    STFR: [...ST, ['m1', 'Fill rate', 'pct'], ['m2', 'MBQ pcs', 'int'], ['m3', 'Stock pcs', 'int'], ['m4', 'Short ₹ L', 'lakh'], ['m5', 'Categories < 85%', 'int'], ['m6', 'Categories', 'int']],
    RDC: [...ID, ['m1', '> 90 days ₹ L', 'lakh'], ['m2', '> 90 days pcs', 'int'], ['m4', 'Fresh ₹ L', 'lakh'], ['m3', 'Fresh pcs', 'int'], ['m6', 'GRT ₹ L', 'lakh'], ['m5', 'GRT pcs', 'int'], ['m7', 'All stock ₹ L', 'lakh']],
    HUB: [...ID, ['m1', 'Stock ₹ L', 'lakh'], ['m2', 'HUs', 'int'], ['m3', '> 15 days ₹ L', 'lakh'], ['m4', '> 15 days HUs', 'int'], ['m5', 'Oldest (days)', 'int']],
    ITUP: [['ent_name', 'Lane', 'txt'], ['m1', 'HUs', 'int'], ['m2', 'Value ₹ L', 'lakh'], ['m3', 'HUs > 3 days', 'int'], ['m4', 'Value > 3 days ₹ L', 'lakh'], ['m5', 'Oldest (days)', 'int']],
    OTBDIV: [['ent_code', 'Division', 'txt'], ['m1', 'Current month pcs', 'int'], ['m3', 'Current over-bought pcs', 'int'], ['m5', 'Current budget pcs', 'int'], ['m2', 'Future months pcs', 'int'], ['m4', 'Future over-bought pcs', 'int'], ['m6', 'Future budget pcs', 'int']],
    ALCDIV: [['ent_code', 'Division', 'txt'], ['m1', 'Yesterday pcs', 'int'], ['m2', 'MTD pcs', 'int'], ['m3', 'Yesterday hold pcs', 'int'], ['m4', 'MTD hold pcs', 'int']],
    PODIV: [['ent_code', 'Division', 'txt'], ['m1', 'TD PO ₹ L', 'lakh'], ['m2', 'TD budget ₹ L', 'lakh'], ['m3', 'MTD PO ₹ L', 'lakh'], ['m4', 'MTD budget ₹ L', 'lakh'], ['m5', 'Month budget ₹ L', 'lakh']],
    GRCDIV: [['ent_code', 'Division', 'txt'], ['m1', 'TD GRC ₹ L', 'lakh'], ['m2', 'TD pcs', 'int'], ['m5', 'TD POs', 'int'], ['m3', 'MTD GRC ₹ L', 'lakh'], ['m4', 'MTD pcs', 'int'], ['m6', 'MTD POs', 'int']],
    FUNDOD: [['ent_name', 'Creditors', 'txt'], ['m1', 'Outstanding ₹ L', 'lakh'], ['m2', 'Overdue ₹ L', 'lakh'], ['m3', 'Overdue items', 'int'], ['m4', 'Avg days overdue', 'int'], ['m5', '1–30 d ₹ L', 'lakh'], ['m6', '31–60 d ₹ L', 'lakh'], ['m7', '61–90 d ₹ L', 'lakh'], ['m8', '> 90 d ₹ L', 'lakh']],
    EXP: [...ST, ['m1', 'Rent plan this month ₹ L', 'lakh'], ['m2', 'Rent plan last month ₹ L', 'lakh'], ['m3', 'Power plan this month ₹ L', 'lakh'], ['m4', 'Power plan last month ₹ L', 'lakh']],
  };
  DCOLS.ITDN = DCOLS.ITUP;

  let P = 'MTD', G = 'ALL', DATA = null, ASOF = null;
  // rows built per store status; every other row is company level and ignores the status buttons
  const STORE_ROWS = new Set(['SALE_ST', 'SALE_SD', 'SALE_DIV', 'SALE_PSF', 'MRG_ST', 'MRG_SD', 'GPPSF_SD', 'INV_STSL', 'INV_FR', 'EXP_RENT', 'EXP_POW']);
  const GLABEL = { ALL: 'All stores', OLD: 'Old stores', NEW: 'New stores', UPC: 'UPC stores' };
  try { P = localStorage.getItem('ceoCockpitPeriod') || 'MTD'; G = localStorage.getItem('ceoCockpitGroup') || 'ALL'; } catch (e) { /* storage off */ }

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

  function headline(r, per) {
    const a = cellOf(r.row, 'ALL', per);
    if (!a) return '<div class="hl"><div class="v na">–</div></div>';
    switch (r.head) {
      case 'ach': return `<div class="hl"><div class="v num">${FMT.pct(a.pct)}</div><div class="s num">Sale ${FMT.cr(a.val)} vs budget ${FMT.cr(a.bgt)} · ${f(a.n, 0)} ${r.ent === 'STORE' ? 'stores' : 'sub-divisions'}</div></div>`;
      case 'psf': return `<div class="hl"><div class="v num">${FMT.rs(a.pct)}</div><div class="s num">Company sale per sq ft per month · ${f(a.n, 0)} stores</div></div>`;
      case 'gm': return `<div class="hl"><div class="v num">${FMT.pct(a.pct)}</div><div class="s num">GM ${FMT.cr(a.val)} · ${f(a.pct / 0.3 * 100, 0)}% of the 30% target</div></div>`;
      case 'gppsf': return `<div class="hl"><div class="v num">₹${f(a.pct, 1)}</div><div class="s num">Company GM per sq ft per day</div></div>`;
      case 'stock': return `<div class="hl"><div class="v num">${FMT.cr(a.val)}</div><div class="s num">${FMT.pcsL(a.qty)} · ${f(a.n, 0)} plants</div></div>`;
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
      case 'stock': return [FMT.cr(c.val), `${FMT.pcsL(c.qty)}${c.n !== null ? ' · ' + f(c.n, 0) + (c.n === 1 ? ' plant' : ' plants') : ''}`];
      case 'hu': return [f(c.n, 0) + ' HUs', FMT.cr(c.val)];
      case 'otb': return [FMT.pcsL(c.qty), `${f(c.n, 0)} divisions over-bought`];
      case 'alloc': return [FMT.pcsL(c.qty), `${f(c.n, 0)} ARS session${c.n === 1 ? '' : 's'}`];
      case 'po': return [FMT.cr(c.val), `budget ${FMT.cr(c.bgt)} · ${FMT.pct(c.pct)}`];
      case 'grc': return [FMT.cr(c.val), `${FMT.pcsL(c.qty)} · ${f(c.n, 0)} POs`];
      case 'ge': return c.n ? [f(c.n, 0) + ' gate entries', `${FMT.cr(c.val)} · oldest ${f(c.pct, 0)} d`] : ['–', 'no gate entry pending'];
      case 'pa': return c.n ? [f(c.n, 0) + ' crates', `${FMT.pcsL(c.qty)} · ${FMT.cr(c.val)} · oldest ${f(c.pct, 0)} d`] : ['–', 'no put-away data'];
      case 'od': return [FMT.cr(c.val), `${f(c.n, 0)} items · avg ${f(c.pct, 0)} days late`];
      case 'exp': return [f(c.n, 0) + ' stores', `plan ${FMT.cr(c.bgt)}`];
      default: return [f(c.n, 0), ''];
    }
  }

  function renderRow(r, blk) {
    if (r.kind === 'funds') return fundsRow(r);
    const per = r.kind === 'fixed' ? 'TD' : P;
    const posNote = r.kind === 'pos' ? (P === 'TD' ? `as on ${dmy(DATA.as_of)}` : `as on ${dmy(DATA.position_dates[P])}`) : r.kind === 'fixed' ? 'as on ' + dmy(DATA.as_of) : '';
    const chips = (r.chips || []).map(([cell, label, tone, show]) => {
      if (cell === '@DIV') {
        const n = (DATA.cells || []).filter(c => c.row === 'SALE_DIV' && c.period === per && c.cell === 'LT70' && (c.grp || 'ALL') === G).reduce((s, c) => s + (c.n || 0), 0);
        return `<button class="chip" data-ent="DIV" data-per="${per}" data-grp="${G}" data-title="Division-wise budget vs actual · ${PLABEL[per]} · ${GLABEL[G]}"><div class="l">${esc(label)}</div><div class="v">Open</div><div class="s">${n ? n + ' below 70%' : 'all divisions'}</div></button>`;
      }
      const c = cellOf(r.row, cell, per);
      const [v, s] = chipBody(show, c);
      const flag = ['ALL', 'S0001', 'CART', 'S0617', 'AGE90', 'FRESH', 'GRT', 'CUR', 'FUT', 'YD', 'MTD', 'TD', 'TRADING', 'NON_TRADING', 'GT3'].includes(cell) && r.row !== 'EXP_RENT' && r.row !== 'EXP_POW' ? '' : `${r.row}:${cell}`;
      const can = r.ent && c && !(show === 'n' && !c.n);
      const sort = { S0001: 'm1', CART: 'm2', S0617: 'm3', AGE90: 'm1', FRESH: 'm4', GRT: 'm6', GT3: 'm4', ALL: 'm2', TRADING: 'm2', NON_TRADING: 'm2' }[cell] || '';
      const dper = r.kind === 'pos' && P !== 'TD' ? DATA.position_dates[P] : '';
      const tone2 = !c || num(c.n) === 0 && show === 'n' ? 'na' : tone;
      return `<button class="chip ${tone2}" ${can ? '' : 'disabled'} data-ent="${r.ent || ''}" data-per="${r.kind === 'flow' ? per : 'TD'}" data-flag="${flag}" data-sort="${sort}" data-asof="${dper}" data-grp="${gOf(r.row)}"
        data-title="${esc(blk.name + ' · ' + r.label + ' · ' + label + (r.kind === 'flow' ? ' · ' + PLABEL[per] : '') + (gOf(r.row) !== 'ALL' ? ' · ' + GLABEL[G] : ''))}">
        <div class="l">${esc(label)}</div><div class="v num">${v}</div><div class="s num">${s}</div></button>`;
    }).join('');
    return `<div class="row${G !== 'ALL' && !STORE_ROWS.has(r.row) ? ' co' : ''}"><div class="pl"><b>${esc(r.label)}</b><small>${esc(r.sub || '')}</small>${posNote ? `<br><small>${posNote}</small>` : ''}</div>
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
    return `<div class="row"><div class="pl"><b>${esc(r.label)}</b><small>${esc(r.sub)}</small></div><div class="hl"><div class="s">Surplus or shortfall of funds, ₹ crore</div>
      ${DATA.can_edit_funds ? '<button class="btn" id="fedit" style="margin-top:6px">Enter outlook</button>' : ''}</div>
      <div class="chips">${one('month', 'Month outlook')}${one('week', 'Current-week outlook')}</div></div>`;
  }

  function render() {
    document.querySelectorAll('#per button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.p === P)));
    document.querySelectorAll('#grp button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.g === G)));
    const failed = (DATA.runs || []).filter(x => (x.STATUS || x.status) !== 'OK');
    $('sub').textContent = `Data as on ${dmy(DATA.as_of)} · built ${DATA.built_at ? new Date(DATA.built_at.replace(' ', 'T')).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : '–'} · FY from ${dmy(DATA.fy_start)}`;
    let h = failed.length ? `<div class="warnbar">Not refreshed today: ${failed.map(x => esc(x.SECTION || x.section)).join(', ')}. Those rows show the last good figures or a dash.</div>` : '';
    h += BLOCKS.map(b => `<section class="blk" style="--c:var(${b.c})"><div class="bh"><span class="dot"></span><h2>${b.name}</h2></div>${b.rows.map(r => renderRow(r, b)).join('')}</section>`).join('');
    h += definitions();
    $('main').innerHTML = h;
    const fe = $('fedit'); if (fe) fe.onclick = openFunds;
  }

  function definitions() {
    return `<details class="defs"><summary>How each figure is worked out</summary><ul>
      <li><b>Periods.</b> TD = the as-on day; L-7D = the 7 days to it; MTD; YTD from 1 April. Stock-type rows (inventory, creditors) show the position on the as-on day, 7 days before, at the month opening and at the year opening.</li>
      <li><b>Store status</b> — Old / New / UPC as set in the MIS store master. The status buttons apply to the sale, margin, store stock, fill-rate and bill rows; RDC, hub, in-transit, OTB, PO, GRC, floor and funds rows are company level.</li>
      <li><b>Sale vs budget</b> — store sale against the store-day budget of the MIS store-day table; stores missing from that annual budget (opened since) take their team plan for the month, spread evenly over its days. Achievement counts only sale on days that carry a budget; stores trading with no budget at all are shown separately. Categories split each store's budget by its month category plan (from November, the team plan) and run to the category mart's last loaded day. Stores with no sale in the period are left out.</li>
      <li><b>PSF</b> — sale ÷ store area ÷ days × 30 (₹ per sq ft per month). <b>GP PSF</b> — GM ÷ the sub-division's floor area (planners' gondola model) ÷ days (₹ per sq ft per day). <b>GM %</b> — GM ÷ sale, net of returns for categories; the margin target is 30%, flagged below 70% of it (GM under 21%) and above 130% of it (GM over 39%).</li>
      <li><b>Inventory</b> — SAP stock (APP + GM). C-article = articles on the C-article clearance list. Fill rate = stock ÷ MBQ per store over categories with an MBQ. RDC above 90 days = stock whose last goods receipt is over 90 days old; Fresh / GRT = WM bin classes at RDC-1 and RDC-2 (RDC-3 has no WM data in Snowflake). Hubs = HUs received at the hub and not yet sent on. In-transit = live HUs on the road, ageing from PGI.</li>
      <li><b>OTB</b> — adjusted OTB of the PR/PO plan, pcs. <b>Allocation</b> — ship qty of the approved ARS sessions. <b>PO value</b> — merchandise POs to the RDCs raised in the period (deleted lines out); budget = OTB plan × last-12-month PO rate, pro-rated (an estimate). <b>GRC value</b> — vendor goods receipts on those POs.</li>
      <li><b>Floor pending</b> — gate entry done but GRC pending (invoice value per gate entry), and GRC done but crates not yet put away (valued at the RDC's article rate).</li>
      <li><b>Creditors overdue</b> — open vendor items past their payment-term date. <b>Fund outlook</b> — entered by Finance here.</li>
      <li><b>Rent / electricity bills</b> — stores in the ABP rent / power plan for the month with no bill booked in SAP against the store's profit centre for that month. "This month" fills up as bills arrive.</li>
    </ul></details>`;
  }

  // ---- drill ---------------------------------------------------------------------------------------------------------
  let DROWS = [], DCOL = [], DTITLE = '';
  function openDrill(btn) {
    const ent = btn.dataset.ent; if (!ent) return;
    DTITLE = btn.dataset.title; DCOL = DCOLS[ent] || ID;
    $('dtitle').textContent = DTITLE; $('dsub').textContent = 'Loading…'; $('dbody').innerHTML = '';
    document.getElementById('dr').classList.add('open'); document.body.style.overflow = 'hidden';
    const q = new URLSearchParams({ ent, period: btn.dataset.per || 'TD', as_of: btn.dataset.asof || DATA.as_of, grp: btn.dataset.grp || 'ALL' });
    if (btn.dataset.flag) q.set('flag', btn.dataset.flag);
    api('/api/v1/ceo/cockpit/drill?' + q).then(d => {
      DROWS = d.rows || [];
      const s = btn.dataset.sort; if (s) DROWS.sort((a, b) => (num(b[s]) ?? -1e18) - (num(a[s]) ?? -1e18));
      $('dsub').textContent = `${DROWS.length} row${DROWS.length === 1 ? '' : 's'} · as on ${dmy(d.as_of)}`;
      drawTable();
    }).catch(e => { $('dsub').textContent = ''; $('dbody').innerHTML = `<p class="note" style="padding:16px">${esc(e.message)}</p>`; });
  }
  function drawTable() {
    const isN = t => t !== 'txt';
    $('dbody').innerHTML = `<table><thead><tr>${DCOL.map((c, i) => `<th class="${isN(c[2]) ? 'n' : ''}" data-i="${i}">${esc(c[1])}</th>`).join('')}</tr></thead>
      <tbody>${DROWS.map(r => `<tr>${DCOL.map(c => `<td class="${isN(c[2]) ? 'n num' : ''}">${FMT[c[2]](r[c[0]])}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
    $('dbody').querySelectorAll('th').forEach(th => th.onclick = () => {
      const [k, , t] = DCOL[+th.dataset.i]; const dir = th.dataset.dir === 'a' ? -1 : 1;
      DROWS.sort((a, b) => t === 'txt' ? dir * String(a[k] ?? '').localeCompare(String(b[k] ?? '')) : dir * ((num(a[k]) ?? -1e18) - (num(b[k]) ?? -1e18)));
      drawTable(); const nth = $('dbody').querySelectorAll('th')[+th.dataset.i]; nth.dataset.dir = dir === 1 ? 'a' : 'd';
    });
  }
  function closeDrill() { document.getElementById('dr').classList.remove('open'); document.body.style.overflow = ''; }
  function csv() {
    const q = v => '"' + String(v ?? '').replace(/"/g, '""') + '"';
    const lines = [DCOL.map(c => q(c[1])).join(',')].concat(DROWS.map(r => DCOL.map(c => q(c[2] === 'txt' ? r[c[0]] : c[2] === 'lakh' ? (num(r[c[0]]) === null ? '' : (r[c[0]] / 1e5).toFixed(2)) : r[c[0]])).join(',')));
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + lines.join('\r\n')], { type: 'text/csv' }));
    a.download = (DTITLE || 'ceo-cockpit').replace(/[^\w.-]+/g, '_') + '.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }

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
  $('main').addEventListener('click', ev => { const b = ev.target.closest('.chip'); if (b && !b.disabled) openDrill(b); });
  $('scrim').onclick = closeDrill; $('dclose').onclick = closeDrill; $('dcsv').onclick = csv;
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape') closeDrill(); });
  $('asof').onchange = () => load($('asof').value || null);

  function load(asof) {
    ASOF = asof;
    api('/api/v1/ceo/cockpit' + (asof ? '?as_of=' + asof : '')).then(d => {
      DATA = d; $('asof').value = d.as_of; render();
    }).catch(e => { $('main').innerHTML = `<div class="warnbar">${esc(e.message)}</div>`; $('sub').textContent = ''; });
  }
  load(null);
})();
