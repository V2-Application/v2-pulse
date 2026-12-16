r"""Load 01-ALL-VEHICLE MASTER REPORT.xlsx into Snowflake (16-Dec-2026, V64150: SCM > LOG-OPS > MASTER > 01-VEHICLE MASTER - "the excel
format and a tree V2Pulse report" from this workbook).

Feeds V2RETAIL.PULSE.SCM_VEHICLE_MASTER_RPT: one row per vehicle of the two visible sheets, V2 MASTER-RDC (SHEET = 'RDC') and
V2 MASTER-HUB (SHEET = 'HUB'), in the Excel's row order (XL_ROW). The hidden sheets (V2 MASTER-RDC-MAIN, Sheet4, Sheet, insurance exp.
sheet) are not loaded. Read by pulse/modules/scm_vehicle_master.py (the Excel-format report) and mis_scm_vehicle_explorer.py (the tree).

Every cell is kept as the Excel shows it: text as text (trimmed), a date as YYYY-MM-DD (the pages show it as d-Mon-yyyy), the paper
columns that hold NOT REQ / _ / OK keep that text. MONTHLY EMI/RENT and S. NO are numbers. A row without a VEHICLE NO is skipped.

Run again whenever the Excel changes (each run replaces all rows in one transaction), from the repo folder with env.bat loaded:
    call env.bat
    venv\Scripts\python.exe snowflake\scm-vehicle-master\load_vehicle_master.py [--xlsx "<path>"] [--dry-run]
"""
import argparse
import datetime as dt
import os
import sys

XLSX = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-LOGISTICS\02-OUTBOUND\09-MASTER\01-VEHICLE MASTER\01-ALL-VEHICLE MASTER REPORT.xlsx"
TABLE = "V2RETAIL.PULSE.SCM_VEHICLE_MASTER_RPT"
SHEETS = (("V2 MASTER-RDC", "RDC"), ("V2 MASTER-HUB", "HUB"))
FIRST_ROW = 4   # rows 1-2 = the two heading rows, row 3 blank

# Excel column (A = 0) -> table column, in the sheet's order
COLS = ["S_NO", "VEH_IS_AT", "VEHICLE_STATION", "VEHICLE_NO", "SIZE", "TANK_SIZE", "VEH_RANGE", "EMI_STATUS", "LAST_EMI_DATE",
        "MONTHLY_EMI_RENT", "VEHICLE_OWNER", "CHASIS_NUMBER", "ENGINE_NUMBER", "VEHICLE_BRAND", "MODEL_NO", "FUEL", "MODEL_YEAR",
        "REGN_START_DATE", "REGN_END_DATE",
        "ON_FITNESS", "ON_PUCC", "ON_ROAD_TAX", "ON_INSURANCE", "ON_PERMIT", "ON_NP_AUTH",
        "PH_RC_STATUS", "PH_PUCC", "PH_ROAD_TAX", "PH_INSURANCE", "PH_PERMIT", "PH_NP_PERMIT", "PH_HSRP", "PH_REFLECTOR",
        "TL_STPNY", "TL_JACK", "TL_ROD", "TL_SEAL_CUTTER", "TL_TOOL_KIT"]
NUMBERS = {"S_NO", "MONTHLY_EMI_RENT"}

DDL = (f"CREATE TABLE IF NOT EXISTS {TABLE} (SHEET VARCHAR, XL_ROW NUMBER, "
       + ", ".join(f"{c} {'NUMBER(18,2)' if c in NUMBERS else 'VARCHAR'}" for c in COLS)
       + ", SRC_FILE VARCHAR, LOADED_AT TIMESTAMP_NTZ)")


def _cell(col, v):
    if v is None:
        return None
    if isinstance(v, (dt.datetime, dt.date)):
        return (v.date() if isinstance(v, dt.datetime) else v).isoformat()
    if col in NUMBERS:
        try:
            return float(v)
        except (TypeError, ValueError):
            return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).strip()
    return s or None


def read(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = []
    for name, sheet in SHEETS:
        ws = wb[name]
        for n, r in enumerate(ws.iter_rows(min_row=FIRST_ROW, max_col=len(COLS), values_only=True), FIRST_ROW):
            r = list(r) + [None] * (len(COLS) - len(r))
            row = {c: _cell(c, r[i]) for i, c in enumerate(COLS)}
            if not row["VEHICLE_NO"]:
                continue
            row.update(SHEET=sheet, XL_ROW=n)
            out.append(row)
    return out


def load(rows, src):
    sys.path.insert(0, os.getcwd())
    from pulse.data.snowflake import connect
    con = connect(profile="mis", warehouse="read", tag={"module": "scm-vehicle-master-load"})
    cur = con.cursor()
    cur.execute(DDL)
    names = ["SHEET", "XL_ROW"] + COLS + ["SRC_FILE"]
    sql = (f"INSERT INTO {TABLE} ({', '.join(names)}, LOADED_AT) VALUES ({', '.join(['%s'] * len(names))}, "
           f"CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ)")
    cur.execute("BEGIN")
    try:
        cur.execute(f"DELETE FROM {TABLE}")
        cur.executemany(sql, [[r.get(c) for c in names[:-1]] + [src] for r in rows])
        cur.execute("COMMIT")
    except Exception:
        cur.execute("ROLLBACK")
        raise
    cur.execute(f"SELECT SHEET, COUNT(*), COUNT(DISTINCT VEHICLE_NO), MAX(LOADED_AT) FROM {TABLE} GROUP BY 1 ORDER BY 1")
    for r in cur.fetchall():
        print("loaded:", r)
    con.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--xlsx", default=XLSX)
    ap.add_argument("--dry-run", action="store_true", help="read the Excel and print counts; nothing is written")
    a = ap.parse_args()
    rows = read(a.xlsx)
    by = {}
    for r in rows:
        by[r["SHEET"]] = by.get(r["SHEET"], 0) + 1
    print("Excel rows:", by, "total", len(rows))
    if a.dry_run:
        for r in rows[:2] + rows[-2:]:
            print({k: r[k] for k in ("SHEET", "XL_ROW", "VEHICLE_NO", "VEHICLE_STATION", "ON_PUCC", "MONTHLY_EMI_RENT")})
    else:
        load(rows, os.path.basename(a.xlsx))
