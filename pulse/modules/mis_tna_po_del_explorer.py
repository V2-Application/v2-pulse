"""T&A PO DELETION - Excel grid (30-Nov-2026, Pinku: "same Excel grid as the LIVE GRC TRACKER" for the PO deletion report
2f09b76a in B&M > T&A): the MIS explorer page (filter row under SUB TOTAL, frozen columns, Presets / Tree / Detail,
row / column selection, Excel download) over the deleted PO lines.

DATA: V2RETAIL.PULSE.V_BI_PO_DELETION - one row per deleted PO line (SAP, GOLD.BM_DELETED_PO_LINES, rebuilt daily), with
the re-raise match (same vendor + article raised again after the delete), age band (PO date -> delete date) and Rs values.
Lines deleted before 30-09-2025 have no delete date / user (not in SAP's change log).
"""
import collections
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
VIEW_ = f"{SCH}.V_BI_PO_DELETION"

_read, _connect = make_reader("mis-tna-po-del")
_META = {"at": 0.0, "val": None}


def _m(cid, col, label, band, sql=None, fmt="q"):
    return {"id": cid, "col": col, "label": label, "kind": "measure", "fmt": fmt, "qty": False,
            "sql": sql or f"SUM({col})", "band": band, "shown": True}


MEASURES = [
    _m("x_lines", "LINE_CNT", "DEL LINES", "DELETED"),
    _m("x_qty", "QTY", "DEL QTY", "DELETED"),
    _m("x_val", "VALUE", "DEL VALUE (Rs)", "DELETED"),
    _m("x_rr_lines", "RERAISED_LINE", "RE-RAISED LINES", "RE-RAISED"),
    _m("x_rr_qty", "RERAISED_QTY", "RE-RAISED QTY", "RE-RAISED"),
    _m("x_rr_val", "RERAISED_VAL", "RE-RAISED VALUE (Rs)", "RE-RAISED"),
    _m("x_rr_pct", "RERAISED_LINE", "RE-RAISED %", "RE-RAISED", sql="SUM(RERAISED_LINE) * 100 / NULLIF(SUM(LINE_CNT), 0)", fmt="p"),
    _m("x_nr_qty", "NOT_RERAISED_QTY", "NOT RE-RAISED QTY", "NOT RE-RAISED"),
    _m("x_nr_val", "NOT_RERAISED_VAL", "NOT RE-RAISED VALUE (Rs)", "NOT RE-RAISED"),
    _m("x_whole_po", "WHOLE_PO_LINE", "WHOLE-PO LINES", "HOW"),
    _m("x_blocked", "BLOCKED_LINE", "BLOCKED LINES", "HOW"),
    _m("x_days", "DAYS_PO_TO_DELETE", "DAYS PO TO DELETE", "AGEING", sql="AVG(DAYS_PO_TO_DELETE)", fmt="x"),
]
# detail columns (one row = one deleted PO line), in the order shown
DIMS = [("PO_NO", "PO NO."), ("PO_ITEM", "PO ITEM"), ("SEG", "SEG"), ("DIVISION", "DIV"), ("SUB_DIV", "SUB-DIV"),
        ("MAJ_CAT", "MAJ-CAT"), ("PO_TYPE", "PO TYPE"), ("PO_DATE", "PO DATE"),
        ("VENDOR_CODE", "VND CD"), ("VENDOR_NAME", "VND NM"), ("VENDOR_CITY", "VND CITY"), ("PLANT", "PLANT"),
        ("ARTICLE", "ARTICLE"), ("ARTICLE_DESC", "ARTICLE DESC"), ("MC_DESC", "MC"),
        ("STATUS", "STATUS"), ("PO_DELETE_SCOPE", "DELETE SCOPE"), ("DELETED_DATE", "DEL DATE"), ("DELETED_BY", "DEL BY"),
        ("DELETED_TCODE", "DEL TCODE"), ("AGE_BAND", "AGE BAND"), ("RERAISE_STATUS", "RE-RAISE STATUS"),
        ("RERAISED_PO", "RE-RAISED PO"), ("RERAISED_PO_DATE", "RE-RAISED PO DATE"), ("PO_CREATED_BY", "PO CREATED BY")]
