"""Export the CO PARAMETER REPORT data behind the V2Pulse dashboard to Desktop\\CO-PARAMETER as an xlsx, to tie out what
the portal shows: README (formulas), SUMMARY (company level, every line = dashboard Summary tab), PARTICULAR x MAJ CAT
(= dashboard tab 3), HIERARCHY (every line x segment / division / sub division / major category = CO PARAMETER
REPORT master), ARTICLE (every variant article with its attributes and raw values in rupees / pieces, the base of all
of it) and LINE DEFINITIONS. Values in sheets 2-4 are rupees lakh (portal shows the same numbers as Rs L / Cr).
`--no-article` skips the large ARTICLE sheet."""
import datetime as dt
import os
import sys

import xlsxwriter

sys.path.insert(0, r"C:\\Users\\anupam.singh\\Desktop\\BIN MOVEMENT REPORT\\automation")
from build_bin_art_report import connect  # noqa: E402

OUT_DIR = r"C:\\Users\\anupam.singh\\Desktop\\CO-PARAMETER"

# per-line measures from GOLD.CO_PARAM_BI (lakh / thousands / lakh sqft): (heading, numerator SQL, denominator SQL)
MEAS = [
    ("STR TD", "SUM(STK16_V)", "SUM(TD_COGS)"),
    ("STR MTD", "SUM(STK16_V)", "SUM(MTD_COGS_PD)"),
    ("GP PSF TD", "SUM(TD_GM)", "SUM(AREA)"),
    ("GP PSF MTD", "SUM(MTD_GM_PD)", "SUM(AREA)"),
    ("SALE PSF TD", "SUM(TD_SALE)", "SUM(AREA)"),
    ("SALE PSF MTD", "SUM(MTD_SALE_PD)", "SUM(AREA)"),
    ("SALE PSF L7D", "SUM(L7D_SALE_PD)", "SUM(AREA)"),
    ("SALE PSF L30D", "SUM(L30D_SALE_PD)", "SUM(AREA)"),
    ("PD MTD SALE (L)", "SUM(MTD_SALE_PD)", None),
    ("TD SALE (L)", "SUM(TD_SALE)", None),
    ("MTD SALE (L)", "SUM(MTD_SALE)", None),
    ("L7D AVG SALE (L)", "SUM(L7D_SALE_PD)", None),
    ("L30D AVG SALE (L)", "SUM(L30D_SALE_PD)", None),
    ("TD SALE QTY (K)", "SUM(TD_SALE_Q)", None),
    ("MTD SALE QTY (K)", "SUM(MTD_SALE_Q)", None),
    ("0001 STK V (L)", "SUM(STK1_V)", None),
    ("0001 STK Q (K)", "SUM(STK1_Q)", None),
    ("0006 STK V (L)", "SUM(STK6_V)", None),
    ("0006 STK Q (K)", "SUM(STK6_Q)", None),
    ("CO STK V (L)", "SUM(CO_STK_V)", None),
    ("CO STK Q (K)", "SUM(CO_STK_Q)", None),
    ("TD GM (L)", "SUM(TD_GM)", None),
    ("MTD GM (L)", "SUM(MTD_GM)", None),
    ("GM % TD", "SUM(TD_GM)", "SUM(TD_SALE)"),
    ("GM % MTD", "SUM(MTD_GM)", "SUM(MTD_SALE)"),
    ("AREA (LAKH SQFT)", "SUM(AREA)", None),
    ("ART CNT", "SUM(ART_CNT)", None),
]


def meas_sql():
    return ",\n ".join(f"{n} / NULLIF({d}, 0)" if d else n for _, n, d in MEAS)


