"""PRESENTATION DETAILED REPORT - the buying portal's PPT -> PO Routing list (buying.v2retail.net/ppt-routing) as MIS Excel grids,
one tab per portal tab (22-Dec-2026, user: "i want to create a presantation report under po comt > presenatation report same like ASN
getting a data https://buying.v2retail.net/ppt-routing"). Page /mis/ppt-report?rpt=<code>, built like the ASN DETAILED REPORT
(mis_asn_explorers):

    ppt-pending   PENDING    still on the 14-step routing      LOT AGEING (DAYS) since received + PROCESS AGEING (DAYS) since last step
    ppt-done      DONE       a PO was created                  PPT TO PO (DAYS) = received -> PO created
    ppt-hold      ON HOLD    held in the portal                DAYS SINCE RECEIVED
    ppt-rejected  REJECTED   rejected, or closed without a PO  DAYS SINCE RECEIVED

One row per presentation: vendor presentations (PRES-) and app presentations (APP-), as the portal's Vendor / App Presentation views
(column PPT SOURCE); fabric presentations are not on the portal page and not here either.

DATA: PULSE.V_MST_VENDOR_PPT (snowflake/ppt-routing-14/05_v_mst_vendor_ppt.sql) = BRONZE.SRM_PPT_ROUTING_PENDING (pending, 14-step
routing) + BRONZE.SRM_PRESENTATIONS (done / on hold / rejected, bucketed like the portal page), the daily 07:00 IST SRM snapshot;
PO OFFICER from PULSE.BM_PPT_TO_PO_T (same rows, sub div x stage). Checked 22-Dec-2026: 83 / 2,569 / 7 / 2,802 vs the live portal
78 / 2,570 / 7 / 2,807 - the portal is live, the copy is as of 07:00 IST.

LIBRARY: PO COMT > PRESENTATION > "PRESENTATION DETAILED REPORT" (seed() below, run at start-up from sopchk.seed; only into the
existing PRESENTATION folder, and not on a local run with PULSE_SKIP_DEPLOY_FOLDERS=1)."""
import collections
import re
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
SRC = f"{SCH}.V_MST_VENDOR_PPT"
_read, _connect = make_reader("mis-ppt-report")

_RECV_AGE = "GREATEST(0, DATEDIFF('day', p.PPT_REC_DATE, td.D))"
# code, tab, WHERE, AGE heading, AGE SQL (days)
RPTS = [
    ("ppt-pending", "PENDING", "p.STATUS = 'PENDING'", "LOT AGEING (DAYS)", "p.LOT_AGEING_DAYS"),
    ("ppt-done", "DONE", "p.STATUS = 'DONE'", "PPT TO PO (DAYS)", "p.LOT_AGEING_DAYS"),
    ("ppt-hold", "ON HOLD", "p.STATUS = 'ON HOLD'", "DAYS SINCE RECEIVED", _RECV_AGE),
    ("ppt-rejected", "REJECTED", "p.STATUS = 'REJECTED'", "DAYS SINCE RECEIVED", _RECV_AGE),
]
AGE_BKT_SQL = ("CASE WHEN AGE IS NULL THEN 'NO DATE' WHEN AGE <= 3 THEN '0-3 DAYS' WHEN AGE <= 7 THEN '4-7 DAYS' "
               "WHEN AGE <= 15 THEN '8-15 DAYS' WHEN AGE <= 30 THEN '16-30 DAYS' ELSE '> 30 DAYS' END")


