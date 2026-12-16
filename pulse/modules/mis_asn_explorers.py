"""ASN DETAILED REPORT - the SRM portal's Operations > ASN list as MIS Excel grids, one tab per status (16-Dec-2026, user: "create a
report detailed report tab wise 1: Pending Approval, 2: On Hold, 3: Rejected 4: Completed with grid excel formate with filter sorting",
then "i want to this type of report" with a screenshot of the T&A GRC PEND PO WISE grid). Page /mis/asn-report?rpt=<code>:

    asn-pending    PENDING APPROVAL   STATUS submitted      AGEING (DAYS) = days since submitted
    asn-hold       ON HOLD            STATUS on_hold        DAYS ON HOLD = days since held, HOLD REASON
    asn-rejected   REJECTED           STATUS rejected       DAYS SINCE REJECTED (the last rejected action, else last update)
    asn-completed  COMPLETED          COUNTS_AS_ASN_DONE    approved / in transit / fully received, APPROVAL TAT (DAYS)

The grid look of /mis/tna-grc-explorer (T&A - GRC PEND PO WISE): Calibri 8, black grid lines, band row, #DDEBF7 headings with the
key columns yellow, peach TOTAL / SUB TOTAL, filter row, Presets, Tree / Detail, drill path DIV > SUB DIV > MAJ CAT, Excel download.

DATA: live from Snowflake, nothing built - V2RETAIL.BRONZE.SRM_ASN_HEADER (the buying portal's ASN table, reloaded every night;
archived ASNs left out), the last action from SRM_ASN_ACTION, vendor name from SRM_ASN_READY / SRM_VENDOR_PERF_MV, vendor city from
SRM_SEED_VENDOR_CITY and its zone from SRM_SEED_CITY_ZONE. Counts are as of the nightly load, so they can differ from the live portal.

LIBRARY: PO COMT > ASN > "ASN DETAILED REPORT", one link (seed() below, run at start-up from sopchk.seed)."""
import collections
import re
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
B = "V2RETAIL.BRONZE."
_read, _connect = make_reader("mis-asn-report")


def _ist(c):
    return f"CONVERT_TIMEZONE('Asia/Kolkata', {c})::DATE"


_REJ = "IFF(a.LA = 'rejected', a.LT, h.UPDATED_AT)"

# code, tab, WHERE, AGE heading, AGE SQL (days)
RPTS = [
    ("asn-pending", "PENDING APPROVAL", "h.STATUS = 'submitted'", "AGEING (DAYS)", f"DATEDIFF('day', {_ist('h.SUBMITTED_AT')}, td.D)"),
    ("asn-hold", "ON HOLD", "h.STATUS = 'on_hold'", "DAYS ON HOLD", f"DATEDIFF('day', {_ist('h.HELD_AT')}, td.D)"),
    ("asn-rejected", "REJECTED", "h.STATUS = 'rejected'", "DAYS SINCE REJECTED", f"DATEDIFF('day', {_ist(_REJ)}, td.D)"),
    ("asn-completed", "COMPLETED", "h.COUNTS_AS_ASN_DONE", "APPROVAL TAT (DAYS)",
     f"DATEDIFF('day', {_ist('h.SUBMITTED_AT')}, {_ist('h.APPROVED_AT')})"),
]


