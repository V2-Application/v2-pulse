"""AUDIT SCRAP SALE REPORT - Summary Detailed as an MIS tree grid (11-Dec-2026, V64150: "format this report to tree format and
implement the grouped columns option"): /mis/audit-scrap-summary. Before, the report was the dynamic dashboard c11f3d56 (a flat
store table). Now: Region > Area > Store tree with sums at every level, Excel filter row, frozen store columns, Excel download,
and the Excel's column bands as headings. (The [+] / [-] column folds were tried and removed the same day: "not needed".)

DATA: V2RETAIL.PULSE.V_AUDIT_SCRAP_SALE_SUMMARY (fast copy of V_AUDIT_SCRAP_SALE_SUMMARY_LOGIC, task TASK_AUDIT_FAST_REFRESH),
one row per store, month to date: store data (Karma checklist) vs consolidate (system scrap bills) qty / value, DIFF, HU received /
dispatched / PRD, MTD sale (lakh), CONT % and the Excel's manual audit columns (REMARKS, ACTION POINTS, ACTION TAKEN).
CONT % of a group = its consolidate value / its MTD sale (not an average of the stores' %), as the Excel's K / (P * 100000).

COLUMN HEADINGS (bands as the Excel): STORE | SCRAP SALE DATE | STORE DATA | CONSOLIDATE (SYSTEM) | DIFF | HU | SALE | AUDIT.
"""
import collections
import datetime
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
VIEW_ = f"{SCH}.V_AUDIT_SCRAP_SALE_SUMMARY"
CFG_TABLE = f"{SCH}.AUDIT_SCRAP_SUMMARY_EXP_CONFIG"   # made by the engine on an admin's first save

# dates as the Excel's DD-MM-YYYY text (dims); empty region / area -> NA so the tree has no blank branch
SRC = ("(SELECT S_NO, COALESCE(NULLIF(TRIM(REGION), ''), 'NA') AS REGION, COALESCE(NULLIF(TRIM(AREA), ''), 'NA') AS AREA, "
       "ST_CD, ST_NM, TO_CHAR(LAST_MONTH_SALE_DATE, 'DD-MM-YYYY') AS LAST_MONTH_SALE_DATE, "
       "TO_CHAR(LAST_UPDATED_DATE, 'DD-MM-YYYY') AS LAST_UPDATED_DATE, STORE_DATA_QTY, STORE_DATA_VALUE, CONSOLIDATE_QTY, "
       "CONSOLIDATE_VALUE, DIFF_VALUE, HU_REC_QTY, HU_DISPATCH_QTY, PRD_HU_QTY, MTD_SALE, REMARKS, ACTION_POINTS, ACTION_TAKEN, "
       f"AS_OF_DATE, MTD_SALE_AS_OF FROM {VIEW_})")

_read, _connect = make_reader("mis-audit-scrap-summary")
_META = {"at": 0.0, "val": None}

B_DT, B_SD, B_CS, B_DF, B_HU, B_SL, B_AU = ("SCRAP SALE DATE", "STORE DATA", "CONSOLIDATE (SYSTEM)", "DIFF", "HU", "SALE", "AUDIT")
MEASURES = []


def _m(cid, col, label, band, sql=None, fmt="q"):
    MEASURES.append({"id": cid, "col": col, "label": label, "kind": "measure", "fmt": fmt, "qty": False,
                     "sql": sql or f"SUM({col})", "band": band, "shown": True})


_m("m_sd_qty", "STORE_DATA_QTY", "QTY", B_SD)
_m("m_sd_val", "STORE_DATA_VALUE", "VALUE", B_SD)
_m("m_cs_qty", "CONSOLIDATE_QTY", "QTY", B_CS)
_m("m_cs_val", "CONSOLIDATE_VALUE", "VALUE", B_CS)
_m("m_diff", "DIFF_VALUE", "VALUE", B_DF)
_m("m_hu_rec", "HU_REC_QTY", "HU REC", B_HU)
_m("m_hu_dis", "HU_DISPATCH_QTY", "HU DISPATCH", B_HU)
_m("m_hu_prd", "PRD_HU_QTY", "PRD HU", B_HU)
_m("m_mtd_sale", "MTD_SALE", "MTD SALE (LAKH)", B_SL)
_m("m_cont", "CONSOLIDATE_VALUE", "CONT %", B_SL, fmt="p",
   sql="SUM(CONSOLIDATE_VALUE) * 100 / NULLIF(SUM(MTD_SALE) * 100000, 0)")

STORE_DIMS = [("REGION", "REGION"), ("AREA", "AREA"), ("ST_CD", "ST CD"), ("ST_NM", "ST NM")]
DATE_DIMS = [("LAST_MONTH_SALE_DATE", "LAST MONTH"), ("LAST_UPDATED_DATE", "LAST UPDATED")]
AUDIT_DIMS = [("REMARKS", "REMARKS"), ("ACTION_POINTS", "ACTION POINTS"), ("ACTION_TAKEN", "ACTION TAKEN")]
DIMS = STORE_DIMS + DATE_DIMS + AUDIT_DIMS
BASE_COLS = sorted({c["col"] for c in MEASURES} | {d for d, _l in DIMS} | {"S_NO", "AS_OF_DATE", "MTD_SALE_AS_OF"})
LEVELS = collections.OrderedDict([
    ("REGION", ("REGION", "REGION", None)), ("AREA", ("AREA", "AREA", None)), ("ST", ("STORE", "ST_CD", "ST_NM"))])


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": c["label"], "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _iso(d):
    return d.isoformat() if hasattr(d, "isoformat") else str(d or "")[:10]


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(AS_OF_DATE), MAX(MTD_SALE_AS_OF), COUNT(*) FROM {VIEW_}")
    as_of, sale_as_of, n = rows[0] if rows else (None, None, 0)
    ready = None
    if n and as_of:
        ready = {"run_id": _iso(as_of), "as_of": _iso(as_of), "status": "OK", "started_at": None, "finished_at": None,
                 "rows": int(n), "requested_by": None, "build_id": f"{_iso(as_of)}:{_iso(sale_as_of)}:{int(n)}"}
    m0 = None
    try:
        m0 = datetime.date.fromisoformat(_iso(as_of)).replace(day=1)
    except ValueError:
        pass
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": [f"Audit SCRAP SALE REPORT - SUMMARY, one row per store, month to date ({m0:%d-%b-%y} to {_iso(as_of)}): "
                       "STORE DATA = Karma scrap sale checklist, CONSOLIDATE (SYSTEM) = scrap POS bills, DIFF = store data - "
                       f"consolidate value. MTD sale in lakh (as of {_iso(sale_as_of)}); CONT % = consolidate value / MTD sale."]
                      if ready and m0 else []}
    _META.update(at=time.time(), val=val)
    return val


