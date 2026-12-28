-- 28-Dec-2026 (Finance, Dhyanu): GRC DONE BUT PI PENDING, finance's template GRC DONE, PI PENDING REPORTS.xlsx
-- (GRC NO, GRC DONE, DIV, SUB DIV, MAJ CAT, PO NO, INV NO., VENDOR CODE, VENDOR NAME, GRC QTY, GRC VAL).
--   GRC DONE BUT PI PENDING  one line per GRC x major category, oldest first, plus PO TYPE, PI STATUS,
--                            PI PENDING QTY / VAL and DAYS PENDING
--   VENDOR SUMMARY           GRC count and pending per vendor, biggest pending value first
-- Data: V2RETAIL.PULSE.V_FIN_GRC_PI_PENDING = GOLD.FIN_GRC_PI_PENDING, built by GOLD.SP_REFRESH_FIN_GRC_PI_PENDING
-- from SAP PO history (EKBE): per PO item and GRC, net GRC qty minus invoiced qty > 0 (invoice rows point to their GRC
-- through LFBNR). Vendor POs only (ZMNB, ZMNT, ZSER, ZSUB, ZSFB); PO items with the final-invoice flag are left out.
-- See snowflake/fin-grc-pi-pending/. Checked 28-Dec-2026: 1,110 lines, Rs 66,04,717.48; GRC 5010113890 (S.S GARMENTS,
-- PO 5100223606, 4,939 pcs) has no invoice in SAP PROD EKBE.
--
-- 1. Dataset fin_grc_pi_pending (created, or its fields refreshed).
-- 2. Library report GRC DONE BUT PI PENDING (created once; its pages refreshed on a re-run).
-- 3. Linked in FINANCE > COMMERCIAL > GAP REPORTS + 00-ALL FINANCE REPORTS. Safe to re-run.

insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,
                        refresh_note, status, audience_roles, cache_seconds)
values ('fin_grc_pi_pending', 'GRC DONE BUT PI PENDING',
        $t$Vendor GRCs (goods receipts) not yet fully invoiced in SAP, one row per GRC line, with GRC and pending qty / value.$t$,
        'V2RETAIL.PULSE.V_FIN_GRC_PI_PENDING',
        $json$[{"key": "grc_no", "label": "GRC NO", "col": "GRC_NO", "type": "text", "group": "GRC"}, {"key": "date", "label": "GRC DONE", "col": "GRC_DATE", "type": "date", "group": "Time"}, {"key": "month", "label": "GRC Month", "col": "GRC_DATE", "type": "date", "group": "Time", "grain": "month"}, {"key": "div", "label": "DIV", "col": "DIV", "type": "text", "group": "Merchandise"}, {"key": "sub_div", "label": "SUB DIV", "col": "SUB_DIV", "type": "text", "group": "Merchandise"}, {"key": "maj_cat", "label": "MAJ CAT", "col": "MAJ_CAT", "type": "text", "group": "Merchandise"}, {"key": "po_no", "label": "PO NO", "col": "PO_NO", "type": "text", "group": "GRC"}, {"key": "inv_no", "label": "INV NO.", "col": "INV_NO", "type": "text", "group": "GRC"}, {"key": "vendor_code", "label": "VENDOR CODE", "col": "VENDOR_CODE", "type": "text", "group": "Vendor"}, {"key": "vendor_name", "label": "VENDOR NAME", "col": "VENDOR_NAME", "type": "text", "group": "Vendor"}, {"key": "vendor_city", "label": "VENDOR CITY", "col": "VENDOR_CITY", "type": "text", "group": "Vendor"}, {"key": "po_type", "label": "PO TYPE", "col": "PO_TYPE", "type": "text", "group": "GRC"}, {"key": "pi_status", "label": "PI STATUS", "col": "PI_STATUS", "type": "text", "group": "GRC"}, {"key": "site", "label": "SITE", "col": "SITE", "type": "text", "group": "GRC"}, {"key": "article", "label": "ARTICLE", "col": "ARTICLE", "type": "text", "group": "Merchandise"}, {"key": "grc_year", "label": "GRC YEAR", "col": "GRC_YEAR", "type": "text", "group": "GRC"}, {"key": "po_item", "label": "PO ITEM", "col": "PO_ITEM", "type": "text", "group": "GRC"}, {"key": "last_refreshed", "label": "Last refreshed", "col": "LAST_REFRESHED", "type": "text", "group": "Time"}]$json$,
        $json$[{"key": "grc_q", "label": "GRC QTY", "col": "GRC_QTY", "agg": "sum", "format": "num"}, {"key": "grc_v", "label": "GRC VAL", "col": "GRC_VAL", "agg": "sum", "format": "inr"}, {"key": "pi_q", "label": "PI QTY", "col": "PI_QTY", "agg": "sum", "format": "num"}, {"key": "pend_q", "label": "PI PENDING QTY", "col": "PENDING_QTY", "agg": "sum", "format": "num"}, {"key": "pend_v", "label": "PI PENDING VAL", "col": "PENDING_VAL", "agg": "sum", "format": "inr"}, {"key": "days", "label": "DAYS PENDING", "col": "DAYS_PENDING", "agg": "max", "format": "count"}, {"key": "grc_cnt", "label": "GRC COUNT", "col": "GRC_NO", "agg": "count_distinct", "format": "count"}]$json$,
        null, null,
        $t$08:30, 12:30, 16:30 and 20:30 IST (Snowflake task GOLD.TASK_REFRESH_FIN_GRC_PI_PENDING -> SP_REFRESH_FIN_GRC_PI_PENDING) from BRONZE EKBE / EKKO / EKPO / LFA1 (SAP copy up to the previous day).$t$,
        'live', '{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}', 900)