def _src(where, age):
    """The tab's ASNs first (h), then the last action / vendor name / city only for those (a semi-join keeps the 190k-row action
    log and the 220k-row vendor table out of every grid query)."""
    return f"""(
WITH td AS (SELECT CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS D),
h AS (SELECT h.*, LTRIM(h.VENDOR_CODE, '0') AS VC FROM {B}SRM_ASN_HEADER h WHERE NOT COALESCE(h.IS_ARCHIVED, FALSE) AND {where}),
a AS (SELECT x.ASN_ID, MAX_BY(x.ACTION, x.EVENT_AT) LA, MAX_BY(x.ACTOR_NAME, x.EVENT_AT) LB, MAX(x.EVENT_AT) LT
      FROM {B}SRM_ASN_ACTION x WHERE x.ASN_ID IN (SELECT ASN_ID FROM h) GROUP BY 1),
vn AS (SELECT LTRIM(VENDOR_CODE, '0') VC, MAX(VENDOR_NAME) VN
       FROM (SELECT VENDOR_CODE, VENDOR_NAME FROM {B}SRM_ASN_READY UNION ALL
             SELECT DISTINCT VENDOR_CODE, VENDOR_NAME FROM {B}SRM_VENDOR_PERF_MV)
       WHERE NULLIF(TRIM(VENDOR_NAME), '') IS NOT NULL AND LTRIM(VENDOR_CODE, '0') IN (SELECT VC FROM h) GROUP BY 1),
vc AS (SELECT LTRIM(VENDOR_CODE, '0') VC, MAX(VND_CITY) CITY FROM {B}SRM_SEED_VENDOR_CITY GROUP BY 1),
cz AS (SELECT UPPER(TRIM(VND_CITY)) C, MAX(ZONE) Z FROM {B}SRM_SEED_CITY_ZONE GROUP BY 1)
SELECT h.ASN_ID, COALESCE(NULLIF(h.ASN_NUMBER, ''), h.ASN_ID) AS ASN_KEY, h.ASN_NUMBER AS ASN_NO, h.PO_NUMBER, h.PO_TYPE,
       h.VC AS VENDOR_CODE, COALESCE(vn.VN, h.VC) AS VENDOR_NM,
       COALESCE(vc.CITY, 'NOT GIVEN') AS CITY, COALESCE(cz.Z, 'NOT GIVEN') AS CITY_ZONE,
       COALESCE(NULLIF(h.DIVISION, ''), 'NOT GIVEN') AS DIV, COALESCE(NULLIF(h.SUB_DIVISION, ''), 'NOT GIVEN') AS SUB_DIV,
       h.SEGMENT AS SEG, COALESCE(NULLIF(h.MAJOR_CATEGORY, ''), 'NOT GIVEN') AS MAJ_CAT,
       COALESCE(NULLIF(h.SHIP_TO_DC, ''), 'NOT GIVEN') AS SHIP_TO_DC, h.RDC,
       UPPER(REPLACE(h.STATUS, '_', ' ')) AS STATUS, IFF(h.SAP_PACKING_LIST, 'YES', 'NO') AS SAP_PL,
       h.INVOICE_NO AS BILL_NO, h.INVOICE_DATE AS BILL_DT, h.INVOICE_VALUE AS BILL_VALUE, h.LINE_ARTICLES AS ARTICLES,
       h.LINE_QTY AS DISP_QTY,
       {_ist('h.CREATED_AT')} AS CREATED_DT, {_ist('h.SUBMITTED_AT')} AS SUBMITTED_DT, {_ist('h.HELD_AT')} AS HELD_DT,
       {_ist('h.HOLD_RESOLVED_AT')} AS HOLD_RESOLVED_DT, {_ist(_REJ)} AS REJECTED_DT, {_ist('h.APPROVED_AT')} AS APPROVED_DT,
       {_ist('h.IN_TRANSIT_AT')} AS IN_TRANSIT_DT, {_ist('h.RECEIVED_AT')} AS RECEIVED_DT,
       {age} AS AGE, h.HOLD_REASON, h.APPROVED_BY, UPPER(REPLACE(a.LA, '_', ' ')) AS LAST_ACTION, a.LB AS LAST_ACTION_BY,
       {_ist('a.LT')} AS LAST_ACTION_DT, 1 AS ASNS, IFF(h.COUNTS_AS_ASN_DONE, 1, 0) AS DONE, h.LOADED_AT, td.D AS TD
FROM h CROSS JOIN td
LEFT JOIN a ON a.ASN_ID = h.ASN_ID
LEFT JOIN vn ON vn.VC = h.VC
LEFT JOIN vc ON vc.VC = h.VC
LEFT JOIN cz ON cz.C = UPPER(TRIM(vc.CITY))
) asn"""


