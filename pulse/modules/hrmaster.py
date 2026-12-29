"""HR MASTER (29-Dec-2026, V64150): Reports > Retail Support > MASTER.

The HR MASTER sheet ("HR MOTHER DASH BOARD - SUBJECT WISE - RPT HL") of RETAIL_SUPPORT_FUNCTION_WISE_MOTHER_DASHBOARD_UPDATED (4).xlsx: the
columns the sheet shows, all 307 subjects, in hrmaster_rows.json. Its T-CODE MASTER link column is MASTER here: it opens the Pulse report(s)
of the subject, from any department. The hidden columns (MICRO FUNCTION, the same text as FUNCTION; MAKER CHECKER; GAP REPORT; Y&N) are left out.

Page /hr-master, data /api/v1/hr-master, table = the commandant grid (cmdnav/grid.js). The last value of a row is its list of reports: a
report code (rpt.report), or the path of a library link (/reports/dynamic/<id>, /masters/view/<code>). Name and address are read from the
live catalog on every call; a report that is gone, or that the caller may not open, is not shown. To link a new report, add it to its row: only the
subject's own report, not a wider or similar one (user, 29-Dec-2026).

The link is the Retail Support copy of the report: its entry in DEPT STRUCTURE > the folder of the row's SUB DEPARTMENT, sub-folders included
(user, 29-Dec-2026; filed by deploy/copy_hr_master_reports_to_sub_dept.sql). A report with no entry there links to the report itself."""
import json
import os

from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..iam.context import Ctx
from ..iam.private import report_ok
from ..web import require
from . import bi, cmdnav
from . import reports as lib

router = APIRouter(prefix="/api/v1/hr-master")
VIEW = require("reports.view")
TREE, FOLDER = "custom:retailsupport", "MASTER"
CODE, NAME, PAGE = "rs-hr-master", "HR MASTER", "/hr-master"
KEYS = ["sn", "rpt_no", "dept", "sub", "func", "owner", "co_owner", "super_owner", "subject"]
with open(os.path.join(os.path.dirname(__file__), "hrmaster_rows.json"), encoding="utf-8") as _fh:
    ROWS = json.load(_fh)
DYN, MST, LIVE = "/reports/dynamic/", "/masters/view/", "https://v2pulse.v2retail.com"


def _targets(cur, ctx):
    """{reference: {name, url}} of every report in ROWS the caller may open."""
    refs = {x for r in ROWS for x in r[-1]}
    codes = [x for x in refs if not x.startswith("/")]
    out = {}
    cur.execute("select code, name, kind, url, audience_roles from rpt.report where code = any(%s) and status = 'live'", (codes,))
    for r in cur.fetchall():
        if lib._roles_ok(r["audience_roles"], ctx) and report_ok(r["code"], ctx):
            out[r["code"]] = {"name": r["name"], "url": lib.pulse_url(r["url"]) if r["kind"] == "link" and r["url"] else "/reports/view/%s" % r["code"]}
    cur.execute("select code, name, audience_roles from mst.master where code = any(%s) and status = 'live'",
                ([x[len(MST):] for x in refs if x.startswith(MST)],))
    for r in cur.fetchall():
        if lib._roles_ok(r["audience_roles"], ctx, "masters"):
            out[MST + r["code"]] = {"name": r["name"], "url": MST + r["code"]}
    cur.execute("select r.id::text rid, r.name rname, r.audience_roles raud, d.* from bi.report r join bi.dataset d on d.code = r.dataset_code"
                " where r.id::text = any(%s) and r.visibility <> 'personal' and r.status = 'published'", ([x[len(DYN):] for x in refs if x.startswith(DYN)],))
    for r in cur.fetchall():
        if (ctx.can("reports.design") or not r["raud"] or set(r["raud"]) & set(ctx.roles)) and bi._dataset_visible(r, ctx):
            out[DYN + r["rid"]] = {"name": r["rname"], "url": DYN + r["rid"]}
    return out


