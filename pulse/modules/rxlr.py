"""RXL reports (22-Dec-2026): four exception reports in Retail Operations > HO > REPORT FORMAT > RXL, from the same data and rules as
Central > RXL (/rxl, rxl.py + pulse/rxl/app.js): PULSE.V_BI_RXL_DAILY main rows (LY_BASIS = 'Festival dates', the festival LYSP).

  RXL GAP REPORT        budgeted stores short of budget: GAP = ACH - BGT, budgeted stores on days with sales (Central RXL "Sale gap")
  GM LESS THAN 15%      stores whose GM% = GM / SALE is below 15%
  PSF BELOW 500         stores whose PSF is below 500: sale per sq ft as a full month's figure
                        (sale / area / days of the period x days in the month), TD and MTD alike
  GROWTH / DE-GROWTH    old stores (RXL same-store: last-year sale on the festival dates), G/DG = SALE / LY SALE - 1,
                        GROWTH above last year, DE-GROWTH at or below

Each report is its own page (the shared Excel-style page, pulse/sopchk/app.js + sopchk.Pack) with a TD and an MTD tab, the report
date picker (TD = that day, MTD = the 1st of its month to that day), the Territory / Zone / Cluster / Store filter and the Back to
Retail Operations link. Store level only (RXL is store x day). Values in lakhs, PSF in rupees. Hierarchy: PULSE.V_STORE_HIERARCHY
(store codes, cluster manager), else PULSE.OPSD_STORE; territory / zonal head names from PULSE.OPSD_STORE. Nothing is built in Snowflake.
STATUS: OLD = a store with same-store last-year sale this month to date (as Central RXL), else NEW.
Stores: those with a sale this month up to the report date (a store with a budget but no sale yet, e.g. not opened, is left out,
as in the GROWTH & D-GROWTH Excel)."""
import contextvars
import copy
import time
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

from . import sopchk

RXL = "V2RETAIL.PULSE.V_BI_RXL_DAILY"
HIER = "V2RETAIL.PULSE.V_STORE_HIERARCHY"
OPSD = "V2RETAIL.PULSE.OPSD_STORE"
FIRST_DAY = date(2025, 4, 1)   # RXL's festival LYSP starts here (rxl.py)
FOLDER = "/HO/REPORT FORMAT/RXL"
_MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
_D = contextvars.ContextVar("rxlr_date", default="")   # the request's report date (?d=)
GM_MIN, PSF_MIN = 0.15, 500


def _dd(d):
    return "%02d-%s-%02d" % (d.day, _MON[d.month - 1], d.year % 100)


def _lbl(name, x):
    return {"name": name, "fmt": "text", "x": x}


def _num(name, x, dp=2, **k):
    return dict({"name": name, "fmt": "num", "x": "ROUND(%s, 4)" % x, "dp": dp, "sum": True, "groups": ["{PER}"]}, **k)


def _pct(name, x, calc, **k):
    return dict({"name": name, "fmt": "pct", "x": x, "calc": calc, "dp": 1, "groups": ["{PER}"]}, **k)


def _div(a, b):
    return "(%s) / NULLIF(%s, 0)" % (a, b)


BAD_NEG = [["lt", 0, "bad"], ["ge", 0, "good"]]
LABELS = [_lbl("ST_CD", "ST"), _lbl("ST_NM", "MAX(ST_NM)"), _lbl("STATUS", "MAX(STATUS)"), _lbl("STATE", "MAX(STATE)"),
          _lbl("TERRITORY", "MAX(TERRITORY)"), _lbl("TERRITORY HEAD", "MAX(TH)"), _lbl("ZONE", "MAX(ZONE)"), _lbl("ZONAL NAME", "MAX(ZH)"),
          _lbl("CLUSTER", "MAX(CLUSTER)"), _lbl("CM NAME", "MAX(CM)"),
          {"name": "AREA (SQFT)", "fmt": "num", "x": "SUM(AREA)", "dp": 0, "sum": True}]
PSF = "SUM(ACT) * 1e5 / NULLIF(SUM(AREA), 0) / {DAYS} * {MDAYS}"   # a full month's sale per sq ft (rupees)
BPSF = "SUM(BGT) * 1e5 / NULLIF(SUM(AREA), 0) / {DAYS} * {MDAYS}"

