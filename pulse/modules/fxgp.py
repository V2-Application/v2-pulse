"""PAN-INDIA INST VS BGT FIX (21-Dec-2026): the workbook
\\\\retail\\03-RETAIL PLANNING\\00-PAN INDIA\\03-GAP-REPORTS\\2026-12\\1.01-LAYOUT-INSTALLED VS BGT FIX\\
ST INSTALLED VS PLANNED FIXTURE GAP_2026-12-21.xlsx - its 5 sheets (00- ST_ONELINER, 01- ST_DIV, 02- ST_FLR_SUB-DIV, 03- ST_FLR,
04- ST_MAJCAT) with the same columns and grouped headers - in the SOP Checklist page (/pan-india-inst-vs-bgt-fix), plus a GAP
version of each sheet (only the rows in the gap).

Library: Retail Planning > PLANNING > LAYOUT > PAN-INDIA INST VS BGT FIX (sheets One liner / Detailed, GAP sheets in the Gap section).

Data: live from MRST, no table of its own:
- CURRENT GND (= PURCHASE) = PULSE.STMJ_EXP D_<report month>__CURR_FIX per store x maj-cat, ACT stores (as the workbook: 450 stores)
- ALLOCATION = STMJ_EXP L_<report month + 2>__GANDOLA (user, 21-Dec-2026: "MRST next-month GANDOLA"; Dec-2026 -> Feb-2027)
- FL / ST FL FIX = DFS's space plan PULSE.V_PLN_LAYOUT of the report month: each maj-cat's floor, each floor's installed fixtures
- ZONE / REGION / CLUSTER = the workbook's territory / zonal head / cluster, from PULSE.V_STORE_HIERARCHY; OP_DATE = V_MST_STORE
- BS-FIX and C-ART-FIX are blank for now (user, 21-Dec-2026: no MRST source), so FRESH-FIX = CURRENT GND
The report month is STMJ_EXP's first D_<yyyymm>__CURR_FIX month. GAP = a DIFF-FIX beyond +/-20, as the workbook's GAP columns."""
import time

from fastapi import APIRouter

from . import sopchk

PAGE = "/pan-india-inst-vs-bgt-fix"
API = "/api/v1/pan-india-inst-vs-bgt-fix"
SCH = "V2RETAIL.PULSE."
FOLDER = "/PLANNING/LAYOUT/PAN-INDIA INST VS BGT FIX"
LIMIT = 20   # the workbook's GAP: IF(OR(x>20,x<-20),"GAP","")

NAVY, ORANGE = ("#1F4E78", "#FFFFFF"), ("#FFC000", "#000000")
PART_A = "PART_A_(PRODUCTION)"
FB, CG, DF, GP = "FIX BREAKUP-AS PER STOCK", "CURRENT GND", "DIFF-FIX", "GAP"


def _c(name, row, tot=None, group=None, fmt="num", color=NAVY):
    return {"name": name, "row": row, "tot": tot, "groups": [group] if group else [], "fmt": fmt, "bg": color[0], "fg": color[1]}


def _sum(x):
    return "ROUND(SUM(%s), 2)" % x


def _flag(x):
    return "IFF(ABS(%s) > %d, 'GAP', '')" % (x, LIMIT)


def _store(link=False):
    """ST_CD .. OP_DATE (PART_A_(PRODUCTION)); the floor sheet's LAYOUT- BLANK / WORKING links (file-share paths) are left out."""
    return [_c("ST_CD", "ST_CD", group=PART_A, fmt="text"), _c("STORE", "ST_NM", group=PART_A, fmt="text"),
            _c("ZONE", "TER", group=PART_A, fmt="text"), _c("REGION", "ZM", group=PART_A, fmt="text"),
            _c("CLUSTER", "CL", group=PART_A, fmt="text"), _c("ST\nSTAT", "STAT", group=PART_A, fmt="text"),
            _c("OP_DATE", "TO_VARCHAR(OPD, 'DD-Mon-YYYY')", group=PART_A, fmt="text")]


