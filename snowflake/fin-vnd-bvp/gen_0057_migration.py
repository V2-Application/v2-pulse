# Writes db/migrations/0057_fin_vnd_booking_vs_paid.sql (run from the repo root).
# Ram Sir's Vendor Wise Booking Vs Paid (FinanceHUB Ledger Reconciliation > Booking vs Paid) in V2Pulse:
#   03-SUMMARY_PAID, 02-TD_MTD_PAID (vendor, as of the day picked) and 01-DETAIL-BILL-Vs-PAID (vendor lines).
# Set DEF_JSON=<file> to also write the dataset + definition as JSON (for bi.validate_definition / _validate_dataset).
import json, os

RID = "573ca398-b5f2-4870-85fa-b80eb1b568a7"
CODE = "fin_vnd_bvp"
NAME = "VENDOR WISE BOOKING VS PAID"
ROLES = "{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}"
DESC = ("Ram Sir's Vendor Wise Booking Vs Paid (as on FinanceHUB > Ledger Reconciliation > Booking vs Paid): per vendor, "
        "opening and closing dues with bookings, payments, credit memos and adjustments for the day, month to date and FY to date. "
        "Pick ONE day on 03-SUMMARY_PAID / 02-TD_MTD_PAID (a range adds up TD over the range; OP, CL, MTD and YTD show its last day). "
        "01-DETAIL-BILL-Vs-PAID lists every vendor line on the day it counts. Bookings and credit memos count on the bill date, "
        "payments on the clearing date, adjustments on the clearing date (open ones on the bill date). "
        "Use Values in = Lakh for Ram Sir's sheet.")

dims = [
    {"key": "kind", "label": "ROW KIND", "col": "KIND", "type": "text", "group": "Parameter"},
    {"key": "date", "label": "DATE (as of / counted on)", "col": "BVP_DATE", "type": "date", "group": "Time"},
    {"key": "month", "label": "Month", "col": "BVP_DATE", "type": "date", "group": "Time", "grain": "month"},
    {"key": "last_refreshed", "label": "Last refreshed", "col": "LAST_REFRESHED", "type": "text", "group": "Time"},
    {"key": "vendor_code", "label": "V CODE", "col": "VENDOR_CODE", "type": "text", "group": "Vendor"},
    {"key": "vendor_name", "label": "V NAME", "col": "VENDOR_NAME", "type": "text", "group": "Vendor"},
    {"key": "vendor_city", "label": "V CITY", "col": "VENDOR_CITY", "type": "text", "group": "Vendor"},
    {"key": "class", "label": "TYPE", "col": "CLASS", "type": "text", "group": "Document"},
    {"key": "doc_type", "label": "DOC TYPE", "col": "DOC_TYPE", "type": "text", "group": "Document"},
    {"key": "doc_no", "label": "DOC NO", "col": "DOC_NO", "type": "text", "group": "Document"},
    {"key": "fiscal_year", "label": "FY", "col": "FISCAL_YEAR", "type": "text", "group": "Document"},
    {"key": "line_no", "label": "LINE", "col": "LINE_NO", "type": "text", "group": "Document"},
    {"key": "bill_ref", "label": "BILL NO", "col": "BILL_REF", "type": "text", "group": "Document"},
    {"key": "bill_date", "label": "BILL DT", "col": "BILL_DATE", "type": "date", "group": "Document"},
    {"key": "posting_date", "label": "POSTING DT", "col": "POSTING_DATE", "type": "date", "group": "Document"},
    {"key": "clearing_date", "label": "CLEARING / PAYMENT DT", "col": "CLEARING_DATE", "type": "date", "group": "Document"},
    {"key": "clearing_doc", "label": "CLEARING DOC", "col": "CLEARING_DOC", "type": "text", "group": "Document"},
    {"key": "status", "label": "STATUS", "col": "STATUS", "type": "text", "group": "Document"},
]


def v(key, label, col, ta):     # a value (Rs; the viewer's "Values in" turns it into lakh / crore)
    return {"key": key, "label": label, "col": col, "agg": "sum", "format": "inr", "time_agg": ta}


def c(key, label, col, ta):     # a count (never scaled)
    return {"key": key, "label": label, "col": col, "agg": "sum", "format": "count", "time_agg": ta}


