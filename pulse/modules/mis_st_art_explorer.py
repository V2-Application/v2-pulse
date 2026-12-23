"""ST-ARTICLE Explorer: the DFS saved MIS report ST-ARTICLE (store x article) as a drill-down tree (V2Pulse addition, 6-Nov-2026).

The ST-MJ Explorer's twin one level down (pulse/modules/mis_stmj_explorer.py - read it first): DFS publishes the saved
report as V2RETAIL.SILVER.VW_MIS_ST_ARTICAL - one row per store x article (size / colour variant) with the same sale
windows and stock tags as ST-MJ plus the article's attributes (generic article, fabric, MRP, size, colour, fit, pattern,
vendor, MC, weave, range segment). Once a day the worker takes the view's SQL, puts the newest fully loaded day in place
of its previous-month-end anchor, and materialises it with the store's zone / region / state / RDC into

    V2RETAIL.PULSE.ST_ART_EXP      store x article     (~1-3 crore rows; sorted by maj-cat, store for pruning)

THE NUMBERS ARE DFS'S OWN - the same rows as DFS's report; the tree adds them up. Differences from ST-MJ, on purpose:
  - the article attributes are drill levels (impossible at store x maj-cat);
  - no Plan Store Live / Disp vs Sale columns (L_ / D_): DFS publishes them as NULL here, and a store x maj-cat plan
    on article rows would read as an article budget - plan and GND stay in the ST-MJ Explorer;
  - no day-trend window averages (W_): DFS's snapshot of them exists at store x maj-cat only.
Same build rules as ST-MJ: job st_art_explorer_build, every 10 min 05:00-15:00 IST when a newer all-store load or a
reload shows in MIS_LOAD_RUN, or a mis.admin asks; built into ST_ART_EXP_NEW and swapped in, never when it has less than
half the rows / stores of the table in use (DFS republishing the view filtered). DATA_PLATFORM_ADMIN owns the view - no grant.
"""
import collections
import logging
import re
import threading
import time
from datetime import datetime

from .. import db
from . import mis_ref_tables as ref_tr
from .mis_explorer_engine import Explorer, make_reader
from .mis_stmj_explorer import ANCHOR, STORE_ATTRS, STORE_MASTER, TILE_SQL, _catalogue, dated_sql
from .mis_stmj_explorer import T_DATA as STMJ_TABLE, T_META as STMJ_META
from .mis_var_explorer import HOST, IST, LOAD_STATE_SQL, NOW_IST, rebuild_guard

log = logging.getLogger("pulse.st_art_explorer")
SCH = "V2RETAIL.PULSE"
TABLE = "ST_ART_EXP"
T_DATA, T_META, T_CFG = f"{SCH}.{TABLE}", f"{SCH}.{TABLE}_META", f"{SCH}.{TABLE}_CONFIG"
# 6-Nov-2026: DFS's Store-wise Variant Article report - the same store x article rows as VW_MIS_ST_ARTICAL (the
# source until then) plus the full article master, 319 stock tags, this-year-vs-last-year per window (R_) and
# receipts / pending POs / transit (V_PV__). Its plan, Disp vs Sale, day-trend and allocation families (L_ D_ W_ U_
# A_) are NULL at article level and left out.
# 6-Nov-2026 (user): back on VW_MIS_ST_ARTICAL - VW_MIS_STORE_WISE_VAR_ARTICLE took 1h+ on the Small warehouse
# (its final GROUP BY over ~91 Cr store x article x day rows spilled 440 GB) and never finished
SRC_VIEW = "V2RETAIL.SILVER.VW_MIS_ST_ARTICAL"
JOB = "st_art_explorer_build"
WAKE_KEY = "st_art_explorer"

# ── the levels: key -> (label, value column, label column or None) ──────────────────────────────────────
LEVELS = collections.OrderedDict([
    ("ZONE", ("Zone", "ZONE", None)),
    ("REG", ("Region", "REG", None)),
    ("STATE", ("State", "STATE", None)),
    ("RDC", ("RDC", "RDC_CD", "RDC_NM")),
    ("ST", ("Store", "ST_CD", "ST_NM")),
    ("AREA", ("Area", "AREA", None)),
    ("ZONE_RETAIL", ("Zone (retail)", "ZONE_RETAIL", None)),
    ("OLD_NEW", ("Old / new store", "OLD_NEW", None)),
    ("ST_STAT", ("Store status", "ST_STAT", None)),
    ("ST_TYP", ("Store type", "ST_TYP", None)),
    ("ST_PART", ("Store part", "ST_PART", None)),
    ("SEG", ("Segment", "SEG", None)),
    ("DIV", ("Division", "DIV", None)),
    ("SUB_DIV", ("Sub-division", "SUB_DIV", None)),
    ("MAJ_CAT", ("Maj-cat", "MAJ_CAT", None)),
    ("MC", ("MC", "MC_CODE", "MC_DESC")),
    ("GEN_ART", ("Generic article", "GEN_ART_NUMBER", "GEN_ART_DESC")),
    ("ART", ("Article", "ARTICLE_NUMBER", None)),
    ("VENDOR", ("Vendor (merge)", "MERGE_VENDOR_CODE", "MERGE_VENDOR_NAME")),
    ("MRP", ("MRP", "MRP", None)),
    ("FAB1", ("Fabric (MVGR 1)", "M_FAB_MAIN_MVGR_1", None)),
    ("FAB2", ("Fabric (MVGR 2)", "M_FAB_MAIN_MVGR_2", None)),
    # 13-Nov-2026 (user: "colour is showing the new colour, size column not showing - I want all columns"): DFS's
    # NEW_COLOR_DESC / NEW_SIZE_DESC are the MAPPED colour / size; the article's own SAP colour / size (product master
    # COLOR / SIZE1 - differ on ~83% / ~11% of articles) stand next to them as their own levels
    ("COLOR", ("New colour description", "NEW_COLOR_DESC", None)),
    ("SAP_CLR", ("Colour description (SAP)", "SAP_COLOR", None)),
    ("SIZE", ("New size description", "NEW_SIZE_DESC", None)),
    ("SAP_SIZE", ("Size (SAP)", "SAP_SIZE", None)),
    ("FIT", ("Fit", "M_FIT", None)),
    ("PATTERN", ("Pattern", "M_PATTERN", None)),
    ("WEAVE1", ("Weave 1", "M_WEAVE_1", None)),
    ("WEAVE2", ("Weave 2", "M_WEAVE_2", None)),
    ("WEAVE3", ("Weave 3", "M_WEAVE_3", None)),
    ("REG_SEG", ("Range segment", "REG_SEG", None)),
    ("SSN", ("Season", "SSN", None)),
    # the variant article report's article master (levels show only when the table has the column)
    ("ART_STATUS", ("Article status", "ART_STATUS", None)),
    ("ART_TYPE", ("Article type", "ART_TYPE", None)),
    ("NATURE", ("Nature of article", "NATURE_OF_ARTICLE", None)),
    ("MACRO_MVGR", ("Macro MVGR", "MACRO_MVGR", None)),
    ("MAIN_MVGR", ("Main MVGR", "MAIN_MVGR", None)),
    ("SUB_CAT", ("Sub-category description", "SUB_CATEGORY_DESCRIPTION", None)),
    ("AGE_GRP", ("Age group", "M_AGE_GROUP", None)),
    ("BUY_TYPE", ("Buying type", "M_BUYING_TYPE", None)),
    # 03-Dec-2026 (user: "art_type from allocation not showing"): the ARS run's article type of the store x generic x colour
    # (TBL / L / TBC / RL / MIX, side table ST_ART_X_ALC via VW_ST_ART_COMBINED) - not the product master's ART_TYPE above
    ("ALC_ART_TYPE", ("ART_TYPE_FINAL (ALC)", "XA_ART_TYPE", None)),   # 04-Dec-2026: XA_ART_TYPE = ARS ART_TYPE_FINAL
    # 12-Dec-2026 (user): DFS ST-MJ-GEN-CLR's "Article H/V" family - see _hv_join
    ("ART_HV", ("ARTICLE H/V", "ARTICLE_HV", None)),
    ("C_ART", ("C-ART", "C_ART_STATUS", None)),
    # 22-Dec-2026: TR_NOW__HV_STATUS of VW_MIS_ST_MJ_GEN_CLR (store x generic x colour vs its maj-cat) - see _hv_tr
    ("HV_TR", ("H/V status (TR, vs maj-cat)", "HV_STATUS_TR", None)),
])


