"""B&M DASHBOARD as an MIS Excel grid (14-Dec-2026, Pinku: "enhance the report same like the GRC PO pend wise report grid
format, with filter and everything"): /mis/bm-dsbd, in the look of the T&A - GRC PEND PO WISE grid (/mis/tna-grc-explorer):
Calibri 8 pt, thin black grid lines, light-blue band row, #DDEBF7 headings with the key columns yellow #FFFF00, white cells
with black text, peach TOTAL / SUB TOTAL rows, Excel filter row, freeze, Presets, Tree / Detail, Excel download.
Shown inside the dynamic report B&M DASHBOARD (6297b3ba, Reports > B&M > SALES) in place of its two tables
(pulse/static/assets/pulse-bmdsbd.js): tab DIV opens SEG > DIV, tab SUB-DIV opens SEG > DIV > SUB-DIV (?lv=sub).

DATA: V2RETAIL.PULSE.BM_DASHBOARD_GRID - the latest REPORT_DATE of PULSE.V_BI_BM_DASHBOARD (the report's own dataset
bm_dashboard), stored by task PULSE.TSK_BM_DASHBOARD_GRID 11:50 / 18:50 IST, after the dashboard build (11:30 / 18:30).
snowflake/bm-dashboards/32_bm_dashboard_grid.sql. One row per sub-division (~120). Same columns and bands as the report:
PRESENTATION, PR-PO <month> x6 (month names from M0..M5_LABEL), PO PENDING, FLOOR PENDING, GRC ACH%, SALES ACH%, FINANCE.
Counts add up the tree; ACH% on any row = the report's ratio of the sums (covered / rev PR, min GRC / 15-D MBQ, MTD / BGT).

ACCESS: every role holding mis.view, as the other B&M grids (T&A PO deletion, GRC tracker).
"""
import collections
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
T_DATA = f"{SCH}.BM_DASHBOARD_GRID"

_read, _connect = make_reader("mis-bm-dsbd")
_META = {"at": 0.0, "val": None}


def _m(cid, col, label, band, fmt="x", sql=None):
    return {"id": cid, "col": col, "label": label, "kind": "measure", "fmt": fmt, "qty": False,
            "sql": sql or f"SUM({col})", "band": band, "shown": True}


def _pct(cid, num, den, label, band):
    return _m(cid, num, label, band, "p", f"SUM({num}) * 100 / NULLIF(SUM({den}), 0)")


# the report's DIV table columns, in its order; PR-PO bands are named from the data (M0..M5_LABEL) in config()
MEASURES = [_m("ppt_v_total", "PPT_V_TOTAL", "TOTAL PPT", "PRESENTATION", "q"),
            _m("ppt_v_pending", "PPT_V_PENDING", "PENDING PPT", "PRESENTATION", "q"),
            _m("ppt_v_done", "PPT_V_DONE", "DONE PPT", "PRESENTATION", "q"),
            _m("ppt_v_hold", "PPT_V_HOLD", "ON HOLD PPT", "PRESENTATION", "q"),
            _m("ppt_v_rejected", "PPT_V_REJECTED", "REJECTED PPT", "PRESENTATION", "q")]
for _i in range(6):
    _b = f"PR-PO M{_i}"
    MEASURES += [_m(f"m{_i}_rev_pr", f"M{_i}_REV_PR", "REV PR", _b), _m(f"m{_i}_del_pend", f"M{_i}_DEL_PEND", "TTL DEL PEN", _b),
                 _m(f"m{_i}_otb", f"M{_i}_OTB", "OTB", _b), _pct(f"m{_i}_ach", f"M{_i}_PR_COVERED", f"M{_i}_REV_PR", "ACH%", _b)]
MEASURES += [_m("po_ttl_qty", "PO_TTL_QTY", "TTL PO QTY", "PO PENDING"), _m("po_ttl_val", "PO_TTL_VAL", "TTL PO VAL", "PO PENDING"),
             _m("po_td_qty", "PO_TD_QTY", "TD QTY", "PO PENDING"), _m("po_td_val", "PO_TD_VAL", "TD VAL", "PO PENDING"),
             _m("po_mth_qty", "PO_MTH_QTY", "CUR MNTH QTY", "PO PENDING"), _m("po_mth_val", "PO_MTH_VAL", "CUR MNTH VAL", "PO PENDING")]