# OP / CL / MTD / YTD are as-of figures (time_agg last: over a range the last day's value); TD is the day's flow (sum).
def flow(prefix, grp, labels, cnt):
    td, mtd, ytd = labels
    return [v(prefix + "_td_v", grp + " " + td, prefix.upper() + "_TD_V", "sum"),
            c(prefix + "_td_c", grp + " " + cnt, prefix.upper() + "_TD_C", "sum"),
            v(prefix + "_mtd_v", grp + " " + mtd, prefix.upper() + "_MTD_V", "last"),
            c(prefix + "_mtd_c", grp + " " + cnt, prefix.upper() + "_MTD_C", "last"),
            v(prefix + "_ytd_v", grp + " " + ytd, prefix.upper() + "_YTD_V", "last"),
            c(prefix + "_ytd_c", grp + " " + cnt, prefix.upper() + "_YTD_C", "last")]


def cols(m, col_of):
    for x in m:
        x["col"] = col_of[x["key"]]
    return m


SUMCOL = {}
for p, base in (("pur", "BK"), ("bkd", "BK"), ("pay", "PAY"), ("cn", "CN"), ("adj", "ADJ")):
    for per in ("td", "mtd", "ytd"):
        SUMCOL["%s_%s_v" % (p, per)] = "%s_%s_VAL" % (per.upper(), base)
        SUMCOL["%s_%s_c" % (p, per)] = "%s_%s_COUNT" % (per.upper(), base)
SUMCOL.update({"op_c": "OP_COUNT", "op_v": "OP_VAL", "cl_c": "CL_COUNT", "cl_v": "CL_VAL",
               "cl2_c": "CL_COUNT", "cl2_v": "CL_VAL"})

summary_meas = cols([
    c("op_c", "OP VAL Bill Count", "", "last"), v("op_v", "OP VAL Due Val", "", "last"),
    c("cl_c", "CL VAL-V2 Bill Count", "", "last"), v("cl_v", "CL VAL-V2 Due Val", "", "last"),
    c("cl2_c", "CL VAL Bill Count", "", "last"), v("cl2_v", "CL VAL Due Val", "", "last"),
    *flow("pur", "PURCHASE DETAILS", ("TD Pur Val", "MTD Pur Val", "YTD Booking Val"), "Bill Count"),
    *flow("bkd", "BOOKING DETAILS", ("TD Booking Val", "MTD Booking Val", "YTD Booking Val"), "Bill Count"),
    *flow("pay", "PAYMENT DETAILS", ("TD Payment", "MTD Payment", "YTD Payment"), "Bill Count"),
    *flow("cn", "CREDIT MEMO DETAILS", ("TD CREDIT MEMO", "MTD CREDIT MEMO", "YTD CREDIT MEMO"), "Credit Note Count"),
    *flow("adj", "ADJUSTMENT DETAILS", ("TD Adjustment", "MTD Adjustment", "YTD Adjustment"), "Count"),
], SUMCOL)

detail_meas = [
    c("d_bk_c", "BOOKING-DETAIL BILL COUNT", "BOOKING_COUNT", "sum"),
    v("d_bk_v", "BOOKING-DETAIL BILL VAL", "BOOKING_VAL", "sum"),
    v("d_pay_v", "PAYMENT DETAILS PAYMENT VAL", "PAYMENT_VAL", "sum"),
    c("d_cn_c", "CREDIT MEMO DETAILS COUNT", "CN_COUNT", "sum"),
    v("d_cn_v", "CREDIT MEMO DETAILS BILL VAL", "CN_VAL", "sum"),
    c("d_adj_c", "ADJUSTMENT-DETAIL ADJUSTMNT COUNT", "ADJ_COUNT", "sum"),
    v("d_adj_v", "ADJUSTMENT-DETAIL ADJUSTMNT VAL", "ADJ_VAL", "sum"),
]
meas = summary_meas + detail_meas
assert len({m["key"] for m in meas}) == len(meas)

# Slicer state is report-wide: every page carries the same date slicer.
def slicers(preset, detail=False):
    s = [{"dim": "date", "mode": "range", "preset": preset}, {"dim": "vendor_code"}, {"dim": "vendor_name"}, {"dim": "vendor_city"}]
    return s + ([{"dim": "class"}, {"dim": "doc_type"}, {"dim": "status"}] if detail else [])


