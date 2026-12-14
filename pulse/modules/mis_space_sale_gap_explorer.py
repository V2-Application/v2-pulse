"""DIV / SSN WISE SPACE VS SALE CONTRIBUTION gap reports (14-Dec-2026, V64150: the Retail Planning Excel
"DIV_SSN_WISE_SPACE_VS_SALE_UPDATED (2).xlsx" (GAP_REPORT > 4 RETAIL PLANNING > DISPLAY PLANNING > 4.11), "i need 2 gap
reports from it: DIV WISE | SSN DIV WISE and SSN WISE | SSN DIV WISE, inside Retail Support > 01-PAN INDIA SUPPORT > GAP
REPORT"): the MIS tree grid /mis/space-sale-gap. ONE explorer serves both reports; the page picks the tree:
  ?rpt=div-dw   DIV WISE       store > DIV               (report 1, tab 1)
  ?rpt=div-sdw  SSN DIV WISE   store > SSN > DIV         (report 1, tab 2)
  ?rpt=ssn-sw   SSN WISE       store > SSN               (report 2, tab 1)
  ?rpt=ssn-sdw  SSN DIV WISE   store > SSN > DIV         (report 2, tab 2)

Columns, as the Excel: ST CD, ST NM, STATE, SSN, DIV | SPACE, MTD SALE, TD SALE | SPACE CONT%, MTD SALE CONT%, TD SALE CONT% |
DIFF (MTD SALE% - SPACE%), DIFF (TD SALE% - SPACE%) | REASON, ACTION, REMARKS (blank, typed by hand in the Excel).
CONT% = the row's share of its PARENT row, as the Excel's sheets: a DIV's share of its store (DIV WISE), an SSN's share of
its store (SSN WISE), a DIV's share of its store x SSN (SSN DIV WISE); the grand total (the Excel's ALL STORES rows) is the
share of all stores. Done by the engine's PSUM (see mis_explorer_engine.psum_sql).

DATA (Snowflake, no view of its own - the source below is a sub-query), store x maj-cat, summed to store x SSN x DIV:
  MTD / TD SALE  GOLD.ST_MJ_SALE at its latest ANCHOR_DT (SALE_MTD / SALE_TD, in Rs lakh - the Excel's figures to the paisa)
  SPACE          PULSE.V_MIS_MRST_GND: BGT_GND (MRST budget gondolas) of the anchor's month. The Excel's "SPACE BGT GND" was
                 pasted by hand and ties to no table exactly; this budget is the nearest (all stores: 230,149 vs 220,655)
  SSN / DIV      the store x maj-cat's own SSN / DIV from the latest ALC run (PULSE.ALC_ST_MJ_LATEST), else ST_MJ_SALE's;
                 a maj-cat with neither = SSN 'NA' (as the Excel)
  ST NM / STATE  PULSE.V_ADMIN_HIERARCHY (HRMS store master), else the sale table's store name

ACCESS: like the other Retail Support gap grids, whoever opens the report from its folder.
"""
import collections
import time

from .mis_explorer_engine import Explorer, make_reader
from . import rs_hier

SCH = "V2RETAIL.PULSE"
CFG_TABLE = f"{SCH}.SPACE_SALE_GAP_EXP_CONFIG"   # made by the engine on an admin's first save

