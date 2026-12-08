"""Installed vs budget fixture reports (the newer workbook) in Retail > MICRO FUNCTION > MOTHER DASHBOARD > PAN-INDIA INST VS BGT FIX.

Source: 5-PAN-INDIA  INST VS BGT FIX\\ST INSTALLED VS PLANNED FIXTURE GAP.xlsx -> GOLD.RPT_FIXBGT_* -> PULSE.V_BI_FIXBGT_*
(load_fixbgt.py). Same five grains as the PAN-INDIA FLR FIX reports (fixgap.py), on the newer layout: budget purchase and allocation,
the gap columns (purchase vs installed, planned vs allocation) and the GAP flags. Store-level figures repeat on finer grains, so only
the tables show them; the dashboard sums the additive columns and recomputes shares as ratios. Store scope applies on ST_CD."""
import json
import uuid

from . import fixgap as _fg
from .bi_catalog import D, M, V

PULSE = _fg.PULSE
SUBFOLDER = "PAN-INDIA INST VS BGT FIX"
CATEGORY = "Installed vs Budget Fix"
P = _fg.P
_S = "Store"

_MEASURES = ('OCT_BGT "oct budget", FRESH_FIX "fresh fix", BS_FIX "bs fix", round(BS_FIX_CONT * 100, 1) "bs share pct", '
             'C_ART_FIX "c-art fix", round(C_ART_FIX_CONT * 100, 1) "c-art share pct", BGT_PURCHASE "budget purchase", '
             'BGT_ALLOCATION "budget allocation", GAP_PURCHASE_VS_INSTALLED "gap purchase vs installed", '
             'GAP_PLANNED_VS_ALLOCATION "gap planned vs allocation"')
_FLAGS = ', FLAG_INSTALLED_GAP "installed gap", FLAG_ALLOCATION_GAP "allocation gap"'


def _report(code, name, desc, view, extra_cols, extra_where, extra_params, order, flags=False, zone_required=False):
    sql = ('select ST_CD "store", STORE_NAME "store name", ZONE "zone", REGION "region", CLUSTER "cluster", ST_STAT "status", '
           'OP_DATE "opening date", %s, %s%s, LAST_REFRESHED "refreshed"\nfrom %s.%s\nwhere %s%s\norder by %s'
           % (extra_cols, _MEASURES, _FLAGS if flags else "", PULSE, view, _fg._WHERE, extra_where, order))
    params = {"zone": P("Zone", choices=_fg.ZONES, required=zone_required), "region": P("Region"), "store": P("Store code", max_len=10),
              "status": P("Store status", max_len=10)}
    params.update(extra_params)
    return dict(code=code, name=name, description=desc, view=view, sql=sql, params=params, scope="ST_CD")


_GAPS = ("Budget purchase and allocation, and the gaps: purchase vs installed, and planned vs allocation. ")
TABLES = [
    _report("fixbgt-oneliner", "Inst vs Bgt Fix — Store summary (one-liner)",
            "One line per store: installed store fixtures, the October budget and its breakup (fresh, BS and C-article fixtures). "
            + _GAPS + "With the GAP flags. Same as the ST ONELINER sheet.",
            "V_BI_FIXBGT_ST_ONELINER", 'ST_FIX "store fixtures"', "", {}, "ST_CD", flags=True),
    _report("fixbgt-div", "Inst vs Bgt Fix — Store x Division",
            "Store x division: October budget and its breakup. " + _GAPS + "Same as the ST DIV sheet.",
            "V_BI_FIXBGT_ST_DIV", 'DIV "division", ST_FIX "store fixtures"', _fg._DIV, {"division": P("Division")}, "ST_CD, DIV"),
    _report("fixbgt-flr-subdiv", "Inst vs Bgt Fix — Store x Floor x Sub-division",
            "Store x floor x sub-division: October budget and its breakup. " + _GAPS + "Same as the ST FLR SUB-DIV sheet.",
            "V_BI_FIXBGT_ST_FLR_SUBDIV", 'FLR "floor", DIV "division", SUB_DIV "sub division", ST_FL_FIX "floor fixtures"',
            _fg._FLR + _fg._DIV + _fg._SUB, {"floor": P("Floor", max_len=4), "division": P("Division"), "sub_division": P("Sub-division")},
            "ST_CD, FLR, DIV, SUB_DIV"),
    _report("fixbgt-flr", "Inst vs Bgt Fix — Store x Floor",
            "Store x floor with the layout flags: October budget and its breakup. " + _GAPS + "With the GAP flags. Same as the ST FLR "
            "sheet. Pick a zone to open it.",
            "V_BI_FIXBGT_ST_FLR", 'FLR "floor", LAYOUT_BLANK "layout blank", LAYOUT_WORKING "layout working", ST_FL_FIX "floor fixtures"',
            _fg._FLR, {"floor": P("Floor", max_len=4)}, "ST_CD, FLR", flags=True, zone_required=True),
    _report("fixbgt-majcat", "Inst vs Bgt Fix — Store x Major category",
            "Store x floor x major category: October budget and its breakup. " + _GAPS + "Same as the ST MAJCAT sheet. Pick a zone to "
            "open it, then narrow by store, division or major category.",
            "V_BI_FIXBGT_ST_MAJCAT", 'FLR "floor", SSN "season", DIV "division", SUB_DIV "sub division", MAJCAT "major category", '
            'ST_FL_FIX "floor fixtures"', _fg._FLR + _fg._DIV + _fg._SUB + _fg._MAJ,
            {"floor": P("Floor", max_len=4), "division": P("Division"), "sub_division": P("Sub-division"),
             "major_category": P("Major category (contains)")}, "ST_CD, FLR, DIV, SUB_DIV, MAJCAT", zone_required=True),
]