# ── ARTICLE MASTER ATTRIBUTES (11-Nov-2026, user: "add missing attributes to the build"): the DFS saved MIS reports
# (BRONZE.MIS_REPORT_DEF) group by article attributes VW_MIS_ST_ARTICAL does not carry - weave 01 / 02, body style,
# M_FAB2, the article's own vendor, colour code, article description and ~80 more M_ attributes. The build joins them
# from the product master (one row per article) on ARTICLE_NUMBER; a column the view already has is never replaced.
PM_TABLE = "V2RETAIL.AKS_SILVER.SLV_PRODUCT_MASTER_SNAP"
# output column <- product master column (the rest: every M_ column of the master, under its own name)
PM_RENAME = {"ARTICLE_DESC": "ARTICLE_DESCRIPTION", "ART_TYPE": "ARTICLE_TYPE", "MACRO_MVGR": "M_MACRO_MVGR",
             "MAIN_MVGR": "M_MAIN_MVGR", "SAP_COLOR": "COLOR", "SAP_SIZE": "SIZE1", "PM_GEN_ART_DESC": "GEN_ARTICLE_DESC"}
PM_PLAIN = ["ART_STATUS", "NATURE_OF_ARTICLE", "VENDOR_DESIGN", "VENDOR_CODE", "VENDOR_NAME", "VENDOR_CITY",
            "MERGE_VENDOR_CITY", "NEW_COLOR_CODE", "COLOR_CODE", "SUB_CATEGORY_CODE", "SUB_CATEGORY_DESCRIPTION",
            "SIZE_DIMENSION", "PAK_SZ", "REF_ART",
            # 13-Nov-2026: the rest of the master that ST-ARTICLE did not carry (MC / SEG / DIV / SUB-DIV / range segment
            # are already there and equal; ATT_TYP is empty)
            "COLOR_MAP_DATE", "SIZE_MAP_DATE", "ARTICLE_CREATION_DATE", "ARTICLE_COST", "F_GRC_DATE", "L_GRC_DATE"]
# the M_ attributes of the master on 11-Nov-2026 (a level shows only once the built table has its column)
PM_M_ATTRS = """M_ACC_COL M_ADD_ACC M_ADD_ACC1 M_BLT_MAIN_STYLE M_BLT_SIZE M_BTM_FOLD M_BTN_MAIN_MVGR M_COLLAR M_COLLAR_SIZE
    M_COUNT M_DC_EDGE_LOOP M_DC_SUB_STYLE M_EMB_TYPE M_EMBROIDERY M_FAB M_FAB_WEIGHT M_FAB2 M_FO_BTN_STYLE M_GSM M_LENGTH
    M_LYCRA M_MAIN_STYLE M_NECK_BAND M_NECK_BAND_STYLE M_OUNZ M_PATCH_TYPE M_PATCHES M_PD M_PLACEMENT M_PLACKET M_POCKET
    M_PRINT_PLACEMENT M_PRINT_STYLE M_PRINT_TYPE M_SET M_SHADE M_SLEEVES_MAIN_STYLE M_SUB_STYLE_BLT M_SUB_STYLE_BTN_CLR
    M_WASH M_WASH_COLOR M_YARN M_ZIP M_ZIP_COL M_FAB_DIV M_YARN_02 M_COMPOSITION M_CONSTRUCTION M_FINISH M_WEAVE_01
    M_WEAVE_02 M_NECK_TYPE M_NECK_STYLE M_COLLAR_TYPE M_BLT_TYPE M_BLT_STYLE M_BODY_STYLE M_DC_STYLE M_ZIP_TYPE M_BTN_TYPE
    M_PATCH_STYLE M_PATCHE_TYPE M_EMBROIDERY_STYLE M_FAB_VDR M_IMP_ATBT M_WIDTH M_COLLAR_STYLE M_NO_OF_POCKET
    M_SLEEVE_FOLD M_HTRF_STYLE M_BTN_CLR M_DC_SHAPE M_HTRF_TYPE M_EMB_PLACEMENT M_EXTRA_POCKET M_AGE_GROUP M_BUYING_TYPE""".split()
_PM_LABELS = {"M_WEAVE_01": "Weave 01", "M_WEAVE_02": "Weave 02", "M_FAB2": "Fabric 2", "M_FAB": "Fabric",
              "M_YARN_02": "Yarn 02", "M_ADD_ACC1": "Add acc 1", "M_GSM": "GSM", "M_PD": "PD", "M_DC_EDGE_LOOP": "DC edge loop",
              "M_DC_SUB_STYLE": "DC sub style", "M_DC_STYLE": "DC style", "M_DC_SHAPE": "DC shape", "M_FAB_VDR": "Fabric vendor",
              "M_HTRF_STYLE": "HTRF style", "M_HTRF_TYPE": "HTRF type", "M_IMP_ATBT": "Imp attribute", "M_FO_BTN_STYLE": "FO button style"}
PM_LEVELS = [("ART_DESC", ("Article description", "ARTICLE_DESC", None)),
             ("VND", ("Vendor (own)", "VENDOR_CODE", "VENDOR_NAME")),
             ("VND_DESIGN", ("Vendor design", "VENDOR_DESIGN", None)),
             ("CLR_CODE", ("New colour code", "NEW_COLOR_CODE", None)),
             ("CLR_CODE_SAP", ("Colour code (SAP)", "COLOR_CODE", None)),
             ("VND_CITY", ("Vendor city", "VENDOR_CITY", None)),
             ("MVND_CITY", ("Vendor city (merge)", "MERGE_VENDOR_CITY", None)),
             ("SUB_CAT_CODE", ("Sub-category code", "SUB_CATEGORY_CODE", None)),
             ("CLR_MAP_DT", ("Colour mapped on", "COLOR_MAP_DATE", None)),
             ("SZ_MAP_DT", ("Size mapped on", "SIZE_MAP_DATE", None)),
             ("PM_GA_DESC", ("Generic article name (master)", "PM_GEN_ART_DESC", None)),
             ("ART_CR_DT", ("Article created on", "ARTICLE_CREATION_DATE", None)),
             ("ART_COST", ("Article cost", "ARTICLE_COST", None)),
             ("F_GRC_DT", ("First GRC date (article)", "F_GRC_DATE", None)),
             ("L_GRC_DT", ("Last GRC date (article)", "L_GRC_DATE", None)),
             ("SIZE_DIM", ("Size dimension", "SIZE_DIMENSION", None)),
             ("PAK_SZ", ("Pack size", "PAK_SZ", None)),
             ("REF_ART", ("Reference article", "REF_ART", None))]
for _c in PM_M_ATTRS:
    if not any(v[1] == _c for v in LEVELS.values()):
        PM_LEVELS.append((_c, (_PM_LABELS.get(_c) or _c[2:].replace("_", " ").capitalize(), _c, None)))
for _k, _v in PM_LEVELS:
    LEVELS.setdefault(_k, _v)