BASE_COLS = sorted({c["col"] for c in MEASURES} | {d for d, _l in DIMS} | {"LINE_KEY", "DELETED_MONTH", "PO_MONTH", "VENDOR"})
LEVELS = collections.OrderedDict([
    ("SEGMENT", ("SEG", "SEG", None)), ("DIVISION", ("DIV", "DIVISION", None)), ("SUB_DIVISION", ("SUB-DIV", "SUB_DIV", None)),
    ("MAJOR_CATEGORY", ("MAJ-CAT", "MAJ_CAT", None)),
    ("VENDOR", ("VENDOR", "VENDOR", None)), ("PO", ("PO NO.", "PO_NO", None)), ("PO_TYPE", ("PO TYPE", "PO_TYPE", None)),
    ("AGE_BAND", ("AGE BAND", "AGE_BAND", None)), ("RERAISE", ("RE-RAISE", "RERAISE_STATUS", None)),
    ("DELETED_MONTH", ("DEL MONTH", "DELETED_MONTH", None)), ("PO_MONTH", ("PO MONTH", "PO_MONTH", None)),
    ("DELETED_BY", ("DEL BY", "DELETED_BY", None))])


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": c["label"].strip(), "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(LAST_REFRESHED), MAX(DELETED_DATE), COUNT(*) FROM {VIEW_}")
    ref, last_del, n = rows[0] if rows else (None, None, 0)
    ready = None
    if n:
        as_of = last_del.isoformat() if hasattr(last_del, "isoformat") else str(last_del or "")[:10]
        ready = {"run_id": as_of, "as_of": as_of, "status": "OK", "started_at": None, "finished_at": ref, "rows": int(n),
                 "requested_by": None, "build_id": f"{as_of}:{ref}:{int(n)}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": [f"Deleted PO lines from SAP (one row per PO line), refreshed daily - last refresh {ref or ''}. "
                       "Re-raised = same vendor and article raised on a new PO after the delete. Lines deleted before "
                       "30-09-2025 have no delete date / user (not in SAP's change log)."]}
    _META.update(at=time.time(), val=val)
    return val


def _src(ready):
    return VIEW_


EXP = Explorer(
    key="tnapodel", prefix="/api/v1/mis/tna-po-deletion", name="T&A PO Deletion", read=_read, connect=_connect,
    meta=_meta, source=_src, source_label="PULSE.V_BI_PO_DELETION (SAP deleted PO lines)",
    levels=LEVELS,
    presets={"store": ["SEGMENT", "DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY"],
             "product": ["VENDOR", "PO", "AGE_BAND", "RERAISE", "DELETED_MONTH", "PO_MONTH", "PO_TYPE", "DELETED_BY"]},
    cfg_table=f"{SCH}.TNA_PO_DEL_EXP_CONFIG",   # made by the engine on an admin's first save
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_LINES": "SUM(LINE_CNT)", "T_VAL": "SUM(VALUE)", "T_RR": "SUM(RERAISED_LINE)", "T_NRV": "SUM(NOT_RERAISED_VAL)"},
    grain=["LINE_KEY"],
    first_dims=DIMS,
    unique_grain=True,
    detail_levels=[],
    level_order={k: "1" for k in LEVELS},
    search=["PO_NO", "VENDOR_NAME", "MAJ_CAT", "ARTICLE"], rank_sql="SUM(VALUE)",
    sort_re=r"^x_val$", file_stem="TNA_PO_DELETION")
_engine_config = EXP.config