_SRC = """(
WITH p AS (
  SELECT MAX(ANCHOR_DT) AS TD FROM V2RETAIL.GOLD.ST_MJ_SALE
),
s AS (
  SELECT UPPER(TRIM(x.ST_CD)) AS ST_CD, x.MAJ_CAT, MAX(x.ST_NM) AS ST_NM, MAX(NULLIF(TRIM(x.SSN), '')) AS SSN,
         MAX(x.DIV) AS DV, SUM(x.SALE_MTD) AS MTD, SUM(x.SALE_TD) AS TDS
  FROM V2RETAIL.GOLD.ST_MJ_SALE x JOIN p ON x.ANCHOR_DT = p.TD
  GROUP BY 1, 2
),
mj AS (
  SELECT MAJ_CAT, MAX(DV) AS DV FROM s GROUP BY 1
),
g AS (
  SELECT UPPER(TRIM(m.ST_CD)) AS ST_CD, m.MAJ_CAT, SUM(m.BGT_GND) AS GND
  FROM V2RETAIL.PULSE.V_MIS_MRST_GND m JOIN p ON m.PLAN_MONTH = DATE_TRUNC('month', p.TD)
  GROUP BY 1, 2
),
a AS (
  SELECT UPPER(TRIM(ST_CD)) AS ST_CD, MJ, MAX(NULLIF(TRIM(SSN), '')) AS SSN, MAX(DIV) AS DV, MAX(ST_NM) AS ST_NM
  FROM V2RETAIL.PULSE.ALC_ST_MJ_LATEST
  GROUP BY 1, 2
),
h AS (
  SELECT UPPER(TRIM(ST_CD)) AS ST_CD, MAX(ST_NM) AS ST_NM, MAX(STATE) AS STATE
  FROM V2RETAIL.PULSE.V_ADMIN_HIERARCHY
  GROUP BY 1
),
j AS (
  SELECT COALESCE(s.ST_CD, g.ST_CD) AS ST_CD, COALESCE(s.MAJ_CAT, g.MAJ_CAT) AS MAJ_CAT, s.ST_NM, s.SSN, s.DV,
         NVL(g.GND, 0) AS GND, NVL(s.MTD, 0) AS MTD, NVL(s.TDS, 0) AS TDS
  FROM s FULL JOIN g ON g.ST_CD = s.ST_CD AND g.MAJ_CAT = s.MAJ_CAT
)
SELECT j.ST_CD,
       MAX(COALESCE(h.ST_NM, j.ST_NM, a.ST_NM)) AS ST_NM,
       MAX(NVL(h.STATE, '-')) AS STATE,
       COALESCE(a.SSN, j.SSN, 'NA') AS SSN,
       COALESCE(a.DV, j.DV, mj.DV, '(blank)') AS DIV_NM,
       SUM(j.GND) AS SPACE,
       SUM(j.MTD) / 100000 AS MTD_SALE,
       SUM(j.TDS) / 100000 AS TD_SALE,
       MAX(p.TD) AS AS_OF
FROM j CROSS JOIN p
LEFT JOIN a ON a.ST_CD = j.ST_CD AND a.MJ = j.MAJ_CAT
LEFT JOIN h ON h.ST_CD = j.ST_CD
LEFT JOIN mj ON mj.MAJ_CAT = j.MAJ_CAT
GROUP BY j.ST_CD, COALESCE(a.SSN, j.SSN, 'NA'), COALESCE(a.DV, j.DV, mj.DV, '(blank)')
HAVING SUM(j.GND) <> 0 OR SUM(j.MTD) <> 0 OR SUM(j.TDS) <> 0
) ssg"""

_read, _connect = make_reader("mis-space-sale-gap")
_META = {"at": 0.0, "val": None}

MEASURES = []


def _m(cid, col, label, band, fmt, sql):
    MEASURES.append({"id": cid, "col": col, "label": label, "kind": "measure", "fmt": fmt, "qty": False,
                     "sql": sql, "band": band, "shown": True})


def _cont(c):
    """the row's share of its parent row, 0 when the parent has none (the Excel's IF(SUM(..)=0,0,..))"""
    return f"COALESCE(SUM({c}) / NULLIF(PSUM({c}), 0), 0)"


_m("m_space", "SPACE", "SPACE", "SPACE & SALE", "x", "SUM(SPACE)")
_m("m_mtd", "MTD_SALE", "MTD SALE", "SPACE & SALE", "x", "SUM(MTD_SALE)")
_m("m_td", "TD_SALE", "TD SALE", "SPACE & SALE", "x", "SUM(TD_SALE)")
_m("m_space_c", "SPACE", "SPACE CONT%", "CONTRIBUTION", "p", f"{_cont('SPACE')} * 100")
_m("m_mtd_c", "MTD_SALE", "MTD SALE CONT%", "CONTRIBUTION", "p", f"{_cont('MTD_SALE')} * 100")
_m("m_td_c", "TD_SALE", "TD SALE CONT%", "CONTRIBUTION", "p", f"{_cont('TD_SALE')} * 100")
_m("m_diff_mtd", "MTD_SALE", "DIFF (MTD SALE% - SPACE%)", "GAP", "p", f"({_cont('MTD_SALE')} - {_cont('SPACE')}) * 100")
_m("m_diff_td", "TD_SALE", "DIFF (TD SALE% - SPACE%)", "GAP", "p", f"({_cont('TD_SALE')} - {_cont('SPACE')}) * 100")

DIMS = [("ST_CD", "ST CD"), ("ST_NM", "ST NM"), ("STATE", "STATE"), ("SSN", "SSN"), ("DIV_NM", "DIV")]
BLANKS = [{"id": "B_REASON", "name": "REASON"}, {"id": "B_ACTION", "name": "ACTION"}, {"id": "B_REMARKS", "name": "REMARKS"}]

BASE_COLS = sorted({c["col"] for c in MEASURES} | {d for d, _l in DIMS} | {"AS_OF"})
LEVELS = collections.OrderedDict([
    ("STATE", ("STATE", "STATE", None)), ("ST", ("STORE", "ST_CD", "ST_NM")),
    ("SSN", ("SSN", "SSN", None)), ("DIV", ("DIV", "DIV_NM", None))])


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": c["label"], "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(AS_OF), COUNT(*), COUNT(DISTINCT ST_CD), SUM(SPACE), SUM(MTD_SALE) FROM {_SRC}")
    td, n, st, sp, mtd = rows[0] if rows else (None, 0, 0, 0, 0)
    td = str(td or "")[:10]
    ready = None
    if n:
        ready = {"run_id": td, "as_of": td, "status": "OK", "started_at": None, "finished_at": td,
                 "rows": int(n), "requested_by": None, "build_id": f"{td}:{int(n)}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": [f"Space vs sale contribution of {int(st or 0)} stores, sale up to {td} (MTD / TD sale in Rs lakh, "
                       f"GOLD.ST_MJ_SALE). SPACE = MRST budget gondolas of the month (PULSE.V_MIS_MRST_GND). CONT% = the row's "
                       f"share of the row above it (DIV of its store, SSN of its store, DIV of its store x SSN). "
                       f"REASON / ACTION / REMARKS are blank, as in the Excel."] if n else []}
    _META.update(at=time.time(), val=val)
    return val


