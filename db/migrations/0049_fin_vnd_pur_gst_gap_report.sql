-- 22-Dec-2026 (Finance, Dhyanu): VND-PUR GST INPUT GAP report, article level.
-- Finance's VND-PUR-DATE-WISE-INV-WISE-GST-INPUT-( MTD )-GAP-REPORT (AP-REVIEW GAP > VND PUR): the article lines of vendor
-- purchases where the goods receipt (MM, GRC) and the purchase invoice (FI, PI) differ.
--   PI PENDING  GRC posted, no PI yet
--   SHORT GRC   PI posted, DIFF = MM - FI below 0 (the bill is more than the GRC value)
--   SHORT PI    PI posted, DIFF above 0 (the bill is less than the GRC value)
-- Data: V2RETAIL.PULSE.V_MIS_VND_PUR_GAP <- GOLD.MIS_VND_PUR_GAP (SP_REFRESH_VND_PUR_GAP) <- GOLD.GST_IN_VND_GAP_RAW, written
-- by the VM job gst_input_gold.py (05:55 IST) from SAP ZMM_VND_PUR, the same lines as 02-VND-PUR-DATE-WISE.
--
-- 1. Dataset mis_vnd_pur_gap (created, or its fields refreshed).
-- 2. Library report VND-PUR GST INPUT GAP (PI PENDING / SHORT GRC / SHORT PI) (created once; its pages refreshed on a re-run).
-- 3. Linked in FINANCE > COMMERCIAL > GAP REPORTS (the folder is created just after COMMERCIAL > REPORTS if missing)
--    and in 00-ALL FINANCE REPORTS.
-- * Only the dept:FINANCE reports tree is written. Safe to re-run. The links are skipped when FINANCE > COMMERCIAL is missing.

insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,
                        refresh_note, status, audience_roles, cache_seconds)
