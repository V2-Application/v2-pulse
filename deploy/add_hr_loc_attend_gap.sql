set client_encoding = 'UTF8';
-- 11-Dec-2026 (Pinku): Reports > HR > ATTENDANCE > LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT - a new sub-folder, as its siblings,
-- holding one link to the master /masters/view/hr-loc-attend-gap, shown as the Excel-format grid hr-gap-attend
-- (pulse/modules/mis_hr_gap_explorers.py) over V2RETAIL.PULSE.HR_LOC_ATTEND_GAP.
-- Run AFTER snowflake/hr-attendance/03_hr_loc_attend_gap.sql has created the table.
-- Idempotent (re-running changes nothing). Undo: the block at the end.
do $$
declare
  root  uuid := '94365dac-8384-42ad-8d9a-3e39bd9656f4';   -- HR > ATTENDANCE
  nm    text := 'LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT';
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

  -- the master the link opens (/masters/view/hr-loc-attend-gap); pulse-misxl.js shows the Excel grid in it
  insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort,
                          scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)
  values ('hr-loc-attend-gap', nm,
          'One row per location (format LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT): ACT EMP. = active employees in HRMS, ACT ATTEND. = employees Present / MIS / Half or Quarter Day Absent on the report date (yesterday), DIFF. = ACT EMP. - ACT ATTEND. RCA / ATR / HR REMARKS are filled by HR and are blank here (not in HRMS).',
          'department', 'HR', 'HR / Data Platform', 'V2RETAIL.PULSE.HR_LOC_ATTEND_GAP',
          $json$[
            {"name": "LOC_CD", "label": "LOC CD", "type": "text", "key": true, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_NM", "label": "LOC NM", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_TYPE", "label": "LOC TYPE", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_STATUS", "label": "LOC STATUS", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "ACT_EMP", "label": "ACT EMP.", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "ACT_ATTEND", "label": "ACT ATTEND.", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "DIFF", "label": "DIFF.", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "RCA", "label": "RCA", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "ATR", "label": "ATR", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "HR_REMARKS", "label": "HR REMARKS", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "REPORT_DATE", "label": "REPORT DATE", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false}
          ]$json$::jsonb,
          'LOC_CD', null, 'internal',
          'Stored copy refreshed 09:30 and 15:30 IST from HRMS (attendance status). Report date = yesterday.', 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'snowflake'], 600)
  on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    columns = excluded.columns, default_sort = excluded.default_sort, refresh_note = excluded.refresh_note, tags = excluded.tags,
    status = 'live', updated_at = now();

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, status, audience_roles, tags)
  values ('HR-LOC-ATTEND-GAP-RPT', nm,
          'One row per location in the Excel format LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT: ACT EMP. = active employees in HRMS, ACT ATTEND. = employees Present / MIS / Half or Quarter Day Absent on the report date (yesterday), DIFF. = ACT EMP. - ACT ATTEND. RCA / ATR / HR REMARKS for the HR team. From PULSE.HR_LOC_ATTEND_GAP (V2 Parivar HRMS).',
          'department', 'HR', 'HR / Data Platform', 'link', 'https://v2pulse.v2retail.com/masters/view/hr-loc-attend-gap', 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'live'])
  on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url,
    status = 'live', updated_at = now()
  returning id into rid;

  if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, title, sort_order)
    values (fid, 'report', rid, nm, 10);
  end if;
end $$;

-- "<NAME> - Dashboard" as the sibling folders have it: BI dataset hr_loc_attend_gap + BI report + its link first in the
-- folder, the detail report second (sort 10 / 20).
do $$
declare
  root  uuid := '94365dac-8384-42ad-8d9a-3e39bd9656f4';
  nm    text := 'LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT';
  fid   uuid;
  bid   uuid;
  rid   uuid;
