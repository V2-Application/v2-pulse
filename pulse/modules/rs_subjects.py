"""Retail Support tab (Reports > Retail Support, tree custom:retailsupport): the same hierarchy as the Retail Operations tab (15-Dec-2026,
user: "use same hierarchy in retail support reports as a retail operations reports", and the numbered team folders are kept, one level down).

- RETAIL SUPPORT DASHBOARD first (sort_order 0), holding one link to /retail-support-dashboard, like RETAIL OPS DASHBOARD.
- Then the Retail Operations subject folders, in the Retail Operations order (ro_subjects.SUBJECTS); ALL RETAIL OPS is ALL RETAIL SUPPORT here.
- Each numbered team folder (01-PAN INDIA SUPPORT ... 12-RETAIL LOGISTICS) is moved, with everything in it, under its subject (MOVES).
  Only nav.folder parent / path change: reports, their links and their folder items stay as they are. A team folder not listed, or
  one added later, stays at the top level, where an admin can move it like any folder.

Runs at every start after the Retail Operations seeds; idempotent. Does nothing until the Retail Support tree exists
(deploy/add_retail_support_tree.sql). A move is only done when the subject has no folder of that name yet; a fresh top-level copy of a
moved folder (a deploy script that looks it up at the top and creates it again) is merged back into the moved one, as ro_subjects does."""
import uuid

from . import ro_subjects as ro

TREE = "custom:retailsupport"
DASH_FOLDER = "RETAIL SUPPORT DASHBOARD"
DASH_PAGE = "/retail-support-dashboard"
DASH_TITLE = "Retail Support Dashboard"
SUBJECTS = ["ALL RETAIL SUPPORT" if s == "ALL RETAIL OPS" else s for s in ro.SUBJECTS]
# (team folder at the top level, subject it goes under)
MOVES = [
    ("01-PAN INDIA SUPPORT", "ALL RETAIL SUPPORT"),
    ("01-PAN INDIA SUPPORT (KHUSHAL KUMAR)", "ALL RETAIL SUPPORT"),
    ("02-RETAIL PLANNING - TURNAROUND", "RETAIL PLANNING"),
    ("02-RETAIL-SUPPORT", "RETAIL"),
    ("02-ZONAL SUPPORT", "RETAIL"),
    ("03-RETAIL HR", "HR"),
    ("04-CLUSTER SUPPORT", "RETAIL"),
    ("04-RETAIL NSO", "INCUBATION"),
    ("05-RETAIL SUPPORT", "RETAIL"),
    ("06-RETAIL FINANCE", "FINANCE"),
    ("07-RETAIL ADMIN", "ADMIN"),
    ("08-RETAIL I.T", "IT"),
    ("09-RETAIL INVENTORY", "INVENTORY"),
    ("10-RETAIL ALLOCATION", "ALLOCATION REPORT REVIEW"),
    ("11-RETAIL MARKETING", "MRKT"),
    ("12-RETAIL LOGISTICS", "SCM"),
]


def _top(cur, name, sort_order, description=""):
    f = ro._child(cur, None, name, TREE)
    if f:
        cur.execute("update nav.folder set sort_order = %s where id = %s and sort_order is distinct from %s", (sort_order, f["id"], sort_order))
        return f
    fid = uuid.uuid4()
    cur.execute("insert into nav.folder (id, section, tree, name, description, path, sort_order) values (%s,'reports',%s,%s,%s,%s,%s)"
                " returning id, path", (fid, TREE, name, description, "/%s/" % fid, sort_order))
    return cur.fetchone()


def seed(cur, rid=None):
    cur.execute("select 1 from nav.tree_name where section = 'reports' and tree = %s", (TREE,))
    if not cur.fetchone():
        return
    dash = _top(cur, DASH_FOLDER, 0, "One page: every Retail Support report by subject, with a click to the full report.")
    cur.execute("select id from nav.item where folder_id = %s and kind = 'link' and url = %s", (dash["id"], DASH_PAGE))
    it = cur.fetchone()
    if it:
        cur.execute("update nav.item set title = %s where id = %s", (DASH_TITLE, it["id"]))
    else:
        cur.execute("insert into nav.item (folder_id, kind, url, title, sort_order) values (%s,'link',%s,%s,10)", (dash["id"], DASH_PAGE, DASH_TITLE))
    subj = {name: _top(cur, name, n + 1) for n, name in enumerate(SUBJECTS)}
    for name, s in MOVES:
        src = ro._child(cur, None, name, TREE)
        if not src:
            continue
        dst = ro._child(cur, subj[s]["id"], name, TREE)
        if dst and dst["id"] != src["id"]:
            ro._merge(cur, src, dst, TREE)
        elif not dst:
            ro._move(cur, src, subj[s])
    # Retail Support reports moved to the Retail Ops design (rs_live.py): their library entries open the new pages
    from . import rs_manpower, rs_recruit
    rs_manpower.seed(cur, rid)
    rs_recruit.seed(cur, rid)
