"""DOCUMENT COLLECTION TRACKER in the BGV TRACKER REPORT / GND GAP REPORT layout (15-Dec-2026, V65022: "DOCUMENT COLLECTION TRACKER
-FINAL - I want this report same like this, detailed only, not one liner" - the Excel DOUMENT COLLECTION TRACKER -FINAL.xlsx, sheet
DOC GAP REPORT): one page /document-collection-tracker, the shared Excel-style page (pulse/sopchk/app.js, sopchk.Pack), detailed
sheets only:

  SUMMARY   (the Excel's SUMMARY / DATE WISE SUMMARY: owner wise)     DOC GAP REPORT   (the Excel's DOC GAP REPORT, DOC GAP flag)
One library link (user, 15-Dec-2026: "both report excels have 2 sheets, summary and gap - I want a single report with these 2
tabs ... in Retail Support > DEPT STRUCTURE > 03-RETAIL HR"); the tabs of the page switch the data. The DOC GAP - CANDIDATE WISE
tab and the DOCUMENT COLLECTION TRACKER sub-folder were retired.

SUMMARY rows = every candidate's DOC stage (all owners, done ones included - DONE / TD / MTD need them), by OWNER NAME:
TOTAL, DONE (RECEIVED), PENDING, REJECTED, TD DONE (ACT today), MTD DONE (ACT this month), DONE %, PENDING > 7 DAYS.
DOC GAP REPORT rows = the candidates now at the DOC stage (the Excel's FINAL STATUS = DOC).

DATA: live from Snowflake, nothing built or scheduled - the recruitment tracker V2RETAIL.RETAIL_HUB.RC_CANDIDATES whose current
stage is 'doc' (the Excel's FINAL STATUS = DOC) + their RC_STAGES stage 'doc' row (OWNER, BGT_DATE, ACT_DATE, RESULT, REMARKS) +
RC_TAT (doc target days, 7).

AGEING = days from the DOC BGT date to its ACT date (done), or to today while still PENDING (blank for a rejection with no ACT
date - closed, not ageing). DOC GAP (same rule as the BGV report): the
documents are PENDING, or AGEING is beyond the doc TAT (7 days).
Not shown: CONTACT NUMBER (contacts left out, as on the BGV report), and the Excel's per-document checklist (ADDHAR CARD .. REFRENCE
NUMBER, DOC STATUS %, WORKNG DATE, BGV SEND DT) - the tracker in Snowflake does not hold it (RC_STAGES.DATA is empty).

Library: Reports > Retail Support > DEPT STRUCTURE > 03-RETAIL HR > Dashboard > DOCUMENT COLLECTION TRACKER (one link, opens SUMMARY).
Gate: reports.view."""
import time

from fastapi import APIRouter

from . import sopchk

PAGE = "/document-collection-tracker"
API = "/api/v1/document-collection-tracker"
RH = "V2RETAIL.RETAIL_HUB."
HEAD = {"bg": "#1F4E78", "fg": "#FFFFFF"}
FLAG_RULES = [["eq", "GAP", "bad"], ["eq", "OK", "good"]]
STATUS_RULES = [["eq", "PENDING", "warn"], ["eq", "REJECTED", "bad"], ["eq", "RECEIVED", "good"]]

_BASE = ("SELECT c.ID, NULLIF(UPPER(TRIM(c.ACCOUNTABLE)), '') AS ACCOUNTABLE, NULLIF(TRIM(c.LOC_CODE), '') AS LOC_CODE,"
         " NULLIF(TRIM(c.LOCATION), '') AS LOCATION, NULLIF(UPPER(TRIM(c.STATE)), '') AS STATE, c.NAME, NULLIF(TRIM(c.SOURCE), '') AS SOURCE,"
         " NULLIF(UPPER(TRIM(c.APPLIED_FOR)), '') AS APPLIED_FOR, NULLIF(UPPER(TRIM(c.SELECTED_FOR)), '') AS SELECTED_FOR,"
         " UPPER(c.CURRENT_STAGE) AS CUR_STAGE, UPPER(c.STATUS) AS CAND_STATUS, c.STATUS_REASON,"
         " NULLIF(UPPER(TRIM(s.OWNER)), '') AS OWNER, s.BGT_DATE, s.ACT_DATE, UPPER(s.RESULT) AS RESULT,"
         " COALESCE(NULLIF(TRIM(s.REMARKS), ''), s.REASON) AS DOC_REMARKS,"
         " DATEDIFF('day', s.BGT_DATE, COALESCE(s.ACT_DATE, IFF(UPPER(s.RESULT) = 'PENDING', CURRENT_DATE(), NULL))) AS AGING,"
         " COALESCE((SELECT MAX(DAYS) FROM " + RH + "RC_TAT WHERE STAGE = 'doc'), 7) AS TAT"
         " FROM " + RH + "RC_CANDIDATES c JOIN " + RH + "RC_STAGES s ON s.CANDIDATE_ID = c.ID AND s.STAGE = 'doc'"
         " WHERE LOWER(c.CURRENT_STAGE) = 'doc'")
