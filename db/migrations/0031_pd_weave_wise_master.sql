-- WEAVE WISE REPORT (MIS page /mis/pd-weave-wise, pages/pd-weave-wise.js): its data master pd-weave-wise and its link in
-- B&M > PRODUCT DEVELOPMENT > DETAILED. Replaces the V2P42 browser-console script (07-Dec-2026 piyush: changes reach Pulse only
-- through GitHub main, no console).
--
-- Data: Snowflake V2RETAIL.PULSE.V_MST_PD_WEAVE_WISE (snowflake/pd-weave-wise/): one row per WEAVE01 x MVGR-2 x MAJ CAT of the
-- Article Creation FG articles within the masters of Desktop "WEAVE WISE REPORT.xlsx" (PULSE.PD_WEAVE_WISE_MASTER).
-- 07-Dec-2026 14:30: 5,629 rows, 32,688 articles. PULSE_SVC_ROLE has SELECT on the view and the master table.
--
-- Only adds what is missing: an existing master or link (e.g. edited by an admin) is left alone. Roles, layer, sensitivity and
-- steward are copied from the Nominated Fabric master (pd-nominated-fab-to-po), so the same B&M people can open it.
-- The link is added only if exactly one live folder with DETAIL in its name sits inside PRODUCT DEVELOPMENT
-- (b8cc0b1a-f789-466d-9121-75b8d0ba3565); otherwise nothing is linked and the page still opens at /mis/pd-weave-wise.
insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort,
                        scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)
select 'pd-weave-wise', 'WEAVE WISE REPORT (data for MIS page)',
       'WEAVE01 x MVGR-2 x MAJ CAT of the FG articles in Article Creation, within the masters of WEAVE WISE REPORT.xlsx (PULSE.PD_WEAVE_WISE_MASTER), with DIV / SUB DIV, folder name and number of photos, for the WEAVE WISE REPORT MIS page.',
       coalesce(t.layer, 'department'), 'SOURCING', t.steward_name, 'V2RETAIL.PULSE.V_MST_PD_WEAVE_WISE',
       $json$[
         {"name": "WEAVE01",        "label": "WEAVE01",        "type": "text",     "key": true,  "searchable": true,  "filterable": true,  "hidden": false},
         {"name": "MVGR_2",         "label": "MVGR_2",         "type": "text",     "key": true,  "searchable": true,  "filterable": true,  "hidden": false},
         {"name": "DIV",            "label": "DIV",            "type": "text",     "key": false, "searchable": false, "filterable": true,  "hidden": false},
         {"name": "SUB_DIV",        "label": "SUB_DIV",        "type": "text",     "key": false, "searchable": false, "filterable": true,  "hidden": false},
         {"name": "MAJ_CAT",        "label": "MAJ_CAT",        "type": "text",     "key": true,  "searchable": true,  "filterable": true,  "hidden": false},
         {"name": "FOLDER_NAME",    "label": "FOLDER_NAME",    "type": "text",     "key": false, "searchable": true,  "filterable": false, "hidden": false},
         {"name": "ALL_PHOTO",      "label": "ALL_PHOTO",      "type": "number",   "key": false, "searchable": false, "filterable": false, "hidden": false},
         {"name": "ROW_NO",         "label": "ROW_NO",         "type": "number",   "key": false, "searchable": false, "filterable": false, "hidden": false},
         {"name": "LAST_REFRESHED", "label": "LAST_REFRESHED", "type": "datetime", "key": false, "searchable": false, "filterable": false, "hidden": false}
       ]$json$::jsonb,
       'ROW_NO', null, coalesce(t.sensitivity, 'internal'),
       'Article Creation copy in Snowflake (nightly sync), masters from WEAVE WISE REPORT.xlsx.', 'live',
       coalesce(t.audience_roles, '{}'), array['B&M', 'PD', 'WEAVE WISE'], 900
  from (select 1) one
  left join mst.master t on t.code = 'pd-nominated-fab-to-po'
 where not exists (select 1 from mst.master where code = 'pd-weave-wise');

insert into nav.item (folder_id, kind, url, title, sort_order)
select f.id, 'link', 'https://v2pulse.v2retail.com/mis/pd-weave-wise', 'WEAVE WISE REPORT',
       coalesce((select max(i.sort_order) from nav.item i where i.folder_id = f.id), 0) + 10
  from nav.folder f
 where f.path like '%/b8cc0b1a-f789-466d-9121-75b8d0ba3565/%' and not f.is_archived and upper(f.name) like '%DETAIL%'
   and (select count(*) from nav.folder d where d.path like '%/b8cc0b1a-f789-466d-9121-75b8d0ba3565/%' and not d.is_archived
          and upper(d.name) like '%DETAIL%') = 1
   and not exists (select 1 from nav.item i where i.folder_id = f.id and i.url like '%/mis/pd-weave-wise%');
