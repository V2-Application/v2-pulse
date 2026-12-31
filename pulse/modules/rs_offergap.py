"""OFFER LETTER ISSUE - GAP REPORT (15-Dec-2026, V64150: the HR Excel "OFFER LETTER ISSUE - 04 NOV-2026.xlsx", "show only the data which is
available in Snowflake, a detailed gap report, the Excel's exact structure", in the Retail Recruitment Tracker's design; ONE report of its
own in Retail Support > DEPT STRUCTURE > 03-RETAIL HR > Recruitment, not a tab of the tracker). Page /offer-letter-gap-report, filed by
deploy/add_hr_offer_gap_report.sql.

One detailed sheet in the Excel's structure only (user, 15-Dec-2026: "the format is wrong ... I need only the Excel structure"): its one
header row of 25 columns in its order and orange fill, no sections, no extra columns; one row per candidate whose offer letter is issued
in the recruitment app (OFFER stage Issued / Exception approved), in S. No. order. A blank cell = Snowflake does not have it (the gap);
mobile, e-mail and last increment % / month are not in the app, so those columns are blank for every candidate.

DATA: the tracker's own source (mis_hr_recruit_explorers.SRC: V2RETAIL.RETAIL_HUB.RC_CANDIDATES + RC_STAGES), read live, nothing copied.
  S. No.            1, 2, 3 .. in the app's candidate order
  Interview / -1    INT-1 ACT date / owner;  Interview / -2  INT-2 ACT date / owner
  Previous Gross    SAL-NEG stage current CTC (monthly), else the candidate's CURRENT CTC (LPA figures under 100 turned into monthly)
  Offered Gross     SAL-NEG stage offered CTC (monthly);  Growth % = Offered / Previous - 1
  Salary Negotiation Date / Status   SAL-NEG ACT date / result;  Management Remarks  SAL-NEG committee note, else remarks
  Offer Letter Status / Released Date   OFFER result / ACT date;  Joining Date (bgt)  pre-joining revised date, else BGT date
ACCESS: HR, EXEC and PLATFORM only (candidate CTCs; app.py includes the router with hr_only)."""
from . import mis_hr_recruit_explorers as rc
from .rs_live import LivePack

PAGE = "/offer-letter-gap-report"
API = "/api/v1/offer-letter-gap-report"
TAG = "Offer Letter Issue - Gap Report"

_ORANGE = "#FFC000"   # the Excel's header fill
_ROWS = "OFFER_STATUS IN ('Issued', 'Exception approved')"
from .rs_offer_reports import _PREV   # monthly previous gross (LPA / annual / monthly entries normalised)
# (col, the Excel's heading, fmt, SQL on the tracker's source; None = not in Snowflake)
COLS = [
    ("SNO", "S. No.", "num", "ROW_NUMBER() OVER (ORDER BY CAND_NO)"),   # 1, 2, 3 .. as the Excel (not the app's candidate no.)
    ("CAND_NM", "Candidate Name", "text", "APPLICANT_NM"),
    ("DESG", "Designation", "text", "COALESCE(SELECTED_FOR, APPLIED_FOR)"),
    ("LOC", "Location", "text", "NULLIF(LOCATION, 'NOT GIVEN')"),
    ("STATE", "State", "text", "NULLIF(STATE, 'NOT GIVEN')"),
    ("INT1_DT", "Interview Date", "date", "INT1_ACT"),
    ("INT1_BY", "Interviewer -1", "text", "INT1_NM"),
    ("INT2_DT", "Interview Date", "date", "INT2_ACT"),
    ("INT2_BY", "Interviewer -2", "text", "INT2_NM"),
    ("CUR_CO", "Current Company", "text", "CC_NAME"),
    ("QUAL", "HIGHEST QUALIFICATION", "text", "EDUCATION"),
    ("MOBILE", "Mobile No ", "text", "HR_MOBILE"),   # HRMS, once joined (rs_offer_reports.BASE)
    ("EMAIL", "E-MAIL ID", "text", "HR_EMAIL"),
    ("TOT_EXP", "Total Experience", "num", "TOTAL_EXP"),
    ("LAST_INC", "Last Increament %", "text", None),
    ("LAST_INC_MON", "Last Increament (Month-Yrs)", "text", None),
    ("PREV_GROSS", "Previous Gross", "num", _PREV),
    ("OFF_GROSS", "Offered Gross", "num", "SAL_OFFERED"),
    ("GROWTH", "Growth %", "pct", "IFF(%s > 0 AND SAL_OFFERED > 0, SAL_OFFERED / %s - 1, NULL)" % (_PREV, _PREV)),
    ("NEG_DT", "Salary Negotiation Date", "date", "SALARY_ACT"),
    ("NEG_STATUS", "Salary Negotiation Status", "text", "SALARY_STATUS"),
    ("MGMT_RMK", "Management Remarks", "text", "COALESCE(NULLIF(TRIM(SAL_COMM_NOTE), ''), SALARY_REMARKS)"),
    ("OFF_STATUS", "Offer Letter Status", "text", "OFFER_STATUS"),
    ("OFF_DT", "Offer Letter Released Date", "date", "OFFER_ACT"),
    ("JOIN_BGT", "Candidate Joining Date (bgt)", "date", "COALESCE(PJ_REV_DT, PREJOIN_BGT, JOINING_BGT)"),
]


