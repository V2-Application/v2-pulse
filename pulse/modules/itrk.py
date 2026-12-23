"""RETAIL INTERVIEW TRACKER (22-Dec-2026, V64150: "check the excel \\\\retail\\02-RETAIL-SUPPORT\\03-RETAIL HR\\01-RETAIL HR\\04-REPORTS\\
02-INTERVIEW REPORT\\RETAIL_INTERVIEW_TRACKER.xlsx ... created under the INTERVIEW folder under Retail Support > DEPT STRUCTURE >
03-RETAIL HR, the exact Excel colour and format, each sheet one tab"): one page /retail-interview-tracker with a tab per sheet of the
workbook, in the BGV TRACKER REPORT page (pulse/bgvx/index.html: table only, no dashboard options), the Excel's header colours:

  ALL OVER SUMMARY          stage x PENDING / DONE / HOLD / REJECTED (the Excel's TD block)
  HR RECRUITMENT DASHBOARD  state x INT-1 / INT-2 / INT-3: interviews TD / MTD and SELECTED / REJECTED / HOLD TD / MTD
  CURRENT COMPANY           the same, by the candidate's current company (name cleaned: LTD / PVT ... out) (23-Dec-2026)
  GAP - CURRENT COMPANY     its gap: the companies with a REJECTED / HOLD interview this month; library Gap one liner (23-Dec-2026)
  INTERVIEW SUMMARY         day wise: handover (BGT) date x round x interviewer: NO. OF CV, PENDING, SELECTED, REJECTED, HOLD
  PENDING                   the Excel's PENDING sheet: candidates still in the interview rounds (STATUS active; holds moved to FUTURE
                            on 23-Dec-2026)
  FUTURE- HOLD & NOT INT.   the same candidate columns, every candidate on hold (STATUS hold)          (23-Dec-2026)
  REJECTED                  the same candidate columns, STATUS rejected                                 (23-Dec-2026)
  DOCUMENTATION             the same candidate columns, handed over to documentation (STATUS handed_over) (23-Dec-2026)
  The 4 candidate tabs split on the live STATUS, so a candidate is in exactly one of them. The Excel's Sheet1 (a draft with the
  later PART-5..10 stages) is not a tab.

DATA: live from Snowflake, nothing built or scheduled - V2RETAIL.RETAIL_HUB.IT_CANDIDATES (one row per candidate), IT_STAGES (one row
per candidate per round: screening, int1, int2, int3, doc), read once per sheet and cached (sopchk.CACHE_SECONDS). The Excel's DOC /
BGV / S-NEG. / OFFER LETTER rows and the dashboard's RECRUITMENT block are the later stages, not in the IT_ tables (the RC_ tracker,
BGV TRACKER REPORT) - left out. No CONTACT NUMBER / EMAIL / RESUME / RECORDING (the folder is open to every user); the resume file
name is also taken out of HR REMARKS. Columns the tables do not hold (DEPT. / DESGN. / ROLE / NO. OF VACANT POSITION, V2 OFFERED,
SM & ASM BGT, SR.MANAGER / MANAGER) are left out.

AGING (the Excel's formula): days from the current round's BGT date to its ACT date, or to today while it is open.
Library: Reports > Retail Support > DEPT STRUCTURE > 03-RETAIL HR > INTERVIEW: RETAIL INTERVIEW TRACKER - ONE LINER (One liner: the
Retail Support one-liner dashboard, ?view=oneliner) and RETAIL INTERVIEW TRACKER - DETAILED (Detailed, every tab, opens PENDING;
23-Dec-2026). Gate: reports.view."""
import time

from fastapi import APIRouter

from . import sopchk

PAGE = "/retail-interview-tracker"
API = "/api/v1/retail-interview-tracker"
RH = "V2RETAIL.RETAIL_HUB."

# the workbook's colours (Office theme): headings accent2 +40% (F4B183), summary accent2 +60%, yellow / green blocks, black bold text
OR4, OR6, YEL, GRN, AMB, BLU, GRY = "#F4B183", "#F8CBAD", "#FFFF00", "#92D050", "#FFF2CC", "#B4C7E7", "#DBDBDB"
DONE_RULES = [["eq", "SELECTED", "good"], ["eq", "SHORTLISTED", "good"], ["eq", "REJECTED", "bad"], ["eq", "HOLD", "warn"],
              ["eq", "PENDING", "warn"]]


