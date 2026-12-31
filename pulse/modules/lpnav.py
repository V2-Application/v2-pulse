"""LOSS & PREVENTION COMMANDANT NAVIGATION REPORT (31-Dec-2026, user: "create navigation report in NAVIGATION folder same as B&M"):
Reports > Loss & Prevention > Loss & Prevention > NAVIGATION.

The layout of the B&M navigation report (bmnav.py, same table cmdnav/grid.js). One row per sub-folder of COMMANDMENTS, FUNCTIONS and
DASHBOARDS (SUB-DEPT, a line between them), read from the live library tree on every call as the caller sees it, like the Retail one
(cmdnav.build): a folder or report added later shows up with no change here. HL opens the folder; the four REPORT / GAP REPORT cells
list every report filed in the folder or below it. OWNER / CO-OWNER / SUPER OWNER are blank until OWNERS below is filled.

Page /lp-navigation, data /api/v1/lp-navigation."""
from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..iam.context import Ctx
from ..web import require
from . import cmdnav
from . import reports as lib

router = APIRouter(prefix="/api/v1/lp-navigation")
VIEW = require("reports.view")
TREE = "dept:AUDIT"   # shown as "Loss & Prevention"
CODE, PAGE = "lp-navigation", "/lp-navigation"
TITLE = "LOSS & PREVENTION COMMANDANT NAVIGATION REPORT"
TOP, PLACE = "Loss & Prevention", "NAVIGATION"   # the report is filed in TOP > PLACE
SECTIONS = ["COMMANDMENTS", "FUNCTIONS", "DASHBOARDS"]   # sub-folders of TOP
OWNERS = {}   # (section, folder name) -> (owner, co-owner, super owner)


def _link(item, urls):
    if item["kind"] == "report":
        return urls.get(item["report"]["code"])
    if item["kind"] == "master":
        return "/masters/view/%s" % item["master"]["code"]
    return item.get("url") or (item.get("portal") or {}).get("url")


def _column(item, folder):
    """The library's own column of a report (theme/overrides.js): its fixed one, else by its title; a GAP folder makes it a gap report."""
    m = (item.get("report") or {}).get("matrix") or item.get("matrix")
    c = cmdnav.column(m, item["title"])
    return "gap_" + c.split("_")[1] if m not in cmdnav.CELLS and cmdnav._GAP.search(folder) else c


def build(folders, items, urls):
    """The rows. folders / items: the library tree as the caller sees it, in library order; urls: link of each report code."""
    by = {str(f["id"]): f for f in folders}
    top = next((f for f in folders if not f["parent_id"] and f["name"].strip().upper() == TOP.upper()), None)
    rows = []
    for sec in SECTIONS:
        s = next((f for f in folders if top and f["parent_id"] == top["id"] and f["name"].strip().upper() == sec), None)
        for f in [x for x in folders if s and x["parent_id"] == s["id"]]:
            cells, seen = {c: [] for c in cmdnav.CELLS}, set()
            for i in items:
                here = by[i["folder_id"]]
                url = _link(i, urls) if here["path"].startswith(f["path"]) else None
                if url and url not in seen:
                    seen.add(url)
                    cells[_column(i, here["name"])].append({"name": i["title"], "url": url})
            own = OWNERS.get((sec, f["name"].strip().upper()), ("", "", ""))
            rows.append({"sn": len(rows) + 1, "dept": "L&P", "sub": sec, "name": f["name"], "owner": own[0], "co_owner": own[1],
                         "super_owner": own[2], "folder": "/reports?tree=%s&folder=%s" % (TREE, f["id"]), **cells})
    return rows


@router.get("")
def sheet_rows(ctx: Ctx = Depends(VIEW)):
    if not lib.can_see_tree(ctx, TREE):
        raise HTTPException(403, "You cannot see the Loss & Prevention reports.")
    with db.tx() as cur:
        folders, items = lib._load_tree(cur, TREE, ctx)
        cur.execute("select code, kind, url from rpt.report where code = any(%s)", ([i["report"]["code"] for i in items if i.get("report")],))
        urls = {r["code"]: lib.pulse_url(r["url"]) if r["kind"] == "link" and r["url"] else "/reports/view/%s" % r["code"] for r in cur.fetchall()}
    return {"sheet": "L&P", "sheets": ["L&P"], "title": TITLE, "rows": build(folders, items, urls)}


@router.get("/export")
def export(rows: str = "", cols: str = "", ctx: Ctx = Depends(VIEW)):
    """Excel of the page as shown: same gate and same reports as the page."""
    return cmdnav.export_file(sheet_rows(ctx), rows, cols, cmdnav.XL_COLS, "COMMANDANT_NAVIGATION_REPORT")


def seed(cur):
    """The report in Loss & Prevention > NAVIGATION (idempotent; a link someone moved or removed is not put back once filed)."""
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                " values (%s,%s,%s,'department','AUDIT','Data Platform','link',%s,%s,'report_one') on conflict (code) do nothing returning id",
                (CODE, TITLE, "Loss & Prevention's commandments, functions and dashboards with owner, co-owner and super owner, and links to the "
                 "folder, one liner, detail and gap reports of each (layout of the B&M COMMANDANT NAVIGATION REPORT).", PAGE,
                 ["LOSS PREVENTION", "NAVIGATION", "COMMANDANT"]))
    cur.execute("select r.id, exists (select 1 from nav.item i where i.report_id = r.id) or exists (select 1 from audit.event e"
                " where e.action = 'reports.item.remove' and e.details->>'report_id' = r.id::text) filed from rpt.report r where r.code = %s", (CODE,))
    r = cur.fetchone()
    if r["filed"]:
        return
    cur.execute("select f.id from nav.folder f join nav.folder p on p.id = f.parent_id where f.tree = %s and f.section = 'reports'"
                " and p.parent_id is null and lower(p.name) = lower(%s) and lower(f.name) = lower(%s) and not f.is_archived and not p.is_archived"
                " order by f.created_at limit 1", (TREE, TOP, PLACE))
    f = cur.fetchone()
    if f:
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,10)", (f["id"], r["id"]))
