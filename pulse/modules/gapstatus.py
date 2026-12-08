"""GAP REPORT RELEASE VS WORKING (daily / weekly / monthly) in Retail Operations > GAP REPORT RELEASE VS WORKING DAILY.

For each store: gap reports released by HO, and working done against them by the store, as DAILY, WEEKLY and MONTHLY counts, with
completion % = working / released (it passes 100% when more is worked than was released). Rolled up to cluster, region and zone.
Source: the Excel dashboard's STORE WISE sheet (a count of the report files in the HO-WORKING and ST-WORKING folders), loaded as a snapshot
to GOLD.RPT_GAPSTATUS_{STORE,CLUSTER,REGION,ZONE} -> PULSE.V_BI_GAPSTATUS_*.

  gapstatus-zone / -region / -cluster   roll-ups (one row per zone / region / cluster); limited to management roles
  gapstatus-store                       one row per store, with the cluster manager; store scope applies
  dashboard                             completion by zone / region / cluster / store for the three periods (dataset gapstatus_store)"""
import json
import uuid

from .bi_catalog import D, M, V

PULSE = "V2RETAIL.PULSE"
TREE_CODE = "RETAIL_OPS"                       # the Retail Operations tab (/reports?tree=dept:RETAIL_OPS)
FOLDER = "GAP REPORT RELEASE VS WORKING DAILY"
CATEGORY = "Retail Operations reports"
ZONES = ["ZONE-1", "ZONE-2", "ZONE-3", "ZONE-4", "ZONE-5", "ZONE-6"]
MGMT = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "ZONAL_HEAD", "REGIONAL_HEAD", "AREA_MGR"]
ALL = MGMT + ["STORE_MGR"]
_S = "Store"


def P(label, choices=None, max_len=60):
    p = {"type": "str", "label": label, "required": False, "max_len": max_len}
    if choices:
        p["choices"] = choices
    return p


_PERIODS = ('DAILY_RELEASED "daily released", DAILY_WORKING "daily working", round(DAILY_COMP_PCT * 100, 1) "daily comp pct", '
            'WEEKLY_RELEASED "weekly released", WEEKLY_WORKING "weekly working", round(WEEKLY_COMP_PCT * 100, 1) "weekly comp pct", '
            'MONTHLY_RELEASED "monthly released", MONTHLY_WORKING "monthly working", round(MONTHLY_COMP_PCT * 100, 1) "monthly comp pct", '
            'SNAPSHOT_DATE "as of", LAST_REFRESHED "refreshed"')
_ZONE_W = "(%(zone)s is null or upper(ZONE) = upper(%(zone)s))"
_REG_W = "(%(region)s is null or upper(REGION) = upper(%(region)s))"
_CLU_W = "(%(cluster)s is null or upper(CLUSTER) = upper(%(cluster)s))"
_STORE_W = "(%(store)s is null or STORE_CODE = upper(%(store)s))"
_ZP, _RP, _CP, _SP = ({"zone": P("Zone", ZONES)}, {"region": P("Region")}, {"cluster": P("Cluster")}, {"store": P("Store code", max_len=10)})

