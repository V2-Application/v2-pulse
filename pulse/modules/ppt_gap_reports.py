"""B&M > PRODUCT DEVELOPMENT > PPT TO PO GAP REPORTS: the seven PPT gap formats of the workbook
"PPT TO PO - ALL REPORTS IN PULSE" (Dec-2026), each a table with the sheet's own columns, counting PPTs.

  01-GAP REPORT DETAILS     1 sub div x lot ageing > 7, 2 routing x process ageing > 2, 3 vendor x routing x process
                            ageing > 2, 4 major category x lot ageing > 7, 5 vendor x major category x lot ageing > 7
  02-GAP REPORT ONE LINER   6 division x lot ageing > 7, 7 vendor x lot ageing > 7

Rows are the buying portal's pending PPTs (fabric presentations excluded) as loaded at 07:00 IST each day, read through
V2RETAIL.PULSE.V_MST_VENDOR_PPT (the Vendor PPT page's source; routing steps in the portal's 14-step numbering for
PRES-/APP-). Lot ageing = days since the PPT was received, process ageing = days at the current routing step.
A deploy refreshes the queries and files each report once; it never moves or renames what an admin has organised."""
import json
import logging
import uuid

SRC = "V2RETAIL.PULSE.V_MST_VENDOR_PPT"
TREE = "dept:SOURCING"
PARENT = "PRODUCT DEVELOPMENT"
ROOT = "PPT TO PO GAP REPORTS"
DETAILS = "01-GAP REPORT DETAILS"
ONE_LINER = "02-GAP REPORT ONE LINER"
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "MERCH", "SOURCING", "FINANCE"]

LOT = ("LOT_AGEING_DAYS > 7", "lot ageing (days since the PPT was received) above 7 days")
PR = ("PROCESS_AGEING_DAYS > 2", "process ageing (days at the current routing step) above 2 days")

_COL = {"SUB DIV": "SUB_DIVISION", "DIV": "DIVISION", "MAJ CAT": "MAJ_CAT", "VENDOR NAME": "VENDOR_NAME",
        "VEND. NAME": "VENDOR_NAME", "CRTN STATUS": "CURRENT_STATUS"}


def P(label, max_len=60):
    return {"type": "str", "label": label, "required": False, "max_len": max_len}


PARAMS = {"division": P("Division"), "sub_division": P("Sub division (contains)"),
          "major_category": P("Major category (contains)"), "vendor": P("Vendor (name or code contains)")}
WHERE = ("(%(division)s is null or upper(DIVISION) = upper(%(division)s))"
         "\n  and (%(sub_division)s is null or SUB_DIVISION ilike '%%' || %(sub_division)s || '%%')"
         "\n  and (%(major_category)s is null or MAJ_CAT ilike '%%' || %(major_category)s || '%%')"
         "\n  and (%(vendor)s is null or VENDOR_NAME ilike '%%' || %(vendor)s || '%%'"
         " or VENDOR_CODE ilike '%%' || %(vendor)s || '%%')")

# n, section, title, group columns (sheet headings), count heading, rule
FORMATS = [
    (1, DETAILS, "SUB DIV WISE LOT AGEING - REPORT", ["SUB DIV"], "LOT AGE >07 DAYS", LOT),
    (2, DETAILS, "ROUTING WISE PR AGEING WISE REPORT", ["CRTN STATUS"], "PR AGE ABOVE 02 DAYS", PR),
    (3, DETAILS, "VENDOR WISE ROUTING WISE PR AGEING", ["VENDOR NAME", "CRTN STATUS"], "PR AGE ABOVE 02 DAYS", PR),
    (4, DETAILS, "MAJ CAT WISE LOT AGEING - GAP REPORT", ["MAJ CAT"], "LOT AGEING > 07 DAYS", LOT),
    (5, DETAILS, "VENDOR WISE MAJ CAT WISE LOT AGEING", ["VENDOR NAME", "MAJ CAT"], "LOT AGE ABOVE 07 DAYS", LOT),
    (6, ONE_LINER, "DIV WISE LOT AGEING - GAP REPORT", ["DIV"], "ABOVE 07 DAYS", LOT),
    (7, ONE_LINER, "VENDOR WISE LOT AGEING REPORT", ["VEND. NAME"], "ABOVE 07 DAYS", LOT),
]


def _report(n, section, title, groups, count_head, rule):
    cond, words = rule
    sel = ['coalesce(%s, \'(blank)\') "%s"' % (_COL[g], g) for g in groups]
    sql = ("select " + ",\n       ".join(sel + ['count(distinct PPT_NUMBER) "%s"' % count_head,
                                             'max(LAST_REFRESHED) "AS OF"']) +
           "\nfrom %s\nwhere STATUS = 'PENDING' and %s\n  and %s" % (SRC, cond, WHERE) +
           "\ngroup by " + ", ".join(str(i) for i in range(1, len(groups) + 1)) +
           "\norder by %d desc, " % (len(groups) + 1) + ", ".join(str(i) for i in range(1, len(groups) + 1)))
    return dict(code="ppt-gap-%02d" % n, name="%d. %s" % (n, title), section=section, sql=sql,
                description="PPT gap report %d (%s): number of pending PPTs per %s with %s. Buying portal pending PPTs, "
                            "loaded 07:00 IST daily; routing steps as the portal shows them (14 steps for PRES-/APP-)."
                            % (n, "gap report details" if section == DETAILS else "one liner",
                               " / ".join(groups), words))


REPORTS = [_report(*f) for f in FORMATS]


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


def _seed(cur):
    for r in REPORTS:
        cur.execute("insert into data.query_def (code, name, sql_template, params, scope_column, permission, cache_seconds, max_rows)"
                    " values (%s,%s,%s,%s,null,'reports.view',1800,20000) on conflict (code) do update set name = excluded.name,"
                    " sql_template = excluded.sql_template, params = excluded.params",
                    (r["code"], r["name"], r["sql"], json.dumps(PARAMS)))
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, audience_roles, tags)"
                    " values (%s,%s,%s,'department','SOURCING','Data Platform','table',%s,%s,%s) on conflict (code) do update"
                    " set description = excluded.description",
                    (r["code"], r["name"], r["description"], r["code"], AUDIENCE, ["B&M", "PPT gap", "live"]))
    parent = _child(cur, PARENT, None)
    if not parent:
        return
    root = _child(cur, ROOT, parent) or _create(cur, ROOT, parent, (
        "PPT TO PO gap reports on the buying portal's pending PPTs: lot ageing above 7 days and process ageing above "
        "2 days, by sub division, routing step, major category, division and vendor. Counts are PPTs."))
    sections = {}
    for name, desc in ((DETAILS, "Gap report details: sub division, routing, vendor x routing, major category and "
                                 "vendor x major category."),
                       (ONE_LINER, "Gap report one liners: division and vendor.")):
        sections[name] = _child(cur, name, root) or _create(cur, name, root, desc)
    for n, r in enumerate(REPORTS):
        cur.execute("select id from rpt.report where code = %s", (r["code"],))
        rep = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item i join nav.folder f on f.id = i.folder_id where f.tree = %s"
                    " and not f.is_archived and i.report_id = %s", (TREE, rep))
        if cur.fetchone():
            continue
        cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                    (uuid.uuid4(), sections[r["section"]]["id"], rep, 10 * (n + 1)))
