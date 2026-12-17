"""SLOC 0013 recon xlsx: plant-wise opening (after the 30.10.2024 SLOC 0007 write-off; 0007 then closed and moved to 0013,
so 0007 + 0013 are one location) + in/out movement + current ET stock.
Reads GOLD.SLOC_0013_RECON_ART (build with recon_0013_build.sql first) and BRONZE.MATDOC for the month-wise tab."""
import sys, datetime as dt
import pandas as pd
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h

sf = h.SF()
sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE"); sf.cur.execute("USE SECONDARY ROLES ALL"); sf.cur.execute("USE WAREHOUSE COMPUTE_WH")

def q(sql):
    sf.cur.execute(sql)
    return pd.DataFrame(sf.cur.fetchall(), columns=[d[0] for d in sf.cur.description])

QCOLS = ["OPENING_QTY_0007", "OPENING_QTY_0013", "OPENING_QTY", "IN_311_0001", "IN_311_0002", "IN_311_0003", "IN_311_OTH", "IN_312_REV", "IN_305_PLANT",
         "IN_OTH", "TOTAL_IN", "OUT_311_0001", "OUT_311_0002", "OUT_311_0003", "OUT_311_OTH", "OUT_312_REV",
         "OUT_303_PLANT", "OUT_201_CONS", "OUT_OTH", "TOTAL_OUT", "NET_MOVEMENT", "CLOSING_QTY_0007", "CLOSING_QTY_0013", "CLOSING_QTY", "TRF_0007_TO_0013"]
agg = ",\n".join(f"ROUND(SUM({c})) AS {c}" for c in QCOLS)
plant = q(f"""SELECT PLANT, PLANT_NAME, PLANT_TYPE, ZONE, REGION, STATE, {agg},
  ROUND(SUM(IFF(OPENING_QTY > 0, OPENING_QTY, 0))) AS OPENING_POS_QTY, ROUND(SUM(IFF(OPENING_QTY < 0, OPENING_QTY, 0))) AS OPENING_NEG_QTY,
  ROUND(SUM(IFF(CLOSING_QTY > 0, CLOSING_QTY, 0))) AS CLOSING_POS_QTY, ROUND(SUM(IFF(CLOSING_QTY < 0, CLOSING_QTY, 0))) AS CLOSING_NEG_QTY,
  ROUND(SUM(CLOSING_VALUE)) AS CLOSING_VALUE, ROUND(SUM(IFF(CLOSING_VALUE > 0, CLOSING_VALUE, 0))) AS CLOSING_POS_VALUE,
  ROUND(SUM(IFF(CLOSING_VALUE < 0, CLOSING_VALUE, 0))) AS CLOSING_NEG_VALUE,
  ROUND(SUM(OPENING_VALUE_AT_RATE)) AS OPENING_VALUE_AT_CUR_RATE,
  COUNT_IF(CLOSING_QTY <> 0) AS ARTICLES_IN_STOCK, SUM(MAT_DOCS) AS MAT_DOC_LINES_APPROX,
  ROUND(SUM(ET_QTY_31MAR25)) AS ET_QTY_31MAR25, ROUND(SUM(DERIVED_QTY_31MAR25)) AS DERIVED_QTY_31MAR25,
  MAX(LAST_MVT) AS LAST_MOVEMENT
FROM V2RETAIL.GOLD.SLOC_0013_RECON_ART GROUP BY 1,2,3,4,5,6 ORDER BY PLANT""")
num = [c for c in plant.columns if c not in ("PLANT", "PLANT_NAME", "PLANT_TYPE", "ZONE", "REGION", "STATE", "LAST_MOVEMENT")]
plant[num] = plant[num].apply(pd.to_numeric)
plant["CHECK_31MAR25_DIFF"] = (plant["DERIVED_QTY_31MAR25"] - plant["ET_QTY_31MAR25"]).where(plant["ET_QTY_31MAR25"].notna())
plant.insert(6, "OPENING_DATE", "30.10.2024")
cd = q("SELECT MAX(CLOSING_DATE) D FROM V2RETAIL.GOLD.SLOC_0013_RECON_ART")["D"][0]

