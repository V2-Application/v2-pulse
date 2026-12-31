"""Retail Support tab (Reports > Retail Support, tree custom:retailsupport): the 15 Audit folders, in the Audit order (15-Dec-2026, user:
"retail planning move outside from retail operations as a retail support ... create with 15 folders as audit same sequence").

- FOLDERS: the 15 top-level folders, the same names and order as Audit (sopchk AUDX top=), sort_order 1..15.
- The Retail Planning content (LAYOUT, MRST-GEN-ART, ST FLR FIX DETAILS, TEST) is not here: it is its own department, Reports >
  Retail Planning (rp_dept.py, 15-Dec-2026), which also takes it from this tab's PLANNING where an earlier version put it.
- The earlier layout of this tab (the Retail Operations subjects, rs_subjects of 15-Dec-2026 morning) is folded in: FOLD maps an old
  top-level folder to the new one it goes into (its reports and sub-folders; same-named sub-folders merged); the numbered team folders
  (01-PAN INDIA SUPPORT ... 12-RETAIL LOGISTICS) go under DEPT STRUCTURE; any other old subject folder goes under REPORTS with
  its contents, or is deleted when nothing is in it. Folders not listed here (added later by an admin) are left alone.
- Gap reports are filed in REPORTS > GAP RPT, as Audit files them.
- The Retail Support Dashboard link (/retail-support-dashboard) sits in REVIEW SCORE CARD, as the Audit Cockpit does in Audit.

Runs at every start after the Retail Operations seeds (ro_subjects), before rp_dept and the packs; idempotent. Does nothing until
the Retail Support tree exists (deploy/add_retail_support_tree.sql)."""
import uuid

from . import ro_subjects as ro

TREE = "custom:retailsupport"
FOLDERS = ["MASTER", "PLANNING", "PROJECT", "TASK TRACKER", "ISSUE TRACKER", "HR", "Y/N", "SOP", "MAKER/CHECKER", "T_CODE",
           "RESOLUTION TRACKER", "REPORT FORMATS", "REVIEW SCORE CARD", "SUB DEPT", "DEPT STRUCTURE"]
DASH_IN, DASH_PAGE, DASH_TITLE = "REVIEW SCORE CARD", "/retail-support-dashboard", "Retail Support Dashboard"
TEAMS_IN = "DEPT STRUCTURE"
# 31-Dec-2026 (V64150): REPORT FORMATS is called REPORTS in this tab only (Audit, L & D and Retail Planning keep the standard name, FOLDERS)
OLD_NAME, OTHERS_IN, GAP_IN, RO_GAPS = "REPORT FORMATS", "REPORTS", "GAP RPT", "GAP REPORTS"
# old top-level folder of this tab -> new folder it is folded into
FOLD = {
    "RETAIL SUPPORT DASHBOARD": "REVIEW SCORE CARD",
    "ABP (ANNUAL BUSINESS PLAN)": "PLANNING",
    "RETAIL PLANNING": "PLANNING",
    "MASTERS": "MASTER",
    "T-CODE": "T_CODE",
    "REPORT FORMATS": "REPORTS",
    "YES/NO": "Y/N",
    "PROJECT TRACKER": "PROJECT",
    "SCORE-CARD": "REVIEW SCORE CARD",
    "SUB-DEPT": "SUB DEPT",
    "ALL RETAIL SUPPORT": "DEPT STRUCTURE",
}
# the numbered team folders (deploy/add_retail_support_tree.sql), at the top or one level down
TEAMS = ["01-PAN INDIA SUPPORT", "01-PAN INDIA SUPPORT (KHUSHAL KUMAR)", "02-RETAIL PLANNING - TURNAROUND", "02-RETAIL-SUPPORT",
         "02-ZONAL SUPPORT", "03-RETAIL HR", "04-CLUSTER SUPPORT", "04-RETAIL NSO", "05-RETAIL SUPPORT", "06-RETAIL FINANCE",
         "07-RETAIL ADMIN", "08-RETAIL I.T", "09-RETAIL INVENTORY", "10-RETAIL ALLOCATION", "11-RETAIL MARKETING", "12-RETAIL LOGISTICS"]
# the other Retail Operations subjects this tab had at the top: under REPORT FORMATS when they hold anything, else deleted
# (GAP REPORTS is merged into REPORT FORMATS > GAP RPT)
OLD_SUBJECTS = ["GAP REPORTS", "STORE NAVIGATION", "INVENTORY", "ADMIN", "AUDIT", "FINANCE", "SCM", "IT", "RETAIL", "MRKT", "B&M",
                "INCUBATION", "REFURBISHMENT TRACKER", "FLR-OPS (0001)", "DC-OPS (0002)", "HUB-OPS", "BAY WISE VIDEO REVIEW",
                "C ART REPORT REVIEW", "ALLOCATION REPORT REVIEW", "GRT", "BOOK FOLD", "DPN", "GND TRACKER"]


DEPT_CODE, DEPT_NAME = "RETAIL_SUPPORT", "Retail Support"


