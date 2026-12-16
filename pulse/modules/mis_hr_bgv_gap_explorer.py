"""BGV BGT VS ACT REPORT REVIEW (14-Dec-2026, V64150: the Retail HR Excel
\\\\retail\\02-RETAIL-SUPPORT\\03-RETAIL HR\\T-1-Z4\\11-YES-NO-REPORT\\2026-12\\14\\BGV_BGT_VS_ACT_REPORT_REVIEW (2).xlsx, sheet GAP REPORT -
"I need this format; tree report inside 01-PAN INDIA SUPPORT under the GAP REPORT folder"): the MIS Excel grid /mis/hr-bgv-gap,
opened from Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT (deploy/add_hr_bgv_gap.sql).

Columns, as the Excel:
  STORE & HIERARCHY   S.N., ST-CD, ST-NAME, STATE, STORE AREA, LOC TYPE, RETAIL HR, TERRITORY, TERRITORY NM, ZONE, ZM NM, CLUSTER,
                      CM NAME, NEW ST. OP. MONTH, NEW ST. OP. DATE, ST STATUS
  TD (Report Date)    UPLOAD, APPROVED, REJECTED, PENDING
  MTD                 UPLOAD, APPROVED, REJECTED, PENDING
  MTD PENDING AT      LP, CLUSTER, HR
  GAP REVIEW          BGT, ACT, GAP, ACH %, STATUS, RCA (auto), ATR (auto)
The Excel's REMARK column is typed by hand, so it is not here; its "ACT Basis" switch is fixed at its default, Final.

LOGIC - the Excel's own formulas (sheet GAP REPORT / DATA), with one correction:
  UPLOAD      candidates whose documents were uploaded on TD / from the 1st of TD's month to TD (upload date, not approval date)
  final status (ACT Basis = Final): Status Approved = APPROVED; Rejected at any stage (Status, LP, Cluster, HR) = REJECTED; else
              PENDING. REJECTED / PENDING count uploads of the period with that status.
  APPROVED    HRMS employees who JOINED the store on TD / this month (employee master, date of joining) - the Excel counts its
              EmployeeDetails sheet here, not the candidate list.
  PENDING AT  the period's pending candidates by the first stage still pending: LP, then Cluster, then HR.
  BGT         the month's uploads not rejected at any stage (Status, LP, Cluster, HR).
  ACT         MTD APPROVED, as the Excel's LOGIC sheet says ("ACT = MTD Approved"). CORRECTION: the Excel's ACT formula counts
              joinings on TODAY()-3 only (one day, 3 days before the file is opened), which does not match its own BGT period.
  GAP         BGT - ACT;  ACH % = ACT / BGT
  STATUS      CLOSED (store closed) / NO BGT (BGT 0) / SHORT (GAP > 0) / EXCESS (GAP < 0) / ACHIEVED
  RCA (auto)  - (closed) / No BGV upload in MTD / Approval pending / High rejection (MTD rejected > MTD approved) /
              Low upload vs BGT (GAP > 0) / No issue
  ATR (auto)  Store to upload documents / "LP to clear n; Cluster to clear n; HR to clear n" / Check reject reason & re-upload /
              HR to push more uploads / -
  The Excel also counts a mobile + store only once (its latest entry); the Snowflake copy of the Candidate List carries no
  mobile numbers, so every upload counts.

DATA (read straight from Snowflake; the source below is a sub-query, no view of its own):
  stores      PULSE.HR_RETAIL_EXP - the HR RETAIL one-liner's store list and hierarchy (refreshed daily). ST STATUS = ACTIVE /
              CLOSED / UPC. Candidates with no store code, or at a location outside the list, are extra rows (ST STATUS NO
              STORE CODE / NOT IN STORE LIST) so the totals hold every candidate.
  candidates  BRONZE.HRMS_CANDIDATE + BRONZE.HRMS_CANDIDATE_APPROVAL (daily HRMS sync, from 14-Dec-2026; replaced the one-time
              10-Dec snapshot PULSE.HR_LOCAL_STAFF_BGV_RAW). Upload date = the approval row's CreatedOn; LP = AuditApprovalStatus,
              Cluster = ClusterManagerApprovalStatus, HR = HRApprovalStatus (1 Approved, 2 Rejected, 4 Pending); store =
              LOCATION -> HRMS_LOCATION_MASTER.STCode. Every candidate counts, also those already approved at every stage (the
              Candidate List screen hides those); job applicants (IsApplicant, no store) and deleted rows are left out.
  joinings    PULSE.V_HR_EMPLOYEE_MASTER (HRMS, synced daily) - JOINING_DATE at LOC_CD.
  TD          the Excel's Report Date: yesterday, and never later than the day before the last successful candidate sync
              (BRONZE.HRMS_SYNC_LOG).
Zero shows as "-" (the Excel's number format). Every count is summed up the tree (Territory > Zone > Cluster > Store).

ACCESS: HR, EXEC and PLATFORM only (mis.py includes the router with hr_only), like the other HRMS grids.
"""
import collections
import datetime
import time

