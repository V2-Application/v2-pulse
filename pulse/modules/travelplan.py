"""ANNUAL TRAVEL EXPENSES PLAN in Retail Operations > RETAIL NAVIGATION > ABP > ANNUAL TRAVEL PLAN: one report per sheet of the workbook, with the
sheet's own column names, plus a dashboard. Driven by travelplan_spec.py; filter dropdowns are filled from the real values in travelplan_choices.json
(written by load_travelplan.py). Source: GOLD.RPT_TRVPLAN_* -> PULSE.V_BI_TRVPLAN_*.

The HO sheet holds employee e-mail, mobile numbers and dates of birth, so every report and the dashboard are for management and finance roles only
(S.AUDIENCE), and nothing is limited by store (the rows are head-office seats, not stores)."""
import json
import os
import uuid

from . import travelplan_spec as S
from .bi_catalog import D, M, V

TREE_CODE = "RETAIL_OPS"
FOLDER = "ANNUAL TRAVEL PLAN"
CATEGORY = "Retail Operations reports"
PULSE = S.PULSE
AUDIENCE = S.AUDIENCE

try:
    with open(os.path.join(os.path.dirname(__file__), "travelplan_choices.json"), encoding="utf-8") as _fh:
        CHOICES = json.load(_fh)
except Exception:  # noqa: BLE001 - without the file the dropdowns become text filters
    CHOICES = {}


def _like(col, name):
    return "(%%(%s)s is null or %s ilike '%%%%' || %%(%s)s || '%%%%')" % (name, col, name)


def _table_report(t):
    # a literal % in a column alias (% TO  SALES, LYSP GW%) must be written %% because the query layer uses % for its parameters
    sel = ['%s "%s"' % (sn, c[0].replace("%", "%%")) for sn, c in zip(t["snakes"], t["columns"])] + ['LAST_REFRESHED "LAST REFRESHED"']
    by_display = dict(zip([c[0] for c in t["columns"]], t["snakes"]))
    where, params = [], {}
    for n, (display, kind) in enumerate(t["filters"], 1):
        col = by_display[display]
        if kind == "date":
            a, b = "d%d_from" % n, "d%d_to" % n
            where.append("(%%(%s)s is null or %s >= %%(%s)s) and (%%(%s)s is null or %s <= %%(%s)s)" % (a, col, a, b, col, b))
            params[a] = {"type": "date", "label": display + " from", "required": False, "max_len": 10}
            params[b] = {"type": "date", "label": display + " to", "required": False, "max_len": 10}
            continue
        name = "f%d" % n
        choices = CHOICES.get("%s|%s" % (t["key"], display)) if kind == "select" else None
        if choices:
            where.append("(%%(%s)s is null or upper(trim(%s)) = upper(%%(%s)s))" % (name, col, name))
            params[name] = {"type": "str", "label": display, "required": False, "max_len": 120, "choices": choices}
        else:
            where.append(_like(col, name))
            params[name] = {"type": "str", "label": display + " (contains)", "required": False, "max_len": 80}
    sql = "select %s\nfrom %s.%s\nwhere %s\norder by ROW_NO" % (",\n       ".join(sel), PULSE, t["view"], "\n  and ".join(where) or "1=1")
    return dict(code=t["code"], name=t["title"], description=t["desc"], view=t["view"], sql=sql, params=params,
                scope=None, audience=AUDIENCE)


TABLES = [_table_report(t) for t in S.TABLES]


def _sn(key, display):
    t = S.BY_KEY[key]
    return t["snakes"][[c[0] for c in t["columns"]].index(display)]