def _columns():
    """Exactly the Excel's header row: 25 columns, one row of headings, no sections, the Excel's orange (FFC000)."""
    cols = []
    for col, name, fmt, _sql_ in COLS:
        c = {"col": col, "groups": [], "name": name, "fmt": fmt, "bg": _ORANGE}
        if fmt == "pct":
            c["dp"] = 1   # a growth, not a score: no red / green
        cols.append(c)
    return cols


def _sql():
    sel = ", ".join("%s AS %s" % (sql or "NULL::STRING", col) for col, _n, _f, sql in COLS)
    from .rs_offer_reports import BASE   # the tracker source + HRMS contact no. / e-mail + zone
    return "SELECT %s FROM %s WHERE %s ORDER BY CAND_NO" % (sel, BASE, _ROWS)


SPEC = {"source": "Recruitment app (RETAIL_HUB.RC_CANDIDATES / RC_STAGES), live: candidates whose offer letter is issued, in the HR Excel "
                  "OFFER LETTER ISSUE's columns; a blank cell is not in Snowflake. Salaries monthly gross; Growth % = Offered / Previous - 1",
        "loaded_at": "", "xlsx": True,
        "sheets": [{"key": "GAP", "sheet": "OFFER LETTER ISSUE", "kind": "detail",
                    "title": "Offer Letter Issue (issued offers, recruitment app)", "depth": 2, "store_col": None,
                    "rows": 5000, "export": True, "columns": _columns()}]}

# 16-Dec-2026 (V64150: "for all gap reports add a summary tab"): SUMMARY first - KPI tiles + TOTAL / territory / zone of the issued offers
from .rs_offer_reports import _GROWTH, ol_extra as _ol_extra, summary as _summary
from .rs_live import SUMMARY as _SUM, with_ol as _with_ol
_S_MEAS = [
    ("S_OFF", "OFFERS ISSUED", "COUNT(*)", "num"),
    ("S_JN", "JOINED", "COUNT_IF(STATUS = 'joined')", "num"),
    ("S_TBJ", "TO BE JOINED", "COUNT_IF(STATUS = 'active')", "num"),
    ("S_BK", "BACKOUT", "COUNT_IF(STATUS = 'backout')", "num"),
    ("S_NOC", "NO CONTACT NO. (GAP)", "COUNT_IF(HR_MOBILE IS NULL)", "num"),
    ("S_AVG", "AVG GROWTH %", "AVG(%s)" % _GROWTH, "pct")]
_S_SHEET, _S_SQL = _summary(TAG, _ROWS, _S_MEAS)
_GAP_SQL = _with_ol(SPEC["sheets"][0], _sql, _ol_extra(_S_MEAS))   # 31-Dec-2026: the summary's columns on each offer, hidden
SPEC["sheets"].insert(0, _S_SHEET)

PACK = LivePack("hrofg", API, PAGE, SPEC, TAG, lambda sql, p=None: rc._read(sql, p), {_SUM: _S_SQL, "GAP": _GAP_SQL},
                "SELECT TO_VARCHAR(MAX(UPDATED_AT), 'DD-Mon-YYYY HH24:MI') FROM %s.RC_CANDIDATES" % rc.HUB)
router = PACK.router
hr_only = rc.hr_only
