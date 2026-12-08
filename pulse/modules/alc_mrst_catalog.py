"""MR-ST-MJ-ALC-GAP-REPORT dashboards: the allocation team's gap-allocation workbook as three linked dashboards.

  alc_mrst_checks  rows checked and gaps per report date x check x SEG x DIV (SILVER.ALC_MRST_CHECKS)
  alc_mrst_stmj    the allocation position, store x major category: display, MBQ, allocation, stock before / after,
                   fill rate, short and excess (02-ST-MJ, SILVER.ALC_MRST_ST_MJ)
  alc_mrst_gaps    every row a check flags: store, store x MJ, MJ and RDC gen-colour (SILVER.ALC_MRST_GAPS)

The 28 checks are the workbook's own flags: the eight store checks of its DASHBOARD sheet, the GAPS columns of 02-ST-MJ
and 03-CO-MJ and the flags of 04-CO-ART (Projects\\alc-gap-report\\sql\\alc_mrst_gaps.sql). Everything is rebuilt after
every ARS load by publish.py (Allocation-Gap-Daily, 07:30 and 13:30 IST); the report date is the ARS session day - 1.
The dashboards sit in the "Allocation gap report" category and on the Analytics page next to the 22 gap formats."""
from .alc_gap_catalog import AUDIENCE, CATEGORY, HO_AUDIENCE
from .bi_catalog import D, M, V

_T, _C, _S, _P = "Report", "Check", "Store", "Merchandise"
_REFRESH = ("After every ARS allocation run (07:30 and 13:30 IST); 35 report dates are kept. The report date is the "
            "ARS session day minus one, as in the workbook's file name.")

CHECKS_DATASET = dict(
    code="alc_mrst_checks", name="MR-ST-MJ-ALC gap checks",
    description="The gap-allocation workbook's 28 checks on each ARS run: rows checked and gaps per check, by segment "
                "and division.",
    view="V_BI_ALC_MRST_CHECKS", sql="select * from V2RETAIL.SILVER.ALC_MRST_CHECKS", snapshot_dim=None, scope=None,
    cache=3600, audience=HO_AUDIENCE, refresh=_REFRESH,
    dimensions=[
        D("report_date", "Report date", "REPORT_DATE", "date", "Time"),
        D("week", "Week", "REPORT_DATE", "date", "Time", "week"),
        D("check_no", "Check no", "CHECK_NO", group=_C), D("level", "Level", "LEVEL", group=_C),
        D("subject", "Subject", "SUBJECT", group=_C), D("check", "Gap", "CHECK_NAME", group=_C),
        D("segment", "SEG", "SEG", group=_P), D("division", "DIV", "DIV", group=_P),
        D("session", "ARS session", "SESSION_ID", group=_T),
    ],
    measures=[
        M("checked", "Rows checked", "CHECKED_ROWS", time_agg="sum"), M("gaps", "Gaps", "GAPS", time_agg="sum"),
        M("gap_pct", "Gap %", agg="ratio", num="gaps", den="checked", fmt="pct"),
        M("gap_qty", "Gap qty", "GAP_QTY", time_agg="sum"),
        M("checks_failing", "Checks with a gap", "CHECK_NO", agg="count_distinct"),
        M("days", "Report dates", "REPORT_DATE", agg="count_distinct"),
    ],
)

