"""Vendor capacity GAP views for the V2Pulse dashboard (user 30-10-2026: "make the dashboard also to see the gap in this master").
PULSE.V_SRC_VEND_CAP_GAP       one row per vendor: vendors in ZVEND_CAPACITY + merchandise (ZMNB) PO vendors of this FY
                               that have NO capacity record. Per field MISS_<field> = 1 when blank / "-" / NA (and 0 for
                               the SAP numeric capacity / turnover qty fields, which SAP stores as 0 when not entered).
PULSE.V_SRC_VEND_CAP_GAP_FIELD one row per capacity field: vendors filled / missing, fill %.
Safe to re-run."""
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect  # noqa: E402

FY_START = "20260401"
# (view column, label, zero counts as missing)
FIELDS = [
    ("VENDOR_TYPE", "Vendor type", False), ("VENDOR_RATING", "Vendor rating", False),
    ("PAYMENT_TERM_DAYS", "Payment term (days)", False), ("NO_OF_EMPLOYEES", "No. of employees", False),
    ("FACTORY_AREA", "Factory area", False), ("NO_OF_FLOORS", "No. of floors", False),
    ("TOTAL_IN_HOUSE", "Total in-house", False), ("TOTAL_JOB_WORK", "Total job work", False),
    ("MONTHLY_PRODUCTION_CAPACITY", "Monthly production capacity", True), ("MOQ", "MOQ", False),
    ("YEARLY_TURNOVER_QTY", "Yearly turnover qty", True), ("YEARLY_TURNOVER_VALUE", "Yearly turnover value", False),
    ("TURNOVER_WITH_V2_QTY", "Turnover with V2 qty", False), ("TURNOVER_WITH_V2_VALUE", "Turnover with V2 value", False),
    ("FABRIC_IN_HOUSE", "Fabric in-house", False), ("STITCHING_MODE", "Stitching mode", False),
    ("WAREHOUSE_SPACE_FOR_V2", "Warehouse space for V2", False), ("COST_SHEET", "Cost sheet", False),
    ("COST_SHEET_MARGIN", "Cost sheet margin", False), ("ASSOCIATED_BRANDS", "Associated brands", False),
    ("QC_PERSON", "QC person", False), ("TOTAL_FINAL_V2_QTY", "Total final V2 qty", True),
    ("TOTAL_FINAL_V2_VALUE", "Total final V2 value", False),
]


def miss(col, zero):
    v = f"trim(to_varchar(m.{col}))"
    cond = f"nullif({v}, '') is null or upper({v}) in ('-', '--', 'NA', 'N/A', '.', 'NIL')"
    if zero:
        cond += f" or try_to_decimal({v}, 18, 3) = 0"
    return f"iff(m.VENDOR_CODE is null, null, iff({cond}, 1, 0))"


miss_cols = ",\n  ".join(f"{miss(c, z)} as MISS_{c}" for c, _, z in FIELDS)
miss_sum = " + ".join(f"MISS_{c}" for c, _, _ in FIELDS)
miss_list = ", ".join(f"iff(MISS_{c} = 1, '{lbl}', null)" for c, lbl, _ in FIELDS)
N = len(FIELDS)