def _pm_join(vcols, taken):
    """(select list, join) adding the master's attributes the view lacks - [] / "" when none is missing."""
    want = [(o, PM_RENAME[o]) for o in PM_RENAME] + [(c, c) for c in PM_PLAIN + PM_M_ATTRS]
    want = [(o, src) for o, src in want if o not in vcols and o not in taken]
    if not want:
        return "", ""
    sel = ", ".join(f"pm.{o}" for o, _src in want)
    inner = ", ".join(f"{src} AS {o}" for o, src in want)
    join = (f" LEFT JOIN (SELECT TRIM(TO_VARCHAR(ARTICLE_NUMBER)) AS PM_ART, {inner} FROM {PM_TABLE}"
            f" QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(TO_VARCHAR(ARTICLE_NUMBER)) ORDER BY 1) = 1) pm"
            f" ON pm.PM_ART = TRIM(TO_VARCHAR(q.ARTICLE_NUMBER))")
    return sel, join


# ── ARTICLE H/V + C-ART (12-Dec-2026, user: "VW_MIS_ST_MJ_GEN_CLR column article H/V - I want it in ST-ARTICLE, column
# name ARTICLE H/V, C-ART"): DFS's "Article H/V" family of the ST-MJ-GEN-CLR report (E_NOW__ARTICLE_HV, E_NOW__C_ART_STATUS).
#   ARTICLE_HV    per store x generic article: DFS's own sub-query (alias ahv) taken from the view's DDL at build time and
#                 dated to the build's day like the rest (D / VV / V / N / H / HH / G, NA) - never re-written here, so a DFS
#                 change to the rule carries over by itself; NA where DFS has no row (as DFS's COALESCE)
#   C_ART_STATUS  per store x variant article: SAP ZDISC_ARTL DISPER, latest row per store x article (as DFS)
HV_VIEW = "V2RETAIL.SILVER.VW_MIS_ST_MJ_GEN_CLR"
CART_SQL = ("SELECT UPPER(TRIM(WERKS)) AS CA_ST, TRY_TO_NUMBER(LTRIM(TRIM(MATNR), '0')) AS CA_ART,"
            " NULLIF(TRIM(DISPER), '') AS C_ART_STATUS FROM V2RETAIL.BRONZE.ZDISC_ARTL"
            " WHERE TRY_TO_NUMBER(LTRIM(TRIM(MATNR), '0')) IS NOT NULL"
            " QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(WERKS)), TRY_TO_NUMBER(LTRIM(TRIM(MATNR), '0'))"
            " ORDER BY UDATE DESC NULLS LAST, ERDAT DESC NULLS LAST, TRY_TO_NUMBER(VERSION) DESC NULLS LAST) = 1")


def _sub_query(sql: str, alias: str) -> str | None:
    """The text inside the parentheses that close right before `) <alias> ON` (quotes / -- comments skipped), else None."""
    stack, i, n = [], 0, len(sql)
    pat = re.compile(r"\)\s+" + alias + r"\s+ON\b", re.I)
    while i < n:
        ch = sql[i]
        if ch == "'":
            i += 1
            while i < n and not (sql[i] == "'" and sql[i + 1:i + 2] != "'"):
                i += 2 if sql[i] == "'" else 1
        elif ch == "-" and sql[i + 1:i + 2] == "-":
            i = sql.find("\n", i)
            i = n if i < 0 else i
        elif ch == "(":
            stack.append(i)
        elif ch == ")" and stack:
            start = stack.pop()
            if pat.match(sql, i):
                return sql[start + 1:i]
        i += 1
    return None


def _hv_join(cur, as_of: str, vcols) -> tuple[str, str]:
    """(select list, joins) adding ARTICLE_HV and C_ART_STATUS - each left out (logged) when it cannot be read."""
    sel, join = [], ""
    if "ARTICLE_HV" not in vcols:
        try:
            cur.execute(f"SELECT GET_DDL('VIEW', '{HV_VIEW}')")
            ahv = _sub_query(cur.fetchone()[0], "ahv")
            if not ahv or not re.search(r"\bEND\s+HV\s+FROM\b", ahv, re.I) or "GEN_ART_NUMBER" not in ahv.upper():
                raise RuntimeError("its ahv sub-query (ST_CD, GEN_ART_NUMBER, HV) is not there any more")
            if ANCHOR not in ahv:
                raise RuntimeError("its ahv sub-query no longer dates itself on the previous month-end")
            ahv = ahv.replace(ANCHOR, f"'{as_of}'::DATE")
            if re.search(r"CURRENT_TIMESTAMP|CURRENT_DATE|SYSDATE", ahv, re.I):
                raise RuntimeError("its ahv sub-query has a date expression this build does not know")
            sel.append("COALESCE(hv.HV, 'NA') AS ARTICLE_HV")
            join += (f" LEFT JOIN ({ahv}) hv ON hv.ST_CD = UPPER(TRIM(TO_VARCHAR(q.ST_CD)))"
                     f" AND hv.GEN_ART_NUMBER = TRY_TO_NUMBER(TO_VARCHAR(q.GEN_ART_NUMBER))")
        except Exception as e:  # noqa: BLE001 - the build goes on without the column
            log.warning("ST-ARTICLE explorer: ARTICLE H/V left out - %s: %s", HV_VIEW, e)
    if "C_ART_STATUS" not in vcols:
        sel.append("ca.C_ART_STATUS")
        join += (f" LEFT JOIN ({CART_SQL}) ca ON ca.CA_ST = UPPER(TRIM(TO_VARCHAR(q.ST_CD)))"
                 f" AND ca.CA_ART = TRY_TO_NUMBER(TO_VARCHAR(q.ARTICLE_NUMBER))")
    return ", ".join(sel), join


def _safe(c):
    """A column name the explorer can use as a column id: "V_PV__CM+1-DEL-PEND-PO-QTY" -> "V_PV__CM1_DEL_PEND_PO_QTY"."""
    return re.sub(r"[^A-Z0-9_]+", "_", c.upper().replace("+", "")).strip("_")
PRESETS = {"store": ["ZONE", "ST", "MAJ_CAT", "GEN_ART", "ART"],
           "product": ["DIV", "MAJ_CAT", "GEN_ART", "ART", "ZONE", "ST"]}
DEFAULT_COLS = ["S_TD__SALE_V", "S_MTD__SALE_V", "S_MTD__SALE_Q", "S_MTD__GM_V", "X_MTD__GM_PCT", "S_YTD__SALE_V",
                "K_TOTAL_STORE_STOCK__STOCK_V", "K_TOTAL_STORE_STOCK__STOCK_Q", "K_0001__STOCK_V", "K_0001__STOCK_Q",
                "X__COVER"]

_read, _connect = make_reader("mis-st-art-explorer")
_META_CACHE = {"at": 0.0, "val": None}


def _ensure_meta(cur):
    cur.execute(f"CREATE TABLE IF NOT EXISTS {T_META} (BUILD_ID NUMBER AUTOINCREMENT, AS_OF DATE, STATUS VARCHAR,"
                f" REQUESTED_BY VARCHAR, STARTED_AT TIMESTAMP_NTZ, FINISHED_AT TIMESTAMP_NTZ, ROWS_N NUMBER,"
                f" SECONDS NUMBER, ERROR VARCHAR, HOST VARCHAR)")


