"""GROWTH & DE-GROWTH report (21-Dec-2026): the Retail Ops team's GROWTH & D-GROWTH_<MON>-<YYYY>.xlsb
(\\retail\\01-RETAIL OPERATION\\00-PAN INDIA\\12-PROJECT TRACKER\\<YYYY>\\<MM>\\00-G-D GROWTH) on one page, /growth-degrowth, with a tab
per sheet in the Excel's own columns and grouped headers (the shared Excel-style page, pulse/sopchk/app.js + sopchk.Pack):

  <MON>-SALE (one sheet per month in the Excel, here the report date picker: pick 30-Nov for NOV-2026-SALE), its four tables as tabs
      STORE WISE ACH.% & G/DG | TERRITORY WISE | ZONE WISE | CLUSTER WISE | STATE WISE   (TD and MTD: TGT, ACH, OLD STORES ACH, ACH%, LY, G/DG)
  DAY WISE   TERRITORY | ZONE | CLUSTER | STORE | STATE WISE: the month block, then 13 columns for every day of the month up to TD
  DAY DATA   GRP_DAY_DATA: DATE, ST_CD, TGT, SALE, LYSP

DATA: RXL, live - PULSE.V_BI_RXL_DAILY main rows (LY_BASIS = 'Festival dates': the festival-aligned LYSP), the same numbers as the
planning team's DAY-WISE-RXL-TD-MTD-SALES-SUMMARY files the Excel pastes into GRP_DAY_DATA (BUDGET_V / SALE_V / LYSP_V in lakhs).
Hierarchy: PULSE.V_STORE_HIERARCHY (the login scope's source; cluster manager), else PULSE.OPSD_STORE; territory / zonal
head names from PULSE.OPSD_STORE. Nothing is built or scheduled in Snowflake.

Rules (as the Excel's formulas):
  Stores: those with a sale this month up to TD (a store with a budget but no sale yet is left out, as in the Excel)
  OLD store = opened on or before the LY date of the month's 1st day (NEW stores have no like-for-like LY); OLD ACH / OLD LY = theirs only
  ACH% = ACH / TGT; month sheets' MTD ACH% = MTD ACH / MONTH BGT; day sheets' MTD ACH% = MTD ACH / MTD TGT
  G/DG = OLD ACH / OLD LY - 1 (TD, MTD); AVG SALE PER DAY = MTD ACH / days so far; BAL TO DO = MONTH BGT - MTD ACH;
  REQ PER DAY = BAL TO DO / days left in the month
Library: Retail Operations > HO > DE GROWTH STORES, one link per tab (ro_layout.py). Gate: reports.view; rows limited to the caller's stores
(sopchk.Pack, as the other Retail Ops packs); the Territory / Zone / Cluster / Store filter cuts every tab."""
import contextvars
import copy
import time
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

from . import sopchk

PAGE = "/growth-degrowth"
API = "/api/v1/growth-degrowth"
RXL = "V2RETAIL.PULSE.V_BI_RXL_DAILY"
HIER = "V2RETAIL.PULSE.V_STORE_HIERARCHY"   # the app's hierarchy (the login scope's source): store codes, CM name
OPSD = "V2RETAIL.PULSE.OPSD_STORE"   # territory head / zonal head names (and stores the app has not synced)
FIRST_DAY = date(2025, 4, 1)   # RXL's festival LYSP starts here (rxl.py)
_MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
_DAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
_D = contextvars.ContextVar("gdg_date", default="")   # the request's report date (?d=), read by GdgPack.sheet

# the store-wise sheets are scoped by store, the others by their territory / zone / cluster column, totals recomputed
if "gdg" not in sopchk.HIER_PACKS:
    sopchk.HIER_PACKS = sopchk.HIER_PACKS + ("gdg",)


def _dd(d, wd=False):
    """2026-12-20 -> 20-DEC-26 (+ ' (SUN)')."""
    s = "%02d-%s-%02d" % (d.day, _MON[d.month - 1], d.year % 100)
    return s + (" (%s)" % _DAYS[d.weekday()]) if wd else s


# ---- columns: (name, fmt, SQL over the level's sums, extra spec keys). The SQL names: BGT, TD_TGT, TD_ACH, TD_OACH, TD_LY, TD_OLY,
# MTD_TGT, MTD_ACH, MTD_OACH, MTD_LY, MTD_OLY (sums over the rows of the level), D<k>_<X> for day k (day sheets)
def _div(a, b):
    return "(%s) / NULLIF(%s, 0)" % (a, b)


def _gr(a, b):
    return "(%s) / NULLIF(%s, 0) - 1" % (a, b)


GOOD_BAD = [["lt", 0, "bad"], ["ge", 0, "good"]]


def _lbl(name, x):
    return {"name": name, "fmt": "text", "x": x}


