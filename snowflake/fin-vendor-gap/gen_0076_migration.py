# Writes db/migrations/0076_fin_vendor_gap.sql (run from the repo root).
# VENDOR GAP REPORT (Finance, 30-Dec-2026): ten vendor gap reports as tabs of one report (user: "WE WILL MAKE ONE GAP
# REPORT IN WHICH THESE ALL WILL BE THE TABS"; "grc is migo, exclude financiers").
# Linked in FINANCE > COMMERCIAL > GAP REPORTS and 00-ALL FINANCE REPORTS.
# Set DEF_JSON=<file> to also write the dataset + definition as JSON (for bi.validate_definition / _validate_dataset).
import json, os

RID = "29d37443-0bb7-4e4b-8448-bd4681f4f271"
CODE = "fin_vendor_gap"
NAME = "VENDOR GAP REPORT"
SRC = "V2RETAIL.PULSE.V_FIN_VENDOR_GAP"
ROLES = "{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}"
DESC = ("Ten vendor gaps in one report, one tab each: PO vs GRC (MIGO) pending, GRC vs PI pending, GRC vs PI value "
        "mismatch, vendor advances, advance vs GRC adjustment, tagged vs untagged payments, TDS, duplicate invoices, "
        "SAP vendor ledger vs creditors report, overdue payments. Financier (bill discounting) vendors left out. "
        "GAP VALUE is the amount of each gap. Data as of the previous night's SAP copy and the morning creditors report.")