def ensure_department(cur):
    """The Retail Support functional department (30-Dec-2026, user: "if this is not department please create this department"), so
    people and scope can be assigned to it. Created once; sync/hr.py DEPARTMENTS keeps it. Which HRMS departments belong to it is
    the admins' choice (Administration > departments), never changed here. Its Reports tree is this one (reports.DEPT_TREES)."""
    cur.execute("select id, path from iam.org_node where node_type = 'dept_root' limit 1")
    root = cur.fetchone()
    if not root:
        return
    did = uuid.uuid4()
    cur.execute("insert into iam.org_node (id, node_type, code, name, parent_id, path, source) values (%s,'dept',%s,%s,%s,%s,'sync')"
                " on conflict (node_type, code) do nothing", (did, DEPT_CODE, DEPT_NAME, root["id"], "%s%s/" % (root["path"], did)))


def _top(cur, name, sort_order):
    f = ro._child(cur, None, name, TREE)
    if f:
        cur.execute("update nav.folder set sort_order = %s where id = %s and sort_order is distinct from %s", (sort_order, f["id"], sort_order))
        return f
    fid = uuid.uuid4()
    cur.execute("insert into nav.folder (id, section, tree, name, description, path, sort_order) values (%s,'reports',%s,%s,'',%s,%s)"
                " returning id, path", (fid, TREE, name, "/%s/" % fid, sort_order))
    return cur.fetchone()


def _into(cur, src, name, dst):
    """Folder src (named name, with everything in it) goes under dst; merged into a same-named folder already there."""
    same = ro._child(cur, dst["id"], name, TREE)
    if same and same["id"] != src["id"]:
        ro._merge(cur, src, same, TREE)
    elif not same:
        ro._move(cur, src, dst)


def _has_items(cur, f):
    cur.execute("select exists (select 1 from nav.item i join nav.folder k on k.id = i.folder_id where k.path like %s || '%%')", (f["path"],))
    return cur.fetchone()["exists"]


def _sub(cur, parent, name):
    """Folder name under parent (this tree), created when missing."""
    f = ro._child(cur, parent["id"], name, TREE)
    if f:
        return f
    fid = uuid.uuid4()
    cur.execute("insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order) values (%s,'reports',%s,%s,%s,'',%s,10)"
                " returning id, path", (fid, TREE, parent["id"], name, "%s%s/" % (parent["path"], fid)))
    return cur.fetchone()


def seed(cur, rid=None):
    cur.execute("select 1 from nav.tree_name where section = 'reports' and tree = %s", (TREE,))
    if not cur.fetchone():
        return
    was = ro._child(cur, None, OLD_NAME, TREE)
    if was and not ro._child(cur, None, OTHERS_IN, TREE):   # renamed in place: same folder, same links to it
        cur.execute("update nav.folder set name = %s, updated_at = now() where id = %s", (OTHERS_IN, was["id"]))
    names = [OTHERS_IN if name == OLD_NAME else name for name in FOLDERS]
    top = {name: _top(cur, name, n + 1) for n, name in enumerate(names)}
    for old, new in FOLD.items():
        src = ro._child(cur, None, old, TREE)
        if src and src["id"] != top[new]["id"]:
            ro._merge(cur, src, top[new], TREE)
    # team folders: from the top level or from under any top-level folder, into DEPT STRUCTURE
    teams = top[TEAMS_IN]
    for name in TEAMS:
        cur.execute("select f.id, f.name, f.path from nav.folder f left join nav.folder p on p.id = f.parent_id"
                    " where f.tree = %s and f.section = 'reports' and not f.is_archived and lower(f.name) = lower(%s)"
                    " and (f.parent_id is null or (p.parent_id is null and p.id <> %s)) order by f.created_at",
                    (TREE, name, teams["id"]))
        for src in cur.fetchall():
            _into(cur, src, name, teams)
    for name in OLD_SUBJECTS:
        src = ro._child(cur, None, name, TREE)
        if not src:
            continue
        if name == RO_GAPS:
            ro._merge(cur, src, _sub(cur, top[OTHERS_IN], GAP_IN), TREE)   # gap reports with the others in REPORTS > GAP RPT, as Audit files them
        elif _has_items(cur, src):
            _into(cur, src, name, top[OTHERS_IN])
        else:
            cur.execute("delete from nav.folder where id = %s", (src["id"],))
    # the Retail Support Dashboard link, first in REVIEW SCORE CARD
    dash = top[DASH_IN]
    cur.execute("select id from nav.item where folder_id = %s and kind = 'link' and url = %s order by created_at", (dash["id"], DASH_PAGE))
    its = cur.fetchall()
    if its:
        cur.execute("update nav.item set title = %s, sort_order = 0 where id = %s", (DASH_TITLE, its[0]["id"]))
        for extra in its[1:]:
            cur.execute("delete from nav.item where id = %s", (extra["id"],))
    else:
        cur.execute("insert into nav.item (folder_id, kind, url, title, sort_order) values (%s,'link',%s,%s,0)", (dash["id"], DASH_PAGE, DASH_TITLE))
    # Retail Support reports moved to the Retail Ops design (rs_live.py): their library entries open the new pages
    from . import rs_manpower, rs_recruit
    rs_manpower.seed(cur, rid)
    rs_recruit.seed(cur, rid)
    from . import rs_xpack   # the MIS-explorer reports (FBCJ, attrition, gender, SM-ASM, BGV, space vs sale) - 15-Dec-2026
    rs_xpack.seed(cur, rid)
    # (the Retail Support one-liners, rs_oneliners.py, seed after the deploy scripts: seed.run - those reset the Detailed entries' urls)
