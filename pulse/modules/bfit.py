"""BENCH SM & ASM FITMENT GAP REPORT (23-Dec-2026, V64150: the Excel \\\\retail\\02-RETAIL-SUPPORT\\01-PAN INDIA SUPPORT\\MOHIT SINGHAL\\
13-PROJECT-TRACKER\\BENCH SM & ASM FITMENT REPORT\\Bench_SM_ASM_Gap_Report.xlsx, "only two sheets, BENCH SM & ASM FITMENT REPORT and
STATE SUMMARY, two tabs; the detailed gap and one-liner inside Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT; all data
in Snowflake from the emp master and the bgt seat master"): one page /bench-sm-asm-fitment, a tab per sheet, the Excel's columns.

  STATE SUMMARY                  state x BENCH SM / BENCH ASM / SM / ASM: BGT, ACT, SHORT, EXCESS + the fitments made in the state
                                 (FIT: NORMAL SM/ASM, FIT: BENCH SEAT, BENCH SUGGEST (NO SEAT)), a TOTAL row. All the report's stores.
  BENCH SM & ASM FITMENT REPORT  the gap stores (STATUS SHORT / EXCESS / SHORT & EXCESS - the Excel's GAP REPORT sheet), the
                                 Excel's columns: store details, the 4 BGT / ACT / SH-EX blocks, HR REMARKS GAP, STATUS, FITMENT.

DATA (live from Snowflake, read once per sheet and cached, sopchk.CACHE_SECONDS; nothing built or scheduled):
  BGT     V2RETAIL.BRONZE.HRMS_BGTSEATS_MASTER, ACTIVE seats of the store (LOC_CODE) by DESIGNATION SM / ASM / BENCH-SM /
          BENCH-ASM - the Excel's BGTSeatMaster COUNTIFS (seats only: no EXCESS rows in the HRMS seat table)
  ACT     V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER (V2 Parivar HRMS), STATUS ACTIVE employees of the store (LOC_CD) by DESIGNATION - the
          Excel's EmployeeDetails COUNTIFS on LocBas
  stores  V2RETAIL.PULSE.HR_RETAIL_EXP (the HR RETAIL one-liner): ST-CD .. ST-STATUS, the Excel's row order (ROW_SEQ). Active and
          upcoming stores, closed ones only while they still have an SM / ASM / bench seat or employee (STATUS CLOSED, no fitment).
  SH/EX   ACT - BGT ("-" = 0). HR REMARKS GAP = "<desg> SHORT n / EXCESS n" in the Excel's order BENCH-SM, BENCH-ASM, SM, ASM.
  FITMENT (SAME STATE), worked out each read in the Excel's words, within the state:
          1. an excess SM / ASM (the latest joiners of the store) fills an SM / ASM vacancy        "Move X (E) to ST NM as ASM" /
                                                                                                    "ASM: fit X (E) from ST NM"
          2. the excess left fills a BENCH-SM / BENCH-ASM vacancy                                  "... as BENCH ASM" / "BENCH ASM: fit ..."
          3. still left: "X (E): suggest for BENCH ASM profile (no vacant ASM / BENCH ASM seat left in <STATE>)"
          a vacancy no one fills: "ASM vacant: no excess ASM left in <STATE>" / "BENCH ASM vacant: no excess ASM left in <STATE>"
          Stores and people are taken in store-code order. The Excel's typed RCA / ATR / REMARK columns have no source - left out.
Library: Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT, Gap side: BENCH SM & ASM FITMENT GAP REPORT - ONE LINER (the
Retail Support one-liner dashboard, ?view=oneliner) and BENCH SM & ASM FITMENT GAP REPORT (Detailed, both tabs).
Access: HR, EXEC and PLATFORM only (employee names), as the other Retail HR gap reports (app.py, hr_only)."""
import time

from fastapi import APIRouter

from . import sopchk
from .itrk import _c, _number, _wrap