def _c(name, fmt="text", groups=(), gbg=None, bg=OR4, cw=None, al=None, **kw):
    c = {"groups": list(groups), "name": name, "fmt": fmt, "bg": bg, "fg": "#000000"}
    if gbg is not None:
        c["gbg"] = list(gbg)
    if cw:
        c["cw"] = cw
    c["al"] = al or ("r" if fmt == "num" else "l")
    return dict(c, **kw)


def _number(cols):
    for i, c in enumerate(cols):
        c["col"] = "C%03d" % (i + 1)
    return cols


def _wrap(rows_sql, order, exprs, tot=None, alias="it"):
    """rows_sql -> the Pack's subquery: ROW_NO, C001 (S.NO. / TOTAL), C002.. (exprs); tot = the TOTAL row's expressions."""
    sel = ", ".join("%s AS C%03d" % (x, i + 2) for i, x in enumerate(exprs))
    body = "SELECT ROW_NUMBER() OVER (ORDER BY %s) AS ROW_NO, %s FROM r" % (order, sel)
    if tot:
        body += " UNION ALL SELECT 0, %s FROM r" % ", ".join("%s" % (t or "NULL") for t in tot)
    return "(WITH r AS (%s), u AS (%s) SELECT u.*, IFF(ROW_NO = 0, 'TOTAL', TO_VARCHAR(ROW_NO)) AS C001 FROM u) %s" % (rows_sql, body, alias)


# ---------------------------------------------------------------- ALL OVER SUMMARY (stage x status)
_STAGES = [("screening", "SCREENING", 1), ("int1", "INTW-1", 2), ("int2", "INTW-2", 3), ("int3", "INTW-3", 4), ("doc", "DOC", 5)]
_RES = [("PENDING", "R = 'PENDING'"), ("DONE", "R IN ('SELECTED', 'SHORTLISTED', 'EXCEPTION APPROVED', 'HANDED OVER')"),
        ("HOLD", "R = 'HOLD'"), ("REJECTED", "R = 'REJECTED'")]


def _sum_cols():
    return _number([_c("S.NO.", cw=60, al="c", bg=OR6), _c("STAGE", cw=170, bg=OR6)] +
                   [_c(n, "num", ["TD"], [YEL], bg=OR6, cw=100, al="c") for n, _x in _RES])


def _sum_sql():
    st = " UNION ALL ".join("SELECT '%s' K, '%s' NM, %d O" % s for s in _STAGES)
    rows = ("SELECT g.NM, g.O, %s FROM (%s) g LEFT JOIN (SELECT STAGE, UPPER(RESULT) R FROM %sIT_STAGES) s ON s.STAGE = g.K GROUP BY g.NM, g.O"
            % (", ".join("COUNT_IF(%s) AS %s" % (x, n) for n, x in _RES), st, RH))
    return _wrap(rows, "O", ["NM"] + [n for n, _x in _RES], [None] + ["SUM(%s)" % n for n, _x in _RES], "su")


# ---------------------------------------------------------------- HR RECRUITMENT DASHBOARD (state x round, TD / MTD)
_ROUNDS = [("int1", "INT-1"), ("int2", "INT-2"), ("int3", "INT-3")]
_TOP = "INTERVIEW · SM & ASM TTL"


def _dash_parts():
    """(round label, result or None, TD / MTD, SQL condition) in the Excel's column order."""
    out = []
    for k, lab in _ROUNDS:
        for per in ("TD", "MTD"):
            out.append((lab, None, per, "STAGE = '%s' AND %s" % (k, per)))
        for res in ("SELECTED", "REJECTED", "HOLD"):
            for per in ("TD", "MTD"):
                out.append((lab, res, per, "STAGE = '%s' AND R = '%s' AND %s" % (k, res, per)))
    return out