STMJ_DATASET = dict(
    code="alc_mrst_stmj", name="MR-ST-MJ-ALC allocation position",
    description="Store x major category position after each ARS run (02-ST-MJ, SEG APP and GM): budget and allocation "
                "display, MBQ, stock before and after allocation, allocation by RDC, fill rate, short and excess.",
    view="V_BI_ALC_MRST_STMJ", sql="select * from V2RETAIL.SILVER.ALC_MRST_ST_MJ", snapshot_dim="report_date",
    scope="ST_CD", cache=3600, audience=AUDIENCE, refresh=_REFRESH,
    dimensions=[
        D("report_date", "Report date", "REPORT_DATE", "date", "Time"),
        D("zone", "Zone", "ZONE_CODE", group=_S), D("region", "Region", "REGION_CODE", group=_S),
        D("rdc", "RDC", "RDC", group=_S), D("store", "ST-CD", "ST_CD", group=_S), D("store_name", "ST-NM", "ST_NM", group=_S),
        D("store_status", "ST STAT", "ST_STAT", group=_S), D("scheduled", "SCHLD ST", "SCHLD", group=_S),
        D("segment", "SEG", "SEG", group=_P), D("division", "DIV", "DIV", group=_P),
        D("sub_division", "SUB DIV", "SUB_DIV", group=_P), D("major_category", "MJ", "MAJ_CAT", group=_P),
        D("mj_status", "MJ STAT", "MJ_STAT", group=_P), D("season", "SSN", "SSN", group=_P),
    ],
    measures=[
        M("bgt_disp", "BGT DISP-Q", "BGT_DISP"), M("alc_disp", "ALC DISP-Q", "ALC_DISP"),
        M("disp_vs_bgt", "ALC vs BGT DISP %", agg="growth", num="alc_disp", den="bgt_disp", fmt="pct"),
        M("bgt_mbq", "BGT MBQ", "BGT_MBQ"), M("alc_mbq", "ALC MBQ", "ALC_MBQ"),
        M("stk_before", "ST-TTL STK-Q (BEFORE)", "STK_BEFORE"),
        M("fr_before", "FR% (BEFORE)", agg="ratio", num="stk_before", den="alc_mbq", fmt="pct"),
        M("dh24_alc", "DH24 ALC-Q", "DH24_ALC_Q"), M("dw01_alc", "DW01 ALC-Q", "DW01_ALC_Q"), M("alc_q", "TTL ALC-Q", "ALC_Q"),
        M("stk_after", "ST-TTL STK-Q (AFT ALC)", "STK_AFTER"),
        M("fr_after", "FILL RATE% (AFT-ALC)", agg="ratio", num="stk_after", den="alc_mbq", fmt="pct"),
        M("short_q", "SHORT-Q AFTER ALC", "SHORT_Q"), M("short_disp_q", "SHORT-Q AFTER ALC-BGT DISP", "SHORT_DISP_Q"),
        M("excess_q", "EXCESS Q AFTER ALC", "EXCESS_Q"), M("excess_alc_q", "EXCESS ALC-Q (110%)", "EXCESS_ALC_Q"),
        M("sale_l7d", "SALE-Q L-7D", "SALE_L7D"), M("dc_pend", "DC PEND-Q", "DC_PEND_Q"),
        M("bgt_gnd", "BGT GND", "BGT_GND"), M("alc_gnd", "ALC GND", "ALC_GND"),
        M("low_fr_mj", "LOW FR% MJ-COUNT (<80%)", "LOW_FR_FLAG"), M("high_fr_mj", "HIGH FR% MJ-COUNT (>120%)", "HIGH_FR_FLAG"),
        M("stores", "Stores", "ST_CD", agg="count_distinct"),
    ],
)

GAPS_DATASET = dict(
    code="alc_mrst_gaps", name="MR-ST-MJ-ALC gap rows",
    description="Every store, store x major category, major category and RDC generic-colour that one of the "
                "gap-allocation workbook's checks flags, with the gap quantity.",
    view="V_BI_ALC_MRST_GAPS", sql="select * from V2RETAIL.SILVER.ALC_MRST_GAPS", snapshot_dim="report_date",
    scope="ST_CD", cache=3600, audience=AUDIENCE, refresh=_REFRESH,
    dimensions=[
        D("report_date", "Report date", "REPORT_DATE", "date", "Time"),
        D("check_no", "Check no", "CHECK_NO", group=_C), D("level", "Level", "LEVEL", group=_C),
        D("subject", "Subject", "SUBJECT", group=_C), D("check", "Gap", "CHECK_NAME", group=_C),
        D("zone", "Zone", "ZONE_CODE", group=_S), D("region", "Region", "REGION_CODE", group=_S),
        D("store", "ST-CD", "ST_CD", group=_S), D("store_name", "ST-NM", "ST_NM", group=_S),
        D("store_status", "ST STAT", "ST_STAT", group=_S),
        D("segment", "SEG", "SEG", group=_P), D("division", "DIV", "DIV", group=_P),
        D("sub_division", "SUB DIV", "SUB_DIV", group=_P), D("major_category", "MJ", "MAJ_CAT", group=_P),
        D("generic_article", "GEN-ART", "GEN_ART", group=_P), D("colour", "CLR", "CLR", group=_P),
        D("vendor", "MERG V-NM", "VENDOR", group=_P),
    ],
    measures=[
        M("gaps", "Gaps", "CHECK_NO", agg="count"), M("gap_qty", "Gap qty", "GAP_QTY"),
        M("gap_stores", "Stores with a gap", "GAP_ST_CD", agg="count_distinct"),
        M("gap_mjs", "Major categories with a gap", "GAP_MAJ_CAT", agg="count_distinct"),
        M("gap_gen_clr", "Gen-colours with a gap", "GAP_GEN_CLR", agg="count_distinct"),
    ],
)

