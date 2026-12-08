"""Carry Bag Consumption: the Finance dashboard of carry bags consumed by stores, from SAP.

Every SAP carry-bag consumption line since 1-Apr-2025: a 201 goods issue whose header text is CARRY-BAG-CON (posted by the
finance-portal pipeline as user POWERBI from 21-Aug-2026, before that by the Axapta SALE_POST job and by hand), with 202
reversals of those documents netted. Qty and value are the SAP document line (MENGE, DMBTR), so the value is exact per
article, store and day. Time: fiscal year (April-March) > fiscal quarter > month > week > day on the posting date.
Location: zone > region > cluster > store from PULSE.V_STORE_HIERARCHY (codes; heads are people).

One row per store x day x bag article: SILVER.CARRY_BAG_CONS_DAY, rebuilt by SILVER.SP_CARRY_BAG_CONS_BUILD() (task
SILVER.TASK_CARRY_BAG_CONS at 10:15 and 16:15 IST) from the SAP lines (SILVER.CARRY_BAG_CONS_LINE <- BRONZE.MATDOC) and the bags
issued at the till (SILVER.CARRY_BAG_AX_DAY, a growing copy of PULSE.AX_SAP_CBAG_GAP's rolling 90 days, carry-bag categories
only). Till data starts 3-Sep-2026; before that the gap columns are null. Store scope applies on STORE_CODE.

Gap tab: issued at till (Axapta) vs posted in SAP (201 consumption + billed sale for paid bags), per row; short = issued above
posted, excess = posted above issued. SAP-side measures (stores, store-days, articles) count only rows with an SAP posting, so
the SAP pages mean what they did on the line-level dataset.

-> PULSE.V_BI_CARRY_BAG_CONS. snowflake_sql() prints the view. seed() files the dashboard link in the Finance tree,
folder "Carry Bag"."""
import json
import logging
import uuid

from .bi_catalog import D, M, V

PULSE = "V2RETAIL.PULSE"
TREE_CODE = "FINANCE"
FOLDER = "Carry Bag"
LINK_CODE = "dash-carry-bag-consumption"
CATEGORY = "Finance reports"
AUDIENCE = []   # empty = every signed-in user (user asked 2026-12-03: "give access of this report to everyone"); store scope still applies
CENTRAL_FOLDER = "Finance"   # also filed in the Central tree (visible to everyone): Central > Finance, or Central > Carry Bag if no Finance folder
VIEW = "V_BI_CARRY_BAG_CONS"
_T, _L, _A, _D, _G = "Time", "Location", "Article", "Document", "Gap"
AX_FROM = "3-Sep-2026"   # first day of till (Axapta) data in SILVER.CARRY_BAG_AX_DAY