VEND = ["vendor_code", "vendor_name", "vendor_city"]
BANDS_SUM = ["OP VAL", "CL VAL-V2", "PURCHASE DETAILS", "PAYMENT DETAILS", "CREDIT MEMO DETAILS", "ADJUSTMENT DETAILS"]
BANDS_TDM = ["OP VAL", "CL VAL", "BOOKING DETAILS", "PAYMENT DETAILS", "CREDIT MEMO DETAILS", "ADJUSTMENT DETAILS"]
k = lambda p: [p + "_td_v", p + "_td_c", p + "_mtd_v", p + "_mtd_c", p + "_ytd_v", p + "_ytd_c"]
TABLE = {"type": "table", "x": 0, "y": 0, "w": 12, "h": 22, "totalsTop": True, "fullTotals": True, "fitScreen": True}

definition = {"pages": [
    {"name": "03-SUMMARY_PAID", "slicers": slicers("today"), "filters": [{"dim": "kind", "op": "in", "values": ["SUMMARY"]}],
     "visuals": [dict(TABLE, id="bvp3",
        title="03-SUMMARY_PAID: vendor dues and bookings vs payments. Pick ONE day: TD = that day, MTD = 1st of its month to it, "
              "YTD = 1-Apr to it (Values in = Lakh for Ram Sir's sheet)",
        dims=VEND, measures=["op_c", "op_v", "cl_c", "cl_v"] + k("pur") + k("pay") + k("cn") + k("adj"),
        bands=BANDS_SUM, sort={"by": "pay_ytd_v", "dir": "desc"}, limit=20000, pageRows=1000)]},
    {"name": "02-TD_MTD_PAID", "slicers": slicers("today"), "filters": [{"dim": "kind", "op": "in", "values": ["SUMMARY"]}],
     "visuals": [dict(TABLE, id="bvp2",
        title="02-TD_MTD_PAID: bookings vs payments for the day, month and FY. Pick ONE day (Values in = Lakh for Ram Sir's sheet)",
        dims=VEND, measures=["op_c", "op_v", "cl2_c", "cl2_v"] + k("bkd") + k("pay") + k("cn") + k("adj"),
        bands=BANDS_TDM, sort={"by": "pay_mtd_v", "dir": "desc"}, limit=20000, pageRows=1000)]},
    {"name": "01-DETAIL-BILL-Vs-PAID", "slicers": slicers("mtd", True),
     "filters": [{"dim": "kind", "op": "in", "values": ["DETAIL"]}],
     "visuals": [dict(TABLE, id="bvp1",
        title="01-DETAIL-BILL-Vs-PAID: every vendor line on the day it counts (bills on bill date, payments on clearing date). "
              "Pick the range; filter a vendor to see all its lines",
        dims=["vendor_code", "vendor_name", "date", "class", "doc_type", "doc_no", "bill_ref", "bill_date", "posting_date",
              "clearing_date", "clearing_doc", "status"],
        measures=[m["key"] for m in detail_meas],
        bands=["BOOKING-DETAIL", "PAYMENT DETAILS", "CREDIT MEMO DETAILS", "ADJUSTMENT-DETAIL"],
        sort={"by": "date", "dir": "asc"}, limit=5000, pageRows=1000)]},
]}
for p in definition["pages"]:
    for vis in p["visuals"]:
        assert len(vis["dims"]) <= 25 and len(vis["measures"]) <= 40, vis["id"]

J = lambda o: json.dumps(o, ensure_ascii=False)
for s in (J(dims), J(meas), J(definition), DESC, NAME):
    assert "$json$" not in s and "$t$" not in s

REFRESH = ("Every 2 hours, 08:15 to 22:15 IST (Snowflake task GOLD.TASK_REFRESH_FIN_VND_BVP -> SP_REFRESH_FIN_VND_BVP) from "
           "BRONZE BSIK / BSAK (company 1100), FY from 1-Apr.")