TABLES = [
    dict(code="gapstatus-zone", name="Gap report release vs working — Zone wise",
         description="Per zone: gap reports released and working done, daily, weekly and monthly, with completion %. Same as the ZONE WISE sheet.",
         view="V_BI_GAPSTATUS_ZONE", scope=None, audience=MGMT, params={**_ZP},
         sql='select ZONE "zone", STORES "stores", %s\nfrom %s.V_BI_GAPSTATUS_ZONE\nwhere %s\norder by ZONE' % (_PERIODS, PULSE, _ZONE_W)),
    dict(code="gapstatus-region", name="Gap report release vs working — Region wise",
         description="Per region: gap reports released and working done, daily, weekly and monthly, with completion %. Same as the REGION WISE sheet.",
         view="V_BI_GAPSTATUS_REGION", scope=None, audience=MGMT, params={**_ZP, **_RP},
         sql='select ZONE "zone", REGION "region", STORES "stores", %s\nfrom %s.V_BI_GAPSTATUS_REGION\nwhere %s and %s\norder by ZONE, REGION'
             % (_PERIODS, PULSE, _ZONE_W, _REG_W)),
    dict(code="gapstatus-cluster", name="Gap report release vs working — Cluster wise",
         description="Per cluster: gap reports released and working done, daily, weekly and monthly, with completion %. Same as the CLUSTER WISE sheet.",
         view="V_BI_GAPSTATUS_CLUSTER", scope=None, audience=MGMT, params={**_ZP, **_RP, **_CP},
         sql='select ZONE "zone", REGION "region", CLUSTER "cluster", STORES "stores", %s\nfrom %s.V_BI_GAPSTATUS_CLUSTER\nwhere %s and %s and %s\n'
             'order by ZONE, REGION, CLUSTER' % (_PERIODS, PULSE, _ZONE_W, _REG_W, _CLU_W)),
    dict(code="gapstatus-store", name="Gap report release vs working — Store wise",
         description="Per store, with the cluster manager: gap reports released and working done, daily, weekly and monthly, with completion %. "
                     "Same as the STORE WISE sheet.",
         view="V_BI_GAPSTATUS_STORE", scope="STORE_CODE", audience=[], params={**_ZP, **_RP, **_CP, **_SP},
         sql='select STORE_CODE "store", STORE_NAME "store name", ZONE "zone", REGION "region", CLUSTER "cluster", CM_NAME "cluster manager", %s\n'
             'from %s.V_BI_GAPSTATUS_STORE\nwhere {scope} and %s and %s and %s and %s\norder by ZONE, REGION, CLUSTER, STORE_CODE'
             % (_PERIODS, PULSE, _ZONE_W, _REG_W, _CLU_W, _STORE_W)),
]

# ---------------------------------------------------------------- dashboard (store grain; roll-ups are recomputed as ratios)
DATASETS = [dict(
    code="gapstatus_store", name="Gap report release vs working - store",
    description="Gap reports released and working done per store, for the daily, weekly and monthly periods. Completion % is working / released "
                "recomputed from the sums, so it is right at every roll-up level.",
    view="V_BI_GAPSTATUS_STORE", sql="select * from %s.V_BI_GAPSTATUS_STORE" % PULSE, snapshot_dim=None, scope="STORE_CODE", cache=1800,
    audience=ALL, refresh="Snapshot of the Excel dashboard (counts of files in the HO-WORKING and ST-WORKING folders); reload to refresh.",
    dimensions=[
        D("snapshot", "Snapshot date", "SNAPSHOT_DATE", "date", "Time"),
        D("zone", "Zone", "ZONE", group=_S), D("region", "Region", "REGION", group=_S), D("cluster", "Cluster", "CLUSTER", group=_S),
        D("cluster_manager", "Cluster manager", "CM_NAME", group=_S), D("store", "Store code", "STORE_CODE", group=_S),
        D("store_name", "Store", "STORE_NAME", group=_S),
    ],
    measures=[
        M("stores", "Stores", "STORE_CODE", agg="count_distinct"),
        M("d_rel", "Daily released", "DAILY_RELEASED"), M("d_work", "Daily working", "DAILY_WORKING"),
        M("w_rel", "Weekly released", "WEEKLY_RELEASED"), M("w_work", "Weekly working", "WEEKLY_WORKING"),
        M("m_rel", "Monthly released", "MONTHLY_RELEASED"), M("m_work", "Monthly working", "MONTHLY_WORKING"),
        M("d_comp", "Daily completion %", agg="ratio", num="d_work", den="d_rel", fmt="pct"),
        M("w_comp", "Weekly completion %", agg="ratio", num="w_work", den="w_rel", fmt="pct"),
        M("m_comp", "Monthly completion %", agg="ratio", num="m_work", den="m_rel", fmt="pct"),
    ],
)]

_LOC = [{"dim": "zone"}, {"dim": "region"}, {"dim": "cluster"}, {"dim": "cluster_manager"}]
_ALLM = ["stores", "d_rel", "d_work", "d_comp", "w_rel", "w_work", "w_comp", "m_rel", "m_work", "m_comp"]


def _kpis(*items):
    w = 12 // len(items)
    return [V("k%d" % (i + 1), "kpi", t, i * w, 0, w, 2, measures=[m]) for i, (t, m) in enumerate(items)]


