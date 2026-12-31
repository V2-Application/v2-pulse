"""31-Dec-2026: FINANCE COMMANDANT NAVIGATION REPORT - rows of the F&A-NAVIGATION sheet against the library tree (pure, no database)."""
import io

import openpyxl

from pulse.modules import cmdnav, finnav


def F(fid, name, parent=None):
    return {"id": fid, "parent_id": parent["id"] if parent else None, "name": name, "path": (parent["path"] if parent else "/") + fid + "/"}


NAV, COM, FUN = F("n", "NAVIGATION"), F("c", "COMMANDMENTS"), F("f", "FUNCTIONS")
MST, YN = F("m", "MASTERS", COM), F("yn", "YES/NO", COM)
MREV = F("mr", "REVENUE", MST)
REV, TAX = F("rev", "REVENUE", FUN), F("tax", "Tax", FUN)
BRS, BGAP = F("brs", "BRS", REV), F("bg", "GAP REPORTS", F("brs", "BRS", REV))
RREP = F("rr", "REPORTS", REV)
FOLDERS = [NAV, COM, FUN, MST, YN, MREV, REV, TAX, BRS, BGAP, RREP]

ITEMS = [
    {"kind": "report", "folder_id": "n", "title": "NAV", "report": {"code": "fin-navigation", "matrix": "report_one"}},
    {"kind": "master", "folder_id": "mr", "title": "STORE MASTER", "master": {"code": "fin-st"}},
    {"kind": "link", "folder_id": "brs", "title": "BRS BOM", "url": "/reports/dynamic/b1"},
    {"kind": "link", "folder_id": "bg", "title": "BRS BOM", "url": "/reports/dynamic/b1"},   # filed twice = listed once
    {"kind": "link", "folder_id": "bg", "title": "BRS PNB", "url": "/reports/dynamic/b2"},
    {"kind": "link", "folder_id": "rr", "title": "1.1-HEAD CASHIER", "url": "/reports/dynamic/hc"},
]


def row(rows, name):
    return next(r for r in rows if r["name"] == name)


def test_rows_are_the_sheet_in_order():
    rows = finnav.build(FOLDERS, ITEMS, {})
    assert len(rows) == 37 and [r["sn"] for r in rows] == list(range(1, 38))
    assert (rows[0]["sub"], rows[0]["name"], rows[0]["owner"], rows[0]["super_owner"]) == ("PLANNING", "HIERARCHY-F&A", "MOHIT SHARMA", "AMAR NATH YADAV")
    assert [r["sub"] for r in rows[-3:]] == ["ASSETS", "LIABILITY", "TREASURY"]
    assert {r["dept"] for r in rows} == {"F&A"}


def test_own_folder_lists_its_reports():
    rows = finnav.build(FOLDERS, ITEMS, {})
    brs = row(rows, "BRS")
    assert brs["folder"] == "/reports?tree=dept:FINANCE&folder=brs"
    assert [x["name"] for c in cmdnav.CELLS for x in brs[c]] == ["BRS BOM", "BRS PNB"]
    assert [x["name"] for x in brs["gap_detail"]] == ["BRS PNB"]   # filed under a GAP folder
    mst = row(rows, "MASTER")
    assert mst["folder"].endswith("folder=m") and mst["report_detail"] == [{"name": "STORE MASTER", "url": "/masters/view/fin-st"}]
    assert row(rows, "YES NO - PERFORMANCE")["folder"].endswith("folder=yn")


def test_area_folder_is_hl_only():
    rows = finnav.build(FOLDERS, ITEMS, {})
    sales = row(rows, "SALES")
    assert sales["folder"].endswith("folder=rev") and not any(sales[c] for c in cmdnav.CELLS)
    assert row(rows, "GST-ITC")["folder"].endswith("folder=tax")   # folder names match in any case
    assert row(rows, "PURCHASES")["folder"] is None                # no FUNCTIONS > COMMERCIAL here
    assert row(rows, "HIERARCHY-F&A")["folder"] is None


def test_excel():
    data = {"sheet": "F&A", "title": finnav.TITLE, "rows": finnav.build(FOLDERS, ITEMS, {})}
    wb = openpyxl.load_workbook(io.BytesIO(cmdnav.export_file(data, "", "", cmdnav.XL_COLS, "X").body))
    assert "F&A" in wb.sheetnames
