"""LOCAL STAFF BGV GAP REPORT as a tree (14-Dec-2026, V64150: "change the LOCAL STAFF report format to the tree format";
data from the new HRMS candidate tables). The MIS Excel grid /mis/hr-local-bgv, opened from Reports > Retail Support >
01-PAN INDIA SUPPORT > GAP REPORT > LOCAL STAFF BGV GAP REPORT (deploy/add_hr_local_bgv_tree.sql puts it in the place of the
flat master hr-local-staff-bgv-gap-report).

Columns, as the flat report (mst.master hr-local-staff-bgv-gap-report):
  STORE          ST-CD, ST-NM, ACT OP-MONTH, ACT OP-DT, STATE, LOC TYPE, AREA, TERITORY, TERITORY HEAD, ZONE, ZONAL NAME,
                 CLUSTER, CM NAME, ST TYPE
  SEAT           BGT, ACT (HRMS Seat Master)
  UPLOADED       TTL UPLOADED
  LP (AUDIT)     APPROVED, REJECTED, PENDING, PENDING <=2 DAYS, PENDING >2 DAYS
  CM             APPROVED, REJECTED, PENDING, PENDING <=2 DAYS, PENDING >2 DAYS
  HR             REJECTED, PENDING, PENDING <=2 DAYS, PENDING >2 DAYS
  TOTAL PENDING  TTL PENDING, TTL PENDING >2 DAYS
Tree Territory > Zone > Cluster > Store; the flat report's ZONE / TERRITORY / GRAND TOTAL rows are the tree's own sub-totals.

LOGIC - the flat report's Snowflake view PULSE.V_HR_LOCAL_STAFF_BGV_STORE, unchanged:
  candidates  the HRMS Candidate List: candidates still in approval (not approved at all three of LP, CM and HR); job
              applicants (IsApplicant, no store) and deleted rows left out. Status 1 Approved, 2 Rejected, 4 Pending.
  LP          AuditApprovalStatus. CM pending counts only LP-approved candidates, HR pending only CM-approved.
  ageing      hours pending up to the last sync: LP from the upload, CM from LP approval, HR from CM approval; <=2 DAYS = <=48 h.
  rows        every STORE location of the seat master plus every location with a candidate. Locations that are not stores
              (DC / HO / ... in the seat master) and candidates without a store sit under TERITORY "NON STORE".

DATA (read straight from Snowflake; the source below is a sub-query, no view of its own):
  BRONZE.HRMS_CANDIDATE + HRMS_CANDIDATE_APPROVAL + HRMS_LOCATION_MASTER (daily HRMS sync, from 14-Dec-2026; before, a one-time
  10-Dec pull PULSE.HR_LOCAL_STAFF_BGV_RAW), PULSE.HR_SEAT_MASTER (BGT / ACT), GOLD.HR_HIER_STORE (hierarchy).
  DATA AS OF = the last successful sync of HRMS_CANDIDATE_APPROVAL (BRONZE.HRMS_SYNC_LOG).

ACCESS: HR, EXEC and PLATFORM only (mis.py includes the router with hr_only), like the other HRMS grids.
"""
import collections
import datetime
import time

from .mis_explorer_engine import Explorer, make_reader
from . import rs_hier
from .mis_hr_retail_explorer import hr_only  # noqa: F401  (re-exported for mis.py)

SCH = "V2RETAIL.PULSE"
BRZ = "V2RETAIL.BRONZE"
CFG_TABLE = f"{SCH}.HR_LOCAL_BGV_EXP_CONFIG"   # made by the engine on an admin's first save

