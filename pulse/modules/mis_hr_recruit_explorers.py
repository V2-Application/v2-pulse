"""RETAIL RECRUITMENT TRACKER - the 5 visible sheets as trees (14-Dec-2026, V64150: the Retail HR Excel \\retail\\02-RETAIL-SUPPORT\\
03-RETAIL HR\\01-RETAIL HR\\04-REPORTS\\03-RECURITMENT REPORT\\RETAIL_RECRUITMENT_TRACKER.xlsx "these 5 report in the detailed section inside
the Retail Support 03-RETAIL HR > Recruitment folder, same excel structure and in tree format"). Page /mis/hr-recruit?rpt=<code>,
filed by deploy/add_hr_recruit_trees.sql.

    rc-summary   SUMMARY-RPT                 pending candidates by PARTICULAR (DOC / BGV / SAL-NEG / TO BE JOINED ...), joining months
    rc-pending   PENDING                     candidates in process          (RC_CANDIDATES.STATUS active)
    rc-done      DONE - JOINED & BACKOUT     joined or backed out           (joined / backout)
    rc-hold      HOLD                        on hold                        (hold)
    rc-rejected  REJECTED                    rejected                       (rejected)

The four candidate sheets have the Excel's columns in its order and blocks (RECRUITMENT TRACKER, PREVIOUS COMPANY DETAIL,
APPLICANT DETAIL, PART-1 SCREENING ... PART-10 ON-BOARDING, the INTERVIEW-2 / -3 score cards). Tree: FINAL STATUS (stage, in the
pipeline order) > STATE > LOCATION > CANDIDATE, TOTAL / SUB TOTAL = candidate counts; Detail = one row per candidate as the sheet.

DATA: V2RETAIL.RETAIL_HUB.RC_CANDIDATES (one row per candidate) + RC_STAGES (one row per candidate per stage; scores, CTCs and
pre-joining dates in its DATA) - the recruitment app's tables. Read straight from Snowflake, nothing copied.
  FINAL STATUS  the candidate's current stage: screening SCREENING, int1 INT-1, int2 INT-2, int3 INT-3, doc DOC, bgv BGV,
                salary SAL-NEG, offer OFFER, prejoin TO BE JOINED, joining JOIN; DONE: JOINED / BACKOUT.
  AGEING        days from the current stage's BGT date (else the date the candidate reached it) to today (IST), 0 when that date is still ahead; PENDING / HOLD.
  PREVIOUS COMPANIES  RC_CANDIDATES.PREV_COMPANIES [0] = current company, [1] = P-COMPANY-1, [2] = P-COMPANY-2, [3] = P-COMPANY-3.
  joining month (SUMMARY)  TO BE JOINED date = revised date, else actual, else BGT date of the pre-joining stage; the two month
                columns are this month and next month (their headings follow the calendar).
Left out, as in RC_CANDIDATES: contact number, email, resume / AI interview recording links. Not in the app: DEPT., DESGN., ROLE,
NO. OF VACANT POSITION, ATS SCORE (blank in the sheet).

ACCESS: HR, EXEC and PLATFORM only (mis.py includes the routers with hr_only) - candidate CTCs.
"""
import collections
import datetime
import re
import time

from .mis_explorer_engine import Explorer, make_reader
from .mis_hr_retail_explorer import hr_only  # noqa: F401  (re-exported for mis.py)

SCH = "V2RETAIL.PULSE"
HUB = "V2RETAIL.RETAIL_HUB"
_read, _connect = make_reader("mis-hr-recruit")

_STAGES = [("screening", "SCREENING"), ("int1", "INT-1"), ("int2", "INT-2"), ("int3", "INT-3"), ("doc", "DOC"), ("bgv", "BGV"),
           ("salary", "SAL-NEG"), ("offer", "OFFER"), ("prejoin", "TO BE JOINED"), ("joining", "JOIN")]
_SCORES = [("floor", "FLOOR EXPERIENCE (DPN/VISUAL MERCHANDISING) - 20"), ("sop", "STORE OPERATION & SOP COMPLIANCE - 20"),
           ("sales", "SALE TARGET ACHIEVEMENT & BUSINESS GROWTH INITIATIVE - 10"), ("team", "TEAM HANDLING (MANPOWER PLANNING) - 10"),
           ("stock", "STOCK MANAGEMENT (SHRINKAGE) - 10"), ("complaints", "CUSTOMER COMPLAINTS & TEAM CONFLICT HANDLING - 10"),
           ("tenure", "AVG. JOB-TENURE (NO. OF JOB SWITCHED IN LAST 5 YR.) - 5"),
           ("newstore", "NEW STORE OPEN READINESS / LOC FLEXIBILITY - 5"), ("excel", "EXCEL/SAP - 5"), ("comm", "COMMUNICATION - 5")]


def _sv(stage, expr):
    return f"MAX(IFF(s.STAGE = '{stage}', {expr}, NULL))"


_PIV = []
for _k, _l in _STAGES:
    p = _k.upper()
    _PIV += [f"{_sv(_k, 's.BGT_DATE')} AS {p}_BGT", f"{_sv(_k, 's.ACT_DATE')} AS {p}_ACT", f"{_sv(_k, 's.OWNER')} AS {p}_NM",
             f"{_sv(_k, 's.OWNER_DESG')} AS {p}_DESG", f"{_sv(_k, 's.RESULT')} AS {p}_STATUS", f"{_sv(_k, 's.REMARKS')} AS {p}_REMARKS",
             f"{_sv(_k, 's.REASON')} AS {p}_REASON"]
