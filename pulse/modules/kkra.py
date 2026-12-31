"""KRA - PLANNED VS FILLED TASKS (31-Dec-2026, V64150: karma.xlsx's columns, "inside the Central > KARMA > KRA folder" - "BGT-SUBJECT is
the planned tasks and ACT-SUBJECT is the filled tasks by the employee" - "date column will be there" - "the report will start from 2 days
before from today"): one page /karma-kra, one row per line an employee filled in Karma's Daily Execution, the Excel's 15 columns.

DATA: live from Snowflake KARMA.TIME_PLANNER_DAILY_LOG (31-Dec-2026: "switch the KRA report to TIME_PLANNER_DAILY_LOG"; before, YES_NO_REPORT,
which has the filled lines only), nothing built or scheduled; read with the MIS reader (as scm_masters.py reads KARMA.PROJECTS_REPORT): the
portal's own role reads the PULSE schema only. ACT-DT from today - DAYS_BACK (IST) on, so the window moves every day.
  One row per Daily Execution line: every planned task of the employee for the date, filled or not, and the filled lines that were not planned.
  BGT-SUBJECT / BGT-TAT  the planned task and its planned minutes; '-' = the employee added the line, it was not planned
  ACT-SUBJECT            what the employee filled; a planned task not completed in Karma = NOT_FILLED, or NOT_YET when the date is today
  TASK-TYPE / FREQ       '-' where Karma has none
  Lines added but not completed (drafts, not planned) are left out, as in Karma's own Yes/No report.
Library: Reports > Central > KARMA > KRA. Gate: reports.view."""
import logging
import time

from fastapi import APIRouter, HTTPException

from . import sopchk
from .mis_explorer_engine import make_reader
from .rs_live import _cell

PAGE = "/karma-kra"
API = "/api/v1/karma-kra"
TITLE = "KRA - PLANNED VS FILLED TASKS"
SRC = "V2RETAIL.KARMA.TIME_PLANNER_DAILY_LOG"
DAYS_BACK = 2
FROM = "DATEADD('day', -%d, TO_DATE(CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())))" % DAYS_BACK
_read, _connect = make_reader("karma-kra")
NOT_FILLED, NOT_YET = "NOT FILLED", "NOT FILLED YET (TODAY)"
TODAY = "TO_DATE(CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP()))"
# r: every planned line of the window, filled or not, + the completed lines that were not planned; MISSED 1 = planned, not filled, before today
ROWS = """(SELECT DEPT, SUB_DEPT_1, SUB_DEPT_2, SUB_DEPT_3, LOCATION, DESG, EMP_NAME, EMP_ID, REPORT_M, LOG_DATE AS ACT_DATE,
        COALESCE(NULLIF(TRIM(FREQUENCY), ''), '-') AS FREQ, COALESCE(NULLIF(TRIM(TASK_TYPE), ''), '-') AS TASK_TYPE,
        IFF(BLOCK_TYPE = 'PLANNED', COALESCE(NULLIF(TRIM(PLANNED_SUBJECT), ''), '-'), '-') AS BGT_SUBJECT,
        IFF(BLOCK_TYPE = 'PLANNED' AND PLANNED_MINUTES IS NOT NULL,
            FLOOR(PLANNED_MINUTES / 60)::INT || 'h ' || MOD(PLANNED_MINUTES, 60)::INT || 'm', '-') AS BGT_TAT,
        CASE WHEN IS_COMPLETE THEN COALESCE(NULLIF(TRIM(ACTUAL_SUBJECT), ''), '-')
             WHEN LOG_DATE >= %(today)s THEN '%(ny)s' ELSE '%(nf)s' END AS ACT_SUBJECT,
        COALESCE(IFF(BLOCK_TYPE = 'PLANNED', PLANNED_FROM, NULL), ACTUAL_FROM) AS O1, ID AS O2,
        IFF(BLOCK_TYPE = 'PLANNED', 1, 0) AS PLANNED, IFF(COALESCE(IS_COMPLETE, FALSE), 1, 0) AS FILLED,
        IFF(NOT COALESCE(IS_COMPLETE, FALSE) AND LOG_DATE < %(today)s, 1, 0) AS MISSED
    FROM %(src)s WHERE LOG_DATE >= %(frm)s AND LOG_DATE <= %(today)s AND (BLOCK_TYPE = 'PLANNED' OR IS_COMPLETE)) r""" % {
    "src": SRC, "frm": FROM, "today": TODAY, "nf": NOT_FILLED, "ny": NOT_YET}
NAVY, WHITE = "#1F4E78", "#FFFFFF"

