"""SM-ASM E-CODE RELEASE GAP REPORT (11-Dec-2026, V64150: the Excel "SM  ASM E-CODE RELEASE GAP REPORT.xlsx" in Reports > Retail
Support > 01-PAN INDIA SUPPORT > GAP REPORT, "same Excel format, design, colour, structure; all blank values are in the employee
master in Snowflake; TD yesterday is ok"): the MIS Excel grid /mis/hr-smasm-gap. One row per store: how many SM and ASM employee
codes were released (joined) on TD, this month and in the last 3 months, and how many SM / ASM left in the last 3 months.

Columns, as the Excel: TERITORY, TERITORY HEAD, ZONE, ZONAL NAME, CLUSTER, CM NAME, ST CD, ST NM | SM JOINING STATUS (<TD date>):
TD, MTD, L-3 MONTH | LAST 3 MONTH LEFT SM COUNT | ASM JOINING STATUS (<TD date>): TD, MTD, L-3 MONTH | LAST 3 MONTH LEFT ASM COUNT.
(The Excel itself had no data in these columns - its formulas were copied from the FBCJ sheet.)

DATA (read straight from Snowflake; the source below is a sub-query, no view of its own):
  stores     PULSE.V_ADMIN_HIERARCHY: active stores of territory T1 / T2 with territory head, zone, zonal name, cluster, CM name
             (live from the HRMS store master), as the FBCJ ENTRY GAP REPORT; 11-Dec-2026 (option B): plus every other store
             (inactive / not open yet, or not in the hierarchy) with an SM / ASM joining or leaving in the period, column
             STORE STATUS = ACTIVE / INACTIVE / NOT OPEN / NOT IN HIERARCHY - e-codes released for new stores before they open
  employees  PULSE.V_HR_EMPLOYEE_MASTER (V2 Parivar HRMS, synced daily ~06:00 IST) at a STORE location; store = HRMS location
  SM         designation SM, BENCH-SM, COMMANDO-SM, STORE MANAGER, TRAINEE STORE MANAGER
  ASM        designation ASM, BENCH-ASM, COMMANDO-ASM, ASSISTANT STORE MANAGER, ASST.STORE MANAGER, ASST. STORE MANAGER
  TD         yesterday (IST) - HRMS is synced each morning for the days before
  JOINING    E-code released = JOINING_DATE: on TD / from the 1st of TD's month to TD / the 90 days up to TD (the Excel's
             TODAY()-90); everyone who joined counts, also if they have left since
  LEFT       status LEFT with LEAVING_DATE in the 90 days up to TD
Zero shows as "-" (the Excel's number format). Every count is summed up the tree (Territory > Zone > Cluster > Store).

ACCESS: HR, EXEC and PLATFORM only (mis.py includes the router with hr_only), like the other HRMS grids.
"""
import collections
import datetime
import time

from .mis_explorer_engine import Explorer, make_reader
from . import rs_hier
from .mis_hr_retail_explorer import hr_only  # noqa: F401  (re-exported for mis.py)

SCH = "V2RETAIL.PULSE"
CFG_TABLE = f"{SCH}.HR_SMASM_GAP_EXP_CONFIG"   # made by the engine on an admin's first save

SM_DESG = ("SM", "BENCH-SM", "COMMANDO-SM", "STORE MANAGER", "TRAINEE STORE MANAGER")
ASM_DESG = ("ASM", "BENCH-ASM", "COMMANDO-ASM", "ASSISTANT STORE MANAGER", "ASST.STORE MANAGER", "ASST. STORE MANAGER")


def _in(vals):
    return ", ".join("'" + v.replace("'", "''") + "'" for v in vals)


