"""31-Dec-2026: LOSS & PREVENTION COMMANDANT NAVIGATION REPORT - rows built from the library tree (pure, no database)."""
import io

import openpyxl

from pulse.modules import cmdnav, lpnav


def F(fid, name, parent=None):
    return {"id": fid, "parent_id": parent["id"] if parent else None, "name": name, "path": (parent["path"] if parent else "/") + fid + "/"}


TOP = F("t", "Loss & Prevention")
NAV, COM, FUN, DAS = (F(k, n, TOP) for k, n in (("n", "NAVIGATION"), ("c", "COMMANDMENTS"), ("f", "FUNCTIONS"), ("d", "DASHBOARDS")))
HR, FMT = F("hr", "HR", COM), F("fmt", "REPORT FORMATS", COM)
CCTV, GAPF, OPS = F("cctv", "CCTV", FMT), F("gap", "GAP RPT", FMT), F("ops", "OPS", FUN)
FOLDERS = [TOP, NAV, COM, FUN, DAS, HR, FMT, CCTV, GAPF, OPS]


def rep(folder, code, title, matrix=None):
    return {"kind": "report", "folder_id": folder["id"], "title": title, "report": {"code": code, "matrix": matrix}}


ITEMS = [
    rep(NAV, "lp-navigation", "NAV", "report_one"),
    {"kind": "master", "folder_id": "hr", "title": "HR GROUPS - ONE LINER", "master": {"code": "lp-hrg-hr"}},
    {"kind": "master", "folder_id": "hr", "title": "HIERARCHY", "master": {"code": "lp-hr"}},
    {"kind": "link", "folder_id": "cctv", "title": "SCRAP GAP", "url": "/reports/dynamic/1"},
    rep(CCTV, "cctvx-a", "STORE WISE", "report_one"), rep(CCTV, "cctvx-a", "STORE WISE", "report_one"),   # filed twice = listed once
    rep(GAPF, "g1", "CASH SHORT"), rep(GAPF, "g2", "FIXED", "gap_one"),
]
URLS = {"lp-navigation": "/lp-navigation", "cctvx-a": "/cctv-monitoring?sheet=A", "g1": "/reports/view/g1", "g2": "/x"}


def names(row, cell):
    return [x["name"] for x in row[cell]]


def test_rows_one_per_sub_folder_in_section_order():
    rows = lpnav.build(FOLDERS, ITEMS, URLS)
    assert [(r["sn"], r["sub"], r["name"]) for r in rows] == [
        (1, "COMMANDMENTS", "HR"), (2, "COMMANDMENTS", "REPORT FORMATS"), (3, "FUNCTIONS", "OPS")]
    assert rows[0]["folder"] == "/reports?tree=dept:AUDIT&folder=hr"
    assert (rows[0]["owner"], rows[0]["co_owner"], rows[0]["super_owner"]) == ("", "", "")


def test_reports_masters_links_in_their_columns():
    hr, fmt, ops = lpnav.build(FOLDERS, ITEMS, URLS)
    assert hr["report_one"] == [{"name": "HR GROUPS - ONE LINER", "url": "/masters/view/lp-hrg-hr"}] and names(hr, "report_detail") == ["HIERARCHY"]
    assert names(fmt, "report_one") == ["STORE WISE"] and names(fmt, "report_detail") == []
    assert names(fmt, "gap_one") == ["FIXED"] and names(fmt, "gap_detail") == ["SCRAP GAP", "CASH SHORT"]
    assert not any(ops[c] for c in cmdnav.CELLS)


def test_no_layout_no_rows():
    assert lpnav.build([F("x", "MASTER")], [], {}) == []


def test_excel():
    data = {"sheet": "L&P", "title": lpnav.TITLE, "rows": lpnav.build(FOLDERS, ITEMS, URLS)}
    wb = openpyxl.load_workbook(io.BytesIO(cmdnav.export_file(data, "", "", cmdnav.XL_COLS, "X").body))
    assert wb["L&P"].cell(5, 4).value == "REPORT FORMATS" and wb["L&P"].cell(5, 9).value == "HL (2)"
