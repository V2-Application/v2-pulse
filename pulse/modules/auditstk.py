"""Audit department > 0003 SYS STK: the SAP system stock of storage location 0003 by store and material (Excel "0003 SYS STK", 2 sheets), plus a dashboard.

The Audit department is created here if it does not exist yet (a functional department under "Departments", so it becomes the Audit tab of the report
library). Portal admins see the tab at once; Audit staff see it when the HRMS Audit department is mapped to "Audit" in Admin > Departments.

  auditstk-detail   one row per store x material (about 620,000 rows): V2RETAIL.PULSE.V_BI_ST_SYS_STK_0003     store scope applies (PLNT)
  auditstk-pivot    one row per store (434): quantity and value:     V2RETAIL.PULSE.V_BI_ST_SYS_STK_0003_PIVOT   store scope applies (PLNT)
  dashboard         stock quantity and value by zone, region, cluster, state and store (dataset auditstk_pivot)

Column names are the sheets' own (PLNT, NAME 1, MATL GROUP, MATERIAL, MATERIAL DESCRIPTION, SLOC, QTY, VAL / SUM OF QTY, SUM OF VAL). The material numbers are shown as
plain text so they are not split with thousand separators. The PULSE views are refreshed daily by the other builder's Snowflake task (08:30 IST)."""
import json
import os
import uuid

from .bi_catalog import D, M, V

TREE_CODE = "AUDIT"
DEPT_NAME = "Audit"
FOLDER = "0003 SYS STK"
CATEGORY = "Audit reports"
PULSE = "V2RETAIL.PULSE"
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "FINANCE", "ZONAL_HEAD", "REGIONAL_HEAD"]
DETAIL_VIEW, PIVOT_VIEW = "V_BI_ST_SYS_STK_0003", "V_BI_ST_SYS_STK_0003_PIVOT"

try:
    with open(os.path.join(os.path.dirname(__file__), "auditstk_choices.json"), encoding="utf-8") as _fh:
        CHOICES = json.load(_fh)
except Exception:  # noqa: BLE001 - without the file the dropdowns become text filters
    CHOICES = {}


def _like(col, name):
    return "(%%(%s)s is null or %s ilike '%%%%' || %%(%s)s || '%%%%')" % (name, col, name)


def _table_report(code, name, desc, view, select, filters, order, max_rows):
    """filters: (label, column expression, kind, choices key). kind 'select' uses the dropdown list when there is one, else 'contains'."""
    where, params = ["{scope}"], {}
    for n, (label, col, kind, key) in enumerate(filters, 1):
        pn = "f%d" % n
        choices = CHOICES.get(key) if kind == "select" else None
        if choices:
            where.append("(%%(%s)s is null or upper(trim(%s)) = upper(%%(%s)s))" % (pn, col, pn))
            params[pn] = {"type": "str", "label": label, "required": False, "max_len": 120, "choices": choices}
        else:
            where.append(_like(col, pn))
            params[pn] = {"type": "str", "label": label + " (contains)", "required": False, "max_len": 80}
    sql = "select %s\nfrom %s.%s\nwhere %s\norder by %s" % (",\n       ".join(select), PULSE, view, "\n  and ".join(where), order)
    return dict(code=code, name=name, description=desc, sql=sql, params=params, scope="PLNT", audience=AUDIENCE, max_rows=max_rows)


_COMMON_FILTERS = [("PLNT", '"PLNT"', "contains", None), ("NAME 1", '"NAME 1"', "contains", None), ("STATE", '"STATE"', "select", "STATE"),
                   ("ZONE_CODE", '"ZONE_CODE"', "select", "ZONE_CODE"), ("REGION_CODE", '"REGION_CODE"', "select", "REGION_CODE"),
                   ("CLUSTER_CODE", '"CLUSTER_CODE"', "select", "CLUSTER_CODE")]

