"""Retail Support tab (Reports > Retail Support, tree custom:retailsupport): the 15 Audit folders, in the Audit order (15-Dec-2026, user:
"retail planning move outside from retail operations as a retail support ... create with 15 folders as audit same sequence").

- FOLDERS: the 15 top-level folders, the same names and order as Audit (sopchk AUDX top=), sort_order 1..15.
- Retail Operations > RETAIL PLANNING (LAYOUT, MRST-GEN-ART, ST FLR FIX DETAILS, TEST, with their reports) becomes Retail Support > PLANNING:
  the folder itself moves to this tree and is renamed, so its id (layout_folders.py) and every report link in it stay as they are.
- The earlier layout of this tab (the Retail Operations subjects, rs_subjects of 15-Dec-2026 morning) is folded in: FOLD maps an old
  top-level folder to the new one it goes into (its reports and sub-folders; same-named sub-folders merged); the numbered team folders
  (01-PAN INDIA SUPPORT ... 12-RETAIL LOGISTICS) go under DEPT STRUCTURE; any other old subject folder goes under REPORT FORMATS with
  its contents, or is deleted when nothing is in it. Folders not listed here (added later by an admin) are left alone.
- ST FLR FIX DETAILS gap reports: Retail Operations > GAP REPORTS > ST FLR FIX DETAILS moves to REPORT FORMATS > GAP RPT, as Audit files
  its gap reports.
- The Retail Support Dashboard link (/retail-support-dashboard) sits in REVIEW SCORE CARD, as the Audit Cockpit does in Audit.

Runs at every start after the Retail Operations seeds (ro_subjects) and before the packs (sopchk: ST FLR FIX DETAILS files into
PLANNING here); idempotent. Does nothing until the Retail Support tree exists (deploy/add_retail_support_tree.sql)."""
import uuid

from . import ro_subjects as ro

TREE = "custom:retailsupport"
FOLDERS = ["MASTER", "PLANNING", "PROJECT", "TASK TRACKER", "ISSUE TRACKER", "HR", "Y/N", "SOP", "MAKER/CHECKER", "T_CODE",
           "RESOLUTION TRACKER", "REPORT FORMATS", "REVIEW SCORE CARD", "SUB DEPT", "DEPT STRUCTURE"]
RO_TREE, RO_FOLDER, PLANNING = "dept:RETAIL_OPS", "RETAIL PLANNING", "PLANNING"
DASH_IN, DASH_PAGE, DASH_TITLE = "REVIEW SCORE CARD", "/retail-support-dashboard", "Retail Support Dashboard"
TEAMS_IN = "DEPT STRUCTURE"
OTHERS_IN, GAP_IN, RO_GAPS = "REPORT FORMATS", "GAP RPT", "GAP REPORTS"
# old top-level folder of this tab -> new folder it is folded into
FOLD = {
    "RETAIL SUPPORT DASHBOARD": "REVIEW SCORE CARD",
    "ABP (ANNUAL BUSINESS PLAN)": "PLANNING",
    "RETAIL PLANNING": "PLANNING",
    "MASTERS": "MASTER",
    "T-CODE": "T_CODE",
    "REPORTS": "REPORT FORMATS",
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


def _from_ro(cur, names, parent, name):
    """Retail Operations folder at path names moves here as name under parent (None = top level): the same folder rows, so ids and
    report links are kept. When that folder is already here, whatever is left in (or made again in) the old one is merged into it."""
    src = ro._at(cur, names, RO_TREE)
    if not src:
        return
    dst = ro._child(cur, parent["id"] if parent else None, name, TREE)
    # renamed first (a same-named folder may be here already), then the whole subtree changes tree, then it is re-parented
    cur.execute("update nav.folder set name = %s where id = %s", ("%s %s" % (name, src["id"]) if dst else name, src["id"]))
    cur.execute("update nav.folder set tree = %s, updated_at = now() where tree = %s and path like %s || '%%'", (TREE, RO_TREE, src["path"]))
    if parent:
        ro._move(cur, src, parent)
        src = {"id": src["id"], "path": "%s%s/" % (parent["path"], src["id"])}
    if dst:
        ro._merge(cur, src, dst, TREE)   # reports and sub-folders into the folder here (same-named ones merged), the old one deleted

def seed(cur, rid=None):
    cur.execute("select 1 from nav.tree_name where section = 'reports' and tree = %s", (TREE,))
    if not cur.fetchone():
        return
    _from_ro(cur, [RO_FOLDER], None, PLANNING)   # before PLANNING is made here, so the moved folder keeps its id (layout_folders.py)
    top = {name: _top(cur, name, n + 1) for n, name in enumerate(FOLDERS)}
    gap = _sub(cur, top[OTHERS_IN], GAP_IN)
    _from_ro(cur, [RO_GAPS, "ST FLR FIX DETAILS"], gap, "ST FLR FIX DETAILS")   # its gap reports (sopchk stfx GAP folder)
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
            ro._merge(cur, src, gap, TREE)   # gap reports with the others in REPORT FORMATS > GAP RPT, as Audit files them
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
