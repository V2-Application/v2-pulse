"""HIGH ATTRITION STORE GAP REPORT (10-Dec-2026, Pinku: the Retail HR Excel "HIGH ATTRITION  STORE GAP REPORT.xlsx" - 2.68
ATTRITION TREND REPORT - in Retail Support > 01-PAN INDIA SUPPORT, "same format, same theme with colour"): the MIS Excel grid
/mis/hr-attrition-gap. One row per store, as the Excel's sheet "Store Attrition %": store, status, state, location, attrition %
for each of the last 13 complete months (green - yellow - red colour scale), 12M exits, average headcount and 12M attrition %
(bold), then the sheets "Store Exits" and "Store Headcount" as further column blocks (navy headings). TOTAL = the Excel's
Summary sheet. Tree / Detail views (Territory > Zone > Cluster > Store), filters, Excel download.

DATA: V2RETAIL.PULSE.V_HR_HIGH_ATTRITION_STORE (snowflake/hr-attrition/) - month-end headcount HC_00..HC_13 and exits
EX_01..EX_13 per store from HRMS (PULSE.V_HR_EMPLOYEE_MASTER), months relative to the last complete month (WIN_END). Every %
is worked out here from the summed counts, so tree rows and TOTAL are right: month % = EX / ((HC before + HC) / 2);
12M = months 02..13 (as the Excel: the oldest month is shown but not in the 12 months).

ACCESS: HR, EXEC and PLATFORM only (mis.py includes the router with hr_only), like the other HR grids.
"""
import collections
import datetime
import time

from .mis_explorer_engine import Explorer, make_reader
from . import rs_hier
from .mis_hr_retail_explorer import hr_only  # noqa: F401  (re-exported for mis.py)

SCH = "V2RETAIL.PULSE"
T_DATA = f"{SCH}.V_HR_HIGH_ATTRITION_STORE"
N = 13   # months shown (01 oldest .. 13 = last complete month); headcount also has 00

_read, _connect = make_reader("mis-hr-attrition")
_META = {"at": 0.0, "val": None}

B_PCT, B_12M, B_EX, B_HC = "ATTRITION % (MONTH-WISE)", "12 MONTHS", "EXITS (MONTH-WISE)", "HEADCOUNT (MONTH-END)"


def _measures():
    """In the Excel's order. Labels are filled in per month by _labels()."""
    ms = []

    def m(cid, col, band, sql, fmt):
        ms.append({"id": cid, "col": col, "label": cid, "kind": "measure", "fmt": fmt, "qty": False, "sql": sql, "band": band,
                   "shown": True})

    for i in range(1, N + 1):
        m(f"a_{i:02d}", f"EX_{i:02d}", B_PCT,
          f"SUM(EX_{i:02d}) * 100 / NULLIF((SUM(HC_{i - 1:02d}) + SUM(HC_{i:02d})) / 2, 0)", "p")
    m("x_ex12", "EX_12M", B_12M, "SUM(EX_12M)", "q")
    m("x_avghc", "AVG_HC_12M", B_12M, "SUM(AVG_HC_12M)", "x")
    m("x_attr12", "EX_12M", B_12M, "SUM(EX_12M) * 100 / NULLIF(SUM(AVG_HC_12M), 0)", "p")
    for i in range(1, N + 1):
        m(f"e_{i:02d}", f"EX_{i:02d}", B_EX, f"SUM(EX_{i:02d})", "q")
    for i in range(0, N + 1):
        m(f"h_{i:02d}", f"HC_{i:02d}", B_HC, f"SUM(HC_{i:02d})", "q")
    return ms


MEASURES = _measures()

# store (Detail view) columns: the Excel's four, then the HR hierarchy (folded behind a [+] by default)
DIMS = [("ST_CD", "Store Code"), ("ST_STATUS", "Status"), ("STATE", "State"), ("LOCATION", "Location"),
        ("TERRITORY", "TERRITORY"), ("ZONE", "ZONE"), ("ZM_NM", "ZM NM"), ("CLUSTER", "CLUSTER"), ("CM_NAME", "CM NAME"),
        ("REGION", "REGION"), ("OLD_NEW", "OLD / NEW")]
BASE_COLS = sorted({c["col"] for c in MEASURES} | {d for d, _l in DIMS} | {f"HC_{i:02d}" for i in range(N + 1)}
                   | {"WIN_END", "LAST_REFRESHED"})
LEVELS = collections.OrderedDict([
    ("TERRITORY", ("TERRITORY", "TERRITORY", None)), ("ZONE", ("ZONE", "ZONE", "ZM_NM")),
    ("CLUSTER", ("CLUSTER", "CLUSTER", "CM_NAME")), ("STATE", ("STATE", "STATE", None)),
    ("ST", ("STORE", "ST_CD", "LOCATION")), ("STATUS", ("STATUS", "ST_STATUS", None)), ("OLD_NEW", ("OLD / NEW", "OLD_NEW", None))])


def _mon(win_end, i):
    """Month i (00..13) as the Excel heads it: Nov-25."""
    y, mo = win_end.year, win_end.month + (i - N)
    while mo < 1:
        y, mo = y - 1, mo + 12
    return datetime.date(y, mo, 1).strftime("%b-%y")


def _labels(win_end):
    lab = {"x_ex12": "12M Exits", "x_avghc": "Avg Headcount", "x_attr12": "12M Attrition %"}
    for c in MEASURES:
        k = c["id"]
        if k[:2] in ("a_", "e_", "h_"):
            lab[k] = _mon(win_end, int(k[2:])) if win_end else k
    return lab


