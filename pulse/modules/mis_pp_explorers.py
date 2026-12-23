"""PP SAMPLE DETAILED REPORT - the SRM portal's Operations > PP Sample Approval list as MIS Excel grids, one tab per portal tab
(16-Dec-2026, user: "kindly create 2 report and 1 dashboard pp samples on v2pulse https://srm.v2retail.com/operations?tab=pp, same
like asn"). Page /mis/pp-report?rpt=<code>, built like the ASN DETAILED REPORT (mis_asn_explorers):

    pp-not-sent   NOT SENT         TAB_STATUS NOT_SENT (incl. sent awaiting receipt / resample)   DAYS TO GRC (minus = past GRC)
    pp-received   RECEIVED BY V2   TAB_STATUS RECEIVED_BY_V2                                     DAYS SINCE RECEIVED
    pp-approved   APPROVED         TAB_STATUS APPROVED                                           APPROVAL TAT (DAYS) sent -> approved
    pp-rejected   REJECTED         TAB_STATUS REJECTED                                           DAYS SINCE REJECTED
    pp-hold       ON HOLD          TAB_STATUS ON_HOLD                                            DAYS ON HOLD
    pp-drafts     DRAFTS           IS_DRAFT (received articles with a saved draft inspection)    DAYS SINCE RECEIVED
    pp-resolved   REJECTED - NOT APPROVED   RECEIVED_BY_V2 + ON_HOLD                              DAYS SINCE RECEIVED
    pp-not-disp   APPROVED - NOT DISPATCHED APPROVED, T&A stage before PP SENT BY V2 TO VENDOR    DAYS SINCE APPROVED

One row per PO x article (the portal's "Article wise"); Tree mode grouped by PO NO. is its "PO wise", and the POS column counts
distinct POs at every level, so a TOTAL row equals the portal's tab card.

DATA: PULSE.V_SRM_PP_ARTICLE_STATUS = the latest snapshot of BRONZE.SRM_PP_ARTICLE_STATUS, pushed from the SRM Supabase project by
edge function push-srm-reports-to-snowflake lane `pp` (RPC export_pp_article_status_v1 = the portal's own status logic) at 07:30 /
10:30 / 13:30 / 16:30 IST. Checked 16-Dec-2026: tab counts equal get_pp_tab_metrics_v2 (APPROVED 3,488 POs / 4,194 articles ...).
PO TYPE from the PO number prefix (51 BULK, 52 NON TRADING, 60 FABRIC, 61 JOB WORK), as SRM_ASN_HEADER shows them; the portal's PP
tab counts every PO type, so nothing is pre-filtered. CITY ZONE from SRM_SEED_CITY_ZONE.

LIBRARY: PO COMT > PP > "PP SAMPLE DETAILED REPORT", "PP SAMPLE SUMMARY REPORT", "PP SAMPLE DASHBOARD" (seed() below, run at
start-up from sopchk.seed; only into the existing PP folder)."""
import collections
import re
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
B = "V2RETAIL.BRONZE."
SRC = f"{SCH}.V_SRM_PP_ARTICLE_STATUS"
_read, _connect = make_reader("mis-pp-report")


def _ist(c):
    return f"CONVERT_TIMEZONE('Asia/Kolkata', {c})::DATE"


PO_TYPE_SQL = ("DECODE(LEFT(p.PO_NUMBER, 2), '51', 'BULK', '52', 'NON TRADING', '60', 'FABRIC', '61', 'JOB WORK', 'OTHER')")
_RECV = f"COALESCE({_ist('p.RECEIVED_AT')}, {_ist('p.PP_SENT_AT')})"
_DECIDED = f"COALESCE({_ist('p.INSPECTED_AT')}, {_ist('p.LATEST_REMARK_AT')})"
_APPR = f"COALESCE({_ist('p.PP_APPROVED_AT')}, {_ist('p.INSPECTED_AT')})"
# T&A stages (ZCURRENT_PROCESS) before V2 sends the approved PP back to the vendor ("PP SENT BY V2 TO FOB VEND (COURIER NO)");
# an approved PP still at one of these = approved but not dispatched to the vendor (the dashboard section + tab pp-not-disp)
PRE_DISPATCH = ("PO CREATED", "FABRIC ORDERED", "FABRIC RECEIVED", "PP MAKING", "PP SAMPLE DISPATCH BY FOB VEND (COURIER NO)",
                "PP RECD BY V2", "PP RECEIVED AT V2", "PP APPROVED BY V2")