DATASETS = [CHECKS_DATASET, STMJ_DATASET, GAPS_DATASET]

_CHECK_TABLE = ["checked", "gaps", "gap_pct", "gap_qty"]

OVERVIEW = dict(
    name="MR-ST-MJ-ALC · Dashboard", category=CATEGORY, dataset="alc_mrst_checks", audience=HO_AUDIENCE,
    description="The gap-allocation workbook's DASHBOARD sheet, live: every check on the latest ARS run with rows "
                "checked, gaps, gap % and gap qty, where the gaps sit by division, and how they move day by day.",
    definition={"version": 1, "filters": [], "pages": [
        {"id": "p1", "name": "Dashboard", "slicers": [{"dim": "report_date"}, {"dim": "level"}, {"dim": "segment"},
                                                      {"dim": "division"}],
         "visuals": [
             V("k1", "kpi", "Gaps (all checks)", 0, 0, 3, 2, measures=["gaps"]),
             V("k2", "kpi", "Gap qty", 3, 0, 3, 2, measures=["gap_qty"]),
             V("k3", "kpi", "Checks with a gap", 6, 0, 3, 2, measures=["checks_failing"]),
             V("k4", "kpi", "Gap % (gaps / rows checked)", 9, 0, 3, 2, measures=["gap_pct"]),
             V("t1", "table", "Every check, as on the workbook's DASHBOARD sheet (open Gap drill-down for the rows)",
               0, 2, 12, 12, dims=["check_no", "level", "subject", "check"], measures=_CHECK_TABLE,
               sort={"by": "check_no", "dir": "asc"}, limit=50),
             V("b1", "bar", "Gaps by check", 0, 14, 6, 8, dims=["check"], measures=["gaps"],
               sort={"by": "gaps", "dir": "desc"}, limit=30),
             V("b2", "column", "Gaps by level", 6, 14, 6, 8, dims=["level"], measures=["gaps"],
               sort={"by": "gaps", "dir": "desc"}),
         ]},
        {"id": "p2", "name": "By division", "slicers": [{"dim": "report_date"}, {"dim": "level"}, {"dim": "segment"}],
         "visuals": [
             V("m1", "matrix", "Gaps: check by division", 0, 0, 12, 12, dims=["check", "division"], measures=["gaps"]),
             V("t1", "table", "Gaps by segment and division", 0, 12, 12, 8, dims=["segment", "division"],
               measures=_CHECK_TABLE, sort={"by": "gaps", "dir": "desc"}, limit=50),
         ]},
        {"id": "p3", "name": "Trend", "slicers": [{"dim": "report_date", "mode": "range", "preset": "mtd"},
                                                  {"dim": "level"}, {"dim": "check"}, {"dim": "division"}],
         "visuals": [
             V("l1", "line", "Gaps per report date", 0, 0, 12, 6, dims=["report_date"], measures=["gaps"],
               sort={"by": "report_date", "dir": "asc"}),
             V("l2", "line", "Gap % per report date", 0, 6, 12, 6, dims=["report_date"], measures=["gap_pct"],
               sort={"by": "report_date", "dir": "asc"}),
             V("m1", "matrix", "Gaps: check by report date", 0, 12, 12, 10, dims=["check_no", "report_date"],
               measures=["gaps"]),
         ]},
    ]},
)

