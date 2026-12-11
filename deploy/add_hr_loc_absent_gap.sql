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
          'department', 'HR', 'HR / Data Platform', 'V2RETAIL.PULSE.V_HR_LOC_ABSENT_GAP',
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

-- Check:
-- select f.name, i.title, r.url from nav.folder f join nav.item i on i.folder_id = f.id join rpt.report r on r.id = i.report_id
--  where f.parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and f.name = 'LOC._ABSENT TD/MTD GAP REPORT';
--
-- Undo:
-- delete from nav.item where report_id = (select id from rpt.report where code = 'HR-LOC-ABSENT-GAP-RPT');
-- delete from rpt.report where code = 'HR-LOC-ABSENT-GAP-RPT';
-- delete from mst.master where code = 'hr-loc-absent-gap';
-- update nav.folder set is_archived = true where parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and name = 'LOC._ABSENT TD/MTD GAP REPORT';