def _measures(gnd_head, pct_bs, pct_ca, diff1, diff1_row, flags=False):
    """FIX BREAKUP-AS PER STOCK, CURRENT GND (PURCHASE / ALLOCATION), DIFF-FIX and (one liner, floor) GAP, as the workbook."""
    out = ([_c("CURRENT GND", "ROUND(G, 2)", _sum("G"), FB)] if gnd_head else []) + [
        _c("FRESH-FIX", "ROUND(IFF(G > 0, G, 0), 2)", "ROUND(SUM(IFF(G > 0, G, 0)), 2)", FB),
        _c("BS- FIX", "NULL", None, FB), _c(pct_bs, "NULL", None, FB, "pct"),
        _c("C-ART-FIX", "NULL", None, FB), _c(pct_ca, "NULL", None, FB, "pct"),
        _c("PURCHASE", "ROUND(G, 2)", _sum("G"), CG), _c("ALLOCATION", "ROUND(A, 2)", _sum("A"), CG),
        _c(diff1, "ROUND(%s, 2)" % diff1_row, _sum(diff1_row), DF, color=ORANGE),
        _c("PLANNED VS ALLOCATION FIX GAP", "ROUND(G - A, 2)", _sum("G - A"), DF, color=ORANGE)]
    if flags:
        out += [_c("INSTALLED VS PLANNED FIX GAP", _flag(diff1_row), None, GP, "text", ORANGE),
                _c("PLANNED VS ALLOCATION FIX GAP", _flag("G - A"), None, GP, "text", ORANGE)]
    return out


ST_ATTR = "ST_CD, ANY_VALUE(ST_NM) ST_NM, ANY_VALUE(TER) TER, ANY_VALUE(ZM) ZM, ANY_VALUE(CL) CL, ANY_VALUE(STAT) STAT, ANY_VALUE(OPD) OPD"
ORDER = "TER = 'NOT IN HIERARCHY', TER, CL, ST_CD"

# key, sheet, kind, title, rows (size class), grain query over b, order, columns, GAP condition over the grain
SHEETS = [
    ("ONE", "00- ST_ONELINER", "one", "INSTALLED VS PLANNED GND GAP", 500,
     "SELECT %s, MAX(SI) SI, SUM(G) G, SUM(A) A FROM b GROUP BY ST_CD" % ST_ATTR, ORDER,
     _store() + [_c("ST FIX", "SI", _sum("SI"))] + _measures(True, "BS FIX CONT%", "TTL C-ART CONTB%", "INSTALLED VS PLANNED FIX GAP", "SI - G", True),
     "ABS(SI - G) > %d OR ABS(G - A) > %d" % (LIMIT, LIMIT)),
    ("DIV", "01- ST_DIV", "detail", "INSTALLED VS PLANNED GND GAP DIV WISE", 10000,
     "SELECT %s, DIV, MAX(SG) SG, SUM(G) G, SUM(A) A FROM b GROUP BY ST_CD, DIV" % ST_ATTR, ORDER + ", DIV",
     _store() + [_c("COMBI", "ST_CD || DIV", fmt="text"), _c("ST FIX", "ROUND(SG, 2)"), _c("DIV", "DIV", fmt="text"),
                 _c("CURRENT GND", "ROUND(G, 2)", _sum("G"))] + _measures(False, "BS FIX CONT%", "C ART FIX CONT%", "PURCHASE VS INSTALLED FIX GAP", "G - G"),
     "ABS(G - A) > %d" % LIMIT),
    ("FLSD", "02- ST_FLR_SUB-DIV", "detail", "INSTALLED VS PLANNED GND GAP SUB DIV FLR WISE", 300000,
     "SELECT %s, FL, DIV, SUB_DIV, MAX(SG) SG, MAX(INST) INST, SUM(G) G, SUM(A) A FROM b GROUP BY ST_CD, FL, DIV, SUB_DIV" % ST_ATTR,
     ORDER + ", TRY_TO_NUMBER(FL) NULLS LAST, FL, DIV, SUB_DIV",
     _store() + [_c("COMBI", "ST_CD || SUB_DIV", fmt="text"), _c("ST FIX", "ROUND(SG, 2)"), _c("ST FL FIX", "INST"),
                 _c("FLR", "FL", fmt="text"), _c("DIV", "DIV", fmt="text"), _c("SUB- DIV", "SUB_DIV", fmt="text"),
                 _c("CURRENT GND", "ROUND(G, 2)", _sum("G"))] + _measures(False, "BS FIX CONT%", "C ART FIX CONT%", "PURCHASE VS INSTALLED FIX GAP", "G - G"),
     "ABS(G - A) > %d" % LIMIT),
    ("FLR", "03- ST_FLR", "detail", "INSTALLED VS PLANNED GND GAP FLR WISE", 2000,
     "SELECT %s, FL, MAX(SI) SI, MAX(INST) INST, SUM(G) G, SUM(A) A FROM b WHERE FL IS NOT NULL GROUP BY ST_CD, FL" % ST_ATTR,
     ORDER + ", TRY_TO_NUMBER(FL) NULLS LAST, FL",
     _store() + [_c("COMBI", "ST_CD || FL", fmt="text"), _c("ST FIX", "SI"), _c("ST FL FIX", "INST", _sum("INST")), _c("FL", "FL", fmt="text"),
                 _c("CURRENT GND", "ROUND(G, 2)", _sum("G"))] + _measures(False, "BS FIX CONT%", "C ART FIX CONT%", "INSTALLED VS PLANNED FIX GAP", "INST - G", True),
     "ABS(INST - G) > %d OR ABS(G - A) > %d" % (LIMIT, LIMIT)),
    ("MJ", "04- ST_MAJCAT", "detail", "INSTALLED VS PLANNED GND GAP MAJ CAT WISE", 300000,
     "SELECT * FROM b WHERE G <> 0 OR A <> 0", ORDER + ", TRY_TO_NUMBER(FL) NULLS LAST, FL, DIV, SUB_DIV, MAJ_CAT",
     _store() + [_c("ST_CD & DIV", "ST_CD || DIV", group="COMBI", fmt="text"), _c("ST_CD & SUB- DIV", "ST_CD || SUB_DIV", group="COMBI", fmt="text"),
                 _c("ST_CD & MAJCAT", "ST_CD || MAJ_CAT", group="COMBI", fmt="text"), _c("ST_CD & FLR", "ST_CD || COALESCE(FL, '')", group="COMBI", fmt="text"),
                 _c("ST FIX", "ROUND(SG, 2)"), _c("ST FL FIX", "INST"), _c("FL", "FL", fmt="text"), _c("SSN", "SSN", fmt="text"),
                 _c("DIV", "DIV", fmt="text"), _c("SUB- DIV", "SUB_DIV", fmt="text"), _c("MAJCAT", "MAJ_CAT", fmt="text"),
                 _c("CURRENT GND", "ROUND(G, 2)", _sum("G"))] + _measures(False, "BS- FIX%", "TTL C-ART CONTB%", "PURCHASE VS INSTALLED FIX GAP", "G - G"),
     "ABS(G - A) > %d" % LIMIT),
]


