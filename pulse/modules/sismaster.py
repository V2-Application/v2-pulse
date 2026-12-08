"""Retail Operations > RETAIL NAVIGATION > MASTERS > SIS RATE MASTER: SIS RATE MASTER.xlsx, one report per sheet (DETAILS 158 counters, SUMMERY 334
stores), every column in the sheet's row order, with filters. Source: V2RETAIL.PULSE.V_BI_SIS_<SHEET> (built by the other builder).
Note: in the source file the two sheets disagree with each other on 54 stores; each sheet is shown exactly as it is."""
import json
import logging
import os
import uuid

TREE_CODE = "RETAIL_OPS"
PATH = ["RETAIL NAVIGATION", "MASTERS", "SIS RATE MASTER"]
PULSE = "V2RETAIL.PULSE"
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "FINANCE", "ZONAL_HEAD", "REGIONAL_HEAD"]

try:
    with open(os.path.join(os.path.dirname(__file__), "sismaster_choices.json"), encoding="utf-8") as _fh:
        CHOICES = json.load(_fh)
except Exception:  # noqa: BLE001
    CHOICES = {}

# key, sheet, store column (None = no store scope), filters [(column, kind)]
SHEETS = [
    ("DETAILS", "DETAILS", "ST_CD", [("ZONE", "select"), ("REGION", "select"), ("ST_CD", "contains"), ("ST_NM", "contains"),
                                     ("COUNTER_TYPE", "select"), ("COUNTER_NAME", "contains"), ("VENDER_CODE", "contains"), ("LOCATION", "select")]),
    ("SUMMARY", "SUMMERY", "ST_CD", [("ZONE", "select"), ("REGION", "select"), ("ST_CD", "contains"), ("ST_NM", "contains"), ("STATUS", "select")]),
]


def _report(n, key, sheet, store, filters):
    where, params = (["{scope}"] if store else []), {}
    for i, (col, kind) in enumerate(filters, 1):
        label = col.replace("_", " ")
        if kind == "date":
            a, b = "d%d_from" % i, "d%d_to" % i
            where.append("(%%(%s)s is null or %s >= %%(%s)s) and (%%(%s)s is null or %s <= %%(%s)s)" % (a, col, a, b, col, b))
            params[a] = {"type": "date", "label": label + " from", "required": False, "max_len": 10}
            params[b] = {"type": "date", "label": label + " to", "required": False, "max_len": 10}
            continue
        pn = "f%d" % i
        choices = CHOICES.get("%s|%s" % (key, col)) if kind == "select" else None
        if choices:
            where.append("(%%(%s)s is null or upper(trim(%s::varchar)) = upper(%%(%s)s))" % (pn, col, pn))
            params[pn] = {"type": "str", "label": label, "required": False, "max_len": 120, "choices": choices}
        else:
            where.append("(%%(%s)s is null or %s::varchar ilike '%%%%' || %%(%s)s || '%%%%')" % (pn, col, pn))
            params[pn] = {"type": "str", "label": label + " (contains)", "required": False, "max_len": 80}
    sql = ("select * exclude (LAST_REFRESHED), LAST_REFRESHED \"LAST REFRESHED\"\nfrom %s.V_BI_SIS_%s\nwhere %s\norder by ROW_SEQ"
           % (PULSE, key, "\n  and ".join(where) or "1=1"))
    return dict(code="sis-" + key.lower().replace("_", "-"), name="SIS rate master — %s" % sheet,
                description="The '%s' sheet of the SIS RATE MASTER workbook: every column in the sheet's row order." % sheet,
                sql=sql, params=params, scope=store, audience=AUDIENCE, max_rows=100000)


TABLES = [_report(n, *s) for n, s in enumerate(SHEETS, 1)]
DATASETS, REPORTS = [], []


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


def folder_path(cur, tree, names, desc):
    f = None
    for name in names:
        f = _child(cur, tree, name, f) or _create(cur, tree, name, f, desc if name == names[-1] else "")
    return f


def seed(cur, rid):
    cur.execute("savepoint sismaster_seed")
    try:
        _seed(cur)
        cur.execute("release savepoint sismaster_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint sismaster_seed")
        logging.getLogger("pulse").warning("sismaster seed skipped: %s", e)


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
                    (t["code"], t["name"], t["description"], TREE_CODE, t["code"], t["audience"], ["SIS rate master", "live"]))
    f = folder_path(cur, tree, PATH, "SIS rate master: shop-in-shop counters (vendor, type, sq ft, budgeted rent) and the store summary, with filters.")
    for n, t in enumerate(TABLES):
        cur.execute("select id from rpt.report where code = %s", (t["code"],))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), f["id"], rpt, 10 * (n + 1)))
