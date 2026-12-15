"""GND GAP REPORT (15-Dec-2026, Pinku: the Retail Allocation Excel "GND_Gap_Report (1).xlsx", sheet "GND Gap Report", from
02-RETAIL-SUPPORT\\01-PAN INDIA SUPPORT\\...\\5 RETAIL ALLOCATION\\ALLOCATION\\5.2 - ALLOCATION GONDOLA PLAN VA INSTALLED GONDOLA,
"same format", in Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT): the MIS Excel grid /mis/gnd-gap. One row per
store, as the sheet:

  ST NM | INPUTS: ST-INST GND (Installed), CURRENT GND, <MON> BGT, ALC GND
        | 1) INSTALLED vs CURRENT: GAP (Installed - Current), FLAG
        | 2) CURRENT vs ALC: GAP (Current - ALC), DIRECTION, FLAG
        | 3) CURRENT vs <MON> BGT: <MON> BGT, GAP (Current - <MON>), SHORT / EXCESS
        | 4) <MON> BGT vs ALLOCATION: ALC GND, GAP (<MON> BGT - ALC), SHORT / EXCESS, FLAG
        | REVIEW FEEDBACK (blank, typed by hand in the Excel)
The Excel's SUMMARY block (stores, GAP / SHORT / EXCESS counts, total short / excess) = the tiles. Gap threshold +/-10 (the
Excel's B4), as its formulas: FLAG = GAP when |gap| > 10; DIRECTION = SHORT (gap < 0) / EXCESS when |gap| > 10; block 3
SHORT when gap < -10, EXCESS when > 10, else OK; block 4 SHORT when gap > 10, EXCESS when < -10, else OK.

DATA (read live from Snowflake; nothing built or scheduled; cm = the report month = the ST-MJ table's as-of month):
  ST-INST GND   PULSE.STMJ_EXP Z_NOW__FLR_INSTALLED_FIX (one value per store; = the Excel's for BETIA 921, GAYA 708, KPSHR 1118)
  <MON> BGT     PULSE.STMJ_EXP D_<cm>__CURR_FIX summed over the store's maj-cats (= the Excel's DEC BGT, KPSHR 1117.69)
  ALC GND       PULSE.STMJ_EXP L_<cm>__GANDOLA summed (the allocation plan's gondolas for the month)
  CURRENT GND   PULSE.V_PLN_LAYOUT FINAL_FIX of month cm summed (the accepted DFS space plan in force)
The Excel's Sheet1 came from a manual MRST one-liner export; CURRENT GND and ALC GND have no exact live match (the
allocation masters BRONZE.ALC_GAP_MST_* were last loaded 16-Oct-2026), so these two are the nearest live feeds - change
_SRC below if the business names other ones. Stores = those with installed or budget gondolas. Territory / zone / cluster and
their heads from the Retail Ops store hierarchy (rs_hier), like the other Retail Support gap grids.

ACCESS: whoever opens the report from its folder, like the other Retail Support gap grids.
"""
import collections
import time

from .mis_explorer_engine import Explorer, make_reader
from . import mis_stmj_explorer as stmj
from . import rs_hier

SCH = "V2RETAIL.PULSE"
CFG_TABLE = f"{SCH}.GND_GAP_EXP_CONFIG"   # made by the engine on an admin's first save
TH = 10                                  # the Excel's gap threshold (B4)
_MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

_read, _connect = make_reader("mis-gnd-gap")
_META = {"at": 0.0, "val": None}


def _cm(ready=None):
    """The report month yyyymm: the ST-MJ table's as-of month (its D_ / L_ columns are named by month)."""
    a = str((ready or {}).get("as_of") or "")
    if len(a) >= 7 and a[:4].isdigit() and a[5:7].isdigit():
        return a[:4] + a[5:7]
    return time.strftime("%Y%m")


def _mon(cm):
    return _MON[int(cm[4:6]) - 1]


