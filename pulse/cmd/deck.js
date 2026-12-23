/* CMD Deck (/cmd/deck): the CMD's sheet ("CMD Deck.xlsx") as a page. Sidebar = folder tree of the 17 particulars and their items;
   main = the particular's cards (the sheet's columns) and the drill-down list behind the selected item.
   Data: GET /api/v1/cmd/deck (headlines, build log, 10 Commandments) and /api/v1/cmd/deck/drill (lists). The two sales particulars
   read /api/v1/cmd/sales instead: any period against LYSP or the user's own compare dates (see "live sales"). */
(() => {
  'use strict';
  const API = '/api/v1/cmd';
  const $ = s => document.querySelector(s);
  let DATA = null, IDX = new Map(), DAY = null;
  let UNIT = localStorage.getItem('cmd.unit') === 'L' ? 'L' : 'CR';
  let PER = localStorage.getItem('cmd.per') || 'MTD';
  let SEL = { p: 'OVERVIEW', item: null };
  // sales pages: cus = own period dates (else PER); cmp LYSP | CUS; scale = compare figures brought to the period's number of days
  const LV = { cus: false, from: '', to: '', cmp: 'LYSP', cfrom: '', cto: '', scale: true };
  try { Object.assign(LV, JSON.parse(sessionStorage.getItem('cmd.live') || '{}')); } catch (e) { /* keep the defaults */ }
  const cmpName = () => LV.cmp === 'CUS' && SEL.p.startsWith('SALES') ? 'Compare' : 'LYSP';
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
      case 'pp': { const x = num(v); return x === null ? '—' : (x > 0 ? '+' : '') + nf(x * 100, 1) + ' pp'; }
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
    { id: 'SALES_ST', no: '4', name: 'Sales · stores', per: true, live: 'ST', items: (() => {
      const g4 = (a, b, aa, ba) => gr(ratio(a, aa), ratio(b, ba));      // growth of a value per sq ft
      const sale = { ...S('SALES_ST', 'SALE'), list: 'SALE' }, gp = { ...S('SALES_ST', 'GP'), list: 'GP' };
      return [
        { k: 'SALE', label: 'Sale', ...sale, cells: r => [['Co level', money(r.v1)], ['SSG', money(r.v2)]], sub: r => `${cmpName()} ${money(r.v3)} · ${esc(r.txt || '')}` },
        { k: 'GRTH', label: 'Growth %', ...sale, cells: r => [['Co level', pct(gr(r.v1, r.v3)), tone(gr(r.v1, r.v3))], ['SSG', pct(gr(r.v2, r.v4)), tone(gr(r.v2, r.v4))]],
          sub: () => `Against ${cmpName()}; SSG = old stores` },
        { k: 'MARGIN', label: 'Margin', ...sale, cells: r => [['Co level', pct(ratio(r.v5, r.v1))], ['SSG', pct(ratio(r.v6, r.v2))]],
          sub: r => `GM ${money(r.v5)} · ${cmpName()} ${pct(ratio(r.v7, r.v3))}` },
        { k: 'GP', label: 'GP value and %', ...gp, cells: r => [['GP value', money(r.v1)], ['GP %', pct(ratio(r.v1, r.v7))]], sub: r => `${cmpName()} ${money(r.v3)} · ${pct(ratio(r.v3, r.v8))}` },
        { k: 'GPSF', label: 'GP per sq ft', ...gp, cells: r => [['This period', rs(ratio(r.v1, r.v5), 1)], [cmpName(), rs(ratio(r.v3, r.v6), 1)]],
          sub: r => `Store area ${int(r.v5)} sq ft · ${cmpName()} ${int(r.v6)} sq ft` },
        { k: 'GPG', label: 'GP growth / de-growth', ...gp, n: 2,
          cells: r => [['Per sq ft · Co', g4(r.v1, r.v3, r.v5, r.v6)], ['Per sq ft · SSG', g4(r.v2, r.v4, r.v9, r.v10)], ['Value · Co', gr(r.v1, r.v3)], ['Value · SSG', gr(r.v2, r.v4)]]
            .map(([l, v]) => [l, pct(v), tone(v)]),
          sub: () => `Against ${cmpName()}; SSG = old stores`, tone: r => tone(g4(r.v1, r.v3, r.v5, r.v6)) },
      ];
    })() },
    { id: 'SALES_CAT', no: '5', name: 'Sales · category', per: true, live: 'CAT', items: (() => {
      const L = { ...S('SALES_CAT', 'CAT'), list: 'CAT' };
      const psfS = (r, ly) => rs(ratio(ly ? r.v3 : r.v1, num(r.v7) * num(r.v10)), 1);
      return [
        { k: 'SALE', label: 'Sale', ...L, cells: r => [['Co level', money(r.v1)], ['SSG', money(r.v2)]], sub: r => `${cmpName()} ${money(r.v3)}` },
        { k: 'PSFS', label: 'PSF sale (per day)', ...L, cells: r => [['Current', psfS(r, false)], [cmpName(), psfS(r, true)]], sub: r => `On ${int(r.v7)} sq ft of category floor space` },
        { k: 'PSFK', label: 'PSF stock', ...L, cells: r => [['Current', rs(ratio(r.v8, r.v7))],
          ['LY same day', num(r.v9) === null ? NA('Store stock history in Snowflake starts 22-Aug-2026') : rs(ratio(r.v9, r.v7))]], sub: r => `Store stock ${money(r.v8)}` },
        { k: 'GRTH', label: 'Growth %', ...L, cells: r => [['Co level', pct(gr(r.v1, r.v3)), tone(gr(r.v1, r.v3))], ['SSG', pct(gr(r.v2, r.v4)), tone(gr(r.v2, r.v4))]], sub: () => `Against ${cmpName()}` },
        { k: 'MARGIN', label: 'Margin %', ...L, cells: r => [['Co level', pct(ratio(r.v5, r.v1))], ['SSG', pct(ratio(r.v6, r.v2))]], sub: () => 'GM % of sale' },
        { k: 'MARGINV', label: 'Margin value', ...L, cells: r => [['Co level', money(r.v5)], ['SSG', money(r.v6)]], sub: () => 'Gross margin ₹' },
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
  const itemRow = (p, it) => {
    if (p.live && SEL.p === p.id) {      // the sales pages: live totals; until they arrive, the built figures when they mean the same
      if (liveData(p)) return liveTotals(p)[it.kpi];
      if (LV.cus || LV.cmp === 'CUS') return {};
    }
    return R(it.sec, it.kpi, it.p || (p.per ? PER : 'TD'));
  };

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
      if (pp && pp.live) loadLive(); else if (it && it.drill) openDrill(pp, it);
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
    const perCtl = p.live ? '' : p.per || p.items.some(i => i.perDrill) ? `<div class="seg" role="group" aria-label="Period" id="per">${['TD', 'MTD', 'YTD'].map(x =>
      `<button data-per="${x}" aria-pressed="${PER === x}">${x}</button>`).join('')}</div>` : (p.fixedP ? `<span class="pill">${p.fixedP}</span>` : '');
    v.innerHTML = `<section class="sec"><div class="sech"><span class="pill">Sr. ${esc(p.no)}</span><h2>${esc(p.name)}</h2><span class="grow"></span>${perCtl}</div>${p.live ? liveBar() : ''}
      <div class="cards">${p.items.map(it => card(p, it)).join('')}</div>${note(p)}</section><div id="drill"></div>`;
    v.querySelectorAll('.card').forEach(b => b.addEventListener('click', () => {
      SEL.item = b.dataset.i; history.replaceState(null, '', '#' + p.id + '/' + SEL.item);
      v.querySelectorAll('.card').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
      renderTree();
      const it = p.items.find(x => x.k === SEL.item);
      if (p.live) drawLive(); else if (it.drill) openDrill(p, it); else { DR = null; $('#drill').innerHTML = ''; }
    }));
    if (p.live) bindLiveBar(v);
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
      SALES_ST: "Sale and GP from SAP billing, equal to the MIS store sale. LYSP = last year on the MIS dates; SSG = old stores (MIS same-store rule). GP per sq ft = the period's GP ÷ the full area of the stores that sold in it (last year on last year's area, as MIS does). Season = the article's season in the product master; a season has no floor area of its own, so its GP per sq ft is on the whole store area.",
      SALES_CAT: "Category sale and GP from SAP billing; it adds up to the store sale. Division, sub-division, major category and season are the article's current ones in the product master. Floor space and stock exist by division and sub-division only. LY stock: not available before Aug-2026.",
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
    const lines = [cols.map(col => q(col.label + (col.fmt === 'money' ? ' (₹)' : ['pct', 'gr', 'pp'].includes(col.fmt) ? ' (ratio)' : ''))).join(',')]
      .concat(rows.map(r => cols.map(col => q(raw(col, r))).join(',')));
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + lines.join('\n')], { type: 'text/csv' }));
    a.download = `CMD Deck - ${name} - ${DATA.as_of}.csv`.replace(/[\\/:*?"<>|]/g, ' ');
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  // ---- live sales: Sales (stores) and Sales (category) for any period against any compare period --------------------------------
  const SSN = { W: 'Winter', PW: 'Pre-winter', A: 'Autumn', S: 'Summer', OC: 'Off-season', SSNL: 'Seasonal', HW: 'Heavy winter', MW: 'Mid winter', NONE: 'No season' };
  const ssn = k => SSN[k] || k;
  let LIVE = null;                                   // { url, data, st (stores by code), tot (totals cache) } or { url, error }
  let dateT = 0;
  let LD = null;                                     // list state: { p, grp, fl, sort, q, gd }
  const saveLV = () => sessionStorage.setItem('cmd.live', JSON.stringify(LV));
  const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const day = s => new Date(s + 'T00:00:00');
  const perDates = () => {                           // the dates of the chosen period
    if (LV.cus) return [LV.from, LV.to];
    const d = day(DAY), f = PER === 'TD' ? d : PER === 'MTD' ? new Date(d.getFullYear(), d.getMonth(), 1) : new Date(d.getMonth() >= 3 ? d.getFullYear() : d.getFullYear() - 1, 3, 1);
    return [iso(f), DAY];
  };
  const monthBack = s => {
    const d = day(s), t = new Date(d.getFullYear(), d.getMonth() - 1, 1);
    t.setDate(Math.min(d.getDate(), new Date(t.getFullYear(), t.getMonth() + 1, 0).getDate()));
    return iso(t);
  };
  function liveUrl(p) {
    const q = new URLSearchParams({ view: p.live, p: LV.cus ? 'CUS' : PER, as_of: DAY });
    if (LV.cus) { q.set('from', LV.from); q.set('to', LV.to); }
    if (LV.cmp === 'CUS') { q.set('cfrom', LV.cfrom); q.set('cto', LV.cto); }
    return `${API}/sales?${q}`;
  }
  const liveData = p => LIVE && LIVE.data && LIVE.url === liveUrl(p) ? LIVE.data : null;
  const kf = d => LV.scale && d.cdays && d.cdays !== d.days ? d.days / d.cdays : 1;

  function liveBar() {
    const last = (DATA.days || [DAY])[0], at = `min="2025-04-01" max="${last}"`;
    const b = (k, on, l) => `<button data-v="${k}" aria-pressed="${on}">${l}</button>`;
    const inp = (id, l, v) => `<input class="in" type="date" id="${id}" aria-label="${l}" ${at} value="${esc(v)}">`;
    return `<div class="lbar"><div class="lf"><span class="cl">Period</span><div class="seg" role="group" aria-label="Period" id="lper">
        ${['TD', 'MTD', 'YTD'].map(x => b(x, !LV.cus && PER === x, x)).join('')}${b('CUS', LV.cus, 'Custom')}</div>
        ${LV.cus ? `${inp('lf', 'Period from', LV.from)}<span class="note">to</span>${inp('lt', 'Period to', LV.to)}` : ''}</div>
      <div class="lf"><span class="cl">Compare with</span><div class="seg" role="group" aria-label="Compare with" id="lcmp">${b('LYSP', LV.cmp !== 'CUS', 'LYSP')}${b('CUS', LV.cmp === 'CUS', 'Custom dates')}</div>
        ${LV.cmp === 'CUS' ? `${inp('lcf', 'Compare from', LV.cfrom)}<span class="note">to</span>${inp('lct', 'Compare to', LV.cto)}
          <label class="note"><input type="checkbox" id="lsc" ${LV.scale ? 'checked' : ''}> Scale to same days</label>` : ''}</div>
      <div class="note" id="lrange"></div></div>`;
  }
  function rangeText(p) {
    const el = $('#lrange'); if (!el) return;
    const d = liveData(p), [f, t] = d ? [d.from, d.to] : perDates();
    const c = d ? [d.cfrom, d.cto] : LV.cmp === 'CUS' ? [LV.cfrom, LV.cto] : null;
    const r = (a, b) => a === b ? dmy(a) : `${dmy(a)} to ${dmy(b)}`;
    const k = d ? kf(d) : 1;
    el.innerHTML = `<b>${r(f, t)}</b>${c && c[0] ? ` vs <b>${r(c[0], c[1])}</b>${LV.cmp === 'CUS' ? '' : ' (LYSP, MIS dates)'}` : ''}`
      + (k !== 1 ? ` · compare figures × ${nf(d.days)}/${nf(d.cdays)} days` : d && d.cdays !== d.days ? ` · ${nf(d.days)} days against ${nf(d.cdays)}, not scaled` : '');
  }
  function bindLiveBar(v) {
    const p = PBY.get(SEL.p), redo = () => { saveLV(); render(); loadLive(); };
    rangeText(p);
    v.querySelector('#lper').addEventListener('click', e => {
      const b = e.target.closest('button'); if (!b) return;
      if (b.dataset.v === 'CUS') { if (!LV.cus) { [LV.from, LV.to] = perDates(); LV.cus = true; } }
      else { LV.cus = false; PER = b.dataset.v; localStorage.setItem('cmd.per', PER); }
      redo();
    });
    v.querySelector('#lcmp').addEventListener('click', e => {
      const b = e.target.closest('button'); if (!b) return;
      if (b.dataset.v === 'CUS' && LV.cmp !== 'CUS') {     // start from the same days one month earlier
        const [f, t] = perDates();
        LV.cfrom = monthBack(f); LV.cto = monthBack(t);
        if (LV.cfrom < '2025-04-01') LV.cfrom = '2025-04-01';
        if (LV.cto < LV.cfrom) LV.cto = LV.cfrom;
      }
      LV.cmp = b.dataset.v; redo();
    });
    [['#lf', 'from'], ['#lt', 'to'], ['#lcf', 'cfrom'], ['#lct', 'cto']].forEach(([q, k]) => {
      const i = v.querySelector(q); if (!i) return;
      i.addEventListener('change', () => {
        clearTimeout(dateT); LV[k] = i.value;
        const bad = !i.value || !i.checkValidity() || (k.startsWith('c') ? LV.cfrom > LV.cto : LV.from > LV.to);
        i.setAttribute('aria-invalid', String(bad));
        if (bad) { $('#lrange').innerHTML = '<span class="badtx">Pick dates from 01-Apr-2025 to the last built day, with the start on or before the end.</span>'; return; }
        // typing a date fires once per part: wait for the last one, and put the cursor back after the redraw
        dateT = setTimeout(() => { const had = document.activeElement === i; redo(); const n = $(q); if (had && n) n.focus(); }, 700);
      });
    });
    const sc = v.querySelector('#lsc');
    if (sc) sc.addEventListener('change', () => { LV.scale = sc.checked; saveLV(); if (LIVE) LIVE.tot = null; render(); drawLive(); });
  }
  async function loadLive() {
    const p = PBY.get(SEL.p); if (!p || !p.live) return;
    const url = liveUrl(p);
    if (LIVE && LIVE.url === url && LIVE.data) { drawLive(); return; }
    const box = $('#drill'); if (box) box.innerHTML = '<div class="drill"><div class="loading">Loading the sales…</div></div>';
    let j = CACHE.get(url), err = null;
    if (!j) try {
      const r = await fetch(url, { credentials: 'same-origin' });
      const b = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(typeof b.detail === 'string' ? b.detail : r.statusText || 'the server did not answer');
      j = b; CACHE.set(url, j);
    } catch (e) { err = e.message; }
    const now = PBY.get(SEL.p);
    if (!now || !now.live || liveUrl(now) !== url) return;                 // the user has moved on
    LIVE = err ? { url, error: err } : { url, data: j.data, st: new Map((j.data.stores || []).map(x => [x.st, x])) };
    render(); drawLive();
  }

  const N = v => num(v) || 0;
  const blank = () => { const a = { n: 0 }; for (const k of ['s', 'ss', 'ls', 'sls', 'g', 'sg', 'lg', 'slg', 'area', 'larea', 'sarea', 'slarea']) a[k] = 0; return a; };
  function addTo(a, x, old, k) {
    const s = N(x.s), g = N(x.g), ls = N(x.ls) * k, lg = N(x.lg) * k;
    a.s += s; a.g += g; a.ls += ls; a.lg += lg;
    if (old) { a.ss += s; a.sg += g; a.sls += ls; a.slg += lg; }
  }
  function storeSold(d) {                            // per store: sale of the period and of the compare period, all seasons
    if (!LIVE.sold) { const m = new Map(); for (const x of d.rows) { const a = m.get(x.st) || [0, 0]; a[0] += N(x.s); a[1] += N(x.ls); m.set(x.st, a); } LIVE.sold = m; }
    return LIVE.sold;
  }
  function addArea(a, st, sold) {                    // a store's area counts in the periods it sold in
    const ar = sold[0] ? N(st.area) : 0, la = sold[1] ? N(st.larea) : 0;
    a.area += ar; a.larea += la; if (N(st.o)) { a.sarea += ar; a.slarea += la; }
  }
  function liveTotals(p) {                           // company totals in the V1..V10 shape of the built figures
    if (LIVE.tot) return LIVE.tot;
    const d = LIVE.data, k = kf(d), a = blank();
    if (p.live === 'ST') {
      let bgt = 0, old = 0, nw = 0;
      for (const x of d.rows) addTo(a, x, N((LIVE.st.get(x.st) || {}).o), k);
      const sold = storeSold(d);
      for (const st of d.stores) { const sl = sold.get(st.st) || [0, 0]; addArea(a, st, sl); bgt += N(st.bgt); if (N(st.o)) old++; else if (sl[0]) nw++; }
      LIVE.tot = { SALE: { v1: a.s, v2: a.ss, v3: a.ls, v4: a.sls, v5: a.g, v6: a.sg, v7: a.lg, v8: a.slg, v9: a.area, v10: bgt, txt: `${old} old / ${nw} new stores` },
        GP: { v1: a.g, v2: a.sg, v3: a.lg, v4: a.slg, v5: a.area, v6: a.larea, v7: a.s, v8: a.ls, v9: a.sarea, v10: a.slarea } };
    } else {
      for (const x of d.rows) addTo(a, x, N(x.o), k);
      const sp = (d.space || []).find(x => !x.grp) || {};
      LIVE.tot = { CAT: { v1: a.s, v2: a.ss, v3: a.ls, v4: a.sls, v5: a.g, v6: a.sg, v7: sp.v7, v8: sp.v8, v9: sp.v9, v10: d.days } };
    }
    return LIVE.tot;
  }

  // levels of the two lists, and where a click on a row goes (the first level not already filtered)
  const LEV = {
    ST: { ZONE: 'Zone', STATE: 'State', SEASON: 'Season', STORE: 'Store' },
    CAT: { DIV: 'Division', SUBDIV: 'Sub-division', MAJCAT: 'Major category', SEASON: 'Season' } };
  const NEXT = {
    ST: { ZONE: ['STATE', 'STORE', 'SEASON'], STATE: ['STORE', 'SEASON'], STORE: ['SEASON'], SEASON: ['ZONE', 'STATE', 'STORE'] },
    CAT: { DIV: ['SUBDIV', 'MAJCAT', 'SEASON'], SUBDIV: ['MAJCAT', 'SEASON'], MAJCAT: ['SEASON'], SEASON: ['DIV', 'SUBDIV', 'MAJCAT'] } };
  const UNDER = { STORE: ['STORE'], STATE: ['STATE', 'STORE'], ZONE: ['ZONE', 'STATE', 'STORE'], MAJCAT: ['MAJCAT'], SUBDIV: ['SUBDIV', 'MAJCAT'],
    DIV: ['DIV', 'SUBDIV', 'MAJCAT'], SEASON: ['SEASON'] };                       // a level and those inside it
  const DIMS = {                                     // value of each level on a data row (names repeat across divisions, so keys carry the parents)
    ZONE: x => (LIVE.st.get(x.st) || {}).z || 'UNMAPPED', STATE: x => (LIVE.st.get(x.st) || {}).state || 'UNMAPPED', STORE: x => x.st, SEASON: x => x.ssn,
    DIV: x => x.dv, SUBDIV: x => x.dv + '|' + x.sd, MAJCAT: x => x.dv + '|' + x.sd + '|' + x.mc };
  const dimLabel = (g, v) => g === 'SEASON' ? ssn(v) : g === 'STORE' ? `${v} ${(LIVE.st.get(v) || {}).nm || ''}` : String(v).split('|').pop();
  const nextLev = v => NEXT[v][LD.grp].find(g => !LD.fl[g]);

  function liveRows(p) {
    const d = LIVE.data, k = kf(d), g = LD.grp, key = DIMS[g], m = new Map(), fl = Object.entries(LD.fl);
    const isSt = p.live === 'ST';
    for (const x of d.rows) {
      if (!fl.every(([f, v]) => DIMS[f](x) === v)) continue;
      const kk = key(x); let a = m.get(kk);
      if (!a) { a = blank(); a.key = kk; a.code = g === 'SEASON' ? ssn(kk) : String(kk).split('|').pop(); a.sts = new Set(); a.dv = x.dv; a.sd = x.sd; m.set(kk, a); }
      addTo(a, x, N(isSt ? (LIVE.st.get(x.st) || {}).o : x.o), k);
      if (isSt) a.sts.add(x.st);
    }
    const rows = [...m.values()];
    if (isSt) {
      const sold = storeSold(d), bgt = g !== 'SEASON' && !LD.fl.SEASON;       // the budget has no season split
      // a season sells from the whole store: every season row gets the area of all stores of the filter
      const all = g === 'SEASON' ? new Set(rows.flatMap(r => [...r.sts])) : null;
      for (const r of rows) {
        r.bgt = bgt ? 0 : null;
        for (const s of all || r.sts) { const st = LIVE.st.get(s) || {}; addArea(r, st, sold.get(s) || [0, 0]); if (bgt) r.bgt += N(st.bgt); }
        r.n = [...r.sts].filter(s => (sold.get(s) || [0])[0]).length;
        if (g === 'STORE') { const st = LIVE.st.get(r.key) || {}; r.name = st.nm; r.z = st.z; r.state = st.state; r.type = N(st.o) ? 'Old' : 'New'; }
        if (g === 'STATE') r.z = [...new Set([...r.sts].map(s => (LIVE.st.get(s) || {}).z))].sort().join(', ');
      }
    } else if ((g === 'DIV' || g === 'SUBDIV') && !LD.fl.SEASON) {
      const sp = new Map((d.space || []).filter(x => x.grp === g).map(x => [g === 'DIV' ? x.code : x.parent + '|' + x.code, x]));
      for (const r of rows) { const x = sp.get(r.key) || {}; r.floor = num(x.v7); r.stk = num(x.v8); }
    }
    return rows.filter(r => r.s || r.ls);
  }
  const psf = r => ratio(r.g, r.area), lpsf = r => ratio(r.lg, r.larea);
  function liveCols(p, it) {
    const g = LD.grp, C = cmpName(), k = LIVE.data.days;
    const head = {
      STORE: [c('Store', 'code'), c('Name', 'name'), c('Zone', 'z'), c('State', 'state'), c('Type', 'type')],
      STATE: [c('State', 'code'), c('Zone', 'z'), c('Stores', 'n', 'd0')], ZONE: [c('Zone', 'code'), c('Stores', 'n', 'd0')],
      DIV: [c('Division', 'code')], SUBDIV: [c('Sub-division', 'code'), c('Division', 'dv')],
      MAJCAT: [c('Major category', 'code'), c('Division', 'dv'), c('Sub-division', 'sd')], SEASON: [c('Season', 'code')] }[g];
    const salesG = [c('Sale', 's', 'money'), c(C, 'ls', 'money'), c('Growth', r => gr(r.s, r.ls), 'gr'), c('SSG', r => gr(r.ss, r.sls), 'gr')];
    const gmPct = [c('GP %', r => ratio(r.g, r.s), 'pct'), c(`${C} GP %`, r => ratio(r.lg, r.ls), 'pct'),
      c('GP % change', r => { const a = ratio(r.g, r.s), b = ratio(r.lg, r.ls); return a === null || b === null ? null : a - b; }, 'pp')];
    const gpv = [c('GP', 'g', 'money'), c(`${C} GP`, 'lg', 'money'), c('GP growth', r => gr(r.g, r.lg), 'gr')];
    if (it.list === 'GP') return [...head, ...gpv, c('GP SSG', r => gr(r.sg, r.slg), 'gr'), ...gmPct, c('GP / sq ft', psf, 'rs1'), c(`${C} GP / sq ft`, lpsf, 'rs1'),
      c('GP / sq ft growth', r => gr(psf(r), lpsf(r)), 'gr'), c('SSG / sq ft', r => gr(ratio(r.sg, r.sarea), ratio(r.slg, r.slarea)), 'gr'), c('Sale', 's', 'money')];
    if (it.list === 'SALE') return [...head, ...salesG, ...gmPct,
      ...(g === 'SEASON' || LD.fl.SEASON ? [] : [c('Budget', 'bgt', 'money'), c('Ach %', r => ratio(r.s, r.bgt), 'pct')]), c('PSF / day', r => ratio(r.s, r.area * k), 'rs1')];
    const sp = (g === 'DIV' || g === 'SUBDIV') && !LD.fl.SEASON;
    return [...head, ...salesG, c('Share of sale', r => ratio(r.s, LD.sum), 'pct'), ...gpv, ...gmPct,
      ...(sp ? [c('PSF sale / day', r => ratio(r.s, N(r.floor) * k), 'rs1'), c('Stock', 'stk', 'money'), c('Stock PSF', r => ratio(r.stk, r.floor), 'rs'), c('Floor sq ft', 'floor', 'int')] : [])];
  }
  function sumRows(rows, shared) {                   // footer: add the parts up, the ratios follow; season rows share one area
    const a = blank(); a.bgt = a.floor = a.stk = null;
    for (const r of rows) {
      for (const k of ['s', 'ss', 'ls', 'sls', 'g', 'sg', 'lg', 'slg']) a[k] += r[k];
      for (const k of ['n', 'area', 'larea', 'sarea', 'slarea']) a[k] = shared ? Math.max(a[k], r[k]) : a[k] + r[k];
      for (const k of ['bgt', 'floor', 'stk']) if (num(r[k]) !== null) a[k] = (a[k] || 0) + num(r[k]);
    }
    return a;
  }
  function drawLive() {
    const box = $('#drill'), p = PBY.get(SEL.p);
    if (!box || !p || !p.live || !LIVE || LIVE.url !== liveUrl(p)) return;
    if (LIVE.error) { box.innerHTML = `<div class="drill"><div class="empty">Could not load the sales: ${esc(LIVE.error)}</div></div>`; return; }
    const v = p.live, it = p.items.find(x => x.k === SEL.item) || p.items[0];
    const root = v === 'ST' ? 'ZONE' : 'DIV', deep = v === 'ST' ? 'STORE' : 'MAJCAT';
    if (!LD || LD.p !== p.id) LD = { p: p.id, grp: root, fl: {}, sort: null, q: '', gd: 'ALL' };
    let rows = liveRows(p);
    LD.sum = rows.reduce((t, r) => t + r.s, 0);
    const cols = liveCols(p, it), gp = it.list === 'GP';
    const growth = r => gp ? gr(psf(r), lpsf(r)) : gr(r.s, r.ls);
    const all = rows.length, up = rows.filter(r => growth(r) !== null && growth(r) >= 0).length, dn = rows.filter(r => growth(r) !== null && growth(r) < 0).length;
    if (LD.gd !== 'ALL') rows = rows.filter(r => { const x = growth(r); return x !== null && (LD.gd === 'UP' ? x >= 0 : x < 0); });
    const q = LD.q.trim().toLowerCase();
    if (q) rows = rows.filter(r => cols.some(col => col.fmt === 'txt' && String(col.get(r) ?? '').toLowerCase().includes(q)));
    const si = LD.sort ? cols.findIndex(x => x.label === LD.sort.l) : -1;
    rows.sort((a, b) => {
      if (si < 0) return gp ? b.g - a.g : b.s - a.s;
      const x = cols[si].get(a), y = cols[si].get(b), dir = LD.sort.dir;
      if (!isNum(cols[si].fmt)) return String(x ?? '').localeCompare(String(y ?? '')) * dir;
      const nx = num(x), ny = num(y);
      return nx === null || ny === null ? (nx === null) - (ny === null) : (nx - ny) * dir;      // blanks always last
    });
    const tot = sumRows(rows, v === 'ST' && LD.grp === 'SEASON');
    const nx = nextLev(v);
    const opts = g => {                              // values of a filter, inside the filter above it
      const s = new Map(), up1 = g === 'SUBDIV' ? 'DIV' : g === 'STATE' ? 'ZONE' : null;
      for (const x of LIVE.data.rows) if (!up1 || !LD.fl[up1] || DIMS[up1](x) === LD.fl[up1]) { const k = DIMS[g](x); s.set(k, (s.get(k) || 0) + N(x.s)); }
      if (LD.fl[g] && !s.has(LD.fl[g])) s.set(LD.fl[g], 0);
      const l = [...s.keys()]; return v === 'ST' && g !== 'SEASON' ? l.sort() : l.sort((a, b) => s.get(b) - s.get(a));
    };
    const sels = v === 'ST' ? ['ZONE', 'STATE', 'SEASON'] : ['DIV', 'SUBDIV', 'SEASON'];
    const ALLN = { ZONE: 'All zones', STATE: 'All states', SEASON: 'All seasons', DIV: 'All divisions', SUBDIV: 'All sub-divisions' };
    const cell = (col, r) => { const x = col.get(r); return `<td class="${isNum(col.fmt) ? 'r' : ''} ${col.fmt === 'gr' || col.fmt === 'pp' ? tone(num(x)) : ''}">${fmtCell(x, col.fmt)}</td>`; };
    const seg = (id, l, cur, its) => `<div class="seg" role="group" aria-label="${l}" id="${id}">${its.map(([k, t]) => `<button data-v="${k}" aria-pressed="${cur === k}">${t}</button>`).join('')}</div>`;
    const top = box.querySelector('.tw') ? box.querySelector('.tw').scrollLeft : 0;
    box.innerHTML = `<div class="drill"><div class="dh"><h3>${esc(gp ? 'GP and GP per sq ft' : it.label)}</h3>
        ${seg('lg', 'List by', LD.grp, Object.entries(LEV[v]))}<span class="grow"></span>
        ${seg('lgd', 'Growth or de-growth', LD.gd, [['ALL', `All ${all}`], ['UP', `Growth ${up}`], ['DN', `De-growth ${dn}`]])}
        <input class="in" id="lq" type="search" placeholder="Search" value="${esc(LD.q)}" aria-label="Search the list"><button class="btn" id="lcsv">CSV</button></div>
      <div class="dh"><span class="note">Filter</span>${sels.map(g => `<select class="in" data-f="${g}" aria-label="${LEV[v][g]}"><option value="">${ALLN[g]}</option>
          ${opts(g).map(o => `<option value="${esc(o)}" ${LD.fl[g] === o ? 'selected' : ''}>${esc(dimLabel(g, o))}</option>`).join('')}</select>`).join('')}
        ${LD.fl[deep] ? `<button class="btn" id="ldeep" title="Remove this filter">${esc(dimLabel(deep, LD.fl[deep]))} ✕</button>` : ''}
        ${Object.keys(LD.fl).length ? '<button class="btn" id="lclr">Clear filters</button>' : ''}<span class="grow"></span>
        <span class="note">${nf(rows.length)} rows${nx ? ` · click a row for its ${LEV[v][nx].toLowerCase()} list` : ''}</span></div>
      <div class="tw">${rows.length ? `<table class="dt"><thead><tr>${cols.map((col, i) => `<th data-i="${i}" class="${isNum(col.fmt) ? 'r' : ''}" ${si === i ? `aria-sort="${LD.sort.dir > 0 ? 'ascending' : 'descending'}"` : ''}>${colHead(col)}</th>`).join('')}</tr></thead>
        <tbody>${rows.map((r, i) => `<tr data-r="${i}" class="${nx ? 'go' : ''}">${cols.map(col => cell(col, r)).join('')}</tr>`).join('')}</tbody>
        <tfoot><tr>${cols.map((col, i) => i === 0 ? '<td>Total</td>' : isNum(col.fmt) ? cell(col, tot) : '<td></td>').join('')}</tr></tfoot></table>` : '<div class="empty">Nothing in this list.</div>'}</div></div>`;
    if (top) box.querySelector('.tw').scrollLeft = top;
    const on = (id, f) => { const b = box.querySelector(id); if (b) b.addEventListener('click', f); };
    const pick = (id, f) => on(id, e => { const b = e.target.closest('button'); if (b) { f(b.dataset.v); drawLive(); } });
    const drop = g => UNDER[g].forEach(x => delete LD.fl[x]);
    pick('#lg', g => { delete LD.fl[g]; LD.grp = g; LD.sort = null; LD.q = ''; });
    pick('#lgd', g => { LD.gd = g; });
    box.querySelectorAll('select[data-f]').forEach(s => s.addEventListener('change', () => { drop(s.dataset.f); if (s.value) LD.fl[s.dataset.f] = s.value; drawLive(); }));
    on('#ldeep', () => { delete LD.fl[deep]; LD.grp = deep; drawLive(); });
    on('#lclr', () => { LD.fl = {}; LD.grp = root; LD.sort = null; LD.gd = 'ALL'; drawLive(); });
    on('#lcsv', () => csv(rows, cols, `${p.name} ${it.label} by ${LEV[v][LD.grp]} ${LIVE.data.from} to ${LIVE.data.to} vs ${LIVE.data.cfrom} to ${LIVE.data.cto}`));
    box.querySelectorAll('th').forEach(th => th.addEventListener('click', () => {
      const col = cols[+th.dataset.i]; LD.sort = LD.sort && LD.sort.l === col.label ? { l: col.label, dir: -LD.sort.dir } : { l: col.label, dir: isNum(col.fmt) ? -1 : 1 }; drawLive();
    }));
    const sq = box.querySelector('#lq');
    sq.addEventListener('input', () => { LD.q = sq.value; const pos = sq.selectionStart; drawLive(); const n = $('#lq'); n.focus(); n.setSelectionRange(pos, pos); });
    if (nx) box.querySelectorAll('tbody tr').forEach(tr => tr.addEventListener('click', () => {
      LD.fl[LD.grp] = rows[+tr.dataset.r].key; LD.grp = nx; LD.sort = null; LD.q = ''; LD.gd = 'ALL'; drawLive();
    }));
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
    CACHE.clear(); LIVE = null;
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
    if (PBY.has(SEL.p) && PBY.get(SEL.p).live) drawLive(); else if (keep) { DR = keep; drawDrill(); }
  });
  $('#unit').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x.dataset.u === UNIT)));
  window.addEventListener('storage', e => { if (e.key === 'pulse.theme') { const t = e.newValue; if (t === 'light' || t === 'dark') document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme; } });
  load(null);
})();