# Region: PULSE.V_STORE_HIERARCHY has no region (all null), so it comes from RETAIL_HUB.STORE_HIERARCHY. There ~520 of 534 stores
# carry the placeholder '~<zone>' (the zone has no region layer); those show as '(no region)'.
SQL = """select l.BUS_DATE, l.STORE_CODE, coalesce(h.STORE_NAME, l.STORE_CODE) STORE_NAME, coalesce(h.STATE, 'Blank') STATE,
       coalesce(h.TERRITORY_CODE, 'Unmapped') TERRITORY_CODE, coalesce(h.ZONE_CODE, 'Unmapped') ZONE_CODE,
       coalesce(nullif(trim(r.ZONE_EMP_NAME), ''), 'Blank') ZONE_HEAD,
       case when r.REGION_CODE is null then 'Unmapped' when r.REGION_CODE like '~%' then '(no region)' else r.REGION_CODE end REGION_CODE,
       coalesce(h.CLUSTER_CODE, 'Unmapped') CLUSTER_CODE, coalesce(nullif(trim(h.CLUSTER_HEAD_NAME), ''), 'Blank') CLUSTER_HEAD,
       l.MATNR, l.ART_DESC, l.BAG_TYPE, coalesce(l.POSTED_BY, 'Not posted in SAP') POSTED_BY,
       coalesce(l.SLOCS, '-') SLOCS, coalesce(l.DOCS, '-') DOCS,
       l.SAP_QTY QTY, l.SAP_VAL VAL, l.SAP_LINES,
       iff(l.SAP_QTY <> 0, l.STORE_CODE || '|' || to_varchar(l.BUS_DATE, 'YYYYMMDD'), null) STORE_DAY,
       iff(l.SAP_QTY <> 0, l.STORE_CODE, null) SAP_STORE, iff(l.SAP_QTY <> 0, l.MATNR, null) SAP_MATNR,
       -- gap columns: only where till data exists (from the first copied day)
       iff(l.AX_COVERED, coalesce(l.AX_QTY, 0), null) AX_Q,
       iff(l.AX_COVERED, coalesce(l.SAP_SALE_QTY, 0), null) SALE_Q,
       iff(l.AX_COVERED, coalesce(l.SAP_QTY, 0), null) CONS_COV,
       iff(l.AX_COVERED, coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0), null) POSTED_COV,
       iff(l.AX_COVERED, coalesce(l.AX_QTY, 0) - coalesce(l.SAP_SALE_QTY, 0) - coalesce(l.SAP_QTY, 0), null) GAP_Q,
       iff(l.AX_COVERED, greatest(coalesce(l.AX_QTY, 0) - coalesce(l.SAP_SALE_QTY, 0) - coalesce(l.SAP_QTY, 0), 0), null) SHORT_Q,
       iff(l.AX_COVERED, greatest(coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0) - coalesce(l.AX_QTY, 0), 0), null) EXCESS_Q,
       iff(l.AX_COVERED and coalesce(l.AX_QTY, 0) > coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0),
           l.STORE_CODE || '|' || to_varchar(l.BUS_DATE, 'YYYYMMDD'), null) GAP_STORE_DAY,
       iff(l.AX_COVERED and coalesce(l.AX_QTY, 0) > coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0), l.STORE_CODE, null) GAP_STORE,
       case when not l.AX_COVERED then '9 · Before till data (AX_FROM_LABEL)'
            when coalesce(l.AX_QTY, 0) = coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0) then '1 · Matched'
            when coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0) = 0 then '3 · Not posted in SAP'
            when coalesce(l.AX_QTY, 0) = 0 then '5 · In SAP, not issued at till'
            when coalesce(l.AX_QTY, 0) > coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0) then '2 · Short in SAP'
            else '4 · Excess in SAP' end GAP_STATUS,
       -- compatibility with the line-level definition (03-Dec-2026, before the gap tab) until every server runs this module
       coalesce(l.DOCS, '-') MBLNR, coalesce(l.SLOCS, '-') LGORT, '-' ZEILE, '-' BWART,
       l.BUILT_AT
from V2RETAIL.SILVER.CARRY_BAG_CONS_DAY l
left join V2RETAIL.PULSE.V_STORE_HIERARCHY h on h.STORE_CODE = l.STORE_CODE
left join V2RETAIL.RETAIL_HUB.STORE_HIERARCHY r on r.STORE_CODE = l.STORE_CODE""".replace("AX_FROM_LABEL", AX_FROM)