def _src(cm):
    return f"""(
WITH s AS (
  SELECT UPPER(TRIM(ST_CD)) AS ST_CD, MAX(ST_NM) AS ST_NM, MAX(ZONE) AS ZONE, MAX(ST_STAT) AS ST_STAT,
         MAX(Z_NOW__FLR_INSTALLED_FIX) AS INST_GND, SUM(D_{cm}__CURR_FIX) AS BGT_GND, SUM(L_{cm}__GANDOLA) AS ALC_GND
  FROM {stmj.T_DATA}
  GROUP BY 1
),
sp AS (
  SELECT UPPER(TRIM(ST_CD)) AS ST_CD, SUM(FINAL_FIX) AS CUR_GND
  FROM {SCH}.V_PLN_LAYOUT WHERE MONTH_ID = {int(cm)}
  GROUP BY 1
),
m AS (SELECT MAX(FINISHED_AT) AS LAST_REFRESHED, MAX(AS_OF) AS AS_OF FROM {stmj.T_META} WHERE STATUS = 'OK'),
b AS (
  SELECT s.ST_CD, s.ST_NM, s.ZONE, s.ST_STAT,
         CAST(NULL AS VARCHAR) AS TERRITORY, CAST(NULL AS VARCHAR) AS TERRITORY_HEAD, CAST(NULL AS VARCHAR) AS ZONAL_NAME,
         CAST(NULL AS VARCHAR) AS CLUSTER, CAST(NULL AS VARCHAR) AS CM_NAME,
         ROUND(NVL(s.INST_GND, 0), 2) AS INST_GND, ROUND(NVL(sp.CUR_GND, 0), 2) AS CUR_GND,
         ROUND(NVL(s.BGT_GND, 0), 2) AS BGT_GND, ROUND(NVL(s.ALC_GND, 0), 2) AS ALC_GND
  FROM s LEFT JOIN sp ON sp.ST_CD = s.ST_CD
  WHERE NVL(s.INST_GND, 0) > 0 OR NVL(s.BGT_GND, 0) > 0
)
SELECT b.*,
       INST_GND - CUR_GND AS G1, IFF(ABS(INST_GND - CUR_GND) > {TH}, 'GAP', '') AS FLAG1,
       CUR_GND - ALC_GND AS G2,
       IFF(ABS(CUR_GND - ALC_GND) > {TH}, IFF(CUR_GND - ALC_GND < 0, 'SHORT', 'EXCESS'), '') AS DIR2,
       IFF(ABS(CUR_GND - ALC_GND) > {TH}, 'GAP', '') AS FLAG2,
       CUR_GND - BGT_GND AS G3,
       CASE WHEN CUR_GND - BGT_GND < -{TH} THEN 'SHORT' WHEN CUR_GND - BGT_GND > {TH} THEN 'EXCESS' ELSE 'OK' END AS SE3,
       BGT_GND - ALC_GND AS G4,
       CASE WHEN BGT_GND - ALC_GND > {TH} THEN 'SHORT' WHEN BGT_GND - ALC_GND < -{TH} THEN 'EXCESS' ELSE 'OK' END AS SE4,
       IFF(ABS(BGT_GND - ALC_GND) > {TH}, 'GAP', '') AS FLAG4,
       m.AS_OF, m.LAST_REFRESHED
FROM b CROSS JOIN m
) gnd"""


def _source(ready):
    return rs_hier.over(_src(_cm(ready)), {"TERRITORY": "TERRITORY", "TERRITORY_HEAD": "TERRITORY_NM", "ZONE": "ZONE",
                                           "ZONAL_NAME": "ZM_NM", "CLUSTER": "CLUSTER", "CM_NAME": "CM_NM", "ST_NM": "ST_NM"})


B_IN, B_1, B_2 = "INPUTS", "1) INSTALLED vs CURRENT", "2) CURRENT vs ALC"


def _b3(mon):
    return f"3) CURRENT vs {mon} BGT"


def _b4(mon):
    return f"4) {mon} BGT vs ALLOCATION"


