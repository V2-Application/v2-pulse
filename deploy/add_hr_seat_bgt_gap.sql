set client_encoding = 'UTF8';
-- Reports > Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR) > "SEAT BGT VS ACT MANPOWER - GAP REPORT" (10-Dec-2026, V64150:
-- "this gap report inside the folder, in detailed gap report this format" = the masters grid, like MANAGEMENT GAP REPORT).
-- Master hr-seat-bgt-vs-act over Snowflake V2RETAIL.PULSE.V_HR_SEAT_BGT_VS_ACT (snowflake/hr-seat-gap/, create it first), filed as
-- a master item in the folder; GAP in the title puts it in the Library's Gap · Detailed column (pulse/theme/overrides.js byName).
-- STORE AREA is typed text (10-Dec-2026 user: "store area numbers should not be in commas"): the grid shows it as is (13493,
-- not 13,493), and it is not summed; the view's column stays NUMBER, so sorting is still numeric.
-- Settings as the other HR gap masters (hr-mngmt-gap-report): central, no role list (whoever sees the folder), not store-scoped.
-- Idempotent: the master's definition is refreshed, the folder item is added once.
-- Before this runs, the master may exist as a hidden test draft (status 'draft', no folder entry, only admins can open
-- /masters/view/hr-seat-bgt-vs-act); this script makes it live and files it.
do $$
declare
  fld  nav.folder%rowtype;
  mid  uuid;
begin
  select * into fld from nav.folder
   where section = 'reports' and tree = 'custom:retailsupport' and parent_id is null
     and name = '01-PAN INDIA SUPPORT (KHUSHAL KUMAR)' and not is_archived;
  if not found then raise exception 'Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR) not found'; end if;

  insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort,
                          scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)
  values ('hr-seat-bgt-vs-act', 'SEAT BGT VS ACT MANPOWER - GAP REPORT',
          'Store-wise seat budget vs actual manpower (the Retail HR Excel SEAT BGT VS ACT MANPOWER), from V2 Parivar HRMS: '
          'BGT as per seat budget master, active employees, vacant and excess designation seats, wrong department, '
          'available manpower and short / excess, with territory, zone, cluster and region.',
          'central', null, 'Retail Support / Data Platform', 'V2RETAIL.PULSE.V_HR_SEAT_BGT_VS_ACT',
          $json$[
            {"name": "S_N",                   "label": "S.N.",                        "type": "number",   "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "ST_CD",                 "label": "ST-CD",                       "type": "text",     "key": true,  "searchable": true,  "filterable": true,  "hidden": false},
            {"name": "ST_NM",                 "label": "ST-NAME",                     "type": "text",     "key": false, "searchable": true,  "filterable": true,  "hidden": false},
            {"name": "STATE",                 "label": "STATE",                       "type": "text",     "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "STORE_AREA",            "label": "STORE AREA",                  "type": "text",     "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "LOC_TYPE",              "label": "LOC TYPE",                    "type": "text",     "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "TERRITORY",             "label": "TERRITORY",                   "type": "text",     "key": false, "searchable": true,  "filterable": true,  "hidden": false},
            {"name": "ZONE",                  "label": "ZONE",                        "type": "text",     "key": false, "searchable": true,  "filterable": true,  "hidden": false},
            {"name": "ZM_NM",                 "label": "ZM NM",                       "type": "text",     "key": false, "searchable": true,  "filterable": true,  "hidden": false},
            {"name": "CLUSTER",               "label": "CLUSTER",                     "type": "text",     "key": false, "searchable": true,  "filterable": true,  "hidden": false},
            {"name": "CM_NAME",               "label": "CM_NAME",                     "type": "text",     "key": false, "searchable": true,  "filterable": true,  "hidden": false},
            {"name": "REGION",                "label": "REGION",                      "type": "text",     "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "RM",                    "label": "RM",                          "type": "text",     "key": false, "searchable": true,  "filterable": true,  "hidden": false},
            {"name": "NEW_ST_OP_MONTH",       "label": "NEW ST.OP.MONTH",             "type": "text",     "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "NEW_ST_OP_DATE",        "label": "NEW ST.OP.DATE",              "type": "date",     "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "ST_STATUS",             "label": "ST-STATUS",                   "type": "text",     "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "OLD_NEW",               "label": "OLD/NEW",                     "type": "text",     "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "BGT_SEAT_MASTER",       "label": "BGT AS PER SEAT BGT-MASTER",  "type": "number",   "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "TTL_EMP_ACT",           "label": "TTL EMP ACT.",                "type": "number",   "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "TTL_EMP_VACANT",        "label": "TTL EMP VACANT",              "type": "number",   "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "TTL_EXCESS_DESG_EMP",   "label": "TTL EXCESS DESG EMP",         "type": "number",   "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "WRONG_DEPT_UPDATED",    "label": "WRONG DEPARTMENT UPDATED",    "type": "number",   "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "TTL_EMP_AVAILABLE",     "label": "TTL EMP AVAILABLE",           "type": "number",   "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "TTL_MNPR_SHORT_EXCESS", "label": "TTL MNPR SHORT/EXCESS",       "type": "number",   "key": false, "searchable": false, "filterable": true,  "hidden": false},
            {"name": "LAST_REFRESHED",        "label": "LAST REFRESHED",              "type": "datetime", "key": false, "searchable": false, "filterable": false, "hidden": true}
          ]$json$::jsonb,
          'S_N', null, 'internal',
          'From V2 Parivar HRMS via PULSE.HR_RETAIL_EXP, refreshed 07:45 and 13:45 IST.', 'live', '{}',
          array['hr', 'gap', 'manpower', 'seat budget'], 900)
  on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    columns = excluded.columns, default_sort = excluded.default_sort, refresh_note = excluded.refresh_note, tags = excluded.tags,
    status = 'live', updated_at = now()   -- a test draft (admins only, no folder entry) goes live here
  returning id into mid;

  if not exists (select 1 from nav.item where folder_id = fld.id and master_id = mid) then
    insert into nav.item (folder_id, kind, master_id, title, sort_order)
    values (fld.id, 'master', mid, 'SEAT BGT VS ACT MANPOWER - GAP REPORT',
            (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = fld.id));
  end if;
end $$;

select f.name as folder, i.kind, i.title, m.code, m.source_object
  from nav.item i join nav.folder f on f.id = i.folder_id join mst.master m on m.id = i.master_id
 where m.code = 'hr-seat-bgt-vs-act';
