"""Retail Support KRA planned blocks -> Snowflake V2RETAIL.PULSE.RS_KRA_PLANNED_BLOCKS (21-Dec-2026, V64150: "IN THIS EXCEL
UPDATE_KRA_DEPARTMENT_WISE_UPDATED_V3.xlsx THE All Planned Blocks SHEET HAS ALL DEPARTMENT DATA I NEED EACH DEPARTMENT WISE REPORT" -
"ADD THE EXCEL DATA TO SNOWFLAKE AND THEN PREPARE REPORT" - "INSIDE THIS FOLDER Retail Support, Y/N").

The sheet is the Karma planner's bulk-upload format (candidate, priority, date, start/end time, title, task type, location, department,
sub department, KRA, frequency, frequency day, budgeted quantity), one row per planned block. Not in Snowflake before: Karma's
KARMA.YES_NO_REPORT holds what was logged, and only ~16% of these titles were ever logged there.

The table is recreated on each run (grants kept), one column per Excel column + ROW_SEQ (the Excel row), SRC_FILE, LAST_REFRESHED.
The reports: load_scm_masters.py, codes rs-kra-* (one per DEPARTMENT, "sf" on this table), filed by deploy/add_rs_kra_reports.sql.

    venv\\Scripts\\python.exe snowflake\\scm-masters\\load_rs_kra.py [xlsx]
"""
import datetime
import os
import sys

import openpyxl

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
XLSX = r"C:\Users\V64150\Downloads\UPDATE_KRA_DEPARTMENT_WISE_UPDATED_V3.xlsx"
SHEET = "All Planned Blocks"
# 21-Dec-2026 (V64150: "THESE THREE SHEETS ... AS 3 REPORT INSIDE THIS SAME FOLDER"): the three people's own sheets, same columns,
# their own lists (not the same rows as All Planned Blocks) - in the same table, told apart by SHEET (the sheet name, upper case)
SHEETS = [SHEET, "MOHIT SINGHAL SUPPORT HEAD", "DINESH PRASAD RETAIL SUPPORT", "AJAY KUMAR ASSISTANT"]
TABLE = "V2RETAIL.PULSE.RS_KRA_PLANNED_BLOCKS"
# Excel heading -> table column (DATE -> PLAN_DATE: the page shows the column name)
COLS = [("candidate", "CANDIDATE"), ("priority", "PRIORITY"), ("date", "PLAN_DATE"), ("start_time", "START_TIME"),
        ("end_time", "END_TIME"), ("title", "TITLE"), ("task_type", "TASK_TYPE"), ("location", "LOCATION"),
        ("department", "DEPARTMENT"), ("sub_department", "SUB_DEPARTMENT"), ("kra", "KRA"), ("frequency", "FREQUENCY"),
        ("frequency_day", "FREQUENCY_DAY"), ("budgeted_quantity", "BUDGETED_QUANTITY")]
NUM = {"BUDGETED_QUANTITY"}
DATE = {"PLAN_DATE"}


def _txt(v):
    if v is None:
        return None
    if isinstance(v, datetime.datetime):
        return v.strftime("%Y-%m-%d") if not (v.hour or v.minute) else v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, datetime.time):
        return v.strftime("%H:%M")
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).strip()
    return s or None


def read(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = []
    for name in SHEETS:
        out += _sheet(wb, name, path)
    wb.close()
    return out


def _sheet(wb, name, path):
    rows = wb[name].iter_rows(values_only=True)
    hdr = [str(h or "").strip().lower() for h in next(rows)]
    at = {h: i for i, h in enumerate(hdr)}
    miss = [h for h, _c in COLS if h not in at]
    if miss:
        raise SystemExit("%s / %s: no column %s" % (path, name, miss))
    out = []
    for n, r in enumerate(rows, start=2):
        vals = [_txt(r[at[h]]) if at[h] < len(r) else None for h, _c in COLS]
        if any(vals):
            out.append([name.upper(), n] + vals)
    return out


def load(path):
    rows = read(path)
    sys.path.insert(0, REPO)
    from pulse.data.snowflake import connect
    con = connect(profile="mis", warehouse="read", tag={"module": "rs-kra-load"})
    cur = con.cursor()
    ddl = ", ".join("%s %s" % (c, "FLOAT" if c in NUM else "DATE" if c in DATE else "VARCHAR") for _h, c in COLS)
    cur.execute(f"CREATE OR REPLACE TABLE {TABLE} COPY GRANTS (SHEET VARCHAR, ROW_SEQ NUMBER, {ddl}, SRC_FILE VARCHAR, LAST_REFRESHED TIMESTAMP_NTZ) "
                "COMMENT = %s", ("Retail Support KRA planned blocks (Karma planner format), sheets '%s' of %s. Loaded by "
                                 "snowflake/scm-masters/load_rs_kra.py; V2Pulse reports /scm-master/rs-kra-* (Retail Support > Y/N)."
                                 % ("', '".join(SHEETS), os.path.basename(path)),))
    exprs = ", ".join(["column1", "column2"] + [("TRY_TO_DOUBLE(column%d::VARCHAR)" if c in NUM else "TRY_TO_DATE(column%d::VARCHAR)" if c in DATE
                                      else "column%d") % (k + 3) for k, (_h, c) in enumerate(COLS)])
    names = ", ".join(c for _h, c in COLS)
    for k in range(0, len(rows), 200):
        part = rows[k:k + 200]
        vals = ", ".join(["(%s)" % ", ".join(["%s"] * (len(COLS) + 2))] * len(part))
        params = [x for r in part for x in r]
        cur.execute(f"INSERT INTO {TABLE} (SHEET, ROW_SEQ, {names}, SRC_FILE, LAST_REFRESHED) SELECT {exprs}, %s, "
                    f"CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ FROM VALUES {vals}",
                    [os.path.basename(path)] + params)
    cur.execute(f"SELECT SHEET, DEPARTMENT, COUNT(*), COUNT(DISTINCT CANDIDATE) FROM {TABLE} GROUP BY 1, 2 ORDER BY 1, 2")
    for sh, d, n, p in cur.fetchall():
        print("  %-30s %-20s %4d blocks %3d people" % (sh, d, n, p))
    cur.execute(f"SELECT COUNT(*) FROM {TABLE}")
    print("table %s: %d rows (Excel %d)" % (TABLE, cur.fetchone()[0], len(rows)))
    con.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    load(sys.argv[1] if len(sys.argv) > 1 else XLSX)