begin
  select id into fid from nav.folder where parent_id = root and name = nm and not is_archived;
  if fid is null then raise exception 'folder % not found - run the block above first', nm; end if;

  insert into bi.dataset (code, name, description, source_object, dimensions, measures, refresh_note, status, audience_roles, cache_seconds)
  values ('hr_loc_attend_gap', 'HR - Location ACT EMP. vs ACT ATTEND. gap',
          'Dashboard data. Active employees vs employees attended (Present / MIS / Half or Quarter Day Absent) per location on the report date (yesterday), from HRMS in Snowflake (PULSE.HR_LOC_ATTEND_GAP). DIFF. = ACT EMP. - ACT ATTEND.',
          'V2RETAIL.PULSE.HR_LOC_ATTEND_GAP',
          $json$[{"col": "REPORT_DATE", "key": "report_date", "type": "date", "group": "Time", "label": "Report date"},
                 {"col": "LOC_CD", "key": "loc", "type": "text", "group": "Location", "label": "LOC CD"},
                 {"col": "LOC_NM", "key": "loc_nm", "type": "text", "group": "Location", "label": "LOC NM"},
                 {"col": "LOC_TYPE", "key": "loc_type", "type": "text", "group": "Location", "label": "LOC TYPE"},
                 {"col": "LOC_STATUS", "key": "loc_status", "type": "text", "group": "Location", "label": "LOC STATUS"}]$json$::jsonb,
          $json$[{"agg": "sum", "col": "ACT_EMP", "key": "act", "label": "ACT EMP.", "format": "num", "time_agg": "sum"},
                 {"agg": "sum", "col": "ACT_ATTEND", "key": "att", "label": "ACT ATTEND.", "format": "num", "time_agg": "sum"},
                 {"agg": "sum", "col": "DIFF", "key": "diff", "label": "DIFF. (not attended)", "format": "num", "time_agg": "sum"},
                 {"agg": "ratio", "col": null, "den": "act", "key": "att_pct", "num": "att", "label": "Attend % of ACT EMP.", "format": "pct"},
                 {"agg": "ratio", "col": null, "den": "act", "key": "diff_pct", "num": "diff", "label": "DIFF. % of ACT EMP.", "format": "pct"},
                 {"agg": "count_distinct", "col": "LOC_CD", "key": "locs", "label": "Locations", "format": "num", "time_agg": "last"}]$json$::jsonb,
          'Stored copy refreshed 09:30 and 15:30 IST from HRMS.', 'live', array['HR', 'PORTAL_ADMIN'], 600)
  on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    dimensions = excluded.dimensions, measures = excluded.measures, refresh_note = excluded.refresh_note, status = 'live', updated_at = now();

  select id into bid from bi.report where name = nm || ' - Dashboard' and visibility = 'library';
  if bid is null then
    insert into bi.report (visibility, name, description, category, dataset_code, definition, status, audience_roles)
    values ('library', nm || ' - Dashboard', nm || ' - Dashboard. Active employees vs employees attended per location on the report date (yesterday), from HRMS (PULSE.HR_LOC_ATTEND_GAP). DIFF. = ACT EMP. - ACT ATTEND.',
            'HR', 'hr_loc_attend_gap', '{}'::jsonb, 'published', array['HR', 'PORTAL_ADMIN'])
    returning id into bid;
  end if;
  update bi.report set updated_at = now(), definition = $json${"pages": [
    {"id": "p1", "name": "Summary", "slicers": [{"dim": "loc_type"}, {"dim": "loc_status"}], "visuals": [
      {"h": 2, "w": 2, "x": 0, "y": 0, "id": "v1", "dims": [], "type": "kpi", "title": "ACT EMP.", "measures": ["act"]},
      {"h": 2, "w": 2, "x": 2, "y": 0, "id": "v2", "dims": [], "type": "kpi", "title": "Locations", "measures": ["locs"]},
      {"h": 2, "w": 2, "x": 4, "y": 0, "id": "v3", "dims": [], "type": "kpi", "title": "ACT ATTEND.", "measures": ["att"]},
      {"h": 2, "w": 2, "x": 6, "y": 0, "id": "v4", "dims": [], "type": "kpi", "title": "Attend %", "measures": ["att_pct"]},
      {"h": 2, "w": 2, "x": 8, "y": 0, "id": "v5", "dims": [], "type": "kpi", "title": "DIFF. (not attended)", "measures": ["diff"]},
      {"h": 2, "w": 2, "x": 10, "y": 0, "id": "v6", "dims": [], "type": "kpi", "title": "DIFF. %", "measures": ["diff_pct"]},
      {"h": 6, "w": 4, "x": 0, "y": 2, "id": "v7", "dims": ["loc_type"], "type": "donut", "limit": 10, "title": "ACT ATTEND. by LOC TYPE", "measures": ["att"]},
      {"h": 6, "w": 4, "x": 4, "y": 2, "id": "v8", "dims": ["loc_type"], "type": "donut", "limit": 10, "title": "DIFF. by LOC TYPE", "measures": ["diff"]},
      {"h": 6, "w": 4, "x": 8, "y": 2, "id": "v9", "dims": ["loc_nm"], "sort": {"by": "diff", "dir": "desc"}, "type": "bar", "limit": 10, "title": "Top 10 locations - DIFF.", "measures": ["diff"]},
      {"h": 7, "w": 12, "x": 0, "y": 8, "id": "v10", "dims": ["loc_nm"], "sort": {"by": "diff_pct", "dir": "desc"}, "type": "bar", "limit": 20, "title": "Top 20 locations - DIFF. % of ACT EMP.", "measures": ["diff_pct"]},
      {"h": 6, "w": 12, "x": 0, "y": 15, "id": "v11", "dims": ["loc_type"], "sort": {"by": "diff", "dir": "desc"}, "type": "table", "limit": 2000, "title": "LOC TYPE wise", "measures": ["locs", "act", "att", "att_pct", "diff", "diff_pct"]}]},
    {"id": "p2", "name": "Location wise", "slicers": [{"dim": "loc_type"}, {"dim": "loc_status"}, {"dim": "loc"}], "visuals": [
      {"h": 14, "w": 12, "x": 0, "y": 0, "id": "v12", "dims": ["loc", "loc_nm", "loc_type", "loc_status"], "sort": {"by": "diff", "dir": "desc"}, "type": "table", "limit": 2000, "title": "LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT", "measures": ["act", "att", "att_pct", "diff", "diff_pct"]}]}]}$json$::jsonb
   where id = bid;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, status, audience_roles, tags)
  values ('HR-LOC-ATTEND-GAP-DASH', nm || ' - Dashboard',
          nm || ' - Dashboard. Active employees vs employees attended per location on the report date (yesterday), from HRMS in Snowflake (PULSE.HR_LOC_ATTEND_GAP). DIFF. = ACT EMP. - ACT ATTEND.',
          'department', 'HR', 'HR / Data Platform', 'link', 'https://v2pulse.v2retail.com/reports/dynamic/' || bid, 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'dashboard'])
  on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url, status = 'live', updated_at = now()
  returning id into rid;

  if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, title, sort_order) values (fid, 'report', rid, nm || ' - Dashboard', 10);
  end if;
  update nav.item set sort_order = 20
   where folder_id = fid and report_id = (select id from rpt.report where code = 'HR-LOC-ATTEND-GAP-RPT');
end $$;

-- Check:
-- select f.name, i.title, r.url from nav.folder f join nav.item i on i.folder_id = f.id join rpt.report r on r.id = i.report_id
--  where f.parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and f.name = 'LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT';
--
-- Undo (dashboard): delete from nav.item where report_id = (select id from rpt.report where code = 'HR-LOC-ATTEND-GAP-DASH');
-- delete from rpt.report where code = 'HR-LOC-ATTEND-GAP-DASH'; delete from bi.report where name = 'LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT - Dashboard';
-- delete from bi.dataset where code = 'hr_loc_attend_gap';
--
-- Undo:
-- delete from nav.item where report_id = (select id from rpt.report where code = 'HR-LOC-ATTEND-GAP-RPT');
-- delete from rpt.report where code = 'HR-LOC-ATTEND-GAP-RPT';
-- delete from mst.master where code = 'hr-loc-attend-gap';
-- update nav.folder set is_archived = true where parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and name = 'LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT';