values ('mis_vnd_pur_gap', 'VND-PUR GST INPUT GAP',
        $t$Vendor purchase article lines where GRC (MM) and PI (FI) differ, or no PI yet (SAP ZMM_VND_PUR).$t$,
        'V2RETAIL.PULSE.V_MIS_VND_PUR_GAP',
        $json$[{"key": "date", "label": "GRC DT", "col": "GRC_DATE", "type": "date", "group": "Time"}, {"key": "month", "label": "Month", "col": "GRC_DATE", "type": "date", "group": "Time", "grain": "month"}, {"key": "last_refreshed", "label": "Last refreshed", "col": "LAST_REFRESHED", "type": "text", "group": "Time"}, {"key": "remarks", "label": "REMARKS", "col": "REMARKS", "type": "text", "group": "Parameter"}, {"key": "vnd_cd", "label": "VND CD", "col": "VND_CD", "type": "text", "group": "Vendor"}, {"key": "vnd_nm", "label": "VND NM", "col": "VND_NM", "type": "text", "group": "Vendor"}, {"key": "vnd_city", "label": "VND CITY", "col": "VND_CITY", "type": "text", "group": "Vendor"}, {"key": "vnd_state", "label": "VND STATE", "col": "VND_STATE", "type": "text", "group": "Vendor"}, {"key": "vnd_gst_no", "label": "GSTN NO", "col": "VND_GST_NO", "type": "text", "group": "Vendor"}, {"key": "inv_no", "label": "VND INV", "col": "INV_NO", "type": "text", "group": "Document"}, {"key": "inv_dt", "label": "INV DT", "col": "INV_DT", "type": "date", "group": "Document"}, {"key": "grc_tm", "label": "GRC TM", "col": "GRC_TM", "type": "text", "group": "Document"}, {"key": "pi_dt", "label": "PI DT", "col": "PI_DT", "type": "date", "group": "Document"}, {"key": "pi_tm", "label": "PI TM", "col": "PI_TM", "type": "text", "group": "Document"}, {"key": "pi_doc", "label": "PI DOC", "col": "PI_DOC", "type": "text", "group": "Document"}, {"key": "po_no", "label": "PO NO", "col": "PO_NO", "type": "text", "group": "Document"}, {"key": "store", "label": "ST-CD", "col": "ST_CD", "type": "text", "group": "Store"}, {"key": "store_name", "label": "ST-NM", "col": "ST_NM", "type": "text", "group": "Store"}, {"key": "state", "label": "ST STATE", "col": "ST_STATE", "type": "text", "group": "Store"}, {"key": "gl_cd", "label": "GL-CD", "col": "GL_CD", "type": "text", "group": "Account"}, {"key": "gl_nm", "label": "GL-NM", "col": "GL_NM", "type": "text", "group": "Account"}, {"key": "segment", "label": "SEG", "col": "SEG", "type": "text", "group": "Merchandise"}, {"key": "division", "label": "DIV", "col": "DIV", "type": "text", "group": "Merchandise"}, {"key": "sub_division", "label": "SUB DIV", "col": "SUB_DIV", "type": "text", "group": "Merchandise"}, {"key": "mj", "label": "MJ", "col": "MJ", "type": "text", "group": "Merchandise"}, {"key": "mc_cd", "label": "MC-CD", "col": "MC_CD", "type": "text", "group": "Merchandise"}, {"key": "art_cd", "label": "ART CD", "col": "ART_CD", "type": "text", "group": "Article"}, {"key": "art_desc", "label": "ART DESC", "col": "ART_DESC", "type": "text", "group": "Article"}]$json$,
        $json$[{"key": "mm_q", "label": "MM PUR QTY", "col": "MM_Q", "agg": "sum", "format": "num", "time_agg": "sum"}, {"key": "mm_v", "label": "MM PUR VAL", "col": "MM_V", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "mm_map", "label": "MM MAP", "agg": "ratio", "num": "mm_v", "den": "mm_q", "format": "num"}, {"key": "fi_q", "label": "FI PUR QTY", "col": "FI_Q", "agg": "sum", "format": "num", "time_agg": "sum"}, {"key": "fi_v", "label": "FI PUR VAL", "col": "FI_V", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "fi_map", "label": "FI MAP", "agg": "ratio", "num": "fi_v", "den": "fi_q", "format": "num"}, {"key": "diff_q", "label": "DIFF QTY", "col": "DIFF_Q", "agg": "sum", "format": "num", "time_agg": "sum"}, {"key": "diff_v", "label": "DIFF VAL", "col": "DIFF_V", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "igst", "label": "IGST", "col": "IGST", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "cgst", "label": "CGST", "col": "CGST", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "sgst", "label": "SGST", "col": "SGST", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "isd_cgst", "label": "ISD-CGST", "col": "ISD_CGST", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "isd_sgst", "label": "ISD-SGST", "col": "ISD_SGST", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "isd_igst", "label": "ISD-IGST", "col": "ISD_IGST", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "tot_tax", "label": "TOT-TAX VAL", "col": "TOT_TAX", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "inv_val", "label": "TTL-INV VAL", "col": "INV_VAL", "agg": "sum", "format": "inr", "time_agg": "sum"}, {"key": "tax_rate", "label": "TAX RATE%", "col": "TAX_RATE", "agg": "max", "format": "num", "time_agg": "sum"}, {"key": "pending_days", "label": "PI PENDING DAYS", "col": "PENDING_DAYS", "agg": "max", "format": "num", "time_agg": "sum"}, {"key": "invoices", "label": "INVOICES", "col": "INV_KEY", "agg": "count_distinct", "format": "num", "time_agg": "sum"}, {"key": "lines", "label": "ARTICLE LINES", "col": "ART_CD", "agg": "count", "format": "num", "time_agg": "sum"}]$json$,
        null, null,
        $t$Daily 05:55 IST: SAP ZMM_VND_PUR, month to date re-read each morning. Earlier months stay as last read.$t$,
        'live', '{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}', 900)
on conflict (code) do update set description = excluded.description, source_object = excluded.source_object,
    dimensions = excluded.dimensions, measures = excluded.measures, refresh_note = excluded.refresh_note, updated_at = now();

