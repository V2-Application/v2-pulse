"""Retail Operations > RETAIL NAVIGATION > MASTERS > SEAT MASTER: PAN INDIA ST SEAT MASTER-FINAL.xlsx, one report per sheet (EMP. MASTER 12,015,
SUMMARY 437, SEAT MASTER 6,207 and the 3 lookup sheets DEPT / SUB DEPT / DESG), every column in the sheet's row order, with filters.
Source: V2RETAIL.PULSE.V_BI_SEAT_<SHEET> (built by the other builder). Location sheets apply store scope on LOC / ST_CD."""
import json
import logging
import os
import uuid

TREE_CODE = "RETAIL_OPS"
PATH = ["RETAIL NAVIGATION", "MASTERS", "SEAT MASTER"]
PULSE = "V2RETAIL.PULSE"
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "FINANCE", "ZONAL_HEAD", "REGIONAL_HEAD"]

try:
    with open(os.path.join(os.path.dirname(__file__), "seatmaster_choices.json"), encoding="utf-8") as _fh:
        CHOICES = json.load(_fh)
except Exception:  # noqa: BLE001
    CHOICES = {}

# key, sheet, store column (None = no store scope), filters [(column, kind)]
SHEETS = [
    ("EMP_MASTER", "EMP. MASTER", "LOC", [("LOC", "contains"), ("LOC_TYPE", "select"), ("EMP_CODE", "contains"), ("EMP", "contains"),
                                         ("EXISTING_DEPT", "select"), ("ACT_DEPT", "select"), ("SUB_DEPT", "select"),
                                         ("DESIGNATION", "select"), ("REPORTING_MANAGER", "contains")]),
    ("SUMMARY", "SUMMARY", "ST_CD", [("ZONE", "select"), ("REG", "select"), ("CLUSTER", "select"), ("ST_CD", "contains"), ("ST_NM", "contains")]),
    ("MASTER", "SEAT MASTER", "LOC", [("LOC", "contains"), ("LOC_TYPE", "select"), ("STATUS", "select"), ("DEPT", "select"),
                                      ("SUB_DEPT", "select"), ("DESIGNATION", "select"), ("OWNER", "select")]),
    ("DEPT", "DEPT", None, []),
    ("SUB_DEPT", "SUB DEPT", None, []),
    ("DESG", "DESG", None, [("DEPT", "select"), ("DESG", "contains")]),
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
    sql = ("select * exclude (LAST_REFRESHED), LAST_REFRESHED \"LAST REFRESHED\"\nfrom %s.V_BI_SEAT_%s\nwhere %s\norder by ROW_SEQ"
           % (PULSE, key, "\n  and ".join(where) or "1=1"))
    return dict(code="seat-" + key.lower().replace("_", "-"), name="Seat master — %s" % sheet,
                description="The '%s' sheet of the PAN INDIA ST SEAT MASTER workbook: every column in the sheet's row order." % sheet,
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
    cur.execute("savepoint seatmaster_seed")
    try:
        _seed(cur)
        cur.execute("release savepoint seatmaster_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint seatmaster_seed")
        logging.getLogger("pulse").warning("seatmaster seed skipped: %s", e)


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
                    (t["code"], t["name"], t["description"], TREE_CODE, t["code"], t["audience"], ["Seat master", "live"]))
    f = folder_path(cur, tree, PATH, "Seat master: employees, budgeted seats and the store summary, with filters.")
    for n, t in enumerate(TABLES):
        cur.execute("select id from rpt.report where code = %s", (t["code"],))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), f["id"], rpt, 10 * (n + 1)))
