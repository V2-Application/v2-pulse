"""HR 10 COMMANDANT NAVIGATION REPORT (29-Dec-2026, V64150): Reports > Retail Support > NAVIGATION.

The NAVIGATION sheet of RETAIL_SUPPORT_FUNCTION_WISE_MOTHER_DASHBOARD_UPDATED (4).xlsx in the layout of the Retail Operations navigation
report (cmdnav.py): HL opens the commandment's folder in Retail Support, the four REPORT / GAP REPORT cells list the reports filed there,
read from the live library on every call - a report filed later shows up with no change here. The sheet has no SUB-DEPT, so neither has the
page. A commandment with no folder of its own shows a dash: no similar folder instead (user, 29-Dec-2026).

REPORT and GAP REPORT (user, 31-Dec-2026): not one folder but every report / every gap report of the whole Retail Support library; the list
/hr-navigation/reports?show=report|gap has them folder by folder, one liner and detailed side by side (all_reports below). It is filed in
Retail Support > REPORTS, which the HL of the REPORT row opens; the HL of GAP REPORT and the numbers open the list itself.

Page /hr-navigation, data /api/v1/hr-navigation, table = cmdnav/grid.js."""
from urllib.parse import quote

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
REPORTS = "REPORTS"   # the folder the list is filed in: HL of the REPORT row
ALL = PAGE + "/reports?show="   # the list behind the REPORT / GAP REPORT rows
# commandment, owner, co-owner, super owner (as in the sheet), its folder in Retail Support ("report" / "gap" = the whole library)
ROWS = [
    ("ANNUAL BUSSINESS PLAN", "AJAY", "DINESH", "MOHIT", None),
    ("MASTER", "MAYANK", "DINESH", "MOHIT", ["MASTER"]),
    ("T-CODE", "ABHISHEK ANAND", "DINESH", "MOHIT", ["T_CODE"]),
    ("MAKER CHECKER", "VIKRAM MAHARANA", "DINESH", "MOHIT", ["MAKER/CHECKER"]),
    ("REPORT", "ROVIL", "DINESH", "MOHIT", "report"),
    ("GAP REPORT", "AJAY", "DINESH", "MOHIT", "gap"),
    ("YES NO", "AJAY", "DINESH", "MOHIT", ["Y/N"]),
    ("PROJECT", "RAJNISH SHARMA", "DINESH", "MOHIT", ["PROJECT"]),
    ("TASK", "VIVEK", "DINESH", "MOHIT", ["TASK TRACKER"]),
    ("DEPT STRUCTURE", "MAYANK", "DINESH", "MOHIT", ["DEPT STRUCTURE"]),   # RECURITMENT STR. in the sheet; the folder of the departments (V64150, 31-Dec-2026)
]


def _folder(folders, names):
    """The folder at a path of names, or None."""
    f = None
    for name in names or []:
        f = next((x for x in folders if x["parent_id"] == (f["id"] if f else None) and x["name"].strip().upper() == name.upper()), None)
        if not f:
            return None
    return f


def _library(ctx):
    """(folders, items) of Retail Support as this user sees it, each item with its address in "to" (None: nothing to open)."""
    if not lib.can_see_tree(ctx, TREE):
        raise HTTPException(403, "You cannot see this report.")
    with db.tx() as cur:
        folders, items = lib._load_tree(cur, TREE, ctx)
        cur.execute("select code, kind, url from rpt.report where code = any(%s)", ([i["report"]["code"] for i in items if i.get("report")],))
        urls = {r["code"]: lib.pulse_url(r["url"]) if r["kind"] == "link" and r["url"] else "/reports/view/%s" % r["code"] for r in cur.fetchall()}
    for i in items:
        if i.get("report"):
            i["to"] = urls.get(i["report"]["code"])
        elif i.get("master"):
            i["to"] = "/masters/view/%s" % i["master"]["code"]
        else:
            i["to"] = i.get("url") or (i.get("portal") or {}).get("url")
    return folders, items


def _by_folder(folders, items):
    """Every folder that holds something, in the library's own order: {id, path (names), report_one, report_detail, gap_one, gap_detail}."""
    kids, mine, out = {}, {}, []
    for f in folders:
        kids.setdefault(f["parent_id"], []).append(f)
    for i in items:
        mine.setdefault(str(i["folder_id"]), []).append(i)

    def walk(parent, trail):
        for f in kids.get(parent, []):
            names = trail + [f["name"].strip()]
            row, seen = {"id": str(f["id"]), "path": names, **{c: [] for c in cmdnav.CELLS}}, set()
            for i in mine.get(str(f["id"]), []):
                if not i["to"] or i["to"] in seen:
                    continue
                seen.add(i["to"])
                m = (i.get("report") or {}).get("matrix") or i.get("matrix")
                if m not in cmdnav.CELLS:   # no column of its own: by its name and its folders' names, as the library page does
                    m = "report_detail" if "/mis/hr-retail" in i["to"] else cmdnav.column(None, i["title"])   # the tree: LINK_MATRIX in theme/overrides.js
                    if any(cmdnav._GAP.search(n) for n in names):
                        m = m.replace("report_", "gap_")
                row[m].append({"name": i["title"], "url": i["to"], "folder": " \u203a ".join(names)})
            if any(row[c] for c in cmdnav.CELLS):
                out.append(row)
            walk(f["id"], names)
    walk(None, [])
    return out