from .mis_explorer_engine import Explorer, make_reader
from .mis_hr_retail_explorer import hr_only  # noqa: F401  (re-exported for mis.py)

SCH = "V2RETAIL.PULSE"
BRZ = "V2RETAIL.BRONZE"
CFG_TABLE = f"{SCH}.HR_BGV_GAP_EXP_CONFIG"   # made by the engine on an admin's first save
CAND = f"{BRZ}.HRMS_CANDIDATE"               # HRMS candidates (daily HRMS sync, from 14-Dec-2026)
APPR = f"{BRZ}.HRMS_CANDIDATE_APPROVAL"      # their LP (audit) / Cluster / HR approvals, one row per candidate

_SRC = f"""(
WITH p AS (
  SELECT LEAST(DATEADD(day, -1, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE),
               DATEADD(day, -1, COALESCE(MAX(LOG_TS)::DATE, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE))) AS TD,
         MAX(LOG_TS) AS LOADED
  FROM {BRZ}.HRMS_SYNC_LOG
  WHERE TARGET_TABLE = 'HRMS_CANDIDATE_APPROVAL' AND STATUS = 'SUCCESS'
),
c AS (
  SELECT COALESCE(NULLIF(UPPER(TRIM(l."STCode")), ''), 'NO STORE') AS ST_CD, l."LocationName" AS LOC_NM, a."CreatedOn"::DATE AS UP,
         CASE WHEN k."StatusId" = 1 THEN 'A'
              WHEN 2 IN (k."StatusId", a."AuditApprovalStatus", a."ClusterManagerApprovalStatus", a."HRApprovalStatus") THEN 'R'
              ELSE 'P' END AS F,
         CASE WHEN a."AuditApprovalStatus" = 4 THEN 'LP' WHEN a."ClusterManagerApprovalStatus" = 4 THEN 'CL' ELSE 'HR' END AS AT,
         IFF(2 IN (k."StatusId", a."AuditApprovalStatus", a."ClusterManagerApprovalStatus", a."HRApprovalStatus"), 0, 1) AS NOT_REJ
  FROM {CAND} k
  JOIN {APPR} a ON a."CandidateId" = k."Id"
  LEFT JOIN {BRZ}.HRMS_LOCATION_MASTER l ON l."LocationId" = TRY_TO_NUMBER(k."LOCATION")
  WHERE COALESCE(k."IsApplicant", FALSE) = FALSE AND COALESCE(k."IsDeleted", FALSE) = FALSE
    AND a."CreatedOn" >= (SELECT DATE_TRUNC('month', TD) FROM p)
),
cagg AS (
  SELECT c.ST_CD, MAX(c.LOC_NM) AS LOC_NM,
         COUNT_IF(c.UP = p.TD)                    AS TD_UP,
         COUNT_IF(c.UP = p.TD AND c.F = 'R')      AS TD_REJ,
         COUNT_IF(c.UP = p.TD AND c.F = 'P')      AS TD_PEND,
         COUNT_IF(c.UP >= DATE_TRUNC('month', p.TD) AND c.UP <= p.TD)                              AS MTD_UP,
         COUNT_IF(c.UP >= DATE_TRUNC('month', p.TD) AND c.UP <= p.TD AND c.F = 'R')                AS MTD_REJ,
         COUNT_IF(c.UP >= DATE_TRUNC('month', p.TD) AND c.UP <= p.TD AND c.F = 'P')                AS MTD_PEND,
         COUNT_IF(c.UP >= DATE_TRUNC('month', p.TD) AND c.UP <= p.TD AND c.F = 'P' AND c.AT = 'LP') AS PA_LP,
         COUNT_IF(c.UP >= DATE_TRUNC('month', p.TD) AND c.UP <= p.TD AND c.F = 'P' AND c.AT = 'CL') AS PA_CL,
         COUNT_IF(c.UP >= DATE_TRUNC('month', p.TD) AND c.UP <= p.TD AND c.F = 'P' AND c.AT = 'HR') AS PA_HR,
         COUNT_IF(c.UP >= DATE_TRUNC('month', p.TD) AND c.UP <= p.TD AND c.NOT_REJ = 1)            AS BGT
  FROM c CROSS JOIN p
  GROUP BY c.ST_CD
),
jagg AS (
  SELECT UPPER(TRIM(m.LOC_CD)) AS ST_CD,
         COUNT_IF(m.JOINING_DATE = p.TD)                                                 AS TD_APP,
         COUNT_IF(m.JOINING_DATE >= DATE_TRUNC('month', p.TD) AND m.JOINING_DATE <= p.TD) AS MTD_APP
  FROM {SCH}.V_HR_EMPLOYEE_MASTER m CROSS JOIN p
  WHERE NULLIF(TRIM(m.LOC_CD), '') IS NOT NULL AND m.JOINING_DATE >= DATE_TRUNC('month', p.TD) AND m.JOINING_DATE <= p.TD
  GROUP BY 1
),
s AS (
  SELECT ROW_SEQ, UPPER(TRIM(ST_CD)) AS ST_CD, ST_NAME, STATE, STORE_AREA, LOC_TYPE, RETAIL_HR_NM,
         COALESCE(NULLIF(TERRITORY, ''), 'NOT MAPPED') AS TERRITORY, TERRITORY_NM,
         COALESCE(NULLIF(ZONE, ''), 'NOT MAPPED') AS ZONE, ZM_NM,
         COALESCE(NULLIF(CLUSTER, ''), 'NOT MAPPED') AS CLUSTER, CM_NAME, NEW_ST_OP_MONTH, NEW_ST_OP_DATE,
         CASE UPPER(ST_STATUS) WHEN 'ACTIVE' THEN 'ACTIVE' WHEN 'CLOSED' THEN 'CLOSED' WHEN 'UPCOMING' THEN 'UPC'
              ELSE UPPER(COALESCE(ST_STATUS_OLD_NEW, ST_STATUS)) END AS ST_STATUS
  FROM {SCH}.HR_RETAIL_EXP
),
r AS (
  SELECT s.ROW_SEQ AS S_N, s.ST_CD, s.ST_NAME, s.STATE, s.STORE_AREA, s.LOC_TYPE, s.RETAIL_HR_NM, s.TERRITORY, s.TERRITORY_NM,
         s.ZONE, s.ZM_NM, s.CLUSTER, s.CM_NAME, s.NEW_ST_OP_MONTH, s.NEW_ST_OP_DATE, s.ST_STATUS,
         a.TD_UP, j.TD_APP, a.TD_REJ, a.TD_PEND, a.MTD_UP, j.MTD_APP, a.MTD_REJ, a.MTD_PEND, a.PA_LP, a.PA_CL, a.PA_HR, a.BGT
  FROM s LEFT JOIN cagg a ON a.ST_CD = s.ST_CD LEFT JOIN jagg j ON j.ST_CD = s.ST_CD
  UNION ALL
  -- candidates with no store code, or at a location outside the store list, that uploaded in the month: their own rows
  SELECT NULL, a.ST_CD, IFF(a.ST_CD = 'NO STORE', 'STORE NOT MAPPED IN HRMS', COALESCE(a.LOC_NM, a.ST_CD)), NULL, NULL, NULL, NULL,
         'NOT MAPPED', NULL, 'NOT MAPPED', NULL, 'NOT MAPPED', NULL, NULL, NULL,
         IFF(a.ST_CD = 'NO STORE', 'NO STORE CODE', 'NOT IN STORE LIST'),
         a.TD_UP, j.TD_APP, a.TD_REJ, a.TD_PEND, a.MTD_UP, j.MTD_APP, a.MTD_REJ, a.MTD_PEND, a.PA_LP, a.PA_CL, a.PA_HR, a.BGT
  FROM cagg a LEFT JOIN jagg j ON j.ST_CD = a.ST_CD
  WHERE a.ST_CD NOT IN (SELECT ST_CD FROM s) AND a.MTD_UP > 0
),
z AS (
  SELECT r.* EXCLUDE (TD_UP, TD_APP, TD_REJ, TD_PEND, MTD_UP, MTD_APP, MTD_REJ, MTD_PEND, PA_LP, PA_CL, PA_HR, BGT),
         COALESCE(TD_UP, 0) AS TD_UP, COALESCE(TD_APP, 0) AS TD_APP, COALESCE(TD_REJ, 0) AS TD_REJ, COALESCE(TD_PEND, 0) AS TD_PEND,
         COALESCE(MTD_UP, 0) AS MTD_UP, COALESCE(MTD_APP, 0) AS MTD_APP, COALESCE(MTD_REJ, 0) AS MTD_REJ,
         COALESCE(MTD_PEND, 0) AS MTD_PEND, COALESCE(PA_LP, 0) AS PA_LP, COALESCE(PA_CL, 0) AS PA_CL, COALESCE(PA_HR, 0) AS PA_HR,
         COALESCE(BGT, 0) AS BGT, COALESCE(MTD_APP, 0) AS ACT
  FROM r
)
SELECT z.*, z.BGT - z.ACT AS GAP, IFF(z.ST_STATUS = 'CLOSED', 0, 1) AS IS_OPEN,
       CASE WHEN z.ST_STATUS = 'CLOSED' THEN 'CLOSED' WHEN z.BGT = 0 THEN 'NO BGT'
            WHEN z.BGT - z.ACT > 0 THEN 'SHORT' WHEN z.BGT - z.ACT < 0 THEN 'EXCESS' ELSE 'ACHIEVED' END AS GAP_STATUS,
       CASE WHEN z.ST_STATUS = 'CLOSED' THEN '-' WHEN z.MTD_UP = 0 THEN 'No BGV upload in MTD'
            WHEN z.MTD_PEND > 0 THEN 'Approval pending' WHEN z.MTD_REJ > z.MTD_APP THEN 'High rejection'
            WHEN z.BGT - z.ACT > 0 THEN 'Low upload vs BGT' ELSE 'No issue' END AS RCA,
       CASE WHEN z.ST_STATUS = 'CLOSED' THEN '-' WHEN z.MTD_UP = 0 THEN 'Store to upload documents'
            WHEN z.MTD_PEND > 0 THEN NULLIF(RTRIM(IFF(z.PA_LP > 0, 'LP to clear ' || z.PA_LP || '; ', '') ||
                                                  IFF(z.PA_CL > 0, 'Cluster to clear ' || z.PA_CL || '; ', '') ||
                                                  IFF(z.PA_HR > 0, 'HR to clear ' || z.PA_HR, ''), '; '), '')
            WHEN z.MTD_REJ > z.MTD_APP THEN 'Check reject reason & re-upload'
            WHEN z.BGT - z.ACT > 0 THEN 'HR to push more uploads' ELSE '-' END AS ATR,
       p.TD AS TD_DATE, p.LOADED AS LAST_REFRESHED
FROM z CROSS JOIN p
) bgv"""