# the Excel's columns, in its order: (heading, ROWS column, width, align, format)
COLS = [("DEPT", "DEPT", 150, "l", "text"), ("SUB-DEPT-1", "SUB_DEPT_1", 140, "l", "text"), ("SUB-DEPT-2", "SUB_DEPT_2", 130, "l", "text"),
        ("SUB-DEPT-3", "SUB_DEPT_3", 130, "l", "text"), ("LOCATION", "LOCATION", 85, "c", "text"), ("DESG", "DESG", 150, "l", "text"),
        ("EMP-NAME", "EMP_NAME", 180, "l", "text"), ("EMP-ID", "EMP_ID", 80, "c", "text"), ("REPORT-M", "REPORT_M", 180, "l", "text"),
        ("ACT-DT", "ACT_DATE", 95, "c", "date"), ("FREQ", "FREQ", 85, "c", "text"), ("TASK-TYPE", "TASK_TYPE", 95, "c", "text"),
        ("BGT-SUBJECT", "BGT_SUBJECT", 300, "l", "text"), ("BGT-TAT", "BGT_TAT", 80, "c", "text"), ("ACT-SUBJECT", "ACT_SUBJECT", 340, "l", "text")]

SPEC = {
    "source": "Karma app Daily Execution via Snowflake (KARMA.TIME_PLANNER_DAILY_LOG), refreshed nightly",
    "loaded_at": "",
    "sheets": [{"key": "DETAIL", "sheet": "KRA", "kind": "detail", "title": TITLE, "table": "", "depth": 1, "store_col": None,
                "rows": 49000, "group": "", "export": True,
                "columns": [{"col": "K%02d" % (i + 1), "groups": [], "name": n, "fmt": f, "bg": NAVY, "fg": WHITE, "cw": w, "al": a,
                             **({"rules": [["eq", NOT_FILLED, "bad"]]} if n == "ACT-SUBJECT" else {})}
                            for i, (n, _x, w, a, f) in enumerate(COLS)]}],
}


class KkraPack(sopchk.Pack):
    """sopchk.Pack over a live query of the last days: read once per refresh and cached (sopchk.CACHE_SECONDS)."""

    def _run(self, key, sql, binds, parts, max_rows, uid):
        try:
            names, rows = _read(sql, binds or None)
        except Exception as e:  # noqa: BLE001
            logging.getLogger("pulse").warning("karma-kra: %s", str(e)[:300])
            raise HTTPException(502, "The Karma data could not be read from Snowflake.") from e
        return [str(n).upper() for n in names], [[_cell(v) for v in r] for r in rows[:max_rows]]

    def _meta(self, uid, d=None):
        hit = sopchk.Pack._MEM.get(("meta", self.code, None))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        sql = ("select to_varchar(%s, 'DD-Mon-YYYY') FD, to_varchar(max(ACT_DATE), 'DD-Mon-YYYY') TD, dayname(max(ACT_DATE)) DAY, sum(PLANNED) P, sum(PLANNED * FILLED) F, sum(MISSED) M, count(*) - sum(PLANNED) U, count(*) N"
               " from %s" % (FROM, ROWS))
        names, raw = self._run("meta", sql, {}, [int(time.time() // sopchk.META_SECONDS)], 1, uid)
        r = dict(zip(names, raw[0])) if raw else {}
        # FD (the window's first day) and N are in the text that keys the caches: a new day or a new Karma copy shows at once
        out = ({"title": "%s - from %s" % (TITLE, r.get("FD") or ""), "td": r.get("TD") or "", "day": r.get("DAY") or ""},
               "from %s to %s (%s lines: %s planned tasks, %s of them filled, %s not filled before today; %s filled lines not planned)"
               % (r.get("FD") or "-", r.get("TD") or "-", r.get("N") or 0, r.get("P") or 0, r.get("F") or 0, r.get("M") or 0, r.get("U") or 0))
        sopchk.Pack._MEM[("meta", self.code, None)] = (time.time(), out)
        return out

    def _src(self, s, d):
        sel = ", ".join("%s AS K%02d" % (x, i + 1) for i, (_n, x, _w, _a, _f) in enumerate(COLS))
        return ("(SELECT %s, ROW_NUMBER() OVER (ORDER BY ACT_DATE DESC, IFF(COALESCE(TRIM(DEPT), '-') IN ('-', ''), 1, 0), DEPT, SUB_DEPT_1, SUB_DEPT_2, SUB_DEPT_3, EMP_NAME, EMP_ID, 1 - PLANNED, O1 NULLS LAST, O2) AS ROW_NO"
                " FROM %s) kk" % (sel, ROWS))


try:
    KKRA = KkraPack("kkra", API, PAGE, SPEC, {"": "KARMA/KRA"}, [], "Karma KRA", tree="central", new_folders=True, owner="IT_ADMIN")
    router = KKRA.router
except Exception:  # noqa: BLE001 - never stops the app
    logging.getLogger("pulse").exception("KRA - PLANNED VS FILLED TASKS not loaded")
    KKRA, router = None, APIRouter()


def seed(cur):
    if KKRA:
        KKRA.seed(cur)
