"""T&A GRC PEND DASHBOARDS (19-Nov-2026, phase 2): the grouped tabs of the V2Pulse report "GRC-PEND PO-wise (T&A)"
(Dynamic report b7398d21) - Rows by, DIV_DSBD, SB-DIV DSBD, MAJ-CAT, VD DSBD, RTNG DSBD, MAJ-RTNG - on the explorer page as
Excel-style drill-downs (Grand total, a sub-total per group, resize / auto-fit, per-column decimals). Same engine as the
T&A Routing Explorer; the PO-line sheets (GRC PEND CLR, REVALIDATION) are mis_tna_grc_explorer.py.

DATA: V2RETAIL.PULSE.V_BI_TNA_GRC_PEND_RPT - the report's own view (one row per GRC-pending PO x article line, with the
per-line flags the dashboards add up: LINE_F, N_M0.., Q_M0_W1.., O3_N.., PR_TD_N.., RTNG_OVR_F..). No Snowflake change.

COLUMNS / TABS: generated from the report's settings (mis_tna_grc_dsbd_cols.py, by
reports/tna_grc_pend_ui_20261119/build_grc_dsbd.py): every value column with the dataset's own formula, each tab's rows
and columns in the tab's order. Views (?rpt=): rows, div, subdiv, majcat, vd, rtng, majrtng - the page opens each with its
tab's levels and its own column set (a preset's own columns), so one admin layout serves all seven.
"""
import collections
import threading
import time
from datetime import datetime, timedelta

from .mis_explorer_engine import Explorer, RollupReq, make_reader
from .mis_tna_grc_cols import LEVELS as _GRC_LEVELS
from .mis_tna_grc_dsbd_cols import MEASURES, TABS, LEVELS as _TAB_LEVELS
from . import mis_tna_grc_explorer as GRC
from .mis_var_explorer import IST

SCH = GRC.SCH

_read, _connect = make_reader("mis-tna-grc-dsbd")
_META = {"at": 0.0, "val": None}


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": GRC._label(c["label"]), "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": GRC.BASE_COLS + _EXTRA_COLS}


def _meta(refresh=False):
    """Ready = the PO-line explorer's (same view, same build); the month labels {M0}.. come from it too."""
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    g = GRC._meta(refresh)
    ready = g["ready"]
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": ["The T&A GRC-PEND report's dashboard tabs: every GRC-pending PO line of the T&A report "
                       "(PULSE.V_BI_TNA_GRC_PEND_RPT), added up by the tab's rows. Qty in 000 and value in lakh, as in the "
                       "report. Refreshed every morning with the T&A report."]}
    _META.update(at=time.time(), val=val)
    return val


# levels: the PO-line explorer's filters + the tabs' own rows (routing step, vendor, seg / div, ex-factory month, status)
LEVELS = collections.OrderedDict((k, (lab, col, None)) for k, lab, col in _GRC_LEVELS)
for k, lab, col in _TAB_LEVELS:
    if k not in LEVELS:
        LEVELS[k] = (lab, col, "VENDOR_NAME" if k == "VENDOR_CODE" else None)
_EXTRA_COLS = sorted({v[1] for v in LEVELS.values()} | {"VENDOR_NAME", "DEPT", "SUB_DEPT", "LINE_F", "PEND_Q_K", "PEND_V_L", "O3_N"}
                     | {c["sql"][4:-1] for c in MEASURES if c["sql"].startswith(("SUM(", "MAX(")) and c["sql"].count("(") == 1})

EXP = Explorer(
    key="tnagrcd", prefix="/api/v1/mis/tna-grc-dsbd", name="T&A GRC Pending Dashboards", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: GRC.SRC, source_label="PULSE.V_BI_TNA_GRC_PEND_RPT (T&A GRC-PEND report)",
    levels=LEVELS,
    presets={"store": ["DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY"], "product": ["VENDOR_CODE"]},
    cfg_table=f"{SCH}.TNA_GRC_DSBD_CONFIG",          # made by the engine on an admin's first save (CREATE TABLE IF NOT EXISTS)
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_LINES": "SUM(LINE_F)", "T_Q": "SUM(PEND_Q_K)", "T_V": "SUM(PEND_V_L)", "T_O3": "SUM(O3_N)"},
    grain=["S_NO"],
    first_dims=[("PO_NO", "PO NO"), ("VENDOR_NAME", "VENDOR NAME"), ("MAJOR_CATEGORY", "MAJ CAT"), ("STATUS", "CRNT STAT"),
                ("DEPT", "DEPT"), ("SUB_DEPT", "SUB DEPT")],   # DEPT / SUB DEPT: the RTNG tab's lead columns
    detail_levels=[],
    level_order={k: "1" for k in LEVELS},             # by name; routing steps are named "01 PO CREATED" .. (sequence order)
    lead_dims=[("DEPT", "DEPT"), ("SUB_DEPT", "SUB DEPT")],   # one value per routing step (the page shows them on RTNG only)
    rollup=True,
    search=["VENDOR_CODE", "MAJOR_CATEGORY", "SUB_DIVISION", "RTNG_STEP", "STATUS"], rank_sql="SUM(LINE_F)",
    sort_re=r"^line_f$", file_stem="TNA_GRC_DSBD")
_engine_config = EXP.config


def _default_layout():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append(c["id"])
    return {"order": [c["id"] for c in MEASURES], "groups": [{"name": g, "cols": ids} for g, ids in groups.items()]}


def _config(refresh=False):
    """Until an admin saves a layout of their own, the report's blocks are the layout (nothing is written)."""
    v = _engine_config(refresh)
    if not v.get("updated_by"):
        v = dict(v, layout=dict(_default_layout(), **(v.get("layout") or {})))
    return dict(v, tabs={k: t["cols"] for k, t in TABS.items()})   # each tab's own columns (the page's ?rpt= views)


EXP.config = _config

# ── WARM-UP: after each T&A build (09:15 - 12:15 IST) each tab's opening drill-down is asked for once, exactly as the
# page asks (its levels and its own columns; /rollup is cached by SQL), so the first viewer gets it from the cache.
# 03-Dec-2026: the T&A chain now builds by ~07:16 IST (PO_WISE 06:50, RPT 07:05, retries 07:50 / 08:50) - warm just after it
WARM_AT = [(7, 24), (8, 24), (9, 24), (10, 24)]


def _warm_once():
    fn = getattr(EXP, "rollup_data", None)
    if fn is None:
        return
    try:
        _meta(refresh=True)
        for t in TABS.values():
            fn(RollupReq(levels=t["rows"], cols=t["cols"]))
    except Exception as e:  # noqa: BLE001 - a warm-up never breaks the page
        print("tna-grc-dsbd warm-up:", e)


def _warm_loop():
    time.sleep(110)
    _warm_once()
    while True:
        now = datetime.now(IST)
        nxt = min(now.replace(hour=h, minute=mi, second=0, microsecond=0) + timedelta(days=1)
                  if now.replace(hour=h, minute=mi, second=0, microsecond=0) <= now
                  else now.replace(hour=h, minute=mi, second=0, microsecond=0) for h, mi in WARM_AT)
        time.sleep(max(60.0, (nxt - now).total_seconds()))
        _warm_once()


threading.Thread(target=_warm_loop, name="tna-grc-dsbd-warm", daemon=True).start()

router = EXP.router