def _meta(refresh=False):
    """The latest successful build, any build in progress, and the column catalogue of the built table."""
    if not refresh and _META_CACHE["val"] is not None and time.time() - _META_CACHE["at"] < 60:
        return _META_CACHE["val"]
    try:
        _n, rows = _read(f"SELECT BUILD_ID, AS_OF, STATUS, STARTED_AT, FINISHED_AT, ROWS_N, SECONDS, ERROR, REQUESTED_BY"
                         f" FROM {T_META} ORDER BY STARTED_AT DESC, BUILD_ID DESC LIMIT 20")
    except Exception as e:  # noqa: BLE001 - the table does not exist before the first build
        if "does not exist" in str(e) or "not authorized" in str(e):
            rows = []
        else:
            raise
    keys = ["build_id", "as_of", "status", "started_at", "finished_at", "rows", "seconds", "error", "requested_by"]
    hist = [dict(zip(keys, r)) for r in rows]
    for h in hist:
        for k in ("as_of", "started_at", "finished_at"):
            h[k] = h[k].isoformat() if h[k] is not None and hasattr(h[k], "isoformat") else h[k]
    ok = next((h for h in hist if h["status"] == "OK"), None)
    cat = _catalogue(TABLE) if ok else None
    if cat:
        _HV_BUILT["on"] = ref_tr.HV_COL in cat["cols"]   # 22-Dec-2026: worked out by the build (see _hv_tr_build)
        _add_combined(cat, ok)
        if _HV_BUILT["on"] or ref_tr.hv_ok(ref_tr.ST_MJ_GEN_CLR_TR, _read):
            ref_tr.add_hv_column(cat, ref_tr.ST_MJ_GEN_CLR_TR)
    val = {"ready": ok, "latest": hist[0] if hist else None, "history": hist[:10], "cat": cat}
    _META_CACHE.update(at=time.time(), val=val)
    return val


# ══ the build ═════════════════════════════════════════════════════════════════════════════════════════
def build(as_of: str | None = None, requested_by: str = "schedule") -> dict:
    """Materialise ST_ART_EXP for `as_of` (default: the newest fully loaded day). Blocking - several minutes."""
    t0 = time.time()
    conn = _connect(compute=True)
    bid = None
    try:
        cur = conn.cursor()
        _ensure_meta(cur)
        if not as_of:
            cur.execute(LOAD_STATE_SQL)
            ready = cur.fetchone()[0]
            if not ready:
                raise RuntimeError("BRONZE.MIS_LOAD_RUN shows no finished all-store sale and stock load in 30 days")
            as_of = ready.isoformat()
        cur.execute(f"INSERT INTO {T_META} (AS_OF, STATUS, REQUESTED_BY, STARTED_AT, HOST) "
                    f"SELECT %s, 'BUILDING', %s, {NOW_IST}, %s", (as_of, requested_by, HOST))
        cur.execute(f"SELECT MAX(BUILD_ID) FROM {T_META} WHERE STATUS = 'BUILDING' AND HOST = %s", (HOST,))
        bid = cur.fetchone()[0]
        cur.execute(f"SELECT GET_DDL('VIEW', '{SRC_VIEW}')")
        body = dated_sql(cur.fetchone()[0], as_of, SRC_VIEW)
        cur.execute(f"DESC VIEW {SRC_VIEW}")
        vcols = [r[0].upper() for r in cur.fetchall()]
        add = [c for c in STORE_ATTRS if c not in vcols]
        sm_sel = ", ".join(f"sm.{c}" for c in add)
        # plan / Disp vs Sale / day-trend / allocation families (NULL at article level) are left out - see SRC_VIEW
        drop = [c for c in vcols if c[:2] in ("L_", "D_", "W_", "U_", "A_") and "__" in c]
        excl = f" EXCLUDE ({', '.join(chr(34) + c + chr(34) for c in drop)})" if drop else ""
        # column names with spaces / + / - (the V_PV__ receipts and orders) get plain names the explorer can use
        ren = [(c, _safe(c)) for c in vcols if c not in drop and _safe(c) != c]
        if ren:
            excl += f" RENAME ({', '.join(chr(34) + a + chr(34) + ' AS ' + b for a, b in ren)})"
        # STORE x MAJ-CAT CONTEXT (6-Nov-2026): the day-trend (W_), Plan Store Live (L_) and Disp vs Sale (D_) values
        # V2Pulse builds for the ST-MJ Explorer, on every article row of that store x maj-cat as J_<column>, with
        # J_NPAIR = how many article rows the pair has (the catalogue counts each pair once in a total - see _catalogue)
        jsel, jjoin = "", ""
        try:
            cur.execute(f"DESC TABLE {STMJ_TABLE}")
            jcols = [r[0].upper() for r in cur.fetchall() if r[0][:2].upper() in ("W_", "L_", "D_", "H_", "Z_") and "__" in r[0]
                     and re.match(r"^[A-Z0-9_]+$", r[0].upper())]
            if jcols:
                jsel = (", " + ", ".join(f"j.J_{c}" for c in jcols)
                        + ", COUNT(*) OVER (PARTITION BY q.ST_CD, q.MAJ_CAT) AS J_NPAIR")
                jjoin = (f" LEFT JOIN (SELECT TRIM(ST_CD) AS J_ST, TRIM(MAJ_CAT) AS J_MJ, "
                         # 19-Nov-2026: H_ = DFS's MTD achievement %, one figure per pair (split pairs repeat it) - MAX, not SUM; Z_ = the
                         # floor family + its floor / pair keys (Z__FID, Z__PID), the same on every row of a pair - MAX too
                         + ", ".join(f"{'MAX' if c.startswith(('H_', 'Z_')) else 'SUM'}({c}) AS J_{c}" for c in jcols)
                         + f" FROM {STMJ_TABLE} GROUP BY 1, 2) j ON j.J_ST = TRIM(q.ST_CD) AND j.J_MJ = TRIM(q.MAJ_CAT)")
        except Exception as e:  # noqa: BLE001 - no ST-MJ table: the article table without the context
            log.warning("ST-ARTICLE explorer: store x maj-cat context left out (%s)", e)
        pm_sel, pm_join = _pm_join(set(vcols), set(add))
        hv_sel, hv_join = _hv_join(cur, as_of, set(vcols))   # 12-Dec-2026: ARTICLE H/V + C-ART (DFS ST-MJ-GEN-CLR)
        tr_sel, tr_join = _hv_tr_build(set(vcols), bool(pm_join))   # 22-Dec-2026: TR H/V-STATUS (after pm: its colour)
        pm_join += hv_join + tr_join
        pm_sel = ", ".join(x for x in (pm_sel, hv_sel, tr_sel) if x)
        cur.execute(f"CREATE OR REPLACE TABLE {T_DATA}_NEW AS SELECT {sm_sel + ', ' if add else ''}q.*{excl},"
                    f" '{as_of}'::DATE AS AS_OF_DT{jsel}{', ' + pm_sel if pm_sel else ''}"
                    f" FROM ({body}) q"
                    f" LEFT JOIN (SELECT TRIM(ST_CD) AS SM_ST, {', '.join(add) or 'NULL AS X'} FROM {STORE_MASTER}"
                    f" QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY UPDATED_AT DESC NULLS LAST) = 1) sm"
                    f" ON sm.SM_ST = TRIM(q.ST_CD){jjoin}{pm_join}"
                    # sorted, so a store / maj-cat slicer reads only its own micro-partitions
                    f" ORDER BY q.MAJ_CAT, q.ST_CD, q.GEN_ART_NUMBER")
        cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT ST_CD), COUNT(DISTINCT ST_CD, ARTICLE_NUMBER) FROM {T_DATA}_NEW")
        n, n_st, n_pairs = cur.fetchone()
        # the Detail view reads rows as they are (unique_grain) - only a table with ONE row per store x article may go live
        if n != n_pairs:
            cur.execute(f"DROP TABLE IF EXISTS {T_DATA}_NEW")
            raise RuntimeError(f"{SRC_VIEW} gave {n:,} rows for {n_pairs:,} store x article pairs - more than one row per"
                               f" pair, so the Detail view would double count. Kept the previous table.")
        # GUARD (as ST-MJ): a build with less than half the rows or stores of the table in use is not swapped in
        cur.execute(f"SHOW TABLES LIKE '{TABLE}' IN SCHEMA {SCH}")
        if cur.fetchone():
            cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT ST_CD) FROM {T_DATA}")
            p_n, p_st = cur.fetchone()
            if p_n and (n < 0.5 * p_n or n_st < 0.5 * p_st):
                cur.execute(f"DROP TABLE IF EXISTS {T_DATA}_NEW")
                raise RuntimeError(f"the ST-ARTICLE view gave {n:,} rows / {n_st} stores against {p_n:,} / {p_st} in the"
                                   f" table now - it looks filtered (DFS republishing the report?). Kept the previous"
                                   f" table; the next build tries again.")
            cur.execute(f"ALTER TABLE {T_DATA} SWAP WITH {T_DATA}_NEW")
            cur.execute(f"DROP TABLE {T_DATA}_NEW")
        else:
            cur.execute(f"ALTER TABLE {T_DATA}_NEW RENAME TO {T_DATA}")
        # 13-Nov-2026: VW_ST_ART_COMBINED freezes ST_ART_EXP's column list - a build that adds columns re-creates it at
        # once (the page's self-repair and the hourly task do too; this closes the gap between them)
        # 03-Dec-2026: SP_REFRESH_ST_ART_X_ALC re-builds the ARS allocation side tables for the new day (ST_ART_X_ALC /
        # ST_ART_X_ALC_ROWS - their row counts follow ST_ART_EXP) and re-creates the view itself
        try:
            cur.execute(f"CALL {SCH}.SP_REFRESH_ST_ART_X_ALC()")
        except Exception as e:  # noqa: BLE001
            log.warning("ST-ARTICLE explorer: ALC side tables not refreshed (%s)", e)
            try:
                cur.execute(f"CALL {SCH}.SP_RECREATE_VW_ST_ART_COMBINED()")
            except Exception as e2:  # noqa: BLE001 - the page falls back to the table
                log.warning("ST-ARTICLE explorer: combined view not re-created (%s)", e2)
        secs = int(time.time() - t0)
        cur.execute(f"UPDATE {T_META} SET STATUS = 'OK', FINISHED_AT = {NOW_IST}, ROWS_N = %s, SECONDS = %s"
                    f" WHERE BUILD_ID = %s", (n, secs, bid))
        _META_CACHE["val"] = None
        return {"as_of": as_of, "rows": n, "seconds": secs}
    except Exception as e:
        log.exception("ST-ARTICLE explorer build failed")
        if bid is not None:
            try:
                conn.cursor().execute(f"UPDATE {T_META} SET STATUS = 'FAILED', FINISHED_AT = {NOW_IST}, SECONDS = %s,"
                                      f" ERROR = %s WHERE BUILD_ID = %s", (int(time.time() - t0), str(e)[:4000], bid))
            except Exception:  # noqa: BLE001
                pass
        raise
    finally:
        conn.close()