def _dash_cols(label="STATE", cw=170):
    cols = [_c("S.NO.", cw=60, al="c", bg=AMB), _c(label, cw=cw, bg=AMB)]
    for lab, res, per, _x in _dash_parts():
        if res:
            cols.append(_c(per, "num", [_TOP, lab, res], [GRY, BLU, AMB], bg=AMB, cw=58, al="c"))
        else:
            cols.append(_c(per, "num", [_TOP, lab], [GRY, BLU], bg=AMB, cw=58, al="c"))
    return _number(cols)


# the candidate's CURRENT COMPANY (the PENDING sheet's PREVIOUS COMPANY DETAIL > CURRENT COMPANY > NAME), typed free text: the same
# company written as "Reliance Retail Ltd." / "RELIANCE RETAIL LIMITED" / "reliance retail pvt ltd" comes together - upper case,
# punctuation out, PVT / PRIVATE / LTD / LIMITED / LLP / INC / CO words out, spaces collapsed (23-Dec-2026)
_COMPANY = ("COALESCE(NULLIF(TRIM(REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(UPPER(c.PREV_COMPANIES[0]:name::STRING),"
            " '[^A-Z0-9& ]', ' '), '\\\\b(PVT|PRIVATE|LTD|LIMITED|LLP|INC|CO)\\\\b', ' '), '\\\\s+', ' ')), ''), '(BLANK)')")
# the gap (user, 23-Dec-2026: "CURRENT COMPANY WISE IS A GAP" - "Rejected / hold by company"): the companies whose candidates were
# REJECTED or put on HOLD in an interview round this month (MTD holds TD)
_REJ_HOLD = [i for i, (_l, r, p, _x) in enumerate(_dash_parts()) if r in ("REJECTED", "HOLD") and p == "MTD"]


def _dash_sql(group="COALESCE(NULLIF(UPPER(TRIM(c.STATE)), ''), '(BLANK)')", alias="da", gap=False):
    """HR RECRUITMENT DASHBOARD (state wise); CURRENT COMPANY (group=_COMPANY) and its gap (gap=True)."""
    parts = _dash_parts()
    base = ("SELECT " + group + " AS G, s.STAGE, UPPER(s.RESULT) R,"
            " COALESCE(s.ACT_DATE, s.RESULT_ON) = CURRENT_DATE() AS TD,"
            " COALESCE(s.ACT_DATE, s.RESULT_ON) BETWEEN DATE_TRUNC('month', CURRENT_DATE()) AND CURRENT_DATE() AS MTD"
            " FROM %sIT_STAGES s JOIN %sIT_CANDIDATES c ON c.ID = s.CANDIDATE_ID WHERE s.STAGE IN ('int1', 'int2', 'int3')"
            " AND COALESCE(s.ACT_DATE, s.RESULT_ON) IS NOT NULL AND UPPER(s.RESULT) <> 'NOT REQUIRED'" % (RH, RH))   # INT-3 skipped
    agg = ", ".join("COUNT_IF(%s) AS M%d" % (x, i) for i, (_l, _r, _p, x) in enumerate(parts))
    # states with an interview this month (each round's MTD column: 8 columns a round, MTD second)
    mtd = " + ".join("M%d" % (8 * i + 1) for i in range(len(_ROUNDS)))
    if gap:   # only the rejected / hold ones, so the TOTAL row adds up the gap rows
        mtd = " + ".join("M%d" % i for i in _REJ_HOLD)
    rows = "SELECT G, %s FROM (%s) GROUP BY G HAVING %s > 0" % (agg, base, mtd)
    order = "G = '(BLANK)', %s DESC, G" % (" + ".join("M%d" % i for i in _REJ_HOLD) if gap else "M1")
    return _wrap(rows, order, ["G"] + ["M%d" % i for i in range(len(parts))],
                 [None] + ["SUM(M%d)" % i for i in range(len(parts))], alias)


# ---------------------------------------------------------------- INTERVIEW SUMMARY (day wise handover)
_IS = [("NO. OF CV", "COUNT(*)"), ("INTERVIEW PENDING", "COUNT_IF(R = 'PENDING')"), ("SELECTED", "COUNT_IF(R = 'SELECTED')"),
       ("REJECTED", "COUNT_IF(R = 'REJECTED')"), ("HOLD", "COUNT_IF(R = 'HOLD')")]