POSITION = dict(
    name="MR-ST-MJ-ALC · Allocation position", category=CATEGORY, dataset="alc_mrst_stmj", audience=AUDIENCE,
    description="What the latest ARS run allocated against budget: display and MBQ, stock before and after, allocation "
                "from DH24 and DW01, fill rate, short and excess, by season x division (the DIV-SUMMARY sheet), "
                "zone, store and major category.",
    definition={"version": 1, "filters": [], "pages": [
        {"id": "p1", "name": "Summary", "slicers": [{"dim": "report_date"}, {"dim": "zone"}, {"dim": "rdc"},
                                                    {"dim": "segment"}, {"dim": "season"}],
         "visuals": [
             V("k1", "kpi", "BGT DISP-Q", 0, 0, 2, 2, measures=["bgt_disp"]),
             V("k2", "kpi", "ALC DISP-Q", 2, 0, 2, 2, measures=["alc_disp"]),
             V("k3", "kpi", "TTL ALC-Q", 4, 0, 2, 2, measures=["alc_q"]),
             V("k4", "kpi", "FILL RATE% (AFT-ALC)", 6, 0, 2, 2, measures=["fr_after"]),
             V("k5", "kpi", "SHORT-Q AFTER ALC", 8, 0, 2, 2, measures=["short_q"]),
             V("k6", "kpi", "EXCESS Q AFTER ALC", 10, 0, 2, 2, measures=["excess_q"]),
             V("t1", "table", "DIV-SUMMARY: segment x division x season", 0, 2, 12, 10,
               dims=["segment", "division", "season"],
               measures=["bgt_disp", "bgt_mbq", "alc_disp", "alc_mbq", "stk_after", "fr_after", "short_q", "excess_q"],
               sort={"by": "alc_mbq", "dir": "desc"}, limit=200),
             V("c1", "column", "Fill rate before and after allocation by division", 0, 12, 6, 7, dims=["division"],
               measures=["fr_before", "fr_after"]),
             V("c2", "bar", "Allocation by RDC and division", 6, 12, 6, 7, dims=["division"],
               measures=["dh24_alc", "dw01_alc"]),
         ]},
        {"id": "p2", "name": "Zones & stores", "slicers": [{"dim": "report_date"}, {"dim": "zone"}, {"dim": "rdc"},
                                                           {"dim": "store_status"}, {"dim": "scheduled"},
                                                           {"dim": "division"}],
         "visuals": [
             V("b1", "column", "Fill rate after allocation by zone", 0, 0, 6, 6, dims=["zone"], measures=["fr_after"]),
             V("b2", "column", "Short and excess by zone", 6, 0, 6, 6, dims=["zone"], measures=["short_q", "excess_q"]),
             V("t1", "table", "Stores (01-ST-ONE-LINER): lowest fill rate first", 0, 6, 12, 14,
               dims=["store", "store_name", "store_status", "zone", "rdc", "scheduled"],
               measures=["alc_disp", "alc_mbq", "stk_before", "alc_q", "stk_after", "fr_after", "short_q", "excess_q",
                         "low_fr_mj", "high_fr_mj"],
               sort={"by": "fr_after", "dir": "asc"}, limit=600),
         ]},
        {"id": "p3", "name": "Major categories", "slicers": [{"dim": "report_date"}, {"dim": "segment"},
                                                             {"dim": "division"}, {"dim": "season"}, {"dim": "zone"}],
         "visuals": [
             V("t1", "table", "Major categories (03-CO-MJ): most short first", 0, 0, 12, 12,
               dims=["segment", "division", "sub_division", "major_category", "season", "mj_status"],
               measures=["bgt_disp", "alc_disp", "alc_mbq", "stk_before", "alc_q", "stk_after", "fr_after", "short_q",
                         "excess_q", "stores"],
               sort={"by": "short_q", "dir": "desc"}, limit=1000),
             V("m1", "matrix", "Fill rate after allocation: major category by zone", 0, 12, 12, 9,
               dims=["major_category", "zone"], measures=["fr_after"]),
         ]},
    ]},
)