_thread = {"t": None}
GATE_OBJECTS = (T_META, "V2RETAIL.BRONZE.MIS_LOAD_RUN", SRC_VIEW, STMJ_TABLE)
IDLE_OUTCOMES = {"up_to_date", "outside_hours", "no_load_found", "waiting_for_load"}


def tick() -> dict:
    """Worker job (every 10 min): asks without a warehouse whether anything changed, then _tick_full (as ST-MJ)."""
    from ..data import wake_gate
    t = _thread["t"]
    if t is not None and t.is_alive():
        return {"building": True}
    in_hours = 5 <= datetime.now(IST).hour < 15
    skip, toks = wake_gate.check(WAKE_KEY, GATE_OBJECTS, in_hours)
    if skip:
        return {"no_change": True}
    out = _tick_full()
    if IDLE_OUTCOMES & set(out):
        wake_gate.idle(WAKE_KEY, toks, in_hours)
    else:
        wake_gate.busy(WAKE_KEY)
    return out


def _tick_full() -> dict:
    t = _thread["t"]
    if t is not None and t.is_alive():
        return {"building": True}
    hour = datetime.now(IST).hour
    conn = _connect(compute=False)
    try:
        cur = conn.cursor()
        _ensure_meta(cur)
        cur.execute(f"SELECT STATUS, AS_OF, STARTED_AT, REQUESTED_BY, BUILD_ID FROM {T_META} ORDER BY STARTED_AT DESC, BUILD_ID DESC LIMIT 1")
        last = cur.fetchone()
        requested = last is not None and last[0] == "REQUESTED"
        if last is not None and last[0] == "BUILDING":
            cur.execute(f"SELECT DATEDIFF(minute, STARTED_AT, {NOW_IST}) FROM {T_META} WHERE BUILD_ID = %s", (last[4],))
            if cur.fetchone()[0] < 180:
                return {"building_elsewhere": True}
            cur.execute(f"UPDATE {T_META} SET STATUS = 'FAILED', ERROR = 'stopped answering (worker restarted?)'"
                        f" WHERE BUILD_ID = %s", (last[4],))
        cur.execute(f"SELECT AS_OF, STARTED_AT FROM {T_META} WHERE STATUS = 'OK' ORDER BY STARTED_AT DESC, BUILD_ID DESC LIMIT 1")
        ok = cur.fetchone()
        if not requested and ok is not None and not (5 <= hour < 15):
            return {"outside_hours": True}
        if not requested and last is not None and last[0] == "FAILED":
            cur.execute(f"SELECT DATEDIFF(minute, STARTED_AT, {NOW_IST}) FROM {T_META} WHERE BUILD_ID = %s", (last[4],))
            if cur.fetchone()[0] < 60:
                return {"failed_recently": True}
        cur.execute(LOAD_STATE_SQL)
        ready, finish_ist, running = cur.fetchone()
        if running and not requested:
            return {"waiting_for_load": True}
        if ready is None:
            return {"no_load_found": True}
        cur.execute("SELECT CONVERT_TIMEZONE('Asia/Kolkata', MAX(LAST_ALTERED))::TIMESTAMP_NTZ FROM V2RETAIL.INFORMATION_SCHEMA.TABLES"
                    " WHERE (TABLE_SCHEMA, TABLE_NAME) IN (('SILVER', %s), ('PULSE', %s))",
                    (SRC_VIEW.split(".")[-1], STMJ_TABLE.split(".")[-1]))
        src_changed = cur.fetchone()[0]
        need = (requested or ok is None or ready > ok[0] or (finish_ist is not None and finish_ist > ok[1])
                or (src_changed is not None and src_changed > ok[1]))
        if need:
            _hold = rebuild_guard(requested, ok, ready, finish_ist, src_changed)
            if _hold:
                return _hold
        # 25-Nov-2026: ST-ARTICLE joins the ST-MJ table, so build after ST-MJ has the same day and has been quiet
        # for 10 min - every ST-MJ rebuild used to start another 15-50 min ST-ARTICLE build. Not after 07:00.
        if need and not requested and ok is not None and datetime.now(IST).hour < 7:
            cur.execute(f"SELECT STATUS, AS_OF, DATEDIFF(minute, COALESCE(FINISHED_AT, STARTED_AT), {NOW_IST})"
                        f" FROM {STMJ_META} ORDER BY STARTED_AT DESC, BUILD_ID DESC LIMIT 1")
            sm = cur.fetchone()
            if sm is not None and (sm[0] in ("BUILDING", "REQUESTED") or (sm[0] == "OK" and sm[1] is not None
                                   and sm[1] < ready) or (sm[2] is not None and sm[2] < 10)):
                return {"waiting_for_stmj": True}
        # 17-Nov-2026 (user: "already decided the schedule time - why is a rebuild going on?" - reports are rebuilt before
        # 07:30 IST): from 07:30 only a NEW day's data or a manual Rebuild starts a build; a DFS view republish, a reload
        # or an ST-MJ rebuild later in the day waits for the next morning's build
        _now = datetime.now(IST)
        if need and not requested and ok is not None and (_now.hour, _now.minute) >= (7, 30) and not ready > ok[0]:
            return {"up_to_date": ok[0].isoformat(), "after_0730": True}
        if not need:
            return {"up_to_date": ok[0].isoformat()}
        who = last[3] if requested else "schedule"
        if requested:
            cur.execute(f"DELETE FROM {T_META} WHERE BUILD_ID = %s", (last[4],))
    finally:
        conn.close()
    as_of = ready.isoformat()
    th = threading.Thread(target=_bg_build, args=(as_of, who), name="st-art-explorer-build", daemon=True)
    _thread["t"] = th
    th.start()
    return {"started": as_of, "by": who}


