"""GND GAP REPORT in the L-ART Tagging layout (15-Dec-2026, Pinku: "create a this format report" on the L-ART Tagging Report page):
one page /gnd-gap-report with a tab per sheet, the shared Excel-style page (pulse/sopchk/app.js, sopchk.Pack):

  ONE LINER   TERRITORY WISE | ZONE WISE | CLUSTER WISE | STORE WISE      GAP   GAP - STORE WISE (stores with any gap beyond +/-10)

Columns as the Retail Allocation Excel GND_Gap_Report (see mis_gnd_gap_explorer.py): INPUTS (ST-INST GND, CURRENT GND, <MON> BGT,
ALC GND), 1) INSTALLED vs CURRENT, 2) CURRENT vs ALC, 3) CURRENT vs <MON> BGT, 4) <MON> BGT vs ALLOCATION. Store sheets keep the
Excel's FLAG / DIRECTION / SHORT-EXCESS words; territory / zone / cluster sheets sum the gondolas and count the GAP / SHORT / EXCESS
stores. A TOTAL row on top of every one liner.

DATA: live from Snowflake, nothing built or scheduled - each sheet is a query over the same store rows as the MIS grid /mis/gnd-gap
(mis_gnd_gap_explorer._source: PULSE.STMJ_EXP + PULSE.V_PLN_LAYOUT + the Retail Ops hierarchy), read once per sheet and cached
(sopchk.CACHE_SECONDS). Report date = the ST-MJ table's as-of date (PULSE.STMJ_EXP_META); <MON> = its month.

Library: Reports > Retail Support > DEPT STRUCTURE > 01-PAN INDIA SUPPORT > GAP REPORT > GND GAP REPORT, one link per sheet (One liner / Gap one liner).
(15-Dec-2026: the path starts at DEPT STRUCTURE - rs_subjects.py moves 01-PAN INDIA SUPPORT there before this seeds.)
Gate: reports.view; store sheets are limited to the caller's stores (sopchk.Pack)."""
import time

from fastapi import APIRouter

from . import sopchk
from . import mis_gnd_gap_explorer as gx

PAGE = "/gnd-gap-report"
API = "/api/v1/gnd-gap-report"
_MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
_LEVELS = {"TERRITORY": ["TERRITORY"], "ZONE": ["TERRITORY", "ZONE"], "CLUSTER": ["TERRITORY", "ZONE", "CLUSTER"]}


def _r(x):
    return "ROUND(%s, 2)" % x


GAP_ROWS = "FLAG1 = 'GAP' OR FLAG2 = 'GAP' OR SE3 <> 'OK' OR FLAG4 = 'GAP'"   # = the GAP_STORE sheet's "gap" in gndgx_spec.json


def _store_sql(base, gap=False):
    """STORE / GAP_STORE sheets: one row per store, C-columns as gndgx_spec.json; TOTAL row (ROW_NO 0) on top.
    gap: only the gap stores, numbered 1..n among themselves (S.NO of the gap list)."""
    body = ("SELECT ROW_NUMBER() OVER (ORDER BY TERRITORY = 'NOT IN HIERARCHY', TERRITORY, ZONE, CLUSTER, ST_CD) AS ROW_NO, ST_CD AS C002, ST_NM AS C003, TERRITORY AS C004,"
            " ZONE AS C005, CLUSTER AS C006, INST_GND AS C007, CUR_GND AS C008, BGT_GND AS C009, ALC_GND AS C010,"
            " %s AS C011, NULLIF(FLAG1, '') AS C012, %s AS C013, NULLIF(DIR2, '') AS C014, NULLIF(FLAG2, '') AS C015,"
            " %s AS C016, SE3 AS C017, %s AS C018, SE4 AS C019, NULLIF(FLAG4, '') AS C020 FROM gr" % (_r("G1"), _r("G2"), _r("G3"), _r("G4")))
    tot = ("SELECT 0, NULL, NULL, NULL, NULL, NULL, %s, %s, %s, %s, %s, NULL, %s, NULL, NULL, %s, NULL, %s, NULL, NULL FROM gr"
           % tuple(_r("SUM(%s)" % c) for c in ("INST_GND", "CUR_GND", "BGT_GND", "ALC_GND", "G1", "G2", "G3", "G4")))
    return ("(WITH gr AS (SELECT * FROM %s%s), u AS (%s UNION ALL %s) SELECT u.*, IFF(ROW_NO = 0, 'TOTAL', TO_VARCHAR(ROW_NO)) AS C001,"
            " CAST(NULL AS VARCHAR) AS C021 FROM u) gs" % (base, (" WHERE " + GAP_ROWS) if gap else "", body, tot))