TABLES = [
    _table_report(
        "auditstk-detail", "0003 SYS STK — store and material detail",
        "System stock of storage location 0003 by store and material (about 620,000 rows, so filter by store, zone, region, cluster or material first; the grid "
        "shows up to the first 100,000 rows of what you filter). Same as the detail sheet of the 0003 SYS STK Excel; refreshed daily.",
        DETAIL_VIEW,
        ['"PLNT"', '"NAME 1"', '"MATL GROUP"::varchar "MATL GROUP"', '"MATERIAL"::varchar "MATERIAL"', '"MATERIAL DESCRIPTION"', '"SLOC"::varchar "SLOC"',
         '"QTY"', '"VAL"', '"STATE"', '"ZONE_CODE"', '"REGION_CODE"', '"CLUSTER_CODE"', '"LAST_REFRESHED" "LAST REFRESHED"'],
        _COMMON_FILTERS + [("MATL GROUP", '"MATL GROUP"::varchar', "contains", None), ("MATERIAL", '"MATERIAL"::varchar', "contains", None),
                           ("MATERIAL DESCRIPTION", '"MATERIAL DESCRIPTION"', "contains", None)],
        '"PLNT", "MATERIAL"', 100000),
    _table_report(
        "auditstk-pivot", "0003 SYS STK — store pivot",
        "System stock of storage location 0003, one row per store: sum of quantity and sum of value. Same as the pivot sheet of the 0003 SYS STK Excel; refreshed daily.",
        PIVOT_VIEW,
        ['"PLNT"', '"NAME 1"', '"SUM OF QTY"', '"SUM OF VAL"', '"STATE"', '"ZONE_CODE"', '"REGION_CODE"', '"CLUSTER_CODE"', '"LAST_REFRESHED" "LAST REFRESHED"'],
        _COMMON_FILTERS, '"SUM OF VAL" desc', 5000),
]

_S = "Store"
DASH_VIEW = "V_BI_AUDITSTK_PIVOT"   # plain-named copy of the pivot (the dashboard engine only accepts plain column names); created by build_auditstk.py
DATASETS = [dict(
    code="auditstk_pivot", name="0003 SYS STK - store",
    description="System stock of storage location 0003 by store: quantity and value, with zone, region, cluster and state.",
    view=DASH_VIEW, sql="select * from %s.%s" % (PULSE, DASH_VIEW), snapshot_dim=None, scope="PLNT", cache=1800, audience=AUDIENCE,
    refresh="Daily snapshot (the stock of the previous night's SAP pull).",
    dimensions=[D("store", "Store code", "PLNT", group=_S), D("store_name", "Store", "NAME_1", group=_S), D("state", "State", "STATE", group=_S),
                D("zone", "Zone", "ZONE_CODE", group=_S), D("region", "Region", "REGION_CODE", group=_S), D("cluster", "Cluster", "CLUSTER_CODE", group=_S)],
    measures=[M("qty", "Stock quantity", "SUM_OF_QTY", time_agg="sum"), M("val", "Stock value", "SUM_OF_VAL", time_agg="sum"),
              M("stores", "Stores", "PLNT", agg="count_distinct", time_agg="sum"),
              M("val_per_store", "Value per store", agg="ratio", num="val", den="stores", fmt="num")])]

_ALL = ["stores", "qty", "val", "val_per_store"]
_LOC = [{"dim": "zone"}, {"dim": "region"}, {"dim": "cluster"}, {"dim": "state"}]


def _kpis(*items):
    w = 12 // len(items)
    return [V("k%d" % (i + 1), "kpi", t, i * w, 0, w, 2, measures=[m]) for i, (t, m) in enumerate(items)]


