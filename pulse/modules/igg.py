"""INSTALLED GND GAP REPORTS, store x MAJ_CAT (22-Dec-2026, user: "two gap reports - 1. installed gnd vs current gnd, 2. installed vs
allocation gnd; the diff above or below 20 is gap; store maj_cat level; gap on each level; the installed gnd data date will be the same
date as the allocation data"). Two pages in the BGV TRACKER REPORT format (user: "the format will be the given one ... no dashboard
options, only the table": sopchk.Pack page without the Excel outline / Group columns / Territory-Zone filter bar - sheet tabs, S.NO.,
navy headings, report date, column filters, export), each with four level tabs - ST, ST-DIV, ST-SUB DIV, ST-MAJ CAT - and on
every tab the DIFF and the GAP flag worked out on that level's own totals (GAP = DIFF above +20 or below -20).

  INSTALLED VS CURRENT GND     /inst-vs-curr-gnd-gap   Retail Planning > PLANNING > LAYOUT > PAN-INDIA INST VS BGT FIX   (gap, detailed)
  INSTALLED VS ALLOCATION GND  /inst-vs-alc-gnd-gap    Retail Planning > PLANNING > LAYOUT > INSTALLED VS ALLOCATION    (gap, detailed)

Data (user's picks, 22-Dec-2026), live, no table of its own:
- INSTALLED GND  = ACT GND of the allocation MRST data, PULSE.ALC_ST_MJ_LATEST (one copy per REPORT_DATE, ~10 days kept)
- ALLOCATION GND = BGT GND of the same allocation data, SAME REPORT_DATE (its ALC GND column is empty on every date)
- CURRENT GND    = MRST ST-MJ PULSE.STMJ_EXP D_<report month>__CURR_FIX (latest build only - MRST keeps no daily copy), ACT stores
The report date (date picker) = the allocation REPORT_DATE, so installed and allocation always come from the same day.
29-Dec-2026 (user: "i need store floor tab" on INSTALLED VS CURRENT): tab ST-FLR on that report only. FLOOR = the maj-cat's floor in the
accepted space plan (PULSE.V_PLN_LAYOUT, the MRST report month; one floor per store x maj-cat), as CURRENT MRST DISPLAY GAP does: a
maj-cat without a floor there (missing or "NA") takes the floor most of its sub division sits on in that store, else its division's,
else NOT IN SP. Both GNDs are the same store x maj-cat figures as on the other tabs, so a store's floors add up to its ST row.
Store names / DIV / SUB DIV from the allocation data, else MRST; TERRITORY / ZONE / CLUSTER from PULSE.V_STORE_HIERARCHY."""
import time

from fastapi import APIRouter, HTTPException

from . import sopchk

SCH = "V2RETAIL.PULSE."
LIMIT = 20
ALC = SCH + "ALC_ST_MJ_LATEST"
# short group headings (user, 22-Dec-2026: fix the layout); the sources are in the page header
G_INST, G_GAP = "INSTALLED", "GAP (BEYOND +/-%d)" % LIMIT

# report code -> (page, api, folder, title, other side: (label, group heading), compare with MRST CURR FIX?)
REPORTS = {
    "igc": ("/inst-vs-curr-gnd-gap", "/api/v1/inst-vs-curr-gnd-gap", "/PLANNING/LAYOUT/PAN-INDIA INST VS BGT FIX",
            "INSTALLED VS CURRENT GND GAP", ("CURRENT GND", "CURRENT"), True),
    "iga": ("/inst-vs-alc-gnd-gap", "/api/v1/inst-vs-alc-gnd-gap", "/PLANNING/LAYOUT/INSTALLED VS ALLOCATION",
            "INSTALLED VS ALLOCATION GND GAP", ("ALLOCATION GND", "ALLOCATION"), False),
}
# level tabs: key, tab label, kind, grain columns, size class (> sopchk.BIG = paged in Snowflake)
LEVELS = [("ST", "ST", "one", [], 600), ("DIV", "ST-DIV", "detail", ["DIVN"], 8000),
          ("SD", "ST-SUB DIV", "detail", ["DIVN", "SUBD"], 40000), ("MJ", "ST-MAJ CAT", "detail", ["DIVN", "SUBD", "MJ"], 300000)]