PRE_DISPATCH_SQL = ", ".join("'" + s + "'" for s in PRE_DISPATCH)

# code, tab, WHERE, AGE heading, AGE SQL (days), REMARKS SQL
RPTS = [
    ("pp-not-sent", "NOT SENT", "p.TAB_STATUS = 'NOT_SENT'", "DAYS TO GRC", "DATEDIFF('day', td.D, GRC_D)",
     "p.LATEST_REMARK"),
    ("pp-received", "RECEIVED BY V2", "p.TAB_STATUS = 'RECEIVED_BY_V2'", "DAYS SINCE RECEIVED", f"DATEDIFF('day', {_RECV}, td.D)",
     "COALESCE(p.INSPECTION_COMMENTS, p.LATEST_REMARK)"),
    ("pp-approved", "APPROVED", "p.TAB_STATUS = 'APPROVED'", "APPROVAL TAT (DAYS)",
     f"DATEDIFF('day', {_ist('p.PP_SENT_AT')}, COALESCE({_ist('p.PP_APPROVED_AT')}, {_ist('p.INSPECTED_AT')}))",
     "COALESCE(p.APPROVAL_REMARKS, p.INSPECTION_COMMENTS)"),
    ("pp-rejected", "REJECTED", "p.TAB_STATUS = 'REJECTED'", "DAYS SINCE REJECTED", f"DATEDIFF('day', {_DECIDED}, td.D)",
     "COALESCE(p.REJECTION_REMARKS, p.INSPECTION_COMMENTS, p.LATEST_REMARK)"),
    ("pp-hold", "ON HOLD", "p.TAB_STATUS = 'ON_HOLD'", "DAYS ON HOLD", f"DATEDIFF('day', {_DECIDED}, td.D)",
     "COALESCE(p.HOLD_REMARKS, p.INSPECTION_COMMENTS, p.LATEST_REMARK)"),
    ("pp-drafts", "DRAFTS", "p.IS_DRAFT", "DAYS SINCE RECEIVED", f"DATEDIFF('day', {_RECV}, td.D)",
     "COALESCE(p.INSPECTION_COMMENTS, p.LATEST_REMARK)"),
    # 18-Dec-2026 (user: "add ... pp resolved but not approved"; meaning picked: received / inspected, not approved) - the PPs
    # received by V2 (drafts included) or put on hold, still waiting for approval; opened from the dashboard's bars (?ppj=)
    # 22-Dec-2026 (user: "rename resolved to rejected"): label only - same rows, code pp-resolved kept so links / saved views work
    ("pp-resolved", "REJECTED - NOT APPROVED", "p.TAB_STATUS IN ('RECEIVED_BY_V2', 'ON_HOLD')", "DAYS SINCE RECEIVED",
     f"DATEDIFF('day', {_RECV}, td.D)", "COALESCE(p.HOLD_REMARKS, p.INSPECTION_COMMENTS, p.LATEST_REMARK)"),
    # 18-Dec-2026 (user: "approved but not dispatched to vender"): approved PPs whose T&A stage has not reached "PP SENT BY V2 TO
    # FOB VEND (COURIER NO)" yet - still at PP APPROVED / PP RECEIVED / vendor dispatch or earlier; no stage (NULL) is left out
    ("pp-not-disp", "APPROVED - NOT DISPATCHED", f"p.TAB_STATUS = 'APPROVED' AND UPPER(TRIM(p.ZCURRENT_PROCESS)) IN ({PRE_DISPATCH_SQL})",
     "DAYS SINCE APPROVED", f"DATEDIFF('day', {_APPR}, td.D)", "COALESCE(p.APPROVAL_REMARKS, p.INSPECTION_COMMENTS, p.LATEST_REMARK)"),
]
# the dashboard's day buckets (mis_pp_dashboard.RECV_BUCKETS) as a column / slicer, so a bar opens its own POs
AGE_BKT_SQL = ("CASE WHEN AGE IS NULL THEN 'NO DATE' WHEN AGE < 0 THEN '< 0 DAYS' WHEN AGE <= 3 THEN '0-3 DAYS' "
               "WHEN AGE <= 7 THEN '4-7 DAYS' WHEN AGE <= 15 THEN '8-15 DAYS' WHEN AGE <= 30 THEN '16-30 DAYS' ELSE '> 30 DAYS' END")
