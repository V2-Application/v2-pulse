"""Retail Operations > RETAIL NAVIGATION > MASTERS > PLANNOGRAM MASTER: the planogram workbook (FINAL -H _PLANOGRAM ... ALL STORE.xlsb), one report per
sheet (15), every column, in the sheet's row order, with filters (dropdowns filled from the real values in plnmaster_choices.json).

Source: V2RETAIL.PULSE.V_BI_PLNG_<SHEET> (built by the other builder; ROW_SEQ = the Excel row number). Sheets with a store code (ST_CD) apply store
scope, so zonal and regional heads see their own stores. The 04-ST BOM sheet has 161,629 rows: the grid shows the first 100,000 rows of what you filter."""
import json
import logging
import os
import uuid

TREE_CODE = "RETAIL_OPS"
PATH = ["RETAIL NAVIGATION", "MASTERS", "PLANNOGRAM MASTER"]
PULSE = "V2RETAIL.PULSE"
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "FINANCE", "ZONAL_HEAD", "REGIONAL_HEAD"]

try:
    with open(os.path.join(os.path.dirname(__file__), "plnmaster_choices.json"), encoding="utf-8") as _fh:
        CHOICES = json.load(_fh)
except Exception:  # noqa: BLE001
    CHOICES = {}

# key, sheet, store-level?, filters [(column, kind)]  kind: select (dropdown when there is a list, else contains) | contains | date
SHEETS = [
    ("SHEET_SUMMARY", "00-SHEET SUMMARY-STATUS", False, [("SHEET_NAME", "contains")]),
    ("ST_DISP_MBQ", "01 ST-DISP MBQ DETALS", True, [("ST_CD", "contains"), ("ST_NM", "contains"), ("FIXT_TYPE", "select")]),
    ("ST_FLR_FIX", "02 ST_FLR_FIX", True, [("PAN_INDIA_FLOOR_FIXTURE_DETAILS_SEPT_25_ZONE", "select"), ("REG", "select"), ("CM", "select"),
                                           ("ST_CD", "contains"), ("ST_NM", "contains"), ("ST_OP_DATE", "date")]),
    ("NATIONAL_MODEL", "03-NATIONAL-MODEL", False, [("SEG", "select"), ("DIV", "select"), ("SUB_DIV", "select"), ("MAJ_CAT", "contains"),
                                                    ("STATUS", "select"), ("SSN", "select"), ("MJ_STAT", "select")]),
    ("NATIONAL_MODEL_2", "03-NATIONAL-MODEL (2)", False, [("SEG", "select"), ("DIV", "select"), ("SUB_DIV", "select"), ("MAJ_CAT", "contains"),
                                                          ("SSN", "select"), ("MJ_STAT", "select")]),
    ("ST_BOM", "04-ST BOM", True, [("ST_CD", "contains"), ("ST", "contains"), ("SEG", "select"), ("DIV", "select"), ("SUB_DIV", "select"),
                                   ("MAJ_CAT", "select"), ("STATUS", "select"), ("SSN", "select"), ("DISP_STATUS", "select"), ("DPN", "select")]),
    ("ST_BOM_SUMMARY", "05-ST BOM-SUMMARY", True, [("ST_CD", "contains"), ("ST_NM", "contains"), ("STATUS", "select"), ("TAG_DC", "select"),
                                                   ("FATHER_ATTRIBUTES_NEW", "select"), ("ARTICLE", "contains"), ("OP_DT", "date")]),
    ("ST_BOM_SUMMARY_2", "ST BOM-SUMMARY (2)", True, [("ST_CD", "contains"), ("ST_NM", "contains"), ("FATHER_ATTRIBUTES_NEW", "select"),
                                                      ("ARTICLE", "contains"), ("OP_DT", "date")]),
    ("DC_BOM_SUMMARY", "06-DC-BOM", False, [("TAG_DC", "select"), ("ARTICLE", "contains")]),
    ("CO_BOM_SUMMARY", "06-CO-BOM SUMMARY", False, [("ARTICLE", "contains")]),
    ("NT_SUMMARY", "NT SUMMARY", True, [("ST_CD", "contains"), ("ST_NM", "contains"), ("ITEM", "select"), ("ARTICLE", "contains")]),
    ("NT_SUMMARY_2", "NT SUMMARY (2)", True, [("ST_CD", "contains"), ("ST_NM", "contains"), ("ITEM", "select")]),
    ("REMARKS", "REMARKS", False, []),
    ("RAW_DATA", "RAW-DATA", True, [("ST_CD", "contains"), ("ST_NM", "contains"), ("MAJ_CAT", "contains")]),
    ("NOCH_MASTER", "NOCH MASTER", False, [("SEG", "select"), ("DIV", "select"), ("SUB_DIV", "select"), ("MAJ_CAT", "contains"),
                                           ("STATUS", "select"), ("DPN", "select")]),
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
    sql = ("select * exclude (LAST_REFRESHED), LAST_REFRESHED \"LAST REFRESHED\"\nfrom %s.V_BI_PLNG_%s\nwhere %s\norder by ROW_SEQ"
           % (PULSE, key, "\n  and ".join(where) or "1=1"))
    return dict(code="plng-" + key.lower().replace("_", "-"), name="Planogram — %02d %s" % (n, sheet),
                description="The '%s' sheet of the planogram master (all stores), every column in the sheet's row order." % sheet,
                sql=sql, params=params, scope="ST_CD" if store else None, audience=AUDIENCE, max_rows=100000)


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
    cur.execute("savepoint plnmaster_seed")
    try:
        _seed(cur)
        cur.execute("release savepoint plnmaster_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint plnmaster_seed")
        logging.getLogger("pulse").warning("plnmaster seed skipped: %s", e)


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
                    (t["code"], t["name"], t["description"], TREE_CODE, t["code"], t["audience"], ["Planogram master", "live"]))
    f = folder_path(cur, tree, PATH, "Planogram master (all stores): every sheet as a report, with filters.")
    for n, t in enumerate(TABLES):
        cur.execute("select id from rpt.report where code = %s", (t["code"],))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), f["id"], rpt, 10 * (n + 1)))