_ISG = "INTERVIEW SUMMARY DAY WISE"


def _is_cols():
    cols = [_c("S.NO.", cw=60, al="c"), _c("HANDOVER DATE", "text", [_ISG], [YEL], cw=110, al="c"),
            _c("ROUND", "text", [_ISG], [YEL], cw=70, al="c"), _c("HANDOVER TO", "text", [_ISG], [YEL], cw=190)]
    cols += [_c(n, "num", [_ISG], [YEL], cw=95, al="c", **({"rules": [["gt", 0, "bad"]]} if n == "INTERVIEW PENDING" else {}))
             for n, _x in _IS]
    return _number(cols)


def _is_sql():
    rows = ("SELECT s.BGT_DATE D, DECODE(s.STAGE, 'int1', 'INT-1', 'int2', 'INT-2', 'INT-3') RND, COALESCE(NULLIF(UPPER(TRIM(s.OWNER)), ''),"
            " 'NOT ASSIGNED YET') TOW, %s FROM (SELECT *, UPPER(RESULT) R FROM %sIT_STAGES WHERE STAGE IN ('int1', 'int2', 'int3')"
            " AND BGT_DATE IS NOT NULL) s GROUP BY 1, 2, 3" % (", ".join("%s AS V%d" % (x, i) for i, (_n, x) in enumerate(_IS)), RH))
    return _wrap(rows, "D DESC, RND, TOW", ["TO_VARCHAR(D, 'DD-Mon-YYYY')", "RND", "TOW"] + ["V%d" % i for i in range(len(_IS))],
                 [None, None, None] + ["SUM(V%d)" % i for i in range(len(_IS))], "isu")


# ---------------------------------------------------------------- PENDING (the candidate sheet)
P1, P2, P3, P4 = "PART-1 (SCREENING)", "PART-2 (INTERVIEW-1)", "PART-3 (INTERVIEW-2)", "PART-4 (INTERVIEW-3)"
PCD, APD = "PREVIOUS COMPANY DETAIL", "APPLICANT DETAIL"
SCORES = [("floor", "FLOOR EXPERIENCE (DPN/VISUAL MERCHANDISING)", 20), ("sop", "STORE OPERATION- & SOP COMPLIANCE", 20),
          ("sales", "SALE TARGET ACHIEVEMENT & BUSINESS GROWTH INITIATIVE", 10), ("team", "TEAM HANDLING- ( MANPOWER PLANNING)", 10),
          ("stock", "STOCK MANAGEMENT- ( SHRINKAGE )", 10), ("complaints", "CUSTOMER COMPLAINTS & TEAM CONFLICT HANDLING", 10),
          ("tenure", "AVG. JOB-TENURE ( NO. OF JOB SWICHED IN LAST 5 YR. )", 5), ("newstore", "NEW STORE OPEN READINESS/ LOC FLEXIBILITY", 5),
          ("excel", "EXCEL/SAP", 5), ("comm", "COMMUNICATION", 5)]


def _dt(x):
    return "TO_VARCHAR(%s, 'DD-Mon-YYYY')" % x


# the Excel's AGING: the current round's ACT - BGT date, or today - BGT while it is open
AGING = ("CASE c.CURRENT_STAGE WHEN 'int1' THEN DATEDIFF('day', s1.BGT_DATE, COALESCE(s1.ACT_DATE, CURRENT_DATE()))"
         " WHEN 'int2' THEN DATEDIFF('day', s2.BGT_DATE, COALESCE(s2.ACT_DATE, CURRENT_DATE()))"
         " WHEN 'int3' THEN DATEDIFF('day', s3.BGT_DATE, COALESCE(s3.ACT_DATE, CURRENT_DATE())) END")


_STAGE_NM = "DECODE(c.CURRENT_STAGE, 'int1', 'INT-1', 'int2', 'INT-2', 'int3', 'INT-3', UPPER(c.CURRENT_STAGE))"


