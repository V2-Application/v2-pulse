set client_encoding = 'UTF8';
-- Reports > Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT > "HRMS INACTIVE VS LAST PUNCH - ABSCONDING GAP REPORT" (18-Dec-2026, V64150:
-- "take HRMS inactive vs last punch (Savior) missing HRMS - if the gap between these two is above 7 days [and] that employee has not
-- applied leave on the V2 Parivar then it will take as absconding ... a detailed gap report ... and one liner also").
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
          'Employees made inactive in V2 Parivar HRMS since 01-Apr-2026: HRMS inactive date vs the last Savior punch. A gap of more than 7 days with no leave applied in it (HRMS or V2 Parivar leave) = ABSCONDING; no punch at all = LAST PUNCH MISSING, listed separately. HRMS MATCH shows whether HRMS itself marked the employee absconding. No contact or personal data.',
          'central', null, 'Retail Support / Data Platform', 'V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP',
          $json$[
            {"name": "S_N", "label": "S.NO.", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "EMP_CODE", "label": "EMP CODE", "type": "text", "key": true, "searchable": true, "filterable": true, "hidden": false},
            {"name": "EMP_NAME", "label": "EMPLOYEE NAME", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "DEPARTMENT", "label": "DEPARTMENT", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "DESIGNATION", "label": "DESIGNATION", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "DOJ", "label": "DOJ", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "LOC_CD", "label": "LOC CD", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_NM", "label": "LOC NAME", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LOC_TYPE", "label": "LOC TYPE", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "STATE", "label": "STATE", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "TERRITORY", "label": "TERRITORY", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "ZONE", "label": "ZONE", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "ZM_NM", "label": "ZM NM", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "CLUSTER", "label": "CLUSTER", "type": "text", "key": false, "searchable": true, "filterable": true, "hidden": false},
            {"name": "LAST_PUNCH_DATE", "label": "LAST PUNCH DATE", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "HRMS_INACTIVE_DATE", "label": "HRMS INACTIVE DATE", "type": "date", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "GAP_DAYS", "label": "GAP DAYS", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "LEAVE_DAYS", "label": "LEAVE DAYS IN GAP", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "HRMS_MARKED_AS", "label": "HRMS MARKED AS", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "INACTIVATION_REASON", "label": "HRMS REASON", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "ABSC_STATUS", "label": "ABSCONDING STATUS", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "HRMS_MATCH", "label": "HRMS MATCH", "type": "text", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "ABSCONDING", "label": "ABSCONDING", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "LAST_PUNCH_MISSING", "label": "LAST PUNCH MISSING", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
            {"name": "NOT_MARKED_ABSC", "label": "ABSCONDING NOT MARKED IN HRMS", "type": "number", "key": false, "searchable": false, "filterable": true, "hidden": false},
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