# ---------------------------------------------------------------- dashboard (store x division, additive columns only)
DS_SQL = "select * from %s.V_BI_FIXBGT_ST_DIV" % PULSE
DATASETS = [dict(
    code="fixbgt_div", name="Inst vs Bgt Fix - store x division",
    description="October budget fixtures and their breakup (fresh, BS and C-article), budget purchase and allocation, and the gaps "
                "(purchase vs installed, planned vs allocation), by store and division. Shares are recomputed from the sums.",
    view="V_BI_FIXBGT_ST_DIV", sql=DS_SQL, snapshot_dim=None, scope="ST_CD", cache=1800, audience=_fg.AUDIENCE,
    refresh="From the newer ST INSTALLED VS PLANNED FIXTURE GAP.xlsx (see LAST_REFRESHED on the table reports); reload to refresh.",
    dimensions=[
        D("zone", "Zone", "ZONE", group=_S), D("region", "Region", "REGION", group=_S), D("cluster", "Cluster", "CLUSTER", group=_S),
        D("store", "Store code", "ST_CD", group=_S), D("store_name", "Store", "STORE_NAME", group=_S),
        D("status", "Store status", "ST_STAT", group=_S), D("division", "Division", "DIV", group="Merchandise"),
    ],
    measures=[
        M("oct_bgt", "October budget", "OCT_BGT"), M("fresh_fix", "Fresh fix", "FRESH_FIX"), M("bs_fix", "BS fix", "BS_FIX"),
        M("c_art_fix", "C-article fix", "C_ART_FIX"), M("bgt_purchase", "Budget purchase", "BGT_PURCHASE"),
        M("bgt_alloc", "Budget allocation", "BGT_ALLOCATION"), M("gap_inst", "Gap: purchase vs installed", "GAP_PURCHASE_VS_INSTALLED"),
        M("gap_alloc", "Gap: planned vs allocation", "GAP_PLANNED_VS_ALLOCATION"), M("stores", "Stores", "ST_CD", agg="count_distinct"),
        M("fresh_share", "Fresh fix % of budget", agg="ratio", num="fresh_fix", den="oct_bgt", fmt="pct"),
        M("bs_share", "BS fix % of budget", agg="ratio", num="bs_fix", den="oct_bgt", fmt="pct"),
        M("c_art_share", "C-article fix % of budget", agg="ratio", num="c_art_fix", den="oct_bgt", fmt="pct"),
        M("gap_share", "Planned vs allocation gap % of budget", agg="ratio", num="gap_alloc", den="oct_bgt", fmt="pct"),
    ],
)]

_ALL = ["stores", "oct_bgt", "fresh_fix", "bs_fix", "c_art_fix", "bgt_purchase", "bgt_alloc", "gap_inst", "gap_alloc",
        "fresh_share", "bs_share", "c_art_share", "gap_share"]
_LOC = [{"dim": "zone"}, {"dim": "region"}, {"dim": "cluster"}]
_kpis = _fg._kpis