TAB_NAME = {"NOT_SENT": "NOT SENT", "RECEIVED_BY_V2": "RECEIVED BY V2", "APPROVED": "APPROVED", "REJECTED": "REJECTED",
            "ON_HOLD": "ON HOLD"}


def _src(where, age, remarks):
    return f"""(SELECT pp0.*, {AGE_BKT_SQL} AS AGE_BKT FROM (
WITH td AS (SELECT CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS D),
cz AS (SELECT UPPER(TRIM(VND_CITY)) C, MAX(ZONE) Z FROM {B}SRM_SEED_CITY_ZONE GROUP BY 1),
p AS (SELECT p.*, TRY_TO_DATE(p.GRC_DEL_DT_RAW, 'DD.MM.YYYY') AS GRC_D, TRY_TO_DATE(p.DELIVERY_DATE_RAW, 'DD.MM.YYYY') AS DEL_D
      FROM {SRC} p WHERE {where})
SELECT p.PO_NUMBER || '|' || COALESCE(p.ART12, '') AS PP_KEY, p.PO_NUMBER, {PO_TYPE_SQL} AS PO_TYPE,
       LTRIM(p.VENDOR_CODE, '0') AS VENDOR_CODE, COALESCE(p.VENDOR_NAME, LTRIM(p.VENDOR_CODE, '0')) AS VENDOR_NM,
       COALESCE(UPPER(TRIM(p.VENDOR_CITY)), 'NOT GIVEN') AS CITY, COALESCE(cz.Z, 'NOT GIVEN') AS CITY_ZONE,
       COALESCE(p.DIVISION, 'NOT GIVEN') AS DIV, COALESCE(p.SUB_DIVISION, 'NOT GIVEN') AS SUB_DIV,
       COALESCE(p.MAJOR_CATEGORY, 'NOT GIVEN') AS MAJ_CAT,
       p.ART12 AS ARTICLE_NO, p.GEN_ART, COALESCE(p.COLOR_NAME, p.COLOR_CODE) AS COLOUR, p.VENDOR_DESIGN_NO AS DESIGN_NO,
       p.ARTICLE_DESC AS ARTICLE_DESC, p.GRC_D AS GRC_DT, p.DEL_D AS DELIVERY_DT,
       COALESCE(p.ZCURRENT_PROCESS, 'NOT GIVEN') AS CURRENT_PROCESS,
       DECODE(p.TAB_STATUS, 'NOT_SENT', 'NOT SENT', 'RECEIVED_BY_V2', 'RECEIVED BY V2', 'ON_HOLD', 'ON HOLD', p.TAB_STATUS) AS PP_STATUS,
       REPLACE(p.ARTICLE_STATUS, '_', ' ') AS SRM_STATUS, IFF(p.IS_DRAFT, 'YES', 'NO') AS DRAFT,
       {_ist('p.PP_SENT_AT')} AS PP_SENT_DT, {_ist('p.RECEIVED_AT')} AS RECEIVED_DT, {_ist('p.INSPECTED_AT')} AS INSPECTED_DT,
       {_ist('p.PP_APPROVED_AT')} AS APPROVED_DT,
       {age} AS AGE, UPPER(p.INSPECTION_DECISION) AS DECISION, p.INSPECTOR_NAME AS INSPECTOR, p.RECEIVED_BY,
       {remarks} AS REMARKS, p.LATEST_REMARK_BY AS REMARK_BY, {_ist('p.LATEST_REMARK_AT')} AS REMARK_DT,
       COALESCE(p.QTY, 0) AS QTY, 1 AS ARTS, p.LOADED_AT, p.SNAPSHOT_DATE, td.D AS TD
FROM p CROSS JOIN td
LEFT JOIN cz ON cz.C = UPPER(TRIM(p.VENDOR_CITY))
) pp0) pp"""


