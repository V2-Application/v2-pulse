/* CMD Deck (/cmd/deck): the CMD's sheet ("CMD Deck.xlsx") as a page. Sidebar = folder tree of the 17 particulars and their items;
   main = the particular's cards (the sheet's columns) and the drill-down list behind the selected item.
   Data: GET /api/v1/cmd/deck (headlines, build log, 10 Commandments) and /api/v1/cmd/deck/drill (lists). */
(() => {
  'use strict';
  const API = '/api/v1/cmd';
  const $ = s => document.querySelector(s);
  let DATA = null, IDX = new Map(), DAY = null;
  let UNIT = localStorage.getItem('cmd.unit') === 'L' ? 'L' : 'CR';
  let PER = localStorage.getItem('cmd.per') || 'MTD';
  let SEL = { p: 'OVERVIEW', item: null };
  let DR = null;                                   // drill state
  const CACHE = new Map();
  const OPEN = new Set(JSON.parse(localStorage.getItem('cmd.open') || '["STOCK"]'));

  // ---- formatting ------------------------------------------------------------------------------------------------------
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const num = v => (v === null || v === undefined || v === '' || !isFinite(Number(v))) ? null : Number(v);
  const nf = (v, d = 0) => (v === null || v === undefined || !isFinite(v)) ? '—' : Number(v).toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d });
  const money = v => { v = num(v); return v === null ? '—' : (UNIT === 'CR' ? '₹' + nf(v / 1e7, 2) + ' Cr' : '₹' + nf(v / 1e5, 2) + ' L'); };
  const mcol = v => { v = num(v); return v === null ? '—' : nf(UNIT === 'CR' ? v / 1e7 : v / 1e5, 2); };
  const rs = (v, d = 0) => { v = num(v); return v === null ? '—' : '₹' + nf(v, d); };
  const int = v => nf(num(v), 0);
  const pct = (v, d = 1) => (v === null || v === undefined || !isFinite(v)) ? '—' : nf(v * 100, d) + '%';
  const ratio = (a, b) => { a = num(a); b = num(b); return a === null || !b ? null : a / b; };
  const gr = (a, b) => { const r = ratio(a, b); return r === null ? null : r - 1; };
  const NA = (why) => `<span class="na" title="${esc(why)}">n/a</span>`;
  const dmy = s => { if (!s) return '—'; const d = new Date(String(s).slice(0, 10) + 'T00:00:00'); return isNaN(d) ? esc(s) : d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }).replace(/ /g, '-'); };
  const tone = v => v === null || v === undefined || !isFinite(v) ? '' : v < 0 ? 'bad' : 'good';
  const unitLbl = () => UNIT === 'CR' ? '₹ Cr' : '₹ L';

  const R = (sec, kpi, p = 'TD') => IDX.get(`${sec}|${kpi}|${p}`) || {};
  const days = p => {                                // days in a sales period, for per-day PSF
    if (!DATA) return 1;
    const d = new Date(DATA.as_of + 'T00:00:00');
    if (p === 'TD') return 1;
    if (p === 'MTD') return d.getDate();
    const fy = new Date(d.getMonth() >= 3 ? d.getFullYear() : d.getFullYear() - 1, 3, 1);
    return Math.round((d - fy) / 864e5) + 1;
  };

  // drill column: [label, get (key or fn), fmt]
  const c = (label, get, fmt = 'txt') => ({ label, key: typeof get === 'string' ? get : null, get: typeof get === 'function' ? get : (r => r[get]), fmt });
  const CODE = c('Code', 'code'), NAME = c('Name', 'name'), ZONE = c('Zone', 'parent');
  const STORE = [c('Store', 'code'), NAME, ZONE];
  const fmtCell = (v, fmt) => {
    switch (fmt) {
      case 'money': return mcol(v);
      case 'int': case 'd0': return int(v);
      case 'pct': return pct(num(v));
      case 'gr': return pct(num(v));
      case 'rs': return rs(v);
      case 'rs1': return rs(v, 1);
      case 'd1': return nf(num(v), 1);
      case 'p0': return num(v) === null ? '—' : nf(num(v), 0) + '%';
      case 'yn': return v ? 'Yes' : 'No';
      default: return esc(v ?? '—');
    }
  };
  const isNum = fmt => fmt !== 'txt' && fmt !== 'yn';
  const colHead = col => esc(col.label) + (col.fmt === 'money' ? ` (${unitLbl()})` : '');

  // ---- the sheet: particulars, items, cards and drills ---------------------------------------------------------------------
  const S = (sec, kpi, p) => ({ sec, kpi, p });
  const P = [
    { id: 'STOCK', no: '1', name: 'Stock', items: [
      { k: 'CO', label: 'Company', ...S('STOCK', 'CO'), cells: r => [['Value', money(r.v1)], ['PSF', rs(r.v2)]],
        sub: r => `${int(r.v3)} pcs · PSF on ${int(r.v4)} sq ft of store area`,
        drill: { LOC: ['By location type', [c('Location', 'name'), c('Value', 'v1', 'money'), c('Pcs', 'v3', 'int'), c('Plants', 'v4', 'int')]] } },
      { k: 'RDC', label: 'RDC', ...S('STOCK', 'RDC'), cells: r => [['Value', money(r.v1)], ['PSF', NA('RDC floor area is not in the system')]],
        sub: r => `${int(r.v3)} pcs · ${pct(num(r.v5))} of company stock`,
        drill: { RDC: ['By RDC', [CODE, NAME, c('Stock', 'v1', 'money'), c('Pcs', 'v3', 'int'), c('> 90 days', 'v5', 'money'), c('> 90 days pcs', 'v6', 'int'),
          c('Fresh', 'v7', 'money'), c('Store returns (GRT)', 'v8', 'money')]] } },
      { k: 'RDC90', label: 'Ageing > 90 days in RDC', ...S('STOCK', 'RDC90'), cells: r => [['Value', money(r.v1)], ['PSF', NA('RDC floor area is not in the system')]],
        sub: r => `${int(r.v3)} pcs · ${pct(num(r.v5))} of RDC stock`, tone: r => num(r.v1) > 0 ? 'bad' : '',
        drill: { RDC: ['By RDC', [CODE, NAME, c('> 90 days', 'v1', 'money'), c('> 90 days pcs', 'v3', 'int'), c('All RDC stock', 'v5', 'money'),
          c('Share', r => ratio(r.v1, r.v5), 'pct')]] } },
      { k: 'ST0001', label: 'Stores · #0001', ...S('STOCK', 'ST0001'), cells: r => [['Value', money(r.v1)], ['PSF', rs(r.v2)]],
        sub: r => `${int(r.v3)} pcs · ${int(r.v4)} stores · ${pct(num(r.v5))} of store stock`,
        drill: { STORE: ['By store', [...STORE, c('#0001', 'v1', 'money'), c('Floor PSF', 'v2', 'rs'), c('Area sq ft', 'v4', 'int'),
          c('All store stock', 'v5', 'money'), c('Stock PSF', 'v6', 'rs')]] } },
      { k: 'V01', label: 'V01 ageing > 1 day', ...S('STOCK', 'V01'), cells: r => [['Value', money(r.v1)], ['PSF', rs(r.v2, 1)]],
        sub: r => `${int(r.v3)} pcs · ${int(r.v4)} stores · oldest ${int(r.v6)} days`, tone: r => num(r.v1) > 0 ? 'bad' : '',
        drill: { STORE: ['By store', [...STORE, c('V01 > 1 day', 'v1', 'money'), c('> 1 day pcs', 'v3', 'int'), c('All V01 pcs', 'v5', 'int'),
          c('Oldest (days)', 'v6', 'd0')]] } },
      { k: 'S0005', label: '#0005 ageing > 3 days', ...S('STOCK', 'S0005'), cells: r => [['Value', money(r.v1)], ['Qty', int(r.v3)]],
        sub: r => `${int(r.v4)} stores · all unopened HUs ${money(r.v5)}`, tone: r => num(r.v1) > 0 ? 'bad' : '',
        drill: { STORE: ['By store', [...STORE, c('> 3 days', 'v1', 'money'), c('> 3 days pcs', 'v3', 'int'), c('HUs > 3 days', 'v4', 'int'),
          c('All unopened HUs', 'v5', 'money'), c('Oldest (days)', 'v6', 'd0')]] } },
    ] },
    { id: 'FUND', no: '2', name: 'Fund closing', items: (() => {
      const BANK = { BANK: ['By bank account', [c('Bank', 'code'), c('Account', 'name'), c('IFSC', 'parent'), c('Book balance', 'v1', 'money'),
        c('Cash credit used', 'v2', 'money'), c('WCDL', 'v3', 'money'), c('Days since last entry', 'v4', 'd0')]] };
      return [
        { k: 'BANK', label: 'Bank book balance', ...S('FUND', 'BANK'), cells: r => [['Value', money(r.v1)]], sub: r => `${int(r.v3)} accounts`, drill: BANK },
        { k: 'WC', label: 'Working capital used', ...S('FUND', 'WC'), cells: r => [['Value', money(r.v1)]], sub: r => `${int(r.v3)} accounts`, drill: BANK },
        { k: 'NET', label: 'Net fund position', ...S('FUND', 'NET'), cells: r => [['Value', money(r.v1)]], sub: () => 'Book balance less working capital used',
          tone: r => num(r.v1) < 0 ? 'bad' : 'good', drill: BANK },
        { k: 'AVAIL', label: 'Unused limit', ...S('FUND', 'AVAIL'), cells: r => [['Value', money(r.v1)]], sub: r => `${int(r.v3)} accounts`, drill: BANK },
        { k: 'OD', label: 'Creditors overdue', ...S('FUND', 'OD'), cells: r => [['Overdue', money(r.v1)], ['Outstanding', money(r.v2)]],
          sub: r => `${int(r.v3)} overdue items`, tone: r => num(r.v1) > 0 ? 'bad' : '',
          drill: { CREDITOR: ['By segment', [c('Creditors', 'name'), c('Outstanding', 'v1', 'money'), c('Overdue', 'v2', 'money'), c('Items', 'v3', 'int'),
            c('Avg days', 'v4', 'd0'), c('1–30 d', 'v5', 'money'), c('31–60 d', 'v6', 'money'), c('61–90 d', 'v7', 'money'), c('> 90 d', 'v8', 'money')]] } },
        { k: 'CASH', label: 'Store cash not deposited', ...S('FUND', 'CASH'), cells: r => [['Value', money(r.v1)]], sub: r => `${int(r.v3)} stores`,
          drill: { STORE: ['By store', [...STORE, c('Not deposited', 'v1', 'money'), c('Collected, 7 days', 'v2', 'money'), c('Days held', 'v3', 'd1'),
            c('Days since deposit', 'v4', 'd0')]] } },
      ];
    })() },
    { id: 'EMP', no: '3', name: 'Employee short-excess', items: (() => {
      const cols = n => [c('Code', 'code'), c(n, 'name'), c('Budget', 'v5', 'int'), c('Actual', 'v6', 'int'), c('Short', 'v1', 'int'), c('Short · mgmt', 'v3', 'int'),
        c('Excess', 'v2', 'int'), c('Excess · mgmt', 'v4', 'int')];
      const it = (k, label) => ({ k, label, ...S('EMP', k), n: 2,
        cells: r => [['Short · total', int(r.v1)], ['Short · mgmt', int(r.v3)], ['Excess · total', int(r.v2)], ['Excess · mgmt', int(r.v4)]],
        sub: r => `Budget ${int(r.v5)} seats · actual ${int(r.v6)}`, tone: r => num(r.v1) > 0 ? 'warn' : '',
        drill: { LOC: [k === 'CO' ? 'By location type' : 'By location', cols('Location')], DEPT: ['By department', cols('Department')] } });
      return [it('CO', 'Company'), it('STORE', 'Store'), it('RDC', 'RDC'), it('HUB', 'Hub')];
    })() },
    { id: 'SALES_ST', no: '4', name: 'Sales · stores', per: true, items: (() => {
      const D = { STORE: ['By store', [...STORE, c('Type', 'txt'), c('Sale', 'v1', 'money'), c('LYSP', 'v3', 'money'), c('Growth', r => gr(r.v1, r.v3), 'gr'),
        c('GM %', r => ratio(r.v5, r.v1), 'pct'), c('LY GM %', r => ratio(r.v7, r.v3), 'pct'), c('Budget', 'v10', 'money'), c('Ach %', r => ratio(r.v1, r.v10), 'pct'),
        c('PSF / day', r => ratio(r.v1, num(r.v9) * days(PER)), 'rs')], true] };
      return [
        { k: 'SALE', label: 'Sale', ...S('SALES_ST', 'SALE'), cells: r => [['Co level', money(r.v1)], ['SSG', money(r.v2)]],
          sub: r => `LYSP ${money(r.v3)} · ${esc(r.txt || '')}`, drill: D },
        { k: 'GRTH', label: 'Growth %', ...S('SALES_ST', 'SALE'), cells: r => [['Co level', pct(gr(r.v1, r.v3)), tone(gr(r.v1, r.v3))], ['SSG', pct(gr(r.v2, r.v4)), tone(gr(r.v2, r.v4))]],
          sub: () => 'Against LYSP (MIS dates); SSG = old stores', drill: D },
        { k: 'MARGIN', label: 'Margin', ...S('SALES_ST', 'SALE'), cells: r => [['Co level', pct(ratio(r.v5, r.v1))], ['SSG', pct(ratio(r.v6, r.v2))]],
          sub: r => `GM ${money(r.v5)} · LY ${pct(ratio(r.v7, r.v3))}`, drill: D },
      ];
    })() },
    { id: 'SALES_CAT', no: '5', name: 'Sales · category', per: true, items: (() => {
      const cols = (first) => [first, c('Sale', 'v1', 'money'), c('LY sale', 'v3', 'money'), c('Growth', r => gr(r.v1, r.v3), 'gr'), c('SSG', r => gr(r.v2, r.v4), 'gr'),
        c('GM %', r => ratio(r.v5, r.v1), 'pct'), c('SS GM %', r => ratio(r.v6, r.v2), 'pct'), c('GM', 'v5', 'money'),
        c('PSF sale / day', r => ratio(r.v1, num(r.v7) * num(r.v10)), 'rs1'), c('LY PSF / day', r => ratio(r.v3, num(r.v7) * num(r.v10)), 'rs1'),
        c('Stock', 'v8', 'money'), c('Stock PSF', r => ratio(r.v8, r.v7), 'rs'), c('Floor sq ft', 'v7', 'int')];
      const D = { DIV: ['By division', cols(c('Division', 'code')), false, { grp: 'SUBDIV', label: 'Sub-divisions of' }],
                  SUBDIV: ['By sub-division', [c('Sub-division', 'code'), c('Division', 'parent'), ...cols(null).slice(1)]] };
      const psfS = (r, ly) => rs(ratio(ly ? r.v3 : r.v1, num(r.v7) * num(r.v10)), 1);
      return [
        { k: 'SALE', label: 'Sale', ...S('SALES_CAT', 'CAT'), cells: r => [['Co level', money(r.v1)], ['SSG', money(r.v2)]], sub: r => `LY ${money(r.v3)}`, drill: D },
        { k: 'PSFS', label: 'PSF sale (per day)', ...S('SALES_CAT', 'CAT'), cells: r => [['Current', psfS(r, false)], ['LY same day', psfS(r, true)]],
          sub: r => `On ${int(r.v7)} sq ft of category floor space · LY date ${dmy(r.txt)}`, drill: D },
        { k: 'PSFK', label: 'PSF stock', ...S('SALES_CAT', 'CAT'), cells: r => [['Current', rs(ratio(r.v8, r.v7))],
          ['LY same day', num(r.v9) === null ? NA('Store stock history in Snowflake starts 22-Aug-2026') : rs(ratio(r.v9, r.v7))]],
          sub: r => `Store stock ${money(r.v8)}`, drill: D },
        { k: 'GRTH', label: 'Growth %', ...S('SALES_CAT', 'CAT'), cells: r => [['Co level', pct(gr(r.v1, r.v3)), tone(gr(r.v1, r.v3))], ['SSG', pct(gr(r.v2, r.v4)), tone(gr(r.v2, r.v4))]],
          sub: () => 'Against LY on the MIS LYSP dates', drill: D },
        { k: 'MARGIN', label: 'Margin %', ...S('SALES_CAT', 'CAT'), cells: r => [['Co level', pct(ratio(r.v5, r.v1))], ['SSG', pct(ratio(r.v6, r.v2))]], sub: () => 'GM % of sale', drill: D },
        { k: 'MARGINV', label: 'Margin value', ...S('SALES_CAT', 'CAT'), cells: r => [['Co level', money(r.v5)], ['SSG', money(r.v6)]], sub: () => 'Gross margin ₹', drill: D },
      ];
    })() },
    { id: 'CASH_SH', no: '6', name: 'Cashier short', items: (() => {
      const D = { STORE: ['By store', [...STORE, c('Short', 'v1', 'money'), c('> 30 days', 'v2', 'money'), c('Entries', 'v3', 'int'), c('Cashiers', 'v5', 'int'),
                    c('This month', 'v8', 'money'), c('On the day', 'v7', 'money')], true],
                  CASHIER: ['By cashier (top 1,000)', [c('Cashier', 'code'), NAME, c('Store', 'parent'), c('Short', 'v1', 'money'), c('> 30 days', 'v2', 'money'),
                    c('Entries', 'v3', 'int'), c('This month', 'v8', 'money'), c('On the day', 'v7', 'money')]] };
      return [
        { k: 'TTL', label: 'Total value', ...S('CASH_SH', 'SHORT'), cells: r => [['Short', money(r.v1)]],
          sub: r => `${int(r.v3)} short entries · ${int(r.v4)} stores · since ${dmy(r.txt)}`, tone: r => num(r.v1) > 0 ? 'bad' : '', drill: D },
        { k: 'AGE', label: 'Ageing > 30 days', ...S('CASH_SH', 'SHORT'), cells: r => [['Short', money(r.v2)]], sub: r => `${pct(ratio(r.v2, r.v1))} of the total`, drill: D },
        { k: 'TOP', label: 'Highest store', ...S('CASH_SH', 'SHORT'), cells: r => [[esc(r.code || '—') + ' ' + esc(r.name || ''), money(r.v6)]],
          sub: r => `${pct(ratio(r.v6, r.v1))} of all short`, drill: D },
      ];
    })() },
    { id: 'EXP', no: '7', name: 'Expenditure', fixedP: 'MTD', items: (() => {
      const D = { HEAD: ['By expense head', [c('Head', 'name'), c('MTD actual', 'v1', 'money'), c('PSF', 'v2', 'rs1'), c('Last month, same days', 'v3', 'money'),
        c('vs last month', r => gr(r.v1, r.v3), 'gr'), c('MTD budget (proxy)', 'v4', 'money'), c('Month budget (proxy)', 'v5', 'money')]] };
      return [
        { k: 'VAL', label: 'Total exp value (MTD)', ...S('EXP', 'TOTAL', 'MTD'), cells: r => [['Value', money(r.v1)]],
          sub: r => `Last month same days ${money(r.v3)} · budget ${money(r.v4)}`, drill: D },
        { k: 'PSF', label: 'Total exp PSF (MTD)', ...S('EXP', 'TOTAL', 'MTD'), cells: r => [['PSF', rs(r.v2, 1)]], sub: r => `On ${int(r.v6)} sq ft of trading stores`, drill: D },
      ];
    })() },
    { id: 'PROJECT', no: '8', name: 'Project', items: (() => {
      const D = { DEPT: ['Dept. wise', [c('Department', 'code'), c('Active', 'v1', 'int'), c('Over-ageing', 'v2', 'int'), c('IT', 'v3', 'int'), c('Non-IT', 'v4', 'int'),
                  c('No end date', 'v5', 'int'), c('On hold', 'v6', 'int')], false, { grp: 'ITEM', label: 'Projects of' }],
                  ITEM: ['Projects', [c('Project', 'name'), c('Department', 'parent'), c('Status · owner · due', 'txt'), c('Days past due', 'v1', 'int'),
                  c('Progress', 'v2', 'p0'), c('Over-ageing', r => num(r.v3) === 1, 'yn')]] };
      return [
        { k: 'TOT', label: 'Total project', ...S('PROJECT', 'ALL'), cells: r => [['Active', int(r.v1)]], sub: r => `IT ${int(r.v3)} · non-IT ${int(r.v4)} · on hold ${int(r.v6)}`, drill: D },
        { k: 'OVER', label: 'Over ageing project', ...S('PROJECT', 'ALL'), cells: r => [['Over-ageing', int(r.v2)]], sub: r => `End date passed · ${int(r.v5)} have no end date`,
          tone: r => num(r.v2) > 0 ? 'bad' : '', drill: D },
      ];
    })() },
    { id: 'TASK', no: '9', name: 'Task tracker', items: (() => {
      const cols = (first, second) => [first, ...(second ? [second] : []), c('Open', 'v1', 'int'), c('Over-ageing', 'v2', 'int'), c('Pending', 'v3', 'int'),
        c('WIP', 'v4', 'int'), c('Hold / reopen', 'v5', 'int'), c('Avg age (days)', 'v6', 'd1')];
      const D = { DEPT: ['Dept. wise', cols(c('Department', 'code')), false, { grp: 'EMP', label: 'Over-ageing tasks of' }],
                  EMP: ['By employee', cols(c('E-code', 'code'), NAME)] };
      return [
        { k: 'TOT', label: 'Total task tracker', ...S('TASK', 'ALL'), cells: r => [['Open', int(r.v1)]], sub: r => `Pending ${int(r.v3)} · WIP ${int(r.v4)} · hold ${int(r.v5)}`, drill: D },
        { k: 'OVER', label: 'Over ageing task tracker', ...S('TASK', 'ALL'), cells: r => [['Over-ageing', int(r.v2)]], sub: r => `Average age ${nf(num(r.v6), 0)} days`,
          tone: r => num(r.v2) > 0 ? 'bad' : '', drill: D },
      ];
    })() },
    { id: 'PUR', no: '10', name: 'Purchase', items: [
      { k: 'OTB', label: 'POs vs OTB', ...S('PUR', 'OTB'), cells: r => [['OTB this month (pcs)', int(r.v1), num(r.v1) < 0 ? 'bad' : ''], ['Budget (pcs)', int(r.v2)]],
        sub: r => `Future months ${int(r.v3)} of ${int(r.v4)} pcs · negative = over-bought`,
        drill: { DIV: ['By division', [c('Division', 'code'), c('This month OTB pcs', 'v1', 'int'), c('Budget pcs', 'v2', 'int'), c('Over-bought pcs', 'v5', 'int'),
          c('Future OTB pcs', 'v3', 'int'), c('Future budget pcs', 'v4', 'int'), c('Future over-bought pcs', 'v6', 'int')]] } },
      { k: 'BADPO', label: 'Bad POs', ...S('PUR', 'BADPO'), cells: r => [['Value', money(r.v1)], ['POs', int(r.v3)]], sub: r => `${int(r.v2)} pcs · ex-factory date passed`,
        tone: r => num(r.v1) > 0 ? 'bad' : '',
        drill: { DIV: ['By division', [c('Division', 'code'), c('Group', 'parent'), c('Ex-factory passed', 'v1', 'money'), c('POs', 'v3', 'int'), c('All pending', 'v5', 'money')]] } },
      { k: 'DCSHORT', label: 'DC short', ...S('PUR', 'DCSHORT'), cells: r => [['Value', money(r.v1)], ['Pcs', int(r.v2)]], sub: r => `Below norm · DC stock ${money(r.v3)}` },
      { k: 'DCEX', label: 'DC excess', ...S('PUR', 'DCEX'), cells: r => [['Value', money(r.v1)], ['Pcs', int(r.v2)]], sub: r => `Above norm · DC stock ${money(r.v3)}`, tone: () => 'warn' },
      { k: 'POPEND', label: 'PO pending', ...S('PUR', 'POPEND'), cells: r => [['Value', money(r.v1)], ['POs', int(r.v3)]], sub: r => `${int(r.v2)} pcs · not released ${money(r.v4)}`,
        drill: { DIV: ['By division', [c('Division', 'code'), c('Group', 'parent'), c('Pending', 'v1', 'money'), c('Pcs', 'v2', 'int'), c('POs', 'v3', 'int'),
          c('Not released', 'v4', 'money'), c('Ex-factory passed', 'v5', 'money')]] } },
      { k: 'GRC', label: 'TD / MTD div wise GRC', ...S('PUR', 'GRC'), perDrill: true,
        cells: () => [['TD', money(R('PUR', 'GRC', 'TD').v1)], ['MTD', money(R('PUR', 'GRC', 'MTD').v1)]],
        sub: () => `YTD ${money(R('PUR', 'GRC', 'YTD').v1)} · vendor GRC at RDCs`,
        drill: { DIV: ['By division', [c('Division', 'code'), c('GRC', 'v1', 'money'), c('Pcs', 'v2', 'int'), c('POs', 'v3', 'int')]] } },
    ] },
    ...['ISSUE_ST', 'ISSUE_VDR'].map((sec, i) => {
      const vdr = sec === 'ISSUE_VDR';
      const cols = n => [c(n, 'code'), c('Open', 'v1', 'int'), c('Over-ageing', 'v2', 'int'), c('Pending', 'v3', 'int'), c('In progress', 'v4', 'int'), c('Avg age (days)', 'v5', 'd1')];
      const D = { DEPT: ['Dept. wise', cols('Department')], CAT: ['By category', cols('Category · group')],
        [vdr ? 'VENDOR' : 'STORE']: [vdr ? 'By vendor' : 'By store', cols(vdr ? 'Vendor' : 'Store')] };
      const who = vdr ? 'Vendor' : 'Store';
      return { id: sec, no: String(11 + i), name: `Issue tracker (${vdr ? 'VDR' : 'store'})`, items: [
        { k: 'TOT', label: `Total issue tracker (${who})`, ...S(sec, 'ALL'), cells: r => [['Open', int(r.v1)]], sub: r => `Pending ${int(r.v3)} · in progress ${int(r.v4)}`, drill: D },
        { k: 'OVER', label: `Over ageing issue tracker (${who})`, ...S(sec, 'ALL'), cells: r => [['Open > 7 days', int(r.v2)]], sub: r => `Average age ${nf(num(r.v5), 0)} days`,
          tone: r => num(r.v2) > 0 ? 'bad' : '', drill: D },
      ] };
    }),
    ...[['HO', 'HO'], ['STORE', 'Store'], ['RDC', 'RDC'], ['HUB', 'Hub']].map(([k, nm], i) => {
      const cols = n => [c(n, 'code'), c('Employees', 'v4', 'int'), c('Present', 'v1', 'int'), c('Filled', 'v2', 'int'), c('Fill %', r => ratio(r.v2, r.v1), 'pct'),
        c('Filled < 6 h', 'v3', 'int'), c('Not filled', 'v6', 'int'), c('On leave', 'v5', 'int'), c('Avg hours', r => ratio(r.v7, r.v2), 'd1')];
      const D = { DEPT: ['By department', cols('Department')], LOC: ['By location', cols('Location')] };
      return { id: 'YN_' + k, sec: 'YN', no: String(13 + i), name: `Yes / No · ${nm}`, items: [
        { k: 'ATT', label: `${nm} ttl attendance`, ...S('YN', k), cells: r => [['Present', int(r.v1)]], sub: r => `${int(r.v4)} employees · ${int(r.v5)} on leave · ${dmy(r.txt)}`, drill: D },
        { k: 'FILL', label: 'Filled count', ...S('YN', k), cells: r => [['Filled', int(r.v2)], ['Fill %', pct(ratio(r.v2, r.v1))]],
          sub: r => `${int(r.v6)} present and not filled`, tone: r => (ratio(r.v2, r.v1) ?? 0) < 0.8 ? 'bad' : 'good', drill: D },
        { k: 'LT6', label: 'Filled hours < 6', ...S('YN', k), cells: r => [['Employees', int(r.v3)]], sub: r => `${pct(ratio(r.v3, r.v2))} of those who filled`,
          tone: r => num(r.v3) > 0 ? 'warn' : '', drill: D },
      ] };
    }),
    { id: 'CMDT', no: '17', name: '10 Commandments', local: true, items: [
      { k: 'COMP', label: '10 Commandments comp', cells: () => { const d = cmdt(); return [['Complete', `${d.complete} / ${d.n}`]]; },
        sub: () => 'Departments whose commandments folder holds reports', drill: 'local' },
      { k: 'SC', label: 'Score card comp', cells: () => { const d = cmdt(); return [['With score card', `${d.scorecard} / ${d.n}`]]; },
        sub: () => 'Departments with a score card in their library', drill: 'local' },
      { k: 'START', label: 'Start / not start', cells: () => { const d = cmdt(); return [['Started', int(d.started)], ['Not started', int(d.n - d.started), d.n - d.started ? 'bad' : '']]; },
        sub: () => 'Departments with a "10 Commandments" folder in V2Pulse', drill: 'local' },
    ] },
  ];
  const PBY = new Map(P.map(p => [p.id, p]));
  const secOf = p => p.sec || p.id;

  function cmdt() {
    const ds = (DATA && DATA.commandments && DATA.commandments.depts) || [];
    return { n: ds.length, started: ds.filter(d => d.started).length, complete: ds.filter(d => d.complete).length, scorecard: ds.filter(d => d.scorecard).length, ds };
  }
  const itemRow = (p, it) => R(it.sec, it.kpi, it.p || (p.per ? PER : 'TD'));

  // ---- sidebar ------------------------------------------------------------------------------------------------------------
  function runStatus(p) {
    if (!DATA || p.local) return '';
    const s = secOf(p), runs = DATA.runs || [];
    const r = runs.find(x => x.sec === s || (x.sec === 'ISSUE' && s.startsWith('ISSUE')));
    if (!r) return '';
    return r.status === 'OK' ? 'ok' : 'bad';
  }
  function renderTree() {
    const t = $('#tree');
    const cur = (id, k) => SEL.p === id && (k === undefined ? !SEL.item : SEL.item === k);
    let h = `<li><button class="node" role="treeitem" data-p="OVERVIEW" ${SEL.p === 'OVERVIEW' ? 'aria-current="true"' : ''}>
      <span class="chev"></span><span class="ico">▦</span><span class="lbl">Overview · the sheet</span></button></li>`;
    for (const p of P) {
      const op = OPEN.has(p.id);
      h += `<li><button class="node" role="treeitem" aria-expanded="${op}" data-p="${p.id}" ${cur(p.id) ? 'aria-current="true"' : ''}>
        <span class="chev">▶</span><span class="no">${esc(p.no)}</span><span class="ico">${op ? '📂' : '📁'}</span><span class="lbl">${esc(p.name)}</span>
        <span class="dot ${runStatus(p)}" title="${runStatus(p) === 'bad' ? 'Build failed for this day' : ''}"></span></button>`;
      if (op) {
        h += '<ul role="group">' + p.items.map(it => `<li><button class="node leaf" role="treeitem" data-p="${p.id}" data-i="${it.k}" ${cur(p.id, it.k) ? 'aria-current="true"' : ''}>
          <span class="ico">▪</span><span class="lbl">${esc(it.label)}</span></button></li>`).join('') + '</ul>';
      }
      h += '</li>';
    }
    t.innerHTML = h;
  }
  $('#tree').addEventListener('click', e => {
    const b = e.target.closest('.node'); if (!b) return;
    const p = b.dataset.p, i = b.dataset.i;
    const save = () => localStorage.setItem('cmd.open', JSON.stringify([...OPEN]));
    // a folder: the arrow only opens / closes it; the name opens the particular, or closes it when it is already open and shown
    if (p !== 'OVERVIEW' && !i) {
      const onArrow = !!e.target.closest('.chev');
      if (OPEN.has(p) && (onArrow || SEL.p === p)) { OPEN.delete(p); save(); renderTree(); return; }
      OPEN.add(p); save();
      if (onArrow) { renderTree(); return; }
    }
    go(p, i || null);
    $('#side').classList.remove('open');
  });
  $('#menu').addEventListener('click', () => $('#side').classList.toggle('open'));

  // ---- navigation -----------------------------------------------------------------------------------------------------------
  function go(p, item, push = true) {
    SEL = { p, item };
    if (p !== 'OVERVIEW' && !OPEN.has(p)) { OPEN.add(p); localStorage.setItem('cmd.open', JSON.stringify([...OPEN])); }
    DR = null;
    if (push) history.replaceState(null, '', '#' + p + (item ? '/' + item : ''));
    renderTree();
    render();
    if (p !== 'OVERVIEW') {
      const pp = PBY.get(p);
      const it = pp && (pp.items.find(x => x.k === item) || pp.items.find(x => x.drill));
      if (it && it.drill) openDrill(pp, it);
    }
    window.scrollTo({ top: 0 });
  }

  // ---- main view --------------------------------------------------------------------------------------------------------------
  function card(p, it) {
    const r = p.local ? {} : itemRow(p, it);
    const cells = it.cells(r);
    const t = it.tone ? it.tone(r) : '';
    const n = it.n || Math.min(cells.length, 2);
    return `<button class="card ${t}" data-i="${it.k}" aria-pressed="${SEL.item === it.k}">
      <div class="t">${esc(it.label)}</div>
      <div class="cells" style="--n:${n}">${cells.map(([l, v, cls]) => `<div><div class="cl">${esc(l)}</div><div class="cv ${cls || ''}">${v}</div></div>`).join('')}</div>
      <div class="s">${it.sub ? it.sub(r) : ''}</div></button>`;
  }
  function render() {
    const v = $('#view');
    if (!DATA) return;
    if (SEL.p === 'OVERVIEW') { $('#title').textContent = 'CMD Deck'; v.innerHTML = overview(); return; }
    const p = PBY.get(SEL.p);
    $('#title').textContent = `${p.no}. ${p.name}`;
    const perCtl = p.per || p.items.some(i => i.perDrill) ? `<div class="seg" role="group" aria-label="Period" id="per">${['TD', 'MTD', 'YTD'].map(x =>
      `<button data-per="${x}" aria-pressed="${PER === x}">${x}</button>`).join('')}</div>` : (p.fixedP ? `<span class="pill">${p.fixedP}</span>` : '');
    v.innerHTML = `<section class="sec"><div class="sech"><span class="pill">Sr. ${esc(p.no)}</span><h2>${esc(p.name)}</h2><span class="grow"></span>${perCtl}</div>
      <div class="cards">${p.items.map(it => card(p, it)).join('')}</div>${note(p)}</section><div id="drill"></div>`;
    v.querySelectorAll('.card').forEach(b => b.addEventListener('click', () => {
      SEL.item = b.dataset.i; history.replaceState(null, '', '#' + p.id + '/' + SEL.item);
      v.querySelectorAll('.card').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
      renderTree();
      const it = p.items.find(x => x.k === SEL.item);
      if (it.drill) openDrill(p, it); else { DR = null; $('#drill').innerHTML = ''; }
    }));
    const pc = v.querySelector('#per');
    if (pc) pc.addEventListener('click', e => {
      const b = e.target.closest('button'); if (!b) return;
      PER = b.dataset.per; localStorage.setItem('cmd.per', PER);
      const keep = DR && { grp: DR.grp, stack: DR.stack };
      render();
      const it = p.items.find(x => x.k === SEL.item) || p.items.find(x => x.drill);
      if (it && it.drill) openDrill(p, it, keep);
    });
  }
  function note(p) {
    const N = {
      STOCK: 'Stock as of the day (store, RDC and hub plants, CEO Cockpit basis). PSF = value per sq ft of store area. V01 = received at the store, not put away; #0005 = HUs not opened.',
      FUND: 'Bank balances, working-capital use and creditors from SAP via the CEO Cockpit.',
      EMP: 'From the HR seat master: short = vacant budget seats, excess = people over budget. Management = store ST-MGMT seats and managerial designations (head, manager, SM, ASM …).',
      SALES_ST: 'MIS-matched sale (Retail Head Dashboard basis). SSG = old stores (MIS same-store rule); growth is against LYSP on MIS dates.',
      SALES_CAT: 'Category sale from the hero sale mart; LY on the MIS LYSP dates. PSF uses the category floor space (space plan). LY stock: not available before Aug-2026.',
      CASH_SH: 'Till-level cashier gap (MIS cashier recon): sum of short tills, all days since the data starts.',
      EXP: 'Provisional: MTD expense heads from the CEO Command Centre snapshot (not signed off by Finance).',
      PROJECT: 'Karma projects (active tab). Over ageing = end date passed.', TASK: 'Karma open tasks. Over ageing = Karma status "Overaging".',
      PUR: 'OTB, POs and GRC from the CEO Cockpit; DC short / excess = DC stock against its norm (CEO Command Centre). Bad POs = pending POs past the ex-factory date.',
      ISSUE_ST: 'Karma issues not completed, raised by stores / departments. Over ageing = open more than 7 days.',
      ISSUE_VDR: 'Karma issues about vendors / products (B&M support, vendor or product issue). Over ageing = open more than 7 days.',
      YN: 'Karma Yes / No for the report day: present = attendance, filled = Yes / No filled, < 6 h = filled with under 6 hours.',
      CMDT: 'From the V2Pulse report library: each department\'s "10 Commandments" folders and the reports filed under them.',
    };
    return `<p class="note" style="margin:10px 2px 0">${esc(N[secOf(p)] || '')}</p>`;
  }
  function overview() {
    const rows = P.map(p => {
      const kv = p.items.map(it => {
        const r = p.local ? {} : itemRow(p, it);
        const cs = it.cells(r);
        return cs.map(([l, v]) => `<span class="kv"><span class="l">${esc(it.label)}${cs.length > 1 ? ' · ' + esc(l) : ''}</span><span class="v">${v}</span></span>`).join('');
      }).join('');
      return `<tr data-p="${p.id}"><td class="sr">${esc(p.no)}</td><td class="pn">${esc(p.name)}${p.per ? ` <span class="note">(${PER})</span>` : ''}</td><td>${kv}</td></tr>`;
    }).join('');
    setTimeout(() => document.querySelectorAll('.sheet tbody tr').forEach(tr => tr.addEventListener('click', () => go(tr.dataset.p, null))));
    return `<section class="sec"><div class="sech"><h2>The sheet</h2><span class="note">Click a particular to open it; sales figures show ${PER}.</span><span class="grow"></span>
      <div class="seg" role="group" aria-label="Period" id="per">${['TD', 'MTD', 'YTD'].map(x => `<button data-per="${x}" aria-pressed="${PER === x}">${x}</button>`).join('')}</div></div>
      <div class="sheet"><table><thead><tr><th>Sr. No</th><th>Particulars</th><th>Figures</th></tr></thead><tbody>${rows}</tbody></table></div></section>`;
  }
  document.addEventListener('click', e => {
    const b = e.target.closest('#per button');
    if (b && SEL.p === 'OVERVIEW') { PER = b.dataset.per; localStorage.setItem('cmd.per', PER); render(); }
  });

  // ---- drill ----------------------------------------------------------------------------------------------------------------
  function openDrill(p, it, keep) {
    const grps = it.drill === 'local' ? ['LOCAL'] : Object.keys(it.drill);
    const top = grps.filter(g => !Object.values(it.drill === 'local' ? {} : it.drill).some(d => d[3] && d[3].grp === g));
    DR = { p, it, grp: keep && grps.includes(keep.grp) ? keep.grp : top[0], stack: keep ? keep.stack.filter(s => grps.includes(s.grp)) : [], sort: null, q: '', zone: false, top };
    if (DR.stack.length && DR.stack[DR.stack.length - 1].grp !== DR.grp) DR.stack = [];
    loadDrill();
  }
  async function loadDrill() {
    const box = $('#drill'); if (!box || !DR) return;
    const { p, it } = DR;
    if (it.drill === 'local') { DR.rows = cmdt().ds; DR.cols = CMDT_COLS; return drawDrill(); }
    const def = it.drill[DR.grp];
    DR.cols = def[1];
    const parent = DR.stack.length ? DR.stack[DR.stack.length - 1].parent : null;
    const per = it.p || (p.per || it.perDrill ? PER : 'TD');
    const q = new URLSearchParams({ sec: it.sec, kpi: it.kpi, p: per, grp: DR.grp, as_of: DAY });
    if (parent) q.set('parent', parent);
    const url = `${API}/deck/drill?${q}`;
    box.innerHTML = `<div class="drill"><div class="loading">Loading the list…</div></div>`;
    try {
      let j = CACHE.get(url);
      if (!j) { const r = await fetch(url, { credentials: 'same-origin' }); if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText); j = await r.json(); CACHE.set(url, j); }
      if (DR && DR.it === it) { DR.rows = j.data.rows; DR.truncated = j.data.truncated; drawDrill(); }
    } catch (e) { box.innerHTML = `<div class="drill"><div class="empty">Could not load the list: ${esc(e.message)}</div></div>`; }
  }
  const CMDT_COLS = [c('Department', 'name'), c('Commandment folders', 'folders', 'int'), c('Reports filed', 'reports', 'int'), c('Score cards', 'scorecards', 'int'),
    c('Started', 'started', 'yn'), c('Complete', 'complete', 'yn')];

  function zoneRows(rows, cols) {      // group store rows by zone (PARENT): sum the raw V columns, the derived columns follow
    const m = new Map();
    for (const r of rows) {
      const z = r.parent || '—';
      let a = m.get(z);
      if (!a) { a = { code: z, name: '', parent: z, txt: '', n: 0 }; for (let i = 1; i <= 10; i++) a['v' + i] = null; m.set(z, a); }
      a.n++; a.name = a.n + ' stores';
      for (let i = 1; i <= 10; i++) { const v = num(r['v' + i]); if (v !== null) a['v' + i] = (a['v' + i] || 0) + v; }
    }
    return [...m.values()];
  }
  function drawDrill() {
    const box = $('#drill'); if (!box || !DR) return;
    const { it } = DR;
    const local = it.drill === 'local';
    const def = local ? ['Departments', CMDT_COLS] : it.drill[DR.grp];
    const canZone = !local && def[2] === true;
    let cols = DR.cols;
    let rows = DR.rows || [];
    if (DR.zone && canZone) { rows = zoneRows(rows, cols); cols = [c('Zone', 'code'), c('Stores', 'name'), ...cols.filter(x => !['Store', 'Name', 'Zone', 'Type'].includes(x.label))]; }
    const q = DR.q.trim().toLowerCase();
    if (q) rows = rows.filter(r => cols.some(col => String(col.get(r) ?? '').toLowerCase().includes(q)));
    if (DR.sort) {
      const col = cols[DR.sort.i];
      if (col) {
        const dir = DR.sort.dir;
        rows = [...rows].sort((a, b) => {
          const x = col.get(a), y = col.get(b);
          if (isNum(col.fmt)) return ((num(x) ?? -Infinity) - (num(y) ?? -Infinity)) * dir;
          return String(x ?? '').localeCompare(String(y ?? '')) * dir;
        });
      }
    }
    const next = !local && def[3];
    const sumable = col => ['money', 'int'].includes(col.fmt) && !!col.key && /^v\d+$/.test(col.key);
    const totals = cols.map((col, i) => {
      if (i === 0) return 'Total';
      if (!sumable(col)) return '';
      let s = 0, any = false; for (const r of rows) { const v = num(col.get(r)); if (v !== null) { s += v; any = true; } }
      return any ? fmtCell(s, col.fmt) : '';
    });
    const grpBtns = local ? '' : `<div class="seg" role="group" aria-label="List by">${DR.top.map(g =>
      `<button data-g="${g}" aria-pressed="${DR.grp === g || (DR.stack[0] && DR.stack[0].from === g)}">${esc(it.drill[g][0])}</button>`).join('')}</div>`;
    const path = DR.stack.length ? `<span class="path"><button data-back="1">${esc(it.drill[DR.stack[0].from][0])}</button>›<b>${esc(DR.stack[DR.stack.length - 1].label)}</b></span>` : '';
    const per = it.p || (DR.p.per || it.perDrill ? PER : '');
    box.innerHTML = `<div class="drill"><div class="dh"><h3>${esc(it.label)}${per ? ` · ${per}` : ''}</h3>${path}<span class="grow"></span>
      ${canZone ? `<label class="note"><input type="checkbox" id="dz" ${DR.zone ? 'checked' : ''}> By zone</label>` : ''}
      ${grpBtns}<input class="in" id="dq" type="search" placeholder="Search" value="${esc(DR.q)}" aria-label="Search the list">
      <button class="btn" id="dcsv">CSV</button><span class="note">${nf(rows.length)} rows${DR.truncated ? ' (first 5,000)' : ''}</span></div>
      <div class="tw">${rows.length ? `<table class="dt"><thead><tr>${cols.map((col, i) => `<th data-i="${i}" class="${isNum(col.fmt) ? 'r' : ''}"
        ${DR.sort && DR.sort.i === i ? `aria-sort="${DR.sort.dir > 0 ? 'ascending' : 'descending'}"` : ''}>${colHead(col)}</th>`).join('')}</tr></thead>
        <tbody>${rows.map((r, ri) => `<tr data-r="${ri}" class="${next && !DR.zone ? 'go' : ''}">${cols.map(col => {
          const v = col.get(r); const t = col.fmt === 'gr' ? tone(num(v)) : '';
          return `<td class="${isNum(col.fmt) ? 'r' : ''} ${t}">${fmtCell(v, col.fmt)}</td>`; }).join('')}</tr>`).join('')}</tbody>
        <tfoot><tr>${totals.map((t, i) => `<td class="${i && isNum(cols[i].fmt) ? 'r' : ''}">${t}</td>`).join('')}</tr></tfoot></table>`
        : '<div class="empty">Nothing in this list.</div>'}</div></div>`;
    DR.view = rows; DR.viewCols = cols;
    box.querySelectorAll('th').forEach(th => th.addEventListener('click', () => {
      const i = +th.dataset.i; DR.sort = DR.sort && DR.sort.i === i ? { i, dir: -DR.sort.dir } : { i, dir: isNum(cols[i].fmt) ? -1 : 1 }; drawDrill();
    }));
    const dq = box.querySelector('#dq');
    dq.addEventListener('input', () => { DR.q = dq.value; const pos = dq.selectionStart; drawDrill(); const n = $('#dq'); n.focus(); n.setSelectionRange(pos, pos); });
    const dz = box.querySelector('#dz'); if (dz) dz.addEventListener('change', () => { DR.zone = dz.checked; DR.sort = null; drawDrill(); });
    box.querySelectorAll('[data-g]').forEach(b => b.addEventListener('click', () => { DR.grp = b.dataset.g; DR.stack = []; DR.sort = null; DR.q = ''; DR.zone = false; loadDrill(); }));
    const back = box.querySelector('[data-back]');
    if (back) back.addEventListener('click', () => { const s = DR.stack[0]; DR.grp = s.from; DR.stack = []; DR.sort = null; DR.q = ''; loadDrill(); });
    if (next && !DR.zone) box.querySelectorAll('tbody tr').forEach(tr => tr.addEventListener('click', () => {
      const r = rows[+tr.dataset.r];
      DR.stack = [{ from: DR.grp, grp: next.grp, parent: r.code, label: `${next.label} ${r.code}` }];
      DR.grp = next.grp; DR.sort = null; DR.q = ''; loadDrill();
    }));
    box.querySelector('#dcsv').addEventListener('click', () => csv(rows, cols, `${it.label}${per ? ' ' + per : ''}`));
  }
  function csv(rows, cols, name) {
    const raw = (col, r) => { const v = col.get(r); if (col.fmt === 'yn') return v ? 'Yes' : 'No'; return v ?? ''; };
    const q = s => /[",\n]/.test(String(s)) ? `"${String(s).replace(/"/g, '""')}"` : String(s);
    const lines = [cols.map(col => q(col.label + (col.fmt === 'money' ? ' (₹)' : col.fmt === 'pct' || col.fmt === 'gr' ? ' (ratio)' : ''))).join(',')]
      .concat(rows.map(r => cols.map(col => q(raw(col, r))).join(',')));
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + lines.join('\n')], { type: 'text/csv' }));
    a.download = `CMD Deck - ${name} - ${DATA.as_of}.csv`.replace(/[\\/:*?"<>|]/g, ' ');
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  // ---- load -----------------------------------------------------------------------------------------------------------------
  function header() {
    $('#asof').innerHTML = `Data as of <b>${dmy(DATA.as_of)}</b>${DATA.built_at ? ` · built ${esc(String(DATA.built_at).replace('T', ' ').slice(0, 16))} IST` : ''} · values in ${unitLbl()}`;
    const bad = (DATA.runs || []).filter(r => r.status !== 'OK');
    $('#warn').innerHTML = bad.length ? `<div class="warnbar">Not built for this day: ${bad.map(r => esc(r.sec)).join(', ')}. Those figures are blank.</div>` : '';
    $('#day').innerHTML = (DATA.days || []).map(d => `<option value="${d}" ${d === DATA.as_of ? 'selected' : ''}>${dmy(d)}</option>`).join('');
    $('#foot').innerHTML = `Built daily from Snowflake (PULSE.CMD_DECK_FACT, same sources as the CEO Cockpit, Retail Head Dashboard, Karma and the HR seat master).
      <details><summary>Build log</summary>${(DATA.runs || []).map(r => `${esc(r.sec)}: ${esc(r.status)}${r.error ? ' — ' + esc(r.error) : ''}`).join('<br>') || 'none'}</details>`;
  }
  async function load(day) {
    $('#view').innerHTML = '<div class="loading">Loading the deck…</div>';
    try {
      const r = await fetch(`${API}/deck${day ? '?as_of=' + day : ''}`, { credentials: 'same-origin' });
      if (r.status === 401) { location.href = '/login?next=' + encodeURIComponent(location.pathname + location.hash); return; }
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
      DATA = (await r.json()).data;
    } catch (e) { $('#view').innerHTML = `<div class="empty">Could not load the CMD deck: ${esc(e.message)}</div>`; $('#asof').textContent = ''; return; }
    DAY = DATA.as_of; IDX = new Map();
    for (const x of DATA.rows) IDX.set(`${x.sec}|${x.kpi}|${x.p}`, x);
    CACHE.clear();
    header();
    const [p, i] = decodeURIComponent(location.hash.slice(1)).split('/');
    if (p && (p === 'OVERVIEW' || PBY.has(p))) go(p, i || null, false); else go('OVERVIEW', null, false);
  }
  $('#day').addEventListener('change', e => load(e.target.value));
  $('#unit').addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    UNIT = b.dataset.u; localStorage.setItem('cmd.unit', UNIT);
    $('#unit').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
    if (!DATA) return;
    header();
    const keep = DR && { grp: DR.grp, stack: DR.stack, sort: DR.sort, q: DR.q, zone: DR.zone, rows: DR.rows, cols: DR.cols, it: DR.it, p: DR.p, top: DR.top, truncated: DR.truncated };
    render();
    if (keep) { DR = keep; drawDrill(); }
  });
  $('#unit').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x.dataset.u === UNIT)));
  window.addEventListener('storage', e => { if (e.key === 'pulse.theme') { const t = e.newValue; if (t === 'light' || t === 'dark') document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme; } });
  load(null);
})();