_SRC = f"""(
WITH sync AS (
  SELECT MAX(LOG_TS) AS LOADED FROM {BRZ}.HRMS_SYNC_LOG
  WHERE TARGET_TABLE = 'HRMS_CANDIDATE_APPROVAL' AND STATUS = 'SUCCESS'
),
c AS (
  SELECT COALESCE(NULLIF(UPPER(TRIM(l."STCode")), ''), 'NO STORE') AS ST_CD, l."LocationName" AS CAND_ST_NAME,
         a."AuditApprovalStatus" AS LP, a."ClusterManagerApprovalStatus" AS CM, a."HRApprovalStatus" AS HR,
         IFF(a."AuditApprovalStatus" = 4, DATEDIFF('second', a."CreatedOn", s.LOADED) / 3600, NULL)                  AS LP_H,
         IFF(a."ClusterManagerApprovalStatus" = 4, DATEDIFF('second', a."AuditApprovedOn", s.LOADED) / 3600, NULL)     AS CM_H,
         IFF(a."HRApprovalStatus" = 4, DATEDIFF('second', a."ClusterManagerApprovedOn", s.LOADED) / 3600, NULL)       AS HR_H
  FROM {BRZ}.HRMS_CANDIDATE k
  JOIN {BRZ}.HRMS_CANDIDATE_APPROVAL a ON a."CandidateId" = k."Id"
  LEFT JOIN {BRZ}.HRMS_LOCATION_MASTER l ON l."LocationId" = TRY_TO_NUMBER(k."LOCATION")
  CROSS JOIN sync s
  WHERE COALESCE(k."IsApplicant", FALSE) = FALSE AND COALESCE(k."IsDeleted", FALSE) = FALSE
    AND NOT (a."AuditApprovalStatus" = 1 AND a."ClusterManagerApprovalStatus" = 1 AND a."HRApprovalStatus" = 1)
),
agg AS (
  SELECT ST_CD, MAX(CAND_ST_NAME) AS CAND_ST_NAME, COUNT(*) AS UPLOADED,
         COUNT_IF(LP = 1) AS LP_APPROVED, COUNT_IF(LP = 2) AS LP_REJECTED, COUNT_IF(LP = 4) AS LP_PENDING,
         COUNT_IF(LP = 4 AND COALESCE(LP_H, 0) <= 48) AS LP_PEND_LE_2D, COUNT_IF(LP = 4 AND LP_H > 48) AS LP_PEND_GT_2D,
         COUNT_IF(CM = 1) AS CM_APPROVED, COUNT_IF(CM = 2) AS CM_REJECTED, COUNT_IF(CM = 4 AND LP = 1) AS CM_PENDING,
         COUNT_IF(CM = 4 AND LP = 1 AND COALESCE(CM_H, 0) <= 48) AS CM_PEND_LE_2D,
         COUNT_IF(CM = 4 AND LP = 1 AND CM_H > 48) AS CM_PEND_GT_2D,
         COUNT_IF(HR = 2) AS HR_REJECTED, COUNT_IF(HR = 4 AND CM = 1) AS HR_PENDING,
         COUNT_IF(HR = 4 AND CM = 1 AND COALESCE(HR_H, 0) <= 48) AS HR_PEND_LE_2D,
         COUNT_IF(HR = 4 AND CM = 1 AND HR_H > 48) AS HR_PEND_GT_2D
  FROM c GROUP BY ST_CD
),
seat AS (
  SELECT UPPER(TRIM(ST_CODE)) AS ST_CD, MAX(LOC_TYPE) AS LOC_TYPE, MAX(LOCATION) AS LOCATION, MAX(STATE) AS STATE,
         SUM(BGT) AS BGT, SUM(ACT) AS ACT
  FROM {SCH}.HR_SEAT_MASTER GROUP BY 1
),
loc AS (
  SELECT ST_CD FROM seat WHERE LOC_TYPE = 'STORE'
  UNION SELECT ST_CD FROM agg
),
z AS (
  SELECT l.ST_CD,
         COALESCE(h.ST_NM, s.LOCATION, a.CAND_ST_NAME, IFF(l.ST_CD = 'NO STORE', 'STORE NOT MAPPED IN HRMS', NULL)) AS ST_NAME,
         TO_CHAR(h.ST_OP_DT, 'Mon-YY') AS OP_MONTH, h.ST_OP_DT AS OP_DT, UPPER(COALESCE(h.STATE, s.STATE)) AS STATE,
         COALESCE(s.LOC_TYPE, IFF(l.ST_CD = 'NO STORE', 'NO STORE', 'OTHER')) AS LOC_TYPE, h.AREA_SQFT AS AREA,
         h.TERRITORY AS H_TERRITORY, h.TERRITORY_HEAD AS TERRITORY_NM, h.ZONE AS H_ZONE, h.ZM_NM, h.CLUSTER AS H_CLUSTER,
         h.CM_NM, h.ST_STATUS,
         COALESCE(s.BGT, 0) AS BGT, COALESCE(s.ACT, 0) AS ACT, COALESCE(a.UPLOADED, 0) AS UPLOADED,
         COALESCE(a.LP_APPROVED, 0) AS LP_APPROVED, COALESCE(a.LP_REJECTED, 0) AS LP_REJECTED,
         COALESCE(a.LP_PENDING, 0) AS LP_PENDING, COALESCE(a.LP_PEND_LE_2D, 0) AS LP_PEND_LE_2D,
         COALESCE(a.LP_PEND_GT_2D, 0) AS LP_PEND_GT_2D,
         COALESCE(a.CM_APPROVED, 0) AS CM_APPROVED, COALESCE(a.CM_REJECTED, 0) AS CM_REJECTED,
         COALESCE(a.CM_PENDING, 0) AS CM_PENDING, COALESCE(a.CM_PEND_LE_2D, 0) AS CM_PEND_LE_2D,
         COALESCE(a.CM_PEND_GT_2D, 0) AS CM_PEND_GT_2D,
         COALESCE(a.HR_REJECTED, 0) AS HR_REJECTED, COALESCE(a.HR_PENDING, 0) AS HR_PENDING,
         COALESCE(a.HR_PEND_LE_2D, 0) AS HR_PEND_LE_2D, COALESCE(a.HR_PEND_GT_2D, 0) AS HR_PEND_GT_2D
  FROM loc l
  LEFT JOIN seat s ON s.ST_CD = l.ST_CD
  LEFT JOIN agg a ON a.ST_CD = l.ST_CD
  LEFT JOIN V2RETAIL.GOLD.HR_HIER_STORE h ON h.ST_CD = l.ST_CD
)
SELECT z.* EXCLUDE (H_TERRITORY, H_ZONE, H_CLUSTER),
       IFF(z.LOC_TYPE = 'STORE', COALESCE(NULLIF(z.H_TERRITORY, ''), 'NOT MAPPED'), 'NON STORE') AS TERRITORY,
       IFF(z.LOC_TYPE = 'STORE', COALESCE(NULLIF(z.H_ZONE, ''), 'NOT MAPPED'), z.LOC_TYPE) AS ZONE,
       IFF(z.LOC_TYPE = 'STORE', COALESCE(NULLIF(z.H_CLUSTER, ''), 'NOT MAPPED'), z.LOC_TYPE) AS CLUSTER,
       IFF(z.LOC_TYPE = 'STORE', 1, 0) AS STORES,
       z.LP_PENDING + z.CM_PENDING + z.HR_PENDING AS TTL_PENDING,
       z.LP_PEND_GT_2D + z.CM_PEND_GT_2D + z.HR_PEND_GT_2D AS TTL_PEND_GT_2D,
       sync.LOADED AS LAST_REFRESHED, sync.LOADED::DATE AS TD_DATE
FROM z CROSS JOIN sync
) lbgv"""

