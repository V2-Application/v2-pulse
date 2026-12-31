"""RETAIL HR ALIGNMENT GAP REPORTS (31-Dec-2026, V64150: four Excels, "i need reports in v2pulse under Retail Support > DEPT STRUCTURE >
03-RETAIL HR > GAP REPORT, detailed gap and one-liner gap"). One page file, /hr-align/<slug>, a STATE SUMMARY tab (the one-liner) and
the Excel's sheet (the detailed gap) each:

  local-manpower   LOCAL MANPOWER ALIGNMENT REVIEW_DONE.xlsx       store x the 9 local designations, BGT / ACT / SH-EX
  local-hiring     TEAM ALIGNMENT FOR LOCAL HIRING_DONE.xlsx       upcoming (UPC) stores: local staff BGT / ACT / DIFF / PRESENT
  core-team        CORE TEAM ALIGNMENT REVIEW  ATR_DONE.xlsx       SM / ASM / LP / INTERNAL / SG: BGT, ACT, last punch, punched at own store
  onboarding       BGT VS ACT ONBOARDING REVIEW_DONE.xlsx          SM / ASM: BGT, ACT, short, excess, who, DOJ, last working, to be joined

The Excels are formats (headings, two sample stores); all data is live from Snowflake, read once per sheet and cached:
  stores   V2RETAIL.PULSE.HR_RETAIL_EXP. Active stores + upcoming ones with a seat or an employee (local-hiring: every upcoming store,
           no seats = "SEATS NOT CREATED"). Closed stores are left out. Opening date of an upcoming store: GOLD.HR_HIER_STORE.
           STORE AREA: GOLD.DIM_STORE_V2 floor area (blank in the store master), as SEAT BGT VS ACT.
  BGT      V2RETAIL.BRONZE.HRMS_BGTSEATS_MASTER, ACTIVE seats by DESIGNATION
  ACT      V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER, STATUS ACTIVE by DESIGNATION - the exact designation, as the HR RETAIL one-liner: NAPS SG / NAPS HK /
           NAPS CASHIER are not SG / HK / CASHIER. CSD has no active seat or employee in HRMS (31-Dec-2026).
  PRESENT  the local staff who punched on the last day of PULSE.HR_ATTENDANCE_DAILY
  punch    PULSE.V_HR_PUNCH_LOCATION_GAP: the last punch and the store of its machine (HR_ATTENDANCE_DAILY.PUNCH_LOCATION only repeats the base
           store). TRUE = every one of them last punched at this store; FALSE = the REMARKS name who did not.
  TBJ      RETAIL_HUB.RC_CANDIDATES, active and TO BE JOINED / JOIN, SELECTED FOR (else APPLIED FOR) SM / ASM. The app has the state, seldom the store:
           the store row counts only a candidate whose LOCATION is the store's name, the STATE SUMMARY counts them all.
  SHORT / EXCESS are added up store by store and designation by designation (one store's excess never hides another's short).
No source in Snowflake, left blank: RETAIL_HR_NM, TERRITORY NM, the RECRUITER columns, and the typed ATR / REMARKS.
Access: HR, EXEC and PLATFORM only (employee names)."""
import logging

from fastapi import APIRouter

from . import sopchk
from .bfit import BfPack
from .itrk import _c, _number, _wrap

NAVY, WHITE = "#1F4E78", "#FFFFFF"
H = dict(bg=NAVY, fg=WHITE)
SHEX = [["lt", 0, "bad"], ["gt", 0, "warn"]]
DOT = " \u00b7 "
FOLDER = "/DEPT STRUCTURE/03-RETAIL HR/GAP REPORT"
LOCAL = [("CASHIER", "CASH", "CASHIER"), ("LOBM", "LOBM", "LOBM"), ("NAPS LOBM", "NLOBM", "NAPS LOBM"), ("ELECTRICIAN", "ELEC", "ELECTRICIAN"),
         ("TINNY/WINNY - LOBM", "TW", "TINNY/WINNY - LOBM"), ("DC EXECUTIVE", "DCE", "DC EXECUTIVE"), ("HK", "HK", "HK"), ("SG", "SG", "SG"), ("CSD", "CSD", "CSD")]
