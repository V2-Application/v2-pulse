"""18-11-2026 user: DO 8003236388 in DO pending but it is done by the HU swap process, not picking.
Exclude HU swap DOs (lines in bin HU-SWAPP, = NEW_DO of ZWM_HU_SWAP) from PULSE.DO_PEND_LINES. Runs as DATA_PLATFORM_ADMIN."""
import sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h
c = h.SF().cur
c.execute("USE WAREHOUSE COMPUTE_WH"); c.execute("USE SCHEMA V2RETAIL.PULSE")
c.execute("select current_role()"); print("role", c.fetchone())
c.execute("select get_ddl('procedure','V2RETAIL.PULSE.SP_REFRESH_DO_PEND()')"); ddl = c.fetchone()[0]
open("sp_refresh_do_pend_bak_20261118.sql", "w", encoding="utf-8").write(ddl)
old = "  and coalesce(u.V11_QTY, 0) = 0;"
new = ("  and coalesce(u.V11_QTY, 0) = 0\n"
       "  and coalesce(u.BIN, '''') <> ''HU-SWAPP'';  -- 18-Nov-2026 user: HU swap DOs (bin HU-SWAPP) are done by the HU swap process, not picking -> not DO pending")
assert ddl.count(old) == 1 and "HU-SWAPP" not in ddl
c.execute(ddl.replace(old, new))
c.execute("call V2RETAIL.PULSE.SP_REFRESH_DO_PEND()"); print(c.fetchone())
c.execute("select DC, count(distinct DO_NO), sum(PEND_QTY), count_if(BIN='HU-SWAPP'), count_if(DO_NO='8003236388') from V2RETAIL.PULSE.DO_PEND_LINES group by 1 order by 1")
for r in c.fetchall(): print(r)
c.execute("show procedures like 'SP_REFRESH_DO_PEND' in schema V2RETAIL.PULSE"); print([x for x in c.fetchall()[0] if x][:4])
