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

-- Check:
-- select f.name, i.title, r.url from nav.folder f join nav.item i on i.folder_id = f.id join rpt.report r on r.id = i.report_id
--  where f.parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and f.name = 'LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT';
--
-- Undo:
-- delete from nav.item where report_id = (select id from rpt.report where code = 'HR-LOC-ATTEND-GAP-RPT');
-- delete from rpt.report where code = 'HR-LOC-ATTEND-GAP-RPT';
-- delete from mst.master where code = 'hr-loc-attend-gap';
-- update nav.folder set is_archived = true where parent_id = '94365dac-8384-42ad-8d9a-3e39bd9656f4' and name = 'LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT';
