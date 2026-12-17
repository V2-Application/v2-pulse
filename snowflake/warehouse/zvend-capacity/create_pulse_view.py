"""Create PULSE.V_MST_VEND_CAPACITY (V2Pulse SOURCING master) over BRONZE.ZVEND_CAPACITY. Safe to re-run.
30-10-2026: + VENDOR_CREATED_ON = SAP vendor master creation date (LFA1.ERDAT); CREATED_ON is the capacity entry date."""
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect  # noqa: E402

SQL = """
create or replace view V2RETAIL.PULSE.V_MST_VEND_CAPACITY copy grants
comment = 'V2Pulse master: Vendor capacity master (SAP ZVEND_CAPACITY, one row per vendor). Source BRONZE.ZVEND_CAPACITY, full reload daily. Free-text SAP fields kept as entered (may hold "-").'
as select
  ltrim(c.LIFNR, '0')                       as VENDOR_CODE,
  c.NAME1                                     as VENDOR_NAME,
  c.ORT01                                     as CITY,
  upper(VEND_TYPE)                          as VENDOR_TYPE,
  VEND_RATING                               as VENDOR_RATING,
  PAY_TERM                                  as PAYMENT_TERM_DAYS,
  NO_OF_EMP                                 as NO_OF_EMPLOYEES,
  FACT_AREA                                 as FACTORY_AREA,
  NO_OF_FLOOR                               as NO_OF_FLOORS,
  try_to_number(TTL_HOUSE)                  as TOTAL_IN_HOUSE,
  try_to_number(TTL_JOB_WORK)               as TOTAL_JOB_WORK,
  try_to_decimal(MONTH_PRD_CAP, 18, 3)      as MONTHLY_PRODUCTION_CAPACITY,
  MOQ,
  try_to_decimal(TTL_TVER_YRLY_Q, 18, 3)    as YEARLY_TURNOVER_QTY,
  TTL_TVER_YRLY_V                           as YEARLY_TURNOVER_VALUE,
  TTL_TOVR_V2_Q                             as TURNOVER_WITH_V2_QTY,
  TTL_TOVR_V2_V                             as TURNOVER_WITH_V2_VALUE,
  FAB_IN_HOUSE                              as FABRIC_IN_HOUSE,
  MODE_STICHING                             as STITCHING_MODE,
  WH_SPACE_V2                               as WAREHOUSE_SPACE_FOR_V2,
  COST_SHEET,
  COST_SHEET_MARGIN,
  ASSOC_BRANDS                              as ASSOCIATED_BRANDS,
  QC_PERSON,
  try_to_decimal(TT_FINL_V2_QTY, 18, 3)     as TOTAL_FINAL_V2_QTY,
  TT_FINL_V2_VALUE                          as TOTAL_FINAL_V2_VALUE,
  try_to_date(nullif(c.ERDAT, '00000000'), 'YYYYMMDD') as CREATED_ON,
  case when c.ERZET <> '' then substr(c.ERZET,1,2)||':'||substr(c.ERZET,3,2)||':'||substr(c.ERZET,5,2) end as CREATED_AT,
  c.UNAME                                   as CREATED_BY,
  try_to_date(nullif(l.ERDAT, '00000000'), 'YYYYMMDD') as VENDOR_CREATED_ON,
  to_varchar(convert_timezone('Asia/Kolkata', c._LOADED_AT), 'DD-MM-YYYY HH24:MI') as LAST_REFRESHED
from V2RETAIL.BRONZE.ZVEND_CAPACITY c
left join V2RETAIL.BRONZE.LFA1 l on ltrim(l.LIFNR, '0') = ltrim(c.LIFNR, '0')
"""

conn = connect()
cur = conn.cursor()
print(cur.execute("select current_role()").fetchone())
cur.execute(SQL)
cur.execute("grant select on view V2RETAIL.PULSE.V_MST_VEND_CAPACITY to role PULSE_SVC_ROLE")
print(cur.execute("select count(*), count(distinct VENDOR_CODE), sum(MONTHLY_PRODUCTION_CAPACITY), max(CREATED_ON), max(LAST_REFRESHED) "
                  "from V2RETAIL.PULSE.V_MST_VEND_CAPACITY").fetchone())
