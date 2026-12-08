"""Vertical Explorer and ALL-GRID Explorer: DFS's two "MR-ST-MJ vertical" inventory reports as drill-down trees
(V2Pulse addition, same engine as the ST-MJ Explorer - pulse/modules/mis_explorer_engine.py).

THE NUMBERS ARE DFS'S OWN. DFS publishes the inventory reports as SILVER views; V2Pulse already copies them once a day
(PULSE.SP_REFRESH_INV_MRST_VERT, task PULSE.TASK_REFRESH_INV_MRST_VERT, log PULSE.INV_MRST_VERT_META) into

    V2RETAIL.PULSE.INV_MRST_VERT_DAY        <- SILVER.VW_INV_MR_ST_MJ_VERTICAL           store x maj-cat x source x SLOC, a day per SNAP_DATE
    V2RETAIL.PULSE.INV_MRST_VERT_ALL_GRID   <- SILVER.VW_INV_MR_ST_MJ_VERTICAL_ALL_GRID  the same x grid attribute x value, latest day

and both explorers read those copies - there is no build of their own. Rebuild re-runs that procedure (forced).

TWO RULES THE REPORTS FORCE ON A TOTAL:
  * STOCK SOURCES MUST NOT BE ADDED UP. The views' OP/IN/OUT/CL columns sum every source of a row, and the LQUA WM bins
    of a DC are the same pieces as its SAP stock (28-Oct-2026: SAP 10.24 Cr + WM + hub/BCG/PTL = 13.11 Cr). The
    explorers therefore show stock per source only - SAP_, WM_, HUB_, BCG_, PTL_ columns (the vertical copy has them;
    for ALL-GRID they are the view's columns summed over that SRC) - and never the all-source ones.
  * ALL-GRID HOLDS EACH GRID ATTRIBUTE AS ITS OWN ROWS (GRID_COL = vendor, MRP, colour, size, fit, fabric MVGR 1/2,
    weave 1/2), so adding across attributes counts the same stock nine times and two attributes cannot be crossed.
    Exactly one attribute is in force (the spec's pick, default vendor); its values are the drill level "GV".
    The view fills its sale plan columns under fabric MVGR 1 only.
"""
import collections
import logging
import threading
import time

from .mis_explorer_engine import Explorer, make_reader

log = logging.getLogger("pulse.inv_vert_explorer")
SCH = "V2RETAIL.PULSE"
T_DAY, T_GRID, T_META = f"{SCH}.INV_MRST_VERT_DAY", f"{SCH}.INV_MRST_VERT_ALL_GRID", f"{SCH}.INV_MRST_VERT_META"
REFRESH_PROC = f"{SCH}.SP_REFRESH_INV_MRST_VERT"

_read, _connect = make_reader("mis-inv-vert-explorer")

# the stock sources: column prefix -> (SRC value, label)
SOURCES = collections.OrderedDict([("SAP", ("ET_STOCK_DATA", "SAP stock")), ("WM", ("LQUA", "WM bins (DC)")),
                                   ("HUB", ("ZWM_PRD_HUB", "Hub")), ("BCG", ("ET_ZWM_PRD_BCG_REP_RFC", "BCG (RDC)")),
                                   ("PTL", ("ET_ZWM_PTL_STK_RFC", "PTL"))])
STOCK_MEAS = ["OP_Q", "OP_V", "IN_Q", "OUT_Q", "CL_Q", "CL_V", "NEG_Q", "NEG_V"]


def _fmt(c):
    return "v" if c.endswith("_V") else "q"


def _lab(c):
    return c.replace("__", " ").replace("_", " ")


# ══ meta: the copies' load log ═════════════════════════════════════════════════════════════════════════
_META_CACHE = {"at": 0.0, "val": None}
_thread = {"t": None, "by": None, "at": None}


def _log(refresh=False):
    """The copies' last loads (both tables load in one run) and their column names."""
    if not refresh and _META_CACHE["val"] is not None and time.time() - _META_CACHE["at"] < 60:
        return _META_CACHE["val"]
    try:
        _n, rows = _read(f"SELECT RUN_ID, AS_OF_DATE, STATUS, STARTED_AT, FINISHED_AT, ROWS_V, ROWS_G, MSG FROM {T_META}"
                         f" ORDER BY STARTED_AT DESC NULLS LAST, RUN_ID DESC LIMIT 20")
    except Exception as e:  # noqa: BLE001
        if "does not exist" in str(e) or "not authorized" in str(e):
            rows = []
        else:
            raise
    hist = []
    for r in rows:
        h = dict(zip(["run_id", "as_of", "status", "started_at", "finished_at", "rows_v", "rows_g", "error"], r))
        for k in ("as_of", "started_at", "finished_at"):
            h[k] = h[k].isoformat() if h[k] is not None and hasattr(h[k], "isoformat") else h[k]
        # the page's words: a load in progress is BUILDING
        h["status"] = "BUILDING" if h["status"] == "RUNNING" else h["status"]
        h["requested_by"] = None
        hist.append(h)
    _n, cols = _read("SELECT TABLE_NAME, COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE'"
                     " AND TABLE_NAME IN ('INV_MRST_VERT_DAY', 'INV_MRST_VERT_ALL_GRID') ORDER BY ORDINAL_POSITION")
    val = {"hist": hist, "cols": {t: [c for tt, c in cols if tt == t] for t in ("INV_MRST_VERT_DAY", "INV_MRST_VERT_ALL_GRID")}}
    _META_CACHE.update(at=time.time(), val=val)
    return val


