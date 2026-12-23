set client_encoding = 'UTF8';
-- Reports > B&M > HO WAREHOUSE (18-Dec-2026, Udit Malik): the HO WAREHOUSE INVENTORY OUTPUT REPORT set over SAP table
-- ZCRATE_RH01_FILE (business sheet "HO WAREHOUSE INVENTORY OUTPUT REPORT.xlsx"), as dynamic reports on one dataset:
--   REPORT > One liner   HO WAREHOUSE INVENTORY - ONE LINER, HO WAREHOUSE INVENTORY - DASHBOARD
--   REPORT > Detailed    HO WAREHOUSE INVENTORY OUTPUT REPORT (the sheet's columns, one row per crate line)
--   GAP > Detailed       HO WAREHOUSE GAP REPORT
-- The library puts them in those columns by name (pulse/theme/overrides.js byName).
-- Data: V2RETAIL.PULSE.V_HO_WH_INVENTORY over PULSE.ZCRATE_RH01_FILE (snowflake/ho-warehouse/).
-- Generated and checked against pulse/modules/bi.py (validate_definition). Run at start-up by pulse/seed.py
-- (DEPLOY_FOLDER_SQL), after add_bm_ho_warehouse_folder.sql. Idempotent: an existing dataset, report or card is left alone
-- (also one an admin edited or moved), so only what is missing is added.
do $$
declare
  hw  nav.folder%rowtype;
  rid uuid;
  c   record;
begin
  insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,
                          refresh_note, status, audience_roles, cache_seconds)
  values ('bm_ho_wh_inventory', $t$B&M - HO warehouse inventory (ZCRATE_RH01_FILE)$t$, $t$HO warehouse (SDC / RH01 / H01) crate lines of SAP ZCRATE_RH01_FILE in the HO sampling bins A-SM, F-SM, AL01, S-BD, with warehouse, article type, weave / MVGR from the file no., photo folder and gap reason. Source V2RETAIL.PULSE.V_HO_WH_INVENTORY.$t$, 'V2RETAIL.PULSE.V_HO_WH_INVENTORY', $json$[{"key": "warehouse", "col": "WAREHOUSE", "label": "WAREHOUSE", "type": "text", "group": "HO warehouse"}, {"key": "st_bin", "col": "ST_BIN", "label": "ST. BIN", "type": "text", "group": "HO warehouse"}, {"key": "bin_series", "col": "BIN_SERIES", "label": "BIN SERIES", "type": "text", "group": "HO warehouse"}, {"key": "crate", "col": "CRATE", "label": "CRATE", "type": "text", "group": "HO warehouse"}, {"key": "file_no", "col": "FILE_NO", "label": "FILE NO.", "type": "text", "group": "HO warehouse"}, {"key": "article_series", "col": "ARTICLE_SERIES", "label": "ARTICLE SERIES", "type": "text", "group": "HO warehouse"}, {"key": "article_type", "col": "ARTICLE_TYPE", "label": "ARTICLE TYPE", "type": "text", "group": "HO warehouse"}, {"key": "article_no", "col": "ARTICLE_NO", "label": "ARTICLE NO", "type": "text", "group": "HO warehouse"}, {"key": "article_desc", "col": "ARTICLE_DESCRIPTION", "label": "ARTICLE DESCRIPTION", "type": "text", "group": "HO warehouse"}, {"key": "weave01", "col": "WEAVE01", "label": "WEAVE01", "type": "text", "group": "HO warehouse"}, {"key": "mvgr1", "col": "MVGR1", "label": "MVGR1", "type": "text", "group": "HO warehouse"}, {"key": "photo", "col": "PHOTO", "label": "PHOTO", "type": "text", "group": "HO warehouse"}, {"key": "gap_status", "col": "GAP_STATUS", "label": "GAP STATUS", "type": "text", "group": "HO warehouse"}, {"key": "gap_reason", "col": "GAP_REASON", "label": "GAP REASON", "type": "text", "group": "HO warehouse"}, {"key": "created_by", "col": "CREATED_BY", "label": "CREATED BY", "type": "text", "group": "HO warehouse"}, {"key": "created_on", "col": "CREATED_ON", "label": "CREATED ON", "type": "date", "group": "HO warehouse"}]$json$::jsonb, $json$[{"key": "qty", "col": "QTY", "label": "QTY", "agg": "sum", "format": "num", "time_agg": "sum"}, {"key": "gap_qty", "col": "GAP_QTY", "label": "GAP QTY", "agg": "sum", "format": "num", "time_agg": "sum"}, {"key": "articles", "col": "ARTICLE_NO", "label": "ARTICLES", "agg": "count_distinct", "format": "num", "time_agg": "last"}, {"key": "crates", "col": "CRATE", "label": "CRATES", "agg": "count_distinct", "format": "num", "time_agg": "last"}, {"key": "files", "col": "FILE_NO", "label": "FILE NOS", "agg": "count_distinct", "format": "num", "time_agg": "last"}, {"key": "bins", "col": "ST_BIN", "label": "BINS", "agg": "count_distinct", "format": "num", "time_agg": "last"}]$json$::jsonb, null, null, $t$Copy of SAP ZCRATE_RH01_FILE loaded by snowflake/ho-warehouse/load_zcrate_rh01_file.py (full replace) until the SAP sync carries it.$t$, 'live', '{}', 900)
  on conflict (code) do nothing;

  insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status)
  select '3b6f1d2a-7c4e-4e1a-9f0b-5d2c8a1e7b31', 'library', 'HO WAREHOUSE INVENTORY - ONE LINER', $t$One line per warehouse (OPEN / PD) and article type: QTY, articles, crates, file nos, bins and gap qty.$t$, 'B&M', 'bm_ho_wh_inventory',
         $json${"pages": [{"id": "p1", "name": "ONE LINER", "filters": [], "slicers": [{"dim": "warehouse"}, {"dim": "article_type"}, {"dim": "bin_series"}, {"dim": "st_bin"}, {"dim": "file_no"}], "visuals": [{"id": "p1k0", "type": "kpi", "title": "TOTAL QTY", "dims": [], "measures": ["qty"], "x": 0, "y": 0, "w": 3, "h": 2}, {"id": "p1k1", "type": "kpi", "title": "ARTICLES", "dims": [], "measures": ["articles"], "x": 3, "y": 0, "w": 3, "h": 2}, {"id": "p1k2", "type": "kpi", "title": "CRATES", "dims": [], "measures": ["crates"], "x": 6, "y": 0, "w": 3, "h": 2}, {"id": "p1k3", "type": "kpi", "title": "GAP QTY", "dims": [], "measures": ["gap_qty"], "x": 9, "y": 0, "w": 3, "h": 2}, {"id": "p1t1", "type": "table", "title": "WAREHOUSE x ARTICLE TYPE", "dims": ["warehouse", "article_type"], "measures": ["qty", "articles", "crates", "files", "bins", "gap_qty"], "sort": {"by": "qty", "dir": "desc"}, "limit": 100, "x": 0, "y": 2, "w": 12, "h": 8, "fitScreen": true}, {"id": "p1t2", "type": "table", "title": "BIN SERIES WISE", "dims": ["bin_series"], "measures": ["qty", "articles", "crates", "files", "bins", "gap_qty"], "sort": {"by": "qty", "dir": "desc"}, "limit": 100, "x": 0, "y": 10, "w": 12, "h": 8, "fitScreen": true}]}], "filters": [], "version": 1, "colors": {}}$json$::jsonb, 'published'
   where not exists (select 1 from bi.report where visibility = 'library' and name = 'HO WAREHOUSE INVENTORY - ONE LINER');

  insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status)
  select '8e2a4c7d-1b3f-4a6e-8c9d-0f5b7e2a4c18', 'library', 'HO WAREHOUSE INVENTORY - DASHBOARD', $t$Dashboard of HO warehouse (RH01 / H01) stock in the HO sampling bins: KPIs, warehouse, article type, bin and weave split.$t$, 'B&M', 'bm_ho_wh_inventory',
         $json${"pages": [{"id": "p1", "name": "DASHBOARD", "filters": [], "slicers": [{"dim": "warehouse"}, {"dim": "article_type"}, {"dim": "bin_series"}, {"dim": "st_bin"}, {"dim": "file_no"}], "visuals": [{"id": "p1k0", "type": "kpi", "title": "TOTAL QTY", "dims": [], "measures": ["qty"], "x": 0, "y": 0, "w": 3, "h": 2}, {"id": "p1k1", "type": "kpi", "title": "ARTICLES", "dims": [], "measures": ["articles"], "x": 3, "y": 0, "w": 3, "h": 2}, {"id": "p1k2", "type": "kpi", "title": "CRATES", "dims": [], "measures": ["crates"], "x": 6, "y": 0, "w": 3, "h": 2}, {"id": "p1k3", "type": "kpi", "title": "GAP QTY", "dims": [], "measures": ["gap_qty"], "x": 9, "y": 0, "w": 3, "h": 2}, {"id": "p1c1", "type": "donut", "title": "QTY BY WAREHOUSE", "dims": ["warehouse"], "measures": ["qty"], "sort": {"by": "qty", "dir": "desc"}, "limit": 10, "x": 0, "y": 2, "w": 4, "h": 7}, {"id": "p1c2", "type": "donut", "title": "QTY BY ARTICLE TYPE", "dims": ["article_type"], "measures": ["qty"], "sort": {"by": "qty", "dir": "desc"}, "limit": 10, "x": 4, "y": 2, "w": 4, "h": 7}, {"id": "p1c3", "type": "donut", "title": "OK VS GAP", "dims": ["gap_status"], "measures": ["qty"], "sort": {"by": "qty", "dir": "desc"}, "limit": 5, "x": 8, "y": 2, "w": 4, "h": 7}, {"id": "p1c4", "type": "bar", "title": "QTY BY ST. BIN", "dims": ["st_bin"], "measures": ["qty"], "sort": {"by": "qty", "dir": "desc"}, "limit": 50, "x": 0, "y": 9, "w": 6, "h": 8}, {"id": "p1c5", "type": "bar", "title": "FABRIC QTY BY WEAVE01", "dims": ["weave01"], "measures": ["qty"], "sort": {"by": "qty", "dir": "desc"}, "limit": 50, "x": 6, "y": 9, "w": 6, "h": 8}, {"id": "p1t1", "type": "table", "title": "FILE NO. WISE", "dims": ["file_no", "weave01", "mvgr1"], "measures": ["qty", "articles", "crates", "gap_qty"], "sort": {"by": "qty", "dir": "desc"}, "limit": 1000, "x": 0, "y": 17, "w": 12, "h": 8, "fitScreen": true}]}], "filters": [], "version": 1, "colors": {}}$json$::jsonb, 'published'
   where not exists (select 1 from bi.report where visibility = 'library' and name = 'HO WAREHOUSE INVENTORY - DASHBOARD');

  insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status)
  select 'c4d8e1f2-5a6b-4c7d-9e0f-1a2b3c4d5e66', 'library', 'HO WAREHOUSE INVENTORY OUTPUT REPORT', $t$HO WAREHOUSE INVENTORY OUTPUT REPORT: every crate line in bins A-SM / F-SM / AL01 / S-BD of SAP ZCRATE_RH01_FILE (plant RH01, storage type H01), in the business sheet's columns.$t$, 'B&M', 'bm_ho_wh_inventory',
         $json${"pages": [{"id": "p1", "name": "OUTPUT REPORT", "filters": [], "slicers": [{"dim": "warehouse"}, {"dim": "article_type"}, {"dim": "bin_series"}, {"dim": "st_bin"}, {"dim": "file_no"}], "visuals": [{"id": "p1t", "type": "table", "title": "HO WAREHOUSE INVENTORY OUTPUT", "dims": ["warehouse", "st_bin", "crate", "file_no", "article_series", "article_no", "article_desc", "weave01", "mvgr1", "photo"], "measures": ["qty"], "sort": {"by": "st_bin", "dir": "asc"}, "limit": 100000, "x": 0, "y": 0, "w": 12, "h": 22, "fitScreen": true}]}], "filters": [], "version": 1, "colors": {}}$json$::jsonb, 'published'
   where not exists (select 1 from bi.report where visibility = 'library' and name = 'HO WAREHOUSE INVENTORY OUTPUT REPORT');

  insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status)
  select '5f9a0b1c-2d3e-4f5a-8b6c-7d8e9f0a1b29', 'library', 'HO WAREHOUSE GAP REPORT', $t$Crate lines with a gap: article type not as per bin (fabric outside F-SM, acc outside A-SM, body outside S-BD), fabric file no. not in WEAVE-MVGR-NO format, or article not in the SAP article master.$t$, 'B&M', 'bm_ho_wh_inventory',
         $json${"pages": [{"id": "p1", "name": "GAP REPORT", "filters": [], "slicers": [{"dim": "warehouse"}, {"dim": "article_type"}, {"dim": "bin_series"}, {"dim": "st_bin"}, {"dim": "file_no"}, {"dim": "gap_reason"}], "visuals": [{"id": "p1k1", "type": "kpi", "title": "GAP QTY", "dims": [], "measures": ["gap_qty"], "x": 0, "y": 0, "w": 3, "h": 2}, {"id": "p1k2", "type": "kpi", "title": "GAP ARTICLES", "dims": [], "measures": ["articles"], "x": 3, "y": 0, "w": 3, "h": 2}, {"id": "p1t1", "type": "table", "title": "GAP REASON WISE", "dims": ["gap_reason"], "measures": ["gap_qty", "articles", "crates"], "sort": {"by": "gap_qty", "dir": "desc"}, "limit": 20, "x": 0, "y": 2, "w": 12, "h": 5, "fitScreen": true}, {"id": "p1t2", "type": "table", "title": "GAP DETAIL", "dims": ["gap_reason", "warehouse", "st_bin", "crate", "file_no", "article_series", "article_no", "article_desc"], "measures": ["gap_qty"], "sort": {"by": "gap_reason", "dir": "asc"}, "limit": 100000, "x": 0, "y": 7, "w": 12, "h": 16, "fitScreen": true}]}], "filters": [{"dim": "gap_status", "op": "in", "values": ["GAP"]}], "version": 1, "colors": {}}$json$::jsonb, 'published'
   where not exists (select 1 from bi.report where visibility = 'library' and name = 'HO WAREHOUSE GAP REPORT');

  select * into hw from nav.folder
   where tree = 'dept:SOURCING' and section = 'reports' and parent_id is null
     and upper(trim(name)) = 'HO WAREHOUSE' and not is_archived
   order by created_at limit 1;
  if not found then raise exception 'B&M > HO WAREHOUSE folder not found'; end if;

  for c in select * from (values
      ('HO WAREHOUSE INVENTORY - ONE LINER', 10),
      ('HO WAREHOUSE INVENTORY - DASHBOARD', 20),
      ('HO WAREHOUSE INVENTORY OUTPUT REPORT', 30),
      ('HO WAREHOUSE GAP REPORT', 40)) v(name, ord)
  loop
    select id into rid from bi.report where visibility = 'library' and name = c.name order by created_at limit 1;
    if rid is null then continue; end if;
    if exists (select 1 from nav.item i join nav.folder f on f.id = i.folder_id
                where f.tree = hw.tree and i.url like '%/reports/dynamic/' || rid || '%') then
      continue;
    end if;
    insert into nav.item (folder_id, kind, url, title, sort_order)
    values (hw.id, 'link', '/reports/dynamic/' || rid, c.name, c.ord);
  end loop;
end $$;