PAGE = "/bench-sm-asm-fitment"
API = "/api/v1/bench-sm-asm-fitment"
NAVY, WHITE, PINK, CREAM = "#1F4E78", "#FFFFFF", "#FCE4E4", "#FFF2CC"
H = dict(bg=NAVY, fg=WHITE)            # every heading navy, white text (the Excel)
ROLES = [("BENCH-SM", "BSM", "BENCH SM"), ("BENCH-ASM", "BASM", "BENCH ASM"), ("SM", "SM", "SM"), ("ASM", "ASM", "ASM")]
SHEX_RULES = [["lt", 0, "bad"], ["gt", 0, "warn"]]
STATUS_RULES = [["eq", "OK", "good"], ["eq", "SHORT", "bad"], ["eq", "EXCESS", "warn"], ["eq", "SHORT & EXCESS", "bad"]]


def _h(name, fmt="text", groups=(), cw=None, al=None, **kw):
    return _c(name, fmt, groups, [NAVY] * len(groups), cw=cw, al=al, **dict(H, **kw))


def _base_sql():
    """The stores with their 4 BGT / ACT counts, the fitment lines and counts: CTEs ending in g (store) and fit (store lines).
    xp = the excess SM / ASM (the store's latest joiners); fit = each store's FITMENT lines, O = the Excel's order SM, BENCH SM,
    ASM, BENCH ASM, KIND N (normal move) / B (bench seat) / S (bench suggest) on the line of the store the person leaves."""
    desg = "('SM', 'ASM', 'BENCH-SM', 'BENCH-ASM')"
    piv = lambda t: ", ".join("SUM(IFF(R = '%s', N, 0)) AS %s_%s" % (d, t, k) for d, k, _l in ROLES)
    unp = " UNION ALL ".join("SELECT ST_CD, ST_NAME, STATE, STS, '%s' AS R, B_%s AS BGT, A_%s AS ACT FROM g" % (d, k, k) for d, k, _l in ROLES)
    return f"""
st AS (
  SELECT UPPER(TRIM(ST_CD)) AS ST_CD, ST_NAME, REPLACE(UPPER(TRIM(STATE)), 'CHHATISHGARH', 'CHHATTISGARH') AS STATE, STORE_AREA, LOC_TYPE, RETAIL_HR_NM, TERRITORY, TERRITORY_NM,
         ZONE, ZM_NM, CLUSTER, CM_NAME, NEW_ST_OP_MONTH, NEW_ST_OP_DATE, ROW_SEQ,
         DECODE(ST_STATUS, 'Active', 'ACTIVE', 'Upcoming', 'UPC', 'Closed', 'CLOSED', UPPER(ST_STATUS)) AS STS
  FROM V2RETAIL.PULSE.HR_RETAIL_EXP
  QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(ST_CD)) ORDER BY ROW_SEQ) = 1),
b AS (
  SELECT UPPER(TRIM(LOC_CODE)) AS ST_CD, UPPER(TRIM(DESIGNATION)) AS R, COUNT(*) AS N FROM V2RETAIL.BRONZE.HRMS_BGTSEATS_MASTER
  WHERE ACTIVE AND UPPER(TRIM(DESIGNATION)) IN {desg} GROUP BY 1, 2),
e AS (
  SELECT E_CODE, REGEXP_REPLACE(UPPER(TRIM(NAME)), '\\\\s+', ' ') AS NM, UPPER(TRIM(LOC_CD)) AS ST_CD, UPPER(TRIM(DESIGNATION)) AS R,
         JOINING_DATE AS JD
  FROM V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER WHERE STATUS = 'ACTIVE' AND UPPER(TRIM(DESIGNATION)) IN {desg}),
bp AS (SELECT ST_CD, {piv("B")} FROM b GROUP BY ST_CD),
ap AS (SELECT ST_CD, {piv("A")} FROM (SELECT ST_CD, R, COUNT(*) AS N FROM e GROUP BY 1, 2) GROUP BY ST_CD),
g0 AS (
  SELECT st.*, {", ".join("COALESCE(bp.B_%s, 0) AS B_%s, COALESCE(ap.A_%s, 0) AS A_%s" % (k, k, k, k) for _d, k, _l in ROLES)}
  FROM st LEFT JOIN bp ON bp.ST_CD = st.ST_CD LEFT JOIN ap ON ap.ST_CD = st.ST_CD),
g AS (SELECT * FROM g0 WHERE STS <> 'CLOSED' OR {" + ".join("B_%s + A_%s" % (k, k) for _d, k, _l in ROLES)} > 0),
d AS (SELECT u.*, ACT - BGT AS DF FROM ({unp}) u),
gen AS (SELECT SEQ4() + 1 AS I FROM TABLE(GENERATOR(ROWCOUNT => 60))),
xp AS (
  SELECT e.E_CODE, e.NM, e.R, d.ST_CD, d.ST_NAME, d.STATE,
         ROW_NUMBER() OVER (PARTITION BY e.ST_CD, e.R ORDER BY e.JD DESC NULLS FIRST, e.E_CODE) AS RN, d.DF
  FROM e JOIN d ON d.ST_CD = e.ST_CD AND d.R = e.R
  WHERE d.DF > 0 AND d.STS <> 'CLOSED' AND d.R IN ('SM', 'ASM')
  QUALIFY RN <= d.DF),
xk AS (SELECT xp.*, ROW_NUMBER() OVER (PARTITION BY STATE, R ORDER BY ST_CD, RN) AS K FROM xp),
sl AS (SELECT d.ST_CD, d.ST_NAME, d.STATE, d.R, gen.I FROM d JOIN gen ON gen.I <= -d.DF WHERE d.DF < 0 AND d.STS <> 'CLOSED'),
ns AS (SELECT sl.*, ROW_NUMBER() OVER (PARTITION BY STATE, R ORDER BY ST_CD, I) AS K FROM sl WHERE R IN ('SM', 'ASM')),
bs AS (SELECT sl.*, REPLACE(R, 'BENCH-', '') AS BR, ROW_NUMBER() OVER (PARTITION BY STATE, R ORDER BY ST_CD, I) AS K
       FROM sl WHERE STARTSWITH(R, 'BENCH-')),
xc AS (SELECT STATE, R, COUNT(*) AS C FROM xk GROUP BY 1, 2),
nc AS (SELECT STATE, R, COUNT(*) AS C FROM ns GROUP BY 1, 2),
nm AS (SELECT x.*, n.ST_CD AS DST, n.ST_NAME AS DNM FROM xk x JOIN ns n ON n.STATE = x.STATE AND n.R = x.R AND n.K = x.K),
xl AS (SELECT x.*, ROW_NUMBER() OVER (PARTITION BY x.STATE, x.R ORDER BY x.K) AS K2
       FROM xk x LEFT JOIN nc ON nc.STATE = x.STATE AND nc.R = x.R WHERE x.K > COALESCE(nc.C, 0)),
lc AS (SELECT STATE, R, COUNT(*) AS C FROM xl GROUP BY 1, 2),
bm AS (SELECT x.*, b.ST_CD AS DST, b.ST_NAME AS DNM FROM xl x JOIN bs b ON b.STATE = x.STATE AND b.BR = x.R AND b.K = x.K2),
sg AS (SELECT x.* FROM xl x WHERE NOT EXISTS (SELECT 1 FROM bs b WHERE b.STATE = x.STATE AND b.BR = x.R AND b.K = x.K2)),
fit AS (
  SELECT ST_CD AS FST, DECODE(R, 'SM', 1, 3) AS O, 'Move ' || NM || ' (' || E_CODE || ') to ' || DST || ' ' || DNM || ' as ' || R AS T, 'N' AS KIND, STATE FROM nm
  UNION ALL SELECT DST, DECODE(R, 'SM', 1, 3), R || ': fit ' || NM || ' (' || E_CODE || ') from ' || ST_CD || ' ' || ST_NAME, NULL, STATE FROM nm
  UNION ALL SELECT ST_CD, DECODE(R, 'SM', 2, 4), 'Move ' || NM || ' (' || E_CODE || ') to ' || DST || ' ' || DNM || ' as BENCH ' || R, 'B', STATE FROM bm
  UNION ALL SELECT DST, DECODE(R, 'SM', 2, 4), 'BENCH ' || R || ': fit ' || NM || ' (' || E_CODE || ') from ' || ST_CD || ' ' || ST_NAME, NULL, STATE FROM bm
  UNION ALL SELECT ST_CD, DECODE(R, 'SM', 2, 4), NM || ' (' || E_CODE || '): suggest for BENCH ' || R || ' profile (no vacant ' || R || ' / BENCH ' || R
                   || ' seat left in ' || STATE || ')', 'S', STATE FROM sg
  UNION ALL SELECT n.ST_CD, DECODE(n.R, 'SM', 1, 3), n.R || ' vacant: no excess ' || n.R || ' left in ' || n.STATE, NULL, n.STATE
            FROM ns n LEFT JOIN xc ON xc.STATE = n.STATE AND xc.R = n.R WHERE n.K > COALESCE(xc.C, 0)
  UNION ALL SELECT b.ST_CD, DECODE(b.BR, 'SM', 2, 4), 'BENCH ' || b.BR || ' vacant: no excess ' || b.BR || ' left in ' || b.STATE, NULL, b.STATE
            FROM bs b LEFT JOIN lc ON lc.STATE = b.STATE AND lc.R = b.BR WHERE b.K > COALESCE(lc.C, 0))"""


