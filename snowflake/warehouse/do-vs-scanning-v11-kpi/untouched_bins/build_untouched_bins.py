"""Untouched-bin DO-wise open qty report (DO vs Scanning, d2e1c63e) for physical checking.
Usage: python build_untouched_bins.py [FROM YYYY-MM-DD] [TO YYYY-MM-DD]   (DO start date; default = yesterday)
Source: PULSE.MSA_DO_PICK (OPEN - WAITING FOR V11 lines, scan = 0).
"""
import datetime as dt
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

D1 = sys.argv[1] if len(sys.argv) > 1 else (dt.date.today() - dt.timedelta(days=1)).isoformat()
D2 = sys.argv[2] if len(sys.argv) > 2 else D1
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, f"UNTOUCHED_BIN_OPEN_QTY_{D1.replace('-', '')}_{D2.replace('-', '')}.xlsx")

# NOTE: the DO pick TOs are confirmed in SAP when the DO is created, so SAP has already taken the qty out of the pick
# bin. An untouched line therefore shows 0 in SAP bin stock but should still be lying physically in the bin.
BASE = f"""
with b as (
  select DC, DO_START_DATE, DO_NO::varchar DO_NO, STORE, PICKER, FLOOR, SECTION, BIN, ART, MC_DESC,
         NET_DO_QTY, SCAN_QTY, NOT_SCAN_QTY, iff(SCAN_QTY = 0, 'UNTOUCHED', 'PARTIAL SCAN') BIN_TYPE
  from V2RETAIL.PULSE.MSA_DO_PICK
  where DO_START_DATE between '{D1}' and '{D2}' and PICK_STATUS = 'OPEN - WAITING FOR V11' and NOT_SCAN_QTY > 0)
"""

SHEETS = [
    ("Untouched bin x DO",
     BASE + """select DC, FLOOR, SECTION, BIN, ART, MC_DESC, to_char(DO_START_DATE, 'DD-MM-YYYY'), DO_NO, STORE, PICKER,
       NET_DO_QTY, NOT_SCAN_QTY, null PHYSICAL_QTY, null REMARKS
from b where BIN_TYPE = 'UNTOUCHED' order by DC, FLOOR, SECTION, BIN, ART, DO_START_DATE, DO_NO""",
     ["DC", "FLOOR", "SECTION", "BIN", "ARTICLE", "MC", "DO START DATE", "DO NO", "STORE", "PICKER", "DO QTY",
      "OPEN QTY (should be in bin)", "PHYSICAL QTY", "REMARKS"]),
    ("Bin x article (count sheet)",
     BASE + """select DC, FLOOR, SECTION, BIN, ART, max(MC_DESC), count(distinct DO_NO) DOS, sum(NOT_SCAN_QTY) OPEN_QTY,
       null PHYSICAL_QTY, null REMARKS
from b where BIN_TYPE = 'UNTOUCHED' group by 1,2,3,4,5 order by DC, FLOOR, SECTION, BIN, ART""",
     ["DC", "FLOOR", "SECTION", "BIN", "ARTICLE", "MC", "DOs", "OPEN QTY (should be in bin)", "PHYSICAL QTY", "REMARKS"]),
    ("DO wise",
     BASE + """select DC, to_char(min(DO_START_DATE), 'DD-MM-YYYY'), DO_NO, max(STORE), max(PICKER),
       count_if(BIN_TYPE = 'UNTOUCHED') UNTOUCHED_BINS, sum(iff(BIN_TYPE = 'UNTOUCHED', NOT_SCAN_QTY, 0)) UNTOUCHED_QTY,
       count_if(BIN_TYPE = 'PARTIAL SCAN') PARTIAL_BINS, sum(iff(BIN_TYPE = 'PARTIAL SCAN', NOT_SCAN_QTY, 0)) PARTIAL_QTY,
       sum(NOT_SCAN_QTY) TOTAL_OPEN_QTY
from b group by DC, DO_NO order by DC, min(DO_START_DATE), UNTOUCHED_QTY desc""",
     ["DC", "DO START DATE", "DO NO", "STORE", "PICKER", "UNTOUCHED BINS", "UNTOUCHED QTY",
      "PARTIAL BINS", "PARTIAL QTY", "TOTAL OPEN QTY"]),
    ("Picker wise",
     BASE + """select DC, PICKER, count(distinct DO_NO) DOS, count_if(BIN_TYPE = 'UNTOUCHED') UNTOUCHED_BINS,
       sum(iff(BIN_TYPE = 'UNTOUCHED', NOT_SCAN_QTY, 0)) UNTOUCHED_QTY, sum(NOT_SCAN_QTY) TOTAL_OPEN_QTY
from b group by 1,2 order by DC, UNTOUCHED_QTY desc""",
     ["DC", "PICKER", "DOs", "UNTOUCHED BINS", "UNTOUCHED QTY", "TOTAL OPEN QTY"]),
    ("Partial scan bins",
     BASE + """select DC, FLOOR, SECTION, BIN, ART, MC_DESC, to_char(DO_START_DATE, 'DD-MM-YYYY'), DO_NO, STORE, PICKER,
       NET_DO_QTY, SCAN_QTY, NOT_SCAN_QTY, null PHYSICAL_QTY, null REMARKS
from b where BIN_TYPE = 'PARTIAL SCAN' order by DC, FLOOR, SECTION, BIN, ART, DO_START_DATE, DO_NO""",
     ["DC", "FLOOR", "SECTION", "BIN", "ARTICLE", "MC", "DO START DATE", "DO NO", "STORE", "PICKER", "DO QTY", "SCANNED",
      "OPEN QTY (should be in bin)", "PHYSICAL QTY", "REMARKS"]),
]