def _src(where, age):
    return f"""(SELECT pt0.*, {AGE_BKT_SQL} AS AGE_BKT FROM (
WITH td AS (SELECT CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS D),
p AS (SELECT p.* FROM {SRC} p WHERE {where}),
o AS (SELECT PPT_NUMBER, MAX(PO_OFFICER) PO_OFFICER FROM {SCH}.BM_PPT_TO_PO_T
      WHERE PPT_NUMBER IN (SELECT PPT_NUMBER FROM p) GROUP BY 1)
SELECT p.PPT_NUMBER, p.PPT_REC_DATE AS REC_DT, RIGHT(p.PPT_REC_TIME, 5) AS REC_TIME,
       DECODE(p.SOURCE, 'PRES', 'VENDOR', 'APP', 'APP', p.SOURCE) AS PPT_SOURCE, UPPER(p.SUBMISSION_TYPE) AS SUB_TYPE,
       LTRIM(p.VENDOR_CODE, '0') AS VENDOR_CODE, COALESCE(NULLIF(TRIM(p.VENDOR_NAME), ''), LTRIM(p.VENDOR_CODE, '0')) AS VENDOR_NM,
       COALESCE(NULLIF(p.DIVISION, ''), 'NOT GIVEN') AS DIV, COALESCE(NULLIF(p.SUB_DIVISION, ''), 'NOT GIVEN') AS SUB_DIV,
       COALESCE(NULLIF(p.MAJ_CAT, ''), 'NOT GIVEN') AS MAJ_CAT,
       p.LAST_DONE, COALESCE(p.CURRENT_STATUS, 'NOT GIVEN') AS CUR_STATUS, p.PROGRESS, p.STEP_NO, o.PO_OFFICER,
       p.LAST_UPDATE, TRY_TO_DATE(LEFT(p.LAST_UPDATE, 10)) AS UPD_DT, p.PO_NUMBER, p.PO_DATE AS PO_DT,
       {age} AS AGE, p.PROCESS_AGEING_DAYS AS PROC_AGE, GREATEST(0, DATEDIFF('day', TRY_TO_DATE(LEFT(p.LAST_UPDATE, 10)), td.D)) AS UPD_AGE,
       1 AS PPTS, p.LAST_REFRESHED, td.D AS TD
FROM p CROSS JOIN td
LEFT JOIN o ON o.PPT_NUMBER = p.PPT_NUMBER
) pt0) pt"""


