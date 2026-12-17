"""PUT01 crate scanning report (user 20-11-2026): ZWM_ITEM_PUTWAY (live-SAP copy GOLD.PUTWAY_SAP_LIVE_LINES, 06:40 daily),
HHT login (ERNAM_RFC) x day: crates, qty, POs, lines. Names from the manpower Excel CARD NO. sheet where the login is an emp code."""
import datetime as dt, glob, os, sys
import openpyxl, pandas as pd
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect
DAYS = 7
cur = connect().cursor()
cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
cur.execute(f"""SELECT TO_DATE(SCDAT,'YYYYMMDD') D, IFF(WERKS='DH24','DH24 (FRK)','DW01 (KOL)') RDC,
  COALESCE(NULLIF(LTRIM(ERNAM_RFC,'0'),''),'(BLANK)') HHT_ID, COUNT(DISTINCT CRATE) CRATES, SUM(MENGE::FLOAT) QTY,
  COUNT(DISTINCT EBELN) POS, COUNT(*) LINES
  FROM V2RETAIL.GOLD.PUTWAY_SAP_LIVE_LINES
  WHERE TO_DATE(SCDAT,'YYYYMMDD') >= (SELECT MAX(TO_DATE(SCDAT,'YYYYMMDD')) FROM V2RETAIL.GOLD.PUTWAY_SAP_LIVE_LINES) - {DAYS - 1}
  GROUP BY 1,2,3""")
df = pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
xl = max(glob.glob(r"C:\Users\anupam.singh\Desktop\CENTRAL PROCESS WISE-MANPOWER*.xlsx"), key=os.path.getmtime)
wb = openpyxl.load_workbook(xl, read_only=True, data_only=True)
card = {str(r[1]).strip().upper(): (r[2], r[6], r[7]) for r in list(wb["CARD NO."].iter_rows(values_only=True))[1:] if r[1]}
df["EMP_NAME"] = df.HHT_ID.map(lambda k: (card.get(k) or ("NOT IN CARD MASTER" if k.startswith(("DC", "V", "N")) else "HHT NUMERIC ID - NAME NOT MAPPED",))[0])
df["DESIG"] = df.HHT_ID.map(lambda k: (card.get(k) or (None, None, None))[1])
df["DEPT"] = df.HHT_ID.map(lambda k: (card.get(k) or (None, None, None))[2])
mx = df.D.max()
day = df.groupby(["D", "RDC"]).agg(HHT_IDS=("HHT_ID", "nunique"), CRATES=("CRATES", "sum"), QTY=("QTY", "sum"),
                                   POS=("POS", "sum"), LINES=("LINES", "sum")).reset_index().sort_values(["D", "RDC"], ascending=[False, True])
cur.execute("""SELECT TO_DATE(SCDAT,'YYYYMMDD') D, IFF(WERKS='DH24','DH24 (FRK)','DW01 (KOL)') RDC, COUNT(DISTINCT EBELN) POS
  FROM V2RETAIL.GOLD.PUTWAY_SAP_LIVE_LINES GROUP BY 1, 2""")
day = day.drop(columns="POS").merge(pd.DataFrame(cur.fetchall(), columns=["D", "RDC", "POS"]), on=["D", "RDC"])   # distinct POs per day
day["CRATES_PER_ID"] = (day.CRATES / day.HHT_IDS).round(0)
day["QTY_PER_ID"] = (day.QTY / day.HHT_IDS).round(0)
td = df[df.D == mx].sort_values(["RDC", "CRATES"], ascending=[True, False])[["RDC", "HHT_ID", "EMP_NAME", "DESIG", "DEPT", "CRATES", "QTY", "POS", "LINES"]]
piv = df.pivot_table(index=["RDC", "HHT_ID", "EMP_NAME"], columns="D", values="CRATES", aggfunc="sum").fillna(0)
piv = piv[sorted(piv.columns, reverse=True)]
piv.columns = [c.strftime("%d-%m") for c in piv.columns]
piv["TOTAL CRATES"] = piv.sum(axis=1)
piv["DAYS WORKED"] = (piv.iloc[:, :-1] > 0).sum(axis=1)
piv["AVG CRATES / DAY"] = (piv["TOTAL CRATES"] / piv["DAYS WORKED"]).round(0)
piv = piv.reset_index().sort_values(["RDC", "TOTAL CRATES"], ascending=[True, False])
out = rf"C:\Users\anupam.singh\Desktop\MANPOWER PRODUCTIVITY\PUT01 CRATE SCANNING {mx:%d-%m-%Y}.xlsx"
with pd.ExcelWriter(out, engine="xlsxwriter") as w:
    for name, d in (("DAY SUMMARY", day), (f"ID WISE {mx:%d-%m}", td), ("ID x DAY (CRATES)", piv)):
        d.to_excel(w, sheet_name=name, index=False)
        ws = w.sheets[name]
        ws.freeze_panes(1, 0)
        ws.autofilter(0, 0, len(d), len(d.columns) - 1)
        for i, c in enumerate(d.columns):
            ws.set_column(i, i, max(10, min(34, len(str(c)) + 2)))
print(out)
print(day.to_string(index=False))
t = td.groupby("RDC").agg(ids=("HHT_ID", "count"), crates=("CRATES", "sum"), qty=("QTY", "sum"))
print(t)
print(td.groupby(["RDC", td.EMP_NAME.eq("HHT NUMERIC ID - NAME NOT MAPPED")]).CRATES.agg(["count", "sum"]))
print(td.head(12).to_string(index=False))
print(td[td.RDC.str.startswith("DW01")].head(10).to_string(index=False))