CORE = [("SM", "SM", "SM"), ("ASM", "ASM", "ASM"), ("LP", "LP", "LP"), ("INTERNAL", "INTL", "INTERNAL"), ("SG", "SG", "SG")]
SMASM = CORE[:2]


def _h(name, fmt="text", groups=(), cw=None, al=None, **kw):
    return _c(name, fmt, groups, cw=cw, al=al, **dict(H, **kw))   # no "gbg": the page writes black text on it


def _n(x):
    return "NULLIF(%s, 0)" % x     # 0 shows blank, as the Excel


def _desg(roles):
    return "(%s)" % ", ".join("'%s'" % d for d, _k, _l in roles)


def _state(col):
    return "COALESCE(NULLIF(REPLACE(UPPER(TRIM(%s)), 'CHHATISHGARH', 'CHHATTISGARH'), ''), '(BLANK)')" % col


def _base(roles, upc=False):
    """CTEs ending in g: one row per store with B_<k> / A_<k> of each designation. upc = every upcoming store, else active ones
    and the upcoming ones that have a seat or an employee of these designations."""
    piv = lambda t: ", ".join("SUM(IFF(R = '%s', N, 0)) AS %s_%s" % (d, t, k) for d, k, _l in roles)
    allk = " + ".join("COALESCE(bp.B_%s, 0) + COALESCE(ap.A_%s, 0)" % (k, k) for _d, k, _l in roles)
    return f"""
st AS (
  SELECT UPPER(TRIM(x.ST_CD)) AS ST_CD, x.ST_NAME, {_state("x.STATE")} AS STATE, d.AREA AS STORE_AREA, x.LOC_TYPE, x.RETAIL_HR_NM, x.TERRITORY, x.TERRITORY_NM,
         x.ZONE, x.ZM_NM, x.NEW_ST_OP_MONTH, COALESCE(x.NEW_ST_OP_DATE, h.OPD) AS OPD, x.ROW_SEQ, x.ST_STATUS_OLD_NEW AS TYP,
         DECODE(x.ST_STATUS, 'Active', 'ACTIVE', 'Upcoming', 'UPC', UPPER(x.ST_STATUS)) AS STS
  FROM V2RETAIL.PULSE.HR_RETAIL_EXP x
  LEFT JOIN (SELECT UPPER(TRIM(ST_CD)) AS SC, MAX(ST_OP_DT) AS OPD FROM V2RETAIL.GOLD.HR_HIER_STORE GROUP BY 1) h ON h.SC = UPPER(TRIM(x.ST_CD))
  LEFT JOIN (SELECT UPPER(TRIM(STORE_CODE)) AS SC, MAX(NULLIF(FLOOR_AREA_SQFT, 0)) AS AREA FROM V2RETAIL.GOLD.DIM_STORE_V2 GROUP BY 1) d ON d.SC = UPPER(TRIM(x.ST_CD))
  WHERE x.ST_STATUS {"= 'Upcoming'" if upc else "IN ('Active', 'Upcoming')"}
  QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(x.ST_CD)) ORDER BY x.ROW_SEQ) = 1),
b AS (
  SELECT UPPER(TRIM(LOC_CODE)) AS ST_CD, UPPER(TRIM(DESIGNATION)) AS R, COUNT(*) AS N FROM V2RETAIL.BRONZE.HRMS_BGTSEATS_MASTER
  WHERE ACTIVE AND UPPER(TRIM(DESIGNATION)) IN {_desg(roles)} GROUP BY 1, 2),
e AS (
  SELECT UPPER(TRIM(E_CODE)) AS E_CODE, REGEXP_REPLACE(UPPER(TRIM(NAME)), '\\\\s+', ' ') AS NM, UPPER(TRIM(LOC_CD)) AS ST_CD,
         UPPER(TRIM(DESIGNATION)) AS R, JOINING_DATE AS JD
  FROM V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER WHERE STATUS = 'ACTIVE' AND UPPER(TRIM(DESIGNATION)) IN {_desg(roles)}),
bp AS (SELECT ST_CD, {piv("B")} FROM b GROUP BY ST_CD),
ap AS (SELECT ST_CD, {piv("A")} FROM (SELECT ST_CD, R, COUNT(*) AS N FROM e GROUP BY 1, 2) GROUP BY ST_CD),
g AS (
  SELECT st.*, {", ".join("COALESCE(bp.B_%s, 0) AS B_%s, COALESCE(ap.A_%s, 0) AS A_%s" % (k, k, k, k) for _d, k, _l in roles)}
  FROM st LEFT JOIN bp ON bp.ST_CD = st.ST_CD LEFT JOIN ap ON ap.ST_CD = st.ST_CD
  {"" if upc else "WHERE st.STS = 'ACTIVE' OR %s > 0" % allk})"""