def _pend_spec(stat):
    """[(column, SQL)] in the Excel's order (contacts / resume / recording and the columns with no source left out).
    stat = the sheet's column 19: (heading, SQL) - PENDING / documentation 'FINAL STATUS (PENDING)', the other sheets 'STATUS'."""
    T = "text"
    out = [(_c("S.NO.", cw=55, al="c"), None),
           (_c("ACCOUNTABLE", cw=95), "c.ACCOUNTABLE"), (_c("LOC.CODE", cw=75, al="c"), "c.LOC_CODE"), (_c("LOC.", cw=130), "c.LOCATION"),
           (_c("STATE", cw=120), "UPPER(c.STATE)"), (_c("SUB-DEPT.", cw=95), "c.SUB_DEPT"),
           (_c("REQUISITION GIVEN BY", cw=110), "c.REQUISITION_BY"), (_c("APPLICANT NM", cw=160), "UPPER(c.NAME)"),
           (_c("SOURCE", cw=130), "UPPER(c.SOURCE)"),
           (_c("NAME", T, ["", "", "REFERED BY"], [OR4, OR4, OR4], cw=110), "c.REFERRED_BY_NAME"),
           (_c("E-CODE", T, ["", "", "REFERED BY"], [OR4, OR4, OR4], cw=75, al="c"), "c.REFERRED_BY_ECODE"),
           (_c("APPLIED FOR", T, ["", "DESGN."], [OR4, YEL], cw=85, al="c"), "UPPER(c.APPLIED_FOR)"),
           (_c("SELECTED FOR", T, ["", "DESGN."], [OR4, YEL], cw=85, al="c"), "UPPER(c.SELECTED_FOR)"),
           (_c(stat[0], cw=125, al="c", rules=[["eq", "HOLD", "warn"]]), stat[1]),
           (_c("AGING", "num", cw=60, al="c"), AGING),
           (_c("HR REMARKS"), "NULLIF(TRIM(REGEXP_REPLACE(c.HR_REMARKS, ';?\\\\s*Resume file:[^;]*', '')), '')")]
    for i, lab in ((3, "P-COMPANY-3"), (2, "P-COMPANY-2"), (1, "P-COMPANY-1"), (0, "CURRENT COMPANY")):
        pc = "c.PREV_COMPANIES[%d]" % i
        out += [(_c("NAME", T, [PCD, lab], [OR4, OR4], cw=150), "NULLIF(%s:name::STRING, '')" % pc),
                (_c("DESIG.", T, [PCD, lab], [OR4, OR4], cw=100), "NULLIF(%s:desig::STRING, '')" % pc),
                (_c("YEARS", "num", [PCD, lab, "TENURE"], [OR4, OR4, YEL], cw=55, al="c"), "%s:years::FLOAT" % pc),
                (_c("MONTH", "num", [PCD, lab, "TENURE"], [OR4, OR4, YEL], cw=55, al="c"), "%s:months::FLOAT" % pc)]
    out += [(_c("AGE", "num", ["", APD], [OR4, YEL], cw=50, al="c"), "c.AGE"),
            (_c("NOTICE PERIOD", T, ["", APD], [OR4, YEL], cw=90), "c.NOTICE_PERIOD"),
            (_c("CURRENT LOCATION", T, ["", APD], [OR4, YEL], cw=120), "UPPER(c.CURRENT_LOCATION)"),
            (_c("CURRENT CTC", "num", ["", APD, "CTC"], [OR4, YEL, GRN], cw=85), "c.CURRENT_CTC"),
            (_c("INHAND", "num", ["", APD, "CTC"], [OR4, YEL, GRN], cw=75), "c.INHAND"),
            (_c("EXPECTED CTC", "num", ["", APD, "CTC"], [OR4, YEL, GRN], cw=85), "c.EXPECTED_CTC"),
            (_c("TOTAL EXP", "num", ["", APD, "EXPERIENCE"], [OR4, YEL, GRN], cw=65, al="c"), "c.TOTAL_EXP"),
            (_c("AVG. TENURE (LAST 5 YRS.)", "num", ["", APD, "EXPERIENCE"], [OR4, YEL, GRN], cw=115, al="c"), "c.AVG_TENURE"),
            (_c("EXP IN RETAIL", "num", ["", APD, "EXPERIENCE"], [OR4, YEL, GRN], cw=70, al="c"), "c.RETAIL_EXP"),
            (_c("RETAIL EXP. TYPE", T, ["", APD, "EXPERIENCE"], [OR4, YEL, GRN], cw=95), "c.RETAIL_EXP_TYPE"),
            (_c("HIGHEST EDUCATION", T, ["", APD], [OR4, YEL], cw=110), "UPPER(c.EDUCATION)"),
            (_c("UNIVERSITY/COLLEGE", T, ["", APD], [OR4, YEL], cw=180), "c.UNIVERSITY")]
    sc = [YEL, OR4]
    out += [(_c("DATE", T, [P1, "SCREEING"], sc, cw=95, al="c"), _dt("s0.ACT_DATE")),
            (_c("NM", T, [P1, "SCREEING"], sc, cw=90), "COALESCE(s0.OWNER, s0.DATA:screened_by::STRING)"),
            (_c("STATUS", T, [P1, "SCREEING"], sc, cw=95, al="c", rules=DONE_RULES), "UPPER(s0.RESULT)"),
            (_c("REMARKS", T, [P1, "SCREEING"], sc), "COALESCE(s0.DATA:ai_remarks::STRING, s0.RMK)"),
            (_c("ATS SCORE", "num", [P1], [YEL], bg=YEL, cw=60, al="c"), "s0.DATA:ats_score::FLOAT"),
            (_c("BGT DT", T, [P2, "INTERVIEW-1"], sc, cw=95, al="c"), _dt("s1.BGT_DATE")),
            (_c("ACT DT", T, [P2, "INTERVIEW-1"], sc, cw=95, al="c"), _dt("s1.ACT_DATE")),
            (_c("NM", T, [P2, "INTERVIEW-1"], sc, cw=110), "s1.OWNER"),
            (_c("DESGN.", T, [P2, "INTERVIEW-1"], sc, cw=80), "s1.OWNER_DESG"),
            (_c("STATUS", T, [P2, "INTERVIEW-1"], sc, cw=90, al="c", rules=DONE_RULES), "UPPER(s1.RESULT)"),
            (_c("AI MARKS", "num", [P2, "INTERVIEW-1"], sc, cw=60, al="c"), "s1.DATA:ai_marks::FLOAT"),
            (_c("REMARKS", T, [P2, "INTERVIEW-1"], sc), "s1.RMK")]
    for p, lab, a in ((P3, "INTERVIEW-2", "s2"), (P4, "INTERVIEW-3", "s3")):
        out += [(_c("BGT DT", T, [p, lab], sc, cw=95, al="c"), _dt(a + ".BGT_DATE")),
                (_c("ACT DT", T, [p, lab], sc, cw=95, al="c"), _dt(a + ".ACT_DATE")),
                (_c("NM", T, [p, lab], sc, cw=130), a + ".OWNER"),
                (_c("INTVER/DESIG", T, [p, lab], sc, cw=110), a + ".OWNER_DESG"),
                (_c("STATUS", T, [p, lab], sc, cw=90, al="c", rules=DONE_RULES), "UPPER(%s.RESULT)" % a),
                (_c("REMARKS", T, [p, lab], sc), a + ".RMK")]
        # the Excel's criterion (row 3) over its marks (row 4), in one wrapped heading so the score columns stay narrow
        out += [(_c("%s (%d)" % (nm, mx), "num", [p], [YEL], bg=YEL, cw=210, al="c"), "%s.DATA:scores:%s::FLOAT" % (a, k))
                for k, nm, mx in SCORES]
        out += [(_c("TOTAL", "num", [p], [YEL], bg=YEL, cw=60, al="c"), a + ".DATA:total::FLOAT")]
    return out