_E, _L = "Employee", "Location"
_K = "HO"
DATASETS = [dict(
    code="travelplan_ho", name="Annual travel plan - HO seat x month",
    description="The FY-26-27 travel expenses plan for the head-office seats: 7-day budget, hotel and fooding by employee and month (Apr-26 to Apr-27).",
    view="V_BI_TRVPLAN_HO", sql="select * from %s.V_BI_TRVPLAN_HO" % PULSE, snapshot_dim=None, scope=None, cache=1800, audience=AUDIENCE,
    refresh="Snapshot of %s; reload to refresh." % S.SOURCE_FILE,
    dimensions=[
        D("month", "Month", "MONTH", "date", "Time", "month"),
        D("region", "Region", "REGION_ZONE", group=_L), D("cluster", "Cluster", "CL", group=_L), D("location", "Location", "LOCATION_REGION", group=_L),
        D("company", "Company", "COMPANY", group=_L),
        D("department", "Department", "DEPARTMENT", group=_E), D("designation", "Designation", "DESIGNATION", group=_E),
        D("gender", "Gender", "GENDER", group=_E), D("emp_code", "Emp code", "EMP_CODE", group=_E),
        D("employee", "Employee", "NAME_OF_EMPLOYEE", group=_E),
        D("rm_name", "Reporting manager", "REPORTING_MANAGER_NM", group=_E),
        D("rm_desg", "Reporting manager designation", "REPORTING_MANAGER_DESG", group=_E)],
    measures=[
        M("budget", "7 days budget", _sn(_K, "EXPENSES 7 DAYS BGT AMT"), time_agg="sum"),
        M("hotel", "Hotel", _sn(_K, "HOTEL"), time_agg="sum"),
        M("fooding", "Fooding", _sn(_K, "FOODING"), time_agg="sum"),
        M("employees", "Employees", "S_NO", agg="count_distinct", time_agg="sum"),
        M("hotel_share", "Hotel % of budget", agg="ratio", num="hotel", den="budget", fmt="pct")])]

_ALL = ["employees", "budget", "hotel", "fooding", "hotel_share"]
_LOC = [{"dim": "region"}, {"dim": "cluster"}]


def _kpis(*items):
    w = 12 // len(items)
    return [V("k%d" % (i + 1), "kpi", t, i * w, 0, w, 2, measures=[m]) for i, (t, m) in enumerate(items)]


REPORTS = [dict(
    name="Annual travel plan — dashboard", category=CATEGORY, dataset="travelplan_ho", audience=AUDIENCE, report_code="travelplan-dashboard",
    description="The FY-26-27 travel expenses plan for the head-office seats: 7-day budget, hotel and fooding by region, cluster, designation, "
                "month and employee.",
    definition={"version": 1, "filters": [], "pages": [
        {"id": "p1", "name": "Overview", "slicers": _LOC + [{"dim": "department"}, {"dim": "designation"}],
         "visuals": _kpis(("Employees", "employees"), ("7 days budget", "budget"), ("Hotel", "hotel"), ("Fooding", "fooding")) + [
             V("c1", "column", "Budget by region", 0, 2, 6, 6, dims=["region"], measures=["budget"],
               sort={"by": "budget", "dir": "desc"}, limit=20),
             V("l1", "line", "Budget by month", 6, 2, 6, 6, dims=["month"], measures=["hotel", "fooding"], sort={"by": "month", "dir": "asc"}),
             V("t1", "table", "Designations", 0, 8, 12, 6, dims=["designation"], measures=_ALL, sort={"by": "budget", "dir": "desc"}, limit=50)]},
        {"id": "p2", "name": "Regions and clusters", "slicers": _LOC + [{"dim": "designation"}],
         "visuals": [
             V("t1", "table", "Regions", 0, 0, 12, 8, dims=["region"], measures=_ALL, sort={"by": "budget", "dir": "desc"}, limit=100),
             V("t2", "table", "Clusters", 0, 8, 12, 9, dims=["region", "cluster"], measures=_ALL, sort={"by": "budget", "dir": "desc"}, limit=200)]},
        {"id": "p3", "name": "Months", "slicers": _LOC,
         "visuals": [
             V("l1", "line", "7 days budget by month", 0, 0, 12, 6, dims=["month"], measures=["budget"], sort={"by": "month", "dir": "asc"}),
             V("t1", "table", "By month", 0, 6, 12, 8, dims=["month"], measures=_ALL, sort={"by": "month", "dir": "asc"}, limit=60)]},
        {"id": "p4", "name": "Employees", "slicers": _LOC + [{"dim": "department"}, {"dim": "designation"}, {"dim": "rm_name"}],
         "visuals": [
             V("b1", "bar", "Top 15 employees by budget", 0, 0, 5, 9, dims=["employee"], measures=["budget"],
               sort={"by": "budget", "dir": "desc"}, limit=15),
             V("t1", "table", "All employees", 5, 0, 7, 9, dims=["emp_code", "employee", "designation", "rm_name"], measures=_ALL[1:4],
               sort={"by": "budget", "dir": "desc"}, limit=1000)]}]})]