SUMMARY = BASE + """select to_char(DO_START_DATE, 'DD-MM-YYYY'), DC, BIN_TYPE, count(distinct DO_NO), count(distinct BIN), count(*), sum(NOT_SCAN_QTY)
from b group by DO_START_DATE, DC, BIN_TYPE order by DO_START_DATE, DC, BIN_TYPE"""

HDR_FILL = PatternFill("solid", fgColor="1F4E78")
HDR_FONT = Font(bold=True, color="FFFFFF")


def write(ws, headers, rows):
    ws.append(headers)
    for c in ws[1]:
        c.fill, c.font = HDR_FILL, HDR_FONT
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for r in rows:
        ws.append([float(v) if hasattr(v, "as_integer_ratio") and not isinstance(v, (int, float)) else v for v in r])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for i, h in enumerate(headers, 1):
        width = max([len(str(h))] + [len(str(r[i - 1])) for r in rows[:500] if r[i - 1] is not None])
        ws.column_dimensions[get_column_letter(i)].width = min(max(width + 2, 8), 40)


def main():
    cur = connect().cursor()
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    cur.execute(SUMMARY)
    summ = [list(r) for r in cur.fetchall()]
    ws.append([f"DO vs Scanning - untouched bin open qty, DO start date {D1} to {D2}"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append(["Open = DO still pending in SAP (OPEN - WAITING FOR V11). UNTOUCHED = bin x article line with 0 scanned for that DO."])
    ws.append(["SAP confirms the pick TO when the DO is created, so SAP bin stock is already reduced: the open qty should be lying "
               f"physically in the bin. Data: hourly live refresh. Built {dt.datetime.now():%d-%m-%Y %H:%M}."])
    ws.append([])
    ws.append(["DO START DATE", "DC", "BIN TYPE", "DOs", "BINS", "LINES", "OPEN QTY"])
    for c in ws[5]:
        c.fill, c.font = HDR_FILL, HDR_FONT
    tot = ["TOTAL", "", "", "", "", sum(r[5] for r in summ), sum(float(r[6]) for r in summ)]
    for r in summ + [tot]:
        ws.append([float(v) if hasattr(v, "as_integer_ratio") and not isinstance(v, (int, float)) else v for v in r])
    for col, w in zip("ABCDEFG", (14, 8, 14, 8, 8, 8, 10)):
        ws.column_dimensions[col].width = w
    for name, sql, headers in SHEETS:
        cur.execute(sql)
        rows = cur.fetchall()
        write(wb.create_sheet(name), headers, rows)
        print(name, len(rows))
    wb.save(OUT)
    for r in summ + [tot]:
        print(r)
    print(OUT)


if __name__ == "__main__":
    main()
