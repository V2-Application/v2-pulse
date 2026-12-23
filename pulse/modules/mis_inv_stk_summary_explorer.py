"""INVENTORY SUMMARY (22-Dec-2026: + DC and HUB plants, tree PLANT TYPE > PLANT > ...) - store stock OPENING / PURCHASE / SALE / CLOSING, month wise, as a tree (21-Dec-2026, V64150: "stock opening
stock, purchase, sale, closing detailed report; the hierarchy PLANT > SLOC > MJ_CAT > MJ_CAT DESCRIPTION > MOVEMENT IN-OUT; in
Inventory REPORTS > INVENTORY SUMMARY; all data in Snowflake; also a one-liner dashboard"). Stores only, month, qty and value,
PURCHASE = every 101 receipt (the user's choices).

The MIS Excel grid /mis/inv-stk-summary, opened from Reports > Inventory > REPORTS > INVENTORY SUMMARY (deploy/add_inv_stk_summary.sql).
It reads V2RETAIL.PULSE.INV_STK_SUMMARY_MONTH (snowflake/warehouse/inventory-summary/inv_stk_summary.sql): month x store x SLOC x
maj-cat x line, built from the SAP daily stock snapshot (BRONZE.ET_STOCK_DATA - opening at the previous month end, closing at the
month end or the latest day) and the SAP material documents (BRONZE.MATDOC - one line per movement type and direction). A STOCK
DIFFERENCE line carries what the snapshot moved without a material document (mostly SLOC 0013 / 0099), so every level adds up:
OPENING + PURCHASE - SALE + OTHER IN - OTHER OUT + DIFFERENCE = CLOSING. Movement values are qty x the store's moving average price.

The month is the page's pick (one month at a time: opening and closing stock cannot be added across months). Load log
PULSE.INV_STK_SUMMARY_META; the daily task refreshes the current and the previous month (PULSE.SP_REFRESH_INV_STK_SUMMARY(FALSE));
Rebuild runs the same now.
"""
import collections
import datetime
import logging
import threading
import time

from .mis_explorer_engine import Explorer, make_reader

log = logging.getLogger("pulse.inv_stk_summary")
SCH = "V2RETAIL.PULSE"
T = f"{SCH}.INV_STK_SUMMARY_MONTH"
T_META = f"{SCH}.INV_STK_SUMMARY_META"
PROC = f"{SCH}.SP_REFRESH_INV_STK_SUMMARY"
CFG_TABLE = f"{SCH}.INV_STK_SUMMARY_EXP_CONFIG"   # made by the engine on an admin's first save

_read, _connect = make_reader("mis-inv-stk-summary")

# (id, column, label, band) - qty then value under each block, in the report's order
BANDS = [("OPEN", "OPENING STOCK"), ("PUR", "PURCHASE"), ("SALE", "SALE"), ("OTH_IN", "OTHER IN"), ("OTH_OUT", "OTHER OUT"),
         ("DIFF", "STOCK DIFFERENCE"), ("CLOSE", "CLOSING STOCK")]
MEASURES = []
for _p, _b in BANDS:
    MEASURES.append({"id": f"m_{_p.lower()}_q", "col": f"{_p}_Q", "label": "QTY", "fmt": "q", "band": _b})
    MEASURES.append({"id": f"m_{_p.lower()}_v", "col": f"{_p}_V", "label": "VALUE", "fmt": "v", "band": _b})

DIMS = [("PLANT_TYPE", "PLANT TYPE"), ("PLANT", "PLANT"), ("PLANT_NAME", "PLANT NAME"), ("SLOC", "SLOC"), ("SLOC_DESC", "SLOC NAME"), ("MJ_CAT", "MJ_CAT"),
        ("MJ_CAT_DESC", "MJ_CAT DESCRIPTION"), ("MOVE_CODE", "MOVE CODE"), ("MOVEMENT", "MOVEMENT IN-OUT")]
BASE_COLS = sorted({m["col"] for m in MEASURES} | {d for d, _l in DIMS} |
                   {"MONTH_START", "AS_OF_DATE", "ZONE", "REGION", "STATE", "ST_STAT", "SEG", "DIVISION", "SUB_DIVISION",
                    "LINE_NO", "MOVE_TYPE", "DIRECTION", "MOVE_GROUP", "IN_Q", "OUT_Q", "REFRESHED_AT"})

