set client_encoding = 'UTF8';
-- 11-Dec-2026 (Pinku): Reports > HR > ATTENDANCE > LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT - a new sub-folder, as its siblings:
-- "<NAME> - Dashboard" (BI dataset hr_loc_bgt_gap + BI report) first, "<NAME>" (master hr-loc-bgt-gap, shown as the Excel grid
-- hr-gap-bgt by pulse-misxl.js) second. Source V2RETAIL.PULSE.V_HR_LOC_BGT_GAP (snowflake/hr-attendance/04_v_hr_loc_bgt_gap.sql).
-- Run AFTER that view exists. Idempotent (re-running changes nothing). Undo: the block at the end.
do $$
declare
  root  uuid := '94365dac-8384-42ad-8d9a-3e39bd9656f4';   -- HR > ATTENDANCE
  nm    text := 'LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT';
  fid   uuid;
  bid   uuid;
  rid   uuid;
  did   uuid;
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

  -- the report: master /masters/view/hr-loc-bgt-gap (Excel grid)
  insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort,
                          scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)
  values ('hr-loc-bgt-gap', nm,
          'One row per location (format LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT): BGT EMP. = seat budget (seat budget master), ACT ATTEND. = active employees in HRMS (as the Excel heads it), DIFF. = BGT EMP. - ACT ATTEND. (below 0 = more staff than budget). ATR / RCA are filled by HR and are blank here.',
          'department', 'HR', 'HR / Data Platform', 'V2RETAIL.PULSE.V_HR_LOC_BGT_GAP',
          $json$[
            {"name": "LOC_CD", "label": "LOC CD", "type": "text", "key": true, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_NM", "label": "LOC NM", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_TYPE", "label": "LOC TYPE", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_STATUS", "label": "LOC STATUS", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "BGT_EMP", "label": "BGT EMP.", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "ACT_ATTEND", "label": "ACT ATTEND.", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "DIFF", "label": "DIFF.", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "ATR", "label": "ATR", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "RCA", "label": "RCA", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false}
          ]$json$::jsonb,
          'LOC_CD', null, 'internal',
          'Live from the seat budget master and HRMS (daily sync).', 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'budget', 'snowflake'], 600)
  on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    columns = excluded.columns, default_sort = excluded.default_sort, refresh_note = excluded.refresh_note, tags = excluded.tags,
    status = 'live', updated_at = now();

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, status, audience_roles, tags)
  values ('HR-LOC-BGT-GAP-RPT', nm,
          'One row per location in the Excel format LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT: BGT EMP. = seat budget, ACT ATTEND. = active employees in HRMS, DIFF. = BGT EMP. - ACT ATTEND. ATR / RCA for the HR team. From PULSE.V_HR_LOC_BGT_GAP.',
          'department', 'HR', 'HR / Data Platform', 'link', 'https://v2pulse.v2retail.com/masters/view/hr-loc-bgt-gap', 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'budget', 'live'])
  on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url,
    status = 'live', updated_at = now()
  returning id into rid;

  if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, title, sort_order) values (fid, 'report', rid, nm, 20);
  end if;

  -- the dashboard
  insert into bi.dataset (code, name, description, source_object, dimensions, measures, refresh_note, status, audience_roles, cache_seconds)
  values ('hr_loc_bgt_gap', 'HR - Location BGT EMP. vs ACT gap',
          'Dashboard data. Seat budget (seat budget master) vs active HRMS employees per location (PULSE.V_HR_LOC_BGT_GAP). DIFF. = BGT EMP. - ACT ATTEND.; below 0 = more staff than budget.',
          'V2RETAIL.PULSE.V_HR_LOC_BGT_GAP',
          $json$[{"col": "LOC_CD", "key": "loc", "type": "text", "group": "Location", "label": "LOC CD"},
                 {"col": "LOC_NM", "key": "loc_nm", "type": "text", "group": "Location", "label": "LOC NM"},
                 {"col": "LOC_TYPE", "key": "loc_type", "type": "text", "group": "Location", "label": "LOC TYPE"},
                 {"col": "LOC_STATUS", "key": "loc_status", "type": "text", "group": "Location", "label": "LOC STATUS"}]$json$::jsonb,
          $json$[{"agg": "sum", "col": "BGT_EMP", "key": "bgt", "label": "BGT EMP.", "format": "num", "time_agg": "sum"},
                 {"agg": "sum", "col": "ACT_ATTEND", "key": "act", "label": "ACT ATTEND. (active employees)", "format": "num", "time_agg": "sum"},
                 {"agg": "sum", "col": "DIFF", "key": "diff", "label": "DIFF. (BGT - ACT)", "format": "num", "time_agg": "sum"},
                 {"agg": "ratio", "col": null, "den": "bgt", "key": "fill_pct", "num": "act", "label": "ACT % of BGT", "format": "pct"},
                 {"agg": "count_distinct", "col": "LOC_CD", "key": "locs", "label": "Locations", "format": "num", "time_agg": "last"}]$json$::jsonb,
          'Live from the seat budget master and HRMS (daily sync).', 'live', array['HR', 'PORTAL_ADMIN'], 600)
  on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    dimensions = excluded.dimensions, measures = excluded.measures, refresh_note = excluded.refresh_note, status = 'live', updated_at = now();

  select id into bid from bi.report where name = nm || ' - Dashboard' and visibility = 'library';
  if bid is null then
    insert into bi.report (visibility, name, description, category, dataset_code, definition, status, audience_roles)
    values ('library', nm || ' - Dashboard', nm || ' - Dashboard. Seat budget vs active HRMS employees per location (PULSE.V_HR_LOC_BGT_GAP). DIFF. = BGT EMP. - ACT ATTEND.; below 0 = more staff than budget.',
            'HR', 'hr_loc_bgt_gap', '{}'::jsonb, 'published', array['HR', 'PORTAL_ADMIN'])
    returning id into bid;
  end if;
  update bi.report set updated_at = now(), definition = $json${"pages": [
    {"id": "p1", "name": "Summary", "slicers": [{"dim": "loc_type"}, {"dim": "loc_status"}], "visuals": [
      {"h": 2, "w": 3, "x": 0, "y": 0, "id": "v1", "dims": [], "type": "kpi", "title": "BGT EMP.", "measures": ["bgt"]},
      {"h": 2, "w": 3, "x": 3, "y": 0, "id": "v2", "dims": [], "type": "kpi", "title": "ACT ATTEND. (active employees)", "measures": ["act"]},
      {"h": 2, "w": 2, "x": 6, "y": 0, "id": "v3", "dims": [], "type": "kpi", "title": "DIFF. (BGT - ACT)", "measures": ["diff"]},
      {"h": 2, "w": 2, "x": 8, "y": 0, "id": "v4", "dims": [], "type": "kpi", "title": "ACT % of BGT", "measures": ["fill_pct"]},
      {"h": 2, "w": 2, "x": 10, "y": 0, "id": "v5", "dims": [], "type": "kpi", "title": "Locations", "measures": ["locs"]},
      {"h": 6, "w": 4, "x": 0, "y": 2, "id": "v6", "dims": ["loc_type"], "type": "donut", "limit": 10, "title": "BGT EMP. by LOC TYPE", "measures": ["bgt"]},
      {"h": 6, "w": 4, "x": 4, "y": 2, "id": "v7", "dims": ["loc_type"], "type": "donut", "limit": 10, "title": "ACT ATTEND. by LOC TYPE", "measures": ["act"]},
      {"h": 6, "w": 4, "x": 8, "y": 2, "id": "v8", "dims": ["loc_nm"], "sort": {"by": "diff", "dir": "desc"}, "type": "bar", "limit": 10, "title": "Top 10 locations - short of budget (DIFF.)", "measures": ["diff"]},
      {"h": 7, "w": 12, "x": 0, "y": 8, "id": "v9", "dims": ["loc_nm"], "sort": {"by": "diff", "dir": "asc"}, "type": "bar", "limit": 20, "title": "Top 20 locations - over budget (DIFF. below 0)", "measures": ["diff"]},
      {"h": 6, "w": 12, "x": 0, "y": 15, "id": "v10", "dims": ["loc_type"], "sort": {"by": "bgt", "dir": "desc"}, "type": "table", "limit": 2000, "title": "LOC TYPE wise", "measures": ["locs", "bgt", "act", "diff", "fill_pct"]}]},
    {"id": "p2", "name": "Location wise", "slicers": [{"dim": "loc_type"}, {"dim": "loc_status"}, {"dim": "loc"}], "visuals": [
      {"h": 14, "w": 12, "x": 0, "y": 0, "id": "v11", "dims": ["loc", "loc_nm", "loc_type", "loc_status"], "sort": {"by": "diff", "dir": "desc"}, "type": "table", "limit": 2000, "title": "LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT", "measures": ["bgt", "act", "diff", "fill_pct"]}]}]}$json$::jsonb
   where id = bid;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, status, audience_roles, tags)
  values ('HR-LOC-BGT-GAP-DASH', nm || ' - Dashboard',
          nm || ' - Dashboard. Seat budget vs active HRMS employees per location (PULSE.V_HR_LOC_BGT_GAP). DIFF. = BGT EMP. - ACT ATTEND.',
          'department', 'HR', 'HR / Data Platform', 'link', 'https://v2pulse.v2retail.com/reports/dynamic/' || bid, 'live',
          array['HR', 'PORTAL_ADMIN'], array['HR', 'gap', 'attendance', 'budget', 'dashboard'])
  on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url, status = 'live', updated_at = now()
  returning id into did;

  if not exists (select 1 from nav.item where folder_id = fid and report_id = did) then
    insert into nav.item (folder_id, kind, report_id, title, sort_order) values (fid, 'report', did, nm || ' - Dashboard', 10);
  end if;
end $$;

-- Check:
-- select f.name, i.sort_order, i.title, r.url from nav.folder f join nav.item i on i.folder_id = f.id join rpt.report r on r.id = i.report_id
--  where f.parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and f.name = 'LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT' order by 2;
--
-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where code in ('HR-LOC-BGT-GAP-RPT', 'HR-LOC-BGT-GAP-DASH'));
-- delete from rpt.report where code in ('HR-LOC-BGT-GAP-RPT', 'HR-LOC-BGT-GAP-DASH');
-- delete from bi.report where name = 'LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT - Dashboard'; delete from bi.dataset where code = 'hr_loc_bgt_gap';
-- delete from mst.master where code = 'hr-loc-bgt-gap';
-- update nav.folder set is_archived = true where parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and name = 'LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT';
