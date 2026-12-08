"""AUDIT SCRAP SALE - SALES CONSILDATE Excel grid (02-Dec-2026, Pinku: "AUDIT SCRAP SALE REPORT in Excel format", chose
"Excel grid like T&A GRC"): the MIS explorer page (Excel filter row under SUB TOTAL, frozen columns, Detail / Tree,
row / column selection, Excel download) over the Audit SCRAP SALE REPORT sheet SALES CONSILDATE.
Shown inside the dynamic report a60d93aa (AUDIT SCRAP SALE REPORT - Detailed), tab "Bill detail (Excel)" by the add-on
static/assets/pulse-scrapgrid.js.

DATA: V2RETAIL.PULSE.V_AUDIT_SCRAP_SALE_CONSOLIDATE - scrap article POS bill lines of the current month (1st .. yesterday
IST), returns negative; fast copy refreshed by TASK_AUDIT_FAST_REFRESH. One grid row = date x store x bill x article x bill
type (the same as the Excel; two POS lines of one article on one bill are added up, LINES shows 2).
"""
import collections
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
VIEW_ = f"{SCH}.V_AUDIT_SCRAP_SALE_CONSOLIDATE"
# "DATE" is renamed (a keyword as a bare column name); LINE_CNT counts the POS lines behind a grid row
SRC = ("(SELECT \"DATE\" AS BILL_DATE, ST_CD, REG, ST_NM, ZONE, BILL_NO, ART, ART_DES, SALE_QTY, VALUE, BILL_TYPE, "
       f"AS_OF_DATE, 1 AS LINE_CNT FROM {VIEW_})")

_read, _connect = make_reader("mis-audit-scrap")
_META = {"at": 0.0, "val": None}


def _m(cid, col, label, band, sql=None, fmt="q"):
    return {"id": cid, "col": col, "label": label, "kind": "measure", "fmt": fmt, "qty": False,
            "sql": sql or f"SUM({col})", "band": band, "shown": True}


MEASURES = [
    _m("x_qty", "SALE_QTY", "SALE_QTY", "SALES CONSILDATE"),
    _m("x_val", "VALUE", "VALUE", "SALES CONSILDATE"),
    _m("x_lines", "LINE_CNT", "LINES", "EXTRA"),
]
# detail columns in the Excel's order (DATE .. ART_DES), BILL_TYPE (extra, not in the Excel) goes last in the layout
DIMS = [("BILL_DATE", "DATE"), ("ST_CD", "ST_CD"), ("REG", "REG"), ("ST_NM", "ST_NM"), ("ZONE", "ZONE"),
        ("BILL_NO", "BILL_NO"), ("ART", "ART"), ("ART_DES", "ART_DES"), ("BILL_TYPE", "BILL_TYPE")]
BASE_COLS = sorted({c["col"] for c in MEASURES} | {d for d, _l in DIMS} | {"AS_OF_DATE"})
LEVELS = collections.OrderedDict([
    ("ZONE", ("ZONE", "ZONE", None)), ("REG", ("REG", "REG", None)), ("ST", ("STORE", "ST_CD", "ST_NM")),
    ("DATE", ("DATE", "BILL_DATE", None)), ("ART", ("ARTICLE", "ART", "ART_DES")), ("BILL_TYPE", ("BILL TYPE", "BILL_TYPE", None)),
    ("BILL", ("BILL NO", "BILL_NO", None))])


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": c["label"].strip(), "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(AS_OF_DATE), MIN(\"DATE\"), MAX(\"DATE\"), COUNT(*) FROM {VIEW_}")
    as_of, d0, d1, n = rows[0] if rows else (None, None, None, 0)
    iso = lambda d: d.isoformat() if hasattr(d, "isoformat") else str(d or "")[:10]   # noqa: E731
    ready = None
    if n:
        ready = {"run_id": iso(as_of), "as_of": iso(as_of), "status": "OK", "started_at": None, "finished_at": None,
                 "rows": int(n), "requested_by": None, "build_id": f"{iso(as_of)}:{iso(d0)}:{iso(d1)}:{int(n)}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": [f"Audit SCRAP SALE REPORT - sheet SALES CONSILDATE: scrap article POS bill lines {iso(d0)} to {iso(d1)} "
                       "(current month, 1st to yesterday). Returns are negative. BILL_TYPE and LINES are extra (not in the Excel)."]}
    _META.update(at=time.time(), val=val)
    return val


def _src(ready):
    return SRC


EXP = Explorer(
    key="auditscrap", prefix="/api/v1/mis/audit-scrap-sale", name="Audit Scrap Sale", read=_read, connect=_connect,
    meta=_meta, source=_src, source_label="PULSE.V_AUDIT_SCRAP_SALE_CONSOLIDATE (POS scrap bill lines)",
    levels=LEVELS,
    presets={"store": ["ZONE", "REG", "ST"], "product": ["DATE", "ART", "BILL_TYPE", "BILL"]},
    cfg_table=f"{SCH}.AUDIT_SCRAP_EXP_CONFIG",   # made by the engine on an admin's first save
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_VAL": "SUM(VALUE)", "T_QTY": "SUM(SALE_QTY)", "T_BILLS": "COUNT(DISTINCT BILL_NO)",
              "T_ST": "COUNT(DISTINCT ST_CD)", "T_LINES": "SUM(LINE_CNT)"},
    grain=["BILL_DATE", "ST_CD", "BILL_NO", "ART", "BILL_TYPE"],
    first_dims=DIMS,
    unique_grain=False,
    detail_levels=[],
    level_order={"DATE": "1", "ZONE": "1", "REG": "1"},
    search=["ST", "ART", "BILL"], rank_sql="SUM(VALUE)",
    sort_re=r"^x_val$", file_stem="AUDIT_SCRAP_SALE",
    grain_order={"BILL_DATE": "BILL_DATE", "ST_CD": "ST_CD"})
_engine_config = EXP.config


def _default_layout():
    return {"order": ["_d_" + d for d, _l in DIMS if d != "BILL_TYPE"] + ["x_qty", "x_val", "_d_BILL_TYPE", "x_lines"],
            "groups": [],
            "frozen": {"_d_BILL_DATE": 1, "_d_ST_CD": 1}}


def _config(refresh=False):
    """Until an admin saves a layout, the Excel's column order is the layout (nothing is written)."""
    v = _engine_config(refresh)
    if not v.get("updated_by"):
        v = dict(v, layout=dict(_default_layout(), **(v.get("layout") or {})))
    return v


EXP.config = _config
router = EXP.router