DIMS = [
    D("fy", "Fiscal year", "BUS_DATE", "date", _T, "fy"), D("fq", "Fiscal quarter", "BUS_DATE", "date", _T, "fq"),
    D("month", "Month", "BUS_DATE", "date", _T, "month"), D("week", "Week", "BUS_DATE", "date", _T, "week"),
    D("date", "Date", "BUS_DATE", "date", _T),
    D("territory", "Territory", "TERRITORY_CODE", group=_L), D("zone", "Zone", "ZONE_CODE", group=_L),
    D("zone_head", "Zone head", "ZONE_HEAD", group=_L), D("region", "Region", "REGION_CODE", group=_L),
    D("cluster", "Cluster", "CLUSTER_CODE", group=_L), D("cluster_head", "Cluster head", "CLUSTER_HEAD", group=_L),
    D("store", "Store code", "STORE_CODE", group=_L), D("store_name", "Store", "STORE_NAME", group=_L),
    D("state", "State", "STATE", group=_L),
    D("bag_type", "Bag type", "BAG_TYPE", group=_A), D("article", "Article", "MATNR", group=_A),
    D("article_desc", "Article description", "ART_DESC", group=_A),
    D("posted_by", "Posted by", "POSTED_BY", group=_D), D("sloc", "Storage location", "SLOCS", group=_D),
    D("doc", "SAP documents", "DOCS", group=_D),
    D("gap_status", "Gap status", "GAP_STATUS", group=_G),
]
MEASURES = [
    M("qty", "Bags consumed", "QTY", time_agg="sum"), M("val", "Value (SAP)", "VAL", fmt="inr", time_agg="sum"),
    M("rate", "Avg value per bag", agg="ratio", num="val", den="qty", fmt="inr"),
    M("stores", "Stores", "SAP_STORE", agg="count_distinct", time_agg="sum"),
    M("store_days", "Store-days", "STORE_DAY", agg="count_distinct", time_agg="sum"),
    M("qty_sd", "Bags per store-day", agg="ratio", num="qty", den="store_days"),
    M("val_sd", "Value per store-day", agg="ratio", num="val", den="store_days", fmt="inr"),
    M("articles", "Articles", "SAP_MATNR", agg="count_distinct", time_agg="sum"),
    M("lines", "SAP document lines", "SAP_LINES", time_agg="sum"),
    # gap: bags issued at the till (Axapta) vs posted in SAP; null before the till data starts
    M("ax_qty", "Bags issued at till", "AX_Q", time_agg="sum"),
    M("cons_cov", "Posted as consumption (201)", "CONS_COV", time_agg="sum"),
    M("sale_q", "Billed as SAP sale (paid bags)", "SALE_Q", time_agg="sum"),
    M("posted_cov", "Total posted in SAP", "POSTED_COV", time_agg="sum"),
    M("gap", "Gap: issued minus posted", "GAP_Q", time_agg="sum"),
    M("short", "Not posted (issued above posted)", "SHORT_Q", time_agg="sum"),
    M("excess", "Posted above issued", "EXCESS_Q", time_agg="sum"),
    M("posted_pct", "Posted % of issued", agg="ratio", num="posted_cov", den="ax_qty", fmt="pct"),
    M("short_pct", "Not posted % of issued", agg="ratio", num="short", den="ax_qty", fmt="pct"),
    M("gap_store_days", "Store-days with a shortfall", "GAP_STORE_DAY", agg="count_distinct", time_agg="sum"),
    M("gap_stores", "Stores with a shortfall", "GAP_STORE", agg="count_distinct", time_agg="sum"),
]


def _k(id_, title, m, x, y, w=3):
    return V(id_, "kpi", title, x, y, w, 2, measures=[m])


def _tbl(id_, title, x, y, w, h, dims, measures, by, dir_="desc", limit=1000):
    return V(id_, "table", title, x, y, w, h, dims=dims, measures=measures, sort={"by": by, "dir": dir_}, limit=limit)


def _ch(id_, type_, title, x, y, w, h, dim, measure, dir_="desc", limit=15, by=None):
    return V(id_, type_, title, x, y, w, h, dims=[dim], measures=[measure], sort={"by": by or measure, "dir": dir_}, limit=limit)


def _mx(id_, title, x, y, w, h, rows, cols, measure, limit=2000):
    return V(id_, "matrix", title, x, y, w, h, dims=[rows, cols], measures=[measure], sort={"by": rows, "dir": "asc"}, limit=limit)


def _time(id_, title, x, y, w, h, dim, measures, limit=400):
    return V(id_, "table", title, x, y, w, h, dims=[dim], measures=measures, sort={"by": dim, "dir": "asc"}, limit=limit)


_ALL = ["qty", "val", "rate", "stores", "store_days", "qty_sd", "val_sd"]
_LOC = ["qty", "val", "rate", "store_days", "qty_sd", "val_sd"]
_F_TIME = [{"dim": "fy"}, {"dim": "month"}]
_F_LOC = [{"dim": "territory"}, {"dim": "zone"}, {"dim": "region"}, {"dim": "cluster"}, {"dim": "store"}]
_F_BAG = [{"dim": "bag_type"}, {"dim": "posted_by"}]