VENDOR_SQL = f"""
create or replace view V2RETAIL.PULSE.V_SRC_VEND_CAP_GAP copy grants
comment = 'V2Pulse vendor capacity GAP (one row per vendor): capacity-master vendors with missing fields + merchandise PO vendors (ZMNB, PO date from {FY_START}) with no capacity record. Built by Desktop\\\\ZVEND_CAPACITY\\\\create_gap_view.py.'
as
with po as (
  select ltrim(LIFNR, '0') as VENDOR_CODE, count(distinct EBELN) as PO_COUNT_FY,
         max(try_to_date(BEDAT, 'YYYYMMDD')) as LAST_PO_DATE
  from V2RETAIL.BRONZE.EKKO
  where BSART = 'ZMNB' and BEDAT >= '{FY_START}' and LIFNR <> '' and coalesce(LOEKZ, '') = ''
  group by 1
),
lf as (select ltrim(LIFNR, '0') as VENDOR_CODE, NAME1, ORT01, try_to_date(nullif(ERDAT, '00000000'), 'YYYYMMDD') as ERDAT
       from V2RETAIL.BRONZE.LFA1),
keys as (select VENDOR_CODE from V2RETAIL.PULSE.V_MST_VEND_CAPACITY union select VENDOR_CODE from po),
b as (
  select k.VENDOR_CODE,
  coalesce(m.VENDOR_NAME, lf.NAME1) as VENDOR_NAME,
  coalesce(nullif(m.CITY, ''), lf.ORT01) as CITY,
  coalesce(nullif(m.VENDOR_TYPE, ''), '(BLANK)') as VENDOR_TYPE,
  lf.ERDAT as VENDOR_CREATED_ON,
  iff(m.VENDOR_CODE is null, 'NO', 'YES') as IN_CAPACITY_MASTER,
  m.CREATED_ON as CAPACITY_CREATED_ON,
  coalesce(m.CREATED_BY, '(NO RECORD)') as CAPACITY_CREATED_BY,
  coalesce(po.PO_COUNT_FY, 0) as PO_COUNT_FY,
  po.LAST_PO_DATE,
  iff(po.VENDOR_CODE is null, 'NO', 'YES') as PO_THIS_FY,
  {miss_cols}
  from keys k
  left join V2RETAIL.PULSE.V_MST_VEND_CAPACITY m on m.VENDOR_CODE = k.VENDOR_CODE
  left join lf on lf.VENDOR_CODE = k.VENDOR_CODE
  left join po on po.VENDOR_CODE = k.VENDOR_CODE
)
select b.*,
  1 as VENDORS,
  iff(IN_CAPACITY_MASTER = 'YES', 1, 0) as VENDORS_IN_MASTER,
  iff(IN_CAPACITY_MASTER = 'NO', 1, 0) as VENDORS_NO_RECORD,
  iff(IN_CAPACITY_MASTER = 'YES', {N}, null) as FIELDS_TOTAL,
  {miss_sum} as FIELDS_MISSING,
  {N} - ({miss_sum}) as FIELDS_FILLED,
  round(({N} - ({miss_sum})) / {N}, 4) as FILL_PCT,
  case when IN_CAPACITY_MASTER = 'NO' then 'NO CAPACITY RECORD'
       when ({miss_sum}) = 0 then 'COMPLETE'
       when ({N} - ({miss_sum})) / {N} >= 0.75 then '75-99% FILLED'
       when ({N} - ({miss_sum})) / {N} >= 0.50 then '50-74% FILLED'
       else 'BELOW 50% FILLED' end as GAP_STATUS,
  iff(IN_CAPACITY_MASTER = 'NO', 'ALL (no capacity record)', array_to_string(array_construct_compact({miss_list}), ', ')) as MISSING_FIELDS,
  to_varchar(convert_timezone('Asia/Kolkata', current_timestamp()), 'DD-MM-YYYY HH24:MI') as LAST_REFRESHED
from b
"""

field_rows = "\n  union all ".join(
    f"select {i + 1} as SEQ, '{c}' as FIELD_CODE, '{lbl}' as FIELD_NAME, count(*) as VENDORS_IN_MASTER, "
    f"sum(MISS_{c}) as VENDORS_MISSING from g" for i, (c, lbl, _) in enumerate(FIELDS))
FIELD_SQL = f"""
create or replace view V2RETAIL.PULSE.V_SRC_VEND_CAP_GAP_FIELD copy grants
comment = 'V2Pulse vendor capacity GAP by field: vendors in ZVEND_CAPACITY that filled / left blank each field.'
as
with g as (select * from V2RETAIL.PULSE.V_SRC_VEND_CAP_GAP where IN_CAPACITY_MASTER = 'YES'),
f as ({field_rows})
select SEQ, FIELD_NAME, FIELD_CODE, VENDORS_IN_MASTER, VENDORS_IN_MASTER - VENDORS_MISSING as VENDORS_FILLED, VENDORS_MISSING,
  round((VENDORS_IN_MASTER - VENDORS_MISSING) / nullif(VENDORS_IN_MASTER, 0) * 100, 1) as FILL_PCT,
  to_varchar(convert_timezone('Asia/Kolkata', current_timestamp()), 'DD-MM-YYYY HH24:MI') as LAST_REFRESHED
from f
"""

if __name__ == "__main__":
    conn = connect()
    cur = conn.cursor()
    print(cur.execute("select current_role()").fetchone())
    for sql, v in ((VENDOR_SQL, "V_SRC_VEND_CAP_GAP"), (FIELD_SQL, "V_SRC_VEND_CAP_GAP_FIELD")):
        cur.execute(sql)
        cur.execute(f"grant select on view V2RETAIL.PULSE.{v} to role PULSE_SVC_ROLE")
    for r in cur.execute("select IN_CAPACITY_MASTER, GAP_STATUS, count(*), sum(PO_COUNT_FY), round(avg(FILL_PCT), 3) "
                         "from V2RETAIL.PULSE.V_SRC_VEND_CAP_GAP group by 1, 2 order by 1, 2").fetchall():
        print(r)
    for r in cur.execute("select * from V2RETAIL.PULSE.V_SRC_VEND_CAP_GAP_FIELD order by SEQ").fetchall():
        print(r)
