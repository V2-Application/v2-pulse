"""HIERARCHY TRACKER - MANPOWER PLAN (ALL STORES) as a drill-down tree (10-Dec-2026, V64150: "I need this report in tree format
like the ST-MJ Explorer"): the MIS explorer page /mis/hr-manpower-plan - Territory > Zone > Cluster > Store with TOTAL / SUB
TOTAL rows, Tree / Detail views, filters, Excel download. Same numbers as the dynamic report 4d58b3fe (sheet MANPOWER
PLAN-FINAL-1 of HIERARCHY_TRACKER_UPDATED.xlsx), which stays as it is.

DATA: V2RETAIL.PULSE.V_HR_HIER_MANPOWER_PLAN - one row per store (~500), plain view over GOLD.HR_HIER_MANPOWER_PLAN, refreshed
10:45 and 16:45 IST by GOLD.TASK_HR_HIER_MP_REFRESH. BGT by the Excel sheet's formulas, ACT = HR active staff, EXCESS = ACT - BGT,
AS PER SEAT BGT = HR seat master. Sale in Rs lakhs. No salary / cost columns. Every column is summed up the tree except PSF
(3-month avg sale x 1,00,000 / area of the group) and ACT / NEW BGT %.

ACCESS: HR, EXEC and PLATFORM only (mis.py includes the router with hr_only), like HR RETAIL.
"""
import collections
import time

from .mis_explorer_engine import Explorer, make_reader
from . import rs_hier
from .mis_hr_retail_explorer import hr_only  # noqa: F401  (re-exported for mis.py)

SCH = "V2RETAIL.PULSE"
T_DATA = f"{SCH}.V_HR_HIER_MANPOWER_PLAN"

_read, _connect = make_reader("mis-hr-manpower")
_META = {"at": 0.0, "val": None}

MEASURES = []


def _m(col, label, band, sql=None, fmt="q"):
    MEASURES.append({"id": "m_" + col.lower(), "col": col, "label": label, "kind": "measure", "fmt": fmt, "qty": False,
                     "sql": sql or f"SUM({col})", "band": band, "shown": True})


# ---- the Excel's blocks, in its order
_m("ST_CNT", "STORES", "STORE", sql="COUNT(*)")
_m("AREA_SQFT", "AREA", "STORE")
_m("PSF", "PSF", "STORE", sql="SUM(MIN_SALE_TGT_L) * 100000 / NULLIF(SUM(AREA_SQFT), 0)", fmt="x")
_SALE = "SALE (Rs L)"
for col, label in [("LM1_SALE_L", "M-1"), ("LM2_SALE_L", "M-2"), ("LM3_SALE_L", "M-3"), ("SALE_TGT_DIFF_L", "DIFF"),
                   ("AVG3_TGT_L", "3 MNTH TGT AVG"), ("AVG3_SALE_L", "3 MONTHS AVG SALE"), ("MIN_SALE_TGT_L", "MIN SALE & TGT")]:
    _m(col, label, _SALE, fmt="x")
ROLES = [("BENCH_SM", "BENCH-SM"), ("SM", "SM"), ("BENCH_ASM", "BENCH-ASM"), ("ASM", "ASM"), ("FM", "FM"), ("COMMANDO", "COMMANDO TEAM"),
         ("HC", "HEAD CASHIER"), ("DCH", "DC HEAD"), ("LP", "LP"), ("ELEC", "ELECTRICIAN"), ("INTERNAL", "INTERNAL"),
         ("DCE", "DC EXECUTIVE"), ("LOBM", "LOBM"), ("CASHIER", "CASHIER"), ("TW", "TINNY/WINNY - LOBM"), ("HK", "HK"), ("SG", "SG")]
for key, band in ROLES:
    if key == "LOBM":
        _m("LOBM_BGT", "BGT", band, fmt="x")
        _m("LOBM_NAPS_ACT", "NAPS ACT", band)
        _m("LOBM_V2_ACT", "V2 PAYROLL ACT", band)
        _m("LOBM_TTL_ACT", "TTL ACT", band)
        _m("LOBM_SH_EX", "SH/EX", band, fmt="x")
    else:
        _m(key + "_BGT", "BGT", band, fmt="x")
        _m(key + "_ACT", "ACT", band)
        _m(key + "_EXCESS", "EXCESS", band, fmt="x")
_GT = "GRAND TOTAL"
_m("NEW_BGT", "NEW BGT", _GT, fmt="x")
_m("TTL_ACT", "ACT", _GT)
_m("TTL_EXCESS", "EXCESS", _GT, fmt="x")
MEASURES.append({"id": "m_fill_pct", "col": "TTL_ACT", "label": "ACT / NEW BGT %", "kind": "measure", "fmt": "p", "qty": False,
                 "sql": "SUM(TTL_ACT) * 100 / NULLIF(SUM(NEW_BGT), 0)", "band": _GT, "shown": True})
_m("SEAT_BGT", "AS PER SEAT BGT", _GT)
_m("SEAT_VS_NEW_DIFF", "SEAT BGT - NEW BGT", _GT, fmt="x")
_m("OTHER_ACT", "OTHER ACT", _GT)
_IN = "FORMULA INPUTS"
_m("BGT_GND", "BGT GND", _IN, fmt="x")
_m("ASP", "ASP (Rs)", _IN, sql="AVG(ASP)", fmt="x")
_m("DCE_DAY_QTY", "SCAN QTY / DAY", _IN, fmt="x")
_m("CSH_AVG_DAY_REQ", "CASHIER AVG DAY REQ", _IN, fmt="x")
_m("CSH_MAX_DAY_REQ", "CASHIER MAX DAY REQ", _IN, fmt="x")