# the last punch of each employee and the store of its machine (V_HR_PUNCH_LOCATION_GAP), per store x designation
_PUNCH = """
p AS (SELECT UPPER(TRIM(EMP_ID)) AS E_CODE, LAST_PUNCH_DATE AS PD, LAST_PUNCH_LOCATION_CODE AS PL FROM V2RETAIL.PULSE.V_HR_PUNCH_LOCATION_GAP
      QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(EMP_ID)) ORDER BY LAST_PUNCH_DATE DESC NULLS LAST) = 1),
ep AS (SELECT e.*, p.PD, p.PL FROM e LEFT JOIN p ON p.E_CODE = e.E_CODE),
pp AS (
  SELECT ST_CD, R,
         LISTAGG(E_CODE, '; ') WITHIN GROUP (ORDER BY E_CODE) AS EC, LISTAGG(NM, '; ') WITHIN GROUP (ORDER BY E_CODE) AS NMS,
         LISTAGG(COALESCE(TO_VARCHAR(JD, 'DD-Mon-YYYY'), '-'), '; ') WITHIN GROUP (ORDER BY E_CODE) AS JDS,
         LISTAGG(COALESCE(TO_VARCHAR(PD, 'DD-Mon-YYYY'), 'NO PUNCH'), '; ') WITHIN GROUP (ORDER BY E_CODE) AS PDS,
         LISTAGG(COALESCE(PL, '-'), '; ') WITHIN GROUP (ORDER BY E_CODE) AS PLS,
         COUNT_IF(EQUAL_NULL(PL, ST_CD)) AS OKN, COUNT(*) AS CN,
         LISTAGG(CASE WHEN PD IS NULL THEN NM || ' (' || E_CODE || ') no punch' WHEN PL IS NULL THEN NM || ' (' || E_CODE || ') punch store not known'
                      WHEN PL <> ST_CD THEN NM || ' (' || E_CODE || ') punched at ' || PL END, '; ') WITHIN GROUP (ORDER BY E_CODE) AS RMK
  FROM ep GROUP BY ST_CD, R)"""


def _pj(roles):
    return " ".join("LEFT JOIN pp P_%s ON P_%s.ST_CD = g.ST_CD AND P_%s.R = '%s'" % (k, k, k, d) for d, k, _l in roles)


def _sum(roles, t):
    return "(%s)" % " + ".join("%s_%s" % (t, k) for _d, k, _l in roles)


def _part(roles, a, b):
    return "(%s)" % " + ".join("GREATEST(%s_%s - %s_%s, 0)" % (a, k, b, k) for _d, k, _l in roles)


def _gap(roles):
    return ("COALESCE(NULLIF(ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(%s), ', '), ''), 'OK')" % ", ".join(
        "IFF(g.A_{k} < g.B_{k}, '{d} SHORT ' || (g.B_{k} - g.A_{k}), NULL), IFF(g.A_{k} > g.B_{k}, '{d} EXCESS ' || (g.A_{k} - g.B_{k}), NULL)"
        .format(k=k, d=lab) for _d, k, lab in roles))


