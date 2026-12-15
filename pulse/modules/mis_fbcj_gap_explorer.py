"""FBCJ ENTRY GAP REPORT (11-Dec-2026, V64150: the Retail Finance Excel "FBCJ ENTRY GAP REPORT.xlsx" in Reports > Retail Support >
01-PAN INDIA SUPPORT > GAP REPORT > Retail Finance, "keep the exact excel structure and design and colour and format; TD AMOUNT /
MTD AMOUNT from SAP data; REASON, ACTION, REMARK blank"): the MIS Excel grid /mis/fbcj-entry-gap. One row per store: whether the
store made its SAP cash journal (FBCJ) entry yesterday (TD) and on how many days this month (MTD), with the cash journal's
closing amount.

Columns, as the Excel: TERITORY, TERITORY HEAD, ZONE, ZONAL NAME, CLUSTER, CM NAME, ST CD, ST NM | AS PER SAP (FBCJ) CLOSING
AMOUNT: TD AMOUNT, MTD AMOUNT | FBCJ ENTRY - TD: BGT, ACT, STATUS (DONE / PENDING) - MTD: BGT, ACT | REASON, ACTION, REMARK
(blank columns, typed by hand in the Excel).

DATA (read straight from Snowflake, no view of its own - the source below is a sub-query):
  stores     PULSE.V_ADMIN_HIERARCHY: active stores of territory T1 / T2, their territory head, zone, zonal name, cluster and
             CM name live from the HRMS store master (the Excel's 443 stores all match; it lacks the newest stores)
  TD         yesterday (IST) - the FBCJ data is loaded each morning at 06:00 for the days before
  TD ACT     1 when the store has an FBCJ posting (GOLD.FBCJ_POS) dated TD; STATUS = DONE / PENDING
  MTD BGT    days from the 1st of TD's month to TD (the Excel's DAY(TODAY()-1))
  MTD ACT    days in that span with an FBCJ posting. (The Excel counted every posting LINE of the month, so ACT ran far above
             BGT - 125 lines against 9 days; days make ACT comparable to BGT.)
  TD AMOUNT  the cash journal's closing balance on TD (GOLD.FBCJ_CLOSING.CLOSING_SUM = opening + receipts - payments; the
             last closing of the day)
  MTD AMOUNT the closing balance at the store's latest closing this month (TD's balance when TD is done, else its last one)
Every BGT / ACT / amount is summed up the tree (Territory > Zone > Cluster > Store); TD % = ACT / BGT in the tiles.

ACCESS: like the other Retail Support gap grids, whoever opens the report from its folder.
"""
import collections
import time

from .mis_explorer_engine import Explorer, make_reader
from . import rs_hier

SCH = "V2RETAIL.PULSE"
CFG_TABLE = f"{SCH}.FBCJ_GAP_EXP_CONFIG"   # made by the engine on an admin's first save

# TD = yesterday in IST. MTD = TD's month up to TD.
_SRC = """(
WITH p AS (
  SELECT DATEADD(day, -1, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE) AS TD
),
st AS (
  SELECT UPPER(TRIM(h.ST_CD)) AS ST_CD, h.ST_NM, h.TERRITORY, h.TERRITORY_HEAD, h.ZONE, h.ZONAL_NAME, h.CLUSTER, h.CM_NAME
  FROM V2RETAIL.PULSE.V_ADMIN_HIERARCHY h
  WHERE h.IS_ACTIVE AND h.SITE_TYPE = 'STORE' AND h.TERRITORY IN ('T1', 'T2')
),
pos AS (
  SELECT UPPER(TRIM(f.STORE)) AS ST_CD, COUNT(DISTINCT f.BIZ_DATE) AS MTD_ACT, MAX(IFF(f.BIZ_DATE = p.TD, 1, 0)) AS TD_ACT
  FROM V2RETAIL.GOLD.FBCJ_POS f CROSS JOIN p
  WHERE f.BIZ_DATE BETWEEN DATE_TRUNC('month', p.TD) AND p.TD
  GROUP BY 1
),
cl AS (
  SELECT UPPER(TRIM(c.STORE)) AS ST_CD, c.BIZ_DATE, c.CLOSING_SUM
  FROM V2RETAIL.GOLD.FBCJ_CLOSING c CROSS JOIN p
  WHERE c.BIZ_DATE BETWEEN DATE_TRUNC('month', p.TD) AND p.TD
  QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(c.STORE)), c.BIZ_DATE ORDER BY c.CLOSED_AT DESC) = 1
),
amt AS (
  SELECT cl.ST_CD,
         MAX(IFF(cl.BIZ_DATE = p.TD, cl.CLOSING_SUM, NULL)) AS TD_AMT,
         MAX_BY(cl.CLOSING_SUM, cl.BIZ_DATE) AS MTD_AMT,
         MAX(cl.BIZ_DATE) AS LAST_CLOSING
  FROM cl CROSS JOIN p
  GROUP BY cl.ST_CD
),
ld AS (
  SELECT MAX(LOADED_AT) AS LOADED_AT FROM V2RETAIL.GOLD.FBCJ_POS
)
SELECT st.ST_CD, st.ST_NM, st.TERRITORY, st.TERRITORY_HEAD, st.ZONE, st.ZONAL_NAME, st.CLUSTER, st.CM_NAME,
       amt.TD_AMT, amt.MTD_AMT, amt.LAST_CLOSING,
       1 AS TD_BGT,
       COALESCE(pos.TD_ACT, 0) AS TD_ACT,
       IFF(COALESCE(pos.TD_ACT, 0) = 1, 'DONE', 'PENDING') AS TD_STATUS,
       DAY(p.TD) AS MTD_BGT,
       COALESCE(pos.MTD_ACT, 0) AS MTD_ACT,
       p.TD AS TD_DATE,
       ld.LOADED_AT AS LAST_REFRESHED
FROM st CROSS JOIN p CROSS JOIN ld
LEFT JOIN pos ON pos.ST_CD = st.ST_CD
LEFT JOIN amt ON amt.ST_CD = st.ST_CD
) fbcj"""