# (id, column, label with {M} = the month, band id, sql)
_MS = [("m_inst", "INST_GND", "ST-INST GND\n(Installed)", "IN", "SUM(INST_GND)"),
       ("m_cur", "CUR_GND", "CURRENT GND", "IN", "SUM(CUR_GND)"),
       ("m_bgt", "BGT_GND", "{M} BGT", "IN", "SUM(BGT_GND)"),
       ("m_alc", "ALC_GND", "ALC GND", "IN", "SUM(ALC_GND)"),
       ("m_g1", "G1", "GAP\n(Installed − Current)", "1", "SUM(G1)"),
       ("m_g2", "G2", "GAP\n(Current − ALC)", "2", "SUM(G2)"),
       ("m_bgt3", "BGT_GND", "{M} BGT", "3", "SUM(BGT_GND)"),
       ("m_g3", "G3", "GAP\n(Current − {M})", "3", "SUM(G3)"),
       ("m_alc4", "ALC_GND", "ALC GND", "4", "SUM(ALC_GND)"),
       ("m_g4", "G4", "GAP\n({M} BGT − ALC)", "4", "SUM(G4)")]


def _band(b, mon):
    return {"IN": B_IN, "1": B_1, "2": B_2, "3": _b3(mon), "4": _b4(mon)}[b]


def _measures(mon):
    return [{"id": i, "col": c, "label": lab.replace("{M}", mon), "kind": "measure", "fmt": "x", "qty": False, "sql": s,
             "band": _band(b, mon), "shown": True} for i, c, lab, b, s in _MS]


MEASURES = _measures(_mon(time.strftime("%Y%m")))

DIMS = [("TERRITORY", "TERITORY"), ("TERRITORY_HEAD", "TERITORY HEAD"), ("ZONE", "ZONE"), ("ZONAL_NAME", "ZONAL NAME"),
        ("CLUSTER", "CLUSTER"), ("CM_NAME", "CM NAME"), ("ST_CD", "ST CD"), ("ST_NM", "ST NM"),
        ("FLAG1", "FLAG"), ("DIR2", "DIRECTION"), ("FLAG2", "FLAG "), ("SE3", "SHORT / EXCESS"), ("SE4", "SHORT / EXCESS "),
        ("FLAG4", "FLAG  ")]
FLAG_DIMS = ["FLAG1", "DIR2", "FLAG2", "SE3", "SE4", "FLAG4"]
STORE_DIMS = [d for d, _l in DIMS if d not in FLAG_DIMS]
BLANKS = [{"id": "B_REVIEW", "name": "REVIEW FEEDBACK"}]

BASE_COLS = sorted({c["col"] for c in MEASURES} | {d for d, _l in DIMS} | {"ST_STAT", "AS_OF", "LAST_REFRESHED"})
LEVELS = collections.OrderedDict([
    ("TERRITORY", ("TERRITORY", "TERRITORY", "TERRITORY_HEAD")), ("ZONE", ("ZONE", "ZONE", "ZONAL_NAME")),
    ("CLUSTER", ("CLUSTER", "CLUSTER", "CM_NAME")), ("ST", ("STORE", "ST_CD", "ST_NM")),
    ("SE3", ("CURRENT vs BGT", "SE3", None)), ("FLAG4", ("BGT vs ALC FLAG", "FLAG4", None))])