_SRC = f"""(
WITH p AS (
  SELECT DATEADD(day, -1, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE) AS TD
),
h AS (
  SELECT UPPER(TRIM(h.ST_CD)) AS ST_CD, h.ST_NM, h.TERRITORY, h.TERRITORY_HEAD, h.ZONE, h.ZONAL_NAME, h.CLUSTER, h.CM_NAME,
         (h.IS_ACTIVE AND h.SITE_TYPE = 'STORE' AND h.TERRITORY IN ('T1', 'T2')) AS IS_OPEN
  FROM V2RETAIL.PULSE.V_ADMIN_HIERARCHY h
  QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(h.ST_CD)) ORDER BY IFF(h.IS_ACTIVE, 0, 1)) = 1
),
st AS (SELECT * FROM h WHERE IS_OPEN),
e AS (
  SELECT UPPER(TRIM(m.LOC_CD)) AS ST_CD, m.LOCATION, m.JOINING_DATE AS JD, m.LEAVING_DATE AS LD, m.STATUS,
         CASE WHEN UPPER(TRIM(m.DESIGNATION)) IN ({_in(SM_DESG)}) THEN 'SM'
              WHEN UPPER(TRIM(m.DESIGNATION)) IN ({_in(ASM_DESG)}) THEN 'ASM' END AS R
  FROM V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER m
  WHERE m.LOC_TYPE = 'STORE' AND NULLIF(TRIM(m.LOC_CD), '') IS NOT NULL
),
agg AS (
  SELECT e.ST_CD, MAX(e.LOCATION) AS LOC_NM,
         COUNT_IF(e.R = 'SM'  AND e.JD = p.TD)                                         AS SM_TD,
         COUNT_IF(e.R = 'SM'  AND e.JD BETWEEN DATE_TRUNC('month', p.TD) AND p.TD)      AS SM_MTD,
         COUNT_IF(e.R = 'SM'  AND e.JD BETWEEN DATEADD(day, -90, p.TD) AND p.TD)        AS SM_L3M,
         COUNT_IF(e.R = 'SM'  AND e.STATUS = 'LEFT' AND e.LD BETWEEN DATEADD(day, -90, p.TD) AND p.TD) AS SM_LEFT_L3M,
         COUNT_IF(e.R = 'ASM' AND e.JD = p.TD)                                         AS ASM_TD,
         COUNT_IF(e.R = 'ASM' AND e.JD BETWEEN DATE_TRUNC('month', p.TD) AND p.TD)      AS ASM_MTD,
         COUNT_IF(e.R = 'ASM' AND e.JD BETWEEN DATEADD(day, -90, p.TD) AND p.TD)        AS ASM_L3M,
         COUNT_IF(e.R = 'ASM' AND e.STATUS = 'LEFT' AND e.LD BETWEEN DATEADD(day, -90, p.TD) AND p.TD) AS ASM_LEFT_L3M
  FROM e CROSS JOIN p
  WHERE e.R IS NOT NULL
  GROUP BY e.ST_CD
),
upd AS (
  SELECT MAX(UPDATED_ON) AS HRMS_UPDATED FROM V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER
)
SELECT st.ST_CD, st.ST_NM, 'ACTIVE' AS ST_STATUS, st.TERRITORY, st.TERRITORY_HEAD, st.ZONE, st.ZONAL_NAME, st.CLUSTER, st.CM_NAME,
       1 AS IS_OPEN,
       COALESCE(a.SM_TD, 0) AS SM_TD, COALESCE(a.SM_MTD, 0) AS SM_MTD, COALESCE(a.SM_L3M, 0) AS SM_L3M,
       COALESCE(a.SM_LEFT_L3M, 0) AS SM_LEFT_L3M,
       COALESCE(a.ASM_TD, 0) AS ASM_TD, COALESCE(a.ASM_MTD, 0) AS ASM_MTD, COALESCE(a.ASM_L3M, 0) AS ASM_L3M,
       COALESCE(a.ASM_LEFT_L3M, 0) AS ASM_LEFT_L3M,
       p.TD AS TD_DATE, upd.HRMS_UPDATED AS LAST_REFRESHED
FROM st CROSS JOIN p CROSS JOIN upd
LEFT JOIN agg a ON a.ST_CD = st.ST_CD
UNION ALL
-- 11-Dec-2026 (V64150, option B): stores that are not open yet / inactive, or not in the hierarchy at all, that have an SM / ASM
-- joining or leaving in the period - e-codes released for new stores (NSO) before opening. Marked in the STORE STATUS column.
SELECT a.ST_CD, COALESCE(h.ST_NM, a.LOC_NM, a.ST_CD) AS ST_NM,
       IFF(h.ST_CD IS NULL, 'NOT IN HIERARCHY', 'INACTIVE / NOT OPEN') AS ST_STATUS,
       COALESCE(NULLIF(h.TERRITORY, ''), 'NOT MAPPED'), h.TERRITORY_HEAD, COALESCE(NULLIF(h.ZONE, ''), 'NOT MAPPED'), h.ZONAL_NAME,
       COALESCE(NULLIF(h.CLUSTER, ''), 'NOT MAPPED'), h.CM_NAME, 0 AS IS_OPEN,
       a.SM_TD, a.SM_MTD, a.SM_L3M, a.SM_LEFT_L3M, a.ASM_TD, a.ASM_MTD, a.ASM_L3M, a.ASM_LEFT_L3M,
       p.TD, upd.HRMS_UPDATED
FROM agg a CROSS JOIN p CROSS JOIN upd
LEFT JOIN h ON h.ST_CD = a.ST_CD
WHERE NOT COALESCE(h.IS_OPEN, FALSE)
  AND a.SM_TD + a.SM_MTD + a.SM_L3M + a.SM_LEFT_L3M + a.ASM_TD + a.ASM_MTD + a.ASM_L3M + a.ASM_LEFT_L3M > 0
) smasm"""