PV, PR, DL, ST, DT, IN = ("PO - VENDOR", "PRODUCT", "DELIVERY", "PP STATUS", "DATES (IST)", "INSPECTION")
# ("d", column, label, band) text / date; ("m", id, column, label, band, sql) number - in the page's column order
ITEMS = [
    ("d", "PO_NUMBER", "PO NO.", PV), ("d", "PO_TYPE", "PO TYPE", PV),
    ("d", "VENDOR_CODE", "VND CD", PV), ("d", "VENDOR_NM", "VND NM", PV), ("d", "CITY", "CITY", PV), ("d", "CITY_ZONE", "CITY ZONE", PV),
    ("d", "DIV", "DIV", PR), ("d", "SUB_DIV", "SUB DIV", PR), ("d", "MAJ_CAT", "MAJ CAT", PR), ("d", "ARTICLE_NO", "ARTICLE NO.", PR),
    ("d", "GEN_ART", "GEN ART", PR), ("d", "COLOUR", "COLOUR", PR), ("d", "DESIGN_NO", "VENDOR DESIGN NO.", PR),
    ("d", "ARTICLE_DESC", "ARTICLE DESC", PR),
    ("d", "GRC_DT", "GRC DT", DL), ("d", "DELIVERY_DT", "DELIVERY DT", DL), ("d", "CURRENT_PROCESS", "CURRENT PROCESS", DL),
    ("d", "PP_STATUS", "PP STATUS", ST), ("d", "SRM_STATUS", "SRM STATUS", ST), ("d", "DRAFT", "DRAFT", ST),
    ("m", "m_pos", "PO_NUMBER", "POS", ST, "COUNT(DISTINCT PO_NUMBER)"),
    ("m", "m_arts", "ARTS", "ARTICLES", ST, "SUM(ARTS)"),
    ("m", "m_qty", "QTY", "PO QTY", ST, "SUM(QTY)"),
    ("d", "PP_SENT_DT", "PP SENT DT", DT), ("d", "RECEIVED_DT", "RECEIVED DT", DT), ("d", "INSPECTED_DT", "INSPECTED DT", DT),
    ("d", "APPROVED_DT", "APPROVED DT", DT),
    ("m", "m_age", "AGE", "{AGE}", DT, "ROUND(AVG(AGE), 0)"), ("d", "AGE_BKT", "AGE BUCKET", DT),
    ("d", "DECISION", "DECISION", IN), ("d", "INSPECTOR", "INSPECTOR", IN), ("d", "RECEIVED_BY", "RECEIVED BY", IN),
    ("d", "REMARKS", "REMARKS", IN), ("d", "REMARK_BY", "LAST REMARK BY", IN), ("d", "REMARK_DT", "LAST REMARK DT", IN),
]
# columns a tab leaves out (always blank there)
OMIT = {
    "pp-not-sent": {"RECEIVED_DT", "INSPECTED_DT", "APPROVED_DT", "DECISION", "INSPECTOR", "RECEIVED_BY", "DRAFT"},
    "pp-received": {"INSPECTED_DT", "APPROVED_DT", "DECISION", "INSPECTOR"},
    "pp-approved": {"DRAFT"},
    "pp-rejected": {"APPROVED_DT", "DRAFT"},
    "pp-hold": {"APPROVED_DT", "DRAFT"},
    "pp-drafts": {"INSPECTED_DT", "APPROVED_DT", "DECISION", "PP_STATUS", "DRAFT"},
    "pp-resolved": {"APPROVED_DT"},
    "pp-not-disp": {"DRAFT", "PP_STATUS"},
}
for _k in ("pp-not-sent", "pp-received", "pp-approved", "pp-rejected", "pp-hold", "pp-drafts"):
    OMIT[_k].add("AGE_BKT")   # the bucket column shows on the dashboard-linked tabs only (REJECTED - NOT APPROVED, APPROVED - NOT DISPATCHED)