_PIV += [f"{_sv('int1', 'TRY_TO_DECIMAL(s.DATA:ai_marks::STRING, 10, 2)')} AS INT1_AI_MARKS"]
for _k in ("int2", "int3"):
    _PIV += [f"{_sv(_k, 'TRY_TO_NUMBER(s.DATA:total::STRING)')} AS {_k.upper()}_TTL"]
    _PIV += [f"{_sv(_k, f'TRY_TO_NUMBER(s.DATA:scores:{c}::STRING)')} AS {_k.upper()}_SC_{c.upper()}" for c, _l in _SCORES]
_PIV += [f"{_sv('salary', 'TRY_TO_NUMBER(s.DATA:current_ctc::STRING)')} AS SAL_CURRENT",
         f"{_sv('salary', 'TRY_TO_NUMBER(s.DATA:expected_ctc::STRING)')} AS SAL_EXPECTED",
         f"{_sv('salary', 'TRY_TO_NUMBER(s.DATA:offered_ctc::STRING)')} AS SAL_OFFERED",
         f"{_sv('salary', 's.DATA:comm_approved::STRING')} AS SAL_COMM_APPROVED",
         f"{_sv('salary', 's.DATA:comm_note::STRING')} AS SAL_COMM_NOTE",
         f"{_sv('prejoin', 'TRY_TO_DATE(s.DATA:resignation_date::STRING)')} AS PJ_RESIGN_ACT",
         f"{_sv('prejoin', 'TRY_TO_DATE(s.DATA:police_verification_date::STRING)')} AS PJ_POLICE_ACT",
         f"{_sv('prejoin', 'TRY_TO_DATE(s.DATA:joining_rev_date::STRING)')} AS PJ_REV_DT",
         f"{_sv('joining', 's.DATA:ecode::STRING')} AS JN_ECODE", f"{_sv('joining', 's.DATA:store::STRING')} AS JN_STORE",
         f"{_sv('joining', 's.DATA:temp_loc::STRING')} AS JN_TEMP_LOC",
         f"{_sv('joining', 's.DATA:permanent_loc::STRING')} AS JN_PERM_LOC"]


def _co(i, p):
    return (f"c.PREV_COMPANIES[{i}]:name::STRING AS {p}_NAME, c.PREV_COMPANIES[{i}]:desig::STRING AS {p}_DESIG, "
            f"TRY_TO_NUMBER(c.PREV_COMPANIES[{i}]:years::STRING) AS {p}_YEARS, TRY_TO_NUMBER(c.PREV_COMPANIES[{i}]:months::STRING) AS {p}_MONTHS")


_SEQ = " ".join(f"WHEN '{k}' THEN '{i + 1:02d}'" for i, (k, _l) in enumerate(_STAGES))
_LAB = " ".join(f"WHEN '{k}' THEN '{l}'" for k, l in _STAGES)

SRC = f"""(
WITH td AS (SELECT CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS D),
st AS (SELECT s.CANDIDATE_ID, {', '.join(_PIV)} FROM {HUB}.RC_STAGES s GROUP BY s.CANDIDATE_ID),
z AS (
  SELECT c.ID, c.CAND_NO, c.NAME AS APPLICANT_NM, c.ACCOUNTABLE, NULLIF(c.LOC_CODE, '') AS LOC_CODE,
         COALESCE(NULLIF(TRIM(c.LOCATION), ''), 'NOT GIVEN') AS LOCATION, COALESCE(NULLIF(UPPER(TRIM(c.STATE)), ''), 'NOT GIVEN') AS STATE,
         c.SUB_DEPT, c.REQUISITION_BY, c.SOURCE, c.REFERRED_BY_NAME, c.REFERRED_BY_ECODE, c.APPLIED_FOR, c.SELECTED_FOR,
         LOWER(c.STATUS) AS STATUS, c.CURRENT_STAGE, c.STATUS_REASON, c.STATUS_ON, c.STAGE_SINCE, c.HR_REMARKS,
         CASE c.CURRENT_STAGE {_SEQ} ELSE '99' END AS STAGE_SEQ,
         CASE WHEN LOWER(c.STATUS) = 'joined' THEN 'JOINED' WHEN LOWER(c.STATUS) = 'backout' THEN 'BACKOUT'
              ELSE CASE c.CURRENT_STAGE {_LAB} ELSE UPPER(c.CURRENT_STAGE) END END AS FINAL_STATUS,
         {_co(3, 'PC3')}, {_co(2, 'PC2')}, {_co(1, 'PC1')}, {_co(0, 'CC')},
         IFF(TRY_TO_NUMBER(c.AGE::STRING) BETWEEN 15 AND 70, TRY_TO_NUMBER(c.AGE::STRING), NULL) AS AGE,   -- a typing slip (33898) is blank, not averaged in
         c.NOTICE_PERIOD, c.CURRENT_LOCATION, c.CURRENT_CTC, c.INHAND, c.EXPECTED_CTC, c.TOTAL_EXP, c.AVG_TENURE, c.RETAIL_EXP,
         c.RETAIL_EXP_TYPE, c.EDUCATION, c.UNIVERSITY, c.JOINED_ON, c.JOINED_ECODE, c.JOINED_STORE, c.TEMP_LOC, c.PERMANENT_LOC,
         c.CREATED_ON, c.UPDATED_AT, st.*, td.D AS TD
  FROM {HUB}.RC_CANDIDATES c LEFT JOIN st ON st.CANDIDATE_ID = c.ID CROSS JOIN td
)
SELECT z.* EXCLUDE (CANDIDATE_ID),
       1 AS CANDS,
       IFF(z.STATUS IN ('active', 'hold'), GREATEST(0, DATEDIFF('day', COALESCE(CASE z.CURRENT_STAGE
             WHEN 'screening' THEN z.SCREENING_BGT WHEN 'int1' THEN z.INT1_BGT WHEN 'int2' THEN z.INT2_BGT WHEN 'int3' THEN z.INT3_BGT
             WHEN 'doc' THEN z.DOC_BGT WHEN 'bgv' THEN z.BGV_BGT WHEN 'salary' THEN z.SALARY_BGT WHEN 'offer' THEN z.OFFER_BGT
             WHEN 'prejoin' THEN z.PREJOIN_BGT WHEN 'joining' THEN z.JOINING_BGT END, z.STAGE_SINCE), z.TD)), NULL) AS AGEING,
       COALESCE(z.PJ_REV_DT, z.PREJOIN_ACT, z.PREJOIN_BGT) AS JOIN_EXP,
       IFF(z.STATUS = 'active' AND z.CURRENT_STAGE = 'prejoin'
           AND DATE_TRUNC('month', COALESCE(z.PJ_REV_DT, z.PREJOIN_ACT, z.PREJOIN_BGT)) = DATE_TRUNC('month', z.TD), 1, 0) AS JOIN_M0,
       IFF(z.STATUS = 'active' AND z.CURRENT_STAGE = 'prejoin'
           AND DATE_TRUNC('month', COALESCE(z.PJ_REV_DT, z.PREJOIN_ACT, z.PREJOIN_BGT)) = DATEADD('month', 1, DATE_TRUNC('month', z.TD)), 1, 0) AS JOIN_M1,
       NULL::STRING AS REMARKS
FROM z
) rc"""

