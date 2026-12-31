"""FINANCE COMMANDANT NAVIGATION REPORT (31-Dec-2026, Dhyanu; user: "have this FINANCE NAVIGATION SHEET-FINAL.xlsx in the
NAVIGATION"): Reports > Finance > NAVIGATION.

The F&A-NAVIGATION sheet of FINANCE NAVIGATION SHEET-FINAL.xlsx ("FINANCE MOTHER DASH BOARD - FUNCTION WISE - RPT HL"), in the
layout of the B&M / Loss & Prevention navigation reports (bmnav.py, lpnav.py, same table cmdnav/grid.js): S.NO., DEPT., SUB-DEPT,
MICRO FUNCTION, HL, REPORT / GAP REPORT ONE LINER / DETAIL, OWNER, CO-OWNER, SUPER OWNER. The rows, owners and order are the sheet's.

The sheet's HL cells point at files on the finance file share (04-DEPARTMENT / 01-FINANCE), which a browser cannot open, so HL here
opens the function's folder in the Finance tree instead:
  * its own folder (OWN path below, e.g. FUNCTIONS > REVENUE > BRS) when there is one: the four report cells then list every report,
    master or link filed in it or below it, read from the live library on every call - a folder or report added later shows up with
    no change here;
  * else its area folder (AREA path, e.g. FUNCTIONS > REVENUE), HL only: the report cells stay empty, so one area's reports are not
    repeated on every row of the area;
  * a dash when neither exists (HIERARCHY-F&A has no folder).
The sheet's hidden MAKER CHECKER / T-CODE MASTER / GAP REPORT / Y&N columns (#REF! formulas) are not carried over.

Page /fin-navigation, data /api/v1/fin-navigation."""
from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..iam.context import Ctx
from ..web import require
from . import cmdnav
from . import reports as lib

router = APIRouter(prefix="/api/v1/fin-navigation")
VIEW = require("reports.view")
TREE = "dept:FINANCE"
CODE, PAGE = "fin-navigation", "/fin-navigation"
TITLE = "FINANCE COMMANDANT NAVIGATION REPORT"
PLACE = "NAVIGATION"   # the report is filed in the top folder NAVIGATION of the Finance tree (migration 0084)
DEPT = "F&A"

_AREA = {"REVENUE": ["FUNCTIONS", "REVENUE"], "COMMERCIALS": ["FUNCTIONS", "COMMERCIAL"],
         "EXPENDITURES": ["FUNCTIONS", "EXPENSE"], "TAXATIONS": ["FUNCTIONS", "TAX"]}

