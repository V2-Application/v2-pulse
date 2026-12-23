"""Writes db/migrations/0049_fin_vnd_pur_gst_gap_report.sql in the v2-pulse clone (argv[1] = repo root)."""
import json
import sys

RID = "5fd00900-de12-4ded-bcaf-ee542e6af25b"
NAME = "VND-PUR GST INPUT GAP (PI PENDING / SHORT GRC / SHORT PI)"
ROLES = "{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}"


def D(key, label, col, group, typ="text", **extra):
    return {"key": key, "label": label, "col": col, "type": typ, "group": group, **extra}


def M(key, label, col, fmt="inr", agg="sum"):
    return {"key": key, "label": label, "col": col, "agg": agg, "format": fmt, "time_agg": "sum"}


dims = [
    D("date", "GRC DT", "GRC_DATE", "Time", "date"), D("month", "Month", "GRC_DATE", "Time", "date", grain="month"),
    D("last_refreshed", "Last refreshed", "LAST_REFRESHED", "Time"),
    D("remarks", "REMARKS", "REMARKS", "Parameter"),
    D("vnd_cd", "VND CD", "VND_CD", "Vendor"), D("vnd_nm", "VND NM", "VND_NM", "Vendor"),
    D("vnd_city", "VND CITY", "VND_CITY", "Vendor"), D("vnd_state", "VND STATE", "VND_STATE", "Vendor"),
    D("vnd_gst_no", "GSTN NO", "VND_GST_NO", "Vendor"),
    D("inv_no", "VND INV", "INV_NO", "Document"), D("inv_dt", "INV DT", "INV_DT", "Document", "date"),
    D("grc_tm", "GRC TM", "GRC_TM", "Document"), D("pi_dt", "PI DT", "PI_DT", "Document", "date"),
    D("pi_tm", "PI TM", "PI_TM", "Document"), D("pi_doc", "PI DOC", "PI_DOC", "Document"), D("po_no", "PO NO", "PO_NO", "Document"),
    D("store", "ST-CD", "ST_CD", "Store"), D("store_name", "ST-NM", "ST_NM", "Store"), D("state", "ST STATE", "ST_STATE", "Store"),
    D("gl_cd", "GL-CD", "GL_CD", "Account"), D("gl_nm", "GL-NM", "GL_NM", "Account"),
    D("segment", "SEG", "SEG", "Merchandise"), D("division", "DIV", "DIV", "Merchandise"),
    D("sub_division", "SUB DIV", "SUB_DIV", "Merchandise"), D("mj", "MJ", "MJ", "Merchandise"),
    D("mc_cd", "MC-CD", "MC_CD", "Merchandise"), D("art_cd", "ART CD", "ART_CD", "Article"), D("art_desc", "ART DESC", "ART_DESC", "Article"),
]
meas = [
    M("mm_q", "MM PUR QTY", "MM_Q", "num"), M("mm_v", "MM PUR VAL", "MM_V"),
    {"key": "mm_map", "label": "MM MAP", "agg": "ratio", "num": "mm_v", "den": "mm_q", "format": "num"},
    M("fi_q", "FI PUR QTY", "FI_Q", "num"), M("fi_v", "FI PUR VAL", "FI_V"),
    {"key": "fi_map", "label": "FI MAP", "agg": "ratio", "num": "fi_v", "den": "fi_q", "format": "num"},
    M("diff_q", "DIFF QTY", "DIFF_Q", "num"), M("diff_v", "DIFF VAL", "DIFF_V"),
    M("igst", "IGST", "IGST"), M("cgst", "CGST", "CGST"), M("sgst", "SGST", "SGST"),
    M("isd_cgst", "ISD-CGST", "ISD_CGST"), M("isd_sgst", "ISD-SGST", "ISD_SGST"), M("isd_igst", "ISD-IGST", "ISD_IGST"),
    M("tot_tax", "TOT-TAX VAL", "TOT_TAX"), M("inv_val", "TTL-INV VAL", "INV_VAL"),
    M("tax_rate", "TAX RATE%", "TAX_RATE", "num", "max"),
    M("pending_days", "PI PENDING DAYS", "PENDING_DAYS", "num", "max"),
    M("invoices", "INVOICES", "INV_KEY", "num", "count_distinct"),
    M("lines", "ARTICLE LINES", "ART_CD", "num", "count"),
]


def T(vid, title, d, m, **extra):
    return {"id": vid, "type": "table", "title": title, "dims": d, "measures": m, "x": 0, "y": 0, "w": 12, "h": 18,
            "limit": 5000, "totalsTop": True, "fullTotals": True, **extra}


sl = [{"dim": "date", "mode": "range", "preset": "mtd"}, {"dim": "remarks"}, {"dim": "store"}, {"dim": "segment"},
      {"dim": "division"}, {"dim": "vnd_state"}, {"dim": "vnd_cd"}, {"dim": "vnd_nm"}]