_read, _connect = make_reader("mis-hr-local-bgv")
_META = {"at": 0.0, "val": None}

B_SEAT, B_UP, B_LP, B_CM, B_HR, B_TP = "SEAT", "UPLOADED", "LP (AUDIT)", "CM (CLUSTER MANAGER)", "HR", "TOTAL PENDING"
MEASURES = []


def _m(cid, col, label, band):
    # zero -> blank -> "-" as the flat report's Excel
    MEASURES.append({"id": cid, "col": col, "label": label, "kind": "measure", "fmt": "q", "qty": False,
                     "sql": f"NULLIF(SUM({col}), 0)", "band": band, "shown": True})


_m("m_bgt", "BGT", "BGT", B_SEAT)
_m("m_act", "ACT", "ACT", B_SEAT)
_m("m_up", "UPLOADED", "TTL UPLOADED", B_UP)
for _p, _b in (("LP", B_LP), ("CM", B_CM)):
    _m(f"m_{_p.lower()}_app", f"{_p}_APPROVED", "APPROVED", _b)
    _m(f"m_{_p.lower()}_rej", f"{_p}_REJECTED", "REJECTED", _b)
    _m(f"m_{_p.lower()}_pend", f"{_p}_PENDING", "PENDING", _b)
    _m(f"m_{_p.lower()}_le2", f"{_p}_PEND_LE_2D", "PENDING <=2 DAYS", _b)
    _m(f"m_{_p.lower()}_gt2", f"{_p}_PEND_GT_2D", "PENDING >2 DAYS", _b)