# ---------------------------------------------------------------- seed
PARENT = "ABP"   # Retail Operations > RETAIL NAVIGATION > ABP > ANNUAL TRAVEL PLAN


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


def _move(cur, f, dst):
    """Move folder f under dst, with everything inside it (the folder keeps its id, so links to it stay valid)."""
    new_path = dst["path"] + str(f["id"]) + "/"
    cur.execute("update nav.folder set path = %s || substr(path, length(%s) + 1) where path like %s", (new_path, f["path"], f["path"] + "%"))
    cur.execute("update nav.folder set parent_id = %s, updated_at = now() where id = %s returning id, path", (dst["id"], f["id"]))
    return cur.fetchone()


NAV_PARENT = "RETAIL NAVIGATION"   # ABP is filed under Retail Operations > RETAIL NAVIGATION


def _abp(cur, tree):
    """The ABP folder wherever it is filed; created under RETAIL NAVIGATION if missing, and moved there (with everything inside it, same ids so the
    HL links keep working) if it is still at the top level. Safe to run on every start, whichever pack seeds first."""
    nav = _child(cur, tree, NAV_PARENT, None)
    cur.execute("select id, path, parent_id from nav.folder where tree = %s and section = 'reports' and lower(name) = lower(%s) and not is_archived"
                " order by (parent_id is null), created_at limit 1", (tree, PARENT))
    abp = cur.fetchone()
    if not abp:
        return _create(cur, tree, PARENT, nav, "Annual business plan (ABP) reports.")
    if nav and abp["parent_id"] != nav["id"] and abp["id"] != nav["id"]:
        abp = _move(cur, abp, nav)
    return abp


def _folder(cur, tree, name, desc):
    """Retail Operations > ABP > ANNUAL TRAVEL PLAN. ABP is created if missing; an ANNUAL TRAVEL PLAN folder filed at the top level by the first
    version is moved under ABP; otherwise it is created there. Returns the id of ANNUAL TRAVEL PLAN."""
    abp = _abp(cur, tree)
    f = _child(cur, tree, name, abp)
    if not f:
        old = _child(cur, tree, name, None)
        f = _move(cur, old, abp) if old else _create(cur, tree, name, abp, desc)
    return f["id"]


def seed(cur, rid):
    """Table reports, the dashboard link and the Retail Operations > ANNUAL TRAVEL PLAN folder."""
    cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = %s", (TREE_CODE,))
    if not cur.fetchone():
        return
    tree = "dept:" + TREE_CODE
    for t in TABLES:
        cur.execute("insert into data.query_def (code, name, sql_template, params, scope_column, permission, cache_seconds, max_rows)"
                    " values (%s,%s,%s,%s,%s,'reports.view',1800,100000) on conflict (code) do update set name = excluded.name,"
                    " sql_template = excluded.sql_template, params = excluded.params, scope_column = excluded.scope_column",
                    (t["code"], t["name"], t["sql"], json.dumps(t["params"]), t["scope"]))
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','table',%s,%s,%s) on conflict (code) do update set name = excluded.name,"
                    " description = excluded.description",
                    (t["code"], t["name"], t["description"], TREE_CODE, t["code"], t["audience"], ["Annual travel", "live"]))
    for dash in REPORTS:
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,%s) on conflict (code) do update set url = excluded.url",
                    (dash["report_code"], dash["name"], dash["description"], TREE_CODE, "/reports/dynamic/%s" % rid(dash), dash["audience"],
                     ["Annual travel", "dashboard"]))
    fid = _folder(cur, tree, FOLDER, "The FY-26-27 travel expenses plan: every sheet as a report, with filters, and a dashboard.")
    for n, code in enumerate([t["code"] for t in TABLES] + [r["report_code"] for r in REPORTS]):
        cur.execute("select id from rpt.report where code = %s", (code,))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (fid, rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), fid, rpt, 10 * (n + 1)))