update bi.report
   set definition = $json${"pages": [{"name": "VND-INV", "slicers": [{"dim": "date", "mode": "range", "preset": "mtd"}, {"dim": "remarks"}, {"dim": "store"}, {"dim": "segment"}, {"dim": "division"}, {"dim": "vnd_state"}, {"dim": "vnd_cd"}, {"dim": "vnd_nm"}], "visuals": [{"id": "g1", "type": "table", "title": "VND-INV: article lines where GRC (MM) and PI (FI) differ", "dims": ["vnd_cd", "vnd_nm", "vnd_city", "vnd_state", "vnd_gst_no", "inv_no", "inv_dt", "date", "grc_tm", "pi_dt", "pi_tm", "pi_doc", "store", "store_name", "state", "gl_cd", "gl_nm", "segment", "division", "sub_division", "mj", "mc_cd", "art_cd", "art_desc", "remarks"], "measures": ["mm_q", "mm_v", "mm_map", "fi_q", "fi_v", "fi_map", "diff_q", "diff_v", "igst", "cgst", "sgst", "isd_cgst", "isd_sgst", "isd_igst", "tot_tax", "inv_val", "tax_rate", "pending_days"], "x": 0, "y": 0, "w": 12, "h": 18, "limit": 5000, "totalsTop": true, "fullTotals": true}]}, {"name": "SUMMARY", "slicers": [{"dim": "date", "mode": "range", "preset": "mtd"}, {"dim": "remarks"}, {"dim": "store"}, {"dim": "segment"}, {"dim": "division"}, {"dim": "vnd_state"}, {"dim": "vnd_cd"}, {"dim": "vnd_nm"}], "visuals": [{"id": "g2", "type": "table", "title": "By remark", "dims": ["remarks"], "measures": ["invoices", "lines", "mm_q", "mm_v", "fi_q", "fi_v", "diff_q", "diff_v", "tot_tax", "inv_val"], "x": 0, "y": 0, "w": 12, "h": 18, "limit": 5000, "totalsTop": true, "fullTotals": true}]}, {"name": "VND", "slicers": [{"dim": "date", "mode": "range", "preset": "mtd"}, {"dim": "remarks"}, {"dim": "store"}, {"dim": "segment"}, {"dim": "division"}, {"dim": "vnd_state"}, {"dim": "vnd_cd"}, {"dim": "vnd_nm"}], "visuals": [{"id": "g3", "type": "table", "title": "By vendor", "dims": ["vnd_cd", "vnd_nm", "vnd_city", "vnd_state", "remarks"], "measures": ["invoices", "lines", "mm_q", "mm_v", "fi_q", "fi_v", "diff_q", "diff_v", "tot_tax", "inv_val"], "x": 0, "y": 0, "w": 12, "h": 18, "limit": 5000, "totalsTop": true, "fullTotals": true}]}, {"name": "VND-STATE", "slicers": [{"dim": "date", "mode": "range", "preset": "mtd"}, {"dim": "remarks"}, {"dim": "store"}, {"dim": "segment"}, {"dim": "division"}, {"dim": "vnd_state"}, {"dim": "vnd_cd"}, {"dim": "vnd_nm"}], "visuals": [{"id": "g4", "type": "table", "title": "By vendor state", "dims": ["vnd_state", "remarks"], "measures": ["invoices", "lines", "mm_q", "mm_v", "fi_q", "fi_v", "diff_q", "diff_v", "tot_tax", "inv_val"], "x": 0, "y": 0, "w": 12, "h": 18, "limit": 5000, "totalsTop": true, "fullTotals": true}]}]}$json$,
       description = $t$Finance's VND-PUR-DATE-WISE-INV-WISE-GST-INPUT (MTD) GAP REPORT: article lines where the goods receipt (MM, GRC) and the purchase invoice (FI, PI) differ. PI PENDING = GRC with no PI yet; SHORT GRC = PI value more than GRC value; SHORT PI = PI value less than GRC value. Pick the GRC date range (default month to date).$t$, updated_at = now()
 where id = '5fd00900-de12-4ded-bcaf-ee542e6af25b';

insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status, audience_roles)
select '5fd00900-de12-4ded-bcaf-ee542e6af25b', 'library', $t$VND-PUR GST INPUT GAP (PI PENDING / SHORT GRC / SHORT PI)$t$, $t$Finance's VND-PUR-DATE-WISE-INV-WISE-GST-INPUT (MTD) GAP REPORT: article lines where the goods receipt (MM, GRC) and the purchase invoice (FI, PI) differ. PI PENDING = GRC with no PI yet; SHORT GRC = PI value more than GRC value; SHORT PI = PI value less than GRC value. Pick the GRC date range (default month to date).$t$, 'Finance', 'mis_vnd_pur_gap', $json${"pages": [{"name": "VND-INV", "slicers": [{"dim": "date", "mode": "range", "preset": "mtd"}, {"dim": "remarks"}, {"dim": "store"}, {"dim": "segment"}, {"dim": "division"}, {"dim": "vnd_state"}, {"dim": "vnd_cd"}, {"dim": "vnd_nm"}], "visuals": [{"id": "g1", "type": "table", "title": "VND-INV: article lines where GRC (MM) and PI (FI) differ", "dims": ["vnd_cd", "vnd_nm", "vnd_city", "vnd_state", "vnd_gst_no", "inv_no", "inv_dt", "date", "grc_tm", "pi_dt", "pi_tm", "pi_doc", "store", "store_name", "state", "gl_cd", "gl_nm", "segment", "division", "sub_division", "mj", "mc_cd", "art_cd", "art_desc", "remarks"], "measures": ["mm_q", "mm_v", "mm_map", "fi_q", "fi_v", "fi_map", "diff_q", "diff_v", "igst", "cgst", "sgst", "isd_cgst", "isd_sgst", "isd_igst", "tot_tax", "inv_val", "tax_rate", "pending_days"], "x": 0, "y": 0, "w": 12, "h": 18, "limit": 5000, "totalsTop": true, "fullTotals": true}]}, {"name": "SUMMARY", "slicers": [{"dim": "date", "mode": "range", "preset": "mtd"}, {"dim": "remarks"}, {"dim": "store"}, {"dim": "segment"}, {"dim": "division"}, {"dim": "vnd_state"}, {"dim": "vnd_cd"}, {"dim": "vnd_nm"}], "visuals": [{"id": "g2", "type": "table", "title": "By remark", "dims": ["remarks"], "measures": ["invoices", "lines", "mm_q", "mm_v", "fi_q", "fi_v", "diff_q", "diff_v", "tot_tax", "inv_val"], "x": 0, "y": 0, "w": 12, "h": 18, "limit": 5000, "totalsTop": true, "fullTotals": true}]}, {"name": "VND", "slicers": [{"dim": "date", "mode": "range", "preset": "mtd"}, {"dim": "remarks"}, {"dim": "store"}, {"dim": "segment"}, {"dim": "division"}, {"dim": "vnd_state"}, {"dim": "vnd_cd"}, {"dim": "vnd_nm"}], "visuals": [{"id": "g3", "type": "table", "title": "By vendor", "dims": ["vnd_cd", "vnd_nm", "vnd_city", "vnd_state", "remarks"], "measures": ["invoices", "lines", "mm_q", "mm_v", "fi_q", "fi_v", "diff_q", "diff_v", "tot_tax", "inv_val"], "x": 0, "y": 0, "w": 12, "h": 18, "limit": 5000, "totalsTop": true, "fullTotals": true}]}, {"name": "VND-STATE", "slicers": [{"dim": "date", "mode": "range", "preset": "mtd"}, {"dim": "remarks"}, {"dim": "store"}, {"dim": "segment"}, {"dim": "division"}, {"dim": "vnd_state"}, {"dim": "vnd_cd"}, {"dim": "vnd_nm"}], "visuals": [{"id": "g4", "type": "table", "title": "By vendor state", "dims": ["vnd_state", "remarks"], "measures": ["invoices", "lines", "mm_q", "mm_v", "fi_q", "fi_v", "diff_q", "diff_v", "tot_tax", "inv_val"], "x": 0, "y": 0, "w": 12, "h": 18, "limit": 5000, "totalsTop": true, "fullTotals": true}]}]}$json$, 'published', '{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}'
 where not exists (select 1 from bi.report where id = '5fd00900-de12-4ded-bcaf-ee542e6af25b');

do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  rid   constant uuid := '5fd00900-de12-4ded-bcaf-ee542e6af25b';
  fin_id uuid;
  com    record;
  rep    record;
  gap_id uuid;
  all_id uuid;
  rname  text;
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
  select id, sort_order into rep from nav.folder
   where section = 'reports' and tree = t and parent_id = com.id and lower(btrim(name)) = 'reports' and not is_archived;

  select id into gap_id from nav.folder
   where section = 'reports' and tree = t and parent_id = com.id and lower(btrim(name)) = 'gap reports' and not is_archived;
  if gap_id is null then
    gap_id := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (gap_id, 'reports', t, com.id, 'GAP REPORTS', 'Vendor purchase gap reports (finance AP-REVIEW GAP).',
            com.path || gap_id || '/', coalesce(rep.sort_order, 120) + 1);
  end if;
  insert into nav.item (folder_id, kind, url, title, sort_order)
  select gap_id, 'link', base || rid, rname, 10
   where not exists (select 1 from nav.item i where i.folder_id = gap_id and i.url ilike '%/reports/dynamic/' || rid || '%');

  select id into all_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = '00-all finance reports' and not is_archived;
  if all_id is not null then
    insert into nav.item (folder_id, kind, url, title, sort_order)
    select all_id, 'link', base || rid, rname, 455
     where not exists (select 1 from nav.item i where i.folder_id = all_id and i.url ilike '%/reports/dynamic/' || rid || '%');
  end if;
end $$;
