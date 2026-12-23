"""PTL BIN TO BIN pending -> physical source bins (user 01-12-2026: "show me the bin which pending only, 687 for DH24").
The 'pending bins' on the dashboard for BIN TO BIN are V06 picklist nos (V06 stock in LQUA). This maps each open
picklist to its unpicked, not-cancelled ZGRT_BINPICK lines = the source bins still to pick.
Usage: python export_b2b_pending_bins.py [DC]   (default DH24) -> xlsx on Desktop\\PTL REPORT."""
import sys
import pandas as pd

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect  # noqa: E402

DC = (sys.argv[1] if len(sys.argv) > 1 else "DH24").upper()
SQL = f"""
WITH bsrc AS (
  SELECT LTRIM(PICKLIST,'0') AS PL, SWERKS, LGTYP, LGPLA, VERME AS QTY_AVAIL, PICKED, CAN_BY, CAL_TANUM
  FROM V2RETAIL.GOLD.ZGRT_BINPICK_SAP WHERE LGNUM = 'V2R'
  UNION ALL
  SELECT LTRIM(PICKLIST,'0'), SWERKS, LGTYP, LGPLA, QTY_AVAIL, PICKED, CAN_BY, CAL_TANUM
  FROM V2RETAIL.BRONZE.ZGRT_BINPICK_OD
  WHERE LGNUM = 'V2R' AND TRY_TO_NUMBER(PICKLIST) < (SELECT NVL(MIN(TRY_TO_NUMBER(PICKLIST)), 1e12) FROM V2RETAIL.GOLD.ZGRT_BINPICK_SAP)),
p AS (SELECT WAVE, MAX(WAVE_DAY) AS PICKLIST_DATE, SUM(QTY_PENDING) AS V06_PENDING_QTY
      FROM V2RETAIL.PULSE.V_WM_PTL_WAVE_STATUS
      WHERE PTL_TYPE = 'PTL-BIN TO BIN' AND DC = '{DC}' AND QTY_PENDING > 0 GROUP BY 1)
SELECT '{DC}' AS DC, NVL(TRIM(b.LGTYP),'') AS STORAGE_TYPE, SPLIT_PART(TRIM(b.LGPLA),'-',1) AS LOCATION,
  TRIM(b.LGPLA) AS SOURCE_BIN, p.WAVE AS PICKLIST, p.PICKLIST_DATE,
  COUNT(*) AS ARTICLE_LINES, SUM(TRY_TO_NUMBER(b.QTY_AVAIL,18,3)) AS PENDING_QTY
FROM p JOIN bsrc b ON b.PL = p.WAVE
WHERE NVL(TRIM(b.PICKED),'') = '' AND NVL(TRIM(b.CAN_BY),'') = '' AND NVL(LTRIM(TRIM(b.CAL_TANUM),'0'),'') = ''
GROUP BY ALL ORDER BY SOURCE_BIN, PICKLIST"""

con = connect()
df = pd.read_sql(SQL, con)
df.columns = [c.upper() for c in df.columns]
bins = (df.groupby(["DC", "STORAGE_TYPE", "LOCATION", "SOURCE_BIN"], as_index=False)
          .agg(PICKLISTS=("PICKLIST", "nunique"), OLDEST_PICKLIST_DATE=("PICKLIST_DATE", "min"),
               ARTICLE_LINES=("ARTICLE_LINES", "sum"), PENDING_QTY=("PENDING_QTY", "sum"))
          .sort_values("PENDING_QTY", ascending=False))
pl = (df.groupby(["DC", "PICKLIST", "PICKLIST_DATE"], as_index=False)
        .agg(SOURCE_BINS=("SOURCE_BIN", "nunique"), ARTICLE_LINES=("ARTICLE_LINES", "sum"), PENDING_QTY=("PENDING_QTY", "sum"))
        .sort_values("PICKLIST_DATE"))
loc = (df.groupby(["DC", "LOCATION"], as_index=False)
         .agg(PENDING_BINS=("SOURCE_BIN", "nunique"), PICKLISTS=("PICKLIST", "nunique"), PENDING_QTY=("PENDING_QTY", "sum"))
         .sort_values("PENDING_QTY", ascending=False))
out = rf"C:\Users\anupam.singh\Desktop\PTL REPORT\PTL_BIN_TO_BIN_PENDING_BINS_{DC}_{pd.Timestamp.now():%Y%m%d}.xlsx"
with pd.ExcelWriter(out) as xw:
    bins.to_excel(xw, sheet_name="Pending bins", index=False)
    df.to_excel(xw, sheet_name="Bin x picklist", index=False)
    pl.to_excel(xw, sheet_name="Picklist wise", index=False)
    loc.to_excel(xw, sheet_name="Location wise", index=False)
print(out)
print("pending source bins", len(bins), "picklists", df.PICKLIST.nunique(), "qty", df.PENDING_QTY.sum())
print(loc.head(15).to_string(index=False))
print(bins.head(10).to_string(index=False))
