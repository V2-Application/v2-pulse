"""Retail Operations > RETAIL NAVIGATION > MASTERS: the Article Master, one report per file (GM, KIDS, LADIES, MENS, UNUSED - 1.8 M articles), with
every column of the master and working filters (dropdowns filled from the real values in artmaster_choices.json).

Source: V2RETAIL.PULSE.V_BI_ARTMST_<FILE> (built by the other builder from the Excel files; 120 columns + ROW_SEQ = the Excel row number).
Master data, not store data: no store scope; head-office roles. Large files (up to 555,421 rows): the grid shows the first 100,000 rows of what you
filter, so the descriptions say to filter (MC, article, generic article, vendor ...) first. The CSV download follows the same filters."""
import json
import logging
import os
import uuid

TREE_CODE = "RETAIL_OPS"
PARENT = "RETAIL NAVIGATION"
FOLDER = "MASTERS"
SUBFOLDER = "ARTICLE MASTER"   # Retail Operations > RETAIL NAVIGATION > MASTERS > ARTICLE MASTER
PULSE = "V2RETAIL.PULSE"
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "FINANCE", "ZONAL_HEAD", "REGIONAL_HEAD"]
FILES = [("GM", 58435), ("KIDS", 478836), ("LADIES", 307746), ("MENS", 403752), ("UNUSED", 555421)]

try:
    with open(os.path.join(os.path.dirname(__file__), "artmaster_choices.json"), encoding="utf-8") as _fh:
        CHOICES = json.load(_fh)
except Exception:  # noqa: BLE001 - without the file the dropdowns become text filters
    CHOICES = {}

# (label, column, kind)   kind: select = dropdown from the data (text 'contains' when the list is missing or too long), contains, date
FILTERS = [("REPORT MC DESC", "REPORT_MC_DESC", "select"), ("BRAND", "BRAND", "select"), ("ART TYP", "ART_TYP", "select"),
           ("GEN ART STAT", "GEN_ART_STAT", "select"), ("VAR ART STAT", "VAR_ART_STAT", "select"), ("MRP TYP", "MRP_TYP", "select"),
           ("MVGR SEG", "MVGR_SEG", "select"), ("RNG SEG", "RNG_SEG", "select"), ("BUYING TYPE", "BUYING_TYPE", "select"),
           ("ART", "ART", "contains"), ("ART DESC", "ART_DESC", "contains"), ("GEN ART", "GEN_ART", "contains"),
           ("10 DIGIT", "F_10_DIGIT", "contains"), ("REPORT MC CD", "REPORT_MC_CD", "contains"), ("VND CD", "VND_CD", "contains"),
           ("ART CR DT", "ART_CR_DT", "date")]


def _report(key, rows):
    where, params = [], {}
    for n, (label, col, kind) in enumerate(FILTERS, 1):
        if kind == "date":
            a, b = "d%d_from" % n, "d%d_to" % n
            where.append("(%%(%s)s is null or %s >= %%(%s)s) and (%%(%s)s is null or %s <= %%(%s)s)" % (a, col, a, b, col, b))
            params[a] = {"type": "date", "label": label + " from", "required": False, "max_len": 10}
            params[b] = {"type": "date", "label": label + " to", "required": False, "max_len": 10}
            continue
        pn = "f%d" % n
        choices = CHOICES.get("%s|%s" % (key, col)) if kind == "select" else None
        if kind == "select" and not choices and CHOICES.get("%s|%s" % (key, col), "missing") == []:
            continue  # the file has no value at all in this column: no filter
        if choices:
            where.append("(%%(%s)s is null or upper(trim(%s)) = upper(%%(%s)s))" % (pn, col, pn))
            params[pn] = {"type": "str", "label": label, "required": False, "max_len": 120, "choices": choices}
        else:
            where.append("(%%(%s)s is null or %s ilike '%%%%' || %%(%s)s || '%%%%')" % (pn, col, pn))
            params[pn] = {"type": "str", "label": label + " (contains)", "required": False, "max_len": 80}
    sql = ("select * exclude (LAST_REFRESHED), LAST_REFRESHED \"LAST REFRESHED\"\nfrom %s.V_BI_ARTMST_%s\nwhere %s\norder by ROW_SEQ"
           % (PULSE, key, "\n  and ".join(where) or "1=1"))
    return dict(code="artmst-" + key.lower(), name="Article master — %s" % key,
                description=("The %s article master (%s articles): every column of the master file, in the file's row order. Filter by MC, article, "
                             "generic article, vendor or creation date first - the grid shows the first 100,000 rows of what you filter." % (key, format(rows, ","))),
                sql=sql, params=params, scope=None, audience=AUDIENCE, max_rows=100000)


