"""Build RDC bin x article movement report from Snowflake LQUA_SNAPSHOT into the existing xlsb template layout.

Usage: python build_bin_art_report.py [DH24|DW01]   (default DH24)
"""
import datetime as dt
import json
import os
import shutil
import sys
import time
from decimal import Decimal

import snowflake.connector
import win32com.client

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT_DIR = os.path.dirname(HERE)
TEMPLATE = os.path.join(HERE, "TEMPLATE-BIN-ART-WISE.xlsb")  # copy of FRK-DC-BIN-ART-WISE-MVMT-REPORT-2026-05-12.xlsb
AUTO = r"C:\Users\anupam.singh\Desktop\MISC-DESKTOP\INVENTROY REPORT\automation"
SHEET = "ART-BIN-WISE"
FIRST_ROW = 9
NCOLS = 45
CHUNK = 20000
TEXT_COLS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)

EXCEL_EPOCH = dt.date(1899, 12, 30)

# plant -> storage type, RDC name in data, short code for title/file name
PLANTS = {
    "DH24": {"lgtyp": "E01", "name1": "FRK-RDC", "short": "FRK"},
    "DW01": {"lgtyp": "E03", "name1": "KOL-RDC", "short": "KOL"},
}


def connect():
    cfg = json.load(open(os.path.join(AUTO, "snowflake_config.json")))
    return snowflake.connector.connect(
        account=cfg["account"], user=cfg["user"], warehouse=cfg["warehouse"],
        role=cfg["role"], authenticator=cfg["authenticator"],
        private_key_file=os.path.join(AUTO, "keys", "anupam_rsa.p8"),
        database="V2RETAIL",
    )


def cell(v):
    if v is None:
        return ""
    if isinstance(v, Decimal):
        f = float(v)
        return int(f) if f.is_integer() else f
    if isinstance(v, dt.date):
        return (v - EXCEL_EPOCH).days
    return v


def to_row(r):
    """Map a SQL result row (see bin_art_mvmt.sql column order) to the 45 template columns."""
    (rdc, name1, lgort, flr, sec, row_no, gnd, lgtyp, binn, st_fe, crate, st_gf,
     seg, div, sdiv, maj, ssn, mc, mcd, gen, gend, var, vard, mrp, sz, clr,
     macro, main, fab, last_mov, aging, opq, opv, clq, clv, pen, ttl, tin, tout,
     binq, artq, _cl_date) = r
    key = f"{rdc}{binn}{'' if var is None else int(var)}"
    vals = [rdc, name1, lgort, flr, sec, row_no, gnd, lgtyp, binn, st_fe, crate, st_gf,
            seg, div, sdiv, maj, ssn, mc, mcd, gen, gend, var, vard, mrp, sz, clr,
            macro, main, fab, last_mov, aging, None, key, opq, opv, clq, clv, pen, None,
            ttl, tin, tout, binq, artq, None]
    return tuple(cell(v) for v in vals)


def col_letter(n):
    s = ""
    while n:
        n, rem = divmod(n - 1, 26)
        s = chr(65 + rem) + s
    return s