REPORTS = [dict(
    name="Inst vs Bgt Fix — dashboard", category=CATEGORY, dataset="fixbgt_div", audience=_fg.AUDIENCE, report_code="fixbgt-dashboard",
    description="Installed vs budget fixtures: October budget, its breakup (fresh, BS, C-article), budget purchase and allocation, and "
                "the gaps, by zone, region, cluster, division and store.",
    definition={"version": 1, "filters": [], "pages": [
        {"id": "p1", "name": "Overview", "slicers": _LOC + [{"dim": "division"}, {"dim": "status"}],
         "visuals": _kpis(("October budget", "oct_bgt"), ("Fresh fix", "fresh_fix"), ("BS fix", "bs_fix"), ("Gap: planned vs allocation", "gap_alloc")) + [
             V("c1", "column", "October budget by zone", 0, 2, 6, 6, dims=["zone"], measures=["oct_bgt", "fresh_fix"],
               sort={"by": "oct_bgt", "dir": "desc"}, limit=12),
             V("b1", "bar", "Planned vs allocation gap by division", 6, 2, 6, 6, dims=["division"], measures=["gap_alloc"],
               sort={"by": "gap_alloc", "dir": "desc"}, limit=15),
             V("t1", "table", "Zones", 0, 8, 12, 6, dims=["zone"], measures=_ALL, sort={"by": "oct_bgt", "dir": "desc"}, limit=50)]},
        {"id": "p2", "name": "Divisions", "slicers": _LOC + [{"dim": "status"}],
         "visuals": [
             V("t1", "table", "By division", 0, 0, 12, 8, dims=["division"], measures=_ALL, sort={"by": "oct_bgt", "dir": "desc"}, limit=50),
             V("m1", "matrix", "Planned vs allocation gap: division by zone", 0, 8, 12, 8, dims=["division", "zone"], measures=["gap_alloc"])]},
        {"id": "p3", "name": "Stores", "slicers": _LOC + [{"dim": "division"}, {"dim": "status"}],
         "visuals": [
             V("b1", "bar", "Top 15 stores by planned vs allocation gap", 0, 0, 5, 9, dims=["store_name"], measures=["gap_alloc"],
               sort={"by": "gap_alloc", "dir": "desc"}, limit=15),
             V("t1", "table", "All stores", 5, 0, 7, 9, dims=["store", "store_name", "region", "cluster"], measures=_ALL[1:],
               sort={"by": "oct_bgt", "dir": "desc"}, limit=1000)]},
    ]},
)]


def seed(cur, rid):
    """Table reports, the dashboard link, and the Retail > MICRO FUNCTION > MOTHER DASHBOARD > PAN-INDIA INST VS BGT FIX folders."""
    tree = _fg._tree(cur)
    if not tree:
        return
    owner = tree.split(":", 1)[1]
    for t in TABLES:
        cur.execute("insert into data.query_def (code, name, sql_template, params, scope_column, permission, cache_seconds, max_rows)"
                    " values (%s,%s,%s,%s,%s,'reports.view',1800,100000) on conflict (code) do update set name = excluded.name,"
                    " sql_template = excluded.sql_template, params = excluded.params, scope_column = excluded.scope_column",
                    (t["code"], t["name"], t["sql"], json.dumps(t["params"]), t["scope"]))
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, query_code, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','table',%s,%s) on conflict (code) do nothing",
                    (t["code"], t["name"], t["description"], owner, t["code"], ["Fixture GAP", "Inst vs Bgt", "live"]))
    dash = REPORTS[0]
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags)"
                " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s) on conflict (code) do update set url = excluded.url",
                (dash["report_code"], dash["name"], dash["description"], owner, "/reports/dynamic/%s" % rid(dash),
                 ["Fixture GAP", "Inst vs Bgt", "dashboard"]))
    top = _fg._folder(cur, tree, _fg.FOLDER, None, "Micro function reports for the Retail team.")
    mid = _fg._folder(cur, tree, _fg.MIDFOLDER, top, "Mother dashboard reports.")
    sub = _fg._folder(cur, tree, SUBFOLDER, mid, "Pan-India installed vs budget fixtures: store summary, details and a dashboard.")
    for n, code in enumerate([t["code"] for t in TABLES] + [dash["report_code"]]):
        cur.execute("select id from rpt.report where code = %s", (code,))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (sub["id"], rpt))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                        (uuid.uuid4(), sub["id"], rpt, 10 * (n + 1)))