T = "text"
dims = [
    {"key": "gap_type", "label": "GAP", "col": "GAP_TYPE", "type": T, "group": "Gap"},
    {"key": "gap_status", "label": "STATUS", "col": "GAP_STATUS", "type": T, "group": "Gap"},
    {"key": "age_group", "label": "AGE GROUP", "col": "AGE_GROUP", "type": T, "group": "Gap"},
    {"key": "remarks", "label": "REMARKS", "col": "REMARKS", "type": T, "group": "Gap"},
    {"key": "vendor_code", "label": "VENDOR CODE", "col": "VENDOR_CODE", "type": T, "group": "Vendor"},
    {"key": "vendor_name", "label": "VENDOR NAME", "col": "VENDOR_NAME", "type": T, "group": "Vendor"},
    {"key": "division", "label": "DIVISION", "col": "DIVISION", "type": T, "group": "Merchandise"},
    {"key": "sub_division", "label": "SUB DIVISION", "col": "SUB_DIVISION", "type": T, "group": "Merchandise"},
    {"key": "maj_cat", "label": "MAJ CAT", "col": "MAJ_CAT", "type": T, "group": "Merchandise"},
    {"key": "po_no", "label": "PO NO", "col": "PO_NO", "type": T, "group": "PO / GRC / PI"},
    {"key": "po_type", "label": "PO TYPE", "col": "PO_TYPE", "type": T, "group": "PO / GRC / PI"},
    {"key": "po_date", "label": "PO DATE", "col": "PO_DATE", "type": "date", "group": "PO / GRC / PI"},
    {"key": "delivery_date", "label": "DELIVERY DATE", "col": "DELIVERY_DATE", "type": "date", "group": "PO / GRC / PI"},
    {"key": "grc_no", "label": "GRC NO", "col": "GRC_NO", "type": T, "group": "PO / GRC / PI"},
    {"key": "grc_date", "label": "GRC DATE", "col": "GRC_DATE", "type": "date", "group": "PO / GRC / PI"},
    {"key": "pi_no", "label": "PI NO", "col": "PI_NO", "type": T, "group": "PO / GRC / PI"},
    {"key": "pi_date", "label": "PI DATE", "col": "PI_DATE", "type": "date", "group": "PO / GRC / PI"},
    {"key": "doc_type", "label": "DOC TYPE", "col": "DOC_TYPE", "type": T, "group": "Document"},
    {"key": "doc_no", "label": "DOC NO", "col": "DOC_NO", "type": T, "group": "Document"},
    {"key": "fisc_year", "label": "FISCAL YEAR", "col": "FISC_YEAR", "type": T, "group": "Document"},
    {"key": "posting_date", "label": "POSTING DATE", "col": "POSTING_DATE", "type": "date", "group": "Document"},
    {"key": "due_date", "label": "DUE DATE", "col": "DUE_DATE", "type": "date", "group": "Document"},
    {"key": "vendor_inv_no", "label": "VENDOR INV NO", "col": "VENDOR_INV_NO", "type": T, "group": "Document"},
    {"key": "tds_setup", "label": "VENDOR TDS SET-UP", "col": "TDS_SETUP", "type": T, "group": "TDS"},
    {"key": "dup_ref", "label": "DUPLICATE REFERENCE", "col": "DUP_REF", "type": T, "group": "Duplicate"},
    {"key": "cleared_by", "label": "CLEARED BY", "col": "CLEARED_BY", "type": T, "group": "Duplicate"},
    {"key": "snap_date", "label": "DATA AS OF", "col": "SNAP_DATE", "type": "date", "group": "Time"},
    {"key": "last_refreshed", "label": "Last refreshed", "col": "LAST_REFRESHED", "type": T, "group": "Time"},
]
inr = lambda k, l, c: {"key": k, "label": l, "col": c, "agg": "sum", "format": "inr"}
num = lambda k, l, c: {"key": k, "label": l, "col": c, "agg": "sum", "format": "num"}
meas = [
    {"key": "rows", "label": "ROWS", "col": "GAP_TYPE", "agg": "count", "format": "count"},
    inr("gap_v", "GAP VALUE", "GAP_VALUE"),
    {"key": "vendors", "label": "VENDORS", "col": "VENDOR_CODE", "agg": "count_distinct", "format": "count"},
    {"key": "pos", "label": "POs", "col": "PO_NO", "agg": "count_distinct", "format": "count"},
    num("po_q", "PO QTY", "PO_QTY"), num("grc_q", "GRC QTY", "GRC_QTY"), num("pi_q", "PI QTY", "PI_QTY"),
    num("pend_q", "PENDING QTY", "PENDING_QTY"),
    inr("po_v", "PO VALUE", "PO_VALUE"), inr("grc_v", "GRC VALUE", "GRC_VALUE"), inr("pi_v", "PI VALUE", "PI_VALUE"),
    inr("advance", "ADVANCE", "ADVANCE"), inr("tagged", "TAGGED ADVANCE", "TAGGED_ADV"),
    inr("untagged", "UNTAGGED ADVANCE", "UNTAGGED_ADV"), inr("payable", "PAYABLE", "PAYABLE"),
    inr("tds_base", "TDS BASE", "TDS_BASE"), inr("tds_booked", "TDS ON BILL", "TDS_BOOKED"),
    {"key": "tds_pct", "label": "TDS % ON BILL", "col": "TDS_PCT", "agg": "max", "format": "num"},
    inr("tds_exp", "TDS AS PER SET-UP", "TDS_EXPECTED"),
    inr("sap_bal", "SAP LEDGER BALANCE", "SAP_BALANCE"), inr("rep_bal", "CREDITORS REPORT NET", "REPORT_BALANCE"),
    inr("spgl", "SAP SPECIAL G/L", "SAP_SPECIAL_GL"),
    {"key": "dup_cnt", "label": "COPIES", "col": "DUP_COUNT", "agg": "max", "format": "count"},
    {"key": "dup_seq", "label": "COPY NO", "col": "DUP_SEQ", "agg": "max", "format": "count"},
    {"key": "age", "label": "AGE DAYS", "col": "AGE_DAYS", "agg": "max", "format": "count"},
]

# Slicer state is report-wide, so every page carries the same slicers and none on STATUS (a status picked on one
# tab would empty the others); click a STATUS row on a tab to narrow that tab.
SLICERS = [{"dim": "vendor_code"}, {"dim": "vendor_name"}, {"dim": "division"}, {"dim": "age_group"}]
TABLE = {"type": "table", "x": 0, "w": 12, "totalsTop": True, "fullTotals": True}