_STATUS = {"rc-summary": ("active",), "rc-pending": ("active",), "rc-done": ("joined", "backout"), "rc-hold": ("hold",),
           "rc-rejected": ("rejected",)}

# HR RECRUITMENT DASHBOARD (14-Dec-2026, V64150: sheet "HR RECRUITMENT DASHBOARD." of HR DASHBOARD ONE LINER, Retail Support >
# 03-RETAIL HR > Dashboard, tree format). One row per state in the Excel; here State > candidate, plus one "SM & ASM VACANT
# SEATS" row per state. The Excel's rules, read off its RECRUITMENT TRACKER sheet (they reproduce its BGV / NEGOTIATION / OFFER /
# JOINED numbers): PENDING = stage still pending with its BGT date in this month up to today; DONE / APPROVED / REJECTED / HOLD =
# stage closed with that result, ACT date in this month up to today; TD = today (IST), MTD = this month up to today.
# The INTERVIEW block is filled from RC_STAGES since 16-Dec-2026 (see _ivn below). The tree starts at STATE (no Sr. Manager /
# Manager mapping exists).
_DASH_FLAGS = []


def _f(name, cond):
    _DASH_FLAGS.append(name)
    return f"IFF({cond}, 1, 0) AS {name}"


def _mtd(col):
    return f"{col} BETWEEN DATE_TRUNC('month', b.TD) AND b.TD"


def _res(stage, *vals):
    return f"UPPER(TRIM(b.{stage}_STATUS)) IN ({', '.join(repr(v) for v in vals)})"


_DASH_SQL = [
    _f("DOC_P", f"{_res('DOC', 'PENDING')} AND {_mtd('b.DOC_BGT')}"),
    _f("DOC_D", f"{_res('DOC', 'RECEIVED', 'DONE')} AND {_mtd('b.DOC_ACT')}"),
    _f("DOC_R", f"{_res('DOC', 'REJECTED')} AND {_mtd('b.DOC_ACT')}"),
    _f("DOC_H", f"{_res('DOC', 'HOLD')} AND {_mtd('b.DOC_ACT')}"),
    _f("BGV_P", f"{_res('BGV', 'PENDING')} AND {_mtd('b.BGV_BGT')}"),
    _f("BGV_A", f"{_res('BGV', 'APPROVED', 'EXCEPTION APPROVED')} AND {_mtd('b.BGV_ACT')}"),
    _f("BGV_R", f"{_res('BGV', 'REJECTED')} AND {_mtd('b.BGV_ACT')}"),
    _f("BGV_H", f"{_res('BGV', 'HOLD')} AND {_mtd('b.BGV_ACT')}"),
    _f("SAL_P", f"{_res('SALARY', 'PENDING')} AND {_mtd('b.SALARY_BGT')}"),
    _f("SAL_D", f"{_res('SALARY', 'DONE')} AND {_mtd('b.SALARY_ACT')}"),
    _f("SAL_R", f"{_res('SALARY', 'REJECTED')} AND {_mtd('b.SALARY_ACT')}"),
    _f("SAL_H", f"{_res('SALARY', 'HOLD')} AND {_mtd('b.SALARY_ACT')}"),
    _f("OFF_TD", "b.OFFER_ACT = b.TD"), _f("OFF_MTD", _mtd("b.OFFER_ACT")),
    # ACCEPTATION: joining confirmed (pre-joining result CONFIRMED) on its ACT date
    _f("ACC_TD", f"{_res('PREJOIN', 'CONFIRMED')} AND b.PREJOIN_ACT = b.TD"),
    _f("ACC_MTD", f"{_res('PREJOIN', 'CONFIRMED')} AND {_mtd('b.PREJOIN_ACT')}"),
    # TO BE JOINED: candidates in pre-joining expected to join (revised, else actual, else BGT date) today / this month so far
    _f("TBJ_TD", "b.STATUS = 'active' AND b.CURRENT_STAGE = 'prejoin' AND b.JOIN_EXP = b.TD"),
    _f("TBJ_MTD", f"b.STATUS = 'active' AND b.CURRENT_STAGE = 'prejoin' AND {_mtd('b.JOIN_EXP')}"),
    _f("JN_TD", "b.JOINING_ACT = b.TD"), _f("JN_MTD", _mtd("b.JOINING_ACT")),
]

