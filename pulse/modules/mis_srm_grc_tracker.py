"""SRM LIVE GRC TRACKER - T&A ONE LINER (27-Nov-2026, Pinku: "report in Excel format like GRC pending, attractive UI with
filters"): the SRM portal's Operations > T&A > Live GRC Tracker on the MIS explorer page (same engine and Excel look as the
T&A GRC PEND PO WISE grid: filter row under SUB TOTAL, frozen columns, row / column selection, Excel download).

DATA: V2RETAIL.PULSE.V_BI_SRM_GRC_TRACKER_1L - one row per major category per IST day (latest SRM push of the day),
000 pcs, current month. Built by PULSE.SP_BUILD_SRM_GRC_TRACKER_1L (task 11:30 / 18:30 IST) from BRONZE.SRM_GRC_TRACKER_STATUS
(SRM push 11:20 / 18:20 IST). The page shows the newest day. TTL blocks as SRM: LEAST(RV PR, ...); TTL WITHOUT FINISHING
leaves out SRM's PACKED qty (not in the push).
"""
import collections
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
VIEW_ = f"{SCH}.V_BI_SRM_GRC_TRACKER_1L_PCS"   # 30-Nov-2026 Pinku: real pieces (was the 000-pcs view); same columns + S_NO

_read, _connect = make_reader("mis-srm-grc-tracker")
_META = {"at": 0.0, "val": None}


def _m(cid, col, label, band, sql=None, fmt="q"):   # 30-Nov: pieces = whole numbers (was "x" 2 decimals on 000 pcs)
    return {"id": cid, "col": col, "label": label, "kind": "measure", "fmt": fmt, "qty": False,
            "sql": sql or f"SUM({col})", "band": band, "shown": True}


def _pct(cid, num, label, band):
    return _m(cid, num, label, band, sql=f"SUM({num}) * 100 / NULLIF(SUM(RV_PR), 0)", fmt="p")


MEASURES = [
    _m("x_rv_pr", "RV_PR", "REV PR", "PLAN"),   # 30-Nov Pinku: RV -> REV
    _m("x_mtd_del_pend", "MTD_DEL_PEND", "MTD DEL PEND", "PLAN"),
    _m("x_mtd_grc", "MTD_GRC", "MTD GRC", "GRC"),
    _m("x_mini_grc", "MINI_GRC", "MINI GRC", "GRC"),
    _pct("x_grc_pct", "MINI_GRC", "MTD GRC %", "GRC"),
    _m("x_dc_fp", "DC_FLOOR_PEND", "DC FLR PENDING", "PIPELINE"),   # 30-Nov Pinku: FLOOR -> FLR
    _m("x_in_transit", "IN_TRANSIT", "IN TRANSIT", "PIPELINE"),
    _m("x_asn", "ASN_QTY", "ASN APPLIED/APPROVED", "PIPELINE"),   # 30-Nov Pinku: APPLY -> APPLIED
    _m("x_qc", "QC_DONE", "QC DONE", "PIPELINE"),
    _m("x_rfqc", "RFQC", "RFQC", "PIPELINE"),
    _m("x_finishing", "FINISHING", "FINISHING", "PIPELINE"),
    _m("x_pos_otb", "POS_OTB", "POS OTB", "OTB"),
    _m("x_ttl_grc", "TTL_GRC", "BTM QTY", "TTL GRC (MINI GRC+DC FP+INT)"),
    _pct("x_ttl_grc_pct", "TTL_GRC", "PER %", "TTL GRC (MINI GRC+DC FP+INT)"),
    _m("x_ttl_wo_fin", "TTL_WO_FIN", "BTM QTY ", "TTL WITHOUT FINISHING"),
    _pct("x_ttl_wo_pct", "TTL_WO_FIN", "PER % ", "TTL WITHOUT FINISHING"),
    _m("x_ttl_w_fin", "TTL_W_FIN", "BTM QTY  ", "TTL WITH FINISHING"),
    _pct("x_ttl_w_pct", "TTL_W_FIN", "PER %  ", "TTL WITH FINISHING"),
]
DIMS = [("SEG", "SEG"), ("DIVISION", "DIV"), ("SUB_DIV", "SUB-DIV"), ("MAJ_CAT", "MAJ-CAT"), ("SSN", "SSN")]
BASE_COLS = sorted({c["col"] for c in MEASURES} | {d for d, _l in DIMS} | {"RV_PR", "REPORT_DATE", "SNAP_AT"})
LEVELS = collections.OrderedDict([
    ("SEGMENT", ("SEG", "SEG", None)), ("DIVISION", ("DIV", "DIVISION", None)), ("SUB_DIVISION", ("SUB-DIV", "SUB_DIV", None)),
    ("MAJOR_CATEGORY", ("MAJ-CAT", "MAJ_CAT", None)), ("SEASON", ("SSN", "SSN", None))])


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": c["label"].strip(), "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(REPORT_DATE), MAX_BY(SNAP_AT, REPORT_DATE), MAX_BY(MONTH_LABEL, REPORT_DATE) FROM {VIEW_}")
    as_of, snap, mon = rows[0] if rows else (None, None, None)
    ready = None
    if as_of is not None:
        as_of = as_of.isoformat() if hasattr(as_of, "isoformat") else str(as_of)
        _n2, r2 = _read(f"SELECT COUNT(*) FROM {VIEW_} WHERE REPORT_DATE = %s", [as_of])
        n = int(r2[0][0]) if r2 else 0
        ready = {"run_id": as_of, "as_of": as_of, "status": "OK", "started_at": None, "finished_at": snap, "rows": n,
                 "requested_by": None, "build_id": f"{as_of}:{snap}:{n}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": [f"SRM portal Live GRC Tracker ({mon or 'current month'}), one row per major category, quantities in pieces - SRM push "
                       f"{snap or ''}. Refreshed 11:30 and 18:30 IST. TTL WITHOUT FINISHING leaves out SRM's PACKED qty "
                       "(not sent to Snowflake yet)."]}
    _META.update(at=time.time(), val=val)
    return val


