"""GAP-GENDER RATIO as a drill-down tree (10-Dec-2026, V64150: "check this format ... the data we fetch from emp master and BGT seat
master, I need the tree format report of this inside the PAN INDIA SUPPORT detailed gap section"): the MIS explorer page
/mis/hr-gender-ratio - the Retail HR Excel \\retail\\02-RETAIL-SUPPORT\\03-RETAIL HR\\T-1-Z4\\11-YES-NO-REPORT\\GAP GENDER RATIO.xlsx,
one row per store (LOC TYPE STORE), Territory > Zone > Cluster > Store with TOTAL / SUB TOTAL rows, Tree / Detail, Excel download.
Opened from Reports > Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR) > Gap · Detailed (deploy/add_hr_gender_tree.sql).

DATA: V2RETAIL.PULSE.V_HR_GENDER_RATIO (snowflake/hr-seat-gap/05_v_hr_gender_ratio.sql), per store:
  BGT / ACT       HRMS Seat Master (PULSE.HR_SEAT_MASTER): seats minus EXCESS / seats minus VACANT, as the Excel's COUNTIFS
  MALE / FEMALE   employees with STATUS ACTIVE in the employee master (PULSE.V_HR_EMPLOYEE_MASTER) at their employee master location
                  (LOC_CD), punched or not. 31-Dec-2026, V64150: "pick only by active status, the punching doesn't matter" - until
                  then the view's MALE / FEMALE, at the last punch location as the Excel. MALE + FEMALE now = ACT.
joined to PULSE.HR_RETAIL_EXP for the store hierarchy columns (same as HR RETAIL - STORE ONE LINER). Daily (HRMS sync).
RATIO AGAINST BGT: FEMALE% = MAX(MIN(FEMALE / BGT, 100% - MALE%), 0), MALE% = MALE / BGT; RATIO AGAINST ACT: FEMALE / ACT,
MALE / ACT - the Excel's formulas, recomputed on each tree row's totals. Counts only, no names.

ACCESS: HR, EXEC and PLATFORM only (mis.py includes the router with hr_only), like HR RETAIL.
"""
import collections
import time

from .mis_explorer_engine import Explorer, make_reader
from . import rs_hier
from .mis_hr_retail_explorer import hr_only  # noqa: F401  (re-exported for mis.py)

SCH = "V2RETAIL.PULSE"
T_HIER = f"{SCH}.HR_RETAIL_EXP"
T_GENDER = f"{SCH}.V_HR_GENDER_RATIO"
T_EMP = f"{SCH}.V_HR_EMPLOYEE_MASTER"

_read, _connect = make_reader("mis-hr-gender")
_META = {"at": 0.0, "val": None}

# store (Detail view) columns, in the Excel's order
DIMS = [("ST_CD", "ST-CD"), ("ST_NAME", "ST-NAME"), ("STATE", "STATE"), ("STORE_AREA", "STORE AREA"), ("LOC_TYPE", "LOC TYPE"),
        ("RETAIL_HR_NM", "RETAIL_HR_NM"), ("TERRITORY", "TERRIOTORY"), ("TERRITORY_NM", "TERRITORY NM"), ("ZONE", "ZONE"),
        ("ZM_NM", "ZM NM"), ("CLUSTER", "CLUSTER"), ("CM_NAME", "CM_NAME"), ("REGION", "REGION"), ("RM", "RM"),
        ("NEW_ST_OP_MONTH", "NEW ST.OP.MONTH"), ("NEW_ST_OP_DATE", "NEW ST.OP.DATE"), ("ST_STATUS_OLD_NEW", "ST-STATUS OLD/NEW"),
        ("ST_STATUS", "STATUS")]
_HIER_COLS = ", ".join(f"e.{d}" for d, _l in DIMS if d != "STORE_AREA")
SOURCE = (f"(SELECT {_HIER_COLS}, COALESCE(TRY_TO_NUMBER(TO_VARCHAR(e.STORE_AREA)), g.STORE_AREA) AS STORE_AREA, "
          f"COALESCE(g.BGT, 0) AS GR_BGT, COALESCE(g.ACT, 0) AS GR_ACT, COALESCE(m.MALE, 0) AS GR_MALE, "
          f"COALESCE(m.FEMALE, 0) AS GR_FEMALE FROM {T_HIER} e LEFT JOIN {T_GENDER} g ON g.ST_CD = e.ST_CD "
          f"LEFT JOIN (SELECT UPPER(TRIM(LOC_CD)) AS ST_CD, COUNT_IF(LEFT(UPPER(TRIM(GENDER)), 1) = 'M') AS MALE, "
          f"COUNT_IF(LEFT(UPPER(TRIM(GENDER)), 1) = 'F') AS FEMALE FROM {T_EMP} WHERE STATUS = 'ACTIVE' GROUP BY 1) m ON m.ST_CD = e.ST_CD "
          f"WHERE e.LOC_TYPE = 'STORE')")

MEASURES = []


def _m(cid, col, label, band, sql=None, fmt="q"):
    MEASURES.append({"id": cid, "col": col, "label": label, "kind": "measure", "fmt": fmt, "qty": False,
                     "sql": sql or f"SUM({col})", "band": band, "shown": True})


# ---- the Excel's columns, in its order (row 2 headings -> band, row 3 -> label)
_m("g_bgt", "GR_BGT", "BGT", "SEAT MASTER")
_m("g_act", "GR_ACT", "ACT", "SEAT MASTER")
_m("g_male", "GR_MALE", "MALE", "EMP MASTER")
_m("g_female", "GR_FEMALE", "FEMALE", "EMP MASTER")
_B = "RATIO AGAINST BGT"
_m("g_bgt_female_pct", "GR_FEMALE", "FEMALE%", _B, fmt="p",
   sql="COALESCE(GREATEST(LEAST(SUM(GR_FEMALE) / NULLIF(SUM(GR_BGT), 0), 1 - SUM(GR_MALE) / NULLIF(SUM(GR_BGT), 0)), 0), 0) * 100")