def _num(name, x, dp=2, **k):
    return dict({"name": name, "fmt": "num", "x": "ROUND(%s, 4)" % x, "dp": dp, "sum": True}, **k)


def _pct(name, x, calc, gdg=False, **k):
    c = dict({"name": name, "fmt": "pct", "x": x, "calc": calc}, **k)
    if gdg:
        c.update(dp=1, rules=GOOD_BAD)
    return c


def _hid(name, x):
    return {"name": name, "fmt": "num", "x": "ROUND(%s, 4)" % x, "sum": True, "omit": True}


def _block(group, tgt, ach, oach, ly, oly, ly_name="LY-{LY}"):
    """TGT, ACH., OLD STORES ACH., ACH.%, LY, LY G/DG under one heading + the hidden OLD LY (for the G/DG of a total)."""
    g = [group]
    return [_num("TGT", tgt, groups=g), _num("ACH.", ach, groups=g), _num("OLD STORES ACH.", oach, groups=g),
            _pct("ACH.%", _div(ach, tgt), "{ACH.} / {TGT}", groups=g),
            _num(ly_name, ly, groups=g), _pct("LY-{LY} G/DG", _gr(oach, oly), "{OLD STORES ACH.} / {OLD ST LY} - 1", gdg=True, groups=g),
            dict(_hid("OLD ST LY", oly), groups=g)]


def _month_table(labels):
    """A month sheet's TERRITORY / ZONE / CLUSTER / STATE table: labels, then the TD and MTD blocks (MTD TGT = the month budget)."""
    # LY-25 = the OLD stores' LY, as the Excel's tables (their LY = 1,543.25 = the old stores' LY on 20-Dec-2026)
    td = _block("TD", "SUM(TD_TGT)", "SUM(TD_ACH)", "SUM(TD_OACH)", "SUM(TD_OLY)", "SUM(TD_OLY)")
    mtd = _block("MTD", "SUM(BGT)", "SUM(MTD_ACH)", "SUM(MTD_OACH)", "SUM(MTD_OLY)", "SUM(MTD_OLY)")
    mtd[1]["name"], mtd[3]["calc"] = "MTD\nACH.", "{MTD ACH.} / {TGT}"
    return labels + td + mtd


AREA = _num("AREA", "SUM(AREA)", dp=0)
STATES = "LISTAGG(DISTINCT STATE, ', ') WITHIN GROUP (ORDER BY STATE)"

STORE_COLS = [
    _lbl("ST_CD", "ST"), {"name": "DATE", "fmt": "date", "x": "TO_VARCHAR(MAX(OD), 'YYYY-MM-DD')"}, _num("AREA", "SUM(AREA)", dp=0),
    _lbl("STATUS", "MAX(STATUS)"), _lbl("ST_NM", "MAX(ST_NM)"), _lbl("STATES", "MAX(STATE)"), _lbl("TERRITORY", "MAX(TERRITORY)"),
    _lbl("TERRITORY HEAD", "MAX(TH)"), _lbl("ZONE", "MAX(ZONE)"), _lbl("ZONAL NAME", "MAX(ZH)"), _lbl("CLUSTER", "MAX(CLUSTER)"),
    _lbl("CM NAME", "MAX(CM)"), _num("MONTH BGT", "SUM(BGT)"),
    _num("TD TGT", "SUM(TD_TGT)", groups=["TD: {TD}"]), _num("TD ACH.", "SUM(TD_ACH)", groups=["TD: {TD}"]),
    _pct("ACH.%", _div("SUM(TD_ACH)", "SUM(TD_TGT)"), "{TD ACH.} / {TD TGT}", groups=["TD: {TD}"]),
    _num("LY-{LY}", "SUM(TD_LY)", groups=["LY: {LYTD}"]),
    _pct("TD LY-{LY} G/DG", _gr("SUM(TD_OACH)", "SUM(TD_OLY)"), "{TD OLD ACH} / {TD OLD LY} - 1", gdg=True, groups=["LY: {LYTD}"]),
    _num("MTD ACH.", "SUM(MTD_ACH)", groups=["MTD: {MTDR}"]),
    _num("LYSP-MTD-{LY}", "SUM(MTD_LY)", groups=["LY MTD: {LYMTD}"]),
    _pct("MTD LY-{LY} G/DG", _gr("SUM(MTD_OACH)", "SUM(MTD_OLY)"), "{MTD OLD ACH} / {MTD OLD LY} - 1", gdg=True, groups=["LY MTD: {LYMTD}"]),
    _pct("MTD ACH.%", _div("SUM(MTD_ACH)", "SUM(BGT)"), "{MTD ACH.} / {MONTH BGT}", groups=["MTD: {MTDR}"]),
    _num("AVG SALE PER DAY", "SUM(MTD_ACH) / {DAYS}", calc="{MTD ACH.} / {DAYS}"),
    _num("REQ PER DAY", "(SUM(BGT) - SUM(MTD_ACH)) / NULLIF({LEFT}, 0)", calc="({MONTH BGT} - {MTD ACH.}) / {LEFT}"),
    _hid("TD OLD ACH", "SUM(TD_OACH)"), _hid("TD OLD LY", "SUM(TD_OLY)"), _hid("MTD OLD ACH", "SUM(MTD_OACH)"), _hid("MTD OLD LY", "SUM(MTD_OLY)"),
]