README = [
    "CO PARAMETER REPORT - data to tie out the V2Pulse dashboard (central > CO PARAMETER REPORT)",
    "",
    "Sheets",
    "SUMMARY: every report line for the whole company = dashboard tab 'Summary (all PARTICULAR)' and tab 2 key figures.",
    "PARTICULAR x MAJ CAT: every line x major category = dashboard tab 'PARTICULAR x major category'.",
    "HIERARCHY: every line x segment / division / sub division / major category with ALL roll-ups = master 'CO PARAMETER REPORT'.",
    "ARTICLE: every variant article (APP / GM / MKT) with its attributes and raw values; filter it the way a line's FIELD / CRITERIA says and add up to get any number above.",
    "LINE DEFINITIONS: FIELD / CRITERIA per line ('|' = AND), e.g. AGING-SLAB|SSN = 0-90|S means aging 0-90 AND season S.",
    "",
    "Units: values rupees lakh (L), quantities thousands (K), area lakh sqft. The portal shows the same values formatted as Rs L / Cr.",
    "ARTICLE sheet: rupees, pieces and sqft (not lakh).",
    "",
    "Sources (Snowflake)",
    "Sale: BRONZE.DAY_WISE_ST_VAR_SALE; stock: BRONZE.DAY_WISE_ST_VAR_STOCK; stores = AKS_SILVER.SLV_MIS_STORE_MASTER ST_TYP STORE, ST_STAT ACT.",
    "Article master: SILVER.VW_PRODUCT_MASTER (range segment, last GRC date, vendor) + BRONZE.DIM_PRODUCT (hierarchy names).",
    "Season: GOLD.DIM_PRODUCT_V2.SSN; 'W' split HW / MW by AKS_SILVER.SLV_DIM_PRODUCT major category season.",
    "CO stock: ET_STOCK_DATA of every STORE + DC plant, all SLOCs. Density: AKS_GOLD.SPACE_PLAN_OCT_20261007_142428 (FINAL DENSITY, major category average).",
    "",
    "Formulas",
    "TD = report date; MTD = 1st of month to report date; PD = per day (MTD / days elapsed); L7D / L30D avg = last 7 / 30 days / 7 or 30.",
    "STR TD = (0001 + 0006 stock value) / (TD sale - TD GM);  STR MTD = same stock / per-day MTD (sale - GM).",
    "Floor area = 0001 stock qty (if > 0) x 22 / FINAL DENSITY of the major category.",
    "SALE PSF = sale (TD, per-day MTD, L7D avg, L30D avg) / floor area;  GP PSF = GM (TD, per-day MTD) / floor area.  Rupees per sqft per day.",
    "GM % = GM / sale.",
    "Aging slab = report date - last GRC date: 0-90, 91-180, 181-360, 361-ABOVE (shown as 360-ABOVE); TY = aging <= 360 days, LY = older.",
    "Sale H-V band per generic article x colour: L30D sale PSF as % of its major category's: D <= 25, VV <= 50, V <= 90, N <= 125, H <= 170, HH <= 200, G above.",
    "Lines are not additive (an article sits in many lines); CO = whole company.",
]


def write_query(wb, cur, name, sql, fmts, widths=None, note=None):
    cur.execute(sql)
    cols = [c[0] for c in cur.description]
    ws = wb.add_worksheet(name)
    hdr = fmts["hdr"]
    r0 = 0
    if note:
        ws.write(0, 0, note, fmts["bold"])
        r0 = 2
    for j, c in enumerate(cols):
        ws.write(r0, j, c, hdr)
    n = 0
    for row in cur:
        n += 1
        for j, v in enumerate(row):
            if v is None:
                continue
            if isinstance(v, (int, float)) or hasattr(v, "as_integer_ratio"):
                ws.write_number(r0 + n, j, float(v), fmts["num"])
            elif isinstance(v, (dt.date, dt.datetime)):
                ws.write_datetime(r0 + n, j, dt.datetime(v.year, v.month, v.day), fmts["date"])
            else:
                ws.write_string(r0 + n, j, str(v))
    ws.freeze_panes(r0 + 1, 0)
    ws.autofilter(r0, 0, r0 + n, len(cols) - 1)
    for j, c in enumerate(cols):
        ws.set_column(j, j, (widths or {}).get(c, max(10, min(28, len(c) + 2))))
    print(f"{name}: {n} rows")
    return n


