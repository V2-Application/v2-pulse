"""SEAT BGT VS ACT MANPOWER - GAP REPORT as an MIS Excel grid (11-Dec-2026, Pinku: "this report convert theme same like the
PO pend wise report theme, everything with colour match"): /mis/hr-seat-gap, in the look of the T&A - GRC PEND PO WISE grid
(/mis/tna-grc-explorer): Calibri 8 pt, thin black grid lines, light-blue band row, #DDEBF7 headings with the key columns
yellow #FFFF00, white cells with black text, peach TOTAL / SUB TOTAL rows, Excel filter row, freeze, Presets, Tree / Detail,
Excel download. The data and columns are the master hr-seat-bgt-vs-act's (deploy/add_hr_seat_bgt_gap.sql): one row per store.

DATA: V2RETAIL.PULSE.V_HR_SEAT_BGT_VS_ACT (snowflake/hr-seat-gap/) over PULSE.HR_RETAIL_EXP (HRMS, 07:45 and 13:45 IST).
Every count includes the NAPS designations. Counts sum up the tree; S.N. is the store's serial, blank on TOTAL / SUB TOTAL and tree rows.

ACCESS: HR, EXEC and PLATFORM only (mis.py includes the router with hr_only), like the other HR grids.
"""
import collections
import time

from .mis_explorer_engine import Explorer, make_reader
from . import rs_hier
from .mis_hr_retail_explorer import hr_only  # noqa: F401  (re-exported for mis.py)

SCH = "V2RETAIL.PULSE"
T_DATA = f"{SCH}.V_HR_SEAT_BGT_VS_ACT"

_read, _connect = make_reader("mis-hr-seat-gap")
_META = {"at": 0.0, "val": None}

B_ST, B_MP = "STORE DETAILS", "SEAT BGT VS ACT MANPOWER"

# (id, view column, label, sql, fmt) in the master's order
MEASURES = [{"id": cid, "col": col, "label": lab, "kind": "measure", "fmt": "q", "qty": False, "sql": sql, "shown": True}
            for cid, col, lab, sql in [
                ("x_bgt", "BGT_SEAT_MASTER", "BGT AS PER SEAT BGT-MASTER", "SUM(BGT_SEAT_MASTER)"),
                ("x_act", "TTL_EMP_ACT", "TTL EMP ACT.", "SUM(TTL_EMP_ACT)"),
                ("x_vac", "TTL_EMP_VACANT", "TTL EMP VACANT", "SUM(TTL_EMP_VACANT)"),
                ("x_exc", "TTL_EXCESS_DESG_EMP", "TTL EXCESS DESG EMP", "SUM(TTL_EXCESS_DESG_EMP)"),
                ("x_wrd", "WRONG_DEPT_UPDATED", "WRONG DEPARTMENT UPDATED", "SUM(WRONG_DEPT_UPDATED)"),
                ("x_avl", "TTL_EMP_AVAILABLE", "TTL EMP AVAILABLE", "SUM(TTL_EMP_AVAILABLE)"),
                ("x_se", "TTL_MNPR_SHORT_EXCESS", "TTL MNPR SHORT/EXCESS", "SUM(TTL_MNPR_SHORT_EXCESS)")]]
SN = {"id": "x_sn", "col": "S_N", "label": "S.N.", "kind": "measure", "fmt": "q", "qty": False, "sql": "IFF(COUNT(*) = 1, MIN(S_N), NULL)", "shown": True}
ALL_M = [SN] + MEASURES

# store columns, as the master (STORE AREA is text there: shown as typed, not summed)
DIMS = [("ST_CD", "ST-CD"), ("ST_NM", "ST-NAME"), ("STATE", "STATE"), ("STORE_AREA", "STORE AREA"), ("LOC_TYPE", "LOC TYPE"),
        ("TERRITORY", "TERRITORY"), ("ZONE", "ZONE"), ("ZM_NM", "ZM NM"), ("CLUSTER", "CLUSTER"), ("CM_NAME", "CM_NAME"),
        ("REGION", "REGION"), ("RM", "RM"), ("NEW_ST_OP_MONTH", "NEW ST.OP.MONTH"), ("NEW_ST_OP_DATE", "NEW ST.OP.DATE"),
        ("ST_STATUS", "ST-STATUS"), ("OLD_NEW", "OLD/NEW")]