@router.get("/all")
def all_reports(show: str = "report", ctx: Ctx = Depends(VIEW)):
    """Every report (show=report) or gap report (show=gap) of Retail Support, one row per folder: one liner | detailed."""
    if show not in ("report", "gap"):
        raise HTTPException(422, "show is report or gap.")
    rows = [{"path": r["path"], "folder": "/reports?tree=%s&folder=%s" % (TREE, r["id"]), "one": r[show + "_one"], "detail": r[show + "_detail"]}
            for r in _by_folder(*_library(ctx)) if r[show + "_one"] or r[show + "_detail"]]
    return {"show": show, "rows": rows}


@router.get("")
def sheet_rows(ctx: Ctx = Depends(VIEW)):
    folders, items = _library(ctx)
    path = {str(f["id"]): f["path"] for f in folders}
    every = _by_folder(folders, items)
    home = _folder(folders, [REPORTS])
    rows = []
    for n, (name, owner, co, sup, place) in enumerate(ROWS, 1):
        if isinstance(place, str):   # REPORT / GAP REPORT: the whole library
            cells = {c: [x for r in every for x in r[c]] if c.startswith(place + "_") else [] for c in cmdnav.CELLS}
            rows.append({"sn": n, "dept": "RETAIL SUPPORT", "name": name, "owner": owner, "co_owner": co, "super_owner": sup,
                         "folder": "/reports?tree=%s&folder=%s" % (TREE, home["id"]) if home and place == "report" else ALL + place,
                         **cells, place + "_one_folder": ALL + place + "&col=one", place + "_detail_folder": ALL + place + "&col=detail"})
            continue
        f = _folder(folders, place)
        if f and name == "DEPT STRUCTURE":   # too many for a popup: the numbers open the list page, for this folder only
            cells = {c: [x for r in every if r["path"][0] == name for x in r[c]] for c in cmdnav.CELLS}
            rows.append({"sn": n, "dept": "RETAIL SUPPORT", "name": name, "owner": owner, "co_owner": co, "super_owner": sup,
                         "folder": ALL + "report&in=" + quote(name), **cells,   # the library page shows a top folder without its sub-folders: empty here
                         **{c + "_folder": "%s%s&col=%s&in=%s" % (ALL, *c.split("_"), quote(name)) for c in cmdnav.CELLS}})
            continue
        cells, seen = {c: [] for c in cmdnav.CELLS}, set()
        for i in items:
            if not f or not path.get(i["folder_id"], "").startswith(f["path"]):
                continue
            url = i["to"]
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


def _file(cur, code, name, description, url, tags, place):
    """A report that opens url, filed in the top-level folder place of Retail Support unless it is filed there somewhere already."""
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                " values (%s,%s,%s,'department','HR','Data Platform','link',%s,%s,'report_detail') on conflict (code) do nothing",
                (code, name, description, url, tags))
    cur.execute("select id from rpt.report where code = %s", (code,))
    rid = cur.fetchone()["id"]
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and name = %s and not is_archived"
                " order by created_at limit 1", (TREE, place))
    f = cur.fetchone()
    if not f:
        return
    cur.execute("select 1 from nav.item i join nav.folder g on g.id = i.folder_id where g.tree = %s and not g.is_archived and i.report_id = %s", (TREE, rid))
    if not cur.fetchone():
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,10)", (f["id"], rid))


def seed(cur):
    """The report in Retail Support > NAVIGATION and the list of all reports in > REPORTS (idempotent)."""
    _file(cur, CODE, NAME, "HR's 10 commandments with owner, co-owner and super owner, and links to the Retail Support folder, one liner, detail and "
          "gap reports of each (NAVIGATION sheet of the Retail Support mother dashboard).", PAGE, ["HR", "NAVIGATION"], "NAVIGATION")
    _file(cur, "rs-all-reports", "RETAIL SUPPORT - ALL REPORTS", "Every report of Retail Support, folder by folder, one liner and detailed side by side; its GAP REPORT "
          "tab has the gap reports.", ALL + "report", ["Retail Support", "REPORTS"], REPORTS)