# (tab no, gap_type, page name, what the gap is, status measures, vendor measures, detail dims, detail measures)
TABS = [
    ("01", "01 PO VS GRC PENDING", "01 PO VS GRC",
     "open PO lines with PO qty above the GRC (MIGO) qty, one row per PO; NOT DUE YET = delivery date still ahead",
     ["rows", "vendors", "pend_q", "gap_v"], ["rows", "pend_q", "gap_v", "age"],
     ["vendor_code", "vendor_name", "division", "sub_division", "po_no", "po_type", "po_date", "delivery_date",
      "gap_status", "age_group"],
     ["po_q", "grc_q", "pend_q", "po_v", "grc_v", "gap_v", "age"]),
    ("02", "02 GRC VS PI PENDING", "02 GRC VS PI",
     "GRCs (MIGO) not yet fully invoiced (PI / MIRO), one row per GRC line",
     ["rows", "vendors", "pend_q", "gap_v"], ["rows", "grc_v", "pend_q", "gap_v", "age"],
     ["grc_no", "grc_date", "po_no", "po_type", "vendor_code", "vendor_name", "division", "sub_division", "maj_cat",
      "vendor_inv_no", "gap_status", "age_group"],
     ["grc_q", "grc_v", "pi_q", "pend_q", "gap_v", "age"]),
    ("03", "03 GRC VS PI VALUE MISMATCH", "03 GRC VS PI VALUE",
     "GRCs since 01-Apr-2025 fully invoiced whose PI value differs from the GRC value by more than Rs 10 and 1%",
     ["rows", "vendors", "gap_v"], ["rows", "grc_v", "pi_v", "gap_v"],
     ["po_no", "po_type", "grc_no", "grc_date", "pi_no", "pi_date", "vendor_code", "vendor_name", "division",
      "vendor_inv_no", "gap_status", "remarks"],
     ["grc_q", "pi_q", "grc_v", "pi_v", "gap_v"]),
    ("04", "04 VENDOR ADVANCE OUTSTANDING", "04 ADVANCE",
     "open vendor advances by advance type, with age since posting",
     ["rows", "vendors", "advance", "untagged"], ["rows", "advance", "untagged", "age"],
     ["vendor_code", "vendor_name", "division", "doc_type", "doc_no", "fisc_year", "posting_date", "po_no",
      "gap_status", "age_group", "remarks"],
     ["advance", "tagged", "untagged", "age"]),
    ("05", "05 ADVANCE VS GRC ADJUSTMENT PENDING", "05 ADVANCE VS GRC",
     "open advances whose PO already has a GRC: the advance is still not adjusted against the bill",
     ["rows", "vendors", "advance", "gap_v"], ["rows", "advance", "grc_v", "gap_v", "age"],
     ["vendor_code", "vendor_name", "division", "po_no", "grc_no", "grc_date", "doc_type", "doc_no", "fisc_year",
      "posting_date", "gap_status", "age_group", "remarks"],
     ["advance", "grc_q", "grc_v", "pi_v", "gap_v", "age"]),
    ("06", "06 PAYMENT TAGGED VS UNTAGGED", "06 TAGGED VS UNTAGGED",
     "open advances with their tag status; GAP VALUE = the part not tagged to a bill",
     ["rows", "vendors", "advance", "tagged", "untagged"], ["rows", "advance", "tagged", "untagged"],
     ["vendor_code", "vendor_name", "division", "doc_type", "doc_no", "fisc_year", "posting_date", "po_no",
      "gap_status", "age_group", "remarks"],
     ["advance", "tagged", "untagged", "payable", "age"]),
    ("07", "07 TDS PENDING / MISMATCH", "07 TDS",
     "open RE / KR bills where TDS on the bill does not match the vendor TDS set-up (bills that match are not listed)",
     ["rows", "vendors", "payable", "tds_booked", "gap_v"], ["rows", "payable", "tds_booked", "tds_exp", "gap_v"],
     ["vendor_code", "vendor_name", "division", "doc_type", "doc_no", "fisc_year", "posting_date", "due_date",
      "vendor_inv_no", "tds_setup", "gap_status", "remarks"],
     ["payable", "tds_base", "tds_booked", "tds_pct", "tds_exp", "gap_v"]),
    ("08", "08 DUPLICATE PI / INVOICE", "08 DUPLICATE INVOICE",
     "vendor bills since 01-Apr-2025 with the same vendor, reference and amount (after reversals); copy 1 GAP 0",
     ["rows", "vendors", "gap_v"], ["rows", "pi_v", "gap_v"],
     ["vendor_code", "vendor_name", "dup_ref", "doc_type", "doc_no", "fisc_year", "posting_date", "vendor_inv_no",
      "cleared_by", "gap_status", "remarks"],
     ["pi_v", "dup_cnt", "dup_seq", "gap_v"]),
    ("09", "09 VENDOR LEDGER VS CREDITORS", "09 LEDGER VS CREDITORS",
     "SAP vendor balance on the creditors snapshot date against the creditors report net, per vendor",
     ["rows", "sap_bal", "rep_bal", "spgl", "gap_v"], None,
     ["vendor_code", "vendor_name", "division", "gap_status", "remarks"],
     ["sap_bal", "rep_bal", "spgl", "gap_v"]),
    ("10", "10 OVERDUE VENDOR PAYMENT", "10 OVERDUE",
     "payable bills past their due date (HOLD / DRS / SOR / TBC left out); STATUS = overdue group",
     ["rows", "vendors", "payable"], ["rows", "payable", "age"],
     ["vendor_code", "vendor_name", "division", "sub_division", "doc_type", "doc_no", "fisc_year", "posting_date",
      "due_date", "vendor_inv_no", "po_no", "gap_status", "age_group", "remarks"],
     ["payable", "age"]),
]