PV, PR, DL, ST, BL, DT, AC = ("PO - VENDOR", "PRODUCT", "DELIVERY", "ASN STATUS", "BILL", "DATES (IST)", "ACTION")
# ("d", column, label, band) text / date; ("m", id, column, label, band, sql) number - in the page's column order
ITEMS = [
    ("d", "PO_NUMBER", "PO NO.", PV), ("d", "PO_TYPE", "PO TYPE", PV), ("d", "ASN_NO", "ASN NO.", PV),
    ("d", "VENDOR_CODE", "VND CD", PV), ("d", "VENDOR_NM", "VND NM", PV), ("d", "CITY", "CITY", PV), ("d", "CITY_ZONE", "CITY ZONE", PV),
    ("d", "DIV", "DIV", PR), ("d", "SUB_DIV", "SUB DIV", PR), ("d", "SEG", "SEG", PR), ("d", "MAJ_CAT", "MAJ CAT", PR),
    ("d", "SHIP_TO_DC", "SHIP TO DC", DL), ("d", "RDC", "RDC", DL),
    ("d", "STATUS", "STATUS", ST), ("d", "SAP_PL", "SAP PACKING LIST", ST),
    ("m", "m_asns", "ASNS", "ASN COUNT", ST, "SUM(ASNS)"),
    ("d", "BILL_NO", "BILL NO.", BL), ("d", "BILL_DT", "BILL DT", BL),
    ("m", "m_bill", "BILL_VALUE", "BILL VALUE", BL, "SUM(BILL_VALUE)"),
    ("m", "m_art", "ARTICLES", "ARTICLES", BL, "SUM(ARTICLES)"),
    ("m", "m_qty", "DISP_QTY", "DISPATCH QTY", BL, "SUM(DISP_QTY)"),
    ("d", "CREATED_DT", "CREATED DT", DT), ("d", "SUBMITTED_DT", "SUBMITTED DT", DT), ("d", "HELD_DT", "HELD DT", DT),
    ("d", "HOLD_RESOLVED_DT", "HOLD RESOLVED DT", DT), ("d", "REJECTED_DT", "REJECTED DT", DT), ("d", "APPROVED_DT", "APPROVED DT", DT),
    ("d", "IN_TRANSIT_DT", "IN TRANSIT DT", DT), ("d", "RECEIVED_DT", "RECEIVED DT", DT),
    ("m", "m_age", "AGE", "{AGE}", DT, "ROUND(AVG(AGE), 0)"),
    ("d", "HOLD_REASON", "HOLD REASON", AC), ("d", "APPROVED_BY", "APPROVED BY", AC), ("d", "LAST_ACTION", "LAST ACTION", AC),
    ("d", "LAST_ACTION_BY", "LAST ACTION BY", AC), ("d", "LAST_ACTION_DT", "LAST ACTION DT", AC),
]
# columns a tab leaves out (they are always blank there)
OMIT = {
    "asn-pending": {"HELD_DT", "HOLD_RESOLVED_DT", "REJECTED_DT", "APPROVED_DT", "IN_TRANSIT_DT", "RECEIVED_DT", "HOLD_REASON", "APPROVED_BY"},
    "asn-hold": {"HOLD_RESOLVED_DT", "REJECTED_DT", "APPROVED_DT", "IN_TRANSIT_DT", "RECEIVED_DT", "APPROVED_BY"},
    "asn-rejected": {"APPROVED_DT", "IN_TRANSIT_DT", "RECEIVED_DT", "APPROVED_BY", "HOLD_RESOLVED_DT"},
    "asn-completed": {"REJECTED_DT", "HOLD_RESOLVED_DT"},
}
# collapsible column runs ([+] / [-], folded at first): the secondary columns of each band
OUTLINE = ["_d_PO_TYPE", "_d_ASN_NO", "_d_CITY", "_d_CITY_ZONE", "_d_SEG", "_d_RDC", "_d_CREATED_DT", "_d_HOLD_RESOLVED_DT",
           "_d_IN_TRANSIT_DT", "_d_RECEIVED_DT", "_d_LAST_ACTION_BY", "_d_LAST_ACTION_DT"]