_OPD = "TO_VARCHAR(g.OPD, 'DD-Mon-YYYY')"
_STORE = [("ST-CD", "g.ST_CD", 70, "c"), ("ST-NAME", "g.ST_NAME", 170, None), ("STATE", "g.STATE", 120, None), ("STORE AREA", "ROUND(g.STORE_AREA)", 70, "r"),
          ("LOC TYPE", "g.LOC_TYPE", 70, "c"), ("RETAIL_HR_NM", "g.RETAIL_HR_NM", 110, None), ("TERRIOTORY", "g.TERRITORY", 80, "c"),
          ("TERRITORY NM", "g.TERRITORY_NM", 110, None), ("ZONE", "g.ZONE", 55, "c"), ("ZM NM", "g.ZM_NM", 150, None)]
_STORE_OP = _STORE + [("NEW ST.OP.MONTH", "g.NEW_ST_OP_MONTH", 80, "c"), ("NEW ST.OP.DATE", _OPD, 95, "c"), ("ST-STATUS OLD/NEW", "g.STS", 80, "c")]


def _store_cols(store, first="S.N."):
    return [_h(first, cw=50, al="c")] + [_h(n, "num" if n == "STORE AREA" else "text", cw=w, al=a) for n, _x, w, a in store]


def _detail(ctes, frm, exprs, order, alias, where=""):
    rows = "WITH %s SELECT %s, %s FROM %s %s" % (ctes, ", ".join("%s AS X%d" % (x, i) for i, x in enumerate(exprs)),
                                                 ", ".join("%s AS O%d" % (o, i) for i, o in enumerate(order)), frm, where)
    return _wrap(rows, ", ".join("O%d" % i for i in range(len(order))), ["X%d" % i for i in range(len(exprs))], None, alias)


_ORD = ["g.ROW_SEQ", "g.ST_CD"]


def _state_rows(ctes, frm, aggs, alias):
    """STATE + one summed value per agg, a TOTAL row; (BLANK) last."""
    rows = "WITH %s SELECT STATE, %s FROM %s GROUP BY STATE" % (ctes, ", ".join("%s AS V%d" % (a, i) for i, a in enumerate(aggs)), frm)
    vals = ["V%d" % i for i in range(len(aggs))]
    return _wrap(rows, "STATE = '(BLANK)', STATE", ["STATE"] + [_n(v) for v in vals], [None] + ["SUM(%s)" % v for v in vals], alias)


def _state_cols(cols):
    """cols: (band, name, card label or None)"""
    out = [_h("S.NO.", cw=50, al="c"), _h("STATE", cw=170)]   # "S.NO.": oneliner.js skips it as a filter / chart label
    for band, name, tile in cols:
        kw = {"tile": tile} if tile else {}
        if name in ("SHORT", "PUNCH NOT AT STORE", "SEATS NOT CREATED", "NOT PRESENT"):
            kw["rules"] = [["gt", 0, "bad"]]
        elif name == "EXCESS":
            kw["rules"] = [["gt", 0, "warn"]]
        out.append(_h(name, "num", [band] if band else [], cw=70 if band else 90, al="c", **kw))
    return _number(out)


def _bae(roles, tiles):
    """TOTAL + each designation: BGT / ACT / SHORT / EXCESS columns and their sums. tiles = the (band, name) shown as cards."""
    cols, aggs = [], []
    blocks = [("TOTAL", _sum(roles, "B"), _sum(roles, "A"), _part(roles, "B", "A"), _part(roles, "A", "B"))]
    blocks += [(lab, "B_%s" % k, "A_%s" % k, "GREATEST(B_%s - A_%s, 0)" % (k, k), "GREATEST(A_%s - B_%s, 0)" % (k, k)) for _d, k, lab in roles]
    for band, *xs in blocks:
        for name, x in zip(("BGT", "ACT", "SHORT", "EXCESS"), xs):
            cols.append((band, name, band + DOT + name if (band, name) in tiles else None))
            aggs.append("SUM(%s)" % x)
    return cols, aggs


# the one-liner shows 8 cards at most
_TTL4 = {("TOTAL", n) for n in ("BGT", "ACT", "SHORT", "EXCESS")}


# ---------------------------------------------------------------- 1. LOCAL MANPOWER ALIGNMENT
_LM_SUM = _bae(LOCAL, _TTL4 | {(x, "SHORT") for x in ("LOBM", "CASHIER", "ELECTRICIAN", "SG")})