FLOOR_LAYOUT = {"cw": 90, "al": "c"}
FLR_LEVEL = ("FLR", "ST-FLR", "detail", ["FLR"], 3000)   # INSTALLED VS CURRENT only (29-Dec-2026), after ST
_NAMES = {"FLR": "FLOOR", "DIVN": "DIV", "SUBD": "SUB DIV", "MJ": "MAJ CAT"}


def _levels(code):
    return LEVELS[:1] + [FLR_LEVEL] + LEVELS[1:] if code == "igc" else LEVELS


def _cols(code, grain):
    """(name, group, fmt, SQL over the level row, TOTAL row SQL or None)."""
    other = REPORTS[code][4]
    out = [("ST CD", None, "text", "ST_CD", None), ("ST NM", None, "text", "ST_NM", None), ("RDC", None, "text", "RDC", None),
           ("TERRITORY", None, "text", "TER", None), ("ZONE", None, "text", "ZN", None), ("CL", None, "text", "CL", None)]
    out += [(_NAMES[g], None, "text", g, None) for g in grain]
    out += [("INSTALLED GND", G_INST, "num", "ROUND(IV, 2)", "ROUND(SUM(IV), 2)"),
            (other[0], other[1], "num", "ROUND(OV, 2)", "ROUND(SUM(OV), 2)"),
            ("DIFF", G_GAP, "num", "ROUND(IV - OV, 2)", "ROUND(SUM(IV - OV), 2)"),
            ("GAP", G_GAP, "text", "IFF(ABS(IV - OV) > %d, 'GAP', '')" % LIMIT, None)]
    if grain != ["DIVN", "SUBD", "MJ"]:   # a level above the maj-cat: how many of its maj-cats are in gap, of how many
        out += [("MAJ CATS IN GAP", G_GAP, "num", "NGAP", "SUM(NGAP)"), ("MAJ CATS", G_GAP, "num", "NMJ", "SUM(NMJ)")]
    return out


# the BGV TRACKER REPORT format (user, 22-Dec-2026): S.NO. first, navy headings, GAP in red, no dashboard / filter bar - only the table
HEADING = {"bg": "#1F4E78", "fg": "#FFFFFF"}
RULES = {"GAP": [["eq", "GAP", "bad"]], "MAJ CATS IN GAP": [["gt", 0, "bad"]]}


def _spec(code):
    sheets = []
    for key, tab, kind, grain, rows in _levels(code):
        cols = [dict({"name": "S.NO.", "groups": [], "fmt": "text", "col": "C001"}, **HEADING, **sopchk.gap_layout("S.NO.", "text"))]
        cols += [dict({"name": n, "groups": [g] if g else [], "fmt": f, "col": "C%03d" % (i + 2)}, **HEADING, **(FLOOR_LAYOUT if n == "FLOOR" else sopchk.gap_layout(n, f)),
                      **({"sum": True} if t else {}), **({"rules": RULES[n]} if n in RULES else {}))
                 for i, (n, g, f, _e, t) in enumerate(_cols(code, grain))]
        title = "%s - %s level, DIFF and GAP on the %s totals (GAP = DIFF beyond +/-%d)" % (REPORTS[code][3], tab, tab, LIMIT)
        s = {"key": key, "sheet": tab, "kind": kind, "title": title, "table": "", "depth": 2, "store_col": "C002", "rows": rows,
             "export": True, "columns": cols, "matrix": "gap", "mkind": "detail"}
        if key == "ST":
            s["link_title"] = REPORTS[code][3]   # 22-Dec-2026 user: the short name only
        else:
            s["nolink"] = True
        sheets.append(s)
    src = ("Allocation MRST data (PULSE.ALC_ST_MJ_LATEST: INSTALLED = ACT GND" + (", ALLOCATION = BGT GND" if not REPORTS[code][5] else "")
           + ", the report date's copy)" + (" vs MRST ST-MJ CURR FIX (PULSE.STMJ_EXP, latest build)" if REPORTS[code][5] else "")
           + ("; ST-FLR: floor of each maj cat = space plan (PULSE.V_PLN_LAYOUT)" if code == "igc" else "") + ", live")
    return {"source": src, "loaded_at": "", "sheets": sheets}