_GAP = "(RESULT = 'PENDING' OR AGING > TAT)"
_ROWS = ("SELECT b.*, IFF(%s, 'GAP', 'OK') AS FLAG, ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(IFF(RESULT = 'PENDING', 'DOCS PENDING', NULL),"
         " IFF(AGING > TAT, 'BEYOND ' || TAT || ' DAYS', NULL)), ' + ') AS GAP_WHY FROM (%s) b" % (_GAP, _BASE))


def _c(name, fmt="text", groups=(), **kw):
    return dict({"groups": list(groups), "name": name, "fmt": fmt}, **HEAD, **kw)


# (header, expression, fmt, extra, band) - the Excel's DOC GAP REPORT columns, in its order
_COLS = [("ACCOUNTABLE", "ACCOUNTABLE", "text", {}, None), ("LOC.", "LOCATION", "text", {}, None), ("STATE", "STATE", "text", {}, None), ("APPLICANT NAME", "NAME", "text", {}, None),
         ("SOURCE", "SOURCE", "text", {}, None), ("APPLIED FOR", "APPLIED_FOR", "text", {}, None),
         ("SELECTED FOR", "SELECTED_FOR", "text", {}, None), ("FINAL STATUS", "CUR_STAGE", "text", {}, None),
         ("AGEING (DAYS)", "AGING", "num", {"rules": [["gt", 7, "bad"]]}, None),
         ("OWNER NAME", "OWNER", "text", {}, "DOCUMENT COLLECTION"),
         ("BGT DT", "TO_VARCHAR(BGT_DATE, 'DD-MM-YYYY')", "text", {}, "DOCUMENT COLLECTION"),
         ("ACT DT", "TO_VARCHAR(ACT_DATE, 'DD-MM-YYYY')", "text", {}, "DOCUMENT COLLECTION"),
         ("DOC STATUS", "RESULT", "text", {"rules": STATUS_RULES}, "DOCUMENT COLLECTION"),
         ("DOC GAP", "FLAG", "text", {"rules": FLAG_RULES}, "DOC GAP"), ("GAP REASON", "GAP_WHY", "text", {}, "DOC GAP"),
         ("CANDIDATE STATUS", "CAND_STATUS", "text", {}, None), ("REMARK", "DOC_REMARKS", "text", {}, None)]


def _columns(ol=()):
    cols = [_c("S.NO.")] + [_c(n, f, [g] if g else [], **kw) for n, _x, f, kw, g in _COLS]
    cols += [_c(n, f, g, omit=True, ol=True, **kw) for n, _x, f, g, kw in ol]
    for i, c in enumerate(cols):
        c["col"] = "C%03d" % (i + 1)
    return cols


def _sql(gap=False):
    sel = ", ".join("%s AS C%03d" % (x, i + 2) for i, (_n, x, _f, _k, _g) in enumerate(_COLS))
    order = "ORDER BY STATE NULLS LAST, BGT_DATE, NAME"
    return ("(WITH r AS (%s), q AS (SELECT * FROM r%s) SELECT ROW_NUMBER() OVER (%s) AS ROW_NO,"
            " TO_VARCHAR(ROW_NUMBER() OVER (%s)) AS C001, %s FROM q) dd" % (_ROWS, " WHERE FLAG = 'GAP'" if gap else "", order, order, sel))