def _lm_cols():
    cols = _store_cols(_STORE_OP) + [_h("TTL BGT", "num", cw=60, al="c"), _h("TTL ACT", "num", cw=60, al="c")]
    for _d, _k, lab in LOCAL:
        cols += [_h("BGT", "num", [lab], cw=48, al="c"), _h("ACT", "num", [lab], cw=48, al="c"), _h("SH/EX", "num", [lab], cw=55, al="c", rules=SHEX)]
    return _number(cols + [_h("GAP", cw=330), _h("ATR", cw=90), _h("REMARKS", cw=110)])


def _lm_sql():
    ex = [x for _n1, x, _w, _a in _STORE_OP] + [_n(_sum(LOCAL, "B")), _n(_sum(LOCAL, "A"))]
    for _d, k, _l in LOCAL:
        ex += [_n("B_%s" % k), _n("A_%s" % k), _n("A_%s - B_%s" % (k, k))]
    return _detail(_base(LOCAL), "g", ex + [_gap(LOCAL), "NULL::VARCHAR", "NULL::VARCHAR"], _ORD, "lm")


def _lm_sum_sql():
    return _state_rows(_base(LOCAL), "g", ["COUNT(*)"] + _LM_SUM[1], "ls")


# ---------------------------------------------------------------- 2. TEAM ALIGNMENT FOR LOCAL HIRING (upcoming stores)
_PRES = """,
pr AS (SELECT e.ST_CD, COUNT(*) AS PRS FROM e JOIN V2RETAIL.PULSE.HR_ATTENDANCE_DAILY h ON UPPER(TRIM(h.E_CODE)) = e.E_CODE
       WHERE h.ATTENDANCE_DATE = (SELECT MAX(ATTENDANCE_DATE) FROM V2RETAIL.PULSE.HR_ATTENDANCE_DAILY) AND h.VALID_PUNCHES > 0 GROUP BY e.ST_CD),
g2 AS (SELECT g.*, COALESCE(pr.PRS, 0) AS PRS, %s AS TB, %s AS TA, %s AS TS, %s AS TE FROM g LEFT JOIN pr ON pr.ST_CD = g.ST_CD)""" % (
    _sum(LOCAL, "B"), _sum(LOCAL, "A"), _part(LOCAL, "B", "A"), _part(LOCAL, "A", "B"))


def _lh_cols():
    st = _store_cols(_STORE, "SL.NO") + [_h("UPC", "text", ["ST TYPE"], cw=60, al="c"), _h("OPENING DATE", cw=95, al="c")]
    hs = [_h(n, "num", ["HIRING STATUS"], cw=65, al="c", **({"rules": SHEX} if n == "DIFF" else {})) for n in ("BGT", "ACT", "DIFF", "PRESENT")]
    rec = [_h(n, "text", ["RECRUITER DETAILS"], cw=w) for n, w in
           (("RECRUITER NAME", 110), ("DESIGNATION", 95), ("E CODE", 70), ("RECRUITER CONTACT NO", 110), ("REMARKS", 160))]
    return _number(st + hs + rec)


def _lh_sql():
    ex = [x for _n1, x, _w, _a in _STORE] + ["g.STS", _OPD, _n("g.TB"), _n("g.TA"), _n("g.TA - g.TB"), _n("g.PRS")] + ["NULL::VARCHAR"] * 4
    ex.append("IFF(g.TB = 0, 'SEATS NOT CREATED', NULL)")
    return _detail(_base(LOCAL, True) + _PRES, "g2 g", ex, ["IFF(g.TB + g.TA = 0, 1, 0)"] + _ORD, "lh")


_LH_SUM = [(None, "UPC STORES", "UPC STORES"), (None, "SEATS NOT CREATED", "SEATS NOT CREATED"), ("HIRING STATUS", "BGT", "BGT"), ("HIRING STATUS", "ACT", "ACT"),
           ("HIRING STATUS", "SHORT", "SHORT"), ("HIRING STATUS", "EXCESS", "EXCESS"), ("HIRING STATUS", "PRESENT", "PRESENT"),
           ("HIRING STATUS", "NOT PRESENT", "NOT PRESENT")]


