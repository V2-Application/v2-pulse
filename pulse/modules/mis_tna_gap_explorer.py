"""T&A GAP REPORT - FUNCTION WISE (28-Nov-2026, Pinku: "same like T&A - GRC PEND PO WISE grid"): the Excel
'TNA - GAP REPORT PARAMETER FOR ALL COMPANY' on the MIS explorer page (same engine and Excel grid as the T&A GRC PEND PO
WISE explorer: block headings with Excel [+] outline, TOTAL / SUB TOTAL, filter row, frozen columns, Excel download).

DATA: V2RETAIL.PULSE.V_BI_TNA_GAP_PARAM (plain select of PULSE.TNA_GAP_PARAM, built from the GRC pending master
GOLD.TNA_GRC_PEND_PO_WISE_XL latest snapshot by PULSE.SP_BUILD_TNA_GAP_PARAM). Rows: ROW_TYPE DETAIL = PO line x broken gap
parameter (a degree-range row of the Excel), XL_TTL = one copy per PO line as its parameter's TTL row, XL_NA = the 8
parameters the GRC pending master cannot fill. The V2Pulse report 92ae0cc5 reads the same view.

DETAIL VIEW = the Excel rows: one row per ROW_ORD (parameter x degree range, TTL first), S.NO .. STD DEGREE only on the TTL
row (blank on range rows, as in the Excel). COUNT = POs, QTY = pending qty (a group holding the TTL copies takes the TTL
copies' qty, so a parameter row never adds the same line twice).
"""
import collections
import time

from fastapi import APIRouter

from .mis_explorer_engine import REGISTRY, Explorer, make_reader

SCH = "V2RETAIL.PULSE"
VIEW_ = f"{SCH}.V_BI_TNA_GAP_PARAM"
_RANGE = "(v.ROW_TYPE = 'DETAIL' AND v.DEGREE_RANGE <> 'TTL')"     # a degree-range row (not the parameter's TTL row)


def _x(col, alias):
    return f"IFF({_RANGE}, '', COALESCE(TO_VARCHAR(v.{col}), '')) AS {alias}"


SRC = ("(SELECT v.*, " + ", ".join([
    _x("S_NO", "X_SNO"), _x("DEPT", "X_DEPT"), _x("ATTRIBUTE", "X_ATTR"), _x("LOCATION", "X_LOC"), _x("SUB_DEPT", "X_SUBDEPT"),
    _x("XL_SUBJECT", "X_SUBJ"), _x("RPT_SL_NO", "X_RPT"), _x("XL_PARAMETER", "X_PARAM"), _x("XL_STD_DEGREE", "X_STD")]) +
    ", '' AS HL, '' AS OWNERSHIP_HL, '' AS SGT_ACTION_POINTS_HL, '' AS RCA_HL"
    f" FROM {VIEW_} v WHERE v.ROW_TYPE IN ('DETAIL', 'XL_TTL', 'XL_NA'))")

_read, _connect = make_reader("mis-tna-gap-explorer")
_META_LIVE = {"at": 0.0, "val": None}
_META_PV = {"at": 0.0, "val": None}

# 04-Dec-2026 (Pinku: "T&A all changes to appear me but not other"): two sets of GAP columns behind two APIs.
#  MEASURES_LIVE  - what every viewer sees at /api/v1/mis/tna-gap-explorer: COUNT + QTY in pieces (as before 03-Dec).
#  MEASURES       - PREVIEW, served at /api/v1/mis/tna-gap-explorer-pv; the page (stmj-explorer.js tna-gap, TG_PV) calls it
#                   only for viewers whose name matches /pinku/. Go-live for everyone = make the live explorer use MEASURES.
QTY_SQL_LIVE = ("IFF(MAX(IFF(ROW_TYPE = 'XL_TTL', 1, 0)) = 1, SUM(IFF(ROW_TYPE = 'XL_TTL', PEND_PO_QTY, 0)), "
                "SUM(IFF(ROW_TYPE = 'XL_TTL', 0, PEND_PO_QTY)))")
