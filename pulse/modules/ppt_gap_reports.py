"""B&M > PRODUCT DEVELOPMENT > PPT TO PO GAP REPORTS: the seven PPT gap formats of the workbook
"PPT TO PO - ALL REPORTS IN PULSE" (Dec-2026), drawn like the sheets by the MIS page /mis/ppt-gap?r=1..7 (pages/ppt-gap.js).

  01-GAP REPORT DETAILS     1 sub div x lot ageing > 7, 2 routing x process ageing > 2, 3 vendor x routing x process
                            ageing > 2, 4 major category x lot ageing > 7, 5 vendor x major category x lot ageing > 7
  02-GAP REPORT ONE LINER   6 division x lot ageing > 7, 7 vendor x lot ageing > 7

Data: the PPT TO PO REPORT itself (master bm-ppt-to-po, V2RETAIL.PULSE.V_MST_PPT_TO_PO), its PENDING rows, counted as PPTs.
This pack only files the seven links. The first deploy (same day) filed them as library table reports (rpt.report
ppt-gap-01..07 on V_MST_VENDOR_PPT); those are taken out here. A deploy files each link once and never moves or renames
what an admin has organised."""
import logging
import uuid

TREE = "dept:SOURCING"
PARENT = "PRODUCT DEVELOPMENT"
ROOT = "PPT TO PO GAP REPORTS"
DETAILS = "01-GAP REPORT DETAILS"
ONE_LINER = "02-GAP REPORT ONE LINER"
PAGE = "https://v2pulse.v2retail.com/mis/ppt-gap?r=%d"

# n, section, title (same list as pages/ppt-gap.js)
REPORTS = [
    (1, DETAILS, "SUB DIV WISE LOT AGEING REPORT"),
    (2, DETAILS, "ROUTING WISE PR AGEING REPORT"),
    (3, DETAILS, "VENDOR WISE ROUTING WISE PR AGEING REPORT"),
    (4, DETAILS, "MAJ CAT WISE LOT AGEING REPORT"),
    (5, DETAILS, "VENDOR WISE MAJ CAT WISE LOT AGEING REPORT"),
    (6, ONE_LINER, "DIV WISE LOT AGEING REPORT"),
    (7, ONE_LINER, "VENDOR WISE LOT AGEING REPORT"),
]


def _child(cur, name, parent):
    cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and parent_id is not distinct from %s"
                " and lower(name) = lower(%s) and not is_archived order by sort_order limit 1",
                (TREE, parent["id"] if parent else None, name))
    return cur.fetchone()


def _create(cur, name, parent, desc):
    fid = uuid.uuid4()
    cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.folder where tree = %s and section = 'reports'"
                " and parent_id = %s", (TREE, parent["id"]))
    cur.execute("insert into nav.folder (id, tree, parent_id, name, description, path, sort_order) values (%s,%s,%s,%s,%s,%s,%s)"
                " returning id, path", (fid, TREE, parent["id"], name, desc, parent["path"] + str(fid) + "/", cur.fetchone()["n"]))
    return cur.fetchone()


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


def _seed(cur):
    _retire_table_reports(cur)
    parent = _child(cur, PARENT, None)
    if not parent:
        return
    root = _child(cur, ROOT, parent) or _create(cur, ROOT, parent, (
        "PPT TO PO gap reports on the PPT TO PO report's pending PPTs: lot ageing above 7 days and process ageing above "
        "2 days, by sub division, routing step, major category, division and vendor. Counts are PPTs."))
    sections = {}
    for name, desc in ((DETAILS, "Gap report details: sub division, routing, vendor x routing, major category and "
                                 "vendor x major category."),
                       (ONE_LINER, "Gap report one liners: division and vendor.")):
        sections[name] = _child(cur, name, root) or _create(cur, name, root, desc)
    for n, section, title in REPORTS:
        url = PAGE % n
        cur.execute("select 1 from nav.item i join nav.folder f on f.id = i.folder_id where f.tree = %s and not f.is_archived"
                    " and i.kind = 'link' and i.url = %s", (TREE, url))
        if cur.fetchone():
            continue
        cur.execute("insert into nav.item (id, folder_id, kind, url, title, sort_order) values (%s,%s,'link',%s,%s,%s)",
                    (uuid.uuid4(), sections[section]["id"], url, "%d. %s" % (n, title), 10 * n))
