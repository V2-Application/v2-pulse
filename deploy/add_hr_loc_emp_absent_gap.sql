set client_encoding = 'UTF8';
-- 11-Dec-2026 (Pinku): Reports > HR > ATTENDANCE > LOC_EMP._TD/MTD ABSENT GAP REPORT - a new sub-folder, as its siblings
-- (LOC._ABSENT TD/MTD GAP REPORT ...), holding "<NAME> - Dashboard" (sort 10) and the report (sort 20). The report links to the
-- master /masters/view/hr-loc-emp-absent-gap, shown as the Excel-format grid hr-gap-empabs (pulse/modules/mis_hr_gap_explorers.py,
-- pulse/static/assets/pulse-misxl.js) over V2RETAIL.PULSE.HR_LOC_EMP_ABSENT_GAP.
-- Run AFTER snowflake/hr-attendance/05_hr_loc_emp_absent_gap.sql has created the table and the code is deployed.
-- Idempotent (re-running changes nothing). Undo: the block at the end.
do $$
declare
  root  uuid := '94365dac-8384-42ad-8d9a-3e39bd9656f4';   -- HR > ATTENDANCE
  nm    text := 'LOC_EMP._TD/MTD ABSENT GAP REPORT';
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

  -- the master the link opens (/masters/view/hr-loc-emp-absent-gap); pulse-misxl.js shows the Excel grid in it
  insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort,
                          scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)
  values ('hr-loc-emp-absent-gap', nm,
          'One row per active employee absent at least once this attendance month (format LOC_EMP._TD/MTD ABSENT GAP REPORT, sheet EMP.-WISE): location, employee, department, sub-department, designation, DOJ, TD = absent on the report date (yesterday), MTD = absent days from the 26th to the report date. Location ID logins (employee code = location code) are left out, as in the Excel. ATR / HR REMARKS are filled by HR and are blank here (not in HRMS).',
          'department', 'HR', 'HR / Data Platform', 'V2RETAIL.PULSE.HR_LOC_EMP_ABSENT_GAP',
          $json$[
            {"name": "LOC_CD", "label": "LOC CD", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_NM", "label": "LOC NM", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_TYPE", "label": "LOC TYPE", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "ST_STATUS", "label": "ST-STATUS", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "EMP_CODE", "label": "EMP CODE", "type": "text", "key": true, "searchable": true, "filterable": true, "hidden": false},
            {"name": "EMP_NM", "label": "EMP-NM", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "DEPT", "label": "DEPT.", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "SUB_DEPT", "label": "SUB.-DEPT.", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "DESGN", "label": "DESGN.", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "DOJ", "label": "DOJ", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "TD", "label": "TD", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "MTD", "label": "MTD", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "ATR", "label": "ATR", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "HR_REMARKS", "label": "HR REMARKS", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "REPORT_DATE", "label": "REPORT DATE", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "MTD_FROM", "label": "MTD FROM", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false}
          ]$json$::jsonb,
          'LOC_CD', null, 'internal',
          'Stored copy refreshed 09:30 and 15:30 IST from HRMS. Report date = yesterday, MTD from the 26th.', 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'absent', 'employee', 'snowflake'], 600)
  on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    columns = excluded.columns, default_sort = excluded.default_sort, refresh_note = excluded.refresh_note, tags = excluded.tags,
    status = 'live', updated_at = now();

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, status, audience_roles, tags)
  values ('HR-LOC-EMP-ABSENT-GAP-RPT', nm,
          'One row per active employee absent at least once this attendance month, in the Excel format LOC_EMP._TD/MTD ABSENT GAP REPORT: LOC CD / NM / TYPE, ST-STATUS, EMP CODE / NM, DEPT., SUB.-DEPT., DESGN., DOJ, ABSENT TD (report date = yesterday) and MTD (from the 26th), ATR / HR REMARKS for the HR team. From PULSE.HR_LOC_EMP_ABSENT_GAP (V2 Parivar HRMS).',
          'department', 'HR', 'HR / Data Platform', 'link', 'https://v2pulse.v2retail.com/masters/view/hr-loc-emp-absent-gap', 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'absent', 'employee', 'live'])
  on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url,
    status = 'live', updated_at = now()
  returning id into rid;

  if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, title, sort_order) values (fid, 'report', rid, nm, 20);
  end if;
end $$;