def _bg_build(as_of, who):
    try:
        print("ST-ARTICLE explorer built: %s" % build(as_of, who), flush=True)
    except Exception as e:  # noqa: BLE001
        print("ST-ARTICLE explorer build FAILED: %s" % e, flush=True)


def _rebuild(ctx):
    """Ask the worker to rebuild now (it picks the request up within a minute)."""
    conn = _connect(compute=False)
    try:
        cur = conn.cursor()
        _ensure_meta(cur)
        cur.execute(f"SELECT STATUS FROM {T_META} ORDER BY STARTED_AT DESC, BUILD_ID DESC LIMIT 1")
        r = cur.fetchone()
        if r and r[0] in ("BUILDING", "REQUESTED"):
            return {"queued": False, "status": r[0]}
        cur.execute(f"INSERT INTO {T_META} (STATUS, REQUESTED_BY, STARTED_AT, HOST) SELECT 'REQUESTED', %s, {NOW_IST}, %s",
                    (ctx.emp_code, HOST))
    finally:
        conn.close()
    with db.tx() as c:
        c.execute("select 1 from ops.job_request where job_code = %s and claimed_at is null", (JOB,))
        if not c.fetchone():
            c.execute("insert into ops.job_request (job_code, requested_by) values (%s, %s)", (JOB, ctx.user_id))
    _META_CACHE["val"] = None
    return {"queued": True}


# ══ COMBINED VIEW (12-Nov-2026, user: "join the built tables - any mix of columns in a preset") ══════════════
# PULSE.VW_ST_ART_COMBINED = ST_ART_EXP + PULSE.ST_ART_X_INV (store x maj-cat inventory by source, from the ST-MJ
# Vertical copy) + PULSE.ST_ART_X_PO (article PO / GRC totals, from PULSE.PO_VAR_EXP), refreshed by Snowflake task
# PULSE.TASK_REFRESH_ST_ART_X. The side tables are sorted on the join keys with RELY primary keys, so a query that does not
# use their columns skips the joins (same speed as the table). Totals count each store x maj-cat (inventory) / each article
# (PO) once: one pair / article -> its value, a larger group -> SUM(value / rows of that pair / article).
V_COMB = f"{SCH}.VW_ST_ART_COMBINED"
_SRC = {"name": T_DATA}
X_INV = [("XI_SAP_CL_Q", "SAP CL-Q", "q"), ("XI_SAP_CL_V", "SAP CL-V", "v"), ("XI_SAP_IN_Q", "SAP IN-Q", "q"), ("XI_SAP_OUT_Q", "SAP OUT-Q", "q"),
         ("XI_SAP_NEG_Q", "SAP NEG-Q", "q"), ("XI_WM_CL_Q", "WM CL-Q", "q"), ("XI_HUB_CL_Q", "HUB CL-Q", "q"), ("XI_BCG_CL_Q", "BCG CL-Q", "q"),
         ("XI_PTL_CL_Q", "PTL CL-Q", "q")]
X_PLAN = [("XI_PL_SALE_Q", "PL SALE-Q", "q"), ("XI_PL_SALE_V", "PL SALE-V", "v"), ("XI_PL_DISP_Q", "PL DISP-Q", "q"), ("XI_PL_CL_Q", "PL CL-Q", "q"),
          ("XI_PL_SHORT_Q", "PL SHORT-Q", "q"), ("XI_PL_EXCESS_Q", "PL EXCESS-Q", "q")]
X_PO = [("XP_PEND_Q", "PEND-Q", "q"), ("XP_PEND_V", "PEND-V", "v"), ("XP_OVD_Q", "OVD-Q", "q"), ("XP_OVD_V", "OVD-V", "v"),
        ("XP_DM0_Q", "CM PEND-Q", "q"), ("XP_DM1_Q", "CM+1 PEND-Q", "q"), ("XP_DM2_Q", "CM+2 PEND-Q", "q"),
        ("XP_PO_MTD_Q", "MTD PO-Q", "q"), ("XP_PO_MTD_V", "MTD PO-V", "v"), ("XP_GRC_MTD_Q", "MTD GRC-Q", "q"), ("XP_GRC_MTD_V", "MTD GRC-V", "v"),
        ("XP_GRC_YTD_Q", "YTD GRC-Q", "q"), ("XP_GRC_YTD_V", "YTD GRC-V", "v")]


