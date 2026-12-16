"""B&M > PRESENTATION > PPT TO PO: the seven PPT gap formats of the workbook "PPT TO PO - ALL REPORTS IN PULSE" (Dec-2026),
drawn like the sheets by the MIS page /mis/ppt-gap?r=1..7 (pages/ppt-gap.js).

They sit in the PPT TO PO folder next to the PPT TO PO REPORT, on its GAP side. The library grid places a link by name
(theme/overrides.js byName): GAP in the name -> Gap, ONE LINER in the name -> One liner, else Detailed. So:
  Gap > Detailed   1 sub div x lot ageing > 7, 2 routing x process ageing > 2, 3 vendor x routing x process ageing > 2,
                   4 major category x lot ageing > 7, 5 vendor x major category x lot ageing > 7
  Gap > One liner  6 division x lot ageing > 7, 7 vendor x lot ageing > 7

Data: the PPT TO PO REPORT itself (master bm-ppt-to-po, V2RETAIL.PULSE.V_MST_PPT_TO_PO), its PENDING rows, counted as PPTs.
History (16-Dec-2026): first filed as library table reports (rpt.report ppt-gap-01..07), then as links in
PRODUCT DEVELOPMENT > PPT TO PO GAP REPORTS > 01/02 sub-folders. The user moved them here; this pack takes the table reports
out, moves those links into PPT TO PO and drops the old folders once empty. A link already in PPT TO PO is left as it is."""
import logging
import uuid

TREE = "dept:SOURCING"
TARGET = "62e8587f-d5c9-4048-9bbd-376182b017f3"   # SOURCING > PRESENTATION > PPT TO PO
OLD_PARENT, OLD_ROOT = "PRODUCT DEVELOPMENT", "PPT TO PO GAP REPORTS"
OLD_SECTIONS = ("01-GAP REPORT DETAILS", "02-GAP REPORT ONE LINER")
PAGE = "https://v2pulse.v2retail.com/mis/ppt-gap?r=%d"

# n, title (GAP / ONE LINER in the name put them in the grid's Gap columns)
REPORTS = [
    (1, "SUB DIV WISE LOT AGEING GAP REPORT"),
    (2, "ROUTING WISE PR AGEING GAP REPORT"),
    (3, "VENDOR WISE ROUTING WISE PR AGEING GAP REPORT"),
    (4, "MAJ CAT WISE LOT AGEING GAP REPORT"),
    (5, "VENDOR WISE MAJ CAT WISE LOT AGEING GAP REPORT"),
    (6, "DIV WISE LOT AGEING GAP - ONE LINER"),
    (7, "VENDOR WISE LOT AGEING GAP - ONE LINER"),
]


def _child(cur, name, parent_id):
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is not distinct from %s"
                " and lower(name) = lower(%s) and not is_archived order by sort_order limit 1", (TREE, parent_id, name))
    r = cur.fetchone()
    return r["id"] if r else None


def seed(cur):
    cur.execute("savepoint ppt_gap_seed")
    try:
        _seed(cur)
        cur.execute("release savepoint ppt_gap_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint ppt_gap_seed")
        logging.getLogger("pulse").warning("ppt gap reports seed skipped: %s", e)


def _retire_table_reports(cur):
    """The first deploy's library table reports (rpt.report ppt-gap-01..07): unfile them and drop them if nothing holds on."""
    cur.execute("delete from nav.item where report_id in (select id from rpt.report where code like 'ppt-gap-%%')")
    cur.execute("savepoint ppt_gap_drop")
    try:
        cur.execute("delete from rpt.report where code like 'ppt-gap-%%'")
        cur.execute("delete from data.query_def where code like 'ppt-gap-%%'")
        cur.execute("release savepoint ppt_gap_drop")
    except Exception:  # noqa: BLE001  (something references them: leave them unfiled)
        cur.execute("rollback to savepoint ppt_gap_drop")


def _old_folders(cur):
    """PRODUCT DEVELOPMENT > PPT TO PO GAP REPORTS and its two sub-folders (sub-folders first), as far as they exist."""
    parent = _child(cur, OLD_PARENT, None)
    root = parent and _child(cur, OLD_ROOT, parent)
    if not root:
        return []
    return [s for s in (_child(cur, n, root) for n in OLD_SECTIONS) if s] + [root]


def _drop_if_empty(cur, fid):
    cur.execute("select (select count(*) from nav.item where folder_id = %s)"
                " + (select count(*) from nav.folder where parent_id = %s) n", (fid, fid))
    if cur.fetchone()["n"]:
        return
    cur.execute("savepoint ppt_gap_fold")
    try:
        cur.execute("delete from nav.folder where id = %s", (fid,))
        cur.execute("release savepoint ppt_gap_fold")
    except Exception:  # noqa: BLE001  (referenced elsewhere: leave it)
        cur.execute("rollback to savepoint ppt_gap_fold")


def _seed(cur):
    _retire_table_reports(cur)
    cur.execute("select id from nav.folder where id = %s and tree = %s and not is_archived", (TARGET, TREE))
    if not cur.fetchone():
        return
    old = _old_folders(cur)
    for n, title in REPORTS:
        url = PAGE % n
        cur.execute("select i.id, i.folder_id from nav.item i join nav.folder f on f.id = i.folder_id where f.tree = %s"
                    " and not f.is_archived and i.kind = 'link' and i.url = %s", (TREE, url))
        rows = cur.fetchall()
        if any(str(r["folder_id"]) == TARGET for r in rows):
            # already here: take out any copy still left in the old folders
            for r in rows:
                if r["folder_id"] in old:
                    cur.execute("delete from nav.item where id = %s", (r["id"],))
            continue
        moved = [r for r in rows if r["folder_id"] in old]
        if moved:
            cur.execute("update nav.item set folder_id = %s, title = %s, sort_order = %s where id = %s",
                        (TARGET, title, 100 + 10 * n, moved[0]["id"]))
            for r in moved[1:]:
                cur.execute("delete from nav.item where id = %s", (r["id"],))
        elif not rows:
            cur.execute("insert into nav.item (id, folder_id, kind, url, title, sort_order) values (%s,%s,'link',%s,%s,%s)",
                        (uuid.uuid4(), TARGET, url, title, 100 + 10 * n))
    for fid in old:   # sub-folders first, then PPT TO PO GAP REPORTS
        _drop_if_empty(cur, fid)
