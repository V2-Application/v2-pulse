"""Planning > PLANNOGRAM & DPN (09-Dec-2026, user: "build the planogram reports from DFS ... NATIONAL MODEL, ST BOM, ST BOM SUMMARY,
CO BOM SUMMARY"; then "remove the filters from top and give filter on columns, column names in capital"): the four grids of the DFS
Planogram section (sale-plan, planning-service/src/routes/sfPlanogram2.js) as MASTERS (server-side column filters, sort, paging,
Excel export), each on a live view over the tables DFS writes:

  planogram2-nat-model       PULSE.V_PLNG2_NAT_MODEL       sheet 03-NATIONAL-MODEL, rows of the latest upload batch
  planogram2-st-bom          PULSE.V_PLNG2_ST_BOM          sheet 04-ST BOM, store x MAJ_CAT, current ST BOM batch, every month
  planogram2-st-bom-summary  PULSE.V_PLNG2_ST_BOM_SUMMARY  sheet 05-ST BOM-SUMMARY, store x accessory item, same batch, every month
  planogram2-co-bom-summary  PULSE.V_PLNG2_CO_BOM_SUMMARY  sheet 06-CO-BOM SUMMARY, the ST BOM Summary summed per item over all stores

Same rules as DFS: the National Model is the rows of MAX(BATCH_ID); the ST BOM (and its summary) is the latest batch whose
ST_BOM_STATUS = 'LOADED'. MONTH = the calculated month by name (DEC-2026 ...), or SHEET (the rows as uploaded); filter the MONTH column for one month.
CO BOM Summary = per month, the sheet's 26 items in its order (an item with no summary rows shows 0), then any other item the summary
has; BGT MBQ / ST-STK = SUM over stores where CHILD ATTRIBUTE 2 = ART DEC (spaces and case ignored), ST-SHORT = PR = MAX(MBQ - STK, 0),
ST-EXCESS = MAX(STK - MBQ, 0).

The views are created by deploy/pln_planogram2_views.sql (= views_sql() below; owner DATA_PLATFORM_ADMIN, so PULSE_SVC_ROLE reads them
through the schema's future grant and needs nothing on BRONZE). seed() files the four masters; it also removes the first build's four
table reports (pl2-*), which had filters on top."""
import json
import logging
import os
import uuid

TREE = "dept:MERCH"
FOLDER = "PLANNOGRAM & DPN"          # the top-level Planning folder of that name (as spelt in the library)
BR = "V2RETAIL.BRONZE"
PULSE = "V2RETAIL.PULSE"
TAGS = ["planogram", "dfs", "planning", "bom", "live"]
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "MERCH", "SOURCING", "FINANCE"]
# True: deploy/pln_planogram2_views.sql was run in Snowflake on 09-Dec-2026 (until then seed() left the library alone: a master
# on a missing view would not open, and the table reports it replaces would be gone).
VIEWS_READY = True
OLD_TABLE_REPORTS = ["pl2-nat-model", "pl2-st-bom", "pl2-st-bom-summary", "pl2-co-bom-summary"]
# 24-Dec-2026: masters shown as a MIS Excel grid instead (user: "in excel format like CURRENT MRST") - still defined here (the view and
# /masters/view/<code> keep working), but their library card is the grid's (mis_plng_nat_explorer.py), so it is not filed again
XL_REPLACED = {"planogram2-nat-model", "planogram2-st-bom", "planogram2-st-bom-summary", "planogram2-co-bom-summary"}   # 28-Dec: + the 3 BOM grids (mis_plng_bom_explorer.py)

NM_BATCH = "(select max(BATCH_ID) from %s.PLANOGRAM2_NM_BATCH)" % BR
ST_BATCH = "(select max(BATCH_ID) from %s.PLANOGRAM2_NM_BATCH where ST_BOM_STATUS = 'LOADED')" % BR
NM_TEXT = set("SEG DIV SUB_DIV MAJ_CAT SSN MJ_STAT CURRENT_STATUS STATUS HL_OLD HL_NEW COMBI BOOKFOLD_OLD_NEW DISP_TYPE HANG_LAYER_1 "
              "HANG_LAYER_2 HANG_LAYER_3 HANG_LAYER_4 HANG_LAYER_5 FLOOR_7FT STAND_PER_LAYER REG_HANGER_ART_NO REG_HANGER_NM BF_HANGER_ART_NO "
              "BF_HANGER_NM SET_HANGER_ART_NO SET_HANGER_NM HARD_TAG_APPLICABLE".split())