LEVELS = collections.OrderedDict([
    ("PLANT_TYPE", ("PLANT TYPE", "PLANT_TYPE", None)),   # 22-Dec-2026: STORE / DC / HUB on top
    ("PLANT", ("PLANT", "PLANT", "PLANT_NAME")),
    ("SLOC", ("SLOC", "SLOC", "SLOC_DESC")),
    ("MJ_CAT", ("MJ_CAT", "MJ_CAT", None)),
    ("MJ_DESC", ("MJ_CAT DESCRIPTION", "MJ_CAT_DESC", None)),
    ("MOVE", ("MOVEMENT IN-OUT", "MOVE_CODE", "MOVEMENT")),
    ("MOVE_GROUP", ("MOVE GROUP", "MOVE_GROUP", None)),
    ("DIRECTION", ("IN / OUT", "DIRECTION", None)),
    ("ZONE", ("ZONE", "ZONE", None)),
    ("REGION", ("REGION", "REGION", None)),
    ("STATE", ("STATE", "STATE", None)),
    ("ST_STAT", ("STORE STATUS", "ST_STAT", None)),
    ("SEG", ("SEGMENT", "SEG", None)),
    ("DIV", ("DIVISION", "DIVISION", None)),
    ("SUB_DIV", ("SUB-DIVISION", "SUB_DIVISION", None)),
])
TREE = ["PLANT_TYPE", "PLANT", "SLOC", "MJ_CAT", "MJ_DESC", "MOVE"]

# the month pick: options are read from the table on every meta call (newest first)
PICK = {"key": "MONTH", "col": "MONTH_START", "label": "Month", "default": None, "options": []}


def _catalogue():
    groups = collections.OrderedDict()
    for m in MEASURES:
        groups.setdefault(m["band"], []).append({"id": m["id"], "label": m["label"], "fmt": m["fmt"], "sql": f"SUM({m['col']})"})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


_META = {"at": 0.0, "val": None}
_thread = {"t": None, "by": None, "at": None}


def _iso(v):
    return v.isoformat() if v is not None and hasattr(v, "isoformat") else v


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 120:
        return _META["val"]
    try:
        _n, rows = _read(f"SELECT RUN_ID, AS_OF_DATE, STATUS, STARTED_AT, FINISHED_AT, ROWS_N, MSG, FULL_RUN, FROM_MONTH FROM {T_META}"
                         f" ORDER BY STARTED_AT DESC NULLS LAST, RUN_ID DESC LIMIT 20")
        _n, months = _read(f"SELECT MONTH_START, MAX(AS_OF_DATE) FROM {T} GROUP BY 1 ORDER BY 1 DESC")
    except Exception as e:  # noqa: BLE001
        if "does not exist" in str(e) or "not authorized" in str(e):
            rows, months = [], []
        else:
            raise
    hist = []
    for r in rows:
        h = dict(zip(["run_id", "as_of", "status", "started_at", "finished_at", "rows", "error", "full", "from_month"], r))
        for k in ("as_of", "started_at", "finished_at", "from_month"):
            h[k] = _iso(h[k])
        h["status"] = "BUILDING" if h["status"] == "RUNNING" else h["status"]
        h["requested_by"] = None
        hist.append(h)
    ok = next((h for h in hist if h["status"] == "OK"), None)
    latest = hist[0] if hist else None
    t = _thread["t"]
    if t is not None and t.is_alive() and (latest is None or latest["status"] != "BUILDING"):
        latest = {"status": "REQUESTED", "requested_by": _thread["by"], "as_of": None, "started_at": _thread["at"]}
    # month options, newest first: "Dec-2026 (till 20-Dec)" for a month whose closing is not its month end
    opts = []
    for m, asof in months:
        m = m if isinstance(m, datetime.date) else datetime.date.fromisoformat(str(m)[:10])
        asof = asof if isinstance(asof, (datetime.date, type(None))) else datetime.date.fromisoformat(str(asof)[:10])
        nxt = (m.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)
        lab = m.strftime("%b-%Y").upper()
        if asof and asof < nxt - datetime.timedelta(days=1):
            lab += " (TILL %s)" % asof.strftime("%d-%b").upper()
        opts.append({"value": m.isoformat(), "label": lab})
    PICK["options"] = opts
    PICK["default"] = opts[0]["value"] if opts else None
    ready = dict(ok, build_id=f"{ok['run_id']}@{ok['finished_at']}") if ok and opts else None
    val = {"ready": ready, "latest": latest, "history": hist[:10], "cat": _catalogue() if ready else None,
           "notices": ["One month at a time (pick the month): OPENING = stock at the previous month end, CLOSING = stock at the month "
                       "end (the current month: the latest day). Stores, DCs and HUBs (PLANT TYPE), SAP stock snapshot + material documents. PURCHASE = "
                       "every 101 receipt (vendor GRN and stock-transfer receipts), SALE = 251 sale less 252 returns, OTHER IN / OUT "
                       "= every other movement (SLOC and plant transfers, consumption, ...). STOCK DIFFERENCE = what the stock "
                       "snapshot moved without a material document (mostly SLOC 0013 / 0099), so OPENING + PURCHASE - SALE + OTHER "
                       "IN - OTHER OUT + DIFFERENCE = CLOSING. Movement value = qty x the store's moving average price."]}
    _META.update(at=time.time(), val=val)
    return val