OUTLINE = ["_d_PO_TYPE", "_d_CITY", "_d_CITY_ZONE", "_d_GEN_ART", "_d_DESIGN_NO", "_d_ARTICLE_DESC", "_d_DELIVERY_DT",
           "_d_SRM_STATUS", "_d_RECEIVED_BY", "_d_REMARK_BY", "_d_REMARK_DT"]
YELLOW = {"_d_PO_NUMBER", "_d_VENDOR_NM", "_d_ARTICLE_NO", "_d_GRC_DT", "_d_PP_STATUS", "m_pos", "m_arts", "m_age", "_d_AGE_BKT"}
LEVELS = collections.OrderedDict([
    ("DIV", ("DIV", "DIV", None)), ("SUB_DIV", ("SUB DIV", "SUB_DIV", None)), ("MAJ_CAT", ("MAJ CAT", "MAJ_CAT", None)),
    ("VENDOR", ("VENDOR", "VENDOR_CODE", "VENDOR_NM")), ("ZONE", ("CITY ZONE", "CITY_ZONE", None)), ("CITY", ("CITY", "CITY", None)),
    ("PROCESS", ("CURRENT PROCESS", "CURRENT_PROCESS", None)), ("STATUS", ("SRM STATUS", "SRM_STATUS", None)),
    ("PO_TYPE", ("PO TYPE", "PO_TYPE", None)), ("AGE_BKT", ("AGE BUCKET", "AGE_BKT", None)), ("PO", ("PO NO.", "PO_NUMBER", None)), ("ART", ("ARTICLE", "PP_KEY", "ARTICLE_NO"))])

HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "b": 1, "wr": 1}
HEAD_Y = dict(HEAD, bg="#FFFF00")
CELL = {"bg": "#FFFFFF", "fc": "#000000", "al": "c"}
LEFT = re.compile(r"(_NM|REMARKS|_BY|_DESC|INSPECTOR|PROCESS)$")


def _items(code):
    return [x for x in ITEMS if not (x[0] == "d" and x[1] in OMIT[code])]