TABLES = [_report(k, n) for k, n in FILES]
DATASETS, REPORTS = [], []   # master data: table reports only, no dashboard


def _child(cur, tree, name, parent):
    cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and parent_id is not distinct from %s"
                " and lower(name) = lower(%s) and not is_archived", (tree, parent["id"] if parent else None, name))
    return cur.fetchone()


def _create(cur, tree, name, parent, desc):
    fid = uuid.uuid4()
    path = (parent["path"] if parent else "/") + str(fid) + "/"
    cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.folder where tree = %s and section = 'reports'"
                " and parent_id is not distinct from %s", (tree, parent["id"] if parent else None))
    cur.execute("insert into nav.folder (id, tree, parent_id, name, description, path, sort_order) values (%s,%s,%s,%s,%s,%s,%s)"
                " returning id, path", (fid, tree, parent["id"] if parent else None, name, desc, path, cur.fetchone()["n"]))
    return cur.fetchone()


def seed(cur, rid):
    """Table reports and the Retail Operations > RETAIL NAVIGATION > MASTERS folder. A failure is logged and rolled back to a savepoint,
    so it can never stop V2Pulse from starting or undo the other packs' seeding."""
    cur.execute("savepoint artmaster_seed")
    try:
        _seed(cur)
        cur.execute("release savepoint artmaster_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint artmaster_seed")
        logging.getLogger("pulse").warning("artmaster seed skipped: %s", e)


def _seed(cur):
    cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = %s", (TREE_CODE,))
    if not cur.fetchone():
        return
    tree = "dept:" + TREE_CODE
    for t in TABLES:
        cur.execute("insert into data.query_def (code, name, sql_template, params, scope_column, permission, cache_seconds, max_rows)"
                    " values (%s,%s,%s,%s,%s,'reports.view',1800,%s) on conflict (code) do update set name = excluded.name,"
                    " sql_template = excluded.sql_template, params = excluded.params, scope_column = excluded.scope_column, max_rows = excluded.max_rows",
                    (t["code"], t["name"], t["sql"], json.dumps(t["params"]), t["scope"], t["max_rows"]))
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','table',%s,%s,%s) on conflict (code) do update set name = excluded.name,"
                    " description = excluded.description",
                    (t["code"], t["name"], t["description"], TREE_CODE, t["code"], t["audience"], ["Article master", "live"]))
    nav = _child(cur, tree, PARENT, None) or _create(cur, tree, PARENT, None, "The retail navigation sheet: every sheet as a report.")
    masters = _child(cur, tree, FOLDER, nav) or _create(cur, tree, FOLDER, nav, "Masters: article master, planogram master.")
    f = _child(cur, tree, SUBFOLDER, masters) or _create(cur, tree, SUBFOLDER, masters, "Article master (GM, KIDS, LADIES, MENS, UNUSED) with filters.")
    for n, t in enumerate(TABLES):
        cur.execute("select id from rpt.report where code = %s", (t["code"],))
        rpt = cur.fetchone()["id"]
        # the first version filed these directly in MASTERS: move them down into ARTICLE MASTER
        cur.execute("delete from nav.item where folder_id = %s and report_id = %s", (masters["id"], rpt))
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), f["id"], rpt, 10 * (n + 1)))