MEASURES_LIVE = [
    {"id": "x_cnt", "col": "PO_NUMBER", "label": "COUNT", "kind": "measure", "fmt": "x", "qty": False,
     "sql": "COUNT(DISTINCT PO_NUMBER)", "band": "GAP", "shown": True},
    {"id": "x_qty", "col": "PEND_PO_QTY", "label": "QTY", "kind": "measure", "fmt": "x", "qty": False,
     "sql": QTY_SQL_LIVE, "band": "GAP", "shown": True},
]
# PREVIEW (Pinku only until approved):
# 03-Dec-2026 (Pinku: "qty show in 1000s"): QTY in thousands of pieces (pending qty / 1,000), heading "QTY (000)"
# 04-Dec-2026 (review with Yogi ji: "subtotal and total rows update"): QTY = pending qty of the DISTINCT PO lines in the group
# (each line once), so the TOTAL / SUB TOTAL rows show a real figure (= the "Gap qty" tile) instead of being left blank. Same
# numbers as before on every parameter / range row (checked on 04-Dec: all rows equal, TOTAL 39,770 K = tile 3,97,70,458 pcs).
# No '%' in this SQL - the engine runs it with %s params.
QTY_SQL = ("REDUCE(ARRAY_UNIQUE_AGG(IFF(PO_LINE IS NULL OR PEND_PO_QTY IS NULL, NULL, "
           "OBJECT_CONSTRUCT('l', PO_LINE, 'q', PEND_PO_QTY))), 0, (a, o) -> a + o:q::NUMBER(18, 3)) / 1000")
MEASURES = [
    {"id": "x_cnt", "col": "PO_NUMBER", "label": "COUNT", "kind": "measure", "fmt": "q", "qty": False,
     "sql": "COUNT(DISTINCT PO_NUMBER)", "band": "GAP", "shown": True},
    {"id": "x_qty", "col": "PEND_PO_QTY", "label": "QTY (000)", "kind": "measure", "fmt": "q", "qty": False,
     "sql": QTY_SQL, "band": "GAP", "shown": True},
]
# the Excel's columns, in order (text columns of the grid); ROW_ORD = the Excel row order (hidden on the page)
PARAM_DIMS = [("X_SNO", "S.NO."), ("X_DEPT", "DEPT."), ("X_ATTR", "ATTRIBUTE"), ("X_LOC", "LOCATION"), ("X_SUBDEPT", "SUB DEPT."),
              ("X_SUBJ", "SUBJECT"), ("X_RPT", "RPT SL NO"), ("X_PARAM", "GAP PARAMETER"), ("X_STD", "STD DEGREE"),
              ("XL_RANGE", "DEGREE RANGE")]
HL_DIMS = [("HL", "HL"), ("OWNERSHIP_HL", "OWNERSHIP HL"), ("SGT_ACTION_POINTS_HL", "SGT ACTION POINTS(HL)"), ("RCA_HL", "RCA(HL)")]
DIMS = PARAM_DIMS + HL_DIMS + [("ROW_ORD", "ROW ORD")]
LEVELS = collections.OrderedDict([
    ("PARAMETER", ("GAP PARAMETER", "S_NO", "XL_PARAMETER")),
    ("DEGREE_RANGE", ("DEGREE RANGE", "XL_RANGE", None)),
    ("VENDOR", ("VENDOR", "VENDOR", None)),
    ("PO", ("PO NO", "PO_NUMBER", None)),
    ("SEGMENT", ("SEG", "SEG", None)), ("DIVISION", ("DIV", "DIV", None)), ("SUB_DIVISION", ("SUB-DIV", "SUB_DIV", None)),
    ("MAJOR_CATEGORY", ("MAJ-CAT", "MAJ_CAT", None)),
    ("SUBJECT", ("SUBJECT", "XL_SUBJECT", None)), ("TA_NAME", ("T&A NAME", "TA_NAME", None)),
    ("ZONE_HEAD", ("ZONE HEAD", "ZONE_HEAD", None)), ("PO_TYPE", ("PO TYPE", "PO_TYPE", None)),
    ("CRNT_STAT", ("CURRENT STAGE", "CRNT_STAT", None))])
BASE_COLS = sorted({c for c, _l in DIMS} | {lv[1] for lv in LEVELS.values() if lv[1]} | {lv[2] for lv in LEVELS.values() if lv[2]}
                   | {"ROW_TYPE", "PEND_PO_QTY", "PEND_PO_QTY_UNQ", "PEND_PO_VAL_UNQ", "PO_NUMBER", "PO_LINE", "VND_CD", "SNAPSHOT_DATE",
                      "DEGREE_RANGE", "LAST_REFRESHED"})


def _catalogue(measures):
    groups = collections.OrderedDict()
    for c in measures:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": c["label"], "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta_of(measures, store):
    def meta(refresh=False):
        return _meta(refresh, measures, store)
    return meta


