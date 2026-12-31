"""RETAIL RECRUITMENT TRACKER in the Retail Operations report design (15-Dec-2026, user: Retail Support reports in the Retail Ops design):
the page /retail-recruitment-tracker, one tab per sheet of the Excel as the MIS trees had them, on the HR Dashboard One Liner page
(rs_live.LivePack: Dashboard / Table, Excel-coloured grouped headers, column filters, SUB TOTAL, export).

  SUMMARY   SUMMARY-RPT              one liner: PARTICULAR (current stage, pipeline order) x PENDING / TO BE JOINED <this month> <next month>
  PENDING   PENDING                  detailed: one row per candidate in process, the Excel's columns and blocks
  DONE      DONE - JOINED & BACKOUT  detailed
  HOLD      HOLD                     detailed
  REJECTED  REJECTED                 detailed

HR RECRUITMENT DASHBOARD (one row per STATE, SM & ASM vacant seats + the stage counts TD / MTD) is a report of its own since 16-Dec-2026
(V64150: "separate the HR RECRUITMENT DASHBOARD as new report, remove it from the recruitment tracker"): the page /hr-recruitment-dashboard
(DASH_PACK below), same design and data; the tracker's old ?sheet=DASH link is sent there (app.py).

DATA and rules: the MIS explorers' (mis_hr_recruit_explorers.py: RETAIL_HUB.RC_CANDIDATES + RC_STAGES, HR_SEAT_MASTER), read live through
their reader, so both show the same numbers. The old pages /mis/hr-recruit?rpt=... stay as they are.
ACCESS: HR, EXEC and PLATFORM only (candidate CTCs; app.py includes the router with hr_only)."""
import re

from . import mis_hr_recruit_explorers as rc
from .rs_live import LivePack, nat, ol_col, with_ol

PAGE = "/retail-recruitment-tracker"
API = "/api/v1/retail-recruitment-tracker"
TAG = "Retail Recruitment Tracker"

# the tracker's own colours (rc.HEAD*): blocks light blue, score cards yellow, CTC green; the row labels as the library's one liners
_BLUE, _YEL, _GRN, _DIM = "#DDEBF7", "#FFFF00", "#92D050", "#FFF2CC"
_DATE = re.compile(r"(_BGT|_ACT|_DT|STATUS_ON|JOINED_ON)$")


def _bg(band):
    band = band or ""
    return _YEL if "SCORE CARD" in band else _GRN if band.startswith("APPLICANT DETAIL - CTC") else _BLUE


def _detail_cols(spec):
    """A candidate sheet's columns in the Excel's order: text / date columns and the per-candidate figures (AGEING, CTCs, scores)."""
    cols, seen = [], set()
    for x in spec.items:
        if x[0] == "d":
            c, lab, band = x[1], x[2], x[3]
            fmt = "date" if _DATE.search(c) else "text"
        else:
            m, band = x[1], x[2]
            c, lab, fmt = m["col"], m["label"], "num"
        if (c, band) in seen:   # V2 OFFERED is in two blocks of the Excel, one column each
            continue
        seen.add((c, band))
        g = [band] if band else []
        cols.append({"col": c, "groups": g, "name": lab, "fmt": fmt, "bg": _bg(band), "gbg": [_bg(band)] * len(g)})
    return cols


def _src(code):
    where = " OR ".join("STATUS = '%s'" % v for v in rc._STATUS[code])
    return "(SELECT * FROM %s WHERE %s) rcx" % (rc.SRC, where)


def _detail_sql(code, cols):
    sel = sorted({c["col"] for c in cols})
    return "SELECT %s FROM %s ORDER BY STAGE_SEQ, FINAL_STATUS, %s, %s, CAND_NO" % (", ".join(sel), _src(code), nat("STATE"), nat("LOCATION"))