pages = [{"name": "SUMMARY", "slicers": SLICERS, "visuals": [
    dict(TABLE, id="vg00", y=0, h=8, limit=50,
         title="All ten gaps: rows, vendors and gap value (financiers left out). Open a tab for the detail",
         dims=["gap_type"], measures=["rows", "vendors", "gap_v"], sort={"by": "gap_type", "dir": "asc"}),
    dict(TABLE, id="vg01", y=8, h=14, limit=200,
         title="Each gap by status", dims=["gap_type", "gap_status"], measures=["rows", "vendors", "gap_v"],
         sort={"by": "gap_type", "dir": "asc"}),
]}]
for no, gt, pname, what, sm, vm, dd, dm in TABS:
    vis = [dict(TABLE, id="vg%ss" % no, y=0, h=6, limit=50, title="%s: %s" % (pname, what),
                dims=["gap_status"], measures=sm, sort={"by": sm[-1], "dir": "desc"}, absSort=sm[-1])]
    y = 6
    if vm:
        vis.append(dict(TABLE, id="vg%sv" % no, y=y, h=10, limit=1000, pageRows=1000,
                        title="Vendors (biggest first, 1,000 max; totals are for all)",
                        dims=["vendor_code", "vendor_name", "division"], measures=vm,
                        sort={"by": vm[-2] if vm[-1] == "age" else vm[-1], "dir": "desc"},
                        absSort=vm[-2] if vm[-1] == "age" else vm[-1]))
        y += 10
    vis.append(dict(TABLE, id="vg%sd" % no, y=y, h=14, limit=1000, pageRows=1000,
                    title="Detail (biggest first, 1,000 rows max; totals are for all): pick a vendor or click a status",
                    dims=dd, measures=dm, sort={"by": dm[-2] if dm[-1] == "age" else dm[-1], "dir": "desc"},
                    absSort=dm[-2] if dm[-1] == "age" else dm[-1]))
    pages.append({"name": pname, "slicers": SLICERS, "filters": [{"dim": "gap_type", "op": "in", "values": [gt]}],
                  "visuals": vis})
definition = {"pages": pages}
assert len(pages) <= 12

J = lambda o: json.dumps(o, ensure_ascii=False)
for s in (J(dims), J(meas), J(definition), DESC, NAME):
    assert "$json$" not in s and "$t$" not in s

REFRESH = ("08:45, 12:45, 16:45 and 20:45 IST (Snowflake task GOLD.TASK_REFRESH_FIN_VENDOR_GAP -> "
           "SP_REFRESH_FIN_VENDOR_GAP) from the creditors report (GOLD.CREDITORS_OPEN_ITEM, latest snapshot), "
           "GOLD.FIN_GRC_PI_PENDING and BRONZE EKKO / EKPO / EKET / EKBE / BSIK / BSAK / LFA1 / LFBW "
           "(SAP copy up to the previous day).")