# The sheet (F&A-NAVIGATION, rows 5-47): (SUB DEPT., MICRO FUNCTION, OWNER, CO-OWNER, SUPER OWNER, own folder path or None)
SHEET = [
    ("PLANNING", "HIERARCHY-F&A", "MOHIT SHARMA", "MOHIT SHARMA", "AMAR NATH YADAV", None),
    ("PLANNING", "YES NO - PERFORMANCE", "", "MOHIT SHARMA", "AMAR NATH YADAV", ["COMMANDMENTS", "YES/NO"]),
    ("PLANNING", "SCORECARD", "", "MOHIT SHARMA", "AMAR NATH YADAV", ["COMMANDMENTS", "SCORE CARD"]),
    ("MASTER", "MASTER", "", "MOHIT SHARMA", "AMAR NATH YADAV", ["COMMANDMENTS", "MASTERS"]),
    ("REVENUE", "SALES", "KHUSHBOO KUMARI", "RAM KISHAN", "AMAR NATH YADAV", "area"),
    ("REVENUE", "SIS", "RAM KISHAN", "", "AMAR NATH YADAV", "area"),
    ("REVENUE", "SCRAP", "KHUSHBOO", "PRAVEEN", "AMAR NATH YADAV", "area"),
    ("REVENUE", "CASH FLOW", "RAM KISHAN", "MOHIT SHARMA", "AMAR NATH YADAV", "area"),
    ("REVENUE", "CASHIER", "KHUSHBOO", "RAM KISHAN", "AMAR NATH YADAV", "area"),
    ("REVENUE", "MOP", "SAHIL", "RAM KISHAN", "AMAR NATH YADAV", "area"),
    ("REVENUE", "BRS", "RAM KISHAN", "MOHIT SHARMA", "AMAR NATH YADAV", "area"),
    ("REVENUE", "CMS CHARGES", "SAHIL", "RAM KISHAN", "AMAR NATH YADAV", "area"),
    ("REVENUE", "EDC CHARGES", "KHUSHBOO KUMARI", "RAM KISHAN", "AMAR NATH YADAV", "area"),
    ("COMMERCIALS", "PURCHASES", "KULDEEP JADLI", "MOHIT SHARMA", "MOHIT SHARMA", "area"),
    ("COMMERCIALS", "CREDITORS", "AMAN KUMAR", "KULDEEP JADLI", "MOHIT SHARMA", "area"),
    ("COMMERCIALS", "PAYMENTS", "SHAHID EKBAL", "KULDEEP JADLI", "MOHIT SHARMA", "area"),
    ("COMMERCIALS", "BILL DISCOUNTING M1/ABCL", "AMAN KUMAR", "KULDEEP JADLI", "MOHIT SHARMA", "area"),
    ("COMMERCIALS", "DISCOUNTS", "KULDEEP JADLI", "MOHIT SHARMA", "AMAR NATH YADAV", "area"),
    ("COMMERCIALS", "PREPAYMENT", "AMAN KUMAR", "KULDEEP JADLI", "MOHIT SHARMA", "area"),
    ("COMMERCIALS", "VENDOR RECO", "AMAN/PRAMOD/KAPIL", "KULDEEP JADLI", "MOHIT SHARMA", "area"),
    ("EXPENDITURES", "EXPENSES", "MAHESH KUMAR", "MOHIT SHARMA", "AMAR NATH YADAV", "area"),
    ("EXPENDITURES", "LOANS", "ANIL SHARMA", "MOHIT SHARMA", "AMAR NATH YADAV", "area"),
    ("EXPENDITURES", "EMPLOYEES ADVANCES", "DWIPMALA", "MOHIT SHARMA", "AMAR NATH YADAV", "area"),
    ("EXPENDITURES", "IOCL/HPCL/FASTAG", "DWIPMALA", "MOHIT SHARMA", "AMAR NATH YADAV", "area"),
    ("EXPENDITURES", "PNL", "", "MOHIT SHARMA", "AMAR NATH YADAV", "area"),
    ("EXPENDITURES", "SALARY", "", "MOHIT SHARMA", "AMAR NATH YADAV", "area"),
    ("EXPENDITURES", "PROV FOR EXPENSES", "", "MOHIT SHARMA", "AMAR NATH YADAV", "area"),
    ("TAXATIONS", "E-WAYBILL & E-INVOICE", "GAURAV TIWARI", "", "AMAR NATH YADAV", "area"),
    ("TAXATIONS", "INWARD PENDING OF STO SALES", "GAURAV TIWARI", "", "AMAR NATH YADAV", "area"),
    ("TAXATIONS", "COMPLIANCE RETURN (GST/TDS)", "GAURAV TIWARI", "", "AMAR NATH YADAV", "area"),
    ("TAXATIONS", "GST-ITC", "GAURAV TIWARI", "", "AMAR NATH YADAV", "area"),
    ("TAXATIONS", "HSN MASTER", "GAURAV TIWARI", "", "AMAR NATH YADAV", "area"),
    ("TAXATIONS", "LITIGATION", "ANIL SHARMA", "", "AMAR NATH YADAV", "area"),
    ("TAXATIONS", "TDS/TCS", "GAURAV TIWARI", "", "AMAR NATH YADAV", "area"),
    ("ASSETS", "", "", "", "", None),   # listed in the sheet with no functions yet
    ("LIABILITY", "", "", "", "", None),
    ("TREASURY", "", "", "", "", None),   # TRESEAURARY in the sheet
]


def _folder(folders, names):
    """The live folder at a path of names from the top of the tree, or None."""
    f = None
    for name in names or []:
        f = next((x for x in folders if x["parent_id"] == (f["id"] if f else None) and x["name"].strip().upper() == name.upper()), None)
        if not f:
            return None
    return f