# the candidate sheets (23-Dec-2026, user: "create the detailed report all tabs"): the Excel's 4 candidate sheets, one tab each,
# split on the candidate's live STATUS so every candidate is in exactly one tab (user, 23-Dec-2026: every hold goes to FUTURE,
# PENDING = active only). key -> (STATUS filter, column 19 heading + SQL); the Excel's sheets show the round in column 19.
_STAT_STAGE = ("STATUS", _STAGE_NM)
DETAIL = {
    "PENDING": ("'active'", ("FINAL STATUS (PENDING)", _STAGE_NM)),
    "FUTURE": ("'hold'", _STAT_STAGE),
    "REJECTED": ("'rejected'", _STAT_STAGE),
    "DOC": ("'handed_over'", ("FINAL STATUS (PENDING)", _STAGE_NM)),
}


def _pend_cols(key="PENDING"):
    return _number([c for c, _x in _pend_spec(DETAIL[key][1])])


def _pend_sql(key="PENDING"):
    status, stat = DETAIL[key]
    st = ("(SELECT CANDIDATE_ID, STAGE, BGT_DATE, ACT_DATE, OWNER, OWNER_DESG, RESULT, DATA, COALESCE(NULLIF(TRIM(REMARKS), ''), REASON) RMK"
          " FROM %sIT_STAGES)" % RH)
    joins = " ".join("LEFT JOIN %s %s ON %s.CANDIDATE_ID = c.ID AND %s.STAGE = '%s'" % (st, a, a, a, k)
                     for a, k in (("s0", "screening"), ("s1", "int1"), ("s2", "int2"), ("s3", "int3")))
    exprs = [x for _c2, x in _pend_spec(stat)[1:]]
    sel = ", ".join("%s AS X%d" % (x, i) for i, x in enumerate(exprs))
    rows = ("SELECT %s, c.CREATED_ON AS O1, c.CAND_NO AS O2 FROM (SELECT * FROM %sIT_CANDIDATES WHERE STATUS IN (%s)) c %s"
            % (sel, RH, status, joins))
    return _wrap(rows, "O1, O2", ["X%d" % i for i in range(len(exprs))], None, "pe")