# ---- SUMMARY-RPT: PARTICULAR / PENDING / TO BE JOINED <M0> <M1> / REMARKS, a TOTAL row first
SUMMARY_COLS = [
    {"col": "PARTICULAR", "groups": [], "name": "PARTICULAR", "fmt": "text", "bg": _DIM},
    {"col": "PENDING", "groups": [], "name": "PENDING", "fmt": "num", "bg": _BLUE, "sum": True},   # "sum": a flat measure in SUB TOTAL
    {"col": "JOIN_M0", "groups": ["TO BE JOINED"], "name": "{M0}", "fmt": "num", "bg": _BLUE, "gbg": [_BLUE]},
    {"col": "JOIN_M1", "groups": ["TO BE JOINED"], "name": "{M1}", "fmt": "num", "bg": _BLUE, "gbg": [_BLUE]},
    {"col": "REMARKS", "groups": [], "name": "REMARKS", "fmt": "text", "bg": _BLUE},
]


def _summary_sql():
    agg = "SUM(CANDS) AS PENDING, SUM(JOIN_M0) AS JOIN_M0, SUM(JOIN_M1) AS JOIN_M1, NULL::STRING AS REMARKS"
    return ("WITH rsb AS (SELECT * FROM %s) SELECT '00' AS SEQ, 'TOTAL' AS PARTICULAR, %s FROM rsb "
            "UNION ALL SELECT STAGE_SEQ, FINAL_STATUS, %s FROM rsb GROUP BY STAGE_SEQ, FINAL_STATUS ORDER BY SEQ, PARTICULAR"
            % (_src("rc-summary"), agg, agg))


# ---- HR RECRUITMENT DASHBOARD: STATE x the sheet's blocks ("<block> / <group>" -> two header rows), a TOTAL row first
_DSPEC = rc.SPECS["rc-dash"]


def _dash_cols():
    cols = [{"col": "STATE", "groups": [], "name": "STATE", "fmt": "text", "bg": _DIM}]
    for m in _DSPEC.measures:
        g = (m["band"] or "").split(" / ") if m["band"] else []
        cols.append({"col": m["id"].upper(), "groups": g, "name": m["label"], "fmt": "num", "bg": _BLUE, "gbg": [_BLUE] * len(g), "sum": True})
    return cols


def _dash_sql():
    agg = ", ".join("%s AS %s" % (m["sql"], m["id"].upper()) for m in _DSPEC.measures)
    return ("SELECT * FROM (WITH rsb AS (SELECT * FROM %s) SELECT 0 AS SEQ, 'TOTAL' AS STATE, %s FROM rsb "
            "UNION ALL SELECT 1, STATE, %s FROM rsb GROUP BY STATE) ORDER BY SEQ, %s" % (_DSPEC.src, agg, agg, nat("STATE")))


DETAIL = [("PENDING", "rc-pending"), ("DONE", "rc-done"), ("HOLD", "rc-hold"), ("REJECTED", "rc-rejected")]


def _spec():
    sheets = [{"key": "SUMMARY", "sheet": "SUMMARY-RPT", "kind": "one", "title": TAG + " - Summary", "depth": 2, "store_col": None,
               "rows": 50, "export": True, "columns": SUMMARY_COLS}]
    for key, code in DETAIL:
        s = rc.SPECS[code]
        sheets.append({"key": key, "sheet": s.sheet, "kind": "detail", "title": "%s - %s" % (TAG, s.title), "depth": 2, "store_col": None,
                       "rows": 5000, "export": True, "columns": _detail_cols(s)})
    return {"source": _SOURCE + ". TO BE JOINED month = revised, else actual, else BGT date of pre-joining; TD = today (IST), "
                      "MTD = this month up to today",
            "loaded_at": "", "xlsx": True, "sheets": sheets}


