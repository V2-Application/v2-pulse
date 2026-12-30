"""B&M COMMANDANT NAVIGATION REPORT (30-Dec-2026, user: "copy the format of T1 · RETAIL 18 COMMANDANT NAVIGATION REPORT in the
navigation folder"): Reports > B&M > NAVIGATION.

The layout of the Retail Operations navigation report (cmdnav.py, same table cmdnav/grid.js): S.NO., DEPT., SUB-DEPT, COMMANDMENTS,
HL, REPORT ONE LINER / DETAIL, GAP REPORT ONE LINER / DETAIL, OWNER, CO-OWNER, SUPER OWNER. Format only: the rows are in
bmnav_sheet.json: the sub-folders of B&M > COMMANDMENTS, FUNCTIONS and DASHBOARDS (DEPT B&M, SUB-DEPT = COMMANDMENTS / FUNCTIONS / DASHBOARDS with a line between them, user
30-Dec-2026), HL to
the folder, the rest blank until B&M sends its navigation Excel ("it should be blank, will upload excel later").
A row there is {"sn", "dept", "sub", "name", "owner", "co_owner", "super_owner", "folder", "report_one", "report_detail",
"gap_one", "gap_detail"}; the four report cells are lists of {"name", "url"}.

Page /bm-navigation, data /api/v1/bm-navigation."""
import json
import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from ..iam.context import Ctx
from ..web import require
from . import cmdnav
from . import reports as lib

router = APIRouter(prefix="/api/v1/bm-navigation")
VIEW = require("reports.view")
TREE = "dept:SOURCING"
CODE, PAGE = "bm-navigation", "/bm-navigation"
PLACE = "NAVIGATION"   # the B&M top folder the report is filed in
FILE = "COMMANDANT_NAVIGATION_REPORT"
SHEET = os.path.join(os.path.dirname(__file__), "bmnav_sheet.json")


@router.get("")
def sheet_rows(ctx: Ctx = Depends(VIEW)):
    if not lib.can_see_tree(ctx, TREE):
        raise HTTPException(403, "You cannot see the B&M reports.")
    with open(SHEET, encoding="utf-8") as fh:
        rows = json.load(fh)
    for r in rows:
        for c in cmdnav.CELLS:
            r.setdefault(c, [])
    return {"sheet": "B&M", "sheets": ["B&M"], "title": "B&M COMMANDANT NAVIGATION REPORT", "rows": rows}


@router.get("/export")
def export(rows: str = "", cols: str = "", ctx: Ctx = Depends(VIEW)):
    """Excel of the page as shown: same gate and same reports as the page. With no rows yet it is the empty sheet - title and
    headings - for B&M to fill in and send back (user, 30-Dec-2026: "enable export button so i can download and can upload")."""
    data = sheet_rows(ctx)
    if data["rows"]:
        return cmdnav.export_file(data, rows, cols, cmdnav.XL_COLS, FILE)
    keys = [k for k in cmdnav.XL_COLS if not cols or k in cols.split(",")] or list(cmdnav.XL_COLS)
    return Response(cmdnav.workbook(data["sheet"], data["title"], [], keys, cmdnav.XL_COLS),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="%s_%s.xlsx"' % (data["sheet"], FILE)})


def seed(cur):
    """The report in B&M > NAVIGATION (idempotent; a link someone moved or removed is not put back once filed)."""
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                " values (%s,%s,%s,'department','SOURCING','Data Platform','link',%s,%s,'report_one') on conflict (code) do nothing",
                (CODE, "B&M COMMANDANT NAVIGATION REPORT", "B&M's commandments, functions and dashboards with owner, co-owner and super owner, and "
                 "links to the folder, one liner, detail and gap reports of each (layout of the Retail COMMANDANT NAVIGATION REPORT).", PAGE, ["B&M", "NAVIGATION", "COMMANDANT"]))
    cur.execute("select id from rpt.report where code = %s", (CODE,))
    rid = cur.fetchone()["id"]
    cur.execute("select 1 from nav.item where report_id = %s", (rid,))
    if cur.fetchone():
        return
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and name = %s and not is_archived"
                " order by created_at limit 1", (TREE, PLACE))
    f = cur.fetchone()
    if f:
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,10)", (f["id"], rid))