YELLOW = {"_d_PO_NUMBER", "_d_VENDOR_NM", "_d_MAJ_CAT", "_d_STATUS", "_d_SUBMITTED_DT", "m_age", "m_qty"}
LEVELS = collections.OrderedDict([
    ("DIV", ("DIV", "DIV", None)), ("SUB_DIV", ("SUB DIV", "SUB_DIV", None)), ("MAJ_CAT", ("MAJ CAT", "MAJ_CAT", None)),
    ("VENDOR", ("VENDOR", "VENDOR_CODE", "VENDOR_NM")), ("ZONE", ("CITY ZONE", "CITY_ZONE", None)), ("CITY", ("CITY", "CITY", None)),
    ("DC", ("SHIP TO DC", "SHIP_TO_DC", None)), ("STATUS", ("STATUS", "STATUS", None)),
    ("PO", ("PO NO.", "PO_NUMBER", None)), ("ASN", ("ASN", "ASN_KEY", "PO_NUMBER"))])

HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "b": 1, "wr": 1}
HEAD_Y = dict(HEAD, bg="#FFFF00")
CELL = {"bg": "#FFFFFF", "fc": "#000000", "al": "c"}
LEFT = re.compile(r"(_NM|REASON|_BY)$")


def _items(code):
    return [x for x in ITEMS if not (x[0] == "d" and x[1] in OMIT[code])]


