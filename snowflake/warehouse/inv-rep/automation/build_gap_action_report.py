"""END-TO-END INVENTORY GAP / ACTION REPORT (Excel) - companion of V2Pulse Inventory Summary page 2
(ST/RDC/HUB-INV-SLOC, dashboard 05fa15fe). One sheet per action area, store / RDC / hub,
SLoc-wise, HU-wise, invoice-wise, bin-wise, so end users can act (GRC pending HUs, aged bins, PRD HUs ...).

Run:  python build_gap_action_report.py [YYYY-MM-DD]     (default = latest snapshot on page 2)
Out:  Desktop\\INV-REP\\GAP_ACTION_REPORT_<date>.xlsx
Snowflake key-pair login (same as the V01 / IST automation).
"""
import datetime as dt
import json
import os
import sys

import pandas as pd
import snowflake.connector

AUTO = r"C:\Users\anupam.singh\Desktop\MISC-DESKTOP\INVENTROY REPORT\automation"
OUT_DIR = r"C:\Users\anupam.singh\Desktop\INV-REP"

ATYP = ("'1110','1111','1112','1113','1114','1115','1116','1120','1121','1122','1123','1124','1125','1130','1131','1132',"
        "'1133','1134','1135','1210','1211','1212','1213','1215','1220','1230','1231','1232','1233','1240','1241','1242',"
        "'1243','1250','1251','1260','1264','1265','1510','1511','1512','1513','1516','1518'")
PV = f"""(select try_to_number(ARTICLE_NUMBER) AN, SEGMENT SEG, DIVISION, SUB_DIVISION SUB_DIV, MAJOR_CATEGORY_DESCRIPTION MAJ_CAT
          from V2RETAIL.AKS_SILVER.SLV_PRODUCT_MASTER_SNAP
          qualify row_number() over (partition by try_to_number(ARTICLE_NUMBER) order by ARTICLE_CREATION_DATE desc nulls last) = 1
            and SEGMENT in ('APP','GM') and upper(trim(to_varchar(ARTICLE_TYPE))) in ({ATYP}))"""
PT = """(select trim(ST_CD) ST_CD, any_value(iff(trim(ST_TYP) = 'DC', 'RDC', iff(trim(ST_TYP) = 'HUB', 'HUB', 'STORE'))) PLANT_TYPE,
                any_value(trim(ST_CD) || ' - ' || trim(ST_NM)) PLANT, any_value(trim(ZONE)) ZONE, any_value(trim(ST_STAT)) ST_STAT
         from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1)"""


def connect():
    cfg = json.load(open(os.path.join(AUTO, "snowflake_config.json")))
    return snowflake.connector.connect(
        account=cfg["account"], user=cfg["user"], warehouse=cfg["warehouse"], role=cfg["role"],
        authenticator="SNOWFLAKE_JWT", private_key_file=os.path.join(AUTO, "keys", "anupam_rsa.p8"))


def q(cur, sql):
    cur.execute(sql)
    df = pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
    for c in df.columns:
        if df[c].dtype == object:
            try:
                df[c] = pd.to_numeric(df[c])
            except (ValueError, TypeError):
                pass
    return df


def bucket(days, edges):
    if pd.isna(days):
        return "NO DATE"
    for lo, hi, lab in edges:
        if lo <= days <= hi:
            return lab
    return edges[-1][2]


HU_BKT = [(-99, 2, "0-2 D"), (3, 5, "3-5 D"), (6, 10, "6-10 D"), (11, 30, "11-30 D"), (31, 99999, ">30 D")]
STK_BKT = [(-99, 30, "0-30 D"), (31, 60, "31-60 D"), (61, 90, "61-90 D"), (91, 180, "91-180 D"), (181, 365, "181-365 D"), (366, 99999, ">365 D")]