def _catalogue(mon):
    groups = collections.OrderedDict()
    for c in _measures(mon):
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": c["label"], "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    cm = _cm(stmj._meta(False).get("ready"))
    mon = _mon(cm)
    _n, rows = _read(f"SELECT MAX(AS_OF), MAX(LAST_REFRESHED), COUNT(*), SUM(IFF(FLAG1 = 'GAP', 1, 0)),"
                     f" SUM(IFF(FLAG2 = 'GAP', 1, 0)), SUM(IFF(FLAG4 = 'GAP', 1, 0)) FROM {_src(cm)}")
    asof, ref, n, g1, g2, g4 = rows[0] if rows else (None, None, 0, 0, 0, 0)
    asof, ref = str(asof or "")[:10], str(ref or "")[:16]
    ready = None
    if n:
        ready = {"run_id": f"{asof}:{ref}", "as_of": asof, "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n), "requested_by": None, "build_id": f"{asof}:{ref}:{int(n)}", "month": cm}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue(mon) if ready else None,
           "notices": [f"GND gap of every store, {mon} {cm[:4]}: installed vs current (space plan) GND, current vs ALC GND, current "
                       f"vs {mon} BGT and {mon} BGT vs allocation. Threshold ±{TH} gondolas, as the Excel. GAP stores: installed vs "
                       f"current {int(g1 or 0)}, current vs ALC {int(g2 or 0)}, {mon} BGT vs ALC {int(g4 or 0)} of {int(n or 0)}. "
                       f"ST-MJ data as of {asof}, refreshed {ref}."] if n else []}
    _META.update(at=time.time(), val=val)
    return val


EXP = Explorer(
    key="gndgap", prefix="/api/v1/mis/gnd-gap", name="GND Gap Report", read=_read, connect=_connect,
    meta=_meta, source=_source,
    source_label="ST-MJ table (PULSE.STMJ_EXP: installed, BGT, ALC gondolas) + DFS space plan (PULSE.V_PLN_LAYOUT) + store hierarchy",
    levels=LEVELS,
    presets={"store": ["TERRITORY", "ZONE", "CLUSTER", "ST"], "product": ["SE3"]},
    cfg_table=CFG_TABLE,
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_ST": "COUNT(*)", "T_G1": "SUM(IFF(FLAG1 = 'GAP', 1, 0))", "T_G2": "SUM(IFF(FLAG2 = 'GAP', 1, 0))",
              "T_S3": "SUM(IFF(SE3 = 'SHORT', 1, 0))", "T_E3": "SUM(IFF(SE3 = 'EXCESS', 1, 0))",
              "T_TS3": "SUM(IFF(G3 < 0, G3, 0))", "T_TE3": "SUM(IFF(G3 > 0, G3, 0))",
              "T_S4": "SUM(IFF(SE4 = 'SHORT', 1, 0))", "T_E4": "SUM(IFF(SE4 = 'EXCESS', 1, 0))",
              "T_TS4": "SUM(IFF(G4 > 0, G4, 0))", "T_TE4": "SUM(IFF(G4 < 0, G4, 0))"},
    grain=["ST_CD"],
    first_dims=DIMS,
    unique_grain=False,   # ~500 rows: one row per store
    detail_levels=[],
    level_order={"TERRITORY": "1", "ZONE": "1", "CLUSTER": "1", "SE3": "1", "FLAG4": "1"},
    search=["ST", "ZONE", "TERRITORY", "CLUSTER"], rank_sql="SUM(ABS(G4))",
    sort_re=r"^m_g[1-4]$", file_stem="GND_GAP_REPORT")
_engine_config = EXP.config

# ---- the Excel's look: headings dark blue #1F4E78 with white bold Calibri, wrapped, centred; the block headings in their own
# colours (inputs grey, 1 blue, 2 orange, 3 green, 4 purple - the page's CSS); cells Calibri 8 centred, ST NM left, gaps 2
# decimals; flags: GAP / SHORT red #FFC7CE on dark red text, EXCESS amber #FFEB9C, OK green #C6EFCE (the Excel's conditional
# formats); REVIEW FEEDBACK heading yellow.
HEAD = {"al": "c", "bg": "#1F4E78", "fc": "#FFFFFF", "b": 1, "wr": 1, "ff": "Calibri", "fs": 8, "bd": "a"}
YELLOW_HEAD = dict(HEAD, bg="#FFFF00", fc="#000000")
CELL = {"al": "c", "fc": "#000000", "ff": "Calibri", "fs": 8, "bd": "a"}
RED, AMBER, GREEN = {"bg": "#FFC7CE", "fc": "#9C0006", "b": 1}, {"bg": "#FFEB9C", "fc": "#9C5700", "b": 1}, {"bg": "#C6EFCE", "fc": "#006100"}
FLAG_RULES = [{"t": "text", "op": "is", "v1": "GAP", "s": dict(RED)},
              {"t": "text", "op": "is", "v1": "SHORT", "s": dict(RED)},
              {"t": "text", "op": "is", "v1": "EXCESS", "s": dict(AMBER)},
              {"t": "text", "op": "is", "v1": "OK", "s": dict(GREEN)}]