REPORTS = [dict(
    name="Gap report release vs working — dashboard", category=CATEGORY, dataset="gapstatus_store", audience=ALL,
    report_code="gapstatus-dashboard",
    description="How much of the gap reports released by HO has been worked by stores: daily, weekly and monthly completion % by zone, "
                "region, cluster, cluster manager and store.",
    definition={"version": 1, "filters": [], "colors": {k: {"good": "up", "at": [0.8, 1.0], "arrow": True} for k in ("d_comp", "w_comp", "m_comp")},
                "pages": [
        {"id": "p1", "name": "Overview", "slicers": _LOC,
         "visuals": _kpis(("Daily released", "d_rel"), ("Daily working", "d_work"), ("Daily completion %", "d_comp"),
                          ("Monthly completion %", "m_comp")) + [
             V("c1", "column", "Daily completion % by zone", 0, 2, 6, 6, dims=["zone"], measures=["d_comp"],
               sort={"by": "d_comp", "dir": "asc"}, limit=12),
             V("c2", "column", "Monthly completion % by zone", 6, 2, 6, 6, dims=["zone"], measures=["m_comp"],
               sort={"by": "m_comp", "dir": "asc"}, limit=12),
             V("t1", "table", "Zones", 0, 8, 12, 6, dims=["zone"], measures=_ALLM, sort={"by": "d_rel", "dir": "desc"}, limit=50)]},
        {"id": "p2", "name": "Regions and clusters", "slicers": _LOC,
         "visuals": [
             V("t1", "table", "Regions", 0, 0, 12, 8, dims=["zone", "region"], measures=_ALLM, sort={"by": "d_rel", "dir": "desc"}, limit=100),
             V("t2", "table", "Clusters", 0, 8, 12, 9, dims=["zone", "region", "cluster", "cluster_manager"], measures=_ALLM,
               sort={"by": "d_rel", "dir": "desc"}, limit=200)]},
        {"id": "p3", "name": "Stores", "slicers": _LOC,
         "visuals": [
             V("b1", "bar", "Lowest 15 stores by daily completion %", 0, 0, 5, 9, dims=["store_name"], measures=["d_comp"],
               sort={"by": "d_comp", "dir": "asc"}, limit=15),
             V("t1", "table", "All stores", 5, 0, 7, 9, dims=["store", "store_name", "cluster", "cluster_manager"], measures=_ALLM[1:],
               sort={"by": "d_comp", "dir": "asc"}, limit=1000)]},
    ]},
)]


# ---------------------------------------------------------------- seed
def _folder(cur, tree, name, desc):
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and lower(name) = lower(%s)"
                " and not is_archived", (tree, name))
    f = cur.fetchone()
    if f:
        return f["id"]
    fid = uuid.uuid4()
    cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.folder where tree = %s and section = 'reports' and parent_id is null",
                (tree,))
    cur.execute("insert into nav.folder (id, tree, name, description, path, sort_order) values (%s,%s,%s,%s,%s,%s)",
                (fid, tree, name, desc, "/%s/" % fid, cur.fetchone()["n"]))
    return fid


def seed(cur, rid):
    """Table reports, the dashboard link and the Retail Operations > GAP REPORT RELEASE VS WORKING DAILY folder."""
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
                    " values (%s,%s,%s,'department',%s,'Data Platform','table',%s,%s,%s) on conflict (code) do nothing",
                    (t["code"], t["name"], t["description"], TREE_CODE, t["code"], t["audience"], ["Gap report", "Release vs working", "live"]))
    dash = REPORTS[0]
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags)"
                " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s) on conflict (code) do update set url = excluded.url",
                (dash["report_code"], dash["name"], dash["description"], TREE_CODE, "/reports/dynamic/%s" % rid(dash),
                 ["Gap report", "Release vs working", "dashboard"]))
    fid = _folder(cur, tree, FOLDER, "Gap reports released by HO against the working done by stores: daily, weekly and monthly.")
    for n, code in enumerate([t["code"] for t in TABLES] + [dash["report_code"]]):
        cur.execute("select id from rpt.report where code = %s", (code,))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (fid, rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), fid, rpt, 10 * (n + 1)))
