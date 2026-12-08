-- WEAVE WISE REPORT photos (MIS page /mis/pd-weave-wise): data master pd-weave-wise-photo, read by the page only (no folder link).
-- Data: Snowflake V2RETAIL.PULSE.V_MST_PD_WEAVE_WISE_PHOTO (snowflake/pd-weave-wise/v_mst_pd_weave_wise_photo.sql): one row per
-- Article Creation FG article in a WEAVE01-MVGR2-MAJ CAT combination of the report, with its Cloudflare R2 photo link (image_url),
-- approval status and routing (created / approved / SAP). 07-Dec-2026: 32,688 rows = ALL PHOTO total of pd-weave-wise.
-- PULSE_SVC_ROLE has SELECT on the view. Same rules as 0031: roles etc. from pd-nominated-fab-to-po, only if missing.
insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort,
                        scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)
select 'pd-weave-wise-photo', 'WEAVE WISE REPORT photos (data for MIS page)',
       'Article Creation FG article photos (Cloudflare R2) by WEAVE01-MVGR2-MAJ CAT with approval status and routing, for the PHOTO column of the WEAVE WISE REPORT MIS page.',
       coalesce(t.layer, 'department'), 'SOURCING', t.steward_name, 'V2RETAIL.PULSE.V_MST_PD_WEAVE_WISE_PHOTO',
       $json$[
         {"name": "FOLDER_NAME",     "label": "FOLDER_NAME",     "type": "text",     "key": true,  "searchable": true,  "filterable": true,  "hidden": false},
         {"name": "ARTICLE_NO",      "label": "ARTICLE_NO",      "type": "text",     "key": true,  "searchable": true,  "filterable": true,  "hidden": false},
         {"name": "IMAGE_URL",       "label": "IMAGE_URL",       "type": "text",     "key": false, "searchable": false, "filterable": false, "hidden": false},
         {"name": "STATUS",          "label": "STATUS",          "type": "text",     "key": false, "searchable": false, "filterable": true,  "hidden": false},
         {"name": "APPROVAL_STATUS", "label": "APPROVAL_STATUS", "type": "text",     "key": false, "searchable": false, "filterable": true,  "hidden": false},
         {"name": "CREATED_AT",      "label": "CREATED_AT",      "type": "datetime", "key": false, "searchable": false, "filterable": false, "hidden": false},
         {"name": "CREATED_BY",      "label": "CREATED_BY",      "type": "text",     "key": false, "searchable": false, "filterable": false, "hidden": false},
         {"name": "APPROVED_AT",     "label": "APPROVED_AT",     "type": "datetime", "key": false, "searchable": false, "filterable": false, "hidden": false},
         {"name": "APPROVED_BY",     "label": "APPROVED_BY",     "type": "text",     "key": false, "searchable": false, "filterable": false, "hidden": false},
         {"name": "SAP_STATUS",      "label": "SAP_STATUS",      "type": "text",     "key": false, "searchable": false, "filterable": false, "hidden": false},
         {"name": "VENDOR_NAME",     "label": "VENDOR_NAME",     "type": "text",     "key": false, "searchable": false, "filterable": false, "hidden": false},
         {"name": "DESIGN_NO",       "label": "DESIGN_NO",       "type": "text",     "key": false, "searchable": false, "filterable": false, "hidden": false},
         {"name": "PHOTO_NO",        "label": "PHOTO_NO",        "type": "number",   "key": false, "searchable": false, "filterable": true,  "hidden": false},
         {"name": "ROW_NO",          "label": "ROW_NO",          "type": "number",   "key": false, "searchable": false, "filterable": false, "hidden": false}
       ]$json$::jsonb,
       'ROW_NO', null, coalesce(t.sensitivity, 'internal'),
       'Article Creation copy in Snowflake (nightly sync); photos on Cloudflare R2.', 'live',
       coalesce(t.audience_roles, '{}'), array['B&M', 'PD', 'WEAVE WISE'], 900
  from (select 1) one
  left join mst.master t on t.code = 'pd-nominated-fab-to-po'
 where not exists (select 1 from mst.master where code = 'pd-weave-wise-photo');