def _default_formats():
    out = {}
    for d, _l in DIMS:
        out["_d_" + d] = {"head": dict(HEAD), "cell": dict(CELL, **({"al": "l"} if d == "ST_NM" else {}))}
        if d in FLAG_DIMS:
            out["_d_" + d]["rules"] = [dict(r) for r in FLAG_RULES]
    for i, _c, _lab, b, _s in _MS:
        out[i] = {"head": dict(HEAD), "cell": dict(CELL, **({"b": 1} if i.startswith("m_g") else {})),
                  "num": {"dec": 2, "sep": "none"}}
    for b in BLANKS:
        out[b["id"]] = {"head": dict(YELLOW_HEAD), "cell": dict(CELL, al="l")}
    return out


def _default_layout(mon):
    order = (["_d_" + d for d in STORE_DIMS] + ["m_inst", "m_cur", "m_bgt", "m_alc", "m_g1", "_d_FLAG1", "m_g2", "_d_DIR2",
                                                "_d_FLAG2", "m_bgt3", "m_g3", "_d_SE3", "m_alc4", "m_g4", "_d_SE4", "_d_FLAG4"]
             + [b["id"] for b in BLANKS])
    return {"order": order,
            "groups": [{"name": B_IN, "cols": ["m_inst", "m_cur", "m_bgt", "m_alc"]},
                       {"name": B_1, "cols": ["m_g1", "_d_FLAG1"]},
                       {"name": B_2, "cols": ["m_g2", "_d_DIR2", "_d_FLAG2"]},
                       {"name": _b3(mon), "cols": ["m_bgt3", "m_g3", "_d_SE3"]},
                       {"name": _b4(mon), "cols": ["m_alc4", "m_g4", "_d_SE4", "_d_FLAG4"]}],
            "frozen": {"_d_" + d: 1 for d in STORE_DIMS},
            "widths": {"_d_TERRITORY": 56, "_d_TERRITORY_HEAD": 96, "_d_ZONE": 52, "_d_ZONAL_NAME": 130, "_d_CLUSTER": 66,
                       "_d_CM_NAME": 110, "_d_ST_CD": 60, "_d_ST_NM": 150, "m_inst": 74, "m_cur": 70, "m_bgt": 66, "m_alc": 64,
                       "m_g1": 84, "_d_FLAG1": 50, "m_g2": 80, "_d_DIR2": 70, "_d_FLAG2": 50, "m_bgt3": 66, "m_g3": 80,
                       "_d_SE3": 76, "m_alc4": 64, "m_g4": 84, "_d_SE4": 76, "_d_FLAG4": 50, "B_REVIEW": 220}}


def _config(refresh=False):
    """Until an admin saves, the Excel's blocks, order, blank column and colours are the layout (nothing is written); after
    a save, the saved keys win and the Excel's colours fill in under them. Block headings follow the report month."""
    v = _engine_config(refresh)
    mon = _mon(_cm(stmj._meta(False).get("ready")))
    if not v.get("updated_by"):
        v = dict(v, layout=dict(_default_layout(mon), **(v.get("layout") or {})))
    if not v.get("calcs"):
        v = dict(v, calcs=[dict(b) for b in BLANKS])
    fm = _default_formats()
    for k, f in (v.get("formats") or {}).items():
        fm[k] = dict(fm.get(k) or {}, **(f or {}))
    return dict(v, formats=fm)


EXP.config = _config
router = EXP.router