ST_TEXT = set("RDC ST_CD ST_NM BOOKFOLD_ST_STATUS STATUS SEG DIV SUB_DIV MAJ_CAT COMBINATION SSN DPN DISP_STATUS FL".split())
STS_TEXT = set("ST_CD STATUS TAG_DC ST_NM FATHER_ATTR REF_ART ARTICLE CHILD_ATTR CHILD_ATTR_2".split())
DATES = {"ST_OP_DATE", "OP_DT"}

# ---------------------------------------------------------------- columns (DFS NM_COLUMNS / ST_COLUMNS / STS_COLUMNS), label = sheet header
NM_COLS = [
    ("SEG", "SEG"), ("DIV", "DIV"), ("SUB_DIV", "SUB-DIV"), ("MAJ_CAT", "MAJ CAT"), ("SSN", "SSN"), ("MJ_STAT", "MJ STAT"),
    ("CURRENT_STATUS", "CURRENT STATUS"), ("STATUS", "STATUS"), ("HL_OLD", "HL-OLD"), ("HL_NEW", "HL-NEW"), ("COMBI", "COMBI"),
    ("BOOKFOLD_OLD_NEW", "BOOKFOLD- OLD/NEW"), ("DISP_TYPE", "DISP-TYPE / 7 FT FLOOR"), ("LAYER", "LAYER"),
    ("HANG_LAYER_1", "HANGING TYPE / LAYER-1"), ("HANG_LAYER_2", "HANGING TYPE / LAYER-2"), ("HANG_LAYER_3", "HANGING TYPE / LAYER-3"),
    ("HANG_LAYER_4", "HANGING TYPE / LAYER-4"), ("HANG_LAYER_5", "HANGING TYPE / LAYER-5"), ("FLOOR_7FT", "7 FT FLOOR"),
    ("DEN_NORMAL_IROD", "ACC DENSITY / NORMAL / I-ROD"), ("DEN_NORMAL_IROD_BF", "ACC DENSITY / NORMAL / I-ROD (BOOK FOLD)"),
    ("DEN_MAXI_IROD", "ACC DENSITY / MAXI / I-ROD"), ("DEN_MAXI_IROD_BF", "ACC DENSITY / MAXI / I-ROD (BOOK FOLD)"),
    ("DEN_PIN_ROD", "ACC DENSITY / PIN-ROD"), ("DEN_SHELF_FACING", "ACC DENSITY / SHELF / 1 SHELF FACING"),
    ("DEN_SHELF_STACKING", "ACC DENSITY / SHELF / 1 FACE STACKING"), ("DEN_PER_SHELF", "ACC DENSITY / SHELF / DENSITY PER SHELF"),
    ("DEN_IROD_FACING", "ACC DENSITY / I-ROD FACING"), ("DEN_STAND_FACING", "ACC DENSITY / STAND / FACING PER STAND"),
    ("DEN_STAND_STACKING", "ACC DENSITY / STAND / STACKING PER STAND"), ("DEN_PER_STAND", "ACC DENSITY / STAND / DENSITY PER STAND"),
    ("STAND_PER_LAYER", "ACC DENSITY / NO. OF STAND / LAYER"), ("LAYER_DEN_NORMAL", "PER LAYER DENSITY / DENSITY / LAYER (NORMAL)"),
    ("LAYER_DEN_MAX", "PER LAYER DENSITY / DENSITY / LAYER (MAX)"), ("LAYER_PIN_DEN_FACING", "PER LAYER DENSITY / PIN DENSITY / LAYER (FACING)"),
    ("PINS_14I_DEN_HANGING", "PER LAYER DENSITY / PINS (14I) DENSITY / HANGING"), ("IG_LAYERS", "IMPULSE GANDOLA / IG LAYERS"),
    ("IG_FACING", "IMPULSE GANDOLA / IG FACING"), ("IG_STACKING", "IMPULSE GANDOLA / IG STACKING"),
    ("IG_DEN_PER_LAYER", "IMPULSE GANDOLA / DENSITY / LAYER (IG)"), ("IG_DENSITY", "IMPULSE GANDOLA / IG DENSITY"),
    ("ACC_NO_OF_LAYER", "ACC COUNT/FIX / NO OF LAYER"), ("ACC_NO_NORMAL_IROD", "ACC COUNT/FIX / NO OF NORMAL I-ROD"),
    ("ACC_NO_IROD_BF", "ACC COUNT/FIX / NO OF I-ROD (BOOK FOLD)"), ("ACC_NO_PROD", "ACC COUNT/FIX / NO OF P-ROD"),
    ("ACC_NO_SHELF", "ACC COUNT/FIX / NO OF SHELF"), ("ACC_HORIZONTAL_BAR", "ACC COUNT/FIX / HORIZONTAL BAR"),
    ("FINAL_7FT_NORMAL_DEN", "FINAL DENSITY/FIX / 7FT NORMAL"), ("FINAL_7FT_MAXI_DEN", "FINAL DENSITY/FIX / 7FT MAXI"),
    ("REG_HANGER_ART_NO", "REGULAR HANGER / ARTICLE NO"), ("REG_HANGER_NM", "REGULAR HANGER / HANGER NM"),
    ("BF_HANGER_ART_NO", "BOOK FOLD HANGER / ARTICLE NO"), ("BF_HANGER_NM", "BOOK FOLD HANGER / HANGER NM"),
    ("SET_HANGER_ART_NO", "SET HANGER / ARTICLE NO"), ("SET_HANGER_NM", "SET HANGER / HANGER NM"),
    ("BGT_FIX", "BGT FIX"), ("FIX_7FT", "FIX-BREAKUP / 7 FT"), ("FIX_IMPULSE", "FIX-BREAKUP / IMPULSE"), ("FIX_TW", "FIX-BREAKUP / TW"),
    ("FIX_PILLAR", "FIX-BREAKUP / PILLAR"), ("DISP_STK_QTY", "DISP-STK-QTY"),
]
BOM_COLS = [
    ("BOM_REG_IROD", "ACC BOM / REGULAR I-ROD"), ("BOM_BF_IROD", "ACC BOM / BOOK FOLD (I ROD)"), ("BOM_IROD", "ACC BOM / I-ROD"),
    ("BOM_SHELF", "ACC BOM / SHELF"), ("BOM_BRACKET", "ACC BOM / BRACKET"), ("BOM_VACUUM", "ACC BOM / VACUUM"),
    ("BOM_PROD", "ACC BOM / P-ROD"), ("BOM_HBAR", "ACC BOM / H-BAR"), ("BOM_MS_BELT_STAND", "ACC BOM / MS BELT-STAND"),
    ("BOM_SUNGLASS_STAND", "ACC BOM / SUNGLASS-STAND"), ("BOM_WALLET_STAND", "ACC BOM / WALLET STAND"),
    ("BOM_NAIL_PAINT_STAND", "ACC BOM / NAIL PAINT-STAND"), ("BOM_LIPSTICK_STAND", "ACC BOM / LIPSTICK-STAND"),
    ("BOM_SHOES_HANGER", "ACC BOM / SHOES HANGER"), ("BOM_SLIPPER_HANGER", "ACC BOM / SLIPPER HANGER"),
    ("BOM_BABA_SUIT_HANGER_12", "ACC BOM / BABA SUIT HANGER-12"), ("BOM_BABA_SUIT_HANGER_9", "ACC BOM / BABA SUIT HANGER-9"),
    ("BOM_BOTTOM_CLIP_HANGER_12", "ACC BOM / BOTTOM CLIP HANGER-12"), ("BOM_BOTTOM_CLIP_HANGER_9", "ACC BOM / BOTTOM CLIP HANGER-9"),
    ("BOM_COAT_HANGER", "ACC BOM / COAT HANGER"), ("BOM_HANGER_10INC_LONG_DROP", "ACC BOM / HANGER 10INC LONG DROP M-9510"),
    ("BOM_SINGLE_GRIP_HANGER", "ACC BOM / SINGLE GRIP HANGER"), ("BOM_TOP_HANGER_10", "ACC BOM / TOP HANGER-10"),
    ("BOM_TOP_HANGER_12", "ACC BOM / TOP HANGER-12"), ("BOM_TOP_HANGER_17", "ACC BOM / TOP HANGER-17"),
    ("BOM_SEMI_FORMAL_SHIRT_HANGER_4", "ACC BOM / SEMI FORMAL SHIRT HANGER-4"),
]
NM_ALL = NM_COLS + BOM_COLS + [("HARD_TAG_APPLICABLE", "HARD TAG APPLICABLE"), ("HARD_TAG", "HARD TAG")]
ST_ALL = [
    ("RDC", "RDC"), ("ST_CD", "ST CD"), ("ST_NM", "ST"), ("ST_AREA", "ST AREA"), ("BOOKFOLD_ST_STATUS", "BOOKFOLD STORE STATUS"),
    ("ST_OP_DATE", "ST OP-DATE"), ("STATUS", "STATUS"), ("SEG", "SEG"), ("DIV", "DIV"), ("SUB_DIV", "SUB-DIV"), ("MAJ_CAT", "MAJ CAT"),
    ("COMBINATION", "COMBINATION"), ("SSN", "SSN"), ("DPN", "DPN"), ("DISP_STATUS", "DISP-STATUS"), ("FL", "FL"),
    ("BGT_FIX", "BGT FIX"), ("BGT_FIX_PCT", "BGT FIX%"), ("FIX_7FT", "FIX-BREAKUP / 7 FT"), ("FIX_IMPULSE", "FIX-BREAKUP / IMPULSE"),
    ("FIX_TW", "FIX-BREAKUP / TW"), ("FIX_PILLAR", "FIX-BREAKUP / PILLAR"), ("DISP_STK_QTY", "DISP-STK-QTY"),
] + [(c, "ACC BOM / P-ROD 8-MM" if c == "BOM_PROD" else l) for c, l in BOM_COLS] + [("HARD_TAG", "ACC BOM / HARD TAG")]
STS_ALL = [
    ("ST_CD", "ST CD"), ("STATUS", "STATUS"), ("TAG_DC", "TAG DC"), ("ST_AREA", "ST AREA"), ("OP_DT", "OP DT"), ("ST_NM", "ST NM"),
    ("FATHER_ATTR", "FATHER ATTRIBUTES NEW"), ("REF_ART", "REF-ART"), ("ARTICLE", "ARTICLE"), ("CHILD_ATTR", "CHILD ATTRIBUTE 1"),
    ("CHILD_ATTR_2", "CHILD ATTRIBUTE 2"), ("TTL_FIX_ACC_BOM_QTY", "TTL FIX ACC BOM-QTY"), ("ADD_FIX_ACC_BOM_QTY", "ADD FIX ACC BOM-QTY"),
    ("BGT_MBQ", "BGT MBQ"), ("ST_STK", "ST-STK"), ("SHORT_QTY", "SHORT"), ("EXCESS_QTY", "EXCESS"),
]