def _cols(cols):
    return [dict(c, col="C%03d" % (i + 2)) for i, c in enumerate(cols)]


def _spec():
    sheets = []
    for key, sheet, kind, title, rows, _g, _o, cols, cond in SHEETS:
        cc = [{"col": "C001", "groups": [], "name": "S.NO", "fmt": "text", "bg": NAVY[0], "fg": NAVY[1]}] + [
            {k: c[k] for k in ("col", "groups", "name", "fmt", "bg", "fg")} for c in _cols(cols)]
        base = {"kind": kind, "table": "", "depth": 2, "store_col": "C002", "export": True, "columns": cc}
        sheets.append(dict(base, key=key, sheet=sheet, title=title, rows=rows, link_title="%s · %s" % (sheet, title)))
        gt = "%s - GAP (beyond +/-%d)" % (title, LIMIT)
        sheets.append(dict(base, key="GAP_" + key, sheet="GAP - " + sheet, group="GAP", matrix="gap", rows=rows, title=gt,
                           link_title="GAP - %s · %s" % (sheet, gt)))
    return {"source": "MRST (ST-MJ table) + DFS space plan via Snowflake, live", "loaded_at": "", "sheets": sheets}


SPEC = _spec()


def _ym(ym, add):
    y, m = divmod(int(ym[:4]) * 12 + int(ym[4:]) - 1 + add, 12)
    return "%04d%02d" % (y, m + 1)


def _base(cm):
    """b: one row per ACT store x maj-cat of MRST, with its floor, the floor's installed fixtures, the store's totals and hierarchy."""
    am = _ym(cm, 2)
    lay = "%sV_PLN_LAYOUT WHERE MONTH_ID = %d AND NULLIF(TRIM(FL), '') IS NOT NULL AND UPPER(TRIM(FL)) <> 'NA'" % (SCH, int(cm))
    return (
        "WITH lf AS (SELECT TRIM(ST_CD) ST, TRIM(MAJ_CAT) MC, MAX(TRIM(FL)) FL FROM %s GROUP BY 1, 2),"
        " fi AS (SELECT TRIM(ST_CD) ST, TRIM(FL) FL, MAX(INSTALLED_FIX) INST FROM %s GROUP BY 1, 2),"
        " h AS (SELECT hh.STORE_CODE ST, hh.TERRITORY_CODE TER, e.NM ZM, hh.CLUSTER_CODE CL, s.OPEN_DATE OPD FROM %sV_STORE_HIERARCHY hh"
        " LEFT JOIN (SELECT UPPER(TRIM(E_CODE)) EC, ANY_VALUE(NAME) NM FROM %sV_HR_EMPLOYEE_MASTER GROUP BY 1) e ON e.EC = hh.ZONE_HEAD_ECODE"
        " LEFT JOIN %sV_MST_STORE s ON s.STORE_CODE = hh.STORE_CODE QUALIFY ROW_NUMBER() OVER (PARTITION BY hh.STORE_CODE ORDER BY s.OPEN_DATE) = 1),"
        " m AS (SELECT TRIM(t.ST_CD) ST_CD, t.ST_NM, t.OLD_NEW STAT, t.SSN, t.DIV, t.SUB_DIV, t.MAJ_CAT,"
        " COALESCE(t.D_%s__CURR_FIX, 0) G, COALESCE(t.L_%s__GANDOLA, 0) A, lf.FL, fi.INST,"
        " COALESCE(h.TER, 'NOT IN HIERARCHY') TER, h.ZM, h.CL, h.OPD FROM %sSTMJ_EXP t"
        " LEFT JOIN lf ON lf.ST = TRIM(t.ST_CD) AND lf.MC = TRIM(t.MAJ_CAT) LEFT JOIN fi ON fi.ST = lf.ST AND fi.FL = lf.FL"
        " LEFT JOIN h ON h.ST = TRIM(t.ST_CD) WHERE t.ST_STAT = 'ACT'),"
        " si AS (SELECT ST_CD, SUM(INST) SI FROM (SELECT DISTINCT ST_CD, FL, INST FROM m WHERE FL IS NOT NULL) GROUP BY 1),"
        " b AS (SELECT m.*, SUM(m.G) OVER (PARTITION BY m.ST_CD) SG, si.SI FROM m LEFT JOIN si ON si.ST_CD = m.ST_CD)"
        % (lay, lay, SCH, SCH, SCH, cm, am, SCH))


