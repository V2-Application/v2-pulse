"""T-CODE - FUNCTION WISE, one report per territory (28-Dec-2026): Retail Operations > HO > T-CODE. Replaces the one report
"Navigation - T-Code function wise" (navsheet-tcode, OCT-2026 sheet; retired in retailnav.py).

Page /commandant-tcode?sheet=T1|T2, data /api/v1/commandant-tcode. The rows are the T-CODE sheet of the territory's RETAIL_NAVIGATION
SHEET-FINAL-DEC workbook, in cmdtcode_rows.json (every row, also those a filter hid in the workbook); a territory is live once its rows are
there. HL: the workbook links a \\\\retail report folder, here it opens the Pulse report(s) of that folder / function (RULES); a function with
no report in Pulse has no link. Same access as the report it replaces: AUDIENCE roles, reports.view and the Retail Operations tree."""
import json
import os
import re

from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..iam.context import Ctx
from ..web import require
from . import cmdnav, navsheet_spec
from . import reports as lib
from . import ro_layout as L

router = APIRouter(prefix="/api/v1/commandant-tcode")
VIEW = require("reports.view")
TREE = L.TREE
PAGE = "/commandant-tcode"
PLACE = ["HO", "T-CODE"]
AUDIENCE = navsheet_spec.HO

with open(os.path.join(os.path.dirname(__file__), "cmdtcode_rows.json"), encoding="utf-8") as _fh:
    _DATA = json.load(_fh)
COLUMNS = _DATA.pop("columns")
SHEETS = _DATA
KEYS = ["dept", "attribute", "sub", "func", "micro", "path", "owner", "co_owner", "super_owner", "frq", "status", "before", "after", "auto_date", "remarks"]

# (pattern on "SUB DEPT. | FUNCTION NAME | MICRO FUNCTION | workbook path", report codes): the first match wins. The functions with a report of
# their own come first, then the Pulse report that replaced the workbook's folder.
RULES = [(re.compile(p, re.I), codes) for p, codes in [
    (r"POS NOT SCAN", ["bci-billing"]),
    (r"\| WRONG BARCODE", ["bci-wbc"]),
    (r"\| NON.BARCODE", ["bci-nbc"]),
    (r"\| MERCHANDISE ISSUES? (TRACKER )?\|", ["miss-store", "miss-ho"]),
    (r"\| BARCODE ISSUE \|", ["bci-nbc", "bci-wbc", "bci-billing"]),
    (r"\| ADMIN ISSUES TRACKER", ["iadm-st", "riss-dept"]),
    (r"^ISSUES TRACKER", ["riss-dept", "riss-issues"]),
    (r"\| STORE DUSTING & CLEANING|\| DUSTING & CLEANING \|", ["opsd-d-hk"]),
    (r"\| FLOOR WALK \|", ["sopchk-sm-floor", "sopchk-asm-floor"]),
    (r"\| FM GND REVIEW", ["yn-fm-4-phy-gnd-review"]),
    (r"\| LOBM GND REVIEW", ["yn-lobm-physical-gnd-review"]),
    (r"\| PHY GND REVIEW \|", ["opsd-d-fmgnd"]),
    (r"\| IRONING \|", ["sopchk-ironing"]),
    (r"^SOP \| OPENING", ["sopchk-st-opening"]),
    (r"CCTV C GRADE", ["cctvx-gap-cgrade"]),
    (r"\| CCTV REVIEW \|", ["cctvx-store", "cctvx-stloc"]),
    (r"\| CASHIER SHORT EXCESS \|", ["audx-cse-cashier", "audx-cse-site"]),
    (r"\| BANKING \|", ["bankshort-store-wise"]),
    (r"\| CUSTOMER RETURN \|", ["sopchk-csd-sop"]),
    (r"0001 TO 0017 TRANSFER", ["rocard-stock0017-store"]),
    (r"0017 TO 0006", ["rocard-stock0006-store"]),
    (r"FROM V01 TO 0001", ["rocard-v01prod-store"]),
    (r"DISCOUNT TAG IMPLEMENTATION", ["dti-summary"]),
    (r"\| DR RAISED", ["yn-sm-7-dr-raise-activity"]),
    (r"^0002 \| VEHICLE RECEIVING", ["opsd-d-vehicle"]),
    (r"^0002 \| MANPOWER PLAN", ["opsd-d-mp0002"]),
    (r"^0002 \| PROCESSING PLAN", ["opsd-d-pendproc"]),
    # the workbook's folder
    (r"L-ART TAGGING REPORT$", ["lart-store"]),
    (r"04-VV ARTICLE$", ["vvx-st"]),
    (r"05-VV-MAJ CAT$", ["vvm-st"]),
    (r"07-GND TRACKER$", ["gnd-store"]),
    (r"SOP-CHECKLIST-PAN-INDIA", ["sopchk-store"]),
    (r"^0002 .*OPS DASHBOARD$", ["opsd-dc"]),
    (r"^ADMIN .*OPS DASHBOARD$", ["opsd-admin"]),
    (r"^AUDIT .*OPS DASHBOARD$", ["opsd-audit"]),
    (r"^CASH MANAGEMENT .*OPS DASHBOARD$", ["opsd-finance"]),
    (r"OPS DASHBOARD$", ["opsd-ops"]),
]]


