-- 10: Share files -> V2Pulse, automatically (Project and Project Planning)
-- Why: the share reports were built once (12-Nov-2026). 932 files copied from the share after that got folders in V2Pulse
--      but no report. This builds a view for every new share sheet, every hour; the V2Pulse job "share_auto_sync"
--      (pulse/modules/share_auto.py) then files each view as a master in the Project tree under the same share folder path.
-- No duplicates: a sheet already read by a SILVER VW_PRM_* / VW_PLM_* view is marked 'covered' and gets nothing.
--      Each sheet is registered once (SHARE_AUTO_SHEET, key md5(dept|path|sheet)); views are "create if not exists".
-- Cost: SHARE_AUTO_ROWS keeps only the newest copy of the tracked sheets, sorted by sheet, and is rebuilt only when the
--      share copy (BRONZE.DEPT_DASHBOARD_RAW, 18 M rows) brought new rows; the views read that small table.
-- Role: DATA_PLATFORM_ADMIN (owns PULSE and BRONZE.DEPT_DASHBOARD_RAW). Created 15-Dec-2026.
use role DATA_PLATFORM_ADMIN;

create table if not exists V2RETAIL.PULSE.SHARE_AUTO_SHEET (
  SHEET_ID varchar, DEPT varchar, FILE_PATH varchar, REL_FILE varchar, FILE_NAME varchar, SHEET_NAME varchar,
  RESULT varchar,            -- pending | created | covered | empty | skipped | error
  VIEW_NAME varchar, HEADER_LAST number, NCOL number, DATA_ROWS number, DETAIL varchar,
  FIRST_SEEN timestamp_ntz, UPDATED_AT timestamp_ntz)
  comment = 'Share sheets (Project / Project Planning) and the auto view built for each (10_share_auto_views.sql)';

create table if not exists V2RETAIL.PULSE.SHARE_AUTO_ROWS (
  SHEET_ID varchar, ROW_NO number, CELLS variant, FILE_MODIFIED timestamp_ntz, SNAPSHOT_DATE date, LOADED_AT timestamp_ntz)
  comment = 'Newest copy of every sheet in SHARE_AUTO_SHEET, sorted by sheet (10_share_auto_views.sql)';

grant select on table V2RETAIL.PULSE.SHARE_AUTO_SHEET to role PULSE_SVC_ROLE;