# INTERVIEW block (16-Dec-2026, V64150: "fill the interview block from RC_STAGES"): interview rounds 1-3 of the recruitment app.
# The app writes a round's row once the candidate passes it (Selected, or Not required = round skipped, not counted); a candidate
# rejected / held / waiting at an interview is the candidate's own status with CURRENT_STAGE = that round. Counts are rounds, so
# one candidate who cleared INT-1 and INT-2 this month counts 2 under SELECTED MTD.
#   SELECTED  a round's RESULT Selected, its ACT date in the period
#   REJECTED  RESULT Rejected on the round, or the candidate rejected at that round (STATUS_ON in the period)
#   HOLD      the same for hold
#   PENDING   the candidate active at an interview round, the round's BGT date (else the day it reached the round) in the period
#   INTERVIEW interviews done = SELECTED + REJECTED + HOLD
_IV = ("INT1", "INT2", "INT3")


def _ivn(name, per):
    """the count of interview rounds for one column; per(col) = that date column in the period (TD or MTD)."""
    def res(k, *vals):
        return f"UPPER(TRIM(b.{k}_STATUS)) IN ({', '.join(repr(v) for v in vals)})"

    def at(st, k):   # the candidate stopped at round k with status st
        return f"(b.STATUS = '{st}' AND b.CURRENT_STAGE = '{k.lower()}' AND {per('b.STATUS_ON::DATE')})"
    sel = [f"IFF({res(k, 'SELECTED')} AND {per(f'b.{k}_ACT')}, 1, 0)" for k in _IV]
    rej = [f"IFF(({res(k, 'REJECTED')} AND {per(f'b.{k}_ACT')}) OR {at('rejected', k)}, 1, 0)" for k in _IV]
    hld = [f"IFF(({res(k, 'HOLD')} AND {per(f'b.{k}_ACT')}) OR {at('hold', k)}, 1, 0)" for k in _IV]
    pen = [f"IFF(b.STATUS = 'active' AND b.CURRENT_STAGE = '{k.lower()}' AND {per(f'COALESCE(b.{k}_BGT, b.STAGE_SINCE::DATE)')}, 1, 0)"
           for k in _IV]
    expr = {"SEL": sel, "REJ": rej, "HLD": hld, "PEN": pen, "INT": sel + rej + hld}[name]
    return " + ".join(expr)


def _td(col):
    return f"{col} = b.TD"


for _g in ("INT", "SEL", "REJ", "HLD", "PEN"):
    for _p, _per in (("TD", _td), ("MTD", _mtd)):
        _DASH_FLAGS.append(f"IV_{_g}_{_p}")
        _DASH_SQL.append(f"({_ivn(_g, _per)}) AS IV_{_g}_{_p}")
_ZERO = ", ".join(f"0 AS {n}" for n in _DASH_FLAGS)

DASH_SRC = f"""(
WITH b AS (SELECT * FROM {SRC}),
td AS (SELECT CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS D),
v AS (SELECT IFF(UPPER(TRIM(STATE)) = 'UTTRAKHAND', 'UTTARAKHAND', UPPER(TRIM(STATE))) AS STATE, SUM(VACANT) AS VAC, MAX(REFRESHED_AT) AS UPD
      FROM {SCH}.HR_SEAT_MASTER WHERE LOC_TYPE = 'STORE' AND DESIG IN ('SM', 'ASM') GROUP BY 1),
c AS (
  SELECT b.CAND_NO::STRING AS CAND_NO, b.APPLICANT_NM, b.STATE, b.LOCATION, b.ACCOUNTABLE, b.STATUS, b.STAGE_SEQ, b.FINAL_STATUS,
         b.UPDATED_AT, b.TD, 1 AS CANDS, 0 AS VAC, {', '.join(_DASH_SQL)}
  FROM b
)
SELECT c.* FROM c WHERE {' + '.join(_DASH_FLAGS)} > 0
UNION ALL
SELECT '-', 'SM & ASM VACANT SEATS', v.STATE, 'SEAT MASTER', NULL, 'seat', '00', 'SM & ASM VACANT SEATS', v.UPD, td.D, 0, v.VAC,
       {_ZERO}
FROM v CROSS JOIN td WHERE v.VAC > 0
) rcd"""


class _Spec:
    """One sheet: items in the Excel's order - ("d", column, label, band) text / date, ("m", measure, band) number."""

    def __init__(self, code, title, sheet):
        self.code, self.title, self.sheet = code, title, sheet
        self.items = []

    def col(self, c, label, band):
        self.items.append(("d", c, label, band))

    def num(self, c, label, band, sql=None, mid=None):
        self.items.append(("m", {"id": mid or "m_" + c.lower(), "col": c, "label": label, "kind": "measure", "fmt": "q",
                                 "qty": False, "sql": sql or f"ROUND(AVG({c}), 1)", "band": band, "shown": True}, band))

    @property
    def measures(self):
        return [x[1] for x in self.items if x[0] == "m"]

    @property
    def dims(self):
        return [(x[1], x[2]) for x in self.items if x[0] == "d"]