_read, _connect = make_reader("mis-hr-bgv")
_META = {"at": 0.0, "val": None}

B_TD, B_MTD, B_PA, B_GR = "TD", "MTD", "MTD PENDING AT", "GAP REVIEW"
MEASURES = []


def _m(cid, col, label, band, sql=None, fmt="q"):
    # zero -> blank -> "-" as the Excel's number format
    MEASURES.append({"id": cid, "col": col, "label": label, "kind": "measure", "fmt": fmt, "qty": False,
                     "sql": sql or f"NULLIF(SUM({col}), 0)", "band": band, "shown": True})


_m("m_td_up", "TD_UP", "UPLOAD", B_TD)
_m("m_td_app", "TD_APP", "APPROVED", B_TD)
_m("m_td_rej", "TD_REJ", "REJECTED", B_TD)
_m("m_td_pend", "TD_PEND", "PENDING", B_TD)
_m("m_mtd_up", "MTD_UP", "UPLOAD", B_MTD)
_m("m_mtd_app", "MTD_APP", "APPROVED", B_MTD)
_m("m_mtd_rej", "MTD_REJ", "REJECTED", B_MTD)
_m("m_mtd_pend", "MTD_PEND", "PENDING", B_MTD)
_m("m_pa_lp", "PA_LP", "LP", B_PA)
_m("m_pa_cl", "PA_CL", "CLUSTER", B_PA)
_m("m_pa_hr", "PA_HR", "HR", B_PA)
_m("m_bgt", "BGT", "BGT", B_GR)
_m("m_act", "ACT", "ACT", B_GR)
_m("m_gap", "GAP", "GAP", B_GR, sql="NULLIF(SUM(BGT) - SUM(ACT), 0)")
_m("m_ach", "ACT", "ACH %", B_GR, sql="SUM(ACT) * 100 / NULLIF(SUM(BGT), 0)", fmt="p")

