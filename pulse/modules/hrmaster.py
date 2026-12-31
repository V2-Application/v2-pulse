"""HR MASTER (29-Dec-2026, V64150): Reports > Retail Support > MASTER.

The HR MASTER sheet ("HR MOTHER DASH BOARD - SUBJECT WISE - RPT HL") of RETAIL_SUPPORT_FUNCTION_WISE_MOTHER_DASHBOARD_UPDATED (4).xlsx: the
columns the sheet shows, all 307 subjects, in hrmaster_rows.json. Its T-CODE MASTER link column is MASTER here: it opens the Pulse report(s)
of the subject, from any department. The hidden columns (MICRO FUNCTION, the same text as FUNCTION; MAKER CHECKER; GAP REPORT; Y&N) are left out.

Page /hr-master, data /api/v1/hr-master, table = the commandant grid (cmdnav/grid.js). The last value of a row is its list of reports: a
report code (rpt.report), or the path of a library link (/reports/dynamic/<id>, /masters/view/<code>). Name and address are read from the
live catalog on every call; a report that is gone, or that the caller may not open, is not shown. To link a new report, add it to its row: only the
subject's own report, not a wider or similar one (user, 29-Dec-2026).

The link is the Retail Support copy of the report: its entry in DEPT STRUCTURE > the folder of the row's SUB DEPARTMENT, sub-folders included
(user, 29-Dec-2026; filed by deploy/copy_hr_master_reports_to_sub_dept.sql). A report with no entry there links to the report itself.
<report code>#<SHEET> opens that tab of the report's page, for a subject that is one tab of it (offer letter hold = hr-offer-not-join#HOLD).
A subject with more than one report opens the folder of its reports, no list of reports to pick from (user, 31-Dec-2026)."""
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
# 31-Dec-2026 (user): reports that showed no data are not linked, and their Retail Support entries are hidden (deploy/hide_hr_master_empty_reports.sql,
# which also says how to bring them back). The originals in the other departments stay as they are. Take a reference out of here to link it again.
EMPTY = {
    "bankshort-store-wise", "alc-cm05", "mancost-oneliner", "mancost-dashboard", "fixbgt-oneliner", "fixbgt-flr-subdiv", "dash-carry-bag-consumption",
    "rocard-v01-store", "rocard-v01prod-store", "rocard-stock0017-store", "bci-nbc", "bci-wbc", "bci-billing",
    "/reports/dynamic/65d4175d-509e-4004-b3b8-cda21f206a2f",   # Rent report
    "/reports/dynamic/5975aa64-5f1f-4c6a-b83d-d3a310ea74bd",   # CASH SALES NOT POSTED
    "/reports/dynamic/e58f4eb1-9083-4333-abb2-95d75ed8d4ef",   # 3.1-AXAPTA VS SAP-SALE-RPT
    "/reports/dynamic/06a53ea8-feb9-4627-8bcd-e2d26474ce08",   # 3.1-AXAPTA VS SAP-SALE-RPT - GAPS ONLY
    "/reports/dynamic/bd429392-d7f3-40de-92f2-c6670dd1de68",   # 3.2-MOP VS SAP-SALE-RPT
    "/reports/dynamic/9d6425a2-8e50-4870-9bcb-faa917464c83",   # 3.2-MOP VS SAP-SALE-RPT - GAPS ONLY
    "/reports/dynamic/ae82434f-1e9d-56d6-8408-834f5e10e661",   # LDD GAP REPORT
}
DYN, MST, LIVE = "/reports/dynamic/", "/masters/view/", "https://v2pulse.v2retail.com"


def _copy(x):
    """Reference of a report's own Retail Support copy (deploy/add_hr_master_report_copies.sql): code rs-<code>."""
    return MST + "rs-" + x[len(MST):] if x.startswith(MST) else "rs-" + x


def _targets(cur, ctx, rows=None):
    """{reference: {name, url}} of every report in ROWS (or of the references given), and of its Retail Support copy, the caller may open."""
    rows = rows or {x for r in ROWS for x in r[-1]}
    tabs = {x for x in rows if "#" in x}
    refs = {x.split("#")[0] for x in rows}
    refs |= {_copy(x) for x in refs if not x.startswith("/") or x.startswith(MST)}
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
    for x in tabs:
        code, sheet = x.split("#")
        if code in out:
            out[x] = {"name": "%s - %s" % (out[code]["name"], sheet), "url": "%s?sheet=%s" % (out[code]["url"].split("?")[0], sheet)}
    return out