inv_dims = ["vnd_cd", "vnd_nm", "vnd_city", "vnd_state", "vnd_gst_no", "inv_no", "inv_dt", "date", "grc_tm", "pi_dt", "pi_tm",
            "pi_doc", "store", "store_name", "state", "gl_cd", "gl_nm", "segment", "division", "sub_division", "mj", "mc_cd",
            "art_cd", "art_desc", "remarks"]
inv_meas = ["mm_q", "mm_v", "mm_map", "fi_q", "fi_v", "fi_map", "diff_q", "diff_v", "igst", "cgst", "sgst", "isd_cgst",
            "isd_sgst", "isd_igst", "tot_tax", "inv_val", "tax_rate", "pending_days"]
sum_meas = ["invoices", "lines", "mm_q", "mm_v", "fi_q", "fi_v", "diff_q", "diff_v", "tot_tax", "inv_val"]
definition = {"pages": [
    {"name": "VND-INV", "slicers": sl, "visuals": [T("g1", "VND-INV: article lines where GRC (MM) and PI (FI) differ", inv_dims, inv_meas)]},
    {"name": "SUMMARY", "slicers": sl, "visuals": [T("g2", "By remark", ["remarks"], sum_meas)]},
    {"name": "VND", "slicers": sl, "visuals": [T("g3", "By vendor", ["vnd_cd", "vnd_nm", "vnd_city", "vnd_state", "remarks"], sum_meas)]},
    {"name": "VND-STATE", "slicers": sl, "visuals": [T("g4", "By vendor state", ["vnd_state", "remarks"], sum_meas)]},
]}

j = lambda o: "$json$" + json.dumps(o) + "$json$"
DESC = ("Finance's VND-PUR-DATE-WISE-INV-WISE-GST-INPUT (MTD) GAP REPORT: article lines where the goods receipt (MM, GRC) "
        "and the purchase invoice (FI, PI) differ. PI PENDING = GRC with no PI yet; SHORT GRC = PI value more than GRC "
        "value; SHORT PI = PI value less than GRC value. Pick the GRC date range (default month to date).")
sql = f"""-- 22-Dec-2026 (Finance, Dhyanu): VND-PUR GST INPUT GAP report, article level.
-- Finance's VND-PUR-DATE-WISE-INV-WISE-GST-INPUT-( MTD )-GAP-REPORT (AP-REVIEW GAP > VND PUR): the article lines of vendor
-- purchases where the goods receipt (MM, GRC) and the purchase invoice (FI, PI) differ.
--   PI PENDING  GRC posted, no PI yet
--   SHORT GRC   PI posted, DIFF = MM - FI below 0 (the bill is more than the GRC value)
--   SHORT PI    PI posted, DIFF above 0 (the bill is less than the GRC value)
-- Data: V2RETAIL.PULSE.V_MIS_VND_PUR_GAP <- GOLD.MIS_VND_PUR_GAP (SP_REFRESH_VND_PUR_GAP) <- GOLD.GST_IN_VND_GAP_RAW, written
-- by the VM job gst_input_gold.py (05:55 IST) from SAP ZMM_VND_PUR, the same lines as 02-VND-PUR-DATE-WISE.
--
-- 1. Dataset mis_vnd_pur_gap (created, or its fields refreshed).
-- 2. Library report {NAME} (created once; its pages refreshed on a re-run).
-- 3. Linked in FINANCE > COMMERCIAL > GAP REPORTS (the folder is created just after COMMERCIAL > REPORTS if missing)
--    and in 00-ALL FINANCE REPORTS.
-- * Only the dept:FINANCE reports tree is written. Safe to re-run. The links are skipped when FINANCE > COMMERCIAL is missing.

insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,
                        refresh_note, status, audience_roles, cache_seconds)
values ('mis_vnd_pur_gap', 'VND-PUR GST INPUT GAP',
        $t$Vendor purchase article lines where GRC (MM) and PI (FI) differ, or no PI yet (SAP ZMM_VND_PUR).$t$,
        'V2RETAIL.PULSE.V_MIS_VND_PUR_GAP',
        {j(dims)},
        {j(meas)},
        null, null,
        $t$Daily 05:55 IST: SAP ZMM_VND_PUR, month to date re-read each morning. Earlier months stay as last read.$t$,
        'live', '{ROLES}', 900)
on conflict (code) do update set description = excluded.description, source_object = excluded.source_object,
    dimensions = excluded.dimensions, measures = excluded.measures, refresh_note = excluded.refresh_note, updated_at = now();

update bi.report
   set definition = {j(definition)},
       description = $t${DESC}$t$, updated_at = now()
 where id = '{RID}';

insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status, audience_roles)
select '{RID}', 'library', $t${NAME}$t$, $t${DESC}$t$, 'Finance', 'mis_vnd_pur_gap', {j(definition)}, 'published', '{ROLES}'
 where not exists (select 1 from bi.report where id = '{RID}');

do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  rid   constant uuid := '{RID}';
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
"""
open(sys.argv[1] + "/db/migrations/0049_fin_vnd_pur_gst_gap_report.sql", "w", encoding="utf-8", newline="\n").write(sql)
print("written", len(sql))
