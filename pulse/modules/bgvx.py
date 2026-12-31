"""BGV TRACKER REPORT in the GND GAP REPORT layout (15-Dec-2026, V65022: "this is the gap report which I need under Retail Support >
DEPT STRUCTURE > 03-RETAIL HR, in this format" - the Excel BGV TRACKER REPORT.xlsx, sheet ROW = RECRUITMENT TRACKER PART-6 (BGV),
sheet SUMMARY = state x SM / ASM): one page /bgv-tracker-report with a tab per sheet, the shared Excel-style page
(pulse/sopchk/app.js, sopchk.Pack):

  SUMMARY   (the Excel's SUMMARY: state wise, SM / ASM)     GAP REPORT   (the Excel's ROW sheet, every candidate, BGV GAP flag)
One library link (user, 15-Dec-2026: "both report excels have 2 sheets, summary and gap - I want a single report with these 2
tabs ... in Retail Support > DEPT STRUCTURE > 03-RETAIL HR"); the tabs of the page switch the data. The earlier one liners
(STATE / ACCOUNTABLE / DESIGNATION WISE), the BGV GAP - CANDIDATE WISE tab and the BGV TRACKER REPORT sub-folder were retired.

DATA: live from Snowflake, nothing built or scheduled - the recruitment tracker V2RETAIL.RETAIL_HUB.RC_CANDIDATES (one row per
candidate) + RC_STAGES stage 'bgv' (BGT_DATE, ACT_DATE, RESULT, REMARKS) + RC_TAT (bgv target days, 7). Every candidate that
reached the BGV stage (one BGV row each). Read once per sheet and cached (sopchk.CACHE_SECONDS); the stages' last update keys it.

AGING = days from the BGV BGT date to its ACT date (done), or to today (still open). BGV GAP (user's rule, 15-Dec-2026): the BGV
is on HOLD or PENDING, or AGING is beyond the bgv TAT (7 days). Approved / exception approved / rejected within the TAT = OK.
No CONTACT NUMBER / EMAIL / RESUME (user: the folder is open to every user - leave the contacts out).

Library: Reports > Retail Support > DEPT STRUCTURE > 03-RETAIL HR > Dashboard > BGV TRACKER REPORT (one link, opens SUMMARY). Gate: reports.view."""
import time

from fastapi import APIRouter

from . import sopchk

PAGE = "/bgv-tracker-report"
API = "/api/v1/bgv-tracker-report"
RH = "V2RETAIL.RETAIL_HUB."
HEAD = {"bg": "#1F4E78", "fg": "#FFFFFF"}
FLAG_RULES = [["eq", "GAP", "bad"], ["eq", "OK", "good"]]
STATUS_RULES = [["eq", "HOLD", "warn"], ["eq", "PENDING", "warn"], ["eq", "REJECTED", "bad"], ["eq", "APPROVED", "good"],
                ["eq", "EXCEPTION APPROVED", "good"]]

# one row per candidate who reached BGV; G_* = the gap test (1 / 0)
_BASE = ("SELECT c.ID, c.CAND_NO, NULLIF(UPPER(TRIM(c.ACCOUNTABLE)), '') AS ACCOUNTABLE, NULLIF(TRIM(c.LOC_CODE), '') AS LOC_CODE,"
         " NULLIF(TRIM(c.LOCATION), '') AS LOCATION, NULLIF(UPPER(TRIM(c.STATE)), '') AS STATE, NULLIF(TRIM(c.SUB_DEPT), '') AS SUB_DEPT,"
         " NULLIF(TRIM(c.REQUISITION_BY), '') AS REQUISITION_BY, c.NAME, NULLIF(TRIM(c.SOURCE), '') AS SOURCE,"
         " NULLIF(UPPER(TRIM(c.APPLIED_FOR)), '') AS APPLIED_FOR, NULLIF(UPPER(TRIM(c.SELECTED_FOR)), '') AS SELECTED_FOR,"
         " UPPER(c.CURRENT_STAGE) AS CUR_STAGE, UPPER(c.STATUS) AS CAND_STATUS, c.STATUS_REASON,"
         " s.BGT_DATE, s.ACT_DATE, UPPER(s.RESULT) AS RESULT, COALESCE(NULLIF(TRIM(s.REMARKS), ''), s.REASON) AS BGV_REMARKS,"
         " DATEDIFF('day', s.BGT_DATE, COALESCE(s.ACT_DATE, CURRENT_DATE())) AS AGING,"
         " COALESCE((SELECT MAX(DAYS) FROM " + RH + "RC_TAT WHERE STAGE = 'bgv'), 7) AS TAT"
         " FROM " + RH + "RC_CANDIDATES c JOIN " + RH + "RC_STAGES s ON s.CANDIDATE_ID = c.ID AND s.STAGE = 'bgv'")