def _src(ready):
    d = str((ready or {}).get("as_of") or "")[:10]
    return f"(SELECT * FROM {VIEW_} WHERE REPORT_DATE = '{d}')" if len(d) == 10 else VIEW_


EXP = Explorer(
    key="srmgrc", prefix="/api/v1/mis/srm-grc-tracker", name="SRM Live GRC Tracker", read=_read, connect=_connect,
    meta=_meta, source=_src, source_label="PULSE.V_BI_SRM_GRC_TRACKER_1L_PCS (SRM Live GRC Tracker push, pieces)",
    levels=LEVELS,
    presets={"store": ["SEGMENT", "DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY"], "product": ["SEASON"]},
    cfg_table=f"{SCH}.SRM_GRC_TRACKER_EXP_CONFIG",   # made by the engine on an admin's first save
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_RV": "SUM(RV_PR)", "T_MINI": "SUM(MINI_GRC)", "T_TTLW": "SUM(TTL_W_FIN)", "T_OTB": "SUM(POS_OTB)"},
    grain=["MAJ_CAT"],
    first_dims=DIMS,
    unique_grain=True,
    detail_levels=[],
    level_order={"SEGMENT": "1", "DIVISION": "1", "SUB_DIVISION": "1", "MAJOR_CATEGORY": "1", "SEASON": "1"},
    search=["MAJOR_CATEGORY", "SUB_DIVISION", "DIVISION"], rank_sql="SUM(RV_PR)",
    sort_re=r"^x_rv_pr$", file_stem="SRM_GRC_TRACKER")
_engine_config = EXP.config


# 10-Dec-2026 (Pinku: "same theme" as T&A GRC PEND PO WISE / T&A PO DELETION): the product columns under a PART-A band,
# key headings yellow, the rest light blue (#DDEBF7), white cells; detail columns fold behind [+] / [-] (Excel column
# outline, folded by default - page P.oclDefault). Each run of OUTLINE keys is one fold and stays inside its band.
DIM_BAND = "PART-A PRODUCT"
OUTLINE = ["x_mtd_del_pend",                                            # PLAN: REV PR stays
           # GRC not folded: MTD GRC sits next to MTD DEL PEND, the two would become one fold across PLAN and GRC
           "x_in_transit","x_asn", "x_qc", "x_rfqc", "x_finishing"]    # PIPELINE: DC FLR PENDING stays
YELLOW_HEAD = {"_d_SEG", "_d_DIVISION", "_d_SUB_DIV", "_d_MAJ_CAT", "x_rv_pr"}
_HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "wr": 1}
_CELL = {"bg": "#FFFFFF", "fc": "#000000"}


def _default_formats():
    ids = ["_d_" + d for d, _l in DIMS] + [c["id"] for c in MEASURES]
    return {k: {"head": dict(_HEAD, bg="#FFFF00") if k in YELLOW_HEAD else dict(_HEAD), "cell": dict(_CELL)} for k in ids}


def _default_layout():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append(c["id"])
    return {"order": ["_d_" + d for d, _l in DIMS] + [c["id"] for c in MEASURES],
            "groups": [{"name": DIM_BAND, "cols": ["_d_" + d for d, _l in DIMS]}]
            + [{"name": g, "cols": ids} for g, ids in groups.items()],
            "frozen": {"_d_SEG": 1, "_d_DIVISION": 1, "_d_SUB_DIV": 1, "_d_MAJ_CAT": 1},
            "outline": {k: 1 for k in OUTLINE}}


def _config(refresh=False):
    """Until an admin saves a layout, the SRM page's blocks are the layout (nothing is written). A saved layout without a
    band on the product columns gets the PART-A band; no saved folds -> the default ones; the GRC PEND heading / cell
    colours fill in under each column's saved format (saved keys win)."""
    v = _engine_config(refresh)
    dflt = _default_layout()
    if not v.get("updated_by"):
        v = dict(v, layout=dict(dflt, **(v.get("layout") or {})))
    else:
        lay = dict(v.get("layout") or {})
        groups = list(lay.get("groups") or [])
        if not any(str(c).startswith("_d_") for g in groups for c in (g.get("cols") or [])):
            v = dict(v, layout=dict(lay, groups=dflt["groups"][:1] + groups))
    if not (v.get("layout") or {}).get("outline"):
        v = dict(v, layout=dict(v.get("layout") or {}, outline=dict(dflt["outline"])))
    fm = _default_formats()
    for k, f in (v.get("formats") or {}).items():
        fm[k] = dict(fm.get(k) or {}, **(f or {}))
    return dict(v, formats=fm)


EXP.config = _config
router = EXP.router