EXP = Explorer(
    key="auditscrapsum", prefix="/api/v1/mis/audit-scrap-summary", name="Audit Scrap Sale Summary", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: SRC, source_label="PULSE.V_AUDIT_SCRAP_SALE_SUMMARY (store-wise, month to date)",
    levels=LEVELS,
    presets={"store": ["REGION", "AREA", "ST"], "product": ["REGION"]},
    cfg_table=CFG_TABLE,
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_ST": "COUNT(*)", "T_SDV": "SUM(STORE_DATA_VALUE)", "T_CSV": "SUM(CONSOLIDATE_VALUE)", "T_DIFF": "SUM(DIFF_VALUE)",
              "T_SALE": "SUM(MTD_SALE)", "T_HU": "SUM(HU_REC_QTY)", "T_HUD": "SUM(HU_DISPATCH_QTY)",
              "T_GAPST": "SUM(IFF(COALESCE(DIFF_VALUE, 0) <> 0, 1, 0))"},   # summed by the engine: numbers only
    grain=["ST_CD"],
    first_dims=DIMS,
    unique_grain=False,
    detail_levels=[],
    level_order={"REGION": "1", "AREA": "1"},
    search=["ST", "AREA", "REGION"], rank_sql="SUM(CONSOLIDATE_VALUE)",
    sort_re=r"^m_cs_val$", file_stem="AUDIT_SCRAP_SALE_SUMMARY_DETAILED")
_engine_config = EXP.config

# the report's look: light-blue headings, Calibri 8, thin borders; ST NM / audit text left; numbers Indian separators, 0 as "-";
# negatives (DIFF: system sold more than the store reported) are red by the grid's own number format
HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "b": 1, "wr": 1, "ff": "Calibri", "fs": 8, "bd": "a"}
CELL = {"al": "c", "fc": "#000000", "ff": "Calibri", "fs": 8, "bd": "a"}
_LEFT = {"ST_NM", "REMARKS", "ACTION_POINTS", "ACTION_TAKEN"}


def _default_formats():
    out = {}
    for d, _l in DIMS:
        out["_d_" + d] = {"head": dict(HEAD), "cell": dict(CELL, **({"al": "l"} if d in _LEFT else {}))}
    for c in MEASURES:
        dec = 2 if c["id"] in ("m_mtd_sale", "m_cont") else 0
        out[c["id"]] = {"head": dict(HEAD), "cell": dict(CELL, al="r"), "num": {"dec": dec, "sep": "in", "blank": "dash"}}
    return out


def _default_layout():
    order = (["_d_" + d for d, _l in STORE_DIMS + DATE_DIMS]
             + ["m_sd_qty", "m_sd_val", "m_cs_qty", "m_cs_val", "m_diff", "m_hu_rec", "m_hu_dis", "m_hu_prd", "m_mtd_sale", "m_cont"]
             + ["_d_" + d for d, _l in AUDIT_DIMS])
    return {"order": order,
            "groups": [{"name": "STORE", "cols": ["_d_" + d for d, _l in STORE_DIMS]},
                       {"name": B_DT, "cols": ["_d_" + d for d, _l in DATE_DIMS]},
                       {"name": B_SD, "cols": ["m_sd_qty", "m_sd_val"]},
                       {"name": B_CS, "cols": ["m_cs_qty", "m_cs_val"]},
                       {"name": B_DF, "cols": ["m_diff"]},
                       {"name": B_HU, "cols": ["m_hu_rec", "m_hu_dis", "m_hu_prd"]},
                       {"name": B_SL, "cols": ["m_mtd_sale", "m_cont"]},
                       {"name": B_AU, "cols": ["_d_" + d for d, _l in AUDIT_DIMS]}],
            "frozen": {"_d_" + d: 1 for d, _l in STORE_DIMS},
            "widths": {"_d_REGION": 130, "_d_AREA": 110, "_d_ST_CD": 60, "_d_ST_NM": 150, "_d_LAST_MONTH_SALE_DATE": 82,
                       "_d_LAST_UPDATED_DATE": 82, "m_sd_qty": 78, "m_sd_val": 92, "m_cs_qty": 78, "m_cs_val": 92, "m_diff": 92,
                       "m_hu_rec": 70, "m_hu_dis": 78, "m_hu_prd": 62, "m_mtd_sale": 86, "m_cont": 62,
                       "_d_REMARKS": 150, "_d_ACTION_POINTS": 150, "_d_ACTION_TAKEN": 150}}


def _config(refresh=False):
    """Until an admin saves, the report's bands, order and colours are the layout (nothing is written); after a save the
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
