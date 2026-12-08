"""POWER AND FUEL ABP PLAN FY-26-27 in Retail Operations > ABP > ANNUAL POWER AND FUEL PLAN: one report per data sheet of the workbook, with the sheet's own column
names, plus a dashboard. Driven by powerfuel_spec.py; filter dropdowns are filled from the real values in powerfuel_choices.json (written by
load_powerfuel.py). Source: GOLD.RPT_POWFUEL_* -> PULSE.V_BI_POWFUEL_*.

  powerfuel-plan / -oneliner     store level (LOC-CD): store scope applies, so zonal and regional heads see their own stores
  powerfuel-zone / -cluster / -region    roll-ups: management and finance roles only
  dashboard                     power and fuel budget, gap and actuals by zone, region, cluster, month and store (dataset powerfuel_plan)"""
import json
import os
import uuid

from . import powerfuel_spec as S
from .bi_catalog import D, M, V

TREE_CODE = "RETAIL_OPS"
FOLDER = "ANNUAL POWER AND FUEL PLAN"
CATEGORY = "Retail Operations reports"
PULSE = S.PULSE
HO_ROLLUP = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "FINANCE"]

try:
    with open(os.path.join(os.path.dirname(__file__), "powerfuel_choices.json"), encoding="utf-8") as _fh:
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
    store_level = "LOC_CD" in t["snakes"]
    if store_level:
        where.append("{scope}")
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
                scope="LOC_CD" if store_level else None,
                audience=(S.HO if store_level else HO_ROLLUP))


TABLES = [_table_report(t) for t in S.TABLES]


def _sn(key, display):
    t = S.BY_KEY[key]
    return t["snakes"][[c[0] for c in t["columns"]].index(display)]


_S, _P = "Store", "Plan"
_K = "PLAN"
DATASETS = [dict(
    code="powerfuel_plan", name="Annual power and fuel - store x month",
    description="The FY-26-27 power and fuel plan by store and month: sale plan, finance and retail budgets, the gap, actuals to last month and last "
                "year. Growth, gap and power-and-fuel-to-sales shares are recomputed from the sums.",
    view="V_BI_POWFUEL_PLAN", sql="select * from %s.V_BI_POWFUEL_PLAN" % PULSE, snapshot_dim=None, scope="LOC_CD", cache=1800, audience=S.HO,
    refresh="Snapshot of %s; reload to refresh." % S.SOURCE_FILE,
    dimensions=[
        D("month", "Month", "MONTH_DATE", "date", "Time", "month"), D("month_label", "Month (label)", "MONTH", group="Time"),
        D("year", "Year", "YEAR", group="Time"), D("qtr", "Quarter", "QTR", group="Time"),
        D("zone", "Zone", "ZONE", group=_S), D("reg", "Region", "REG", group=_S), D("cls", "Cluster", "CLS", group=_S),
        D("loc_cd", "Store code", "LOC_CD", group=_S), D("loc_nm", "Store", "LOC_NM", group=_S),
        D("old_new", "Old / new / upcoming", "OLD_NEW_UPC", group=_S), D("size_band", "Area band", "STATS", group=_S),
        D("reason", "Reason", "REASON", group=_P), D("group_gl", "Group GL", "GROUP_GL", group=_P), D("pnl_head", "P&L head", "PNL_HEAD", group=_P)],
    measures=[
        M("sale_plan", "Sale plan", _sn(_K, "SALE FY-26-27 PLAN"), time_agg="sum"),
        M("sale_ly", "Sale FY-25-26", _sn(_K, "SALE FY-25-26 PLAN"), time_agg="sum"),
        M("fin_bgt", "Finance budget", _sn(_K, "FINANCE BGT-FY-2026-27"), time_agg="sum"),
        M("retail_bgt", "Retail budget", _sn(_K, "RETAIL BGT-FY-2026-27"), time_agg="sum"),
        M("gap", "Gap", _sn(_K, "GAP-FINANCE VS RETAIL"), time_agg="sum"),
        M("fin_act", "Finance actual YTLM", _sn(_K, "FINANCE ACT YTLM"), time_agg="sum"),
        M("retail_act", "Retail actual YTLM", _sn(_K, "RETAIL ACT YTLM"), time_agg="sum"),
        M("lm", "Last month", _sn(_K, "LM"), time_agg="sum"),
        M("act_ly", "Actual FY-2025-26", _sn(_K, "ACT FY-2025-26"), time_agg="sum"),
        M("ytlm_val", "YTLM value", _sn(_K, "YTLM VAL"), time_agg="sum"),
        M("stores", "Stores", "LOC_CD", agg="count_distinct", time_agg="sum"),
        M("growth_ly", "Retail budget vs last year", agg="growth", num="retail_bgt", den="act_ly", fmt="pct"),
        M("gap_share", "Gap % of retail budget", agg="ratio", num="gap", den="retail_bgt", fmt="pct"),
        M("rent_pct", "Power and fuel % of sale plan", agg="ratio", num="retail_bgt", den="sale_plan", fmt="pct")])]