def _copies(cur, ctx):
    """{(sub department, reference): (folder id, folder path)} of the entries in Retail Support > DEPT STRUCTURE the caller sees,
    and under "folders" what each folder there holds."""
    folders, items = lib._load_tree(cur, TREE, ctx)
    # a report filed as a link to its page (deploy/add_hr_master_report_folders.sql): address -> report code
    cur.execute("select code, url from rpt.report where kind = 'link' and status = 'live' and url is not null and code = any(%s)",
                ([x for x in {x for r in ROWS for x in r[-1]} if not x.startswith("/")],))
    page = {lib.pulse_url(r["url"]): r["code"] for r in cur.fetchall()}
    by = {str(f["id"]): f for f in folders}
    top = next((k for k, f in by.items() if f["name"] == "DEPT STRUCTURE" and not f["parent_id"]), None)
    dept = {}   # folder id: its sub department. "02-RETAIL PLANNING - TURNAROUND" is RETAIL PLANNING
    for k, f in by.items():
        if top and str(f["parent_id"]) == top:
            name = f["name"].split("-", 1)[-1].strip()
            dept[k] = next((s for s in {r[3] for r in ROWS} if name == s or name.startswith(s + " - ")), None)
    out, held = {}, {}   # held: {folder id: its sub department, name and own reports}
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
            refs += [i["url"].split("?")[0].replace(LIVE, "", 1), page.get(i["url"])]
        h = held.setdefault(i["folder_id"], {"sub": sub, "name": by[i["folder_id"]]["name"], "refs": set()})
        for x in list(filter(None, refs)):   # a copy stands for its original too
            if x.startswith("rs-") or x.startswith(MST + "rs-"):
                refs.append(x.replace("rs-", "", 1))
        for x in filter(None, refs):
            h["refs"].add(x)
            old = out.get((sub, x))
            if not old or len(ids) < old[2]:   # filed twice: the entry nearest to the department folder
                out[sub, x] = (i["folder_id"], " › ".join(by[y]["name"] for y in ids[1:]), len(ids))
    out["folders"] = held
    return out


def _link(sub, x, to, copies):
    if _copy(x) in to and (sub, _copy(x)) in copies:   # its own copy in the sub department's folder
        x = _copy(x)
    c = copies.get((sub, x))
    if not c:
        return to[x]
    url = to[x]["url"]
    if url.startswith(DYN):   # a dashboard shows the folder it was opened from in its path (theme/overrides.js)
        url += ("&" if "?" in url else "?") + "folder=" + c[0]
    return {"name": to[x]["name"], "url": url, "folder": "Retail Support › " + c[1]}


def _folder(sub, subject, refs, copies):
    """Library address of the Retail Support folder of a subject's reports: the folder with all of them and the fewest others, made per subject
    by deploy/add_hr_master_report_folders.sql; None (the page lists the reports) when no folder has them all."""
    fit = [(len(f["refs"]), f["name"].upper() != " ".join(subject.split()).upper(), k) for k, f in copies["folders"].items()
           if f["sub"] == sub and f["refs"].issuperset(refs)] if len(refs) > 1 else []
    return "/reports?tree=%s&folder=%s" % (TREE, min(fit)[2]) if fit else None


def _row(r, to, copies):
    refs = [x for x in r[-1] if x in to and x not in EMPTY]
    return dict(zip(KEYS, r), links=[_link(r[3], x, to, copies) for x in refs], links_folder=_folder(r[3], r[8], refs, copies))


@router.get("")
def sheet_rows(ctx: Ctx = Depends(VIEW)):
    if not lib.can_see_tree(ctx, TREE):
        raise HTTPException(403, "You cannot see this report.")
    with db.tx() as cur:
        to, copies = _targets(cur, ctx), _copies(cur, ctx)
    return {"sheet": NAME, "sheets": [NAME], "title": "SUBJECT WISE", "rows": [_row(r, to, copies) for r in ROWS]}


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