def _lh_sum_sql():
    return _state_rows(_base(LOCAL, True) + _PRES, "g2", ["COUNT(*)", "COUNT_IF(TB = 0)", "SUM(TB)", "SUM(TA)", "SUM(TS)", "SUM(TE)", "SUM(PRS)", "SUM(TA - PRS)"], "hs")


# ---------------------------------------------------------------- 3. CORE TEAM ALIGNMENT
_CT_BAE = _bae(CORE, {("TOTAL", "BGT"), ("TOTAL", "SHORT")} | {(lab, "SHORT") for _d, _k, lab in CORE})
_TF = [["eq", "TRUE", "good"], ["eq", "FALSE", "bad"]]


def _ct_cols():
    cols = _store_cols(_STORE_OP) + [_h("BGT", "num", ["CORE TEAM"], cw=55, al="c"), _h("ACT", "num", ["CORE TEAM"], cw=55, al="c"),
                                     _h("SH/EX", "num", ["CORE TEAM"], cw=60, al="c", rules=SHEX), _h("SHORT DESIGN", cw=170)]
    for d, _k, lab in CORE:
        cols += [_h("BGT", "num", [lab], cw=48, al="c"), _h("ACT", "num", [lab], cw=48, al="c")]
        if d == "SM":     # the Excel's blocks: SHORT only under SM, no PUNCH LOC under INTERNAL and SG
            cols.append(_h("SHORT", "num", [lab], cw=55, al="c", rules=SHEX))
        cols.append(_h("PUNCH DT", "text", [lab], cw=95))
        if d in ("SM", "ASM", "LP"):
            cols.append(_h("PUNCH LOC", "text", [lab], cw=80))
        cols += [_h("TRUE/FALSE", "text", [lab], cw=75, al="c", rules=_TF), _h("REMARKS", "text", [lab], cw=230)]
    return _number(cols)


def _ct_sql():
    shorts = ("ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(%s), ', ')" % ", ".join(
        "IFF(g.B_{k} > g.A_{k}, '{d}' || IFF(g.B_{k} - g.A_{k} > 1, ' ' || (g.B_{k} - g.A_{k}), ''), NULL)".format(k=k, d=lab) for _d, k, lab in CORE))
    ex = [x for _n1, x, _w, _a in _STORE_OP] + [_n(_sum(CORE, "B")), _n(_sum(CORE, "A")), _n("%s - %s" % (_sum(CORE, "A"), _sum(CORE, "B"))), "NULLIF(%s, '')" % shorts]
    for d, k, _l in CORE:
        ex += [_n("g.B_%s" % k), _n("g.A_%s" % k)]
        if d == "SM":
            ex.append(_n("g.A_%s - g.B_%s" % (k, k)))
        ex.append("P_%s.PDS" % k)
        if d in ("SM", "ASM", "LP"):
            ex.append("P_%s.PLS" % k)
        ex += ["CASE WHEN P_%s.CN IS NULL THEN NULL WHEN P_%s.OKN = P_%s.CN THEN 'TRUE' ELSE 'FALSE' END" % (k, k, k), "NULLIF(P_%s.RMK, '')" % k]
    return _detail(_base(CORE) + "," + _PUNCH, "g " + _pj(CORE), ex, _ORD, "ct")


def _ct_sum_sql():
    nb = "SUM(%s)" % " + ".join("COALESCE(P_%s.CN - P_%s.OKN, 0)" % (k, k) for _d, k, _l in CORE)
    return _state_rows(_base(CORE) + "," + _PUNCH, "g " + _pj(CORE), ["COUNT(*)"] + _CT_BAE[1] + [nb], "cs")


