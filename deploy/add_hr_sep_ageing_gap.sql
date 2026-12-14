set client_encoding = 'UTF8';
-- 14-Dec-2026 (Pinku): Reports > HR > ATTENDANCE > LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT - a new sub-folder, as its
-- siblings (LOC._ABSENT TD/MTD GAP REPORT ...), holding "<NAME> - Dashboard" (sort 10) and the report (sort 20). The report links
-- to the master /masters/view/hr-sep-ageing-gap, shown as the Excel-format grid hr-gap-sepage (pulse/modules/mis_hr_gap_explorers.py,
-- pulse/static/assets/pulse-misxl.js) over V2RETAIL.PULSE.HR_SEP_AGEING_GAP.
-- Run AFTER snowflake/hr-attendance/07_hr_sep_ageing_gap.sql has created the table and the code is deployed.
-- Idempotent (re-running changes nothing). Undo: the block at the end.
do $$
declare
  root  uuid := '94365dac-8384-42ad-8d9a-3e39bd9656f4';   -- HR > ATTENDANCE
  nm    text := 'LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT';
  fid   uuid;
  rid   uuid;
begin
  if not exists (select 1 from nav.folder where id = root and not is_archived) then
    raise exception 'HR > ATTENDANCE folder % not found', root;
  end if;

  select id into fid from nav.folder where parent_id = root and name = nm and not is_archived;
  if fid is null then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, description, sort_order, audience_roles, path, is_archived)
    select fid, f.tree, f.section, root, nm, '',
           (select coalesce(max(sort_order), 0) + 10 from nav.folder where parent_id = root and not is_archived),
           '{}', f.path || fid::text || '/', false
      from nav.folder f where f.id = root;
  end if;

  -- the master the link opens (/masters/view/hr-sep-ageing-gap); pulse-misxl.js shows the Excel grid in it
  insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort,
                          scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)
  values ('hr-sep-ageing-gap', nm,
          'One row per employee separated in HRMS from the 1st of last month, 4 or more days after the last punch (format LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT, sheet SEPARATION-PEND): location, employee, DOJ, DOL, department, sub-department, designation, SEPERATION DATE (the day HR marked the employee inactive), L.PUNCH DATE (last valid punch) and AGEING = SEPERATION DATE - L.PUNCH DATE in days. RCA / ATR / HR REMARKS are filled by HR and are blank here (not in HRMS).',
          'department', 'HR', 'HR / Data Platform', 'V2RETAIL.PULSE.HR_SEP_AGEING_GAP',
          $json$[
            {"name": "LOC_CD", "label": "LOC CD", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_NM", "label": "LOC NM", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_TYPE", "label": "LOC TYPE", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "OLD_NEW", "label": "STATS OLD/NEW", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "EMP_CODE", "label": "EMP CODE", "type": "text", "key": true, "searchable": true, "filterable": true, "hidden": false},
            {"name": "EMP_NM", "label": "EMP NM", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "DOJ", "label": "DOJ", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "DOL", "label": "DOL", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "DEPT", "label": "DEPT.", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "SUB_DEPT", "label": "SUB.-DEPT.", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "DESGN", "label": "DESGN.", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "EMP_STATUS", "label": "EMP. STATUS (ACT/INACT)", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "SEP_DATE", "label": "SEPERATION DATE", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "L_PUNCH_DATE", "label": "L.PUNCH DATE", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "AGEING", "label": "L.PUNCH VS. SEPERATION AGEING", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "AGEING_BUCKET", "label": "AGEING BUCKET", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "RCA", "label": "RCA", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "ATR", "label": "ATR", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "HR_REMARKS", "label": "HR REMARKS", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "REPORT_DATE", "label": "REPORT DATE", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false}
          ]$json$::jsonb,
          'EMP_CODE', null, 'internal',
          'Stored copy refreshed 09:30 and 15:30 IST from HRMS. Separations from the 1st of last month, ageing 4+ days.', 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'separation', 'last punch', 'ageing', 'snowflake'], 600)
  on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    columns = excluded.columns, default_sort = excluded.default_sort, refresh_note = excluded.refresh_note, tags = excluded.tags,
    status = 'live', updated_at = now();

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, status, audience_roles, tags)
  values ('HR-SEP-AGEING-GAP-RPT', nm,
          'Employees separated in HRMS 4 or more days after their last punch, in the Excel format LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT: LOC CD / NM / TYPE, STATS OLD/NEW, EMP CODE / NM, DOJ, DOL, DEPT., SUB.-DEPT., DESGN., SEPERATION DATE, L.PUNCH DATE, AGEING, RCA / ATR / HR REMARKS for the HR team. From PULSE.HR_SEP_AGEING_GAP (V2 Parivar HRMS).',
          'department', 'HR', 'HR / Data Platform', 'link', 'https://v2pulse.v2retail.com/masters/view/hr-sep-ageing-gap', 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'separation', 'ageing', 'live'])
  on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url,
    status = 'live', updated_at = now()
  returning id into rid;

  if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, title, sort_order) values (fid, 'report', rid, nm, 20);
  end if;
