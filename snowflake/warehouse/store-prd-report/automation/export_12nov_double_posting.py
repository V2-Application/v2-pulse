"""One-off (user 19-11-2026): double posting into store sloc 0005 in November 2026 (01-11 .. 18-11).
Rule per store x article: (1) 311 move OUT of 0005 to another sloc, (2) another 311 move of the same article from that sloc
back INTO 0005 after (1), (3) 312 reversal of document (1) (MATDOC SMBLN = doc 1) posted after (2) -> stock into 0005 twice.
Found only on 12-11-2026 (INVENTORY02 'GRT STOCK CORRECTION' reversed by INVENTORY02 'WRONG DETAIL DOC REV')."""
import sys

import pandas as pd

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402

OUT = r"C:\Users\anupam.singh\Desktop\STORE PRD REPORT\0005-DOUBLE-POSTING-NOV-2026.xlsx"
SQL = """
with m as (
  select werks store, ltrim(matnr,'0') art, usnam, bwart, shkzg, lgort, umlgo, menge, mblnr, smbln, tcode2, bktxt,
         to_timestamp_ntz(cpudt || lpad(cputm,6,'0'), 'YYYYMMDDHH24MISS') ts
  from V2RETAIL.BRONZE.MATDOC
  where budat between '20261101' and '20261118' and bwart in ('311','312') and '0005' in (lgort, umlgo)),
c as (select store, art, umlgo other_sloc, mblnr corr_doc, usnam corr_user, bktxt corr_txt, min(ts) corr_ts, sum(menge) corr_q
      from m where bwart='311' and shkzg='H' and lgort='0005' group by 1,2,3,4,5,6),
r as (select store, art, smbln corr_doc, mblnr rev_doc, usnam rev_user, bktxt rev_txt, max(ts) rev_ts, sum(menge) rev_q
      from m where bwart='312' and shkzg='S' and lgort='0005' group by 1,2,3,4,5,6),
o as (select store, art, umlgo from_sloc, mblnr in_doc, usnam in_user, tcode2 in_tc, bktxt in_txt, min(ts) in_ts, sum(menge) in_q
      from m where bwart='311' and shkzg='S' and lgort='0005' group by 1,2,3,4,5,6,7),
j as (select c.*, r.rev_doc, r.rev_user, r.rev_txt, r.rev_ts, r.rev_q, o.in_doc, o.in_user, o.in_tc, o.in_txt, o.in_ts, o.in_q
      from c join r on r.store=c.store and r.art=c.art and r.corr_doc=c.corr_doc
      join o on o.store=c.store and o.art=c.art and o.from_sloc=c.other_sloc and o.in_ts > c.corr_ts and o.in_ts < r.rev_ts),
d as (select store, art, other_sloc, corr_doc, corr_user, corr_txt, corr_ts, corr_q, rev_doc, rev_user, rev_txt, rev_ts, rev_q,
             listagg(distinct in_doc, ', ') in_docs, listagg(distinct in_user, ', ') in_user, listagg(distinct in_tc, ', ') in_tc,
             listagg(distinct in_txt, ', ') in_txt, min(in_ts) in_ts, sum(in_q) in_q, least(corr_q, rev_q, sum(in_q)) dbl
      from j group by 1,2,3,4,5,6,7,8,9,10,11,12,13),
l as (select store_code, ltrim(article,'0') art, sum(qty) q, sum(value) v from V2RETAIL.PULSE.V_WM_STORE_PRD_0005_BI
      where row_type='CLOSING' and stock_type like 'LOOSE%' group by 1, 2),
a as (select ltrim(article,'0') art, max(article_desc) dsc, max(seg) seg, max(maj_cat) mc
      from V2RETAIL.PULSE.V_WM_STORE_PRD_0005_BI where row_type='CLOSING' group by 1),
st as (select st_cd, max(st_nm) st_nm from V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2 group by 1)
select d.store "STORE", st.st_nm "STORE NAME", d.art "ARTICLE", a.dsc "ARTICLE DESC", a.seg "SEG", a.mc "MAJ CAT",
       d.other_sloc "OTHER SLOC",
       d.corr_doc "1. MOVE OUT OF 0005 (311) DOC", d.corr_user "1. USER", d.corr_txt "1. DOC TEXT",
       to_varchar(d.corr_ts, 'DD-MM-YYYY HH24:MI:SS') "1. DATE TIME", d.corr_q "1. QTY",
       d.in_user "2. USER (MOVED BACK INTO 0005)", d.in_tc "2. T-CODE", d.in_txt "2. DOC TEXT", d.in_docs "2. DOC",
       to_varchar(d.in_ts, 'DD-MM-YYYY HH24:MI:SS') "2. DATE TIME", d.in_q "2. QTY",
       d.rev_doc "3. REVERSAL OF DOC 1 (312) DOC", d.rev_user "3. USER", d.rev_txt "3. DOC TEXT",
       to_varchar(d.rev_ts, 'DD-MM-YYYY HH24:MI:SS') "3. DATE TIME", d.rev_q "3. QTY",
       d.dbl "DOUBLE POSTED QTY INTO 0005",
       coalesce(l.q, 0) "0005 STOCK WITHOUT HU (CLOSING 18-11)",
       least(d.dbl, coalesce(l.q, 0)) "DOUBLE QTY STILL WITHOUT HU",
       round(least(d.dbl, coalesce(l.q, 0)) * l.v / nullif(l.q, 0), 2) "VALUE (STILL WITHOUT HU)",
       case when d.in_user = 'BATCHUSER'
            then 'HHT HU packing - do NOT reverse doc 2; move the extra loose qty out of 0005 after checking MARD'
            else 'Manual transfer - reverse doc 2 with MB11 (312)' end "SUGGESTED ACTION"
from d left join l on l.store_code = d.store and l.art = d.art left join a on a.art = d.art
left join st on st.st_cd = d.store
order by d.dbl desc, d.store, d.art"""