SPEC = {
    "source": "Retail interview tracker (RETAIL_HUB IT_CANDIDATES + IT_STAGES) via Snowflake, live",
    "loaded_at": "",
    "sheets": [
        {"key": "SUMMARY", "sheet": "ALL OVER SUMMARY", "kind": "one", "title": "Interview tracker - all over summary (stage wise)",
         # the One liner link: the Retail Support one-liner dashboard (rsmp/oneliner.js, as RETAIL RECRUITMENT TRACKER - ONE LINER,
         # rs_oneliners.py): KPI tiles + Stage filter on ALL OVER SUMMARY, the PENDING list under it (user, 23-Dec-2026)
         "link_title": "RETAIL INTERVIEW TRACKER - ONE LINER", "link_q": "detail=PENDING&view=oneliner", "table": "", "depth": 2, "store_col": None, "rows": 20, "export": True,
         "columns": _sum_cols()},
        {"key": "DASH", "sheet": "HR RECRUITMENT DASHBOARD", "kind": "one", "nolink": True,
         "title": "HR recruitment dashboard - state wise interviews TD / MTD", "table": "", "depth": 4, "store_col": None, "rows": 100,
         "export": True, "columns": _dash_cols()},
        # CURRENT COMPANY (user, 23-Dec-2026: "same format as HR RECRUITMENT DASHBOARD but instead of state ... current company wise")
        {"key": "COMP", "sheet": "CURRENT COMPANY", "kind": "one", "nolink": True,
         "title": "Current company wise interviews TD / MTD", "table": "", "depth": 4, "store_col": None, "rows": 3000,
         "export": True, "columns": _dash_cols("CURRENT COMPANY", 230)},
        # its gap (user: "current company wise is a gap so prepare the gap report also"; rule "Rejected / hold by company"): the
        # companies with a REJECTED or HOLD interview this month. Library: the INTERVIEW folder's Gap one liner section.
        {"key": "GAP_COMP", "sheet": "GAP - CURRENT COMPANY", "kind": "one", "matrix": "gap",
         "link_title": "RETAIL INTERVIEW TRACKER - CURRENT COMPANY GAP (REJECTED / HOLD)",
         "title": "Gap - current companies whose candidates were rejected or put on hold this month (TD / MTD)", "table": "", "depth": 4,
         "store_col": None, "rows": 3000, "export": True, "columns": _dash_cols("CURRENT COMPANY", 230)},
        {"key": "ISUM", "sheet": "INTERVIEW SUMMARY", "kind": "one", "nolink": True,
         "title": "Interview summary - day wise handover", "table": "", "depth": 2, "store_col": None, "rows": 3000, "export": True,
         "columns": _is_cols()},
        # PENDING carries the library's Detailed link (user, 23-Dec-2026: "i need detailed report in the detailed tab"): it opens the
        # page on PENDING with every tab, one liner and detailed (user, 23-Dec-2026: "in detailed it should have all tabs")
        {"key": "PENDING", "sheet": "PENDING", "kind": "detail", "link_title": "RETAIL INTERVIEW TRACKER - DETAILED",
         "title": "Pending candidates (active in the interview rounds)", "table": "", "depth": 4, "store_col": None, "rows": 5000,
         "export": True, "columns": _pend_cols("PENDING")},
        {"key": "FUTURE", "sheet": "FUTURE- HOLD & NOT INTRESTED", "kind": "detail", "nolink": True,
         "title": "Future - hold & not interested candidates", "table": "", "depth": 4, "store_col": None, "rows": 5000,
         "export": True, "columns": _pend_cols("FUTURE")},
        {"key": "REJECTED", "sheet": "REJECTED", "kind": "detail", "nolink": True,
         "title": "Rejected candidates", "table": "", "depth": 4, "store_col": None, "rows": 5000,
         "export": True, "columns": _pend_cols("REJECTED")},
        {"key": "DOC", "sheet": "DOCUMENTATION", "kind": "detail", "nolink": True,
         "title": "Documentation - candidates handed over after the interviews", "table": "", "depth": 4, "store_col": None,
         "rows": 5000, "export": True, "columns": _pend_cols("DOC")},
    ],
}