end $$;

-- "<NAME> - Dashboard": BI dataset hr_sep_ageing_gap + BI report (KPIs, ageing buckets, location types, departments,
-- designations, locations, employee table) + its link first in the folder.
do $$
declare
  root  uuid := '94365dac-8384-42ad-8d9a-3e39bd9656f4';
  nm    text := 'LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT';
  fid   uuid;
  bid   uuid;
  rid   uuid;
begin
  select id into fid from nav.folder where parent_id = root and name = nm and not is_archived;
  if fid is null then raise exception 'folder % not found - run the block above first', nm; end if;

  insert into bi.dataset (code, name, description, source_object, dimensions, measures, refresh_note, status, audience_roles, cache_seconds)
  values ('hr_sep_ageing_gap', 'HR - Last punch vs separation ageing gap',
          'Dashboard data. Employees separated in HRMS from the 1st of last month, 4 or more days after the last punch, from Snowflake (PULSE.HR_SEP_AGEING_GAP). AGEING = separation date (marked inactive) - last punch date, in days.',
          'V2RETAIL.PULSE.HR_SEP_AGEING_GAP',
          $json$[{"col": "SEP_DATE", "key": "sep_date", "type": "date", "group": "Time", "label": "Separation date"},
                 {"col": "LOC_CD", "key": "loc", "type": "text", "group": "Location", "label": "LOC CD"},
                 {"col": "LOC_NM", "key": "loc_nm", "type": "text", "group": "Location", "label": "LOC NM"},
                 {"col": "LOC_TYPE", "key": "loc_type", "type": "text", "group": "Location", "label": "LOC TYPE"},
                 {"col": "OLD_NEW", "key": "old_new", "type": "text", "group": "Location", "label": "STATS OLD/NEW"},
                 {"col": "AGEING_BUCKET", "key": "bucket", "type": "text", "group": "Ageing", "label": "Ageing bucket"},
                 {"col": "DEPT", "key": "dept", "type": "text", "group": "Employee", "label": "DEPT."},
                 {"col": "SUB_DEPT", "key": "sub_dept", "type": "text", "group": "Employee", "label": "SUB.-DEPT."},
                 {"col": "DESGN", "key": "desgn", "type": "text", "group": "Employee", "label": "DESGN."},
                 {"col": "EMP_CODE", "key": "emp", "type": "text", "group": "Employee", "label": "EMP CODE"},
                 {"col": "EMP_NM", "key": "emp_nm", "type": "text", "group": "Employee", "label": "EMP NM"},
                 {"col": "L_PUNCH_DATE", "key": "lpunch", "type": "text", "group": "Employee", "label": "L.PUNCH DATE"}]$json$::jsonb,
          $json$[{"agg": "count_distinct", "col": "EMP_CODE", "key": "emps", "label": "Employees", "format": "num", "time_agg": "sum"},
                 {"agg": "avg", "col": "AGEING", "key": "avg_age", "label": "Avg ageing (days)", "format": "num"},
                 {"agg": "max", "col": "AGEING", "key": "max_age", "label": "Max ageing (days)", "format": "num"},
                 {"agg": "sum", "col": "AGEING", "key": "age_days", "label": "Ageing days", "format": "num", "time_agg": "sum"},
                 {"agg": "count_distinct", "col": "LOC_CD", "key": "locs", "label": "Locations", "format": "num", "time_agg": "last"}]$json$::jsonb,
          'Stored copy refreshed 09:30 and 15:30 IST from HRMS.', 'live', array['HR', 'PORTAL_ADMIN'], 600)
  on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    dimensions = excluded.dimensions, measures = excluded.measures, refresh_note = excluded.refresh_note, status = 'live', updated_at = now();

  select id into bid from bi.report where name = nm || ' - Dashboard' and visibility = 'library';
  if bid is null then
    insert into bi.report (visibility, name, description, category, dataset_code, definition, status, audience_roles)
    values ('library', nm || ' - Dashboard', nm || ' - Dashboard. Employees separated in HRMS 4+ days after their last punch (PULSE.HR_SEP_AGEING_GAP). AGEING = separation date - last punch date.',
            'HR', 'hr_sep_ageing_gap', '{}'::jsonb, 'published', array['HR', 'PORTAL_ADMIN'])
    returning id into bid;
  end if;
  update bi.report set updated_at = now(), definition = $json${"pages": [
    {"id": "p1", "name": "Summary", "slicers": [{"dim": "loc_type"}, {"dim": "bucket"}, {"dim": "dept"}], "visuals": [
      {"h": 2, "w": 3, "x": 0, "y": 0, "id": "v1", "dims": [], "type": "kpi", "title": "Employees separated late", "measures": ["emps"]},
      {"h": 2, "w": 3, "x": 3, "y": 0, "id": "v2", "dims": [], "type": "kpi", "title": "Locations", "measures": ["locs"]},
      {"h": 2, "w": 3, "x": 6, "y": 0, "id": "v3", "dims": [], "type": "kpi", "title": "Avg ageing (days)", "measures": ["avg_age"]},
      {"h": 2, "w": 3, "x": 9, "y": 0, "id": "v4", "dims": [], "type": "kpi", "title": "Max ageing (days)", "measures": ["max_age"]},
      {"h": 6, "w": 4, "x": 0, "y": 2, "id": "v5", "dims": ["bucket"], "sort": {"by": "bucket", "dir": "asc"}, "type": "bar", "limit": 10, "title": "Employees by ageing bucket", "measures": ["emps"]},
      {"h": 6, "w": 4, "x": 4, "y": 2, "id": "v6", "dims": ["loc_type"], "type": "donut", "limit": 10, "title": "Employees by LOC TYPE", "measures": ["emps"]},
      {"h": 6, "w": 4, "x": 8, "y": 2, "id": "v7", "dims": ["desgn"], "sort": {"by": "emps", "dir": "desc"}, "type": "bar", "limit": 10, "title": "Top 10 designations - employees", "measures": ["emps"]},
      {"h": 6, "w": 12, "x": 0, "y": 8, "id": "v8", "dims": ["sep_date"], "type": "line", "limit": 100, "title": "Separations by date (marked inactive in HRMS)", "measures": ["emps", "avg_age"]},
      {"h": 7, "w": 12, "x": 0, "y": 14, "id": "v9", "dims": ["loc_nm"], "sort": {"by": "emps", "dir": "desc"}, "type": "bar", "limit": 20, "title": "Top 20 locations - employees separated late", "measures": ["emps"]},
      {"h": 6, "w": 12, "x": 0, "y": 21, "id": "v10", "dims": ["dept", "sub_dept"], "sort": {"by": "emps", "dir": "desc"}, "type": "table", "limit": 2000, "title": "DEPT. / SUB.-DEPT. wise", "measures": ["emps", "locs", "avg_age", "max_age"]}]},
    {"id": "p2", "name": "Employee wise", "slicers": [{"dim": "loc_type"}, {"dim": "loc"}, {"dim": "bucket"}, {"dim": "dept"}, {"dim": "desgn"}], "visuals": [
      {"h": 14, "w": 12, "x": 0, "y": 0, "id": "v11", "dims": ["loc", "loc_nm", "emp", "emp_nm", "desgn", "sep_date", "lpunch"], "sort": {"by": "max_age", "dir": "desc"}, "type": "table", "limit": 3000, "title": "LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT - highest ageing first", "measures": ["max_age"]}]}]}$json$::jsonb
   where id = bid;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, status, audience_roles, tags)
  values ('HR-SEP-AGEING-GAP-DASH', nm || ' - Dashboard',
          nm || ' - Dashboard. Employees separated in HRMS 4 or more days after their last punch (PULSE.HR_SEP_AGEING_GAP): by ageing bucket, location type, department, designation and location.',
          'department', 'HR', 'HR / Data Platform', 'link', 'https://v2pulse.v2retail.com/reports/dynamic/' || bid, 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'separation', 'ageing', 'dashboard'])
  on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url, status = 'live', updated_at = now()
  returning id into rid;

  if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, title, sort_order) values (fid, 'report', rid, nm || ' - Dashboard', 10);
  end if;
end $$;

-- Check:
-- select f.name, i.title, i.sort_order, r.url from nav.folder f join nav.item i on i.folder_id = f.id join rpt.report r on r.id = i.report_id
--  where f.parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and f.name = 'LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT';
--
-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where code in ('HR-SEP-AGEING-GAP-RPT', 'HR-SEP-AGEING-GAP-DASH'));
-- delete from rpt.report where code in ('HR-SEP-AGEING-GAP-RPT', 'HR-SEP-AGEING-GAP-DASH');
-- delete from bi.report where name = 'LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT - Dashboard'; delete from bi.dataset where code = 'hr_sep_ageing_gap';
-- delete from mst.master where code = 'hr-sep-ageing-gap';
-- update nav.folder set is_archived = true where parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and name = 'LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT';