def _n(x):
    return "NULLIF(%s, 0)" % x     # 0 shows as "-" (blank), as the Excel


# ---------------------------------------------------------------- BENCH SM & ASM FITMENT REPORT (the gap stores)
_STORE = [("ST-CD", "g.ST_CD", 70, "c"), ("ST-NAME", "g.ST_NAME", 170, None), ("STATE", "g.STATE", 120, None),
          ("STORE AREA", "TRY_TO_NUMBER(g.STORE_AREA)", 70, "r"), ("LOC TYPE", "g.LOC_TYPE", 70, "c"), ("RETAIL_HR_NM", "g.RETAIL_HR_NM", 150, None),
          ("TERRIOTORY", "g.TERRITORY", 70, "c"), ("TERRITORY NM", "g.TERRITORY_NM", 140, None), ("ZONE", "g.ZONE", 55, "c"),
          ("ZM NM", "g.ZM_NM", 140, None), ("CLUSTER", "g.CLUSTER", 95, "c"), ("CM_NAME", "g.CM_NAME", 140, None),
          ("NEW ST.OP.MONTH", "g.NEW_ST_OP_MONTH", 80, "c"), ("NEW ST.OP.DATE", "TO_VARCHAR(g.NEW_ST_OP_DATE, 'DD-Mon-YYYY')", 95, "c"),
          ("ST-STATUS", "g.STS", 75, "c")]
