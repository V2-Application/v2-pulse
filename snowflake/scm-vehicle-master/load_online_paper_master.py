r"""Load VEHICLE ONLINE PAPER MASTER REPORT-2026.xlsx, sheet V2 MASTER, into Snowflake exactly as the Excel has it (24-Dec-2026, V64150:
"use this excel data and update the vehicle master report ... i need exact excel data nothing else" - SCM > LOG-OPS > MASTER >
01-VEHICLE MASTER).

Feeds V2RETAIL.PULSE.SCM_VEHICLE_MASTER_XL: one row per V2 MASTER row with a VEHICLE NO, in the Excel's order (XL_ROW), the sheet's 13
columns and nothing more. Read by pulse/modules/scm_vehicle_master.py. The older SCM_VEHICLE_MASTER_RPT (load_vehicle_master.py, the
01-ALL-VEHICLE MASTER REPORT workbook) is left alone: the vehicle halt and RDC gate exit views still read its station columns.

Cells are kept as the Excel shows them: text trimmed, a date as YYYY-MM-DD (the page shows d-Mon-yyyy), S. NO a number, the rest text.
One correction on top of the Excel, asked for by V64150 on 24-Dec-2026: WB17F8354's END DATE 09-Oct-1941 -> 09-Oct-2041 (FIXES below).

Run again whenever the Excel changes (each run replaces all rows in one transaction), from the repo folder with env.bat loaded:
    call env.bat
    venv\Scripts\python.exe snowflake\scm-vehicle-master\load_online_paper_master.py [--xlsx "<path>"] [--dry-run]
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from load_vehicle_master import _cell  # noqa: E402

XLSX = r"C:\Users\V64150\Desktop\VEHICLE ONLINE PAPER MASTER REPORT-2026.xlsx"
TABLE = "V2RETAIL.PULSE.SCM_VEHICLE_MASTER_XL"
SHEET, FIRST_ROW = "V2 MASTER", 4   # row 1 = VEHICLE DETAILS band, row 2 = headings, row 3 blank
COLS = ["S_NO", "VEHICLE_NO", "SIZE", "TANK_SIZE", "VEH_AVG_KM", "VEHICLE_OWNER", "CHASIS_NUMBER", "ENGINE_NUMBER", "MODEL_NO", "FUEL",
        "MODEL_YEAR", "REGN_START_DATE", "REGN_END_DATE"]
NUMBERS = {"S_NO"}
FIXES = {("WB17F8354", "REGN_END_DATE"): ("1941-10-09", "2041-10-09")}   # (vehicle, column): (Excel value, value to load)

DDL = (f"CREATE TABLE IF NOT EXISTS {TABLE} (XL_ROW NUMBER, "
       + ", ".join(f"{c} {'NUMBER(18,0)' if c in NUMBERS else 'VARCHAR'}" for c in COLS)
       + ", SRC_FILE VARCHAR, LOADED_AT TIMESTAMP_NTZ)")


def read(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    ws = wb[SHEET]
    head = [str(v or "").strip() for v in next(ws.iter_rows(min_row=2, max_row=2, max_col=len(COLS), values_only=True))]
    if head[1] != "VEHICLE NO" or head[-1] != "END DATE":
        raise SystemExit("V2 MASTER row 2 is not the expected heading row: %s" % head)
    out = []
    for n, r in enumerate(ws.iter_rows(min_row=FIRST_ROW, max_col=len(COLS), values_only=True), FIRST_ROW):
        r = list(r) + [None] * (len(COLS) - len(r))
        row = {c: _cell(c, r[i]) for i, c in enumerate(COLS)}   # load_vehicle_master's _cell: S_NO -> float, the rest as shown
        if row["S_NO"] is not None:
            row["S_NO"] = int(row["S_NO"])
        if not row["VEHICLE_NO"]:
            continue
        for (vno, col), (was, now) in FIXES.items():
            if row["VEHICLE_NO"] == vno and row[col] == was:
                row[col] = now
        row["XL_ROW"] = n
        out.append(row)
    return out


def load(rows, src):
    sys.path.insert(0, os.getcwd())
    from pulse.data.snowflake import connect
    con = connect(profile="mis", warehouse="read", tag={"module": "scm-vehicle-master-load"})
    cur = con.cursor()
    names = ["XL_ROW"] + COLS
    sql = (f"INSERT INTO {TABLE} ({', '.join(names)}, SRC_FILE, LOADED_AT) VALUES ({', '.join(['%s'] * (len(names) + 1))}, "
           f"CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ)")
    cur.execute(DDL)
    cur.execute("BEGIN")
    try:
        cur.execute(f"DELETE FROM {TABLE}")
        cur.executemany(sql, [[r[c] for c in names] + [src] for r in rows])
        cur.execute("COMMIT")
    except Exception:
        cur.execute("ROLLBACK")
        raise
    cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT VEHICLE_NO), MIN(XL_ROW), MAX(XL_ROW), MAX(LOADED_AT) FROM {TABLE}")
    print("loaded:", cur.fetchall()[0])
    con.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--xlsx", default=XLSX)
    ap.add_argument("--dry-run", action="store_true", help="read the Excel and print the rows; nothing is written")
    a = ap.parse_args()
    rows = read(a.xlsx)
    print("Excel rows:", len(rows))
    if a.dry_run:
        for r in rows[:2] + rows[-2:]:
            print(r)
    else:
        load(rows, os.path.basename(a.xlsx))