def _add_combined(cat, ok):
    """Add the combined view's families to the catalogue and read from the view - only when the view has them."""
    try:
        _n, rows = _read("SELECT COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE'"
                         " AND TABLE_NAME = 'VW_ST_ART_COMBINED'")
    except Exception:  # noqa: BLE001 - no view: the table alone, as before
        rows = []
    have = {r[0] for r in rows}
    if not ({c for c, _l, _f in X_INV + X_PO} <= have and "J_NPAIR" in have and "XP_NROWS" in have):
        _SRC["name"] = T_DATA
        return
    # SELF-REPAIR (13-Nov-2026): a Snowflake view freezes ST_ART_EXP's a.* column list - when a rebuild adds / drops
    # columns the view fails ("declared 447 column(s), but view query produces 542"). Re-create it (owner's procedure)
    # and, if it still fails, read the table alone so the page keeps working.
    def _probe():
        _read(f"SELECT * FROM {V_COMB} LIMIT 0")
    try:
        _probe()
    except Exception as e:  # noqa: BLE001
        print("ST-ARTICLE combined view failed (%s) - re-creating it" % str(e)[:160], flush=True)
        try:
            conn = _connect(compute=False)
            try:
                conn.cursor().execute(f"CALL {SCH}.SP_RECREATE_VW_ST_ART_COMBINED()")
            finally:
                conn.close()
            _probe()
        except Exception as e2:  # noqa: BLE001
            print("ST-ARTICLE combined view still failing (%s) - using the table" % str(e2)[:160], flush=True)
            _SRC["name"] = T_DATA
            return
    mj = lambda c: f"IFF(COUNT(DISTINCT ST_CD, MAJ_CAT) = 1, MAX({c}), SUM({c} / NULLIF(J_NPAIR, 0)))"   # noqa: E731
    art = lambda c: f"IFF(COUNT(DISTINCT ARTICLE_NUMBER) = 1, MAX({c}), SUM({c} / NULLIF(XP_NROWS, 0)))"   # noqa: E731
    groups = [("Inventory (MJ) · stock by source", [(c, lab + "-MJ", f, mj(c)) for c, lab, f in X_INV if c in have]),
              ("Inventory (MJ) · sale plan", [(c, lab + "-MJ", f, mj(c)) for c, lab, f in X_PLAN if c in have]
               + [("XI_PL_FR_PCT", "PL FR%-MJ", "p", f"{mj('XI_PL_CL_Q')} * 100 / NULLIF({mj('XI_PL_DISP_Q')}, 0)")]),
              ("PO / GRC (article total) · articles in stores", [(c, lab + "-ART", f, art(c)) for c, lab, f in X_PO if c in have])]
    for g, items in groups:
        cols = [{"id": i, "label": lab, "fmt": f, "sql": sq} for i, lab, f, sq in items]
        cat["groups"].append({"group": g, "cols": cols})
        for c in cols:
            cat["byId"][c["id"]] = c
    # PURCHASE PLAN (16-Nov-2026, user: "PO explorer columns not showing in ST-ART"): DFS's INT-PR / AUTO-PR / OTB per plan
    # key (maj-cat, or maj-cat x size ...), the PO Variant Explorer's own PULSE.PO_VAR_PLAN, per article in ST_ART_X_PLAN
    # (XL_PLX = key id x 1e12 + value, XL_PLK = key id x 1e12). A key's value repeats on all its articles, so a group
    # adds up its DISTINCT keys - the same total as the PO Variant Explorer.
    from .mis_po_var_explorer import MON3, PLAN_LEVELS, PLAN_MEAS, PLAN_TAG
    try:
        y, mo = int(str(ok["as_of"])[:4]), int(str(ok["as_of"])[5:7])
    except (TypeError, ValueError, KeyError):
        y, mo = datetime.now().year, datetime.now().month
    for n in range(12):   # month columns, ids U_<yyyymm>__<lvl>_<m> (the grid's M1 / M2 pick the month)
        mm, yy = (mo - 1 + n) % 12, y + (mo - 1 + n) // 12
        cols = []
        for lv, _lname in PLAN_LEVELS:
            for mz, lab in PLAN_MEAS:
                c = f"XL_PLX_{lv}_{n}__{mz}"
                if c in have and f"XL_PLK_{lv}" in have:
                    cols.append({"id": f"U_{yy}{mm + 1:02d}__{lv}_{mz}", "label": f"{lab} ({PLAN_TAG[lv]})", "fmt": "q",
                                 "sql": f"SUM(DISTINCT {c}) - SUM(DISTINCT IFF({c} IS NULL, NULL, XL_PLK_{lv}))"})
        if cols:
            cat["groups"].append({"group": f"Purchase plan · {MON3[mm].title()} {yy}", "cols": cols})
            for c in cols:
                cat["byId"][c["id"]] = c
    # DAY TREND per article (16-Nov-2026, user: "ST variant article family to be updated too"): DFS's Day Wise Trend KPIs
    # per store x article from the Day Trend Explorer's 31-day table (ST_ART_X_DT: per window the day-summed sale, margin,
    # stock, area and PSF numerators). Sums first, divide last, so any group is right: PSF = sale / area-days, STR =
    # stock value / cost of sale, averages = window totals / the window's days (TD 1, L7D 7, L30D 30, MTD the day of month).
    if "XD_TD__SALE_V" in have:
        for w, nd in (("TD", "1"), ("L7D", "7"), ("L30D", "30"), ("MTD", "NULLIF(MAX(XD_MTD_DAYS), 0)")):
            S = lambda m: f"SUM(XD_{w}__{m})"   # noqa: E731
            cogs = f"(NVL({S('SALE_V')}, 0) - NVL({S('GM_V')}, 0))"
            items = [("SALE_PSF", "SALE-PSF", "x", f"IFF({S('AREA')} > 0, NVL({S('HSALE_V')}, 0) / {S('AREA')}, NULL)"),
                     ("GP_PSF", "GP-PSF", "x", f"IFF({S('AREA')} > 0, NVL({S('HGM_V')}, 0) / {S('AREA')}, NULL)"),
                     ("STK_PSF", "STK-PSF", "x", f"IFF({S('AREA')} > 0, NVL({S('HSTK_V')}, 0) / {S('AREA')}, NULL)"),
                     ("STR", "STR", "x", f"IFF({cogs} <> 0, NVL({S('STK_V')}, 0) / NULLIF({cogs}, 0), NULL)"),
                     ("AVG_SALE_Q", "AVG-SALE-Q", "x", f"{S('SALE_Q')} / {nd}"),
                     ("AVG_SALE_V", "AVG-SALE-V", "v", f"{S('SALE_V')} / {nd}"),
                     ("AVG_GM_V", "AVG-GM-V", "v", f"{S('GM_V')} / {nd}"),
                     ("AVG_STK_Q", "AVG-STK-Q", "x", f"{S('STK_Q')} / {nd}"),
                     ("AVG_STK_V", "AVG-STK-V", "v", f"{S('STK_V')} / {nd}"),
                     ("AVG_AREA", "AVG-AREA", "x", f"{S('AREA')} / {nd}")]
            cols = [{"id": f"XD_K_{w}__{k}", "label": f"{w} {lab}", "fmt": f, "sql": q} for k, lab, f, q in items]
            cat["groups"].append({"group": f"Day Trend (article) · {w}", "cols": cols})
            for c in cols:
                cat["byId"][c["id"]] = c
    # ALC (03-Dec-2026, user: DFS added Q_ALC__OPT_MBQ / Q_ALC__ALLOC_Q_MACHINE to VW_MIS_ST_MJ_GEN_CLR, filled with NULL
    # there): the ARS run's own figures per store x generic x new colour (deploy/st_art_x_alc.sql) - the last ARS session of
    # the as-at day. A pair's value sits on each of its article rows divided by XA_NROWS (its rows), so any total counts the
    # pair once; ARS-only pairs (allocation to a store without that generic x colour yet) are extra rows of the view.
    # 03-Dec-2026 (user: "pick all columns"): every value column of the ST-GEN-CLR ALC report, same names; its AVG columns as
    # sum / count of the ARS rows (XA_<c>_S / _N), so any subtotal = the report's own average
    if "XA_ALLOC_Q_MACHINE" in have:
        from .mis_dc_rpt import ALC_AVG, ALC_SUM
        w = lambda c: f"SUM({c} / NULLIF(XA_NROWS, 0))"   # noqa: E731
        cols = ([{"id": f"Q_ALC__{c}", "label": c, "fmt": "x" if c == "PD_SALE" else "q", "sql": w(f"XA_{c}")}
                 for c in ALC_SUM if f"XA_{c}" in have]
                + [{"id": f"Q_ALC__{c}", "label": c, "fmt": "x", "sql": f"{w(f'XA_{c}_S')} / NULLIF({w(f'XA_{c}_N')}, 0)"}
                   for c in ALC_AVG if f"XA_{c}_S" in have])
        if "XA_ART_TYPE" in have:   # store x generic x colour pairs of each ARS article type (each pair once in a total)
            from .mis_dc_rpt import ALC_AT
            cols += [{"id": f"X__AT_{t}", "label": f"ART_TYPE_FINAL-{t}-COUNT", "fmt": "q",
                      "sql": f"SUM(IFF(XA_ART_TYPE = '{t}', 1, 0) / NULLIF(XA_NROWS, 0))"} for t in ALC_AT]
        cat["groups"].append({"group": "ALC", "cols": cols})
        for c in cols:
            cat["byId"][c["id"]] = c
    cat["cols"] = list(cat["cols"]) + [c for c in sorted(have) if c.startswith(("XI_", "XP_", "XL_", "XD_", "XA_")) and c not in cat["cols"]]
    _SRC["name"] = V_COMB


# H/V STATUS (TR) (22-Dec-2026): read live from the newest trend snapshots, nothing built. Joining ~1 crore store x generic x
# colour rows to 3.6 crore articles costs seconds, so the FROM only carries a marker (an SQL comment) and the join is put in
# just for the queries that name the column (grouped by it or filtered on it); every other query is as fast as before.
_HV_MARK = "/*HV_TR*/"
# 22-Dec-2026 (Nikhil: TR H/V-STATUS "still showing blank" on the company-wide preset; the live join over all stores ran
# minutes on the shared warehouse even read from the TR column family): the build works the status out once a day into
# ST_ART_EXP.HV_STATUS_TR, from the same newest T_ST_MJ_GEN_CLR_TR / T_ST_MJ_TR snapshots and the same rule, so the
# column and the row level read it like any other column, for any filter or none. The live join below is only for a table
# built before that (until the next build).
_HV_BUILT = {"on": False}