_ALL = ["stores", "sale_plan", "fin_bgt", "retail_bgt", "gap", "act_ly", "growth_ly", "rent_pct"]
_LOC = [{"dim": "zone"}, {"dim": "reg"}, {"dim": "cls"}]


def _kpis(*items):
    w = 12 // len(items)
    return [V("k%d" % (i + 1), "kpi", t, i * w, 0, w, 2, measures=[m]) for i, (t, m) in enumerate(items)]


REPORTS = [dict(
    name="Annual power and fuel — dashboard", category=CATEGORY, dataset="powerfuel_plan", audience=S.HO, report_code="powerfuel-dashboard",
    description="The FY-26-27 power and fuel plan: sale plan, finance and retail power and fuel budgets, the gap and last year's actuals, by zone, region, cluster, "
                "month and store.",
    definition={"version": 1, "filters": [], "pages": [
        {"id": "p1", "name": "Overview", "slicers": _LOC + [{"dim": "old_new"}, {"dim": "qtr"}],
         "visuals": _kpis(("Sale plan", "sale_plan"), ("Finance budget", "fin_bgt"), ("Retail budget", "retail_bgt"), ("Gap", "gap")) + [
             V("c1", "column", "Retail budget vs last year by zone", 0, 2, 6, 6, dims=["zone"], measures=["retail_bgt", "act_ly"],
               sort={"by": "retail_bgt", "dir": "desc"}, limit=12),
             V("l1", "line", "Power and fuel budgets by month", 6, 2, 6, 6, dims=["month"], measures=["fin_bgt", "retail_bgt"],
               sort={"by": "month", "dir": "asc"}),
             V("t1", "table", "Zones", 0, 8, 12, 6, dims=["zone"], measures=_ALL, sort={"by": "retail_bgt", "dir": "desc"}, limit=50)]},
        {"id": "p2", "name": "Regions and clusters", "slicers": _LOC + [{"dim": "qtr"}],
         "visuals": [
             V("t1", "table", "Regions", 0, 0, 12, 8, dims=["zone", "reg"], measures=_ALL, sort={"by": "retail_bgt", "dir": "desc"}, limit=100),
             V("t2", "table", "Clusters", 0, 8, 12, 9, dims=["zone", "reg", "cls"], measures=_ALL, sort={"by": "retail_bgt", "dir": "desc"}, limit=200)]},
        {"id": "p3", "name": "Months", "slicers": _LOC,
         "visuals": [
             V("l1", "line", "Retail budget and last year by month", 0, 0, 12, 6, dims=["month"], measures=["retail_bgt", "act_ly"],
               sort={"by": "month", "dir": "asc"}),
             V("t1", "table", "By month", 0, 6, 12, 8, dims=["month"], measures=_ALL, sort={"by": "month", "dir": "asc"}, limit=60)]},
        {"id": "p4", "name": "Stores", "slicers": _LOC + [{"dim": "old_new"}, {"dim": "reason"}],
         "visuals": [
             V("b1", "bar", "Top 15 stores by retail budget", 0, 0, 5, 9, dims=["loc_nm"], measures=["retail_bgt"],
               sort={"by": "retail_bgt", "dir": "desc"}, limit=15),
             V("t1", "table", "All stores", 5, 0, 7, 9, dims=["loc_cd", "loc_nm", "old_new"], measures=_ALL[1:],
               sort={"by": "retail_bgt", "dir": "desc"}, limit=1000)]}]})]


# ---------------------------------------------------------------- seed
PARENT = "ABP"   # Retail Operations > RETAIL NAVIGATION > ABP > ANNUAL POWER AND FUEL PLAN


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
    """Retail Operations > ABP > ANNUAL POWER AND FUEL PLAN. ABP is created if missing; an ANNUAL POWER AND FUEL PLAN folder filed at the top level by the first
    version is moved under ABP; otherwise it is created there. Returns the id of ANNUAL POWER AND FUEL PLAN."""
    abp = _abp(cur, tree)
    f = _child(cur, tree, name, abp)
    if not f:
        old = _child(cur, tree, name, None)
        f = _move(cur, old, abp) if old else _create(cur, tree, name, abp, desc)
    return f["id"]


def seed(cur, rid):
    """Table reports, the dashboard link and the Retail Operations > ANNUAL POWER AND FUEL PLAN folder."""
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
                    (t["code"], t["name"], t["description"], TREE_CODE, t["code"], t["audience"], ["Annual power and fuel", "live"]))
    for dash in REPORTS:
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,%s) on conflict (code) do update set url = excluded.url",
                    (dash["report_code"], dash["name"], dash["description"], TREE_CODE, "/reports/dynamic/%s" % rid(dash), dash["audience"],
                     ["Annual power and fuel", "dashboard"]))
    fid = _folder(cur, tree, FOLDER, "The FY-26-27 power and fuel plan: every sheet as a report, with filters, and a dashboard.")
    for n, code in enumerate([t["code"] for t in TABLES] + [r["report_code"] for r in REPORTS]):
        cur.execute("select id from rpt.report where code = %s", (code,))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (fid, rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), fid, rpt, 10 * (n + 1)))