# 10-Dec-2026 (Pinku: "same like T&A GAP - ASN ON HOLD"): the detail columns in Excel bands (PART-A ...) as the T&A GRC
# PEND grid, the key columns' headings yellow, the rest light blue (#DDEBF7), white cells - the GRC PEND admin formats.
DIM_BANDS = [
    ("PART-A PO - VENDOR", ["PO_NO", "PO_ITEM", "PO_TYPE", "PO_DATE", "VENDOR_CODE", "VENDOR_NAME", "VENDOR_CITY", "PLANT",
                            "PO_CREATED_BY"]),
    ("PART-A PRODUCT", ["SEG", "DIVISION", "SUB_DIV", "MAJ_CAT", "ARTICLE", "ARTICLE_DESC", "MC_DESC"]),
    ("PART-A DELETION", ["DELETED_DATE", "STATUS", "PO_DELETE_SCOPE", "DELETED_BY", "DELETED_TCODE", "AGE_BAND"]),
    ("PART-A RE-RAISE", ["RERAISE_STATUS", "RERAISED_PO", "RERAISED_PO_DATE"]),
]
# 10-Dec-2026 (Pinku: "column collapsible plus icons", as ASN ON HOLD): these columns fold behind a [+] / [-] (Excel column
# outline; each run of them is one fold, folded by default - page P.oclDefault); the key columns stay. Runs must not touch
# across bands (DEL DATE leads its band for that).
OUTLINE = ["_d_PO_TYPE", "_d_PO_DATE", "_d_VENDOR_CODE",                 # PO - VENDOR: PO NO., ITEM ... VND NM stay
           "_d_VENDOR_CITY", "_d_PLANT", "_d_PO_CREATED_BY",
           "_d_ARTICLE", "_d_ARTICLE_DESC", "_d_MC_DESC",                # PRODUCT: SEG .. MAJ-CAT stay
           "_d_STATUS", "_d_PO_DELETE_SCOPE", "_d_DELETED_BY", "_d_DELETED_TCODE",   # DELETION: DEL DATE, AGE BAND stay
           "_d_RERAISED_PO", "_d_RERAISED_PO_DATE",                      # RE-RAISE: RE-RAISE STATUS stays
           "x_rr_qty", "x_rr_val",                                       # RE-RAISED: lines + % stay
           "x_whole_po", "x_blocked"]                                    # HOW
YELLOW_HEAD = {"PO_NO", "VENDOR_NAME", "SEG", "DIVISION", "SUB_DIV", "MAJ_CAT", "DELETED_DATE", "RERAISE_STATUS"}
_HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "wr": 1}
_CELL = {"bg": "#FFFFFF", "fc": "#000000"}


def _default_formats():
    out = {}
    for d, _l in DIMS:
        out["_d_" + d] = {"head": dict(_HEAD, bg="#FFFF00") if d in YELLOW_HEAD else dict(_HEAD), "cell": dict(_CELL)}
    for c in MEASURES:
        out[c["id"]] = {"head": dict(_HEAD), "cell": dict(_CELL)}
    return out


def _default_layout():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append(c["id"])
    dim_ids = ["_d_" + d for _b, ds in DIM_BANDS for d in ds]
    return {"order": dim_ids + [c["id"] for c in MEASURES],
            "groups": [{"name": b, "cols": ["_d_" + d for d in ds]} for b, ds in DIM_BANDS]
            + [{"name": g, "cols": ids} for g, ids in groups.items()],
            # frozen as GRC PEND PO WISE (PO NO., SITE CD, VND NM, MAJ CAT): PO NO., PO ITEM, VND NM, MAJ-CAT
            "frozen": {"_d_PO_NO": 1, "_d_PO_ITEM": 1, "_d_VENDOR_NAME": 1, "_d_MAJ_CAT": 1}, "outline": {k: 1 for k in OUTLINE}}


def _config(refresh=False):
    """Until an admin saves a layout, the report's blocks are the layout (nothing is written). A saved layout without
    bands on the detail columns gets the PART-A bands (and their column order) in front of its own; saved formats
    win per column, the ASN ON HOLD look fills the rest."""
    v = _engine_config(refresh)
    dflt = _default_layout()
    if not v.get("updated_by"):
        v = dict(v, layout=dict(dflt, **(v.get("layout") or {})))
    else:
        lay = dict(v.get("layout") or {})
        groups = list(lay.get("groups") or [])
        if not any(str(c).startswith("_d_") for g in groups for c in (g.get("cols") or [])):
            dim_groups = dflt["groups"][:len(DIM_BANDS)]
            dim_ids = [c for g in dim_groups for c in g["cols"]]
            rest = [c for c in (lay.get("order") or dflt["order"]) if c not in set(dim_ids)]
            # the saved freeze (PO, SEG .. MAJ-CAT, VND CD) -> the GRC PEND PO WISE freeze (default above)
            lay.update(groups=dim_groups + groups, order=dim_ids + rest, frozen=dict(dflt["frozen"]))
            v = dict(v, layout=lay)
    if not (v.get("layout") or {}).get("outline"):   # no saved column folds: the default ones
        v = dict(v, layout=dict(v.get("layout") or {}, outline=dict(dflt["outline"])))
    fm = _default_formats()
    for k, f in (v.get("formats") or {}).items():
        fm[k] = f
    return dict(v, formats=fm)


EXP.config = _config
router = EXP.router
