"""RETAIL_SUPPORT_SUB_ACTIVITY_TRACKER_2026.xlsx -> pulse/modules/rs_kra_tracker_rows.json, the department tabs of /scm-master/rs-kra-all
(30-Dec-2026, V64150; the page side: pulse/modules/rs_kra_tracker.py). Run again with a newer Excel, then deploy.

    venv\\Scripts\\python.exe snowflake\\scm-masters\\build_rs_kra_tracker.py [xlsx]
"""
import datetime
import json
import os
import re
import sys

import openpyxl

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
XLSX = r"C:\Users\V64150\Downloads\RETAIL_SUPPORT_SUB_ACTIVITY_TRACKER_2026.xlsx"
OUT = os.path.join(REPO, "pulse", "modules", "rs_kra_tracker_rows.json")
HEAD = ["S.NO", "DEPT", "SUB DEPT", "MICRO FUNCTION", "SUB ACTIVITY", "SUPPORT T-CODE", "SAP T-CODE", "MASTER RPT", "HL", "GAP RPT", "HL", "FREQ",
        "OWNER", "CO-OWNER", "SUPER OWNER", "FOLDER (BASE PATH KE ANDAR)", "BASE PATH", "HL CHECK", "LATEST FILE", "LAST UPDATE"]
KEEP = [0, 1, 2, 3, 4, 5, 6, 7, 9, 11, 12, 13, 14, 15, 17, 18, 19]   # not the two HL (set by the page) nor BASE PATH (one value, in the heading)


def _txt(v):
    if v is None:
        return None
    if isinstance(v, datetime.datetime):
        return v.strftime("%Y-%m-%d %H:%M")
    return re.sub(r"\s+", " ", str(v)).strip() or None


def main(path):
    ws = openpyxl.load_workbook(path, data_only=True)["TRACKER"]
    head = [_txt(c.value) for c in ws[3]]
    if head != HEAD:
        raise SystemExit("columns changed: %s" % head)
    rows = []
    for r in ws.iter_rows(min_row=6, values_only=True):
        if not _txt(r[4]):
            continue
        v = [_txt(x) for x in r]
        v[0] = int(r[0])
        code = re.search(r"\\(\d+\.\d+) - ", str(r[15] or ""))
        if code and code.group(1).rstrip("0") == v[5]:   # Excel dropped the 0 of 1.10, 1.20 ...: the folder name has it
            v[5] = code.group(1)
        rows.append([v[i] for i in KEEP])
    as_of = datetime.datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M")
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write('{"file": %s, "as_of": %s, "rows": [\n' % (json.dumps(os.path.basename(path)), json.dumps(as_of)))
        f.write(",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]}\n")
    print(len(rows), "rows ->", OUT)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else XLSX)