PP, VD, PR, RT, PO, AG = ("PRESENTATION", "VENDOR", "PRODUCT", "ROUTING (14 STEPS)", "PO", "AGEING")
# ("d", column, label, band) text / date; ("m", id, column, label, band, sql) number - in the page's column order
ITEMS = [
    ("d", "PPT_NUMBER", "PPT NUMBER", "PPT"), ("d", "REC_DT", "PPT REC. DATE", PP), ("d", "REC_TIME", "REC. TIME", PP),
    ("d", "PPT_SOURCE", "PPT SOURCE", PP), ("d", "SUB_TYPE", "SUBMISSION TYPE", PP),
    ("m", "m_ppts", "PPTS", "PPTS", PP, "SUM(PPTS)"),
    ("d", "VENDOR_CODE", "VND CD", VD), ("d", "VENDOR_NM", "VND NM", VD),
    ("d", "DIV", "DIV", PR), ("d", "SUB_DIV", "SUB DIV", PR), ("d", "MAJ_CAT", "MAJ CAT", PR),
    ("d", "LAST_DONE", "LAST DONE", RT), ("d", "CUR_STATUS", "CURRENT STATUS", RT), ("d", "PROGRESS", "PROGRESS", RT),
    ("d", "PO_OFFICER", "PO OFFICER", RT), ("d", "LAST_UPDATE", "LAST UPDATE", RT),
    ("d", "PO_NUMBER", "PO NO.", PO), ("d", "PO_DT", "PO DATE", PO),
    ("m", "m_age", "AGE", "{AGE}", AG, "ROUND(AVG(AGE), 0)"),
    ("m", "m_proc", "PROC_AGE", "PROCESS AGEING (DAYS)", AG, "ROUND(AVG(PROC_AGE), 0)"),
    ("m", "m_upd", "UPD_AGE", "DAYS SINCE LAST UPDATE", AG, "ROUND(AVG(UPD_AGE), 0)"),
    ("d", "AGE_BKT", "AGE BUCKET", AG),
]
# columns / measures a tab leaves out (always blank there)
OMIT = {
    "ppt-pending": {"PO_NUMBER", "PO_DT"},
    "ppt-done": {"LAST_DONE", "PROGRESS", "PO_OFFICER", "m_proc", "m_upd"},
    "ppt-hold": {"LAST_DONE", "PROGRESS", "PO_OFFICER", "PO_NUMBER", "PO_DT", "m_proc"},
    "ppt-rejected": {"LAST_DONE", "PROGRESS", "PO_OFFICER", "PO_NUMBER", "PO_DT", "m_proc"},
}
OUTLINE = ["_d_REC_TIME", "_d_SUB_TYPE", "_d_VENDOR_CODE", "_d_LAST_UPDATE"]
YELLOW = {"_d_PPT_NUMBER", "_d_VENDOR_NM", "_d_MAJ_CAT", "_d_CUR_STATUS", "_d_PO_NUMBER", "m_age", "m_proc"}
LEVELS = collections.OrderedDict([
    ("DIV", ("DIV", "DIV", None)), ("SUB_DIV", ("SUB DIV", "SUB_DIV", None)), ("MAJ_CAT", ("MAJ CAT", "MAJ_CAT", None)),
    ("VENDOR", ("VENDOR", "VENDOR_CODE", "VENDOR_NM")), ("SOURCE", ("PPT SOURCE", "PPT_SOURCE", None)),
    ("SUB_TYPE", ("SUBMISSION TYPE", "SUB_TYPE", None)), ("STAGE", ("CURRENT STATUS", "CUR_STATUS", None)),
    ("OFFICER", ("PO OFFICER", "PO_OFFICER", None)), ("AGE_BKT", ("AGE BUCKET", "AGE_BKT", None)),
    ("PPT", ("PPT NUMBER", "PPT_NUMBER", None))])

HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "b": 1, "wr": 1}
HEAD_Y = dict(HEAD, bg="#FFFF00")
CELL = {"bg": "#FFFFFF", "fc": "#000000", "al": "c"}
LEFT = re.compile(r"(_NM|LAST_DONE|CUR_STATUS)$")


