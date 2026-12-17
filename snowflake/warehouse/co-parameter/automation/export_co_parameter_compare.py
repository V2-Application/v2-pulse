"""Compact CO PARAMETER data in the exact column layout of Sheet1 of CO-MAJOR-PARAMETER-SUMMARY-<date>.xlsb (SN,
PARTICULAR, STR, GP, SALE_PSF, budget, SALE-V, SALE-Q, 0001 / 0006 / CO stock, CONT, GM), company level, for side by
side comparison with the Excel. Reads GOLD.CO_PARAM_REPORT (whatever report date it holds). Values rupees lakh,
quantities thousands, ACH / CONT / GM % as fractions like the xlsb. Note: the xlsb's 'L30D' STR / GP / PSF columns are
MTD per-day figures; here STR / GP L30D = MTD (same as the xlsb), SALE PSF L30D = true last-30-days."""
import os
import sys

import xlsxwriter

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect  # noqa: E402

OUT_DIR = r"C:\Users\anupam.singh\Desktop\CO-PARAMETER"
G1 = ["SN.", "PARTICULAR", "STR", "", "GP", "", "SALE_PSF", "", "", "", "INT\nBGT", "PD_AVG\nBGT", "PD_MTD\nSALE",
      "SALE-V", "", "", "", "", "SALE-Q", "", "0001-STK-V", "", "", "0001-STK-Q", "", "", "0006-STK", "", "CO-STK", "",
      "CONT_%", "", "", "GM-V", "", "GM-%", ""]
G2 = ["", "", "TD", "L\n30D", "TD", "L\n30D", "TD", "MTD", "L\n7D", "L\n30D", "", "", "", "TD", "MTD", "ACH%", "L_7D",
      "L_30D", "TD", "MTD", "TD", "L\n7D", "L\n30D", "TD", "L\n7D", "L\n30D", "VAL", "QTY", "VAL", "QTY", "TD\nSALE-V",
      "MTD\nSALE_V", "0001_Q", "TD", "MTD", "TD", "MTD"]
COLS = ["SN", "PARTICULAR", "STR_TD", "STR_MTD", "GP_PSF_TD", "GP_PSF_MTD", "SALE_PSF_TD", "SALE_PSF_MTD",
        "SALE_PSF_L7D", "SALE_PSF_L30D", "INT_BGT", "PD_AVG_BGT", "PD_MTD_SALE", "TD_SALE_V", "MTD_SALE_V",
        "ACH_PCT / 100", "L7D_AVG_SALE_V", "L30D_AVG_SALE_V", "TD_SALE_Q", "MTD_SALE_Q", "STK_0001_V_TD",
        "STK_0001_V_L7D", "STK_0001_V_L30D", "STK_0001_Q_TD", "STK_0001_Q_L7D", "STK_0001_Q_L30D", "STK_0006_V",
        "STK_0006_Q", "CO_STK_V", "CO_STK_Q", "CONT_TD_SALE_PCT / 100", "CONT_MTD_SALE_PCT / 100",
        "CONT_0001_STK_PCT / 100", "TD_GM_V", "MTD_GM_V", "TD_GM_PCT / 100", "MTD_GM_PCT / 100"]


def main():
    cur = connect().cursor()
    cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    cur.execute(f"""SELECT MAX(REPORT_DATE) OVER (), {', '.join(COLS)} FROM V2RETAIL.GOLD.CO_PARAM_REPORT
                    WHERE HIER_LEVEL = '1-COMPANY' ORDER BY SN""")
    rows = cur.fetchall()
    d = rows[0][0]
    path = os.path.join(OUT_DIR, f"CO-PARAMETER-SNOWFLAKE-{d:%Y-%m-%d}.xlsx")
    wb = xlsxwriter.Workbook(path)
    ws = wb.add_worksheet("Sheet1")
    h = wb.add_format({"bold": True, "text_wrap": True, "align": "center", "valign": "vcenter", "border": 1,
                       "bg_color": "#DDEBF7"})
    n2, pct = wb.add_format({"num_format": "0.00", "border": 1}), wb.add_format({"num_format": "0%", "border": 1})
    txt = wb.add_format({"border": 1})
    ws.write(0, 1, f"CO PARAMETER (Snowflake) - report date {d:%d-%m-%Y} - values lakh, qty thousands")
    for j, (a, b) in enumerate(zip(G1, G2)):
        ws.write(2, j, a, h)
        ws.write(3, j, b, h)
    pcols = {15, 30, 31, 32, 35, 36}
    for i, r in enumerate(rows):
        for j, v in enumerate(r[1:]):
            if v is None:
                ws.write_blank(4 + i, j, None, txt)
            elif j == 1:
                ws.write_string(4 + i, j, v, txt)
            else:
                ws.write_number(4 + i, j, float(v), pct if j in pcols else n2)
    ws.set_column(0, 0, 5)
    ws.set_column(1, 1, 14)
    ws.set_column(2, 36, 10)
    ws.freeze_panes(4, 2)
    wb.close()
    print("saved", path, len(rows), "lines")


if __name__ == "__main__":
    main()