# the Excel's columns A..P, then its GAP REVIEW text columns (store rows only)
DIMS = [("S_N", "S.N."), ("ST_CD", "ST-CD"), ("ST_NAME", "ST-NAME"), ("STATE", "STATE"), ("STORE_AREA", "STORE AREA"),
        ("LOC_TYPE", "LOC TYPE"), ("RETAIL_HR_NM", "RETAIL HR"), ("TERRITORY", "TERRITORY"), ("TERRITORY_NM", "TERRITORY NM"),
        ("ZONE", "ZONE"), ("ZM_NM", "ZM NM"), ("CLUSTER", "CLUSTER"), ("CM_NAME", "CM NAME"),
        ("NEW_ST_OP_MONTH", "NEW ST. OP. MONTH"), ("NEW_ST_OP_DATE", "NEW ST. OP. DATE"), ("ST_STATUS", "ST STATUS"),
        ("GAP_STATUS", "STATUS"), ("RCA", "RCA (auto)"), ("ATR", "ATR (auto)")]
TAIL = ("GAP_STATUS", "RCA", "ATR")
BASE_COLS = sorted({c["col"] for c in MEASURES} | {d for d, _l in DIMS} | {"TD_DATE", "LAST_REFRESHED", "IS_OPEN"})
LEVELS = collections.OrderedDict([
    ("TERRITORY", ("TERRITORY", "TERRITORY", "TERRITORY_NM")), ("ZONE", ("ZONE", "ZONE", "ZM_NM")),
    ("CLUSTER", ("CLUSTER", "CLUSTER", "CM_NAME")), ("ST", ("STORE", "ST_CD", "ST_NAME"))])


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
    ref = str(ref or "")[:16]
    ready = None
    if n and td:
        ready = {"run_id": f"{td}:{ref}", "as_of": str(td), "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n), "requested_by": None, "build_id": f"{td}:{ref}:{int(n)}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "td": td,
           "notices": [f"Report Date (TD) {td:%d-%b-%y}, MTD {td.replace(day=1):%d-%b-%y} to {td:%d-%b-%y}. UPLOAD / REJECTED / "
                       f"PENDING / PENDING AT = V2 Parivar HRMS Candidate List by upload date (final status: Approved, Rejected "
                       f"at any stage, else Pending); APPROVED = HRMS employees who joined the store; BGT = the month's uploads "
                       f"not rejected; ACT = MTD APPROVED. Candidates from the daily HRMS sync, last synced {ref} IST."]
                       if ready else []}
    _META.update(at=time.time(), val=val)
    return val