def main():
    cur = connect().cursor()
    cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    cur.execute("SELECT MAX(REPORT_DATE) FROM V2RETAIL.GOLD.CO_PARAM_BI")
    d = cur.fetchone()[0]
    path = os.path.join(OUT_DIR, f"CO-PARAMETER-REPORT-DATA-{d:%Y-%m-%d}.xlsx")
    wb = xlsxwriter.Workbook(path, {"constant_memory": True})
    fmts = {"hdr": wb.add_format({"bold": True, "bg_color": "#1F4E78", "font_color": "white", "text_wrap": True,
                                  "valign": "top", "border": 1}),
            "num": wb.add_format({"num_format": "#,##0.00"}), "date": wb.add_format({"num_format": "dd-mm-yyyy"}),
            "bold": wb.add_format({"bold": True})}
    ws = wb.add_worksheet("README")
    ws.write(0, 0, README[0] + f"  |  report date {d:%d-%m-%Y}", fmts["bold"])
    for i, line in enumerate(README[1:], 1):
        ws.write(i, 0, line, fmts["bold"] if line in ("Sheets", "Formulas", "Sources (Snowflake)") else None)
    ws.set_column(0, 0, 160)
    heads = ", ".join(f'"{h}"' for h, _, _ in MEAS)
    names = '"SN.", "PARTICULAR"'
    base = f"""SELECT LPAD(b.SN, 2, '0') AS "SN.", b.PARTICULAR{{extra}},
 {meas_sql()}
FROM V2RETAIL.GOLD.CO_PARAM_BI b JOIN V2RETAIL.GOLD.CO_PARAM_DEF d ON d.SN = b.SN AND d.SHOW_FLAG = 'Y'
GROUP BY ALL ORDER BY 1{{order}}"""
    sql = base.format(extra="", order="")
    sql = f"SELECT * FROM ({sql}) t({names}, {heads})"
    write_query(wb, cur, "SUMMARY", sql, fmts, note=f"Whole company, report date {d:%d-%m-%Y} (values lakh, qty thousands)")
    sql = base.format(extra=", b.SEG, b.DIV, b.SUB_DIV, b.MAJ_CAT", order=", 3, 4, 5, 6")
    sql = f'SELECT * FROM ({sql}) t({names}, "SEG", "DIV", "SUB DIV", "MAJ CAT", {heads})'
    write_query(wb, cur, "PARTICULAR x MAJ CAT", sql, fmts)
    write_query(wb, cur, "HIERARCHY", """SELECT r.* EXCLUDE (REPORT_DATE, LAST_REFRESHED, FIELD, CRITERIA)
FROM V2RETAIL.GOLD.CO_PARAM_REPORT r JOIN V2RETAIL.GOLD.CO_PARAM_DEF d ON d.SN = r.SN AND d.SHOW_FLAG = 'Y'
ORDER BY HIER_LEVEL, SEG, DIV, SUB_DIV, MAJ_CAT, r.SN""", fmts)
    if "--no-article" not in sys.argv:
        write_query(wb, cur, "ARTICLE", """SELECT ARTICLE_NUMBER, GEN_ART_NUMBER, COLOR, SEG, DIV, SUB_DIV, MAJ_CAT, MC_CODE,
 RNG_SEG, MERGE_VENDOR_NAME, SSN, L_GRC_DATE, AGING_DAYS, AGING_SLAB, TY_LY, HV AS "SALE-H-V", FINAL_DENSITY,
 TD_SALE_V, TD_SALE_Q, TD_GM_V, MTD_SALE_V, MTD_SALE_Q, MTD_GM_V, L7D_SALE_V, L30D_SALE_V,
 K1_V AS STK_0001_V, K1_Q AS STK_0001_Q, K6_V AS STK_0006_V, K6_Q AS STK_0006_Q, CO_V AS CO_STK_V, CO_Q AS CO_STK_Q,
 AREA AS AREA_SQFT
FROM V2RETAIL.GOLD.CO_PARAM_ART
WHERE TD_SALE_V <> 0 OR MTD_SALE_V <> 0 OR L30D_SALE_V <> 0 OR K1_Q <> 0 OR K6_Q <> 0 OR CO_Q <> 0
ORDER BY SEG, DIV, SUB_DIV, MAJ_CAT, ARTICLE_NUMBER""", fmts)
    write_query(wb, cur, "LINE DEFINITIONS", """SELECT d.SN, d.PARTICULAR, d.FIELD, d.CRITERIA,
 IFF(d.SHOW_FLAG = 'Y', 'in report', 'not shown') AS STATUS, b.INT_BGT_LAKH
FROM V2RETAIL.GOLD.CO_PARAM_DEF d LEFT JOIN V2RETAIL.GOLD.CO_PARAM_BUDGET b ON b.SN = d.SN
 AND b.BGT_MONTH = DATE_TRUNC('MONTH', (SELECT MAX(REPORT_DATE) FROM V2RETAIL.GOLD.CO_PARAM_BI))
ORDER BY d.SN""", fmts)
    wb.close()
    print("saved", path, f"{os.path.getsize(path) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
