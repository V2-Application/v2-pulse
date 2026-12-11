set client_encoding = 'UTF8';
-- 11-Dec-2026 (Pinku): Reports > HR > ATTENDANCE > LOC._ABSENT TD/MTD GAP REPORT - a new sub-folder, as its siblings
-- (LOC._MIS PUNCH TD/MTD GAP REPORT ...), holding one link to the master /masters/view/hr-loc-absent-gap, shown as the Excel-format grid hr-gap-absent
-- (pulse/modules/mis_hr_gap_explorers.py) over V2RETAIL.PULSE.V_HR_LOC_ABSENT_GAP.
-- Run AFTER snowflake/hr-attendance/01_v_hr_loc_absent_gap.sql has created the view and the code is deployed.
-- Idempotent (re-running changes nothing). Undo: the block at the end.
do $$
declare
  root  uuid := '94365dac-8384-42ad-8d9a-3e39bd9656f4';   -- HR > ATTENDANCE
  fid   uuid;
  rid   uuid;
begin
  if not exists (select 1 from nav.folder where id = root and not is_archived) then
    raise exception 'HR > ATTENDANCE folder % not found', root;
  end if;

  select id into fid from nav.folder where parent_id = root and name = 'LOC._ABSENT TD/MTD GAP REPORT' and not is_archived;
  if fid is null then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, description, sort_order, audience_roles, path, is_archived)
    select fid, f.tree, f.section, root, 'LOC._ABSENT TD/MTD GAP REPORT', '',
           (select coalesce(max(sort_order), 0) + 10 from nav.folder where parent_id = root and not is_archived),
           '{}', f.path || fid::text || '/', false
      from nav.folder f where f.id = root;
  end if;

  -- the master the link opens (/masters/view/hr-loc-absent-gap), as its siblings; pulse-misxl.js shows the Excel grid in it
  insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort,
                          scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)
  values ('hr-loc-absent-gap', 'LOC._ABSENT TD/MTD GAP REPORT',
          'One row per location (format LOC._ABSENT TD/MTD GAP REPORT): ACT EMP. = active employees in HRMS, TD = employees absent on the report date (yesterday), DIFF = ACT EMP. - TD, MTD = absent employee-days from the 26th (attendance month) to the report date. ATR / RCA / HR REMARKS are filled by HR and are blank here (not in HRMS).',
          'department', 'HR', 'HR / Data Platform', 'V2RETAIL.PULSE.HR_LOC_ABSENT_GAP',
          $json$[
            {"name": "LOC_CD", "label": "LOC CD", "type": "text", "key": true, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_NM", "label": "LOC NM", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_TYPE", "label": "LOC TYPE", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_STATUS", "label": "LOC STATUS", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "ACT_EMP", "label": "ACT EMP.", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "TD", "label": "TD", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "DIFF", "label": "DIFF", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "MTD", "label": "MTD", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "ATR", "label": "ATR", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "RCA", "label": "RCA", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "HR_REMARKS", "label": "HR REMARKS", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "REPORT_DATE", "label": "REPORT DATE", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "MTD_FROM", "label": "MTD FROM", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false}
          ]$json$::jsonb,
          'LOC_CD', null, 'internal',
          'Follows the daily HRMS -> Snowflake sync (attendance status). Report date = yesterday, MTD from the 26th.', 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'absent', 'snowflake'], 600)
  on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    columns = excluded.columns, default_sort = excluded.default_sort, refresh_note = excluded.refresh_note, tags = excluded.tags,
    status = 'live', updated_at = now();

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, status, audience_roles, tags)
  values ('HR-LOC-ABSENT-GAP-RPT', 'LOC._ABSENT TD/MTD GAP REPORT',
          'One row per location in the Excel format LOC._ABSENT TD/MTD GAP REPORT: ACT EMP. = active employees in HRMS, TD = employees absent on the report date (yesterday), DIFF = ACT EMP. - TD, MTD = absent employee-days from the 26th (attendance month) to the report date. ATR / RCA / HR REMARKS for the HR team. LOC TYPE and LOC STATUS as in the MIS PUNCH report. From PULSE.V_HR_LOC_ABSENT_GAP (V2 Parivar HRMS).',
          'department', 'HR', 'HR / Data Platform', 'link', 'https://v2pulse.v2retail.com/masters/view/hr-loc-absent-gap', 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'absent', 'live'])
  on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url,
    status = 'live', updated_at = now()
  returning id into rid;

  if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, title, sort_order)
    values (fid, 'report', rid, 'LOC._ABSENT TD/MTD GAP REPORT', 10);
  end if;
end $$;