create or replace procedure V2RETAIL.PULSE.SP_SHARE_AUTO_VIEWS(MAX_NEW float)
returns variant
language javascript
comment = 'Hourly: register new share sheets, refresh their newest rows, build one view per sheet (10_share_auto_views.sql)'
execute as owner
as $$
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
  const named = (v) => { const t = s(v); return !!t && !/^Column \d+$/.test(t) && !/^[-â€“â€”.]+$/.test(t) && !/^#(N\/A|DIV\/0!|REF!|VALUE!|NAME\?|NUM!|NULL!)$/i.test(t); };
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
function one(sql, binds) { var r = q(sql, binds); r.next(); return r.getColumnValue(1); }
function lit(t) { return "'" + String(t).replace(/'/g, "''") + "'"; }
// 15-Dec-2026: the share copy keeps dates as text ("2026-06-21T00:00:00"). A column whose filled cells are all such dates
// becomes a real DATE (Pulse shows and filters it as a date); in any other column a date cell reads like Pulse's own dates
// ("21-Jun-2026", with " 14:30" when it has a time), so one report never shows two date styles.
var MIDNIGHT_RE = '^[0-9]{4}-[0-9]{2}-[0-9]{2}T00:00:00([.]0+)?Z?$';
var ISO_RE = '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([.][0-9]+)?Z?$';
function dateCols(id, headerLast) {
  var r = q("select c.index from " + ROWS + " r, lateral flatten(input => r.CELLS) c where r.SHEET_ID = ? and r.ROW_NO > ? " +
            "and trim(c.value::varchar) <> '' group by 1 having count_if(not regexp_like(trim(c.value::varchar), '" + MIDNIGHT_RE + "')) = 0",
            [id, headerLast]);
  var out = {};
  while (r.next()) out[r.getColumnValue(1)] = true;
  return out;
}
function colExpr(j, isDate, name) {
  var v = 'CELLS[' + j + ']::varchar';
  if (isDate) return 'try_to_date(left(trim(' + v + '), 10)) as "' + name + '"';
  return "case when regexp_like(trim(" + v + "), '" + MIDNIGHT_RE + "') then to_char(try_to_date(left(trim(" + v + "), 10)), 'DD-Mon-YYYY') " +
         "when regexp_like(trim(" + v + "), '" + ISO_RE + "') then to_char(try_to_timestamp_ntz(left(trim(" + v + "), 19)), 'DD-Mon-YYYY HH24:MI') " +
         "else " + v + ' end as "' + name + '"';
}
var REG = 'V2RETAIL.PULSE.SHARE_AUTO_SHEET', ROWS = 'V2RETAIL.PULSE.SHARE_AUTO_ROWS', RAW = 'V2RETAIL.BRONZE.DEPT_DASHBOARD_RAW';
// Departments whose share copies get auto views, and the view-name prefix of each. LOSS PREVENTION is deliberately NOT here
// (18-Dec-2026): its workbooks hold DVR passwords and Aadhaar/PAN numbers, so its reports come from the cleaned BRONZE.LP_*
// tables (lp_master_tracker_sf.sql) through PULSE.V_LP_* views instead. LP_ROOT / LPM_ stay only for REL_FILE of old rows.
var DEPTS = "'PROJECT', 'PROJECT PLANNING'";
var PREFIX = {'PROJECT': 'PRM_', 'PROJECT PLANNING': 'PLM_', 'LOSS PREVENTION': 'LPM_'};
var LP_ROOT = "'LOSS PRIVINTION DATA FOR THE SNOW FLAK' || chr(92)";
var out = {registered: 0, rows_rebuilt: false, created: 0, empty: 0, errors: []};
// 1. register share sheets not seen before; "covered" = an existing SILVER VW_PRM_* / VW_PLM_* view already reads that file + sheet
var ins = q(
  "insert into " + REG + " (SHEET_ID, DEPT, FILE_PATH, REL_FILE, FILE_NAME, SHEET_NAME, RESULT, FIRST_SEEN) " +
  "with s as (select DEPT, FILE_PATH, any_value(FILE_NAME) FILE_NAME, trim(SHEET_NAME) SHEET_NAME from " + RAW +
  "  where DEPT in (" + DEPTS + ") group by 1, 2, 4), " +
  "n as (select s.*, md5(coalesce(DEPT, '') || '|' || coalesce(FILE_PATH, '') || '|' || coalesce(SHEET_NAME, '')) SHEET_ID, " +
  "  case DEPT when 'PROJECT' then nullif(position('00 - PROJECT (SURINDER)' || chr(92) in FILE_PATH), 0) + 24 " +
  "            when 'PROJECT PLANNING' then nullif(position('04-PROJECT PLANNING' || chr(92) in FILE_PATH), 0) + 20 " +
  "            else nullif(position(" + LP_ROOT + " in upper(FILE_PATH)), 0) + length(" + LP_ROOT + ") end AT_ from s " +
  "  where not exists (select 1 from " + REG + " g where g.SHEET_ID = md5(coalesce(s.DEPT, '') || '|' || coalesce(s.FILE_PATH, '') || '|' || coalesce(s.SHEET_NAME, '')))), " +
  "v as (select view_definition d from V2RETAIL.INFORMATION_SCHEMA.VIEWS where table_schema = 'SILVER' " +
  "  and (table_name like 'VW_PRM%' or table_name like 'VW_PLM%')) " +
  "select SHEET_ID, DEPT, FILE_PATH, iff(AT_ is null, null, substr(FILE_PATH, AT_)), FILE_NAME, SHEET_NAME, " +
  "  case when AT_ is null then 'skipped' " +
  "       when exists (select 1 from v where contains(v.d, replace(n.FILE_PATH, chr(92), chr(92) || chr(92)) || '''') " +
  "                    and contains(v.d, '''' || n.SHEET_NAME || '''')) then 'covered' else 'pending' end, " +
  "  convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz from n");
ins.next();
out.registered = ins.getColumnValue(1);
out.pending = one("select count(*) from " + REG + " where RESULT = 'pending'");
// 2. keep only the newest copy of every tracked sheet in ROWS; rebuilt only when the share copy brought something new
var stale = one("select coalesce(max(LOADED_AT) > (select max(LOADED_AT) from " + ROWS + "), true) from " + RAW +
                " where DEPT in (" + DEPTS + ")");
var missing = one("select count(*) from " + REG + " g where g.RESULT = 'pending' and not exists (select 1 from " + ROWS + " r where r.SHEET_ID = g.SHEET_ID)");
if (stale || missing > 0) {
  q("insert overwrite into " + ROWS + " select g.SHEET_ID, r.ROW_NUM, r.CELLS, r.FILE_MODIFIED, r.SNAPSHOT_DATE, r.LOADED_AT " +
    "from " + RAW + " r join " + REG + " g on r.DEPT = g.DEPT and r.FILE_PATH = g.FILE_PATH and trim(r.SHEET_NAME) = g.SHEET_NAME " +
    "where g.RESULT in ('pending', 'created') " +
    "qualify dense_rank() over (partition by g.SHEET_ID order by r.SNAPSHOT_DATE desc, r.FILE_MODIFIED desc, r.LOADED_AT desc) = 1 " +
    "order by g.SHEET_ID, r.ROW_NUM");
  out.rows_rebuilt = true;
}
// 3. one view per pending sheet (header found like the upload views), at most MAX_NEW per run
var pend = q("select g.SHEET_ID, g.DEPT, g.FILE_NAME, g.SHEET_NAME, to_json(object_agg(iff(r.ROW_NO <= 8, r.ROW_NO::varchar, null), r.CELLS)), " +
  "max(array_size(r.CELLS)), max(iff(array_size(array_compact(r.CELLS)) > 0, r.ROW_NO, 0)) " +
  "from " + REG + " g left join " + ROWS + " r on r.SHEET_ID = g.SHEET_ID where g.RESULT = 'pending' " +
  "group by 1, 2, 3, 4 order by 2, 3, 4 limit " + Math.max(1, Math.floor(MAX_NEW)));
while (pend.next()) {
  var id = pend.getColumnValue(1), dept = pend.getColumnValue(2), file = pend.getColumnValue(3), sheet = pend.getColumnValue(4);
  try {
    var top = JSON.parse(pend.getColumnValue(5) || '{}'), width = pend.getColumnValue(6) || 0, lastFilled = pend.getColumnValue(7) || 0;
    var rows = [];
    for (var i = 0; i < 8; i++) rows[i] = (top[String(i + 1)] || []).map(function (c) { return c == null ? '' : String(c); });
    var d = detectHeader(rows[0], rows.slice(1, 7));
    var headerLast = d.dataStart;            // candidate k is share row k + 1, so data starts after row dataStart
    if (lastFilled <= headerLast) {
      q("update " + REG + " set RESULT = 'empty', HEADER_LAST = ?, UPDATED_AT = convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz where SHEET_ID = ?", [headerLast, id]);
      out.empty++;
      continue;
    }
    var ncol = width;
    for (var j = 0; j < d.names.length; j++) if (d.names[j]) ncol = Math.max(ncol, j + 1);
    var names = sqlNames(d.names, ncol), cols = [];
    var dates = dateCols(id, headerLast);
    for (var j = 0; j < ncol; j++) cols.push(colExpr(j, !!dates[j], names[j]));
    var stem = String(file).replace(/\.[^.]+$/, '');
    var view = 'V2RETAIL.PULSE.V_SHA_' + PREFIX[dept] + ident(stem).slice(0, 50) + '__' +
               ident(sheet).slice(0, 30) + '_' + id.slice(0, 6).toUpperCase();
    var owner = one("select max(SHEET_ID) from " + REG + " where VIEW_NAME = ? and SHEET_ID <> ?", [view, id]);
    if (owner) throw new Error("view name " + view + " already belongs to sheet " + owner);
    q("create or replace view " + view + " comment = " +
      lit(dept + ' share file "' + file + '", sheet "' + sheet + '" (auto, 10_share_auto_views.sql)') +
      " as select ROW_NO, " + cols.join(', ') + ", FILE_MODIFIED as LAST_REFRESHED from " + ROWS +
      " where SHEET_ID = " + lit(id) + " and ROW_NO > " + headerLast + " and array_size(array_compact(CELLS)) > 0");
    q("grant select on view " + view + " to role PULSE_SVC_ROLE");
    q("update " + REG + " set RESULT = 'created', VIEW_NAME = ?, HEADER_LAST = ?, NCOL = ?, DATA_ROWS = (select count(*) from " + ROWS +
      " where SHEET_ID = ? and ROW_NO > ? and array_size(array_compact(CELLS)) > 0), UPDATED_AT = convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz where SHEET_ID = ?",
      [view, headerLast, ncol, id, headerLast, id]);
    out.created++;
  } catch (e) {
    q("update " + REG + " set RESULT = 'error', DETAIL = ?, UPDATED_AT = convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz where SHEET_ID = ?", [String(e).slice(0, 500), id]);
    out.errors.push(file + ' / ' + sheet + ': ' + String(e).slice(0, 120));
  }
}
out.pending_left = one("select count(*) from " + REG + " where RESULT = 'pending'");
return out;

$$;

create or replace task V2RETAIL.PULSE.TASK_SHARE_AUTO_VIEWS
  warehouse = V2_WH
  schedule = 'USING CRON 40 * * * * Asia/Kolkata'
  comment = 'Share files -> V2Pulse views, hourly at :40 (10_share_auto_views.sql)'
as call V2RETAIL.PULSE.SP_SHARE_AUTO_VIEWS(400);

alter task V2RETAIL.PULSE.TASK_SHARE_AUTO_VIEWS resume;

-- One-off, run 15-Dec-2026 right after the first call (476 sheets): inside the procedure only DATA_PLATFORM_ADMIN is
-- active and Snowflake hides the text of SILVER views owned by other roles, so the procedure cannot see that a sheet is
-- covered. The sheets of 15-Dec were marked from a session with all roles; later files are new by definition, and the
-- V2Pulse job also skips a sheet whose title already sits in its folder.
-- update V2RETAIL.PULSE.SHARE_AUTO_SHEET g set RESULT = 'covered'
--  where g.RESULT = 'pending' and exists (select 1 from V2RETAIL.INFORMATION_SCHEMA.VIEWS v
--    where v.table_schema = 'SILVER' and (v.table_name like 'VW_PRM%' or v.table_name like 'VW_PLM%')
--      and contains(v.view_definition, replace(g.FILE_PATH, chr(92), chr(92) || chr(92)) || '''')
--      and contains(v.view_definition, '''' || g.SHEET_NAME || ''''));
--
-- 18-Dec-2026 (afternoon): LOSS PREVENTION taken out of DEPTS again. Re-run only the "create or replace procedure" above;
-- table, grants and task are unchanged, and Project / Project Planning behave exactly as before. No LOSS PREVENTION sheet was
-- ever registered (the copier had not loaded that share yet), so there is nothing to drop. Check after deploying:
--   select count(*) from V2RETAIL.PULSE.SHARE_AUTO_SHEET where DEPT = 'LOSS PREVENTION';   -- 0
--
-- Check:  call V2RETAIL.PULSE.SP_SHARE_AUTO_VIEWS(400);
--         select RESULT, count(*) from V2RETAIL.PULSE.SHARE_AUTO_SHEET group by 1;
-- Undo:   alter task V2RETAIL.PULSE.TASK_SHARE_AUTO_VIEWS suspend; drop task V2RETAIL.PULSE.TASK_SHARE_AUTO_VIEWS;
--         drop procedure V2RETAIL.PULSE.SP_SHARE_AUTO_VIEWS(float);
--         the views: select VIEW_NAME from V2RETAIL.PULSE.SHARE_AUTO_SHEET where RESULT = 'created'  (drop each);
--         then drop table V2RETAIL.PULSE.SHARE_AUTO_ROWS; drop table V2RETAIL.PULSE.SHARE_AUTO_SHEET;