_read, _connect = make_reader("mis-hr-smasm")
_META = {"at": 0.0, "val": None}

B_SMJ, B_ASMJ = "SM JOINING STATUS", "ASM JOINING STATUS"
MEASURES = []


def _m(cid, col, label, band):
    # zero -> blank -> "-" as the Excel's number format #,##0;[Red]-#,##0;"-"
    MEASURES.append({"id": cid, "col": col, "label": label, "kind": "measure", "fmt": "q", "qty": False,
                     "sql": f"NULLIF(SUM({col}), 0)", "band": band, "shown": True})


_m("m_sm_td", "SM_TD", "TD", B_SMJ)
_m("m_sm_mtd", "SM_MTD", "MTD", B_SMJ)
_m("m_sm_l3m", "SM_L3M", "L-3 MONTH", B_SMJ)
_m("m_sm_left", "SM_LEFT_L3M", "LAST 3 MONTH LEFT SM COUNT", None)
_m("m_asm_td", "ASM_TD", "TD", B_ASMJ)
_m("m_asm_mtd", "ASM_MTD", "MTD", B_ASMJ)
_m("m_asm_l3m", "ASM_L3M", "L-3 MONTH", B_ASMJ)
_m("m_asm_left", "ASM_LEFT_L3M", "LAST 3 MONTH LEFT ASM COUNT", None)

DIMS = [("TERRITORY", "TERITORY"), ("TERRITORY_HEAD", "TERITORY HEAD"), ("ZONE", "ZONE"), ("ZONAL_NAME", "ZONAL NAME"),
        ("CLUSTER", "CLUSTER"), ("CM_NAME", "CM NAME"), ("ST_CD", "ST CD"), ("ST_NM", "ST NM"),
        ("ST_STATUS", "STORE STATUS")]   # 11-Dec-2026: ACTIVE / INACTIVE / NOT OPEN / NOT IN HIERARCHY
BASE_COLS = sorted({c["col"] for c in MEASURES} | {d for d, _l in DIMS} | {"TD_DATE", "LAST_REFRESHED", "IS_OPEN"})
LEVELS = collections.OrderedDict([
    ("TERRITORY", ("TERRITORY", "TERRITORY", "TERRITORY_HEAD")), ("ZONE", ("ZONE", "ZONE", "ZONAL_NAME")),
    ("CLUSTER", ("CLUSTER", "CLUSTER", "CM_NAME")), ("ST", ("STORE", "ST_CD", "ST_NM"))])


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"] or c["label"], []).append({"id": c["id"], "label": c["label"], "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(TD_DATE), MAX(LAST_REFRESHED), COUNT(*) FROM {_SRC}")
    td, ref, n = rows[0] if rows else (None, None, 0)
    if isinstance(td, str):
        td = datetime.date.fromisoformat(td[:10])
    ref = str(ref or "")[:10]
    ready = None
    if n and td:
        ready = {"run_id": f"{td}:{ref}", "as_of": str(td), "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n), "requested_by": None, "build_id": f"{td}:{ref}:{int(n)}"}
    l3 = (td - datetime.timedelta(days=90)) if td else None
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "td": td,
           "notices": [f"SM / ASM employee codes released (joined) per store, from V2 Parivar HRMS. TD = {td:%d-%b-%y}, MTD = "
                       f"{td:%b-%y} up to TD, L-3 MONTH and LEFT = {l3:%d-%b-%y} to {td:%d-%b-%y}. SM = SM, BENCH-SM, COMMANDO-SM, "
                       f"STORE MANAGER, TRAINEE STORE MANAGER; ASM = ASM, BENCH-ASM, COMMANDO-ASM, ASSISTANT STORE MANAGER. "
                       f"HRMS updated {ref}."] if ready else []}
    _META.update(at=time.time(), val=val)
    return val


# 14-Dec-2026 (V64150: "use the Retail Operations hierarchy, like the retail app"): territory / zone / cluster and their
# heads from the Retail Ops store hierarchy (see rs_hier); a store not in it shows NOT IN HIERARCHY
RS_SRC = rs_hier.over(_SRC, {"TERRITORY": "TERRITORY", "TERRITORY_HEAD": "TERRITORY_NM", "ZONE": "ZONE", "ZONAL_NAME": "ZM_NM", "CLUSTER": "CLUSTER", "CM_NAME": "CM_NM", "ST_NM": "ST_NM"})


