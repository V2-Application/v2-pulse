-- 08  Upload views build themselves for NEW uploads only.   15-Dec-2026.
-- Why: SILVER.SP_BUILD_RTG_UPLOAD_VIEWS (one call per module + kind) is run by hand, so a new upload in the
--   NSO app ("Add Report / Master") gets no PULSE.V_UR_* view until someone calls it. It also does CREATE OR
--   REPLACE on every view of that module, which can rename columns of views the dashboard reads (e.g. UPS master).
-- What: a copy of the same procedure that loops over ALL modules and kinds and creates a view ONLY when no
--   PULSE view of that name exists yet. Existing views, generated or hand-made (07 Light, Electricity
--   Done+Pending), are never touched. Same naming, header detection and grant to PULSE_SVC_ROLE as the original.
--   A task runs it every hour at :50 IST (after loads, before the hh:05 dashboard refresh).
-- The original SILVER.SP_BUILD_RTG_UPLOAD_VIEWS is unchanged. Procedure and task live in PULSE (owned by
--   DATA_PLATFORM_ADMIN, which has no CREATE PROCEDURE on SILVER).
-- Before 08 (15-Dec-2026): 3 uploads had no view - ADMIN LIGHT MASTER/LIGHT, ADMIN GENSET SERVICE TRACKER
--   (Repaired)/ST-WISE-SERVICE TRACKER, NSO GAP REPORT PARAMETER FOR ALL COMPANY.27.11.26/Sheet1.
-- No duplicates: skipped when a PULSE view already reads the same upload group + sheet (a re-upload under a
--   new file name). 15-Dec: removed the 2 duplicates of the first run (LIGHT MASTER__LIGHT = 07 Light view,
--   GENSET ... REPAIRED = existing Genset view); kept NSO GAP REPORT PARAMETER (old view reads sheet
--   'GAP REPORT MASTER', renamed to 'Sheet1' in the re-upload, so it shows 0 rows).
-- Never replaces: CREATE VIEW IF NOT EXISTS (also for views this role cannot see); each upload is handled
--   once (PULSE.RTG_UPLOAD_VIEW_LOG); a failing upload is logged as 'error' and retried next hour.
-- Undo: alter task V2RETAIL.PULSE.TASK_RTG_NEW_UPLOAD_VIEWS suspend;
--       drop task V2RETAIL.PULSE.TASK_RTG_NEW_UPLOAD_VIEWS; drop procedure V2RETAIL.PULSE.SP_BUILD_RTG_NEW_UPLOAD_VIEWS(); drop table V2RETAIL.PULSE.RTG_UPLOAD_VIEW_LOG;
--       (views it created stay; each is a plain read-only view over the upload rows)

create table if not exists V2RETAIL.PULSE.RTG_UPLOAD_VIEW_LOG (
  UPLOAD_ID varchar, VIEW_NAME varchar, RESULT varchar, DETAIL varchar,
  DONE_AT timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz)
  comment = '08: one row per upload handled by SP_BUILD_RTG_NEW_UPLOAD_VIEWS (created / exists / error)';