# 16-Dec-2026 (V64150: "move BGV BGT vs ACT to the hierarchy"): the Retail Ops store hierarchy, as every Retail Support report
# (rs_hier.over) - territory / zone / cluster codes and head names from the retail app; a store outside it, and the candidates with no
# store code or outside the store list, are left out (only stores with a proper hierarchy); non-store locations (HO / DC) keep theirs.
from . import rs_hier  # noqa: E402
RS_SRC = rs_hier.over(_SRC, {"TERRITORY": "TERRITORY", "TERRITORY_NM": "TERRITORY_NM", "ZONE": "ZONE", "ZM_NM": "ZM_NM",
                             "CLUSTER": "CLUSTER", "CM_NAME": "CM_NM", "ST_NAME": "ST_NM", "STATE": "STATE"},
                      keep_own="x.LOC_TYPE <> 'STORE'")

EXP = Explorer(
    key="hrbgv", prefix="/api/v1/mis/hr-bgv-gap", name="BGV BGT vs ACT Report Review", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: RS_SRC,
    source_label="BRONZE.HRMS_CANDIDATE + HRMS_CANDIDATE_APPROVAL (daily HRMS sync) + PULSE.V_HR_EMPLOYEE_MASTER + PULSE.HR_RETAIL_EXP",
    levels=LEVELS,
    presets={"store": ["TERRITORY", "ZONE", "CLUSTER", "ST"], "product": ["TERRITORY"]},
    cfg_table=CFG_TABLE,
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_ST": "SUM(IS_OPEN)", "T_MU": "SUM(MTD_UP)", "T_MA": "SUM(MTD_APP)", "T_MR": "SUM(MTD_REJ)",
              "T_MP": "SUM(MTD_PEND)", "T_BGT": "SUM(BGT)", "T_GAP": "SUM(GAP)"},   # summed by the engine: numbers only
    grain=["ST_CD"],
    first_dims=DIMS,
    unique_grain=False,
    detail_levels=[],
    level_order={"TERRITORY": "1", "ZONE": "1", "CLUSTER": "1"},
    search=["ST", "ZONE", "TERRITORY", "CLUSTER"], rank_sql="SUM(GAP)",
    sort_re=r"^m_gap$", file_stem="BGV_BGT_VS_ACT_REPORT_REVIEW")
