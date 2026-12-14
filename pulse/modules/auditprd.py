"""Audit department > 0005 PRD: stock in storage location 0005 ("Grt Stock", store -> hub GRT returns) by handling unit, as in the Excel "ST_PRD STATUS" workbook
(DETAILS and SUMMARY sheets), plus a dashboard.

  auditprd-details   one row per HU (about 17,500): the DETAILS sheet's columns             V2RETAIL.PULSE.V_BI_AUDITPRD_DETAILS   store scope applies (Ship. Point)
  auditprd-summary   one row per store (350): HU counts and values, >3 days, trading / not trading   V_BI_AUDITPRD_SUMMARY   store scope applies (ST CD)
  dashboard          HUs, >3 days HUs and value by zone, region, state, store, ageing, trading and month (dataset auditprd_hu)

The PULSE views are plain-named views over the GOLD logic views (build_auditprd.py), so any later change to the GOLD scope / destination-hub columns shows up by itself.
The sheet's own Store / Ship to Party columns are empty in the Excel as well. Value is in rupees (the sheet's total row is in lakhs)."""
import json
import logging
import os
import uuid

from .bi_catalog import D, M, V

TREE_CODE = "AUDIT"
DEPT_NAME = "Audit"
FOLDER = "0005 PRD"
CATEGORY = "Audit reports"
PULSE = "V2RETAIL.PULSE"
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "FINANCE", "ZONAL_HEAD", "REGIONAL_HEAD"]
DETAILS_VIEW, SUMMARY_VIEW = "V_BI_AUDITPRD_DETAILS", "V_BI_AUDITPRD_SUMMARY"

try:
    with open(os.path.join(os.path.dirname(__file__), "auditprd_choices.json"), encoding="utf-8") as _fh:
        CHOICES = json.load(_fh)
except Exception:  # noqa: BLE001 - without the file the dropdowns become text filters
    CHOICES = {}


def _like(col, name):
    return "(%%(%s)s is null or %s::varchar ilike '%%%%' || %%(%s)s || '%%%%')" % (name, col, name)


def _table_report(code, name, desc, view, scope_col, select, filters, order):
    """filters: (label, column, kind, choices key); kind 'select' (dropdown when there is a list, else contains), 'contains' or 'date'."""
    where, params = ["{scope}"], {}
    for n, (label, col, kind, key) in enumerate(filters, 1):
        if kind == "date":
            a, b = "d%d_from" % n, "d%d_to" % n
            where.append("(%%(%s)s is null or %s >= %%(%s)s) and (%%(%s)s is null or %s <= %%(%s)s)" % (a, col, a, b, col, b))
            params[a] = {"type": "date", "label": label + " from", "required": False, "max_len": 10}
            params[b] = {"type": "date", "label": label + " to", "required": False, "max_len": 10}
            continue
        pn = "f%d" % n
        choices = CHOICES.get(key) if kind == "select" else None
        if choices:
            where.append("(%%(%s)s is null or upper(trim(%s)) = upper(%%(%s)s))" % (pn, col, pn))
            params[pn] = {"type": "str", "label": label, "required": False, "max_len": 120, "choices": choices}
        else:
            where.append(_like(col, pn))
            params[pn] = {"type": "str", "label": label + " (contains)", "required": False, "max_len": 80}
    sql = "select %s\nfrom %s.%s\nwhere %s\norder by %s" % (",\n       ".join(select), PULSE, view, "\n  and ".join(where), order)
    return dict(code=code, name=name, description=desc, sql=sql, params=params, scope=scope_col, audience=AUDIENCE, max_rows=100000)