def _candidate_spec(code, title, sheet):
    s = _Spec(code, title, sheet)
    done = code == "rc-done"
    T = "RECRUITMENT TRACKER"
    for c, lab in [("CAND_NO", "CAND. NO."), ("ACCOUNTABLE", "ACCOUNTABLE"), ("LOC_CODE", "LOC.CODE"), ("LOCATION", "LOC."),
                   ("STATE", "STATE"), ("SUB_DEPT", "SUB-DEPT."), ("REQUISITION_BY", "REQUISITION GIVEN BY"),
                   ("APPLICANT_NM", "APPLICANT NM"), ("SOURCE", "SOURCE"), ("REFERRED_BY_NAME", "REFERED BY - NAME"),
                   ("REFERRED_BY_ECODE", "REFERED BY - E-CODE"), ("APPLIED_FOR", "APPLIED FOR"), ("SELECTED_FOR", "SELECTED FOR"),
                   ("FINAL_STATUS", "FINAL STATUS (PENDING)" if code == "rc-pending" else "STATUS")]:
        s.col(c, lab, T)
    s.num("CANDS", "CANDIDATES", T, sql="SUM(CANDS)", mid="m_cands")
    if not done and code != "rc-rejected":
        s.num("AGEING", "AGEING", T, sql="ROUND(AVG(AGEING), 0)")
    if code in ("rc-hold", "rc-rejected", "rc-done"):
        s.col("STATUS_REASON", "REASON", T)
        s.col("STATUS_ON", "STATUS DATE", T)
    s.col("HR_REMARKS", "HR REMARKS", T)
    for p, band in [("PC3", "PREVIOUS COMPANY DETAIL - P-COMPANY-3"), ("PC2", "PREVIOUS COMPANY DETAIL - P-COMPANY-2"),
                    ("PC1", "PREVIOUS COMPANY DETAIL - P-COMPANY-1"), ("CC", "CURRENT COMPANY")]:
        s.col(p + "_NAME", "NAME", band)
        s.col(p + "_DESIG", "DESIG.", band)
        s.num(p + "_YEARS", "TENURE YEARS", band, sql=f"MAX({p}_YEARS)")
        s.num(p + "_MONTHS", "TENURE MONTH", band, sql=f"MAX({p}_MONTHS)")
    A = "APPLICANT DETAIL"
    s.num("AGE", "AGE", A, sql="ROUND(AVG(AGE), 0)")
    s.col("NOTICE_PERIOD", "NOTICE PERIOD", A)
    s.col("CURRENT_LOCATION", "CURRENT LOCATION", A)
    s.num("CURRENT_CTC", "CURRENT CTC", A + " - CTC", sql="ROUND(AVG(CURRENT_CTC), 0)")
    s.num("INHAND", "INHAND", A + " - CTC", sql="ROUND(AVG(INHAND), 0)")
    s.num("EXPECTED_CTC", "EXPECTED CTC", A + " - CTC", sql="ROUND(AVG(EXPECTED_CTC), 0)")
    s.num("SAL_OFFERED", "V2 OFFERED", A + " - CTC", sql="ROUND(AVG(SAL_OFFERED), 0)", mid="m_v2_offered")
    s.num("TOTAL_EXP", "TOTAL EXP", A + " - EXPERIENCE")
    s.num("AVG_TENURE", "AVG. TENURE (LAST 5 YRS.)", A + " - EXPERIENCE")
    s.num("RETAIL_EXP", "EXP IN RETAIL", A + " - EXPERIENCE")
    s.col("RETAIL_EXP_TYPE", "RETAIL EXP. TYPE", A + " - EXPERIENCE")
    s.col("EDUCATION", "HIGHEST EDUCATION", A)
    s.col("UNIVERSITY", "UNIVERSITY/COLLEGE", A)
    P1 = "PART-1 (SCREENING)"
    s.col("SCREENING_ACT", "DATE", P1)
    s.col("SCREENING_NM", "NM", P1)
    s.col("SCREENING_STATUS", "STATUS", P1)
    s.col("SCREENING_REMARKS", "REMARKS", P1)
    for k, part in [("INT1", "PART-2 (INTERVIEW-1)"), ("INT2", "PART-3 (INTERVIEW-2)"), ("INT3", "PART-4 (INTERVIEW-3)")]:
        for c, lab in [("BGT", "BGT DT"), ("ACT", "ACT DT"), ("NM", "NM"), ("DESG", "DESGN."), ("STATUS", "STATUS")]:
            s.col(f"{k}_{c}", lab, part)
        if k == "INT1":
            s.num("INT1_AI_MARKS", "AI MARKS", part, sql="ROUND(AVG(INT1_AI_MARKS), 1)")
        s.col(f"{k}_REMARKS", "REMARKS", part)
        if k != "INT1":
            sc = f"{'INTERVIEW-2' if k == 'INT2' else 'INTERVIEW-3'} SCORE CARD"
            s.num(f"{k}_TTL", "TTL - 100", sc, sql=f"ROUND(AVG({k}_TTL), 1)")
            for c, lab in _SCORES:
                s.num(f"{k}_SC_{c.upper()}", lab, sc, sql=f"ROUND(AVG({k}_SC_{c.upper()}), 1)")
    s.col("DOC_NM", "OWNER NAME", None)
    for k, part in [("DOC", "PART-5 (DOCUMENTATION)"), ("BGV", "PART-6 (BGV)")]:
        for c, lab in [("BGT", "BGT DT"), ("ACT", "ACT DT"), ("STATUS", "STATUS"), ("REMARKS", "REMARKS")]:
            s.col(f"{k}_{c}", lab, part)
    P7 = "PART-7 (SALARY NEGOTIATION)"
    s.col("SALARY_BGT", "DATE - BGT", P7)
    s.col("SALARY_ACT", "DATE - ACT", P7)
    s.num("SAL_CURRENT", "CURRENT", P7, sql="ROUND(AVG(SAL_CURRENT), 0)")
    s.col("SALARY_STATUS", "STATUS", P7)
    s.num("SAL_EXPECTED", "EXPECTED", P7, sql="ROUND(AVG(SAL_EXPECTED), 0)")
    s.num("SAL_OFFERED", "V2 OFFERED", P7, sql="ROUND(AVG(SAL_OFFERED), 0)", mid="m_sal_offered")
    s.col("SAL_COMM_APPROVED", "COMM. APPROVED", P7)
    s.col("SALARY_REMARKS", "REMARKS" if code == "rc-pending" else "FINAL SALARY / REMARKS", P7)
    P8 = "PART-8 (OFFER ISSUANCE)"
    for c, lab in [("BGT", "BGT"), ("ACT", "ACT"), ("REMARKS", "REMARKS")]:
        s.col(f"OFFER_{c}", lab, P8)
    P9 = "PART-9 (PRE-JOINING PROCESS)"
    tbj = "TO BE JOINED" if code == "rc-pending" else "JOINING CONFIRMATION"
    s.col("PJ_RESIGN_ACT", "RESIGNATION CONFIRMATION - ACT", P9)
    s.col("PJ_POLICE_ACT", "POLICE VERIFICATION - ACT", P9)
    s.col("PREJOIN_BGT", f"{tbj} - BGT", P9)
    s.col("PJ_REV_DT", f"{tbj} - REV.DT", P9)
    s.col("PREJOIN_ACT", f"{tbj} - ACT", P9)
    s.col("PREJOIN_REMARKS", f"{tbj} - REMARKS", P9)
    P10 = "PART-10 (ON-BOARDING)"
    for c, lab in [("JOINING_BGT", "JOINING - BGT DT."), ("JOINING_ACT", "JOINING - ACT DT."), ("JN_ECODE", "E-CODE"),
                   ("JN_STORE", "LOC."), ("JN_TEMP_LOC", "DEPLOYMENT - TEMP. LOC."), ("JN_PERM_LOC", "DEPLOYMENT - PERMANENT LOC."),
                   ("JOINING_REMARKS", "REMARKS")]:
        s.col(c, lab, P10)
    s.levels = collections.OrderedDict([
        ("STAGE", ("FINAL STATUS", "STAGE_SEQ" if not done else "FINAL_STATUS", "FINAL_STATUS")),
        ("STATE", ("STATE", "STATE", None)), ("LOC", ("LOCATION", "LOCATION", None)),
        ("ACCOUNTABLE", ("ACCOUNTABLE", "ACCOUNTABLE", None)), ("SOURCE", ("SOURCE", "SOURCE", None)),
        ("SELECTED", ("SELECTED FOR", "SELECTED_FOR", None)), ("CAND", ("CANDIDATE", "CAND_NO", "APPLICANT_NM"))])
    s.tree = ["STAGE", "STATE", "LOC", "CAND"]
    s.frozen = {"_d_CAND_NO": 1, "_d_APPLICANT_NM": 1}
    s.tiles = {"T_N": "SUM(CANDS)", "T_A": "COUNT(DISTINCT STATE)", "T_B": "COUNT(DISTINCT LOCATION)",
               "T_C": "ROUND(AVG(AGEING), 0)" if code in ("rc-pending", "rc-hold") else "COUNT_IF(STATUS = 'backout')"}
    s.sort = "m_cands"
    return s


