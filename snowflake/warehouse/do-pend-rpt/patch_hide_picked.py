"""18-11-2026 user: hide fully picked lines (PEND_QTY = 0) in DO PEND RPT. Runs as DATA_PLATFORM_ADMIN."""
import sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h
c = h.SF().cur
c.execute("USE WAREHOUSE COMPUTE_WH"); c.execute("USE SCHEMA V2RETAIL.PULSE")
c.execute("select DC, count(distinct DO_NO), count(*), sum(PEND_QTY), sum(DO_QTY) from V2RETAIL.PULSE.DO_PEND_LINES group by 1 order by 1"); print("before", c.fetchall())
c.execute("select get_ddl('procedure','V2RETAIL.PULSE.SP_REFRESH_DO_PEND()')"); ddl = c.fetchone()[0]
open("sp_refresh_do_pend_bak_20261118b.sql", "w", encoding="utf-8").write(ddl)
old = "<> ''HU-SWAPP'';"
new = "<> ''HU-SWAPP''\n  and coalesce(u.PEND_QTY, 0) > 0;  -- 18-Nov-2026 user: hide fully picked lines (0 pending)\n "
assert ddl.count(old) == 1 and "hide fully picked" not in ddl
c.execute(ddl.replace(old, new))
c.execute("call V2RETAIL.PULSE.SP_REFRESH_DO_PEND()"); print(c.fetchone())
c.execute("select DC, count(distinct DO_NO), count(*), sum(PEND_QTY), sum(DO_QTY), count_if(PEND_QTY<=0) from V2RETAIL.PULSE.DO_PEND_LINES group by 1 order by 1"); print("after", c.fetchall())
c.execute("select ART, BIN, DO_QTY, SCAN_QTY, PEND_QTY from V2RETAIL.PULSE.DO_PEND_LINES where DO_NO = '8003468174'"); print("8003468174", c.fetchall())