def _meta_for(catalogue, rows_key, table_name, notices):
    def meta(refresh=False):
        lg = _log(refresh)
        hist = [dict(h, rows=h[rows_key]) for h in lg["hist"]]
        ok = next((h for h in hist if h["status"] == "OK"), None)
        latest = hist[0] if hist else None
        t = _thread["t"]
        if t is not None and t.is_alive() and (latest is None or latest["status"] != "BUILDING"):
            latest = {"status": "REQUESTED", "requested_by": _thread["by"], "as_of": None, "started_at": _thread["at"]}
        ready = None
        if ok:
            # build_id goes into every cache key: a new load is never answered from the old one's cache
            ready = dict(ok, build_id=f"{ok['run_id']}@{ok['started_at']}")
        cols = lg["cols"][table_name]
        return {"ready": ready, "latest": latest, "history": hist[:10],
                "cat": catalogue(cols) if ok and cols else None, "notices": notices}
    return meta


def _rebuild(ctx):
    """Re-run the copies' load now (forced), in the background - about 3 minutes; both explorers see it."""
    t = _thread["t"]
    if t is not None and t.is_alive():
        return {"queued": False, "status": "BUILDING"}
    last = (_log(True)["hist"] or [None])[0]
    if last and last["status"] == "BUILDING":
        return {"queued": False, "status": "BUILDING"}

    def run():
        conn = _connect(compute=True)
        try:
            conn.cursor().execute(f"CALL {REFRESH_PROC}(TRUE)")
        except Exception:  # noqa: BLE001 - the procedure logs its own failure in the META table
            log.exception("inventory vertical refresh failed")
        finally:
            conn.close()
            _META_CACHE["val"] = None
    th = threading.Thread(target=run, name="inv-vert-refresh", daemon=True)
    _thread.update(t=th, by=ctx.emp_code, at=time.strftime("%Y-%m-%dT%H:%M:%S"))
    th.start()
    _META_CACHE["val"] = None
    return {"queued": True}


def _groups(items_by_group):
    groups = [{"group": g, "cols": [{"id": i, "label": lab, "fmt": f, "sql": s} for i, lab, f, s in items]}
              for g, items in items_by_group if items]
    return {"groups": groups, "byId": {c["id"]: c for g in groups for c in g["cols"]}}


# ══ Vertical: store x maj-cat x source x SLOC, with the source split columns as they are ══════════════════
def _vert_catalogue(cols):
    have = set(cols)
    out = []
    for p, (_src, lab) in SOURCES.items():
        out.append((lab, [(c, _lab(c), _fmt(c), f"SUM({c})") for c in cols if c.startswith(p + "_")]))
    plan = [(c, _lab(c), _fmt(c), f"SUM({c})") for c in ("PL_SALE_Q", "PL_SALE_V", "PL_DISP_Q", "PL_DISP_V", "PL_CL_Q",
                                                          "PL_SHORT_Q", "PL_EXCESS_Q") if c in have]
    if "PL_CL_Q" in have and "PL_DISP_Q" in have:
        # fill rate on the group's own totals: closing stock over display plan (the copy's own rule, PL_CL_Q / PL_DISP_Q)
        plan.append(("PL_FR_PCT", "PL FR %", "p", "SUM(PL_CL_Q) * 100 / NULLIF(SUM(PL_DISP_Q), 0)"))
    out.append(("Sale plan · This month", plan))
    cat = _groups(out)
    cat["cols"] = cols
    return cat