for _k, _lab in (("ttl", "TOTAL"), ("gt3", "> 3 DAYS"), ("gt7", "> 7 DAYS")):
    _b = "FLOOR PENDING - " + _lab
    MEASURES += [_m(f"flr_{_k}_po_cnt", f"FLR_{_k.upper()}_PO_CNT", "PO CNT", _b, "q"),
                 _m(f"flr_{_k}_qty", f"FLR_{_k.upper()}_QTY", "QTY", _b), _m(f"flr_{_k}_val", f"FLR_{_k.upper()}_VAL", "VAL", _b)]
MEASURES += [_m("grc_ini_pr", "GRC_INI_PR", "INI PR", "GRC ACH%"), _m("grc_rev_pr", "GRC_REV_PR", "REV PR", "GRC ACH%"),
             _m("rev_pr_15d_mbq", "REV_PR_15D_MBQ", "REV-PR 15-D MBQ", "GRC ACH%"), _m("mtd_grc", "MTD_GRC", "MTD GRC", "GRC ACH%"),
             _m("min_grc_mj", "MIN_GRC_MJ", "MIN GRC MJ_CAT", "GRC ACH%"),
             _pct("grc_ach", "MIN_GRC_MJ", "REV_PR_15D_MBQ", "ACH% MJ_CAT", "GRC ACH%"),
             _m("sale_bgt", "SALE_BGT", "BGT", "SALES ACH%"), _m("sale_mtd", "SALE_MTD", "MTD", "SALES ACH%"),
             _pct("sale_ach", "SALE_MTD", "SALE_BGT", "ACH%", "SALES ACH%"),
             _m("debtors", "DEBTORS", "DEBTORS", "FINANCE"), _m("creditors", "CREDITORS", "CREDITORS", "FINANCE")]

DIMS = [("SEG", "SEG"), ("DIVISION", "DIV"), ("SUB_DIV", "SUB-DIV")]
LABEL_COLS = [f"M{i}_LABEL" for i in range(6)]
BASE_COLS = sorted({c["col"] for c in MEASURES} | {f"M{i}_REV_PR" for i in range(6)} | {"REV_PR_15D_MBQ", "SALE_BGT"} |
                   {d for d, _l in DIMS} | {"REPORT_DATE", "DATA_DATE", "LAST_REFRESHED"})
LEVELS = collections.OrderedDict([
    ("SEG", ("SEG", "SEG", None)), ("DIV", ("DIV", "DIVISION", None)), ("SUBDIV", ("SUB-DIV", "SUB_DIV", None))])


def _labels():
    """M0..M5 month names (DEC-26 ...) of the stored day, for the PR-PO band names."""
    v = _meta()
    return (v or {}).get("labels") or {}