TABLES = [
    _table_report(
        "auditprd-details", "0005 PRD — HU details",
        "Every handling unit sitting in storage location 0005 (Grt Stock, store to hub) with its store, segment, trading / not trading, created date, quantity, value "
        "and ageing. Same columns as the DETAILS sheet of the ST_PRD STATUS Excel (Store and Ship to Party are empty there too). Refreshed daily.",
        DETAILS_VIEW, "SHIP_POINT",
        ["ZONE \"ZONE\"", "SHIP_POINT \"Ship. Point\"", "SHIP_PARTY \"Ship. Party\"", "SLOC_DESC \"S.Loc Desc.\"", "STORAGE_LOC \"Storage Loc\"", "FROM_TO \"FROM TO\"",
         "DEST_STORE \"Store\"", "DEST_SHIP_TO \"Ship to Party\"", "SEG \"SEG\"", "DIV_TYPE \"DIV_TYPE\"", "CREATED_DATE \"Created Date\"", "HU_NO \"HU No\"",
         "CNT \"Count\"", "PRE_PACK_NET_QTY \"Pre Pack Net Qty\"", "VALUE \"Value\"", "AGEING \"Ageing\"", "AGEING_STATUS \"Ageing Status\"",
         "STORE_REMARKS \"STORE REMARKS\"", "INV_REMARKS \"INV REMARKS\"", "CLOSING_DATE \"CLOSING DATE\"", "LAST_REFRESHED \"LAST REFRESHED\""],
        [("ZONE", "ZONE", "select", "ZONE"), ("Ship. Point", "SHIP_POINT", "contains", None), ("Ship. Party", "SHIP_PARTY", "contains", None),
         ("SEG", "SEG", "select", "SEG"), ("DIV_TYPE", "DIV_TYPE", "select", "DIV_TYPE"), ("Ageing Status", "AGEING_STATUS", "select", "AGEING_STATUS"),
         ("HU No", "HU_NO", "contains", None), ("Created Date", "CREATED_DATE", "date", None)],
        "ZONE, SHIP_POINT, CREATED_DATE, HU_NO"),
    _table_report(
        "auditprd-summary", "0005 PRD — stores GRT summary",
        "One row per store: handling units and value in storage location 0005, how many are older than 3 days, split into trading and not trading. Same as the SUMMARY "
        "sheet of the ST_PRD STATUS Excel. Refreshed daily.",
        SUMMARY_VIEW, "ST_CD",
        ["ZONE \"ZONE\"", "ST_CD \"ST CD\"", "ST_NM \"ST NM\"", "GT3_HU_COUNT \"> 3 DAYS HU COUNT\"", "GT3_HU_VAL \"> 3 DAYS HU VAL\"", "TTL_HU \"TTL HU\"",
         "TTL_VALUE \"TTL VALUE\"", "TRD_GT3_HU_COUNT \"TRADING > 3 DAYS HU COUNT\"", "TRD_TTL_HU \"TRADING TTL HU COUNT\"", "TRD_TTL_QTY \"TRADING TTL QTY\"",
         "TRD_TTL_VALUE \"TRADING TTL Value\"", "TRD_GT3_HU_VAL \"TRADING > 3 DAYS HU VAL\"", "NT_GT3_HU_COUNT \"NOT TRADING > 3 DAYS HU COUNT\"",
         "NT_TTL_HU \"NOT TRADING TTL HU COUNT\"", "NT_TTL_QTY \"NOT TRADING TTL QTY\"", "NT_TTL_VALUE \"NOT TRADING TTL Value\"",
         "NT_GT3_HU_VAL \"NOT TRADING > 3 DAYS HU VAL\"", "CLOSING_DATE \"CLOSING DATE\"", "LAST_REFRESHED \"LAST REFRESHED\""],
        [("ZONE", "ZONE", "select", "ZONE"), ("ST CD", "ST_CD", "contains", None), ("ST NM", "ST_NM", "contains", None)],
        "TTL_HU desc"),
]

_S, _H = "Store", "HU"
DATASETS = [dict(
    code="auditprd_hu", name="0005 PRD - HU",
    description="Handling units in storage location 0005 (Grt Stock, store to hub): count, quantity, value and >3-days, by zone, region, state, store, segment, trading and ageing.",
    view=DETAILS_VIEW, sql="select * from %s.%s" % (PULSE, DETAILS_VIEW), snapshot_dim=None, scope="SHIP_POINT", cache=1800, audience=AUDIENCE,
    refresh="Daily snapshot of the store stock pull.",
    dimensions=[
        D("date", "Created date", "CREATED_DATE", "date", "Time", "day"), D("month", "Created month", "CREATED_MONTH", "date", "Time", "month"),
        D("zone", "Zone", "ZONE", group=_S), D("region", "Region", "REGION", group=_S), D("state", "State", "STATE", group=_S),
        D("store", "Store code", "SHIP_POINT", group=_S), D("store_name", "Store", "SHIP_PARTY", group=_S),
        D("seg", "Segment", "SEG", group=_H), D("div_type", "Trading / not trading", "DIV_TYPE", group=_H), D("ageing_status", "Ageing", "AGEING_STATUS", group=_H)],
    measures=[
        M("hus", "HUs", "CNT", time_agg="sum"), M("gt3_hus", "HUs older than 3 days", "GT3_CNT", time_agg="sum"),
        M("qty", "Quantity", "PRE_PACK_NET_QTY", time_agg="sum"), M("value", "Value", "VALUE", time_agg="sum"),
        M("gt3_val", "Value older than 3 days", "GT3_VAL", time_agg="sum"),
        M("stores", "Stores", "SHIP_POINT", agg="count_distinct", time_agg="sum"),
        M("gt3_share", "% of HUs older than 3 days", agg="ratio", num="gt3_hus", den="hus", fmt="pct"),
        M("value_per_hu", "Value per HU", agg="ratio", num="value", den="hus", fmt="num")])]

_ALL = ["hus", "gt3_hus", "gt3_share", "qty", "value", "gt3_val"]
_LOC = [{"dim": "zone"}, {"dim": "region"}, {"dim": "state"}]


def _kpis(*items):
    w = 12 // len(items)
    return [V("k%d" % (i + 1), "kpi", t, i * w, 0, w, 2, measures=[m]) for i, (t, m) in enumerate(items)]