# report: (code, page, API, page title, link title, columns, store filter (HAVING), ORDER BY, rule note)
REPORTS = [
    ("rxlgap", "/rxl-gap-report", "/api/v1/rxl-gap-report", "RXL GAP REPORT", "RXL GAP REPORT", [
        _num("MONTH BGT", "SUM(MBGT)", groups=[]),
        _num("BGT", "SUM(BACH)"), _num("ACH.", "SUM(ABG)"),
        _num("GAP", "SUM(ABG) - SUM(BACH)", rules=BAD_NEG, calc="{ACH.} - {BGT}"),
        _pct("ACH.%", _div("SUM(ABG)", "SUM(BACH)"), "{ACH.} / {BGT}")],
     "SUM(BACH) > 0 AND SUM(ABG) - SUM(BACH) < 0", "SUM(ABG) - SUM(BACH)",
     "budgeted stores short of budget; GAP = ACH - BGT on the days with sales (as Central > RXL)"),
    ("rxlgm", "/rxl-gm-below-15", "/api/v1/rxl-gm-below-15", "GM LESS THAN 15%", "GM LESS THAN 15%", [
        _num("SALE", "SUM(ACT)"), _num("GM", "SUM(GM)"),
        _pct("GM%", _div("SUM(GM)", "SUM(ACT)"), "{GM} / {SALE}", rules=[["lt", GM_MIN, "bad"]]),
        _num("LY SALE", "SUM(LY)"), _num("LY GM", "SUM(LYGM)"), _pct("LY GM%", _div("SUM(LYGM)", "SUM(LY)"), "{LY GM} / {LY SALE}")],
     "SUM(ACT) > 0 AND SUM(GM) / SUM(ACT) < %s" % GM_MIN, "SUM(GM) / SUM(ACT)", "stores with GM% = GM / SALE below 15%"),
    ("rxlpsf", "/rxl-psf-below-500", "/api/v1/rxl-psf-below-500", "PSF BELOW 500", "PSF BELOW 500", [
        _num("SALE", "SUM(ACT)"), _num("BGT", "SUM(BGT)"),
        _num("PSF", PSF, dp=0, rules=[["lt", PSF_MIN, "bad"]], sum=False, calc="{SALE} * 100000 / {AREA (SQFT)} / {DAYS} * {MDAYS}"),
        _num("BGT PSF", BPSF, dp=0, sum=False, calc="{BGT} * 100000 / {AREA (SQFT)} / {DAYS} * {MDAYS}")],
     "SUM(AREA) > 0 AND SUM(ACT) > 0 AND %s < %s" % (PSF, PSF_MIN), PSF,
     "stores whose PSF (sale per sq ft as a full month: sale / area / days x days in the month) is below 500"),
    ("rxlgdg", "/rxl-growth-degrowth", "/api/v1/rxl-growth-degrowth", "GROWTH / DE-GROWTH", "GROWTH / DE-GROWTH TD & MTD", [
        _num("SALE", "SUM(SSC)"), _num("LY SALE", "SUM(SSL)"),
        _pct("G/DG %", "SUM(SSC) / NULLIF(SUM(SSL), 0) - 1", "{SALE} / {LY SALE} - 1", rules=BAD_NEG),
        dict(_lbl("G/DG", "IFF(SUM(SSC) > SUM(SSL), 'GROWTH', 'DE-GROWTH')"), groups=["{PER}"],
             rules=[["eq", "DE-GROWTH", "bad"], ["eq", "GROWTH", "good"]])],
     "SUM(SSL) > 0", "SUM(SSC) / NULLIF(SUM(SSL), 0)",
     "old stores (same-store last-year sale, festival dates); G/DG = SALE / LY SALE - 1, DE-GROWTH at or below last year"),
]
PERIODS = [("TD", "TD", "{TITLE} - TD  |  DATE: {TD}"), ("MTD", "MTD", "{TITLE} - MTD  |  {MTDR}")]

for _r in REPORTS:   # store-wise, cut by the Territory / Zone / Cluster / Store filter, totals recomputed
    if _r[0] not in sopchk.HIER_PACKS:
        sopchk.HIER_PACKS = sopchk.HIER_PACKS + (_r[0],)


def _spec(rep):
    code, page, api, title, link, cols, having, order, note = rep
    cols = LABELS + cols
    sheets, xs = [], []
    spec_cols = [{"col": "C001", "groups": [], "name": "ROW", "fmt": "text", "omit": True}]
    for i, c in enumerate(cols):
        cc = "C%03d" % (i + 2)
        xs.append((cc, c["x"]))
        spec_cols.append(dict({k: v for k, v in c.items() if k != "x"}, col=cc, groups=list(c.get("groups") or [])))
    for key, per, t in PERIODS:
        sheets.append({"key": key, "sheet": "%s - %s" % (title, per), "title": t.replace("{TITLE}", title),
                       "link_title": None, "nolink": key != "TD", "kind": "one", "depth": 2, "store_col": "C002",
                       "columns": copy.deepcopy(spec_cols), "rows": 520, "export": True})
    sheets[0]["link_title"] = "%s (TD / MTD)" % link
    return {"source": "RXL (PULSE.V_BI_RXL_DAILY, festival LYSP), live: %s; values in lakhs" % note, "loaded_at": "", "sheets": sheets}, xs