PAGES = [
    {"id": "p1", "name": "Summary", "slicers": _F_TIME + _F_LOC + _F_BAG,
     "visuals": [
         _k("k1", "Bags consumed", "qty", 0, 0), _k("k2", "Value (SAP)", "val", 3, 0),
         _k("k3", "Avg value per bag", "rate", 6, 0), _k("k4", "Stores", "stores", 9, 0),
         _k("k5", "Store-days", "store_days", 0, 2), _k("k6", "Bags per store-day", "qty_sd", 3, 2),
         _k("k7", "Value per store-day", "val_sd", 6, 2), _k("k8", "Articles", "articles", 9, 2),
         V("c1", "column", "Value by month", 0, 4, 8, 8, dims=["month"], measures=["val"], sort={"by": "month", "dir": "asc"}, limit=60),
         _ch("c2", "donut", "Bags by bag type (click to filter)", 8, 4, 4, 8, "bag_type", "qty", limit=5),
         _tbl("t1", "Zones at a glance", 0, 12, 12, 8, ["zone"], _ALL, "val", limit=100),
         _ch("c3", "bar", "Top 15 stores by value", 0, 20, 6, 8, "store_name", "val", limit=15),
         _ch("c4", "bar", "Top 15 articles by bags", 6, 20, 6, 8, "article_desc", "qty", limit=15),
     ]},
    {"id": "p2", "name": "Time hierarchy", "slicers": _F_LOC + _F_BAG + [{"dim": "fy"}],
     "visuals": [
         _time("t1", "Fiscal year", 0, 0, 6, 5, "fy", _ALL, 20),
         _time("t2", "Fiscal quarter", 6, 0, 6, 5, "fq", _ALL, 40),
         _time("t3", "Month", 0, 5, 12, 7, "month", _ALL, 60),
         V("c1", "line", "Bags per store-day by week", 0, 12, 12, 7, dims=["week"], measures=["qty_sd"], sort={"by": "week", "dir": "asc"}, limit=120),
         _time("t4", "Week", 0, 19, 12, 9, "week", _ALL, 120),
         _time("t5", "Day (pick a month above)", 0, 28, 12, 10, "date", _ALL, 400),
     ]},
    {"id": "p3", "name": "Location hierarchy", "slicers": _F_TIME + _F_LOC + _F_BAG,
     "visuals": [
         _tbl("t0", "Territory", 0, 0, 12, 4, ["territory"], _ALL, "val", limit=20),
         _tbl("t1", "Territory > zone", 0, 4, 12, 7, ["territory", "zone", "zone_head"], _ALL, "val", limit=100),
         _tbl("t2", "Zone > region", 0, 11, 12, 8, ["territory", "zone", "region"], _ALL, "val", limit=200),
         _tbl("t3", "Zone > region > cluster", 0, 19, 12, 10, ["territory", "zone", "region", "cluster", "cluster_head"], _ALL, "val",
              limit=500),
         _tbl("t4", "Zone > region > cluster > store", 0, 29, 12, 12,
              ["territory", "zone", "region", "cluster", "store", "store_name", "state"], _LOC + ["articles"], "val", limit=2000),
     ]},
    {"id": "p4", "name": "Time × location", "slicers": _F_TIME + _F_LOC + _F_BAG,
     "visuals": [
         _mx("m1", "Zone × month (value)", 0, 0, 12, 8, "zone", "month", "val"),
         _mx("m2", "Region × month (value)", 0, 8, 12, 10, "region", "month", "val"),
         _mx("m3", "Cluster × month (bags)", 0, 18, 12, 12, "cluster", "month", "qty"),
         _mx("m4", "Store × month (bags per store-day)", 0, 30, 12, 14, "store_name", "month", "qty_sd", 5000),
     ]},
    {"id": "p5", "name": "Store × day", "slicers": _F_TIME + _F_LOC + _F_BAG,
     "visuals": [
         _tbl("t1", "Store × day (up to 5,000 rows: pick a month and a zone above; export from the table menu)", 0, 0, 12, 22,
              ["date", "zone", "region", "cluster", "store", "store_name"], ["qty", "val", "rate", "articles", "lines", "ax_qty", "gap"],
              "date", limit=5000),
     ]},
    {"id": "p6", "name": "Article-wise", "slicers": _F_TIME + _F_LOC + _F_BAG,
     "visuals": [
         _tbl("t1", "Articles", 0, 0, 12, 9, ["bag_type", "article", "article_desc"], ["qty", "val", "rate", "stores", "store_days"], "qty",
              limit=200),
         _mx("m1", "Article × month (bags)", 0, 9, 12, 10, "article_desc", "month", "qty"),
         _mx("m2", "Zone × bag type (bags)", 0, 19, 12, 7, "zone", "bag_type", "qty"),
     ]},
    {"id": "p7", "name": "Detail & SAP documents", "slicers": _F_TIME + [{"dim": "store"}, {"dim": "posted_by"}, {"dim": "article"},
                                                                       {"dim": "gap_status"}],
     "visuals": [
         _tbl("t1", "Store × day × article with its SAP documents (up to 5,000 rows: pick a store or month above; export from the table menu)",
              0, 0, 12, 22, ["date", "store", "store_name", "article", "article_desc", "posted_by", "doc", "sloc", "gap_status"],
              ["ax_qty", "qty", "val", "sale_q", "gap"], "date", limit=5000),
     ]},
]

