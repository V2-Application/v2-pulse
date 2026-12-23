set client_encoding = 'UTF8';
-- Reports > Inventory > REPORTS > INVENTORY SUMMARY (21-Dec-2026, V64150: "stock opening stock, purchase, sale, closing detailed report,
-- hierarchy PLANT > SLOC > MJ_CAT > MJ_CAT DESCRIPTION > MOVEMENT IN-OUT ... and also a one-liner dashboard"). Stores only, month wise.
--   INVENTORY SUMMARY               link to the MIS tree /mis/inv-stk-summary (pulse/modules/mis_inv_stk_summary_explorer.py), Detailed
--   INVENTORY SUMMARY - ONE LINER   dynamic report (dataset inv_stk_summary_st), one line per plant, One liner
-- 22-Dec-2026: + DC and HUB in the ONE LINER (PLANT TYPE slicer and column, PLANTS tile). A dataset / report still
-- without plant_type (the 21-Dec version) is upgraded once; one already carrying it is left alone.
-- Data: V2RETAIL.PULSE.INV_STK_SUMMARY_MONTH / V_INV_STK_SUMMARY_ST (snowflake/warehouse/inventory-summary/inv_stk_summary.sql,
-- daily task task.sql). Generated and checked against pulse/modules/bi.py (validate_definition). Run at start-up by pulse/seed.py
-- (DEPLOY_FOLDER_SQL). Idempotent: an existing dataset, report or card is left alone (also one an admin edited or moved).
do $$
declare
  rep  nav.folder%rowtype;
  inv  nav.folder%rowtype;
  rid  uuid;
begin
  select * into inv from nav.folder where id = '6549bad3-3adf-448f-9e16-25e315437454' and not is_archived;
  if not found then
    select * into rep from nav.folder
     where section = 'reports' and tree = 'custom:inventory' and parent_id is null and upper(trim(name)) = 'REPORTS' and not is_archived
     order by created_at limit 1;
    if not found then raise exception 'Inventory > REPORTS not found'; end if;
    select * into inv from nav.folder
     where section = rep.section and tree = rep.tree and parent_id = rep.id and upper(trim(name)) = 'INVENTORY SUMMARY' and not is_archived
     order by created_at limit 1;
    if not found then raise exception 'Inventory > REPORTS > INVENTORY SUMMARY not found'; end if;
  end if;

  insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
  values ('inv-stk-summary', 'INVENTORY SUMMARY',
          'Store, DC and HUB stock for a month as a tree PLANT TYPE > PLANT > SLOC > MJ_CAT > MJ_CAT DESCRIPTION > MOVEMENT IN-OUT: opening '
          'stock, purchase (101), sale (251 less 252), every other movement in / out, stock difference and closing stock, qty and value. '
          'From the SAP stock snapshot and material documents, refreshed daily. Excel download.',
          'central', 'WAREHOUSE', 'Inventory', 'link', '/mis/inv-stk-summary', '{}'::text[],
          array['INVENTORY', 'STOCK', 'OPENING', 'CLOSING', 'PURCHASE', 'SALE', 'MOVEMENT']::text[], 'report_detail')
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    tags = excluded.tags, matrix = excluded.matrix
  returning id into rid;
  if not exists (select 1 from nav.item i join nav.folder f on f.id = i.folder_id where i.report_id = rid and f.tree = inv.tree) then
    insert into nav.item (folder_id, kind, report_id, sort_order) values (inv.id, 'report', rid, 10);
  end if;

  insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,
                          refresh_note, status, audience_roles, cache_seconds)
  values ('inv_stk_summary_st', $t$Inventory summary - plant month (opening / purchase / sale / closing)$t$,
          $t$Plant (STORE / DC / HUB) x month stock summary: opening, purchase (101), sale (251 - 252), other in / out, stock difference, closing; qty and value. Source V2RETAIL.PULSE.V_INV_STK_SUMMARY_ST.$t$,
          'V2RETAIL.PULSE.V_INV_STK_SUMMARY_ST', $json$[{"key": "month", "col": "MONTH_START", "label": "MONTH", "type": "date", "group": "Month"}, {"key": "as_of", "col": "AS_OF_DATE", "label": "AS OF", "type": "date", "group": "Month"}, {"key": "plant_type", "col": "PLANT_TYPE", "label": "PLANT TYPE", "type": "text", "group": "Plant"}, {"key": "plant", "col": "PLANT", "label": "PLANT", "type": "text", "group": "Plant"}, {"key": "plant_name", "col": "PLANT_NAME", "label": "PLANT NAME", "type": "text", "group": "Plant"}, {"key": "zone", "col": "ZONE", "label": "ZONE", "type": "text", "group": "Plant"}, {"key": "region", "col": "REGION", "label": "REGION", "type": "text", "group": "Plant"}, {"key": "state", "col": "STATE", "label": "STATE", "type": "text", "group": "Plant"}, {"key": "st_stat", "col": "ST_STAT", "label": "STORE STATUS", "type": "text", "group": "Plant"}]$json$::jsonb, $json$[{"key": "open_q", "col": "OPEN_Q", "label": "OPENING QTY", "agg": "sum", "format": "num", "time_agg": "last"}, {"key": "open_v", "col": "OPEN_V", "label": "OPENING VALUE", "agg": "sum", "format": "inr", "time_agg": "last"}, {"key": "pur_q", "col": "PUR_Q", "label": "PURCHASE QTY", "agg": "sum", "format": "num", "time_agg": "sum"}, {"key": "pur_v", "col": "PUR_V", "label": "PURCHASE VALUE", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "sale_q", "col": "SALE_Q", "label": "SALE QTY", "agg": "sum", "format": "num", "time_agg": "sum"}, {"key": "sale_v", "col": "SALE_V", "label": "SALE VALUE", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "oth_in_q", "col": "OTH_IN_Q", "label": "OTHER IN QTY", "agg": "sum", "format": "num", "time_agg": "sum"}, {"key": "oth_in_v", "col": "OTH_IN_V", "label": "OTHER IN VALUE", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "oth_out_q", "col": "OTH_OUT_Q", "label": "OTHER OUT QTY", "agg": "sum", "format": "num", "time_agg": "sum"}, {"key": "oth_out_v", "col": "OTH_OUT_V", "label": "OTHER OUT VALUE", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "diff_q", "col": "DIFF_Q", "label": "STOCK DIFF QTY", "agg": "sum", "format": "num", "time_agg": "sum"}, {"key": "diff_v", "col": "DIFF_V", "label": "STOCK DIFF VALUE", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "close_q", "col": "CLOSE_Q", "label": "CLOSING QTY", "agg": "sum", "format": "num", "time_agg": "last"}, {"key": "close_v", "col": "CLOSE_V", "label": "CLOSING VALUE", "agg": "sum", "format": "inr", "time_agg": "last"}, {"key": "stores", "col": "PLANT", "label": "PLANTS", "agg": "count_distinct", "format": "num", "time_agg": "last"}]$json$::jsonb, 'month', null,
          $t$PULSE.SP_REFRESH_INV_STK_SUMMARY, daily (current + previous month).$t$, 'live', '{}', 900)
  on conflict (code) do update set name = excluded.name, description = excluded.description, dimensions = excluded.dimensions,
    measures = excluded.measures
    where bi.dataset.dimensions::text not like '%"plant_type"%';

  insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status)
  select 'b7e3c1d4-6a2f-4e8b-9c5d-2f1a0e7b3c94', 'library', 'INVENTORY SUMMARY - ONE LINER', $t$One line per plant for the month (pick the month, default the latest; pick PLANT TYPE STORE / DC / HUB): opening stock, purchase (101), sale (251 less 252), other in / out, stock difference and closing stock, qty and value. Stores, DCs and hubs. Source V2RETAIL.PULSE.V_INV_STK_SUMMARY_ST.$t$, 'Inventory', 'inv_stk_summary_st',
         $json${"pages": [{"id": "p1", "name": "ONE LINER", "filters": [], "slicers": [{"dim": "month"}, {"dim": "plant_type"}, {"dim": "zone"}, {"dim": "region"}, {"dim": "state"}, {"dim": "plant"}], "visuals": [{"id": "p1k0", "type": "kpi", "title": "PLANTS", "dims": [], "measures": ["stores"], "x": 0, "y": 0, "w": 2, "h": 2}, {"id": "p1k1", "type": "kpi", "title": "OPENING VALUE", "dims": [], "measures": ["open_v"], "x": 2, "y": 0, "w": 2, "h": 2}, {"id": "p1k2", "type": "kpi", "title": "PURCHASE VALUE", "dims": [], "measures": ["pur_v"], "x": 4, "y": 0, "w": 2, "h": 2}, {"id": "p1k3", "type": "kpi", "title": "SALE VALUE", "dims": [], "measures": ["sale_v"], "x": 6, "y": 0, "w": 2, "h": 2}, {"id": "p1k4", "type": "kpi", "title": "STOCK DIFF VALUE", "dims": [], "measures": ["diff_v"], "x": 8, "y": 0, "w": 2, "h": 2}, {"id": "p1k5", "type": "kpi", "title": "CLOSING VALUE", "dims": [], "measures": ["close_v"], "x": 10, "y": 0, "w": 2, "h": 2}, {"id": "p1t1", "type": "table", "title": "PLANT WISE - OPENING / PURCHASE / SALE / CLOSING", "dims": ["plant_type", "plant", "plant_name", "zone", "state"], "measures": ["open_q", "open_v", "pur_q", "pur_v", "sale_q", "sale_v", "oth_in_q", "oth_in_v", "oth_out_q", "oth_out_v", "diff_q", "diff_v", "close_q", "close_v"], "sort": {"by": "plant", "dir": "asc"}, "limit": 1000, "x": 0, "y": 2, "w": 12, "h": 16, "fitScreen": true}]}], "filters": [], "version": 1, "colors": {}}$json$::jsonb, 'published'
   where not exists (select 1 from bi.report where visibility = 'library' and name = 'INVENTORY SUMMARY - ONE LINER');

  update bi.report set description = $t$One line per plant for the month (pick the month, default the latest; pick PLANT TYPE STORE / DC / HUB): opening stock, purchase (101), sale (251 less 252), other in / out, stock difference and closing stock, qty and value. Stores, DCs and hubs. Source V2RETAIL.PULSE.V_INV_STK_SUMMARY_ST.$t$,
         definition = $json${"pages": [{"id": "p1", "name": "ONE LINER", "filters": [], "slicers": [{"dim": "month"}, {"dim": "plant_type"}, {"dim": "zone"}, {"dim": "region"}, {"dim": "state"}, {"dim": "plant"}], "visuals": [{"id": "p1k0", "type": "kpi", "title": "PLANTS", "dims": [], "measures": ["stores"], "x": 0, "y": 0, "w": 2, "h": 2}, {"id": "p1k1", "type": "kpi", "title": "OPENING VALUE", "dims": [], "measures": ["open_v"], "x": 2, "y": 0, "w": 2, "h": 2}, {"id": "p1k2", "type": "kpi", "title": "PURCHASE VALUE", "dims": [], "measures": ["pur_v"], "x": 4, "y": 0, "w": 2, "h": 2}, {"id": "p1k3", "type": "kpi", "title": "SALE VALUE", "dims": [], "measures": ["sale_v"], "x": 6, "y": 0, "w": 2, "h": 2}, {"id": "p1k4", "type": "kpi", "title": "STOCK DIFF VALUE", "dims": [], "measures": ["diff_v"], "x": 8, "y": 0, "w": 2, "h": 2}, {"id": "p1k5", "type": "kpi", "title": "CLOSING VALUE", "dims": [], "measures": ["close_v"], "x": 10, "y": 0, "w": 2, "h": 2}, {"id": "p1t1", "type": "table", "title": "PLANT WISE - OPENING / PURCHASE / SALE / CLOSING", "dims": ["plant_type", "plant", "plant_name", "zone", "state"], "measures": ["open_q", "open_v", "pur_q", "pur_v", "sale_q", "sale_v", "oth_in_q", "oth_in_v", "oth_out_q", "oth_out_v", "diff_q", "diff_v", "close_q", "close_v"], "sort": {"by": "plant", "dir": "asc"}, "limit": 1000, "x": 0, "y": 2, "w": 12, "h": 16, "fitScreen": true}]}], "filters": [], "version": 1, "colors": {}}$json$::jsonb
   where visibility = 'library' and name = 'INVENTORY SUMMARY - ONE LINER' and definition::text not like '%"plant_type"%';

  select id into rid from bi.report where visibility = 'library' and name = 'INVENTORY SUMMARY - ONE LINER' order by created_at limit 1;
  if rid is not null and not exists (select 1 from nav.item i join nav.folder f on f.id = i.folder_id
                                      where f.tree = inv.tree and i.url like '%/reports/dynamic/' || rid || '%') then
    insert into nav.item (folder_id, kind, url, title, sort_order)
    values (inv.id, 'link', '/reports/dynamic/' || rid, 'INVENTORY SUMMARY - ONE LINER', 20);
  end if;
end $$;