def _src(code, key, d, cm):
    """The level sheet as a subquery: C001.. in the spec's order, ROW_NO (TOTAL row 0) and AS_OF (= the allocation REPORT_DATE)."""
    day = "%(asof)s" if d else "(SELECT MAX(REPORT_DATE) FROM %s)" % ALC
    num = "TRY_TO_DOUBLE(TO_VARCHAR(%s))"
    a = ("SELECT UPPER(TRIM(ST_CD)) ST_CD, TRIM(MJ) MJ, MAX(ST_NM) ST_NM, MAX(RDC_NM) RDC, MAX(TRIM(DIV)) DIVN, MAX(TRIM(SUB_DIV)) SUBD,"
         " SUM(%s) IV, SUM(%s) OV FROM %s WHERE REPORT_DATE = %s AND NULLIF(TRIM(ST_CD), '') IS NOT NULL GROUP BY 1, 2"
         % (num % "ACT_GND", num % "BGT_GND", ALC, day))
    if REPORTS[code][5]:   # INSTALLED (allocation data) vs CURRENT (MRST CURR FIX): store x maj-cat on either side
        j = ("SELECT COALESCE(a.ST_CD, e.ST_CD) ST_CD, COALESCE(a.MJ, e.MJ) MJ, COALESCE(a.ST_NM, e.ST_NM) ST_NM, a.RDC,"
             " COALESCE(a.DIVN, e.DIVN) DIVN, COALESCE(a.SUBD, e.SUBD) SUBD, COALESCE(a.IV, 0) IV, COALESCE(e.C, 0) OV FROM a FULL JOIN"
             " (SELECT UPPER(TRIM(ST_CD)) ST_CD, TRIM(MAJ_CAT) MJ, MAX(ST_NM) ST_NM, MAX(TRIM(DIV)) DIVN, MAX(TRIM(SUB_DIV)) SUBD,"
             " SUM(D_%s__CURR_FIX) C FROM %sSTMJ_EXP WHERE ST_STAT = 'ACT' GROUP BY 1, 2) e ON e.ST_CD = a.ST_CD AND e.MJ = a.MJ" % (cm, SCH))
    else:                  # INSTALLED vs ALLOCATION: both from the same allocation row
        j = "SELECT ST_CD, MJ, ST_NM, RDC, DIVN, SUBD, COALESCE(IV, 0) IV, COALESCE(OV, 0) OV FROM a"
    grain = next(g for k, _t, _kd, g, _r in _levels(code) if k == key)
    if "FLR" in grain:     # the maj-cat's floor in the space plan, else its sub division's / division's main floor in the store
        j = ("SELECT q.*, COALESCE(p.FL, MODE(p.FL) OVER (PARTITION BY q.ST_CD, q.SUBD), MODE(p.FL) OVER (PARTITION BY q.ST_CD, q.DIVN),"
             " 'NOT IN SP') FLR FROM (%s) q LEFT JOIN (SELECT UPPER(TRIM(ST_CD)) SC, UPPER(TRIM(MAJ_CAT)) MC,"
             " MAX(IFF(UPPER(TRIM(FL)) IN ('NA', ''), NULL, TRIM(FL))) FL FROM %sV_PLN_LAYOUT WHERE MONTH_ID = %d GROUP BY 1, 2) p"
             " ON p.SC = q.ST_CD AND p.MC = UPPER(q.MJ)" % (j, SCH, int(cm)))
    j = "SELECT * FROM (%s) WHERE IV <> 0 OR OV <> 0" % j
    by = ["ST_CD"] + grain
    lvl = ("SELECT %s, MAX(ST_NM) ST_NM, MAX(RDC) RDC, SUM(IV) IV, SUM(OV) OV, COUNT(*) NMJ, SUM(IFF(ABS(IV - OV) > %d, 1, 0)) NGAP FROM j GROUP BY %s"
           % (", ".join(by), LIMIT, ", ".join(by)))
    # one store name on every tab: the allocation data's, else MRST's
    x = ("SELECT l.* EXCLUDE (ST_NM), COALESCE(n.NM, l.ST_NM) ST_NM, h.TER, h.ZN, h.CL FROM l"
         " LEFT JOIN (SELECT ST_CD, MAX(ST_NM) NM FROM a GROUP BY 1) n ON n.ST_CD = l.ST_CD"
         " LEFT JOIN (SELECT UPPER(TRIM(STORE_CODE)) SC, MAX(TERRITORY_CODE) TER, MAX(ZONE_CODE) ZN,"
         " MAX(CLUSTER_CODE) CL FROM %sV_STORE_HIERARCHY GROUP BY 1) h ON h.SC = l.ST_CD" % SCH)
    cols = _cols(code, grain)
    body = ", ".join("%s C%03d" % (e, i + 2) for i, (_n, _g, _f, e, _t) in enumerate(cols))
    tot = ", ".join((t or "NULL") + " C%03d" % (i + 2) for i, (_n, _g, _f, _e, t) in enumerate(cols))
    order = "TER NULLS LAST, CL, " + ", ".join(by)
    # C001 = S.NO. (TOTAL on the total row)
    return ("(WITH a AS (%s), j AS (%s), l AS (%s), x AS (%s),"
            " b AS (SELECT %s, ROW_NUMBER() OVER (ORDER BY %s) ROW_NO, TO_DATE(%s) AS_OF FROM x)"
            " SELECT TO_VARCHAR(ROW_NO) C001, b.* FROM b UNION ALL SELECT 'TOTAL', %s, 0 ROW_NO, TO_DATE(%s) AS_OF FROM x) t"
            % (a, j, lvl, x, body, order, day, tot, day))