def _link(item, urls):
    if item["kind"] == "report":
        return urls.get(item["report"]["code"])
    if item["kind"] == "master":
        return "/masters/view/%s" % item["master"]["code"]
    return item.get("url") or (item.get("portal") or {}).get("url")


def _column(item, folder):
    """The library's own column of a report (as lpnav.py): its fixed one, else by its title; a GAP folder makes it a gap report."""
    m = (item.get("report") or {}).get("matrix") or item.get("matrix")
    c = cmdnav.column(m, item["title"])
    return "gap_" + c.split("_")[1] if m not in cmdnav.CELLS and cmdnav._GAP.search(folder) else c


def build(folders, items, urls):
    """The rows. folders / items: the library tree as the caller sees it, in library order; urls: link of each report code."""
    by = {str(f["id"]): f for f in folders}
    rows = []
    for sub, name, owner, co, sup, place in SHEET:
        own = None
        if place == "area":
            own = _folder(folders, _AREA[sub] + [name])
            hl = own or _folder(folders, _AREA[sub])
        else:
            own = hl = _folder(folders, place)
        cells, seen = {c: [] for c in cmdnav.CELLS}, set()
        for i in items if own else []:
            here = by.get(str(i["folder_id"]))
            url = _link(i, urls) if here and here["path"].startswith(own["path"]) else None
            if url and url not in seen:
                seen.add(url)
                cells[_column(i, here["name"])].append({"name": i["title"], "url": url})
        rows.append({"sn": len(rows) + 1, "dept": DEPT, "sub": sub, "name": name, "owner": owner, "co_owner": co, "super_owner": sup,
                     "folder": "/reports?tree=%s&folder=%s" % (TREE, hl["id"]) if hl else None, **cells})
    return rows


@router.get("")
def sheet_rows(ctx: Ctx = Depends(VIEW)):
    if not lib.can_see_tree(ctx, TREE):
        raise HTTPException(403, "You cannot see the Finance reports.")
    with db.tx() as cur:
        folders, items = lib._load_tree(cur, TREE, ctx)
        cur.execute("select code, kind, url from rpt.report where code = any(%s)", ([i["report"]["code"] for i in items if i.get("report")],))
        urls = {r["code"]: lib.pulse_url(r["url"]) if r["kind"] == "link" and r["url"] else "/reports/view/%s" % r["code"] for r in cur.fetchall()}
    return {"sheet": DEPT, "sheets": [DEPT], "title": TITLE, "rows": build(folders, items, urls)}


@router.get("/export")
def export(rows: str = "", cols: str = "", ctx: Ctx = Depends(VIEW)):
    """Excel of the page as shown: same gate and same reports as the page."""
    return cmdnav.export_file(sheet_rows(ctx), rows, cols, cmdnav.XL_COLS, "FINANCE_COMMANDANT_NAVIGATION_REPORT")


def seed(cur):
    """The report in Finance > NAVIGATION (idempotent; a link someone moved or removed is not put back once filed)."""
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                " values (%s,%s,%s,'department','FINANCE','Data Platform','link',%s,%s,'report_one') on conflict (code) do nothing",
                (CODE, TITLE, "Finance functions by sub-department with owner, co-owner and super owner, and links to the folder, one liner, "
                 "detail and gap reports of each (F&A-NAVIGATION sheet of FINANCE NAVIGATION SHEET-FINAL.xlsx).", PAGE,
                 ["FINANCE", "NAVIGATION", "COMMANDANT"]))
    cur.execute("select r.id, exists (select 1 from nav.item i where i.report_id = r.id) or exists (select 1 from audit.event e"
                " where e.action = 'reports.item.remove' and e.details->>'report_id' = r.id::text) filed from rpt.report r where r.code = %s", (CODE,))
    r = cur.fetchone()
    if r["filed"]:
        return
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and lower(name) = lower(%s)"
                " and not is_archived order by created_at limit 1", (TREE, PLACE))
    f = cur.fetchone()
    if f:
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,10)", (f["id"], r["id"]))
