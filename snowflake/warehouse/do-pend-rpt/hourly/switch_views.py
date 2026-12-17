"""Point the DO PEND views at DO_PEND_LINES_LIVE (hourly top-up); fall back to DO_PEND_LINES when the live table is
older than the nightly closing (hourly job not run yet / failed). Backups in PULSE.BAK_PROC_DDL."""
import sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect
c = connect().cursor()
COLS = """DC, PEND_TYPE, DO_NO, DO_DATE, DO_START_DATE, LAST_SCAN_DATE, SITE, STORE, STORE_NM, STO_NO, PICKER, ART, STORE_STATUS, SEG, DIV,
  MC_DESC, SECTION, FLOOR, SECTION_FLOOR, BIN, CRATE_NO, MSA_HU_TYPE, DO_QTY, SCAN_QTY, PEND_QTY, AGE_DAYS, AGEING, DO_MONTH, PEND_DO,
  NOTSTART_DO, NOTSTART_QTY, PARTIAL_DO, PARTIAL_PEND_QTY, LINE_KEY, CLOSING_DATE, LAST_REFRESHED, REFRESHED_AT, V11_QTY"""
SRC = f"""(select {COLS} from V2RETAIL.PULSE.DO_PEND_LINES_LIVE
   where (select max(CLOSING_DATE) from V2RETAIL.PULSE.DO_PEND_LINES_LIVE) >= (select max(CLOSING_DATE) from V2RETAIL.PULSE.DO_PEND_LINES)
   union all
   select {COLS} from V2RETAIL.PULSE.DO_PEND_LINES
   where (select coalesce(max(CLOSING_DATE), '1900-01-01'::date) from V2RETAIL.PULSE.DO_PEND_LINES_LIVE) < (select max(CLOSING_DATE) from V2RETAIL.PULSE.DO_PEND_LINES))"""
# V_WM_DO_PEND_LINES is owned by ACCOUNTADMIN - switched via MCP sf_query (same SQL)
c.execute(f"""create or replace view V2RETAIL.PULSE.V_WM_DO_PEND_LINES_P copy grants
COMMENT='DO PENDING dashboard (dataset wm_do_pend): DO pending lines (26-Nov-2026: PULSE.DO_PEND_LINES_LIVE = nightly closing + hourly SAP top-up, fallback DO_PEND_LINES) + STORE_STATUS_NAME + ROW_PEND_STATUS = PENDING when the DO x SEG x picker row still has pending qty > 0, else NO PENDING; LINE_PEND_STATUS per line.'
as select l.*,
  case l.STORE_STATUS when 'ACT' then 'ACTIVE' when 'IN-ACT' then 'INACTIVE' else l.STORE_STATUS end as STORE_STATUS_NAME,
  iff(sum(l.PEND_QTY) over (partition by l.DC, l.DO_NO, l.SEG, l.PICKER) > 0, 'PENDING', 'NO PENDING') as ROW_PEND_STATUS,
  iff(l.PEND_QTY > 0, 'PENDING', 'NO PENDING') as LINE_PEND_STATUS
from {SRC} l""")
c.execute("select max(LAST_REFRESHED), count(*), count(distinct DO_NO), sum(PEND_QTY) from V2RETAIL.PULSE.V_WM_DO_PEND_LINES_P")
print(c.fetchone())