class GapPack(sopchk.Pack):
    """sopchk.Pack over live queries: the report date = the allocation data's REPORT_DATE (picker = its dates)."""

    def _asof(self, d):
        d = (d or "").strip()
        if not d:
            return None
        try:
            time.strptime(d, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(422, "Bad date.")
        return d

    def _dates(self, uid):
        _n, raw = self._run("dates", "SELECT DISTINCT TO_VARCHAR(REPORT_DATE, 'YYYY-MM-DD') D FROM %s ORDER BY 1 DESC" % ALC, {},
                            [int(time.time() // sopchk.META_SECONDS)], 60, uid)
        return [r[0] for r in raw]

    def _meta(self, uid, d=None):
        hit = sopchk.Pack._MEM.get(("meta", self.code, d))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        sql = ("SELECT TO_VARCHAR(MAX(REPORT_DATE), 'DD-Mon-YYYY') TD, DAYNAME(MAX(REPORT_DATE)) DAY,"
               " TO_VARCHAR(MAX(REFRESHED_AT), 'DD-Mon-YYYY HH24:MI') BUILT,"
               " (SELECT MIN(SUBSTR(COLUMN_NAME, 3, 6)) FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE'"
               " AND TABLE_NAME = 'STMJ_EXP' AND COLUMN_NAME LIKE 'D!_______!_!_CURR!_FIX' ESCAPE '!') CM"
               " FROM %s%s" % (ALC, " WHERE REPORT_DATE = %(asof)s" if d else ""))
        names, raw = self._run("meta", sql, {"asof": d} if d else {},
                               [int(time.time() // sopchk.META_SECONDS), d or ""], 1, uid)
        r = dict(zip(names, raw[0])) if raw else {}
        if not r.get("TD"):
            raise HTTPException(404 if d else 503, "No allocation data for that date." if d else "The allocation data is not loaded yet.")
        out = ({"title": "%s — %s" % (self.tag, r["TD"]), "td": r["TD"], "day": r.get("DAY") or "", "cm": r.get("CM") or ""},
               r.get("BUILT") or "")
        sopchk.Pack._MEM[("meta", self.code, d)] = (time.time(), out)
        return out

    def _src(self, s, d):
        cm = self._meta(None)[0]["cm"] if REPORTS[self.code][5] else ""
        if REPORTS[self.code][5] and not cm:
            raise HTTPException(503, "The MRST (ST-MJ) table has not been built yet.")
        return _src(self.code, s["key"], d, cm)


PACKS = {}
for _code, (_page, _api, _folder, _title, _o, _c) in REPORTS.items():
    try:
        PACKS[_code] = GapPack(_code, _api, _page, _spec(_code), {"": _folder}, [], _title, tree="custom:retailplanning",
                               owner="RETAIL_OPS", exclusive=True)
    except Exception:  # noqa: BLE001 - never stops the app
        import logging
        logging.getLogger("pulse").exception("%s not loaded", _title)
routers = [p.router for p in PACKS.values()] or [APIRouter()]


def seed(cur):
    for p in PACKS.values():
        p.seed(cur)