# CO BOM Summary rows (DFS COS_ITEMS, sheet order): ARTICLE, REF ART, ART DEC; FATHER for an item with no summary rows (DFS STS_ITEMS)
CO_ITEMS = [
    ("1512004950", "1512035264", "BABA_SUIT_HANGER-12 (ART NO.1512004950)", "HANGER"),
    ("1512004949", "1512035258", "BABA_SUIT_HANGER-9 (ART NO. 1512004949)", "HANGER"),
    ("1512004948", "1512035263", "BOTTOM_CLIP_HANGER-12 (ART NO.1512004948)", "HANGER"),
    ("1512004947", "1512035262", "BOTTOM_CLIP_HANGER-9 (ART NO.1512004947)", "HANGER"),
    ("1510004709", "1510034283", "BRACKET", "BRACKET"),
    ("1512005031", "1512035252", "COAT_HANGER (ART NO. 1512005031)", "HANGER"),
    ("1512005840", "1512035244", "HARD TAG", "HARD TAG"),
    ("1510003611", "1510034183", "H-BAR-FLOOR", "H-BAR"),
    ("1510003612", "1510034086", "H-BAR-WALL", "H-BAR"),
    ("1510001590", "1510034088", "I -ROD", "I -ROD"),
    ("1510032030", "1510034558", "LIPSTICK-STAND", "STAND"),
    ("1510031505", "1512035255", "MENS_SHOES_HANGER", "HANGER"),
    ("1510031521", "1512035254", "MS_BELT-STAND", "STAND"),
    ("1510031911", "1510034540", "NAIL_PAINT-STAND", "STAND"),
    ("1510031773", "1510034520", "P-ROD 8-MM", "P-ROD"),
    ("", "", "SAREE HANGER", "HANGER"),
    ("1512033831", "1512033831", "HANGER_10INC_WITH LONG DROP_M-9510", "HANGER"),
    ("1510031995", "1510034299", "SHELF", "SHELF"),
    ("1512005450", "1512035267", "SINGLE_GRIP_HANGER (ART NO. 1512005450)", "HANGER"),
    ("", "", "SLIPPER_HANGER", "HANGER"),
    ("1510032029", "", "SUNGLASS-STAND", "STAND"),
    ("1512004944", "1512035261", "TOP_HANGER-10 (ART NO.1512004944)", "HANGER"),
    ("1512004943", "1512035260", "TOP_HANGER-12 (ART NO.1512004943)", "HANGER"),
    ("1512004942", "1512035259", "TOP_HANGER-17 (ART NO.1512004942)", "HANGER"),
    ("", "", "VACUUM", "VACUUM"),
    ("1510031876", "1512035253", "WALLET STAND", "STAND"),
]