_engine_config = EXP.config

# ---- the Excel's look: headings #DAE3F3, Calibri 8 bold centred wrapped, thin borders; cells Calibri 8 centred (names left);
# TOTAL rows #E2EFDA and the yellow columns before each block are the page's CSS / P.dividerBefore.
HEAD = {"al": "c", "bg": "#DAE3F3", "fc": "#000000", "b": 1, "wr": 1, "ff": "Calibri", "fs": 8, "bd": "a"}
CELL = {"al": "c", "fc": "#000000", "ff": "Calibri", "fs": 8, "bd": "a"}
LEFT = ("ST_NAME", "RETAIL_HR_NM", "TERRITORY_NM", "ZM_NM", "CM_NAME", "RCA", "ATR")

ST_RULES = [{"t": "text", "op": "is", "v1": "CLOSED", "s": {"bg": "#D9D9D9", "fc": "#000000"}},
            {"t": "text", "op": "is", "v1": "UPC", "s": {"bg": "#FFF2CC", "fc": "#000000"}},
            {"t": "text", "op": "is", "v1": "NOT IN STORE LIST", "s": {"bg": "#FCE4D6", "fc": "#000000"}},
            {"t": "text", "op": "is", "v1": "NO STORE CODE", "s": {"bg": "#F8CBAD", "fc": "#000000"}}]