def _agg_sql(base, labels):
    """TERRITORY / ZONE / CLUSTER sheets: label columns, STORES, the 4 inputs, then per block the gap and the store counts."""
    meas = ["COUNT(*)"] + [_r("SUM(%s)" % c) for c in ("INST_GND", "CUR_GND", "BGT_GND", "ALC_GND")] + [
        _r("SUM(G1)"), "COUNT_IF(FLAG1 = 'GAP')",
        _r("SUM(G2)"), "COUNT_IF(DIR2 = 'SHORT')", "COUNT_IF(DIR2 = 'EXCESS')",
        _r("SUM(G3)"), "COUNT_IF(SE3 = 'SHORT')", "COUNT_IF(SE3 = 'EXCESS')",
        _r("SUM(G4)"), "COUNT_IF(SE4 = 'SHORT')", "COUNT_IF(SE4 = 'EXCESS')"]
    first = len(labels) + 2
    mc = ["C%03d" % (first + i) for i in range(len(meas))]
    lc = ["C%03d" % (i + 2) for i in range(len(labels))]
    grp = ", ".join(labels)
    body = "SELECT ROW_NUMBER() OVER (ORDER BY MAX(TERRITORY) = 'NOT IN HIERARCHY', %s) AS ROW_NO, %s, %s FROM gr GROUP BY %s" % (
        grp, ", ".join("%s AS %s" % (l, c) for l, c in zip(labels, lc)), ", ".join("%s AS %s" % (m, c) for m, c in zip(meas, mc)), grp)
    tot = "SELECT 0, %s, %s FROM gr" % (", ".join("NULL" for _ in labels), ", ".join(meas))
    return ("(WITH gr AS (SELECT * FROM %s), u AS (%s UNION ALL %s) SELECT u.*, IFF(ROW_NO = 0, 'TOTAL', TO_VARCHAR(ROW_NO)) AS C001 FROM u) ga"
            % (base, body, tot))


class GndPack(sopchk.Pack):
    """sopchk.Pack over live queries (no PULSE tables): the report date and month from the ST-MJ build."""

    def _asof_month(self, uid):
        rep = self._meta(uid)[0]
        return rep.get("as_of") or time.strftime("%Y-%m-%d")

    def _meta(self, uid, d=None):
        hit = sopchk.Pack._MEM.get(("meta", self.code, None))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        sql = ("select to_varchar(max(AS_OF), 'YYYY-MM-DD') A, to_varchar(max(AS_OF), 'DD-Mon-YYYY') TD, dayname(max(AS_OF)) DAY,"
               " to_varchar(max(FINISHED_AT), 'DD-Mon-YYYY HH24:MI') BUILT from %s where STATUS = 'OK'" % gx.stmj.T_META)
        names, raw = self._run("meta", sql, {}, [int(time.time() // sopchk.META_SECONDS)], 1, uid)
        r = dict(zip(names, raw[0])) if raw else {}
        if not r.get("A"):
            raise sopchk.HTTPException(503, "The ST-MJ table has not been built yet.")
        out = ({"title": "%s — %s" % (self.tag, r["TD"]), "td": r["TD"], "day": r["DAY"], "as_of": r["A"]}, r["BUILT"] or "")
        sopchk.Pack._MEM[("meta", self.code, None)] = (time.time(), out)
        return out

    def _src(self, s, d):
        base = gx._source({"as_of": self._asof_month(None)})
        key = s["key"]
        if key in _LEVELS:
            return _agg_sql(base, _LEVELS[key])
        return _store_sql(base, gap=bool(s.get("gap")))

    def _columns(self, s, d, uid):
        a = self._asof_month(uid)
        mon = _MON[int(a[5:7]) - 1]
        out = []
        for c in s["columns"]:
            c = dict(c, name=c["name"].replace("{M}", mon), groups=[g.replace("{M}", mon) for g in c.get("groups") or []])
            out.append(c)
        return out


try:
    GNDG = GndPack("gndg", API, PAGE, "gndgx_spec.json", {"": "/DEPT STRUCTURE/01-PAN INDIA SUPPORT/GAP REPORT/GND GAP REPORT"}, [], "GND GAP REPORT",
                   tree="custom:retailsupport", new_folders=True, owner="SOURCING")
    router = GNDG.router
except FileNotFoundError:
    GNDG, router = None, APIRouter()


# 16-Dec-2026 (V64150: "remove these reports"): the five sheets' links - GND Gap - Territory / Zone / Cluster / Store Wise and GND Gap -
# stores with a gondola gap beyond +/-10 - are no longer in the library (Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > GND GAP
# REPORT). Start-up takes them out instead of filing them; the page (/gnd-gap-report) and its API stay. To file them again: GNDG.seed(cur).
REMOVED = ["gndg-territory", "gndg-zone", "gndg-cluster", "gndg-store", "gndg-gap-store"]


def seed(cur):
    cur.execute("delete from nav.item i using rpt.report r where r.id = i.report_id and r.code = any(%s)", (REMOVED,))