KEY = "regexp_replace(upper(%s), '\\\\s+', '')"   # DFS keyOf(): no whitespace, upper case
# MONTH = DEC-2026 ... (user, 09-Dec: "month should show the month name"), SHEET = as uploaded; MONTH_ID (hidden) orders it
MONTH = "iff(t.MONTH_ID is null, 'SHEET', upper(to_char(to_date(t.MONTH_ID::varchar, 'YYYYMM'), 'MON-YYYY')))"
MONTH_ID = "coalesce(t.MONTH_ID, 999999)"
# no store scope (user, 09-Dec: ST BOM / ST BOM SUMMARY came back empty for an HO login): company planning data, like the
# planogram masters before them
MCOLS = [("MONTH", "MONTH", "text"), ("MONTH_ID", "MONTH NO", "number")]


def _q(s):
    return "'" + str(s).replace("'", "''") + "'"


def _list(cols):
    return ",\n  ".join("t.%s" % c for c, _ in cols)


def _co_sql():
    items = ",\n    ".join("(%d, %s, %s, %s, %s)" % (n, _q(a), _q(r), _q(d), _q(f)) for n, (a, r, d, f) in enumerate(CO_ITEMS, 1))
    return ("with t as (select * from %s.PLANOGRAM2_ST_BOM_SUMMARY where BATCH_ID = %s),\n"
            "m as (select distinct %s MONTH, %s MONTH_ID from t),\n"
            "s as (select %s MONTH, %s k, min_by(t.CHILD_ATTR_2, t.SRC_ROW) d, min_by(t.FATHER_ATTR, t.SRC_ROW) fa,\n"
            "    min_by(t.ARTICLE, t.SRC_ROW) art, min_by(t.REF_ART, t.SRC_ROW) ref, sum(coalesce(t.BGT_MBQ, 0)) mbq, sum(coalesce(t.ST_STK, 0)) stk,"
            " min(t.SRC_ROW) r\n  from t where nullif(trim(t.CHILD_ATTR_2), '') is not null group by 1, 2),\n"
            "i as (select column1 seq, column2 art, column3 ref, column4 d, column5 fa, %s k from values\n    %s),\n"
            "x as (select m.MONTH, m.MONTH_ID, i.seq, coalesce(s.fa, i.fa) fa, nullif(i.art, '') art, nullif(i.ref, '') ref, i.d, coalesce(s.mbq, 0) mbq,"
            " coalesce(s.stk, 0) stk\n  from m cross join i left join s on s.MONTH = m.MONTH and s.k = i.k\n"
            "  union all\n"
            "  select s.MONTH, (select max(m.MONTH_ID) from m where m.MONTH = s.MONTH), 1000 + s.r, s.fa, iff(trim(s.art) in ('', '0'), null, s.art), iff(trim(s.ref) in ('', '0'), null, s.ref), s.d,"
            " s.mbq, s.stk\n  from s where s.k not in (select k from i))\n"
            "select MONTH, MONTH_ID, seq SEQ, fa FATHER_ATTR, art ARTICLE, ref REF_ART, d ART_DESC, mbq BGT_MBQ, stk ST_STK,\n"
            "  greatest(mbq - stk, 0) ST_SHORT, greatest(stk - mbq, 0) ST_EXCESS, greatest(mbq - stk, 0) PR\nfrom x"
            % (BR, ST_BATCH, MONTH, MONTH_ID, MONTH, KEY % "t.CHILD_ATTR_2", KEY % "column4", items))


