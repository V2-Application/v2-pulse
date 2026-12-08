"""Retail Operations navigation (/retail-ops-nav): the department's reports in the layout of ALL DEPT NAVIGATION AS PER RAM SIR.xlsb.

One row per subject, four cells per row: ONE-LINER (report, gap) and DETAIL REPORT (report, gap). A cell is a list of rpt.report code
patterns (SQL LIKE; a leading '!' excludes), resolved against the live catalog on every call, so a report seeded later shows up in its cell
with no change here. A cell with no matching report shows "Not available". A new report goes into SUBJECTS, nothing else.
The page is linked from Retail Operations > 00. RETAIL OPS NAVIGATION (seeded here). Gate: permission reports.view."""
from fastapi import APIRouter, Depends

from .. import db
from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/retail-ops-nav")
VIEW = require("reports.view")
DEPARTMENT = "RETAIL OPERATIONS"
TREE_CODE = "RETAIL_OPS"
FOLDER = "00. RETAIL OPS NAVIGATION"
PAGE = "/retail-ops-nav"

_PLANS = ["annplan", "mancost", "powerfuel", "rentplan", "travelplan"]
_KARMA_YN = ["karma-sm-%", "karma-asm-%", "karma-fm-%", "karma-lobm-%"]

# (subject, one-liner report, one-liner gap, detail report, detail gap)
SUBJECTS = [
    ("ALL RETAIL OPS", ["navsheet-navigation"], [], ["navsheet-reports", "navsheet-departments"], ["navsheet-gaprpt"]),
    ("PLANNING", ["%s-oneliner" % p for p in _PLANS] + ["%s-dashboard" % p for p in _PLANS] + ["travelplan-summary"], [],
     ["%s-%s" % (p, s) for p in _PLANS for s in ("zone", "region", "cluster", "plan", "sales", "festival", "ho")] + ["navsheet-abp"], []),
    ("HR", ["seat-dashboard", "esic-dashboard"], ["uan-dashboard"], ["seat-%", "esic-master", "uan-master", "!seat-dashboard"], []),
    ("MASTERS", ["artmst-dashboard", "plng-dashboard", "sis-dashboard", "lysp-dashboard"], [],
     ["artmst-%", "plng-%", "sis-%", "lysp-%", "store", "store-hierarchy", "store-location", "store-assignment", "navsheet-masters",
      "!%-dashboard"], []),
    ("SCORE-CARD", ["navsheet-zm-ops", "navsheet-rm-ops", "navsheet-cm-ops"], [], ["navsheet-store-dash"], []),
    ("YES-NO", [k.replace("%", "summary") for k in _KARMA_YN] + [k.replace("%", "dashboard") for k in _KARMA_YN], [],
     [k.replace("%", "detail") for k in _KARMA_YN] + ["navsheet-yesno"], []),
    ("PROJECT-TRACKER", [], [], ["navsheet-project"], []),
    ("SOP", ["karma-sop-summary", "karma-sop-dashboard"], [], ["karma-sop-detail", "somps-%"], []),
    ("RESOLUTION TRACKER", [], [], [], []),
    ("T-CODE-MASTER", [], [], ["navsheet-tcode"], []),
    ("MAKER-CHECKER", [], [], ["navsheet-makerchecker", "navsheet-store-nav"], []),
    ("SUB-DEPT", [], [], ["navsheet-departments"], []),
    ("TASK-TRACKER", [], [], [], []),
    ("GAP RELEASE VS WORKING", [], ["gapstatus-dashboard", "gapstatus-zone", "gapstatus-region", "gapstatus-cluster"], [], ["gapstatus-store"]),
]
CELLS = ["oneliner_report", "oneliner_gap", "detail_report", "detail_gap"]


def _resolve(cur, patterns):
    inc = [p for p in patterns if not p.startswith("!")]
    exc = [p[1:] for p in patterns if p.startswith("!")]
    if not inc:
        return []
    cur.execute("select code, name, kind, query_code, url from rpt.report where code like any(%s) and not (code like any(%s))"
                " order by array_position(%s::text[], code), name", (inc, exc or ["\x01"], inc))
    out = []
    for r in cur.fetchall():
        url = r["url"] if r["kind"] == "link" and r["url"] else "/reports/view/%s" % r["code"]
        out.append({"code": r["code"], "name": r["name"], "url": url})
    return out