GAP_ROWS = dict(
    name="MR-ST-MJ-ALC · Gap drill-down", category=CATEGORY, dataset="alc_mrst_gaps", audience=AUDIENCE,
    description="The rows behind each check on the latest ARS run: which stores, store x major categories, major "
                "categories and RDC generic-colours are flagged, and by how much.",
    definition={"version": 1, "filters": [], "pages": [
        {"id": "p1", "name": "Stores", "slicers": [{"dim": "report_date"}, {"dim": "check"}, {"dim": "zone"},
                                                   {"dim": "store_status"}, {"dim": "division"}],
         "visuals": [
             V("k1", "kpi", "Gaps", 0, 0, 4, 2, measures=["gaps"]),
             V("k2", "kpi", "Stores with a gap", 4, 0, 4, 2, measures=["gap_stores"]),
             V("k3", "kpi", "Gap qty", 8, 0, 4, 2, measures=["gap_qty"]),
             V("m1", "matrix", "Gaps: store by check (store and store x MJ checks)", 0, 2, 12, 10,
               dims=["store", "check_no"], measures=["gaps"]),
             V("t1", "table", "Stores with the most gaps", 0, 12, 12, 8,
               dims=["store", "store_name", "store_status", "zone"], measures=["gaps", "gap_qty", "gap_mjs"],
               sort={"by": "gaps", "dir": "desc"}, limit=600),
         ]},
        {"id": "p2", "name": "Major categories", "slicers": [{"dim": "report_date"}, {"dim": "level"}, {"dim": "check"},
                                                             {"dim": "segment"}, {"dim": "division"}],
         "visuals": [
             V("b1", "bar", "Gaps by division", 0, 0, 6, 7, dims=["division"], measures=["gaps"],
               sort={"by": "gaps", "dir": "desc"}, limit=20),
             V("b2", "bar", "Gap qty by sub-division", 6, 0, 6, 7, dims=["sub_division"], measures=["gap_qty"],
               sort={"by": "gap_qty", "dir": "desc"}, limit=30),
             V("t1", "table", "Major categories with the most gaps", 0, 7, 12, 13,
               dims=["segment", "division", "sub_division", "major_category"],
               measures=["gaps", "gap_qty", "gap_stores", "gap_gen_clr"], sort={"by": "gaps", "dir": "desc"}, limit=1000),
         ]},
        # pages cannot carry their own filter: pick CO-ART in Level for the article checks only
        {"id": "p3", "name": "Articles (04-CO-ART)", "slicers": [{"dim": "report_date"}, {"dim": "level"},
                                                                 {"dim": "check"}, {"dim": "division"},
                                                                 {"dim": "major_category"}, {"dim": "vendor"}],
         "visuals": [
             V("b1", "bar", "Article gaps by check", 0, 0, 6, 6, dims=["check"], measures=["gaps"],
               sort={"by": "gaps", "dir": "desc"}),
             V("b2", "bar", "Article gaps by vendor", 6, 0, 6, 6, dims=["vendor"], measures=["gaps"],
               sort={"by": "gaps", "dir": "desc"}, limit=20),
             V("t1", "table", "Gen-colours flagged, biggest MSA first", 0, 6, 12, 14,
               dims=["check", "division", "major_category", "generic_article", "colour", "vendor"],
               measures=["gap_qty"], sort={"by": "gap_qty", "dir": "desc"}, limit=2000),
         ]},
        {"id": "p4", "name": "All gap rows", "slicers": [{"dim": "report_date"}, {"dim": "level"}, {"dim": "check"},
                                                         {"dim": "zone"}, {"dim": "division"}],
         "visuals": [
             V("t1", "table", "Every flagged row, biggest gap first", 0, 0, 12, 20,
               dims=["check_no", "check", "store", "store_name", "zone", "segment", "division", "major_category",
                     "generic_article", "colour"],
               measures=["gap_qty"], sort={"by": "gap_qty", "dir": "desc"}, limit=2000),
         ]},
    ]},
)

REPORTS = [OVERVIEW, POSITION, GAP_ROWS]

# visual ids must be unique across a whole report, not per page: prefix each with its page id
for _r in REPORTS:
    for _p in _r["definition"]["pages"]:
        for _v in _p["visuals"]:
            _v["id"] = _p["id"] + _v["id"]