# 14-Dec-2026 (V64150: "use the Retail Operations hierarchy, like the retail app"): territory / zone / cluster and their
# heads from the Retail Ops store hierarchy (see rs_hier); a store not in it shows NOT IN HIERARCHY
RS_SRC = rs_hier.over(_SRC, {"ST_NM": "ST_NM", "STATE": "STATE"})


EXP = Explorer(
    key="ssgap", prefix="/api/v1/mis/space-sale-gap", name="DIV / SSN Space vs Sale Gap", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: RS_SRC,
    source_label="GOLD.ST_MJ_SALE (sale) + PULSE.V_MIS_MRST_GND (space) + PULSE.ALC_ST_MJ_LATEST (SSN / DIV) + store hierarchy",
    levels=LEVELS,
    presets={"store": ["STATE", "ST"], "product": ["SSN", "DIV"]},
    cfg_table=CFG_TABLE,
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_ST": "COUNT(DISTINCT ST_CD)", "T_SP": "SUM(SPACE)", "T_MTD": "SUM(MTD_SALE)", "T_TD": "SUM(TD_SALE)"},
    grain=["ST_CD", "SSN", "DIV_NM"],
    first_dims=DIMS,
    unique_grain=False,
    detail_levels=[],
    level_order={"STATE": "1", "SSN": "1", "DIV": "1"},
    search=["ST", "STATE", "SSN", "DIV"], rank_sql="SUM(SPACE)",
    sort_re=r"^m_space$", file_stem="DIV_SSN_SPACE_VS_SALE_GAP", rollup=True)
EXP.psum_rows = ["ST_CD", "SSN"]   # the flat rows (store x SSN x DIV): CONT% within the store x SSN, as SSN DIV WISE
_engine_config = EXP.config

# ---- the Excel's look: headings Arial bold white on #4F81BD (the page turns them #375623 on the SSN DIV WISE tabs, as that
#  sheet), REASON / ACTION / REMARKS yellow #FFFF00 black; SPACE / SALE #,##0.00, CONT% and DIFF 0.0%.
HEAD = {"al": "c", "bg": "#4F81BD", "fc": "#FFFFFF", "b": 1, "wr": 1, "ff": "Arial", "fs": 9, "bd": "a"}
YELLOW_HEAD = dict(HEAD, bg="#FFFF00", fc="#000000")
CELL = {"al": "r", "fc": "#000000", "ff": "Arial", "fs": 9, "bd": "a"}


def _default_formats():
    out = {}
    for d, _l in DIMS:
        out["_d_" + d] = {"head": dict(HEAD), "cell": dict(CELL, al="l" if d in ("ST_NM", "STATE") else "c")}
    for c in MEASURES:
        num = {"dec": 1, "sep": "none"} if c["fmt"] == "p" else {"dec": 2, "sep": "in"}
        out[c["id"]] = {"head": dict(HEAD), "cell": dict(CELL), "num": num}
    for b in BLANKS:
        out[b["id"]] = {"head": dict(YELLOW_HEAD), "cell": dict(CELL, al="l")}
    return out


def _default_layout():
    order = ["_d_" + d for d, _l in DIMS] + [c["id"] for c in MEASURES] + [b["id"] for b in BLANKS]
    return {"order": order, "groups": [],
            "frozen": {"_d_ST_CD": 1, "_d_ST_NM": 1},
            "widths": {"_d_ST_CD": 70, "_d_ST_NM": 190, "_d_STATE": 150, "_d_SSN": 64, "_d_DIV_NM": 84,
                       "m_space": 96, "m_mtd": 90, "m_td": 90, "m_space_c": 92, "m_mtd_c": 92, "m_td_c": 92,
                       "m_diff_mtd": 140, "m_diff_td": 130, "B_REASON": 130, "B_ACTION": 110, "B_REMARKS": 110}}


def _config(refresh=False):
    """Until an admin saves, the Excel's order, blank columns and colours are the layout (nothing is written); after a save,
    the saved keys win and the Excel's colours fill in under them."""
    v = _engine_config(refresh)
    if not v.get("updated_by"):
        v = dict(v, layout=dict(_default_layout(), **(v.get("layout") or {})))
    if not v.get("calcs"):
        v = dict(v, calcs=[dict(b) for b in BLANKS])
    fm = _default_formats()
    for k, f in (v.get("formats") or {}).items():
        fm[k] = dict(fm.get(k) or {}, **(f or {}))
    return dict(v, formats=fm)


EXP.config = _config
router = EXP.router