sql = f"""-- 24-Dec-2026 (Finance, Dhyanu): {NAME}, Ram Sir's Vendor Wise Booking Vs Paid, as FinanceHUB shows it on
-- Ledger Reconciliation > Booking vs Paid (supabase/functions/_shared/ledger-summary.ts + src/lib/ledgerReco/reportSpec.ts).
--   03-SUMMARY_PAID        per vendor as of the day picked: OP VAL, CL VAL-V2, PURCHASE / PAYMENT / CREDIT MEMO /
--                          ADJUSTMENT DETAILS, each TD / MTD / YTD value + count, biggest YTD payment first
--   02-TD_MTD_PAID         the same with Ram Sir's TD_MTD headings (CL VAL, BOOKING DETAILS), biggest MTD payment first
--   01-DETAIL-BILL-Vs-PAID every vendor line (bill / payment / credit memo / adjustment) on the day it counts
-- Date rules (user, 24-Dec-2026: "bill date + clearing date", FinanceHUB's Summary rules): bookings RE/RF/KR and credit
-- memos KG on the bill date; payments ZP/KZ (debit, cleared) on the clearing date; adjustments KA/XK on the clearing
-- date (open: bill date, signed). OP = dues open on 31-Mar; CL = dues open on the day.
-- Data: V2RETAIL.PULSE.V_FIN_VND_BVP (KIND SUMMARY = GOLD.FIN_VND_BVP_DAILY, one row per vendor-day from 1-Apr;
-- KIND DETAIL = GOLD.FIN_VND_BVP_DETAIL), built by GOLD.SP_REFRESH_FIN_VND_BVP, task every 2 hours. See snowflake/fin-vnd-bvp/.
-- Checked 24-Dec-2026: FinanceHUB's ledgerSummarySql run on the same BRONZE gives the same 28 figures for every vendor
-- as of 24-Dec, 23-Dec and 30-Nov (0 vendors differ); detail totals = the summary's TD / MTD / YTD.
-- Not here (FinanceHUB-only data): Cr Days, Site Name, Cl Val-VDR (the vendor's uploaded ledger), Remarks.
--
-- 1. Dataset {CODE} (created, or its fields refreshed). snapshot_dim = date, so OP / CL / MTD / YTD (time_agg last)
--    show the last day of a picked range and TD adds up.
-- 2. Library report {NAME} (created once; its pages refreshed on a re-run).
-- 3. Linked in FINANCE > COMMERCIAL > REPORTS (the REPORTS folder is created when COMMERCIAL has none) and in
--    00-ALL FINANCE REPORTS.
-- * Only the dept:FINANCE reports tree is written. Safe to re-run. The links are skipped when FINANCE > COMMERCIAL is missing.

insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,
                        refresh_note, status, audience_roles, cache_seconds)
values ('{CODE}', 'VENDOR WISE BOOKING VS PAID',
        $t$Vendor dues (opening / closing) with bookings, payments, credit memos and adjustments per day, month to date and FY to date (KIND SUMMARY), and every vendor line on the day it counts (KIND DETAIL).$t$,
        'V2RETAIL.PULSE.V_FIN_VND_BVP',
        $json${J(dims)}$json$,
        $json${J(meas)}$json$,
        'date', null,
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

do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  rid   constant uuid := '{RID}';
  fin_id uuid;
  com_id uuid;
  com_path text;
  rep_id uuid;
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
  select id, path into com_id, com_path from nav.folder
   where section = 'reports' and tree = t and parent_id = fin_id and upper(btrim(name)) = 'COMMERCIAL' and not is_archived;
  if com_id is null then
    return;
  end if;
  select id into rep_id from nav.folder
   where section = 'reports' and tree = t and parent_id = com_id and lower(btrim(name)) = 'reports' and not is_archived;
  if rep_id is null then   -- COMMERCIAL > REPORTS, as REVENUE > REPORTS (sort 120)
    rep_id := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (rep_id, 'reports', t, com_id, 'REPORTS', 'Commercial (vendor) finance reports.', com_path || rep_id || '/', 120);
  end if;

  select coalesce(max(sort_order), 0) + 1 into ord from nav.item where folder_id = rep_id;
  insert into nav.item (folder_id, kind, url, title, sort_order)
  select rep_id, 'link', base || rid, rname, ord
   where not exists (select 1 from nav.item i where i.folder_id = rep_id and i.url ilike '%/reports/dynamic/' || rid || '%');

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
out = os.path.join("db", "migrations", "0057_fin_vnd_booking_vs_paid.sql")
open(out, "w", encoding="utf-8", newline="\n").write(sql)
if os.environ.get("DEF_JSON"):
    json.dump({"dataset": {"code": CODE, "name": "VENDOR WISE BOOKING VS PAID", "source_object": "V2RETAIL.PULSE.V_FIN_VND_BVP",
                           "dimensions": dims, "measures": meas, "snapshot_dim": "date", "scope_column": None},
               "report": {"definition": definition}},
              open(os.environ["DEF_JSON"], "w", encoding="utf-8"), indent=1)
print(out)