def _make(code, tab, where, age_lab, age_sql):
    src = _src(where, age_sql)
    items = _items(code)
    dims = [(x[1], x[2]) for x in items if x[0] == "d"]
    meas = [{"id": x[1], "col": x[2], "label": x[3].replace("{AGE}", age_lab), "kind": "measure", "fmt": "q", "qty": False,
             "sql": x[5], "band": x[4], "shown": True} for x in items if x[0] == "m"]
    cache = {"at": 0.0, "val": None}

    def catalogue():
        groups = collections.OrderedDict()
        for m in meas:
            groups.setdefault(m["band"], []).append({"id": m["id"], "label": m["label"], "fmt": m["fmt"], "sql": m["sql"]})
        gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
        cols = sorted({m["col"] for m in meas} | {c for c, _l in dims} | {v[1] for v in LEVELS.values()}
                      | {v[2] for v in LEVELS.values() if v[2]} | {"ASN_ID", "LOADED_AT", "TD"})
        return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": cols}

    def meta(refresh=False):
        if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
            return cache["val"]
        _n, rows = _read(f"SELECT TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', MAX(LOADED_AT)), 'YYYY-MM-DD HH24:MI'), COUNT(*), MAX(TD) FROM {src}")
        ref, n, td = rows[0] if rows else (None, 0, None)
        ref, td = str(ref or "")[:16], str(td or "")[:10]
        ready = {"run_id": ref or td, "as_of": ref[:10] or td, "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n or 0), "requested_by": None, "build_id": f"{ref}:{int(n or 0)}"}
        note = (f"ASN - {tab}: the SRM buying portal's ASNs (BRONZE.SRM_ASN_HEADER, loaded nightly - last load {ref} IST), archived "
                f"ASNs left out. {age_lab} in days, dates in IST. Counts are as of the nightly load and can differ from the live portal.")
        val = {"ready": ready, "latest": ready, "history": [ready], "cat": catalogue(), "notices": [note]}
        cache.update(at=time.time(), val=val)
        return val

    ex = Explorer(
        key=code, prefix=f"/api/v1/mis/asn-report/{code}", name=f"ASN - {tab}", read=_read, connect=_connect,
        meta=meta, source=lambda ready: src, source_label="BRONZE.SRM_ASN_HEADER (SRM buying portal, nightly)",
        levels=LEVELS,
        presets={"store": ["DIV", "SUB_DIV", "MAJ_CAT", "ASN"], "product": ["VENDOR", "PO", "ASN"]},
        cfg_table=f"{SCH}.ASN_RPT_CFG_" + code[4:].upper(),   # made by the engine on an admin's first save
        default_cols=[m["id"] for m in meas],
        tile_sql={"T_N": "SUM(ASNS)", "T_V": "COUNT(DISTINCT VENDOR_CODE)", "T_Q": "SUM(DISP_QTY)", "T_B": "SUM(BILL_VALUE)",
                  "T_A": "ROUND(AVG(AGE), 0)"},
        grain=["ASN_KEY"], first_dims=dims, unique_grain=False, detail_levels=[],
        level_order={k: "1" for k in LEVELS},
        search=["PO", "VENDOR", "MAJ_CAT", "ASN"], rank_sql="SUM(ASNS)",
        sort_re=r"^m_age$", file_stem="ASN_" + code[4:].upper())
    engine_config = ex.config

    def layout():
        order, groups = [], []
        for x in items:
            cid = "_d_" + x[1] if x[0] == "d" else x[1]
            band = x[3] if x[0] == "d" else x[4]
            order.append(cid)
            if groups and groups[-1]["name"] == band:
                groups[-1]["cols"].append(cid)
            else:
                groups.append({"name": band, "cols": [cid]})
        return {"order": order, "groups": groups, "frozen": {"_d_PO_NUMBER": 1},
                "outline": {k: 1 for k in OUTLINE if k in order}}

    def formats():
        out = {}
        for x in items:
            cid = "_d_" + x[1] if x[0] == "d" else x[1]
            f = {"head": dict(HEAD_Y if cid in YELLOW else HEAD), "cell": dict(CELL)}
            if x[0] == "d" and LEFT.search(x[1]):
                f["cell"]["al"] = "l"
            if x[0] == "m":
                f["num"] = {"dec": 0, "sep": "in"}
            out[cid] = f
        return out

    def config(refresh=False):
        """Until an admin saves a layout, the bands, order and folds above are the layout (nothing is written)."""
        v = engine_config(refresh)
        dflt = layout()
        if not v.get("updated_by"):
            v = dict(v, layout=dict(dflt, **(v.get("layout") or {})))
        if not (v.get("layout") or {}).get("outline"):
            v = dict(v, layout=dict(v.get("layout") or {}, outline=dict(dflt["outline"])))
        fm = formats()
        for k, f in (v.get("formats") or {}).items():
            fm[k] = dict(fm.get(k) or {}, **(f or {}))
        return dict(v, formats=fm)

    ex.config = config
    return ex


EXPLORERS = {r[0]: _make(*r) for r in RPTS}

# ---- ASN DASHBOARD - one liner (16-Dec-2026, user: "and also create dashboard in one liner"): one row per DIV (double-click: SUB DIV,
# MAJ CAT, vendor ...), the four tabs side by side as blocks. Same source as the tabs (every ASN of the four statuses), flags per row.
#   OPEN ASN        pending + on hold
#   PENDING APPROVAL ASNs, dispatch qty, avg ageing, pending > 3 days, > 7 days (days since submitted)
#   ON HOLD          ASNs, dispatch qty, avg days on hold, on hold > 30 days
#   REJECTED         ASNs, rejected this month (IST), dispatch qty
#   COMPLETED        approved this month (MTD), its dispatch qty, its avg approval TAT (days submitted -> approved), all completed
DASH_WHERE = "(h.STATUS IN ('submitted', 'on_hold', 'rejected') OR h.COUNTS_AS_ASN_DONE)"
_P, _H, _R = "STATUS = 'SUBMITTED' AND DONE = 0", "STATUS = 'ON HOLD' AND DONE = 0", "STATUS = 'REJECTED' AND DONE = 0"
_MTD = "DATE_TRUNC('month', TD)"
_PAGE = "DATEDIFF('day', SUBMITTED_DT, TD)"
_HAGE = "DATEDIFF('day', HELD_DT, TD)"
_CMTD = f"DONE = 1 AND APPROVED_DT >= {_MTD}"
DASH_FLAGS = {
    "O_N": f"IFF(({_P}) OR ({_H}), 1, 0)", "O_Q": f"IFF(({_P}) OR ({_H}), DISP_QTY, 0)",
    "P_N": f"IFF({_P}, 1, 0)", "P_Q": f"IFF({_P}, DISP_QTY, 0)", "P_AGE": f"IFF({_P}, {_PAGE}, NULL)",
    "P_GT3": f"IFF({_P} AND {_PAGE} > 3, 1, 0)", "P_GT7": f"IFF({_P} AND {_PAGE} > 7, 1, 0)",
    "H_N": f"IFF({_H}, 1, 0)", "H_Q": f"IFF({_H}, DISP_QTY, 0)", "H_AGE": f"IFF({_H}, {_HAGE}, NULL)",
    "H_GT30": f"IFF({_H} AND {_HAGE} > 30, 1, 0)",
    "R_N": f"IFF({_R}, 1, 0)", "R_MTD": f"IFF({_R} AND REJECTED_DT >= {_MTD}, 1, 0)", "R_Q": f"IFF({_R}, DISP_QTY, 0)",
    "C_MTD": f"IFF({_CMTD}, 1, 0)", "C_Q": f"IFF({_CMTD}, DISP_QTY, 0)",
    "C_TAT": f"IFF({_CMTD}, DATEDIFF('day', SUBMITTED_DT, APPROVED_DT), NULL)", "C_N": "DONE",
}
DASH_SRC = ("(SELECT b.*, " + ", ".join(f"{v} AS {k}" for k, v in DASH_FLAGS.items()) + " FROM " + _src(DASH_WHERE, "NULL")
            .replace(") asn", ") b) asnd") )
DASH_MEAS = [   # id, column, label, band, sql
    ("d_o_n", "O_N", "ASNS", "OPEN ASN (PENDING + HOLD)", "SUM(O_N)"), ("d_o_q", "O_Q", "DISPATCH QTY", "OPEN ASN (PENDING + HOLD)", "SUM(O_Q)"),
    ("d_p_n", "P_N", "ASNS", "PENDING APPROVAL", "SUM(P_N)"), ("d_p_q", "P_Q", "DISPATCH QTY", "PENDING APPROVAL", "SUM(P_Q)"),
    ("d_p_age", "P_AGE", "AVG AGEING (DAYS)", "PENDING APPROVAL", "ROUND(AVG(P_AGE), 0)"),
    ("d_p_gt3", "P_GT3", "> 3 DAYS", "PENDING APPROVAL", "SUM(P_GT3)"), ("d_p_gt7", "P_GT7", "> 7 DAYS", "PENDING APPROVAL", "SUM(P_GT7)"),
    ("d_h_n", "H_N", "ASNS", "ON HOLD", "SUM(H_N)"), ("d_h_q", "H_Q", "DISPATCH QTY", "ON HOLD", "SUM(H_Q)"),
    ("d_h_age", "H_AGE", "AVG DAYS ON HOLD", "ON HOLD", "ROUND(AVG(H_AGE), 0)"), ("d_h_gt30", "H_GT30", "> 30 DAYS", "ON HOLD", "SUM(H_GT30)"),
    ("d_r_n", "R_N", "ASNS", "REJECTED", "SUM(R_N)"), ("d_r_mtd", "R_MTD", "REJECTED MTD", "REJECTED", "SUM(R_MTD)"),
    ("d_r_q", "R_Q", "DISPATCH QTY", "REJECTED", "SUM(R_Q)"),
    ("d_c_mtd", "C_MTD", "APPROVED MTD", "COMPLETED", "SUM(C_MTD)"), ("d_c_q", "C_Q", "MTD DISPATCH QTY", "COMPLETED", "SUM(C_Q)"),
    ("d_c_tat", "C_TAT", "MTD AVG APPROVAL TAT (DAYS)", "COMPLETED", "ROUND(AVG(C_TAT), 0)"),
    ("d_c_n", "C_N", "TOTAL COMPLETED", "COMPLETED", "SUM(C_N)"),
]
DASH_YELLOW = {"d_o_n", "d_p_n", "d_p_gt7", "d_h_n", "d_r_n", "d_c_mtd"}
DASH_RED = {"d_p_gt3", "d_p_gt7", "d_h_gt30"}   # above 0 in red
DASH_DIMS = [("DIV", "DIV"), ("SUB_DIV", "SUB DIV"), ("MAJ_CAT", "MAJ CAT")]


def _make_dash():
    code = "asn-dash"
    meas = [{"id": i, "col": c, "label": lab, "kind": "measure", "fmt": "q", "qty": False, "sql": q, "band": b, "shown": True}
            for i, c, lab, b, q in DASH_MEAS]
    cache = {"at": 0.0, "val": None}

    def catalogue():
        groups = collections.OrderedDict()
        for m in meas:
            groups.setdefault(m["band"], []).append({"id": m["id"], "label": m["label"], "fmt": m["fmt"], "sql": m["sql"]})
        gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
        cols = sorted({m["col"] for m in meas} | {c for c, _l in DASH_DIMS} | {v[1] for v in LEVELS.values()}
                      | {v[2] for v in LEVELS.values() if v[2]} | {"ASN_ID", "LOADED_AT", "TD"})
        return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": cols}

    def meta(refresh=False):
        if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
            return cache["val"]
        _n, rows = _read(f"SELECT TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', MAX(LOADED_AT)), 'YYYY-MM-DD HH24:MI'), COUNT(*), MAX(TD) FROM {DASH_SRC}")
        ref, n, td = rows[0] if rows else (None, 0, None)
        ref, td = str(ref or "")[:16], str(td or "")[:10]
        ready = {"run_id": ref or td, "as_of": ref[:10] or td, "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n or 0), "requested_by": None, "build_id": f"{ref}:{int(n or 0)}"}
        note = (f"ASN DASHBOARD - one liner of the SRM buying portal's ASNs (BRONZE.SRM_ASN_HEADER, last load {ref} IST): one row per DIV, "
                "double-click a row for SUB DIV / MAJ CAT. PENDING ageing = days since submitted, ON HOLD = days since held, MTD = this "
                "month (IST), APPROVAL TAT = days submitted to approved. Archived ASNs left out.")
        val = {"ready": ready, "latest": ready, "history": [ready], "cat": catalogue(), "notices": [note]}
        cache.update(at=time.time(), val=val)
        return val

    ex = Explorer(
        key=code, prefix=f"/api/v1/mis/asn-report/{code}", name="ASN DASHBOARD", read=_read, connect=_connect,
        meta=meta, source=lambda ready: DASH_SRC, source_label="BRONZE.SRM_ASN_HEADER (SRM buying portal, nightly)",
        levels=LEVELS,
        presets={"store": ["DIV", "SUB_DIV", "MAJ_CAT", "VENDOR"], "product": ["ZONE", "VENDOR", "PO"]},
        cfg_table=f"{SCH}.ASN_RPT_CFG_DASH",
        default_cols=[m["id"] for m in meas],
        tile_sql={"T_N": "SUM(O_N)", "T_V": "SUM(P_N)", "T_Q": "SUM(H_N)", "T_B": "SUM(R_MTD)", "T_A": "SUM(C_MTD)"},
        grain=["ASN_KEY"], first_dims=DASH_DIMS, unique_grain=False, detail_levels=[],
        level_order={k: "1" for k in LEVELS},
        search=["DIV", "SUB_DIV", "MAJ_CAT", "VENDOR"], rank_sql="SUM(O_N)",
        sort_re=r"^d_o_n$", file_stem="ASN_DASHBOARD")
    engine_config = ex.config

    def layout():
        order, groups = ["_d_" + c for c, _l in DASH_DIMS], [{"name": "PRODUCT", "cols": ["_d_" + c for c, _l in DASH_DIMS]}]
        for m in meas:
            order.append(m["id"])
            if groups[-1]["name"] == m["band"]:
                groups[-1]["cols"].append(m["id"])
            else:
                groups.append({"name": m["band"], "cols": [m["id"]]})
        return {"order": order, "groups": groups, "frozen": {"_d_DIV": 1}}

    def formats():
        out = {"_d_" + c: {"head": dict(HEAD_Y if c == "DIV" else HEAD), "cell": dict(CELL)} for c, _l in DASH_DIMS}
        for m in meas:
            f = {"head": dict(HEAD_Y if m["id"] in DASH_YELLOW else HEAD), "cell": dict(CELL), "num": {"dec": 0, "sep": "in", "blank": "dash"}}
            if m["id"] in DASH_RED:
                f["rules"] = [{"t": "cell", "op": "gt", "v1": 0, "s": {"fc": "#FF0000", "b": 1}}]
            out[m["id"]] = f
        return out

    def config(refresh=False):
        v = engine_config(refresh)
        if not v.get("updated_by"):
            v = dict(v, layout=dict(layout(), **(v.get("layout") or {})))
        fm = formats()
        for k, f in (v.get("formats") or {}).items():
            fm[k] = dict(fm.get(k) or {}, **(f or {}))
        return dict(v, formats=fm)

    ex.config = config
    return ex


EXPLORERS["asn-dash"] = _make_dash()


def routers():
    return [e.router for e in EXPLORERS.values()]


# ---- library: PO COMT > ASN > ASN DETAILED REPORT (one link, the 4 tabs on the page)
CODE = "asn-detailed-report"
DASH_CODE = "asn-dashboard"
OLD = ["asnx-pending", "asnx-hold", "asnx-rejected", "asnx-completed"]   # 16-Dec-2026 first version (one link per tab), replaced


def seed(cur):
    cur.execute("delete from nav.item i using rpt.report r where r.id = i.report_id and r.code = any(%s)", (OLD,))
    cur.execute("delete from rpt.report where code = any(%s)", (OLD,))
    cur.execute("select id from nav.folder where tree = 'custom:pocomt' and section = 'reports' and parent_id is null"
                " and lower(name) = 'asn' and not is_archived order by created_at limit 1")
    f = cur.fetchone()
    if not f:
        return
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                " values (%s, 'ASN DETAILED REPORT', %s, 'department', 'SOURCING', 'Data Platform', 'link', '/mis/asn-report', %s, 'report_detail')"
                " on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url,"
                " matrix = excluded.matrix returning id",
                (CODE, "SRM buying portal ASNs as Excel grids, one tab per status: PENDING APPROVAL, ON HOLD, REJECTED, COMPLETED - "
                       "PO / vendor / product / bill / dates / last action, with filters, sorting, Tree / Detail and Excel download. "
                       "Data: BRONZE.SRM_ASN_HEADER, loaded nightly.", ["ASN", "SRM", "Excel"]))
    rid = cur.fetchone()["id"]
    cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rid))
    if not cur.fetchone():
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s, 'report', %s, 10)", (f["id"], rid))
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                " values (%s, 'ASN DASHBOARD', %s, 'department', 'SOURCING', 'Data Platform', 'link', '/mis/asn-report?rpt=asn-dash', %s, 'report_one')"
                " on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url,"
                " matrix = excluded.matrix returning id",
                (DASH_CODE, "ASN one liner: one row per DIV (double-click for SUB DIV / MAJ CAT) - open ASNs, PENDING APPROVAL (ageing, "
                            "> 3 / > 7 days), ON HOLD (days on hold, > 30 days), REJECTED (MTD), COMPLETED (approved MTD, approval TAT). "
                            "Data: BRONZE.SRM_ASN_HEADER, loaded nightly.", ["ASN", "SRM", "Excel", "Dashboard"]))
    did = cur.fetchone()["id"]
    cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], did))
    if not cur.fetchone():
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s, 'report', %s, 5)", (f["id"], did))
