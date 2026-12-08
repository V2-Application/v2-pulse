"""Retail Operations > RETAIL NAVIGATION > MASTERS > ESIC MASTER: the employee master (ESIC MASTER.xlsx, 10,723 rows, all 138 columns) as one report.

Source: V2RETAIL.PULSE.V_BI_ESIC_EMP_MASTER (built by the other builder; ROW_SEQ = the Excel row number).
PERSONAL DATA: Aadhaar, PAN, bank accounts, salaries, addresses, phone numbers and family dates of birth. The report is therefore limited to the
HR, EXEC and PLATFORM roles only - no store scope, no zonal/regional/HO-staff access - and has no dashboard."""
import json
import logging
import os
import uuid

TREE_CODE = "RETAIL_OPS"
PATH = ["RETAIL NAVIGATION", "MASTERS", "ESIC MASTER"]
AUDIENCE = ["HR", "EXEC", "PLATFORM"]

try:
    with open(os.path.join(os.path.dirname(__file__), "esic_choices.json"), encoding="utf-8") as _fh:
        CHOICES = json.load(_fh)
except Exception:  # noqa: BLE001
    CHOICES = {}

FILTERS = [("EMPLOYEE CODE", "EMPLOYEE_CODE", "contains"), ("NAME OF EMPLOYEE", "NAME_OF_EMPLOYEE", "contains"), ("ST CD", "ST_CD", "contains"),
           ("POSTED LOCATION", "POSTED_LOCATION", "contains"), ("COMPANY", "COMPANY", "select"), ("DEPARTMENT", "DEPARTMENT", "select"),
           ("DESIGNATION", "DESIGNATION", "select"), ("ROLE NAME", "ROLE_NAME", "select"), ("SEX", "SEX", "select"), ("STATES", "STATES", "select"),
           ("REPORTING HEAD NAME", "REPORTING_HEAD_NAME", "contains"), ("D O J", "D_O_J", "date"), ("D O L", "D_O_L", "date")]


def _report():
    where, params = [], {}
    for i, (label, col, kind) in enumerate(FILTERS, 1):
        if kind == "date":
            a, b = "d%d_from" % i, "d%d_to" % i
            where.append("(%%(%s)s is null or %s >= %%(%s)s) and (%%(%s)s is null or %s <= %%(%s)s)" % (a, col, a, b, col, b))
            params[a] = {"type": "date", "label": label + " from", "required": False, "max_len": 10}
            params[b] = {"type": "date", "label": label + " to", "required": False, "max_len": 10}
            continue
        pn = "f%d" % i
        choices = CHOICES.get(col) if kind == "select" else None
        if choices and len(choices) > 1:
            where.append("(%%(%s)s is null or upper(trim(%s)) = upper(%%(%s)s))" % (pn, col, pn))
            params[pn] = {"type": "str", "label": label, "required": False, "max_len": 120, "choices": choices}
        else:
            where.append("(%%(%s)s is null or %s ilike '%%%%' || %%(%s)s || '%%%%')" % (pn, col, pn))
            params[pn] = {"type": "str", "label": label + " (contains)", "required": False, "max_len": 80}
    sql = ("select * exclude (LAST_REFRESHED), LAST_REFRESHED \"LAST REFRESHED\"\nfrom V2RETAIL.PULSE.V_BI_ESIC_EMP_MASTER\nwhere %s\norder by ROW_SEQ"
           % "\n  and ".join(where))
    return dict(code="esic-master", name="ESIC master — employee master",
                description=("The ESIC employee master (10,723 rows, all 138 columns, in the file's row order). Contains personal data (Aadhaar, PAN, bank "
                             "accounts, salaries): HR, EXEC and PLATFORM roles only."),
                sql=sql, params=params, scope=None, audience=AUDIENCE, max_rows=20000)


TABLES = [_report()]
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


def seed(cur, rid):
    cur.execute("savepoint esicmaster_seed")
    try:
        _seed(cur)
        cur.execute("release savepoint esicmaster_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint esicmaster_seed")
        logging.getLogger("pulse").warning("esicmaster seed skipped: %s", e)


def _seed(cur):
    cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = %s", (TREE_CODE,))
    if not cur.fetchone():
        return
    tree = "dept:" + TREE_CODE
    t = TABLES[0]
    cur.execute("insert into data.query_def (code, name, sql_template, params, scope_column, permission, cache_seconds, max_rows)"
                " values (%s,%s,%s,%s,%s,'reports.view',1800,%s) on conflict (code) do update set name = excluded.name,"
                " sql_template = excluded.sql_template, params = excluded.params, scope_column = excluded.scope_column, max_rows = excluded.max_rows",
                (t["code"], t["name"], t["sql"], json.dumps(t["params"]), t["scope"], t["max_rows"]))
    # audience is enforced on every start (not only on first insert), so it cannot drift wider
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, audience_roles, tags)"
                " values (%s,%s,%s,'department',%s,'Data Platform','table',%s,%s,%s) on conflict (code) do update set name = excluded.name,"
                " description = excluded.description, audience_roles = excluded.audience_roles",
                (t["code"], t["name"], t["description"], TREE_CODE, t["code"], t["audience"], ["ESIC master", "personal data"]))
    f = None
    for name in PATH:
        f = _child(cur, tree, name, f) or _create(cur, tree, name, f, "ESIC employee master (personal data: HR / EXEC / PLATFORM only)." if name == PATH[-1] else "")
    cur.execute("select id from rpt.report where code = %s", (t["code"],))
    rpt = cur.fetchone()["id"]
    cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
    if not cur.fetchone():
        cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,10)", (uuid.uuid4(), f["id"], rpt))