_REM = ("COALESCE(NULLIF(ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(%s), ', '), ''), '-')"
        % ", ".join("IFF(g.A_{k} < g.B_{k}, '{d} SHORT ' || (g.B_{k} - g.A_{k}), NULL), IFF(g.A_{k} > g.B_{k}, '{d} EXCESS ' || (g.A_{k} - g.B_{k}), NULL)"
                    .format(k=k, d=d) for d, k, _l in ROLES))
_FITS = [("FIT: NORMAL SM/ASM", "N"), ("FIT: BENCH SEAT", "B"), ("BENCH SUGGEST (NO SEAT)", "S")]
_ANYS = " OR ".join("g.A_%s < g.B_%s" % (k, k) for _d, k, _l in ROLES)
_ANYX = " OR ".join("g.A_%s > g.B_%s" % (k, k) for _d, k, _l in ROLES)
_STATUS = ("CASE WHEN g.STS = 'CLOSED' THEN 'CLOSED' WHEN (%s) AND (%s) THEN 'SHORT & EXCESS' WHEN %s THEN 'SHORT' WHEN %s THEN 'EXCESS'"
           " ELSE 'OK' END" % (_ANYS, _ANYX, _ANYS, _ANYX))


def _fit_cols():
    cols = [_h("S.N.", cw=50, al="c")] + [_h(n, "num" if n == "STORE AREA" else "text", cw=w, al=a) for n, _x, w, a in _STORE]
    for _d, _k, lab in ROLES:
        cols += [_h("BGT", "num", [lab], cw=48, al="c"), _h("ACT", "num", [lab], cw=48, al="c"),
                 _h("SH/EX", "num", [lab], cw=55, al="c", rules=SHEX_RULES)]
    cols += [_h("HR REMARKS GAP", "text", ["GAP REMARK"], cw=230), _h("STATUS", "text", ["GAP REMARK"], cw=110, al="c", rules=STATUS_RULES),
             _h("FITMENT (SAME STATE)", "text", ["PURPOSAL FITMENT"], cw=520)]
    cols += [_h(n, f, g, omit=True, ol=True) for n, _x, f, g in _ol()]
    return _number(cols)