def _hv_tr_build(vcols, pm):
    """(select term, joins) adding HV_STATUS_TR to the build's rows q; nothing (logged) when the snapshots cannot be read.
    The colour comes from the product master join pm when the view has none (see _pm_join)."""
    if ref_tr.HV_COL in vcols:
        return "", ""
    if "NEW_COLOR_CODE" not in vcols and not pm:
        log.warning("ST-ARTICLE explorer: TR H/V status left out - no new colour code")
        return "", ""
    try:
        if not ref_tr.hv_ok(ref_tr.ST_MJ_GEN_CLR_TR, _read):
            raise RuntimeError("the T_ST_MJ_GEN_CLR_TR / T_ST_MJ_TR snapshots cannot be read")
        return ref_tr.hv_status(ref_tr.ST_MJ_GEN_CLR_TR, _read, "q",
                                {} if "NEW_COLOR_CODE" in vcols else {"NEW_COLOR_CODE": "pm.NEW_COLOR_CODE"},
                                ["ST_CD", "MAJ_CAT", "SEG"])
    except Exception as e:  # noqa: BLE001 - the build goes on without the column
        log.warning("ST-ARTICLE explorer: TR H/V status left out - %s", e)
        return "", ""


def _hv_tr(sql):
    if _HV_BUILT["on"] or _HV_MARK not in sql or ref_tr.HV_COL not in sql:
        return sql
    term, joins = ref_tr.hv_status(ref_tr.ST_MJ_GEN_CLR_TR, _read, "v", {}, ["ST_CD", "MAJ_CAT", "SEG"])
    return re.sub(r"(\S+) " + re.escape(_HV_MARK), lambda m: f"(SELECT v.*, {term} FROM {m.group(1)} v{joins})", sql)


def _hv_blank(sql):
    """The marker swapped for the source with an empty H/V column: no snapshot join."""
    return re.sub(r"(\S+) " + re.escape(_HV_MARK), lambda m: f"(SELECT v.*, NULL::VARCHAR AS {ref_tr.HV_COL} FROM {m.group(1)} v)", sql)


def _read_x(sql, params=None):
    # SAFEGUARD (22-Dec-2026, Nikhil: "add the safeguard"): the H/V status over the whole company (no slicer, filter or
    # drill value - those all come as bound values) joined 3.6 crore articles to both snapshots, read ~10 GB and held the
    # shared X-Small warehouse for minutes, queueing every other report and the live site. Without any filter the column
    # stays blank; with one (zone, store, division, maj-cat ...) it is worked out as before.
    if not _HV_BUILT["on"] and _HV_MARK in sql and ref_tr.HV_COL in sql and not params:
        log.info("ST-ARTICLE: H/V status left blank - no filter")
        return _read(_hv_blank(sql), params)
    return _read(_hv_tr(sql), params)


ENGINE = Explorer(
    key="start", prefix="/api/v1/mis/st-art-explorer", name="ST-ARTICLE Explorer", read=_read_x, connect=_connect, meta=_meta,
    source=lambda ready: f"{_SRC['name']} {_HV_MARK}", fix_sql=_hv_tr, detail_levels=[k for k in LEVELS if k != "HV_TR"], source_label=SRC_VIEW, levels=LEVELS, presets=PRESETS, cfg_table=T_CFG,
    default_cols=DEFAULT_COLS, tile_sql=TILE_SQL, grain=["ST_CD", "ARTICLE_NUMBER"],
    first_dims=[("ST_CD", "Store"), ("ST_NM", "Store name"), ("MAJ_CAT", "Maj-cat"), ("GEN_ART_NUMBER", "Generic article"),
                ("ARTICLE_DESC", "Article description"), ("ART_STATUS", "Article status"),
                ("GEN_ART_DESC", "Generic article description"), ("ARTICLE_NUMBER", "Article"), ("SAP_COLOR", "Colour description (SAP)"),
                ("NEW_COLOR_DESC", "New colour description"), ("SAP_SIZE", "Size (SAP)"), ("NEW_SIZE_DESC", "New size description"), ("MRP", "MRP"), ("MC_DESC", "MC description"),
                ("MERGE_VENDOR_NAME", "Vendor name (merge)")],
    search=["ST", "GEN_ART", "ART", "MAJ_CAT", "VENDOR", "SUB_DIV", "REG"], rank_sql="SUM(S_MTD__SALE_V)",
    sort_re=r"^S_\w+__SALE_V$", file_stem="ST_ARTICLE", rebuild=_rebuild,
    # DFS's rows are one per store x article (checked 6-Nov-2026: 3,39,76,709 rows = 3,39,76,709 pairs)
    unique_grain=True,
    # 23-Nov-2026 LINKED COLUMNS: a source for the store x maj-cat explorers (ST-MJ, Display / Sales Gap) - its columns
    # summed up to store x maj-cat in PULSE.XLINK_START_ST_MJ; one as-of day per build (AS_OF_DT)
    link_keys={"ST": "ST_CD", "MJ": "MAJ_CAT", "ART": "ARTICLE_NUMBER", "DATE": "AS_OF_DT"}, link_grain=["ST", "ART"],
    link_unique=True, link_gate=(T_META,),
    # 23-Nov-2026 PARENT LINKS (user: "presets on ST x MAJ x GENERIC x COLOUR"; "think like a retail planner: which values
    # repeat, which go bottom-up"): EVERY Display / Sales Gap column repeats as the store x maj-cat figure on the pair's rows
    # ("⤓ Display / Sales Gap · <family>", engine - budgets and plans are set at store x maj-cat, never split). Only the
    # space / quantity a generic / colour is compared with its own stock and sale goes bottom-up, split over the pair's
    # rows by share: the row's L-7D sale / the pair's, else L-4WK sale, else 0001 stock (each clipped at 0), else 1 / rows
    link_alloc={
        "src": "dispgap", "group": "Split by sale share",
        "share": ["S_LAST_7DAYS__SALE_V", "S_LAST_4WEEK__SALE_V", "K_0001__STOCK_Q"],
        "cols": [("AL__CUR_GND", "GND SHARE (BY SALE)", "V__CUR_GND"), ("AL__DISP_MBQ", None, "V__DISP_MBQ"),
                 ("AL__MDL_MBQ", None, "V__MDL_MBQ")],
        # inside one store x maj-cat: the group's own net gap vs its stock + SIT (NVL, as the gap report); above it the gap
        # report's own pair SHORT / EXCESS, each pair once (no netting across stores). FILL as the gap report.
        "derived": [("AL__SHORT_Q", "SHORT", "q",
                     "IFF({ONE}, GREATEST(SUM({AL__DISP_MBQ}) - SUM(NVL(K_0001__STOCK_Q, 0) + NVL(V_PV__STORE_HUB_SIT_QTY, 0)), 0), {PAIR:V__SHORT_Q})"),
                    ("AL__EXCESS_Q", "EXCESS", "q",
                     "IFF({ONE}, GREATEST(SUM(NVL(K_0001__STOCK_Q, 0) + NVL(V_PV__STORE_HUB_SIT_QTY, 0)) - SUM({AL__DISP_MBQ}), 0), {PAIR:V__EXCESS_Q})"),
                    ("AL__FILL", "FILL RATE %", "p", "100 * SUM(NVL(K_0001__STOCK_Q, 0) + NVL(V_PV__STORE_HUB_SIT_QTY, 0)) / NULLIF(SUM({AL__DISP_MBQ}), 0)")]})
router = ENGINE.router