_GAP = "(RESULT IN ('HOLD', 'PENDING') OR AGING > TAT)"
_ROWS = ("SELECT b.*, IFF(%s, 'GAP', 'OK') AS FLAG, ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(IFF(RESULT IN ('HOLD', 'PENDING'), RESULT, NULL),"
         " IFF(AGING > TAT, 'BEYOND ' || TAT || ' DAYS', NULL)), ' + ') AS GAP_WHY FROM (%s) b" % (_GAP, _BASE))


def _c(name, fmt="text", groups=(), **kw):
    return dict({"groups": list(groups), "name": name, "fmt": fmt}, **HEAD, **kw)


# ---- the candidate sheets (BGV TRACKER / BGV GAP): the Excel's ROW sheet, contacts left out
_DET_COLS = [("S.NO.", None), ("ACCOUNTABLE", "ACCOUNTABLE"), ("LOC.CODE", "LOC_CODE"), ("LOC.", "LOCATION"), ("STATE", "STATE"),
             ("SUB-DEPT.", "SUB_DEPT"), ("REQUISITION GIVEN BY", "REQUISITION_BY"), ("APPLICANT NM", "NAME"), ("SOURCE", "SOURCE"),
             ("APPLIED FOR", "APPLIED_FOR"), ("SELECTED FOR", "SELECTED_FOR"), ("FINAL STATUS (PENDING)", "CUR_STAGE")]
_BGV_COLS = [("BGT", "TO_VARCHAR(BGT_DATE, 'DD-MM-YYYY')", "text", {}), ("ACT", "TO_VARCHAR(ACT_DATE, 'DD-MM-YYYY')", "text", {}),
             ("AGING", "AGING", "num", {"rules": [["gt", 7, "bad"]]}), ("STATUS", "RESULT", "text", {"rules": STATUS_RULES}),
             ("GAP", "BGV_REMARKS", "text", {})]
_END_COLS = [("BGV GAP", "FLAG", "text", {"rules": FLAG_RULES}, "BGV GAP"), ("GAP REASON", "GAP_WHY", "text", {}, "BGV GAP"),
             ("FINAL STATUS", "CAND_STATUS", "text", {}, None), ("REMARKS", "STATUS_REASON", "text", {}, None)]


def _det_columns():
    cols = [_c(n) for n, _x in _DET_COLS]
    cols += [_c(n, f, ["BGV"], **kw) for n, _x, f, kw in _BGV_COLS]
    cols += [_c(n, f, [g] if g else [], **kw) for n, _x, f, kw, g in _END_COLS]
    cols += [_c(n, f, g, omit=True, ol=True) for n, _x, f, g in _OL_COLS]
    for i, c in enumerate(cols):
        c["col"] = "C%03d" % (i + 1)
    return cols


def _det_sql(gap=False):
    exprs = [x for _n, x in _DET_COLS[1:]] + [x for _n, x, _f, _k in _BGV_COLS] + [x for _n, x, _f, _k, _g in _END_COLS] + [x for _n, x, _f, _g in _OL_COLS]
    sel = ", ".join("%s AS C%03d" % (x, i + 2) for i, x in enumerate(exprs))
    return ("(WITH r AS (%s), q AS (SELECT * FROM r%s) SELECT ROW_NUMBER() OVER (ORDER BY STATE NULLS LAST, BGT_DATE, NAME) AS ROW_NO,"
            " TO_VARCHAR(ROW_NUMBER() OVER (ORDER BY STATE NULLS LAST, BGT_DATE, NAME)) AS C001, %s FROM q) bd"
            % (_ROWS, " WHERE FLAG = 'GAP'" if gap else "", sel))

# ---- SUMMARY: per state, the gap candidates by designation (the Excel's SM / ASM) + every BGV candidate by status
_SG = [("SM", "FLAG = 'GAP' AND SELECTED_FOR = 'SM'"), ("ASM", "FLAG = 'GAP' AND SELECTED_FOR = 'ASM'"),
       ("OTHER", "FLAG = 'GAP' AND COALESCE(SELECTED_FOR, '') NOT IN ('SM', 'ASM')"), ("TOTAL GAP", "FLAG = 'GAP'")]
_SA = [("TOTAL", "TRUE"), ("APPROVED", "RESULT IN ('APPROVED', 'EXCEPTION APPROVED')"), ("REJECTED", "RESULT = 'REJECTED'"),
       ("HOLD", "RESULT = 'HOLD'"), ("PENDING", "RESULT = 'PENDING'")]