REPORTS = [dict(
    name="0003 SYS STK — dashboard", category=CATEGORY, dataset="auditstk_pivot", audience=AUDIENCE, report_code="auditstk-dashboard",
    description="System stock of storage location 0003: quantity and value by zone, region, cluster, state and store.",
    definition={"version": 1, "filters": [], "pages": [
        {"id": "p1", "name": "Overview", "slicers": _LOC,
         "visuals": _kpis(("Stores", "stores"), ("Stock quantity", "qty"), ("Stock value", "val"), ("Value per store", "val_per_store")) + [
             V("c1", "column", "Stock value by zone", 0, 2, 6, 6, dims=["zone"], measures=["val"], sort={"by": "val", "dir": "desc"}, limit=12),
             V("b1", "bar", "Top 15 stores by value", 6, 2, 6, 6, dims=["store_name"], measures=["val"], sort={"by": "val", "dir": "desc"}, limit=15),
             V("t1", "table", "Zones", 0, 8, 12, 6, dims=["zone"], measures=_ALL, sort={"by": "val", "dir": "desc"}, limit=50)]},
        {"id": "p2", "name": "Regions and clusters", "slicers": _LOC,
         "visuals": [V("t1", "table", "Regions", 0, 0, 12, 8, dims=["zone", "region"], measures=_ALL, sort={"by": "val", "dir": "desc"}, limit=100),
                     V("t2", "table", "Clusters", 0, 8, 12, 9, dims=["zone", "region", "cluster"], measures=_ALL, sort={"by": "val", "dir": "desc"}, limit=200)]},
        {"id": "p3", "name": "States", "slicers": _LOC,
         "visuals": [V("c1", "column", "Stock value by state", 0, 0, 12, 6, dims=["state"], measures=["val"], sort={"by": "val", "dir": "desc"}, limit=30),
                     V("t1", "table", "States", 0, 6, 12, 8, dims=["state"], measures=_ALL, sort={"by": "val", "dir": "desc"}, limit=60)]},
        {"id": "p4", "name": "Stores", "slicers": _LOC,
         "visuals": [V("t1", "table", "All stores", 0, 0, 12, 12, dims=["store", "store_name", "state", "zone", "region", "cluster"],
                       measures=["qty", "val"], sort={"by": "val", "dir": "desc"}, limit=1000)]}]})]


# ---------------------------------------------------------------- seed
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


def _ensure_department(cur):
    """The Audit functional department (same kind of node as Retail Operations, HR ...). False when the department tree has not been created yet."""
    cur.execute("select id, path from iam.org_node where node_type = 'dept_root' and code = 'DEPT'")
    root = cur.fetchone()
    if not root:
        return False
    cur.execute("insert into iam.org_node (node_type, code, name, parent_id, path, source, attrs, is_active)"
                " values ('dept', %s, %s, %s, '/', 'sync', '{}', true)"
                " on conflict (node_type, code) do update set is_active = true, updated_at = now() returning id", (TREE_CODE, DEPT_NAME, root["id"]))
    nid = cur.fetchone()["id"]
    cur.execute("update iam.org_node set parent_id = %s, path = %s where id = %s and (parent_id is distinct from %s or path = '/')",
                (root["id"], root["path"] + str(nid) + "/", nid, root["id"]))
    return True


def seed(cur, rid):
    """The Audit department, its table reports, the dashboard link and the Audit > 0003 SYS STK folder. A failure here is logged and rolled back to a
    savepoint, so it can never stop V2Pulse from starting or undo the other packs' seeding."""
    cur.execute("savepoint auditstk_seed")
    try:
        _seed(cur, rid)
        cur.execute("release savepoint auditstk_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint auditstk_seed")
        import logging
        logging.getLogger("pulse").warning("auditstk seed skipped: %s", e)


def _seed(cur, rid):
    if not _ensure_department(cur):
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
                    (t["code"], t["name"], t["description"], TREE_CODE, t["code"], t["audience"], ["0003 SYS STK", "live"]))
    for dash in REPORTS:
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,%s) on conflict (code) do update set url = excluded.url",
                    (dash["report_code"], dash["name"], dash["description"], TREE_CODE, "/reports/dynamic/%s" % rid(dash), dash["audience"],
                     ["0003 SYS STK", "dashboard"]))
    rp = _child(cur, tree, "REPORT FORMATS", None) or _create(cur, tree, "REPORT FORMATS", None, "")   # Audit > REPORT FORMATS > <folder> (was REPORTS until 14-Dec-2026)
    f = _child(cur, tree, FOLDER, rp) or _create(cur, tree, FOLDER, rp, "System stock of storage location 0003 by store and material, with a dashboard.")
    for n, code in enumerate([t["code"] for t in TABLES] + [r["report_code"] for r in REPORTS]):
        cur.execute("select id from rpt.report where code = %s", (code,))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), f["id"], rpt, 10 * (n + 1)))