_m("m_hr_rej", "HR_REJECTED", "REJECTED", B_HR)
_m("m_hr_pend", "HR_PENDING", "PENDING", B_HR)
_m("m_hr_le2", "HR_PEND_LE_2D", "PENDING <=2 DAYS", B_HR)
_m("m_hr_gt2", "HR_PEND_GT_2D", "PENDING >2 DAYS", B_HR)
_m("m_ttl_pend", "TTL_PENDING", "TTL PENDING", B_TP)
_m("m_ttl_gt2", "TTL_PEND_GT_2D", "TTL PENDING >2 DAYS", B_TP)

# the flat report's columns and labels
DIMS = [("ST_CD", "ST-CD"), ("ST_NAME", "ST-NM"), ("OP_MONTH", "ACT OP-MONTH"), ("OP_DT", "ACT OP-DT"), ("STATE", "STATE"),
        ("LOC_TYPE", "LOC TYPE"), ("AREA", "AREA"), ("TERRITORY", "TERITORY"), ("TERRITORY_NM", "TERITORY HEAD"),
        ("ZONE", "ZONE"), ("ZM_NM", "ZONAL NAME"), ("CLUSTER", "CLUSTER"), ("CM_NM", "CM NAME"), ("ST_STATUS", "ST TYPE")]
BASE_COLS = sorted({c["col"] for c in MEASURES} | {d for d, _l in DIMS} | {"TD_DATE", "LAST_REFRESHED", "STORES"})
LEVELS = collections.OrderedDict([
    ("TERRITORY", ("TERRITORY", "TERRITORY", "TERRITORY_NM")), ("ZONE", ("ZONE", "ZONE", "ZM_NM")),
    ("CLUSTER", ("CLUSTER", "CLUSTER", "CM_NM")), ("ST", ("STORE", "ST_CD", "ST_NAME"))])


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
           "notices": [f"DATA AS OF {ref} IST (daily HRMS sync). HRMS Candidate List: candidates still in LP / CM / HR approval. "
                       f"CM pending counts only LP-approved candidates, HR pending only CM-approved; ageing = hours pending up to "
                       f"the sync (<=2 DAYS = <=48 h). BGT / ACT = HRMS Seat Master. Locations that are not stores and "
                       f"candidates without a store are under TERITORY NON STORE."] if ready else []}
    _META.update(at=time.time(), val=val)
    return val


# 14-Dec-2026 (V64150: "use the Retail Operations hierarchy, like the retail app"): territory / zone / cluster and their
# heads from the Retail Ops store hierarchy (see rs_hier); a store not in it shows NOT IN HIERARCHY
RS_SRC = rs_hier.over(_SRC, {"TERRITORY": "TERRITORY", "TERRITORY_NM": "TERRITORY_NM", "ZONE": "ZONE", "ZM_NM": "ZM_NM", "CLUSTER": "CLUSTER", "CM_NM": "CM_NM", "ST_NAME": "ST_NM", "STATE": "STATE"}, keep_own="x.LOC_TYPE <> 'STORE'")