-- "<NAME> - Dashboard": BI dataset hr_loc_emp_absent_gap + BI report (KPIs, donuts, top locations / departments /
-- designations, employee table) + its link first in the folder.
do $$
declare
  root  uuid := '94365dac-8384-42ad-8d9a-3e39bd9656f4';
  nm    text := 'LOC_EMP._TD/MTD ABSENT GAP REPORT';
  fid   uuid;
  bid   uuid;
  rid   uuid;
begin
  select id into fid from nav.folder where parent_id = root and name = nm and not is_archived;
  if fid is null then raise exception 'folder % not found - run the block above first', nm; end if;

  insert into bi.dataset (code, name, description, source_object, dimensions, measures, refresh_note, status, audience_roles, cache_seconds)
  values ('hr_loc_emp_absent_gap', 'HR - Employee absent TD/MTD gap',
          'Dashboard data. Active employees absent at least once this attendance month, from HRMS in Snowflake (PULSE.HR_LOC_EMP_ABSENT_GAP). TD = report date (yesterday), MTD = from the 26th (attendance month).',
          'V2RETAIL.PULSE.HR_LOC_EMP_ABSENT_GAP',
          $json$[{"col": "REPORT_DATE", "key": "report_date", "type": "date", "group": "Time", "label": "Report date"},
                 {"col": "LOC_CD", "key": "loc", "type": "text", "group": "Location", "label": "LOC CD"},
                 {"col": "LOC_NM", "key": "loc_nm", "type": "text", "group": "Location", "label": "LOC NM"},
                 {"col": "LOC_TYPE", "key": "loc_type", "type": "text", "group": "Location", "label": "LOC TYPE"},
                 {"col": "ST_STATUS", "key": "st_status", "type": "text", "group": "Location", "label": "ST-STATUS"},
                 {"col": "DEPT", "key": "dept", "type": "text", "group": "Employee", "label": "DEPT."},
                 {"col": "SUB_DEPT", "key": "sub_dept", "type": "text", "group": "Employee", "label": "SUB.-DEPT."},
                 {"col": "DESGN", "key": "desgn", "type": "text", "group": "Employee", "label": "DESGN."},
                 {"col": "EMP_CODE", "key": "emp", "type": "text", "group": "Employee", "label": "EMP CODE"},
                 {"col": "EMP_NM", "key": "emp_nm", "type": "text", "group": "Employee", "label": "EMP-NM"}]$json$::jsonb,
          $json$[{"agg": "count_distinct", "col": "EMP_CODE", "key": "emps", "label": "Employees absent MTD", "format": "num", "time_agg": "last"},
                 {"agg": "sum", "col": "TD", "key": "td", "label": "TD absent", "format": "num", "time_agg": "sum"},
                 {"agg": "sum", "col": "MTD", "key": "mtd", "label": "MTD absent days", "format": "num", "time_agg": "sum"},
                 {"agg": "ratio", "col": null, "den": "emps", "key": "mtd_per_emp", "num": "mtd", "label": "MTD days per employee", "format": "num"},
                 {"agg": "count_distinct", "col": "LOC_CD", "key": "locs", "label": "Locations", "format": "num", "time_agg": "last"}]$json$::jsonb,
          'Stored copy refreshed 09:30 and 15:30 IST from HRMS.', 'live', array['HR', 'PORTAL_ADMIN'], 600)
  on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    dimensions = excluded.dimensions, measures = excluded.measures, refresh_note = excluded.refresh_note, status = 'live', updated_at = now();

  select id into bid from bi.report where name = nm || ' - Dashboard' and visibility = 'library';
  if bid is null then
    insert into bi.report (visibility, name, description, category, dataset_code, definition, status, audience_roles)
    values ('library', nm || ' - Dashboard', nm || ' - Dashboard. Employees absent this attendance month from HRMS (PULSE.HR_LOC_EMP_ABSENT_GAP). TD = report date (yesterday), MTD = from the 26th (attendance month).',
            'HR', 'hr_loc_emp_absent_gap', '{}'::jsonb, 'published', array['HR', 'PORTAL_ADMIN'])
    returning id into bid;
  end if;
  update bi.report set updated_at = now(), definition = $json${"pages": [
    {"id": "p1", "name": "Summary", "slicers": [{"dim": "loc_type"}, {"dim": "st_status"}, {"dim": "dept"}], "visuals": [
      {"h": 2, "w": 3, "x": 0, "y": 0, "id": "v1", "dims": [], "type": "kpi", "title": "Employees absent MTD", "measures": ["emps"]},
      {"h": 2, "w": 3, "x": 3, "y": 0, "id": "v2", "dims": [], "type": "kpi", "title": "Locations", "measures": ["locs"]},
      {"h": 2, "w": 2, "x": 6, "y": 0, "id": "v3", "dims": [], "type": "kpi", "title": "TD absent", "measures": ["td"]},
      {"h": 2, "w": 2, "x": 8, "y": 0, "id": "v4", "dims": [], "type": "kpi", "title": "MTD absent days", "measures": ["mtd"]},
      {"h": 2, "w": 2, "x": 10, "y": 0, "id": "v5", "dims": [], "type": "kpi", "title": "MTD days per employee", "measures": ["mtd_per_emp"]},
      {"h": 6, "w": 4, "x": 0, "y": 2, "id": "v6", "dims": ["loc_type"], "type": "donut", "limit": 10, "title": "TD absent by LOC TYPE", "measures": ["td"]},
      {"h": 6, "w": 4, "x": 4, "y": 2, "id": "v7", "dims": ["dept"], "type": "donut", "limit": 10, "title": "MTD absent days by DEPT.", "measures": ["mtd"]},
      {"h": 6, "w": 4, "x": 8, "y": 2, "id": "v8", "dims": ["desgn"], "sort": {"by": "td", "dir": "desc"}, "type": "bar", "limit": 10, "title": "Top 10 designations - TD absent", "measures": ["td"]},
      {"h": 7, "w": 12, "x": 0, "y": 8, "id": "v9", "dims": ["loc_nm"], "sort": {"by": "mtd", "dir": "desc"}, "type": "bar", "limit": 20, "title": "Top 20 locations - MTD absent days", "measures": ["mtd"]},
      {"h": 6, "w": 12, "x": 0, "y": 15, "id": "v10", "dims": ["dept", "sub_dept"], "sort": {"by": "mtd", "dir": "desc"}, "type": "table", "limit": 2000, "title": "DEPT. / SUB.-DEPT. wise", "measures": ["emps", "locs", "td", "mtd", "mtd_per_emp"]}]},
    {"id": "p2", "name": "Employee wise", "slicers": [{"dim": "loc_type"}, {"dim": "loc"}, {"dim": "dept"}, {"dim": "desgn"}], "visuals": [
      {"h": 14, "w": 12, "x": 0, "y": 0, "id": "v11", "dims": ["loc", "loc_nm", "emp", "emp_nm", "dept", "desgn"], "sort": {"by": "mtd", "dir": "desc"}, "type": "table", "limit": 2000, "title": "LOC_EMP._TD/MTD ABSENT GAP REPORT - most absent first", "measures": ["td", "mtd"]}]}]}$json$::jsonb
   where id = bid;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, status, audience_roles, tags)
  values ('HR-LOC-EMP-ABSENT-GAP-DASH', nm || ' - Dashboard',
          nm || ' - Dashboard. Employees absent this attendance month from HRMS in Snowflake (PULSE.HR_LOC_EMP_ABSENT_GAP): by location type, department, designation and location. TD = report date (yesterday), MTD = from the 26th (attendance month).',
          'department', 'HR', 'HR / Data Platform', 'link', 'https://v2pulse.v2retail.com/reports/dynamic/' || bid, 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'absent', 'employee', 'dashboard'])
  on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url, status = 'live', updated_at = now()
  returning id into rid;

  if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, title, sort_order) values (fid, 'report', rid, nm || ' - Dashboard', 10);
  end if;
end $$;

-- Check:
-- select f.name, i.title, i.sort_order, r.url from nav.folder f join nav.item i on i.folder_id = f.id join rpt.report r on r.id = i.report_id
--  where f.parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and f.name = 'LOC_EMP._TD/MTD ABSENT GAP REPORT';
--
-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where code in ('HR-LOC-EMP-ABSENT-GAP-RPT', 'HR-LOC-EMP-ABSENT-GAP-DASH'));
-- delete from rpt.report where code in ('HR-LOC-EMP-ABSENT-GAP-RPT', 'HR-LOC-EMP-ABSENT-GAP-DASH');
-- delete from bi.report where name = 'LOC_EMP._TD/MTD ABSENT GAP REPORT - Dashboard'; delete from bi.dataset where code = 'hr_loc_emp_absent_gap';
-- delete from mst.master where code = 'hr-loc-emp-absent-gap';
-- update nav.folder set is_archived = true where parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and name = 'LOC_EMP._TD/MTD ABSENT GAP REPORT';