sf = h.SF()
c = sf.cur
c.execute("USE ROLE PROGRAMMER_DEV_ROLE")
c.execute("USE SECONDARY ROLES ALL")
c.execute(SQL)
df = pd.DataFrame(c.fetchall(), columns=[x[0] for x in c.description])
for col in df.columns:
    if "QTY" in col or "VALUE" in col:
        df[col] = pd.to_numeric(df[col]).fillna(0)
DBL, LEFT, VAL = "DOUBLE POSTED QTY INTO 0005", "DOUBLE QTY STILL WITHOUT HU", "VALUE (STILL WITHOUT HU)"
USR = "2. USER (MOVED BACK INTO 0005)"
g = (df.groupby(["STORE", "STORE NAME", USR, "2. T-CODE", "2. DOC TEXT", "2. DOC"], dropna=False)
       .agg(ARTICLES=("ARTICLE", "count"), DOUBLE_POSTED_QTY=(DBL, "sum"), STILL_WITHOUT_HU=(LEFT, "sum"), VALUE=(VAL, "sum"))
       .reset_index().sort_values("DOUBLE_POSTED_QTY", ascending=False))
u = (df.groupby([USR, "2. T-CODE", "2. DOC TEXT"], dropna=False)
       .agg(STORES=("STORE", "nunique"), LINES=("ARTICLE", "count"), DOUBLE_POSTED_QTY=(DBL, "sum"),
            STILL_WITHOUT_HU=(LEFT, "sum"), VALUE=(VAL, "sum"))
       .reset_index().sort_values("DOUBLE_POSTED_QTY", ascending=False))
notes = pd.DataFrame({"NOTES": [
    "November 2026 (01-11 to 18-11): stock posted into store SLOC 0005 twice. Source Snowflake BRONZE.MATDOC; stock without HU = closing 18-11-2026.",
    "Step 1 = 311 move OUT of 0005 to another SLOC. Step 2 = another 311 move of the same article from that SLOC back INTO 0005 after step 1."
    " Step 3 = 312 reversal of the step 1 document, posted after step 2 -> the stock went into 0005 twice.",
    "Found only on 12-11-2026: step 1 INVENTORY02 'GRT STOCK CORRECTION' (MB1B), step 3 INVENTORY02 'WRONG DETAIL DOC REV' (MB11);"
    " step 2 by RETAIL_AM06 (manual MB1B 'GRT PURPOSE'), FMS_HO04 (MIGO_TR) or BATCHUSER (store HHT HU packing 'Store0001to0005-HHT').",
    "No other user or date in November matches; every November reversal into 0005 was this one INVENTORY02 batch.",
    "Result: SAP 0005 is higher than physical by the DOUBLE POSTED QTY and the other SLOC (0001) lower / negative by the same qty.",
    "Checked in live SAP MARD for HR26 samples 1132124945001 / 1132118918006: 0005 +20, 0001 -20.",
    "Manual cases (RETAIL_AM06, FMS_HO04): reverse doc 2 with MB11 312.",
    "HHT cases (BATCHUSER): the stock is in a HU - do not reverse; move only the extra loose qty out of 0005 after checking MARD.",
    f"Totals: {df['STORE'].nunique()} stores, {len(df)} store x article lines, double posted {df[DBL].sum():,.0f} pc,"
    f" still without HU {df[LEFT].sum():,.0f} pc / Rs {df[VAL].sum():,.0f}."]})
with pd.ExcelWriter(OUT, engine="xlsxwriter") as w:
    hdr = w.book.add_format({"bold": True, "bg_color": "#1F4E78", "font_color": "white", "text_wrap": True, "valign": "top",
                             "border": 1})
    for name, frame in (("NOTES", notes), ("USER WISE", u), ("STORE WISE", g), ("ARTICLE LINES", df)):
        frame.to_excel(w, sheet_name=name, index=False)
        ws = w.sheets[name]
        for i, col in enumerate(frame.columns):
            ws.write(0, i, col, hdr)
            longest = frame[col].astype(str).str.len().max() if len(frame) else 8
            ws.set_column(i, i, 140 if name == "NOTES" else min(max(12, longest + 2), 60))
        ws.freeze_panes(1, 0)
        ws.set_row(0, 45)
        if name != "NOTES":
            ws.autofilter(0, 0, len(frame), len(frame.columns) - 1)
print(OUT, len(df), df["STORE"].nunique(), df[DBL].sum(), df[LEFT].sum(), round(df[VAL].sum()))
print(u.to_string())
print(g.head(25).to_string())