def _day_cols(labels):
    """A DAY WISE sheet: labels, the month block, then 13 columns (+ the hidden MTD OLD ST LY) for each day 1..31 of the month."""
    mg = ["MONTH {MON}  (UPTO {TD})"]
    out = labels + [
        _num("MONTH BGT", "SUM(BGT)", groups=mg), _num("MTD ACH.", "SUM(MTD_ACH)", groups=mg),
        _pct("MONTH ACH.%", _div("SUM(MTD_ACH)", "SUM(BGT)"), "{MTD ACH.} / {MONTH BGT}", groups=mg),
        _num("BAL TO DO", "SUM(BGT) - SUM(MTD_ACH)", groups=mg),
        _num("REQ PER DAY", "(SUM(BGT) - SUM(MTD_ACH)) / NULLIF({LEFT}, 0)", groups=mg, calc="{BAL TO DO} / {LEFT}")]
    for k in range(1, 32):
        g, p = ["{D%d}" % k], "D%d_" % k
        s = lambda x: "SUM(%s%s)" % (p, x)   # noqa: E731
        out += [
            _num("TGT", s("TGT"), groups=g, day=k), _num("ACH.", s("ACH"), groups=g, day=k), _num("OLD ST ACH.", s("OACH"), groups=g, day=k),
            _pct("ACH.%", _div(s("ACH"), s("TGT")), "{ACH.} / {TGT}", groups=g, day=k),
            _num("LY {LY%d}" % k, s("LY"), groups=g, day=k), _num("OLD ST LY", s("OLY"), groups=g, day=k),
            _pct("G/DG", _gr(s("OACH"), s("OLY")), "{OLD ST ACH.} / {OLD ST LY} - 1", gdg=True, groups=g, day=k),
            _num("MTD TGT", s("CTGT"), groups=g, day=k), _num("MTD ACH.", s("CACH"), groups=g, day=k),
            _num("MTD OLD ST ACH.", s("COACH"), groups=g, day=k),
            _pct("MTD ACH.%", _div(s("CACH"), s("CTGT")), "{MTD ACH.} / {MTD TGT}", groups=g, day=k),
            _num("LY MTD {LYS} TO {LY%d}" % k, s("CLY"), groups=g, day=k),
            _pct("MTD G/DG", _gr(s("COACH"), s("COLY")), "{MTD OLD ST ACH.} / {MTD OLD ST LY} - 1", gdg=True, groups=g, day=k),
            dict(_hid("MTD OLD ST LY", s("COLY")), groups=g, day=k)]
    return out


T, TH = _lbl("TERRITORY", "TERRITORY"), _lbl("TERRITORY HEAD", "MAX(TH)")
ZONE_DAY = [_lbl("TERRITORY", "MAX(TERRITORY)"), _lbl("ZONE", "ZONE"), _lbl("ZONAL NAME", "MAX(ZH)")]
CL_DAY = [_lbl("TERRITORY", "MAX(TERRITORY)"), _lbl("ZONE", "MAX(ZONE)"), _lbl("ZONAL NAME", "MAX(ZH)"), _lbl("CLUSTER", "CLUSTER"),
          _lbl("CM NAME", "MAX(CM)")]
ST_DAY = [_lbl("TERRITORY", "MAX(TERRITORY)"), _lbl("ZONE", "MAX(ZONE)"), _lbl("ZONAL NAME", "MAX(ZH)"), _lbl("CLUSTER", "MAX(CLUSTER)"),
          _lbl("CM NAME", "MAX(CM)"), _lbl("ST_CD", "ST"), _lbl("ST_NM", "MAX(ST_NM)"), _lbl("STATUS", "MAX(STATUS)")]