def _sql(cm, key):
    gap = key.startswith("GAP_")
    _k, _s, _kd, _t, _r, grain, order, cols, cond = next(x for x in SHEETS if x[0] == key.replace("GAP_", "", 1))
    cols = _cols(cols)
    body = "SELECT ROW_NUMBER() OVER (ORDER BY %s) ROW_NO, %s FROM g%s" % (
        order, ", ".join("%s AS %s" % (c["row"], c["col"]) for c in cols), (" WHERE " + cond) if gap else "")
    tot = "SELECT 0, %s FROM g%s" % (", ".join("%s" % (c["tot"] or "NULL") for c in cols), (" WHERE " + cond) if gap else "")
    return ("(%s, g AS (%s), u AS (%s UNION ALL %s) SELECT u.*, IFF(ROW_NO = 0, 'TOTAL', TO_VARCHAR(ROW_NO)) AS C001 FROM u) fx"
            % (_base(cm), grain, body, tot))


class FxPack(sopchk.Pack):
    """sopchk.Pack over live MRST queries: the report month from STMJ_EXP's columns, 'loaded at' = its last build."""

    def _month(self, uid):
        return self._meta(uid)[0]["cm"]

    def _meta(self, uid, d=None):
        hit = sopchk.Pack._MEM.get(("meta", self.code, None))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        sql = ("SELECT MIN(SUBSTR(COLUMN_NAME, 3, 6)) CM, (SELECT TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', LAST_ALTERED), 'DD-Mon-YYYY HH24:MI')"
               " FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'PULSE' AND TABLE_NAME = 'STMJ_EXP') BUILT"
               " FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE' AND TABLE_NAME = 'STMJ_EXP'"
               " AND COLUMN_NAME LIKE 'D!_______!_!_CURR!_FIX' ESCAPE '!'")
        names, raw = self._run("meta", sql, {}, [int(time.time() // sopchk.META_SECONDS)], 1, uid)
        r = dict(zip(names, raw[0])) if raw else {}
        if not r.get("CM"):
            raise sopchk.HTTPException(503, "The MRST (ST-MJ) table has not been built yet.")
        built = r.get("BUILT") or ""
        td = built[:11] or time.strftime("%d-%b-%Y")
        try:
            day = time.strftime("%A", time.strptime(td, "%d-%b-%Y"))
        except ValueError:
            day = ""
        out = ({"title": "%s — %s" % (self.tag, td), "td": td, "day": day, "cm": r["CM"]}, built)
        sopchk.Pack._MEM[("meta", self.code, None)] = (time.time(), out)
        return out

    def _src(self, s, d):
        return _sql(self._month(None), s["key"])


try:
    FXGP = FxPack("fxgp", API, PAGE, SPEC, {"": FOLDER, "GAP": FOLDER}, [], "PAN-INDIA INST VS BGT FIX",
                  tree="custom:retailplanning", new_folders=True, owner="RETAIL_OPS", exclusive=True)
    router = FXGP.router
except Exception:  # noqa: BLE001 - never stops the app
    import logging
    logging.getLogger("pulse").exception("PAN-INDIA INST VS BGT FIX not loaded")
    FXGP, router = None, APIRouter()


def seed(cur):
    if FXGP:
        FXGP.seed(cur)
