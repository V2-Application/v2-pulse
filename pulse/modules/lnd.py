"""L & D (Learning & Development): its own department (tree dept:LND) and its first report, LMS ASSESSMENT ANSWERS (/lms-assessment-answers).

Source: Snowflake V2RETAIL.RETAIL_HUB."RPT_LMS_ASSESSMENT_ANSWERS_MV" - one row per attempt per question, loaded by the nightly
LMS sync (~04:00 IST). Pulse's Snowflake login reads the PULSE schema only, so the page reads live views over that table
(deploy/snowflake_lms_assessment_views.sql): PULSE.LMSA_EMP / LMSA_ASMT / LMSA_QUES (one liners, with a TOTAL row), PULSE.LMSA_ANS
(every answer) and PULSE.LMSA_META (the load time). Same page as the SOP Checklist (its app.js): tabs, search, column filters,
sort, CSV download.

Library: Reports > L & D > LMS ASSESSMENT, a link per tab. The tree also has the 15 standard folders, the same names and order as
Audit / Retail Support (rs_subjects.FOLDERS; 29-Dec-2026, user: "same 15 as Audit"), with LMS ASSESSMENT after them. No store scope: whoever sees the L & D department sees every row.
The views are live, so there is no dated copy and no date picker."""
import uuid

from fastapi import APIRouter

from .rs_subjects import FOLDERS as STD_FOLDERS
from .sopchk import Pack

DEPT_CODE, DEPT_NAME = "LND", "L & D"
TREE = "dept:" + DEPT_CODE
FOLDER = "LMS ASSESSMENT"
PAGE = "/lms-assessment-answers"
TAG = "LMS Assessment Answers"
SOURCE = "LMS assessments via Snowflake (RETAIL_HUB.RPT_LMS_ASSESSMENT_ANSWERS_MV), refreshed daily ~04:00 IST"


def _cols(*defs):
    """(name, fmt[, extra]) in order -> the pack's column list C001.."""
    return [dict({"col": "C%03d" % (n + 1), "groups": [], "name": d[0], "fmt": d[1]}, **(d[2] if len(d) > 2 else {}))
            for n, d in enumerate(defs)]


def _sheet(key, sheet, kind, title, table, rows, cols):
    return {"key": key, "sheet": sheet, "kind": kind, "title": "LMS assessment answers - " + title, "table": table, "depth": 1,
            "store_col": None, "rows": rows, "group": "", "export": True, "columns": cols}


SUM = {"sum": True}   # a count the page's SUB TOTAL row adds up over the rows left after search / filters

SPEC = {
    "source": SOURCE, "loaded_at": "", "meta_table": "LMSA_META",
    "sheets": [
        _sheet("EMP", "EMP WISE", "one", "Emp Wise", "LMSA_EMP", 20000, _cols(
            ("EMP CODE", "text"), ("EMP NAME", "text"), ("DEPARTMENT", "text"), ("DESIGNATION", "text"), ("STORE CODE", "text"),
            ("ASSESSMENTS", "num"), ("ATTEMPTS", "num", SUM), ("PASS", "num", SUM), ("FAIL", "num", SUM),
            ("PASS %", "pct", {"ratio": ["C008", "C007"]}), ("AVG SCORE %", "num"), ("LAST ATTEMPT", "text"))),
        _sheet("ASMT", "ASSESSMENT WISE", "one", "Assessment Wise", "LMSA_ASMT", 2000, _cols(
            ("ASSESSMENT TYPE", "text"), ("ASSESSMENT ID", "text"), ("ASSESSMENT TITLE", "text"), ("QUESTIONS", "num"),
            ("LEARNERS", "num"), ("ATTEMPTS", "num", SUM), ("PASS", "num", SUM), ("FAIL", "num", SUM),
            ("PASS %", "pct", {"ratio": ["C007", "C006"]}), ("AVG SCORE %", "num"), ("LAST ATTEMPT", "text"))),
        _sheet("QUES", "QUESTION WISE", "one", "Question Wise", "LMSA_QUES", 20000, _cols(
            ("ASSESSMENT TYPE", "text"), ("ASSESSMENT TITLE", "text"), ("Q NO", "num"), ("QUESTION", "text"),
            ("CORRECT ANSWER", "text"), ("TIMES ASKED", "num", SUM), ("CORRECT", "num", SUM), ("NOT CORRECT", "num", SUM),
            ("NOT CORRECT %", "pct", {"ratio": ["C008", "C006"]}))),
        # rows above BIG: paged, searched and filtered in Snowflake, so the sheet works at any size
        _sheet("ANS", "ANSWER DETAIL", "detail", "Answer Detail", "LMSA_ANS", 1000000, _cols(
            ("EMP CODE", "text"), ("EMP NAME", "text"), ("DEPARTMENT", "text"), ("DESIGNATION", "text"), ("STORE CODE", "text"),
            ("ASSESSMENT TYPE", "text"), ("ASSESSMENT ID", "text"), ("ASSESSMENT TITLE", "text"), ("ATTEMPT ID", "text"),
            ("ATTEMPT NO", "num"), ("ATTEMPTED AT", "text"), ("ATTEMPTED DATE", "text"), ("SCORE %", "num"), ("RESULT", "text"),
            ("Q NO", "num"), ("QUESTION ID", "text"), ("QUESTION", "text"), ("ANSWER GIVEN", "text"), ("CORRECT ANSWER", "text"),
            ("ANSWER STATUS", "text"), ("REFRESHED AT", "text"))),
    ],
}


class LmsaPack(Pack):
    """Live views, no dated copies (no LMSA_*_H tables): always the latest load, no date picker."""

    def _asof(self, d):
        return None

    def _dates(self, uid):
        return []


LMSA = LmsaPack("lmsa", "/api/v1/lms-assessment-answers", PAGE, SPEC, {"": "/" + FOLDER}, [], TAG,
                tree=DEPT_CODE, new_folders=True, top=STD_FOLDERS)
router: APIRouter = LMSA.router


def seed(cur):
    """The L & D department (an org node, so it gets its own Reports tree), then the report's folder and links. Idempotent."""
    cur.execute("select id, path from iam.org_node where node_type = 'dept_root' limit 1")
    root = cur.fetchone()
    if not root:
        return
    cur.execute("select id from iam.org_node where node_type = 'dept' and code = %s", (DEPT_CODE,))
    if not cur.fetchone():
        did = uuid.uuid4()
        cur.execute("insert into iam.org_node (id, node_type, code, name, parent_id, path, source)"
                    " values (%s,'dept',%s,%s,%s,%s,'manual')", (did, DEPT_CODE, DEPT_NAME, root["id"], "%s%s/" % (root["path"], did)))
    LMSA.seed(cur)
    # the report's own folder after the 15 standard ones (they are 10..150), while it is still at the top of the tree
    cur.execute("update nav.folder set sort_order = %s where tree = %s and section = 'reports' and parent_id is null"
                " and lower(name) = lower(%s) and not is_archived and sort_order <= %s",
                (10 * (len(STD_FOLDERS) + 1), TREE, FOLDER, 10 * len(STD_FOLDERS)))
