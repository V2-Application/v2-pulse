"""Retail Planning department (Reports > Retail Planning, tree custom:retailplanning), listed right after Retail Support (reports.py
TREE_AFTER). 15-Dec-2026, user: "create Retail Planning department ... not appear in retail support ... with 15 folders".

- FOLDERS: the 15 Audit folders in the Audit order (rs_subjects.FOLDERS), sort_order 1..15.
- The Retail Planning content goes into PLANNING: LAYOUT, MRST-GEN-ART, ST FLR FIX DETAILS and TEST, with their reports. It is
  taken from wherever it is now - Retail Support > PLANNING (where rs_subjects put it earlier on 15-Dec-2026) or, on a database
  that never had that change, Retail Operations > RETAIL PLANNING. The ST FLR FIX gap reports go to REPORT FORMATS > GAP RPT,
  from Retail Support > REPORT FORMATS > GAP RPT or Retail Operations > GAP REPORTS.
  The same folder rows move (tree, parent and path change), so report links and folder ids are kept; a folder already here of
  the same name gets the moved one merged into it.

Runs at every start after rs_subjects and before the packs (sopchk: ST FLR FIX DETAILS files here); idempotent."""
import uuid

from . import ro_subjects as ro
from .rs_subjects import FOLDERS

TREE, NAME = "custom:retailplanning", "Retail Planning"
RS_TREE, RO_TREE = "custom:retailsupport", "dept:RETAIL_OPS"
CONTENT = ["LAYOUT", "MRST-GEN-ART", "ST FLR FIX DETAILS", "TEST"]


def _top(cur, name, sort_order):
    f = ro._child(cur, None, name, TREE)
    if f:
        cur.execute("update nav.folder set sort_order = %s where id = %s and sort_order is distinct from %s", (sort_order, f["id"], sort_order))
        return f
    fid = uuid.uuid4()
    cur.execute("insert into nav.folder (id, section, tree, name, description, path, sort_order) values (%s,'reports',%s,%s,'',%s,%s)"
                " returning id, path", (fid, TREE, name, "/%s/" % fid, sort_order))
    return cur.fetchone()


def _sub(cur, parent, name):
    f = ro._child(cur, parent["id"], name, TREE)
    if f:
        return f
    fid = uuid.uuid4()
    cur.execute("insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order) values (%s,'reports',%s,%s,%s,'',%s,10)"
                " returning id, path", (fid, TREE, parent["id"], name, "%s%s/" % (parent["path"], fid)))
    return cur.fetchone()


def _take(cur, src, name, parent):
    """Folder src (any tree, named name) with its whole subtree goes under parent here; merged into a same-named folder there."""
    dst = ro._child(cur, parent["id"], name, TREE)
    if dst and dst["id"] == src["id"]:
        return
    # renamed first while a same-named folder is here, then the subtree changes tree, then it is re-parented
    if dst:
        cur.execute("update nav.folder set name = %s where id = %s", ("%s %s" % (name, src["id"]), src["id"]))
    cur.execute("update nav.folder set tree = %s, updated_at = now() where path like %s || '%%'", (TREE, src["path"]))
    ro._move(cur, src, parent)
    if dst:
        ro._merge(cur, {"id": src["id"], "path": "%s%s/" % (parent["path"], src["id"])}, dst, TREE)


def _registered(cur):
    """The tree's name row, added once; skipped (False) when another Reports tree already shows the name Retail Planning."""
    cur.execute("select 1 from nav.tree_name where section = 'reports' and tree = %s", (TREE,))
    if cur.fetchone():
        return True
    cur.execute("select 1 from nav.tree_name where section = 'reports' and lower(btrim(name)) = lower(%s)", (NAME,))
    if cur.fetchone():
        return False
    cur.execute("select 1 from iam.org_node o where node_type = 'dept' and is_active and lower(btrim(name)) = lower(%s)"
                " and not exists (select 1 from nav.tree_name t where t.section = 'reports' and t.tree = 'dept:' || o.code)", (NAME,))
    if cur.fetchone():
        return False
    cur.execute("insert into nav.tree_name (section, tree, name) values ('reports', %s, %s)", (TREE, NAME))
    return True


def seed(cur, rid=None):
    if not _registered(cur):
        return
    top = {name: _top(cur, name, n + 1) for n, name in enumerate(FOLDERS)}
    planning = top["PLANNING"]
    # Retail Operations > RETAIL PLANNING (a database without the 15-Dec Retail Support change): everything in it into PLANNING
    old = ro._child(cur, None, "RETAIL PLANNING", RO_TREE)
    if old:
        cur.execute("update nav.folder set name = %s where id = %s", ("RETAIL PLANNING %s" % old["id"], old["id"]))
        cur.execute("update nav.folder set tree = %s, updated_at = now() where path like %s || '%%'", (TREE, old["path"]))
        ro._merge(cur, old, planning, TREE)
    # Retail Support > PLANNING > <content folder>
    rs_planning = ro._child(cur, None, "PLANNING", RS_TREE)
    for name in CONTENT:
        src = rs_planning and ro._child(cur, rs_planning["id"], name, RS_TREE)
        if src:
            _take(cur, src, name, planning)
    # the ST FLR FIX gap reports
    gap = _sub(cur, top["REPORT FORMATS"], "GAP RPT")
    for path in (["REPORT FORMATS", "GAP RPT", "ST FLR FIX DETAILS"], ["GAP REPORTS", "ST FLR FIX DETAILS"]):
        src = ro._at(cur, path, RS_TREE if path[0] == "REPORT FORMATS" else RO_TREE)
        if src:
            _take(cur, src, "ST FLR FIX DETAILS", gap)