def _catalogue(labels):
    groups = collections.OrderedDict()
    for m in MEASURES:
        b = m["band"]
        if b.startswith("PR-PO M"):
            b = "PR-PO " + labels.get(b[-2:], b[-2:])
        groups.setdefault(b, []).append({"id": m["id"], "label": m["label"], "fmt": m["fmt"], "sql": m["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(REPORT_DATE), MAX(DATA_DATE), MAX(LAST_REFRESHED), COUNT(*), "
                     + ", ".join(f"MAX({c})" for c in LABEL_COLS) + f" FROM {T_DATA}")
    rd, dd, ref, n = rows[0][:4] if rows else (None, None, None, 0)
    labels = {f"M{i}": str(x) for i, x in enumerate(rows[0][4:]) if x} if rows else {}
    ready = None
    if n:
        iso = dd.isoformat() if hasattr(dd, "isoformat") else str(dd or "")
        ready = {"run_id": str(ref or iso), "as_of": iso[:10], "status": "OK", "started_at": None, "finished_at": str(ref or ""),
                 "rows": int(n), "requested_by": None, "build_id": f"{rd}:{ref}:{int(n)}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue(labels) if ready else None,
           "labels": labels,
           "notices": [f"B&M DASHBOARD - data as of {str(dd)[:10]} (dashboard built {ref}). One row per sub-division: "
                       f"PRESENTATION (PPT routing), PR-PO by delivery month, PO PENDING, FLOOR PENDING, GRC ACH%, SALES ACH% and "
                       f"FINANCE. Values in lakh / thousand as on the dashboard; ACH% = ratio of the sums."] if n else []}
    _META.update(at=time.time(), val=val)
    return val


EXP = Explorer(
    key="bmdsbd", prefix="/api/v1/mis/bm-dsbd", name="B&M Dashboard", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: T_DATA, source_label="PULSE.BM_DASHBOARD_GRID (B&M DASHBOARD, 11:50 / 18:50 IST)",
    levels=LEVELS,
    presets={"store": ["SEG", "DIV", "SUBDIV"], "product": ["DIV", "SUBDIV"]},
    cfg_table=f"{SCH}.BM_DSBD_EXP_CONFIG",   # made by the engine on an admin's first save
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_SALE": "SUM(SALE_MTD)", "T_BGT": "SUM(SALE_BGT)", "T_PO": "SUM(PO_TTL_VAL)",
              "T_MIN": "SUM(MIN_GRC_MJ)", "T_MBQ": "SUM(REV_PR_15D_MBQ)", "T_COV": "SUM(M0_PR_COVERED)", "T_REV": "SUM(M0_REV_PR)",
              "T_CRED": "SUM(CREDITORS)", "T_PPT": "SUM(PPT_V_TOTAL)", "T_PPTP": "SUM(PPT_V_PENDING)"},
    grain=["SUB_DIV"],
    first_dims=DIMS,
    unique_grain=False,   # ~120 rows: GROUP BY is cheap
    detail_levels=[],
    level_order={"SEG": "1", "DIV": "1", "SUBDIV": "1"},
    search=["SEG", "DIV", "SUBDIV"], rank_sql="SUM(PPT_V_TOTAL)",
    sort_re=r"^ppt_v_total$", file_stem="BM_DASHBOARD", link_source=False)
_engine_config = EXP.config

# ---- the T&A - GRC PEND PO WISE look (as /mis/hr-seat-gap): headings #DDEBF7, black, centred, wrapping; key columns' headings
# yellow #FFFF00 (the hierarchy, TOTAL PPT and every ACH%); cells white with black text; ACH% below 100 red, as the report's
# red tiles; creditors / negative values red. Band row, TOTAL / SUB TOTAL (peach, navy text), Calibri 8 pt and the black
# grid lines are the grid's own look.
_HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "wr": 1}
_YEL = dict(_HEAD, bg="#FFFF00")
_CELL = {"bg": "#FFFFFF", "fc": "#000000"}
YELLOW = {"_d_SEG", "_d_DIVISION", "_d_SUB_DIV", "ppt_v_total", "grc_ach", "sale_ach"} | {f"m{i}_ach" for i in range(6)}
NEG_RED = {"t": "cell", "op": "lt", "v1": 0, "s": {"fc": "#FF0000", "b": 1}}
LOW_ACH = {"t": "cell", "op": "lt", "v1": 100, "s": {"fc": "#C00000", "b": 1}}


def _default_formats():
    out = {}
    for d, _l in DIMS:
        k = "_d_" + d
        out[k] = {"head": dict(_YEL if k in YELLOW else _HEAD), "cell": dict(_CELL)}
    for c in MEASURES:
        k = c["id"]
        f = {"head": dict(_YEL if k in YELLOW else _HEAD), "cell": dict(_CELL),
             "num": {"dec": 0 if c["fmt"] == "q" else 1 if c["fmt"] == "p" else 2, "sep": "in"}}
        if c["fmt"] == "p":
            f["rules"] = [dict(LOW_ACH)]
        elif k in ("debtors", "creditors"):
            f["rules"] = [dict(NEG_RED)]
        out[k] = f
    return out


def _default_layout():
    labels = _labels()
    groups = []
    for m in MEASURES:
        b = m["band"]
        if b.startswith("PR-PO M"):
            b = "PR-PO " + labels.get(b[-2:], b[-2:])
        if groups and groups[-1]["name"] == b:
            groups[-1]["cols"].append(m["id"])
        else:
            groups.append({"name": b, "cols": [m["id"]]})
    return {"order": ["_d_" + d for d, _l in DIMS] + [c["id"] for c in MEASURES], "groups": groups,
            "frozen": {"_d_SEG": 1, "_d_DIVISION": 1, "_d_SUB_DIV": 1}}


def _config(refresh=False):
    """Until an admin saves a layout, the report's order and bands (PR-PO months named from the data) are the layout
    (nothing is written); the GRC PEND colours fill in under each column's saved format (saved keys win)."""
    v = _engine_config(refresh)
    dflt = _default_layout()
    if not v.get("updated_by"):
        v = dict(v, layout=dict(dflt, **(v.get("layout") or {})))
    fm = _default_formats()
    for k, f in (v.get("formats") or {}).items():
        fm[k] = dict(fm.get(k) or {}, **(f or {}))
    return dict(v, formats=fm)


EXP.config = _config
router = EXP.router
