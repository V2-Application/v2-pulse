"""STORE PRD-0005 (V2Pulse): (re)create view GOLD.V_STORE_PRD_0005_HU_ART (store_prd_0005.sql)
and table GOLD.STORE_PRD_0005_HU_ART. Daily refresh = Snowflake task GOLD.TASK_STORE_PRD_0005 (07:00 + 13:00 IST, truncate+insert). Usage: python build_store_prd_0005.py"""
import os, sys, time
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect

HERE = os.path.dirname(os.path.abspath(__file__))
t0 = time.time()
c = connect().cursor()
c.execute("USE ROLE PROGRAMMER_DEV_ROLE")
c.execute(open(os.path.join(HERE, "store_prd_0005.sql")).read().rstrip().rstrip(";"))   # view V_STORE_PRD_0005_HU_ART
c.execute("CREATE OR REPLACE TABLE V2RETAIL.GOLD.STORE_PRD_0005_HU_ART COPY GRANTS AS SELECT * FROM V2RETAIL.GOLD.V_STORE_PRD_0005_HU_ART")
for o in ("TABLE V2RETAIL.GOLD.STORE_PRD_0005_HU_ART", "VIEW V2RETAIL.GOLD.V_STORE_PRD_0005_HU_ART"):
    c.execute(f"GRANT SELECT ON {o} TO ROLE DATA_PLATFORM_ADMIN")
c.execute("""SELECT MAX(CLOSING_DATE), COUNT(DISTINCT STORE_CODE), COUNT(DISTINCT IFF(HU <> 'LOOSE', HU, NULL)),
  SUM(IFF(HU <> 'LOOSE', QTY, 0)), SUM(IFF(HU = 'LOOSE', QTY, 0)), ROUND(SUM(VALUE)), COUNT(*),
  COUNT_IF(SEG IS NULL) FROM V2RETAIL.GOLD.STORE_PRD_0005_HU_ART""")
print(c.fetchone(), f"{time.time()-t0:.0f}s")