def _ol():
    """31-Dec-2026: the STATE SUMMARY's state, SHORT / EXCESS and fitment counts on each gap store, hidden: the one liner's chart
    clicks and filters count these rows (BGT / ACT are not here: the summary's cover the stores without a gap too)."""
    out = [("STATE", "COALESCE(NULLIF(g.STATE, ''), '(BLANK)')", "text", [])]
    for _d, k, lab in ROLES:
        out += [("SHORT", "GREATEST(g.B_%s - g.A_%s, 0)" % (k, k), "num", [lab]), ("EXCESS", "GREATEST(g.A_%s - g.B_%s, 0)" % (k, k), "num", [lab])]
    return out + [(n, "COALESCE(f.F_%s, 0)" % k, "num", []) for n, k in _FITS]


def _fit_sql():
    exprs = [x for _n2, x, _w, _a in _STORE]
    for _d, k, _l in ROLES:
        exprs += [_n("g.B_%s" % k), _n("g.A_%s" % k), _n("g.A_%s - g.B_%s" % (k, k))]
    rows = ("WITH %s, f AS (SELECT FST, LISTAGG(T, '; ') WITHIN GROUP (ORDER BY O, T) AS FT, %s FROM fit GROUP BY FST)"
            " SELECT %s, %s AS REM, %s AS STATUS, COALESCE(f.FT, '-') AS FT, %s, g.ROW_SEQ FROM g LEFT JOIN f ON f.FST = g.ST_CD"
            " WHERE (%s) <> 'OK' AND g.STS <> 'CLOSED'"
            % (_base_sql(), ", ".join("COUNT_IF(KIND = '%s') AS F_%s" % (k, k) for _n2, k in _FITS), ", ".join("%s AS X%d" % (x, i) for i, x in enumerate(exprs)),
               _REM, _STATUS, ", ".join("%s AS OL%d" % (o[1], i) for i, o in enumerate(_ol())), _STATUS))
    return _wrap(rows, "ROW_SEQ, X0", ["X%d" % i for i in range(len(exprs))] + ["REM", "STATUS", "FT"] + ["OL%d" % i for i in range(len(_ol()))], None, "bf")


# ---------------------------------------------------------------- STATE SUMMARY


def _sum_cols():
    cols = [_h("S.N.", cw=50, al="c"), _h("STATE", cw=170)]
    for _d, _k, lab in ROLES:
        for n in ("BGT", "ACT", "SHORT", "EXCESS"):
            kw = {"rules": [["gt", 0, "bad" if n == "SHORT" else "warn"]]} if n in ("SHORT", "EXCESS") else {}
            if n == "SHORT" or (n == "EXCESS" and lab in ("SM", "ASM")):   # 8 cards: the shorts, SM / ASM excess, 2 fitments
                kw["tile"] = "%s · %s" % (lab, n)
            cols.append(_h(n, "num", [lab], cw=55, al="c", **kw))
    cols += [_h(n, "num", cw=95, al="c", **({"tile": n} if k != "S" else {})) for n, k in _FITS]
    return _number(cols)