SPECS = collections.OrderedDict()

# SUMMARY-RPT: SL.NO / PARTICULAR / PENDING / <this month> / <next month> / REMARKS
s = _Spec("rc-summary", "SUMMARY-RPT", "SUMMARY-RPT")
s.num("CANDS", "PENDING", None, sql="SUM(CANDS)", mid="m_pending")
s.num("JOIN_M0", "{M0}", "TO BE JOINED", sql="SUM(JOIN_M0)", mid="m_join_m0")
s.num("JOIN_M1", "{M1}", "TO BE JOINED", sql="SUM(JOIN_M1)", mid="m_join_m1")
s.col("REMARKS", "REMARKS", None)
s.levels = collections.OrderedDict([
    ("STAGE", ("PARTICULAR", "STAGE_SEQ", "FINAL_STATUS")), ("STATE", ("STATE", "STATE", None)),
    ("LOC", ("LOCATION", "LOCATION", None)), ("ACCOUNTABLE", ("ACCOUNTABLE", "ACCOUNTABLE", None)),
    ("SELECTED", ("SELECTED FOR", "SELECTED_FOR", None)), ("CAND", ("CANDIDATE", "CAND_NO", "APPLICANT_NM"))])
s.tree = ["STAGE", "STATE", "CAND"]
s.frozen = {}
s.tiles = {"T_N": "SUM(CANDS)", "T_A": "SUM(JOIN_M0)", "T_B": "SUM(JOIN_M1)", "T_C": "COUNT(DISTINCT STATE)"}
s.sort = None
SPECS[s.code] = s
for _code, _title, _sheet in [("rc-pending", "PENDING", "PENDING"), ("rc-done", "DONE - JOINED & BACKOUT", "DONE - JOINED & BACKOUT"),
                              ("rc-hold", "HOLD", "HOLD"), ("rc-rejected", "REJECTED", "REJECTED")]:
    SPECS[_code] = _candidate_spec(_code, _title, _sheet)