CO_COLS = [("MONTH", "MONTH"), ("MONTH_ID", "MONTH NO"), ("SEQ", "SR NO"), ("FATHER_ATTR", "FATHER ATTRIBUTES NEW"), ("ARTICLE", "ARTICLE"), ("REF_ART", "REF ART"),
           ("ART_DESC", "ART DEC"), ("BGT_MBQ", "BGT MBQ"), ("ST_STK", "ST-STK"), ("ST_SHORT", "ST-SHORT"), ("ST_EXCESS", "ST-EXCESS"), ("PR", "PR")]

VIEWS = [
    # code, name, view, select, columns [(name, label, type)], keys, default sort, scope, description
    dict(code="planogram2-nat-model", name="PLANOGRAM — NATIONAL MODEL", view="V_PLNG2_NAT_MODEL",
         sql="select t.SRC_ROW EXCEL_ROW,\n  %s\nfrom %s.PLANOGRAM2_NM_RAW t\nwhere t.BATCH_ID = %s" % (_list(NM_ALL), BR, NM_BATCH),
         cols=[("EXCEL_ROW", "EXCEL ROW", "number")] + [(c, l, "text" if c in NM_TEXT else "number") for c, l in NM_ALL],
         keys=["EXCEL_ROW"], sort="EXCEL_ROW", scope=None,
         desc="DFS Planogram > National Model (sheet 03-NATIONAL-MODEL): the latest upload, every MAJ_CAT with its display model, "
              "densities, fixture break-up and accessory BOM."),
    dict(code="planogram2-st-bom", name="PLANOGRAM — ST BOM", view="V_PLNG2_ST_BOM",
         sql="select %s MONTH, %s MONTH_ID, t.SRC_ROW EXCEL_ROW,\n  %s\nfrom %s.PLANOGRAM2_ST_BOM t\nwhere t.BATCH_ID = %s" % (MONTH, MONTH_ID, _list(ST_ALL), BR, ST_BATCH),
         cols=MCOLS + [("EXCEL_ROW", "EXCEL ROW", "number")]
              + [(c, l, "date" if c in DATES else "text" if c in ST_TEXT else "number") for c, l in ST_ALL],
         keys=["MONTH_ID", "EXCEL_ROW"], sort="MONTH_ID", scope=None,
         desc="DFS Planogram > ST BOM (sheet 04-ST BOM): the national model spread over every store, store x MAJ_CAT fixtures and "
              "accessory BOM. MONTH = each calculated month (DEC-2026 ...) or SHEET (as uploaded): filter MONTH for one month."),
    dict(code="planogram2-st-bom-summary", name="PLANOGRAM — ST BOM SUMMARY", view="V_PLNG2_ST_BOM_SUMMARY",
         sql="select %s MONTH, %s MONTH_ID, t.SRC_ROW EXCEL_ROW,\n  %s\nfrom %s.PLANOGRAM2_ST_BOM_SUMMARY t\nwhere t.BATCH_ID = %s" % (MONTH, MONTH_ID, _list(STS_ALL), BR, ST_BATCH),
         cols=MCOLS + [("EXCEL_ROW", "EXCEL ROW", "number")]
              + [(c, l, "date" if c in DATES else "text" if c in STS_TEXT else "number") for c, l in STS_ALL],
         keys=["MONTH_ID", "EXCEL_ROW"], sort="MONTH_ID", scope=None,
         desc="DFS Planogram > ST BOM Summary (sheet 05-ST BOM-SUMMARY): store x accessory item - total and additional fixture "
              "accessory BOM, BGT MBQ, store stock, short and excess. MONTH = each calculated month (DEC-2026 ...) or SHEET: filter MONTH for one month."),
    dict(code="planogram2-co-bom-summary", name="PLANOGRAM — CO BOM SUMMARY", view="V_PLNG2_CO_BOM_SUMMARY", sql=_co_sql(),
         cols=[(c, l, "number" if c in ("MONTH_ID", "SEQ", "BGT_MBQ", "ST_STK", "ST_SHORT", "ST_EXCESS", "PR") else "text") for c, l in CO_COLS],
         keys=["MONTH_ID", "SEQ"], sort="MONTH_ID", scope=None,
         desc="DFS Planogram > CO BOM Summary (sheet 06-CO-BOM SUMMARY): company level, one row per accessory item - the ST BOM Summary "
              "summed over every store: BGT MBQ, store stock, short, excess and PR (= short). Filter MONTH for one month."),
]