def _make(code, tab, where, age_lab, age_sql, remarks_sql):
    src = _src(where, age_sql, remarks_sql)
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
                      | {v[2] for v in LEVELS.values() if v[2]} | {"LOADED_AT", "TD"})
        return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": cols}

    def meta(refresh=False):
        if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
            return cache["val"]
        _n, rows = _read(f"SELECT TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', MAX(LOADED_AT)), 'YYYY-MM-DD HH24:MI'), COUNT(*), MAX(TD) FROM {src}")
        ref, n, td = rows[0] if rows else (None, 0, None)
        ref, td = str(ref or "")[:16], str(td or "")[:10]
        ready = {"run_id": ref or td, "as_of": ref[:10] or td, "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n or 0), "requested_by": None, "build_id": f"{ref}:{int(n or 0)}"}
        note = (f"PP SAMPLE - {tab}: the SRM portal's PP Sample Approval list, one row per PO x article (BRONZE.SRM_PP_ARTICLE_STATUS, "
                f"pushed from SRM at 07:30 / 10:30 / 13:30 / 16:30 IST - last load {ref} IST), same status rules as the portal. "
                f"{age_lab} in days, dates in IST. POS counts distinct POs. Counts are as of the last load and can differ a little from the live portal.")
        val = {"ready": ready, "latest": ready, "history": [ready], "cat": catalogue(), "notices": [note]}
        cache.update(at=time.time(), val=val)
        return val

    ex = Explorer(
        key=code, prefix=f"/api/v1/mis/pp-report/{code}", name=f"PP SAMPLE - {tab}", read=_read, connect=_connect,
        meta=meta, source=lambda ready: src, source_label="BRONZE.SRM_PP_ARTICLE_STATUS (SRM portal, 4 loads a day)",
        levels=LEVELS,
        presets={"store": ["DIV", "SUB_DIV", "MAJ_CAT", "PO", "ART"], "product": ["VENDOR", "PO", "ART"]},
        cfg_table=f"{SCH}.PP_RPT_CFG_" + code[3:].upper().replace("-", "_"),   # made by the engine on an admin's first save
        default_cols=[m["id"] for m in meas],
        tile_sql={"T_P": "COUNT(DISTINCT PO_NUMBER)", "T_N": "SUM(ARTS)", "T_V": "COUNT(DISTINCT VENDOR_CODE)", "T_Q": "SUM(QTY)",
                  "T_A": "ROUND(AVG(AGE), 0)"},
        grain=["PP_KEY"], first_dims=dims, unique_grain=False, detail_levels=[],
        level_order={k: "1" for k in LEVELS},
        search=["PO", "VENDOR", "MAJ_CAT", "ART"], rank_sql="SUM(ARTS)",
        sort_re=r"^m_age$", file_stem="PP_" + code[3:].upper().replace("-", "_"))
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


def routers():
    return [e.router for e in EXPLORERS.values()]


# ---- library: PO COMT > PP (the folder exists, empty, 16-Dec-2026) - three links
REPORTS = [
    ("pp-sample-detailed-report", "PP SAMPLE DETAILED REPORT", "/mis/pp-report", "report_detail", 10,
     "SRM portal PP Sample Approval as Excel grids, one tab per portal tab: NOT SENT, RECEIVED BY V2, APPROVED, REJECTED, ON HOLD, "
     "DRAFTS, plus REJECTED - NOT APPROVED (received or on hold, by days since received) and APPROVED - NOT DISPATCHED (approved, PP not sent back to the vendor yet, by days since approved) - one row per PO x article (Tree by PO = PO wise), PO / vendor / product / GRC / dates / inspection / remarks, with "
     "filters, sorting and Excel download. Data: BRONZE.SRM_PP_ARTICLE_STATUS, pushed from SRM 4 times a day.", ["PP", "SRM", "Excel"]),
    ("pp-sample-summary-report", "PP SAMPLE SUMMARY REPORT", "/mis/pp-summary", "report_one", 7,
     "PP sample status by division / sub division / vendor: POs, articles and qty in each portal tab (NOT SENT, RECEIVED, APPROVED, "
     "REJECTED, ON HOLD, DRAFTS), not-sent POs past GRC, and PP received / approved / rejected for the day and MTD. Excel. "
     "Data: BRONZE.SRM_PP_ARTICLE_STATUS.", ["PP", "SRM", "Excel", "Summary"]),
    ("pp-sample-dashboard", "PP SAMPLE DASHBOARD", "/mis/pp-dashboard", "report_one", 5,
     "PP sample dashboard: KPI cards per portal tab, status by DIV, received ageing, not sent vs GRC, 30-day received / approved / "
     "rejected trend, top vendors pending, rejection reasons - filters DIV / PO TYPE / CITY ZONE. Data: BRONZE.SRM_PP_ARTICLE_STATUS.",
     ["PP", "SRM", "Dashboard"]),
]


def seed(cur):
    # a local run on the live database (PULSE_SKIP_DEPLOY_FOLDERS=1, see pulse/seed.py) must not file the cards before the
    # server has the pages - they appear when the deployed server starts
    import os
    if os.environ.get("PULSE_SKIP_DEPLOY_FOLDERS") == "1":
        return
    cur.execute("select id from nav.folder where tree = 'custom:pocomt' and section = 'reports' and parent_id is null"
                " and lower(name) = 'pp' and not is_archived order by created_at limit 1")
    f = cur.fetchone()
    if not f:
        return
    for code, name, url, matrix, sort, desc, tags in REPORTS:
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                    " values (%s, %s, %s, 'department', 'SOURCING', 'Data Platform', 'link', %s, %s, %s)"
                    " on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url,"
                    " matrix = excluded.matrix returning id", (code, name, desc, url, tags, matrix))
        rid = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rid))
        if not cur.fetchone():
            cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s, 'report', %s, %s)", (f["id"], rid, sort))