def _items(code):
    return [x for x in ITEMS if x[1] not in OMIT[code]]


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
                      | {v[2] for v in LEVELS.values() if v[2]} | {"LAST_REFRESHED", "TD"})
        return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": cols}

    def meta(refresh=False):
        if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
            return cache["val"]
        _n, rows = _read(f"SELECT MAX(LAST_REFRESHED), COUNT(*), MAX(TD) FROM {src}")
        ref, n, td = rows[0] if rows else (None, 0, None)
        ref, td = str(ref or "").replace(" IST", ""), str(td or "")[:10]
        ready = {"run_id": ref or td, "as_of": td, "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n or 0), "requested_by": None, "build_id": f"{ref}:{int(n or 0)}"}
        note = (f"PRESENTATION - {tab}: the buying portal's PPT -> PO Routing list (buying.v2retail.net/ppt-routing), one row per vendor "
                f"(PRES-) or app (APP-) presentation, same tab rules as the portal. Daily SRM snapshot (BRONZE.SRM_PPT_ROUTING_PENDING + "
                f"SRM_PRESENTATIONS) - last load {ref} IST, so counts can differ a little from the live portal. {age_lab} in days (IST).")
        val = {"ready": ready, "latest": ready, "history": [ready], "cat": catalogue(), "notices": [note]}
        cache.update(at=time.time(), val=val)
        return val

    ex = Explorer(
        key=code, prefix=f"/api/v1/mis/ppt-report/{code}", name=f"PRESENTATION - {tab}", read=_read, connect=_connect,
        meta=meta, source=lambda ready: src, source_label="PULSE.V_MST_VENDOR_PPT (buying portal PPT routing, daily 07:00 IST)",
        levels=LEVELS,
        presets={"store": ["DIV", "SUB_DIV", "MAJ_CAT", "PPT"], "product": ["VENDOR", "PPT"]},
        cfg_table=f"{SCH}.PPT_RPT_CFG_" + code[4:].upper(),   # made by the engine on an admin's first save
        default_cols=[m["id"] for m in meas],
        tile_sql={"T_N": "SUM(PPTS)", "T_V": "COUNT(DISTINCT VENDOR_CODE)", "T_M": "COUNT(DISTINCT MAJ_CAT)",
                  "T_A": "ROUND(AVG(AGE), 0)", "T_P": "ROUND(AVG(PROC_AGE), 0)"},
        grain=["PPT_NUMBER"], first_dims=dims, unique_grain=False, detail_levels=[],
        level_order={k: "1" for k in LEVELS},
        search=["PPT", "VENDOR", "MAJ_CAT"], rank_sql="SUM(PPTS)",
        sort_re=r"^m_(age|proc|upd)$", file_stem="PPT_" + code[4:].upper())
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
        return {"order": order, "groups": groups, "frozen": {"_d_PPT_NUMBER": 1},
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


# ---- library: PO COMT > PRESENTATION (the folder exists, empty, 22-Dec-2026) - three links, like PO COMT > ASN / PP
CODE = "ppt-detailed-report"
REPORTS = [
    (CODE, "PRESENTATION DETAILED REPORT", "/mis/ppt-report", "report_detail", 10,
     "The buying portal's PPT -> PO Routing (vendor PRES- and app APP- presentations) as Excel grids, one tab per portal tab: PENDING, "
     "DONE, ON HOLD, REJECTED - received date, vendor, product, 14-step routing (last done / current status / progress), PO officer, PO, "
     "lot / process ageing, with filters, sorting and Excel download. Data: daily SRM snapshot (07:00 IST).", ["PPT", "SRM", "Excel"]),
    # 22-Dec-2026 (user: "create dashboard and summary report also") - pulse/modules/mis_ppt_dashboard.py
    ("ppt-summary-report", "PRESENTATION SUMMARY REPORT", "/mis/ppt-summary", "report_one", 7,
     "The portal's Lot Ageing Wise Summary (DIV > SUB DIV: TD done, lot ageing 00-03 / 04-07 / > 07 days) and Process Ageing Wise "
     "Summary (DIV x the 14 routing steps: process ageing 04-10 / 11-15 / 16+ days) for pending presentations, APPS and GM. Excel. "
     "Data: daily SRM snapshot (07:00 IST).", ["PPT", "SRM", "Excel", "Summary"]),
    ("ppt-dashboard", "PRESENTATION DASHBOARD", "/mis/ppt-dashboard", "report_one", 5,
     "Presentation dashboard: total / pending / done / on hold / rejected PPT cards, status by DIV, pending lot and process ageing, "
     "pending by routing step, 30-day received / PO created / rejected trend, PPT to PO days by DIV, top vendors pending - filters "
     "SEGMENT / DIV / PPT SOURCE / SUBMISSION TYPE. Data: daily SRM snapshot (07:00 IST).", ["PPT", "SRM", "Dashboard"]),
]


def seed(cur):
    # a local run on the live database (PULSE_SKIP_DEPLOY_FOLDERS=1, see pulse/seed.py) must not file the cards before the server
    # has the pages - they appear when the deployed server starts
    import os
    if (os.environ.get("PULSE_SKIP_DEPLOY_FOLDERS") or "").strip() == "1":   # strip: cmd "set X=1 && ..." stores "1 "
        return
    cur.execute("select id from nav.folder where tree = 'custom:pocomt' and section = 'reports' and parent_id is null"
                " and lower(name) = 'presentation' and not is_archived order by created_at limit 1")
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