_read, _connect = make_reader("mis-fbcj-gap")
_META = {"at": 0.0, "val": None}

B_AMT = "AS PER SAP (FBCJ) CLOSING AMOUNT"
B_TD = "FBCJ ENTRY / TD"
B_MTD = "FBCJ ENTRY / MTD"

MEASURES = []


def _m(cid, col, label, band, sql=None):
    MEASURES.append({"id": cid, "col": col, "label": label, "kind": "measure", "fmt": "q", "qty": False,
                     "sql": sql or f"SUM({col})", "band": band, "shown": True})


_m("m_td_amt", "TD_AMT", "TD AMOUNT", B_AMT)
_m("m_mtd_amt", "MTD_AMT", "MTD AMOUNT", B_AMT)
_m("m_td_bgt", "TD_BGT", "BGT", B_TD)
_m("m_td_act", "TD_ACT", "ACT", B_TD)
_m("m_mtd_bgt", "MTD_BGT", "BGT", B_MTD)
_m("m_mtd_act", "MTD_ACT", "ACT", B_MTD)

# the Excel's store columns (its own spelling), then STATUS - a store's DONE / PENDING, shown inside FBCJ ENTRY / TD
DIMS = [("TERRITORY", "TERITORY"), ("TERRITORY_HEAD", "TERITORY HEAD"), ("ZONE", "ZONE"), ("ZONAL_NAME", "ZONAL NAME"),
        ("CLUSTER", "CLUSTER"), ("CM_NAME", "CM NAME"), ("ST_CD", "ST CD"), ("ST_NM", "ST NM"), ("TD_STATUS", "STATUS")]
STORE_DIMS = [d for d, _l in DIMS if d != "TD_STATUS"]
# REASON / ACTION / REMARK: blank columns (heading only), as the Excel where they are typed by hand
BLANKS = [{"id": "B_REASON", "name": "REASON"}, {"id": "B_ACTION", "name": "ACTION"}, {"id": "B_REMARK", "name": "REMARK"}]

BASE_COLS = sorted({c["col"] for c in MEASURES} | {d for d, _l in DIMS} | {"TD_DATE", "LAST_CLOSING", "LAST_REFRESHED"})
LEVELS = collections.OrderedDict([
    ("TERRITORY", ("TERRITORY", "TERRITORY", "TERRITORY_HEAD")), ("ZONE", ("ZONE", "ZONE", "ZONAL_NAME")),
    ("CLUSTER", ("CLUSTER", "CLUSTER", "CM_NAME")), ("ST", ("STORE", "ST_CD", "ST_NM")),
    ("STATUS", ("STATUS", "TD_STATUS", None))])


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": c["label"], "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(TD_DATE), MAX(LAST_REFRESHED), COUNT(*), SUM(TD_ACT) FROM {_SRC}")
    td, ref, n, done = rows[0] if rows else (None, None, 0, 0)
    td, ref = str(td or "")[:10], str(ref or "")[:16]
    ready = None
    if n:
        ready = {"run_id": f"{td}:{ref}", "as_of": td, "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n), "requested_by": None, "build_id": f"{td}:{ref}:{int(n)}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": [f"FBCJ (SAP cash journal) entry of every active T1 / T2 store. TD = {td}: DONE when the store has an FBCJ "
                       f"posting that day ({int(done or 0)} of {int(n or 0)} stores). MTD = days with a posting from the 1st to TD. "
                       f"Amounts = the cash journal's closing balance (TD, and at the latest closing this month). "
                       f"SAP data loaded {ref}."] if n else []}
    _META.update(at=time.time(), val=val)
    return val


# 14-Dec-2026 (V64150: "use the Retail Operations hierarchy, like the retail app"): territory / zone / cluster and their
# heads from the Retail Ops store hierarchy (see rs_hier); a store not in it shows NOT IN HIERARCHY
RS_SRC = rs_hier.over(_SRC, {"TERRITORY": "TERRITORY", "TERRITORY_HEAD": "TERRITORY_NM", "ZONE": "ZONE", "ZONAL_NAME": "ZM_NM", "CLUSTER": "CLUSTER", "CM_NAME": "CM_NM", "ST_NM": "ST_NM"})