def views_sql() -> str:
    """The DDL of the four views (deploy/pln_planogram2_views.sql)."""
    return "\n\n".join("create or replace view %s.%s\n  comment = %s\nas\n%s;" % (
        PULSE, v["view"], _q("V2Pulse master %s (Planning > PLANNOGRAM & DPN), live over the DFS Planogram tables "
                             "(pulse/modules/planogram2_reports.py)" % v["code"]), v["sql"]) for v in VIEWS)


DATASETS, REPORTS = [], []


def seed(cur, rid=None):
    cur.execute("savepoint planogram2_seed")
    try:
        _seed(cur)
        cur.execute("release savepoint planogram2_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint planogram2_seed")
        logging.getLogger("pulse").warning("planogram2 masters seed skipped: %s", e)


def _seed(cur):
    if not VIEWS_READY:
        return
    cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and name = %s and not is_archived"
                " order by sort_order limit 1", (TREE, FOLDER))
    f = cur.fetchone()
    if not f:
        return
    # the first build's table reports (filters on top) give way to these masters
    cur.execute("delete from nav.item where report_id in (select id from rpt.report where code = any(%s))", (OLD_TABLE_REPORTS,))
    cur.execute("delete from rpt.report where code = any(%s)", (OLD_TABLE_REPORTS,))
    cur.execute("delete from data.query_def where code = any(%s)", (OLD_TABLE_REPORTS,))
    for n, v in enumerate(VIEWS, 1):
        cols = [{"name": c, "label": l, "type": t, "key": c in v["keys"], "searchable": t == "text", "filterable": True,
                 "hidden": c in ("SEQ", "MONTH_ID")} for c, l, t in v["cols"]]
        row = (v["code"], v["name"], v["desc"], "department", "MERCH", "Data Platform", "%s.%s" % (PULSE, v["view"]), json.dumps(cols),
               v["sort"], v["scope"], "internal", "Live view over the DFS Planogram tables (BRONZE.PLANOGRAM2_*): changes with every "
               "National Model upload in DFS - no refresh job.", "live", AUDIENCE, TAGS, 900)
        cur.execute("insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort,"
                    " scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)"
                    " values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) on conflict (code) do update set name = excluded.name,"
                    " description = excluded.description, source_object = excluded.source_object, columns = excluded.columns,"
                    " default_sort = excluded.default_sort, scope_column = excluded.scope_column, refresh_note = excluded.refresh_note,"
                    " status = excluded.status, audience_roles = excluded.audience_roles, tags = excluded.tags, updated_at = now()"
                    " returning id", row)
        mid = cur.fetchone()["id"]
        if v["code"] in XL_REPLACED and (os.environ.get("PULSE_SKIP_DEPLOY_FOLDERS") or "").strip() != "1":
            continue   # the Excel grid's card stands in its place (a local run on the live DB keeps the master's card)
        cur.execute("select 1 from nav.item where folder_id = %s and master_id = %s", (f["id"], mid))
        if not cur.fetchone():
            cur.execute("insert into nav.item (id, folder_id, kind, master_id, sort_order) values (%s,%s,'master',%s,%s)",
                        (uuid.uuid4(), f["id"], mid, 10 * n))
