"""INSTALLED FIXTURE VS BGT FIX GAP REPORT -> pulse/modules/instfix_data.json (the report /inst-fix-gap, pulse/modules/instfix.py).

Reads the workbook's 3 sheets as they are (the values Excel last calculated) into the rows of the report's 3 tabs, in the
L-ART Tagging Report layout: S.NO first, the GRAND TOTAL as the TOTAL row on top, the Excel's columns in its order.

  python tools/load_instfix_xlsx.py ["<path to INSTALED FIXTURE VS BGT FIX GAP REPORT.xlsx>"]

Then commit instfix_data.json and deploy. Reading only: the workbook is opened read-only and nothing else is written."""
import json
import os
import sys
from datetime import datetime

from openpyxl import load_workbook

XLSX = (r"\\retail\02-RETAIL-SUPPORT\01-PAN INDIA SUPPORT\MOHIT SINGHAL\03-GAP-REPORTS\GAP_REPORT\GAP_REPORT\5 RETAIL ALLOCATION"
        r"\ALLOCATION\5.7 - INSTALED FIXTURE VS BGT FIX\INSTALED FIXTURE VS BGT FIX GAP REPORT.xlsx")
OUT = os.path.join(os.path.dirname(__file__), "..", "pulse", "modules", "instfix_data.json")


def num(v):
    return None if v is None or v == "" else round(float(v), 4)


def txt(v):
    return None if v is None else str(v).strip() or None


def sheet(ws, head_row, ncols, nums):
    """The data rows under the header row, (Excel row, values); a row with nothing in it is skipped."""
    out = []
    for row in ws.iter_rows(min_row=head_row + 1, max_col=ncols, values_only=True):   # row by row (read-only mode)
        vals = list(row) + [None] * (ncols - len(row))
        if all(v is None or v == "" for v in vals):
            continue
        out.append([num(v) if i in nums else txt(v) for i, v in enumerate(vals)])
    return out


def main(path):
    wb = load_workbook(path, data_only=True, read_only=True)
    data = {}

    # Division Summary: Division | Fresh | Installed | Short | Excess | Net | Status | Stores Short | Stores Excess (row 3 = header)
    rows = [r for r in sheet(wb["Division Summary"], 3, 9, {1, 2, 3, 4, 5, 7, 8}) if r[0] and not r[0].startswith("Covers ")]
    tot = [r for r in rows if r[0].upper() == "GRAND TOTAL"]
    body = [r for r in rows if r[0].upper() != "GRAND TOTAL"]
    data["DIV"] = [["TOTAL"] + [None] + tot[0][1:]] + [[str(i + 1)] + r for i, r in enumerate(body)]

    # Store Summary: Store Code | Name | State | Store Status | Fresh | Installed | Short | Excess | Net | Status | Remark (row 3)
    rows = sheet(wb["Store Summary"], 3, 11, {4, 5, 6, 7, 8})
    tot = [r for r in rows if not r[0] and (r[1] or "").upper() == "GRAND TOTAL"]
    body = [r for r in rows if r[0]]
    data["STORE"] = [["TOTAL", None, None, None, None] + tot[0][4:]] + [[str(i + 1)] + r for i, r in enumerate(body)]

    # Store-Div Detail: Store Code | Name | Division | Fresh | Installed | Short | Excess | Net | Status (row 4); each store's
    # "<name> - TOTAL" row keeps its place, with the store's code (so a store filter / the store scope keep it)
    rows = sheet(wb["Store-Div Detail"], 4, 9, {3, 4, 5, 6, 7})
    tot = [r for r in rows if not r[0] and (r[1] or "").upper() == "GRAND TOTAL"]
    out, n, last = [], 0, None
    for r in rows:
        if r in tot:
            continue
        if r[0]:
            n, last = n + 1, r[0]
            out.append([str(n)] + r)
        else:   # the store's TOTAL row, right after its divisions
            out.append([None, last] + r[1:])
    data["DETAIL"] = [["TOTAL", None, None, None] + tot[0][3:]] + out

    saved = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%d-%b-%Y %H:%M")
    meta = {"file": os.path.basename(path), "saved": saved, "rows": {k: len(v) - 1 for k, v in data.items()}}
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"meta": meta, "sheets": data}, fh, ensure_ascii=False, separators=(",", ":"))
    print(json.dumps(meta))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else XLSX)