# HR RECRUITMENT DASHBOARD: the sheet's columns, its two heading rows as "<block> / <column group>"
s = _Spec("rc-dash", "HR RECRUITMENT DASHBOARD", "HR RECRUITMENT DASHBOARD.")
s.num("VAC", "SM & ASM VACANTS", None, sql="SUM(VAC)", mid="m_vac")
for _g, _k in (("INTERVIEW", "INT"), ("SELECTED", "SEL"), ("REJECTED", "REJ"), ("HOLD", "HLD"), ("PENDING", "PEN")):
    for _p in ("TD", "MTD"):   # same measure ids as the blank block had: saved layouts keep working
        s.num(f"IV_{_k}_{_p}", _p, f"INTERVIEW / {_g}", sql=f"SUM(IV_{_k}_{_p})", mid=f"m_iv_{_g.lower()}_{_p.lower()}")
for _g, _pre, _cols in [("DOCUMENTATION", "DOC", [("P", "PENDING"), ("D", "DONE"), ("R", "REJECTED"), ("H", "HOLD")]),
                        ("LP BGV-VERIFICATION", "BGV", [("P", "PENDING"), ("A", "APPROVED"), ("R", "REJECTED"), ("H", "HOLD")]),
                        ("NEGOTIATION", "SAL", [("P", "PENDING"), ("D", "DONE"), ("R", "REJECTED"), ("H", "HOLD")]),
                        ("OFFER LETTER RELEASED", "OFF", [("TD", "TD"), ("MTD", "MTD")]),
                        ("ACCEPTATION", "ACC", [("TD", "TD"), ("MTD", "MTD")]),
                        ("TO BE JOINED", "TBJ", [("TD", "TD"), ("MTD", "MTD")]),
                        ("JOINED", "JN", [("TD", "TD"), ("MTD", "MTD")])]:
    for _c, _lab in _cols:
        s.num(f"{_pre}_{_c}", _lab, f"RECRUITMENT / {_g}", sql=f"SUM({_pre}_{_c})", mid=f"m_{_pre.lower()}_{_c.lower()}")
s.levels = collections.OrderedDict([
    ("STATE", ("STATE", "STATE", None)), ("STAGE", ("FINAL STATUS", "STAGE_SEQ", "FINAL_STATUS")),
    ("LOC", ("LOCATION", "LOCATION", None)), ("ACCOUNTABLE", ("ACCOUNTABLE", "ACCOUNTABLE", None)),
    ("CAND", ("CANDIDATE", "CAND_NO", "APPLICANT_NM"))])
s.tree = ["STATE", "CAND"]
s.frozen = {}
s.tiles = {"T_N": "SUM(VAC)", "T_A": "SUM(DOC_P) + SUM(BGV_P) + SUM(SAL_P)", "T_B": "SUM(OFF_MTD)", "T_C": "SUM(JN_MTD)"}
s.sort = None
s.src = DASH_SRC
s.note = ("HR RECRUITMENT DASHBOARD from the recruitment app (RETAIL_HUB.RC_CANDIDATES / RC_STAGES) and the HRMS seat master "
          "(SM & ASM vacant seats), live. PENDING = still pending with its BGT date this month up to today; DONE / APPROVED / "
          "REJECTED / HOLD = closed with that result this month (ACT date); TD = today, MTD = this month up to today. "
          "ACCEPTATION = joining confirmed; TO BE JOINED = in pre-joining, expected to join today / this month. INTERVIEW = "
          "interview rounds 1-3 (RC_STAGES), counted per round: SELECTED / REJECTED / HOLD on that day / this month, INTERVIEW = "
          "their total, PENDING = waiting at a round due this month.")
SPECS[s.code] = s

# Excel look: row-1 PART bands and headings light blue as the tracker, score cards yellow, Calibri 8, thin borders
HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "b": 1, "wr": 1, "ff": "Calibri", "fs": 8, "bd": "a"}
HEAD_Y = dict(HEAD, bg="#FFFF00")
HEAD_G = dict(HEAD, bg="#92D050")
CELL = {"al": "c", "fc": "#000000", "ff": "Calibri", "fs": 8, "bd": "a"}
LEFT = re.compile(r"(_NM|_NAME|NAME|REMARKS|REASON|LOCATION|UNIVERSITY|EDUCATION|ACCOUNTABLE|REQUISITION_BY|SOURCE|_DESIG|_DESG|_STORE|_LOC)$")


def _month_labels():
    td = (datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).date().replace(day=1)
    nx = (td + datetime.timedelta(days=32)).replace(day=1)
    return {"{M0}": td.strftime("%b").upper(), "{M1}": nx.strftime("%b").upper()}