def _meta(refresh=False, measures=None, store=None):
    measures = MEASURES_LIVE if measures is None else measures
    box = _META_LIVE if store is None else store
    if not refresh and box["val"] is not None and time.time() - box["at"] < 300:
        return box["val"]
    _n, rows = _read(f"SELECT MAX(SNAPSHOT_DATE), MAX(LAST_REFRESHED), COUNT(*) FROM {VIEW_} WHERE ROW_TYPE = 'DETAIL'")
    as_of, lr, n = rows[0] if rows else (None, None, 0)
    ready = None
    if as_of is not None:
        as_of = as_of.isoformat() if hasattr(as_of, "isoformat") else str(as_of)
        ready = {"run_id": as_of, "as_of": as_of, "status": "OK", "started_at": None, "finished_at": lr, "rows": int(n or 0),
                 "requested_by": None, "build_id": f"{as_of}:{lr}:{n}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue(measures) if ready else None,
           "notices": [f"T&A gap parameters from the GRC pending master (snapshot {as_of or ''}, refreshed {lr or ''}): COUNT = POs, "
                       "QTY = pending qty. Degree range = days beyond plan; stages not done yet are measured up to the snapshot "
                       "date. Parameters 2, 18, 24-29 are not in the GRC pending master (shown blank)."]}
    box.update(at=time.time(), val=val)
    return val


def _explorer(key, prefix, name, measures, store):
    return Explorer(
        key=key, prefix=prefix, name=name, read=_read, connect=_connect,
        meta=_meta_of(measures, store), source=lambda ready: SRC, source_label="PULSE.V_BI_TNA_GAP_PARAM (GRC pending master, latest snapshot)",
        levels=LEVELS,
        presets={"store": ["PARAMETER", "DEGREE_RANGE", "VENDOR", "PO"], "product": ["SEGMENT", "DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY"]},
        cfg_table=f"{SCH}.TNA_GAP_EXP_CONFIG",   # made by the engine on an admin's first save
        default_cols=[c["id"] for c in measures],
        tile_sql={"T_PO": "COUNT(DISTINCT PO_NUMBER)", "T_QTY": "SUM(PEND_PO_QTY_UNQ)", "T_VAL": "SUM(PEND_PO_VAL_UNQ)",
                  "T_VND": "COUNT(DISTINCT VND_CD)"},
        grain=["ROW_ORD"],
        first_dims=DIMS,
        detail_levels=[],
        level_order={"PARAMETER": "MIN(ROW_ORD)", "DEGREE_RANGE": "MIN(ROW_ORD)"},
        search=["VENDOR", "PO", "PARAMETER"], rank_sql="COUNT(DISTINCT PO_NUMBER)",
        sort_re=r"^x_cnt$", file_stem="TNA_GAP_REPORT")


EXP = _explorer("tnagap", "/api/v1/mis/tna-gap-explorer", "T&A Gap Report", MEASURES_LIVE, _META_LIVE)
# PREVIEW explorer (04-Dec-2026): same source, admin layout (cfg_table) and presets; GAP columns = MEASURES. Own cache key.
EXP_PV = _explorer("tnagappv", "/api/v1/mis/tna-gap-explorer-pv", "T&A Gap Report", MEASURES, _META_PV)
if EXP_PV in REGISTRY:   # not a page of its own: kept out of the Preset Library (it shares the live explorer's presets)
    REGISTRY.remove(EXP_PV)
_engine_config = EXP.config


def _default_layout():
    return {"order": ["_d_" + c for c, _l in PARAM_DIMS] + [c["id"] for c in MEASURES] + ["_d_" + c for c, _l in HL_DIMS] + ["_d_ROW_ORD"],
            "groups": [{"name": "PARAMETER DETAILS", "cols": ["_d_" + c for c, _l in PARAM_DIMS]},
                       {"name": "GAP", "cols": [c["id"] for c in MEASURES]},
                       {"name": "HL", "cols": ["_d_" + c for c, _l in HL_DIMS]}],
            "frozen": {"_d_X_SNO": 1}}


def _config(refresh=False):
    """Until an admin saves a layout, the Excel's blocks are the layout (nothing is written)."""
    v = _engine_config(refresh)
    if not v.get("updated_by"):
        v = dict(v, layout=dict(_default_layout(), **(v.get("layout") or {})))
    return v


EXP.config = _config
_engine_config_pv = EXP_PV.config


def _config_pv(refresh=False):
    v = _engine_config_pv(refresh)
    if not v.get("updated_by"):
        v = dict(v, layout=dict(_default_layout(), **(v.get("layout") or {})))
    return v


EXP_PV.config = _config_pv
router = APIRouter()
router.include_router(EXP.router)
router.include_router(EXP_PV.router)