on conflict (code) do update set description = excluded.description, source_object = excluded.source_object,
    dimensions = excluded.dimensions, measures = excluded.measures, snapshot_dim = excluded.snapshot_dim,
    refresh_note = excluded.refresh_note, updated_at = now();

update bi.report
   set definition = $json${"pages": [{"name": "GRC DONE BUT PI PENDING", "slicers": [{"dim": "date", "mode": "range"}, {"dim": "vendor_code"}, {"dim": "vendor_name"}, {"dim": "po_type"}, {"dim": "pi_status"}, {"dim": "div"}], "visuals": [{"type": "table", "x": 0, "y": 0, "w": 12, "h": 22, "totalsTop": true, "fullTotals": true, "fitScreen": true, "id": "grcpi1", "title": "GRC DONE BUT PI PENDING: vendor GRCs not yet fully invoiced, oldest first (all dates; pick a GRC DONE range to narrow)", "dims": ["grc_no", "date", "div", "sub_div", "maj_cat", "po_no", "inv_no", "vendor_code", "vendor_name", "po_type", "pi_status"], "measures": ["grc_q", "grc_v", "pend_q", "pend_v", "days"], "sort": {"by": "date", "dir": "asc"}, "limit": 5000, "pageRows": 1000}]}, {"name": "VENDOR SUMMARY", "slicers": [{"dim": "date", "mode": "range"}, {"dim": "vendor_code"}, {"dim": "vendor_name"}, {"dim": "po_type"}, {"dim": "pi_status"}, {"dim": "div"}], "visuals": [{"type": "table", "x": 0, "y": 0, "w": 12, "h": 22, "totalsTop": true, "fullTotals": true, "fitScreen": true, "id": "grcpi2", "title": "VENDOR SUMMARY: GRCs pending PI per vendor, biggest pending value first", "dims": ["vendor_code", "vendor_name", "po_type"], "measures": ["grc_cnt", "grc_q", "grc_v", "pend_q", "pend_v", "days"], "sort": {"by": "pend_v", "dir": "desc"}, "limit": 5000, "pageRows": 1000}]}]}$json$,
       description = $t$Vendor goods receipts (GRC) not yet fully invoiced (PI) in SAP: merchandise, trading, service, subcontract POs. One line per GRC and major category with GRC qty / value and what is still pending. NO PI = nothing invoiced yet, PART PI = invoiced in part. Data as of the previous night's SAP copy; today's GRCs show tomorrow.$t$, updated_at = now()
 where id = '4d3826cc-499f-4c2f-8986-2775cb61595f';

insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status, audience_roles)
select '4d3826cc-499f-4c2f-8986-2775cb61595f', 'library', $t$GRC DONE BUT PI PENDING$t$, $t$Vendor goods receipts (GRC) not yet fully invoiced (PI) in SAP: merchandise, trading, service, subcontract POs. One line per GRC and major category with GRC qty / value and what is still pending. NO PI = nothing invoiced yet, PART PI = invoiced in part. Data as of the previous night's SAP copy; today's GRCs show tomorrow.$t$, 'Finance', 'fin_grc_pi_pending', $json${"pages": [{"name": "GRC DONE BUT PI PENDING", "slicers": [{"dim": "date", "mode": "range"}, {"dim": "vendor_code"}, {"dim": "vendor_name"}, {"dim": "po_type"}, {"dim": "pi_status"}, {"dim": "div"}], "visuals": [{"type": "table", "x": 0, "y": 0, "w": 12, "h": 22, "totalsTop": true, "fullTotals": true, "fitScreen": true, "id": "grcpi1", "title": "GRC DONE BUT PI PENDING: vendor GRCs not yet fully invoiced, oldest first (all dates; pick a GRC DONE range to narrow)", "dims": ["grc_no", "date", "div", "sub_div", "maj_cat", "po_no", "inv_no", "vendor_code", "vendor_name", "po_type", "pi_status"], "measures": ["grc_q", "grc_v", "pend_q", "pend_v", "days"], "sort": {"by": "date", "dir": "asc"}, "limit": 5000, "pageRows": 1000}]}, {"name": "VENDOR SUMMARY", "slicers": [{"dim": "date", "mode": "range"}, {"dim": "vendor_code"}, {"dim": "vendor_name"}, {"dim": "po_type"}, {"dim": "pi_status"}, {"dim": "div"}], "visuals": [{"type": "table", "x": 0, "y": 0, "w": 12, "h": 22, "totalsTop": true, "fullTotals": true, "fitScreen": true, "id": "grcpi2", "title": "VENDOR SUMMARY: GRCs pending PI per vendor, biggest pending value first", "dims": ["vendor_code", "vendor_name", "po_type"], "measures": ["grc_cnt", "grc_q", "grc_v", "pend_q", "pend_v", "days"], "sort": {"by": "pend_v", "dir": "desc"}, "limit": 5000, "pageRows": 1000}]}]}$json$,
       'published', '{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}'
 where not exists (select 1 from bi.report where id = '4d3826cc-499f-4c2f-8986-2775cb61595f');

-- 3. Folder link (user, 28-Dec-2026: "put them in FINANCE > GAP REPORTS"): the finance gap folder for vendor reports,
--    FINANCE > COMMERCIAL > GAP REPORTS (next to VND-PUR GST INPUT GAP, 0049; created when missing), and 00-ALL FINANCE REPORTS. Only the dept:FINANCE reports tree is written. Safe to re-run.
do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  rid   constant uuid := '4d3826cc-499f-4c2f-8986-2775cb61595f';
  fin_id uuid;
  com   record;
  gap_id uuid;
  all_id uuid;
  rname  text;
  ord    int;
begin
  select name into rname from bi.report where id = rid;
  select id into fin_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = 'finance' and not is_archived;
  if fin_id is null or rname is null then
    return;
  end if;
  select id, path into com from nav.folder
   where section = 'reports' and tree = t and parent_id = fin_id and upper(btrim(name)) = 'COMMERCIAL' and not is_archived;
  if com.id is null then
    return;
  end if;
  select id into gap_id from nav.folder
   where section = 'reports' and tree = t and parent_id = com.id and lower(btrim(name)) = 'gap reports' and not is_archived;
  if gap_id is null then   -- as 0049: just after COMMERCIAL > REPORTS (121)
    gap_id := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (gap_id, 'reports', t, com.id, 'GAP REPORTS', 'Vendor purchase gap reports (finance AP-REVIEW GAP).',
            com.path || gap_id || '/', 121);
  end if;
  select coalesce(max(sort_order), 0) + 1 into ord from nav.item where folder_id = gap_id;
  insert into nav.item (folder_id, kind, url, title, sort_order)
  select gap_id, 'link', base || rid, rname, ord
   where not exists (select 1 from nav.item i where i.folder_id = gap_id and i.url ilike '%/reports/dynamic/' || rid || '%');

  select id into all_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = '00-all finance reports' and not is_archived;
  if all_id is not null then
    select coalesce(max(sort_order), 0) + 1 into ord from nav.item where folder_id = all_id;
    insert into nav.item (folder_id, kind, url, title, sort_order)
    select all_id, 'link', base || rid, rname, ord
     where not exists (select 1 from nav.item i where i.folder_id = all_id and i.url ilike '%/reports/dynamic/' || rid || '%');
  end if;
end $$;