wo = q("""SELECT WERKS AS PLANT, BWART, ROUND(SUM(STOCK_QTY)) AS QTY, ROUND(SUM(DMBTR_STOCK)) AS VALUE
FROM V2RETAIL.BRONZE.MATDOC WHERE RECORD_TYPE = 'MDOC' AND LGORT = '0007' AND BUDAT = '20241030' AND BWART IN ('701','702') GROUP BY 1,2""")
wo[["QTY", "VALUE"]] = wo[["QTY", "VALUE"]].apply(pd.to_numeric)
wo = wo.pivot_table(index="PLANT", columns="BWART", values=["QTY", "VALUE"], aggfunc="sum", fill_value=0)
wo.columns = [f"WO_{b}_{m}" for m, b in wo.columns]
wo = wo.reset_index()
for c in ("WO_701_QTY", "WO_702_QTY", "WO_701_VALUE", "WO_702_VALUE"):
    if c not in wo: wo[c] = 0
wo["WO_NET_QTY"] = wo.WO_701_QTY + wo.WO_702_QTY
wo["WO_NET_VALUE"] = wo.WO_701_VALUE + wo.WO_702_VALUE
plant = plant.merge(wo[["PLANT", "WO_701_QTY", "WO_702_QTY", "WO_NET_QTY", "WO_701_VALUE", "WO_702_VALUE", "WO_NET_VALUE"]], on="PLANT", how="left")
wcols = ["WO_701_QTY", "WO_702_QTY", "WO_NET_QTY", "WO_701_VALUE", "WO_702_VALUE", "WO_NET_VALUE"]
plant[wcols] = plant[wcols].fillna(0)
num += wcols

month = q(f"""SELECT WERKS AS PLANT, SUBSTR(BUDAT, 1, 6) AS YYYYMM, LGORT AS SLOC, BWART, SHKZG,
  IFF(BWART IN ('311','312') AND UMLGO IN ('0007','0013'), 'INTERNAL 0007/0013', 'EXTERNAL') AS MOVE_KIND,
  CASE WHEN BWART IN ('311','312') THEN COALESCE(UMLGO, '') ELSE '' END AS PARTNER_SLOC,
  ROUND(SUM(STOCK_QTY)) AS QTY, COUNT(DISTINCT MBLNR) AS DOCS
FROM V2RETAIL.BRONZE.MATDOC WHERE RECORD_TYPE = 'MDOC' AND LGORT IN ('0007','0013') AND BUDAT > '20241030' AND BUDAT <= '{cd:%Y%m%d}'
GROUP BY 1,2,3,4,5,6,7 ORDER BY 1,2,3,4,5,6,7""")
month[["QTY", "DOCS"]] = month[["QTY", "DOCS"]].apply(pd.to_numeric)
month["DIRECTION"] = month["SHKZG"].map({"S": "IN", "H": "OUT"})

# plant x month roll-forward
pm = month[month.MOVE_KIND == "EXTERNAL"].pivot_table(index=["PLANT", "YYYYMM"], columns="DIRECTION", values="QTY", aggfunc="sum", fill_value=0).reset_index()
for c in ("IN", "OUT"):
    if c not in pm: pm[c] = 0
pm["NET"] = pm["IN"] + pm["OUT"]
pm = pm.merge(plant[["PLANT", "PLANT_NAME", "OPENING_QTY"]], on="PLANT", how="left").sort_values(["PLANT", "YYYYMM"])
pm["CLOSING_QTY"] = pm["OPENING_QTY"] + pm.groupby("PLANT")["NET"].cumsum()
pm["OPENING_QTY"] = pm["CLOSING_QTY"] - pm["NET"]
pm = pm[["PLANT", "PLANT_NAME", "YYYYMM", "OPENING_QTY", "IN", "OUT", "NET", "CLOSING_QTY"]]

mv = month.groupby(["SLOC", "MOVE_KIND", "BWART", "DIRECTION", "PARTNER_SLOC"], as_index=False)[["QTY", "DOCS"]].sum().sort_values("QTY", key=abs, ascending=False)