EXP = Explorer(
    key="hrlbgv", prefix="/api/v1/mis/hr-local-bgv", name="Local Staff BGV Gap Report", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: RS_SRC,
    source_label="BRONZE.HRMS_CANDIDATE + HRMS_CANDIDATE_APPROVAL (daily HRMS sync) + PULSE.HR_SEAT_MASTER + GOLD.HR_HIER_STORE",
    levels=LEVELS,
    presets={"store": ["TERRITORY", "ZONE", "CLUSTER", "ST"], "product": ["TERRITORY"]},
    cfg_table=CFG_TABLE,
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_ST": "SUM(STORES)", "T_UP": "SUM(UPLOADED)", "T_LP": "SUM(LP_PENDING)", "T_CM": "SUM(CM_PENDING)",
              "T_HR": "SUM(HR_PENDING)", "T_TP": "SUM(TTL_PENDING)", "T_GT2": "SUM(TTL_PEND_GT_2D)"},
    grain=["ST_CD"],
    first_dims=DIMS,
    unique_grain=False,
    detail_levels=[],
    level_order={"TERRITORY": "1", "ZONE": "1", "CLUSTER": "1"},
    search=["ST", "ZONE", "TERRITORY", "CLUSTER"], rank_sql="SUM(TTL_PENDING)",
    sort_re=r"^m_ttl_pend$", file_stem="LOCAL_STAFF_BGV_GAP_REPORT")
_engine_config = EXP.config

# Excel look as the other Retail HR gap grids: headings #DAE3F3, Calibri 8, thin borders; names left
HEAD = {"al": "c", "bg": "#DAE3F3", "fc": "#000000", "b": 1, "wr": 1, "ff": "Calibri", "fs": 8, "bd": "a"}
CELL = {"al": "c", "fc": "#000000", "ff": "Calibri", "fs": 8, "bd": "a"}
LEFT = ("ST_NAME", "TERRITORY_NM", "ZM_NM", "CM_NM")
GT2 = {"m_lp_gt2", "m_cm_gt2", "m_hr_gt2", "m_ttl_gt2"}   # pending > 2 days in red, as a warning


def _default_formats():
    out = {}
    for d, _l in DIMS:
        out["_d_" + d] = {"head": dict(HEAD), "cell": dict(CELL, **({"al": "l"} if d in LEFT else {}))}
    for c in MEASURES:
        out[c["id"]] = {"head": dict(HEAD), "cell": dict(CELL, **({"fc": "#C00000", "b": 1} if c["id"] in GT2 else {})),
                        "num": {"dec": 0, "sep": "in", "blank": "dash"}}
    return out


def _default_layout():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append(c["id"])
    w = {"_d_ST_CD": 60, "_d_ST_NAME": 150, "_d_OP_MONTH": 64, "_d_OP_DT": 76, "_d_STATE": 96, "_d_LOC_TYPE": 60,
         "_d_AREA": 56, "_d_TERRITORY": 64, "_d_TERRITORY_NM": 110, "_d_ZONE": 52, "_d_ZM_NM": 110, "_d_CLUSTER": 76,
         "_d_CM_NM": 120, "_d_ST_STATUS": 70}
    w.update({c["id"]: (78 if "DAYS" in c["label"] or c["id"] in ("m_up", "m_ttl_pend") else 64) for c in MEASURES})
    return {"order": ["_d_" + d for d, _l in DIMS] + [c["id"] for c in MEASURES],
            "groups": [{"name": b, "cols": cols} for b, cols in groups.items()],
            "frozen": {"_d_ST_CD": 1, "_d_ST_NAME": 1},
            "widths": w}


def _config(refresh=False):
    """Until an admin saves, the report's blocks, order and colours are the layout (nothing is written); after a save the
    saved keys win and the default colours fill in under them."""
    v = _engine_config(refresh)
    if not v.get("updated_by"):
        v = dict(v, layout=dict(_default_layout(), **(v.get("layout") or {})))
    fm = _default_formats()
    for k, f in (v.get("formats") or {}).items():
        fm[k] = dict(fm.get(k) or {}, **(f or {}))
    return dict(v, formats=fm)


EXP.config = _config
router = EXP.router