@router.get("")
def matrix(ctx: Ctx = Depends(VIEW)):
    with db.tx() as cur:
        rows = []
        for n, (subject, *cells) in enumerate(SUBJECTS, 1):
            rows.append(dict(sn=n, department=DEPARTMENT, subject=subject, **{k: _resolve(cur, c) for k, c in zip(CELLS, cells)}))
    return {"department": DEPARTMENT, "rows": rows}


def seed(cur, rid=None):
    """A top folder in the Retail Operations tab holding one link to the navigation page (idempotent)."""
    cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = %s", (TREE_CODE,))
    if not cur.fetchone():
        return
    tree = "dept:" + TREE_CODE
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and lower(name) = lower(%s)"
                " and not is_archived", (tree, FOLDER))
    f = cur.fetchone()
    if f:
        fid = f["id"]
    else:
        cur.execute("insert into nav.folder (tree, name, description, path, sort_order) values (%s,%s,%s,'/',0) returning id",
                    (tree, FOLDER, "Retail Operations reports by subject: one-liner and detail, report and gap."))
        fid = cur.fetchone()["id"]
        cur.execute("update nav.folder set path = '/' || id || '/' where id = %s", (fid,))
    title = "Retail Operations navigation — One liner"   # no "gap" in it, or the library files it under Gap
    cur.execute("select id from nav.item where folder_id = %s and kind = 'link' and url = %s", (fid, PAGE))
    it = cur.fetchone()
    if it:
        cur.execute("update nav.item set title = %s where id = %s", (title, it["id"]))
    else:
        cur.execute("insert into nav.item (folder_id, kind, url, title, sort_order) values (%s,'link',%s,%s,10)", (fid, PAGE, title))
    seed_dashboard(cur)
    # Library matrix column for reports whose name does not say it (a column an admin set in Admin > Reports catalog is kept):
    # the store TD/MTD summaries and dashboards are the one liner of their checklist; gap status by zone / region / cluster is the gap one liner.
    for col, pats in MATRIX_FIX:
        cur.execute("update rpt.report set matrix = %s where matrix is null and code like any(%s)", (col, pats))


MATRIX_FIX = [
    ("report_one", ["karma-%-summary", "karma-%-dashboard"]),
    ("report_detail", ["karma-%-detail"]),
    ("gap_one", ["gapstatus-dashboard", "gapstatus-zone", "gapstatus-region", "gapstatus-cluster"]),
    ("gap_detail", ["gapstatus-store"]),
]


DASH_FOLDER = "RETAIL OPS DASHBOARD"
DASH_PAGE = "/retail-ops-dashboard"


def seed_dashboard(cur):
    """2026-12-04: the Retail Ops Dashboard (/retail-ops-dashboard: a card per Retail Ops report) in its own folder, first in the
    Retail Operations tab (sort_order 0; the subject folders of ro_subjects are 1..n). Idempotent; not in ro_subjects MOVES, so it stays on top."""
    tree = "dept:" + TREE_CODE
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and lower(name) = lower(%s)"
                " and not is_archived", (tree, DASH_FOLDER))
    f = cur.fetchone()
    if f:
        fid = f["id"]
        cur.execute("update nav.folder set sort_order = 0 where id = %s", (fid,))
    else:
        cur.execute("insert into nav.folder (tree, name, description, path, sort_order) values (%s,%s,%s,'/',0) returning id",
                    (tree, DASH_FOLDER, "One page: the main figures of every Retail Operations report, with drill-down to the full report."))
        fid = cur.fetchone()["id"]
        cur.execute("update nav.folder set path = '/' || id || '/' where id = %s", (fid,))
    title = "Retail Ops Dashboard"
    cur.execute("select id from nav.item where folder_id = %s and kind = 'link' and url = %s", (fid, DASH_PAGE))
    it = cur.fetchone()
    if it:
        cur.execute("update nav.item set title = %s where id = %s", (title, it["id"]))
    else:
        cur.execute("insert into nav.item (folder_id, kind, url, title, sort_order) values (%s,'link',%s,%s,10)", (fid, DASH_PAGE, title))