def _copies(cur, ctx):
    """{(sub department, reference): (folder id, folder path)} of the entries in Retail Support > DEPT STRUCTURE the caller sees."""
    folders, items = lib._load_tree(cur, TREE, ctx)
    by = {str(f["id"]): f for f in folders}
    top = next((k for k, f in by.items() if f["name"] == "DEPT STRUCTURE" and not f["parent_id"]), None)
    dept = {}   # folder id: its sub department. "02-RETAIL PLANNING - TURNAROUND" is RETAIL PLANNING
    for k, f in by.items():
        if top and str(f["parent_id"]) == top:
            name = f["name"].split("-", 1)[-1].strip()
            dept[k] = next((s for s in {r[3] for r in ROWS} if name == s or name.startswith(s + " - ")), None)
    out = {}
    for i in items:
        if i["folder_id"] not in by:
            continue
        ids = [x for x in by[i["folder_id"]]["path"].strip("/").split("/") if x in by]
        sub = dept.get(ids[1]) if len(ids) > 1 else None
        if not sub:
            continue
        refs = [(i.get("report") or {}).get("code")]
        if i.get("master"):
            refs.append(MST + i["master"]["code"])
        if i.get("url"):
            refs.append(i["url"].split("?")[0].replace(LIVE, "", 1))
        for x in filter(None, refs):
            old = out.get((sub, x))
            if not old or len(ids) < old[2]:   # filed twice: the entry nearest to the department folder
                out[sub, x] = (i["folder_id"], " › ".join(by[y]["name"] for y in ids[1:]), len(ids))
    return out


def _link(sub, x, to, copies):
    c = copies.get((sub, x))
    if not c:
        return to[x]
    url = to[x]["url"]
    if url.startswith(DYN):   # a dashboard shows the folder it was opened from in its path (theme/overrides.js)
        url += ("&" if "?" in url else "?") + "folder=" + c[0]
    return {"name": to[x]["name"], "url": url, "folder": "Retail Support › " + c[1]}


@router.get("")
def sheet_rows(ctx: Ctx = Depends(VIEW)):
    if not lib.can_see_tree(ctx, TREE):
        raise HTTPException(403, "You cannot see this report.")
    with db.tx() as cur:
        to, copies = _targets(cur, ctx), _copies(cur, ctx)
    return {"sheet": NAME, "sheets": [NAME], "title": "SUBJECT WISE", "rows": [dict(zip(KEYS, r), links=[_link(r[3], x, to, copies) for x in r[-1] if x in to]) for r in ROWS]}


# The columns of the page (hrmaster/app.js), for the Excel file: see cmdnav.XL_COLS
XL_COLS = {"sn": ("", "S.NO", 7, "n"), "rpt_no": ("", "RPT NO", 9, "c"), "dept": ("", "DEPT", 17, "c"), "sub": ("", "SUB DEPARTMENT", 21, "c"),
           "func": ("", "FUNCTION", 27, "c"), "owner": ("", "OWNER", 19, "c"), "co_owner": ("", "SECONDARY OWNER", 19, "c"),
           "super_owner": ("", "SUPER OWNER", 17, "c"), "subject": ("", "SUBJECT", 73, "name"), "links": ("", "MASTER", 16, "r")}


@router.get("/export")
def export(rows: str = "", cols: str = "", ctx: Ctx = Depends(VIEW)):
    """Excel of the page as shown: same gate and same reports as the page."""
    return cmdnav.export_file(sheet_rows(ctx), rows, cols, XL_COLS, "SUBJECT_WISE")


def seed(cur):
    """The report in Retail Support > MASTER (idempotent)."""
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                " values (%s,%s,%s,'department','HR','Data Platform','link',%s,%s,'report_detail') on conflict (code) do nothing",
                (CODE, NAME, "HR mother dashboard, subject wise (HR MASTER sheet of the Retail Support mother dashboard): sub department, function, owners and "
                 "subject; MASTER opens the subject's report in Pulse, from any department.", PAGE, ["HR", "MASTER", "NAVIGATION"]))
    cur.execute("select id from rpt.report where code = %s", (CODE,))
    rid = cur.fetchone()["id"]
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and name = %s and not is_archived"
                " order by created_at limit 1", (TREE, FOLDER))
    f = cur.fetchone()
    if not f:
        return
    cur.execute("select 1 from nav.item i join nav.folder g on g.id = i.folder_id where g.tree = %s and not g.is_archived and i.report_id = %s", (TREE, rid))
    if not cur.fetchone():
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,10)", (f["id"], rid))
