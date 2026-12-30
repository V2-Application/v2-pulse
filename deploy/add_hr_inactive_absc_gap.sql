set client_encoding = 'UTF8';
-- Reports > Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT > "HRMS INACTIVE VS LAST PUNCH - ABSCONDING GAP REPORT" (18-Dec-2026, V64150:
-- "take HRMS inactive vs last punch (Savior) missing HRMS - if the gap between these two is above 7 days [and] that employee has not
-- applied leave on the V2 Parivar then it will take as absconding ... a detailed gap report ... and one liner also").
-- 24-Dec-2026 (V64150): rule changed to "the ID will be active but last punch has not done for last 7 days" - description updated.
-- Master hr-inactive-lpunch-absc-gap over V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP (snowflake/hr-seat-gap/06_*.sql). The library
-- entry opens /rs/inactive-lpunch-absconding-gap (theme/overrides.js); its '... - ONE LINER' is seeded by pulse/modules/rs_oneliners.py
-- after this script. Idempotent; run at start-up (seed.DEPLOY_FOLDER_SQL). One DO block (start-up runs the first only).
do $$
declare
  fld  uuid;
  mid  uuid;
begin
  select f.id into fld
    from nav.folder f join nav.folder p on p.id = f.parent_id
   where f.tree = 'custom:retailsupport' and f.section = 'reports' and f.name = 'GAP REPORT' and p.name = '03-RETAIL HR' and not f.is_archived
   order by f.created_at limit 1;
  if fld is null then raise exception 'Retail Support > 03-RETAIL HR > GAP REPORT not found'; end if;

  insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort,
                          scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)
  values ('hr-inactive-lpunch-absc-gap', 'HRMS INACTIVE VS LAST PUNCH - ABSCONDING GAP REPORT',
          'Retail Operations store staff (stores in the Retail Ops hierarchy) whose ID is still ACTIVE in V2 Parivar HRMS but who have not punched (Savior / machine) for more than 7 days, with no leave applied since the last punch (HRMS or V2 Parivar leave) = ABSCONDING. Never punched: joined more than 7 days ago (LAST PUNCHING DT blank). The Excel LOC._EMP._ABSCONDING GAP-REPORT columns; PRESENT AGEING = days from the last punch (or joining date) to today.',
          'central', null, 'Retail Support / Data Platform', 'V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP',
          $json$[
            {"name": "ST_CD", "label": "LOC CD", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "ST_NM", "label": "LOC NM", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_TYPE", "label": "LOC TYPE", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "ST_STATUS", "label": "STATS (ACTIVE/UPC)", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "EMP_CODE", "label": "EMP CODE", "type": "text", "key": true, "searchable": true, "filterable": true, "hidden": false},
            {"name": "EMP_NM", "label": "EMP NM", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "DEPT", "label": "DEPT.", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "DESGN", "label": "DESGN.", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LAST_PUNCH_DT", "label": "LAST PUNCHING DT", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "PRESENT_AGEING", "label": "PRESENT AGEING", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "ATR", "label": "ATR", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "LAST_REFRESHED", "label": "LAST REFRESHED", "type": "datetime", "key": false, "searchable": false, "filterable": false, "hidden": true}
          ]$json$::jsonb,
          'S_N', null, 'internal',
          'From V2 Parivar HRMS (BRONZE.HRMS_*, synced daily) and V2 Parivar leave; the view reads it live.', 'live', '{}',
          array['hr', 'gap', 'absconding', 'last punch'], 900)
  on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    columns = excluded.columns, default_sort = excluded.default_sort, refresh_note = excluded.refresh_note, tags = excluded.tags,
    status = 'live', updated_at = now()
  returning id into mid;

  if not exists (select 1 from nav.item where folder_id = fld and master_id = mid) then
    insert into nav.item (folder_id, kind, master_id, title, sort_order)
    values (fld, 'master', mid, 'HRMS INACTIVE VS LAST PUNCH - ABSCONDING GAP REPORT', (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = fld));
  end if;
end $$;

select f.name as folder, i.kind, i.title, m.code, m.status, m.source_object
  from nav.item i join nav.folder f on f.id = i.folder_id join mst.master m on m.id = i.master_id
 where m.code = 'hr-inactive-lpunch-absc-gap';