class ItPack(sopchk.Pack):
    """sopchk.Pack over live queries (no PULSE tables): report date = today, loaded at = the tracker's last update."""

    def _meta(self, uid, d=None):
        hit = sopchk.Pack._MEM.get(("meta", self.code, None))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        sql = ("select to_varchar(current_date(), 'DD-Mon-YYYY') TD, dayname(current_date()) DAY,"
               " to_varchar(convert_timezone('Asia/Kolkata', max(UPDATED_AT)), 'DD-Mon-YYYY HH24:MI') BUILT from %sIT_CANDIDATES" % RH)
        names, raw = self._run("meta", sql, {}, [int(time.time() // sopchk.META_SECONDS)], 1, uid)
        r = dict(zip(names, raw[0])) if raw else {}
        out = ({"title": "%s — %s" % (self.tag, r.get("TD") or ""), "td": r.get("TD") or "", "day": r.get("DAY") or ""}, r.get("BUILT") or "")
        sopchk.Pack._MEM[("meta", self.code, None)] = (time.time(), out)
        return out

    def _src(self, s, d):
        if s["key"] in DETAIL:
            return _pend_sql(s["key"])
        if s["key"] in ("COMP", "GAP_COMP"):
            return _dash_sql(_COMPANY, "co", s["key"] == "GAP_COMP")
        return {"SUMMARY": _sum_sql, "DASH": _dash_sql, "ISUM": _is_sql}[s["key"]]()


try:
    ITRK = ItPack("itrk", API, PAGE, SPEC, {"": "/DEPT STRUCTURE/03-RETAIL HR/INTERVIEW"}, [], "RETAIL INTERVIEW TRACKER", exclusive=True,
                  tree="custom:retailsupport", new_folders=True, owner="HR")
    router = ITRK.router
except Exception:  # noqa: BLE001 - never stops the app
    import logging
    logging.getLogger("pulse").exception("RETAIL INTERVIEW TRACKER not loaded")
    ITRK, router = None, APIRouter()


def seed(cur):
    if ITRK:
        ITRK.seed(cur)