EXP = Explorer(
    key="fbcjgap", prefix="/api/v1/mis/fbcj-entry-gap", name="FBCJ Entry Gap Report", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: RS_SRC, source_label="SAP FBCJ (GOLD.FBCJ_POS / FBCJ_CLOSING, daily 06:00) + store hierarchy",
    levels=LEVELS,
    presets={"store": ["TERRITORY", "ZONE", "CLUSTER", "ST"], "product": ["STATUS"]},
    cfg_table=CFG_TABLE,
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_ST": "COUNT(*)", "T_TDB": "SUM(TD_BGT)", "T_TDA": "SUM(TD_ACT)", "T_MB": "SUM(MTD_BGT)", "T_MA": "SUM(MTD_ACT)",
              "T_AMT": "SUM(TD_AMT)"},   # every tile is summed over the rows by the engine - numbers only
    grain=["ST_CD"],
    first_dims=DIMS,
    unique_grain=False,   # ~450 rows: GROUP BY is cheap (one row per store)
    detail_levels=[],
    level_order={"TERRITORY": "1", "ZONE": "1", "CLUSTER": "1", "STATUS": "1"},
    search=["ST", "ZONE", "TERRITORY", "CLUSTER"], rank_sql="SUM(TD_BGT) - SUM(TD_ACT)",
    sort_re=r"^m_td_act$", file_stem="FBCJ_ENTRY_GAP_REPORT")
_engine_config = EXP.config

# ---- the Excel's look (11-Dec-2026, "exact excel design and colour and format")
#  headings: theme accent 5 +80% (#DAE3F3), Calibri 8 bold, centred, wrapped, thin borders; cells Calibri 8 centred (ST NM left),
#  TD BGT bold; STATUS: DONE on green #00B050, PENDING on red #FF0000 (the Excel's conditional formats); REASON / ACTION /
#  REMARK headings yellow #FFFF00. TOTAL rows light green #E2EFDA and the yellow separator columns are the page's CSS.
HEAD = {"al": "c", "bg": "#DAE3F3", "fc": "#000000", "b": 1, "wr": 1, "ff": "Calibri", "fs": 8, "bd": "a"}
YELLOW_HEAD = dict(HEAD, bg="#FFFF00")
CELL = {"al": "c", "fc": "#000000", "ff": "Calibri", "fs": 8, "bd": "a"}
STATUS_RULES = [{"t": "text", "op": "is", "v1": "DONE", "s": {"bg": "#00B050", "fc": "#000000"}},
                {"t": "text", "op": "is", "v1": "PENDING", "s": {"bg": "#FF0000", "fc": "#000000"}}]


def _default_formats():
    out = {}
    for d, _l in DIMS:
        out["_d_" + d] = {"head": dict(HEAD), "cell": dict(CELL, **({"al": "l"} if d == "ST_NM" else {}))}
    out["_d_TD_STATUS"]["rules"] = [dict(r) for r in STATUS_RULES]
    for c in MEASURES:
        cell = dict(CELL, **({"b": 1} if c["id"] == "m_td_bgt" else {}))
        num = {"dec": 0, "sep": "in"} if c["band"] == B_AMT else {"dec": 0, "sep": "none"}
        out[c["id"]] = {"head": dict(HEAD), "cell": cell, "num": num}
    for b in BLANKS:
        out[b["id"]] = {"head": dict(YELLOW_HEAD), "cell": dict(CELL)}
    return out


def _default_layout():
    order = (["_d_" + d for d in STORE_DIMS] + ["m_td_amt", "m_mtd_amt", "m_td_bgt", "m_td_act", "_d_TD_STATUS",
                                                  "m_mtd_bgt", "m_mtd_act"] + [b["id"] for b in BLANKS])
    return {"order": order,
            "groups": [{"name": B_AMT, "cols": ["m_td_amt", "m_mtd_amt"]},
                       {"name": B_TD, "cols": ["m_td_bgt", "m_td_act", "_d_TD_STATUS"]},
                       {"name": B_MTD, "cols": ["m_mtd_bgt", "m_mtd_act"]}],
            "frozen": {"_d_" + d: 1 for d in STORE_DIMS},
            "widths": {"_d_TERRITORY": 56, "_d_TERRITORY_HEAD": 96, "_d_ZONE": 52, "_d_ZONAL_NAME": 150, "_d_CLUSTER": 66,
                       "_d_CM_NAME": 124, "_d_ST_CD": 68, "_d_ST_NM": 150, "m_td_amt": 92, "m_mtd_amt": 82, "m_td_bgt": 48,
                       "m_td_act": 46, "_d_TD_STATUS": 68, "m_mtd_bgt": 68, "m_mtd_act": 68,
                       "B_REASON": 110, "B_ACTION": 110, "B_REMARK": 110}}


def _config(refresh=False):
    """Until an admin saves, the Excel's blocks, order, blank columns and colours are the layout (nothing is written); after
    a save, the saved keys win and the Excel's colours fill in under them."""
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