def main():
    t0 = time.time()
    werks = (sys.argv[1] if len(sys.argv) > 1 else "DH24").upper()
    cfg = PLANTS[werks]
    lgtyp, short = cfg["lgtyp"], cfg["short"]
    sql = (open(os.path.join(HERE, "bin_art_mvmt.sql")).read()
           .replace("@@WERKS@@", werks).replace("@@LGTYP@@", lgtyp).replace("@@NAME1@@", cfg["name1"]))
    conn = connect()
    cur = conn.cursor().execute(sql)
    rows = [to_row(r) for r in cur]
    cl_date = conn.cursor().execute(
        "SELECT MAX(SNAP_DATE) FROM V2RETAIL.BRONZE.LQUA_SNAPSHOT WHERE WERKS=%s AND LGTYP=%s", (werks, lgtyp)
    ).fetchone()[0]
    pend_date = conn.cursor().execute(
        "SELECT MAX(PUR_DATE) FROM V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC WHERE PLANT=%s AND PUR_DATE <= %s",
        (werks, cl_date),
    ).fetchone()[0]
    conn.close()
    print(f"closing stock {cl_date}, picking pending PUR_DATE {pend_date}", flush=True)
    n = len(rows)
    print(f"fetched {n} rows for {cl_date} in {time.time()-t0:.0f}s", flush=True)
    if n + FIRST_ROW - 1 > 1048576:
        sys.exit("too many rows for one sheet")

    out = os.path.join(REPORT_DIR, f"{short}-DC-BIN-ART-WISE-MVMT-REPORT-{cl_date:%Y-%m-%d}.xlsb")
    v = 1
    while True:  # if the file is open in Excel, write a -v2/-v3 copy instead
        try:
            shutil.copyfile(TEMPLATE, out)
            break
        except PermissionError:
            v += 1
            out = os.path.join(REPORT_DIR, f"{short}-DC-BIN-ART-WISE-MVMT-REPORT-{cl_date:%Y-%m-%d}-v{v}.xlsb")

    xl = win32com.client.DispatchEx("Excel.Application")
    xl.Visible = False
    xl.DisplayAlerts = False
    xl.ScreenUpdating = False
    try:
        wb = xl.Workbooks.Open(out)
        xl.Calculation = -4135  # manual
        ws = wb.Worksheets(SHEET)
        last_old = ws.Cells(ws.Rows.Count, 1).End(-4162).Row
        last = FIRST_ROW + n - 1
        lc = col_letter(NCOLS)

        # carry the first data row's formatting down to all new rows, then clear old values
        if last > FIRST_ROW:
            ws.Range(f"A{FIRST_ROW}:{lc}{FIRST_ROW}").Copy()
            ws.Range(f"A{FIRST_ROW+1}:{lc}{last}").PasteSpecial(-4122)  # formats
            xl.CutCopyMode = False
        ws.Range(f"A{FIRST_ROW}:{lc}{max(last_old, FIRST_ROW)}").ClearContents()
        for c in TEXT_COLS:
            ws.Range(f"{col_letter(c)}{FIRST_ROW}:{col_letter(c)}{last}").NumberFormat = "@"
        ws.Range(f"AD{FIRST_ROW}:AD{last}").NumberFormat = "dd-mmm-yy"

        for i in range(0, n, CHUNK):
            part = rows[i:i + CHUNK]
            r1 = FIRST_ROW + i
            ws.Range(f"A{r1}:{lc}{r1 + len(part) - 1}").Value = part
            print(f"  wrote {i + len(part)}/{n}", flush=True)

        ws.Range("A1").Value = f"{short}-BIN-ART-WISE-MVT-REPORT-{cl_date:%Y-%m-%d}"
        ws.Range("A2").Value = (f"Source: Snowflake BRONZE.LQUA_SNAPSHOT ({werks} / {lgtyp}), closing stock {cl_date:%d-%m-%Y}; "
                                f"PICK PEND = DO qty not yet scanned from ZWM_PICKING_PEN_PRD_RFC (PUR_DATE {pend_date:%d-%m-%Y}).")
        if ws.AutoFilterMode:
            ws.AutoFilterMode = False
        ws.Range(f"A8:{lc}{last}").AutoFilter()

        xl.Calculation = -4105  # automatic
        wb.Save()

        # read back a few cells to confirm the bulk write landed in the right columns
        chk = ws.Range(f"A{FIRST_ROW}:{lc}{FIRST_ROW}").Value[0]
        print("row9:", chk)
        print("last row:", ws.Cells(ws.Rows.Count, 9).End(-4162).Row, "expected", last)
        print("row6 totals:", ws.Range("AH6:AP6").Value[0])
        print("AT3/AT4 (should be empty):", ws.Range("AT3:AT4").Value)
        wb.Close(False)
    finally:
        xl.Quit()
    print(f"saved {out} in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