VERT_LEVELS = collections.OrderedDict([
    ("ZONE", ("Zone", "ZONE_CODE", None)),
    ("REG", ("Region", "REGION_CODE", None)),
    ("STATE", ("State", "STATE", None)),
    ("CLUSTER", ("Cluster", "CLUSTER_CODE", "CLUSTER_HEAD_NAME")),
    ("ST", ("Store", "STORE_CODE", "STORE_NAME")),
    ("SM_REGION", ("SM region", "SM_REGION", None)),
    ("PLANT_TYPE", ("Plant type", "PLANT_TYPE", None)),
    ("ST_STAT", ("Store status", "STORE_STATUS", None)),
    ("SEG", ("Segment", "SEG", None)),
    ("DIV", ("Division", "DIV", None)),
    ("SUB_DIV", ("Sub-division", "SUB_DIV", None)),
    ("MAJ_CAT", ("Maj-cat", "MJ", None)),
    ("SRC", ("Source", "SRC", "LEG")),
    ("SLOC", ("SLOC", "SLOC", "SLOC_DESC")),
])
VERT = Explorer(
    key="invvert", prefix="/api/v1/mis/inv-vert-explorer", name="Vertical Explorer", read=_read, connect=_connect,
    meta=_meta_for(_vert_catalogue, "rows_v", "INV_MRST_VERT_DAY", [
        "Stock is shown per source (SAP, WM bins, hub, BCG, PTL) and never added across them: a DC's WM bins are the "
        "same pieces as its SAP stock."]),
    source=lambda ready: f"(SELECT * FROM {T_DAY} WHERE SNAP_DATE = '{ready['as_of']}')",
    source_label="SILVER.VW_INV_MR_ST_MJ_VERTICAL", levels=VERT_LEVELS,
    presets={"store": ["ZONE", "REG", "ST", "DIV", "SUB_DIV", "MAJ_CAT"],
             "product": ["DIV", "SUB_DIV", "MAJ_CAT", "ZONE", "ST"]},
    cfg_table=f"{SCH}.INV_VERT_EXP_CONFIG",
    default_cols=["SAP_CL_Q", "SAP_CL_V", "SAP_NEG_Q", "WM_CL_Q", "HUB_CL_Q", "BCG_CL_Q", "PTL_CL_Q", "PL_DISP_Q",
                  "PL_CL_Q", "PL_FR_PCT", "PL_SHORT_Q", "PL_EXCESS_Q"],
    tile_sql={"T_SAP_CL_V": "SUM(SAP_CL_V)", "T_SAP_CL_Q": "SUM(SAP_CL_Q)", "T_WM_CL_Q": "SUM(WM_CL_Q)",
              "T_PL_DISP_Q": "SUM(PL_DISP_Q)", "T_PL_CL_Q": "SUM(PL_CL_Q)"},
    grain=["STORE_CODE", "MJ", "SRC", "SLOC"],
    first_dims=[("STORE_CODE", "Store"), ("STORE_NAME", "Store name"), ("MJ", "Maj-cat"), ("SRC", "Source"),
                ("LEG", "Source name"), ("SLOC", "SLOC"), ("SLOC_DESC", "SLOC name")],
    search=["ST", "MAJ_CAT", "SUB_DIV", "DIV", "REG"], rank_sql="SUM(SAP_CL_V)", sort_re=r"^SAP_CL_V$",
    file_stem="ST_MJ_VERTICAL", rebuild=_rebuild)


# ══ ALL-GRID: the same x one grid attribute x its value; source split worked out from SRC ═════════════════
GRID_ATTRS = [("MERGE_VENDOR_NAME", "Vendor"), ("MRP", "MRP"), ("NEW_COLOR_CODE", "Colour"), ("NEW_SIZE_DESC", "Size"),
              ("M_FIT", "Fit"), ("M_FAB_MAIN_MVGR_1", "Fabric MVGR 1"), ("M_FAB_MAIN_MVGR_2", "Fabric MVGR 2"),
              ("M_WEAVE_01", "Weave 1"), ("M_WEAVE_02", "Weave 2")]


def _grid_catalogue(cols):
    have = set(cols)
    out = []
    for p, (src, lab) in SOURCES.items():
        out.append((lab, [(f"{p}_{m}", f"{p} {_lab(m)}", _fmt(m), f"SUM(IFF(SRC = '{src}', {m}, NULL))")
                          for m in STOCK_MEAS if m in have]))
    plan = [(c, "PL " + _lab(c[len("PL_CM__"):]), _fmt(c), f"SUM({c})")
            for c in ("PL_CM__SALE_Q", "PL_CM__SALE_V", "PL_CM__DISP_Q", "PL_CM__DISP_V", "PL_CM__SHORT_Q",
                      "PL_CM__EXCESS_Q") if c in have]
    if {"PL_CM__DISP_Q", "PL_CM__SHORT_Q", "PL_CM__EXCESS_Q"} <= have:
        # the view's own total rule: (display - short + excess) / display
        plan.append(("PL_CM__FR_PCT", "PL FR %", "p", "(SUM(PL_CM__DISP_Q) - NVL(SUM(PL_CM__SHORT_Q), 0)"
                     " + NVL(SUM(PL_CM__EXCESS_Q), 0)) * 100 / NULLIF(SUM(PL_CM__DISP_Q), 0)"))
    out.append(("Sale plan · This month", plan))
    cat = _groups(out)
    cat["cols"] = cols + ["ZONE"]
    return cat