# ---------------------------------------------------------------- 4. BGT VS ACT ONBOARDING (SM / ASM)
_TBJ = """,
rc AS (
  SELECT ID, """ + _state("STATE") + """ AS STATE, UPPER(TRIM(LOCATION)) AS LOC, COALESCE(NULLIF(UPPER(TRIM(SELECTED_FOR)), ''), UPPER(TRIM(APPLIED_FOR))) AS R
  FROM V2RETAIL.RETAIL_HUB.RC_CANDIDATES WHERE LOWER(STATUS) = 'active' AND CURRENT_STAGE IN ('prejoin', 'joining')),
rs AS (SELECT STATE, COUNT_IF(R = 'SM') AS J_SM, COUNT_IF(R = 'ASM') AS J_ASM FROM rc GROUP BY STATE),
rt AS (SELECT ST_CD, COUNT_IF(R = 'SM') AS J_SM, COUNT_IF(R = 'ASM') AS J_ASM
       FROM (SELECT rc.R, g.ST_CD FROM rc JOIN g ON UPPER(TRIM(g.ST_NAME)) = rc.LOC AND g.STATE = rc.STATE
             QUALIFY ROW_NUMBER() OVER (PARTITION BY rc.ID ORDER BY g.ROW_SEQ) = 1) GROUP BY ST_CD)"""


def _ob_cols():
    cols = [_h("SL.NO", cw=50, al="c"), _h("STATE", cw=120), _h("TERIORTY", cw=75, al="c"), _h("ZONE", cw=55, al="c"), _h("STNM", cw=170), _h("STCD", cw=65, al="c"),
            _h("ST-TYPE", cw=65, al="c"), _h("ST-OP DATE", cw=95, al="c")]
    for _d, _k, lab in SMASM:
        cols += [_h(n, "num", [lab], cw=58, al="c", **({"rules": SHEX} if n == "DIFF" else {"rules": [["gt", 0, "bad" if n == "SHORT" else "warn"]]}
                    if n in ("SHORT", "EXCESS") else {})) for n in ("BGT", "ACT", "DIFF", "SHORT", "EXCESS")]
        cols += [_h("E.CODE", "text", [lab + " DETAILS"], cw=75), _h("NAME", "text", [lab + " DETAILS"], cw=170), _h("DOJ", "text", [lab + " DETAILS"], cw=95),
                 _h("LAST WORKING", "text", [lab + " DETAILS"], cw=95), _h("WORKING LOC", "text", [lab + " DETAILS"], cw=85),
                 _h("TBJ", "num", [lab + " DETAILS"], cw=50, al="c")]
    return _number(cols)


def _ob_sql():
    ex = ["g.STATE", "g.TERRITORY", "g.ZONE", "g.ST_NAME", "g.ST_CD", "g.TYP", _OPD]
    for _d, k, _l in SMASM:
        ex += [_n("g.B_%s" % k), _n("g.A_%s" % k), _n("g.A_%s - g.B_%s" % (k, k)), _n("GREATEST(g.B_%s - g.A_%s, 0)" % (k, k)),
               _n("GREATEST(g.A_%s - g.B_%s, 0)" % (k, k))]
        ex += ["P_%s.%s" % (k, c) for c in ("EC", "NMS", "JDS", "PDS", "PLS")] + [_n("rt.J_%s" % k)]
    return _detail(_base(SMASM) + "," + _PUNCH + _TBJ, "g " + _pj(SMASM) + " LEFT JOIN rt ON rt.ST_CD = g.ST_CD", ex, _ORD, "ob")


_OB_BAE = _bae(SMASM, {(d, n) for d in ("SM", "ASM") for n in ("BGT", "ACT", "SHORT")})


def _ob_sum_sql():
    n = len(_OB_BAE[1])
    ctes = _base(SMASM) + _TBJ + (",\nsg AS (SELECT STATE, COUNT(*) AS S0, %s FROM g GROUP BY STATE)"
                                  % ", ".join("%s AS S%d" % (a, i + 1) for i, a in enumerate(_OB_BAE[1])))
    # FULL JOIN: a state with candidates but no store of ours still counts
    frm = ("(SELECT COALESCE(sg.STATE, rs.STATE) AS STATE, %s, rs.J_SM, rs.J_ASM FROM sg FULL JOIN rs ON rs.STATE = sg.STATE) z"
           % ", ".join("S%d" % i for i in range(n + 1)))
    return _state_rows(ctes, frm, ["COALESCE(SUM(%s), 0)" % c for c in ["S%d" % i for i in range(n + 1)] + ["J_SM", "J_ASM"]], "os")