create or replace procedure V2RETAIL.PULSE.SP_BUILD_RTG_NEW_UPLOAD_VIEWS()
returns variant
language javascript
comment = '08: create PULSE.V_UR_* views for uploads that have none; never replaces an existing view'
execute as owner
as
$$
function s(v) { return String(v == null ? '' : v).trim(); }
function isDateLike(t) {
  return /^\d{1,2}[-\/.]\d{1,2}[-\/.]\d{2,4}/.test(t) || /^\d{4}-\d{2}-\d{2}/.test(t) ||
         /^\d{1,2}[-\/ ][A-Za-z]{3,9}[-\/ ]\d{2,4}$/.test(t) || /^[A-Za-z]{3}-\d{2,4}$/.test(t);
}
function isLabel(v) {
  const t = s(v);
  if (!t || /^Column \d+$/.test(t)) return false;
  if (!/[A-Za-z]/.test(t)) return false;
  if (/^#(N\/A|DIV\/0!|REF!|VALUE!|NAME\?|NUM!|NULL!)$/i.test(t)) return false;
  if (isDateLike(t)) return false;
  return true;
}
function score(r) { let n = 0; for (const c of r || []) if (isLabel(c)) n++; return n; }
function detectHeader(labels, rows) {
  const cand = [labels || [], ...(rows || []).slice(0, 6)];
  const sc = cand.map(score);
  const max = Math.max(...sc);
  let h = 0;
  for (let k = 0; k < cand.length; k++) if (sc[k] > 0 && sc[k] >= 0.8 * max) { h = k; break; }
  const main = h;
  const pure = (r) => { const f = (r || []).filter((c) => s(c) !== ''); return f.length > 0 && f.every(isLabel); };
  const named = (v) => { const t = s(v); return !!t && !/^Column \d+$/.test(t) && !/^[-–—.]+$/.test(t) && !/^#(N\/A|DIV\/0!|REF!|VALUE!|NAME\?|NUM!|NULL!)$/i.test(t); };
  const band = [main];
  const groupRow = (r) => { const f = (r || []).filter((c) => s(c) !== ''); return f.length > 0 && f.every(named) && !f.some((c) => /^[\d.,%]+$/.test(s(c))); };
  for (let k = main - 1; k >= 1 && k >= main - 2; k--) { if (groupRow(cand[k]) && sc[k] >= 2) band.unshift(k); else break; }
  for (let k = main + 1; k <= main + 2 && k < cand.length; k++) {
    const r = cand[k] || [], top = cand[main] || [];
    if (!pure(r)) break;
    if (!r.some((c, j) => isLabel(c) && !named(top[j]))) break;
    band.push(k);
  }
  h = band[0];
  const ncol = Math.max(...cand.slice(0, band[band.length - 1] + 1).map((r) => (r || []).length), 0);
  const B = band.map((k) => cand[k] || []);
  const mi = band.indexOf(main);
  const cell = (r, j) => { const v = B[r][j]; return (r <= mi ? named(v) : isLabel(v)) ? s(v) : ''; };
  const F = B.map(() => []);
  for (let r = 0; r < B.length; r++) {
    let cur = '';
    for (let j = 0; j < ncol; j++) {
      const v = cell(r, j);
      if (v) cur = (r === 0 || (r + 1 < B.length && cell(r + 1, j))) ? v : '';
      else if (r > 0 && cell(r - 1, j)) cur = '';
      F[r][j] = v || cur;
    }
  }
  const leaf = [], anc = [];
  for (let j = 0; j < ncol; j++) {
    let lr = -1;
    for (let r = B.length - 1; r >= 0; r--) if (cell(r, j)) { lr = r; break; }
    let l = lr >= 0 ? s(B[lr][j]) : '';
    if (!l && B.length > 1) for (let r = 0; r < B.length - 1; r++) if (F[r][j]) { l = F[r][j]; lr = r; break; }
    const a = [];
    for (let r = (lr < 0 ? B.length : lr) - 1; r >= 0; r--) if (F[r][j] && F[r][j] !== l && !a.includes(F[r][j])) a.push(F[r][j]);
    if (!l && h !== 0 && sc[0] >= 0.5 * max && isLabel(labels && labels[j])) l = s(labels[j]);
    leaf.push(l); anc.push(a);
  }
  const dup = (arr) => { const c = {}; for (const x of arr) if (x) c[x.toUpperCase()] = (c[x.toUpperCase()] || 0) + 1; return (x) => !!x && c[x.toUpperCase()] > 1; };
  const d0 = dup(leaf);
  const n1 = leaf.map((l, j) => (d0(l) && anc[j].length ? anc[j][0] + ' ' + l : l));
  const d1 = dup(n1);
  const names = n1.map((n, j) => (d1(n) && anc[j].length > 1 ? [...anc[j]].reverse().join(' ') + ' ' + leaf[j] : n));
  return { headerRow: h, bandRows: band, dataStart: band[band.length - 1] + 1, names };
}
function ident(t) { return String(t == null ? '' : t).toUpperCase().replace(/[^A-Z0-9]+/g, '_').replace(/^_+|_+$/g, ''); }
function sqlNames(names, ncol) {
  const used = { ROW_NO: 1, UPLOADED_AT: 1, LAST_REFRESHED: 1 }, out = [];
  for (let j = 0; j < ncol; j++) {
    let n = ident(names[j]);
    if (!n || /^COLUMN_\d+$/.test(n)) n = 'C' + (j + 1);
    if (/^\d/.test(n)) n = 'C_' + n;
    const base = n; let d = 2; while (used[n]) n = base + '_' + d++;
    used[n] = 1; out.push(n);
  }
  return out;
}
function q(sql, binds) { return snowflake.createStatement({sqlText: sql, binds: binds || []}).execute(); }
function lit(t) { return "'" + String(t).replace(/'/g, "''") + "'"; }
var out = [];
var have = {};
var ex = q("select TABLE_NAME from V2RETAIL.INFORMATION_SCHEMA.VIEWS where TABLE_SCHEMA = 'PULSE' and TABLE_NAME like 'V\\_UR\\_%'");
while (ex.next()) have[ex.getColumnValue(1)] = 1;
var ups = q("select l.UPLOAD_ID, l.FILE_NAME, l.SHEET_NAME, l.GROUP_ID, to_json(u.ROW_DATA:columns), l.MODULE, l.KIND " +
            "from V2RETAIL.SILVER.VW_RTG_UPLOAD_LIST l join V2RETAIL.BRONZE.ROUTING_APP_RAW u " +
            "on u.SRC = 'ur_upload' and u.ROW_DATA:id::varchar = l.UPLOAD_ID " +
            "where l.UPLOAD_ID not in (select UPLOAD_ID from V2RETAIL.PULSE.RTG_UPLOAD_VIEW_LOG where RESULT <> 'error') " +
            "order by l.MODULE, l.KIND, l.FILE_NAME, l.SHEET_NAME");
// No duplicates: a re-upload under a new file name keeps its GROUP_ID, so the existing view (which reads
// GROUP_ID + SHEET_NAME) already shows it. Skip when a visible PULSE view names both the group and the sheet.
var defs = null;
function covered(g, sh) {
  if (defs === null) {
    defs = [];
    var r = q("select VIEW_DEFINITION from V2RETAIL.INFORMATION_SCHEMA.VIEWS where TABLE_SCHEMA = 'PULSE' and VIEW_DEFINITION ilike '%GROUP_ID%'");
    while (r.next()) defs.push(String(r.getColumnValue(1) || ''));
  }
  var gl = String(g), sl = "'" + String(sh).replace(/'/g, "''") + "'";
  for (var i = 0; i < defs.length; i++) if (defs[i].indexOf(gl) >= 0 && defs[i].indexOf(sl) >= 0) return true;
  return false;
}
function log(id, v, res, det) { q("insert into V2RETAIL.PULSE.RTG_UPLOAD_VIEW_LOG (UPLOAD_ID, VIEW_NAME, RESULT, DETAIL) select ?, ?, ?, ?", [id, v, res, String(det || '').slice(0, 1000)]); }
while (ups.next()) {
  var id = ups.getColumnValue(1), file = ups.getColumnValue(2), sheet = ups.getColumnValue(3), grp = ups.getColumnValue(4);
  var P_MODULE = ups.getColumnValue(6), P_KIND = ups.getColumnValue(7);
  var vname = 'V_UR_' + ident(P_MODULE) + '_' + ident(String(file).replace(/\.[^.]+$/, '')) + '__' + ident(sheet);
  if (have[vname]) { log(id, vname, 'exists', 'view already there'); continue; }   // never touched
  if (covered(grp, sheet)) { log(id, vname, 'covered', 'another view already reads this upload group + sheet'); continue; }
  have[vname] = 1;
  try {
  var labels = JSON.parse(ups.getColumnValue(5) || '[]'), rows = [];
  var top = q("select ROW_NO, to_json(ROW_DATA) from V2RETAIL.SILVER.VW_RTG_UPLOAD_ROWS where UPLOAD_ID = ? and ROW_NO between 1 and 8 order by ROW_NO", [id]);
  while (top.next()) rows[top.getColumnValue(1) - 1] = JSON.parse(top.getColumnValue(2)).map(function (c) { return c == null ? '' : String(c); });
  for (var i = 0; i < 8; i++) if (!rows[i]) rows[i] = [];
  var d = detectHeader(labels, rows);
  var last = d.dataStart - 1;
  var mx = q("select coalesce(max(f.index), -1) from V2RETAIL.SILVER.VW_RTG_UPLOAD_ROWS r, lateral flatten(input => r.ROW_DATA) f " +
             "where r.UPLOAD_ID = ? and r.ROW_NO > ? and trim(f.value::varchar) <> ''", [id, last]);
  mx.next();
  var ncol = Math.max(mx.getColumnValue(1) + 1, 0);
  for (var j = 0; j < d.names.length; j++) if (d.names[j]) ncol = Math.max(ncol, j + 1);
  var names = sqlNames(d.names, ncol), cols = [];
  for (var j = 0; j < ncol; j++) cols.push('r.ROW_DATA[' + j + ']::varchar as "' + names[j] + '"');
  var view = 'V2RETAIL.PULSE.V_UR_' + ident(P_MODULE) + '_' + ident(String(file).replace(/\.[^.]+$/, '')) + '__' + ident(sheet);
  q("create view if not exists " + view + " comment = " +
    lit(P_MODULE + ' ' + P_KIND + ' upload "' + file + '", sheet "' + sheet + '" (Add Report / Master); header rows ' + d.bandRows.join('+') + ' (0 = column labels)') +
    " as select " + cols.join(', ') + ", r.ROW_NO as ROW_NO, r.UPLOADED_AT_IST as UPLOADED_AT, r.LOADED_AT as LAST_REFRESHED " +
    "from V2RETAIL.SILVER.VW_RTG_UPLOAD_ROWS r " +
    "where r.UPLOAD_ID in (select UPLOAD_ID from V2RETAIL.SILVER.VW_RTG_UPLOAD_LIST where GROUP_ID = " + lit(grp) + " and SHEET_NAME = " + lit(sheet) + ") " +
    "and r.ROW_NO > " + last + " and array_to_string(r.ROW_DATA, '') <> '' order by r.ROW_NO");
  q("grant select on view " + view + " to role PULSE_SVC_ROLE");
  log(id, vname, 'created', ncol + ' columns, header rows ' + d.bandRows.join('+'));
  out.push({view: view, module: P_MODULE, kind: P_KIND, file: file, sheet: sheet, header_rows: d.bandRows, columns: ncol});
  } catch (e) {
    if (/already exists/i.test(e.message)) { log(id, vname, 'exists', 'view exists, owned by another role'); continue; }
    log(id, vname, 'error', e.message); out.push({view: vname, error: String(e.message).slice(0, 200)});
  }
}
return out;
$$;

create or replace task V2RETAIL.PULSE.TASK_RTG_NEW_UPLOAD_VIEWS
  warehouse = V2_WH
  schedule = 'USING CRON 50 * * * * Asia/Kolkata'
  comment = '08: hourly, builds PULSE.V_UR_* views for new NSO-app uploads only'
as
  call V2RETAIL.PULSE.SP_BUILD_RTG_NEW_UPLOAD_VIEWS();

-- check, then: execute task V2RETAIL.PULSE.TASK_RTG_NEW_UPLOAD_VIEWS;  alter task ... resume;