def _make(spec):
    cache = {"at": 0.0, "val": None}
    if getattr(spec, "src", None):
        src = spec.src
    else:
        where = " OR ".join(f"STATUS = '{v}'" for v in _STATUS[spec.code])
        src = f"(SELECT * FROM {SRC} WHERE {where}) rcx"

    def catalogue():
        ml = _month_labels()
        groups = collections.OrderedDict()
        for m in spec.measures:
            groups.setdefault(m["band"] or ml.get(m["label"], m["label"]), []).append(
                {"id": m["id"], "label": ml.get(m["label"], m["label"]), "fmt": m["fmt"], "sql": m["sql"]})
        gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
        cols = sorted({m["col"] for m in spec.measures} | {c for c, _l in spec.dims} | {"CANDS", "STATUS", "STAGE_SEQ", "FINAL_STATUS"}
                      | {v[1] for v in spec.levels.values()} | {v[2] for v in spec.levels.values() if v[2]})
        return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": cols}

    def meta(refresh=False):
        if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
            return cache["val"]
        _n, rows = _read(f"SELECT MAX(UPDATED_AT), COUNT(*), MAX(TD) FROM {src}")
        ref, n, td = rows[0] if rows else (None, 0, None)
        ref = str(ref or "")[:16]
        td = str(td or "")[:10]
        ready = {"run_id": ref or td, "as_of": td, "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n or 0), "requested_by": None, "build_id": f"{ref}:{int(n or 0)}"}
        ml = _month_labels()
        note = (f"{spec.title} - RETAIL RECRUITMENT TRACKER from the recruitment app (RETAIL_HUB.RC_CANDIDATES / RC_STAGES), live. "
                f"Last change {ref}. ")
        if getattr(spec, "note", None):
            note = spec.note + f" Last change {ref}."
        elif spec.code == "rc-summary":
            note += (f"PENDING = candidates in process by their current stage (PARTICULAR). {ml['{M0}']} / {ml['{M1}']} = TO BE JOINED "
                     f"candidates expected to join this / next month (revised, else actual, else BGT date of pre-joining).")
        else:
            note += ("Tree FINAL STATUS > STATE > LOCATION > CANDIDATE; Detail = the sheet, one row per candidate. Contact number, "
                     "email and resume / recording links are not in the app.")
        val = {"ready": ready, "latest": ready, "history": [ready], "cat": catalogue(), "notices": [note]}
        cache.update(at=time.time(), val=val)
        return val

    first = spec.measures[0]["id"]
    ex = Explorer(
        key="hrrc-" + spec.code, prefix=f"/api/v1/mis/hr-recruit/{spec.code}", name=spec.title, read=_read, connect=_connect,
        meta=meta, source=lambda ready: src,
        source_label="RETAIL_HUB.RC_CANDIDATES + RC_STAGES (recruitment app)" + (" + PULSE.HR_SEAT_MASTER" if spec.code == "rc-dash" else ""),
        levels=spec.levels,
        presets={"store": list(spec.tree), "product": [k for k in ("ACCOUNTABLE", "SELECTED", "SOURCE", "CAND") if k in spec.levels]},
        cfg_table=f"{SCH}.HR_RECRUIT_CFG_" + spec.code.upper().replace("-", "_"),   # made by the engine on an admin's first save
        default_cols=[m["id"] for m in spec.measures], tile_sql=dict(spec.tiles),
        grain=["CAND_NO"], first_dims=spec.dims, unique_grain=False, detail_levels=[],
        level_order={k: "1" for k in spec.levels},
        search=[k for k in ("STATE", "LOC", "CAND", "ACCOUNTABLE") if k in spec.levels], rank_sql="SUM(CANDS)",
        sort_re=r"^" + re.escape(first) + r"$", file_stem="RECRUITMENT_" + spec.code[3:].upper())
    engine_config = ex.config

    def layout():
        order, groups = [], []
        for x in spec.items:
            cid = "_d_" + x[1] if x[0] == "d" else x[1]["id"]
            band = x[3] if x[0] == "d" else x[2]
            order.append(cid)
            if not band:
                continue
            if groups and groups[-1]["name"] == band:
                groups[-1]["cols"].append(cid)
            else:
                groups.append({"name": band, "cols": [cid]})
        return {"order": order, "groups": groups, "frozen": dict(spec.frozen)}

    def formats():
        out = {}
        for x in spec.items:
            cid = "_d_" + x[1] if x[0] == "d" else x[1]["id"]
            band = (x[3] if x[0] == "d" else x[2]) or ""
            head = HEAD_Y if "SCORE CARD" in band else HEAD_G if band.startswith("APPLICANT DETAIL - CTC") else HEAD
            f = {"head": dict(head), "cell": dict(CELL)}
            if x[0] == "d" and LEFT.search(x[1]):
                f["cell"]["al"] = "l"
            if x[0] == "m":
                f["num"] = {"dec": 0 if x[1]["sql"].startswith(("SUM", "MAX")) or "), 0)" in x[1]["sql"] else 1, "sep": "in", "blank": "dash"}
            out[cid] = f
        return out

    def config(refresh=False):
        """Until an admin saves a layout, the sheet's blocks and column order are the layout (nothing is written)."""
        v = engine_config(refresh)
        if not v.get("updated_by"):
            v = dict(v, layout=dict(layout(), **(v.get("layout") or {})))
        fm = formats()
        for k, f in (v.get("formats") or {}).items():
            fm[k] = dict(fm.get(k) or {}, **(f or {}))
        return dict(v, formats=fm)

    ex.config = config
    return ex


EXPLORERS = {code: _make(spec) for code, spec in SPECS.items()}


def routers():
    return [e.router for e in EXPLORERS.values()]