sql = f"""-- 30-Dec-2026 (Finance, Dhyanu): {NAME}, ten vendor gap reports as tabs of one report
-- (user: "WE WILL MAKE ONE GAP REPORT IN WHICH THESE ALL WILL BE THE TABS"; "grc is migo, exclude financiers").
--   SUMMARY                 rows / vendors / gap value per gap, and per gap and status
--   01 PO VS GRC            open PO qty not yet received (GRC = MIGO), one row per PO
--   02 GRC VS PI            GRCs not yet fully invoiced (= GRC DONE BUT PI PENDING, 0060)
--   03 GRC VS PI VALUE      invoiced GRCs whose PI value differs by more than Rs 10 and 1 pct
--   04 ADVANCE              open vendor advances and their age
--   05 ADVANCE VS GRC       open advances whose PO already has a GRC
--   06 TAGGED VS UNTAGGED   open advances, tagged vs untagged part
--   07 TDS                  open bills whose TDS does not match the vendor TDS set-up
--   08 DUPLICATE INVOICE    same vendor + reference + amount booked more than once (after reversals)
--   09 LEDGER VS CREDITORS  SAP vendor balance vs creditors report net, per vendor
--   10 OVERDUE              payable bills past the due date
-- Every tab: a STATUS table, a vendor table (not on 09, already per vendor) and a detail table (1,000 rows max,
-- totals for all). Each tab is a page filter on GAP. Financier vendors (M1, Kredx, ABCL, Ujjivan, SMFG) are left out.
-- Data: {SRC} = GOLD.FIN_VENDOR_GAP, built by GOLD.SP_REFRESH_FIN_VENDOR_GAP. See snowflake/fin-vendor-gap/.
-- Checked 30-Dec-2026 (snapshot 29-Dec): 02 = FIN_GRC_PI_PENDING (1,107 / Rs 64,38,066.68); 04 = creditors advance
-- without financiers (2,556 / Rs 21,78,68,319.02); 10 = creditors OD total (2,732 / Rs 89,79,24,273.56).
--
-- 1. Dataset {CODE} (created, or its fields refreshed).
-- 2. Library report {NAME} (created once; its pages refreshed on a re-run).
-- 3. Linked in FINANCE > COMMERCIAL > GAP REPORTS + 00-ALL FINANCE REPORTS. Safe to re-run.

insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,
                        refresh_note, status, audience_roles, cache_seconds)
values ('{CODE}', '{NAME}',
        $t$Ten vendor gaps (PO / GRC / PI, advances, TDS, duplicates, ledger, overdue), one row per gap item with its gap value.$t$,
        '{SRC}',
        $json${J(dims)}$json$,
        $json${J(meas)}$json$,
        null, null,
        $t${REFRESH}$t$,
        'live', '{ROLES}', 900)
on conflict (code) do update set description = excluded.description, source_object = excluded.source_object,
    dimensions = excluded.dimensions, measures = excluded.measures, snapshot_dim = excluded.snapshot_dim,
    refresh_note = excluded.refresh_note, updated_at = now();

update bi.report
   set definition = $json${J(definition)}$json$,
       description = $t${DESC}$t$, updated_at = now()
 where id = '{RID}';

insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status, audience_roles)
select '{RID}', 'library', $t${NAME}$t$, $t${DESC}$t$, 'Finance', '{CODE}', $json${J(definition)}$json$,
       'published', '{ROLES}'
 where not exists (select 1 from bi.report where id = '{RID}');

-- 3. Folder link: FINANCE > COMMERCIAL > GAP REPORTS (as 0060; created when missing) and 00-ALL FINANCE REPORTS.
--    Only the dept:FINANCE reports tree is written. Safe to re-run.
do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  rid   constant uuid := '{RID}';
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
"""
out = os.path.join("db", "migrations", "0076_fin_vendor_gap.sql")
open(out, "w", encoding="utf-8", newline="\n").write(sql)
if os.environ.get("DEF_JSON"):
    json.dump({"dataset": {"code": CODE, "name": NAME, "source_object": SRC,
                           "dimensions": dims, "measures": meas, "snapshot_dim": None, "scope_column": None},
               "report": {"definition": definition}},
              open(os.environ["DEF_JSON"], "w", encoding="utf-8"), indent=1)
print(out)