# key, Excel sheet / table, title, kind, GROUP BY (level), ORDER BY, columns, store column (name), rows
SHEETS = [
    ("M_STORE", "MONTH SALE - STORE WISE", "STORE WISE {MON} ACH.% & G/DG  |  DATE: {TD}", "one", ["ST"],
     "MAX(TERRITORY), MAX(ZONE), MAX(CLUSTER), ST", STORE_COLS, "ST_CD", 520),
    ("M_TERRITORY", "MONTH SALE - TERRITORY WISE", "TERRITORY WISE-{MON} ACH.% & G/DG", "one", ["TERRITORY"], "TERRITORY",
     _month_table([T, TH, _lbl("STATE", STATES), AREA]), None, 10),
    ("M_ZONE", "MONTH SALE - ZONE WISE", "ZONE WISE-{MON} ACH.% & G/DG", "one", ["ZONE"], "MAX(TERRITORY), ZONE",
     _month_table([_lbl("ZONE", "ZONE"), _lbl("ZM NM", "MAX(ZH)"), _lbl("TERRITORY", "MAX(TERRITORY)"), _lbl("STATES", STATES), TH, AREA]), None, 30),
    ("M_CLUSTER", "MONTH SALE - CLUSTER WISE", "CLUSTER WISE {MON} ACH.% & G/DG", "one", ["CLUSTER"], "MAX(TERRITORY), MAX(ZONE), CLUSTER",
     _month_table([_lbl("CLUSTER", "CLUSTER"), _lbl("STATE", STATES), _lbl("CM_NM", "MAX(CM)"), _lbl("TERRITORY", "MAX(TERRITORY)"), AREA]), None, 100),
    ("M_STATE", "MONTH SALE - STATE WISE", "STATE WISE {MON} ACH.% & G/DG", "one", ["TERRITORY", "STATE"], "TERRITORY, STATE",
     _month_table([T, TH, _lbl("STATE", "STATE")]), None, 60),
    ("D_TERRITORY", "TERRITORY WISE", "TERRITORY WISE - {MON} (DAY WISE)   |   DATA UPTO: {TD}", "one", ["TERRITORY"], "TERRITORY",
     _day_cols([T, TH]), None, 10),
    ("D_ZONE", "ZONE WISE", "ZONE WISE - {MON} (DAY WISE)   |   DATA UPTO: {TD}", "one", ["ZONE"], "MAX(TERRITORY), ZONE",
     _day_cols(ZONE_DAY), None, 30),
    ("D_CLUSTER", "CLUSTER WISE", "CLUSTER WISE - {MON} (DAY WISE)   |   DATA UPTO: {TD}", "one", ["CLUSTER"], "MAX(TERRITORY), MAX(ZONE), CLUSTER",
     _day_cols(CL_DAY), None, 100),
    ("D_STORE", "STORE WISE", "STORE WISE - {MON} (DAY WISE)   |   DATA UPTO: {TD}", "one", ["ST"], "MAX(TERRITORY), MAX(ZONE), MAX(CLUSTER), ST",
     _day_cols(ST_DAY), "ST_CD", 520),
    ("D_STATE", "STATE WISE", "STATE WISE - {MON} (DAY WISE)   |   DATA UPTO: {TD}", "one", ["TERRITORY", "STATE"], "TERRITORY, STATE",
     _day_cols([T, _lbl("STATES", "STATE")]), None, 60),
]
DAY_DATA = ("DAY_DATA", "GRP_DAY_DATA", "DAY DATA - {MON} (RXL, LAKHS)  |  DATA UPTO: {TD}", "detail",
            [{"name": "DATE", "fmt": "date"}, {"name": "ST_CD", "fmt": "text"}, {"name": "TGT", "fmt": "num", "dp": 2},
             {"name": "SALE", "fmt": "num", "dp": 2}, {"name": "LYSP", "fmt": "num", "dp": 2}])
LINKS = {"M_STORE": "Growth & De-Growth - Store wise ACH.% & G/DG", "M_TERRITORY": "Growth & De-Growth - Territory wise ACH.% & G/DG",
         "M_ZONE": "Growth & De-Growth - Zone wise ACH.% & G/DG", "M_CLUSTER": "Growth & De-Growth - Cluster wise ACH.% & G/DG",
         "M_STATE": "Growth & De-Growth - State wise ACH.% & G/DG", "D_TERRITORY": "Growth & De-Growth - Territory wise (day wise)",
         "D_ZONE": "Growth & De-Growth - Zone wise (day wise)", "D_CLUSTER": "Growth & De-Growth - Cluster wise (day wise)",
         "D_STORE": "Growth & De-Growth - Store wise (day wise)", "D_STATE": "Growth & De-Growth - State wise (day wise)",
         "DAY_DATA": "Growth & De-Growth - Day data (RXL)"}


def _spec():
    """The base spec: column codes C001 (hidden row label: TOTAL) .. ; names hold {placeholders} filled per report date (GdgPack.sheet)."""
    sheets, sql = [], {}
    for key, sheet, title, kind, grp, order, cols, store, rows in SHEETS:
        spec_cols = [{"col": "C001", "groups": [], "name": "ROW", "fmt": "text", "omit": True}]
        xs, sc = [], None
        for i, c in enumerate(cols):
            code = "C%03d" % (i + 2)
            xs.append((code, c["x"]))
            sc = code if store and c["name"] == store and sc is None else sc
            spec_cols.append(dict({k: v for k, v in c.items() if k != "x"}, col=code, groups=list(c.get("groups") or [])))
        sheets.append({"key": key, "sheet": sheet, "title": title, "link_title": LINKS[key], "kind": kind, "depth": 2,
                       "store_col": sc, "columns": spec_cols, "rows": rows, "export": True})
        sql[key] = (grp, order, xs)
    key, sheet, title, kind, cols = DAY_DATA
    sheets.append({"key": key, "sheet": sheet, "title": title, "link_title": LINKS[key], "kind": kind, "depth": 1, "store_col": "C003",
                   "columns": [{"col": "C001", "groups": [], "name": "ROW", "fmt": "text", "omit": True}] +
                              [dict(c, col="C%03d" % (i + 2), groups=[]) for i, c in enumerate(cols)], "rows": 16000, "export": True})
    return {"source": "RXL (PULSE.V_BI_RXL_DAILY, festival LYSP), live; values in lakhs", "loaded_at": "", "sheets": sheets}, sql


