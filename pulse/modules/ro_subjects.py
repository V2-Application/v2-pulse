"""Retail Operations tab: the subject folders of ALL DEPT NAVIGATION AS PER RAM SIR.xlsb (its SUBJECT column) at the top of the tree,
with the existing folders filed under them (2026-10-28).

Runs at every start, AFTER the seeds of the Retail Operations packs. Several of them (karma_yn, karma_sm, gapstatus, retailnav ...)
look their folder up at the top level by name and create it again when it is not there; once their folder has been moved under a
subject, such a fresh top-level copy is merged back here (its reports and sub-folders go into the moved folder, the copy is deleted),
so the tree never shows duplicates. A move is only done when the target subject has no folder of that name yet.
MOVES: (path from the top, subject). Folders not listed stay where they are."""
import uuid

TREE = "dept:RETAIL_OPS"
# the department navigation subjects (2026-11-05, in this order), then the earlier subjects that have no new folder.
# RETAIL PLANNING left on 15-Dec-2026: it is Retail Support > PLANNING now (rs_subjects.py moves it there).
SUBJECTS = ["ABP (ANNUAL BUSINESS PLAN)", "MASTERS", "T-CODE", "MAKER/CHECKER", "REPORTS", "GAP REPORTS", "STORE NAVIGATION", "YES/NO",
            "PROJECT TRACKER", "TASK TRACKER", "ISSUE TRACKER", "INVENTORY", "HR", "ADMIN", "AUDIT", "FINANCE", "SCM", "IT",
            "RETAIL", "MRKT", "B&M", "INCUBATION", "REFURBISHMENT TRACKER", "FLR-OPS (0001)", "DC-OPS (0002)", "HUB-OPS",
            "BAY WISE VIDEO REVIEW", "C ART REPORT REVIEW", "ALLOCATION REPORT REVIEW", "GRT", "BOOK FOLD", "DPN",
            "ALL RETAIL OPS", "SCORE-CARD", "GND TRACKER", "SOP", "RESOLUTION TRACKER", "SUB-DEPT"]
MOVES = [
    (["00. RETAIL OPS NAVIGATION"], "ALL RETAIL OPS"),
    (["RETAIL NAVIGATION", "MASTERS"], "MASTERS"),
    (["RETAIL NAVIGATION"], "ALL RETAIL OPS"),
    (["SM YES NO"], "YES/NO"),
    (["ASM YES NO"], "YES/NO"),
    (["FM Yes No"], "YES/NO"),
    (["LOBM Yes No"], "YES/NO"),
    (["SOP Checklist"], "SOP"),
]
# new folders for report packs that have no folder of their own yet: (subject, folder)
CREATE = []
# folders merged into a top-level subject (its reports and sub-folders go straight into the subject, the old folder is deleted), in this
# order: the old subject names of 2026-10-28 renamed to the department navigation names, and folders lifted out to a subject of their own
LIFTS = [
    (["PLANNING", "ABP"], "ABP (ANNUAL BUSINESS PLAN)"),
    (["RETAIL NAVIGATION", "ABP"], "ABP (ANNUAL BUSINESS PLAN)"),
    (["ALL RETAIL OPS", "RETAIL NAVIGATION", "ABP"], "ABP (ANNUAL BUSINESS PLAN)"),
    (["T-CODE-MASTER"], "T-CODE"),
    (["MAKER-CHECKER"], "MAKER/CHECKER"),
    (["YES-NO"], "YES/NO"),
    (["PROJECT-TRACKER"], "PROJECT TRACKER"),
    (["TASK-TRACKER"], "TASK TRACKER"),
    (["ALL RETAIL OPS", "GAP REPORT RELEASE VS WORKING DAILY"], "GAP REPORTS"),
    (["GAP REPORT RELEASE VS WORKING DAILY"], "GAP REPORTS"),
    (["SCORE-CARD", "GND TRACKER"], "GND TRACKER"),   # PAN INDIA SSN WISE GND tracker (sopchk.py, gnd pack)
]


def _child(cur, parent, name, tree=TREE):
    cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and not is_archived and lower(name) = lower(%s)"
                " and parent_id is not distinct from %s order by created_at limit 1", (tree, name, parent))
    return cur.fetchone()


def _at(cur, names, tree=TREE):
    f, parent = None, None
    for n in names:
        f = _child(cur, parent, n, tree)
        if not f:
            return None
        parent = f["id"]
    return f


def _move(cur, f, dst):
    """Re-parent folder f under dst and fix the path of f and everything under it."""
    new = "%s%s/" % (dst["path"], f["id"])
    cur.execute("update nav.folder set parent_id = %s, updated_at = now() where id = %s", (dst["id"], f["id"]))
    cur.execute("update nav.folder set path = %s || substr(path, length(%s) + 1) where path like %s || '%%'", (new, f["path"], f["path"]))


def _merge(cur, src, dst, tree=TREE):
    """A fresh copy (src) of an already moved folder (dst): its items and sub-folders into dst, then src is deleted."""
    cur.execute("update nav.item i set folder_id = %s where folder_id = %s and not exists (select 1 from nav.item j where j.folder_id = %s"
                " and j.report_id is not distinct from i.report_id and j.portal_id is not distinct from i.portal_id"
                " and j.url is not distinct from i.url)", (dst["id"], src["id"], dst["id"]))
    cur.execute("select id, name, path from nav.folder where parent_id = %s and not is_archived", (src["id"],))
    for k in cur.fetchall():
        same = _child(cur, dst["id"], k["name"], tree)
        if same:
            _merge(cur, k, same, tree)
        else:
            _move(cur, k, dst)
    cur.execute("delete from nav.folder where id = %s", (src["id"],))


def seed(cur, rid=None):
    """15-Dec-2026: retired. The Retail Operations tab now follows the 15 COMMANDANT layout of ro_layout.py (run at the end of
    seed.run); the subject folders made here would only be emptied and deleted there again. The helpers above stay: rs_subjects
    and rp_dept use them."""
    return None


def _old_seed(cur, rid=None):   # the 2026-10-28 subject layout, kept for reference; not called
    cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = 'RETAIL_OPS'")
    if not cur.fetchone():
        return
    subj = {}
    for n, name in enumerate(SUBJECTS):
        f = _child(cur, None, name)
        if not f:
            fid = uuid.uuid4()
            cur.execute("insert into nav.folder (id, tree, name, description, path, sort_order) values (%s,%s,%s,'',%s,%s) returning id, path",
                        (fid, TREE, name, "/%s/" % fid, n + 1))
            f = cur.fetchone()
        else:
            cur.execute("update nav.folder set sort_order = %s where id = %s", (n + 1, f["id"]))
        subj[name] = f
    for s, name in CREATE:
        if not _child(cur, subj[s]["id"], name):
            fid = uuid.uuid4()
            cur.execute("insert into nav.folder (id, tree, parent_id, name, description, path, sort_order) values (%s,%s,%s,%s,'',%s,10)",
                        (fid, TREE, subj[s]["id"], name, "%s%s/" % (subj[s]["path"], fid)))
    for names, s in LIFTS:
        src = _at(cur, names)
        if src and src["id"] != subj[s]["id"]:
            _merge(cur, src, subj[s])
    for names, s in MOVES:
        src = _at(cur, names)
        if not src:
            continue
        dst = _child(cur, subj[s]["id"], names[-1])
        if dst and dst["id"] != src["id"]:
            _merge(cur, src, dst)
        elif not dst:
            _move(cur, src, subj[s])
