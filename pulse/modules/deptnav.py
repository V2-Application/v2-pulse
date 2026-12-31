"""BD, NSO, PROJECT and ADMIN COMMANDANT NAVIGATION REPORTS (31-Dec-2026, user: "just like how this navigation has been created
[B&M > NAVIGATION] create it for BD, NSO, Project as well as Admin").

The layout of the Loss & Prevention one (lpnav.py, same table cmdnav/grid.js), one module for the four libraries. In these trees
COMMANDMENTS, FUNCTIONS and DASHBOARDS are top folders (like B&M). One row per sub-folder of each, read from the live library tree
on every call as the caller sees it, so a folder or report added later shows up with no change here. HL opens the folder; the four
REPORT / GAP REPORT cells list every report filed in the folder or below it. OWNER / CO-OWNER / SUPER OWNER stay blank for now.

Page /dept-navigation/<key>, data /api/v1/dept-navigation/<key>."""
import os

from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..iam.context import Ctx
from ..web import require
from . import cmdnav
from . import lpnav
from . import reports as lib

router = APIRouter(prefix="/api/v1/dept-navigation")
VIEW = require("reports.view")
PLACE = "NAVIGATION"   # the top folder each report is filed in
SECTIONS = ["COMMANDMENTS", "FUNCTIONS", "DASHBOARDS"]
# key -> (library tree, DEPT. column, library name, rpt.report owner_dept)
DEPTS = {
    "bd": ("custom:bd", "BD", "BD", "BD"),
    "nso": ("dept:NSO", "NSO", "NSO", "NSO"),
    "project": ("custom:project", "PROJECT", "Project", "PROJECT"),
    "admin": ("custom:admin", "ADMIN", "Admin", "ADMIN"),
}
PAGE_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "deptnav", "index.html")


def _dept(key):
    d = DEPTS.get(key)
    if not d:
        raise HTTPException(404, "Unknown navigation report.")
    return d


def title(key):
    return "%s COMMANDANT NAVIGATION REPORT" % DEPTS[key][1]


def build(key, folders, items, urls):
    """The rows. folders / items: the library tree as the caller sees it, in library order; urls: link of each report code."""
    tree, dept = DEPTS[key][0], DEPTS[key][1]
    by = {str(f["id"]): f for f in folders}
    rows = []
    for sec in SECTIONS:
        s = next((f for f in folders if not f["parent_id"] and f["name"].strip().upper() == sec), None)
        for f in [x for x in folders if s and x["parent_id"] == s["id"]]:
            cells, seen = {c: [] for c in cmdnav.CELLS}, set()
            for i in items:
                here = by[i["folder_id"]]
                url = lpnav._link(i, urls) if here["path"].startswith(f["path"]) else None
                if url and url not in seen:
                    seen.add(url)
                    cells[lpnav._column(i, here["name"])].append({"name": i["title"], "url": url})
            rows.append({"sn": len(rows) + 1, "dept": dept, "sub": sec, "name": f["name"], "owner": "", "co_owner": "",
                         "super_owner": "", "folder": "/reports?tree=%s&folder=%s" % (tree, f["id"]), **cells})
    return rows


@router.get("/{key}")
def sheet_rows(key: str, ctx: Ctx = Depends(VIEW)):
    tree, dept, name, _ = _dept(key)
    if not lib.can_see_tree(ctx, tree):
        raise HTTPException(403, "You cannot see the %s reports." % name)
    with db.tx() as cur:
        folders, items = lib._load_tree(cur, tree, ctx)
        cur.execute("select code, kind, url from rpt.report where code = any(%s)", ([i["report"]["code"] for i in items if i.get("report")],))
        urls = {r["code"]: lib.pulse_url(r["url"]) if r["kind"] == "link" and r["url"] else "/reports/view/%s" % r["code"] for r in cur.fetchall()}
    return {"sheet": dept, "sheets": [dept], "title": title(key), "rows": build(key, folders, items, urls)}


@router.get("/{key}/export")
def export(key: str, rows: str = "", cols: str = "", ctx: Ctx = Depends(VIEW)):
    """Excel of the page as shown: same gate and same reports as the page."""
    return cmdnav.export_file(sheet_rows(key, ctx), rows, cols, cmdnav.XL_COLS, "COMMANDANT_NAVIGATION_REPORT")


def page_html(key):
    """The page of one library: deptnav/index.html with its title, library name and back link filled in."""
    tree, dept, name, _ = _dept(key)
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;")
    with open(PAGE_FILE, encoding="utf-8") as fh:
        html = fh.read()
    for k, v in (("{{TITLE}}", esc(title(key))), ("{{NAME}}", esc(name)), ("{{TREE}}", tree.replace(":", "%3A")), ("{{KEY}}", key), ("{{DEPT}}", esc(dept))):
        html = html.replace(k, v)
    return html


def seed(cur):
    """Each report in its library's NAVIGATION top folder (idempotent; a link someone moved or removed is not put back once filed)."""
    for key, (tree, dept, name, owner) in DEPTS.items():
        code = "%s-navigation" % key
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,'report_one') on conflict (code) do nothing",
                    (code, title(key), "%s's commandments, functions and dashboards with owner, co-owner and super owner, and links to the "
                     "folder, one liner, detail and gap reports of each (layout of the B&M COMMANDANT NAVIGATION REPORT)." % name, owner,
                     "/dept-navigation/%s" % key, [dept, "NAVIGATION", "COMMANDANT"]))
        cur.execute("select r.id, exists (select 1 from nav.item i where i.report_id = r.id) or exists (select 1 from audit.event e"
                    " where e.action = 'reports.item.remove' and e.details->>'report_id' = r.id::text) filed from rpt.report r where r.code = %s", (code,))
        r = cur.fetchone()
        if r["filed"]:
            continue
        cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and lower(name) = lower(%s)"
                    " and not is_archived order by created_at limit 1", (tree, PLACE))
        f = cur.fetchone()
        if f:
            cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,10)", (f["id"], r["id"]))