EXP = Explorer(
    key="hrsmasm", prefix="/api/v1/mis/hr-smasm-gap", name="SM-ASM E-Code Release Gap", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: RS_SRC, source_label="PULSE.V_HR_EMPLOYEE_MASTER (HRMS, daily) + store hierarchy",
    levels=LEVELS,
    presets={"store": ["TERRITORY", "ZONE", "CLUSTER", "ST"], "product": ["TERRITORY"]},
    cfg_table=CFG_TABLE,
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_ST": "SUM(IS_OPEN)", "T_NO": "COUNT(*) - SUM(IS_OPEN)", "T_SMM": "SUM(SM_MTD)", "T_SM3": "SUM(SM_L3M)", "T_SML": "SUM(SM_LEFT_L3M)",
              "T_ASMM": "SUM(ASM_MTD)", "T_ASM3": "SUM(ASM_L3M)", "T_ASML": "SUM(ASM_LEFT_L3M)"},   # summed by the engine: numbers only
    grain=["ST_CD"],
    first_dims=DIMS,
    unique_grain=False,
    detail_levels=[],
    level_order={"TERRITORY": "1", "ZONE": "1", "CLUSTER": "1"},
    search=["ST", "ZONE", "TERRITORY", "CLUSTER"], rank_sql="SUM(SM_LEFT_L3M) + SUM(ASM_LEFT_L3M)",
    sort_re=r"^m_sm_left$", file_stem="SM_ASM_ECODE_RELEASE_GAP_REPORT")
_engine_config = EXP.config

# ---- the Excel's look: headings #DAE3F3 (theme accent 5 +80%), Calibri 8 bold centred wrapped, thin borders; cells Calibri 8
# centred (ST NM left); TOTAL rows #E2EFDA and the yellow columns before each block are the page's CSS / P.dividerBefore.
HEAD = {"al": "c", "bg": "#DAE3F3", "fc": "#000000", "b": 1, "wr": 1, "ff": "Calibri", "fs": 8, "bd": "a"}
CELL = {"al": "c", "fc": "#000000", "ff": "Calibri", "fs": 8, "bd": "a"}


STATUS_RULES = [{"t": "text", "op": "is", "v1": "INACTIVE / NOT OPEN", "s": {"bg": "#FCE4D6", "fc": "#000000"}},
                {"t": "text", "op": "is", "v1": "NOT IN HIERARCHY", "s": {"bg": "#F8CBAD", "fc": "#000000"}}]


def _default_formats():
    out = {}
    for d, _l in DIMS:
        out["_d_" + d] = {"head": dict(HEAD), "cell": dict(CELL, **({"al": "l"} if d == "ST_NM" else {}))}
    out["_d_ST_STATUS"]["rules"] = [dict(r) for r in STATUS_RULES]
    for c in MEASURES:
        out[c["id"]] = {"head": dict(HEAD), "cell": dict(CELL), "num": {"dec": 0, "sep": "in", "blank": "dash"}}
    return out


def _band_name(band, td):
    """SM JOINING STATUS / 10-Dec-26 - the Excel's TODAY() row under the block heading, as TD's date."""
    return f"{band} / {td:%d-%b-%y}" if td else band


def _default_layout():
    td = (_META.get("val") or {}).get("td")
    return {"order": ["_d_" + d for d, _l in DIMS] + [c["id"] for c in MEASURES],
            "groups": [{"name": _band_name(B_SMJ, td), "cols": ["m_sm_td", "m_sm_mtd", "m_sm_l3m"]},
                       {"name": _band_name(B_ASMJ, td), "cols": ["m_asm_td", "m_asm_mtd", "m_asm_l3m"]}],
            "frozen": {"_d_" + d: 1 for d, _l in DIMS},
            "widths": {"_d_TERRITORY": 56, "_d_TERRITORY_HEAD": 96, "_d_ZONE": 52, "_d_ZONAL_NAME": 150, "_d_CLUSTER": 66,
                       "_d_CM_NAME": 124, "_d_ST_CD": 68, "_d_ST_NM": 150, "_d_ST_STATUS": 120, "m_sm_td": 66, "m_sm_mtd": 66, "m_sm_l3m": 66,
                       "m_sm_left": 96, "m_asm_td": 66, "m_asm_mtd": 66, "m_asm_l3m": 66, "m_asm_left": 96}}


def _config(refresh=False):
    """Until an admin saves, the Excel's blocks, order and colours are the layout (nothing is written); after a save the
    saved keys win and the Excel's colours fill in under them."""
    _meta()   # TD's date for the block headings
    v = _engine_config(refresh)
    if not v.get("updated_by"):
        v = dict(v, layout=dict(_default_layout(), **(v.get("layout") or {})))
    fm = _default_formats()
    for k, f in (v.get("formats") or {}).items():
        fm[k] = dict(fm.get(k) or {}, **(f or {}))
    return dict(v, formats=fm)


EXP.config = _config
router = EXP.router