SPEC, SQL = _spec()
_NLAB = {key: len([c for c in cols if c["fmt"] == "text"]) for key, _s, _t, _k, _g, _o, cols, _st, _r in SHEETS if key.startswith("D_")}


def _calc_expr(calc, cols, consts):
    """'{TD ACH.} / {TD TGT}' -> 'C016 / C015' by the column names (cols: the same heading's columns first), constants filled."""
    out = calc
    for k, v in consts.items():
        out = out.replace("{%s}" % k, str(v))
    while "{" in out:
        a = out.index("{")
        b = out.index("}", a)
        name = out[a + 1:b]
        col = next(c["col"] for c in cols if c.get("_n") == name)
        out = out[:a] + col + out[b + 1:]
    return out


def _base(d):
    """The store rows of the report date's month: r = RXL day rows, s = stores with hierarchy and OLD / NEW, f = store x day facts."""
    return (
        "WITH p AS (SELECT TO_DATE('{D}') D, DATE_TRUNC(MONTH, TO_DATE('{D}')) M0, LAST_DAY(TO_DATE('{D}')) M1),"
        " r AS (SELECT x.SALES_DATE SD, UPPER(TRIM(x.STORE_CODE)) ST, COALESCE(x.BUDGET_V, 0) / 1e5 TGT, COALESCE(x.SALE_V, 0) / 1e5 ACH,"
        " COALESCE(x.LYSP_V, 0) / 1e5 LY, x.LYSP_DATE LYD, x.OPENING_DATE OD, x.STORE_NAME NM, UPPER(TRIM(x.STATE)) STATE, x.AREA_SQFT AREA"
        " FROM {RXL} x JOIN p ON x.SALES_DATE BETWEEN p.M0 AND p.M1 WHERE x.LY_BASIS = 'Festival dates'),"
        " l0 AS (SELECT MAX(r.LYD) L0 FROM r JOIN p ON r.SD = p.M0),"
        " o AS (SELECT UPPER(TRIM(STORE_CODE)) ST, TERRITORY, TERRITORY_NAME TH, ZONE_LABEL ZONE, ZH, CLUSTER_CODE CLUSTER, CLUSTER_MANAGER CM"
        " FROM {OPSD} QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(STORE_CODE)) ORDER BY ZONE_LABEL) = 1),"
        " v AS (SELECT UPPER(TRIM(STORE_CODE)) ST, NULLIF(TRIM(TERRITORY_CODE), '') TERRITORY, NULLIF(TRIM(ZONE_CODE), '') ZONE,"
        " NULLIF(TRIM(CLUSTER_CODE), '') CLUSTER, NULLIF(TRIM(CLUSTER_HEAD_NAME), '') CM FROM {HIER}"
        " QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(STORE_CODE)) ORDER BY SYNCED_AT DESC) = 1),"
        " h0 AS (SELECT COALESCE(v.ST, o.ST) ST, COALESCE(v.TERRITORY, o.TERRITORY) TERRITORY, COALESCE(v.ZONE, o.ZONE) ZONE,"
        " COALESCE(v.CLUSTER, o.CLUSTER) CLUSTER, COALESCE(v.CM, o.CM) CM FROM v FULL JOIN o ON o.ST = v.ST),"
        " h AS (SELECT h0.*, t.TH, z.ZH FROM h0"
        " LEFT JOIN (SELECT TERRITORY, MAX(TH) TH FROM o GROUP BY 1) t ON t.TERRITORY = h0.TERRITORY"
        " LEFT JOIN (SELECT ZONE, MAX(ZH) ZH FROM o GROUP BY 1) z ON z.ZONE = h0.ZONE),"
        " s0 AS (SELECT r.ST, MAX(r.NM) ST_NM, MAX(r.STATE) STATE, MAX(r.AREA) AREA, MAX(r.OD) OD,"
        " IFF(MAX(r.OD) IS NULL OR MAX(r.OD) <= l0.L0, 'OLD', 'NEW') STATUS"
        " FROM r CROSS JOIN l0 CROSS JOIN p GROUP BY r.ST, l0.L0, p.D HAVING SUM(IFF(r.SD <= p.D, ABS(r.ACH), 0)) > 0),"
        " s AS (SELECT s0.*, COALESCE(h.TERRITORY, 'NOT IN HIERARCHY') TERRITORY, h.TH, COALESCE(h.ZONE, 'NOT IN HIERARCHY') ZONE, h.ZH,"
        " COALESCE(h.CLUSTER, 'NOT IN HIERARCHY') CLUSTER, h.CM FROM s0 LEFT JOIN h ON h.ST = s0.ST),"
        " f AS (SELECT r.SD, DAY(r.SD) DN, r.SD <= p.D UPTO, r.SD = p.D ISTD, r.TGT, r.ACH, r.LY, IFF(s.STATUS = 'OLD', r.ACH, 0) OACH,"
        " IFF(s.STATUS = 'OLD', r.LY, 0) OLY, s.* FROM r JOIN s ON s.ST = r.ST CROSS JOIN p)"
    ).replace("{D}", d).replace("{RXL}", RXL).replace("{HIER}", HIER).replace("{OPSD}", OPSD)