# ---- SUMMARY: per document owner, over every DOC stage row
_ALL = ("SELECT COALESCE(NULLIF(UPPER(TRIM(s.OWNER)), ''), '(NO OWNER)') AS OWNER, UPPER(s.RESULT) AS RESULT, s.BGT_DATE, s.ACT_DATE,"
        " COALESCE((SELECT MAX(DAYS) FROM " + RH + "RC_TAT WHERE STAGE = 'doc'), 7) AS TAT"
        " FROM " + RH + "RC_STAGES s WHERE s.STAGE = 'doc'")
_SS = [("TOTAL", "TRUE", None), ("DONE", "RESULT = 'RECEIVED'", None), ("PENDING", "RESULT = 'PENDING'", None),
       ("REJECTED", "RESULT = 'REJECTED'", None)]
_SD = [("TD DONE", "RESULT = 'RECEIVED' AND ACT_DATE = CURRENT_DATE()"),
       ("MTD DONE", "RESULT = 'RECEIVED' AND ACT_DATE >= DATE_TRUNC('month', CURRENT_DATE())")]
_SP = "RESULT = 'PENDING' AND DATEDIFF('day', BGT_DATE, CURRENT_DATE()) > TAT"


# 31-Dec-2026: the SUMMARY counts every DOC stage, the GAP tab only the candidates still at it - so the one liner's chart clicks and
# filters read this hidden sheet: every DOC stage, the GAP tab's columns + the summary's owner and counts
_OL = ([("OWNER NAME", "COALESCE(OWNER, '(NO OWNER)')", "text", [], {})] +
       [(n, "IFF(%s, 1, 0)" % x, "num", ["DOC STATUS"], {}) for n, x, _r in _SS] +
       [(n, "IFF(%s, 1, 0)" % x, "num", ["DONE TD / MTD"], {}) for n, x in _SD] +
       [("PENDING > 7 DAYS", "IFF(%s, 1, 0)" % _SP, "num", ["DOC GAP"], {}),
        ("DONE %", "IFF(RESULT = 'RECEIVED', 1, 0)", "pct", [], {"agg": "avg"})])


def _stage_sql():
    base = _BASE.replace("RC_CANDIDATES c JOIN ", "RC_CANDIDATES c RIGHT JOIN ").replace(" WHERE LOWER(c.CURRENT_STAGE) = 'doc'", " WHERE s.STAGE = 'doc'")
    sel = ", ".join("%s AS C%03d" % (x, i + 2) for i, x in enumerate([c[1] for c in _COLS] + [c[1] for c in _OL]))
    return ("(WITH r AS (%s) SELECT ROW_NUMBER() OVER (ORDER BY BGT_DATE DESC NULLS LAST, NAME) AS ROW_NO, TO_VARCHAR(ROW_NO) AS C001, %s FROM r) ds"
            % (_ROWS.replace(_BASE, base), sel))


def _sum_columns():
    cols = [_c("S.NO"), _c("OWNER NAME")]
    cols += [_c(n, "num", ["DOC STATUS"]) for n, _x, _r in _SS]
    cols += [_c(n, "num", ["DONE TD / MTD"]) for n, _x in _SD]
    cols += [_c("PENDING > 7 DAYS", "num", ["DOC GAP"], rules=[["gt", 0, "bad"]])]
    cols += [_c("DONE %", "pct")]   # flat, not "sum": a ratio - TOTAL from SQL, never added up in SUB TOTAL
    for i, c in enumerate(cols):
        c["col"] = "C%03d" % (i + 1)
    # 16-Dec-2026 (V64150, Retail Support SUMMARY tabs: KPI tiles over the table - pulse/rsmp/rs-grid.js, from the TOTAL row)
    tiles = {"TOTAL": "DOC STAGES", "DONE": "DONE (RECEIVED)", "PENDING": "PENDING", "REJECTED": "REJECTED", "TD DONE": "TD DONE",
             "MTD DONE": "MTD DONE", "PENDING > 7 DAYS": "PENDING > 7 DAYS (GAP)", "DONE %": "DONE %"}
    for c in cols:
        if c["name"] in tiles:
            c["tile"] = tiles[c["name"]]
    return cols