def _base(d, per):
    """Store sums over the period (TD = the day d, MTD = the 1st of its month to d), with hierarchy and OLD / NEW."""
    return (
        "WITH p AS (SELECT TO_DATE('{D}') D, DATE_TRUNC(MONTH, TO_DATE('{D}')) M0, LAST_DAY(TO_DATE('{D}')) M1, {F} F),"
        " r AS (SELECT x.SALES_DATE SD, UPPER(TRIM(x.STORE_CODE)) ST, x.STORE_NAME NM, UPPER(TRIM(x.STATE)) STATE, x.AREA_SQFT AREA,"
        " COALESCE(x.BUDGET_V, 0) / 1e5 BGT, COALESCE(x.SALE_V, 0) / 1e5 ACT, COALESCE(x.BUDGETED_SALE_V, 0) / 1e5 ABG,"
        " COALESCE(x.BUDGET_ACH_V, 0) / 1e5 BACH, COALESCE(x.GM_V, 0) / 1e5 GM, COALESCE(x.LYSP_V, 0) / 1e5 LY,"
        " COALESCE(x.LYSP_GM_V, 0) / 1e5 LYGM, COALESCE(x.SS_FEST_SALE_V, 0) / 1e5 SSC, COALESCE(x.SS_LYSP_V, 0) / 1e5 SSL"
        " FROM {RXL} x JOIN p ON x.SALES_DATE BETWEEN p.M0 AND p.M1 WHERE x.LY_BASIS = 'Festival dates'),"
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
        " sa AS (SELECT r.ST, MAX(r.NM) ST_NM, MAX(r.STATE) STATE, MAX(r.AREA) AREA,"
        " IFF(SUM(IFF(r.SD <= p.D, r.SSL, 0)) > 0, 'OLD', 'NEW') STATUS, SUM(r.BGT) MBGT, SUM(IFF(r.SD <= p.D, ABS(r.ACT), 0)) MACT,"
        " SUM(IFF(r.SD BETWEEN p.F AND p.D, r.BGT, 0)) BGT, SUM(IFF(r.SD BETWEEN p.F AND p.D, r.ACT, 0)) ACT,"
        " SUM(IFF(r.SD BETWEEN p.F AND p.D, r.ABG, 0)) ABG, SUM(IFF(r.SD BETWEEN p.F AND p.D, r.BACH, 0)) BACH,"
        " SUM(IFF(r.SD BETWEEN p.F AND p.D, r.GM, 0)) GM, SUM(IFF(r.SD BETWEEN p.F AND p.D, r.LY, 0)) LY,"
        " SUM(IFF(r.SD BETWEEN p.F AND p.D, r.LYGM, 0)) LYGM, SUM(IFF(r.SD BETWEEN p.F AND p.D, r.SSC, 0)) SSC,"
        " SUM(IFF(r.SD BETWEEN p.F AND p.D, r.SSL, 0)) SSL"
        " FROM r CROSS JOIN p GROUP BY r.ST),"
        " s AS (SELECT sa.*, COALESCE(h.TERRITORY, 'NOT IN HIERARCHY') TERRITORY, h.TH, COALESCE(h.ZONE, 'NOT IN HIERARCHY') ZONE, h.ZH,"
        " COALESCE(h.CLUSTER, 'NOT IN HIERARCHY') CLUSTER, h.CM FROM sa LEFT JOIN h ON h.ST = sa.ST)"
    ).replace("{F}", "TO_DATE('{D}')" if per == "TD" else "DATE_TRUNC(MONTH, TO_DATE('{D}'))").replace("{D}", d) \
        .replace("{RXL}", RXL).replace("{HIER}", HIER).replace("{OPSD}", OPSD)


def _sheet_sql(xs, having, order, d, per, consts):
    """The period's stores that break the rule, one row each, + the TOTAL row of those stores (ROW_NO 1, C001 = 'TOTAL')."""
    def fill(x):
        for k, v in consts.items():
            x = x.replace("{%s}" % k, str(v))
        return x
    tot = "GROUPING(ST) = 1"
    sel = []
    for code, x in xs:
        x = fill(x)
        if not x.startswith(("ROUND(", "SUM(", "(")) and "/" not in x:   # a label: blank on the TOTAL row
            x = "IFF(%s, NULL, %s)" % (tot, x)
        sel.append("%s AS %s" % (x, code))
    keep = "ST, ST_NM, STATE, AREA, STATUS, TERRITORY, TH, ZONE, ZH, CLUSTER, CM"
    return ("(%s, k AS (SELECT * FROM s WHERE MACT > 0 AND ST IN (SELECT ST FROM s GROUP BY ST HAVING %s))"
            " SELECT ROW_NUMBER() OVER (ORDER BY %s DESC, %s, ST) ROW_NO, IFF(%s, 'TOTAL', NULL) C001, %s FROM k"
            " GROUP BY GROUPING SETS ((%s), ())) gs" % (_base(d, per), fill(having), tot, "IFF(%s, 0, %s)" % (tot, fill(order)), tot,
                                                       ", ".join(sel), keep))