def _catalogue(win_end):
    lab = _labels(win_end)
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": lab[c["id"]], "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(WIN_END), MAX(LAST_REFRESHED), COUNT(*) FROM {T_DATA}")
    win, ref, n = rows[0] if rows else (None, None, 0)
    if isinstance(win, str):
        win = datetime.date.fromisoformat(win[:10])
    ref = str(ref or "")
    ready = None
    if n and win:
        ready = {"run_id": f"{win}:{ref}", "as_of": ref[:10], "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n), "requested_by": None, "build_id": f"{win}:{ref}:{int(n)}"}
    span = f"{_mon(win, 1)} to {_mon(win, N)}" if win else ""
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue(win) if ready else None,
           "notices": [f"Store staff attrition {span} (13 complete months; 12M = {_mon(win, 2)} to {_mon(win, N)}), from HRMS - "
                       f"month-end headcount = joined and not yet left by month-end, exits by the month the employee left, "
                       f"attrition % = exits / average of opening and closing headcount. HRMS updated {ref}."] if win else []}
    _META.update(at=time.time(), val=val)
    return val


# 14-Dec-2026 (V64150: "use the Retail Operations hierarchy, like the retail app"): territory / zone / cluster and their
# heads from the Retail Ops store hierarchy (see rs_hier); a store not in it shows NOT IN HIERARCHY
RS_SRC = rs_hier.over(T_DATA, {"TERRITORY": "TERRITORY", "ZONE": "ZONE", "ZM_NM": "ZM_NM", "REGION": "REGION", "CLUSTER": "CLUSTER", "CM_NAME": "CM_NM", "LOCATION": "ST_NM", "STATE": "STATE"})


EXP = Explorer(
    key="hrattrition", prefix="/api/v1/mis/hr-attrition-gap", name="HR High Attrition Store Gap", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: RS_SRC, source_label="PULSE.V_HR_HIGH_ATTRITION_STORE (HRMS, daily)",
    levels=LEVELS,
    presets={"store": ["TERRITORY", "ZONE", "CLUSTER", "ST"], "product": ["STATUS", "OLD_NEW", "STATE"]},
    cfg_table=f"{SCH}.HR_ATTRITION_EXP_CONFIG",   # made by the engine on an admin's first save
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_ST": "COUNT(*)", "T_EX12": "SUM(EX_12M)", "T_AVG": "SUM(AVG_HC_12M)", "T_HC": f"SUM(HC_{N:02d})",
              "T_EXM": f"SUM(EX_{N:02d})", "T_HCB": f"SUM(HC_{N - 1:02d})"},
    grain=["ST_CD"],
    first_dims=DIMS,
    unique_grain=False,   # ~500 rows: GROUP BY is cheap
    detail_levels=[],
    level_order={"TERRITORY": "1", "ZONE": "1", "CLUSTER": "1", "STATE": "1", "STATUS": "1", "OLD_NEW": "1"},
    search=["ST", "ZONE", "TERRITORY", "CLUSTER"], rank_sql="SUM(EX_12M)",
    sort_re=r"^x_ex12$", file_stem="HIGH_ATTRITION_STORE_GAP")
_engine_config = EXP.config

# ---- the Excel's look (10-Dec-2026, "same format, same theme with colour")
#  Store Attrition % sheet: light-blue headings (#B4C6E7, Calibri 11, black), Arial 10 cells, month % green-yellow-red colour
#  scale, 12M Attrition % bold; Store Exits / Store Headcount sheets: navy headings (#1F3864, Arial 10 bold white).
_LB = {"al": "c", "bg": "#B4C6E7", "fc": "#000000", "wr": 1, "ff": "Calibri", "fs": 11}
_NAVY = {"al": "c", "bg": "#1F3864", "fc": "#FFFFFF", "b": 1, "wr": 1, "ff": "Arial", "fs": 10}
_CELL = {"bg": "#FFFFFF", "fc": "#000000", "ff": "Arial", "fs": 10}
SCALE = {"t": "scale", "c": ["#63BE7B", "#FFEB84", "#F8696B"]}   # the Excel's 3-colour scale (low green, high red)
# column folds ([+] / [-], folded at first - page P.oclDefault): the HR hierarchy after the Excel's four store columns, and
# all but the last month of the Exits / Headcount blocks (each run stays inside its block)
OUTLINE = (["_d_" + d for d, _l in DIMS[4:]] + [f"e_{i:02d}" for i in range(1, N)] + [f"h_{i:02d}" for i in range(0, N)])


def _default_formats():
    out = {}
    for d, _l in DIMS:
        out["_d_" + d] = {"head": dict(_LB), "cell": dict(_CELL)}
    for c in MEASURES:
        k, b = c["id"], c["band"]
        if b == B_PCT:
            out[k] = {"head": dict(_LB), "cell": dict(_CELL), "num": {"dec": 1}, "rules": [dict(SCALE)]}
        elif b == B_12M:
            out[k] = {"head": dict(_LB), "cell": dict(_CELL, **({"b": 1} if k == "x_attr12" else {})),
                      "num": {"dec": 1 if k != "x_ex12" else 0, "sep": "in"}}
        else:
            out[k] = {"head": dict(_NAVY), "cell": dict(_CELL), "num": {"dec": 0, "sep": "in", "blank": "dash"}}
    return out


def _default_layout():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append(c["id"])
    return {"order": ["_d_" + d for d, _l in DIMS] + [c["id"] for c in MEASURES],
            "groups": [{"name": "STORE", "cols": ["_d_" + d for d, _l in DIMS]}]
            + [{"name": g, "cols": ids} for g, ids in groups.items()],
            "frozen": {"_d_ST_CD": 1, "_d_ST_STATUS": 1, "_d_STATE": 1, "_d_LOCATION": 1},
            "outline": {k: 1 for k in OUTLINE}}


def _config(refresh=False):
    """Until an admin saves a layout, the Excel's blocks, order and folds are the layout (nothing is written); the Excel's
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