_SOURCE = "Recruitment app (RETAIL_HUB.RC_CANDIDATES / RC_STAGES) + HRMS seat master, live"
_META = "SELECT TO_VARCHAR(MAX(UPDATED_AT), 'DD-Mon-YYYY HH24:MI') FROM %s.RC_CANDIDATES" % rc.HUB
SPEC = _spec()
_SQL = {"SUMMARY": _summary_sql}
for _k, _c in DETAIL:
    _SQL[_k] = (lambda c=_c, k=_k: _detail_sql(c, next(s for s in SPEC["sheets"] if s["key"] == k)["columns"]))


# 31-Dec-2026: the SUMMARY-RPT columns on each pending candidate, hidden (rs_live.with_ol)
_SQL["PENDING"] = with_ol(next(s for s in SPEC["sheets"] if s["key"] == "PENDING"), _SQL["PENDING"], [
    (ol_col("OL_P", "PARTICULAR"), "FINAL_STATUS"), (ol_col("OL_N", "PENDING", "num"), "CANDS"),
    (ol_col("OL_M0", "{M0}", "num", ["TO BE JOINED"]), "JOIN_M0"), (ol_col("OL_M1", "{M1}", "num", ["TO BE JOINED"]), "JOIN_M1")])


class RecruitPack(LivePack):
    def _columns(self, s, d, uid):
        """{M0} / {M1}: this month and next month, as the explorer's headings."""
        ml = rc._month_labels()
        return [dict(c, name=ml.get(c["name"], c["name"])) for c in s["columns"]]


PACK = RecruitPack("hrrcx", API, PAGE, SPEC, TAG, lambda sql, p=None: rc._read(sql, p), _SQL, _META)
router = PACK.router
hr_only = rc.hr_only

# ---- HR RECRUITMENT DASHBOARD, a report of its own (one sheet, the tracker's old DASH tab)
DASH_PAGE = "/hr-recruitment-dashboard"
DASH_API = "/api/v1/hr-recruitment-dashboard"
DASH_TAG = "HR Recruitment Dashboard"
DASH_SPEC = {"source": _SOURCE + ". TD = today (IST), MTD = this month up to today", "loaded_at": "", "xlsx": True,
             "sheets": [{"key": "DASH", "sheet": "HR RECRUITMENT DASHBOARD", "kind": "one", "title": DASH_TAG + " - state wise", "depth": 3,
                         "store_col": None, "rows": 100, "export": True, "columns": _dash_cols()}]}
DASH_PACK = LivePack("hrrcd", DASH_API, DASH_PAGE, DASH_SPEC, DASH_TAG, lambda sql, p=None: rc._read(sql, p), {"DASH": _dash_sql}, _META)
dash_router = DASH_PACK.router

# library entries (deploy/add_hr_recruit_trees.sql, add_hr_recruit_dashboard.sql) -> the page / tab they showed. The dashboard's
# ?sheet=DASH link is moved by deploy/add_retail_support_hr_reports.sql (with its HR folder card), not here: this runs on every start,
# also on a local run against the live database, before the server has the new page.
URLS = {"/mis/hr-recruit": PAGE + "?sheet=SUMMARY", "/mis/hr-recruit?rpt=rc-summary": PAGE + "?sheet=SUMMARY",
        "/mis/hr-recruit?rpt=rc-dash": DASH_PAGE, "/mis/hr-recruit?rpt=rc-pending": PAGE + "?sheet=PENDING",
        "/mis/hr-recruit?rpt=rc-done": PAGE + "?sheet=DONE", "/mis/hr-recruit?rpt=rc-hold": PAGE + "?sheet=HOLD",
        "/mis/hr-recruit?rpt=rc-rejected": PAGE + "?sheet=REJECTED"}


def seed(cur, rid=None):
    """Retail Support's recruitment reports open this page (only entries still pointing at the old MIS trees)."""
    for old, new in URLS.items():
        cur.execute("update rpt.report set url = %s where code like 'hr-recruit%%' and url = %s", (new, old))
        cur.execute("update nav.item set url = %s where kind = 'link' and url = %s", (new, old))