_m("g_bgt_male_pct", "GR_MALE", "MALE%", _B, fmt="p", sql="COALESCE(SUM(GR_MALE) * 100 / NULLIF(SUM(GR_BGT), 0), 0)")
_A = "RATIO AGAINST ACT"
_m("g_act_female_pct", "GR_FEMALE", "FEMALE%", _A, fmt="p", sql="COALESCE(SUM(GR_FEMALE) * 100 / NULLIF(SUM(GR_ACT), 0), 0)")
_m("g_act_male_pct", "GR_MALE", "MALE%", _A, fmt="p", sql="COALESCE(SUM(GR_MALE) * 100 / NULLIF(SUM(GR_ACT), 0), 0)")

BASE_COLS = sorted({c["col"] for c in MEASURES} | {"GR_BGT", "GR_ACT"} | {d for d, _l in DIMS})
LEVELS = collections.OrderedDict([
    ("TERRITORY", ("TERRITORY", "TERRITORY", "TERRITORY_NM")), ("ZONE", ("ZONE", "ZONE", "ZM_NM")),
    ("REGION", ("REGION", "REGION", "RM")), ("CLUSTER", ("CLUSTER", "CLUSTER", "CM_NAME")),
    ("ST", ("STORE", "ST_CD", "ST_NAME")), ("STATUS", ("ST STATUS", "ST_STATUS", None)),
    ("OLD_NEW", ("OLD / NEW", "ST_STATUS_OLD_NEW", None)), ("STATE", ("STATE", "STATE", None))])


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": c["label"], "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(r.LAST_REFRESHED), COUNT(*) FROM {T_HIER} r WHERE r.LOC_TYPE = 'STORE'")
    ref, n = rows[0] if rows else (None, 0)
    ref = ref.isoformat() if hasattr(ref, "isoformat") else str(ref or "")
    ready = None
    if n:
        ready = {"run_id": ref, "as_of": ref[:10], "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n), "requested_by": None, "build_id": f"{ref}:{int(n)}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": ["GENDER RATIO GAP REPORT from V2 Parivar HRMS, daily. BGT / ACT = HRMS Seat Master (seats minus excess / seats "
                       "minus vacant); MALE / FEMALE = employees with status ACTIVE in the employee master, at their location there. "
                       "FEMALE% against BGT = MAX(MIN(FEMALE / BGT, 100% - MALE%), 0), as in the Excel."]}
    _META.update(at=time.time(), val=val)
    return val


# 14-Dec-2026 (V64150: "use the Retail Operations hierarchy, like the retail app"): territory / zone / cluster and their
# heads from the Retail Ops store hierarchy (see rs_hier); a store not in it shows NOT IN HIERARCHY
RS_SRC = rs_hier.over(SOURCE, {"TERRITORY": "TERRITORY", "TERRITORY_NM": "TERRITORY_NM", "ZONE": "ZONE", "ZM_NM": "ZM_NM", "REGION": "REGION", "RM": "RM_NM", "CLUSTER": "CLUSTER", "CM_NAME": "CM_NM", "ST_NAME": "ST_NM", "STATE": "STATE"})


EXP = Explorer(
    key="hrgender", prefix="/api/v1/mis/hr-gender-ratio", name="HR Gender Ratio", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: RS_SRC,
    source_label="PULSE.V_HR_GENDER_RATIO (HRMS seat master) + PULSE.V_HR_EMPLOYEE_MASTER (status ACTIVE), daily + PULSE.HR_RETAIL_EXP (hierarchy)",
    levels=LEVELS,
    presets={"store": ["TERRITORY", "ZONE", "CLUSTER", "ST"], "product": ["STATUS", "OLD_NEW", "REGION", "STATE"]},
    cfg_table=f"{SCH}.HR_GENDER_EXP_CONFIG",   # made by the engine on an admin's first save
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_ST": "COUNT(*)", "T_BGT": "SUM(GR_BGT)", "T_ACT": "SUM(GR_ACT)", "T_M": "SUM(GR_MALE)", "T_F": "SUM(GR_FEMALE)"},
    grain=["ST_CD"],
    first_dims=DIMS,
    unique_grain=False,   # ~570 rows: GROUP BY is cheap
    detail_levels=[],
    level_order={"TERRITORY": "1", "ZONE": "1", "REGION": "1", "CLUSTER": "1", "STATUS": "1", "OLD_NEW": "1", "STATE": "1"},
    search=["ST", "ZONE", "TERRITORY", "CLUSTER"], rank_sql="SUM(GR_ACT)",
    sort_re=r"^g_act$", file_stem="GAP_GENDER_RATIO")
_engine_config = EXP.config


def _default_layout():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append(c["id"])
    return {"order": ["_d_" + d for d, _l in DIMS] + [c["id"] for c in MEASURES],
            "groups": [{"name": g, "cols": ids} for g, ids in groups.items()],
            "frozen": {"_d_ST_CD": 1, "_d_ST_NAME": 1}}


def _config(refresh=False):
    """Until an admin saves a layout, the Excel's column order is the layout (nothing is written)."""
    v = _engine_config(refresh)
    if not v.get("updated_by"):
        v = dict(v, layout=dict(_default_layout(), **(v.get("layout") or {})))
    return v


EXP.config = _config
router = EXP.router
