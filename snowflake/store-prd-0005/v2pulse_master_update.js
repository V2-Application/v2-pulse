// 11-Dec-2026 (user): STORE PRD-0005 - HU x Article (master wm-store-prd-0005-hu-art) + 8 columns: 0005 opening TD/MTD,
// scanned 0001->0018 TD/MTD (was 0005->0018 until the user changed it 11-Dec), 0018->0005 TD/MTD, 0005 closing TD/MTD. Source switched from Anupam's PULSE.V_WM_STORE_PRD_0005_HU_ART
// to our table PULSE.WM_STORE_PRD_0005_HU_ART_MV (= view V_WM_STORE_PRD_0005_HU_ART_MV, refilled by TASK_REFRESH_STORE_PRD_0005_MV 07:40/10:40).
// node prd0005_mv.js          -> apply (backup bak/prd0005_master_before_20261211.json)
// node prd0005_mv.js restore  -> put the backup back
const fs = require('fs');
const { call } = require('./client.js');
const CODE = 'wm-store-prd-0005-hu-art', BAK = __dirname + '/bak/prd0005_master_before_20261211.json';
const NEW = [['OPEN_0005_TD_Q', '0005 OPENING QTY TD'], ['OPEN_0005_MTD_Q', '0005 OPENING QTY MTD'],
  ['SCAN_0001_0018_TD_Q', 'SCANNED 0001 TO 0018 QTY TD'], ['SCAN_0001_0018_MTD_Q', 'SCANNED 0001 TO 0018 QTY MTD'],
  ['SCAN_0018_0005_TD_Q', 'SCANNED 0018 TO 0005 QTY TD'], ['SCAN_0018_0005_MTD_Q', 'SCANNED 0018 TO 0005 QTY MTD'],
  ['CLOSE_0005_TD_Q', '0005 CLOSING QTY TD'], ['CLOSE_0005_MTD_Q', '0005 CLOSING QTY MTD']];
const NOTE = ' | 11-Dec-2026: + 0005 OPENING (TD = close of the day before, MTD = close of the last day of the previous month), SCANNED 0001 TO 0018 / 0018 TO 0005 (SAP transfer postings, mvt 311, TD = closing date, MTD = 1st of month to closing date) and 0005 CLOSING (closing date) per store x article from SAP stock (SILVER.FACT_STOCK) and SAP material documents (BRONZE.MATDOC). These figures sit on the first HU line of each store x article (other lines 0) so totals add up; STOCK TYPE "NO CLOSING STOCK" = store x article with an opening or a move but no 0005 stock on the closing date. SLOC 0018 (ST-GRT-PRCESSING) is hardly used yet.';
const PICK = ['code', 'name', 'description', 'layer', 'owner_dept', 'steward_name', 'source_object', 'columns', 'default_sort', 'scope_column', 'sensitivity', 'refresh_note', 'status', 'audience_roles', 'tags', 'cache_seconds'];
(async () => {
  const restore = process.argv[2] === 'restore';
  const g = await call('GET', '/api/v1/masters/' + CODE); if (g.status !== 200) { console.log('GET', g.status, JSON.stringify(g.body).slice(0, 200)); return; }
  const cur = g.body.data || g.body;
  let body;
  if (restore) { body = JSON.parse(fs.readFileSync(BAK, 'utf8')); }
  else {
    if (!fs.existsSync(BAK)) fs.writeFileSync(BAK, JSON.stringify(cur, null, 1));
    body = JSON.parse(JSON.stringify(cur));
    const have = new Set((body.columns || []).map(c => c.name)); const tmpl = (body.columns || []).find(c => c.name === 'QTY') || {};
    const cols = (body.columns || []).filter(c => !NEW.some(n => n[0] === c.name) && !/^SCAN_0005_0018_/.test(c.name));   // 11-Dec: 0005->0018 replaced by 0001->0018
    const at = cols.findIndex(c => c.name === 'VALUE');          // after QTY / RATE / VALUE, before the refresh columns
    cols.splice(at < 0 ? cols.length : at + 1, 0, ...NEW.map(([n, l]) => ({ ...tmpl, name: n, label: l, type: 'number', key: false, hidden: false, filterable: true, searchable: false })));
    body.columns = cols;
    body.source_object = 'V2RETAIL.PULSE.WM_STORE_PRD_0005_HU_ART_MV';
    body.description = String(body.description || '').split(' | 11-Dec-2026:')[0] + NOTE;
    body.refresh_note = 'Our table PULSE.WM_STORE_PRD_0005_HU_ART_MV, refilled 07:40 and 10:40 IST after the 07:00 build of GOLD.STORE_PRD_0005_HU_ART.';
    console.log('columns', have.size, '->', cols.length);
  }
  const b = {}; for (const k of PICK) if (body[k] !== undefined) b[k] = body[k];
  const r = await call('PUT', '/api/v1/admin/masters/' + CODE, b);
  console.log(restore ? 'restore' : 'apply', r.status, r.status >= 300 ? JSON.stringify(r.body).slice(0, 400) : '');
  console.log('profile', (await call('POST', '/api/v1/admin/masters/' + CODE + '/profile', {})).status);
  const rows = await call('GET', '/api/v1/masters/' + CODE + '/rows?page=1&size=2&sort=AGING_DAYS&dir=desc');
  console.log('rows', rows.status, rows.body.meta && rows.body.meta.total, JSON.stringify((rows.body.data || rows.body.rows || []).slice(0, 1)).slice(0, 300));
})().catch(e => console.log('ERR', e.message));