BASE_COLS = sorted({c["col"] for c in ALL_M} | {d for d, _l in DIMS} | {"LAST_REFRESHED"})
LEVELS = collections.OrderedDict([
    ("TERRITORY", ("TERRITORY", "TERRITORY", None)), ("ZONE", ("ZONE", "ZONE", "ZM_NM")),
    ("CLUSTER", ("CLUSTER", "CLUSTER", "CM_NAME")), ("REGION", ("REGION", "REGION", None)), ("STATE", ("STATE", "STATE", None)),
    ("ST", ("STORE", "ST_CD", "ST_NM")), ("STATUS", ("ST-STATUS", "ST_STATUS", None)), ("OLD_NEW", ("OLD/NEW", "OLD_NEW", None)),
    ("LOC_TYPE", ("LOC TYPE", "LOC_TYPE", None))])


def _catalogue():
    gl = [{"group": B_ST, "cols": [{"id": SN["id"], "label": SN["label"], "fmt": "q", "sql": SN["sql"]}]},
          {"group": B_MP, "cols": [{"id": c["id"], "label": c["label"], "fmt": c["fmt"], "sql": c["sql"]} for c in MEASURES]}]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(LAST_REFRESHED), COUNT(*) FROM {T_DATA}")
    ref, n = rows[0] if rows else (None, 0)
    ref = str(ref or "")[:16]   # 2026-12-11 07:45
    ready = None
    if n:
        ready = {"run_id": ref, "as_of": ref[:10], "status": "OK", "started_at": None, "finished_at": ref, "rows": int(n),
                 "requested_by": None, "build_id": f"{ref}:{int(n)}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": [f"Store-wise seat budget vs actual manpower from V2 Parivar HRMS (NAPS included): BGT = active seats in the "
                       f"seat budget master, ACT = active employees, VACANT / EXCESS per designation, AVAILABLE = ACT - wrong "
                       f"department, SHORT/EXCESS = ACT - BGT. HRMS updated {ref} (07:45 and 13:45 IST)."] if n else []}
    _META.update(at=time.time(), val=val)
    return val


# 14-Dec-2026 (V64150: "use the Retail Operations hierarchy, like the retail app"): territory / zone / cluster and their
# heads from the Retail Ops store hierarchy (see rs_hier); a store not in it shows NOT IN HIERARCHY
RS_SRC = rs_hier.over(T_DATA, {"TERRITORY": "TERRITORY", "ZONE": "ZONE", "ZM_NM": "ZM_NM", "REGION": "REGION", "RM": "RM_NM", "CLUSTER": "CLUSTER", "CM_NAME": "CM_NM", "ST_NM": "ST_NM", "STATE": "STATE"}, keep_own="x.LOC_TYPE <> 'STORE'")


EXP = Explorer(
    key="hrseatgap", prefix="/api/v1/mis/hr-seat-gap", name="HR Seat BGT vs ACT Gap", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: RS_SRC, source_label="PULSE.V_HR_SEAT_BGT_VS_ACT (HRMS, 07:45 / 13:45 IST)",
    levels=LEVELS,
    presets={"store": ["TERRITORY", "ZONE", "CLUSTER", "ST"], "product": ["STATUS", "OLD_NEW", "LOC_TYPE"]},
    cfg_table=f"{SCH}.HR_SEAT_GAP_EXP_CONFIG",   # made by the engine on an admin's first save
    default_cols=[c["id"] for c in ALL_M],
    tile_sql={"T_ST": "COUNT(*)", "T_BGT": "SUM(BGT_SEAT_MASTER)", "T_ACT": "SUM(TTL_EMP_ACT)", "T_VAC": "SUM(TTL_EMP_VACANT)",
              "T_EXC": "SUM(TTL_EXCESS_DESG_EMP)", "T_WRD": "SUM(WRONG_DEPT_UPDATED)", "T_SE": "SUM(TTL_MNPR_SHORT_EXCESS)"},
    grain=["ST_CD"],
    first_dims=DIMS,
    unique_grain=False,   # ~600 rows: GROUP BY is cheap
    detail_levels=[],
    level_order={"TERRITORY": "1", "ZONE": "1", "CLUSTER": "1", "REGION": "1", "STATE": "1", "STATUS": "1", "OLD_NEW": "1",
                 "LOC_TYPE": "1"},
    search=["ST", "ZONE", "TERRITORY", "CLUSTER"], rank_sql="SUM(BGT_SEAT_MASTER)",
    sort_re=r"^x_sn$", file_stem="SEAT_BGT_VS_ACT_MANPOWER_GAP")