_KEEP = "ST, ST_NM, STATE, AREA, OD, STATUS, TERRITORY, TH, ZONE, ZH, CLUSTER, CM"
_MONTH_SUMS = ("SUM(TGT) BGT, SUM(IFF(ISTD, TGT, 0)) TD_TGT, SUM(IFF(ISTD, ACH, 0)) TD_ACH, SUM(IFF(ISTD, OACH, 0)) TD_OACH,"
               " SUM(IFF(ISTD, LY, 0)) TD_LY, SUM(IFF(ISTD, OLY, 0)) TD_OLY, SUM(IFF(UPTO, TGT, 0)) MTD_TGT, SUM(IFF(UPTO, ACH, 0)) MTD_ACH,"
               " SUM(IFF(UPTO, OACH, 0)) MTD_OACH, SUM(IFF(UPTO, LY, 0)) MTD_LY, SUM(IFF(UPTO, OLY, 0)) MTD_OLY")


def _order(grp, order):
    return order.replace("MAX(TERRITORY)", "MAX(TERRITORY) = 'NOT IN HIERARCHY', MAX(TERRITORY)") if "MAX(TERRITORY)" in order else (
        "%s = 'NOT IN HIERARCHY', %s" % (grp[0], order))


def _sheet_sql(key, d, consts):
    """One row per level value + the TOTAL row (ROW_NO 1, C001 = 'TOTAL'), columns C001.. as SPEC; d = report date YYYY-MM-DD.
    A DAY WISE sheet: one row per level value (and TOTAL) and day of the month - its labels as C-columns, DN and the day's sums -
    pivoted to the sheet's columns in GdgPack._data (the 400+ column pivot in SQL took ~23 s to compile)."""
    base = _base(d)
    if key == "DAY_DATA":
        return ("(%s SELECT ROW_NUMBER() OVER (ORDER BY SD, ST) ROW_NO, CAST(NULL AS VARCHAR) C001, TO_VARCHAR(SD, 'YYYY-MM-DD') C002,"
                " ST C003, ROUND(TGT, 4) C004, ROUND(ACH, 4) C005, ROUND(LY, 4) C006 FROM f WHERE UPTO) gs" % base)
    grp, order, xs = SQL[key]
    g, tot = ", ".join(grp), "GROUPING(%s) = 1" % grp[0]
    if key.startswith("D_"):
        lab = ["IFF(%s, NULL, %s) AS %s" % (tot, x, code) for code, x in xs[:_NLAB[key]]]
        return ("(%s SELECT DENSE_RANK() OVER (ORDER BY %s DESC, %s) ROW_NO, IFF(%s, 'TOTAL', NULL) C001, %s, DN,"
                " SUM(TGT) TGT, SUM(ACH) ACH, SUM(OACH) OACH, SUM(LY) LY, SUM(OLY) OLY FROM f"
                " GROUP BY GROUPING SETS ((%s, DN), (DN))) gs" % (base, tot, _order(grp, order), tot, ", ".join(lab), g))
    sa = "sa AS (SELECT %s, %s FROM f GROUP BY %s)" % (_KEEP, _MONTH_SUMS, _KEEP)
    sel = []
    for code, x in xs:
        for k, v in consts.items():
            x = x.replace("{%s}" % k, str(v))
        if not x.startswith(("ROUND(", "(")) and "/" not in x:   # a label: blank on the TOTAL row
            x = "IFF(%s, NULL, %s)" % (tot, x)
        sel.append("%s AS %s" % (x, code))
    return ("(%s, %s SELECT ROW_NUMBER() OVER (ORDER BY %s DESC, %s) ROW_NO, IFF(%s, 'TOTAL', NULL) C001, %s FROM sa"
            " GROUP BY GROUPING SETS ((%s), ())) gs" % (base, sa, tot, _order(grp, order), tot, ", ".join(sel), g))