# Gap tab: bags issued at the till (Axapta) vs posted in SAP. Placed second, after Summary.
_GAP = ["ax_qty", "cons_cov", "sale_q", "posted_cov", "gap", "posted_pct", "short", "excess"]
_F_GAP = _F_TIME + _F_LOC + [{"dim": "bag_type"}, {"dim": "gap_status"}]
PAGES.insert(1, {"id": "p8", "name": "Gap: issued vs posted", "slicers": _F_GAP,
    "visuals": [
        _k("k1", "Bags issued at till", "ax_qty", 0, 0), _k("k2", "Total posted in SAP", "posted_cov", 3, 0),
        _k("k3", "Gap: issued minus posted", "gap", 6, 0), _k("k4", "Posted % of issued", "posted_pct", 9, 0),
        _k("k5", "Not posted (issued above posted)", "short", 0, 2), _k("k6", "Posted above issued", "excess", 3, 2),
        _k("k7", "Store-days with a shortfall", "gap_store_days", 6, 2), _k("k8", "Stores with a shortfall", "gap_stores", 9, 2),
        V("c1", "line", "Issued at till vs posted in SAP by week (till data from %s)" % AX_FROM, 0, 4, 8, 8, dims=["week"],
          measures=["ax_qty", "posted_cov"], sort={"by": "week", "dir": "asc"}, limit=120),
        _ch("c2", "donut", "Issued bags by gap status (click to filter)", 8, 4, 4, 8, "gap_status", "ax_qty", "asc", 8, by="gap_status"),
        _time("t1", "Month", 0, 12, 12, 6, "month", _GAP + ["gap_store_days"], 60),
        _tbl("t2", "Zone", 0, 18, 12, 7, ["territory", "zone", "zone_head"], _GAP + ["gap_stores"], "short", limit=100),
        _tbl("t3", "Cluster", 0, 25, 12, 9, ["zone", "cluster", "cluster_head"], _GAP + ["gap_stores"], "short", limit=500),
        _mx("m1", "Zone × month (posted % of issued)", 0, 34, 12, 8, "zone", "month", "posted_pct"),
        _tbl("t4", "Stores with the biggest shortfall", 0, 42, 12, 12, ["zone", "cluster", "store", "store_name"],
             _GAP + ["gap_store_days"], "short", limit=1000),
        _tbl("t5", "Articles", 0, 54, 12, 8, ["bag_type", "article", "article_desc"], _GAP, "short", limit=200),
        _tbl("t6", "Store × day shortfalls (up to 5,000 rows; pick a month or zone above)", 0, 62, 12, 14,
             ["date", "zone", "cluster", "store", "store_name", "gap_status"], ["ax_qty", "posted_cov", "gap"], "gap", limit=5000),
    ]})

for _p in PAGES:   # visual ids must be unique across the whole report, not per page
    for _v in _p["visuals"]:
        _v["id"] = _p["id"] + _v["id"]

DATASETS = [dict(code="carry_bag_cons", name="Carry bag consumption", view=VIEW, sql=SQL, snapshot_dim=None, scope="STORE_CODE",
                 cache=1800, audience=AUDIENCE, dimensions=DIMS, measures=MEASURES,
                 description="Carry bags per store, day and article: SAP consumption (201 goods issue, header CARRY-BAG-CON, 202 "
                             "reversals netted, exact SAP value) beside bags issued at the till (Axapta, from 3-Sep-2026) and the gap.",
                 refresh="SAP from MATDOC, till from PULSE.AX_SAP_CBAG_GAP; SILVER.CARRY_BAG_CONS_DAY rebuilt at 10:15 and 16:15 IST.")]