_engine_config = EXP.config

# ---- the T&A - GRC PEND PO WISE look (colours read from /mis/tna-grc-explorer's config on 11-Dec-2026): headings #DDEBF7,
# black, centred, wrapping; key columns' headings yellow #FFFF00; cells white with black text. The band row, TOTAL / SUB TOTAL
# (peach #FCE4D6, navy text), Calibri 8 pt and the black grid lines are the grid's own (engine) look, as on the GRC grid.
_HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "wr": 1}
_YEL = dict(_HEAD, bg="#FFFF00")
_CELL = {"bg": "#FFFFFF", "fc": "#000000"}
YELLOW = {"_d_ST_CD", "_d_ST_NM", "_d_ST_STATUS", "x_bgt", "x_act", "x_se"}
NEG_RED = {"t": "cell", "op": "lt", "v1": 0, "s": {"fc": "#FF0000", "b": 1}}   # short (ACT below BGT) in red
# column folds ([+] / [-], folded at first - page P.oclDefault): the hierarchy names and the new-store opening columns
# 11-Dec-2026 (Pinku: "add collapsible column"): as the GRC PEND PO WISE grid, every band keeps its yellow key columns (and the
# store's place) open and folds the rest behind [+] - STORE DETAILS: STORE AREA / LOC TYPE, the ZM / CM / REGION / RM names,
# the new-store opening columns and OLD/NEW; SEAT BGT VS ACT: VACANT, EXCESS, WRONG DEPARTMENT and AVAILABLE (BGT, ACT and
# SHORT/EXCESS stay open). Each run of folded columns is its own [+].
OUTLINE = ["_d_STORE_AREA", "_d_LOC_TYPE", "_d_ZM_NM", "_d_CM_NAME", "_d_REGION", "_d_RM", "_d_NEW_ST_OP_MONTH", "_d_NEW_ST_OP_DATE",
           "_d_OLD_NEW", "x_vac", "x_exc", "x_wrd", "x_avl"]


def _default_formats():
    out = {}
    for d, _l in DIMS:
        k = "_d_" + d
        out[k] = {"head": dict(_YEL if k in YELLOW else _HEAD), "cell": dict(_CELL, **({"al": "c"} if d not in ("ST_NM",) else {}))}
    for c in ALL_M:
        k = c["id"]
        f = {"head": dict(_YEL if k in YELLOW else _HEAD), "cell": dict(_CELL), "num": {"dec": 0, "sep": "in"}}
        if k == "x_sn":
            f["cell"]["al"] = "c"
            f["num"] = {"dec": 0}
        if k == "x_se":
            f["rules"] = [dict(NEG_RED)]
        out[k] = f
    return out


def _default_layout():
    return {"order": ["x_sn"] + ["_d_" + d for d, _l in DIMS] + [c["id"] for c in MEASURES],
            "groups": [{"name": B_ST, "cols": ["x_sn"] + ["_d_" + d for d, _l in DIMS]},
                       {"name": B_MP, "cols": [c["id"] for c in MEASURES]}],
            "frozen": {"x_sn": 1, "_d_ST_CD": 1, "_d_ST_NM": 1},
            "outline": {k: 1 for k in OUTLINE}}


def _config(refresh=False):
    """Until an admin saves a layout, the master's order, bands and folds are the layout (nothing is written); the GRC PEND
    colours fill in under each column's saved format (saved keys win)."""
    v = _engine_config(refresh)
    dflt = _default_layout()
    if not v.get("updated_by"):
        v = dict(v, layout=dict(dflt, **(v.get("layout") or {})))
    if not (v.get("layout") or {}).get("outline"):
        v = dict(v, layout=dict(v.get("layout") or {}, outline=dict(dflt["outline"])))
    fm = _default_formats()
    for k, f in (v.get("formats") or {}).items():
        fm[k] = dict(fm.get(k) or {}, **(f or {}))
    return dict(v, formats=fm)


EXP.config = _config
router = EXP.router