# 31-Dec-2026: the SUMMARY's state and counts on each candidate, hidden: the one liner's chart clicks and filters count these rows
_OL_COLS = ([("STATE", "COALESCE(STATE, '(BLANK)')", "text", [])] +
            [(n, "IFF(%s, 1, 0)" % x, "num", ["BGV GAP CANDIDATES"]) for n, x in _SG] +
            [(n, "IFF(%s, 1, 0)" % x, "num", ["ALL BGV CANDIDATES"]) for n, x in _SA])


def _sum_columns():
    cols = [_c("S.NO"), _c("STATE")]
    cols += [_c(n, "num", ["BGV GAP CANDIDATES"], rules=[["gt", 0, "bad"]] if n == "TOTAL GAP" else []) for n, _x in _SG]
    cols += [_c(n, "num", ["ALL BGV CANDIDATES"]) for n, _x in _SA]
    for i, c in enumerate(cols):
        c["col"] = "C%03d" % (i + 1)
    # 16-Dec-2026 (V64150, Retail Support SUMMARY tabs: KPI tiles over the table - pulse/rsmp/rs-grid.js, from the TOTAL row)
    tiles = {("BGV GAP CANDIDATES", "TOTAL GAP"): "BGV GAP", ("BGV GAP CANDIDATES", "SM"): "GAP · SM",
             ("BGV GAP CANDIDATES", "ASM"): "GAP · ASM", ("ALL BGV CANDIDATES", "TOTAL"): "BGV CANDIDATES",
             ("ALL BGV CANDIDATES", "APPROVED"): "APPROVED", ("ALL BGV CANDIDATES", "REJECTED"): "REJECTED",
             ("ALL BGV CANDIDATES", "HOLD"): "HOLD", ("ALL BGV CANDIDATES", "PENDING"): "PENDING"}
    for c in cols:
        k = ((c["groups"] or [""])[0], c["name"])
        if k in tiles:
            c["tile"] = tiles[k]
    return cols


def _sum_sql():
    mc = ", ".join("COUNT_IF(%s) AS C%03d" % (x, i + 3) for i, (_n, x) in enumerate(_SG + _SA))
    return ("(WITH r AS (%s), u AS (SELECT ROW_NUMBER() OVER (ORDER BY STATE IS NULL, COUNT_IF(FLAG = 'GAP') DESC, COUNT(*) DESC, STATE)"
            " AS ROW_NO, COALESCE(STATE, '(BLANK)') AS C002, %s FROM r GROUP BY STATE UNION ALL SELECT 0, NULL, %s FROM r)"
            " SELECT u.*, IFF(ROW_NO = 0, 'TOTAL', TO_VARCHAR(ROW_NO)) AS C001 FROM u) bs" % (_ROWS, mc, mc))


RETIRED = ["bgvx-state", "bgvx-accountable", "bgvx-designation", "bgvx-detail", "bgvx-gap-detail"]

SPEC = {
    "source": "Recruitment tracker (RETAIL_HUB RC_CANDIDATES + BGV stage) via Snowflake, live",
    "loaded_at": "",
    "sheets": [
        {"key": "SUMMARY", "sheet": "SUMMARY", "kind": "one", "title": "BGV Tracker - Summary (state wise)",
         "link_title": "BGV TRACKER REPORT", "matrix": "gap", "mkind": "detail", "table": "", "depth": 2,
         "store_col": None, "rows": 500, "export": True, "columns": _sum_columns()},
        {"key": "GAP", "sheet": "GAP REPORT", "kind": "detail", "nolink": True,
         "title": "BGV GAP Report - candidate wise (GAP = BGV on HOLD / PENDING or beyond 7 days)", "table": "", "depth": 2,
         "store_col": None, "rows": 5000, "export": True, "columns": _det_columns()},
    ],
}


class BgvPack(sopchk.Pack):
    """sopchk.Pack over live queries (no PULSE tables): report date = today, loaded at = the BGV stages' last update."""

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
        return _sum_sql() if s["key"] == "SUMMARY" else _det_sql()


try:
    BGV = BgvPack("bgvx", API, PAGE, SPEC, {"": "/DEPT STRUCTURE/03-RETAIL HR/Dashboard"}, [], "BGV TRACKER REPORT", exclusive=True,
                  tree="custom:retailsupport", new_folders=True, owner="HR", retire=("DEPT STRUCTURE/03-RETAIL HR/BGV TRACKER REPORT",))
    router = BGV.router
except Exception:  # noqa: BLE001 - never stops the app
    import logging
    logging.getLogger("pulse").exception("BGV TRACKER REPORT not loaded")
    BGV, router = None, APIRouter()


def seed(cur):
    # the retired links (earlier one liners / detailed tabs), unlinked wherever filed - Pack.seed's "drop" skips a nested folder path
    cur.execute("delete from nav.item i using rpt.report r where i.report_id = r.id and r.code = any(%s)", (RETIRED,))
    if BGV:
        BGV.seed(cur)