def _rebuild(ctx):
    """Refresh the current and the previous month now (the daily task's run), in the background."""
    t = _thread["t"]
    if t is not None and t.is_alive():
        return {"queued": False, "status": "BUILDING"}
    last = (_meta(True)["history"] or [None])[0]
    if last and last["status"] == "BUILDING":
        return {"queued": False, "status": "BUILDING"}

    def run():
        conn = _connect(compute=True)
        try:
            conn.cursor().execute(f"CALL {PROC}(FALSE)")
        except Exception:  # noqa: BLE001 - the procedure logs its own failure in the META table
            log.exception("inventory summary refresh failed")
        finally:
            conn.close()
            _META["val"] = None
    th = threading.Thread(target=run, name="inv-stk-summary-refresh", daemon=True)
    _thread.update(t=th, by=ctx.emp_code, at=time.strftime("%Y-%m-%dT%H:%M:%S"))
    th.start()
    _META["val"] = None
    return {"queued": True}


EXP = Explorer(
    key="invstksum", prefix="/api/v1/mis/inv-stk-summary", name="Inventory Summary", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: T,
    source_label="BRONZE.ET_STOCK_DATA (stock snapshot) + BRONZE.MATDOC (material documents) -> PULSE.INV_STK_SUMMARY_MONTH",
    levels=LEVELS,
    presets={"store": TREE, "product": ["MJ_CAT", "MJ_DESC", "MOVE"]},
    cfg_table=CFG_TABLE,
    default_cols=[m["id"] for m in MEASURES],
    tile_sql={"T_ST": "COUNT(DISTINCT PLANT)", "T_OPEN_Q": "SUM(OPEN_Q)", "T_OPEN_V": "SUM(OPEN_V)", "T_PUR_Q": "SUM(PUR_Q)",
              "T_PUR_V": "SUM(PUR_V)", "T_SALE_Q": "SUM(SALE_Q)", "T_SALE_V": "SUM(SALE_V)", "T_CLOSE_Q": "SUM(CLOSE_Q)",
              "T_CLOSE_V": "SUM(CLOSE_V)"},
    grain=["PLANT_TYPE", "PLANT", "SLOC", "MJ_CAT", "MOVE_CODE"],   # a plant has one type: the grain stays unique
    first_dims=DIMS,
    unique_grain=True,
    detail_levels=[],
    search=["PLANT_TYPE", "PLANT", "SLOC", "MJ_CAT", "MJ_DESC", "MOVE"], rank_sql="SUM(CLOSE_V)",
    sort_re=r"^$",   # rows in code order: plants, SLOCs, maj-cats A-Z and the movement lines 000 .. 999 (engine opt-in)
    file_stem="INVENTORY_SUMMARY", rebuild=_rebuild, pick=PICK)
_engine_config = EXP.config

# Excel look as the other MIS grids: headings #DAE3F3, Calibri 8, thin borders; names left
HEAD = {"al": "c", "bg": "#DAE3F3", "fc": "#000000", "b": 1, "wr": 1, "ff": "Calibri", "fs": 8, "bd": "a"}
CELL = {"al": "c", "fc": "#000000", "ff": "Calibri", "fs": 8, "bd": "a"}
LEFT = ("PLANT_NAME", "SLOC_DESC", "MJ_CAT_DESC", "MOVEMENT")


def _default_formats():
    out = {}
    for d, _l in DIMS:
        out["_d_" + d] = {"head": dict(HEAD), "cell": dict(CELL, **({"al": "l"} if d in LEFT else {}))}
    for m in MEASURES:
        bold = m["band"] in ("OPENING STOCK", "CLOSING STOCK")
        out[m["id"]] = {"head": dict(HEAD), "cell": dict(CELL, **({"b": 1} if bold else {})),
                        "num": {"dec": 0, "sep": "in", "blank": "dash"}}
    return out


def _default_layout():
    groups = collections.OrderedDict()
    for m in MEASURES:
        groups.setdefault(m["band"], []).append(m["id"])
    w = {"_d_PLANT_TYPE": 62, "_d_PLANT": 56, "_d_PLANT_NAME": 140, "_d_SLOC": 48, "_d_SLOC_DESC": 110, "_d_MJ_CAT": 60, "_d_MJ_CAT_DESC": 130,
         "_d_MOVE_CODE": 60, "_d_MOVEMENT": 170}
    w.update({m["id"]: (86 if m["fmt"] == "v" else 70) for m in MEASURES})
    return {"order": ["_d_" + d for d, _l in DIMS] + [m["id"] for m in MEASURES],
            "groups": [{"name": b, "cols": cols} for b, cols in groups.items()],
            "frozen": {"_d_PLANT_TYPE": 1, "_d_PLANT": 1, "_d_PLANT_NAME": 1},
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