def main():
    con = connect()
    cur = con.cursor()
    cur.execute("alter session set TIMEZONE = 'Asia/Kolkata'")
    d = sys.argv[1] if len(sys.argv) > 1 else q(cur, "select max(SNAP_DATE) D from V2RETAIL.PULSE.INV_STORE_SLOC_DAY where STATUS = 'CO-TTL'").D[0]
    d = str(d)[:10]
    print("snapshot", d)
    S = {}

    # 1. SLoc position = Pulse page 2 SLoc lines (Level 3) per plant + aged > 90 D + negative
    S["SLOC_POSITION"] = q(cur, f"""
      with l as (
        select iff(STATUS = 'RDC', 'RDC', iff(STATUS = 'HUB', 'HUB', 'STORE')) PLANT_TYPE, ST_ZONE ZONE, ST_CD, ST_LABEL PLANT, ST_STAT,
               ROW_NO, LOC, replace(SLOC_DESC, ' 🔍', '') SLOC_DESC,
               iff(ROW_LEVEL = 'Level 4', 'SPLIT OF INTRANSIT 99 (do not add)', 'SLOC LINE') LINE_TYPE,
               sum(OP_Q) OP_Q, sum(OP_V) OP_V, sum(CL_Q) CL_Q, sum(CL_V) CL_V, sum(NEG_CL_Q) NEG_CL_Q, sum(NEG_CL_V) NEG_CL_V
        from V2RETAIL.PULSE.INV_STORE_SLOC_DAY
        where SNAP_DATE = '{d}' and ROW_LEVEL in ('Level 3', 'Level 4') and STATUS in ('STORE', 'RDC', 'HUB') and LOC <> 'MSA_V11'  -- user 08-12: leave V11
        group by all),
      a as (
        select a.WERKS, a.LGORT, sum(a.CL_STK_QTY) AGED90_Q, sum(a.CL_STK_VAL) AGED90_V
        from V2RETAIL.GOLD.INV_SLOC_AGEING a join {PV} p on p.AN = try_to_number(a.ARTICLE)
        where a.CLOSING_DATE = '{d}' and a.AGE_DAYS > 90 and a.CL_STK_QTY > 0 group by 1, 2)
      select l.*, a.AGED90_Q, a.AGED90_V
      from l left join a on a.WERKS = l.ST_CD and l.ROW_NO not like '_10_' and l.ROW_NO not in ('4431', '4432')
                         and a.LGORT = iff(regexp_like(l.LOC, '^[0-9]+$'), lpad(l.LOC, 4, '0'), null)
      where abs(nvl(l.CL_Q, 0)) + abs(nvl(l.OP_Q, 0)) > 0
      order by 1, 4, 6""")

    # 2. HU-wise intransit = HUs not yet received (GRC pending) at the receiving plant (live CO-Intransit data)
    S["HU_GRC_PENDING"] = q(cur, f"""
      select i.RECEIVING_ROLE RCV_TYPE, i.RECEIVING_PLANT RCV_PLANT, any_value(i.RECEIVING_PLANT_NAME) RCV_NAME,
             any_value(i.SENDING_ROLE) SND_TYPE, any_value(i.SENDING_PLANT) SND_PLANT, any_value(i.SENDING_PLANT_NAME) SND_NAME,
             any_value(i.FATHER_INT) ROUTE, any_value(i.CHILD_INT) ROUTE_DETAIL, i.HU, any_value(i.HU_STAGE) HU_STAGE,
             any_value(i.FINAL_DEST) FINAL_DEST, any_value(i.FINAL_DEST_NAME) FINAL_DEST_NAME,
             any_value(i.DELIVERY) DELIVERY, any_value(i.STO) STO, any_value(i.INV_NO) INV_NO, any_value(i.INV_DATE) INV_DATE,
             any_value(i.PGI_DATE) PGI_DATE, any_value(i.GATE_EXIT_DATE) GATE_EXIT_DATE, any_value(i.VEHICLE_NO) VEHICLE_NO,
             any_value(i.LR_NO) LR_NO, any_value(i.TRANSPORTER) TRANSPORTER, any_value(i.HU_DATE) HU_DATE,
             max(i.AGING_DAYS) AGING_DAYS, count(distinct i.ARTICLE) ARTICLES, sum(i.QTY) QTY, sum(i.VALUE) VALUE,
             max(i.REFRESHED_AT) DATA_AS_OF
      from V2RETAIL.GOLD.CO_INTRANSIT_HU_ART i
      group by i.RECEIVING_ROLE, i.RECEIVING_PLANT, i.HU
      order by AGING_DAYS desc, VALUE desc""")
    h = S["HU_GRC_PENDING"]
    h.insert(h.columns.get_loc("AGING_DAYS") + 1, "AGING_BKT", h.AGING_DAYS.map(lambda x: bucket(x, HU_BKT)))
    h["ACTION"] = h.apply(lambda r: ("PGI today - in transit" if r.HU_STAGE == "PGI TODAY" else
                                     f"GRC pending at {r.RCV_PLANT}: receive / trace vehicle" + (" - HIGH (>5 D)" if r.AGING_DAYS > 5 else "")), axis=1)

    # 3. invoice-wise rollup of the same
    S["INVOICE_PENDING"] = (h.groupby(["RCV_TYPE", "RCV_PLANT", "RCV_NAME", "SND_TYPE", "SND_PLANT", "SND_NAME", "INV_NO"], dropna=False)
                            .agg(INV_DATE=("INV_DATE", "min"), GATE_EXIT_DATE=("GATE_EXIT_DATE", "min"), VEHICLE_NO=("VEHICLE_NO", "first"),
                                 LR_NO=("LR_NO", "first"), TRANSPORTER=("TRANSPORTER", "first"), HUS=("HU", "nunique"),
                                 QTY=("QTY", "sum"), VALUE=("VALUE", "sum"), MAX_AGING_DAYS=("AGING_DAYS", "max"))
                            .reset_index().sort_values(["MAX_AGING_DAYS", "VALUE"], ascending=False))
    S["INVOICE_PENDING"]["AGING_BKT"] = S["INVOICE_PENDING"].MAX_AGING_DAYS.map(lambda x: bucket(x, HU_BKT))

    # 4. PRD HUs (RDC PRD-ACT / PRD-UPC, store view DH24/DW01-PRD, store stock at hub ST_HUB_PRD)
    S["PRD_HU"] = q(cur, f"""
      select iff(ST_ZONE = 'RDC', 'RDC', 'STORE') VIEW_FROM, ST_ZONE ZONE, ST_CD PLANT_CD, ST_LABEL PLANT, LOC, replace(SLOC_DESC, ' 🔍', '') SLOC_DESC,
             HU, max(HU_DATE) HU_DATE, max(HU_AGE_D) AGING_DAYS, sum(HU_Q) QTY, sum(HU_V) VALUE,
             any_value(SOURCE_NAME) SOURCE_NAME, any_value(DEST_NAME) DEST_NAME, any_value(UP_DN) UP_DN
      from V2RETAIL.PULSE.INV_STORE_SLOC_HU_DAY where SNAP_DATE = '{d}' and SRC = 'PRD'
      group by all order by AGING_DAYS desc, VALUE desc""")
    p = S["PRD_HU"]
    p.insert(p.columns.get_loc("AGING_DAYS") + 1, "AGING_BKT", p.AGING_DAYS.map(lambda x: bucket(x, HU_BKT)))
    p["ACTION"] = p.apply(lambda r: ("Dispatch from RDC to store" if r.LOC in ("PRD-ACT", "PRD-UPC") else
                                     "Dispatch from hub to store" if str(r.LOC).startswith("ST_HUB_PRD") else
                                     "Store view of RDC PRD (follow up RDC)") + (" - HIGH (>7 D)" if r.AGING_DAYS > 7 else ""), axis=1)

    # 5. store GRT SLoc 0005 HUs
    S["GRT_0005_HU"] = q(cur, f"""
      select ST_ZONE ZONE, ST_CD PLANT_CD, ST_LABEL PLANT, ST_STAT, HU, max(HU_DATE) HU_DATE, max(HU_AGE_D) AGING_DAYS,
             sum(HU_Q) QTY, sum(HU_V) VALUE, any_value(DEST_NAME) DEST_NAME
      from V2RETAIL.PULSE.INV_STORE_SLOC_HU_DAY where SNAP_DATE = '{d}' and SRC = '0005'
      group by all order by AGING_DAYS desc, VALUE desc""")
    g = S["GRT_0005_HU"]
    g.insert(g.columns.get_loc("AGING_DAYS") + 1, "AGING_BKT", g.AGING_DAYS.map(lambda x: bucket(x, HU_BKT)))
    g["ACTION"] = g.AGING_DAYS.map(lambda x: "Send GRT HU to hub / RDC" + (" - HIGH (>15 D)" if x > 15 else ""))

    # 6. RDC bin aging (LQUA, storage types shown on page 2; A01 / interim types excluded), bins with avg age > 60 D
    S["RDC_BIN_AGING"] = q(cur, f"""
      with u as (select WERKS, try_to_number(ARTICLE) AN, sum(CL_STK_VAL) / nullif(sum(CL_STK_QTY), 0) UP
                 from V2RETAIL.GOLD.INV_SLOC_AGEING where CLOSING_DATE = '{d}' and WERKS in ('DH24','DW01','DK04') and CL_STK_QTY > 0 group by 1, 2),
      l as (select l.WERKS, l.LGTYP, l.LGPLA, try_to_number(l.MATNR) AN, l.GESME Q, try_to_date(l.WDATU, 'YYYYMMDD') GRD,
                   datediff(day, try_to_date(l.WDATU, 'YYYYMMDD'), l.SNAP_DATE) AGE
            from V2RETAIL.BRONZE.LQUA_SNAPSHOT l
            where l.SNAP_DATE = (select max(SNAP_DATE) from V2RETAIL.BRONZE.LQUA_SNAPSHOT where SNAP_DATE <= '{d}')
              and l.WERKS in ('DH24','DW01','DK04') and regexp_like(l.LGTYP, '^(E0[134]|G0[134]|V[0-9][0-9])$')
              -- physical bins only: stock-take / difference / dummy locations (ACCSTKTAKE, NT-STKTAKE, DONOTFOUND, 999-...) excluded
              and regexp_like(l.LGPLA, '.*[0-9].*') and l.LGPLA not like '999%' and l.LGTYP <> 'V11')
      select l.WERKS RDC, l.LGTYP STORAGE_TYPE, l.LGPLA BIN, count(distinct iff(l.Q > 0, l.AN, null)) ARTICLES, sum(l.Q) QTY, sum(l.Q * u.UP) VALUE,
             min(iff(l.Q > 0, l.GRD, null)) OLDEST_GR_DATE, max(iff(l.Q > 0, l.AGE, null)) MAX_AGE_DAYS,
             round(sum(iff(l.Q > 0, l.Q * l.AGE, 0)) / nullif(sum(iff(l.AGE is null or l.Q <= 0, 0, l.Q)), 0)) AVG_AGE_DAYS,
             max_by(l.AN, l.Q) TOP_ARTICLE, max_by(p.MAJ_CAT, l.Q) TOP_MAJ_CAT
      from l left join u on u.WERKS = l.WERKS and u.AN = l.AN left join {PV} p on p.AN = l.AN
      group by 1, 2, 3 having AVG_AGE_DAYS > 60 and sum(l.Q) > 0
      order by AVG_AGE_DAYS desc, QTY desc""")
    b = S["RDC_BIN_AGING"]
    b.insert(b.columns.get_loc("AVG_AGE_DAYS") + 1, "AGING_BKT", b.AVG_AGE_DAYS.map(lambda x: bucket(x, STK_BKT)))
    b["ACTION"] = b.apply(lambda r: ("Pick first / consolidate bin" if r.AVG_AGE_DAYS <= 90 else "Aged bin: audit (cycle count) + push to stores / liquidate"), axis=1)

    # 7. aged stock (> 90 D): RDC / hub by plant x SLoc x Maj Cat, stores by plant x SLoc (Maj Cat detail would be ~0.5 M rows)
    S["AGED_STOCK"] = q(cur, f"""
      select t.PLANT_TYPE, t.ZONE, t.PLANT, t.ST_STAT, a.LGORT SLOC,
             iff(t.PLANT_TYPE = 'STORE', 'ALL', p.SEG) SEG, iff(t.PLANT_TYPE = 'STORE', 'ALL', p.DIVISION) DIVISION,
             iff(t.PLANT_TYPE = 'STORE', 'ALL', p.SUB_DIV) SUB_DIV, iff(t.PLANT_TYPE = 'STORE', 'ALL', p.MAJ_CAT) MAJ_CAT,
             case when a.AGE_DAYS > 365 then '>365 D' when a.AGE_DAYS > 180 then '181-365 D' else '91-180 D' end AGING_BKT,
             count(*) ARTICLES, sum(a.CL_STK_QTY) QTY, sum(a.CL_STK_VAL) VALUE, max(a.AGE_DAYS) MAX_AGE_DAYS, min(a.LAST_GR_DATE) OLDEST_GR_DATE
      from V2RETAIL.GOLD.INV_SLOC_AGEING a join {PV} p on p.AN = try_to_number(a.ARTICLE) join {PT} t on t.ST_CD = a.WERKS
      where a.CLOSING_DATE = '{d}' and a.AGE_DAYS > 90 and a.CL_STK_QTY > 0
      group by all order by VALUE desc""")
    S["AGED_STOCK"]["ACTION"] = S["AGED_STOCK"].apply(
        lambda r: ("RDC: push to stores / liquidate" if r.PLANT_TYPE == "RDC" else "Hub: dispatch / return to RDC" if r.PLANT_TYPE == "HUB"
                   else "Store: markdown / IST / GRT") + (" (non-sale SLoc " + str(r.SLOC) + ")" if str(r.SLOC) not in ("0001",) else ""), axis=1)

    # 8. negative stock plant x SLoc x Maj Cat (same numbers as page 2 NEG columns)
    S["NEGATIVE"] = q(cur, f"""
      select iff(STATUS = 'RDC', 'RDC', iff(STATUS = 'HUB', 'HUB', 'STORE')) PLANT_TYPE, ST_ZONE ZONE, ST_LABEL PLANT, LOC, replace(SLOC_DESC, ' 🔍', '') SLOC_DESC,
             iff(STATUS = 'STORE', 'ALL', SEG) SEG, iff(STATUS = 'STORE', 'ALL', DIVISION) DIVISION, iff(STATUS = 'STORE', 'ALL', SUB_DIV) SUB_DIV,
             iff(STATUS = 'STORE', 'ALL', MAJ_CAT) MAJ_CAT, count(*) MAJ_CAT_LINES, sum(NEG_CL_Q) NEG_QTY, sum(NEG_CL_V) NEG_VALUE
      from V2RETAIL.PULSE.INV_STORE_SLOC_DAY
      where SNAP_DATE = '{d}' and ROW_LEVEL = 'Level 3' and STATUS in ('STORE','RDC','HUB') and NEG_CL_Q < 0 and LOC <> 'MSA_V11'
      group by all order by NEG_VALUE""")
    S["NEGATIVE"]["ACTION"] = "Correct negative: check pending postings / GRC / PI"

    # 9. vendor gate entry GRC pending at RDC
    S["VENDOR_GE_GRC_PEND"] = q(cur, "select * exclude (LIVE_SAP_CHECKED) from V2RETAIL.GOLD.GE_GRC_PENDING order by PENDING_DAYS desc")
    S["VENDOR_GE_GRC_PEND"]["ACTION"] = "Vendor GE: complete GRC at RDC"

    # page 2 control totals
    ctl = q(cur, f"""select ROW_NO, max(SLOC_DESC) LINE, sum(CL_Q) CL_Q, sum(CL_V) CL_V from V2RETAIL.PULSE.INV_STORE_SLOC_DAY
                     where SNAP_DATE = '{d}' and ROW_NO in ('0020','0022','0025','0026') group by 1 order by 1""")
    con.close()

    # ---------------- SUMMARY ----------------
    sp = S["SLOC_POSITION"]
    rows = []
    def add(area, item, df, qty="QTY", val="VALUE", cnt=None, sheet="", note=""):
        rows.append({"AREA": area, "ACTION ITEM": item, "COUNT": len(df) if cnt is None else cnt,
                     "QTY": df[qty].sum() if len(df) else 0, "VALUE (Rs L)": (df[val].sum() if len(df) else 0) / 1e5, "SHEET": sheet, "NOTE": note})
    for area in ("STORE", "RDC", "HUB"):
        hh = h[(h.RCV_TYPE == area) & (h.HU_STAGE != "PGI TODAY")]
        add(area, "Intransit HUs GRC pending (all)", hh, cnt=hh.HU.nunique(), sheet="HU_GRC_PENDING")
        add(area, "  of which > 5 days (HIGH)", hh[hh.AGING_DAYS > 5], cnt=hh[hh.AGING_DAYS > 5].HU.nunique(), sheet="HU_GRC_PENDING")
        add(area, "  invoices with GRC pending", S["INVOICE_PENDING"][S["INVOICE_PENDING"].RCV_TYPE == area], sheet="INVOICE_PENDING")
        if area == "RDC":
            pr = p[p.LOC.isin(["PRD-ACT", "PRD-UPC"])]
            add(area, "PRD HUs at RDC (PRD-ACT / PRD-UPC)", pr, sheet="PRD_HU")
            add(area, "  of which > 7 days (HIGH)", pr[pr.AGING_DAYS > 7], sheet="PRD_HU")
            add(area, "Bins avg age > 90 days", b[b.AVG_AGE_DAYS > 90], sheet="RDC_BIN_AGING")
            add(area, "Bins avg age 61-90 days", b[b.AVG_AGE_DAYS <= 90], sheet="RDC_BIN_AGING")
            add(area, "Vendor gate entries GRC pending (lines)", S["VENDOR_GE_GRC_PEND"], qty="PENDING_QTY", val="PENDING_VALUE",
                cnt=S["VENDOR_GE_GRC_PEND"].GATE_ENTRY_NO.nunique(), sheet="VENDOR_GE_GRC_PEND", note="COUNT = gate entries")
        if area == "HUB":
            ph = p[p.LOC.astype(str).str.startswith("ST_HUB_PRD")]
            add(area, "Store PRD HUs lying at hub (ST_HUB_PRD)", ph, sheet="PRD_HU")
            add(area, "  of which > 7 days (HIGH)", ph[ph.AGING_DAYS > 7], sheet="PRD_HU")
        if area == "STORE":
            add(area, "GRT HUs in store SLoc 0005", g, sheet="GRT_0005_HU")
            add(area, "  of which > 15 days (HIGH)", g[g.AGING_DAYS > 15], sheet="GRT_0005_HU")
        ag = S["AGED_STOCK"][S["AGED_STOCK"].PLANT_TYPE == area]
        add(area, "Aged stock > 90 days (lines)", ag, sheet="AGED_STOCK")
        add(area, "  of which > 180 days", ag[ag.AGING_BKT != "91-180 D"], sheet="AGED_STOCK")
        ng = S["NEGATIVE"][S["NEGATIVE"].PLANT_TYPE == area]
        add(area, "Negative stock (lines)", ng, qty="NEG_QTY", val="NEG_VALUE", sheet="NEGATIVE")
    summ = pd.DataFrame(rows)
    ctl["CL_Q (L)"] = ctl.CL_Q / 1e5
    ctl["CL_V (Rs Cr)"] = ctl.CL_V / 1e7

    # ---------------- WRITE ----------------
    out = os.path.join(OUT_DIR, f"GAP_ACTION_REPORT_{d}.xlsx")
    with pd.ExcelWriter(out, engine="xlsxwriter", engine_kwargs={"options": {"strings_to_urls": False}}) as xw:
        wb = xw.book
        hdr = wb.add_format({"bold": True, "bg_color": "#1F4E78", "font_color": "white", "border": 1, "text_wrap": True, "valign": "top"})
        bold = wb.add_format({"bold": True})
        title = wb.add_format({"bold": True, "font_size": 14})
        num = wb.add_format({"num_format": "#,##0"})
        dec = wb.add_format({"num_format": "#,##0.00"})
        high = wb.add_format({"bg_color": "#FFC7CE"})
        dfmt = wb.add_format({"num_format": "dd-mm-yyyy"})
        tfmt = wb.add_format({"num_format": "dd-mm-yyyy hh:mm"})

        ws = wb.add_worksheet("SUMMARY")
        xw.sheets["SUMMARY"] = ws
        ws.write(0, 0, f"END-TO-END INVENTORY GAP / ACTION REPORT - closing {d}", title)
        ws.write(1, 0, "Companion of V2Pulse Inventory Summary page 2 (ST/RDC/HUB-INV-SLOC). Intransit HU / invoice sheets = live CO-Intransit data (see DATA_AS_OF). Rs L = lakh rupees.")
        ws.write(3, 0, "Page 2 control totals", bold)
        ctl[["ROW_NO", "LINE", "CL_Q (L)", "CL_V (Rs Cr)"]].to_excel(xw, sheet_name="SUMMARY", startrow=4, index=False)
        r0 = 4 + len(ctl) + 3
        ws.write(r0 - 1, 0, "Action items", bold)
        summ.to_excel(xw, sheet_name="SUMMARY", startrow=r0, index=False)
        for j, c in enumerate(summ.columns):
            ws.write(r0, j, c, hdr)
        for j, c in enumerate(["ROW_NO", "LINE", "CL_Q (L)", "CL_V (Rs Cr)"]):
            ws.write(4, j, c, hdr)
        ws.set_column(0, 0, 10); ws.set_column(1, 1, 52); ws.set_column(2, 3, 14, num); ws.set_column(4, 4, 14, dec); ws.set_column(5, 5, 20); ws.set_column(6, 6, 30)


        rd = wb.add_worksheet("README")
        xw.sheets["README"] = rd
        notes = [
            ("SHEET", "WHAT IT SHOWS / ACTION"),
            ("SUMMARY", "Page 2 control totals (CO-TTL / TTL-STORE / TTL-RDC / TTL-HUB) + action items by STORE / RDC / HUB with count, qty, value."),
            ("SLOC_POSITION", "Plant x SLoc closing as on Pulse page 2 (OP / CL qty & value, negative, aged > 90 D). LINE_TYPE 'SPLIT OF INTRANSIT 99' rows (store x101-x105, hub INT-RDC TO HUB / INT-ST TO HUB) are a split of the INTRANSIT line - do not add them again."),
            ("HU_GRC_PENDING", "Every HU in transit, by receiving plant (store / hub / RDC): sender, route, invoice, PGI, gate exit, vehicle, LR, aging. ACTION = receive / GRC at the receiving plant; HIGH > 5 days. Live CO-Intransit data (DATA_AS_OF column)."),
            ("INVOICE_PENDING", "Same HUs rolled up per invoice: HUs, qty, value, oldest aging."),
            ("PRD_HU", "PRD HUs with aging: RDC PRD-ACT / PRD-UPC (RDC view, dispatch to store), store view DH24-PRD / DW01-PRD (same physical HUs as RDC PRD, seen from the store), ST_HUB_PRD (store stock lying at hub). HIGH > 7 days."),
            ("GRT_0005_HU", "Store GRT SLoc 0005 HUs with aging. ACTION = send to hub / RDC; HIGH > 15 days."),
            ("RDC_BIN_AGING", "RDC bins (LQUA, storage types E/G/V shown on page 2; stock-take / dummy bins and A01 excluded) with qty-weighted age > 60 days: oldest GR date, top article, value at plant MAP."),
            ("AGED_STOCK", "Stock older than 90 days (last GR date) by plant x SLoc (stores) / plant x SLoc x Maj Cat (RDC, hub), APP + GM MIS article types."),
            ("NEGATIVE", "Negative closing by plant x SLoc (stores) / x Maj Cat (RDC, hub), same as the page 2 NEG columns. ACTION = correct postings / GRC / PI."),
            ("VENDOR_GE_GRC_PEND", "Vendor gate entries at RDC without GRC (article level): PO, vendor invoice, pending qty / value, pending days."),
            ("", ""),
            ("Aging", "HU aging = days since HU / dispatch (source column AGING_DAYS / HU_AGE_D). Stock aging = days since last GR date."),
            ("Values", "Rupees (Rs). SUMMARY value column in lakh (Rs L)."),
            ("Rebuild", r"python Desktop\INV-REP\automation\build_gap_action_report.py [YYYY-MM-DD]"),
        ]
        for i, (a, b2) in enumerate(notes):
            rd.write(i, 0, a, hdr if i == 0 else bold)
            rd.write(i, 1, b2, hdr if i == 0 else None)
        rd.set_column(0, 0, 22); rd.set_column(1, 1, 160)

        for name, df in S.items():
            df = df.copy()
            for c in df.columns:
                if str(df[c].dtype).startswith("datetime64") and getattr(df[c].dt, "tz", None) is not None:
                    df[c] = df[c].dt.tz_localize(None)
            df.to_excel(xw, sheet_name=name, index=False, freeze_panes=(1, 0))
            w = xw.sheets[name]
            for j, c in enumerate(df.columns):
                w.write(0, j, c, hdr)
                width = min(max(len(str(c)), int(df[c].astype(str).str.len().fillna(0).quantile(0.9) or 0) if len(df) else 8) + 2, 45)
                fmt = num if pd.api.types.is_numeric_dtype(df[c]) and not c.endswith(("_CD", "NO", "HU", "BIN", "ARTICLE")) else None
                if str(df[c].dtype).startswith("datetime64"):
                    fmt, width = (tfmt, 17) if c == "DATA_AS_OF" else (dfmt, 12)
                w.set_column(j, j, width, fmt)
            w.autofilter(0, 0, max(len(df), 1), len(df.columns) - 1)
            if "ACTION" in df.columns and len(df):
                ja = df.columns.get_loc("ACTION")
                w.conditional_format(1, ja, len(df), ja, {"type": "text", "criteria": "containing", "value": "HIGH", "format": high})
    print("written", out)
    for k, v in S.items():
        print(f"  {k}: {len(v):,} rows")
    print(summ.to_string())


if __name__ == "__main__":
    main()