GAP_RULES = [{"t": "text", "op": "is", "v1": "SHORT", "s": {"bg": "#FFC7CE", "fc": "#9C0006"}},
             {"t": "text", "op": "is", "v1": "EXCESS", "s": {"bg": "#FFEB9C", "fc": "#9C5700"}},
             {"t": "text", "op": "is", "v1": "ACHIEVED", "s": {"bg": "#C6EFCE", "fc": "#006100"}}]


def _default_formats():
    out = {}
    for d, _l in DIMS:
        out["_d_" + d] = {"head": dict(HEAD), "cell": dict(CELL, **({"al": "l"} if d in LEFT else {}))}
    out["_d_ST_STATUS"]["rules"] = [dict(r) for r in ST_RULES]
    out["_d_GAP_STATUS"]["rules"] = [dict(r) for r in GAP_RULES]
    for c in MEASURES:
        out[c["id"]] = {"head": dict(HEAD), "cell": dict(CELL),
                        "num": {"dec": 0, "sep": "in", "blank": "dash"} if c["fmt"] == "q" else {"dec": 0, "blank": "dash"}}
    return out


def _bands(td):
    """The Excel's block headings, with the Report Date: TD (Report Date) / 13-Dec-26, MTD / 01-Dec-26 TO 13-Dec-26."""
    if not td:
        return {B_TD: "TD (Report Date)", B_MTD: "MTD", B_PA: B_PA, B_GR: B_GR}
    return {B_TD: f"TD (Report Date) / {td:%d-%b-%y}", B_MTD: f"MTD / {td.replace(day=1):%d-%b-%y} TO {td:%d-%b-%y}",
            B_PA: B_PA, B_GR: B_GR}


def _default_layout():
    td = (_META.get("val") or {}).get("td")
    names = _bands(td)
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append(c["id"])
    groups[B_GR] += ["_d_" + d for d in TAIL]
    w = {"_d_S_N": 44, "_d_ST_CD": 60, "_d_ST_NAME": 150, "_d_STATE": 96, "_d_STORE_AREA": 60, "_d_LOC_TYPE": 60,
         "_d_RETAIL_HR_NM": 120, "_d_TERRITORY": 64, "_d_TERRITORY_NM": 110, "_d_ZONE": 52, "_d_ZM_NM": 110, "_d_CLUSTER": 76,
         "_d_CM_NAME": 120, "_d_NEW_ST_OP_MONTH": 70, "_d_NEW_ST_OP_DATE": 78, "_d_ST_STATUS": 96,
         "_d_GAP_STATUS": 80, "_d_RCA": 150, "_d_ATR": 200}
    w.update({c["id"]: 64 for c in MEASURES})
    return {"order": ["_d_" + d for d, _l in DIMS if d not in TAIL] + [c["id"] for c in MEASURES] + ["_d_" + d for d in TAIL],
            "groups": [{"name": names[b], "cols": cols} for b, cols in groups.items()],
            "frozen": {"_d_S_N": 1, "_d_ST_CD": 1, "_d_ST_NAME": 1},
            "widths": w}


def _config(refresh=False):
    """Until an admin saves, the Excel's blocks, order and colours are the layout (nothing is written); after a save the
    saved keys win and the Excel's colours fill in under them."""
    _meta()   # the Report Date for the block headings
    v = _engine_config(refresh)
    if not v.get("updated_by"):
        v = dict(v, layout=dict(_default_layout(), **(v.get("layout") or {})))
    fm = _default_formats()
    for k, f in (v.get("formats") or {}).items():
        fm[k] = dict(fm.get(k) or {}, **(f or {}))
    return dict(v, formats=fm)


EXP.config = _config
router = EXP.router