tot = plant[num].sum()
summary = pd.DataFrame([
    ("SLOC", "0007 + 0013 (0007 written off 30.10.2024, closed, stock moved to 0013)"),
    ("Opening date (last write-off)", "30.10.2024 (stock left after the 0007 PI write-off)"),
    ("Write-off 30.10.2024 in 0007: 701 qty / 702 qty", f"{tot.WO_701_QTY:,.0f} / {tot.WO_702_QTY:,.0f}"),
    ("Write-off 30.10.2024 in 0007: net qty / net value", f"{tot.WO_NET_QTY:,.0f} / Rs {tot.WO_NET_VALUE:,.0f}"),
    ("Closing date (latest ET stock)", f"{cd:%d.%m.%Y}"),
    ("Plants", len(plant)),
    ("Opening qty 0007", tot.OPENING_QTY_0007), ("Opening qty 0013", tot.OPENING_QTY_0013), ("Opening qty (net)", tot.OPENING_QTY), ("  of which +ve article lines", tot.OPENING_POS_QTY), ("  of which -ve article lines", tot.OPENING_NEG_QTY),
    ("Moved 0007 -> 0013 (internal, not in IN/OUT)", tot.TRF_0007_TO_0013), ("Total IN qty", tot.TOTAL_IN), ("Total OUT qty", tot.TOTAL_OUT), ("Net movement", tot.NET_MOVEMENT),
    ("Closing qty 0007 (ET)", tot.CLOSING_QTY_0007), ("Closing qty 0013 (ET)", tot.CLOSING_QTY_0013), ("Closing qty (ET)", tot.CLOSING_QTY), ("  +ve", tot.CLOSING_POS_QTY), ("  -ve", tot.CLOSING_NEG_QTY),
    ("Closing value (ET LABST_DMBTR)", tot.CLOSING_VALUE), ("  +ve value", tot.CLOSING_POS_VALUE), ("  -ve value", tot.CLOSING_NEG_VALUE),
    ("Check: derived qty 31.03.2025", tot.DERIVED_QTY_31MAR25), ("Check: ET qty 31.03.2025 (204 plants in ET that day)", tot.ET_QTY_31MAR25),
    ("", ""),
    ("Method", "Closing = BRONZE.ET_STOCK_DATA SLOC 0007 + 0013 on closing date. Movements = BRONZE.MATDOC SLOC 0007 + 0013, posting date 31.10.2024..closing date."),
    ("", "Opening = Closing - Net movement (back-rolled) per SLOC, i.e. stock remaining at end of 30.10.2024 after the 0007 write-off."),
    ("", "311/312 between 0007 and 0013 are internal to the location: shown as 'Moved 0007 -> 0013', excluded from IN/OUT."),
    ("", "IN = debit (S) postings into 0007/0013 from outside; OUT = credit (H) postings out. 311 split by partner SLOC (0001 sales floor, 0002, 0003, other)."),
    ("", "Write-off columns WO_* = 30.10.2024 PI postings (701/702) in SLOC 0007 from MATDOC, plant-wise."),
    ("", "Check columns compare the back-rolled stock at 31.03.2025 with ET_STOCK_DATA 31.03.2025 (earliest ET date for 0013)."),
    ("Article detail", "Snowflake table V2RETAIL.GOLD.SLOC_0013_RECON_ART (plant x article, same columns + rate/value)."),
], columns=["ITEM", "VALUE"])

out = rf"C:\Users\anupam.singh\Desktop\SLOC 0013 RECON REPORT\SLOC_0013_RECON_{dt.date.today():%Y%m%d}.xlsx"
with pd.ExcelWriter(out, engine="xlsxwriter") as xw:
    wb = xw.book
    hdr = wb.add_format({"bold": True, "bg_color": "#1F4E78", "font_color": "white", "border": 1, "text_wrap": True, "valign": "top"})
    n0 = wb.add_format({"num_format": "#,##0;[Red]-#,##0"})
    for name, df in (("SUMMARY", summary), ("PLANT RECON", plant), ("PLANT MONTH ROLL", pm), ("MOVEMENT TYPE", mv), ("PLANT MONTH MVT", month)):
        df.to_excel(xw, sheet_name=name, index=False)
        ws = xw.sheets[name]
        for i, c in enumerate(df.columns):
            ws.write(0, i, c, hdr)
            numeric = pd.api.types.is_numeric_dtype(df[c])
            ws.set_column(i, i, 14 if numeric else (60 if name == "SUMMARY" and i == 1 else 22), n0 if numeric else None)
        ws.freeze_panes(1, 0 if name == "SUMMARY" else 2)
        if name != "SUMMARY": ws.autofilter(0, 0, len(df), len(df.columns) - 1)
    # totals row on plant recon
    ws = xw.sheets["PLANT RECON"]
    r = len(plant) + 1
    ws.write(r, 0, "TOTAL", hdr)
    for i, c in enumerate(plant.columns):
        if c in num or c == "CHECK_31MAR25_DIFF":
            ws.write_formula(r, i, f"=SUBTOTAL(9,{chr(65+i) if i < 26 else 'A'+chr(65+i-26)}2:{chr(65+i) if i < 26 else 'A'+chr(65+i-26)}{r})", n0)
print(out, len(plant), len(pm), len(month))