GRID_LEVELS = collections.OrderedDict([
    ("ZONE", ("Zone", "ZONE", None)),
    ("REG", ("Region", "REG", None)),
    ("STATE", ("State", "STATE", None)),
    ("ST", ("Store", "ST_CD", "ST_NM")),
    ("ST_TYP", ("Store type", "ST_TYP", None)),
    ("ST_STAT", ("Store status", "ST_STAT", None)),
    ("SEG", ("Segment", "SEG", None)),
    ("DIV", ("Division", "DIV", None)),
    ("SUB_DIV", ("Sub-division", "SUB_DIV", None)),
    ("MAJ_CAT", ("Maj-cat", "MJ", None)),
    ("SRC", ("Source", "SRC", None)),
    ("SLOC", ("SLOC", "SLOC", "SLOC_DESC")),
    ("GV", ("Grid value", "GRID_VAL", None)),
])
# zone is not in the ALL-GRID view: the store's zone as the vertical copy has it (same labels: DC/HUB, (not mapped))
GRID_SRC = (f"(SELECT g.*, NVL(z.ZONE_CODE, '(not mapped)') AS ZONE FROM {T_GRID} g LEFT JOIN"
            f" (SELECT STORE_CODE, MAX(ZONE_CODE) AS ZONE_CODE FROM {T_DAY}"
            f" WHERE SNAP_DATE = (SELECT MAX(SNAP_DATE) FROM {T_DAY}) GROUP BY 1) z ON z.STORE_CODE = g.ST_CD)")


def _grid_source(ready):
    return GRID_SRC


GRID_SAP_V = "SUM(IFF(SRC = 'ET_STOCK_DATA', CL_V, NULL))"
GRID = Explorer(
    key="invgrid", prefix="/api/v1/mis/inv-grid-explorer", name="ALL-GRID Explorer", read=_read, connect=_connect,
    meta=_meta_for(_grid_catalogue, "rows_g", "INV_MRST_VERT_ALL_GRID", [
        "One grid attribute at a time: the view keeps each attribute (vendor, MRP, colour...) as its own rows, so they "
        "cannot be added or crossed. Stock is per source, never added across them (a DC's WM bins are its SAP stock "
        "again). The sale plan columns are filled under Fabric MVGR 1 only."]),
    source=_grid_source, source_label="SILVER.VW_INV_MR_ST_MJ_VERTICAL_ALL_GRID", levels=GRID_LEVELS,
    presets={"store": ["ZONE", "REG", "ST", "MAJ_CAT", "GV"], "product": ["DIV", "SUB_DIV", "MAJ_CAT", "GV", "ST"]},
    cfg_table=f"{SCH}.INV_GRID_EXP_CONFIG",
    default_cols=["SAP_CL_Q", "SAP_CL_V", "WM_CL_Q", "HUB_CL_Q", "BCG_CL_Q", "PTL_CL_Q", "PL_CM__DISP_Q",
                  "PL_CM__FR_PCT", "PL_CM__SHORT_Q", "PL_CM__EXCESS_Q"],
    tile_sql={"T_SAP_CL_V": GRID_SAP_V, "T_SAP_CL_Q": "SUM(IFF(SRC = 'ET_STOCK_DATA', CL_Q, NULL))",
              "T_WM_CL_Q": "SUM(IFF(SRC = 'LQUA', CL_Q, NULL))", "T_PL_DISP_Q": "SUM(PL_CM__DISP_Q)",
              "T_PL_SHORT_Q": "SUM(PL_CM__SHORT_Q)", "T_PL_EXCESS_Q": "SUM(PL_CM__EXCESS_Q)"},
    grain=["ST_CD", "MJ", "SRC", "SLOC", "GRID_VAL"],
    first_dims=[("ST_CD", "Store"), ("ST_NM", "Store name"), ("MJ", "Maj-cat"), ("GRID_VAL", "Grid value"),
                ("SRC", "Source"), ("SLOC", "SLOC"), ("SLOC_DESC", "SLOC name")],
    search=["ST", "MAJ_CAT", "GV", "SUB_DIV", "DIV", "REG"], rank_sql=GRID_SAP_V, sort_re=r"^SAP_CL_V$",
    file_stem="ST_MJ_ALL_GRID", rebuild=_rebuild,
    pick={"key": "GRID", "col": "GRID_COL", "label": "Grid attribute", "default": "MERGE_VENDOR_NAME",
          "options": [{"value": v, "label": lab} for v, lab in GRID_ATTRS]})


def routers():
    return [VERT.router, GRID.router]