def _calc_expr(calc, cols, consts):
    """'{ACH.} / {BGT}' -> 'C016 / C015' by the column names, constants filled."""
    out = calc
    for k, v in consts.items():
        out = out.replace("{%s}" % k, str(v))
    while "{" in out:
        a = out.index("{")
        b = out.index("}", a)
        out = out[:a] + next(c["col"] for c in cols if c["name"] == out[a + 1:b]) + out[b + 1:]
    return out


def _today_ist():
    return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date()


async def _set_d(d: str = ""):
    _D.set(d or "")


class RxlPack(sopchk.Pack):
    """sopchk.Pack over live RXL queries: the report date (?d=) picks TD and the month; TD / MTD tabs."""
    _VAR = {}   # (pack, sheet key, report date) -> that date's sheet spec

    def __init__(self, rep):
        self.rep = rep
        spec, self.xs = _spec(rep)
        code, page, api, title = rep[:4]
        super().__init__(code, api, page, spec, {"": FOLDER}, [], title, new_folders=True)

    def _routes(self):
        self.router.dependencies.append(Depends(_set_d))   # every route: the report date for sheet()
        super()._routes()

    def _latest(self):
        """(latest day with RXL sales before today IST, RXL refreshed at), shared by the four reports."""
        hit = sopchk.Pack._MEM.get(("meta", "rxlr", "latest"))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        sql = ("select to_varchar(max(SALES_DATE), 'YYYY-MM-DD') D, to_varchar(max(REFRESHED_AT), 'DD-Mon-YYYY HH24:MI') R from %s"
               " where LY_BASIS = 'Festival dates' and SALE_V <> 0 and SALES_DATE < '%s'" % (RXL, _today_ist().isoformat()))
        names, raw = self._run("meta", sql, {}, [int(time.time() // sopchk.META_SECONDS)], 1, None)
        r = dict(zip(names, raw[0])) if raw else {}
        if not r.get("D"):
            raise HTTPException(503, "RXL has no sales yet.")
        out = (r["D"], r.get("R") or "")
        sopchk.Pack._MEM[("meta", "rxlr", "latest")] = (time.time(), out)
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

    @staticmethod
    def _consts(d, per):
        last = (d.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        mtdr = "01-%s TO %s" % (_dd(d)[3:], _dd(d)) if d.day > 1 else _dd(d)
        return {"TD": _dd(d), "MTDR": "MTD: " + mtdr, "PER": "TD: %s" % _dd(d) if per == "TD" else "MTD: " + mtdr,
                "DAYS": 1 if per == "TD" else d.day, "MDAYS": last.day}

    def _date(self):
        return date.fromisoformat(_D.get() or self._latest()[0])

    def sheet(self, key):
        """The sheet's spec for the request's report date: headers with its dates, the totals' formulas on the column codes."""
        base = super().sheet(key)
        d = self._date()
        hit = RxlPack._VAR.get((self.code, key, d))
        if hit:
            return hit
        consts = self._consts(d, key)

        def fill(t):
            for k, v in consts.items():
                t = t.replace("{%s}" % k, str(v))
            return t
        s = copy.deepcopy(base)
        s["title"] = fill(s["title"])
        for c in s["columns"]:
            if c.get("calc"):
                c["calc"] = _calc_expr(c["calc"], s["columns"], {k: consts[k] for k in ("DAYS", "MDAYS")})
        for c in s["columns"]:
            c["name"], c["groups"] = fill(c["name"]), [fill(g) for g in c["groups"]]
        if len(RxlPack._VAR) > 200:
            RxlPack._VAR.clear()
        RxlPack._VAR[(self.code, key, d)] = s
        return s

    def _scope(self, s, ctx, binds, d=None, totals=False):
        where, key = super()._scope(s, ctx, binds, None, totals)
        return where, key + [d or self._latest()[0]]

    def _src(self, s, d):
        dd = date.fromisoformat(d or self._latest()[0])
        per = s["key"]
        return _sheet_sql(self.xs, self.rep[6], self.rep[7], dd.isoformat(), per, self._consts(dd, per))


PACKS = []
for _rep in REPORTS:
    try:
        PACKS.append(RxlPack(_rep))
    except FileNotFoundError:
        pass
routers = [p.router for p in PACKS] or [APIRouter()]
PAGES = {r[1]: (r[2], r[3]) for r in REPORTS}   # page -> (API, title), for app.py


def seed(cur):
    for p in PACKS:
        p.seed(cur)