REPORTS = [dict(name="Carry Bag Consumption", category=CATEGORY, dataset="carry_bag_cons", audience=AUDIENCE, report_code=LINK_CODE,
                description="Carry bags consumed by stores as posted in SAP: movement 201 with header text CARRY-BAG-CON, 202 "
                            "reversals netted. Value is the SAP document value per article line. Time runs fiscal year (April-March) "
                            "> quarter > month > week > day; location runs zone > region > cluster > store. Bags and value per "
                            "store-day divide by the store-days with a posting. Gap tab: bags issued at the till (Axapta, from "
                            "3-Sep-2026) against bags posted in SAP (consumption + billed sale of paid bags).",
                definition={"version": 1, "filters": [], "pages": PAGES})]


def snowflake_sql():
    return "\n".join(["-- V2Pulse: dataset view behind 'Carry Bag Consumption'. Generated from pulse/modules/carry_bag.py.",
                      "create or replace view %s.%s\n  comment = 'V2Pulse dataset carry_bag_cons: SAP carry-bag consumption lines'\nas %s;"
                      % (PULSE, VIEW, SQL), "grant select on view %s.%s to role PULSE_SVC_ROLE;" % (PULSE, VIEW), ""])


def _folder(cur, tree, name, desc):
    cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and parent_id is null"
                " and lower(name) = lower(%s) and not is_archived", (tree, name))
    f = cur.fetchone()
    if f:
        return f
    fid = uuid.uuid4()
    cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.folder where tree = %s and section = 'reports' and parent_id is null",
                (tree,))
    n = cur.fetchone()["n"]
    cur.execute("insert into nav.folder (id, tree, parent_id, name, description, path, sort_order) values (%s,%s,null,%s,%s,%s,%s)"
                " returning id, path", (fid, tree, name, desc, "/%s/" % fid, n))
    return cur.fetchone()


def seed(cur, rid):
    cur.execute("savepoint carry_bag_seed")
    try:
        _seed(cur, rid)
        cur.execute("release savepoint carry_bag_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint carry_bag_seed")
        logging.getLogger("pulse").warning("carry_bag seed skipped: %s", e)


def _seed(cur, rid):
    """The dataset and definition follow this module on every deploy (hero_catalog.seed only inserts missing rows). The link
    is filed once in Finance > Carry Bag; admins own the tree after that."""
    d, r = DATASETS[0], REPORTS[0]
    cur.execute("update bi.dataset set name = %s, description = %s, dimensions = %s, measures = %s, refresh_note = %s,"
                " audience_roles = %s, updated_at = now() where code = %s",
                (d["name"], d["description"], json.dumps(d["dimensions"]), json.dumps(d["measures"]), d["refresh"], d["audience"], d["code"]))
    cur.execute("update bi.report set name = %s, description = %s, definition = %s, audience_roles = %s, updated_at = now() where id = %s",
                (r["name"], r["description"], json.dumps(r["definition"]), r["audience"], rid(r)))
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags)"
                " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s) on conflict (code) do update set url = excluded.url,"
                " name = excluded.name, description = excluded.description, tags = excluded.tags",
                (LINK_CODE, r["name"], r["description"], TREE_CODE, "/reports/dynamic/%s" % rid(r),
                 ["Finance", "carry bag", "consumption", "dashboard"]))
    cur.execute("select id from rpt.report where code = %s", (LINK_CODE,))
    did = cur.fetchone()["id"]
    desc = "Carry bags consumed by stores, from SAP: time and location hierarchy, articles, documents."
    cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = %s", (TREE_CODE,))
    trees = [("dept:" + TREE_CODE, FOLDER)] if cur.fetchone() else []
    cur.execute("select 1 from nav.folder where tree = 'central' and section = 'reports' and parent_id is null"
                " and lower(name) = lower(%s) and not is_archived", (CENTRAL_FOLDER,))
    trees.append(("central", CENTRAL_FOLDER if cur.fetchone() else FOLDER))
    for tree, folder in trees:   # each tree filed once; admins own the tree after that
        cur.execute("select 1 from nav.item i join nav.folder f on f.id = i.folder_id where f.tree = %s and f.section = 'reports'"
                    " and i.report_id = %s", (tree, did))
        if cur.fetchone():
            continue
        f = _folder(cur, tree, folder, desc)
        cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.item where folder_id = %s", (f["id"],))
        cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                    (uuid.uuid4(), f["id"], did, cur.fetchone()["n"]))