REPORTS = [dict(
    name="0005 PRD — dashboard", category=CATEGORY, dataset="auditprd_hu", audience=AUDIENCE, report_code="auditprd-dashboard",
    description="Handling units in storage location 0005 (store to hub GRT): how many, how old, how much they are worth, by zone, region, state, store, trading and month.",
    definition={"version": 1, "filters": [], "pages": [
        {"id": "p1", "name": "Overview", "slicers": _LOC + [{"dim": "div_type"}, {"dim": "seg"}],
         "visuals": _kpis(("HUs", "hus"), ("HUs older than 3 days", "gt3_hus"), ("Value", "value"), ("Value older than 3 days", "gt3_val")) + [
             V("c1", "column", "HUs older than 3 days by zone", 0, 2, 6, 6, dims=["zone"], measures=["gt3_hus", "hus"], sort={"by": "gt3_hus", "dir": "desc"}, limit=12),
             V("b1", "bar", "Top 15 stores by HUs older than 3 days", 6, 2, 6, 6, dims=["store_name"], measures=["gt3_hus"], sort={"by": "gt3_hus", "dir": "desc"}, limit=15),
             V("t1", "table", "Zones", 0, 8, 12, 6, dims=["zone"], measures=_ALL, sort={"by": "gt3_hus", "dir": "desc"}, limit=50)]},
        {"id": "p2", "name": "Ageing and trading", "slicers": _LOC,
         "visuals": [
             V("c1", "column", "HUs by ageing", 0, 0, 4, 6, dims=["ageing_status"], measures=["hus"], limit=5),
             V("c2", "column", "HUs by trading / not trading", 4, 0, 4, 6, dims=["div_type"], measures=["hus", "gt3_hus"], limit=5),
             V("c3", "column", "HUs by segment", 8, 0, 4, 6, dims=["seg"], measures=["hus", "gt3_hus"], limit=10),
             V("t1", "table", "Trading and segment", 0, 6, 12, 8, dims=["div_type", "seg"], measures=_ALL, sort={"by": "hus", "dir": "desc"}, limit=50)]},
        {"id": "p3", "name": "Regions and states", "slicers": _LOC + [{"dim": "div_type"}],
         "visuals": [V("t1", "table", "Regions", 0, 0, 12, 8, dims=["zone", "region"], measures=_ALL, sort={"by": "gt3_hus", "dir": "desc"}, limit=100),
                     V("t2", "table", "States", 0, 8, 12, 9, dims=["state"], measures=_ALL, sort={"by": "gt3_hus", "dir": "desc"}, limit=60)]},
        {"id": "p4", "name": "Created month", "slicers": _LOC,
         "visuals": [V("l1", "line", "HUs by created month", 0, 0, 12, 6, dims=["month"], measures=["hus", "gt3_hus"], sort={"by": "month", "dir": "asc"}),
                     V("t1", "table", "By created month", 0, 6, 12, 8, dims=["month"], measures=_ALL, sort={"by": "month", "dir": "asc"}, limit=60)]},
        {"id": "p5", "name": "Stores", "slicers": _LOC + [{"dim": "div_type"}],
         "visuals": [V("t1", "table", "All stores", 0, 0, 12, 12, dims=["store", "store_name", "zone", "region"], measures=_ALL,
                       sort={"by": "gt3_hus", "dir": "desc"}, limit=500)]}]})]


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
    """The Audit functional department (shared with the 0003 SYS STK pack; either pack creates it, both are idempotent)."""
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
    """The Audit department (if missing), the table reports, the dashboard link and the Audit > 0005 PRD folder. A failure is logged and rolled back to a
    savepoint, so it can never stop V2Pulse from starting or undo the other packs' seeding."""
    cur.execute("savepoint auditprd_seed")
    try:
        _seed(cur, rid)
        cur.execute("release savepoint auditprd_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint auditprd_seed")
        logging.getLogger("pulse").warning("auditprd seed skipped: %s", e)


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
                    (t["code"], t["name"], t["description"], TREE_CODE, t["code"], t["audience"], ["0005 PRD", "live"]))
    for dash in REPORTS:
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,%s) on conflict (code) do update set url = excluded.url",
                    (dash["report_code"], dash["name"], dash["description"], TREE_CODE, "/reports/dynamic/%s" % rid(dash), dash["audience"],
                     ["0005 PRD", "dashboard"]))
    rp = _child(cur, tree, "REPORT FORMATS", None) or _create(cur, tree, "REPORT FORMATS", None, "")   # Audit > REPORT FORMATS > <folder> (was REPORTS until 14-Dec-2026)
    f = _child(cur, tree, FOLDER, rp) or _create(cur, tree, FOLDER, rp, "Stock in storage location 0005 (store to hub GRT) by handling unit, with a dashboard.")
    for n, code in enumerate([t["code"] for t in TABLES] + [r["report_code"] for r in REPORTS]):
        cur.execute("select id from rpt.report where code = %s", (code,))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), f["id"], rpt, 10 * (n + 1)))
