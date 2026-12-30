"""HR 10 COMMANDANT NAVIGATION REPORT (29-Dec-2026, V64150): Reports > Retail Support > NAVIGATION.

The NAVIGATION sheet of RETAIL_SUPPORT_FUNCTION_WISE_MOTHER_DASHBOARD_UPDATED (4).xlsx in the layout of the Retail Operations navigation
report (cmdnav.py): HL opens the commandment's folder in Retail Support, the four REPORT / GAP REPORT cells list the reports filed there,
read from the live library on every call - a report filed later shows up with no change here. The sheet has no SUB-DEPT, so neither has the
page. A commandment with no folder of its own shows a dash: no similar folder instead (user, 29-Dec-2026).

Page /hr-navigation, data /api/v1/hr-navigation, table = cmdnav/grid.js."""
from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..iam.context import Ctx
from ..web import require
from . import cmdnav
from . import reports as lib

router = APIRouter(prefix="/api/v1/hr-navigation")
VIEW = require("reports.view")
TREE = "custom:retailsupport"
CODE, NAME, PAGE = "rs-hr-navigation", "HR 10 COMMANDANT NAVIGATION REPORT", "/hr-navigation"
HR = ["DEPT STRUCTURE", "03-RETAIL HR"]
# commandment, owner, co-owner, super owner (as in the sheet), its folder in Retail Support
ROWS = [
    ("ANNUAL BUSSINESS PLAN", "AJAY", "DINESH", "MOHIT", None),
    ("MASTER", "MAYANK", "DINESH", "MOHIT", ["MASTER"]),
    ("T-CODE", "ABHISHEK ANAND", "DINESH", "MOHIT", ["T_CODE"]),
    ("MAKER CHECKER", "VIKRAM MAHARANA", "DINESH", "MOHIT", ["MAKER/CHECKER"]),
    ("REPORT", "ROVIL", "DINESH", "MOHIT", ["REPORT FORMATS"]),
    ("GAP REPORT", "AJAY", "DINESH", "MOHIT", HR + ["GAP REPORT"]),
    ("YES NO", "AJAY", "DINESH", "MOHIT", ["Y/N"]),
    ("PROJECT", "RAJNISH SHARMA", "DINESH", "MOHIT", ["PROJECT"]),
    ("TASK", "VIVEK", "DINESH", "MOHIT", ["TASK TRACKER"]),
    ("DEPT STRUCTURE", "MAYANK", "DINESH", "MOHIT", None),   # RECURITMENT STR. in the sheet, renamed with the DEPT. HR -> RETAIL SUPPORT (V64150, 30-Dec-2026); it links to ORG STRUCTURE.XLSX, not in Pulse
]


def _folder(folders, names):
    """The folder at a path of names, or None."""
    f = None
    for name in names or []:
        f = next((x for x in folders if x["parent_id"] == (f["id"] if f else None) and x["name"].strip().upper() == name.upper()), None)
        if not f:
            return None
    return f


@router.get("")
def sheet_rows(ctx: Ctx = Depends(VIEW)):
    if not lib.can_see_tree(ctx, TREE):
        raise HTTPException(403, "You cannot see this report.")
    with db.tx() as cur:
        folders, items = lib._load_tree(cur, TREE, ctx)
        cur.execute("select code, kind, url from rpt.report where code = any(%s)", ([i["report"]["code"] for i in items if i.get("report")],))
        urls = {r["code"]: lib.pulse_url(r["url"]) if r["kind"] == "link" and r["url"] else "/reports/view/%s" % r["code"] for r in cur.fetchall()}
    path = {str(f["id"]): f["path"] for f in folders}
    rows = []
    for n, (name, owner, co, sup, place) in enumerate(ROWS, 1):
        f = _folder(folders, place)
        cells, seen = {c: [] for c in cmdnav.CELLS}, set()
        for i in items:
            if not f or not path.get(i["folder_id"], "").startswith(f["path"]):
                continue
            if i.get("report"):
                url = urls.get(i["report"]["code"])
            elif i.get("master"):
                url = "/masters/view/%s" % i["master"]["code"]
            else:
                url = i.get("url") or (i.get("portal") or {}).get("url")
            if not url or url in seen:
                continue
            seen.add(url)
            cells[cmdnav.column((i.get("report") or {}).get("matrix") or i.get("matrix"), i["title"])].append({"name": i["title"], "url": url})
        rows.append({"sn": n, "dept": "RETAIL SUPPORT", "name": name, "owner": owner, "co_owner": co, "super_owner": sup,
                     "folder": "/reports?tree=%s&folder=%s" % (TREE, f["id"]) if f else None, **cells})
    return {"sheet": "HR", "sheets": ["HR"], "title": "10 COMMANDANT NAVIGATION REPORT", "rows": rows}


XL_COLS = {k: v for k, v in cmdnav.XL_COLS.items() if k != "sub"}


@router.get("/export")
def export(rows: str = "", cols: str = "", ctx: Ctx = Depends(VIEW)):
    """Excel of the page as shown: same gate and same reports as the page."""
    return cmdnav.export_file(sheet_rows(ctx), rows, cols, XL_COLS, "COMMANDANT_NAVIGATION_REPORT")


def seed(cur):
    """The report in Retail Support > NAVIGATION (idempotent)."""
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                " values (%s,%s,%s,'department','HR','Data Platform','link',%s,%s,'report_detail') on conflict (code) do nothing",
                (CODE, NAME, "HR's 10 commandments with owner, co-owner and super owner, and links to the Retail Support folder, one liner, detail and "
                 "gap reports of each (NAVIGATION sheet of the Retail Support mother dashboard).", PAGE, ["HR", "NAVIGATION"]))
    cur.execute("select id from rpt.report where code = %s", (CODE,))
    rid = cur.fetchone()["id"]
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and name = 'NAVIGATION' and not is_archived"
                " order by created_at limit 1", (TREE,))
    f = cur.fetchone()
    if not f:
        return
    cur.execute("select 1 from nav.item i join nav.folder g on g.id = i.folder_id where g.tree = %s and not g.is_archived and i.report_id = %s", (TREE, rid))
    if not cur.fetchone():
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,10)", (f["id"], rid))