_ST = [(None, "STORES", None)]
_SRC = "HRMS seat master + employee master + punches (Snowflake), live"
# slug: (pack code, title, page line, Excel sheet name, one-liner columns, one-liner SQL, detail columns, detail SQL)
REPORTS = {
    "local-manpower": ("hrlmp", "LOCAL MANPOWER ALIGNMENT GAP REPORT", "store-wise local staff: budget seats vs active employees, short / excess by designation",
                       "DETAILS", _ST + _LM_SUM[0], _lm_sum_sql, _lm_cols(), _lm_sql),
    "local-hiring": ("hrlhr", "TEAM ALIGNMENT FOR LOCAL HIRING GAP REPORT", "upcoming stores: local staff budget vs hired vs present on the last attendance day",
                     "LOCAL HIRING", _LH_SUM, _lh_sum_sql, _lh_cols(), _lh_sql),
    "core-team": ("hrcta", "CORE TEAM ALIGNMENT GAP REPORT", "SM / ASM / LP / INTERNAL / SG: budget vs active, last punch and whether it was at the own store",
                  "REPORT", _ST + _CT_BAE[0] + [(None, "PUNCH NOT AT STORE", "PUNCH NOT AT STORE")], _ct_sum_sql, _ct_cols(), _ct_sql),
    "onboarding": ("hronb", "BGT VS ACT ONBOARDING GAP REPORT", "SM / ASM: budget vs active, short / excess, who is working where, and to be joined (TBJ)",
                   "DETAILS", _ST + _OB_BAE[0] + [("TO BE JOINED", "SM", "SM" + DOT + "TO BE JOINED"), ("TO BE JOINED", "ASM", "ASM" + DOT + "TO BE JOINED")],
                   _ob_sum_sql, _ob_cols(), _ob_sql),
}


class AlignPack(BfPack):
    """BfPack (live queries, report date = today, loaded at = the HRMS employee master's last update) with the two sheets' own SQL."""
    sqls = {}

    def _meta(self, uid, d=None):
        block, built = super()._meta(uid, d)
        return dict(block, title="%s \u2014 %s" % (self.tag, block.get("td") or "")), built

    def _src(self, s, d):
        return self.sqls[s["key"]]()


def _pack(slug):
    code, title, _line, sheet, scols, ssql, dcols, dsql = REPORTS[slug]
    spec = {"source": _SRC, "loaded_at": "", "sheets": [
        {"key": "SUMMARY", "sheet": "STATE SUMMARY", "kind": "one", "matrix": "gap", "mkind": "one", "link_title": title + " - ONE LINER",
         "link_q": "detail=DETAIL&view=oneliner", "title": title + " - state summary", "table": "", "depth": 2, "store_col": None, "rows": 100,
         "export": True, "columns": _state_cols(scols)},
        {"key": "DETAIL", "sheet": sheet, "kind": "detail", "matrix": "gap", "mkind": "detail", "link_title": title, "title": title + " - store wise",
         "table": "", "depth": 2, "store_col": None, "rows": 3000, "export": True, "columns": dcols}]}
    p = AlignPack(code, "/api/v1/hr-align/" + slug, "/hr-align/" + slug, spec, {"": FOLDER}, [], title, exclusive=True,
                  tree="custom:retailsupport", new_folders=True, owner="HR")
    p.sqls = {"SUMMARY": ssql, "DETAIL": dsql}
    return p


router, PACKS = APIRouter(), {}
for _slug in REPORTS:
    try:
        PACKS[_slug] = _pack(_slug)
        router.include_router(PACKS[_slug].router)
    except Exception:  # noqa: BLE001 - never stops the app
        logging.getLogger("pulse").exception("%s not loaded", _slug)
        PACKS.pop(_slug, None)


def page_html(html, slug):
    return html.replace("{{TITLE}}", REPORTS[slug][1].replace("&", "&amp;")).replace("{{SLUG}}", slug).replace("{{LINE}}", REPORTS[slug][2])


def seed(cur):
    for p in PACKS.values():
        p.seed(cur)