def _sum_sql():
    agg = []
    for _d, k, _l in ROLES:
        agg += ["SUM(B_%s)" % k, "SUM(A_%s)" % k, "SUM(IFF(STS <> 'CLOSED', GREATEST(B_%s - A_%s, 0), 0))" % (k, k),
                "SUM(IFF(STS <> 'CLOSED', GREATEST(A_%s - B_%s, 0), 0))" % (k, k)]
    fits = ", ".join("COUNT_IF(KIND = '%s') AS F_%s" % (k, k) for _n2, k in _FITS)
    rows = ("WITH %s, s AS (SELECT STATE, %s FROM g GROUP BY STATE), fk AS (SELECT STATE, %s FROM fit GROUP BY STATE)"
            " SELECT COALESCE(NULLIF(s.STATE, ''), '(BLANK)') AS STATE, %s, %s FROM s LEFT JOIN fk ON fk.STATE = s.STATE"
            % (_base_sql(), ", ".join("%s AS V%d" % (x, i) for i, x in enumerate(agg)), fits,
               ", ".join("V%d" % i for i in range(len(agg))), ", ".join("COALESCE(fk.F_%s, 0) AS F_%s" % (k, k) for _n2, k in _FITS)))
    vals = ["V%d" % i for i in range(len(agg))] + ["F_%s" % k for _n2, k in _FITS]
    return _wrap(rows, "STATE = '(BLANK)', STATE", ["STATE"] + vals, [None] + ["SUM(%s)" % v for v in vals], "bs")


TITLE = "BENCH SM & ASM FITMENT GAP REPORT"
SPEC = {
    "source": "HRMS seat master (BRONZE.HRMS_BGTSEATS_MASTER) + employee master (PULSE.V_HR_EMPLOYEE_MASTER) via Snowflake, live",
    "loaded_at": "",
    "sheets": [
        # One liner: the Retail Support one-liner dashboard (rsmp/oneliner.js): state filter, KPI cards, the gap stores under it
        {"key": "SUMMARY", "sheet": "STATE SUMMARY", "kind": "one", "matrix": "gap", "mkind": "one",
         "link_title": TITLE + " - ONE LINER", "link_q": "detail=FIT&view=oneliner",
         "title": "Bench SM & ASM fitment - state summary (BGT / ACT / short / excess, fitments in the state)", "table": "", "depth": 2,
         "store_col": None, "rows": 100, "export": True, "columns": _sum_cols()},
        # Detailed: the page with both tabs, opened on the fitment report
        {"key": "FIT", "sheet": "BENCH SM & ASM FITMENT REPORT", "kind": "detail", "matrix": "gap", "mkind": "detail",
         "link_title": TITLE, "title": "Bench SM & ASM fitment report - gap stores (short / excess) and the same-state fitment",
         "table": "", "depth": 2, "store_col": None, "rows": 3000, "export": True, "columns": _fit_cols()},
    ],
}


class BfPack(sopchk.Pack):
    """sopchk.Pack over live queries (no PULSE tables): report date = today, loaded at = the HRMS employee master's last update."""

    def _meta(self, uid, d=None):
        hit = sopchk.Pack._MEM.get(("meta", self.code, None))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        sql = ("select to_varchar(current_date(), 'DD-Mon-YYYY') TD, to_varchar(max(UPDATED_ON), 'DD-Mon-YYYY HH24:MI') BUILT"
               " from V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER")
        names, raw = self._run("meta", sql, {}, [int(time.time() // sopchk.META_SECONDS)], 1, uid)
        r = dict(zip(names, raw[0])) if raw else {}
        out = ({"title": "%s — %s" % (self.tag, r.get("TD") or ""), "td": r.get("TD") or ""}, r.get("BUILT") or "")
        sopchk.Pack._MEM[("meta", self.code, None)] = (time.time(), out)
        return out

    def _src(self, s, d):
        return {"SUMMARY": _sum_sql, "FIT": _fit_sql}[s["key"]]()


try:
    BFIT = BfPack("bfit", API, PAGE, SPEC, {"": "/DEPT STRUCTURE/03-RETAIL HR/GAP REPORT"}, [], TITLE, exclusive=True,
                  tree="custom:retailsupport", new_folders=True, owner="HR")
    router = BFIT.router
except Exception:  # noqa: BLE001 - never stops the app
    import logging
    logging.getLogger("pulse").exception("BENCH SM & ASM FITMENT not loaded")
    BFIT, router = None, APIRouter()


def seed(cur):
    if BFIT:
        BFIT.seed(cur)