def _r(x):
    return None if x is None else round(x, 6)


def _q(a, b):
    return a / b if b else None


def _day_row(lab, days, ndays, upto, left):
    """A DAY WISE sheet's row from its labels and {day: (TGT, ACH, OACH, LY, OLY)}: the month block, then 14 columns a day."""
    bgt = sum(v[0] for v in days.values())
    mtd = sum(v[1] for k, v in days.items() if k <= upto)
    row = list(lab) + [_r(bgt), _r(mtd), _q(mtd, bgt), _r(bgt - mtd), _r(_q(bgt - mtd, left))]
    c = [0.0] * 5
    for k in range(1, 32):
        t, a, oa, ly, oly = days.get(k, (0.0,) * 5) if k <= ndays else (None,) * 5
        if t is None:
            row += [None] * 14
            continue
        c = [c[0] + t, c[1] + a, c[2] + oa, c[3] + ly, c[4] + oly]
        row += [_r(t), _r(a), _r(oa), _q(a, t), _r(ly), _r(oly), (_q(oa, oly) - 1) if oly else None,
                _r(c[0]), _r(c[1]), _r(c[2]), _q(c[1], c[0]), _r(c[3]), (_q(c[2], c[4]) - 1) if c[4] else None, _r(c[4])]
    return row


def _today_ist():
    return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date()


async def _set_d(d: str = ""):
    _D.set(d or "")