def codes_for(row, n=None):
    """n: the row's place in its sheet. T1's sheet has no FUNCTION NAME (and other sub depts.), its functions are T2's in the same order:
    the T2 row of the same micro function decides the reports."""
    same = SHEETS["T2"]["rows"]
    if not row[3] and n is not None and n < len(same) and same[n][4] == row[4]:
        row = same[n]
    text = " | ".join((row[2], row[3], row[4], row[5]))
    return next((codes for p, codes in RULES if p.search(text)), [])


@router.get("")
def sheet_rows(sheet: str = "T2", ctx: Ctx = Depends(VIEW)):
    if sheet not in SHEETS:
        raise HTTPException(404, "No T-Code sheet for this territory yet.")
    if not lib.can_see_tree(ctx, TREE) or not lib._roles_ok(AUDIENCE, ctx):
        raise HTTPException(403, "You cannot see this report.")
    with db.tx() as cur:
        _, items = lib._load_tree(cur, TREE, ctx)   # only the reports the caller may open
        name = {i["report"]["code"]: i["title"] for i in items if i.get("report")}
        cur.execute("select code, kind, url from rpt.report where code = any(%s)", (list(name),))
        url = {r["code"]: lib.pulse_url(r["url"]) if r["kind"] == "link" and r["url"] else "/reports/view/%s" % r["code"] for r in cur.fetchall()}
    rows = []
    for n, r in enumerate(SHEETS[sheet]["rows"], 1):
        d = dict(zip(KEYS, r), sn=n, links=[{"name": name[c], "url": url[c]} for c in codes_for(r, n - 1) if c in name and c in url])
        d.pop("path")
        rows.append(d)
    return {"sheet": sheet, "sheets": list(SHEETS), "title": SHEETS[sheet]["title"], "rows": rows}


# The columns of the page (cmdtcode/app.js), for the Excel file: see cmdnav.XL_COLS
XL_COLS = {"sn": ("", "S.NO.", 7, "n"), "dept": ("", "DEPT.", 9, "c"), "attribute": ("", "ATTRIBUTE", 12, "c"), "sub": ("", "SUB DEPT.", 20, "c"),
           "func": ("", "FUNCTION NAME", 30, "t"), "micro": ("", "MICRO FUNCTION", 50, "name"), "links": ("", "HL", 8, "r"),
           "owner": ("", "OWNER", 24, "t"), "co_owner": ("", "CO-OWNER", 24, "t"), "super_owner": ("", "SUPER OWNER", 22, "t"), "frq": ("", "FRQ", 12, "c"),
           "status": ("", "REPORT STATUS", 16, "c"), "before": ("T-CODE", "BEFORE", 16, "c"), "after": ("T-CODE", "AFTER", 16, "c"),
           "auto_date": ("", "AUTOMATION DATE", 18, "d"), "remarks": ("", "REMARKS", 40, "w")}


@router.get("/export")
def export(sheet: str = "T2", rows: str = "", cols: str = "", ctx: Ctx = Depends(VIEW)):
    """Excel of the page as shown: same gate and same reports as the page."""
    return cmdnav.export_file(sheet_rows(sheet, ctx), rows, cols, XL_COLS, "T-CODE_FUNCTION_WISE")


def seed(cur):
    """One report per territory in HO > T-CODE (idempotent)."""
    f = L._at(cur, PLACE)
    for n, sheet in enumerate(SHEETS, 1):
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)"
                    " values (%s,%s,%s,'department','RETAIL_OPS','Data Platform','link',%s,%s,%s,'report_detail') on conflict (code) do update"
                    " set name = excluded.name, description = excluded.description, url = excluded.url returning id",
                    ("cmdtcode-%s" % sheet.lower(), "%s - T-CODE FUNCTION WISE" % sheet,
                     "T-code functions of %s: sub department, function, micro function, owners, frequency, report status, the tool before and "
                     "after and the automation date; HL opens the function's report in Pulse." % sheet,
                     "%s?sheet=%s" % (PAGE, sheet), AUDIENCE, ["NAVIGATION", "T-CODE", sheet]))
        rid = cur.fetchone()["id"]
        if not f:
            continue   # a new database: ro_layout makes the folder and files the reports by code
        cur.execute("select 1 from nav.item i join nav.folder g on g.id = i.folder_id where g.tree = %s and not g.is_archived and i.report_id = %s", (TREE, rid))
        if cur.fetchone():
            cur.execute("update nav.item set sort_order = %s where folder_id = %s and report_id = %s and updated_by is null", (n * 10, f["id"], rid))
        else:
            cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,%s)", (f["id"], rid, n * 10))