def _sum_sql():
    meas = ["COUNT_IF(%s)" % x for _n, x, _r in _SS] + ["COUNT_IF(%s)" % x for _n, x in _SD] + ["COUNT_IF(%s)" % _SP,
            "COUNT_IF(RESULT = 'RECEIVED') / NULLIF(COUNT(*), 0)"]   # 16-Dec-2026: a fraction - the page shows pct x 100 (was 45 -> "4500.0%")
    mc = ", ".join("%s AS C%03d" % (m, i + 3) for i, m in enumerate(meas))
    return ("(WITH r AS (%s), u AS (SELECT ROW_NUMBER() OVER (ORDER BY OWNER = '(NO OWNER)', COUNT_IF(RESULT = 'PENDING') DESC,"
            " COUNT(*) DESC, OWNER) AS ROW_NO, OWNER AS C002, %s FROM r GROUP BY OWNER UNION ALL SELECT 0, NULL, %s FROM r)"
            " SELECT u.*, IFF(ROW_NO = 0, 'TOTAL', TO_VARCHAR(ROW_NO)) AS C001 FROM u) ds" % (_ALL, mc, mc))


RETIRED = ["docgx-detail", "docgx-gap-detail"]

SPEC = {
    "source": "Recruitment tracker (RETAIL_HUB RC_CANDIDATES + DOC stage) via Snowflake, live",
    "loaded_at": "",
    "sheets": [
        {"key": "SUMMARY", "sheet": "SUMMARY", "kind": "one", "title": "Document Collection Tracker - Summary (owner wise)",
         "link_title": "DOCUMENT COLLECTION TRACKER", "matrix": "gap", "mkind": "detail", "table": "", "depth": 2,
         "store_col": None, "rows": 500, "export": True, "drill": "STAGES", "columns": _sum_columns()},
        {"key": "GAP", "sheet": "DOC GAP REPORT", "kind": "detail", "nolink": True,
         "title": "DOC GAP Report - candidates at the DOC stage (GAP = documents PENDING or beyond 7 days)", "table": "", "depth": 2,
         "store_col": None, "rows": 5000, "export": True, "columns": _columns()},
        {"key": "STAGES", "sheet": "DOC STAGES", "kind": "detail", "nolink": True, "hidden": True, "book": False, "title": "Every DOC stage", "table": "",
         "depth": 2, "store_col": None, "rows": 20000, "export": True, "columns": _columns(_OL)},
    ],
}


class DocPack(sopchk.Pack):
    """sopchk.Pack over live queries (no PULSE tables): report date = today, loaded at = the stages' last update."""

    def _meta(self, uid, d=None):
        hit = sopchk.Pack._MEM.get(("meta", self.code, None))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        sql = ("select to_varchar(current_date(), 'DD-Mon-YYYY') TD, dayname(current_date()) DAY,"
               " to_varchar(convert_timezone('Asia/Kolkata', max(UPDATED_AT)), 'DD-Mon-YYYY HH24:MI') BUILT from %sRC_STAGES" % RH)
        names, raw = self._run("meta", sql, {}, [int(time.time() // sopchk.META_SECONDS)], 1, uid)
        r = dict(zip(names, raw[0])) if raw else {}
        out = ({"title": "%s — %s" % (self.tag, r.get("TD") or ""), "td": r.get("TD") or "", "day": r.get("DAY") or ""}, r.get("BUILT") or "")
        sopchk.Pack._MEM[("meta", self.code, None)] = (time.time(), out)
        return out

    def _src(self, s, d):
        return {"SUMMARY": _sum_sql, "STAGES": _stage_sql}.get(s["key"], _sql)()


try:
    DOC = DocPack("docgx", API, PAGE, SPEC, {"": "/DEPT STRUCTURE/03-RETAIL HR/Dashboard"}, [], "DOCUMENT COLLECTION TRACKER", exclusive=True,
                  tree="custom:retailsupport", new_folders=True, owner="HR", retire=("DEPT STRUCTURE/03-RETAIL HR/DOCUMENT COLLECTION TRACKER",))
    router = DOC.router
except Exception:  # noqa: BLE001 - never stops the app
    import logging
    logging.getLogger("pulse").exception("DOCUMENT COLLECTION TRACKER not loaded")
    DOC, router = None, APIRouter()


def seed(cur):
    # the retired links (the earlier detailed tabs), unlinked wherever filed - Pack.seed's "drop" skips a nested folder path
    cur.execute("delete from nav.item i using rpt.report r where i.report_id = r.id and r.code = any(%s)", (RETIRED,))
    if DOC:
        DOC.seed(cur)