-- "<NAME> - Dashboard" as the sibling folders have it (11-Dec-2026, Pinku: "create report and dashboard also"): BI dataset
-- hr_loc_absent_gap + BI report (KPIs, donuts, top locations, LOC TYPE and location tables) + its link first in the folder,
-- the detail report second (sort 10 / 20 as LOC._MIS PUNCH TD/MTD GAP REPORT).
do $$
declare
  root  uuid := '94365dac-8384-42ad-8d9a-3e39bd9656f4';
  nm    text := 'LOC._ABSENT TD/MTD GAP REPORT';
  fid   uuid;
  bid   uuid;
  rid   uuid;
begin
  select id into fid from nav.folder where parent_id = root and name = nm and not is_archived;
  if fid is null then raise exception 'folder % not found - run the block above first', nm; end if;

  insert into bi.dataset (code, name, description, source_object, dimensions, measures, refresh_note, status, audience_roles, cache_seconds)
  values ('hr_loc_absent_gap', 'HR - Location absent TD/MTD gap',
          'Dashboard data. Absent employees per location from HRMS in Snowflake (PULSE.HR_LOC_ABSENT_GAP). TD = report date (yesterday), MTD = from the 26th (attendance month). TD % = TD / active employees.',
          'V2RETAIL.PULSE.HR_LOC_ABSENT_GAP',
          $json$[{"col": "REPORT_DATE", "key": "report_date", "type": "date", "group": "Time", "label": "Report date"},
                 {"col": "LOC_CD", "key": "loc", "type": "text", "group": "Location", "label": "LOC CD"},
                 {"col": "LOC_NM", "key": "loc_nm", "type": "text", "group": "Location", "label": "LOC NM"},
                 {"col": "LOC_TYPE", "key": "loc_type", "type": "text", "group": "Location", "label": "LOC TYPE"},
                 {"col": "LOC_STATUS", "key": "loc_status", "type": "text", "group": "Location", "label": "LOC STATUS"}]$json$::jsonb,
          $json$[{"agg": "sum", "col": "ACT_EMP", "key": "act", "label": "ACT EMP.", "format": "num", "time_agg": "sum"},
                 {"agg": "sum", "col": "TD", "key": "td", "label": "TD absent", "format": "num", "time_agg": "sum"},
                 {"agg": "sum", "col": "DIFF", "key": "diff", "label": "DIFF (ACT - TD)", "format": "num", "time_agg": "sum"},
                 {"agg": "sum", "col": "MTD", "key": "mtd", "label": "MTD absent", "format": "num", "time_agg": "sum"},
                 {"agg": "ratio", "col": null, "den": "act", "key": "td_pct", "num": "td", "label": "TD % of ACT EMP.", "format": "pct"},
                 {"agg": "ratio", "col": null, "den": "act", "key": "mtd_per_emp", "num": "mtd", "label": "MTD per employee", "format": "num"},
                 {"agg": "count_distinct", "col": "LOC_CD", "key": "locs", "label": "Locations", "format": "num", "time_agg": "last"}]$json$::jsonb,
          'Stored copy refreshed 09:30 and 15:30 IST from HRMS.', 'live', array['HR', 'PORTAL_ADMIN'], 600)
  on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    dimensions = excluded.dimensions, measures = excluded.measures, refresh_note = excluded.refresh_note, status = 'live', updated_at = now();

  select id into bid from bi.report where name = nm || ' - Dashboard' and visibility = 'library';
  if bid is null then
    insert into bi.report (visibility, name, description, category, dataset_code, definition, status, audience_roles)
    values ('library', nm || ' - Dashboard', nm || ' - Dashboard. Absent employees per location from HRMS (PULSE.HR_LOC_ABSENT_GAP). TD = report date (yesterday), MTD = from the 26th (attendance month). TD % = TD / active employees.',
            'HR', 'hr_loc_absent_gap', '{}'::jsonb, 'published', array['HR', 'PORTAL_ADMIN'])
    returning id into bid;
  end if;
  update bi.report set updated_at = now(), definition = $json${"pages": [
    {"id": "p1", "name": "Summary", "slicers": [{"dim": "loc_type"}, {"dim": "loc_status"}], "visuals": [
      {"h": 2, "w": 2, "x": 0, "y": 0, "id": "v1", "dims": [], "type": "kpi", "title": "ACT EMP.", "measures": ["act"]},
      {"h": 2, "w": 2, "x": 2, "y": 0, "id": "v2", "dims": [], "type": "kpi", "title": "Locations", "measures": ["locs"]},
      {"h": 2, "w": 2, "x": 4, "y": 0, "id": "v3", "dims": [], "type": "kpi", "title": "TD absent", "measures": ["td"]},
      {"h": 2, "w": 2, "x": 6, "y": 0, "id": "v4", "dims": [], "type": "kpi", "title": "TD % of ACT EMP.", "measures": ["td_pct"]},
      {"h": 2, "w": 2, "x": 8, "y": 0, "id": "v5", "dims": [], "type": "kpi", "title": "MTD absent", "measures": ["mtd"]},
      {"h": 2, "w": 2, "x": 10, "y": 0, "id": "v6", "dims": [], "type": "kpi", "title": "MTD per employee", "measures": ["mtd_per_emp"]},
      {"h": 6, "w": 4, "x": 0, "y": 2, "id": "v7", "dims": ["loc_type"], "type": "donut", "limit": 10, "title": "TD absent by LOC TYPE", "measures": ["td"]},
      {"h": 6, "w": 4, "x": 4, "y": 2, "id": "v8", "dims": ["loc_type"], "type": "donut", "limit": 10, "title": "MTD absent by LOC TYPE", "measures": ["mtd"]},
      {"h": 6, "w": 4, "x": 8, "y": 2, "id": "v9", "dims": ["loc_nm"], "sort": {"by": "td", "dir": "desc"}, "type": "bar", "limit": 10, "title": "Top 10 locations - TD absent", "measures": ["td"]},
      {"h": 7, "w": 12, "x": 0, "y": 8, "id": "v10", "dims": ["loc_nm"], "sort": {"by": "mtd", "dir": "desc"}, "type": "bar", "limit": 20, "title": "Top 20 locations - MTD absent", "measures": ["mtd"]},
      {"h": 6, "w": 12, "x": 0, "y": 15, "id": "v11", "dims": ["loc_type"], "sort": {"by": "mtd", "dir": "desc"}, "type": "table", "limit": 2000, "title": "LOC TYPE wise", "measures": ["locs", "act", "td", "td_pct", "diff", "mtd", "mtd_per_emp"]}]},
    {"id": "p2", "name": "Location wise", "slicers": [{"dim": "loc_type"}, {"dim": "loc_status"}, {"dim": "loc"}], "visuals": [
      {"h": 14, "w": 12, "x": 0, "y": 0, "id": "v12", "dims": ["loc", "loc_nm", "loc_type", "loc_status"], "sort": {"by": "mtd", "dir": "desc"}, "type": "table", "limit": 2000, "title": "LOC._ABSENT TD/MTD GAP REPORT", "measures": ["act", "td", "td_pct", "diff", "mtd", "mtd_per_emp"]}]}]}$json$::jsonb
   where id = bid;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, status, audience_roles, tags)
  values ('HR-LOC-ABSENT-GAP-DASH', nm || ' - Dashboard',
          nm || ' - Dashboard. Absent employees per location from HRMS in Snowflake (PULSE.HR_LOC_ABSENT_GAP). TD = report date (yesterday), MTD = from the 26th (attendance month). TD % = TD / active employees.',
          'department', 'HR', 'HR / Data Platform', 'link', 'https://v2pulse.v2retail.com/reports/dynamic/' || bid, 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'absent', 'dashboard'])
  on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url, status = 'live', updated_at = now()
  returning id into rid;

  if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, title, sort_order) values (fid, 'report', rid, nm || ' - Dashboard', 10);
  end if;
  update nav.item set sort_order = 20
   where folder_id = fid and report_id = (select id from rpt.report where code = 'HR-LOC-ABSENT-GAP-RPT');
end $$;

-- Check:
-- select f.name, i.title, r.url from nav.folder f join nav.item i on i.folder_id = f.id join rpt.report r on r.id = i.report_id
--  where f.parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and f.name = 'LOC._ABSENT TD/MTD GAP REPORT';
--
-- Undo (dashboard): delete from nav.item where report_id = (select id from rpt.report where code = 'HR-LOC-ABSENT-GAP-DASH');
-- delete from rpt.report where code = 'HR-LOC-ABSENT-GAP-DASH'; delete from bi.report where name = 'LOC._ABSENT TD/MTD GAP REPORT - Dashboard';
-- delete from bi.dataset where code = 'hr_loc_absent_gap';
--
-- Undo:
-- delete from nav.item where report_id = (select id from rpt.report where code = 'HR-LOC-ABSENT-GAP-RPT');
-- delete from rpt.report where code = 'HR-LOC-ABSENT-GAP-RPT';
-- delete from mst.master where code = 'hr-loc-absent-gap';
-- update nav.folder set is_archived = true where parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and name = 'LOC._ABSENT TD/MTD GAP REPORT';