# store (Detail view) columns, in the Excel's order
DIMS = [("ST_CD", "ST-CD"), ("ST_NM", "ST-NAME"), ("TERRITORY", "TERRITORY"), ("TERRITORY_HEAD", "T_NM"), ("ZONE", "ZONE"),
        ("ZM_NM", "ZM_NM"), ("DISP_TYPE", "ST DISP TYPE"), ("CLUSTER", "CLUSTER"), ("CM_NM", "CM_NM"), ("ST_STATUS", "OPENING STATUS"),
        ("MOU_DT", "ST-MOU DATE"), ("ST_OP_DT", "ST-OP DATE"), ("STATE", "STATE"), ("CITY", "CITY"), ("OLD_NEW", "OLD / NEW")]
BASE_COLS = sorted({c["col"] for c in MEASURES} | {d for d, _l in DIMS} | {"MIN_SALE_TGT_L", "LAST_REFRESHED"})
LEVELS = collections.OrderedDict([
    ("TERRITORY", ("TERRITORY", "TERRITORY", "TERRITORY_HEAD")), ("ZONE", ("ZONE", "ZONE", "ZM_NM")),
    ("CLUSTER", ("CLUSTER", "CLUSTER", "CM_NM")), ("STATE", ("STATE", "STATE", None)),
    ("ST", ("STORE", "ST_CD", "ST_NM")), ("STATUS", ("OPENING STATUS", "ST_STATUS", None)),
    ("DISP", ("ST DISP TYPE", "DISP_TYPE", None)), ("OLD_NEW", ("OLD / NEW", "OLD_NEW", None))])


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": c["label"], "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(LAST_REFRESHED), COUNT(*) FROM {T_DATA}")
    ref, n = rows[0] if rows else (None, 0)
    ref = str(ref or "")
    ready = None
    if n:
        ready = {"run_id": ref, "as_of": ref[:11], "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n), "requested_by": None, "build_id": f"{ref}:{int(n)}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": [f"HIERARCHY TRACKER - MANPOWER PLAN-FINAL-1, all stores. BGT by the Excel sheet's formulas, ACT = HR active staff, "
                       f"EXCESS = ACT - BGT, AS PER SEAT BGT = HR seat master. Sale in Rs lakhs. Refreshed {ref} (10:45 and 16:45 IST)."]}
    _META.update(at=time.time(), val=val)
    return val


# 14-Dec-2026 (V64150: "use the Retail Operations hierarchy, like the retail app"): territory / zone / cluster and their
# heads from the Retail Ops store hierarchy (see rs_hier); a store not in it shows NOT IN HIERARCHY
RS_SRC = rs_hier.over(T_DATA, {"TERRITORY": "TERRITORY", "TERRITORY_HEAD": "TERRITORY_NM", "ZONE": "ZONE", "ZM_NM": "ZM_NM", "CLUSTER": "CLUSTER", "CM_NM": "CM_NM", "ST_NM": "ST_NM", "STATE": "STATE"})


EXP = Explorer(
    key="hrmanpower", prefix="/api/v1/mis/hr-manpower-plan", name="HR Manpower Plan", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: RS_SRC, source_label="PULSE.V_HR_HIER_MANPOWER_PLAN (HRMS + sale, 10:45 / 16:45 IST)",
    levels=LEVELS,
    presets={"store": ["TERRITORY", "ZONE", "STATUS", "OLD_NEW", "CLUSTER", "ST"],   # 16-Dec-2026: zone / territory split by store status
             "product": ["STATUS", "DISP", "OLD_NEW", "STATE"]},
    cfg_table=f"{SCH}.HR_MANPOWER_EXP_CONFIG",   # made by the engine on an admin's first save
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_ST": "COUNT(*)", "T_BGT": "SUM(NEW_BGT)", "T_ACT": "SUM(TTL_ACT)", "T_SEAT": "SUM(SEAT_BGT)",
              "T_EXC": "SUM(TTL_EXCESS)"},
    grain=["ST_CD"],
    first_dims=DIMS,
    unique_grain=False,   # ~500 rows: GROUP BY is cheap, and STORES (COUNT(*)) needs it
    detail_levels=[],
    level_order={"TERRITORY": "1", "ZONE": "1", "CLUSTER": "1", "STATE": "1", "STATUS": "1", "DISP": "1", "OLD_NEW": "1"},
    search=["ST", "ZONE", "TERRITORY", "CLUSTER"], rank_sql="SUM(TTL_ACT)",
    sort_re=r"^m_ttl_act$", file_stem="HR_MANPOWER_PLAN")
_engine_config = EXP.config


def _default_layout():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append(c["id"])
    return {"order": ["_d_" + d for d, _l in DIMS] + [c["id"] for c in MEASURES],
            "groups": [{"name": g, "cols": ids} for g, ids in groups.items()],
            "frozen": {"_d_ST_CD": 1, "_d_ST_NM": 1}}


def _config(refresh=False):
    """Until an admin saves a layout, the Excel's blocks and column order are the layout (nothing is written)."""
    v = _engine_config(refresh)
    if not v.get("updated_by"):
        v = dict(v, layout=dict(_default_layout(), **(v.get("layout") or {})))
    return v


EXP.config = _config
router = EXP.router