class GdgPack(sopchk.Pack):
    """sopchk.Pack over live RXL queries: the report date (?d=) picks the month; the spec's names and day columns follow it."""
    _VAR = {}   # (sheet key, report date) -> that date's sheet spec

    def _routes(self):
        self.router.dependencies.append(Depends(_set_d))   # every route: the report date for sheet()
        super()._routes()

    # ---- report date
    def _latest(self):
        """(latest day with RXL sales before today IST, RXL refreshed at)."""
        hit = sopchk.Pack._MEM.get(("meta", self.code, "latest"))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        sql = ("select to_varchar(max(SALES_DATE), 'YYYY-MM-DD') D, to_varchar(max(REFRESHED_AT), 'DD-Mon-YYYY HH24:MI') R from %s"
               " where LY_BASIS = 'Festival dates' and SALE_V <> 0 and SALES_DATE < '%s'" % (RXL, _today_ist().isoformat()))
        names, raw = self._run("meta", sql, {}, [int(time.time() // sopchk.META_SECONDS)], 1, None)
        r = dict(zip(names, raw[0])) if raw else {}
        if not r.get("D"):
            raise HTTPException(503, "RXL has no sales yet.")
        out = (r["D"], r.get("R") or "")
        sopchk.Pack._MEM[("meta", self.code, "latest")] = (time.time(), out)
        return out

    def _asof(self, d):
        d = (d or "").strip()
        if not d:
            return None
        try:
            x = date.fromisoformat(d)
        except ValueError:
            raise HTTPException(422, "Bad date.")
        if x < FIRST_DAY or d > self._latest()[0]:
            raise HTTPException(404, "No report for that date.")
        return d

    def _dates(self, uid):
        last = date.fromisoformat(self._latest()[0])
        return [(last - timedelta(days=i)).isoformat() for i in range((last - FIRST_DAY).days + 1)]

    def _meta(self, uid, d=None):
        dd = date.fromisoformat(d or self._latest()[0])
        f = lambda x: x.strftime("%d-%b-%Y")   # noqa: E731
        return ({"title": "%s — %s" % (self.tag, f(dd)), "td": f(dd), "day": dd.strftime("%A"), "mtd_from": f(dd.replace(day=1)),
                 "mtd_days": dd.day}, self._latest()[1])

    def _lydates(self, d):
        """{day of month: its LY date} for the month of d (RXL LYSP_DATE)."""
        m0 = d.replace(day=1)
        hit = sopchk.Pack._MEM.get(("lyd", self.code, m0.isoformat()))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        sql = ("select day(SALES_DATE) K, to_varchar(max(LYSP_DATE), 'YYYY-MM-DD') L from %s where LY_BASIS = 'Festival dates'"
               " and SALES_DATE between '%s' and last_day(to_date('%s')) group by 1" % (RXL, m0.isoformat(), m0.isoformat()))
        names, raw = self._run("dates", sql, {}, [m0.isoformat(), int(time.time() // sopchk.META_SECONDS)], 40, None)
        out = {int(r[0]): date.fromisoformat(r[1]) for r in raw if r[1]}
        sopchk.Pack._MEM[("lyd", self.code, m0.isoformat())] = (time.time(), out)
        return out

    def _consts(self, d):
        """Placeholders of the report date d (a date)."""
        ly = self._lydates(d)
        last = (d.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        l1, ltd = ly.get(1), ly.get(d.day)
        c = {"MON": "%s-%02d" % (_MON[d.month - 1], d.year % 100), "TD": _dd(d), "DAYS": d.day, "LEFT": last.day - d.day,
             "LY": "%02d" % ((ltd.year if ltd else d.year - 1) % 100), "LYTD": _dd(ltd, True) if ltd else "",
             "MTDR": "01-%s" % _dd(d) if d.day > 1 else _dd(d), "LYMTD": "%s TO %s" % (_dd(l1), _dd(ltd)) if l1 and ltd else "",
             "LYS": _dd(l1) if l1 else "", "LAST": last.day}
        for k in range(1, 32):
            c["D%d" % k] = _dd(d.replace(day=k), True) if k <= last.day else ""
            c["LY%d" % k] = _dd(ly[k], True) if k in ly else ""
        return c

    def _date(self):
        return date.fromisoformat(_D.get() or self._latest()[0])

    def sheet(self, key):
        """The sheet's spec for the request's report date: names with its dates, the days after it (and past the month) hidden,
        the totals' formulas (calc) on this sheet's column codes."""
        base = super().sheet(key)
        d = self._date()
        hit = GdgPack._VAR.get((key, d))
        if hit:
            return hit
        consts = self._consts(d)
        s = copy.deepcopy(base)

        def fill(t):
            for k, v in consts.items():
                t = t.replace("{%s}" % k, str(v))
            return t
        s["title"] = fill(s["title"])
        for c in s["columns"]:
            c["_n"] = " ".join(c["name"].split())   # the placeholder name, for calc look-ups within a day block
        for c in s["columns"]:
            k = c.get("day")
            if k and k > d.day:
                c["omit"] = True
            if c.get("calc"):
                pool = [x for x in s["columns"] if x.get("day") == k] if k else s["columns"]
                pool = [x for x in pool if x["groups"] == c["groups"]] + pool   # the same heading's columns first
                c["calc"] = _calc_expr(c["calc"], pool, {kk: v for kk, v in consts.items() if kk in ("DAYS", "LEFT")})
        for c in s["columns"]:
            c.pop("_n")
            c["name"], c["groups"] = fill(c["name"]), [fill(g) for g in c["groups"]]
        if len(GdgPack._VAR) > 200:
            GdgPack._VAR.clear()
        GdgPack._VAR[(key, d)] = s
        return s

    # ---- Snowflake
    def _scope(self, s, ctx, binds, d=None, totals=False):
        where, key = super()._scope(s, ctx, binds, None, totals)
        return where, key + [d or self._latest()[0]]

    def _data(self, s, key, ctx, d=None):
        """DAY WISE sheets: the long (level x day) rows pivoted here; the other sheets as sopchk.Pack."""
        if not key.startswith("D_"):
            return super()._data(s, key, ctx, d)
        binds = {}
        where, ckey = self._scope(s, ctx, binds, d, totals=True)
        mk = sopchk.json.dumps([self.code, key, ckey, self._meta(ctx.user_id)[1]], default=str)
        hit = sopchk.Pack._MEM.get(mk)
        if hit and time.time() - hit[0] < sopchk.CACHE_SECONDS:
            return hit[1]
        n = _NLAB[key]
        labs = ["C%03d" % i for i in range(1, n + 2)]
        sql = "select ROW_NO, %s, DN, TGT, ACH, OACH, LY, OLY from %s %s order by ROW_NO, DN" % (
            ", ".join(labs), self._src(s, d), ("where " + " and ".join(where)) if where else "")
        names, raw = self._run(key, sql, binds, [key, ckey], sopchk.MAX_ROWS, ctx.user_id)
        dd = date.fromisoformat(d or self._latest()[0])
        consts = self._consts(dd)
        by, order = {}, []
        for r in raw:
            k = r[0]
            if k not in by:
                by[k] = (list(r[1:n + 2]), {})
                order.append(k)
            by[k][1][int(r[n + 2])] = tuple(float(x or 0) for x in r[n + 3:n + 8])
        rows = [_day_row(by[k][0], by[k][1], consts["LAST"], dd.day, consts["LEFT"]) for k in order]
        rows = self._scoped(s, ctx, rows, ckey[:3] if ckey else ckey)
        if len(sopchk.Pack._MEM) > 60:
            sopchk.Pack._MEM.clear()
        sopchk.Pack._MEM[mk] = (time.time(), rows)
        return rows

    def _src(self, s, d):
        dd = date.fromisoformat(d or self._latest()[0])
        return _sheet_sql(s["key"], dd.isoformat(), {"DAYS": dd.day, "LEFT": self._consts(dd)["LEFT"]})


try:
    GDG = GdgPack("gdg", API, PAGE, SPEC, {"": "/HO/DE GROWTH STORES"}, [], "GROWTH & DE-GROWTH")
    router = GDG.router
except FileNotFoundError:
    GDG, router = None, APIRouter()


def seed(cur):
    if GDG:
        GDG.seed(cur)
